#!/usr/bin/env python3
"""
Selah Sound Collective — build the Music License PDF.

Writes:  src/license/selah-music-license.pdf   (build.py copies it to docs/license/)

The wording lives in this file (LICENSE below). To change the license, edit the
text, bump VERSION and EFFECTIVE, run this script, then run build.py and push.

Needs:   pip install reportlab fonttools
Fonts (Gloock, Lora, Outfit — the site's own) are fetched once from Google Fonts
on GitHub into a cache folder; set SELAH_FONTS to use a different folder.
"""
import os, pathlib, urllib.request, urllib.parse

from reportlab import rl_config
rl_config.useA85 = 0          # plain binary streams: smaller, and git treats the PDF as binary
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table,
                                TableStyle, KeepTogether, Flowable)

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "src" / "license" / "selah-music-license.pdf"
EMBLEM = ROOT / "src" / "assets" / "emblem.png"
FONTS = pathlib.Path(os.environ.get("SELAH_FONTS") or pathlib.Path.home() / ".cache" / "selah-fonts")

VERSION = "1.0"
EFFECTIVE = "December 13, 2026"
BRAND = "Selah Sound Collective"
SITE = "selahsoundcollective.com"
EMAIL = "selahsoundcollective@gmail.com"

INK = HexColor("#181410")
SOFT = HexColor("#4a4238")
GOLD = HexColor("#C9A446")
GOLD_DIM = HexColor("#8a6d2f")
PANEL = HexColor("#F8F4EA")

# --- the license ------------------------------------------------------------

TITLE = "Royalty-Free Commercial Music License Agreement"

TERMS = [
    ("Licensor (Creator)", BRAND),
    ("Product / Track Title(s)", f"All {BRAND} recordings purchased or downloaded from {SITE} "
                                 "— single songs, albums and collections"),
    ("License Type", "Non-Exclusive, Perpetual, Worldwide Commercial License"),
    ("Effective Date", f"{EFFECTIVE} (version {VERSION})"),
]

PREAMBLE = ("By purchasing or downloading the audio file(s) associated with this agreement (“The Audio”), "
            "you (“The Licensee”) are granted a non-exclusive, non-transferable, worldwide, perpetual license "
            "to use The Audio under the following terms:")

# (heading, intro, [(lead, text) bullets], [plain paragraphs])
SECTIONS = [
    ("Permitted Uses",
     "You may synchronize, edit, loop, fade, and incorporate The Audio into your own original projects for both "
     "personal and commercial purposes, including:",
     [("Online Video & Streaming", "Monetized and non-monetized videos on YouTube, TikTok, Instagram, Twitch, "
                                   "and Facebook."),
      ("Podcasts & Audio", "Podcast intros, outros, background beds, and audiobooks."),
      ("Games & Apps", "Video games, mobile applications, and interactive software."),
      ("Client & Marketing Work", "Commercial advertisements, social media ads, corporate presentations, and "
                                  "wedding/event videos produced for clients.")],
     []),
    ("Restrictions (What You Cannot Do)",
     "To protect the value of the catalog, you may not:",
     [("Resell or Redistribute", "Sell, lease, sublicense, or give away The Audio as a standalone audio file, "
                                 "music track, ringtone, or part of another sample pack/music library."),
      ("Claim Ownership", "Register The Audio (or any derivative version of it) with YouTube Content ID, Meta "
                          "Rights Manager, Spotify, Apple Music, or any digital distributor or Performing Rights "
                          "Organization (PRO)."),
      ("Use as AI Training Data", "Upload or use The Audio to train, fine-tune, or feed artificial intelligence "
                                  "or machine learning models."),
      ("Distribute Remixes", "Release a remix or vocal-added version of The Audio on music streaming platforms "
                             "(Spotify, Apple Music, etc.) without separate written permission.")],
     []),
    ("Ownership & Rights",
     "",
     [("Non-Exclusive", "This license does not transfer copyright. The Licensor retains full rights to The Audio "
                        "and may continue to license it to other buyers."),
      ("No Royalties Owed", "Aside from your initial purchase price, no ongoing royalties are owed to the "
                            "Licensor for permitted uses."),
      ("Credit (Optional)", f"Attribution is appreciated (e.g., “Music by {BRAND}”) in video descriptions, "
                            "though not strictly required.")],
     []),
    ("Warranty & AI Disclosure",
     "",
     [],
     ["The Audio was created using AI generation tools and digital production software. While the Licensor "
      "grants full commercial permission to use these files under this agreement, the Licensor makes no guarantee "
      "regarding copyright registration eligibility in jurisdictions that restrict AI-generated works."]),
    ("Termination",
     "",
     [],
     ["This license is perpetual for as long as The Licensee complies with its terms. It ends automatically, "
      "without notice, if The Licensee breaches any term of this agreement. On termination, The Licensee must "
      "stop all new use of The Audio and cease any use restricted under Section 2."]),
    ("Governing Law",
     "",
     [],
     ["This agreement is governed by the laws of the Province of Nova Scotia and the federal laws of Canada "
      "applicable in that province."]),
]

