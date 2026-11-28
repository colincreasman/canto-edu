#!/usr/bin/env python3
"""Publish a canto-edu book: Markdown manuscript -> EPUB 3 (with audio) + A5 PDF.

    .venv/bin/python tools/build_book.py cantonese-out-loud
    .venv/bin/python tools/build_book.py cantonese-out-loud --no-audio --no-pdf
    .venv/bin/python tools/build_book.py cantonese-out-loud --public   # omit CantoDict excerpts

Reads books/<slug>/manuscript/*.md in filename order and writes dist/<slug>.epub,
dist/<slug>.pdf, dist/<slug>.validation.json and dist/decks/<slug>.tsv.
Audio clips (macOS ``say -v Sinji``) are cached in build/audio/.
"""

import argparse
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import uuid
import wave
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import markdown
from bs4 import BeautifulSoup, NavigableString, Tag
from ebooklib import epub

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from canto_markup import (  # noqa: E402
    CALLOUTS, FENCE_CLOSE, FENCE_OPEN, HAN, INLINE, split_dialogue_line, split_example_line,
)

DIST = ROOT / "dist"
AUDIO_CACHE = ROOT / "build" / "audio"
EPUBCHECK = ROOT / ".tools" / "epubcheck-5.4.0" / "epubcheck.jar"
VOICE, RATE = "Sinji", 165

BOOKS = {
    "cantonese-out-loud": {
        "title": "Cantonese Out Loud",
        "subtitle": "A plain-English, learn-by-doing guide for the family-table listener "
                    "who's ready to talk",
        "kicker": "canto-edu · personal edition",
        "edition": "Family-table edition · November 2026",
        "cover_glyph": ("講", "gong2"),
    },
}

JP_SYLLABLE = re.compile(r"\b([a-z]+)([1-6])\b")
CJK_RUN = re.compile(f"[{HAN}][{HAN}\u3000-\u303f\uff00-\uffef，。？！、：；「」『』（）…]*")
MD_EXTENSIONS = ["tables", "fenced_code", "sane_lists", "attr_list"]

EPUB_CSS = """
body { color: #1d2b36; font-family: serif; line-height: 1.5; margin: 4%; }
h1,h2,h3,h4 { color: #173c55; font-family: sans-serif; line-height: 1.22; }
h1,h2,h3 { page-break-after: avoid; }
h2 { border-bottom: 1px solid #bdcbd3; font-size: 1.45em; margin-top: 1.4em; padding-bottom: .25em; }
h3 { margin-top: 1.4em; }
p { margin: .6em 0; }
li { margin: .32em 0; }
pre { background: #f2f5f6; border-left: .22em solid #2f7d74; font-size: .8em; line-height: 1.38;
      padding: .7em; white-space: pre-wrap; overflow-wrap: anywhere; }
code { background: #f1f3f4; font-family: monospace; font-size: .9em; }
table { border-collapse: collapse; margin: 1em 0; width: 100%; font-size: .9em; }
th,td { border: 1px solid #b6c3cb; padding: .38em .45em; vertical-align: top; }
th { background: #e7eef1; color: #173c55; text-align: left; font-family: sans-serif; }
tr:nth-child(even) td { background: #f7f9fa; }
blockquote { border-left: .25em solid #2f7d74; margin: 1em 0; padding: .3em .9em; color: #314c61; }
.jp { font-family: sans-serif; font-weight: bold; color: #12324a; }
.zh { color: #7a8790; font-size: .8em; font-weight: normal; }
.gloss { font-style: italic; }
sup.t { font-size: .62em; line-height: 0; color: #a0561a; font-weight: bold; }
td.c-jp { font-family: sans-serif; font-weight: bold; color: #12324a; white-space: nowrap; }
td.c-zh { color: #7a8790; font-size: .82em; }
.ex { background: #f3f8f7; border-left: .3em solid #2f7d74; margin: 1em 0; padding: .45em .85em; }
.ex-title, .dlg-title { color: #2f7d74; font-family: sans-serif; font-size: .78em; font-weight: bold;
                        letter-spacing: .06em; margin: .2em 0 .4em; text-transform: uppercase; }
.ex-line { margin: .5em 0 .65em; }
.ex-line p, .turn p { margin: .05em 0; }
.ex-line .jp, .turn .jp { font-size: 1.06em; }
.en { color: #34444f; font-style: italic; }
.dialogue { background: #f8f5ee; border-left: .3em solid #c08a2c; margin: 1.1em 0; padding: .45em .85em; }
.dialogue .dlg-title { color: #9a6a12; }
.turn { margin: .45em 0 .7em; }
.speaker { color: #9a6a12; font-family: sans-serif; font-size: .8em; font-weight: bold;
           text-transform: uppercase; letter-spacing: .05em; }
.cantodict { background: #f5f3f8; border-left-color: #7a5ea8; }
.cantodict .ex-title { color: #6a4f98; }
.src { font-size: .75em; color: #6a4f98; }
.callout { border: 1px solid #c9d5db; border-left: .3em solid #2f7d74; border-radius: .3em;
           margin: 1.1em 0; padding: .3em .9em; background: #fbfcfc; }
.callout-title { font-family: sans-serif; font-weight: bold; color: #173c55; margin: .35em 0; }
.callout-trap { border-left-color: #c0392b; background: #fdf6f5; }
.callout-music { border-left-color: #8e44ad; background: #faf6fc; }
.callout-engineer { border-left-color: #2c6fbb; background: #f5f8fd; }
.callout-family { border-left-color: #c08a2c; background: #fcf8f0; }
.callout-say { border-left-color: #1e8449; background: #f3faf5; }
.callout-mission, .callout-checkpoint { border-left-color: #d35400; background: #fdf7f2; }
.callout-remember { border-left-color: #b7950b; background: #fdfbf0; }
audio { display: block; margin: .45em 0 .2em; width: 100%; }
.table-audio { margin: -.6em 0 1em; }
.cover { margin-top: 10%; padding: 1.5em .4em; border-top: .5em solid #2f7d74; }
.cover h1 { font-size: 2.3em; margin-bottom: .2em; }
.cover-kicker, .part-kicker { color: #2f7d74; font-family: sans-serif; font-size: .8em;
                              letter-spacing: .12em; text-transform: uppercase; }
.cover-rule { border-top: 2px solid #c08a2c; margin: 1.8em 0; width: 35%; }
.part-page { border-top: .4em solid #c08a2c; margin-top: 10%; padding-top: 1.2em; }
.part-page h1 { font-size: 2em; }
"""


