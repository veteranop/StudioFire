"""Playlist CRUD + dynamic item resolver tests.

Run: python tests/test_playlists.py
"""
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from fastapi.testclient import TestClient              # noqa: E402

from services.core import auth, db, playlists as pl    # noqa: E402
from services.core.app import create_app               # noqa: E402

passed = 0


def check(name, cond):
    global passed
    if not cond:
        print("FAIL:", name)
        sys.exit(1)
    passed += 1
    print("ok  :", name)


def touch(path, mtime=None):
    with open(path, "wb") as f:
        f.write(b"x" * 64)
    if mtime is not None:
        os.utime(path, (mtime, mtime))


def main():
    td = tempfile.mkdtemp(prefix="sf-pl-")
    db_path = os.path.join(td, "t.db")
    db.migrate(db_path)
    conn = db.connect(db_path)

    # ---- CRUD
    pid = pl.create_playlist(conn, "Morning Drive")
    a = pl.add_item(conn, pid, "file", r"C:\music\a.mp3", "A")
    b = pl.add_item(conn, pid, "file", r"C:\music\b.mp3", "B")
    c = pl.add_item(conn, pid, "file", r"C:\music\c.mp3", "C")
    items = pl.get_items(conn, pid)
    check("items in order", [i["title"] for i in items] == ["A", "B", "C"])

    pl.add_item(conn, pid, "file", r"C:\music\x.mp3", "X", position=1)
    items = pl.get_items(conn, pid)
    check("insert at position", [i["title"] for i in items]
          == ["A", "X", "B", "C"])

    pl.remove_item(conn, pid, items[1]["id"])  # remove X
    items = pl.get_items(conn, pid)
    check("remove renumbers",
          [i["title"] for i in items] == ["A", "B", "C"]
          and [i["position"] for i in items] == [0, 1, 2])

    pl.reorder_items(conn, pid, [c, a, b])
    check("reorder", [i["title"] for i in pl.get_items(conn, pid)]
          == ["C", "A", "B"])

    # ---- shuffle (the operator's Shuffle button)
    import random as _rnd
    sp = pl.create_playlist(conn, "Shuffle Me")
    sid = [pl.add_item(conn, sp, "file", rf"C:\music\{i}.mp3", f"s{i}")
           for i in range(8)]
    order = pl.shuffle_items(conn, sp, rng=_rnd.Random(1234))
    check("shuffle keeps every item (permutation)",
          len(order) == 8 and sorted(order) == sorted(sid))
    check("shuffle persists the new order",
          [i["id"] for i in pl.get_items(conn, sp)] == order)
    check("shuffle actually changes the order", order != sid)
    def shuffled_titles(name):
        p = pl.create_playlist(conn, name)
        for i in range(8):
            pl.add_item(conn, p, "file", rf"C:\music\{i}.mp3", f"s{i}")
        pl.shuffle_items(conn, p, rng=_rnd.Random(1234))
        return [it["title"] for it in pl.get_items(conn, p)]
    check("shuffle reproducible for the same seed+content",
          shuffled_titles("Shuffle Rep A") == shuffled_titles("Shuffle Rep B"))
    solo = pl.create_playlist(conn, "Solo Song")
    only = pl.add_item(conn, solo, "file", r"C:\music\only.mp3", "only")
    check("one-item shuffle is a no-op", pl.shuffle_items(conn, solo) == [only])

    # ---- the shuffle must be VISIBLE afterwards (John, 2026-10-28: the button
    # "usually doesn't show me a box ... so I don't think it works") ----
    pl.shuffle_items(conn, sp, rng=_rnd.Random(4321))
    check("shuffle records when it happened, so the UI can show it",
          pl.shuffled_at(conn, sp) is not None)
    pl.reorder_items(conn, sp, [i["id"] for i in pl.get_items(conn, sp)][::-1])
    check("a manual reorder clears the shuffled marker (order is the operator's)",
          pl.shuffled_at(conn, sp) is None)
    empty = pl.create_playlist(conn, "Empty Shuffle")
    check("empty shuffle returns []", pl.shuffle_items(conn, empty) == [])

    # ---- "Original Running Order": Shuffle keeps the order it replaced
    # (John, 2026-12-29: "a toggle switch ... that said 'Original Running
    # Order' to return to that if desired") ----
    op = pl.create_playlist(conn, "Original Order")
    oids = [pl.add_item(conn, op, "file", rf"C:\music\o{i}.mp3", f"o{i}")
            for i in range(6)]
    check("no original order saved before any shuffle",
          pl.shuffle_keep(conn, op) is None)
    check("nothing to restore before a shuffle",
          pl.restore_original_order(conn, op) is None)
    pl.shuffle_items(conn, op, rng=_rnd.Random(7))
    check("shuffle saves the order it replaced",
          pl.shuffle_keep(conn, op) == oids)
    first_draw = [i["id"] for i in pl.get_items(conn, op)]
    pl.shuffle_items(conn, op, rng=_rnd.Random(8))
    check("a second shuffle still offers the ORIGINAL order (not the last draw)",
          pl.shuffle_keep(conn, op) == oids
          and [i["id"] for i in pl.get_items(conn, op)] != first_draw)
    added = pl.add_item(conn, op, "file", r"C:\music\o9.mp3", "o9")
    gone = pl.get_items(conn, op)[0]["id"]          # removed after the shuffle
    pl.remove_item(conn, op, gone)
    back = pl.restore_original_order(conn, op)
    check("restore puts the original order back (new item kept on the end, "
          "removed item skipped)",
          back == [i for i in oids if i != gone] + [added])
    check("restore persists the original order",
          [i["id"] for i in pl.get_items(conn, op)] == back)
    check("restore clears the shuffled marker + the saved order",
          pl.shuffled_at(conn, op) is None and pl.shuffle_keep(conn, op) is None)
    check("nothing left to restore after a restore",
          pl.restore_original_order(conn, op) is None)
    pl.shuffle_items(conn, op, rng=_rnd.Random(9))
    pl.reorder_items(conn, op, [i["id"] for i in pl.get_items(conn, op)][::-1])
    check("a manual reorder throws away the saved original order",
          pl.shuffle_keep(conn, op) is None)

    dup = pl.duplicate_playlist(conn, pid, "Morning Drive (copy)")
    check("duplicate copies items",
          [i["title"] for i in pl.get_items(conn, dup)] == ["C", "A", "B"])

    pl.delete_playlist(conn, pid)
    check("delete cascades items", pl.get_items(conn, pid) == [])

    # ---- resolver: file
    real = os.path.join(td, "real.mp3")
    touch(real)
    check("file resolves", pl.resolve_item(
        conn, {"item_type": "file", "path": real}) == real)
    check("missing file -> None", pl.resolve_item(
        conn, {"item_type": "file", "path": real + ".nope"}) is None)

    # ---- resolver: folder-newest
    show = os.path.join(td, "show")
    os.makedirs(show)
    now = time.time()
    touch(os.path.join(show, "ep1.mp3"), now - 200)
    touch(os.path.join(show, "ep2.mp3"), now - 100)
    touch(os.path.join(show, "notes.txt"), now)  # non-audio ignored
    check("folder-newest picks newest audio", pl.resolve_item(
        conn, {"item_type": "folder-newest", "path": show})
        == os.path.join(show, "ep2.mp3"))
    touch(os.path.join(show, "ep3.mp3"), now)
    check("folder-newest tracks new arrival", pl.resolve_item(
        conn, {"item_type": "folder-newest", "path": show})
        == os.path.join(show, "ep3.mp3"))
    empty = os.path.join(td, "empty")
    os.makedirs(empty)
    check("empty folder -> None (skip, not failover)", pl.resolve_item(
        conn, {"item_type": "folder-newest", "path": empty}) is None)

    # ---- resolver: folder-rotation (persisted cursor)
    spots = os.path.join(td, "spots")
    os.makedirs(spots)
    for n in ("ad-a.mp3", "ad-b.mp3", "ad-c.mp3"):
        touch(os.path.join(spots, n))
    item = {"item_type": "folder-rotation", "path": spots}
    got = [os.path.basename(pl.resolve_item(conn, item)) for _ in range(4)]
    check("rotation round-robins evenly",
          got == ["ad-a.mp3", "ad-b.mp3", "ad-c.mp3", "ad-a.mp3"])
    conn.close()
    conn2 = db.connect(db_path)  # simulate P2 restart
    check("rotation cursor survives restart",
          os.path.basename(pl.resolve_item(conn2, item)) == "ad-b.mp3")
    os.remove(os.path.join(spots, "ad-c.mp3"))
    got = [os.path.basename(pl.resolve_item(conn2, item)) for _ in range(2)]
    check("rotation copes with shrunk folder",
          got == ["ad-a.mp3", "ad-b.mp3"])
    conn2.close()

    # ---- API (auth required)
    td2 = tempfile.mkdtemp(prefix="sf-pl-web-")
    cfg = {"station_name": "TestFM",
           "db_path": os.path.join(td2, "web.db"),
           "secret_path": os.path.join(td2, "secret.key"),
           "data_dir": td2,
           "precache_dir": os.path.join(td2, "precache"),
           "engine_url": "http://127.0.0.1:1",
           "journal_path": os.path.join(td2, "journal.jsonl"),
           "feeder_enabled": False,
           "path_aliases": {"\\\\STUDIO\\music": "Z:"}}
    client = TestClient(create_app(cfg), follow_redirects=False)
    check("API rejects anonymous",
          client.get("/api/playlists").status_code == 401)
    client.post("/setup", data={"username": "boss", "password": "longenough",
                                "password2": "longenough"})
    r = client.post("/api/playlists", json={"name": "Overnights"})
    check("API create", r.status_code == 201)
    pid = r.json()["id"]
    check("API duplicate name -> 409",
          client.post("/api/playlists",
                      json={"name": "Overnights"}).status_code == 409)
    r = client.post(f"/api/playlists/{pid}/items",
                    json={"item_type": "folder-rotation", "path": spots,
                          "title": "Spot rotation"})
    check("API add dynamic item", r.status_code == 201)
    check("API bad item_type -> 400",
          client.post(f"/api/playlists/{pid}/items",
                      json={"item_type": "magic", "path": "x"})
          .status_code == 400)
    got = client.get(f"/api/playlists/{pid}").json()
    check("API get returns items", len(got["items"]) == 1
          and got["items"][0]["item_type"] == "folder-rotation")
    check("API stale order -> 409",
          client.post(f"/api/playlists/{pid}/order",
                      json={"item_ids": [999]}).status_code == 409)
    check("API 404 unknown playlist",
          client.get("/api/playlists/9999").status_code == 404)

    # ---- API shuffle (the Shuffle button's endpoint)
    spid = client.post("/api/playlists", json={"name": "Shuffle API"}).json()["id"]
    for i in range(4):
        client.post(f"/api/playlists/{spid}/items",
                    json={"item_type": "file", "path": rf"C:\m\{i}.mp3",
                          "title": f"t{i}"})
    before = [i["id"] for i in
              client.get(f"/api/playlists/{spid}").json()["items"]]
    r = client.post(f"/api/playlists/{spid}/shuffle")
    check("API shuffle 200 + returns the new order",
          r.status_code == 200
          and sorted(r.json()["item_ids"]) == sorted(before))
    after = [i["id"] for i in
             client.get(f"/api/playlists/{spid}").json()["items"]]
    check("API shuffle persists (GET matches returned order)",
          after == r.json()["item_ids"])
    check("API shuffle 404 unknown playlist",
          client.post("/api/playlists/9999/shuffle").status_code == 404)
    check("API shuffle says an original order is now saved",
          r.json().get("original_available") is True)
    r2 = client.post(f"/api/playlists/{spid}/shuffle/original")
    check("API restore-original 200 + puts the pre-shuffle order back",
          r2.status_code == 200 and r2.json()["item_ids"] == before)
    check("API restore-original persists",
          [i["id"] for i in client.get(f"/api/playlists/{spid}").json()["items"]]
          == before)
    check("API restore-original clears the shuffled state",
          r2.json()["shuffled_at"] is None
          and r2.json().get("original_available") is False)
    check("API restore-original with nothing saved -> 409",
          client.post(f"/api/playlists/{spid}/shuffle/original").status_code == 409)
    check("API restore-original 404 unknown playlist",
          client.post("/api/playlists/9999/shuffle/original").status_code == 404)
    client.delete(f"/api/playlists/{spid}")   # keep later backup counts stable

    # ---- ZaraRadio .lst import
    lst = ("3\r\n"
           "215457\t\\\\NAS\\music\\A\\song one.mp3\r\n"
           "0\t.time\r\n"                       # Zara special token: skipped
           "353906\t\\\\NAS\\music\\B\\caf\xe9 groove.mp3\r\n"
           "not a track line\r\n"
           "126249\t\\\\NAS\\music\\C\\notes.txt\r\n")  # non-audio: skipped
    entries = pl.parse_lst(lst.encode("cp1252"))
    check("lst: header/junk skipped, audio kept",
          [e["title"] for e in entries] == ["song one", "caf\xe9 groove"])
    entries2 = pl.parse_lst(lst.encode("utf-8"))
    check("lst: utf-8 also accepted",
          [e["title"] for e in entries2] == ["song one", "caf\xe9 groove"])
    r = client.post("/api/playlists/import_lst",
                    files={"file": ("show.lst", lst.encode("cp1252"))},
                    data={"name": "Zara Import"})
    check("lst API: imports as new playlist",
          r.status_code == 201 and r.json()["imported"] == 2)
    lid = r.json()["id"]
    got = client.get(f"/api/playlists/{lid}").json()
    check("lst API: items in order, type=file",
          [i["title"] for i in got["items"]] == ["song one", "caf\xe9 groove"]
          and all(i["item_type"] == "file" for i in got["items"]))
    check("lst API: duplicate name -> 409",
          client.post("/api/playlists/import_lst",
                      files={"file": ("show.lst", lst.encode("cp1252"))},
                      data={"name": "Zara Import"}).status_code == 409)
    check("lst API: empty file -> 400",
          client.post("/api/playlists/import_lst",
                      files={"file": ("junk.lst", b"1014\r\nrubbish\r\n")},
                      data={"name": "Junk"}).status_code == 400)
    alias_lst = b"1\r\n1000\t\\\\STUDIO\\music\\Library\\artist\\track.mp3\r\n"
    r = client.post("/api/playlists/import_lst",
                    files={"file": ("a.lst", alias_lst)},
                    data={"name": "Alias Import"})
    got = client.get(f"/api/playlists/{r.json()['id']}").json()
    check("lst API: path alias rewrites to local drive",
          got["items"][0]["path"] == "Z:\\Library\\artist\\track.mp3")

    # ---- backup / restore
    import json
    r = client.get("/api/backup")
    check("backup downloads as attachment",
          r.status_code == 200
          and "attachment" in r.headers.get("content-disposition", ""))
    data = r.json()
    check("backup contains playlist + items",
          data["studiofire_backup"] == 1
          and any(p["name"] == "Overnights" and len(p["items"]) == 1
                  for p in data["playlists"]))
    r = client.post("/api/restore", files={
        "file": ("b.json", json.dumps(data).encode(), "application/json")})
    check("restore imports (renamed on conflict)",
          r.status_code == 200 and r.json()["imported"] == 3)
    names = [p["name"] for p in client.get("/api/playlists").json()]
    check("restored copy present", "Overnights (restored)" in names)
    check("restored copy kept its items",
          any(p["name"] == "Overnights (restored)"
              and p["item_count"] == 1
              for p in client.get("/api/playlists").json()))
    r = client.post("/api/restore", files={
        "file": ("x.json", b"not json at all", "application/json")})
    check("restore rejects garbage", r.status_code == 400)
    r = client.post("/api/restore", files={
        "file": ("y.json", b"{\"other\": true}", "application/json")})
    check("restore rejects non-backup JSON", r.status_code == 400)

    # ---- relink_broken: repoint stale (out-of-root) paths to indexed files
    rpath = os.path.join(td, "relink.db")
    db.migrate(rpath)
    rc = db.connect(rpath)
    for p in [r"Z:/Library\Artist\song1.mp3", r"Z:/Library\Other\song2.mp3",
              r"Z:/Library\A\dup.mp3", r"Z:/Library\B\dup.mp3"]:
        rc.execute("INSERT INTO tracks (path, indexed_at, missing) "
                   "VALUES (?, ?, 0)", (p, time.time()))
    rc.commit()
    rpid = pl.create_playlist(rc, "Legacy")
    pl.add_item(rc, rpid, "file", r"Z:\Local Disk\Archive\song1.mp3", "one")  # stale
    pl.add_item(rc, rpid, "file", r"Z:\Library\Other\song2.mp3", "two")   # in place
    pl.add_item(rc, rpid, "file", r"Z:\Old\dup.mp3", "dup")         # ambiguous
    pl.add_item(rc, rpid, "file", r"Z:\Old\missing.mp3", "gone")    # unmatched
    stats = pl.relink_broken(rc, "Z:/Library", rpid)
    check("relink: correct counts",
          stats["relinked"] == 1 and stats["in_place"] == 1
          and stats["ambiguous"] == 1 and stats["unmatched"] == 1)
    paths = {i["title"]: i["path"] for i in pl.get_items(rc, rpid)}
    check("relink: stale item repointed into the music root",
          os.path.normcase(os.path.normpath(paths["one"]))
          == os.path.normcase(os.path.normpath(r"Z:/Library\Artist\song1.mp3")))
    check("relink: in-place item untouched", paths["two"] == r"Z:\Library\Other\song2.mp3")
    check("relink: ambiguous name left as-is", paths["dup"] == r"Z:\Old\dup.mp3")
    check("relink: unmatched reported",
          "missing.mp3" in stats["unmatched_examples"])
    rc.close()

    # ---- ZaraRadio .lst mirror (export format + round-trip + rename/delete)
    lc = db.connect(db_path)
    lpid = pl.create_playlist(lc, "Drive Time")
    p1 = r"Z:/Library\Artist\Album\01 Song One.mp3"
    p2 = r"Z:/Library\Artist\Album\02 Song Two.mp3"
    pl.add_item(lc, lpid, "file", p1, "Song One")
    pl.add_item(lc, lpid, "file", p2, "Song Two")
    # give one track a known duration in the index (the other stays unknown -> 0)
    lc.execute("INSERT INTO tracks (path, title, duration_sec, indexed_at, "
               "missing) VALUES (?, 'Song One', 213.4, 0, 0)", (p1,))
    lc.commit()

    text = pl.export_lst_text(lc, lpid)
    lines = text.replace("\r\n", "\n").rstrip("\n").split("\n")
    check("lst header is the track count", lines[0] == "2")
    check("lst duration is ms from the index (213.4s -> 213400)",
          lines[1].split("\t")[0] == "213400")
    check("lst unknown duration is 0", lines[2].split("\t")[0] == "0")
    check("lst paths use backslashes (Zara style)",
          lines[1].split("\t")[1] == r"Z:\Library\Artist\Album\01 Song One.mp3")
    check("lst is CRLF terminated", text.endswith("\r\n") and "\r\n" in text)
    # our own parser reads it back to the same paths
    reparsed = pl.parse_lst(text.encode("cp1252"))
    check("lst round-trips through parse_lst",
          [e["path"] for e in reparsed]
          == [r"Z:\Library\Artist\Album\01 Song One.mp3",
              r"Z:\Library\Artist\Album\02 Song Two.mp3"])

    check("write_lst is a no-op with no folder and no linked file",
          pl.write_lst(lc, "", lpid) is None
          and pl.write_lst(lc, os.path.join(td, "nope"), lpid) is None)
    lst_dir = os.path.join(td, "lst_out")
    os.makedirs(lst_dir)
    written = pl.write_lst(lc, lst_dir, lpid)
    check("write_lst creates <name>.lst",
          written == os.path.join(lst_dir, "Drive Time.lst")
          and os.path.isfile(written))
    check("write_lst remembers its file (source_path)",
          lc.execute("SELECT source_path FROM playlists WHERE id = ?",
                     (lpid,)).fetchone()[0] == written)
    check("a homed playlist saves to its own file, folder or not",
          pl.write_lst(lc, "", lpid) == written)

    # rename mirrors to the new name and removes the old file
    pl.rename_playlist(lc, lpid, "Evening Show")
    pl.write_lst(lc, lst_dir, lpid, old_name="Drive Time")
    check("rename writes the new .lst",
          os.path.isfile(os.path.join(lst_dir, "Evening Show.lst")))
    check("rename removes the old .lst",
          not os.path.isfile(os.path.join(lst_dir, "Drive Time.lst")))

    # unsafe filename characters are sanitised
    check("lst filename sanitises path chars",
          pl.lst_filename('Rock/Pop: "Best"?') == "Rock_Pop_ _Best__.lst")

    # sync_all writes every playlist in the DB
    pl.create_playlist(lc, "Another")
    total = lc.execute("SELECT COUNT(*) FROM playlists").fetchone()[0]
    n = pl.sync_all_lst(lc, lst_dir)
    check("sync_all_lst writes every playlist", n == total and total >= 2)
    check("sync_all wrote the new playlist's file",
          os.path.isfile(os.path.join(lst_dir, "Another.lst")))

    pl.remove_lst(lst_dir, "Evening Show")
    check("remove_lst deletes the file",
          not os.path.isfile(os.path.join(lst_dir, "Evening Show.lst")))

    # ---- playlists ARE .lst files: open / save-back / external edits
    zara = os.path.join(td, "zara")
    os.makedirs(zara)
    src = os.path.join(zara, "Road Trip.lst")
    with open(src, "w", encoding="cp1252", newline="") as f:
        f.write("2\r\n1000\tZ:\\Library\\one.mp3\r\n2000\tZ:\\Library\\two.mp3\r\n")
    opened = pl.open_lst(lc, src, {})
    opid = opened["id"]
    check("open_lst creates a playlist named after the file",
          opened["created"]
          and lc.execute("SELECT name FROM playlists WHERE id = ?",
                         (opid,)).fetchone()[0] == "Road Trip")
    check("open_lst imports the tracks",
          [i["path"] for i in pl.get_items(lc, opid)]
          == ["Z:\\Library\\one.mp3", "Z:\\Library\\two.mp3"])
    check("open_lst links the exact file",
          lc.execute("SELECT source_path FROM playlists WHERE id = ?",
                     (opid,)).fetchone()[0] == os.path.abspath(src))
    # an edit saves straight back to the SAME file
    pl.add_item(lc, opid, "file", r"Z:\Library\three.mp3", "Three")
    pl.write_lst(lc, "", opid)  # no folder needed — it has a home
    with open(src, "rb") as f:
        reread = pl.parse_lst(f.read())
    check("edits save back to the same .lst",
          [e["path"] for e in reread]
          == ["Z:\\Library\\one.mp3", "Z:\\Library\\two.mp3", "Z:\\Library\\three.mp3"])
    # reopening our own save changes nothing
    again = pl.open_lst(lc, src, {})
    check("reopen returns the same playlist untouched",
          not again["created"] and again["id"] == opid
          and len(pl.get_items(lc, opid)) == 3)
    # a file edited OUTSIDE StudioFire (e.g. by Zara) wins on the next open
    with open(src, "w", encoding="cp1252", newline="") as f:
        f.write("1\r\n500\tZ:\\Library\\only.mp3\r\n")
    late = time.time() + 100
    os.utime(src, (late, late))
    pl.open_lst(lc, src, {})
    check("externally edited file wins on reopen",
          [i["path"] for i in pl.get_items(lc, opid)] == ["Z:\\Library\\only.mp3"])
    # the same filename in a different folder is a different playlist
    zara2 = os.path.join(td, "zara2")
    os.makedirs(zara2)
    src2 = os.path.join(zara2, "Road Trip.lst")
    with open(src2, "w", encoding="cp1252", newline="") as f:
        f.write("1\r\n0\tZ:\\Library\\other.mp3\r\n")
    o2 = pl.open_lst(lc, src2, {})
    check("same name in another folder gets a suffixed playlist",
          o2["created"] and o2["id"] != opid
          and lc.execute("SELECT name FROM playlists WHERE id = ?",
                         (o2["id"],)).fetchone()[0] == "Road Trip (2)")
    try:
        pl.open_lst(lc, os.path.join(td, "nope.txt"), {})
        rejected = False
    except ValueError:
        rejected = True
    check("open_lst rejects non-.lst paths", rejected)
    lc.close()

    # API: open via the file explorer + Zara-style delete (file goes too)
    r = client.post("/api/playlists/open", json={"path": src2})
    check("API open creates from a .lst path",
          r.status_code == 200 and r.json()["created"])
    wpid = r.json()["id"]
    r = client.delete(f"/api/playlists/{wpid}")
    check("API delete removes the playlist's .lst file",
          r.status_code == 200 and not os.path.exists(src2))

    # ---- per-item durations: song count / run time (John's feedback batch)
    lc = db.connect(db_path)
    dl = ("3\r\n"
          "215457\t\\\\NAS\\m\\one.mp3\r\n"
          "-2\t\\\\NAS\\m\\two.mp3\r\n"          # seen in a real .lst
          "0\t\\\\NAS\\m\\three.mp3\r\n")
    de = pl.parse_lst(dl.encode("cp1252"))
    check("lst: durations parsed (ms -> s)", de[0]["duration"] == 215.457)
    check("lst: a negative duration is unknown, not part of the path",
          de[1]["path"] == "\\\\NAS\\m\\two.mp3" and de[1]["duration"] is None)
    check("lst: 0 duration is unknown", de[2]["duration"] is None)
    spid = pl.create_playlist(lc, "Stats")
    pl.add_items_bulk(lc, spid, de)
    pl.add_item(lc, spid, "folder-rotation", r"C:\ads", "ads")
    st = pl.playlist_stats(lc, spid)
    check("stats: songs / folders / unknown counted",
          st["songs"] == 3 and st["folders"] == 1 and st["unknown"] == 2)
    check("stats: total is the sum of known lengths",
          abs(st["total_sec"] - 215.5) < 0.1)
    two_id = pl.get_items(lc, spid)[1]["id"]
    pl.set_duration_if_unknown(lc, two_id, 180.0)
    pl.set_duration_if_unknown(lc, two_id, 999.0)     # first real value wins
    check("feeder backfill fills an unknown length once",
          pl.item_durations(lc, spid)[two_id] == 180.0)
    folder_id = pl.get_items(lc, spid)[3]["id"]
    pl.set_duration_if_unknown(lc, folder_id, 30.0)
    check("feeder backfill never pins a folder item's length",
          folder_id not in pl.item_durations(lc, spid))
    ex = pl.export_lst_text(lc, spid).split("\r\n")
    check("export keeps the .lst's own durations (not index-only)",
          ex[1].startswith("215457\t") and ex[2].startswith("180000\t"))
    dup = pl.duplicate_playlist(lc, spid, "Stats copy")
    check("duplicate keeps durations",
          pl.playlist_stats(lc, dup)["total_sec"]
          == pl.playlist_stats(lc, spid)["total_sec"])
    # an add from the file browser: length probed when the index lacks it
    apid = client.post("/api/playlists", json={"name": "Browse Adds"}).json()["id"]
    apath = os.path.join(td, "not-audio.mp3")
    touch(apath)
    r = client.post(f"/api/playlists/{apid}/items",
                    json={"item_type": "file", "path": apath, "title": "x"})
    check("API add: unreadable file adds with unknown length",
          r.status_code == 201 and r.json()["duration_sec"] is None)
    r = client.post(f"/api/playlists/{apid}/items",
                    json={"item_type": "file", "path": apath, "title": "y",
                          "duration_sec": 61.0})
    check("API add: explicit length stored",
          r.status_code == 201 and r.json()["duration_sec"] == 61.0)
    r = client.get(f"/api/playlists/{apid}/stats")
    check("API stats", r.status_code == 200
          and r.json() == {"songs": 2, "folders": 0, "total_sec": 61.0,
                           "unknown": 1})

    # ---- path aliases apply at FEED time, not just import (a rotation made
    # at the studio with \\STUDIO-NAS\music\... paths must play on a box that
    # reaches the NAS as Z:)
    real = os.path.join(td, "aliased-song.mp3")
    touch(real)
    pl.set_path_aliases({"\\\\STUDIO-NAS\\music": td})
    try:
        item = {"item_type": "file", "path": "\\\\STUDIO-NAS\\music\\aliased-song.mp3"}
        check("alias: a stored studio path resolves through the alias",
              pl.resolve_item(lc, item) == td + "\\aliased-song.mp3")
        check("alias: prefix match is case-insensitive",
              pl.alias_path("\\\\studio-nas\\MUSIC\\x.mp3")
              == td + "\\x.mp3")
        check("alias: other paths untouched",
              pl.alias_path("C:\\other\\x.mp3") == "C:\\other\\x.mp3")
    finally:
        pl.set_path_aliases({})
    check("alias: no aliases -> unresolvable stays unresolvable",
          pl.resolve_item(lc, item) is None)

    # ---- a path cp1252 can't hold must survive a save (not become '?')
    upid = pl.create_playlist(lc, "Unicode Save")
    odd = "Z:\\Library\\Dylan\\5-01 Subterranean Homesick Blues \u221a.mp3"
    pl.add_item(lc, upid, "file", odd, "SHB", duration_sec=139.9)
    upath = pl.write_lst(lc, lst_dir, upid)
    with open(upath, "rb") as f:
        raw = f.read()
    check("non-cp1252 path saved as utf-8 with BOM",
          raw.startswith(b"\xef\xbb\xbf"))
    check("...and parses back to the exact path",
          pl.parse_lst(raw)[0]["path"] == odd)
    plain = pl.write_lst(lc, lst_dir, spid)
    with open(plain, "rb") as f:
        check("plain playlists still save as cp1252 (Zara)",
              not f.read().startswith(b"\xef\xbb\xbf"))

    print(f"PLAYLISTS OK ({passed} checks)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
