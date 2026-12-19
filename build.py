#!/usr/bin/env python3
"""
Selah Sound Collective — static site generator.

Reads:
  data/site.json            site-wide settings
  data/songs/*.json         one record per song
  src/assets/*              shared css / js
  src/covers/*  src/audio/* media

Writes a complete static site to:
  docs/                     (deploy this folder — Cloudflare Pages or GitHub Pages)

Add a song = drop a new <slug>.json in data/songs/ (+ its cover and audio),
then run:  python3 build.py
"""
import datetime
import json, shutil, pathlib, html, hashlib, re

_VER = {}


def vurl(root, rel):
    """Asset URL with a content-hash version — changes automatically when the file changes,
    so browser/CDN caches can never serve a stale stylesheet, script, cover, or image."""
    if rel not in _VER:
        f = SRC / rel
        if not f.exists():
            f = OUT / rel          # audio may exist only in the built site
        _VER[rel] = hashlib.sha1(f.read_bytes()).hexdigest()[:8] if f.exists() else "0"
    return f"{root}{rel}?v={_VER[rel]}"

ROOT = pathlib.Path(__file__).parent
DATA = ROOT / "data"
SRC = ROOT / "src"
OUT = ROOT / "docs"

SPOTIFY = ("M12 0C5.4 0 0 5.4 0 12s5.4 12 12 12 12-5.4 12-12S18.66 0 12 0zm5.521 17.34c-.24.359-.66.48-1.021.24"
           "-2.82-1.74-6.36-2.101-10.561-1.141-.418.122-.779-.179-.899-.539-.12-.421.18-.78.54-.9 4.56-1.021 8.52-.6"
           " 11.64 1.32.42.18.479.659.301 1.02zm1.44-3.3c-.301.42-.841.6-1.262.3-3.239-1.98-8.159-2.58-11.939-1.38"
           "-.479.12-1.02-.12-1.14-.6-.12-.48.12-1.021.6-1.141C9.6 9.9 15 10.561 18.72 12.84c.361.181.54.78.241 1.2z"
           "m.12-3.36C15.24 8.4 8.82 8.16 5.16 9.301c-.6.179-1.2-.181-1.38-.721-.18-.601.18-1.2.72-1.381 4.26-1.26"
           " 11.28-1.02 15.721 1.621.539.3.719 1.02.419 1.56-.299.421-1.02.599-1.559.3z")
SHARE_NATIVE = ("M18 16.08c-.76 0-1.44.3-1.96.77L8.91 12.7c.05-.23.09-.46.09-.7s-.04-.47-.09-.7l7.05-4.11c.54.5 1.25.81"
                " 2.04.81 1.66 0 3-1.34 3-3s-1.34-3-3-3-3 1.34-3 3c0 .24.04.47.09.7L8.04 9.81C7.5 9.31 6.79 9 6 9c-1.66"
                " 0-3 1.34-3 3s1.34 3 3 3c.79 0 1.5-.31 2.04-.81l7.12 4.16c-.05.21-.08.43-.08.65 0 1.61 1.31 2.92 2.92"
                " 2.92s2.92-1.31 2.92-2.92-1.31-2.92-2.92-2.92z")
SHARE_X = "M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"
SHARE_FB = "M24 12.07C24 5.41 18.63 0 12 0S0 5.41 0 12.07c0 6.02 4.39 11.01 10.13 11.93v-8.44H7.08v-3.49h3.05V9.41c0-3.02 1.79-4.69 4.53-4.69 1.31 0 2.68.24 2.68.24v2.97h-1.51c-1.49 0-1.96.93-1.96 1.89v2.25h3.33l-.53 3.49h-2.8v8.44C19.61 23.08 24 18.09 24 12.07z"
SHARE_MAIL = "M20 4H4c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h16c1.1 0 2-.9 2-2V6c0-1.1-.9-2-2-2zm0 4-8 5-8-5V6l8 5 8-5z"

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" '
         'href="https://fonts.gstatic.com" crossorigin><link href="https://fonts.googleapis.com/css2?'
         'family=Gloock&family=Lora:ital,wght@0,400;0,500;0,600;1,400;1,500&family=Outfit:wght@300;400;500;600;700'
         '&display=swap" rel="stylesheet">')


def esc(s):
    return html.escape(str(s), quote=True)


def head(site, title, desc, root, og_image=None, canonical=None, extra="", og_type="website", jsonld=None,
         robots="index, follow, max-image-preview:large, max-snippet:-1"):
    og = og_image or site.get("ogImage", "")
    if og and not og.startswith("http"):
        base = site.get("baseUrl", "").rstrip("/")
        og = f"{base}/{vurl('', og.lstrip('/'))}" if base else og
    bits = [
        '<!DOCTYPE html><html lang="en"><head>',
        '<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">',
        f"<title>{esc(title)}</title>",
        f'<meta name="description" content="{esc(desc)}">',
        f'<meta property="og:type" content="{og_type}">',
        f'<meta property="og:title" content="{esc(title)}">',
        f'<meta property="og:description" content="{esc(desc)}">',
    ]
    if og:
        bits.append(f'<meta property="og:image" content="{esc(og)}">')
    if canonical:
        bits.append(f'<meta property="og:url" content="{esc(canonical)}">')
        bits.append(f'<link rel="canonical" href="{esc(canonical)}">')
    # Google Analytics (gtag.js)
    bits.append('<script async src="https://www.googletagmanager.com/gtag/js?id=G-HXR5J1NDZB"></script>'
                '<script>window.dataLayer=window.dataLayer||[];function gtag(){dataLayer.push(arguments);}'
                "gtag('js',new Date());gtag('config','G-HXR5J1NDZB');</script>")
    bits.append(f'<meta property="og:site_name" content="{esc(site["siteName"])}">')
    bits.append(f'<meta name="robots" content="{esc(robots)}">')
    bits.append('<meta name="twitter:card" content="summary_large_image">')
    bits.append(f'<meta name="twitter:title" content="{esc(title)}">')
    bits.append(f'<meta name="twitter:description" content="{esc(desc)}">')
    if og:
        bits.append(f'<meta name="twitter:image" content="{esc(og)}">')
    bits.append(FONTS)
    bits.append(f'<link rel="icon" href="{vurl(root, "assets/favicon.ico")}" sizes="any">')
    bits.append(f'<link rel="icon" type="image/png" sizes="32x32" href="{vurl(root, "assets/favicon-32.png")}">')
    bits.append(f'<link rel="apple-touch-icon" href="{vurl(root, "assets/apple-touch-icon.png")}">')
    bits.append(f'<link rel="stylesheet" href="{vurl(root, "assets/site.css")}">')
    if jsonld:
        bits.append('<script type="application/ld+json">'
                    + json.dumps(jsonld, ensure_ascii=False, separators=(",", ":"))
                    + '</script>')
    bits.append(extra)
    bits.append("</head>")
    return "".join(bits)


def nav(site, root, active=""):
    items = [("Music", "index.html", "songs"), ("About", "about.html", "about"),
             ("Listen", "listen.html", "listen"),
             ("Support", "support.html", "support"), ("Contact", "contact.html", "contact")]
    links = "".join(
        f'<a href="{root}{href}"{" class=\"active\"" if active==key else ""}>{label}</a>'
        for label, href, key in items)
    return (f'<header class="nav"><div class="nav-wrap">'
            f'<a class="brand" href="{root}index.html" aria-label="{esc(site["siteName"])} home">'
            f'<img class="brand-logo" src="{vurl(root, "assets/logo-full.png")}" alt="{esc(site["siteName"])}"></a>'
            f'<button class="nav-toggle" id="navToggle" aria-label="Menu">&#9776;</button>'
            f'<nav class="nav-links" id="navLinks">{links}</nav></div></header>')


def footer(site, root):
    items = [("Songs", "index.html"), ("Listen", "listen.html"), ("About", "about.html"),
             ("Contact", "contact.html"), ("Support", "support.html")]
    links = "".join(f'<a href="{root}{href}">{label}</a>' for label, href in items)
    return (f'<footer class="site-footer">'
            f'<a class="brand" href="{root}index.html" aria-label="{esc(site["siteName"])} home">'
            f'<img class="foot-logo" src="{vurl(root, "assets/logo-full.png")}" alt="{esc(site["siteName"])}"></a>'
            f'<div class="foot-links">{links}</div>'
            f'<div class="foot-note">{esc(site.get("tagline",""))}</div></footer>')


def split_columns(sections):
    counts = [len(s["lines"]) for s in sections]
    total = sum(counts) or 1
    half = total / 2.0
    best_k, best_diff, cum = len(sections), 1e9, 0
    for k in range(1, len(sections)):
        cum += counts[k - 1]
        if abs(cum - half) < best_diff:
            best_diff, best_k = abs(cum - half), k
    return sections[:best_k], sections[best_k:]


def column_html(sections):
    out = ['      <div class="col">']
    for s in sections:
        out.append(f'        <div class="section"><span class="label">{esc(s["label"])}</span>')
        for t, text in s["lines"]:
            attr = f' data-t="{t}"' if t is not None else ""
            out.append(f'          <span class="ln"{attr}>{text}</span>')
        out.append("        </div>")
    out.append("      </div>")
    return "\n".join(out)