# --------------------------------------------------------------------------- markup

def jp_html(text):
    return JP_SYLLABLE.sub(r'\1<sup class="t">\2</sup>', html.escape(text))


def md_inline(text):
    rendered = markdown.markdown(text, extensions=MD_EXTENSIONS)
    return re.sub(r"^<p>(.*)</p>$", r"\1", rendered.strip(), flags=re.S)


JP_ONLY = re.compile(r"\{(-?[a-z][a-z0-9 ,/.\-]*)\}")
CODE_SPAN = re.compile(r"(`[^`]*`)")


def inline_markup(text):
    """Inline {漢字|jyutping|gloss} and romanisation-only {jyutping} markup (not in `code`)."""
    return "".join(part if CODE_SPAN.fullmatch(part) else _inline_markup(part)
                   for part in CODE_SPAN.split(text))


def _inline_markup(text):
    text = JP_ONLY.sub(lambda m: f'<span class="jp">{jp_html(m.group(1))}</span>', text)

    def replace(match):
        chinese, jyutping, gloss = match.group(1), match.group(2), match.group(3)
        out = (f'<span class="yue"><span class="jp">{jp_html(jyutping.strip())}</span> '
               f'<span class="zh" lang="zh-HK">{html.escape(chinese.strip())}</span>')
        if gloss:
            out += f' <span class="gloss">\u201c{html.escape(gloss.strip())}\u201d</span>'
        return out + "</span>"
    return INLINE.sub(replace, text)


class Context:
    def __init__(self, personal, audio):
        self.personal = personal
        self.audio = audio
        self.clips = {}
        self.hums = {}
        self.native = {}
        self.deck = []
        self.chapter = "front"
        self.missing_cantodict = []

    def clip(self, lines):
        if not self.audio:
            return ""
        texts = [re.sub(r"\s+", " ", line).strip() for line in lines if line.strip()]
        if not texts:
            return ""
        key = hashlib.sha1(f"{VOICE}|{RATE}|" .encode() + "\n".join(texts).encode()).hexdigest()[:16]
        self.clips[key] = texts
        return audio_tag(key)


def audio_tag(key, ext="m4a"):
    return (f'<audio controls="controls" preload="none" src="audio/{key}.{ext}">'
            'Audio is not supported by this reader.</audio>')


def ex_line_html(chinese, jyutping, english, extra=""):
    out = (f'<div class="ex-line"><p class="jp">{jp_html(jyutping)}</p>'
           f'<p class="zh" lang="zh-HK">{html.escape(chinese)}</p>')
    if english:
        out += f'<p class="en">{md_inline(english)}</p>'
    return out + extra + "</div>"


def render_block(kind, arg, body, ctx):
    lines = [line for _, line in body]
    if kind == "ex":
        rows = [split_example_line(line) for line in lines if line.strip()]
        rows = [row for row in rows if row]
        for chinese, jyutping, english in rows:
            ctx.deck.append((jyutping, chinese, english, ctx.chapter))
        title = f'<p class="ex-title">{html.escape(arg)}</p>' if arg else ""
        audio = ctx.clip([row[0] for row in rows])
        return ('<div class="ex">' + title + "".join(ex_line_html(*row) for row in rows)
                + audio + "</div>")
    if kind == "dialogue":
        turns = [split_dialogue_line(line) for line in lines if line.strip()]
        turns = [turn for turn in turns if turn]
        parts = ['<div class="dialogue">', f'<p class="dlg-title">Scene: {html.escape(arg)}</p>' if arg
                 else '<p class="dlg-title">Scene</p>']
        for speaker, chinese, jyutping, english in turns:
            ctx.deck.append((jyutping, chinese, english, ctx.chapter))
            parts.append(f'<div class="turn"><p class="speaker">{html.escape(speaker)}</p>'
                         f'<p class="jp">{jp_html(jyutping)}</p>'
                         f'<p class="zh" lang="zh-HK">{html.escape(chinese)}</p>'
                         + (f'<p class="en">{md_inline(english)}</p>' if english else "") + "</div>")
        parts.append(ctx.clip([turn[1] for turn in turns]))
        parts.append("</div>")
        return "".join(parts)
    if kind == "cantodict":
        if not ctx.personal:
            return ""
        from cantodict.examples import examples, sentence_jyutping
        rows = []
        for token in arg.split():
            if not token.isdigit():
                continue
            row = examples().get(int(token))
            if not row:
                ctx.missing_cantodict.append(token)
                continue
            native = False
            if ctx.audio and row.get("audio"):
                from cantodict.audio import ensure
                recording = ensure([row["id"]]).get(row["id"])
                if recording:
                    ctx.native[f"cd-{row['id']}"] = recording
                    native = True
            voice = "native speaker recording" if native else "synthetic voice"
            source = (f'<p class="src">CantoDict example #{row["id"]} · {voice} · '
                      f'<a href="{row["url"]}">{row["url"]}</a></p>')
            note = f'<p class="src">Note: {html.escape(row["note"])}</p>' if row.get("note") else ""
            if native:
                audio = audio_tag(f"cd-{row['id']}", "mp3")
            else:
                audio = ctx.clip([row["chinese"]])
            jyutping = sentence_jyutping(row)
            ctx.deck.append((jyutping, row["chinese"], row["english"], "cantodict"))
            rows.append((row["chinese"], jyutping, row["english"], note + source + audio))
        if not rows:
            return ""
        return ('<div class="ex cantodict"><p class="ex-title">From the CantoDict corpus</p>'
                + "".join(ex_line_html(*row) for row in rows) + "</div>")
    if kind == "hum":
        key = ""
        if ctx.audio and (ROOT / "labs" / "tones.py").exists():
            key = "hum-" + hashlib.sha1(arg.encode()).hexdigest()[:12]
            ctx.hums[key] = arg
        inner = render_markdown("\n".join(lines), ctx) if any(l.strip() for l in lines) else ""
        return ('<div class="callout callout-music"><p class="callout-title">'
                '<span class="icon">🎵</span> Hum track</p>'
                f'<p class="jp">{jp_html(arg)}</p>{inner}'
                + (audio_tag(key) if key else "") + "</div>")
    icon, label = CALLOUTS.get(kind, ("•", kind.title()))
    title = label + (f": {html.escape(arg)}" if arg else "")
    inner = render_markdown("\n".join(lines), ctx)
    if kind == "say":
        spoken = [match.group(1) for line in lines for match in INLINE.finditer(line)]
        inner += ctx.clip(list(dict.fromkeys(spoken)))
    return (f'<div class="callout callout-{kind}"><p class="callout-title">'
            f'<span class="icon">{icon}</span> {title}</p>{inner}</div>')


