"""Builds a reflowable EPUB 3 (Kindle / KDP) of the cookbook from manuscript/content and layout/images."""
import html, io, json, pathlib, re, sys, uuid, zipfile, datetime
from PIL import Image
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import recipes as R

ROOT = pathlib.Path(__file__).resolve().parent.parent
IMG = ROOT / "layout" / "images"
OUT = ROOT / "ebook" / "The_Complete_Amish_Dry_Mix_Pantry_Cookbook.epub"
TITLE = "The Complete Amish Dry Mix Pantry Cookbook"
SUBTITLE = ("150 Budget-Friendly Homemade Dry Mixes and Meals from Scratch, with Baking, Soup and Seasoning Blends, "
            "Mixes in a Jar for Gifting, and a Shelf-Life Chart")
AUTHOR = "Stacy Maffett"
WORDS = "One Two Three Four Five Six Seven Eight Nine Ten".split()
IMG_W, IMG_Q = 1000, 72          # small, sharp images keep the KDP delivery fee low
e = html.escape

CSS = """
body { font-family: serif; line-height: 1.45; margin: 0 2%; }
h1, h2, h3 { font-family: serif; color: #2E4A3B; line-height: 1.2; page-break-after: avoid; }
h1 { font-size: 1.8em; margin: 0.6em 0 0.3em; text-align: left; }
h2 { font-size: 1.5em; margin: 0.4em 0 0.2em; }
h3 { font-size: 1.1em; margin: 1em 0 0.3em; text-transform: uppercase; letter-spacing: 0.06em; }
p { margin: 0 0 0.6em; text-indent: 0; }
.kicker { font-family: sans-serif; font-size: 0.75em; letter-spacing: 0.12em; text-transform: uppercase; color: #7E9A7E; margin: 0.8em 0 0; font-weight: bold; }
.badge { color: #B5582E; }
.intro { font-style: italic; color: #555; }
.meta { font-family: sans-serif; font-size: 0.85em; border-top: 1px solid #ddd; border-bottom: 1px solid #ddd; padding: 0.3em 0; margin: 0.6em 0; }
.meta b { color: #B5582E; }
.uses { font-size: 0.9em; }
.uses a, .idx a, .toc a { color: #2E4A3B; }
.grp { font-weight: bold; color: #B5582E; margin: 0.6em 0 0.2em; font-size: 0.9em; }
ul, ol { margin: 0 0 0.6em 1.2em; padding: 0; }
li { margin: 0 0 0.25em; }
.box { background-color: #EEF3EC; border-left: 4px solid #7E9A7E; padding: 0.5em 0.8em; margin: 0.8em 0; }
.box p:last-child { margin-bottom: 0; }
.box h3 { margin-top: 0.2em; }
.tip { border-left-color: #B5582E; background-color: #FBF6EC; }
.keeps b { color: #B5582E; }
.recipe { page-break-before: always; }
.chapter-open { page-break-before: always; }
.fig { text-align: center; margin: 0.5em 0; }
.fig img { width: 100%; max-width: 100%; height: auto; }
.title-page { text-align: center; margin-top: 20%; }
.title-page h1 { text-align: center; font-size: 2.2em; }
.title-page .sub { font-style: italic; color: #555; }
.title-page .author { margin-top: 2em; letter-spacing: 0.15em; text-transform: uppercase; font-family: sans-serif; color: #7E9A7E; }
.small { font-size: 0.85em; color: #555; }
table { border-collapse: collapse; width: 100%; margin: 0.5em 0 1em; font-size: 0.85em; }
th { background-color: #2E4A3B; color: #fff; text-align: left; padding: 0.3em; }
td { border-bottom: 1px solid #ddd; padding: 0.3em; vertical-align: top; }
.idx p { margin: 0 0 0.5em; }
.toc p { margin: 0 0 0.4em; }
"""

def xhtml(title, body):
    return (f'<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n<html xmlns="http://www.w3.org/1999/xhtml" '
            f'xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="en" lang="en"><head><meta charset="utf-8"/>'
            f'<title>{e(title)}</title><link rel="stylesheet" type="text/css" href="style.css"/></head><body>{body}</body></html>')

