import json
import os
import re
import urllib.request
from datetime import datetime, timezone

TRACKED = "repos.json"
OUTPUT = "source.json"


def api(path):
    request = urllib.request.Request(
        f"https://api.github.com{path}",
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "jiaoST-source-generator",
        },
    )
    token = os.getenv("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def safe_size(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def main():
    with open(TRACKED, "r", encoding="utf-8") as f:
        projects = json.load(f)

    source = {
        "name": "002",
        "identifier": "com.open86.002",
        "sourceURL": "https://raw.githubusercontent.com/open86/002/main/source.json",
        "subtitle": "Automatically tracked open-source releases",
        "description": "An hourly SideStore source. Apps are linked directly to GitHub Releases.",
        "iconURL": "",
        "website": "https://github.com/open86/002",
        "tintColor": "3F51B5",
        "featuredApps": [],
        "apps": [],
        "news": [],
    }

    seen = set()
    for project in projects:
        repo = project["repo"]
        try:
            releases = api(f"/repos/{repo}/releases?per_page=10")
        except Exception as exc:
            print(f"Skipping {repo}: {exc}")
            continue

        for release in releases:
            if release.get("draft") or release.get("prerelease"):
                continue
            for asset in release.get("assets", []):
                name = asset.get("name", "")
                if not name.lower().endswith(".ipa"):
                    continue

                version = release.get("tag_name") or asset.get("name") or "1.0"
                version = re.sub(r"^[vV]", "", str(version))
                key = (project["name"].lower(), version)
                if key in seen:
                    continue
                seen.add(key)

                app = {
                    "name": project["name"],
                    "bundleIdentifier": "com.github." + re.sub(r"[^A-Za-z0-9]", "", project["name"].lower()),
                    "developerName": repo.split("/", 1)[0],
                    "subtitle": release.get("name") or version,
                    "localizedDescription": release.get("body") or "Released from GitHub. Verify licensing and signing before use.",
                    "downloadURL": asset["browser_download_url"],
                    "iconURL": project.get("iconURL", ""),
                    "tintColor": "3F51B5",
                    "size": safe_size(asset.get("size")),
                    "version": version,
                    "versionDate": release.get("published_at") or datetime.now(timezone.utc).isoformat(),
                    "versions": [],
                }
                app = {k: v for k, v in app.items() if v not in (None, "")}
                source["apps"].append(app)

    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(source, f, ensure_ascii=False, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