def expand(text, ctx):
    """Replace ::: blocks and inline markup with HTML; leave other Markdown alone."""
    lines = text.splitlines()
    out, index, in_code = [], 0, False
    while index < len(lines):
        line = lines[index]
        if line.lstrip().startswith("```"):
            in_code = not in_code
            out.append(line)
            index += 1
            continue
        if in_code:
            out.append(line)
            index += 1
            continue
        heading = re.match(r"^##\s+(Chapter\s+\d+|Appendix\s+[A-Z])", line)
        if heading:
            ctx.chapter = heading.group(1).lower().replace(" ", "-")
        match = FENCE_OPEN.match(line)
        if match:
            kind, arg = match.group(1), match.group(2)
            body, index = [], index + 1
            while index < len(lines) and not FENCE_CLOSE.match(lines[index]):
                body.append((index, lines[index]))
                index += 1
            index += 1
            rendered = render_block(kind, arg, body, ctx)
            if rendered:
                out.extend(["", rendered, ""])
            continue
        if line.lstrip().startswith("|"):
            out.append(line)
        else:
            out.append(inline_markup(line))
        index += 1
    return "\n".join(out)


def render_markdown(text, ctx):
    expanded = expand(text, ctx)
    expanded = "\n".join(inline_markup(line) if line.lstrip().startswith("|") else line
                         for line in expanded.splitlines())
    return markdown.markdown(expanded, extensions=MD_EXTENSIONS, output_format="xhtml")


def post_process(soup, ctx):
    used = set()
    for heading in soup.find_all(re.compile(r"^h[1-6]$")):
        base = re.sub(r"[^a-z0-9]+", "-", heading.get_text().lower()).strip("-") or "section"
        anchor, suffix = base, 1
        while anchor in used:
            suffix += 1
            anchor = f"{base}-{suffix}"
        used.add(anchor)
        heading["id"] = anchor
    chapter = "front"
    for element in soup.find_all(["h2", "table"]):
        if element.name == "h2":
            match = re.match(r"(Chapter\s+\d+|Appendix\s+[A-Z])", element.get_text(" ", strip=True))
            chapter = match.group(1).lower().replace(" ", "-") if match else chapter
            continue
        table = element
        header = [cell.get_text(" ", strip=True).lower() for cell in table.find_all("th")]
        roles = {}
        for position, name in enumerate(header):
            if name == "jyutping":
                roles[position] = "c-jp"
            elif name == "cantonese":
                roles[position] = "c-zh"
        if not roles:
            continue
        meaning = next((i for i, h in enumerate(header) if h in ("meaning", "english")), None)
        spoken = []
        for row in table.find_all("tr")[1:]:
            cells = row.find_all("td", recursive=False)
            values = {}
            for position, cell in enumerate(cells):
                role = roles.get(position)
                if role:
                    cell["class"] = role
                if role == "c-zh":
                    cell["lang"] = "zh-HK"
                    values["zh"] = cell.get_text(" ", strip=True)
                elif role == "c-jp":
                    values["jp"] = cell.get_text(" ", strip=True)
                    fragment = BeautifulSoup(jp_html(values["jp"]), "html.parser")
                    cell.clear()
                    cell.append(fragment)
                if position == meaning:
                    values["en"] = cell.get_text(" ", strip=True)
            if values.get("jp") and values.get("zh"):
                ctx.deck.append((values["jp"], values["zh"], values.get("en", ""), chapter))
                spoken.append(re.sub(r"[/／|]+", "，", values["zh"]))
        tag = ctx.clip(spoken) if "c-zh" in roles.values() else ""
        if tag:
            holder = BeautifulSoup(f'<div class="table-audio"><p class="ex-title">Listen: every row, in order</p>{tag}</div>',
                                   "html.parser")
            table.insert_after(holder)
    # Tag any remaining Chinese text so readers pick a Hong Kong font and voice.
    for node in list(soup.find_all(string=CJK_RUN)):
        parent = node.parent
        if parent is None or parent.name in ("script", "style", "code", "pre"):
            continue
        if parent.find_parent(attrs={"lang": "zh-HK"}) or parent.get("lang") == "zh-HK":
            continue
        pieces, last = [], 0
        for match in CJK_RUN.finditer(str(node)):
            pieces.append(NavigableString(str(node)[last:match.start()]))
            span = soup.new_tag("span", lang="zh-HK")
            span.string = match.group(0)
            pieces.append(span)
            last = match.end()
        pieces.append(NavigableString(str(node)[last:]))
        for piece in pieces:
            node.insert_before(piece)
        node.extract()
    return soup


