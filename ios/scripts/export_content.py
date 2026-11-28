#!/usr/bin/env python3
"""Export the app's content as JSON for the iOS companion.

    python3 ios/scripts/export_content.py            # core + book + personal pack (if available)
    python3 ios/scripts/export_content.py --check    # parse everything, write nothing

Writes to ios/CantoCompanion/Resources/Content/:
  core.json               generic decks, sound lessons, tones and the builder word list
                          from ios/Content/*.md (committed)
  book.json               chapters from your local manuscript (gitignored: personal)
  cantodict-personal.json CantoDict examples from your local cache (gitignored:
                          CantoDict allows personal use only, never republishing)

Stdlib only and Python 3.9 compatible, so an Xcode build phase can run it.
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

IOS = Path(__file__).resolve().parent.parent
REPO = IOS.parent
CONTENT = IOS / "Content"
OUT = IOS / "CantoCompanion" / "Resources" / "Content"
MANUSCRIPT = REPO / "books" / "cantonese-out-loud" / "manuscript"

INLINE = re.compile(r"\{([^{}|\n]+)\|([^{}|\n]+?)(?:\|([^{}\n]+))?\}")
# Romanisation-only markup such as {aa}, {-p}, {saam1 / sam1} (no pipe, no characters).
ROMAN = re.compile(r"\{([a-z0-9 ,/.\-\u2026]+)\}")
TONED = re.compile(r"^[a-z]+[1-6]$")
FENCE_OPEN = re.compile(r"^:::\s*([a-z]+)\b\s*(.*?)\s*$")
FENCE_CLOSE = re.compile(r"^:::\s*$")
SLOTS = {"SUBJ", "TIME", "PLACE", "VERB", "OBJ", "ADJ"}


def phrase_id(chinese, jyutping):
    digest = hashlib.sha1("{}|{}".format(chinese.strip(), jyutping.strip()).encode("utf-8")).hexdigest()
    return "p" + digest[:12]


def plain(text):
    """Inline markup -> app-friendly Markdown: jyutping first, characters dropped."""
    def swap(match):
        jyut = match.group(2).strip()
        gloss = (match.group(3) or "").strip()
        return "**{}**{}".format(jyut, " ({})".format(gloss) if gloss else "")
    text = INLINE.sub(swap, text)
    text = ROMAN.sub(lambda match: "**{}**".format(match.group(1).strip()), text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


def make_phrase(chinese, jyutping, english, speaker=None):
    note = None
    if " // " in english:
        english, note = english.split(" // ", 1)
    phrase = {
        "id": phrase_id(chinese, jyutping),
        "chinese": chinese.strip(),
        "jyutping": jyutping.strip(),
        "english": plain(english.strip()),
    }
    if note:
        phrase["note"] = plain(note.strip())
    if speaker:
        phrase["speaker"] = speaker.strip()
    return phrase


def parse_ex_line(line):
    parts = [part.strip() for part in line.split("|")]
    if len(parts) < 2 or not parts[0] or not parts[1]:
        return None
    return make_phrase(parts[0], parts[1], " | ".join(parts[2:]))


def parse_dialogue_line(line):
    match = re.match(r"^\s*([^:：|]{1,40})[:：]\s*(.+)$", line)
    if not match:
        return None
    phrase = parse_ex_line(match.group(2))
    if phrase:
        phrase["speaker"] = match.group(1).strip()
    return phrase


def blocks(lines):
    """Yield (kind, arg, start, end, body) for every ::: block."""
    index = 0
    while index < len(lines):
        match = FENCE_OPEN.match(lines[index])
        if match:
            start = index
            body = []
            index += 1
            while index < len(lines) and not FENCE_CLOSE.match(lines[index]):
                body.append(lines[index])
                index += 1
            yield match.group(1), match.group(2), start, index, body
        index += 1


def section_from_block(kind, arg, body):
    if kind == "ex":
        section_kind, title = "ex", arg
        if arg.lower().startswith("pairs"):
            section_kind, title = "pairs", arg[5:].strip()
        phrases = [p for p in (parse_ex_line(line) for line in body if line.strip()) if p]
        return {"title": title, "kind": section_kind, "phrases": phrases} if phrases else None
    if kind == "dialogue":
        phrases = [p for p in (parse_dialogue_line(line) for line in body if line.strip()) if p]
        return {"title": arg, "kind": "dialogue", "phrases": phrases} if phrases else None
    return None


def split_cells(line):
    """Split a Markdown table row on |, except inside {漢字|jyutping|gloss} markup."""
    cells, current, depth = [], "", 0
    for char in line.strip().strip("|"):
        if char == "{":
            depth += 1
        elif char == "}":
            depth = max(0, depth - 1)
        if char == "|" and depth == 0:
            cells.append(current.strip())
            current = ""
        else:
            current += char
    cells.append(current.strip())
    return cells


def table_sections(lines, title_for_line, skip_line=lambda n: False):
    """Vocabulary tables whose header has Jyutping and Cantonese columns."""
    sections = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.lstrip().startswith("|") and index + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{3,}", lines[index + 1]):
            header = [cell.lower() for cell in split_cells(line)]
            rows = []
            end = index + 2
            while end < len(lines) and lines[end].lstrip().startswith("|"):
                rows.append(split_cells(lines[end]))
                end += 1
            example_col = next((header.index(h) for h in ("example", "examples") if h in header), None)
            if "jyutping" in header and example_col is not None and "cantonese" not in header and not skip_line(index):
                # Sound tables: | Jyutping | Example | Notes | with {爸|baa1|dad} in the Example cell.
                n_col = header.index("notes") if "notes" in header else None
                phrases = []
                for cells in rows:
                    if len(cells) <= example_col:
                        continue
                    sound = ROMAN.sub(r"\1", re.sub(r"[*_`]", "", cells[header.index("jyutping")])).strip()
                    note = cells[n_col] if n_col is not None and n_col < len(cells) else ""
                    for match in INLINE.finditer(cells[example_col]):
                        if is_toned(match.group(2)):
                            label = "Example of {}".format(sound) if sound else ""
                            detail = ": ".join(x for x in (label, note) if x)
                            phrases.append(make_phrase(match.group(1), match.group(2), (match.group(3) or "") + " // " + detail))
                if phrases:
                    sections.append({"title": title_for_line(index), "kind": "table", "phrases": phrases})
            elif "jyutping" in header and "cantonese" in header and not skip_line(index):
                j_col, c_col = header.index("jyutping"), header.index("cantonese")
                e_col = next((header.index(h) for h in ("meaning", "english", "job", "type") if h in header), None)
                n_col = header.index("notes") if "notes" in header else None
                phrases = []
                for cells in rows:
                    if len(cells) <= max(j_col, c_col):
                        continue
                    chinese = re.sub(r"[*_`]", "", re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cells[c_col])).strip()
                    jyutping = ROMAN.sub(r"\1", re.sub(r"[*_`]", "", cells[j_col])).strip()
                    english = cells[e_col] if e_col is not None and e_col < len(cells) else ""
                    note = cells[n_col] if n_col is not None and n_col < len(cells) and n_col != e_col else ""
                    inline = INLINE.search(chinese)
                    if inline:
                        # A cell like {爸|baa1|dad}: the markup carries the example word.
                        if not is_toned(jyutping):
                            note = " ".join(x for x in ("Example of " + jyutping if jyutping else "", note) if x)
                            jyutping = inline.group(2).strip()
                        english = english or (inline.group(3) or "")
                        chinese = inline.group(1).strip()
                    if not chinese or not is_toned(jyutping) or not re.search(r"[\u3400-\u9fff]", chinese):
                        continue
                    pairs = [(chinese, jyutping)]
                    if " / " in chinese and chinese.count(" / ") == jyutping.count(" / "):
                        pairs = list(zip(chinese.split(" / "), jyutping.split(" / ")))
                    for c, j in pairs:
                        phrase = make_phrase(c, j, english + (" // " + note if note else ""))
                        phrases.append(phrase)
                if phrases:
                    sections.append({"title": title_for_line(index), "kind": "table", "phrases": phrases})
            index = end
            continue
        index += 1
    return sections


def is_toned(jyutping):
    """True when every syllable in a (slash-separated) Jyutping cell carries a tone number."""
    tokens = [t for t in re.split(r"[\s,/.?!;:]+", jyutping.lower()) if t]
    return bool(tokens) and all(TONED.match(t) for t in tokens)


def front_matter(text):
    meta = {}
    if text.startswith("---"):
        _, block, rest = text.split("---", 2)
        for line in block.strip().splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                meta[key.strip()] = value.strip()
        return meta, rest
    return meta, text


def export_decks():
    decks = []
    for path in sorted((CONTENT / "decks").glob("*.md")):
        meta, body = front_matter(path.read_text(encoding="utf-8"))
        lines = body.splitlines()
        intro = []
        for line in lines:
            if line.startswith(":::") or line.startswith("#"):
                break
            intro.append(line)
        sections = [s for s in (section_from_block(k, a, b) for k, a, _, _, b in blocks(lines)) if s]
        decks.append({
            "id": meta.get("id", path.stem),
            "title": meta.get("title", path.stem),
            "summary": plain(meta.get("summary", "")),
            "icon": meta.get("icon", "text.bubble"),
            "chapters": [int(x) for x in re.findall(r"\d+", meta.get("chapters", ""))],
            "intro": plain(" ".join(intro)),
            "sections": sections,
        })
    return decks


def export_sounds():
    path = CONTENT / "sounds.md"
    if not path.exists():
        return []
    lessons = []
    chunks = re.split(r"(?m)^## ", path.read_text(encoding="utf-8"))[1:]
    for chunk in chunks:
        lines = chunk.splitlines()
        title = lines[0].strip()
        meta = {}
        for line in lines[1:6]:
            match = re.match(r"^(id|target|tagline):\s*(.*)$", line)
            if match:
                meta[match.group(1)] = match.group(2).strip()
        steps, misleads, current = [], [], None
        in_block = False
        for line in lines:
            if line.startswith(":::"):
                in_block = not FENCE_CLOSE.match(line) if not in_block else False
                continue
            if in_block:
                continue
            if line.startswith("### "):
                heading = line[4:].lower()
                current = "steps" if "how to" in heading else ("misleads" if "mislead" in heading else None)
                continue
            if current == "steps" and re.match(r"^\s*\d+\.\s", line):
                steps.append(plain(re.sub(r"^\s*\d+\.\s*", "", line)))
            elif current == "misleads" and line.strip() and not line.startswith("<!--"):
                misleads.append(line.strip())
        sections = [s for s in (section_from_block(k, a, b) for k, a, _, _, b in blocks(lines)) if s]
        lessons.append({
            "id": meta.get("id", re.sub(r"\W+", "-", title.lower()).strip("-")),
            "title": title,
            "target": meta.get("target", ""),
            "tagline": plain(meta.get("tagline", "")),
            "steps": steps,
            "misleads": plain(" ".join(misleads)),
            "sections": sections,
        })
    return lessons


def export_tones():
    tones = {"ladders": [], "checked": None, "pairs": [], "melodies": []}
    path = CONTENT / "tones.md"
    if not path.exists():
        return tones
    group = None
    lines = path.read_text(encoding="utf-8").splitlines()
    headings = {}
    for number, line in enumerate(lines):
        if line.startswith("## "):
            group = line[3:].strip().lower()
        headings[number] = group
    for kind, arg, start, _, body in blocks(lines):
        section = section_from_block(kind, arg, body)
        if not section:
            continue
        heading = headings.get(start) or ""
        if "ladder" in heading:
            tones["ladders"].append(section)
        elif "checked" in heading:
            tones["checked"] = section
        elif "pair" in heading:
            tones["pairs"].append(section)
        else:
            tones["melodies"].append(section)
    return tones


def export_builder():
    path = CONTENT / "builder.md"
    items = []
    if not path.exists():
        return items
    lines = path.read_text(encoding="utf-8").splitlines()
    for index, line in enumerate(lines):
        if not line.lstrip().startswith("|") or "---" in line:
            continue
        cells = split_cells(line)
        if len(cells) < 4 or cells[2] not in SLOTS:
            continue
        info = {}
        if len(cells) > 4 and cells[4]:
            for pair in cells[4].split(";"):
                if "=" in pair:
                    key, value = pair.split("=", 1)
                    info[key.strip()] = value.strip()
        items.append({
            "id": "{}:{}".format(cells[2], cells[0]),
            "chinese": cells[1],
            "jyutping": cells[0],
            "slot": cells[2],
            "english": cells[3],
            "info": info,
        })
    return items


def export_book():
    if not MANUSCRIPT.exists():
        return None
    chapters = []
    current = None
    part = ""
    for path in sorted(MANUSCRIPT.glob("*.md")):
        lines = path.read_text(encoding="utf-8").splitlines()
        heading_at = {}
        h2, h3 = None, None
        for number, line in enumerate(lines):
            if line.startswith("## "):
                h2, h3 = line[3:].strip(), None
            elif line.startswith("### "):
                h3 = line[4:].strip()
            heading_at[number] = (h2, h3)

        def practice_line(number):
            h3_title = (heading_at.get(number, (None, None))[1] or "").lower()
            return h3_title.startswith(("practice", "answers", "exercise"))

        file_chapters = []
        for number, line in enumerate(lines):
            if line.startswith("# ") and line[2:].lower().startswith("part"):
                part = line[2:].strip()
            match = re.match(r"^## (?:Chapter (\d+)\.|Appendix ([A-Z])\.)\s*(.+)$", line)
            if match:
                if match.group(1):
                    chapter_number, title = int(match.group(1)), match.group(3).strip()
                else:
                    chapter_number = 100 + ord(match.group(2)) - ord("A") + 1
                    title = "Appendix {}. {}".format(match.group(2), match.group(3).strip())
                current = {
                    "number": chapter_number, "title": title,
                    "part": "Appendices" if chapter_number > 100 else part,
                    "outcomes": [], "takeaways": [], "missions": [], "checkpoints": [], "hums": [],
                    "sections": [], "cantodict": [], "_start": number, "_file": lines,
                }
                file_chapters.append(current)
        for index, chapter in enumerate(file_chapters):
            start = chapter.pop("_start")
            end = file_chapters[index + 1]["_start"] if index + 1 < len(file_chapters) else len(lines)
            chapter.pop("_file")
            body = lines[start:end]
            offset = start
            bucket = None
            for number, line in enumerate(body):
                if line.startswith("### "):
                    title = line[4:].lower()
                    bucket = "outcomes" if title.startswith("in this chapter") else (
                        "takeaways" if title.startswith("takeaways") else None)
                    continue
                if bucket and re.match(r"^\s*[-*]\s", line):
                    chapter[bucket].append(plain(re.sub(r"^\s*[-*]\s*", "", line)))
            for kind, arg, block_start, _, block_body in blocks(body):
                if practice_line(offset + block_start):
                    continue
                if kind in ("mission", "checkpoint"):
                    text = plain(" ".join(l.strip() for l in block_body if l.strip()))
                    if text:
                        chapter["missions" if kind == "mission" else "checkpoints"].append(
                            ("**{}** ".format(arg) if arg else "") + text)
                    continue
                if kind == "hum" and is_toned(arg):
                    chapter["hums"].append({"jyutping": arg.strip(),
                                            "text": plain(" ".join(l.strip() for l in block_body if l.strip()))})
                    continue
                if kind == "cantodict":
                    chapter["cantodict"] += [int(x) for x in re.findall(r"\d+", arg)]
                    continue
                section = section_from_block(kind, arg or (heading_at.get(offset + block_start, (None, ""))[1] or ""), block_body)
                if section:
                    chapter["sections"].append(section)
            chapter["sections"] += table_sections(
                body,
                lambda n: "Words: " + (heading_at.get(offset + n, (None, None))[1] or chapter["title"]),
                skip_line=lambda n: practice_line(offset + n),
            )
        chapters += file_chapters
    chapters.sort(key=lambda c: c["number"])
    return {"title": "Cantonese Out Loud", "generatedAt": source_stamp(list(MANUSCRIPT.glob("*.md"))), "chapters": chapters}


def export_cantodict():
    examples_path = REPO / "data" / "cantodict" / "examples.json"
    if not examples_path.exists():
        return None
    sys.path.insert(0, str(REPO))
    try:
        from cantodict.examples import sentence_jyutping
    except Exception as error:  # the personal pack is optional
        print("  personal pack skipped: cannot import cantodict.examples ({})".format(error))
        return None
    rows = json.loads(examples_path.read_text(encoding="utf-8"))
    out = []
    for row in rows:
        if row.get("level") not in (1, 2, 3):
            continue
        try:
            jyutping = sentence_jyutping(row)
        except Exception:
            continue
        han = len(re.findall(r"[\u3400-\u9fff]", row["chinese"]))
        if len(re.findall(r"[a-z]+[1-6]", jyutping)) != han:
            continue
        out.append({"id": row["id"], "chinese": row["chinese"], "jyutping": jyutping,
                    "english": row["english"], "note": row.get("note") or None, "level": row.get("level")})
    return {"examples": out}


def source_stamp(paths):
    """A stable fingerprint of the inputs, so unchanged content exports byte-identical JSON."""
    digest = hashlib.sha1()
    for path in sorted(paths):
        digest.update(path.name.encode("utf-8"))
        digest.update(path.read_bytes())
    return "src-" + digest.hexdigest()[:12]


def write(name, payload, check):
    if check:
        return
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="parse only, write nothing")
    parser.add_argument("--no-book", action="store_true")
    parser.add_argument("--no-personal", action="store_true")
    args = parser.parse_args()

    core = {
        "version": 1,
        "generatedAt": source_stamp(list(CONTENT.rglob("*.md"))),
        "decks": export_decks(),
        "sounds": export_sounds(),
        "tones": export_tones(),
        "builder": export_builder(),
    }
    problems = []
    for lesson in core["sounds"]:
        for section in lesson["sections"]:
            if section["kind"] == "pairs" and len(section["phrases"]) % 2:
                problems.append("odd pairs block in sound lesson {}".format(lesson["id"]))
    for ladder in core["tones"]["ladders"]:
        tones = [re.findall(r"[1-6]", p["jyutping"])[-1:] for p in ladder["phrases"]]
        if [t[0] if t else "" for t in tones] != list("123456"):
            problems.append("ladder {} is not tones 1-6 in order".format(ladder["title"]))
    if problems:
        print("\n".join("ERROR " + p for p in problems))
        return 1
    write("core.json", core, args.check)
    print("core.json: {} decks / {} phrases, {} sound lessons, {} ladders, {} builder words".format(
        len(core["decks"]), sum(len(s["phrases"]) for d in core["decks"] for s in d["sections"]),
        len(core["sounds"]), len(core["tones"]["ladders"]), len(core["builder"])))

    if not args.no_book:
        book = export_book()
        if book:
            write("book.json", book, args.check)
            print("book.json: {} chapters / {} phrases (personal, gitignored)".format(
                len(book["chapters"]), sum(len(s["phrases"]) for c in book["chapters"] for s in c["sections"])))
        else:
            print("book.json: no manuscript found, skipped")
    if not args.no_personal:
        pack = export_cantodict()
        if pack:
            write("cantodict-personal.json", pack, args.check)
            print("cantodict-personal.json: {} examples (personal, gitignored)".format(len(pack["examples"])))
        else:
            print("cantodict-personal.json: no local CantoDict cache, skipped")
    return 0


if __name__ == "__main__":
    sys.exit(main())
