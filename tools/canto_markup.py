"""Shared parsing for the book's Cantonese markup.

Inline:   {食咗飯未|sik6 zo2 faan6 mei6}  or  {食咗飯未|sik6 zo2 faan6 mei6|Eaten yet?}
Examples: ::: ex [title]            one example per line: 中文 | jyutping | English
Dialogue: ::: dialogue <title>      one line per turn:   Speaker: 中文 | jyutping | English
Callouts: ::: tip|remember|trap|engineer|music|family|say|mission|checkpoint|lab
CantoDict excerpts (personal build only):  ::: cantodict 63 1570
Tables:   any Markdown table whose header has "Cantonese" and "Jyutping" columns.
"""

import re
from dataclasses import dataclass

HAN = r"\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002ffff"
HAN_CHAR = re.compile(f"[{HAN}]")
INLINE = re.compile(r"\{([^{}|\n]*[" + HAN + r"][^{}|\n]*)\|([^{}|\n]+?)(?:\|([^{}\n]+))?\}")
FENCE_OPEN = re.compile(r"^:::\s*([a-z]+)\b\s*(.*?)\s*$")
FENCE_CLOSE = re.compile(r"^:::\s*$")
CALLOUTS = {
    "tip": ("💡", "Tip"),
    "remember": ("📌", "Remember"),
    "trap": ("⚠️", "Trap"),
    "engineer": ("🛠️", "Engineer's note"),
    "music": ("🎵", "Musician's note"),
    "family": ("🏠", "At the family table"),
    "say": ("🗣️", "Say it out loud"),
    "mission": ("🎯", "Family mission"),
    "checkpoint": ("🍲", "Sunday Dinner checkpoint"),
    "lab": ("🧪", "Lab"),
}
DATA_BLOCKS = {"ex", "dialogue", "cantodict"}


@dataclass
class Pair:
    line: int
    chinese: str
    jyutping: str
    english: str
    kind: str
    speaker: str = ""


def split_example_line(text):
    """Split ``中文 | jyutping | English`` (English may itself contain '|')."""
    parts = [part.strip() for part in text.split("|")]
    if len(parts) < 2:
        return None
    return parts[0], parts[1], " | ".join(parts[2:]).strip()


def split_dialogue_line(text):
    match = re.match(r"^\s*([^:：|]{1,40})[:：]\s*(.+)$", text)
    if not match:
        return None
    pieces = split_example_line(match.group(2))
    if not pieces:
        return None
    return (match.group(1).strip(), *pieces)


def split_cells(row):
    """Split a Markdown table row on pipes that are not inside {漢字|jyutping} markup."""
    cells, current, depth = [], [], 0
    for char in row.strip().strip("|"):
        if char == "{":
            depth += 1
        elif char == "}":
            depth = max(0, depth - 1)
        if char == "|" and depth == 0:
            cells.append("".join(current).strip())
            current = []
        else:
            current.append(char)
    cells.append("".join(current).strip())
    return cells


def table_rows(lines, start):
    """Yield (line_no, cells) for a Markdown table beginning at ``start``."""
    index = start
    while index < len(lines) and lines[index].lstrip().startswith("|"):
        yield index, split_cells(lines[index])
        index += 1


def iter_blocks(lines):
    """Yield (kind, arg, start_line, body_lines) for ::: blocks; nested blocks unsupported."""
    index = 0
    while index < len(lines):
        match = FENCE_OPEN.match(lines[index])
        if match:
            kind, arg = match.group(1), match.group(2)
            body = []
            start = index
            index += 1
            while index < len(lines) and not FENCE_CLOSE.match(lines[index]):
                body.append((index, lines[index]))
                index += 1
            yield kind, arg, start, body
        index += 1


def code_fence_mask(lines):
    """True for lines inside ``` fences (lab code), which are never parsed as Cantonese."""
    mask, inside = [], False
    for line in lines:
        if line.lstrip().startswith("```"):
            mask.append(True)
            inside = not inside
            continue
        mask.append(inside)
    return mask