# --------------------------------------------------------------------------- audio

def synthesize(key, texts, workdir):
    target = AUDIO_CACHE / f"{key}.m4a"
    if target.exists():
        return target
    frames, params = [], None
    for number, text in enumerate(texts):
        path = workdir / f"{key}-{number}.wav"
        subprocess.run(["say", "-v", VOICE, "-r", str(RATE), "-o", str(path),
                        "--file-format=WAVE", "--data-format=LEI16@22050", text],
                       check=True, capture_output=True)
        with wave.open(str(path)) as handle:
            params = handle.getparams()
            frames.append(handle.readframes(handle.getnframes()))
    joined = workdir / f"{key}.wav"
    gap = b"\x00\x00" * int(22050 * 0.9)
    with wave.open(str(joined), "wb") as out:
        out.setparams(params)
        for number, chunk in enumerate(frames):
            out.writeframes(chunk + (gap if number < len(frames) - 1 else b""))
    subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "24000", str(joined), str(target)],
                   check=True, capture_output=True)
    return target


def hum(key, jyutping, workdir):
    target = AUDIO_CACHE / f"{key}.m4a"
    if target.exists():
        return target
    wav_path = workdir / f"{key}.wav"
    subprocess.run([sys.executable, str(ROOT / "labs" / "tones.py"), "hum", jyutping, "-o", str(wav_path)],
                   check=True, capture_output=True)
    subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "32000", str(wav_path), str(target)],
                   check=True, capture_output=True)
    return target


def fetch_native(ctx):
    """Personal use only: CantoDict's own recordings, fetched once and cached (gitignored)."""
    results = {}
    for key, source in ctx.native.items():
        target = AUDIO_CACHE / f"{key}.mp3"
        if not target.exists():
            AUDIO_CACHE.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        results[key] = target
    return results


def build_audio(ctx):
    if not ctx.audio or not (ctx.clips or ctx.hums or ctx.native):
        return {}
    if not shutil.which("say") or not shutil.which("afconvert"):
        raise SystemExit("--audio needs macOS `say` and `afconvert` (or pass --no-audio)")
    AUDIO_CACHE.mkdir(parents=True, exist_ok=True)
    results = {}
    with tempfile.TemporaryDirectory() as temp, ThreadPoolExecutor(max_workers=6) as pool:
        workdir = Path(temp)
        jobs = {key: pool.submit(synthesize, key, texts, workdir) for key, texts in ctx.clips.items()}
        jobs.update({key: pool.submit(hum, key, jp, workdir) for key, jp in ctx.hums.items()})
        for key, job in jobs.items():
            results[key] = job.result()
    results.update(fetch_native(ctx))
    return results


# --------------------------------------------------------------------------- cover

