"""Unit tests for the SoundExchange report builder — ZERO network, ZERO disk I/O
beyond a temp DB and temp CSV files.

Covers the things that would silently produce a WRONG report:
  * precache digest parity with engine_bridge (the whole join rests on it)
  * digest extraction from a precache path, and rejection of non-precache paths
  * drive-letter path variants (the same file reaching the engine as Z:\\...)
  * title-string fallback when the file is no longer in the index
  * period boundaries (inclusive start, exclusive end, mixed offsets)
  * spot/music source filtering
  * aggregation: ISRC key vs artist+title+album+label key, play counts
  * ATP is NEVER invented: blank without listener data, computed only with it
  * listener-series mean over a play window, and the uncovered-window case
  * CSV column order == 37 CFR 370.4(d)(2)(i)-(vi)

Run: python tests/test_sx_report.py
"""
import csv
import datetime as dt
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from services.core import db                                    # noqa: E402
from services.core import sx_report                             # noqa: E402
from services.core.engine_bridge import Precache                 # noqa: E402

passed = 0


def check(name, cond):
    global passed
    if not cond:
        print("FAIL:", name)
        sys.exit(1)
    passed += 1
    print("ok  :", name)


def fresh_conn():
    tmp = tempfile.mkdtemp(prefix="sf-sx-")
    dbp = os.path.join(tmp, "t.db")
    db.migrate(dbp)
    return db.connect(dbp)


def add_track(conn, path, title, artist, album, dur=200.0):
    conn.execute(
        "INSERT INTO tracks (path, title, artist, album, duration_sec, format, "
        "size, mtime, indexed_at) VALUES (?,?,?,?,?,?,?,?,?)",
        (path, title, artist, album, dur, "mp3", 1, 1.0, 1.0))
    conn.commit()


def add_play(conn, jid, ts, precache_path, title, source="show"):
    conn.execute(
        "INSERT INTO play_history (journal_id, ts, event, path, title, source) "
        "VALUES (?,?,?,?,?,?)",
        (jid, ts, "track_start", precache_path, title, source))
    conn.commit()



# ============================================================ filing format
# 37 CFR 370.4's layout: ASCII, "|" delimiter, "^" text quotes, CRLF, a fixed
# column order, and a verdict on line 1 of the warnings file.

def _cfg(**over):
    cfg = {
        "service_name": "Drop In Radio, Inc.",
        "filer_name": "",
        "contact": {"name": "Pat Doe", "street": "1 Main St",
                    "city_state_zip": "Ketchum, ID 83340",
                    "phone": "208-555-0100", "email": "pat@example.org"},
        "category": "B", "mode": "census_atp", "channel_name": "",
        "output_format": "headerless", "share_aliases": [],
        "music_drive_letter": "",
    }
    cfg.update(over)
    return cfg


def _rows():
    return [
        {"artist": "Björk", "title": "Jóga | ^live^", "isrc": "us-abc-12-34567",
         "album": "Homogenic", "label": "One Little", "plays": 3,
         "performances": 30.0, "listener_complete": True, "ath": None},
        {"artist": "", "title": "Untagged Thing", "isrc": "", "album": "",
         "label": "", "plays": 1, "performances": None,
         "listener_complete": False, "ath": None},
    ]


def _period():
    return (dt.datetime(2026, 10, 1, tzinfo=dt.timezone.utc),
            dt.datetime(2026, 10, 31, tzinfo=dt.timezone.utc))


def test_filing_filename():
    start, end = _period()
    name = sx_report.filing_filename("Example FM, Inc.", start, end)
    check("filename = letters+digits, ISO dates, .txt",
          name == "ExampleFMInc20261001-20261031.txt")
    check("filename drops accents and punctuation",
          sx_report.filing_filename("Képi & Sons, Inc.", start, end)
          .startswith("KepiSonsInc"))