def song_seo(site, song, canonical):
    """A distinct title, description and MusicRecording record for each song.

    Every page previously shared one description, which search engines treat as
    duplicate content and which wastes the strongest ranking signal a song page
    has: the passage it is drawn from. People search "psalm 23 song".
    """
    base = site.get("baseUrl", "").rstrip("/")
    # A few songs carry no scripture field but do have a matched verse; use it,
    # so "Five Smooth Stones" still surfaces for a 1 Samuel 17 search.
    scrip = (song.get("scripture") or "").strip() or (song.get("epigraphRef") or "").strip()
    title = f'{song["title"]} \u2014 {scrip} | {site["siteName"]}' if scrip \
        else f'{song["title"]} | {site["siteName"]}'

    bits = [f'{song["title"]} is a modern Christian song']
    if scrip:
        bits.append(f'drawn from {scrip}')
    bits.append(f'by {site["siteName"]}')
    desc = " ".join(bits) + "."
    epi = (song.get("epigraph") or "").strip()
    if epi:
        desc += f' \u201c{epi}.\u201d'
    desc += " Listen free with the full lyrics."
    if len(desc) > 300:
        desc = desc[:297].rsplit(" ", 1)[0] + "\u2026"

    ld = {
        "@context": "https://schema.org",
        "@type": "MusicRecording",
        "name": song["title"],
        "byArtist": {"@type": "MusicGroup", "name": site["siteName"],
                     "url": base + "/" if base else None},
        "genre": ["Christian", "Contemporary Christian Music", "Worship"],
        "inLanguage": "en",
    }
    if canonical:
        ld["url"] = canonical
        ld["mainEntityOfPage"] = canonical
    if song.get("cover"):
        ld["image"] = f'{base}/covers/{song["cover"]}' if base else song["cover"]
    audio_base = (site.get("audioBaseUrl") or "").rstrip("/")
    if song.get("audio") and audio_base:
        ld["audio"] = {"@type": "AudioObject",
                       "contentUrl": f'{audio_base}/{song["audio"]}',
                       "encodingFormat": "audio/mpeg"}
    if scrip:
        ld["about"] = {"@type": "CreativeWork", "name": scrip}
        ld["keywords"] = f'{scrip}, {song["title"]}, modern Christian music, scripture song'
    if song.get("spotify"):
        ld["sameAs"] = [song["spotify"]]
    ld = {k: v for k, v in ld.items() if v is not None}
    return title, desc, ld


def render_song(site, song, root="../", nxt=None):
    cover = song["cover"]
    title = song["title"]
    full_title = f'{title} \u2014 {site["siteName"]}'
    base = site.get("baseUrl", "").rstrip("/")
    canonical = f"{base}/songs/{song['slug']}.html" if base else None
    next_song = ""
    if nxt and nxt["slug"] != song["slug"]:
        nref = f' &middot; {esc(nxt["scripture"])}' if nxt.get("scripture") else ""
        next_song = (f'<div class="next-song"><a class="btn btn-goldline" href="{esc(nxt["slug"])}.html?play=1" rel="next">'
                     '<span>Play the Next Song</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 5v14l9-7zM16 5h2.5v14H16z"/></svg></a>'
                     f'<span class="ns-title">Next: {esc(nxt["title"])}{nref}</span></div>')
    og_image = f"{base}/covers/{cover}" if base else None
    cover_rel = "covers/" + cover
    cover_style = f"<style>:root{{--cover:url('{vurl(root, cover_rel)}')}}</style>"
    seo_title, seo_desc, seo_ld = song_seo(site, song, canonical)
    h = head(site, seo_title, seo_desc, root, og_type="music.song", jsonld=seo_ld,
             og_image=og_image, canonical=canonical, extra=cover_style)

    left, right = split_columns(song["sections"])
    cols = column_html(left) + "\n\n" + column_html(right)

    synced = any(t is not None for s in song["sections"] for t, _ in s["lines"])
    hint = ('<div class="sync-hint" id="syncHint">&#9834; Lyrics follow the music</div>'
            if synced else "")

    epi = ""
    if song.get("epigraph"):
        ref = f'<cite>{esc(song["epigraphRef"])}</cite>' if song.get("epigraphRef") else ""
        epi = f'<p class="epi">&ldquo;{esc(song["epigraph"])}&rdquo; {ref}</p>'

    whisper = f'<div class="whisper">{esc(song["whisper"])}</div>' if song.get("whisper") else ""
    listen_line = song.get("listenLine", "Press play and sit with the song.")
    spotify = song.get("spotify", "")
    share_text = song.get("shareText",
                          f'{title} \u2014 from {song.get("scripture","Scripture")}, by {site["siteName"]}.')

    sources = ""
    if song.get("audio"):
        # audioBaseUrl (e.g. an R2 bucket) keeps the big mp3s out of the repo.
        # Leave it blank in site.json to serve them from docs/audio instead.
        base = (site.get("audioBaseUrl") or "").rstrip("/")
        if base:
            sources += f'<source src="{esc(base)}/{esc(song["audio"])}" type="audio/mpeg">'
        else:
            sources += f'<source src="{vurl(root, "audio/" + song["audio"])}" type="audio/mpeg">'
    if song.get("audioFallback"):
        sources += f'<source src="{esc(song["audioFallback"])}" type="audio/mpeg">'

    spotify_cta = (f'<a class="btn btn-spotify" id="spotifyLink" href="{esc(spotify)}" target="_blank" rel="noopener">'
                   f'<svg viewBox="0 0 24 24"><path d="{SPOTIFY}"/></svg> Listen on Spotify</a>') if spotify else ""
    spotify_nb = (f'<a class="nb-spotify" href="{esc(spotify)}" target="_blank" rel="noopener" '
                  f'title="Listen on Spotify" aria-label="Listen on Spotify"><svg viewBox="0 0 24 24">'
                  f'<path d="{SPOTIFY}"/></svg></a>') if spotify else ""

    # "Find this on all other platforms" — artist-profile links (Spotify omitted; it has its own button)
    icons = json.loads((DATA / "icons.json").read_text(encoding="utf-8"))
    plat_names = {"applemusic": "Apple Music", "youtube": "YouTube", "deezer": "Deezer", "amazonmusic": "Amazon Music"}
    other = ""
    for pid, label in plat_names.items():
        url = site.get("artistLinks", {}).get(pid)
        if url:
            other += (f'<a class="oplat" href="{esc(url)}" target="_blank" rel="noopener" title="{esc(label)}" '
                      f'aria-label="{esc(label)}"><svg viewBox="0 0 24 24"><path d="{icons.get(pid,"")}"/></svg></a>')
    other_row = (f'<div class="other-plat"><span class="other-lab">Find this on all platforms</span>'
                 f'<div class="oplat-row">{other}</div></div>') if other else ""

    body = f"""<body>
{nav(site, root, "songs")}
<header class="hero">
  <div class="hero__bg"></div><div class="hero__veil"></div>
  <canvas id="viz"></canvas><div class="grain"></div>
  <h1 class="sr-only">{esc(title)} &mdash; {esc(site["siteName"])} ({esc(song.get("scripture",""))})</h1>
  <div class="hero__inner">
    <div class="release">
      <div class="cover-frame" role="img" aria-label="{esc(title)} cover"></div>
      <span class="tick tl"></span><span class="tick tr"></span><span class="tick bl"></span><span class="tick br"></span>
    </div>
    <div class="scrip"><span class="dia"></span> {esc(song.get("scripture",""))} <span class="dia"></span></div>
    {epi}
    {f'<div class="style-note">{esc(song["styleNote"])}</div>' if song.get("styleNote") else ""}
    <button class="play-hero" id="heroPlay" aria-label="Play song"><svg viewBox="0 0 24 24" id="heroIcon"><path d="M8 5v14l11-7z"/></svg></button>
    <div class="play-label" id="heroLabel">Play the Song</div>
  </div>
  <div class="scrollcue"><span>Lyrics</span><span class="bar"></span></div>
</header>

<main class="lyrics-wrap"><div class="panel">
  <span class="tick tl"></span><span class="tick tr"></span><span class="tick bl"></span><span class="tick br"></span>
  <div class="lyric-head">
    <div class="eyebrow">{esc(song.get("lyricEyebrow","Lyrics"))}</div>
    <h2>{esc(song.get("lyricHeading", title))}</h2>
    <div class="rule"></div>
    {hint}
  </div>
  <div class="cols" id="cols">
{cols}
  </div>
  {whisper}
</div></main>

<section class="listen">
  <div class="eyebrow">Listen &amp; Share</div>
  <p>{esc(listen_line)}</p>
  <div class="cta-row">
    <button class="btn btn-play" id="ctaPlay"><svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg><span id="ctaText">Play the Song</span></button>
    {spotify_cta}
  </div>
  {other_row}
  {render_buy_song(site, song, root)}
  {next_song}
  <div class="share">
    <span class="lab">Share this song</span>
    <div class="share-icons">
      <button class="ic" id="shareNative" title="Share" aria-label="Share"><svg viewBox="0 0 24 24"><path d="{SHARE_NATIVE}"/></svg></button>
      <a class="ic" id="shareX" target="_blank" rel="noopener" title="Share on X" aria-label="Share on X"><svg viewBox="0 0 24 24"><path d="{SHARE_X}"/></svg></a>
      <a class="ic" id="shareFb" target="_blank" rel="noopener" title="Share on Facebook" aria-label="Share on Facebook"><svg viewBox="0 0 24 24"><path d="{SHARE_FB}"/></svg></a>
      <a class="ic" id="shareMail" title="Share by email" aria-label="Share by email"><svg viewBox="0 0 24 24"><path d="{SHARE_MAIL}"/></svg></a>
    </div>
  </div>
</section>

{footer(site, root)}

<div class="nowbar" id="nowbar">
  <div class="nb-cover"></div>
  <div class="nb-meta"><div class="nb-title">{esc(title)}</div><div class="nb-band">{esc(site["siteName"])}</div></div>
  <button class="nb-play" id="nbPlay" aria-label="Play / pause"><svg viewBox="0 0 24 24" id="nbIcon"><path d="M8 5v14l11-7z"/></svg></button>
  <div class="nb-prog">
    <span class="time cur" id="tCur">0:00</span>
    <div class="track" id="track"><div class="fill" id="fill"></div><div class="knob" id="knob"></div></div>
    <span class="time dur" id="tDur">0:00</span>
  </div>
  {spotify_nb}
</div>
<div class="toast" id="toast">Link copied</div>

<audio id="audio" preload="metadata">{sources}</audio>
<script>window.SELAH_SONG={{title:{json.dumps(title)},shareText:{json.dumps(share_text)}}};</script>
<script src="{vurl(root, "assets/site.js")}"></script>
<script src="{vurl(root, "assets/player.js")}"></script>
</body></html>"""
    return h + body


