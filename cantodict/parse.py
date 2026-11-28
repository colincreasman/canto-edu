"""Turn the cached CantoDict HTML into JSON and plain text (all gitignored).

    python -m cantodict.parse

Outputs in data/cantodict/:
  examples.json    example sentences with per-token readings and glosses
  characters.json  characters by level with all readings
  words.json       compound words by level, with spoken/written flags
  sheets.json      revision-sheet vocabulary rows (English, Chinese, jyutping)
  text/            readable plain-text dumps of the static pages (essays etc.)
"""

import html
import json
import re
import urllib.parse
from collections import Counter

from bs4 import BeautifulSoup

from . import DATA, RAW
from .crawl import INDEX, decode

TONE_SYLLABLE = re.compile(r"[a-z]+[1-6]")


def load_index():
    entries = {}
    for line in INDEX.read_text().splitlines():
        if line.strip():
            entry = json.loads(line)
            if entry["status"] == 200:
                entries[entry["url"]] = entry
    return entries


def page(entry):
    return decode((RAW / entry["file"]).read_bytes())


def clean(text):
    return re.sub(r"\s+", " ", html.unescape(text or "")).strip()


def parse_tooltip(attribute):
    """Parse the overlib() tooltip CantoDict attaches to every token link."""
    match = re.search(r"overlib\('(.*?)',CAPTION", attribute or "", re.S)
    if not match:
        return {}
    fragment = match.group(1).replace("\\'", "'")
    fragment = html.unescape(fragment)
    soup = BeautifulSoup(fragment, "html.parser")
    jyut = soup.find(class_="summary_jyutping")
    pin = soup.find(class_="summary_pinyin")
    flags = []
    if soup.find(class_="cantonesebox"):
        flags.append("cantonese_only")
    if soup.find(class_="mandarinbox"):
        flags.append("written_only")
    jyut_text = clean(jyut.get_text(" ")) if jyut else ""
    pin_text = clean(pin.get_text(" ")) if pin else ""
    for node in soup.find_all(["span", "a"]):
        if node.name == "a" or set(node.get("class") or ()) & {
            "summary_jyutping", "summary_pinyin", "cantonesebox", "mandarinbox",
        }:
            node.extract()
    gloss = clean(soup.get_text(" "))
    return {
        "jyutping": jyut_text,
        "pinyin": pin_text,
        "gloss": gloss,
        "flags": flags,
    }


def squash_tones(text):
    # "naa 5 naa 4" -> "naa5 naa4" (tones are rendered in their own <span>)
    return re.sub(r"([a-z]) ([1-6])\b", r"\1\2", text)


def parse_examples(index):
    rows = {}
    for url, entry in index.items():
        if "scripts/examplelist.htm" not in url:
            continue
        soup = BeautifulSoup(page(entry), "html.parser")
        for tr in soup.find_all("tr"):
            cells = tr.find_all("td", recursive=False)
            if len(cells) < 5:
                continue
            link = cells[0].find("a", href=re.compile(r"/dictionary/examples/\d+/"))
            if not link:
                continue
            example_id = int(re.search(r"/examples/(\d+)/", link["href"]).group(1))
            tokens = []
            holder = cells[1].find(class_="chinesemed") or cells[1]
            for node in holder.children:
                if getattr(node, "name", None) == "a":
                    info = parse_tooltip(node.get("onmouseover"))
                    href = node.get("href", "")
                    kind = "word" if "/words/" in href else "char"
                    ref = re.search(r"/(\d+)/?$", href)
                    tokens.append({
                        "text": node.get_text(),
                        "kind": kind,
                        "id": int(ref.group(1)) if ref else None,
                        "jyutping": squash_tones(info.get("jyutping", "")),
                        "gloss": info.get("gloss", ""),
                        "flags": info.get("flags", []),
                    })
                else:
                    text = node.get_text() if hasattr(node, "get_text") else str(node)
                    if text.strip():
                        tokens.append({"text": text.strip(), "kind": "text"})
            for box in cells[2].find_all(class_=("cantonesebox", "mandarinbox")):
                parent = box.find_parent("a") or box
                parent.extract()
            note = cells[2].find(class_="list_note")
            note_text = clean(note.get_text(" ")) if note else ""
            if note:
                note.extract()
            english = clean(cells[2].get_text(" "))
            level = clean(cells[3].get_text())
            audio = tr.find("a", href=re.compile(r"/audio/example\d+\.mp3"))
            rows[example_id] = {
                "id": example_id,
                "url": f"https://cantonese.sheik.co.uk/dictionary/examples/{example_id}/",
                "chinese": "".join(token["text"] for token in tokens),
                "tokens": tokens,
                "english": english,
                "note": note_text,
                "level": int(level) if level.isdigit() else None,
                "added_by": clean(cells[4].get_text()),
                "audio": urllib.parse.urljoin(
                    "https://cantonese.sheik.co.uk/", audio["href"]) if audio else "",
            }
    return [rows[key] for key in sorted(rows)]


