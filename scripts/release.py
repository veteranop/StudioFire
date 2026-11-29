"""Publish a StudioFire release to GitHub — the update channel every deployed
station pulls from (services/updater.py, Settings -> Software updates).

    python scripts/release.py 1.1.0 --dry-run     # show what would happen
    python scripts/release.py 1.1.0               # do it

Steps (stops at the first problem, before changing anything):
  1. On `main`, clean working tree, in sync with origin/main.
  2. 1.1.0 is newer than VERSION and every existing tag.
  3. CHANGELOG.md has entries under "## [Unreleased]" — they become the
     release notes operators see before they press Install.
  4. Runs the full test suite (tests/test_*.py) unless --no-tests.
  5. Renames the Unreleased section to "## [1.1.0] - <today>", writes
     VERSION, commits "Release v1.1.0", tags v1.1.0, pushes both, and
     creates the GitHub release (needs the `gh` CLI, logged in).
  6. Publishes the installer's SHA-256 — attached as
     `StudioFire-Setup-<version>.exe.sha256` and printed in the notes, so an
     operator can verify the download before running an unsigned .exe.
  7. Checks the public surfaces against the release it just cut: the
     version labels on studiofire.io must name this release, and the
     Operator's Guide version is reported if it lags. A release is not
     done until the website says so (Mark, 2026-11-28).

The VERSION in the tagged commit MUST equal the tag — the updater refuses a
release where they differ, so always release with this script.
Developer tool: runs only in a git checkout.
"""
import argparse
import datetime
import hashlib
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from services.updater import parse_version  # noqa: E402

CHANGELOG = os.path.join(ROOT, "CHANGELOG.md")
UNRELEASED = "## [Unreleased]"


def git(*args, check=True) -> str:
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                       text=True)
    if check and r.returncode != 0:
        sys.exit(f"[!] git {' '.join(args)} failed:\n{r.stderr.strip()}")
    return r.stdout.strip()


def fail(msg: str) -> None:
    sys.exit(f"[!] {msg}")


def split_unreleased(text: str) -> tuple[str, str, str]:
    """(before, unreleased body, after) around the [Unreleased] section."""
    i = text.find(UNRELEASED)
    if i < 0:
        fail(f"CHANGELOG.md has no '{UNRELEASED}' heading")
    start = i + len(UNRELEASED)
    m = re.search(r"^## \[", text[start:], flags=re.M)
    end = start + m.start() if m else len(text)
    return text[:i], text[start:end].strip("\n"), text[end:]


def run_tests() -> None:
    tests = sorted(f[:-3] for f in os.listdir(os.path.join(ROOT, "tests"))
                   if f.startswith("test_") and f.endswith(".py"))
    for t in tests:
        print(f"  test {t} ...", end=" ", flush=True)
        r = subprocess.run([sys.executable, "-m", f"tests.{t}"], cwd=ROOT,
                           capture_output=True, text=True, timeout=900)
        if r.returncode != 0:
            print("FAILED")
            print((r.stdout + r.stderr)[-3000:])
            fail(f"tests.{t} failed — not releasing")
        print("ok")




def build_installer(version: str) -> str:
    """Build the payload + the setup .exe. Returns the exe path.

    A release without an installer is not a release any more: operators download
    the .exe, not the source. Fail loudly if the build tools are missing.
    """
    py = sys.executable
    print("\nBuilding the installer payload (embedded Python + deps + NSSM):")
    r = subprocess.run([py, os.path.join("installer", "build_payload.py")], cwd=ROOT)
    if r.returncode != 0:
        fail("payload build failed — fix that before releasing")
    iscc = os.environ.get("ISCC") or _find_iscc()
    if not iscc:
        fail("Inno Setup (ISCC.exe) not found. Install Inno Setup 6 or set ISCC.")
    print("\nCompiling the setup .exe with Inno Setup:")
    r = subprocess.run([iscc, os.path.join("installer", "StudioFire.iss")], cwd=ROOT)
    if r.returncode != 0:
        fail("Inno Setup compile failed — see the output above")
    exe = os.path.join(ROOT, "installer", "Output", f"StudioFire-Setup-{version}.exe")
    if not os.path.isfile(exe):
        fail(f"the installer did not appear at {exe}")
    size = os.path.getsize(exe)
    print(f"[ok] {os.path.basename(exe)} — {size:,} bytes")
    if not (os.environ.get("SIGN_CERT") or os.environ.get("STUDIOFIRE_SIGN_TOOL")):
        print("[warn] building UNSIGNED (no SIGN_CERT / STUDIOFIRE_SIGN_TOOL) — "
              "SmartScreen will warn users")
    return exe