OT_BOOKS = ["Genesis","Exodus","Leviticus","Numbers","Deuteronomy","Joshua","Judges","Ruth",
            "1 Samuel","2 Samuel","1 Kings","2 Kings","1 Chronicles","2 Chronicles","Ezra",
            "Nehemiah","Esther","Job","Psalms","Proverbs","Ecclesiastes",
            "Song of Solomon","Song of Songs",
            "Isaiah","Jeremiah","Lamentations","Ezekiel","Daniel","Hosea","Joel","Amos",
            "Obadiah","Jonah","Micah","Nahum","Habakkuk","Zephaniah","Haggai","Zechariah","Malachi"]
NT_BOOKS = ["Matthew","Mark","Luke","John","Acts","Romans","1 Corinthians","2 Corinthians",
            "Galatians","Ephesians","Philippians","Colossians","1 Thessalonians","2 Thessalonians",
            "1 Timothy","2 Timothy","Titus","Philemon","Hebrews","James","1 Peter","2 Peter",
            "1 John","2 John","3 John","Jude","Revelation"]

# Canonical position of every book, Genesis -> Revelation.
BOOK_ORDER = {b: i for i, b in enumerate(OT_BOOKS + NT_BOOKS)}

# Songs whose scripture is a narrative title ("Cain & Abel") or a bare book name
# carry no chapter to sort on, so their place in the book is set here.
CANON_HINTS = {
    "brothers-keeper":        (4, 0),    # Cain & Abel        -> Genesis 4
    "a-little-less":          (29, 0),   # Leah & Rachel      -> Genesis 29
    "beyond-the-waters":      (14, 0),   # the crossing       -> Exodus 14
    "sea-of-triumph":         (15, 0),   # Song of Moses      -> Exodus 15
    "where-the-pillars-fall": (16, 0),   # Samson & Delilah   -> Judges 16
    "five-smooth-stones":     (17, 0),   # David & Goliath    -> 1 Samuel 17
    "when-morning-stars-sang": (38, 7),  # Job 38:7
    "wisdom-of-the-wind":     (1, 0),    # Solomon's Vanity   -> Ecclesiastes 1
    "yet-i-will-rejoice":     (3, 17),   # Habakkuk 3:17-18
    "one-body-one-spirit":    (4, 4),    # Ephesians 4:4
}

_BOOKISH = re.compile(r"^\s*(?:[123]\s*)?[A-Za-z][A-Za-z\s.'&]*")
_CHAPVERSE = re.compile(r"(\d+)(?:\s*:\s*(\d+))?")


def scripture_pos(song):
    """(chapter, verse) for ordering. Handles 'Genesis 6-9', 'Prov.1:2-5', '1Thes.5:3-6'."""
    hint = CANON_HINTS.get(song.get("slug"))
    if hint:
        return hint
    s = (song.get("scripture") or "").strip()
    m = _BOOKISH.match(s)                 # drop the book-name prefix first, so
    rest = s[m.end():] if m else s        # the '1' of '1 Samuel 17' is never the chapter
    m2 = _CHAPVERSE.search(rest)
    if not m2:
        return (999, 0)                   # no chapter known -> end of its book
    return (int(m2.group(1)), int(m2.group(2) or 0))


def canon_key(song):
    """Sort songs as the Bible runs: Genesis -> Revelation, then by chapter and verse."""
    book = song.get("book", "") or ""
    if book in BOOK_ORDER:
        rank = (0, BOOK_ORDER[book])
    else:
        rank = (1, 0)                     # standalone songs sit after the books
    ch, vs = scripture_pos(song)
    return rank + (ch, vs, song.get("title", ""))


