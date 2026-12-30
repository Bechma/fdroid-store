#!/usr/bin/env python3
"""Download latest release and prerelease APKs from configured GitHub repos into fdroid repo/."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path


def github_headers(accept: str = "application/vnd.github+json") -> dict[str, str]:
    headers = {
        "Accept": accept,
        "User-Agent": "bechma-fdroid-store-updater",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("APPS_READ_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def fetch_json(url: str):
    req = urllib.request.Request(url, headers=github_headers())
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def download_asset(asset_api_url: str, dest: Path) -> None:
    req = urllib.request.Request(asset_api_url, headers=github_headers("application/octet-stream"))
    with urllib.request.urlopen(req, timeout=180) as resp, dest.open("wb") as out:
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            out.write(chunk)


def safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("_")


def find_aapt2() -> str | None:
    found = shutil.which("aapt2")
    if found:
        return found
    android_home = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    if android_home:
        build_tools = Path(android_home) / "build-tools"
        if build_tools.is_dir():
            candidates = sorted(build_tools.glob("*/aapt2"))
            if candidates:
                return str(candidates[-1])
    return None


def read_apk_package_name(apk_path: Path, aapt2_path: str) -> str | None:
    proc = subprocess.run(
        [aapt2_path, "dump", "badging", str(apk_path)],
        check=True,
        capture_output=True,
        text=True,
    )
    match = re.search(r"^package:\s+name='([^']+)'", proc.stdout, re.MULTILINE)
    return match.group(1) if match else None


def main() -> int:
    apps_file = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("apps.json")
    repo_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("fdroid-work/repo")
    repo_dir.mkdir(parents=True, exist_ok=True)

    apps = json.loads(apps_file.read_text(encoding="utf-8"))
    aapt2_path = find_aapt2()
    total_apks = 0

    for entry in apps:
        repo = entry["repo"]
        expected_app_id = entry.get("applicationId")
        include_pre = bool(entry.get("includePrereleases", True))
        max_per_channel = int(entry.get("maxReleasesPerChannel", 2))
        repo_slug = safe_name(repo.split("/")[-1])

        if expected_app_id and not aapt2_path:
            print(
                f"ERROR: applicationId filter set for {repo} ({expected_app_id}) but aapt2 was not found.",
                file=sys.stderr,
            )
            return 1

        print(f"==> Fetching releases for {repo} (prereleases={include_pre}, max={max_per_channel})")
        try:
            releases = fetch_json(f"https://api.github.com/repos/{repo}/releases?per_page=30")
        except urllib.error.HTTPError as exc:
            print(f"ERROR fetching releases for {repo}: HTTP {exc.code} {exc.reason}", file=sys.stderr)
            return 1

        channels: list[tuple[str, list[dict]]] = [
            ("prod", [r for r in releases if not r.get("draft") and not r.get("prerelease")]),
        ]
        if include_pre:
            channels.append(
                ("dev", [r for r in releases if not r.get("draft") and r.get("prerelease")])
            )

        if not any(rels for _, rels in channels):
            print(f"  No published releases found for {repo} yet.")
            continue

        for channel, channel_releases in channels:
            kept_releases = 0
            for rel in channel_releases:
                if kept_releases >= max_per_channel:
                    break
                tag = safe_name(rel.get("tag_name") or "release")
                apk_assets = [
                    a for a in rel.get("assets", [])
                    if str(a.get("name", "")).lower().endswith(".apk")
                ]
                release_kept_any = False
                for asset in apk_assets:
                    asset_name = safe_name(asset["name"])
                    filename = f"{repo_slug}_{channel}_{tag}_{asset_name}"
                    if not filename.lower().endswith(".apk"):
                        filename += ".apk"
                    dest = repo_dir / filename
                    print(f"  Downloading [{channel}] {rel.get('tag_name')} -> {dest.name}")
                    download_asset(asset["url"], dest)
                    if expected_app_id:
                        pkg_name = read_apk_package_name(dest, aapt2_path)
                        if pkg_name != expected_app_id:
                            print(
                                f"  Skipping {dest.name}: package '{pkg_name}' != expected '{expected_app_id}'"
                            )
                            dest.unlink(missing_ok=True)
                            continue
                    total_apks += 1
                    release_kept_any = True
                if release_kept_any:
                    kept_releases += 1

    print(f"==> Done. Total APKs downloaded: {total_apks}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
