#!/usr/bin/env python3
"""Download latest release and prerelease APKs from configured GitHub repos into fdroid repo/."""

from __future__ import annotations

import json
import os
import re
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


def main() -> int:
    apps_file = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("apps.json")
    repo_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("fdroid-work/repo")
    repo_dir.mkdir(parents=True, exist_ok=True)

    apps = json.loads(apps_file.read_text(encoding="utf-8"))
    total_apks = 0

    for entry in apps:
        repo = entry["repo"]
        include_pre = bool(entry.get("includePrereleases", True))
        max_per_channel = int(entry.get("maxReleasesPerChannel", 2))
        repo_slug = safe_name(repo.split("/")[-1])

        print(f"==> Fetching releases for {repo} (prereleases={include_pre}, max={max_per_channel})")
        try:
            releases = fetch_json(f"https://api.github.com/repos/{repo}/releases?per_page=30")
        except urllib.error.HTTPError as exc:
            print(f"ERROR fetching releases for {repo}: HTTP {exc.code} {exc.reason}", file=sys.stderr)
            return 1

        stable = [r for r in releases if not r.get("draft") and not r.get("prerelease")]
        prereleases = [r for r in releases if not r.get("draft") and r.get("prerelease")]

        selected = stable[:max_per_channel]
        if include_pre:
            selected.extend(prereleases[:max_per_channel])

        if not selected:
            print(f"  No published releases found for {repo} yet.")
            continue

        for rel in selected:
            tag = safe_name(rel.get("tag_name") or "release")
            channel = "dev" if rel.get("prerelease") else "prod"
            apk_assets = [
                a for a in rel.get("assets", [])
                if str(a.get("name", "")).lower().endswith(".apk")
            ]
            for asset in apk_assets:
                asset_name = safe_name(asset["name"])
                filename = f"{repo_slug}_{channel}_{tag}_{asset_name}"
                if not filename.lower().endswith(".apk"):
                    filename += ".apk"
                dest = repo_dir / filename
                print(f"  Downloading [{channel}] {rel.get('tag_name')} -> {dest.name}")
                download_asset(asset["url"], dest)
                total_apks += 1

    print(f"==> Done. Total APKs downloaded: {total_apks}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
