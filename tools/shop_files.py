#!/usr/bin/env python3
"""Build the paid-download files: tagged MP3s and one ZIP per album group.

    CF_ACCOUNT=.. CF_ACCESS_KEY=.. CF_TOKEN=.. DL_PREFIX=.. python3 tools/shop_files.py [--force]

Each published song gets a download copy with its title, artist, album, track
number and cover art built in, so it shows properly in music apps. Songs are
grouped into albums (the Law, the History Books, the five books of Psalms,
Wisdom & Poetry, the Prophets, the Gospels & Acts, the Letters & Revelation,
Other Songs) and each album is also offered as one ZIP.

Files go to the selah-audio bucket under DL_PREFIX, a long random folder name
that is never published; buyers only ever reach them through the site's
download links, which check their purchase first.

Only songs whose details changed since the last run are redone, and only the
ZIPs that contain them. The record of what was built is data/shop.json (no
secrets in it), which build.py reads to make the downloads page.

Needs: Pillow, boto3, ffmpeg. Not needed by build.py itself.
"""
import concurrent.futures as cf
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from build import OT_BOOKS, NT_BOOKS, canon_key, scripture_pos  # noqa: E402

DATA = ROOT / "data"
COVERS = ROOT / "src" / "covers"
CACHE = pathlib.Path(os.environ.get("SHOP_CACHE", "/home/claude/work/shopcache"))
BUCKET = "selah-audio"
ARTIST = "Selah Sound Collective"
VERSION = 1           # bump to force every file to be rebuilt

LAW = OT_BOOKS[:5]
HISTORY = OT_BOOKS[5:17]
WISDOM = ["Job", "Proverbs", "Ecclesiastes", "Song of Solomon", "Song of Songs"]
GOSPELS = NT_BOOKS[:5]

# (id, album title, testament)  — also the order shown on the downloads page
GROUPS = [
    ("law", "The Law", "ot"),
    ("history", "The History Books", "ot"),
    ("psalms-1", "Psalms · Book I", "ot"),
    ("psalms-2", "Psalms · Book II", "ot"),
    ("psalms-3", "Psalms · Book III", "ot"),
    ("psalms-4", "Psalms · Book IV", "ot"),
    ("psalms-5", "Psalms · Book V", "ot"),
    ("wisdom", "Wisdom & Poetry", "ot"),
    ("prophets", "The Prophets", "ot"),
    ("gospels", "The Gospels & Acts", "nt"),
    ("letters", "The Letters & Revelation", "nt"),
    ("other", "Other Songs", "nt"),
]
GROUP = {g: (t, tm) for g, t, tm in GROUPS}
SUBTITLE = {"law": "Genesis – Deuteronomy", "history": "Joshua – Esther",
            "psalms-1": "Psalms 1 – 41", "psalms-2": "Psalms 42 – 72",
            "psalms-3": "Psalms 73 – 89", "psalms-4": "Psalms 90 – 106",
            "psalms-5": "Psalms 107 – 150", "wisdom": "Job, Proverbs, Ecclesiastes, Song of Songs",
            "prophets": "Isaiah – Malachi", "gospels": "Matthew – Acts",
            "letters": "Romans – Revelation", "other": "Songs drawn from across Scripture"}


def group_of(song):
    b = song.get("book") or ""
    if b in LAW:
        return "law"
    if b in HISTORY:
        return "history"
    if b == "Psalms":
        ch = scripture_pos(song)[0]
        for lim, g in ((41, "psalms-1"), (72, "psalms-2"), (89, "psalms-3"), (106, "psalms-4")):
            if ch <= lim:
                return g
        return "psalms-5"
    if b in WISDOM:
        return "wisdom"
    if b in OT_BOOKS:
        return "prophets"
    if b in GOSPELS:
        return "gospels"
    if b in NT_BOOKS:
        return "letters"
    return "other"