def test_headerless_format():
    out = tempfile.mkdtemp(prefix="sf-sx-file-")
    path = os.path.join(out, "f.txt")
    start, end = _period()
    res = sx_report.write_filing(path, _rows(), "census_atp", _cfg(), start,
                                 end, dt.datetime(2026, 11, 6), False)
    raw = open(path, "rb").read()
    lines = raw.split(b"\r\n")
    check("headerless: no header, one record per line",
          len([l for l in lines if l]) == 2)
    check("CRLF line endings", b"\r\n" in raw and b"\n\r" not in raw)
    first = lines[0].decode("ascii")
    cells = first.split("|")
    check("eight columns in the 370.4 order", len(cells) == 8)
    check("strings are caret-wrapped, numbers are bare",
          cells[0] == "^Drop In Radio, Inc.^" and cells[1] == "^B^"
          and cells[7] == "30")
    check("ISRC normalised (hyphens stripped, upper-case)",
          cells[4] == "^USABC1234567^")
    check("accents folded to ASCII", "Bjork" in cells[2])
    check("delimiter characters inside a value become spaces",
          "^Joga live^" == cells[3])
    check("empty string is written as ^^", lines[1].decode().split("|")[2] == "^^")
    check("a row with no listener figure leaves performances blank",
          lines[1].decode().split("|")[7] == "")
    check("write_filing reports the row count", res["rows"] == 2)


def test_headered_format():
    out = tempfile.mkdtemp(prefix="sf-sx-head-")
    path = os.path.join(out, "f.txt")
    start, end = _period()
    sx_report.write_filing(path, _rows(), "census_atp",
                           _cfg(output_format="headered"), start, end,
                           dt.datetime(2026, 11, 6), True)
    lines = open(path, "rb").read().decode("ascii").split("\r\n")
    check("headered: data starts on line 15", lines[14].startswith("^"))
    check("headered: line 10 is the data-row count", lines[9] == "2")
    check("headered: line 11 is the text indicator", lines[10] == "^")
    check("headered: line 12 is the delimiter", lines[11] == "|")
    check("headered: line 13 is blank", lines[12] == "")
    check("headered: line 14 carries SoundExchange's template column names",
          lines[13] == "^NAME_OF_SERVICE^|^TRANSMISSION_CATEGORY^|"
                       "^FEATURED_ARTIST^|^SOUND_RECORDING_TITLE^|^ISRC^|"
                       "^ALBUM_TITLE^|^MARKETING_LABEL^|"
                       "^ACTUAL_TOTAL_PERFORMANCES^")
    check("headered: contact block present",
          lines[1] == "Pat Doe" and lines[5] == "pat@example.org")
    check("headered: every header line <= 255 chars",
          all(len(l) <= 255 for l in lines[:6]))


def test_ascii_and_isrc():
    check("accent folding", sx_report.clean_ascii("Björk")[0] == "Bjork")
    check("delimiter characters replaced",
          sx_report.clean_ascii("a|b^c")[0] == "a b c")
    check("non-ASCII dropped and reported",
          sx_report.clean_ascii("snow ☃ man")[1] == ["\u2603"])
    check("ISRC normalisation", sx_report.normalize_isrc(" us-abc-123456 ")[0]
          == "USABC123456")
    check("malformed ISRC warns but survives",
          sx_report.normalize_isrc("ABC")[1] is not None)


def test_sample_weeks():
    ok = sx_report.validate_weeks("2026-10-01", "2026-11-01", "2026-Q4")
    check("two valid weeks inside the quarter",
          ok[0][0].date().isoformat() == "2026-10-01"
          and (ok[0][1] - ok[0][0]).days == 7
          and (ok[1][1] - ok[1][0]).days == 7)
    try:
        sx_report.validate_weeks("2026-09-20", "2026-11-01", "2026-Q4")
        check("a week outside the quarter is refused", False)
    except ValueError as exc:
        check("a week outside the quarter is refused",
              "not wholly inside" in str(exc))
    try:
        sx_report.validate_weeks("2026-10-01", "2026-10-03", "2026-Q4")
        check("overlapping weeks are refused", False)
    except ValueError as exc:
        check("overlapping weeks are refused", "overlap" in str(exc))


def test_ath_columns():
    out = tempfile.mkdtemp(prefix="sf-sx-ath-")
    path = os.path.join(out, "f.txt")
    start = dt.datetime(2026, 10, 1, tzinfo=dt.timezone.utc)
    end = dt.datetime(2026, 12, 31, tzinfo=dt.timezone.utc)
    rows = _rows()
    for r in rows:
        r["ath"] = 1234.5
    sx_report.write_filing(path, rows, "sample_ath",
                           _cfg(mode="sample_ath", channel_name="Example FM"),
                           start, end, dt.datetime(2026, 12, 31), False)
    cells = (open(path, "rb").read().split(b"\r\n")[0]
             .decode("ascii").split("|"))
    check("sample_ath: ten columns", len(cells) == 10)
    check("sample_ath: ATH bare and repeated", cells[7] == "1234.50")
    check("sample_ath: channel name column", cells[8] == "^Example FM^")
    check("sample_ath: play frequency is the only count", cells[9] == "3")