def iter_pairs(text):
    """Every (Chinese, jyutping) pairing in a manuscript file."""
    lines = text.splitlines()
    masked = code_fence_mask(lines)
    in_block = [False] * len(lines)
    for kind, arg, start, body in iter_blocks(lines):
        for number, _ in body:
            in_block[number] = kind in DATA_BLOCKS
        in_block[start] = True
        if kind == "ex":
            for number, line in body:
                if line.strip():
                    pieces = split_example_line(line)
                    if pieces:
                        yield Pair(number + 1, *pieces, kind="ex")
                    else:
                        yield Pair(number + 1, line.strip(), "", "", kind="ex-malformed")
        elif kind == "dialogue":
            for number, line in body:
                if line.strip():
                    pieces = split_dialogue_line(line)
                    if pieces:
                        speaker, chinese, jyut, english = pieces
                        yield Pair(number + 1, chinese, jyut, english, "dialogue", speaker)
                    else:
                        yield Pair(number + 1, line.strip(), "", "", kind="dialogue-malformed")
    index = 0
    while index < len(lines):
        line = lines[index]
        if masked[index] or in_block[index]:
            index += 1
            continue
        if line.lstrip().startswith("|") and index + 1 < len(lines) and re.match(
            r"^\s*\|?\s*:?-{3,}", lines[index + 1]
        ):
            header = [cell.lower() for cell in split_cells(line)]
            rows = list(table_rows(lines, index))
            if "cantonese" in header and "jyutping" in header:
                c_col, j_col = header.index("cantonese"), header.index("jyutping")
                m_col = next((i for i, h in enumerate(header) if h in ("meaning", "english")), None)
                for number, cells in rows[2:]:
                    if len(cells) > max(c_col, j_col):
                        chinese = visible_text(cells[c_col])
                        english = cells[m_col] if m_col is not None and m_col < len(cells) else ""
                        yield Pair(number + 1, chinese, cells[j_col].strip("*_ "), english, "table")
            for number, cells in rows:
                for match in INLINE.finditer(lines[number]):
                    yield Pair(number + 1, match.group(1), match.group(2), match.group(3) or "", "inline")
            index += len(rows)
            continue
        for match in INLINE.finditer(line):
            yield Pair(index + 1, match.group(1), match.group(2), match.group(3) or "", "inline")
        index += 1


def visible_text(cell):
    """Table cells may wrap the Chinese in ** or links; keep the visible text."""
    cell = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cell)
    return cell.strip("*_ ").strip()


def unmarked_chinese(text):
    """Lines where Chinese appears in prose without {漢字|jyutping} markup."""
    lines = text.splitlines()
    masked = code_fence_mask(lines)
    skip = [False] * len(lines)
    for kind, _, start, body in iter_blocks(lines):
        if kind in DATA_BLOCKS:
            skip[start] = True
            for number, _ in body:
                skip[number] = True
    index = 0
    while index < len(lines):
        line = lines[index]
        if masked[index] or skip[index]:
            index += 1
            continue
        if line.lstrip().startswith("|") and index + 1 < len(lines) and re.match(
            r"^\s*\|?\s*:?-{3,}", lines[index + 1]
        ):
            header = [cell.lower() for cell in split_cells(line)]
            chinese_column = header.index("cantonese") if "cantonese" in header else None
            rows = list(table_rows(lines, index))
            for number, cells in rows[2:]:
                for column, cell in enumerate(cells):
                    visible = re.sub(r"`[^`]*`", "", INLINE.sub("", cell))
                    if column != chinese_column and HAN_CHAR.search(visible):
                        yield number + 1, cell.strip()
            index += len(rows)
            continue
        rest = re.sub(r"`[^`]*`", "", re.sub(r"<!--.*?-->", "", INLINE.sub("", line)))
        if HAN_CHAR.search(rest):
            yield index + 1, rest.strip()[:80]
        index += 1
