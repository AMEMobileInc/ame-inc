#!/usr/bin/env python3
"""Refreshes apps.json from the public App Store data for AME Mobile Inc (developer 384838622).

    python3 scripts/sync-apps.py          writes apps.json; downloads icons for apps that have none

The site reads the live copies on ame4 first (https://publisher.amemobile.ca/media/site/, written hourly by
social-publisher's src/site/sync.py; nothing here depends on GitHub beyond hosting). These files are the fallback
if ame4 can't be reached: refresh them now and then with this script, which also says when an app on the App
Store isn't on the home page yet and fetches its icon.

The home page (#apps) reads apps.json: an app whose `store` id is in it is shown as live, with its version,
update date, App Store category and what's new; one that isn't is shown as coming soon. The "Recently updated"
row is the newest updates. videos.json: the AME Mobile Apps YouTube channel's uploads (its public feed), each
matched to an app by the start of its title, for the "Watch it in action" section (#videos) on app pages
(videos.js). Standard library only.
"""
import json
import re
from datetime import datetime, timezone
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEVELOPER = "384838622"
LOOKUP = f"https://itunes.apple.com/lookup?id={DEVELOPER}&entity=software&limit=200&country=us"
CHANNEL_FEED = "https://www.youtube.com/feeds/videos.xml?channel_id=UC35aT91C7HHUsxCa538Bf6A"
# Apps without an App Store listing yet: the title prefix and the key their page uses (data-app on #videos).
NOT_LISTED = {"nova view": "1306950440", "destroyer defense": "destroyer-defense", "last sol": "last-sol"}


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "amemobile.ca apps sync"})
    with urllib.request.urlopen(req, timeout=30) as res:
        return res.read()


def fresh(results: list, home_page: str) -> list:
    """The developer list can lag days behind (an app missing, an old version): look every app up again by id, which
    Apple serves fresh, together with any App Store id the home page lists (id:'123' or store:'123')."""
    ids = {str(r["trackId"]) for r in results if r.get("wrapperType") == "software"}
    ids |= set(re.findall(r"\b(?:id|store)\s*:\s*'(\d{6,})'", home_page))
    ids = sorted(ids)
    found = {}
    for i in range(0, len(ids), 100):
        url = "https://itunes.apple.com/lookup?country=us&id=" + ",".join(ids[i:i + 100])
        for r in json.loads(fetch(url))["results"]:
            if r.get("wrapperType") == "software":
                found[str(r["trackId"])] = r
    stale = [r for r in results if r.get("wrapperType") == "software" and str(r["trackId"]) not in found]
    listed = {str(r["trackId"]) for r in stale}
    for store in ids:
        if store not in found and store not in listed:
            record = from_page(store)
            if record:
                found[store] = record
    return list(found.values()) + stale