def test_preflight_verdicts():
    rows = _rows()
    reasons = sx_report.preflight(rows, [], "census_atp", _cfg(), None, [], False)
    check("ATP without listeners is NOT READY",
          any("listener figure" in r for r in reasons))
    reasons = sx_report.preflight(rows, [], "sample_ath",
                                  _cfg(mode="sample_ath"), None, [], False)
    check("sample_ath without ATH is NOT READY",
          any("aggregate tuning hours" in r for r in reasons))
    reasons = sx_report.preflight(rows, [], "sample_ath",
                                  _cfg(service_name=""), 500, [], False)
    check("missing service name is NOT READY",
          any("service_name" in r for r in reasons))
    reasons = sx_report.preflight(rows, [], "census_atp",
                                  _cfg(output_format="headered", contact={}),
                                  None, [], True)
    check("headered without contact details is NOT READY",
          any("contact field" in r for r in reasons))
    clean = [{"artist": "A", "title": "T", "isrc": "USABC1234567", "album": "Al",
              "label": "Lb", "plays": 1, "performances": 5.0,
              "listener_complete": True, "ath": None}]
    check("a complete row is READY",
          sx_report.preflight(clean, [], "census_atp", _cfg(), None, [], False)
          == [])


def test_main_refuses_without_service_name():
    import services.core.config as core_config
    real = core_config.load_config
    try:
        core_config.load_config = lambda *a, **k: {
            "paths": {"data_dir": tempfile.mkdtemp(prefix="sf-sx-cfg-")},
            "royalty_reporting": _cfg(service_name="")}
        rc = sx_report.main(["--month", "2026-10", "--no-tags"])
        check("CLI exits 2 when no service name is configured", rc == 2)
    finally:
        core_config.load_config = real


def test_atp_written_as_whole_number():
    """A mean-listener sum is a float; the filing demands a count (370.4(d)(2)(vi))."""
    out = tempfile.mkdtemp(prefix="sf-sx-atp-")
    path = os.path.join(out, "f.txt")
    rows = [{"artist": "A", "title": "T", "isrc": "", "album": "Al",
             "label": "L", "plays": 3, "performances": 20.2,
             "listener_complete": True, "ath": None}]
    sx_report.write_filing(path, rows, "census_atp", _cfg(), *_period(),
                           dt.datetime(2026, 12, 30), False)
    cell = open(path, "rb").read().decode("ascii").rstrip("\r\n").split("|")[7]
    check("ATP is written as a whole number, never a decimal", cell == "20")
    p_csv = os.path.join(out, "r.csv")
    sx_report.write_review_csv(p_csv, rows, "census_atp", _cfg())
    rr = list(csv.DictReader(open(p_csv, encoding="utf-8-sig")))
    check("review CSV ATP is a whole number too",
          rr[0]["Actual Total Performances"] == "20")


def test_custom_range():
    start, end_excl = sx_report.custom_range("2026-12-17", "2026-12-30")
    check("custom range: starts at local midnight of the From date",
          start.date().isoformat() == "2026-12-17" and start.hour == 0
          and start.tzinfo is not None)
    check("custom range: To is INCLUSIVE (exclusive end = the next day)",
          end_excl.date().isoformat() == "2026-12-31"
          and (end_excl - start).days == 14)
    one = sx_report.custom_range("2026-12-01", "2026-12-01")
    check("custom range: one day is one full day",
          (one[1] - one[0]).days == 1)
    for bad, why in (
            (("2026-12-30", "2026-12-17"), "end before start"),
            (("17/12/2026", "2026-12-30"), "not a YYYY-MM-DD date"),
            (("2024-01-01", "2026-12-30"), "longer than 366 days")):
        try:
            sx_report.custom_range(*bad)
            check("custom range refuses: " + why, False)
        except ValueError as exc:
            check("custom range refuses: " + why, bool(str(exc)))


