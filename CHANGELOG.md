# Changelog

All notable changes to StudioFire are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/); versions follow SemVer.
This file drives the GitHub-release update prompt shown to operators — write entries in
plain English a non-technical operator can understand.

## [Unreleased]

## [1.7.10] - 2026-12-30

### Fixed
- **Restarting StudioFire no longer sits for minutes before it plays.**
  After a restart the On Air screen could say "Audio engine is not responding
  — check the on-air PC" for a couple of minutes (2 m 38 s on the KDPI box on
  30 Dec) when nothing was actually wrong: the engine re-checked every clip in
  the emergency folder one at a time on every start, and a full folder is
  200+ clips. Those checks are now remembered between starts, and a clip is
  only checked again when the file itself changes, so the engine is back in
  seconds.
- **Skip while the station is off air no longer shows a song that is not
  playing.** Pressing Skip while stopped (or while holding after "Stop after
  current Song") moved the queue on and put the next song up as Now Playing
  although the station stayed off air — a fresh title at 0:00 that never
  moved, which reads as a frozen app. The next item is still staged ready for
  Go — On Air, and the hold is now recorded in the play journal the same way
  a Stop-after hold is.
- **SoundExchange report: the header row now uses SoundExchange's own column
  names.** In the headed layout the column-name line (row 14) used our wording
  ("Service Name", "Category Transmission Code", ...) and Licensee Direct
  rejected the upload with "Headers do not match any supported format". It now
  writes the names SoundExchange's own Report of Use template exports —
  NAME_OF_SERVICE, TRANSMISSION_CATEGORY, FEATURED_ARTIST,
  SOUND_RECORDING_TITLE, ISRC, ALBUM_TITLE, MARKETING_LABEL,
  ACTUAL_TOTAL_PERFORMANCES (and the listening-hours trio in that mode).
- **SoundExchange report: the performances column is now always a whole number.**
  Averaging the listener count over a song's airing can produce a fraction
  (e.g. 20.2) and that was written straight into the filing; the column is a
  count, so it is now rounded to the nearest whole number in both the filing
  file and the review CSV.

### Added
- **The SoundExchange report takes any date range, and the performances column
  fills itself in from the listener counts StudioFire now records.** The
  Royalty report (SoundExchange) card on Reports has From / To dates in place
  of the Month box, plus a one-click **Last 14 days** button — so a report can
  cover whatever window the station is asked to file (for example the last two
  weeks). The Actual Total Performances column is now filled from the listener
  counts StudioFire samples from the stream host every minute (the same numbers
  the Listeners report shows): each play is credited with the average number
  of listeners during that song. A listener CSV from the stream host still
  overrides it — you need that for a month from before StudioFire started
  recording the counts. If any play of a song has no listener data the row's
  performances stay blank rather than being guessed, and the warnings sheet
  says how many.

## [1.7.9] - 2026-12-30

### Added
- **"Original Running Order" puts a shuffled playlist back the way you built
  it.** Shuffling changes the order for good, so there was no way back once you
  had pressed it. Now the order the playlist had before the shuffle is kept:
  the playlist page and the On Air screen show an **↩ Original Running Order**
  button whenever the order on air came from Shuffle, and pressing it puts the
  songs back exactly as they were (songs added since stay on the end; nothing
  is ever dropped). Shuffling again still offers the original order, and
  dragging a song into place yourself — or restoring — clears it. Nothing
  changes on the air until the song that is playing finishes.

### Fixed
- **After Shuffle, the On Air list now shows the whole running order.** The
  list hid every song listed before the one on air, on the assumption those had
  already played this pass — but Shuffle reorders the whole list, so those
  songs are still to come (after the end of the list). The On Air list now
  starts at what is on air and wraps round to the top, and the "songs left"
  line counts them, so you can see what is coming up before it is on air.
  Shuffling a playlist from its own page while it is the rotation on air now
  also takes effect on air straight away, instead of only on screen.

## [1.7.8] - 2026-12-30

### Added
- **The Listeners report now includes a time chart.** Beside the hourly average/peak
  chart and the table, it draws a line chart of the listener count over the period,
  built from the once-a-minute samples the station takes (long ranges are averaged
  into at most 300 points so a month still prints cleanly).

## [1.7.7] - 2026-12-29

### Added
- **Listeners on the On Air screen.** The Program Output card now shows how many
  people are listening on the web stream right now, with the highest count seen
  today (for example `Listeners 12 · peak 19`). It reads the stream host's own
  status page in the background and updates about every 30 seconds. A dash means
  the stream host is not answering — the station is unaffected. It counts
  connected players, so a backup decoder or a test connection adds one while it
  is connected. The stream host address is the one in Settings > Streaming.
- **New report: Listeners — web stream audience.** Pick the dates and it builds
  a chart of average listeners for each hour, plus a table (hour, average, peak,
  samples). It exports to CSV and prints like the other reports. It fills in from
  StudioFire's own samples, taken about once a minute while the station runs.
- The built-in **Help** page explains both (On Air screen and Reports).

## [1.7.6] - 2026-12-28

### Changed
- **The song title sent to the web stream now carries the full line**: artist,
  title, album, label and ISRC, in the same format as the now-playing file
  (Settings > Streaming). Before, the stream only got "Artist - Title", so
  StreamGuys' song reports were missing the album, label and ISRC. If you change
  the now-playing format in Settings, the web stream follows it. Nothing changes
  on the air.

### Added
- **The setup wizard now asks how you heard about StudioFire** (optional, one
  dropdown on the first screen: web search, Reddit, an AI assistant, a software
  directory, GitHub, a video, word of mouth, or somewhere else). It changes
  nothing about how the station works — it only labels the install so we can see
  which channels actually reach real stations.
- The anonymous usage report the app already sends now includes the **version**
  running on the box and that answer, alongside the station name.

### Fixed
- **"Fix broken file paths" now repairs songs that moved inside the music
  folder when the library index never recorded the old location.** The index
  drops its row when a file disappears, so a moved track's old path looked
  "unknown" rather than "missing", and the repair left it broken for good — the
  button reported 0 fixed while the songs sat one folder away. When the music
  share is reachable and the file really is gone, the item now goes through the
  same matching ladder as a known-missing file (a spot folder that IS on disk is
  still left alone). Measured on the KDPI on-air library: see the ticket.

## [1.7.5] - 2026-11-20

### Fixed
- The **Spreadsheet (CSV)** option on the Reports screen now downloads the file. It had
  been answering "unknown report" for every report — the download link was being read as
  part of the report's name, so the request never reached a report at all.

## [1.7.4] - 2026-11-20

### Fixed
- **No more "0 hours, 0 tracks" lines in Playlist airings.** Every time one show
  handed over to the next, the station wrote down a stretch that was opened and
  closed in the same second, so the report printed a line that ran for no time and
  played no songs. Those lines are no longer created, and the ones already in the
  log no longer appear in the report. A stretch that really aired something is
  untouched.

## [1.7.3] - 2026-11-20

### Fixed
- **The music charts now actually show a show day (1.7.2 was not enough).** 1.7.2
  taught the reports to count songs played inside a show, but a second filter — the
  one that keeps ads, PSAs, legal IDs and liners out of the charts — could only look
  at songs the playlists had fed, so it threw those show songs away again and the
  charts still came up empty. It now looks wherever the song's file is recorded.
  Nothing else changes: ads, underwriting, IDs and liners are still excluded exactly
  as before, and a whole pre-recorded programme still does not appear as songs.

## [1.7.2] - 2026-11-20

### Fixed
- **"What kind of music played" no longer goes blank on a show day.** The music
  mix (plays by genre), artist airplay and play census reports only counted
  songs the rotation fed, so on a day when a show held the air they showed
  nothing at all — on 19 Nov 2026 the station logged 359 songs and all three
  reports were empty. A song is now counted because it actually aired and the
  station knows which file it was, whatever the hour was labelled. The reports
  also pick up songs played inside a show built from a `.lst` file or a folder,
  which they previously could not tie to a library file at all. Songs aired
  before this version still cannot be shown in the genre and artist charts —
  the file they came from was never recorded at the time — but the play census
  fills in for them, and everything from this version on is complete. A whole
  pre-recorded show played as one file is still excluded, because it carries no
  per-song artist or genre.

## [1.7.1] - 2026-11-20

### Added
- **Settings > Library index**: what the indexer is doing (scanning / idle, last finish, songs found, what the last pass changed) and a **Reindex the library now** button. The button asks the worker rather than scanning in the web process, so it can never become a second writer on the library; the worker picks the request up within seconds instead of waiting out its interval. A reindex only reads the share.
- **The Playlists page now shows what will actually play.** It opens on a
  table of every playlist with its song count, how many of those songs can no
  longer be found, how many are not in the library index yet, and the share
  that will be skipped — worst first, with the playlist that is on air pinned
  to the top. Click a playlist and its unplayable rows are marked in place.
- **New section: Missing files.** Every song a playlist points at that cannot
  be found, grouped by the folder it came from with the complete path, so the
  folder can be restored from the NAS recycle bin. Where the library only has
  one credible match elsewhere it says "probably moved to …" and names it — it
  never guesses between several, and it never calls a file deleted.
- **New section: Library health, and two reports to match** ("Missing files —
  what will not play" and "Library index — snapshot"). They answer "is the
  library reachable right now, how much music is there, when was it last
  scanned, and what is dark" — and if the music folder cannot be reached they
  say so instead of reporting the files as deleted.
- **Playlist totals are no longer wrong after a library move.** The duration
  lookup compared paths letter for letter, so a playlist whose files were
  indexed under a slightly different spelling reported every song's length as
  unknown. It now matches the same file however the path is written.
- **Settings → Library path aliases (advanced).** When the music library moves, or the
  share ends up known by a name this PC cannot resolve, every song stored with the
  old path is skipped. This card re-points that old start of the path at where the
  files live now, so a song that could not be found plays again — nothing on disk
  is renamed, copied or deleted, and a file that is genuinely gone is still skipped
  exactly as before. It applies the moment you save (no restart) and is remembered
  across restarts. Only the admin can change it.
- **Every release now publishes a checksum of its installer.** The releases page
  carries `StudioFire-Setup-<version>.exe.sha256` next to the download, and the same
  hash is printed in the release notes. Run
  `certutil -hashfile StudioFire-Setup-<version>.exe SHA256` after downloading and
  compare — if the two match, the file is exactly the one we built. It matters
  because the installer is not yet code-signed, so Windows asks you to click past a
  warning: this is how you check what you are about to run.

### Fixed
- **Pausing the station now pauses the spot timers too.** A DJ plugs a
  laptop into the board and runs their own show with StudioFire paused, then
  hands the air back. Before this, the ads and IDs that came due during the
  show were queued up in the background and played back to back on resume —
  an hour off air meant four spots in a row at a 15-minute interval. Pausing
  now stops the spot clock as well as the audio: nothing is queued while you
  are off air, and each timer carries on from where it stopped when you go
  back on air, so the wait for the next spot is exactly what it was when you
  paused. The Upcoming spots card shows a held timer as "held — in 8m"
  instead of counting down. Spots set to a time of day still follow the clock
  (a :00 legal ID belongs at :00, so a show spanning it is not ours to air),
  and a one-off spot whose time passed while paused still airs once when
  playback resumes.

## [1.7.0] - 2026-11-17

### Added
- **Settings now has a Playlists card: set the everyday playlist and the emergency
  playlist in one place.** The first picker is the default rotation — the playlist that
  is always on air and that every scheduled show hands back to when it ends (the same
  slot as "Put on air" on the Playlists page, so the two can never disagree). If that
  slot is ever empty, the card says so in red instead of the On Air screen showing a
  blank with no explanation.
- **An emergency playlist that keeps its own local copy.** Pick a playlist under
  "Emergency playlist — if the music stops" and StudioFire copies its tracks onto the
  PC, so if the music folder or the network goes away the station plays real music
  instead of leftover cached clips. The copy is capped at 2 GB / 500 files, your own
  files in that folder are never touched or overwritten, and the card shows how many
  tracks are copied and when. "Refresh the local copy" re-copies after you edit the
  playlist. If the music folder is only partly reachable — which is what a failing
  share usually looks like — the copy it already holds is kept rather than trimmed,
  and the card says so.

### Fixed
- **Deleting a playlist can no longer leave the station pointing at nothing.** A
  deleted playlist that happened to be the everyday rotation left an empty slot
  behind — which is how one station aired an hour and a half of public-service
  announcements with nothing on screen to explain it. Deleting a playlist now clears
  both slots and removes its local emergency copy.
- **A newly copied emergency playlist is used straight away.** The audio engine only
  read the emergency folder when it started, so a copy made while the station was on
  air stayed invisible until a restart. It now notices the folder changing, without
  re-probing every file.

## [1.6.6] - 2026-11-10

### Fixed
- **A brand-new install no longer plays a constant tone.** Before any music was added,
  the safety net had nothing to fall back on and dropped straight through to its very
  last resort - a 600 Hz tone, looped at full volume, forever. (A Reddit user installed
  it, heard that tone, and uninstalled.) The last-resort tone is meant for a station
  that **lost** its programme, so it now only plays once the station has actually aired
  something. A fresh install stays quiet and says so: a yellow **NOTHING TO PLAY YET**
  banner on the On Air screen points at setup instead.
- **"Keep a local emergency copy filled from my library" now actually fills it.** The
  wizard saved the answer and nothing ever read it, so that folder stayed empty and the
  safety net skipped it. Setup now copies a handful of tracks from your library into it
  (once; a folder you have filled yourself is never touched), and the installer ships
  the `assets` folder those clips are seeded from.
- **An update no longer switches the library scan off.** When a box restarted after an update, two parts of StudioFire both tried to upgrade the database at the same moment - one won, the other stopped with an error - and the screen still said everything was healthy while new music stopped showing up in search and in **Fix broken file paths**. Now only one part upgrades the database and the other waits for it, and an update only reports success once that part is still running a few seconds later.

## [1.6.5] - 2026-11-08

### Fixed
- **"Fix broken file paths" now actually repairs a song that moved inside your music
  folder, and lands on the song's real new home.** When a folder is renamed or moved on
  the NAS, every playlist that points into it keeps the old path, so those songs are
  skipped - and the repair button reported **0 re-pointed**, because the stale path was
  still inside the music folder and the check only ever looked at paths outside it. It
  now uses the library index to tell a file that has gone from a path that was simply
  never scanned, and finds where the file went: it prefers the copy sitting in the same
  album/artist folder (so a re-named artist folder or a re-encoded track is matched by
  its folder, not just its name), falls back to the file name alone for a folder that
  was flattened or newly created, and - when the only song with that name is clearly a
  **different recording** (its length and size both disagree) - leaves the entry alone
  rather than put the wrong song on air. It still never guesses when the same name is in
  two folders, never re-points into the `_Duplicates` quarantine folder, and (on the
  on-air PC, where the music share is reachable) confirms the file is really there
  before changing anything and heals a restored song in place. It also recognises the
  same track stored under a different file type or with a "(1)" copy marker - the
  library has been through several transcodes - so a song that is still on the disk is
  found instead of being reported missing. A second press changes nothing.

## [1.6.4] - 2026-11-07

### Added
- **The royalty report is now a button, in the format SoundExchange asks for.**
  Reports → **Royalty report** builds the Report of Use for a month (or a
  quarter, for the two sample options), shows **READY TO FILE** or **NOT READY**
  with the reasons, and hands you one zip: the filing itself (plain text, pipe
  delimited, caret quoted, exactly the 37 CFR 370.4 layout), a review
  spreadsheet, the per-song track log, the warnings sheet and an attestation to
  sign.
  * The station's name, contact details, category and reporting option live in
    **Settings → Streaming → Royalty reporting** — nothing is hard-coded for one
    station any more.
  * It refuses to run without a service name, and it never fills the
    performances column with a play count.
  * Play counts appear only in the quarterly listening-hours format, where the
    rules ask for them.
- **Deleting a spot rule can no longer silence your IDs and underwriting by
  accident.** It was one click on a ✕ with no warning — which is how a station
  can end up with no legal IDs and no paid credits airing for a day while the
  music keeps playing and nothing looks wrong. Now:
  * deleting asks you to confirm, and removing the **last** legal-ID or
    underwriting rule needs you to type `DELETE`;
  * a deleted rule is kept for **72 hours** so you can Undo it (same rule, same
    place);
  * the On Air screen shows a red warning whenever **no spot rules are running**.
- **The Studio health pill now tells the truth.** It used to show green from a
  pile of independent checks, so it could be green while quiet air, a stopped
  engine or an empty spot policy was the real story. It is now one verdict —
  **OK**, **Check** or **FAULT** — and clicking it lists the reasons: audio
  silent, engine not feeding, no spot rules, no legal-ID rule, music library
  unreachable, or songs missing from the playlist.
- **Songs missing from a playlist are now visible instead of silent.** If a
  file has moved or been renamed, StudioFire always skipped it and only wrote a
  line in a log file. The On Air screen now says how many songs are missing from
  the playlist on air (hover for the names), and the health pill warns while it
  is happening.

### Changed
- **In-app Help corrected in three places.** It said spot rules were edited on
  the Schedule page (they are on **On Air**), that green meant "you're fine" and
  that nothing on the screen could take the station off air (both untrue — a
  deleted spot rule takes IDs and underwriting off air), and it promised a
  legal-ID gap report that does not exist yet. The words now match the product.

## [1.6.3] - 2026-10-30

### Added
- **Shuffle now shows you that it happened.** Reordering a playlist into a random
  mix always worked, but the button gave no answer — so it looked like nothing
  had happened and it was easy to press again and again. Now you are asked to
  confirm, StudioFire replies **Shuffled — the running order is now random**, and
  a **Shuffled** badge stays beside the playlist name on the On Air screen and on
  the playlist's own page until you drag the songs into a different order yourself.
  The new order still takes effect after the song that is playing, so nothing is cut
  off mid-song.

## [1.6.2] - 2026-10-30

### Added
- **The song line StudioFire sends to the stream host now carries the report
  fields, not just artist and title.** The line used to be
  `Artist - Title`; it is now
  `Artist | Title | Album | Label | ISRC`, which is the shape your stream host
  asks for when it builds the listening report it files for you. Listeners are
  not shown the raw line: the host splits it and shows the artist and title as
  before. Two rules worth knowing:
  * An unknown value keeps its place as an empty slot rather than being
    dropped, so the columns stay lined up from song to song. ISRC is often
    empty (a small share of the library carries it) and that is expected.
  * A `|` inside a song title is replaced with `/` before sending, because it
    would otherwise push everything after it into the wrong column.
  The line is editable under **Settings > Streaming > What the file says**, and
  leaving it blank restores the default. Setting it to
  `{artist} - {title}` puts the old line back exactly, without a reinstall.

### Fixed
- **A legal ID or top-of-hour item is no longer skipped when a song runs
  straight across the hour.** Items set to run at a clock minute used to be
  eligible for only that one minute, so if the programme was mid-song the item
  never went out. It now stays eligible for **five minutes after** its mark and
  goes out at the next opening. It never airs early, and it still airs only
  once per mark - a second item scheduled for the same mark cannot make the
  first one repeat.

## [1.6.1] - 2026-10-27

### Added
- **A proper StudioFire icon, everywhere.** StudioFire now has a dark-theme logo
  icon — on the app window and taskbar, as the web favicon and the phone/tablet
  home-screen icon, in the Start menu, on the installer itself and on every
  shortcut the installer creates. An existing install picks it up for app
  shortcuts the next time StudioFire is updated; the installer creates them fresh.
- **Start StudioFire and Quit StudioFire shortcuts on the desktop.** The desktop
  can now carry two shortcuts, both wearing the StudioFire icon. **Start
  StudioFire** brings the playout stack up and is safe to press if it is already
  running. **Quit StudioFire** stops the stack — the station goes off air until
  somebody starts it again, so it is deliberately a two-step, plain-named icon
  rather than something buried in a menu. The installer offers both as an optional
  task; on an existing install, run
  `powershell -NoProfile -ExecutionPolicy Bypass -File scripts\make-desktop-icons.ps1`
  once (add `-AllUsers` for the shared desktop, `-Remove` to take them off).

### Changed
- **The play journal names the source file.** When a track ends or fails, the
  journal now records the library path on the NAS as well as the local
  pre-cached copy. A song that will not play can be named in plain words
  instead of guessed at from an opaque hash.
- **Documentation caught up with the software.** The manual built into the app
  (Help) now covers the now-playing file and song titles on the website player,
  the monthly SoundExchange report of use, and the two desktop shortcuts — with
  the warning that one of them stops the station. The Operator's Guide carries
  the same material.

## [1.6.0] - 2026-10-24

### Added
- **Now-playing file for the stream encoder (the song titles on the website).**
  StudioFire now writes the song that is on air into a plain text file every time
  the track changes. Point it at the file your streaming encoder already watches
  — for example BUTT on the stream PC — and the website player starts showing
  song titles with nothing else to set up. Configure it under **Settings →
  Streaming → Now-playing file**; use the full network path
  (`\server\share\...`) rather than a drive letter, and press **Write the
  current song now** to test it without waiting for the next track. The live
  monitor shows the last title written and flags a failed write. If the file
  cannot be written the station keeps playing and the monitor says why — nothing
  about this can affect the audio. Accented names are simplified (Björk appears
  as "Bjork") because the streaming server garbles anything else.
- **SoundExchange royalty report.** StudioFire can now build the monthly report a
  station owes SoundExchange for its internet stream, from the records it already
  keeps of what actually aired. Run it for a calendar month and it writes three
  files: the report itself (service, artist, title, album, ISRC, label and
  performances, in the order the regulation asks for them), a full track log —
  every song with the exact time it started, kept as the evidence behind the
  report — and a short warnings file listing anything it could not fill in.
  Advertisements, station IDs, PSAs and underwriting are left out by design. Two
  things it will never invent: it does not guess a song's ISRC or record label,
  and it does not use "how many times it played" in place of "how many people
  heard it" — the listener totals have to come from the streaming host.
  Command: `python -m services.core.sx_report --month 2026-09 --out reports`.
- **Song titles can be published to the stream.** StudioFire can send the
  on-air artist and title to the streaming server as each track starts, so the
  website player shows what is playing and the streaming host has a record of
  what it carried. **Off by default**, and it needs the streaming host's admin
  credentials before it can do anything; it never blocks or delays audio.
  Accented names are simplified before they go out (Björk appears as
  "Bjork") because the streaming server garbles anything else — a plain
  spelling reads correctly, a mangled one does not.
- **Streaming settings and monitor (Settings → Streaming).** A new section where
  the target streaming address, the mount name and the stream host's
  username/password are entered once, with a switch to turn the title sending on
  or off. Below it, a **live monitor** answers the only question that matters:
  what a listener actually sees. It shows the last title StudioFire sent and
  whether it succeeded, what the streaming host reports, what a listener's player
  receives, and how many people are listening right now — refreshed every few
  seconds. A **Send a test title** button pushes one test through the same path a
  real track uses, so "does it work?" is answered without waiting for a song
  change. The password is write-only: it is never shown back on screen.

## [1.5.1] - 2026-10-05

### Added
- **Help menu and a built-in manual.** A new **Help** link in the top bar opens
  the StudioFire Operator's Manual — a plain-English guide to running the
  station: the On Air screen, playing music, spots and IDs, reports, settings,
  and what to do if something looks wrong. It is built into the app, so it works
  with no internet, and it is on every screen.
- **"What's new" inside Help.** The manual's **What's new** section shows what
  changed in the version you are running and the ones before it (newest first).

## [1.5.0] - 2026-10-03

### Added
- **Library duplicate cleanup.** Settings now links to a **Duplicate cleanup**
  page. Press **Find duplicates** and StudioFire lists every song that appears
  more than once in the music library, side by side, with its size and length.
  Tick the copies you want to keep; everything you leave unticked is **moved** —
  never deleted — into a `_Duplicates` folder inside your music library, with a
  manifest so any file can be put straight back. Songs used by a playlist, a
  show or a spot, or held in a station folder, are protected and never moved.

## [1.4.0] - 2026-10-03

### Added
- **Shuffle button on the playlist editor.** Open a playlist and press the new
  **Shuffle** button to reorder it into a random mix, so a playlist no longer
  plays in the exact same sequence every time. The new order is saved straight
  back to the playlist's `.lst` file, the same as any other change.
- **Shuffle button on the On Air screen.** The playlist card on the On Air page
  (the list of what's playing and what's next) now has its own **Shuffle**
  button, so you can reshuffle the rotation right where you are watching it.
  The current song keeps playing; everything coming up is shuffled and the new
  order is saved to the playlist. The button is off while a show is on air.
- **Choose 12-hour (AM/PM) or 24-hour (military) time.** Settings now has a
  **Clock & time format** option. It changes every clock StudioFire shows — the
  clock in the top bar, the On Air history, reports, the schedule calendar and
  the show labels. It starts on 12-hour (AM/PM) and the operator can switch to
  24-hour at any time.

## [1.3.3] - 2026-09-29

### Added
- **Auto-start that keeps the station on air: `scripts\install-autostart.bat`.**
  Run it as Administrator on the box and the station comes back by itself after a
  power bump or a Windows restart, with the sound still working and nobody at the
  keyboard. It turns on Windows autologon for the station account and creates two
  scheduled tasks: one that starts `start-all.bat` shortly after that account logs
  in, and a watchdog that checks every 5 minutes and restarts the stack if it stays
  unhealthy twice in a row. Add `-check` to see exactly what it would do without
  changing anything; `scripts\remove-autostart.bat` undoes it.

### Changed
- **`install-services.bat` now refuses to run on a station.** A Windows service runs
  in session 0, which has no audio device: the engine starts, plays nothing, and the
  old script still reported success while `services.msc` showed the service Running.
  It now stops and points you at `install-autostart.bat` instead. If you genuinely
  want the services on a box that never makes sound, pass `-i-understand-no-audio`.
- `DEPLOY.md` no longer recommends services as the production setup for a station —
  see `docs/AUTOSTART-CONSENSUS.md` for the evidence and the reasoning.

## [1.3.2] - 2026-09-29

### Changed
- **Auto-start is now one .bat, and it doesn't leave the fiddly part to you.**
  `scripts\install-services.bat` (run as Administrator on the on-air PC) registers
  the three services so they start at boot and restart themselves if they crash,
  asks for the Windows account the station should run as, then starts them and
  reports which ones came up. Add `-check` to see exactly what it would do with no
  changes at all. The Log On account matters because a Windows service session has
  no drive letters, no user profile and no NAS credentials — run as LocalSystem and
  the station comes back and finds no music. If Windows refuses the account or the
  password the script says so instead of leaving you with services sitting Paused.
  It also stops any console-mode stack first, so you can't end up with two engines
  on one station.

## [1.3.1] - 2026-09-29

### Fixed
- **Spots (legal IDs, PSAs, ads, jingles) that fired but never actually played.**
  A fired spot was correctly handed to the player, but a housekeeping pass could
  briefly forget about it and then delete its ready-to-play copy from the local
  cache before it reached the air — so the spot was silently skipped and the next
  song/show played instead (seen on the reference station's on-air PC on 2026-09-29: rules fired
  every hour but nothing aired). StudioFire now holds on to a just-queued spot or
  cued track until the player confirms it, so it can't be dropped before it plays.

## [1.3.0] - 2026-09-29

### Added
- **A "What's new / Change log" section in Settings.** It shows the version your
  station is running, what changed in it, and the versions before it (newest
  first, older ones fold open) — so after an update you can see exactly what came
  in without having to ask. Nothing to set up: it reads the change log that
  already ships with StudioFire.

## [1.2.0] - 2026-09-29

### Fixed
- **The station no longer needs a mapped drive (like `Z:`) to find its music,
  playlists, station IDs, PSAs or ads.** A mapped drive only exists while
  someone is logged in, so after a reboot or a Windows update the station could
  come back up without it — and then the file browser showed only `C:\`, the
  station folders in Settings read "does not exist", and scheduled items could
  silently miss their windows (on 2026-09-29 a Windows-update reboot dropped the
  drive on the on-air PC and the legal-ID, PSA and underwriter rules missed
  every window for the rest of the afternoon). StudioFire now finds those files
  through the music library's own address instead of the drive letter, so
  playlists, shows, IDs and PSAs keep working whether the drive is mapped or not.
- **The file browser can now reach the music library even with no drive
  mapped.** At the top level the picker lists the library itself alongside the
  local drives, so you can always browse to your music and your `.lst`
  playlists. Opening a path that was saved with a drive letter (e.g. `Z:\...`)
  also works when that drive isn't there any more.
- **Restarting or updating re-connects the drive automatically** when the
  station has a `config\drive-map.bat` — every way StudioFire starts or restarts
  now runs it first (previously only the Windows-service path did). If the
  mapping fails, the station still starts; playback is never held up by it.

## [1.1.0] - 2026-09-27

### Added (operator feedback from the reference station, 2026-09-25)
These came from John after the first live show on the new system.
- **Songs crossfade.** In the last 4 seconds of a song, the next song
  starts underneath it and rises while the old one falls, with no gap and no
  dip in the middle (an "equal-power" fade, so the overall loudness stays
  steady all the way through). PSAs, ads and station IDs are never faded. One can start
  over a song's fade-out, but it plays at full volume from start to finish,
  and the song after it starts the moment it ends, at full volume.
  Emergency filler is never faded either. Skip is still an instant cut, and
  "Stop after current song" lets the song finish fully before it stops. The
  crossfade length is set in `config.json` under `engine` → `crossfade_sec`
  (0 turns crossfading off, so items play back to back).
- **Program Output meter (VU) at the top of the On Air page.** Live left and
  right levels of what the station is sending to the sound card, with
  green/amber/red zones, peak-hold marks and a peak readout in dB. If the
  station goes silent while on air for 8 seconds, the meter card turns red
  and says so. The level is measured without changing the audio. If the meter
  can't run, it says "Meter offline" and the music plays on normally.
- **Redesigned Now Playing card:** bigger title, a progress bar, the
  playlist/show line, and the Stop, Skip and Stop-after buttons stacked on the
  right. The card's edge is green while on air and grey when stopped.
- **Search spots by name.** Type in the new search box above Upcoming Spots
  to find a spot by its name, schedule, or file/folder.
- **Date next to the clock** at the top of every page (e.g. "Fri, Sep 25").
- **Now Playing shows the playlist.** The card now shows which playlist or
  show is on air, how many songs are left, how much time is left, and roughly
  when it will end.
- **Song count and run time for playlists.** The playlist page shows how many
  songs it has and how long it plays, and each song shows its length. Songs
  whose length isn't known yet are counted separately; their length fills in
  automatically the first time they're readied for air.
- **File browser on the playlist page.** Open any folder the studio PC can
  see (NAS included) and use **+ Add** to add a song to the playlist or
  **▶ Next** to play it right after the current song. There's also an
  "Add all songs in this folder" button. It reopens the last folder you used.
  Adding songs no longer reloads the page, so you can add several in a row.

- **StudioFire can update itself from GitHub.** Settings → **Software
  updates** shows your version and whether a newer one has been published,
  with its release notes, and a green **⬆ Update** pill appears on the On
  Air page when one is available. An admin presses **Install update**
  (StudioFire never installs anything by itself). It backs up first,
  restarts only what the update changed (most updates don't interrupt the
  music at all), and if the new version doesn't start properly it puts the
  old one back by itself. You can also run **Update StudioFire from GitHub**
  from the Start menu.

### Changed
- **The On-Air schedule's "Up next" list is in true air order.** Each entry
  now starts with when it will actually air next (e.g. "▶ Tomorrow 6:00 AM").
  Before, every one-time show was listed ahead of every repeating one, so a
  daily 6 AM show could appear below something scheduled for next week.
- **Better on smaller monitors.** The On-Air schedule and Upcoming Spots
  lists wrap long names, and their buttons move under the text instead of
  getting cut off. The Now Playing buttons shrink to fit, and the History/Log
  column moves below the main area on screens narrower than 1440 pixels. The
  clock no longer overlaps the menu.
- **Calendar names stay in their box.** Long show names wrap inside the day
  box instead of spilling into the next day or getting cut off.
- After an update, the page picks up the new layout by itself. Before, the
  browser could keep showing the old layout until you did a hard refresh.

### Fixed
- Saving a playlist from StudioFire no longer blanks out the song lengths
  stored in its .lst file.
- A playlist containing a file name with an unusual character (e.g. "√")
  no longer breaks when saved. The character used to be turned into "?", and
  that song would then never play again.
- A malformed length in a .lst file (e.g. "-2") no longer causes that line's
  song to be skipped.
- Playlists made on another computer now play on this one when a path alias
  is set up (`path_aliases` in config.json). Aliases used to apply only while
  importing a playlist, so a rotation that was already saved could fail to
  play and drop the station into emergency filler.
- If the audio engine is stopped abruptly (e.g. Ctrl+C in its window), its
  player no longer keeps running in the background and gets mixed up with the
  next engine.
- Recovery after the audio player crashes is faster: it no longer waits 2
  seconds on a player that's already gone.
- Closed a race in the web control room's feeder (P2) where an operator
  cueing a song ("Play Next"), firing a station ID/ad, or editing the live
  rotation at the same moment the system was pulling fresh songs from the NAS
  could silently vanish: the cued item would be dropped from bookkeeping and
  its just-copied local file deleted while it was still queued to play. The
  song would just never air, with nothing showing an error. All feeder
  bookkeeping is now serialized so this can't happen. A newly-cached file
  also can't be deleted for at least 10 minutes no matter what, as a second
  safety net.
- A failed ad/station-ID insert (e.g. a brief network hiccup) no longer
  silently gives up that spot's time slot — it now retries for up to 10
  minutes before finally logging it as missed, so a real network blip
  doesn't quietly cost a sponsor their ad play.

### Changed
- The system now only queues a few songs ahead in the live player (was ~45
  minutes' worth) — the 45-minute local cache is unchanged and still fully
  protects against a NAS/network outage (the player's own emergency filler
  reads straight from that cache), but now the on-air queue reflects reality
  almost immediately instead of lagging up to 45 minutes behind edits.
  Configurable via `core.feed_ahead_tracks` in config.json (default 3).

## [1.0.0] - 2026-07-30

First public release. StudioFire has been on air 24/7 at the reference station
since July 2026 —
everything below is running in production at a real FM station.

### Added
- Audio Engine (P1) complete first cut: plays music continuously and recovers by itself.
  - Never-silent failover: if the next song can't play, the engine instantly falls back to
    the emergency folder, and if that fails too, to a built-in backup sound.
  - Watches itself every second and auto-restarts the audio player if it hangs or crashes.
  - Remembers exactly where it was across restarts (including emergency mode).
  - Keeps a tamper-proof log of everything that aired, even if the rest of the system is down.
  - Local control connection for the upcoming web interface (play queue, skip, pause/resume).
- Torture-test harness: deliberately abuses the engine (floods of bad commands,
  files corrupted or deleted mid-song, the audio player killed five times in a row)
  and verifies the air never goes quiet for more than 2 seconds. Includes a long-run
  "soak" mode for the 72-hour burn-in before go-live.
- Web control room (P2) first cut: sign in from any device on the studio network.
  - On Air page: what's playing now, what's coming up, big PAUSE AUTOMATION /
    RESUME and Skip buttons, and studio health tiles (music library reachable,
    disk space, library index).
  - Playlists: create, edit, reorder, duplicate, and "PUT ON AIR" with one click.
    Playlists can include smart items: "newest file from a folder" (syndicated
    shows) and "rotate through a folder" (ad spots).
  - "Play Next": cue any song to play right after the current one.
  - First-run setup page creates the admin account; operators get their own logins.
- Behind the scenes: songs are copied from the NAS to a local cache before they
  air, so a network hiccup can never interrupt a song mid-play. Everything that
  airs is recorded permanently for sponsor/as-aired records.
- Library indexer (P3): scans the NAS music share in the background and keeps
  the search index fresh without hammering the network.
- Import your old ZaraRadio playlists: upload a .lst file on the Playlists
  page and it becomes a normal StudioFire playlist. Paths written on another
  computer (like \\NAS\Music) are automatically translated to where
  the music lives on this machine.
- Big blinking ON AIR light at the top of the screen: glows red while audio is
  actually going out, goes dim to OFF AIR when paused or nothing is playing.
- Now Playing shows the real song name (not a cryptic cache filename) and the
  time: how far in, how long the song is, and how much is left.
- History / Log panel on the On Air page: a live as-aired record of what
  actually went out (song started/ended, spot played, filler), colour-coded
  and timestamped, straight from the play journal. The On Air screen is now a
  two-zone cockpit — work area on the left, the log rail down the right.
- Spots — Station IDs, ads, jingles, PSAs — now schedule themselves between
  songs. A new "Upcoming spots" column on the left of the On Air page shows
  what's coming with a live countdown. Add a rule pointing at one of your
  Settings folders and choose when it fires: every N minutes, at set minutes
  past the hour (e.g. a legal Station ID at :00), a one-off date/time, or a
  manual "Play now" button. Files rotate evenly through the folder, and every
  spot slots in at the end of the current song so music is never cut off.
- Schedule and cue whole playlists from the On Air page. The right-hand
  "Playlists on air" panel shows what rotation is on now and an "Up next"
  list of shows coming up. Add a playlist with a start time and it takes over
  automatically at that time (at the next song boundary); leave the time blank
  and press "Start now" when you want it. A show plays once through, then hands
  back to your regular rotation — with a red "SHOW ON AIR" banner while it runs.
- The "Coming up" list on the On Air page is now hands-on: click any song for
  Play now / Cue next / Remove, or drag songs up and down to reorder the queue
  on the fly. The song playing right now is never disturbed by these edits.
- Reports page: pick a date range and see exactly what aired — everything, music
  only, or spots only (Station IDs / ads / PSAs, i.e. proof of performance) — with
  a one-click CSV export for affidavits/logs. Built from the as-aired play journal.
- Global library search on the On Air page: search your whole music library and
  drop any song in live with "Insert Next" — a one-off cue that plays right
  after the current song, without touching the saved rotation playlist.
- A big live clock in the top bar (every page) — radio runs on the wall clock.
- Studio health moved to a small colored badge at the top (next to Sign out).
  It's green when all is well, turns yellow or red if anything needs attention;
  click it to drop down the details (music library, disk space, index).
- Settings page (admin only): point StudioFire at your station folders —
  Shows, Advertisements, Station IDs, Jingles, PSAs — with a built-in folder
  browser, no typing paths. These will drive automatic scheduling next.
- EMERGENCY button on the On Air page: one press puts the emergency filler on
  air immediately and keeps it there — the automation will NOT sneak back in —
  until you press RESUME NORMAL. Survives restarts of the audio engine.
- Backup & restore on the Playlists page (admin only): download one file with
  every playlist in it; restore it later on this or another machine. Restoring
  never overwrites — same-named playlists come back as "(restored)" copies.
- Emergency audio no longer needs hand-picked filler files. If the emergency
  folder is empty, the engine plays real music from its local song cache
  instead — listeners hear normal songs, not a repeating clip. (Adding files
  to `assets\emergency\` still works and takes priority — useful for station
  IDs or "technical difficulties" messages.)
- A Windows installer (installer\StudioFire.iss + build_payload.py): one
  setup.exe that bundles Python, mpv, and NSSM — nothing to pre-install on a
  customer PC. The wizard asks for the station name and music folder, can
  register the auto-restarting Windows services, and opens the firewall for
  the web GUI. Upgrades keep the existing config and data.
- A ⟳ "restart everything" button next to the ON AIR light (and restart-all.bat)
  to manually cycle all services during testing. Guarded by a config flag
  (allow_gui_restart) so it can be turned off on the on-air PC.
- Now Playing and the History / Log now show the real Artist / Album / Song,
  read straight from each song's tags (via its cached copy) — no more cache-hash
  gibberish in the log, and track times are accurate too.
- "Fix broken file paths" on the Playlists page: many playlists (imported before
  the NAS move) point at old locations — this repoints each stale track to the
  real file in your library, matched by name. No re-import needed.
- Google Analytics (GA4) usage telemetry in the web GUI, so we can see which
  features stations actually use. The station name is attached to the data.
  It never affects playback and the GUI works identically with no internet.
  A station can opt out (or use its own GA property) with
  `"core": {"ga_measurement_id": ""}` in config.json. See "Telemetry & privacy"
  in the README.
- Small fixes from first hands-on use: pressing Enter now creates the
  playlist, and empty inputs tell you what to do instead of doing nothing.
- Project scaffold: four-service layout (engine / core / worker / poller), config schema,
  logging locations, and planning docs (PLAN.md v0.3).

### Changed
- Playlists now work exactly like ZaraRadio: every playlist IS a .lst file on
  disk. "Open a playlist" is a file explorer — browse to any .lst (including
  your old Zara ones) and open it; every change you make saves straight back
  to that same file, so Zara and StudioFire can share the very same playlists.
  If a file was edited outside StudioFire, opening it picks up those changes.
  Deleting a playlist deletes its file. New playlists are saved into the
  "Playlists folder" (Settings). The editor shows which file it's saving to.
- The Playlists page is now just two simple actions: open a playlist (file
  explorer) or start a new one. Duplicate, Delete, and PUT ON AIR live inside
  the playlist editor, where you can see exactly what you're acting on. The
  full playlist export/restore moved to Settings (admins only).
- On Air controls are simpler and clearer. The 🚨 EMERGENCY button is gone;
  the three buttons are now GO / STOP — On Air (one master switch: STOP takes
  you off air immediately, GO puts you back), Skip Song, and Stop after
  current Song (finishes the song that's playing, then goes off air with the
  next song cued and ready — press GO to continue). Automatic emergency filler
  still kicks in on its own if the playlist ever can't continue.
- The middle On Air list now follows whatever is actually on air: when a show is
  playing it shows the SHOW's playlist (with the on-air song marked), and it goes
  back to your rotation when the show ends — so the list always matches Now
  Playing. It's read-only while a show is on air (you edit your rotation, not a
  one-time show), with a "SHOW ON AIR" badge.
- Scheduled shows now always take over at their time (a running show ends early),
  so a long show can't block later scheduled programming; a "Stop show" button
  ends a show and returns to the rotation. Start now (cut immediately) vs Cue
  next (after the current song) are separate per-entry actions.
- The rotation list now pins the on-air song to the top (it stays stuck there as
  you scroll) and hides the songs already played this pass, so you can always see
  where you are and what's coming. Reordering applies to the upcoming songs.
- Library search now finds your whole indexed library, including deeply nested
  Artist/Album/Song folders, and still lists tracks a scan flagged as unreachable
  (marked "offline?") so a flaky NAS can't hide them from search.
- Indexer no longer flags tracks missing when their folder simply couldn't be
  read this pass (slow/hidden NAS subfolder) — only when the folder was readable
  and the file was genuinely gone. Prevents a bad scan from wiping the library.
- The On Air cockpit now uses the full width of a wide monitor instead of a
  cramped 1600px centre column: the rotation and History panels get real room,
  the spot rows stop wrapping, and song titles fit on one line. (Other pages
  keep their comfortable reading width.)
- The middle On Air column now shows the WHOLE rotation playlist (not just the
  pre-cached next ~10), with the song that's on air marked and auto-scrolled
  into view, and a search box to jump around a long list. Drag to reorder or
  remove a song and it's saved to the playlist for good — and the change takes
  effect on air immediately (the current song keeps playing; everything after
  it re-syncs to your edit). No more editing a throwaway buffer.
- The On Air page got a professional facelift: the StudioFire logo now sits in
  the top-left, the three columns (Upcoming spots, Coming up, Playlists on air)
  have room to breathe instead of feeling cramped, section headers are cleaner,
  and the long "Coming up" list scrolls within its panel so the page stays tidy.

### Fixed
- Intermittent errors on every page under load — the database connection wasn't
  safe to hand between the web server's worker threads. Fixed.
- A rare file-lock error while caching songs ahead (which also quietly skipped a
  feed cycle now and then) is gone.