def table(rows):
    return ("<table><tr>" + "".join(f"<th>{e(c)}</th>" for c in rows[0]) + "</tr>"
            + "".join("<tr>" + "".join(f"<td>{e(c)}</td>" for c in r) + "</tr>" for r in rows[1:]) + "</table>")

def blocks(bl):
    out, ul = [], []
    def flush():
        if ul: out.append("<ul>" + "".join(ul) + "</ul>"); ul.clear()
    for k, v in bl:
        if k == "li": ul.append(f"<li>{e(v)}</li>"); continue
        flush()
        if k == "p": out.append(f"<p>{e(v)}</p>")
        elif k == "h3": out.append(f"<h3>{e(v)}</h3>")
        elif k == "table": out.append(table(v))
    flush()
    return "".join(out)

def main():
    chs, front, back = R.chapters(), R.front(), {c["title"]: c for c in R.back()}
    where = {}  # recipe title -> (file, id)
    for ci, ch in enumerate(chs, 1):
        for r in ch["recipes"]: where[r["title"]] = (f"chapter{ci:02d}.xhtml", r["slug"])
    link = lambda t: f'<a href="{where[t][0]}#{where[t][1]}">{e(t)}</a>' if t in where else e(t)

    files, images = [], {}   # (filename, title, body), image name -> bytes
    def add_img(slug):
        name = f"{slug}.jpg"
        if name not in images:
            im = Image.open(IMG / name).convert("RGB")
            w = IMG_W if im.width >= im.height else int(IMG_W * 0.85)
            im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
            buf = io.BytesIO(); im.save(buf, "JPEG", quality=IMG_Q, optimize=True, progressive=False)
            images[name] = buf.getvalue()
        return f'<div class="fig"><img src="images/{name}" alt=""/></div>'

    files.append(("titlepage.xhtml", "Title Page", f'<div class="title-page"><h1>{e(TITLE)}</h1><p class="sub">{e(SUBTITLE)}</p><p class="author">{e(AUTHOR)}</p></div>'))
    cp = [f"Copyright © 2026 {AUTHOR}. All rights reserved.",
          "No part of this book may be reproduced, stored in a retrieval system or transmitted in any form or by any means, electronic, mechanical, photocopying, recording or otherwise, without the prior written permission of the author, except for brief quotations in reviews.",
          "Disclaimer: The recipes and information in this book are provided for general home-cooking use. Storage times are guidelines for best quality and depend on your ingredients, containers and storage conditions. Always check mixes before use and discard any that smell stale or show signs of moisture or spoilage. Readers with food allergies or dietary restrictions should check every ingredient label. The author and publisher are not responsible for any adverse effects resulting from the use of the information in this book.",
          "This book is inspired by the traditional, frugal cooking of Amish communities. It is not affiliated with or endorsed by any Amish community or organization."]
    files.append(("copyright.xhtml", "Copyright", "".join(f'<p class="small">{e(p)}</p>' for p in cp)))
    toc_pos = len(files); files.append(None)  # placeholder for the in-book contents page

    for i, c in enumerate(front, 1):
        files.append((f"front{i}.xhtml", c["title"], f'<h1>{e(c["title"])}</h1>{blocks(c["blocks"])}'))

    for ci, ch in enumerate(chs, 1):
        mixes = [r["title"] for r in ch["recipes"] if r["keeps"]]
        body = [f'<div class="chapter-open"><p class="kicker">Chapter {WORDS[ci-1]}</p><h1 id="top">{e(ch["title"])}</h1>{add_img(f"chapter-{ci:02d}")}{blocks(ch["blocks"])}']
        if mixes: body.append("<h3>The pantry mixes</h3><ul>" + "".join(f"<li>{link(m)}</li>" for m in mixes) + "</ul>")
        body.append("</div>")
        for r in ch["recipes"]:
            is_mix = bool(r["keeps"])
            meta = " &#160;·&#160; ".join(f"<b>{e(k)}:</b> {e(v)}" for k, v in r["meta"])
            ingr, cur = [], []
            for k, v in r["ingr"]:
                if k == "group":
                    if cur: ingr.append("<ul>" + "".join(cur) + "</ul>"); cur = []
                    ingr.append(f'<p class="grp">{e(v)}</p>')
                else: cur.append(f"<li>{e(v)}</li>")
            if cur: ingr.append("<ul>" + "".join(cur) + "</ul>")
            steps = "<ol>" + "".join(f"<li>{e(s)}</li>" for s in r["steps"]) + "</ol>" if r["steps"] else ""
            extra = "".join(f'<div class="box"><h3>{e(x["title"])}</h3>' + "".join(f"<p>{e(p)}</p>" for p in x["paras"]) + "</div>" for x in r["extra"])
            kick = f'Chapter {ci} · {e(ch["title"])}' + (' · <span class="badge">Pantry Mix</span>' if is_mix else "")
            uses = f'<p class="uses"><b>Made with:</b> {", ".join(link(u) for u in r["uses"])}</p>' if r["uses"] else ""
            keeps = f'<p class="keeps"><b>Keeps:</b> {e(r["keeps"])}</p>' if r["keeps"] else ""
            tip = f'<div class="box tip"><h3>Pantry Tip</h3><p>{e(r["tip"])}</p></div>' if r["tip"] else ""
            gift = ci == len(chs)
            body.append(f'<div class="recipe" id="{r["slug"]}"><p class="kicker">{kick}</p><h2>{e(r["title"])}</h2>{add_img(r["slug"])}'
                        f'<p class="intro">{e(r["intro"])}</p><p class="meta">{meta}</p>{uses}'
                        f'<h3>{"What You Need" if gift else "Ingredients"}</h3>{"".join(ingr)}'
                        f'<h3>{"Filling the Jar" if gift else "Directions"}</h3>{steps}{extra}{keeps}{tip}</div>')
        files.append((f"chapter{ci:02d}.xhtml", f"Chapter {ci}: {ch['title']}", "".join(body)))

    # Back matter
    b = ['<h1>Master Shelf-Life Chart</h1><p>Use this chart to check how long each mix keeps. Times are for best quality when the mix is stored in an airtight container in a cool, dry, dark place.</p>']
    for ci, ch in enumerate(chs, 1):
        mx = [r for r in ch["recipes"] if r["keeps"]]
        if mx: b.append(f"<h3>Chapter {ci}: {e(ch['title'])}</h3>" + table([["Mix", "Keeps"]] + [[m["title"], m["keeps"]] for m in mx]))
    files.append(("shelflife.xhtml", "Master Shelf-Life Chart", "".join(b)))
    allr = [r for ch in chs for r in ch["recipes"]]
    b = ['<h1>One Mix, Many Meals Index</h1><p>Find every recipe you can make from the mixes already on your shelf.</p><div class="idx">']
    for r in allr:
        if not r["keeps"]: continue
        made = [x["title"] for x in allr if r["title"] in x["uses"]]
        if made: b.append(f'<p><b>{link(r["title"])}</b><br/>' + " · ".join(link(m) for m in made) + "</p>")
    files.append(("onemix.xhtml", "One Mix, Many Meals Index", "".join(b) + "</div>"))
    for fn, t in (("mealplan.xhtml", "4-Week Pantry Meal Plan"), ("shopping.xhtml", "Pantry Shopping List"), ("conversions.xhtml", "Kitchen Conversion Chart")):
        files.append((fn, t, f"<h1>{e(t)}</h1>{blocks(back[t]['blocks'])}"))
    b = ['<h1>Recipe Index</h1><div class="idx">']
    letter = ""
    for t in sorted(where, key=str.lower):
        if t[0].upper() != letter: letter = t[0].upper(); b.append(f"<h3>{letter}</h3>")
        b.append(f"<p>{link(t)}</p>")
    files.append(("recipeindex.xhtml", "Recipe Index", "".join(b) + "</div>"))

    # In-book contents page (Kindle expects an HTML TOC as well as the nav)
    entries = [(f, t) for f, t, _ in files[toc_pos + 1:]]
    toc_body = '<h1>Contents</h1><div class="toc">' + "".join(
        f'<p>{"<b>" if t.startswith("Chapter") else ""}<a href="{f}">{e(t)}</a>{"</b>" if t.startswith("Chapter") else ""}</p>' for f, t in entries) + "</div>"
    files[toc_pos] = ("contents.xhtml", "Contents", toc_body)

    # nav.xhtml (EPUB 3) + toc.ncx (older Kindle readers)
    nav_items = "".join(f'<li><a href="{f}">{e(t)}</a></li>' for f, t, _ in files if f not in ("titlepage.xhtml", "copyright.xhtml"))
    nav = xhtml("Contents", f'<nav epub:type="toc" id="toc"><h1>Contents</h1><ol>{nav_items}</ol></nav>'
                f'<nav epub:type="landmarks" hidden=""><ol><li><a epub:type="toc" href="contents.xhtml">Contents</a></li>'
                f'<li><a epub:type="bodymatter" href="front1.xhtml">Start Reading</a></li></ol></nav>')
    book_id = "urn:uuid:" + str(uuid.uuid5(uuid.NAMESPACE_URL, TITLE + AUTHOR))
    ncx_pts = "".join(f'<navPoint id="n{i}" playOrder="{i}"><navLabel><text>{e(t)}</text></navLabel><content src="{f}"/></navPoint>'
                      for i, (f, t, _) in enumerate([x for x in files if x[0] not in ("titlepage.xhtml", "copyright.xhtml")], 1))
    ncx = (f'<?xml version="1.0" encoding="utf-8"?><ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1"><head>'
           f'<meta name="dtb:uid" content="{book_id}"/></head><docTitle><text>{e(TITLE)}</text></docTitle><navMap>{ncx_pts}</navMap></ncx>')
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    manifest = ['<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>',
                '<item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/>',
                '<item id="css" href="style.css" media-type="text/css"/>']
    manifest += [f'<item id="f{i}" href="{f}" media-type="application/xhtml+xml"/>' for i, (f, _, _) in enumerate(files)]
    manifest += [f'<item id="i{i}" href="images/{n}" media-type="image/jpeg"/>' for i, n in enumerate(images)]
    spine = "".join(f'<itemref idref="f{i}"/>' for i in range(len(files)))
    opf = (f'<?xml version="1.0" encoding="utf-8"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid" xml:lang="en">'
           f'<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="bookid">{book_id}</dc:identifier>'
           f'<dc:title>{e(TITLE)}</dc:title><dc:creator>{e(AUTHOR)}</dc:creator><dc:language>en</dc:language>'
           f'<dc:rights>Copyright © 2026 {e(AUTHOR)}</dc:rights><meta property="dcterms:modified">{now}</meta></metadata>'
           f'<manifest>{"".join(manifest)}</manifest><spine toc="ncx">{spine}</spine></package>')
    container = ('<?xml version="1.0" encoding="utf-8"?><container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                 '<rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')

    OUT.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(OUT, "w") as z:
        z.writestr(zipfile.ZipInfo("mimetype"), "application/epub+zip", compress_type=zipfile.ZIP_STORED)
        z.writestr("META-INF/container.xml", container, zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/content.opf", opf, zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/nav.xhtml", nav, zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/toc.ncx", ncx, zipfile.ZIP_DEFLATED)
        z.writestr("OEBPS/style.css", CSS, zipfile.ZIP_DEFLATED)
        for f, t, body in files: z.writestr(f"OEBPS/{f}", xhtml(t, body), zipfile.ZIP_DEFLATED)
        for n, data in images.items(): z.writestr(f"OEBPS/images/{n}", data, zipfile.ZIP_STORED)
    print("wrote", OUT, f"{OUT.stat().st_size/1e6:.1f} MB", len(images), "images", len(files), "files")

if __name__ == "__main__":
    main()