def test_listener_series_db():
    conn = fresh_conn()
    tz = sx_report._local_tz()
    base = dt.datetime(2026, 12, 30, 10, 0, tzinfo=tz)
    rows = [(base + dt.timedelta(seconds=60 * i), n, 0)
            for i, n in enumerate([10, 20, 30])]
    rows.append((base + dt.timedelta(days=2), 99, 0))   # outside the window
    conn.executemany("INSERT INTO listener_samples (ts, listeners, peak) "
                     "VALUES (?,?,?)",
                     [(t.timestamp(), n, p) for t, n, p in rows])
    conn.commit()
    series = sx_report.listener_series_db(conn, base - dt.timedelta(minutes=1),
                                          base + dt.timedelta(minutes=5))
    check("listener_samples: only samples inside the window are returned",
          [n for _, n in series] == [10, 20, 30])
    check("listener_samples: timestamps come back timezone-aware",
          all(ts.tzinfo is not None for ts, _ in series))
    plays = [{"start": base, "duration_sec": 120.0},
             {"start": base + dt.timedelta(hours=1), "duration_sec": 120.0}]
    missing = sx_report.apply_listeners(plays, series)
    check("listener_samples: a covered play gets the mean of its window",
          plays[0]["listeners"] == 15.0)
    check("listener_samples: a play with no samples stays unknown",
          plays[1]["listeners"] is None and missing == 1)
    check("listener_samples: an empty table gives an empty series",
          sx_report.listener_series_db(fresh_conn(), base,
                                       base + dt.timedelta(days=1)) == [])


