import io
import json
import os
import plistlib
import re
import urllib.request
import zipfile
from datetime import datetime, timezone
from urllib.parse import urlparse

TRACKED = "repos.json"
OUTPUT = "source.json"
MAX_IPA_BYTES = 500 * 1024 * 1024


def api(path):
    request = urllib.request.Request(
        f"https://api.github.com{path}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "open86-002-source"},
    )
    token = os.getenv("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def ipa_metadata(url):
    # Read only Info.plist from the IPA; never extract or execute its contents.
    host = urlparse(url).hostname or ""
    if host not in {"github.com", "release-assets.githubusercontent.com"}:
        raise ValueError(f"Unexpected IPA host: {host}")
    request = urllib.request.Request(url, headers={"User-Agent": "open86-002-source"})
    with urllib.request.urlopen(request, timeout=90) as response:
        length = response.headers.get("Content-Length")
        if length and int(length) > MAX_IPA_BYTES:
            raise ValueError("IPA exceeds the configured size limit")
        data = response.read(MAX_IPA_BYTES + 1)
    if len(data) > MAX_IPA_BYTES:
        raise ValueError("IPA exceeds the configured size limit")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        plist_names = [n for n in archive.namelist() if re.fullmatch(r"Payload/[^/]+\.app/Info\.plist", n)]
        if not plist_names:
            raise ValueError("IPA has no Payload app Info.plist")
        info = plistlib.loads(archive.read(plist_names[0]))
    bundle_id = info.get("CFBundleIdentifier")
    version = info.get("CFBundleShortVersionString") or info.get("CFBundleVersion")
    if not bundle_id or not version:
        raise ValueError("IPA is missing bundle identifier or version")
    return str(bundle_id), str(version), info


def main():
    with open(TRACKED, encoding="utf-8") as f:
        projects = json.load(f)

    source = {
        "name": "002",
        "identifier": "com.open86.002",
        "sourceURL": "https://raw.githubusercontent.com/open86/002/main/source.json",
        "subtitle": "Hourly updates from selected GitHub Releases",
        "description": "IPA files are linked directly from upstream GitHub Releases. Verify each project's redistribution terms and signing status.",
        "website": "https://github.com/open86/002",
        "apps": [],
        "news": [],
    }

    for project in projects:
        repo = project["repo"]
        try:
            releases = api(f"/repos/{repo}/releases?per_page=20")
            release = next((r for r in releases if not r.get("draft") and not r.get("prerelease") and any(a.get("name", "").lower().endswith(".ipa") for a in r.get("assets", []))), None)
            if not release:
                print(f"No stable IPA release for {repo}")
                continue
            asset = next(a for a in release["assets"] if a.get("name", "").lower().endswith(".ipa"))
            bundle_id, version, info = ipa_metadata(asset["browser_download_url"])
            app = {
                "name": project["name"],
                "bundleIdentifier": bundle_id,
                "developerName": repo.split("/", 1)[0],
                "subtitle": release.get("name") or f"Version {version}",
                "localizedDescription": release.get("body") or "Released by the upstream GitHub project.",
                "versions": [{
                    "version": version,
                    "date": release.get("published_at") or datetime.now(timezone.utc).isoformat(),
                    "downloadURL": asset["browser_download_url"],
                    "size": asset.get("size", 0),
                    "minOSVersion": str(info.get("MinimumOSVersion", "")),
                }],
            }
            source["apps"].append(app)
            print(f"Added {repo} {version}")
        except Exception as exc:
            print(f"Skipping {repo}: {exc}")

    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(source, f, ensure_ascii=False, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