def safe(name):
    name = name.replace(":", ".")
    name = re.sub(r'[\\/*?"<>|]', "-", name)
    return re.sub(r"\s+", " ", name).strip(" .")


def display_title(song):
    sc = (song.get("scripture") or "").strip()
    return f"{song['title']} ({sc})" if sc else song["title"]


def client():
    import boto3
    from botocore.config import Config
    e = os.environ
    return boto3.client(
        "s3", endpoint_url=f"https://{e['CF_ACCOUNT']}.r2.cloudflarestorage.com",
        aws_access_key_id=e["CF_ACCESS_KEY"],
        aws_secret_access_key=hashlib.sha256(e["CF_TOKEN"].encode()).hexdigest(),
        config=Config(signature_version="s3v4", retries={"max_attempts": 6}), region_name="auto")


def cover_for(song):
    from PIL import Image
    src = COVERS / (song.get("cover") or "")
    if not song.get("cover") or not src.exists():
        return None
    out = CACHE / "art" / f"{song['slug']}.jpg"
    if not out.exists() or out.stat().st_mtime < src.stat().st_mtime:
        out.parent.mkdir(parents=True, exist_ok=True)
        im = Image.open(src).convert("RGB")
        im.thumbnail((600, 600), Image.LANCZOS)
        im.save(out, quality=86, optimize=True)
    return out


def make_thumbs(songs):
    """Small cover images for the downloads page (src/thumbs, copied by build.py)."""
    from PIL import Image
    out_dir = ROOT / "src" / "thumbs"
    out_dir.mkdir(parents=True, exist_ok=True)
    made = 0
    for s in songs:
        src = COVERS / (s.get("cover") or "")
        if not s.get("cover") or not src.exists():
            continue
        out = out_dir / f"{s['slug']}.jpg"
        if out.exists() and out.stat().st_mtime >= src.stat().st_mtime:
            continue
        im = Image.open(src).convert("RGB")
        im.thumbnail((160, 160), Image.LANCZOS)
        im.save(out, quality=80, optimize=True, progressive=True)
        made += 1
    return made