def main():

    # -- digest parity with the engine's own function -----------------------
    src = r"Z:\John\New PSAs\spot.mp3"
    p = Precache("C:\\tmp\\precache")
    check("digest matches Precache.cache_path_for",
          sx_report.precache_digest(src) ==
          os.path.basename(p.cache_path_for(src)).split(".")[0])

    check("digest_from_precache_path extracts",
          sx_report.digest_from_precache_path(
              "C:\\SF\\precache\\21f14d911e6855d3.m4a") == "21f14d911e6855d3")
    check("digest_from_precache_path rejects the sine tone",
          sx_report.digest_from_precache_path("av://lavfi:sine=frequency=440") is None)
    check("digest_from_precache_path rejects a non-precache file",
          sx_report.digest_from_precache_path("C:\\SF\\logs\\x.log") is None)

    # -- drive-letter variants ---------------------------------------------
    # the share root(s) and the drive letter now come from config, not from a
    # hard-coded "Z:" — this checks the mapping itself
    variants = sx_report._path_variants(
        "//NAS/music/Library\\Artist\\Album\\01 - Song.mp3",
        ["\\\\NAS\\music"], "Z:")
    check("path variants include the Z: form",
          "Z:\\Library\\Artist\\Album\\01 - Song.mp3" in variants)
    check("path variants always include the stored form",
          "//NAS/music/Library\\Artist\\Album\\01 - Song.mp3" in variants)

    # -- period collection / join / fallback --------------------------------
    conn = fresh_conn()
    lib = "//NAS/music/Library\\Artist\\Album\\01 - Song.mp3"
    add_track(conn, lib, "Song", "Artist", "Album", 201.0)
    cached = "C:\\SF\\precache\\" + sx_report.precache_digest(lib) + ".mp3"
    add_play(conn, "1-1", "2026-09-01T10:00:00.000-06:00", cached,
             "Artist - Song")
    # same file, but the feeder handed the engine the drive-letter form
    zform = "Z:\\Library\\Artist\\Album\\01 - Song.mp3"
    add_play(conn, "1-2", "2026-09-01T10:05:00.000-06:00",
             "C:\\SF\\precache\\" + sx_report.precache_digest(zform) + ".mp3",
             "Artist - Song")
    # a file no longer in the index — must fall back to the title string
    add_play(conn, "1-3", "2026-09-01T10:10:00.000-06:00",
             "C:\\SF\\precache\\" + "f" * 16 + ".mp3", "Other Band - Lost Song")
    # a title with no separator — nothing is silently dropped
    add_play(conn, "1-4", "2026-09-01T10:15:00.000-06:00",
             "C:\\SF\\precache\\" + "e" * 16 + ".mp3", "Station ID")
    # a spot, which must never enter the report
    add_play(conn, "1-5", "2026-09-01T10:20:00.000-06:00", cached,
             "Underwriter Spot", source="spot")
    # outside the window (exclusive end) and before start
    add_play(conn, "1-6", "2026-09-02T00:00:00.000-06:00", cached,
             "Artist - Song")
    add_play(conn, "1-7", "2026-08-31T23:59:59.000-06:00", cached,
             "Artist - Song")

    tz = dt.timezone(dt.timedelta(hours=-6))
    start = dt.datetime(2026, 9, 1, tzinfo=tz)
    end = dt.datetime(2026, 9, 2, tzinfo=tz)
    idx = sx_report.build_precache_index(conn, ["//NAS/music/Library"], "Z:")
    plays = sx_report.collect_period(conn, start, end, index=idx)

    check("period is start-inclusive / end-exclusive", len(plays) == 4)
    check("spot excluded", all(p["source"] != "spot" for p in plays))
    check("index join fills album + duration",
          plays[0]["album"] == "Album" and plays[0]["duration_sec"] == 201.0)
    check("drive-letter form also resolves to the indexed track",
          plays[1]["resolve"] == "indexed" and plays[1]["album"] == "Album")
    check("unindexed file falls back to the title string",
          plays[2]["resolve"] == "unmatched" and plays[2]["artist"] == "Other Band"
          and plays[2]["title"] == "Lost Song")
    check("title without a separator keeps the whole string and no artist",
          plays[3]["title"] == "Station ID" and plays[3]["artist"] == "")

    # -- aggregation: no ATP without listeners -----------------------------
    rows = sx_report.aggregate(plays)
    by_title = {r["Sound Recording Title"]: r for r in rows}
    check("duplicate performances group into one row", len(rows) == 3)
    check("ATPs left BLANK when no listener data (never play count)",
          by_title["Song"]["Actual Total Performances"] == "")
    check("play count kept separately for the audit", by_title["Song"]["_plays"] == 2)

    # -- aggregation: ISRC is the identity when present --------------------
    plays[0]["isrc"] = "USABC1234567"
    plays[1]["isrc"] = "USABC1234567"
    plays[2]["isrc"] = "USZZZ7654321"
    rows = sx_report.aggregate(plays)
    check("ISRC present => reported in the ISRC column",
          any(r["ISRC"] == "USABC1234567" for r in rows))

    # -- listener join ------------------------------------------------------
    series = [(dt.datetime(2026, 9, 1, 10, 0, 5, tzinfo=tz), 4),
              (dt.datetime(2026, 9, 1, 10, 1, 0, tzinfo=tz), 6),
              (dt.datetime(2026, 9, 1, 10, 6, 0, tzinfo=tz), 10)]
    missing = sx_report.apply_listeners(plays, series)
    check("plays outside the listener series are counted as missing",
          missing == len(plays) - 2)
    check("mean listeners over the window is used",
          plays[0]["listeners"] == 5.0)
    rows = sx_report.aggregate(plays)
    grouped = [r for r in rows if r["ISRC"] == "USABC1234567"][0]
    check("ATP computed as sum of listener counts when data exists",
          grouped["Actual Total Performances"] == 15)  # 5 (10:00) + 10 (10:05)

    # -- CSV contract -------------------------------------------------------
    out = tempfile.mkdtemp(prefix="sf-sx-out-")
    p_rep = os.path.join(out, "report.csv")
    p_log = os.path.join(out, "log.csv")
    sx_report.write_sx_report(rows, p_rep)
    sx_report.write_tracklog(plays, p_log)
    with open(p_rep, encoding="utf-8") as fh:
        header = fh.readline().strip()
    check("report header is the 370.4(d)(2) column order",
          header == ",".join(sx_report.SX_COLUMNS))
    with open(p_log, encoding="utf-8") as fh:
        log_header = fh.readline().strip()
    check("track log carries the audit columns",
          log_header.startswith("start_local,start_utc,artist,title"))

    test_filing_filename()
    test_headerless_format()
    test_headered_format()
    test_ascii_and_isrc()
    test_sample_weeks()
    test_ath_columns()
    test_preflight_verdicts()
    test_main_refuses_without_service_name()
    test_custom_range()
    test_listener_series_db()
    test_atp_written_as_whole_number()

    print(f"\nPASS {passed} checks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