def from_page(store: str) -> dict | None:
    """An app whose page is up on the App Store but that the lookup doesn't return yet (new releases can take a day
    there): a lookup-shaped record from the public page's structured data, or None."""
    try:
        page = fetch(f"https://apps.apple.com/us/app/id{store}").decode("utf-8", "replace")
    except Exception:
        return None
    app = None
    for block in re.findall(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', page, re.S):
        try:
            data = json.loads(block)
        except ValueError:
            continue
        if data.get("@type") == "SoftwareApplication":
            app = data
    version = re.search(r">Version ([0-9][0-9.]*)<", page)
    when = re.search(r'Version [0-9.]+</span>\s*<time datetime="([0-9-]+)"', page)
    if not app or not version or not when:
        return None
    notes = ""
    section = re.search(r'<section id="mostRecentVersion".*?Version [0-9.]+<', page, re.S)
    if section:
        para = re.search(r"<p[^>]*>(.*?)</p>", section.group(0), re.S)
        if para:
            notes = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", para.group(1))).replace(" more", "").strip()
            notes = re.sub(r"^Version History\s*", "", notes)
    price = (app.get("offers") or {}).get("price", 0)
    rating = app.get("aggregateRating") or {}
    genre = app.get("genre") or ["Utilities"]
    day = when.group(1) + "T00:00:00Z"
    return {"wrapperType": "software", "trackId": int(store), "trackName": app.get("name", ""), "version": version.group(1),
            "currentVersionReleaseDate": day, "releaseDate": day, "primaryGenreName": genre[0] if isinstance(genre, list) else genre,
            "releaseNotes": notes, "formattedPrice": "Free" if not price else f"${price}",
            "averageUserRating": rating.get("ratingValue") or 0, "userRatingCount": rating.get("reviewCount") or 0,
            "artworkUrl512": re.sub(r"/[0-9]+x[0-9]+[a-z]*\.(png|jpg)$", "/512x512bb.jpg", app.get("image", ""))}


def first_note(notes: str) -> str:
    """The first line of the release notes, without its bullet, cut at a word near 160 characters."""
    for line in (notes or "").splitlines():
        line = re.sub(r"^[\s•\-*·–]+", "", line).strip()
        if line:
            return line if len(line) <= 160 else line[:157].rsplit(" ", 1)[0] + "…"
    return ""


def short_name(name: str) -> str:
    return re.split(r"\s*[:–]\s*|\s+-\s+", name)[0].strip().lower()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def is_short(video_id: str) -> bool:
    """A Short answers at /shorts/<id>; any other video redirects to /watch (titles don't always say #Shorts)."""
    req = urllib.request.Request(f"https://www.youtube.com/shorts/{video_id}", headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.build_opener(_NoRedirect).open(req, timeout=20) as res:
            return res.status == 200
    except urllib.error.HTTPError:
        return False


def sync_videos(apps: list) -> None:
    """videos.json from the channel feed (its latest 15 uploads, merged with what's already there, so older ones stay)."""
    import xml.etree.ElementTree as ET
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
    prefixes = {short_name(a["name"]): a["store"] for a in apps} | NOT_LISTED
    ordered = sorted(prefixes, key=len, reverse=True)   # "visual kitchen" before "visual"
    path = ROOT / "videos.json"
    known = {v["id"]: v for v in (json.loads(path.read_text())["videos"] if path.exists() else [])}
    for entry in ET.fromstring(fetch(CHANNEL_FEED)).findall("a:entry", ns):
        vid = entry.findtext("yt:videoId", namespaces=ns)
        title = entry.findtext("a:title", namespaces=ns) or ""
        app = next((prefixes[p] for p in ordered if title.lower().startswith(p)), None)
        if not vid or not app:
            continue
        short = known[vid]["short"] if vid in known else is_short(vid)
        known[vid] = {"id": vid, "app": app, "title": title, "short": short,
                      "published": entry.findtext("a:published", namespaces=ns)}
    videos = sorted(known.values(), key=lambda v: v["published"], reverse=True)
    old = json.loads(path.read_text())["videos"] if path.exists() else None
    if videos != old:
        path.write_text(json.dumps({"videos": videos}, ensure_ascii=False, indent=1) + "\n")
        print(f"videos.json: {len(videos)} videos")
    else:
        print(f"videos.json unchanged ({len(videos)} videos)")


def main() -> int:
    results = json.loads(fetch(LOOKUP))["results"]
    apps = fresh(results, (ROOT / "index.html").read_text())
    if not apps:
        print("the App Store returned no apps; apps.json left as it is")
        return 1
    page = (ROOT / "index.html").read_text()
    out = []
    for r in sorted(apps, key=lambda r: r["currentVersionReleaseDate"], reverse=True):
        store = str(r["trackId"])
        out.append({
            "store": store,
            "name": r["trackName"],
            "version": r["version"],
            "updated": r["currentVersionReleaseDate"],
            "released": r["releaseDate"],
            "genre": r["primaryGenreName"],
            "whatsNew": first_note(r.get("releaseNotes", "")),
            "price": r.get("formattedPrice", ""),
            "rating": round(r.get("averageUserRating") or 0, 1),
            "ratings": r.get("userRatingCount") or 0,
            "url": (r.get("trackViewUrl") or f"https://apps.apple.com/us/app/id{store}").split("?")[0],  # the address with the app's name
            "icon": (r.get("artworkUrl512") or r.get("artworkUrl100") or ""),
        })
        icon = ROOT / "images" / f"icon-{store}.jpg"
        if f"'{store}'" not in page and not icon.exists() and out[-1]["icon"]:   # listed apps have their icons
            icon.write_bytes(fetch(out[-1]["icon"]))
            print(f"downloaded {icon.relative_to(ROOT)}")

    path = ROOT / "apps.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    missing = [a["name"] for a in out if f"'{a['store']}'" not in page]
    if missing:
        print("on the App Store but not on the home page yet (add them to APPS in index.html): " + ", ".join(missing))
    try:
        sync_videos(out)
    except Exception as error:   # the channel feed is a bonus; never block the app sync on it
        print(f"videos.json not updated: {error}")
    if old.get("apps") == out:
        print(f"apps.json unchanged ({len(out)} apps)")
        return 0
    path.write_text(json.dumps({"synced": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "apps": out}, ensure_ascii=False, indent=1) + "\n")
    print(f"apps.json: {len(out)} apps, newest {out[0]['name']} {out[0]['version']} ({out[0]['updated'][:10]})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
