"""P2 engine bridge end-to-end: real P1 (silent audio) + real feeder.

Covers: precache manifest contract, duration-target feeding with playlist
wrap, queue_version 409 re-sync, eviction after airplay, journal ingestion
with dedupe, and the web API surface.

Run: python tests/test_engine_bridge.py   (~30s)
"""
import json
import math
import os
import shutil
import struct
import sys
import tempfile
import time
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from fastapi.testclient import TestClient                     # noqa: E402

from services.core import db, playlists as pl, schedule as sched  # noqa: E402
from services.core.app import create_app                      # noqa: E402
from services.core.engine_bridge import (                     # noqa: E402
    EngineClient, Feeder, Precache, ingest_journal)
from services.engine.control import ControlServer             # noqa: E402
from services.engine.supervisor import EngineSupervisor       # noqa: E402
from services.worker.indexer import scan                      # noqa: E402

MPV = os.path.join(ROOT, "bin", "mpv.exe")
passed = 0


def check(name, cond):
    global passed
    if not cond:
        print("FAIL:", name)
        sys.exit(1)
    passed += 1
    print("ok  :", name)


def make_wav(path, seconds=3.0, freq=440):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"".join(
            struct.pack("<h", int(9000 * math.sin(2 * math.pi * freq * i / 8000)))
            for i in range(int(8000 * seconds))))


def wait_for(pred, timeout, what):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if pred():
            return True
        time.sleep(0.2)
    print("TIMEOUT waiting for:", what)
    return False