def parse_characters(index):
    rows = {}
    for url, entry in index.items():
        if "masterlist.htm?action=onelevel" not in url:
            continue
        level = int(urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["level"][0])
        soup = BeautifulSoup(page(entry), "html.parser")
        for tr in soup.find_all("tr"):
            first = tr.find("td", class_="chinese")
            if not first:
                continue
            link = first.find("a", href=re.compile(r"/dictionary/characters/\d+/"))
            if not link:
                continue
            char_id = int(re.search(r"/characters/(\d+)/", link["href"]).group(1))
            forms = [part.strip() for part in link.get_text().split("/")]
            cells = tr.find_all("td", recursive=False)
            jyut = tr.find("td", class_="listjyutping")
            pin = tr.find("td", class_="listpinyin")
            meaning = cells[3] if len(cells) > 3 else None
            rows[char_id] = {
                "id": char_id,
                "char": forms[0],
                "simplified": forms[1] if len(forms) > 1 else "",
                "jyutping": TONE_SYLLABLE.findall(jyut.get_text(" ")) if jyut else [],
                "pinyin": clean(pin.get_text(" ")) if pin else "",
                "meaning": clean(meaning.get_text(" ")) if meaning else "",
                "level": level,
            }
    return [rows[key] for key in sorted(rows)]


def parse_words(index):
    rows = {}
    for url, entry in index.items():
        if "scripts/wordlist.htm?action=" not in url:
            continue
        level = int(urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["level"][0])
        soup = BeautifulSoup(page(entry), "html.parser")
        for tr in soup.find_all("tr"):
            first = tr.find("td", class_="wl_uni")
            if not first:
                continue
            link = first.find("a", href=re.compile(r"/dictionary/words/\d+/"))
            if not link:
                continue
            word_id = int(re.search(r"/words/(\d+)/", link["href"]).group(1))
            cells = tr.find_all("td", recursive=False)
            jyut = tr.find(class_="listjyutping")
            pin = tr.find(class_="listpinyin")
            flags = []
            if tr.find(class_="cantonesebox"):
                flags.append("cantonese_only")
            if tr.find(class_="mandarinbox"):
                flags.append("written_only")
            rows[word_id] = {
                "id": word_id,
                "word": link.get_text().strip(),
                "jyutping": squash_tones(clean(jyut.get_text(" "))) if jyut else "",
                "pinyin": squash_tones(clean(pin.get_text(" "))) if pin else "",
                "meaning": clean(cells[3].get_text(" ")) if len(cells) > 3 else "",
                "flags": flags,
                "level": level,
            }
    return [rows[key] for key in sorted(rows)]


def parse_static(index):
    sheets = []
    text_dir = DATA / "text"
    text_dir.mkdir(parents=True, exist_ok=True)
    for url, entry in sorted(index.items()):
        path = urllib.parse.urlsplit(url).path
        if path.startswith(("/scripts/", "/dictionary/")):
            continue
        soup = BeautifulSoup(page(entry), "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        title = clean(soup.title.get_text()) if soup.title else ""
        heading = soup.find("h1")
        name = (path.strip("/") or "home").replace("/", "__")
        body_text = re.sub(r"\n\s*\n+", "\n\n", soup.get_text("\n"))
        body_text = "\n".join(line.strip() for line in body_text.splitlines())
        (text_dir / f"{name}.txt").write_text(
            f"URL: {url}\nTITLE: {title}\n\n{re.sub(chr(10) + '{3,}', chr(10) * 2, body_text)}",
            encoding="utf-8",
        )
        rows = []
        for tr in soup.find_all("tr"):
            cells = tr.find_all("td", recursive=False)
            current = {}
            for cell in cells:
                classes = cell.get("class") or []
                text = clean(cell.get_text(" "))
                if "meaning" in classes:
                    if current.get("chinese"):
                        rows.append(current)
                        current = {}
                    current["english"] = text
                elif "chinese" in classes:
                    current["chinese"] = text
                elif "pinyin" in classes:
                    current["jyutping"] = " ".join(TONE_SYLLABLE.findall(text.lower()))
                    current["romanisation_note"] = text
                    if current.get("chinese"):
                        rows.append(current)
                        current = {}
            if current.get("chinese"):
                rows.append(current)
        if rows:
            sheets.append({
                "url": url,
                "title": clean(heading.get_text(" ")) if heading else title,
                "rows": rows,
            })
    return sheets


def main():
    index = load_index()
    outputs = {
        "examples": parse_examples(index),
        "characters": parse_characters(index),
        "words": parse_words(index),
        "sheets": parse_static(index),
    }
    for name, rows in outputs.items():
        (DATA / f"{name}.json").write_text(
            json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8"
        )
    levels = Counter(word["level"] for word in outputs["words"])
    print(json.dumps({
        "examples": len(outputs["examples"]),
        "characters": len(outputs["characters"]),
        "words": len(outputs["words"]),
        "words_by_level": dict(sorted(levels.items())),
        "sheets": len(outputs["sheets"]),
        "sheet_rows": sum(len(sheet["rows"]) for sheet in outputs["sheets"]),
    }, indent=1))


if __name__ == "__main__":
    main()
