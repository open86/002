import json
import os
import re
import urllib.request

TRACKED = "repos.json"
OUTPUT = "source.json"
SOURCE_URL = "https://raw.githubusercontent.com/open86/002/main/source.json"


def github_api(path):
    request = urllib.request.Request(
        f"https://api.github.com{path}",
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "open86-002-source",
        },
    )
    token = os.getenv("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def clean_version(value):
    value = str(value or "1.0")
    value = re.sub(r"^[vV]", "", value)
    return value.strip() or "1.0"


def bundle_id(name):
    compact = re.sub(r"[^A-Za-z0-9]", "", name.lower())
    return f"com.open86.{compact or 'app'}"


def main():
    with open(TRACKED, "r", encoding="utf-8") as handle:
        projects = json.load(handle)

    source = {
        "name": "002",
        "identifier": "com.open86.002",
        "sourceURL": SOURCE_URL,
        "subtitle": "每小时同步 GitHub Release IPA",
        "description": "自动从 GitHub Releases 收集并更新 IPA。固定源地址不变，软件更新由 Actions 每小时同步。",
        "iconURL": "",
        "website": "https://github.com/open86/002",
        "tintColor": "3D8B7D",
        "featuredApps": [],
        "apps": [],
        "news": [],
    }

    for project in projects:
        repo = project["repo"]
        try:
            releases = github_api(f"/repos/{repo}/releases?per_page=20")
        except Exception as error:
            print(f"Skipping {repo}: {error}")
            continue

        versions = []
        for release in releases:
            if release.get("draft") or release.get("prerelease"):
                continue

            assets = release.get("assets") or []
            ipa_assets = [
                asset for asset in assets
                if str(asset.get("name", "")).lower().endswith(".ipa")
            ]
            if not ipa_assets:
                continue

            asset = ipa_assets[0]
            version = clean_version(release.get("tag_name") or asset.get("name") or "1.0")
            date = release.get("published_at") or release.get("created_at") or "1970-01-01T00:00:00Z"
            entry = {
                "version": version,
                "date": date,
                "downloadURL": asset["browser_download_url"],
                "size": int(asset.get("size") or 0),
                "localizedDescription": release.get("body") or "来自 GitHub Releases 的最新 IPA",
            }
            versions.append(entry)

        if not versions:
            print(f"No IPA release found for {repo}")
            continue

        latest = versions[0]
        app = {
            "name": project["name"],
            "bundleIdentifier": bundle_id(project["name"]),
            "developerName": repo.split("/", 1)[0],
            "subtitle": project["name"],
            "localizedDescription": latest.get("localizedDescription") or "GitHub Release IPA",
            "downloadURL": latest["downloadURL"],
            "tintColor": "3D8B7D",
            "category": "utilities",
            "size": latest["size"],
            "version": latest["version"],
            "versionDate": latest["date"],
            "versions": versions,
        }
        source["apps"].append(app)
        print(f"Added {repo}: {latest['version']}")

    with open(OUTPUT, "w", encoding="utf-8") as handle:
        json.dump(source, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


if __name__ == "__main__":
    main()
