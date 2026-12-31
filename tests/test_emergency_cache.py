"""Regression: an engine restart must not re-probe the whole emergency folder.

How it goes wrong (KDPI on-air box .222, 2026-12-30): the operator pressed
Restart at 10:16:43. Core and worker were back in ~5 s, but the engine only
spawned its two mpv decks at 10:19:24 — 2 m 38 s later — and for that whole
window the core reported "Audio engine is not responding — check the on-air
PC". The cause was `_validate_emergency_folder()`: it decode-probes every clip
in the emergency folder with a throwaway mpv (bytes on the box: 229 files,
~0.7 s each) and the answers lived in an in-memory dict, so every start paid
the full probe again.

Invariants under test:
  1. A first start probes every playable file in the folder.
  2. The answers are kept on disk next to the queue state (data dir), so a
     second start probes nothing and still has the same filler list.
  3. A file that changed (size/mtime) is probed again; its untouched
     neighbours are not.
  4. A missing or corrupt cache file is simply no cache — never fatal.

No mpv: probe_decodable is replaced by a counter (the probe itself is
covered by tests/test_settings_playlists.py and the bench tests).

Run: python tests/test_emergency_cache.py   (~1s)
"""
import json
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from services.engine import supervisor as supmod                  # noqa: E402

passed = 0


def check(name, cond, extra=""):
    global passed
    if not cond:
        print("FAIL:", name, extra)
        sys.exit(1)
    passed += 1
    print("ok  :", name)


def make_cfg(td, emdir):
    return {
        "mpv_path": os.path.join(td, "mpv.exe"),      # never started here
        "pipe_name": "sf-emcache-" + str(os.getpid()),
        "state_path": os.path.join(td, "queue_state.json"),
        "journal_path": os.path.join(td, "play_journal.jsonl"),
        "heartbeat_path": os.path.join(td, "heartbeat.txt"),
        "emergency_dir": emdir,
    }


def main():
    td = tempfile.mkdtemp(prefix="sf-emcache-")
    emdir = os.path.join(td, "emergency")
    os.makedirs(emdir)
    for n in ("a.mp3", "b.mp3", "c.mp3"):
        with open(os.path.join(emdir, n), "wb") as f:
            f.write(b"x" * 128)

    calls = []
    real_probe = supmod.probe_decodable
    supmod.probe_decodable = lambda mpv, path, *a, **k: (calls.append(path), True)[1]
    try:
        # ---- 1. first start probes every file
        s1 = supmod.EngineSupervisor(make_cfg(td, emdir))
        s1._validate_emergency_folder()
        check("first start probes every file", len(calls) == 3, str(calls))
        check("all three are playable filler", len(s1._emergency_files) == 3)
        cache = os.path.join(td, "emergency_probe.json")
        check("probe cache written next to the queue state", os.path.exists(cache))
        with open(cache, "r", encoding="utf-8") as f:
            saved = json.load(f)
        check("cache holds one entry per probed file", len(saved) == 3, str(saved))

        # ---- 2. a restart probes nothing
        calls.clear()
        s2 = supmod.EngineSupervisor(make_cfg(td, emdir))
        s2._validate_emergency_folder()
        check("second start probes nothing", len(calls) == 0, str(calls))
        check("second start still has the filler list",
              len(s2._emergency_files) == 3)

        # ---- 3. only a changed file is re-probed
        changed = os.path.join(emdir, "b.mp3")
        with open(changed, "ab") as f:
            f.write(b"more bytes")
        stamp = time.time() + 5
        os.utime(changed, (stamp, stamp))
        calls.clear()
        s3 = supmod.EngineSupervisor(make_cfg(td, emdir))
        s3._validate_emergency_folder()
        check("only the changed file is re-probed",
              len(calls) == 1 and os.path.basename(calls[0]) == "b.mp3",
              str(calls))

        # ---- 4. a corrupt cache is ignored, not fatal
        with open(cache, "w", encoding="utf-8") as f:
            f.write("{not json")
        calls.clear()
        s4 = supmod.EngineSupervisor(make_cfg(td, emdir))
        s4._validate_emergency_folder()
        check("corrupt cache -> probes again, no crash", len(calls) == 3,
              str(calls))

        # ---- 5. removed files drop out of the cache
        os.remove(os.path.join(emdir, "c.mp3"))
        calls.clear()
        s5 = supmod.EngineSupervisor(make_cfg(td, emdir))
        s5._validate_emergency_folder()
        check("deleted file is no longer filler",
              len(s5._emergency_files) == 2, str(s5._emergency_files))
        with open(cache, "r", encoding="utf-8") as f:
            saved = json.load(f)
        check("cache pruned to the current listing", len(saved) == 2, str(saved))
    finally:
        supmod.probe_decodable = real_probe

    print(f"EMERGENCY PROBE CACHE OK ({passed} checks)")
    return 0


def test_emergency_cache():
    assert main() == 0


if __name__ == "__main__":
    sys.exit(main())