CONTACT = (f"Questions, or a use this license does not cover? Write to <b>{EMAIL}</b> "
           "for separate written permission.")

# --- fonts ------------------------------------------------------------------

_GF = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
_SOURCES = {"Gloock-Regular.ttf": "gloock/Gloock-Regular.ttf", "Lora[wght].ttf": "lora/Lora[wght].ttf",
            "Lora-Italic[wght].ttf": "lora/Lora-Italic[wght].ttf", "Outfit[wght].ttf": "outfit/Outfit[wght].ttf"}
_STATIC = {"Lora": ("Lora[wght].ttf", 400), "Lora-Bold": ("Lora[wght].ttf", 700),
           "Lora-Italic": ("Lora-Italic[wght].ttf", 400), "Outfit": ("Outfit[wght].ttf", 400),
           "Outfit-Medium": ("Outfit[wght].ttf", 500)}


def load_fonts():
    FONTS.mkdir(parents=True, exist_ok=True)
    for name, rel in _SOURCES.items():
        f = FONTS / name
        if not f.exists():
            urllib.request.urlretrieve(_GF + urllib.parse.quote(rel), f)
    pdfmetrics.registerFont(TTFont("Gloock", str(FONTS / "Gloock-Regular.ttf")))
    for face, (src, wght) in _STATIC.items():
        f = FONTS / f"{face}.static.ttf"
        if not f.exists():
            from fontTools.ttLib import TTFont as FT
            from fontTools.varLib.instancer import instantiateVariableFont
            font = FT(str(FONTS / src))
            instantiateVariableFont(font, {"wght": wght}, inplace=True)
            for rec in font["name"].names:          # each weight needs its own name, or the
                if rec.nameID in (4, 6):            # PDF embeds one face for all of them
                    rec.string = face
            font.save(str(f))
        pdfmetrics.registerFont(TTFont(face, str(f)))
    pdfmetrics.registerFontFamily("Lora", normal="Lora", bold="Lora-Bold", italic="Lora-Italic",
                                  boldItalic="Lora-Bold")


# --- layout -----------------------------------------------------------------

W, H = letter
MX = 0.95 * inch


class Masthead(Flowable):
    """Emblem, spaced wordmark, title and gold rule at the top of page one."""
    def __init__(self, width):
        super().__init__()
        self.width, self.height = width, 2.02 * inch

    def draw(self):
        c, mid = self.canv, self.width / 2
        e = 0.82 * inch
        c.drawImage(str(EMBLEM), mid - e / 2, self.height - e, e, e, mask="auto")
        t = c.beginText()
        t.setFont("Outfit-Medium", 7.6)
        t.setCharSpace(3.1)
        t.setFillColor(GOLD_DIM)
        label = BRAND.upper()
        lw = pdfmetrics.stringWidth(label, "Outfit-Medium", 7.6) + 3.1 * (len(label) - 1)
        t.setTextOrigin(mid - lw / 2, self.height - e - 15)
        t.textOut(label)
        t.setCharSpace(0)
        c.drawText(t)
        c.setFillColor(INK)
        c.setFont("Gloock", 21)
        c.drawCentredString(mid, self.height - e - 46, "Royalty-Free Commercial")
        c.drawCentredString(mid, self.height - e - 71, "Music License Agreement")
        c.setStrokeColor(GOLD)
        c.setLineWidth(0.9)
        c.line(mid - 34, 4, mid + 34, 4)


