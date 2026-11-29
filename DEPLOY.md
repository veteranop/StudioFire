---
tags: [reference, studiofire]
status: active
created: 2026-07-15
up: "[[PROJECTS-INDEX]]"
---


[[01-Active-Revenue]]

# StudioFire — Deploy & Dry-Run Guide

StudioFire is a **web app**. Only the machine that *runs* it needs Python; DJs
just open a browser to it. The engine (P1) and web (P2) talk over
`localhost:7701`, so **all services run on one machine**, and that machine
should be **local to the NAS** for fast playback.

---

## What travels where

| Piece | GitHub | `\\NAS\music\StudioFire` (deploy kit) | Created on the box |
|-------|:------:|:--------------------------------------------:|:------------------:|
| Code (`services/`, `web/`, tests) | ✅ | ✅ (mirror) | |
| `config/config.example.json`, `requirements.txt` | ✅ | ✅ | |
| `bin\mpv.exe` (~117 MB) | ❌ gitignored | ✅ put it here | |
| `config\config.json` (real config) | ❌ gitignored | ✅ a template here | edit per box |
| `assets\emergency\*.mp3` (filler) | ❌ gitignored | ✅ optional | |
| `data\`, `precache\`, `logs\` | ❌ | ❌ (keep LOCAL) | ✅ auto |

**Never point `precache`/`data`/`logs` at the NAS** — they must be on the box's
local disk.

---

## First-time setup on a fresh box (dry-run PC)

1. **Anaconda** (Python 3.11+). Same as dev for consistency. Have `python` on PATH.
2. **Use a UNC NAS root if possible:** set `paths.nas_music_root` in
   `config.json` to `//NAS/music`. Only use a mapped drive like `Z:`
   if you need compatibility with legacy playlists that still contain
   mapped-drive (`Z:\...`) paths.
3. **Get the code** — either:
   - `git clone https://github.com/veteranop/StudioFire` , **or**
   - copy `\\NAS\music\StudioFire` to a local folder.
4. **Install deps:** `pip install -r requirements.txt`
5. **mpv:** copy `bin\mpv.exe` from the deploy kit into `bin\`.
6. **Config:** `copy config\config.example.json config\config.json` and edit —
   `station_name`, `paths.nas_music_root` (e.g. `//NAS/music`), leave
   `paths.path_aliases` empty if you are using UNC paths, and set ports.
7. **(Optional)** drop a couple of `.mp3` filler files (station IDs / sweepers)
   in `assets\emergency\`. If you skip this, the engine uses cached rotation
   music from `precache\` as its emergency audio — listeners hear real songs.
8. **Run:** `start-all.bat` (three console windows open). Stop with
   `stop-all.bat`.
9. **Open** `http://<this-box>:8080` — first visit creates the admin account.
   From home, VPN in and hit the same URL.

---

## Dev → deploy workflow (what you asked for)

Work locally at home, then publish to **two** places:

**1. GitHub (source of truth / history):**
```
git add -A && git commit -m "..."
git push origin main
```

**2. `\\NAS\music\StudioFire` (deploy mirror):** keep it a *complete,
runnable* copy — code **plus** the gitignored runtime bits (`bin\mpv.exe`,
`config` template, `assets\emergency`), but **not** `data\ precache\ logs\`.
Use robocopy (adjust the source path):
```
robocopy "C:\Users\<you>\Desktop\Projects\StudioFire" "\\NAS\music\StudioFire" /MIR /XD .git data precache logs installer .playwright-mcp __pycache__ /XF *.db *.db-wal *.db-shm queue_state.json heartbeat.txt
```

**On the dry-run / on-air box, to update:** see "Updating a station" below.
A developer `git clone` is the exception: use `git pull`, then restart.

> Station-specific deploy values (the exact mirror share, copy commands and the
> release-docs sweep) are kept privately in `site-notes/deploy.md`.

---

## Publishing a patch (GitHub is the source of truth)

Every installed station updates itself from **GitHub Releases** on
`veteranop/StudioFire` (a public repo, so stations need no login). A
station only ever sees **published releases**. Pushing to `main` alone
changes nothing on air.

Releases are cut from `main` only, and `scripts/release.py` now **refuses a MAJOR-version bump
without an explicit `--major` flag** (added 2026-10-05) — so a stray 2.x can never reach the
published-releases channel by accident.

**Release checklist:**

1. **Update the Operator's Guide** if the release changes anything an operator can see (a button, a
   screen, a behaviour) — content **and** the version/date on the cover. Regenerate with
   `scripts/build_studiofire_operator_guide.py` → your operator-docs folder
   (the concrete output path is in `site-notes/deploy.md`).
   **Hard rule (Mark 2026-10-05): a release is not done until the Operator's Guide reflects it.**
   Prefer real screenshots over mock screens.
2. Write the operator-facing notes under `## [Unreleased]` in
   `CHANGELOG.md`, in plain English. Operators read them before they press
   Install.
