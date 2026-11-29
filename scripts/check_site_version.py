#!/usr/bin/env python3
"""Does every public StudioFire surface match the newest PUBLISHED release?

Why this exists (Mark, 2026-11-28: "keep the website updated when we upgrade
the version"): the marketing site and the Operator's Guide rot independently of
the repo. Nothing in `git status`, the test suite, or `release.py` noticed
either one, so a version bump could ship a release while studiofire.io still
advertised the one before it.

Two traps this check is built around:

  * The site fills its version labels with JavaScript from the GitHub API, so a
    page whose *server HTML* is several releases old still LOOKS right in a
    browser. This reads the raw HTML (the fallback markup), which is also what a
    crawler, a rate-limited visitor and the social preview see.
  * It fetches with a full Chrome UA **and** `Accept: text/html` -- a bare
    `Mozilla/5.0` gets ModSecurity 406 from the cPanel host, which reads like
    "the site is down".

Exit 0 = every surface agrees with the latest published release.
Exit 1 = drift; prints exactly which surface is stale and what to change.

Usage:
    python scripts/check_site_version.py            # human report
    python scripts/check_site_version.py --quiet    # one verdict line (cron)
    python scripts/check_site_version.py --expect 1.7.5   # self-test
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request

SITE_URL = "https://studiofire.io/"
REPO = "veteranop/StudioFire"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

PROJECTS = r"C:\Users\markd\Desktop\Projects"
SITE_SRC = os.path.join(PROJECTS, "VeteranOp", "Active-Revenue",
                        "StudioFire-Website", "site", "index.html")
GUIDE_BUILDER = os.path.join(PROJECTS, "scripts",
                             "build_studiofire_operator_guide.py")


def _get(url: str, timeout: int = 25) -> bytes:
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "en-US,en;q=0.9",
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def latest_release() -> tuple[str, str, int]:
    """(tag without leading v, published_at, asset count) of the latest release."""
    req = urllib.request.Request(API, headers={
        "User-Agent": UA, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=25) as r:
        data = json.load(r)
    tag = (data.get("tag_name") or "").lstrip("v")
    published = data.get("published_at") or ""
    assets = len(data.get("assets") or [])
    return tag, published, assets


def labels(html: str) -> dict[str, str]:
    """The two server-rendered version labels the JS overwrites at runtime."""
    out = {}
    for key, pat in (
        ("news-version", r'id="news-version"[^>]*>([^<]*)<'),
        ("dl-version", r'id="dl-version"[^>]*>([^<]*)<'),
    ):
        m = re.search(pat, html)
        out[key] = (m.group(1).strip() if m else "")
    return out


def version_in(label: str) -> str:
    m = re.search(r"\d+\.\d+\.\d+", label or "")
    return m.group(0) if m else ""


def guide_version() -> str:
    try:
        with open(GUIDE_BUILDER, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return ""
    m = re.search(r'GUIDE_VERSION\s*=\s*["\']([^"\']+)["\']', text)
    return m.group(1).strip() if m else ""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quiet", action="store_true",
                    help="print one verdict line only")
    ap.add_argument("--expect", default="",
                    help="self-test: pretend this is the latest release version")
    args = ap.parse_args()

    problems: list[str] = []
    warnings: list[str] = []

    try:
        tag, published, asset_count = latest_release()
    except Exception as exc:                                    # noqa: BLE001
        print(f"[fail] cannot read the latest release from GitHub: {exc}")
        return 1
    if args.expect:
        tag = args.expect.lstrip("v")
    if not tag:
        print("[fail] GitHub answered with no tag_name for /releases/latest")
        return 1

    # --- the live page ---------------------------------------------------
    try:
        live_html = _get(SITE_URL).decode("utf-8", "replace")
        live_labels = labels(live_html)
        live_ver = version_in(live_labels["news-version"])
        dl_ver = version_in(live_labels["dl-version"])
    except Exception as exc:                                    # noqa: BLE001
        print(f"[fail] cannot read {SITE_URL}: {exc}")
        return 1

    if live_ver != tag:
        problems.append(
            f"LIVE studiofire.io 'What's new' says {live_ver or '(missing)'}, "
            f"latest release is {tag}")
    if dl_ver != tag:
        problems.append(
            f"LIVE studiofire.io download card says {dl_ver or '(missing)'}, "
            f"latest release is {tag}")

    # --- the source file that gets deployed ------------------------------
    src_ver = dl_src_ver = ""
    if os.path.exists(SITE_SRC):
        with open(SITE_SRC, encoding="utf-8", errors="replace") as f:
            src_labels = labels(f.read())
        src_ver = version_in(src_labels["news-version"])
        dl_src_ver = version_in(src_labels["dl-version"])
        if src_ver != tag or dl_src_ver != tag:
            problems.append(
                f"SOURCE site/index.html fallbacks say {src_ver or '?'} / "
                f"{dl_src_ver or '?'}, latest release is {tag} "
                f"-- and the 'What's new' sentence needs human wording")
    else:
        warnings.append(f"source file not found: {SITE_SRC}")

    # --- the two less-critical surfaces ----------------------------------
    gv = guide_version()
    if gv and version_in(gv) != tag:
        warnings.append(
            f"Operator's Guide GUIDE_VERSION is {gv} (release is {tag}) -- "
            f"rebuild with scripts/build_studiofire_operator_guide.py")
    if asset_count != 2 and not args.expect:
        warnings.append(
            f"release carries {asset_count} asset(s); healthy shape is 2 "
            f"(installer .exe + .sha256)")

    if args.quiet:
        verdict = "DRIFT" if problems else "OK"
        print(f"site-version {verdict}: latest={tag} live={live_ver} "
              f"source={src_ver}")
        for p in problems:
            print(f"  - {p}")
        return 1 if problems else 0

    print(f"latest published release : {tag}"
          + (f"  ({published[:10]})" if published and not args.expect else ""))
    print(f"live studiofire.io       : whats-new={live_ver or '(missing)'} "
          f"download={dl_ver or '(missing)'}")
    print(f"source site/index.html   : whats-new={src_ver or '(missing)'} "
          f"download={dl_src_ver or '(missing)'}")
    print(f"Operator's Guide         : {gv or '(not found)'}")

    for w in warnings:
        print(f"[warn] {w}")
    if problems:
        print("\n[!!] WEBSITE IS BEHIND THE RELEASE")
        for p in problems:
            print(f"     - {p}")
        print("\n     Fix: edit the fallbacks + the 'What's new' sentence in")
        print(f"          {SITE_SRC}")
        print("          then deploy:  python deploy_studiofire_io.py")
        print("          then re-run this check until it passes.")
        return 1
    print("\n[ok] every public surface names the latest release")
    return 0


if __name__ == "__main__":
    sys.exit(main())