def on_page(c, doc):
    c.saveState()
    c.setStrokeColor(GOLD)
    c.setLineWidth(0.5)
    y = 0.72 * inch
    c.line(MX, y, W - MX, y)
    c.setFont("Outfit", 7.4)
    c.setFillColor(SOFT)
    c.drawString(MX, y - 12, f"{BRAND}  ·  Music License v{VERSION}  ·  {SITE}")
    c.drawRightString(W - MX, y - 12, f"Page {doc.page} of {doc.total_pages}")
    c.restoreState()


def build(path, total_pages=0):
    body = ParagraphStyle("body", fontName="Lora", fontSize=10.4, leading=15.8, textColor=INK, spaceAfter=6)
    lead = ParagraphStyle("lead", parent=body, spaceAfter=8)
    bullet = ParagraphStyle("bullet", parent=body, leftIndent=17, bulletIndent=4, bulletFontName="Lora",
                            bulletFontSize=10.4, bulletColor=GOLD_DIM, spaceAfter=5.5)
    h2 = ParagraphStyle("h2", fontName="Gloock", fontSize=13.6, leading=17, textColor=INK, spaceBefore=15,
                        spaceAfter=6)
    key = ParagraphStyle("key", fontName="Outfit-Medium", fontSize=7.3, leading=11, textColor=GOLD_DIM)
    val = ParagraphStyle("val", fontName="Lora", fontSize=10.2, leading=14.2, textColor=INK)
    note = ParagraphStyle("note", parent=body, fontSize=9.8, leading=14.8, alignment=TA_CENTER, textColor=SOFT,
                          spaceAfter=0)

    doc = BaseDocTemplate(str(path), pagesize=letter, leftMargin=MX, rightMargin=MX, topMargin=0.7 * inch,
                          bottomMargin=0.95 * inch, title=f"{BRAND} — {TITLE}", author=BRAND,
                          subject=f"Music license, version {VERSION}, effective {EFFECTIVE}",
                          creator=BRAND)
    doc.total_pages = total_pages
    frame = Frame(MX, doc.bottomMargin, W - 2 * MX, H - doc.topMargin - doc.bottomMargin, id="f",
                  leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates(PageTemplate(id="p", frames=[frame], onPage=on_page))
    fw = W - 2 * MX

    story = [Masthead(fw), Spacer(1, 16)]
    rows = [[Paragraph(k.upper().replace("(S)", "(s)"), key), Paragraph(v, val)] for k, v in TERMS]
    panel = Table(rows, colWidths=[1.72 * inch, fw - 1.72 * inch])
    panel.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), PANEL),
        ("LINEBEFORE", (0, 0), (0, -1), 2, GOLD),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (0, -1), 14), ("RIGHTPADDING", (-1, 0), (-1, -1), 14),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ("TOPPADDING", (0, 0), (-1, 0), 10), ("BOTTOMPADDING", (0, -1), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (0, -1), 6.5),
        ("TOPPADDING", (0, 0), (0, 0), 12),
    ]))
    story += [panel, Spacer(1, 13), Paragraph(PREAMBLE, lead)]

    for n, (head, intro, bullets, paras) in enumerate(SECTIONS, 1):
        block = [Paragraph(f'<font color="#8a6d2f">{n}.</font>&nbsp; {head.replace("&", "&amp;")}', h2)]
        if intro:
            block.append(Paragraph(intro, body))
        for b_lead, text in bullets:
            block.append(Paragraph(f'<b>{b_lead.replace("&", "&amp;")}:</b> {text}', bullet, bulletText="•"))
        for p in paras:
            block.append(Paragraph(p, body))
        keep = 3 if intro else 2
        story.append(KeepTogether(block[:keep]))
        story += block[keep:]

    closing = Table([[Paragraph(CONTACT, note)]], colWidths=[fw])
    closing.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, 0), 0.5, GOLD),
                                 ("TOPPADDING", (0, 0), (-1, -1), 12), ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    story += [Spacer(1, 16), closing]
    doc.build(story)
    return doc.page


def main():
    load_fonts()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pages = build(OUT)            # first pass counts the pages
    build(OUT, pages)             # second pass prints "Page x of y"
    print(f"wrote {OUT.relative_to(ROOT)}  ({pages} pages, {OUT.stat().st_size / 1000:.0f} KB)")


if __name__ == "__main__":
    main()