def make_cover(meta, path_png):
    from reportlab.lib import colors
    from reportlab.pdfgen import canvas

    register_pdf_fonts()
    width, height = 1600, 2400
    path_png.parent.mkdir(parents=True, exist_ok=True)
    pdf_path = path_png.with_suffix(".pdf")
    c = canvas.Canvas(str(pdf_path), pagesize=(width, height))
    c.setFillColor(colors.HexColor("#173c55"))
    c.rect(0, 0, width, height, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#2f7d74"))
    c.rect(0, height - 140, width, 140, fill=1, stroke=0)
    # A five-line "tone staff" with the six tone contours drawn across it.
    c.setStrokeColor(colors.HexColor("#3f6a86"))
    c.setLineWidth(3)
    top, step, left, right = 1500, 70, 160, width - 160
    for line in range(5):
        c.line(left, top - line * step, right, top - line * step)
    contours = [(5, 5), (3, 5), (3, 3), (2, 1), (2, 3), (2, 2)]
    c.setStrokeColor(colors.HexColor("#e0b04a"))
    c.setLineWidth(16)
    c.setLineCap(1)
    span = (right - left) / 6
    for number, (start, end) in enumerate(contours):
        x0 = left + number * span + 40
        x1 = x0 + span - 80
        y = lambda level: top - (5 - level) * step  # noqa: E731
        c.line(x0, y(start), x1, y(end))
        c.setFillColor(colors.HexColor("#e0b04a"))
        c.setFont("BookSans-Bold", 44)
        c.drawCentredString((x0 + x1) / 2, top - 5 * step - 20, str(number + 1))
    glyph, glyph_jp = meta["cover_glyph"]
    c.setFillColor(colors.HexColor("#ffffff"))
    c.setFont("BookCJK", 300)
    c.drawCentredString(width / 2, 1830, glyph)
    c.setFont("BookSans", 56)
    c.setFillColor(colors.HexColor("#e0b04a"))
    c.drawCentredString(width / 2, 1700, glyph_jp)
    c.setFillColor(colors.HexColor("#ffffff"))
    c.setFont("BookSans-Bold", 150)
    for number, word in enumerate(meta["title"].split(" ", 1)):
        c.drawCentredString(width / 2, 880 - number * 170, word)
    c.setFont("BookSerif-Italic", 50)
    c.setFillColor(colors.HexColor("#d6e3ea"))
    for number, line in enumerate(textwrap.wrap(meta["subtitle"], 38)):
        c.drawCentredString(width / 2, 520 - number * 66, line)
    c.setFont("BookSans", 38)
    c.setFillColor(colors.HexColor("#9fc3bd"))
    c.drawCentredString(width / 2, 190, meta["kicker"].upper())
    c.showPage()
    c.save()
    subprocess.run(["sips", "-s", "format", "png", str(pdf_path), "--out", str(path_png)],
                   check=True, capture_output=True)
    pdf_path.unlink()
    return path_png


# --------------------------------------------------------------------------- EPUB

def make_epub(slug, meta, soup, audio_files, cover_png):
    book = epub.EpubBook()
    book.set_identifier(str(uuid.uuid5(uuid.NAMESPACE_URL, f"canto-edu/{slug}")))
    book.set_title(meta["title"])
    book.set_language("en")
    book.add_author("canto-edu")
    book.add_metadata("DC", "description", meta["subtitle"])
    if cover_png:
        book.set_cover("cover.png", cover_png.read_bytes(), create_page=False)
    css = epub.EpubItem(uid="style", file_name="style.css", media_type="text/css", content=EPUB_CSS)
    book.add_item(css)
    title_page = epub.EpubHtml(title="Title", file_name="title.xhtml", lang="en")
    title_page.content = (
        f'<section class="cover"><p class="cover-kicker">{html.escape(meta["kicker"])}</p>'
        f'<h1>{html.escape(meta["title"])}</h1><p>{html.escape(meta["subtitle"])}</p>'
        '<div class="cover-rule"></div>'
        f'<p>{html.escape(meta["edition"])}</p>'
        '<p>Every example leads with jyutping; the small grey characters are there for '
        'lookup, audio and for showing a phrase to your family. Tap ▶ under an example or '
        'scene to hear it (synthetic Hong Kong Cantonese voice).</p></section>'
    )
    title_page.add_item(css)
    book.add_item(title_page)

    sections, current, front = [], None, []
    pending = {"kind": "front", "title": "Front", "nodes": []}

    def flush():
        nonlocal pending
        if pending["nodes"] and any(isinstance(n, Tag) for n in pending["nodes"]):
            if pending["kind"] == "part":
                current["page"] = pending["nodes"]
            elif current is None:
                front.append((pending["title"], pending["nodes"]))
            else:
                current["chapters"].append((pending["title"], pending["nodes"]))
        pending = {"kind": "chapter", "title": "", "nodes": []}

    for node in list(soup.contents):
        if isinstance(node, Tag) and node.name == "h1":
            flush()
            current = {"title": node.get_text(" ", strip=True), "page": None, "chapters": []}
            sections.append(current)
            pending = {"kind": "part", "title": current["title"], "nodes": [node]}
            continue
        if isinstance(node, Tag) and node.name == "h2":
            flush()
            pending = {"kind": "chapter", "title": node.get_text(" ", strip=True), "nodes": []}
        pending["nodes"].append(node)
    flush()

    spine, toc, counter = [title_page], [], {"n": 0}

    def add_chapter(chapter_title, nodes):
        counter["n"] += 1
        item = epub.EpubHtml(title=chapter_title, file_name=f"chapter-{counter['n']:02}.xhtml", lang="en")
        links = [
            epub.Link(f"{item.file_name}#{node['id']}", node.get_text(" ", strip=True),
                      uid=f"toc-{counter['n']:02}-{index:02}")
            for index, node in enumerate((n for n in nodes if isinstance(n, Tag) and n.name == "h3"), 1)
        ]
        item.content = "<section>" + "".join(str(n) for n in nodes) + "</section>"
        item.add_item(css)
        book.add_item(item)
        spine.append(item)
        return (item, links) if links else item

    for chapter_title, nodes in front:
        toc.append(add_chapter(chapter_title, nodes))
    for part_number, part in enumerate(sections, 1):
        page = epub.EpubHtml(title=part["title"], file_name=f"part-{part_number:02}.xhtml", lang="en")
        page.content = ('<section class="part-page">'
                        + "".join(str(n) for n in (part["page"] or [])) + "</section>")
        page.add_item(css)
        book.add_item(page)
        spine.append(page)
        children = [add_chapter(t, n) for t, n in part["chapters"]]
        toc.append((epub.Section(part["title"], page.file_name), children))
    for key, path in sorted(audio_files.items()):
        media_type = "audio/mpeg" if path.suffix == ".mp3" else "audio/mp4"
        book.add_item(epub.EpubItem(uid=f"audio-{key}", file_name=f"audio/{key}{path.suffix}",
                                    media_type=media_type, content=path.read_bytes()))
    book.toc = tuple(toc)
    book.spine = [*spine[:1], "nav", *spine[1:]]
    book.add_item(epub.EpubNcx())
    book.add_item(epub.EpubNav())
    output = DIST / f"{slug}.epub"
    epub.write_epub(str(output), book, {})
    return output


# --------------------------------------------------------------------------- PDF

_FONTS = {"done": False}


def register_pdf_fonts():
    if _FONTS["done"]:
        return
    from reportlab.pdfbase.pdfmetrics import registerFont, registerFontFamily
    from reportlab.pdfbase.ttfonts import TTFont

    supplemental = Path("/System/Library/Fonts/Supplemental")
    for family, filename in (("BookSerif", "Times New Roman"), ("BookSans", "Arial")):
        for suffix, file_suffix in (("", ""), ("-Bold", " Bold"), ("-Italic", " Italic"),
                                    ("-BoldItalic", " Bold Italic")):
            registerFont(TTFont(family + suffix, str(supplemental / f"{filename}{file_suffix}.ttf")))
        registerFontFamily(family, normal=family, bold=family + "-Bold",
                           italic=family + "-Italic", boldItalic=family + "-BoldItalic")
    menlo = "/System/Library/Fonts/Menlo.ttc"  # monospaced, with full box-drawing coverage
    for index, suffix in enumerate(("", "-Bold", "-Italic", "-BoldItalic")):
        registerFont(TTFont("BookMono" + suffix, menlo, subfontIndex=index))
    registerFontFamily("BookMono", normal="BookMono", bold="BookMono-Bold",
                       italic="BookMono-Italic", boldItalic="BookMono-BoldItalic")
    registerFont(TTFont("BookCJK", "/System/Library/Fonts/STHeiti Light.ttc", subfontIndex=0))
    registerFont(TTFont("BookSym", "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"))
    _FONTS["done"] = True


EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]")
SYMBOL = re.compile(r"[\u2190-\u21ff\u2500-\u257f\u2580-\u25ff\u2190-\u2199♪♫]")


