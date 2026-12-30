"""Listeners on the On Air page + the Listeners report.

The stream host's status page (Icecast status-json: connected clients) is the
source: the core samples it about once a minute into `listener_samples`
(migration 25); `/api/listeners` answers "now + today's peak" for the On Air
stat; `reports.run("listeners", …)` charts and tabulates it by hour.

What this pins:
  * a migration creates listener_samples (+ index) on a fresh DB
  * fetch_listeners parses listeners/listener_peak from status-json.xsl and
    record_listener_sample writes exactly one row per call
  * listener_stats with no stream host configured is an honest ok=false (the
    tile shows a dash, nothing raises)
  * the report aggregates by local hour: avg, peak, samples + a chart
  * /api/listeners is not anonymous

Run: python tests/test_listeners.py
"""
import datetime as dt
import http.server
import json
import os
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from fastapi.testclient import TestClient                        # noqa: E402

from services.core import db, reports, streaming                 # noqa: E402
from services.core.app import create_app                          # noqa: E402

passed = 0


def check(name, cond, extra=""):
    global passed
    if not cond:
        print("FAIL:", name, extra)
        sys.exit(1)
    passed += 1
    print("ok  :", name)


STATUS = {"icestats": {"source": {
    "listenurl": "http://example.test:5110/live", "listeners": 7,
    "listener_peak": 19, "title": "A | B | C | |"}}}


class _Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/status-json.xsl"):
            body = json.dumps(STATUS).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_error(404)

    def log_message(self, *a):
        pass


def _cfg(td):
    return {"station_name": "TestFM",
            "db_path": os.path.join(td, "core.db"),
            "secret_path": os.path.join(td, "secret.key"),
            "precache_dir": os.path.join(td, "precache"),
            "data_dir": td,
            "nas_music_root": os.path.join(td, "nas"),
            "engine_url": "http://127.0.0.1:1",
            "journal_path": os.path.join(td, "play_journal.jsonl"),
            "precache_target_minutes": 1,
            "feeder_enabled": False}


def main() -> int:
    td = tempfile.mkdtemp(prefix="sf-listeners-")
    cfg = _cfg(td)
    os.makedirs(cfg["nas_music_root"], exist_ok=True)
    db.migrate(cfg["db_path"])
    conn = db.connect(cfg["db_path"])

    # ---- schema -----------------------------------------------------------
    check("a migration creates listener_samples",
          conn.execute("SELECT name FROM sqlite_master WHERE type='table' "
                       "AND name='listener_samples'").fetchone() is not None)
    check("the timestamp index exists",
          conn.execute("SELECT name FROM sqlite_master WHERE type='index' "
                       "AND name='idx_listener_samples_ts'").fetchone() is not None)

    # ---- fetch + record ---------------------------------------------------
    srv = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    endpoint = "http://127.0.0.1:%d" % port

    info = streaming.fetch_listeners(endpoint, "/live")
    check("fetch_listeners reads the count", info["ok"] and info["listeners"] == 7, str(info))
    check("...and the host peak", info["peak"] == 19, str(info))
    streaming.record_listener_sample(conn, endpoint, "/live")
    streaming.record_listener_sample(conn, endpoint, "/live")
    n = conn.execute("SELECT COUNT(*) FROM listener_samples").fetchone()[0]
    check("record_listener_sample writes one row per sample", n == 2, str(n))
    bad = streaming.fetch_listeners("http://127.0.0.1:1", "/live", timeout=0.4)
    check("an unreachable host is ok=false, not an exception",
          bad["ok"] is False and bad["listeners"] is None and bad["error"], str(bad))

    # ---- listener_stats ---------------------------------------------------
    db.set_setting(conn, streaming.K_ENDPOINT, "")
    st0 = streaming.listener_stats(conn)
    check("no stream host -> configured false and a dash, never raises",
          st0["configured"] is False and st0["ok"] is False and st0["listeners"] is None,
          str(st0))
    db.set_setting(conn, streaming.K_ENDPOINT, endpoint)
    db.set_setting(conn, streaming.K_MOUNT, "/live")
    streaming._PROBE_CACHE.clear() if hasattr(streaming, "_PROBE_CACHE") else None
    st1 = streaming.listener_stats(conn)
    check("listener_stats reports now + today's peak from the samples",
          st1["ok"] and st1["listeners"] == 7 and st1["today_peak"] == 7
          and st1["samples_today"] == 2, str(st1))
    # a higher earlier sample today raises today_peak
    today = dt.date.today()
    noon = dt.datetime.combine(today, dt.time(12, 5)).timestamp()
    now_ts = time.time()
    with conn:
        conn.execute("INSERT INTO listener_samples (ts, listeners, peak) VALUES (?,?,?)",
                     (min(noon, now_ts - 1), 23, 40))
    st2 = streaming.listener_stats(conn)
    check("today_peak is the day's highest sample", st2["today_peak"] == 23, str(st2))

    # ---- report -----------------------------------------------------------
    day = today.isoformat()
    rep = reports.run("listeners", conn, day, day)
    check("the listeners report runs", rep["id"] == "listeners" and rep["rows"], str(rep)[:200])
    check("rows are hourly with avg/peak/samples",
          all(set(("hour", "avg_listeners", "peak", "samples")) <= set(r) for r in rep["rows"]),
          str(rep["rows"])[:200])
    check("the report carries a chart",
          bool(rep["charts"]) and "<svg" in rep["charts"][0]["svg"])
    titles = [c.get("title", "") for c in rep["charts"]]
    check("the first chart is the listener TIMECHART (line, time on x)",
          len(rep["charts"]) == 2 and "over time" in titles[0]
          and "<polyline" in rep["charts"][0]["svg"]
          and "stroke=\"#2ea043\"" in rep["charts"][0]["svg"], str(titles))
    check("the hourly bar chart is still there", "by hour" in titles[1], str(titles))
    check("a single-sample series charts as a dot, not an empty svg",
          "<svg" in reports.timechart_svg([(time.time(), 3)])
          and "<circle" in reports.timechart_svg([(time.time(), 3)]))
    now = time.time()
    check("timechart drops null/negative values",
          reports.timechart_svg([(now, None), (now + 60, -1), (now + 120, 4)]) != ""
          and reports.timechart_svg([(now, None)]) == "")
    check("the catalog lists the report",
          any(c["id"] == "listeners" for c in reports.catalog()))
    check("CSV export includes the table", "Avg listeners" in reports.to_csv(rep))
    conn.close()

    # ---- route is not anonymous ------------------------------------------
    app = create_app(cfg)
    c = TestClient(app, follow_redirects=False)
    r = c.get("/api/listeners")
    check("/api/listeners is not anonymous", r.status_code in (401, 403), str(r.status_code))
    srv.shutdown()

    print("\nLISTENERS OK (%d checks)" % passed)
    return 0


def test_listeners():
    assert main() == 0


if __name__ == "__main__":
    main()