def render_library(site, songs, root=""):
    base = site.get("baseUrl", "").rstrip("/")
    canonical = f"{base}/index.html" if base else None
    base = site.get("baseUrl", "").rstrip("/")
    live_songs = [s for s in songs if s.get("status") == "published"]
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "MusicGroup",
         "@id": f"{base}/#artist" if base else "#artist",
         "name": site["siteName"],
         "description": site.get("description", ""),
         "genre": ["Christian", "Contemporary Christian Music", "Worship", "Scripture Song"],
         "url": f"{base}/" if base else None,
         "sameAs": [u for u in list((site.get("artistLinks") or {}).values())
                    + ([site["spotifyArtist"]] if site.get("spotifyArtist") else []) if u]},
        {"@type": "WebSite",
         "@id": f"{base}/#website" if base else "#website",
         "url": f"{base}/" if base else None,
         "name": site["siteName"],
         "description": site.get("description", ""),
         "inLanguage": "en",
         "publisher": {"@id": f"{base}/#artist" if base else "#artist"}},
        {"@type": "CollectionPage",
         "name": f'{site["siteName"]} \u2014 Songs',
         "url": canonical,
         "isPartOf": {"@id": f"{base}/#website" if base else "#website"},
         "about": {"@id": f"{base}/#artist" if base else "#artist"},
         "numberOfItems": len(live_songs)},
    ]}
    for node in ld["@graph"]:
        for k in [k for k, v in node.items() if v is None]:
            del node[k]
    h = head(site, f'Modern Christian Music from Scripture \u2014 {site["siteName"]}',
             site.get("description", ""), root, canonical=canonical, jsonld=ld)
    books = {s.get("book", "") for s in songs if s.get("book")}

    def group_of(book):
        if book in OT_BOOKS: return "ot"
        if book in NT_BOOKS: return "nt"
        return "other"

    groups = [("ot", "Old Testament", [b for b in OT_BOOKS if b in books]),
              ("nt", "New Testament", [b for b in NT_BOOKS if b in books]),
              ("other", "Other Songs", sorted(books - set(OT_BOOKS) - set(NT_BOOKS)))]
    group_chips = '<button class="chip on" data-group="all">All Songs</button>'
    book_rows = ""
    for gid, label, bs in groups:
        if not bs:
            continue
        group_chips += f'<button class="chip" data-group="{gid}">{esc(label)}</button>'
        row = "".join(f'<button class="chip chip-book" data-book="{esc(b)}">{esc(b)}</button>' for b in bs)
        book_rows += f'<div class="book-row" data-row="{gid}">{row}</div>'

    cards = []
    for s in songs:
        soon = s.get("status") != "published"
        cover = s.get("cover", "_coming-soon.jpg")
        cover_url = s.get("coverUrl", "")
        img_src = esc(cover_url) if cover_url else vurl(root, "covers/" + cover)
        has_art = bool(cover_url) or not soon
        dot = ('<span class="play-dot"><svg viewBox="0 0 24 24"><path d="M8 5v14l11-7z"/></svg></span>'
               if not soon else
               (f'<span class="play-dot sp"><svg viewBox="0 0 24 24"><path d="{SPOTIFY}"/></svg></span>'
                if s.get("spotify") else ""))
        badge = '<span class="badge">Coming soon</span>' if soon else ""
        sp_hint = ('<div class="card-sp"><svg viewBox="0 0 24 24"><path d="' + SPOTIFY + '"/></svg> Listen on Spotify</div>'
                   if soon and s.get("spotify") else "")
        inner = (f'<div class="card-cover{"" if has_art else " noart"}">'
                 f'<img class="card-img" src="{img_src}" alt="{esc(s["title"])} cover" loading="lazy">'
                 f'<div class="scrim"></div>{badge}{dot}</div>'
                 f'<div class="card-meta"><div class="card-title">{esc(s["title"])}</div>'
                 f'<div class="card-scrip">{esc(s.get("scripture",""))}</div>{sp_hint}</div>')
        attrs = (f'data-title="{esc(s["title"])}" data-book="{esc(s.get("book",""))}" '
                 f'data-group="{group_of(s.get("book",""))}"')
        if soon and s.get("spotify"):
            cards.append(f'<a class="song-card soon" href="{esc(s["spotify"])}" target="_blank" rel="noopener" {attrs}>{inner}</a>')
        elif soon:
            cards.append(f'<div class="song-card soon" {attrs}>{inner}</div>')
        else:
            cards.append(f'<a class="song-card" href="{root}songs/{esc(s["slug"])}.html" {attrs}>{inner}</a>')

    # "Over N songs" — derived from the catalogue and floored to a ten, so the
    # claim stays true as songs are added and never needs hand-editing.
    live = sum(1 for s in songs if s.get("status") == "published")
    over = max(10, ((live - 1) // 10) * 10)

    body = f"""<body>
<div class="page-bg"></div>
{nav(site, root, "songs")}
<section class="home-hero2">
  <div class="hh-eyebrow">/\u02c8si\u02d0.l\u0259/ \u2014 pause here, let it sink in</div>
  <h1 class="hh-selah">Selah</h1>
  <div class="hh-sub">Sound Collective</div>
  <p class="hh-tag">Ancient Scripture, Set to Today&rsquo;s Modern Music</p>
  <div class="hh-rule"><span></span></div>
  <div class="hh-proof">{over}+ songs &middot; all 150 psalms &middot; free with full lyrics</div>
  <div class="hh-ctas">
    <a class="btn btn-play" id="heroBrowse" href="#libSearch"><svg viewBox="0 0 24 24" width="13" height="13"><path d="M8 5v14l11-7z"/></svg>Start Listening</a>
    <a class="btn hh-ghost" href="listen.html">Streaming Services</a>
  </div>
  <div class="hh-rule hh-rule-end"><span></span></div>
</section>
<section class="home-intro">
  <p>In the psalms, one small word appears again and again: <em>Selah</em>. Pause here. Let what you just heard sink in.</p>
  <p>That&rsquo;s the invitation behind every song in this catalog &mdash; follow the Word as the music carries it, no two songs sounding alike. <span class="start">No account, no app. Start anywhere.</span></p>
  <p class="lead selah-line">Listen. Pause. Be inspired. <em>Selah.</em></p>
  <div class="rule"></div>
</section>
<main class="page page--after-hero">
  <div class="page-head">
    <div class="eyebrow">The Catalog</div>
    <h2 class="as-h1">Songs</h2>
    <div class="rule"></div>
  </div>
  <div class="filterbar">
    <input class="lib-search" id="libSearch" type="search" placeholder="Search songs&hellip;" aria-label="Search songs">
    <div class="chips">{group_chips}</div>
    <button class="chip toggle" id="hideSoon" aria-pressed="false">Hide coming soon</button>
  </div>
  <div class="book-rows" id="bookRows">{book_rows}</div>
  <div class="lib-grid" id="libGrid">
    {"".join(cards)}
  </div>
  <div class="lib-empty" id="libEmpty">No songs match that search yet.</div>
</main>
{footer(site, root)}
<script src="{vurl(root, "assets/site.js")}"></script>
</body></html>"""
    return h + body


def render_listen(site, root=""):
    icons = json.loads((DATA / "icons.json").read_text(encoding="utf-8"))
    songs = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((DATA / "songs").glob("*.json"))]
    by_slug = {s["slug"]: s for s in songs}

    def icon(iid):
        path = icons.get(iid, "")
        return f'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="{path}"/></svg>' if path else ""

    # Start here: three on-site songs
    sh = ""
    for slug in ["not-ashes-but-breath", "create-in-me", "let-them-be-one"]:
        s = by_slug.get(slug)
        if not s or s.get("status") != "published":
            continue
        scrip = (s.get("scripture") or s.get("epigraphRef") or "").strip()
        sh += (f'<a class="sh-song" href="songs/{slug}.html">'
               f'<img src="{vurl(root, "covers/" + s["cover"])}" alt="{esc(s["title"])} cover" loading="lazy">'
               f'<span class="sh-meta"><span class="sh-title">{esc(s["title"])}</span>'
               f'<span class="sh-scrip">{esc(scrip)}</span>'
               f'<span class="sh-play"><svg viewBox="0 0 24 24" width="10" height="10"><path d="M8 5v14l11-7z"/></svg>Play</span></span></a>')

    links = site.get("artistLinks") or {}
    plats = [pl for pl in site.get("platforms", []) if pl.get("id") != "spotify"]
    plat_tiles = "".join(
        f'<a class="plat" href="{esc(pl["url"])}" target="_blank" rel="noopener">{icon(pl["id"])}'
        f'<span>{esc(pl["name"])}</span></a>' for pl in plats)

    pls = site.get("playlists", [])
    playlists = ""
    if pls:
        cards = "".join(
            f'<a class="plist" href="{esc(pl["url"])}" target="_blank" rel="noopener">'
            f'{icon("spotify")}'
            f'<span class="plist-body"><span class="plist-name">{esc(pl["name"])}</span>'
            f'<span class="plist-desc">{esc(pl.get("desc",""))}</span></span>'
            f'<span class="plist-go">Follow</span></a>' for pl in pls)
        playlists = f"""<div class="plists">
      <div class="plists-label">Or follow a playlist</div>
      <p class="plists-lede">The songs gathered together, ready to press play &mdash; and new releases land in them on their own.</p>
      <div class="plist-row">{cards}</div>
    </div>"""

    socials = {s0["id"]: s0 for s0 in site.get("socials", [])}
    social_tiles = "".join(
        f'<a class="plat" href="{esc(socials[k]["url"])}" target="_blank" rel="noopener">{icon(k)}'
        f'<span>{esc(socials[k]["name"])}</span></a>'
        for k in ("instagram", "facebook") if k in socials)

    inner = f"""<div class="listen-page">
    <div class="start-here">
      <span class="tick tl"></span><span class="tick tr"></span><span class="tick bl"></span><span class="tick br"></span>
      <div class="sh-label">Start here \u2014 three to begin with</div>
      <div class="sh-grid">{sh}</div>
      <div class="sh-note">Plays right here \u2014 no account, no app</div>
    </div>
    <div class="plat-sec">
      <h2 class="plat-h">Stream the Songs</h2>
      <p class="plat-lede">Follow on the platform you already use \u2014 new releases will find you.</p>
      <div class="plat-grid plat-grid--lead">
        <a class="plat plat-lead" href="{esc(links.get("spotify", "#"))}" target="_blank" rel="noopener">
          <span class="pl-eyebrow">Most listeners are here</span>
          <span class="pl-name">Spotify</span>
          <span class="pl-lede">Follow the artist \u2014 every release, the day it lands.</span>
          <span class="pl-btn">Follow on Spotify</span>
        </a>
        {plat_tiles}
      </div>
      {playlists}
    </div>
    <div class="plat-sec">
      <h2 class="plat-h">Follow Along</h2>
      <p class="plat-lede">Behind the songs \u2014 new releases, the stories in the Scriptures, and what&rsquo;s coming next.</p>
      <div class="plat-grid plat-grid--lead">
        <a class="plat plat-lead plat-lead--gold" href="https://selahsoundcollective.substack.com/p/dear-father" target="_blank" rel="noopener">
          <span class="pl-eyebrow pl-eyebrow--gold">On the Substack</span>
          <span class="pl-post">&ldquo;Dear Father&rdquo; <em>\u2014 latest post</em></span>
          <span class="pl-lede">The Lord&rsquo;s Prayer as a slow ambient hymn &mdash; on the line that points down, not up, and the one place I added my own words.</span>
        </a>
        {social_tiles}
      </div>
    </div>
    </div>"""
    return content_page(site, root, "listen", "Everywhere the Music Lives", "Listen & Follow",
                        "Stream, follow, and share \u2014 wherever you listen.", inner, "listen.html")


# A distinct description per page; sharing one is duplicate content.
PAGE_DESC = {
    "about.html": ("Selah Sound Collective sets Scripture to modern Christian music \u2014 over 250 songs "
                   "from Genesis to Revelation. Produced by Dominic Rivard; gifts send children to camp."),
    "listen.html": ("Stream Selah Sound Collective on Spotify, Apple Music, YouTube, Deezer and Amazon "
                    "Music \u2014 modern Christian songs drawn from Scripture and the psalms."),
    "support.html": ("Support Selah Sound Collective. Gifts go to God\u2019s Work and to sending children "
                     "to camp who could not otherwise go."),
    "contact.html": ("Contact Selah Sound Collective \u2014 questions, song requests, or a hello. "
                     "Modern Christian music drawn from Scripture."),
}


def content_page(site, root, active, eyebrow, title, lede, inner_html, canonical_name):
    base = site.get("baseUrl", "").rstrip("/")
    canonical = f"{base}/{canonical_name}" if base else None
    desc = PAGE_DESC.get(canonical_name, site.get("description", ""))
    ld = {"@context": "https://schema.org", "@type": "WebPage",
          "name": title, "description": desc, "inLanguage": "en"}
    if canonical:
        ld["url"] = canonical
        ld["isPartOf"] = {"@type": "WebSite", "@id": f"{base}/#website"}
    h = head(site, f'{title} \u2014 {site["siteName"]}', desc, root, canonical=canonical, jsonld=ld)
    body = f"""<body>
<div class="page-bg"></div>
{nav(site, root, active)}
<main class="page">
  <div class="page-head">
    <div class="eyebrow">{esc(eyebrow)}</div>
    <h1>{esc(title)}</h1>
    {f'<p class="lede">{esc(lede)}</p>' if lede else ''}
    <div class="rule"></div>
  </div>
  {inner_html}
</main>
{footer(site, root)}
<script src="{vurl(root, "assets/site.js")}"></script>
</body></html>"""
    return h + body


def render_about(site, root=""):
    songs = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((DATA / "songs").glob("*.json"))]
    pub = [s for s in songs if s.get("status") == "published"]
    over = max(10, ((len(pub) - 1) // 10) * 10)
    books = len({s.get("book") for s in pub if s.get("book") not in (None, "", "Standalone")})
    inner = f"""<div class="stat-row">
    <div class="stat"><div class="stat-n">{over}+</div><div class="stat-l">Original songs</div></div>
    <div class="stat-div"></div>
    <div class="stat"><div class="stat-n">150</div><div class="stat-l">Every psalm, set</div></div>
    <div class="stat-div"></div>
    <div class="stat"><div class="stat-n">{books}</div><div class="stat-l">Books of the Bible</div></div>
    <div class="stat-div"></div>
    <div class="stat"><div class="stat-n">Free</div><div class="stat-l">With full lyrics</div></div>
    </div>
    <div class="about-cols">
    <div class="prose" style="margin:0">
    <p>The name comes from the psalms. Seventy-one times, right in the middle of the singing, one small word appears: <em>Selah</em>. Most scholars read it as a musical instruction. Stop here. Let the last line land before the next one begins.</p>
    <p>Selah Sound Collective was built on that instruction: over {over} songs that each take a passage of Scripture &mdash; a vow, a psalm, a moment of deliverance &mdash; and give it a melody you can sit inside. These are modern settings, and no two sound alike.</p>
    </div>
    <div class="about-photo">
    <span class="tick tl"></span><span class="tick tr"></span><span class="tick bl"></span><span class="tick br"></span>
    <img src="{vurl(root, "assets/about-writing.jpg")}" alt="Writing song lyrics beside an open Bible">
    </div>
    </div>
    <div class="prose">
    <p class="scripture">&ldquo;Speak to one another with psalms, hymns, and songs from the Spirit.&rdquo;<br><cite style="font-style:normal;font-size:.82em;letter-spacing:.08em">Ephesians 5:19</cite></p>
    <p>A song travels further than a page. You can read Ruth&rsquo;s vow and admire it; humming it for a week is harder to walk away from. That&rsquo;s the hope here: that somewhere between the second verse and the drive home, one of these follows you out of the car and into Monday.</p>
    <p>These songs and their lyrics are in no way a substitute for God&rsquo;s Word, and they are not a personal interpretation of it. They are a musical and poetic expression of what is written there: one more way to enjoy Scripture, to be inspired by it and to meditate on it. For the lyricist, writing them has been an additional form of Bible study, and listening can be the same for you.</p>
    <p>Selah Sound Collective is the brainchild of <strong>Dominic Rivard</strong>, who wrote the words to most of what you&rsquo;re hearing and produced the music with the help of today&rsquo;s latest technology. The songs are only half of it: what this project raises goes to God&rsquo;s Work, and to sending kids to camp &mdash; the ones who have earned a week away, and the ones whose families cannot get them there. Usually the same kids.</p>
    <p>Thank you for listening. And when a line catches you, do what the psalms say. Pause. <em>Selah.</em></p>
    </div>
    <div class="about-cta">
    <div class="ac-label">Not sure where to begin?</div>
    <div class="cta-row" style="justify-content:center">
      <a class="btn btn-play" href="{root}index.html?book=Psalms"><svg viewBox="0 0 24 24" width="12" height="12"><path d="M8 5v14l11-7z"/></svg><span>Start with the Psalms</span></a>
      <a class="btn btn-goldline" href="{root}index.html"><span>Browse all songs</span></a>
    </div>
    <div class="cta-row" style="justify-content:center;margin-top:14px">
      <a class="btn btn-goldline" href="{root}support.html"><span>Help Support This Work</span></a>
    </div>
    </div>"""
    return content_page(site, root, "about", "The Project", "About the Selah Project", site.get("tagline", ""), inner, "about.html")


def render_contact(site, root=""):
    endpoint = site.get("contactFormEndpoint", "#")
    email = site.get("contactEmail", "")
    mail_alt = (f'<p class="form-alt">Or email us directly at <a href="mailto:{esc(email)}">{esc(email)}</a>.</p>'
                if email else "")
    inner = f"""<form class="form" action="{esc(endpoint)}" method="POST">
    <div class="field"><label for="name">Your name</label><input id="name" name="name" type="text" required></div>
    <div class="field"><label for="email">Email</label><input id="email" name="email" type="email" required></div>
    <div class="field">
      <label>What&rsquo;s this about?</label>
      <div class="topic-chips">
        <label class="topic"><input type="radio" name="topic" value="Just a hello" checked><span>Just a hello</span></label>
        <label class="topic"><input type="radio" name="topic" value="Song request"><span>Song request</span></label>
        <label class="topic"><input type="radio" name="topic" value="Playing a song publicly"><span>Playing a song publicly</span></label>
        <label class="topic"><input type="radio" name="topic" value="Something else"><span>Something else</span></label>
      </div>
    </div>
    <div class="field"><label for="message">Message</label><textarea id="message" name="message" required></textarea></div>
    <button class="btn btn-play" type="submit"><span>Send Message</span></button>
    </form>
    {mail_alt}
    <div class="faq-card">
    <div class="faq-label">Before you write &mdash;</div>
    <p><strong>Can we play or sing these publicly?</strong> Yes &mdash; playing and singing the songs publicly is welcome and free. The full lyrics are on every song page; a note telling us where they&rsquo;re being heard always makes our week.</p>
    </div>"""
    return content_page(site, root, "contact", "Get in Touch", "Contact",
                        "Questions, song requests, or just a hello \u2014 we would love to hear from you.",
                        inner, "contact.html")


def _live(url):
    """A configured link, or empty if it is still a placeholder."""
    url = (url or "").strip()
    return "" if (not url or "REPLACE_WITH" in url) else url


def render_support(site, root=""):
    paypal = _live(site.get("donatePaypal"))
    stripe = _live(site.get("donateUrl"))
    links = site.get("artistLinks") or {}
    sp, ap = links.get("spotify"), links.get("applemusic")
    yt = links.get("youtube")
    am = links.get("amazonmusic")

    # streaming-first block
    stream = ""
    if sp or ap or yt or am:
        btns = ""
        if sp:
            btns += (f'<a class="btn btn-spotify" href="{esc(sp)}" target="_blank" rel="noopener">'
                     f'<span>Follow on Spotify</span></a>')
        if ap:
            btns += (f'<a class="btn btn-goldline" href="{esc(ap)}" target="_blank" rel="noopener">'
                     f'<span>Apple Music</span></a>')
        if yt:
            btns += (f'<a class="btn btn-youtube" href="{esc(yt)}" target="_blank" rel="noopener">'
                     f'<span>YouTube</span></a>')
        if am:
            btns += (f'<a class="btn btn-amazon" href="{esc(am)}" target="_blank" rel="noopener">'
                     f'<span>Amazon Music</span></a>')
        stream = f"""<div class="stream-first">
    <div class="sf-label">The free way &mdash; just listen</div>
    <p>Stream the songs, add them to your playlists, share one with a friend. The royalties go to the same work as every gift below &mdash; and it costs you nothing.</p>
    <div class="cta-row" style="justify-content:center">{btns}</div>
    </div>"""

    give = paypal or stripe
    amounts = ""
    if give:
        cards = [("$5", "toward the music"),
                 ("$15", "toward a camper&rsquo;s week"),
                 ("$50", "toward getting a kid to camp")]
        amounts = '<div class="amount-cards">' + "".join(
            f'<a class="amt{" amt--hl" if n == "$15" else ""}" href="{esc(give)}" target="_blank" rel="noopener">'
            f'<span class="amt-n">{n}</span><span class="amt-l">{l}</span></a>' for n, l in cards) + "</div>"

    btns = []
    if stripe:
        btns.append(f'<a class="btn btn-play" href="{esc(stripe)}" target="_blank" rel="noopener"><span>Give by Card</span></a>')
    if paypal:
        cls = "btn btn-goldline" if stripe else "btn btn-play"
        btns.append(f'<a class="{cls}" href="{esc(paypal)}" target="_blank" rel="noopener"><span>Give with PayPal</span></a>')
    cta = ('<div class="cta-row" style="justify-content:center">' + "".join(btns) + '</div>') if btns else ""

    inner = f"""{stream}
    {render_shop(site, root)}
    <div class="support-card">
    <span class="tick tl"></span><span class="tick tr"></span><span class="tick bl"></span><span class="tick br"></span>
    <p class="prose" style="margin-bottom:0">Selah Sound Collective is a labour of love. What you give goes to God&rsquo;s Work, and to sending kids to camp &mdash; the ones who have earned a week away, and the ones whose families cannot get them there.</p>
    {amounts}
    {cta}
    <p class="support-note">Every gift, of any size, is received with deep gratitude.</p>
    </div>"""
    return content_page(site, root, "support", "Give", "Support the Work",
                        "Help keep the songs coming.", inner, "support.html")


# ---------------------------------------------------------------------------
# Paid downloads ("Own the Music"). The files themselves are made by
# tools/shop_files.py, which records them in data/shop.json; the checkout and
# download links are Cloudflare Pages Functions in functions/ + shop/.
# ---------------------------------------------------------------------------

_SHOP_MAN = []

# The music license (PDF made by tools/license_pdf.py, copied to docs/license/).
LICENSE_PDF = "license/selah-music-license.pdf"


def license_url(root):
    # versioned like the other assets: browsers keep a PDF for hours, so a revised
    # license must arrive at a new address or people keep seeing the old one
    return vurl(root, LICENSE_PDF) if (SRC / LICENSE_PDF).exists() else ""


def shop_manifest():
    if not _SHOP_MAN:
        p = DATA / "shop.json"
        _SHOP_MAN.append(json.loads(p.read_text(encoding="utf-8")) if p.exists() else None)
    return _SHOP_MAN[0]


def _price(n):
    return f"${n:.2f}" if n % 1 else f"${n:.0f}"


def render_buy_song(site, song, root="../"):
    """'Download the song for $1.50' under Listen & Share (only when the shop is on)."""
    shop = site.get("shop") or {}
    man = shop_manifest()
    p = (shop.get("products") or {}).get("song")
    if not (shop.get("enabled") and shop.get("paypalClientId") and man and p
            and song["slug"] in man["songs"]):
        return ""
    cfg = {"clientId": shop["paypalClientId"], "currency": shop.get("currency", "CAD"),
           "price": p["price"], "slug": song["slug"]}
    price = _price(p["price"])
    lic = license_url(root)
    agree = (f'<p class="sco-agree">By purchasing, you agree to the '
             f'<a href="{lic}" target="_blank" rel="noopener">Selah Music License</a>.</p>' if lic else "")
    return f"""<div class="buy-song" id="buySong" data-buy='{esc(json.dumps(cfg))}'>
    <div class="buy-row">
      <button class="btn btn-goldline" type="button" id="buyBtn" aria-expanded="false"><svg viewBox="0 0 24 24"><path d="M5 20h14v-2H5v2zM19 9h-4V3H9v6H5l7 7 7-7z"/></svg><span>Download the song for {price}</span></button>
      <a class="btn btn-goldline" href="{root}support.html#own"><svg viewBox="0 0 24 24"><path d="M20 2H8c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V4c0-1.1-.9-2-2-2zm-2 5h-3v5.5c0 1.38-1.12 2.5-2.5 2.5S10 13.88 10 12.5s1.12-2.5 2.5-2.5c.57 0 1.08.19 1.5.51V5h4v2zM4 6H2v14c0 1.1.9 2 2 2h14v-2H4V6z"/></svg><span>Download all songs</span></a>
    </div>
    <div class="buy-panel" id="buyPanel" hidden>
      <p class="buy-note">MP3 with its album art &middot; {price} {esc(cfg["currency"])} &middot; PayPal or any card</p>
      {agree}
      <div class="sco-pp" id="buyPP"></div>
      <p class="sco-msg" id="buyMsg" role="status" aria-live="polite"></p>
    </div>
    <script src="{vurl(root, "assets/buysong.js")}" defer></script>
  </div>"""


def _mb(n):
    return f"{n / 1e6:.0f} MB" if n and n >= 1e6 else (f"{n / 1e6:.1f} MB" if n else "")


def render_shop(site, root=""):
    shop = site.get("shop") or {}
    man = shop_manifest()
    if not shop.get("enabled") or not shop.get("paypalClientId") or not man:
        return ""
    groups = man["groups"]
    ot = sum(g["count"] for g in groups.values() if g["testament"] == "ot")
    nt = sum(g["count"] for g in groups.values() if g["testament"] == "nt")
    total = ot + nt
    size = sum((s.get("size") or 0) for s in man["songs"].values())
    discs = max(1, -(-size // 680_000_000))
    pr = {k: v["price"] for k, v in shop["products"].items()}
    ship = shop["shipping"]
    book = shop.get("book") if "book" in shop["products"] else None
    cards = [
        ("ot", "Old Testament Collection", f"${pr['ot']}", f"{ot} songs",
         "Genesis to Malachi, with all 150 psalms", ""),
        ("nt", "New Testament Collection", f"${pr['nt']}", f"{nt} songs",
         "Matthew to Revelation, plus songs drawn from across Scripture", ""),
        ("all", "Complete Collection", f"${pr['all']}", f"All {total} songs",
         "Every song, Old and New Testament" + (", plus The Book of Lyrics" if book else ""), "Best value"),
        ("set", "On USB or MP3 Discs", f"${pr['set']}", f"All {total} songs, mailed to you",
         f"A USB stick or {discs} MP3 discs, with the downloads"
         + (" and The Book of Lyrics included" if book else " included"), ""),
    ]
    html_cards = "".join(
        f'<button type="button" class="shop-card" data-product="{k}" aria-pressed="false">'
        + (f'<span class="sc-badge">{esc(badge)}</span>' if badge else "")
        + f'<span class="sc-name">{esc(name)}</span><span class="sc-price">{esc(price)}'
        + ('<small> + shipping</small>' if k == "set" else "")
        + f'</span><span class="sc-count">{esc(count)}</span><span class="sc-desc">{esc(desc)}</span></button>'
        for k, name, price, count, desc, badge in cards)
    if book:
        html_cards += (
            '<button type="button" class="shop-card shop-card-book" data-product="book" aria-pressed="false">'
            f'<img class="scb-art" src="{vurl(root, "assets/book-of-lyrics-3d.webp")}" alt="" width="440" height="782" loading="lazy">'
            '<span class="scb-text">'
            f'<span class="sc-name">{esc(book["title"])}</span>'
            f'<span class="sc-price">{_price(pr["book"])}</span>'
            f'<span class="sc-count">The lyrics of {book.get("songs", total)} songs &middot; {book["pages"]} pages</span>'
            f'<span class="sc-desc">{book.get("songs", total)} songs with their cover art and scripture, in the order of the Bible. '
            'You get two files: a PDF to print or read on any device, and an EPUB for Kindle and other e-readers.</span>'
            '</span></button>')
    cfg = {"clientId": shop["paypalClientId"], "currency": shop.get("currency", "CAD"),
           "products": shop["products"], "formats": shop["formats"], "shipping": ship}
    fmt_opts = "".join(
        f'<label class="sco-opt"><input type="radio" name="fmt" value="{esc(k)}"{" checked" if i == 0 else ""}>'
        f'<span>{esc(v)}' + ('<em> — plays in computers and most car stereos</em>' if k == "mp3cd" else "")
        + '</span></label>' for i, (k, v) in enumerate(shop["formats"].items()))
    song_p = (shop["products"].get("song") or {}).get("price")
    single = (f'<p class="shop-single">Just want one song? Every song can also be bought on its own for '
              f'<strong>{_price(song_p)}</strong> and downloaded right away &mdash; look for the '
              f'Download button on the song&rsquo;s page. <a href="{root}index.html#libSearch">Browse the songs</a></p>'
              if song_p else "")
    book_lede = ", and the words to every song are gathered in The Book of Lyrics" if book else ""
    lic = license_url(root)
    agree = (f'<p class="sco-agree">By purchasing, you agree to the '
             f'<a href="{lic}" target="_blank" rel="noopener">Selah Music License</a>.</p>' if lic else "")
    return f"""<section class="shop" id="own" data-shop='{esc(json.dumps(cfg, ensure_ascii=False))}'>
    <div class="shop-label">Own the music</div>
    <p class="shop-lede">Take the songs with you. Every song comes as an MP3 with its album art, ready for your phone, car or computer{book_lede}. New songs join your collection as they are released, and every purchase supports the same work as a gift.</p>
    <div class="shop-cards">{html_cards}</div>
    <div class="shop-checkout" id="shopCheckout" hidden>
      <div class="sco-head"><span class="sco-name" id="scoName"></span><span class="sco-total" id="scoTotal"></span></div>
      <div class="sco-opts" id="scoOpts" hidden>
        <fieldset><legend>Format</legend>{fmt_opts}</fieldset>
        <fieldset><legend>Shipping</legend>
          <label class="sco-opt"><input type="radio" name="ship" value="ca" checked><span>Canada &mdash; ${ship['ca']}</span></label>
          <label class="sco-opt"><input type="radio" name="ship" value="intl"><span>Outside Canada &mdash; ${ship['intl']}</span></label>
        </fieldset>
      </div>
      {agree}
      <div class="sco-pp" id="ppButtons"></div>
      <p class="sco-msg" id="scoMsg" role="status" aria-live="polite"></p>
    </div>
    {single}
    <p class="shop-fine">Prices in Canadian dollars. Pay with PayPal or any credit or debit card &mdash; no PayPal account needed. Already bought? <a href="{root}downloads/">Find your downloads</a>.</p>
    <script src="{vurl(root, "assets/shop.js")}" defer></script>
    </section>"""


def render_downloads(site, songs, man, root="../"):
    by_slug = {s["slug"]: s for s in songs}
    sections = []
    toc = []
    for gid in man["order"]:
        g = man["groups"][gid]
        rows = []
        items = sorted(((slug, v) for slug, v in man["songs"].items() if v["group"] == gid),
                       key=lambda x: x[1]["track"])
        for slug, v in items:
            s = by_slug.get(slug)
            if not s:
                continue
            thumb = (f'<img src="{vurl(root, "thumbs/" + slug + ".jpg")}" alt="" width="56" height="56" loading="lazy">'
                     if (SRC / "thumbs" / f"{slug}.jpg").exists() else '<span class="dlr-noart"></span>')
            rows.append(
                f'<li class="dl-row">{thumb}<span class="dlr-text"><span class="dlr-title">{esc(s["title"])}</span>'
                f'<span class="dlr-ref">{esc(s.get("scripture") or "")}</span></span>'
                f'<span class="dlr-size">{_mb(v.get("size"))}</span>'
                f'<a class="dlr-btn" data-mp3="{esc(slug)}" aria-label="Download {esc(s["title"])}">MP3</a></li>')
        toc.append(f'<a class="chip" href="#g-{gid}" data-t="{g["testament"]}">{esc(g["title"])}</a>')
        sections.append(
            f'<section class="dl-group" id="g-{gid}" data-t="{g["testament"]}" hidden>'
            f'<div class="dlg-head"><div><h2>{esc(g["title"])}</h2>'
            f'<div class="dlg-sub">{esc(g["subtitle"])} &middot; {g["count"]} song{"s" if g["count"] != 1 else ""}</div></div>'
            f'<a class="btn btn-goldline dlg-zip" data-zip="{gid}"><span>Whole album &middot; ZIP {_mb(g.get("zipSize"))}</span></a></div>'
            f'<ol class="dl-list">{"".join(rows)}</ol></section>')
    book = (site.get("shop") or {}).get("book")
    book_html = ""
    if book and "book" in site["shop"]["products"]:
        f = book["files"]
        book_html = (
            '<section class="dl-group dl-book" id="dlBook" hidden>'
            f'<img class="dlb-art" src="{vurl(root, "assets/book-of-lyrics.jpg")}" alt="" width="130" height="195" loading="lazy">'
            f'<div class="dlb-text"><h2>{esc(book["title"])}</h2>'
            f'<div class="dlg-sub">The lyrics of {book.get("songs", "every")} songs &middot; {book["pages"]} pages'
            '<span id="dlBookInc"> &middot; included with your collection</span></div>'
            '<div class="dlb-btns">'
            f'<a class="btn btn-goldline dlg-zip" data-book="pdf"><span>PDF &middot; {_mb(f["pdf"]["size"])}</span></a>'
            f'<a class="btn btn-goldline dlg-zip" data-book="epub"><span>EPUB &middot; {_mb(f["epub"]["size"])}</span></a></div>'
            '<p class="dlb-note">The PDF is laid out for printing and reads well on any screen. The EPUB is for e-readers: '
            'for a Kindle, send it to your device with Amazon&rsquo;s Send to Kindle.</p></div></section>')
    lic = license_url(root)
    lic_line = (f'<p class="dl-lic-line" id="dlLicLine">Your songs come with the '
                f'<a href="#license">Selah Music License</a> &mdash; what you may and may not do with them.</p>'
                if lic else "")
    lic_html = f"""<section class="dl-license" id="license">
      <div class="eyebrow">Using the music</div>
      <h2>Your Music License</h2>
      <p class="dll-lede">Every song you download comes with a royalty-free license, so the music can go to work in your own projects.</p>
      <ul class="dll-list">
        <li><strong>You may</strong>Use the songs in your own videos, podcasts, games, apps and client work, personal or commercial. No further royalties are owed.</li>
        <li><strong>You may not</strong>Resell or give away the files, register the songs as your own (YouTube Content ID, a distributor or a rights organization), release remixes, or use them to train AI.</li>
        <li><strong>Ownership</strong>Selah Sound Collective keeps the copyright. A credit, &ldquo;Music by Selah Sound Collective,&rdquo; is appreciated but never required.</li>
      </ul>
      <a class="btn btn-goldline dlg-zip" href="{lic}" target="_blank" rel="noopener"><span>Read the full license &middot; PDF</span></a>
      <p class="dll-fine">This is a summary. The PDF is the agreement.</p>
    </section>""" if lic else ""
    mail = '<a href="mailto:hello@selahsoundcollective.com">hello@selahsoundcollective.com</a>'
    if lic:
        book_note = ('<span id="dlTermsBookNote"> The Book of Lyrics is not part of the music license and is for '
                     'the purchaser only.</span>' if book_html else "")
        terms = ('<p class="dl-terms"><span id="dlTermsMusic">These files are for the purchaser only. Use the music '
                 'in your own projects as the license allows, but please do not send, share, post or resell the MP3 '
                 f'files themselves.{book_note}</span>'
                 '<span id="dlTermsBook" hidden>The Book of Lyrics is for the purchaser only. Please do not send, '
                 'share or distribute it without the explicit consent of Selah Sound Collective.</span>'
                 f' For permission or any question, write to {mail}.</p>')
    else:
        terms = (f'<p class="dl-terms">These music files{" and The Book of Lyrics" if book_html else ""} are for the '
                 'purchaser only. Please do not send, share or distribute them without the explicit consent of '
                 f'Selah Sound Collective. For permission or any question, write to {mail}.</p>')
    desc = "Your Selah Sound Collective downloads."
    h = head(site, f"Your Downloads — {site['siteName']}", desc, root, robots="noindex, nofollow")
    body = f"""<body>
<div class="page-bg"></div>
{nav(site, root, "support")}
<main class="page dl-page">
  <div class="page-head">
    <div class="eyebrow">Own the Music</div>
    <h1>Your Downloads</h1>
    <div class="rule"></div>
  </div>
  <p class="dl-loading" id="dlLoading">Checking your link&hellip;</p>
  <div class="dl-gate" id="dlGate" hidden>
    <p>Bought a collection? Open the link from your purchase, or find your order here.</p>
    <form class="dl-find" id="dlFind">
      <label>Email you paid with<input type="email" name="email" required autocomplete="email"></label>
      <label>Order number<input type="text" name="invoice" required placeholder="SSC-XXXXXXXX" autocomplete="off"></label>
      <button class="btn btn-play" type="submit"><span>Find my downloads</span></button>
    </form>
    <p class="dl-msg" id="dlMsg" role="status" aria-live="polite"></p>
    <p class="dl-note">Your order number is on your PayPal receipt. Still stuck? Write to <a href="mailto:hello@selahsoundcollective.com">hello@selahsoundcollective.com</a>.<br>Not a buyer yet? <a href="{root}support.html#own">See the collections</a>.</p>
  </div>
  <div class="dl-owned" id="dlOwned" hidden>
    <div class="dl-thanks" id="dlThanks" hidden></div>
    <div class="dl-keep">
      <p><strong>Keep this page.</strong> It is your private link to your downloads &mdash; bookmark it, or email it to yourself. Order number: <b id="dlInvoice"></b></p>
      <div class="cta-row"><button class="btn btn-goldline" type="button" id="dlCopy"><span>Copy my link</span></button><a class="btn btn-goldline" id="dlMail"><span>Email me the link</span></a></div>
      {lic_line}
    </div>
    <nav class="dl-toc">{"".join(toc)}</nav>
    {book_html}
    {"".join(sections)}
    {lic_html}
    {terms}
  </div>
</main>
{footer(site, root)}
<script src="{vurl(root, "assets/site.js")}"></script>
<script src="{vurl(root, "assets/downloads.js")}"></script>
</body></html>"""
    return h + body


def write_shop_files(site, songs):
    shop = site.get("shop") or {}
    # shop/config.js — what the Functions charge, straight from site.json
    cfg = {"paypalClientId": shop.get("paypalClientId", ""), "paypalEnv": shop.get("paypalEnv", "live"),
           "currency": shop.get("currency", "CAD"), "products": shop.get("products", {}),
           "formats": shop.get("formats", {}), "shipping": shop.get("shipping", {}),
           "book": shop.get("book") or None}
    (ROOT / "shop").mkdir(exist_ok=True)
    (ROOT / "shop" / "config.js").write_text(
        "// Written by build.py from data/site.json (\"shop\"). Edit prices there, not here.\n"
        f"export const CONFIG = {json.dumps(cfg, indent=2, ensure_ascii=False)};\n", encoding="utf-8")
    man = shop_manifest()
    if not man:
        return
    live = [s for s in songs if s.get("status") == "published"]
    tm = {gid: g["testament"] for gid, g in man["groups"].items()}
    names = {x["slug"]: (f'{x["title"]} ({x["scripture"]})' if x.get("scripture") else x["title"]) for x in live}
    cat = {"songs": {slug: {"t": tm[v["group"]], "g": v["group"], "file": v["file"], "n": names.get(slug, slug)}
                     for slug, v in man["songs"].items()},
           "groups": {gid: {"t": g["testament"], "zipFile": g["zipFile"]} for gid, g in man["groups"].items()}}
    (OUT / "downloads").mkdir(exist_ok=True)
    (OUT / "downloads" / "catalog.json").write_text(json.dumps(cat, separators=(",", ":"), ensure_ascii=False),
                                                    encoding="utf-8")
    (OUT / "downloads" / "index.html").write_text(render_downloads(site, live, man), encoding="utf-8")
    missing = sorted(s["slug"] for s in live if s["slug"] not in man["songs"])
    if missing:
        print(f"  !! no download file yet for {len(missing)} song(s): {', '.join(missing)}"
              f" -- run tools/shop_files.py")


def write_seo_files(site, songs):
    """sitemap.xml, robots.txt and llms.txt.

    llms.txt is for answer engines: a plain, factual summary they can quote.
    Structured data and a clean sitemap do the same job for classic search.
    """
    base = site.get("baseUrl", "").rstrip("/")
    if not base:
        return
    today = datetime.date.today().isoformat()
    live = [s for s in songs if s.get("status") == "published"]

    urls = [(f"{base}/", "1.0", "weekly"), (f"{base}/listen.html", "0.7", "monthly"),
            (f"{base}/about.html", "0.6", "monthly"), (f"{base}/support.html", "0.5", "monthly"),
            (f"{base}/contact.html", "0.4", "yearly")]
    urls += [(f"{base}/songs/{s['slug']}.html", "0.8", "monthly") for s in live]
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, pri, freq in urls:
        sm.append(f"<url><loc>{esc(loc)}</loc><lastmod>{today}</lastmod>"
                  f"<changefreq>{freq}</changefreq><priority>{pri}</priority></url>")
    sm.append("</urlset>")
    (OUT / "sitemap.xml").write_text("\n".join(sm), encoding="utf-8")

    # Answer engines are how people will find this next; let them read it.
    (OUT / "robots.txt").write_text(
        "User-agent: *\nAllow: /\n\n"
        "# Answer engines are welcome to read and cite these pages.\n"
        "User-agent: GPTBot\nAllow: /\n\n"
        "User-agent: ClaudeBot\nAllow: /\n\n"
        "User-agent: PerplexityBot\nAllow: /\n\n"
        "User-agent: Google-Extended\nAllow: /\n\n"
        "User-agent: CCBot\nAllow: /\n\n"
        f"Sitemap: {base}/sitemap.xml\n", encoding="utf-8")

    books = {}
    for s in live:
        b = s.get("book") or "Other"
        books[b] = books.get(b, 0) + 1
    psalms = books.get("Psalms", 0)
    lines = [f"# {site['siteName']}", "",
             f"> {site.get('description','')}", "",
             f"{site['siteName']} is a modern Christian music project that sets passages of the Bible to "
             f"original songs. The catalogue holds {len(live)} songs spanning "
             f"{len([b for b in books if b not in ('Standalone','Other')])} books of Scripture, "
             f"from Genesis to Revelation, including all 150 psalms set to music one by one.",
             "",
             "Every song streams free on the site with its full lyrics and the passage it is drawn from. "
             "The songs are also on Spotify, Apple Music, YouTube, Deezer and Amazon Music.",
             "",
             "Funds raised support God's Work and send children to camp.",
             "",
             "## Pages", "",
             f"- [Songs]({base}/): the full catalogue, filterable by testament and book",
             f"- [Listen]({base}/listen.html): streaming links",
             f"- [About]({base}/about.html): the project and the people behind it",
             f"- [Support]({base}/support.html): donations",
             f"- [Contact]({base}/contact.html): get in touch", "",
             "## Catalogue", ""]
    for s in sorted(live, key=lambda x: x["title"]):
        ref = (s.get("scripture") or s.get("epigraphRef") or "").strip()
        lines.append(f"- [{s['title']}]({base}/songs/{s['slug']}.html)"
                     + (f" \u2014 {ref}" if ref else ""))
    (OUT / "llms.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"  seo: sitemap.xml ({len(urls)} urls), robots.txt, llms.txt ({len(live)} songs, {psalms} psalms)")


def main():
    site = json.loads((DATA / "site.json").read_text(encoding="utf-8"))
    songs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((DATA / "songs").glob("*.json"))]
    songs.sort(key=canon_key)

    # Rebuild docs/ — but never destroy audio we cannot regenerate. The mp3s are
    # large, so a clone of this repo may carry them only in docs/audio (src/audio
    # is optional). Wiping docs/ blindly would delete the only copy.
    remote_audio = bool((site.get("audioBaseUrl") or "").strip())
    src_audio = SRC / "audio"
    have_src_audio = src_audio.is_dir() and any(src_audio.glob("*.mp3"))
    if OUT.exists():
        for child in OUT.iterdir():
            if child.name == "audio" and not have_src_audio and not remote_audio:
                continue                       # keep the only copy of the music
            shutil.rmtree(child) if child.is_dir() else child.unlink()
    (OUT / "songs").mkdir(parents=True, exist_ok=True)
    shutil.copytree(SRC / "assets", OUT / "assets")
    shutil.copytree(SRC / "covers", OUT / "covers")
    if (SRC / "thumbs").is_dir():
        shutil.copytree(SRC / "thumbs", OUT / "thumbs")
    if (SRC / "license").is_dir():
        shutil.copytree(SRC / "license", OUT / "license")
    if have_src_audio and not remote_audio:
        shutil.copytree(src_audio, OUT / "audio", dirs_exist_ok=True)

    # Cloudflare Pages: long-cache immutable media, short-cache pages
    # Cloudflare Pages: long-cache fingerprinted assets, always revalidate pages
    headers = ("/*\n  X-Content-Type-Options: nosniff\n  Cache-Control: public, max-age=0, must-revalidate\n"
               "/assets/*\n  Cache-Control: public, max-age=31536000, immutable\n"
               "/covers/*\n  Cache-Control: public, max-age=31536000, immutable\n"
               "/thumbs/*\n  Cache-Control: public, max-age=31536000, immutable\n"
               "/downloads/*\n  X-Robots-Tag: noindex, nofollow\n")
    if not remote_audio:
        headers += "/audio/*\n  Cache-Control: public, max-age=31536000, immutable\n"
    (OUT / "_headers").write_text(headers, encoding="utf-8")

    (OUT / "index.html").write_text(render_library(site, songs, root=""), encoding="utf-8")
    (OUT / "listen.html").write_text(render_listen(site, root=""), encoding="utf-8")
    (OUT / "about.html").write_text(render_about(site, root=""), encoding="utf-8")
    (OUT / "contact.html").write_text(render_contact(site, root=""), encoding="utf-8")
    (OUT / "support.html").write_text(render_support(site, root=""), encoding="utf-8")

    built = 0
    wanted = set()
    pub_order = [s for s in songs if s.get("status") == "published"]   # Genesis -> Revelation, as on the home page
    following = {s["slug"]: pub_order[(i + 1) % len(pub_order)] for i, s in enumerate(pub_order)}
    for s in songs:
        if s.get("status") == "published":
            (OUT / "songs" / f"{s['slug']}.html").write_text(
                render_song(site, s, root="../", nxt=following[s["slug"]]), encoding="utf-8")
            wanted.add(f"{s['slug']}.html")
            built += 1

    # Delete pages whose song record is gone. Without this a removed song keeps
    # its page on the site forever, because nothing ever cleans docs/songs.
    stale = sorted(f for f in (OUT / "songs").glob("*.html") if f.name not in wanted)
    for f in stale:
        f.unlink()
    if stale:
        print(f"  removed {len(stale)} stale page(s): {', '.join(f.name for f in stale)}")

    print(f"Built site -> {OUT}")
    print(f"  songs: {len(songs)} total, {built} published pages")
    write_shop_files(site, songs)
    write_seo_files(site, songs)
    print(f"  pages: index, about, contact, support + {built} song page(s)")


if __name__ == "__main__":
    main()