def main():
    force = "--force" in sys.argv
    songs = [json.loads(p.read_text(encoding="utf-8")) for p in (DATA / "songs").glob("*.json")]
    songs = sorted([s for s in songs if s.get("status") == "published" and s.get("audio")], key=canon_key)
    print(f"thumbnails made: {make_thumbs(songs)}")
    if "--thumbs-only" in sys.argv:
        return
    prefix = os.environ["DL_PREFIX"].strip("/")

    manifest_path = DATA / "shop.json"
    old = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    old_songs, old_groups = old.get("songs", {}), old.get("groups", {})

    # plan: group, track number, and a signature of everything baked into the file
    members = {g: [] for g, _, _ in GROUPS}
    for s in songs:
        members[group_of(s)].append(s)
    plan = {}
    for g, items in members.items():
        for n, s in enumerate(items, 1):
            art = COVERS / (s.get("cover") or "")
            art_hash = hashlib.sha1(art.read_bytes()).hexdigest()[:12] if s.get("cover") and art.exists() else ""
            sig = hashlib.sha1(json.dumps([VERSION, s["audio"], display_title(s), s.get("scripture"),
                                           art_hash, g, n], ensure_ascii=False).encode()).hexdigest()[:16]
            plan[s["slug"]] = {"song": s, "group": g, "track": n, "sig": sig}

    todo = [p for slug, p in plan.items() if force or old_songs.get(slug, {}).get("sig") != p["sig"]]
    print(f"songs: {len(plan)} | to (re)build: {len(todo)}")

    s3 = client()
    (CACHE / "src").mkdir(parents=True, exist_ok=True)
    (CACHE / "tagged").mkdir(parents=True, exist_ok=True)

    def build_one(p):
        s, g, n = p["song"], p["group"], p["track"]
        src = CACHE / "src" / s["audio"]
        if not src.exists():
            s3.download_file(BUCKET, s["audio"], str(src))
        out = CACHE / "tagged" / f"{s['slug']}.mp3"
        art = cover_for(s)
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", str(src)]
        if art:
            cmd += ["-i", str(art), "-map", "0:a", "-map", "1:0", "-disposition:v", "attached_pic",
                    "-metadata:s:v", "title=Album cover", "-metadata:s:v", "comment=Cover (front)"]
        else:
            cmd += ["-map", "0:a"]
        cmd += ["-c", "copy", "-id3v2_version", "3", "-map_metadata", "-1",
                "-metadata", f"title={display_title(s)}", "-metadata", f"artist={ARTIST}",
                "-metadata", f"album_artist={ARTIST}", "-metadata", f"album={GROUP[g][0]}",
                "-metadata", f"track={n}", "-metadata", "genre=Christian",
                "-metadata", f"comment={(s.get('scripture') or '').strip()} — selahsoundcollective.com",
                str(out)]
        subprocess.run(cmd, check=True)
        s3.upload_file(str(out), BUCKET, f"{prefix}/mp3/{s['slug']}.mp3",
                       ExtraArgs={"ContentType": "audio/mpeg"})
        return s["slug"], out.stat().st_size

    sizes = {slug: v.get("size") for slug, v in old_songs.items()}
    with cf.ThreadPoolExecutor(6) as ex:
        for i, (slug, size) in enumerate(ex.map(build_one, todo), 1):
            sizes[slug] = size
            if i % 20 == 0 or i == len(todo):
                print(f"  tagged + uploaded {i}/{len(todo)}", flush=True)

    # ZIPs for any group whose membership or files changed
    new_groups = {}
    for g, title, tm in GROUPS:
        items = [plan[s["slug"]] for s in members[g]]
        if not items:
            continue
        gsig = hashlib.sha1("|".join(p["sig"] for p in items).encode()).hexdigest()[:16]
        zip_name = f"{ARTIST} - {safe(title)}.zip"
        entry = {"title": title, "subtitle": SUBTITLE[g], "testament": tm, "count": len(items),
                 "zipFile": zip_name, "sig": gsig, "zipSize": old_groups.get(g, {}).get("zipSize")}
        if force or old_groups.get(g, {}).get("sig") != gsig or not entry["zipSize"]:
            zpath = CACHE / f"{g}.zip"
            folder = f"{ARTIST} - {safe(title)}"
            with zipfile.ZipFile(zpath, "w", zipfile.ZIP_STORED) as z:
                for p in items:
                    s = p["song"]
                    f = CACHE / "tagged" / f"{s['slug']}.mp3"
                    if not f.exists():
                        s3.download_file(BUCKET, f"{prefix}/mp3/{s['slug']}.mp3", str(f))
                    z.write(f, f"{folder}/{p['track']:02d} {safe(display_title(s))}.mp3")
            s3.upload_file(str(zpath), BUCKET, f"{prefix}/zip/{g}.zip",
                           ExtraArgs={"ContentType": "application/zip"})
            entry["zipSize"] = zpath.stat().st_size
            zpath.unlink()
            print(f"  zip {g}: {len(items)} songs, {entry['zipSize'] / 1e6:.0f} MB", flush=True)
        new_groups[g] = entry

    manifest = {
        "note": "Written by tools/shop_files.py. Lists the paid download files; holds no secrets.",
        "order": [g for g, _, _ in GROUPS if g in new_groups],
        "groups": new_groups,
        "songs": {slug: {"group": p["group"], "track": p["track"], "sig": p["sig"],
                         "size": sizes.get(slug),
                         "file": f"{safe(display_title(p['song']))} - {ARTIST}.mp3"}
                  for slug, p in plan.items()},
    }
    manifest_path.write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    gone = sorted(set(old_songs) - set(plan))
    if gone:
        print(f"  no longer published (files left in storage): {gone}")
    print("done:", {g: v["count"] for g, v in new_groups.items()})


if __name__ == "__main__":
    main()