def pdf_text(text, symbols=True):
    """Escape text for a reportlab Paragraph, switching fonts for CJK (and symbols in prose)."""
    text = EMOJI.sub("", text)
    out, last = [], 0
    symbol_group = f"|({SYMBOL.pattern}+)" if symbols else ""
    pattern = re.compile(f"([{HAN}\u3000-\u303f\uff00-\uffef，。？！、：；「」（）]+){symbol_group}")
    for match in pattern.finditer(text):
        out.append(html.escape(text[last:match.start()]))
        face = "BookCJK" if match.group(1) else "BookSym"
        out.append(f'<font face="{face}">{html.escape(match.group(0))}</font>')
        last = match.end()
    out.append(html.escape(text[last:]))
    return "".join(out)


def make_pdf(slug, meta, soup, font_size=10):
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_CENTER
    from reportlab.lib.pagesizes import A5
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import (
        HRFlowable, LongTable, PageBreak, Paragraph, SimpleDocTemplate,
        Spacer, Table, TableStyle, XPreformatted,
    )
    from reportlab.platypus.tableofcontents import TableOfContents

    register_pdf_fonts()
    output = DIST / f"{slug}.pdf"
    width, height = A5
    margin = 34
    avail = width - 2 * margin
    body = ParagraphStyle("Body", fontName="BookSerif", fontSize=font_size, leading=font_size * 1.36,
                          spaceAfter=5, allowWidows=0, allowOrphans=0)
    heads = {level: ParagraphStyle(f"H{level}", parent=body, fontName="BookSans-Bold", fontSize=size,
                                   leading=size * 1.2, spaceBefore=9, spaceAfter=7, keepWithNext=True,
                                   textColor=colors.HexColor("#173c55"))
             for level, size in ((1, 22), (2, 16), (3, 12.2), (4, 11), (5, 10.5), (6, 10.5))}
    part_style = ParagraphStyle("Part", parent=heads[1], fontSize=21, leading=26, spaceBefore=40)
    jp_style = ParagraphStyle("JP", parent=body, fontName="BookSans-Bold", fontSize=font_size + 0.6,
                              leading=(font_size + 0.6) * 1.3, spaceAfter=0,
                              textColor=colors.HexColor("#12324a"))
    zh_style = ParagraphStyle("ZH", parent=body, fontName="BookCJK", fontSize=font_size - 1.5,
                              leading=(font_size - 1.5) * 1.35, spaceAfter=0,
                              textColor=colors.HexColor("#7a8790"))
    en_style = ParagraphStyle("EN", parent=body, fontName="BookSerif-Italic", spaceAfter=3,
                              textColor=colors.HexColor("#34444f"))
    small = ParagraphStyle("Small", parent=body, fontSize=font_size - 2, leading=(font_size - 2) * 1.3,
                           textColor=colors.HexColor("#6a4f98"))
    label = ParagraphStyle("Label", parent=body, fontName="BookSans-Bold", fontSize=font_size - 2,
                           leading=(font_size - 2) * 1.3, spaceAfter=2, textColor=colors.HexColor("#2f7d74"))
    cell_style = ParagraphStyle("Cell", parent=body, fontSize=font_size - 1.2,
                                leading=(font_size - 1.2) * 1.28, spaceAfter=0)
    cell_jp = ParagraphStyle("CellJP", parent=cell_style, fontName="BookSans-Bold",
                             textColor=colors.HexColor("#12324a"))
    cell_zh = ParagraphStyle("CellZH", parent=cell_style, fontName="BookCJK", fontSize=font_size - 2,
                             textColor=colors.HexColor("#7a8790"))
    code_style = ParagraphStyle("Code", fontName="BookMono", fontSize=7.4, leading=9.6,
                                spaceBefore=3, spaceAfter=7)
    callout_colors = {"trap": "#c0392b", "music": "#8e44ad", "engineer": "#2c6fbb", "family": "#c08a2c",
                      "say": "#1e8449", "mission": "#d35400", "checkpoint": "#d35400", "remember": "#b7950b"}

    def inline(node):
        if isinstance(node, NavigableString):
            return pdf_text(str(node))
        if not isinstance(node, Tag):
            return ""
        if node.name == "audio":
            return ""
        content = "".join(inline(child) for child in node.children)
        classes = node.get("class") or []
        if node.name == "sup":
            return f"<super>{content}</super>"
        if node.name in ("strong", "b"):
            return f"<b>{content}</b>"
        if node.name in ("em", "i"):
            return f"<i>{content}</i>"
        if node.name == "code":
            return f'<font face="BookMono" size="{font_size - 1.4}">{content}</font>'
        if node.name == "br":
            return "<br/>"
        if "jp" in classes:
            return f'<font face="BookSans-Bold" color="#12324a">{content}</font>'
        if "zh" in classes:
            return f'<font color="#7a8790" size="{font_size - 1.5}">{content}</font>'
        if node.name == "a" and node.get("href", "").startswith("http"):
            return f'<link href="{html.escape(node["href"], quote=True)}" color="#254a65">{content}</link>'
        return content

    def para(node, style):
        return Paragraph(inline(node), style)

    BOX_PAD = 13

    def boxed(rows, color, background, width):
        """A shaded box that can split between rows (one row per flowable group)."""
        rows = [row if isinstance(row, list) else [row] for row in rows if row]
        if not rows:
            return []
        table = Table([[row] for row in rows], colWidths=[width], splitByRow=True)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(background)),
            ("LINEBEFORE", (0, 0), (0, -1), 2.4, colors.HexColor(color)),
            ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5),
            ("TOPPADDING", (0, 0), (-1, 0), 4), ("BOTTOMPADDING", (0, -1), (-1, -1), 4),
            ("NOSPLIT", (0, 0), (0, min(1, len(rows) - 1))),
        ]))
        return [Spacer(1, 3), table, Spacer(1, 6)]

    state = {"chapters": 0, "after_part": False}

    def blocks(node, indent=0, width=None):
        width = width or avail
        out = []
        if isinstance(node, NavigableString):
            if str(node).strip():
                out.append(Paragraph(pdf_text(str(node)), body))
            return out
        if not isinstance(node, Tag):
            return out
        classes = node.get("class") or []
        if re.fullmatch("h[1-6]", node.name):
            level = int(node.name[1])
            text = inline(node)
            if level == 1:
                out += [PageBreak(), Paragraph(text, part_style)]
                state["after_part"] = True
                return out
            if level == 2:
                if state["chapters"] and not state["after_part"]:
                    out.append(PageBreak())
                state["chapters"] += 1
                state["after_part"] = False
            out.append(Paragraph(text, heads[level]))
            return out
        if node.name == "div" and "table-audio" in classes:
            return out
        if node.name == "div" and ("ex" in classes or "dialogue" in classes):
            inner = []
            for child in node.children:
                if not isinstance(child, Tag):
                    continue
                child_classes = child.get("class") or []
                if child.name == "p" and ({"ex-title", "dlg-title"} & set(child_classes)):
                    inner.append(para(child, label))
                elif child.name == "div":
                    parts = []
                    for p in child.find_all("p", recursive=False):
                        kind = (p.get("class") or [""])[0]
                        style = {"jp": jp_style, "zh": zh_style, "en": en_style, "speaker": label,
                                 "src": small}.get(kind, body)
                        parts.append(para(p, style))
                    inner.append(parts)
            color, background = ("#c08a2c", "#f8f5ee") if "dialogue" in classes else (
                ("#7a5ea8", "#f5f3f8") if "cantodict" in classes else ("#2f7d74", "#f3f8f7"))
            return boxed(inner, color, background, width)
        if node.name == "div" and "callout" in classes:
            kind = next((c.split("-", 1)[1] for c in classes if c.startswith("callout-")), "tip")
            inner = []
            for child in node.children:
                if isinstance(child, Tag) and "callout-title" in (child.get("class") or []):
                    inner.append(Paragraph(f'<b>{pdf_text(child.get_text(" ", strip=True))}</b>', body))
                else:
                    inner += [f for f in blocks(child, indent, width - BOX_PAD) if not isinstance(f, Spacer)]
            return boxed(inner, callout_colors.get(kind, "#2f7d74"), "#fbfcfc", width)
        if node.name == "p":
            out.append(para(node, body))
        elif node.name in ("ul", "ol"):
            for number, item in enumerate(node.find_all("li", recursive=False), 1):
                bullet = f"{number}." if node.name == "ol" else "•"
                style = ParagraphStyle(f"L{indent}", parent=body, leftIndent=11 * (indent + 1),
                                       firstLineIndent=-8, spaceAfter=3)
                direct = [c for c in item.contents if not (isinstance(c, Tag) and c.name in ("ul", "ol", "p"))]
                paragraphs = item.find_all("p", recursive=False)
                text = "".join(inline(c) for c in direct) or "".join(inline(p) for p in paragraphs[:1])
                out.append(Paragraph(f"{bullet} {text}", style))
                for p in paragraphs[1:]:
                    out.append(Paragraph(inline(p), style))
                for nested in item.find_all(["ul", "ol"], recursive=False):
                    out += blocks(nested, indent + 1, width)
        elif node.name == "pre":
            max_chars = int(width / (7.4 * 0.602)) - 1
            wrapped = []
            for line in node.get_text().expandtabs(4).splitlines():
                wrapped += textwrap.wrap(line, max_chars, replace_whitespace=False, drop_whitespace=False,
                                         break_long_words=True) or [""]
            out.append(XPreformatted("\n".join(pdf_text(line, symbols=False) for line in wrapped), code_style))
        elif node.name == "table":
            rows = []
            for row in node.find_all("tr"):
                cells = []
                for cell in row.find_all(["td", "th"], recursive=False):
                    cell_classes = cell.get("class") or []
                    style = cell_jp if "c-jp" in cell_classes else cell_zh if "c-zh" in cell_classes else cell_style
                    if cell.name == "th":
                        style = ParagraphStyle("TH", parent=cell_style, fontName="BookSans-Bold")
                    cells.append(Paragraph(inline(cell), style))
                rows.append(cells)
            if rows:
                columns = max(len(r) for r in rows)
                rows = [r + [""] * (columns - len(r)) for r in rows]
                table = LongTable(rows, colWidths=[width / columns] * columns, repeatRows=1,
                                  hAlign="LEFT", splitByRow=True)
                table.setStyle(TableStyle([
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e7eef1")),
                    ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#9aa7b0")),
                    ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                    ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ]))
                out += [table, Spacer(1, 7)]
        elif node.name == "hr":
            out.append(HRFlowable(width="100%", thickness=0.4, color=colors.HexColor("#aab5bd"),
                                  spaceBefore=5, spaceAfter=7))
        elif node.name == "blockquote":
            quote = ParagraphStyle("Quote", parent=body, leftIndent=10, textColor=colors.HexColor("#314c61"))
            for child in node.find_all("p"):
                out.append(para(child, quote))
        elif node.name == "audio":
            return out
        else:
            for child in node.children:
                out += blocks(child, indent, width)
        return out

    class BookDoc(SimpleDocTemplate):
        def afterFlowable(self, flowable):
            if isinstance(flowable, Paragraph) and flowable.style.name in ("Part", "H2"):
                text = flowable.getPlainText()
                key = "k" + hashlib.sha1(f"{text}{self.page}".encode()).hexdigest()[:12]
                self.canv.bookmarkPage(key)
                level = 0 if flowable.style.name == "Part" or not self._seen_part else 1
                if flowable.style.name == "Part":
                    self._seen_part = True
                self.canv.addOutlineEntry(text, key, level=level)
                self.notify("TOCEntry", (level, text, self.page, key))

        def beforeDocument(self):
            self._seen_part = False

    title_style = ParagraphStyle("Title", fontName="BookSans-Bold", fontSize=26, leading=31,
                                 alignment=TA_CENTER, spaceAfter=16, textColor=colors.HexColor("#173c55"))
    center = ParagraphStyle("Center", parent=body, alignment=TA_CENTER, spaceAfter=12)
    story = [Spacer(1, 70), Paragraph(html.escape(meta["title"]), title_style),
             Paragraph(html.escape(meta["subtitle"]), center), Spacer(1, 20),
             Paragraph(html.escape(meta["edition"]), center),
             Paragraph("Fixed-layout A5 reference edition. The EPUB adds audio for every example "
                       "and dialogue.", center), PageBreak(),
             Paragraph("Contents", heads[2])]
    toc = TableOfContents()
    toc.levelStyles = [
        ParagraphStyle("TOC0", parent=body, fontName="BookSans-Bold", fontSize=10, leading=13.5,
                       spaceBefore=6, textColor=colors.HexColor("#173c55")),
        ParagraphStyle("TOC1", parent=body, fontSize=9.2, leading=11.6, leftIndent=12),
    ]
    story += [toc, PageBreak()]
    for node in soup.contents:
        story += blocks(node)

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#aab5bd"))
        canvas.line(margin, 27, width - margin, 27)
        canvas.setFont("BookSans", 7)
        canvas.setFillColor(colors.HexColor("#415364"))
        canvas.drawString(margin, 17, meta["title"])
        canvas.drawRightString(width - margin, 17, str(doc.page))
        canvas.restoreState()

    doc = BookDoc(str(output), pagesize=A5, leftMargin=margin, rightMargin=margin, topMargin=32,
                  bottomMargin=38, title=meta["title"], author="canto-edu", pageCompression=1)
    doc.multiBuild(story, onFirstPage=footer, onLaterPages=footer)
    return output


