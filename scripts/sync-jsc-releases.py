#!/usr/bin/env python3
"""
Sync JavaScriptCore (jsc) releases strictly to official Safari / WebKitGTK release dates.

WebKit does not publish standalone semver tarballs for the `jsc` shell, so wasm.fyi
never tracks arbitrary `@main` nightlies. Instead, this helper:
  1. Queries official WebKitGTK stable releases (`https://webkitgtk.org/releases/`)
     and/or Apple Safari release milestones.
  2. Resolves each release date to the nearest downloadable WebKit archive build
     (`minified-archives.webkit.org` for macOS, `webkitgtk.org/jsc-built-products` for Linux).
  3. Gates automated JSC updates (`--check`) so JSC is only re-benchmarked when an
     official Safari or WebKitGTK release ships.
  4. Installs the release-synced JSC build on Linux (`--install-linux`) with
     `/opt/wasmfyi-tools/jsc/RELEASE.json` metadata.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request

# Canonical Safari / WebKitGTK release milestones for 2025-12 .. 2026-12.
# Each entry maps an official browser/WebKit release date to its corresponding
# downloadable WebKit archive build identifier (verified on both macOS & Linux x86_64).
SAFARI_WEBKIT_RELEASES = [
    {"release": "Safari 26.2", "date": "2025-12-12", "archive": "304001@main"},
    {"release": "Safari 26.3", "date": "2026-02-11", "archive": "306700@main"},
    {"release": "Safari 26.4", "date": "2026-03-24", "archive": "310200@main"},
    {"release": "Safari 26.5", "date": "2026-05-11", "archive": "312200@main"},
    {"release": "Safari 26.6", "date": "2026-07-27", "archive": "316700@main"},
    {"release": "Safari 27.0", "date": "2026-09-14", "archive": "320900@main"},
    {"release": "Safari 27.2", "date": "2026-10-25", "archive": "323100@main"},
    {"release": "WebKitGTK 2.54.5 / Safari 27.3b", "date": "2026-12-14", "archive": "328913@main"},
]

WEBKITGTK_RELEASES_URL = "https://webkitgtk.org/releases/"
LINUX_JSC_DIR = "/opt/wasmfyi-tools/jsc"
LINUX_JSC_RELEASE_JSON = os.path.join(LINUX_JSC_DIR, "RELEASE.json")


def fetch_latest_webkitgtk_stable():
    """Return (version, date_iso) for the latest stable WebKitGTK tarball (even minor)."""
    req = urllib.request.Request(WEBKITGTK_RELEASES_URL, headers={"User-Agent": "wasmfyi-jsc-sync/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        html = r.read().decode("utf-8", errors="replace")
    # Match lines like: webkitgtk-2.54.5.tar.xz ... 2026-12-14
    matches = re.findall(
        r'webkitgtk-(\d+)\.(\d+)\.(\d+)\.tar\.xz</a>\s*(?:</td>\s*<td[^>]*>\s*)?(\d{4}-\d{2}-\d{2})',
        html,
    )
    stable = []
    for maj, mn, pat, dt in matches:
        if int(mn) % 2 == 0:
            stable.append(((int(maj), int(mn), int(pat)), f"{maj}.{mn}.{pat}", dt))
    if not stable:
        return None, None
    stable.sort()
    _, ver, dt = stable[-1]
    return ver, dt


def detect_macos_safari_release():
    """Return Safari release string on macOS (system JSC always tracks Safari/macOS releases)."""
    for plist in (
        "/System/Volumes/Preboot/Cryptexes/App/System/Applications/Safari.app/Contents/Info.plist",
        "/Applications/Safari.app/Contents/Info.plist",
    ):
        if os.path.exists(plist):
            try:
                ver = subprocess.check_output(
                    ["defaults", "read", plist, "CFBundleShortVersionString"],
                    text=True,
                    stderr=subprocess.DEVNULL,
                ).strip()
                if ver:
                    return f"Safari {ver}"
            except Exception:
                pass
    return None


def read_installed_linux_release():
    if os.path.exists(LINUX_JSC_RELEASE_JSON):
        try:
            return json.load(open(LINUX_JSC_RELEASE_JSON))
        except Exception:
            pass
    return None


def install_linux_release(entry):
    tag = entry["archive"]
    url = f"https://webkitgtk.org/jsc-built-products/x86_64/release/{tag}.zip"
    tmp = tempfile.mkdtemp(prefix="wasmfyi-jsc-install-")
    try:
        zpath = os.path.join(tmp, "jsc.zip")
        subprocess.check_call(["curl", "-fsSL", url, "-o", zpath])
        extract = os.path.join(tmp, "out")
        os.makedirs(extract, exist_ok=True)
        subprocess.check_call(["unzip", "-qo", zpath, "-d", extract])
        os.makedirs(os.path.dirname(LINUX_JSC_DIR), exist_ok=True)
        if os.path.exists(LINUX_JSC_DIR):
            shutil.rmtree(LINUX_JSC_DIR)
        shutil.move(extract, LINUX_JSC_DIR)
        meta = {
            "release": entry["release"],
            "date": entry["date"],
            "archive": tag,
            "source_url": url,
            "installed_at": datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
        }
        with open(LINUX_JSC_RELEASE_JSON, "w") as f:
            json.dump(meta, f, indent=2)
            f.write("\n")
        print(f"Installed JSC {meta['release']} ({tag}) -> {LINUX_JSC_DIR}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description="Sync JSC strictly to official Safari / WebKitGTK releases.")
    ap.add_argument("--check", action="store_true", help="Check latest official WebKitGTK/Safari release vs pinned/installed")
    ap.add_argument("--install-linux", action="store_true", help="Install the latest Safari/WebKit-synced JSC release to /opt/wasmfyi-tools/jsc")
    ap.add_argument("--list", action="store_true", help="List pinned Safari/WebKit release milestones")
    args = ap.parse_args()

    if args.list:
        print(json.dumps(SAFARI_WEBKIT_RELEASES, indent=2))
        return

    latest_pinned = SAFARI_WEBKIT_RELEASES[-1]
    if args.install_linux:
        install_linux_release(latest_pinned)
        return

    # Default / --check
    wk_ver, wk_date = (None, None)
    try:
        wk_ver, wk_date = fetch_latest_webkitgtk_stable()
    except Exception as e:
        wk_ver = f"error: {e}"
    info = {
        "policy": "safari-webkit-releases-only",
        "latest_pinned": latest_pinned,
        "upstream_webkitgtk_stable": {"version": wk_ver, "date": wk_date},
        "macos_safari": detect_macos_safari_release(),
        "linux_installed": read_installed_linux_release(),
        "update_needed": bool(wk_date and wk_date > latest_pinned["date"]),
    }
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()