3. Merge to `main` and push.
4. Run: `python scripts/release.py 1.1.0 --dry-run`, check the notes, then
   run it again without `--dry-run`.
   The script checks that `main` is clean and in sync and that the version
   is newer. It then runs the whole test suite, turns `[Unreleased]` into
   `[1.1.0] - <date>`, writes `VERSION`, commits, tags `v1.1.0`, pushes,
   and publishes the GitHub release (it needs the `gh` CLI, logged in).
5. **Same-day docs sweep — the manual and the website rot independently of the repo.**
   Nothing in `git status` or the test suite notices either one.
   - `git fetch` + `git checkout v2-dev && git merge --ff-only main && git push`
     so the long-lived branch carries the release.
   - `gh release view vX.Y.Z --json assets` — if `assets` is empty the marketing
     download button has no binary behind it. Releases v1.1.0→v1.6.0 are
     source-only; do not let any page promise an installer until one is attached.
   - Operator's Guide: bump `GUIDE_VERSION` **and re-read** the operator-visible
     sections — a guide at the right version with stale content is the failure mode
     that actually happened (v1.6.0 shipped streaming docs but no SoundExchange
     section, and mislabelled the on-air PC). Rebuild, then open the PDF
     and look at the changed pages.
   - **The product marketing site -- a release is NOT done until it says so.**
     Rewrite the "What's new" sentence AND the hardcoded `news-version` /
     `dl-version` fallbacks. The JS overwrites both from the GitHub API, so a
     file several releases old still LOOKS right in a browser -- until the API
     call is rate-limited or a crawler reads the raw HTML. Deploy with
     `deploy_studiofire_io.py` (path + command in `site-notes/deploy.md`).
     Then prove it, do not assume it:

         python scripts/check_site_version.py

     It must end `[ok] every public surface names the latest release`. It reads
     the LIVE page's raw HTML with a Chrome UA (a bare `Mozilla/5.0` gets
     ModSecurity 406) plus the local `site/index.html`, and reports the
     Operator's Guide version if it lags. `release.py` runs the same check at
     the end of every cut and prints a loud banner if the site is behind
     (Mark, 2026-11-28: the site sat on 1.6.x through several releases).

The `VERSION` file inside a tagged release **must** match its tag. The
updater refuses a release where they differ, so always release with the
script. (Note: `v1.0.1` was tagged by hand with `VERSION` still at 1.0.0,
so stations will correctly refuse it. The next release made with the script
supersedes it.)

**Patches that need a new Python package:** if `requirements.txt` changes,
the updater refuses the release on purpose. It can't safely install packages
into the bundled runtime while services are running. Ship those as a new
installer build instead (see `installer/README.md`). The same applies to a
new `mpv.exe` or NSSM.

---

## Updating a station

**From the web GUI (normal way):** Settings → **Software updates**.
StudioFire checks GitHub every 6 hours, and a green **⬆ Update** pill
appears on the On Air page when there's a newer release. An **admin**
presses **Install update**. Nothing ever installs by itself.

**From the box:** Start menu → *Update StudioFire from GitHub*, or run
`update.bat` in the install folder (`update.bat check` only reports).