def main():
    td = tempfile.mkdtemp(prefix="sf-bridge-")
    nas = os.path.join(td, "nas")
    os.makedirs(nas)
    tracks = []
    for i in range(4):
        p = os.path.join(nas, f"song{i}.wav")
        make_wav(p, 3.0, 300 + 80 * i)
        tracks.append(p)
    emdir = os.path.join(td, "emergency")
    os.makedirs(emdir)
    make_wav(os.path.join(emdir, "filler.wav"), 1.5, 880)
    precache_dir = os.path.join(td, "precache")

    db_path = os.path.join(td, "core.db")
    db.migrate(db_path)
    conn = db.connect(db_path)
    scan(conn, nas)  # durations into tracks table
    pid = pl.create_playlist(conn, "Main Rotation")
    for i, p in enumerate(tracks):
        pl.add_item(conn, pid, "file", p, f"Song {i}")

    journal_path = os.path.join(td, "play_journal.jsonl")
    sup = EngineSupervisor({
        "mpv_path": MPV,
        "pipe_name": "sf-bridge-" + str(os.getpid()),
        "state_path": os.path.join(td, "queue_state.json"),
        "journal_path": journal_path,
        "heartbeat_path": os.path.join(td, "heartbeat.txt"),
        "emergency_dir": emdir,
        "extra_mpv_args": ["--ao=null"],
        "watchdog_interval": 0.5,
    })
    sup.start()
    ctl = ControlServer(sup, "127.0.0.1", 0)
    ctl.start()
    base = f"http://127.0.0.1:{ctl.port}"

    try:
        # ---- precache unit behavior
        pc = Precache(precache_dir)
        cached = pc.ensure(tracks[0])
        check("precache copies into cache dir",
              cached and os.path.dirname(cached) == precache_dir
              and os.path.getsize(cached) == os.path.getsize(tracks[0]))
        check("precache is idempotent", pc.ensure(tracks[0]) == cached)
        manifest = json.load(open(os.path.join(precache_dir,
                                               "manifest.json")))
        check("manifest lists the file", cached in manifest["files"])
        check("unreadable source -> None",
              pc.ensure(os.path.join(nas, "ghost.wav")) is None)
        check("no .part litter", not [n for n in os.listdir(precache_dir)
                                      if n.endswith(".part")])
        # eviction grace age (feeder hardening §2e): a freshly-cached file
        # survives an eviction pass for min_age_sec even if not in keep —
        # closes the window between a feeder snapshot and this call
        pc.evict_except(set())
        check("fresh cache survives an eviction pass (grace age)",
              os.path.exists(cached))
        pc.evict_except(set(), min_age_sec=0)
        check("evict clears file + manifest",
              not os.path.exists(cached)
              and json.load(open(os.path.join(
                  precache_dir, "manifest.json")))["files"] == {})

        # ---- feeder: activate replaces P1's queue with cached copies
        cfg = {"precache_target_minutes": 0.15,  # ~9s => ~3 tracks pending
               "db_path": db_path}
        engine = EngineClient(base)
        feeder = Feeder(cfg, engine, pc)
        ok, why = feeder.activate(conn, pid)
        check("activate feeds engine", ok)
        st = engine.status()
        check("queue populated", st["queue_len"] >= 2)
        check("playback starts from cache", wait_for(
            lambda: (engine.status()["now_playing"] or "").startswith(
                precache_dir), 10, "cache playback"))

        # ---- wrap: keep ticking while tracks burn down; cursor wraps past 4
        fed_more = False
        for _ in range(40):  # ~20s of 3s tracks
            ok, why = feeder.tick(conn)
            if why.startswith("fed"):
                fed_more = True
            time.sleep(0.5)
            if engine.status()["current_index"] >= 4:
                break
        check("feeder keeps topping up (wraps playlist)",
              fed_more and engine.status()["current_index"] >= 4)
        check("feeder stays on air (not emergency)",
              engine.status()["emergency_mode"] is False)

        # ---- eviction after airplay
        manifest = json.load(open(os.path.join(precache_dir,
                                               "manifest.json")))
        check("played files evicted (cache stays bounded)",
              len(manifest["files"]) <= 5)

        # ---- 409 re-sync: bump the version behind the feeder's back
        code, _ = engine.queue({"op": "append",
                                "queue_version":
                                    engine.status()["queue_version"] + 1,
                                "entries": []})
        check("outside mutation accepted", code == 202)
        ok, why = feeder.tick(conn)
        check("feeder survives version race (re-sync)", ok)

        # ---- journal ingestion with dedupe
        n1 = ingest_journal(conn, journal_path)
        check("journal events ingested", n1 > 0)
        n2 = ingest_journal(conn, journal_path)
        check("re-ingest is a no-op (dedupe)", n2 == 0)
        rows = conn.execute("SELECT COUNT(*) FROM play_history "
                            "WHERE event = 'track_start'").fetchone()[0]
        check("track_start rows recorded", rows >= 3)

        # ---- web API surface (feeder loop disabled; manual control)
        webtd = tempfile.mkdtemp(prefix="sf-bridge-web-")
        webcfg = {"station_name": "TestFM",
                  "db_path": db_path,
                  "secret_path": os.path.join(webtd, "secret.key"),
                  "precache_dir": precache_dir,
                  "engine_url": base,
                  "journal_path": journal_path,
                  "precache_target_minutes": 0.15,
                  "feeder_enabled": False}
        app = create_app(webcfg)
        client = TestClient(app, follow_redirects=False)
        client.post("/login", data={"username": "nobody", "password": "x"})
        check("engine API needs auth",
              client.get("/api/engine/status").status_code == 401)
        # user exists? DB was fresh-made by this test without users
        client.post("/setup", data={"username": "boss",
                                    "password": "longenough",
                                    "password2": "longenough"})
        r = client.get("/api/engine/status")
        check("engine status proxied",
              r.status_code == 200 and r.json()["engine_online"]
              and "queue_version" in r.json())
        r = client.post("/api/engine/op", json={"op": "pause"})
        check("pause via web API", r.status_code == 200)
        check("engine actually paused", wait_for(
            lambda: engine.status()["paused"], 5, "paused"))
        client.post("/api/engine/op", json={"op": "resume"})
        check("bad op rejected",
              client.post("/api/engine/op",
                          json={"op": "rm -rf"}).status_code == 400)
        r = client.post(f"/api/playlists/{pid}/activate")
        check("activate via web API", r.status_code == 200)
        r = client.post("/api/engine/play_next",
                        json={"path": tracks[3], "title": "Cued!"})
        check("play-next cue accepted", r.status_code == 200)
        r = client.get("/api/queue")
        check("cued track heads the queue view",
              r.json()["pending"] and
              r.json()["pending"][0]["title"] == "Cued!")
        rot_ins = client.get("/api/rotation").json()["items"]
        cued = [it for it in rot_ins if it.get("item_type") == "insert"]
        check("cued track shows in the on-air list as an insert",
              any(it["title"] == "Cued!" and it["kind"] == "cued"
                  for it in cued))
        check("play-next rejects unreadable file",
              client.post("/api/engine/play_next",
                          json={"path": tracks[3] + ".nope"})
              .status_code == 400)

        # ---- interactive queue edits: reorder / remove / cue / play-now.
        # Pause first so a real 3s track boundary can't shuffle the queue
        # out from under the deterministic assertions.
        client.post("/api/engine/op", json={"op": "pause"})
        wait_for(lambda: engine.status()["paused"], 5, "paused for edits")
        pend = client.get("/api/queue").json()["pending"]
        check("queue view exposes ids",
              len(pend) >= 3 and all(e.get("id") for e in pend))
        ids = [e["id"] for e in pend]

        client.post("/api/queue/reorder", json={"order": list(reversed(ids))})
        check("reorder rewrites pending order",
              [e["id"] for e in client.get("/api/queue").json()["pending"]]
              == list(reversed(ids)))

        victim = list(reversed(ids))[-1]
        client.post("/api/queue/remove", json={"id": victim})
        after = [e["id"] for e in client.get("/api/queue").json()["pending"]]
        check("remove drops just that item",
              victim not in after and len(after) == len(ids) - 1)

        client.post("/api/queue/cue_next", json={"id": after[-1]})
        check("cue_next jumps item to the front",
              client.get("/api/queue").json()["pending"][0]["id"] == after[-1])

        check("reorder rejects non-list order",
              client.post("/api/queue/reorder",
                          json={"order": "nope"}).status_code == 400)
        check("remove requires an id",
              client.post("/api/queue/remove", json={}).status_code == 400)

        target = client.get("/api/queue").json()["pending"][-1]
        client.post("/api/engine/op", json={"op": "resume"})
        r = client.post("/api/queue/play_now", json={"id": target["id"]})
        check("play_now accepted", r.status_code == 200)
        check("play_now cuts straight to the chosen track", wait_for(
              lambda: engine.status().get("now_title") == target["title"],
              10, "play_now cut"))

        check("activate 404 for unknown playlist",
              client.post("/api/playlists/9999/activate").status_code == 404)

        # ---- scheduled/cued shows interrupt the rotation, then hand back
        feeder_app = app.state.feeder
        conn2 = db.connect(db_path)
        show_track = os.path.join(nas, "show_only.wav")  # distinct from base
        make_wav(show_track, 3.0, 210)
        show_pid = pl.create_playlist(conn, "Syndicated Show")
        pl.add_item(conn, show_pid, "file", show_track, "SHOW SEGMENT")
        client.post(f"/api/playlists/{pid}/activate")  # known base rotation
        check("base rotation on air", wait_for(
              lambda: engine.status().get("now_source") == "playlist", 10,
              "base on air"))

        # schedule API: add a manual cue, list it, reject junk, remove
        sid = client.post("/api/schedule",
                          json={"playlist_id": show_pid}).json()["id"]
        sc = client.get("/api/schedule").json()
        check("schedule lists base + the cued show",
              sc["base"]["id"] == pid
              and any(u["id"] == sid for u in sc["upcoming"]))
        check("schedule rejects unknown playlist",
              client.post("/api/schedule",
                          json={"playlist_id": 99999}).status_code == 404)
        gone = client.post("/api/schedule",
                           json={"playlist_id": show_pid}).json()["id"]
        client.delete(f"/api/schedule/{gone}")
        check("schedule remove drops the entry",
              not any(u["id"] == gone
                      for u in client.get("/api/schedule").json()["upcoming"]))

        # manual "Start now": the show takes over at the boundary
        check("start_now accepted",
              client.post(f"/api/schedule/{sid}/start_now").status_code == 200)
        check("cued show goes on air", wait_for(
              lambda: engine.status().get("now_title") == "SHOW SEGMENT", 15,
              "show on air"))
        check("panel shows the current show",
              (client.get("/api/schedule").json()["current_show"] or {})
              .get("name") == "Syndicated Show")
        rot_show = client.get("/api/rotation").json()
        check("on-air list follows the show playlist",
              rot_show["is_show"] is True
              and rot_show["playlist"]["name"] == "Syndicated Show")
        check("a show is not double-started",
              client.post(f"/api/schedule/{sid}/start_now").status_code == 409)

        # after the one segment airs, hand back to the rotation (drive ticks
        # since the background feeder loop is disabled in this test)
        back = False
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            feeder_app.tick(conn2)
            s = engine.status()
            if (s.get("now_source") == "playlist"
                    and s.get("now_title") != "SHOW SEGMENT"):
                back = True
                break
            time.sleep(0.3)
        check("returns to the rotation after the show", back)
        cleared = False
        for _ in range(6):  # finalize needs a tick that starts on the base song
            feeder_app.tick(conn2)
            if client.get("/api/schedule").json()["current_show"] is None:
                cleared = True
                break
            time.sleep(0.3)
        check("current show clears once it has aired", cleared)

        # scheduled (by clock): a past start time fires on the next tick
        sid2 = client.post("/api/schedule",
                           json={"playlist_id": show_pid,
                                 "start_at": sched.now_local()}).json()["id"]
        feeder_app.tick(conn2)
        check("a due scheduled show fires by time",
              (client.get("/api/schedule").json()["current_show"] or {})
              .get("name") == "Syndicated Show")

        # a LATER scheduled show takes over even while another show is on air
        show_b = pl.create_playlist(conn, "Show B")
        pl.add_item(conn, show_b, "file", show_track, "SHOW B SEG")
        client.post("/api/schedule", json={"playlist_id": show_b,
                                           "start_at": sched.now_local()})
        feeder_app.tick(conn2)
        check("scheduled show takes over a running show",
              (client.get("/api/schedule").json()["current_show"] or {})
              .get("name") == "Show B")

        # operator can stop the show and return to the rotation
        check("stop_show accepted",
              client.post("/api/schedule/stop_show").status_code == 200)
        check("stop_show returns to the rotation",
              client.get("/api/schedule").json()["current_show"] is None)
        check("stop_show with no show -> 409",
              client.post("/api/schedule/stop_show").status_code == 409)

        # Cue next (graceful) also puts a waiting show on air
        show_c = pl.create_playlist(conn, "Show C")
        pl.add_item(conn, show_c, "file", show_track, "SHOW C SEG")
        scid = client.post("/api/schedule",
                           json={"playlist_id": show_c}).json()["id"]
        check("cue_next accepted",
              client.post(f"/api/schedule/{scid}/cue_next").status_code == 200)
        check("cue_next puts the show on air",
              (client.get("/api/schedule").json()["current_show"] or {})
              .get("name") == "Show C")
        client.post("/api/schedule/stop_show")

        # a single audio FILE can be scheduled as a show (no playlist needed)
        sfile = client.post("/api/schedule", json={
            "source_kind": "file", "source_path": show_track}).json()["id"]
        check("file show listed by its name",
              any(u["id"] == sfile and u["source_kind"] == "file"
                  for u in client.get("/api/schedule").json()["upcoming"]))
        check("file show starts",
              client.post(f"/api/schedule/{sfile}/start_now").status_code == 200)
        check("file show goes on air", wait_for(
              lambda: engine.status().get("now_source") == "show", 15, "file show"))
        client.post("/api/schedule/stop_show")
        check("schedule rejects a missing file", client.post(
              "/api/schedule", json={"source_kind": "file",
              "source_path": show_track + ".nope"}).status_code == 400)

        # a ZaraRadio .lst can be scheduled as a show (parsed live)
        lst_path = os.path.join(td, "myshow.lst")
        with open(lst_path, "w", encoding="utf-8") as f:
            f.write("1\n180000\t" + show_track + "\n")
        slst = client.post("/api/schedule", json={
            "source_kind": "lst", "source_path": lst_path}).json()["id"]
        check("lst show starts",
              client.post(f"/api/schedule/{slst}/start_now").status_code == 200)
        check("lst show goes on air", wait_for(
              lambda: engine.status().get("now_source") == "show", 15, "lst show"))
        client.post("/api/schedule/stop_show")

        # a whole FOLDER of segments can be scheduled as a show (plays all its
        # audio files in filename order — e.g. Floydian Slip)
        showdir = os.path.join(td, "segments")
        os.makedirs(showdir, exist_ok=True)
        shutil.copy(show_track, os.path.join(showdir, "01 seg.mp3"))
        shutil.copy(show_track, os.path.join(showdir, "02 seg.mp3"))
        sfold = client.post("/api/schedule", json={
            "source_kind": "folder", "source_path": showdir}).json()["id"]
        check("folder show listed by its name",
              any(u["id"] == sfold and u["source_kind"] == "folder"
                  for u in client.get("/api/schedule").json()["upcoming"]))
        check("folder show starts",
              client.post(f"/api/schedule/{sfold}/start_now").status_code == 200)
        check("folder show goes on air", wait_for(
              lambda: engine.status().get("now_source") == "show", 15,
              "folder show"))
        client.post("/api/schedule/stop_show")
        check("schedule rejects a missing folder", client.post(
              "/api/schedule", json={"source_kind": "folder",
              "source_path": showdir + "-nope"}).status_code == 400)

        # a show on air is EDITABLE live: reorder / remove its items (the same
        # /api/rotation endpoints, now show-aware; edits are this-airing-only)
        os.makedirs(os.path.join(td, "editshow"), exist_ok=True)
        elst = os.path.join(td, "edit.lst")
        with open(elst, "w", encoding="utf-8") as f:
            for i in range(3):
                p = os.path.join(td, "editshow", f"{i}.mp3")
                shutil.copy(show_track, p)
                f.write("180000\t" + p + "\n")
        esid = client.post("/api/schedule", json={
            "source_kind": "lst", "source_path": elst}).json()["id"]
        client.post(f"/api/schedule/{esid}/start_now")
        check("edit-show goes on air", wait_for(
              lambda: engine.status().get("now_source") == "show", 15, "editshow"))

        def show_ids():
            return [it["id"] for it in client.get("/api/rotation").json()["items"]
                    if it["item_type"] != "insert"]
        ids = show_ids()
        check("show lists its items", len(ids) == 3)
        swapped = [ids[0], ids[2], ids[1]]              # reorder the upcoming two
        check("show reorder accepted (live)", client.post(
              "/api/rotation/reorder", json={"item_ids": swapped}
              ).status_code == 200)
        check("show order changed", show_ids() == swapped)
        check("show remove accepted (live)", client.post(
              "/api/rotation/remove", json={"item_id": ids[2]}).status_code == 200)
        after = show_ids()
        check("show item removed (this airing)",
              len(after) == 2 and ids[2] not in after)
        check("reorder rejects a stale show id set", client.post(
              "/api/rotation/reorder", json={"item_ids": ["l0", "l9", "l8"]}
              ).status_code == 409)
        client.post("/api/schedule/stop_show")

        # a recurring daily spot with a stop date is accepted
        dspot = client.post("/api/spots", json={
            "trigger": "daily", "folder_key": "dir_station_ids",
            "time_of_day": "06:00", "end_date": "2026-08-31"}).json()["id"]
        check("daily spot shows its stop date",
              any(r["id"] == dspot and r["end_date"] == "2026-08-31"
                  for r in client.get("/api/spots").json()["rules"]))
        check("spot rejects a bad stop date", client.post("/api/spots", json={
              "trigger": "daily", "folder_key": "dir_ads",
              "time_of_day": "06:00", "end_date": "nope"}).status_code == 400)

        # on-air marker resolves by engine id, and FALLS BACK to the cached
        # file path when the id P1 reports isn't in the feeder's tracked list
        # (shows get re-fed across batches with fresh ids; path is stable)
        fake_st = {"fed": [
            {"id": "eng-A", "path": "C:/cache/x.mp3", "pl_item_id": "l3"},
            {"id": "eng-B", "path": "C:/cache/y.mp3", "pl_item_id": "l4"}]}
        check("now-marker resolves by id",
              feeder._now_item_id(fake_st, "eng-B", None) == "l4")
        check("now-marker falls back to path when id is stale",
              feeder._now_item_id(fake_st, "GONE", "C:/cache/x.mp3") == "l3")
        # P1 reports backslash paths; the feeder stores forward slashes — the
        # match must survive that (this is what actually broke the highlight)
        check("now-marker path match ignores slash direction",
              feeder._now_item_id(fake_st, "GONE", "C:\\cache\\x.mp3") == "l3")
        check("now-marker is None when neither id nor path matches",
              feeder._now_item_id(fake_st, "GONE", "C:/cache/none.mp3") is None)

        # a spot rule can target a single FILE instead of a folder
        fspot = client.post("/api/spots", json={
            "trigger": "manual", "file_path": show_track}).json()["id"]
        check("file spot listed",
              any(r["id"] == fspot and r["file_path"]
                  for r in client.get("/api/spots").json()["rules"]))
        check("file spot play_now accepted",
              client.post(f"/api/spots/{fspot}/play_now").status_code == 200)

        # a spot rule can target a browsed FOLDER, rotate or random
        rot = client.post("/api/spots", json={
            "trigger": "manual", "folder_path": showdir,
            "pick_mode": "rotate"}).json()["id"]
        check("folder spot stores the path + mode",
              any(r["id"] == rot and r["folder_path"] == showdir
                  and r["pick_mode"] == "rotate"
                  for r in client.get("/api/spots").json()["rules"]))
        check("folder spot (rotate) play_now airs a file",
              client.post(f"/api/spots/{rot}/play_now").status_code == 200)
        rnd = client.post("/api/spots", json={
            "trigger": "manual", "folder_path": showdir,
            "pick_mode": "random"}).json()["id"]
        check("folder spot (random) play_now airs a file",
              client.post(f"/api/spots/{rnd}/play_now").status_code == 200)
        check("folder spot rejects a missing folder", client.post(
              "/api/spots", json={"trigger": "manual",
              "folder_path": showdir + "-nope"}).status_code == 400)
        conn2.close()

        # ---- "Stop after current song": hold at the next boundary, then go.
        # Fresh rotation first so there's a full queue to advance through.
        client.post(f"/api/playlists/{pid}/activate")
        check("on air for stop-after", wait_for(
              lambda: engine.status().get("now_source") == "playlist"
              and not engine.status().get("paused"), 10, "on air"))
        check("stop_after accepted", client.post(
              "/api/engine/op", json={"op": "stop_after"}).status_code == 200)
        check("stop_after arms", wait_for(
              lambda: engine.status().get("stop_after_current"), 4, "armed"))
        check("goes off air after the current song", wait_for(
              lambda: engine.status().get("paused")
              and not engine.status().get("stop_after_current"), 12, "stopped"))
        client.post("/api/engine/op", json={"op": "resume"})
        check("go on air resumes playback", wait_for(
              lambda: not engine.status().get("paused"), 5, "resumed"))
        check("bad op still rejected",
              client.post("/api/engine/op",
                          json={"op": "nope"}).status_code == 400)

        # ---- spots: a rule drops a station ID in after the current song
        conn3 = db.connect(db_path)
        spot_dir = os.path.join(td, "station_ids")
        os.makedirs(spot_dir)
        make_wav(os.path.join(spot_dir, "id1.wav"), 1.5, 700)
        make_wav(os.path.join(spot_dir, "id2.wav"), 1.5, 950)
        client.post(f"/api/playlists/{pid}/activate")  # healthy queue to resume
        wait_for(lambda: engine.status().get("now_source") == "playlist", 10, "base")
        check("spot folder not ready before it is set",
              not any(f["ready"] for f in client.get("/api/spots/folders").json()
                      if f["key"] == "dir_station_ids"))
        client.post("/api/settings/dirs",
                    json={"key": "dir_station_ids", "path": spot_dir})
        check("spot folder shows ready once set",
              any(f["key"] == "dir_station_ids" and f["ready"]
                  for f in client.get("/api/spots/folders").json()))
        rid = client.post("/api/spots",
                          json={"folder_key": "dir_station_ids",
                                "trigger": "manual"}).json()["id"]
        check("spot rule listed",
              any(r["id"] == rid
                  for r in client.get("/api/spots").json()["rules"]))
        check("spot play_now accepted",
              client.post(f"/api/spots/{rid}/play_now").status_code == 200)
        # spots are short (1.5s), so assert against the play journal (the
        # reliable as-aired record) rather than catching a transient status
        from services.engine.journal import read_events as _re

        def spot_aired():
            return any(e.get("event") == "track_start"
                       and e.get("source") == "spot" for e in _re(journal_path))
        check("station ID airs at the next boundary",
              wait_for(spot_aired, 15, "spot air"))
        check("rotation resumes after the spot", wait_for(
              lambda: engine.status().get("now_source") == "playlist", 15,
              "resume after spot"))
        # the feeder auto-fires a due rule (a 'once' with a past time) and
        # disables it afterward
        oid = client.post("/api/spots",
                          json={"folder_key": "dir_station_ids",
                                "trigger": "once",
                                "start_at": "2020-01-01T00:00"}).json()["id"]
        feeder_app.fire_due_spots(conn3)
        rules = {r["id"]: r for r in client.get("/api/spots").json()["rules"]}
        check("feeder fired the due spot (now disabled)",
              rules[oid]["enabled"] is False)
        check("spot add rejects unknown folder key",
              client.post("/api/spots",
                          json={"folder_key": "dir_evil",
                                "trigger": "manual"}).status_code == 400)
        check("spot add rejects bad clock minutes",
              client.post("/api/spots",
                          json={"folder_key": "dir_ads", "trigger": "clock",
                                "clock_minutes": "nope"}).status_code == 400)

        # ---- the rotation playlist shown in full, editable, with now-marker
        client.post(f"/api/playlists/{pid}/activate")
        check("rotation on air", wait_for(
              lambda: engine.status().get("now_source") == "playlist", 10,
              "rot on air"))
        rot = client.get("/api/rotation").json()
        item_ids = [it["id"] for it in rot["items"]]
        check("rotation returns the whole playlist",
              rot["playlist"]["id"] == pid and len(item_ids) == 4)
        check("rotation marks the on-air item", wait_for(
              lambda: client.get("/api/rotation").json()["now_item_id"]
              in set(item_ids), 8, "now-marker"))
        # Now Playing carries per-song fields (read from the cached file;
        # these test wavs have no tags, so now_song is the filename title)
        check("now playing exposes song metadata fields", wait_for(
              lambda: bool(client.get("/api/queue").json().get("now_song")),
              8, "now_song"))
        # Now Playing card: playlist name + songs/time left (the feeder
        # backfills each item's real length from its cached copy)
        tm = client.get("/api/rotation").json()["timing"]
        check("rotation timing: song count + time left after the on-air song",
              tm["count"] == 4 and tm["songs_after_now"] is not None
              and tm["left_after_now_sec"] is not None)
        check("rotation items carry lengths learned while feeding", any(
              it["duration"] for it in
              client.get("/api/rotation").json()["items"]))
        check("playlist stats see those lengths",
              client.get(f"/api/playlists/{pid}/stats").json()["total_sec"] > 0)
        up = client.get("/api/schedule").json()["upcoming"]
        check("schedule entries carry next_at / next_label",
              all("next_at" in u and "next_label" in u for u in up))

        # reorder: reverse -> saved to the playlist AND re-synced on air
        r = client.post("/api/rotation/reorder",
                        json={"item_ids": list(reversed(item_ids))})
        check("rotation reorder accepted", r.status_code == 200)
        check("reorder is saved to the playlist permanently",
              [i["id"] for i in pl.get_items(conn, pid)] == list(reversed(item_ids)))
        check("still on air after reorder (re-synced, not dead)",
              engine.status().get("now_playing")
              and not engine.status().get("emergency_mode"))

        # shuffle (the On-Air Playlist card's Shuffle button): a random order,
        # saved to the playlist permanently and re-synced on air
        before_shuffle = [i["id"] for i in pl.get_items(conn, pid)]
        r = client.post("/api/rotation/shuffle")
        check("rotation shuffle accepted", r.status_code == 200)
        sh_ids = r.json()["item_ids"]
        check("rotation shuffle keeps every item (permutation)",
              sorted(sh_ids) == sorted(before_shuffle))
        check("rotation shuffle is saved to the playlist permanently",
              [i["id"] for i in pl.get_items(conn, pid)] == sh_ids)
        check("still on air after shuffle (re-synced, not dead)",
              engine.status().get("now_playing")
              and not engine.status().get("emergency_mode"))
        # the response tells the page WHEN, and the poll carries it back, so the
        # badge survives a reload instead of only the instant of the click
        check("rotation shuffle reports when it happened",
              bool(r.json().get("shuffled_at")))
        check("rotation payload carries the shuffled state",
              client.get("/api/rotation").json()["playlist"].get("shuffled_at"))
        check("rotation shuffle offers the original order back",
              r.json().get("original_available") is True
              and client.get("/api/rotation").json()["playlist"].get(
                  "original_available") is True)
        # a shuffled order has no "already played" part: every other song is
        # still ahead before anything repeats (John, 2026-12-29)
        check("shuffled rotation counts the wrapped songs as still to come",
              client.get("/api/rotation").json()["timing"]["songs_after_now"]
              == 3)
        # "Original Running Order": put the pre-shuffle order back on air
        r = client.post("/api/rotation/original")
        check("rotation restore-original accepted", r.status_code == 200)
        check("rotation restore-original puts the pre-shuffle order back",
              r.json()["item_ids"] == before_shuffle
              and [i["id"] for i in pl.get_items(conn, pid)] == before_shuffle)
        check("rotation restore-original clears the shuffled state",
              r.json()["shuffled_at"] is None
              and not client.get("/api/rotation").json()["playlist"].get(
                  "shuffled_at"))
        check("still on air after restore-original (re-synced, not dead)",
              engine.status().get("now_playing")
              and not engine.status().get("emergency_mode"))
        check("rotation restore-original with nothing saved -> 409",
              client.post("/api/rotation/original").status_code == 409)

        # remove a song that isn't the one playing -> saved + re-synced
        now_item = client.get("/api/rotation").json()["now_item_id"]
        victim = next(i for i in item_ids if i != now_item)
        check("rotation remove accepted",
              client.post("/api/rotation/remove",
                          json={"item_id": victim}).status_code == 200)
        check("remove is saved to the playlist permanently",
              victim not in {i["id"] for i in pl.get_items(conn, pid)})
        check("rotation reorder rejects a stale id set",
              client.post("/api/rotation/reorder",
                          json={"item_ids": [999999]}).status_code == 409)
        conn3.close()
    finally:
        ctl.stop()
        sup.stop()
    print(f"ENGINE BRIDGE OK ({passed} checks)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