def _find_iscc() -> str:
    for cand in (r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
                 r"C:\Program Files\Inno Setup 6\ISCC.exe",
                 os.path.expandvars(r"%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe")):
        if os.path.isfile(cand):
            return cand
    return ""


def sha256_of(path: str) -> str:
    """SHA-256 of a file, streamed — the installer is ~56 MB."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_checksum(exe: str) -> tuple[str, str]:
    """Write `<exe>.sha256` beside the installer; return (digest, path).

    The README tells operators they can verify what they are about to run —
    and for a long time it claimed "checksums are published with each release"
    while no release carried one (found 2026-11-17). This step is what makes the
    claim true: the file is attached to the release AND the hash is printed in
    the notes, because `certutil -hashfile` is the command a Windows operator
    actually has. The format matches `sha256sum -c`, so the same file verifies
    on Linux too.
    """
    digest = sha256_of(exe)
    name = os.path.basename(exe)
    out = exe + ".sha256"
    with open(out, "w", encoding="ascii", newline="\n") as fh:
        fh.write(f"{digest}  {name}\n")
    print(f"[ok] {name}.sha256 — {digest}")
    return digest, out


def checksum_block(digest: str, exe_name: str) -> str:
    """The release-notes section that makes the installer verifiable."""
    return (
        "\n\n---\n\n"
        f"**Installer SHA-256** (`{exe_name}`): `{digest}`\n\n"
        f"Verify it before you run it — on Windows, "
        f"`certutil -hashfile {exe_name} SHA256` should print that same hash. "
        f"The value is also attached as `{exe_name}.sha256` for "
        "`sha256sum -c`.\n"
    )


def check_site_version(tag: str) -> None:
    """Post-publish gate: the public site must name the release just cut.

    Non-fatal ON PURPOSE -- by the time this runs the tag is published and
    deleting it is worse than a loud warning. The point is that nobody can
    finish a release without SEEING that the site is still on the old
    version (Mark, 2026-11-28: the site sat on 1.6.x through several
    releases and only a human reading the homepage caught it).
    """
    script = os.path.join(ROOT, "scripts", "check_site_version.py")
    try:
        r = subprocess.run([sys.executable, script, "--expect", tag],
                           cwd=ROOT, capture_output=True, text=True,
                           timeout=120)
    except Exception as exc:  # noqa: BLE001
        print(f"\n[warn] website version check did not run: {exc}")
        return
    if r.returncode == 0:
        print("[ok] website labels match this release")
        return
    bar = "!" * 74
    print("\n" + bar)
    print("[!!] THE RELEASE IS PUBLISHED BUT THE WEBSITE IS STILL BEHIND")
    print(bar)
    print((r.stdout or r.stderr).rstrip())
    print("\n     Not done: update the site's version labels and the "
          "'What's new' sentence, deploy it, then re-run "
          "scripts/check_site_version.py until it passes.")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("version", help="new version, e.g. 1.1.0")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-tests", action="store_true")
    ap.add_argument("--major", action="store_true",
                    help="allow a MAJOR-version publish (crosses the 2.0 gate)")
    args = ap.parse_args()

    if not os.path.isdir(os.path.join(ROOT, ".git")):
        fail("run this from a git checkout (developer tool)")
    new = ".".join(map(str, parse_version(args.version)))
    if new != args.version.lstrip("vV"):
        fail(f"version must look like 1.2.3 (got {args.version!r})")
    tag = "v" + new

    # 1. branch / tree / remote
    if git("rev-parse", "--abbrev-ref", "HEAD") != "main":
        fail("releases are cut from main — merge your branch first")
    if git("status", "--porcelain", "--untracked-files=no"):
        fail("working tree has uncommitted changes")
    git("fetch", "origin", "--tags")
    if git("rev-parse", "HEAD") != git("rev-parse", "origin/main"):
        fail("main is not in sync with origin/main (pull/push first)")

    # 2. version is newer than everything
    with open(os.path.join(ROOT, "VERSION"), encoding="utf-8") as f:
        cur = f.read().strip()
    tags = [t for t in git("tag", "--list", "v*").split() if t]
    newest = max([parse_version(cur)] + [parse_version(t) for t in tags])
    if parse_version(new) <= newest:
        fail(f"{new} is not newer than {'.'.join(map(str, newest))}")

    # 2b. never cross a MAJOR version by accident. The installed 1.x updater has
    # no notion of major versions, so a published 2.x would be offered to every
    # station behind the everyday "Install update" button. Require explicit intent.
    if parse_version(new)[0] > parse_version(cur)[0] and not args.major:
        fail(
            f"{new} is a MAJOR bump (current is {cur}). Refusing to publish a new "
            "major without --major.\n"
            "    The everyday in-app update button must never offer a new major.\n"
            "    Ship and confirm-install the major-version gate (see 2.0 Update.md "
            "§6.2/§6.3) on the 1.x line at every station BEFORE any 2.x release exists.\n"
            "    If you really mean to publish a new major, re-run with --major."
        )

    # 3. release notes from the changelog
    with open(CHANGELOG, encoding="utf-8") as f:
        text = f.read()
    before, notes, after = split_unreleased(text)
    if not notes.strip():
        fail("nothing under '## [Unreleased]' in CHANGELOG.md — write the "
             "release notes first (operators read them before installing)")
    today = datetime.date.today().isoformat()
    new_text = (before + UNRELEASED + "\n\n" + f"## [{new}] - {today}\n\n"
                + notes + "\n\n" + after.lstrip("\n"))

    print(f"Release {tag}  (VERSION {cur} -> {new})\n")
    print("Release notes:\n" + "-" * 60 + "\n" + notes + "\n" + "-" * 60)
    if args.dry_run:
        print("\n(dry run — nothing changed)")
        return 0

    # 4. tests
    if not args.no_tests:
        print("\nRunning tests:")
        run_tests()

    # 4b. the installer — a release without one is not shippable any more.
    # VERSION and CHANGELOG are written FIRST: the Inno script stamps the version
    # from the VERSION file, so building before this wrote the PREVIOUS version
    # into the exe and the build then looked for an .exe that never appeared
    # (this blocked every release until 2026-11-07).
    with open(CHANGELOG, "w", encoding="utf-8", newline="") as f:
        f.write(new_text)
    with open(os.path.join(ROOT, "VERSION"), "w", encoding="utf-8") as f:
        f.write(new + "\n")
    try:
        exe = build_installer(new)
        digest, chk = write_checksum(exe)
    except SystemExit:
        git("checkout", "--", "CHANGELOG.md", "VERSION")
        raise

    # The hash belongs in the notes as well as in the asset: the README points
    # operators at certutil, and "what you downloaded matches what we published"
    # is the only claim that makes an unsigned installer reasonable to run.
    # Deliberately NOT part of new_text — a checksum in CHANGELOG.md would be
    # wrong the moment the same version is ever rebuilt.
    notes_with_checksum = notes + checksum_block(digest, os.path.basename(exe))

    # 5. commit, tag, push, publish
    git("add", "CHANGELOG.md", "VERSION")
    git("commit", "-m", f"Release {tag}")
    git("tag", "-a", tag, "-m", f"StudioFire {tag}")
    git("push", "origin", "main")
    git("push", "origin", tag)
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False,
                                     encoding="utf-8") as nf:
        nf.write(notes_with_checksum + "\n")
    r = subprocess.run(["gh", "release", "create", tag, "--title",
                        f"StudioFire {tag}", "--notes-file", nf.name,
                        "--verify-tag", exe, chk], cwd=ROOT)
    os.remove(nf.name)
    if r.returncode != 0:
        fail(f"tag {tag} is pushed but `gh release create` failed — run it "
             "by hand; stations only see PUBLISHED releases")
    print(f"\n[ok] {tag} published. Stations will see it in Settings -> "
          "Software updates within a few hours (or on 'Check now').")

    # 6. The website is part of the release (Mark, 2026-11-28).
    check_site_version(tag)
    return 0


if __name__ == "__main__":
    sys.exit(main())