What an update does (`services/updater.py`, log in `logs\update.log`):
1. Downloads the release and verifies it **before touching anything**: the
   VERSION matches the tag, every file compiles, and there are no new Python
   packages.
2. Backs up the current code **and the database** to `data\updates\backup-*`
   (the last 3 are kept).
3. Swaps in the new code. `config\config.json`, `data\`, `logs\`,
   `precache\`, `assets\`, `bin\` and `runtime\` are never touched.
4. Restarts **only what changed**. Most patches restart only the web GUI and
   the library indexer, and **the music keeps playing**. The audio engine
   restarts only when engine code changed, and then the audio drops for a
   few seconds. The GUI warns about this, so pick a quiet moment, not
   during an ad or a live show.
5. Checks that everything came back on the new version. If not, it puts the
   old version back by itself and reports **"rolled back"**. A release
   that crashes on startup is detected within about 15 seconds.

**To go back to an older release by hand:**
`runtime\python.exe -m services.updater apply --tag v1.0.5 --force`

**Requirements on the box:**
- Internet access to `api.github.com` / `codeload.github.com`.
- The account the services run as must be able to modify the install
  folder. Installers from this version on grant that (`users-modify`).
  On an older install, grant *Modify* on the StudioFire folder to that
  account once, or install the new build over it.

**Bootstrapping:** stations on 1.0.x have no updater yet. They need **one**
manual upgrade: install the new installer over the top (config is kept).
After that, every patch comes from GitHub.

**Testing / private mirror:** set `"update_api"` at the top level of
`config\config.json` (or the env var `STUDIOFIRE_UPDATE_API`) to another
releases API base URL.

---

## Production (on-air PC) — later

**⚠️ Do NOT use Windows services for a box that plays audio. See
`docs/AUTOSTART-CONSENSUS.md` (Rosie + Elon, locked 2026-09-29).** A service runs in
session 0, which has **no audio endpoint**: the engine starts, mpv starts, every track
fails with `audio output initialization failed`, and the web UI / `services.msc` /
service logs all still look healthy. That silenced a live on-air box on 2026-09-29
(thousands of failed tracks, green health). It is a Windows platform limit, not a StudioFire bug.

The supported auto-start for a station is **autologon + a logon task that starts
`start-all.bat` in the interactive session** — audio behaves exactly as it does in
console mode today, and the box still returns by itself after a power bump:

```
scripts\install-autostart.bat        (as Administrator; -check to preview)
```
Also set **BIOS "restore on AC power loss" = On**, or a power cut leaves the machine
off. `scripts\remove-services.bat` undoes a service install; `scripts\remove-autostart.bat`
undoes the autostart install.

Services are acceptable **only** for helpers that never make sound — `install-services.bat`
now refuses to run otherwise (override: `-i-understand-no-audio`).

**Two things decide whether the services can actually read the music — the script
now handles the first, and reports it if Windows refuses:**
1. **Log On as a real user** — a Windows service session has no usable Python
   profile and no NAS credentials, so LocalSystem starts and then finds no music.
   `install-services.bat` asks for the account and sets it on all three services;
   it says so plainly if the account or password is rejected. (Manual fallback:
   services.msc → each StudioFire\* service → Log On → *This account*.)
   Without it the services sit "Paused" (learned 2026-07-08).
2. **Reach the NAS from the service session** — prefer a UNC root in
   `config\config.json`; services never inherit your logged-in drive letters. The
   resolver handles stored drive-letter paths without a mapped drive (v1.2.0+), and
   the wrapper (`scripts\svc-run.bat`) still runs `config\drive-map.bat` first if
   you have one for legacy `Z:` data — copy `config\drive-map.example.bat` and edit
   the UNC. **Easier still:** build the customer installer — see
[[StudioFire/installer/README|installer/README]] — which bundles Python, mpv,
NSSM, and a station-setup wizard into one setup.exe.

---

## After deploying: fix the legacy playlists

Playlists imported before a library move may point at old paths. Once the library
has finished indexing (**Studio health → Library index**), go to **Playlists →
🔧 Fix broken file paths** to repoint every moved track to its real file under the
music root.

## Related
- [[PROJECTS-INDEX]]