# --------------------------------------------------------------------------- checks

def epubcheck(path):
    if not EPUBCHECK.exists() or not shutil.which("java"):
        return "skipped (EPUBCheck or Java missing)"
    result = subprocess.run(["java", "-jar", str(EPUBCHECK), str(path)], capture_output=True, text=True)
    lines = (result.stdout + result.stderr).splitlines()
    problems = [line for line in lines if line.startswith(("ERROR", "FATAL", "WARNING"))]
    summary = next((line for line in lines if line.startswith("Messages:")), "no summary")
    return summary + ("" if not problems else "\n" + "\n".join(problems[:40]))


def write_deck(slug, deck):
    path = DIST / "decks" / f"{slug}.tsv"
    path.parent.mkdir(parents=True, exist_ok=True)
    seen, rows = set(), ["jyutping\tcharacters\tenglish\ttags"]
    for jyutping, chinese, english, tag in deck:
        key = (jyutping.strip(), chinese.strip())
        if key in seen or not jyutping.strip():
            continue
        seen.add(key)
        clean = [re.sub(r"[\t\n]+", " ", re.sub(r"<[^>]+>", "", value)).strip()
                 for value in (jyutping, chinese, english, tag)]
        rows.append("\t".join(clean))
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path, len(rows) - 1


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("book", choices=sorted(BOOKS))
    parser.add_argument("--no-audio", action="store_true")
    parser.add_argument("--no-pdf", action="store_true")
    parser.add_argument("--public", action="store_true", help="leave out CantoDict excerpts")
    parser.add_argument("--font-size", type=float, default=10)
    parser.add_argument("--source", type=Path, help="manuscript directory (default: books/<book>/manuscript)")
    args = parser.parse_args()
    meta = BOOKS[args.book]
    manuscript = sorted((args.source or ROOT / "books" / args.book / "manuscript").glob("*.md"))
    if not manuscript:
        raise SystemExit("no manuscript files found")
    DIST.mkdir(exist_ok=True)
    ctx = Context(personal=not args.public, audio=not args.no_audio)
    source = "\n\n".join(path.read_text(encoding="utf-8") for path in manuscript)
    rendered = render_markdown(source, ctx)
    soup = post_process(BeautifulSoup(rendered, "html.parser"), ctx)
    audio_files = build_audio(ctx)
    cover = make_cover(meta, ROOT / "build" / f"{args.book}-cover.png")
    epub_path = make_epub(args.book, meta, soup, audio_files, cover)
    check = epubcheck(epub_path)
    pdf_pages = None
    if not args.no_pdf:
        from pypdf import PdfReader
        pdf_path = make_pdf(args.book, meta, soup, args.font_size)
        pdf_pages = len(PdfReader(str(pdf_path)).pages)
    deck_path, deck_rows = write_deck(args.book, ctx.deck)
    text = soup.get_text(" ")
    with zipfile.ZipFile(epub_path) as archive:
        audio_bytes = sum(i.file_size for i in archive.infolist() if i.filename.startswith("EPUB/audio/"))
    report = {
        "book": args.book,
        "manuscript_files": len(manuscript),
        "english_words": len(re.findall(r"\b[A-Za-z][A-Za-z'-]*\b", text)),
        "cantonese_examples": len(ctx.deck),
        "chapters": len(soup.find_all("h2")),
        "pdf_a5_pages": pdf_pages,
        "audio_clips": len(audio_files),
        "native_recordings": sum(1 for path in audio_files.values() if path.suffix == ".mp3"),
        "audio_mb": round(audio_bytes / 1e6, 1),
        "epub_mb": round(epub_path.stat().st_size / 1e6, 1),
        "epubcheck": check,
        "deck": f"{deck_path.relative_to(ROOT)} ({deck_rows} items)",
        "personal_edition": not args.public,
        "missing_cantodict_ids": ctx.missing_cantodict,
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    (DIST / f"{args.book}.validation.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
