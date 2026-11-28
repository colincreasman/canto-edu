"""Load cached CantoDict example sentences and derive a sentence-level reading.

CantoDict lists readings per token; a character with several readings is
disambiguated with PyCantonese's segmenter, else its first CantoDict reading.
"""

import json
import re
from functools import lru_cache

from . import DATA

PUNCT = {"，": ",", "。": ".", "？": "?", "！": "!", "、": ",", "：": ":", "；": ";",
         "「": "\u201c", "」": "\u201d", "（": "(", "）": ")", "…": "...", "～": "~"}


@lru_cache(maxsize=1)
def examples():
    path = DATA / "examples.json"
    if not path.exists():
        return {}
    return {row["id"]: row for row in json.loads(path.read_text(encoding="utf-8"))}


def _resolve(reading):
    """'joeng6*2' -> 'joeng2' (the tone actually spoken)."""
    reading = re.sub(r"([a-z]+[1-6](?:\*[1-6])?)(?:/[a-z]*[1-6](?:\*[1-6])?)+", r"\1", reading)
    return re.sub(r"([a-z]+)[1-6]\*([1-6])", r"\1\2", reading)


def _lexicon():
    from tools.lexicon import PARTICLES, load
    return load(), PARTICLES


def _word_choice(lexicon, han, index, candidates):
    """Reading for han[index] implied by the longest dictionary word covering it."""
    best = None
    for size in range(min(5, len(han)), 1, -1):
        for start in range(max(0, index - size + 1), min(index, len(han) - size) + 1):
            word = han[start:start + size]
            for reading in lexicon["words"].get(word, ()):
                parts = reading.split()
                if len(parts) == size and parts[index - start] in candidates:
                    best = parts[index - start]
                    return best
    return best


# Colloquial readings CantoDict lists second (its first is the literary one).
COLLOQUIAL = {"返": "faan1", "嚟": "lai4", "啲": "di1", "嘢": "je5", "使": "sai2", "坐": "co5"}
OVERRIDES = DATA / "reading_overrides.tsv"


@lru_cache(maxsize=1)
def overrides():
    """Hand-checked readings: '<id>\t<jyutping>' lines in a gitignored file."""
    if not OVERRIDES.exists():
        return {}
    rows = (line.split("\t", 1) for line in OVERRIDES.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#"))
    return {int(key): value.strip() for key, value in rows}


def _context_rule(char, han, index, candidates):
    nxt = han[index + 1] if index + 1 < len(han) else ""
    if char == "呢" and "ne1" in candidates | {"ne1"}:
        return "ni1" if nxt and nxt in "個隻啲間本張件度排條部架位次種樣" else "ne1"
    if char in COLLOQUIAL and COLLOQUIAL[char] in candidates:
        return COLLOQUIAL[char]
    return None


def sentence_jyutping(example):
    if example["id"] in overrides():
        return overrides()[example["id"]]
    lexicon, particles = _lexicon()
    han_positions = [i for i, ch in enumerate(example["chinese"]) if re.match(r"[\u3400-\u9fff]", ch)]
    han = "".join(example["chinese"][i] for i in han_positions)
    out, han_index = [], 0
    for token in example["tokens"]:
        text = token["text"]
        if token["kind"] == "text":
            for char in text:
                if char in PUNCT:
                    out.append(PUNCT[char])
                elif re.match(r"[A-Za-z0-9]", char):
                    out.append(char)
                elif re.match(r"[\u3400-\u9fff]", char):
                    out.append(lexicon["primary"].get(char, "?"))
                    han_index += 1
            continue
        readings = _resolve(token.get("jyutping", "")).split()
        if token["kind"] == "word" and len(readings) == len(text):
            out.extend(readings)
            han_index += len(text)
            continue
        for offset, char in enumerate(text):
            candidates = readings if len(text) == 1 else lexicon["chars"].get(char, [])
            rule = _context_rule(char, han, han_index + offset, set(candidates or ()))
            if rule:
                out.append(rule)
            elif len(candidates) == 1:
                out.append(candidates[0])
            elif char in particles and candidates:
                out.append(candidates[0])
            else:
                choice = _word_choice(lexicon, han, han_index + offset, set(candidates or ()))
                primary = lexicon["primary"].get(char)
                out.append(choice or (primary if primary in (candidates or [primary]) else None)
                           or (candidates[0] if candidates else "?"))
        han_index += len(text)
    line = " ".join(out)
    return re.sub(r" ([,.?!:;)\u201d])", r"\1", line).replace("( ", "(")


def search(pattern, levels=(1, 2, 3), limit=20, audio_only=False):
    regex = re.compile(pattern)
    hits = []
    for row in examples().values():
        if row.get("level") not in levels or (audio_only and not row.get("audio")):
            continue
        if regex.search(row["chinese"]) or regex.search(row["english"]):
            hits.append(row)
    hits.sort(key=lambda row: (not row.get("audio"), row["level"] or 9, len(row["chinese"])))
    return hits[:limit]


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Search cached CantoDict example sentences")
    parser.add_argument("pattern", help="regex over the Chinese or the English")
    parser.add_argument("--levels", default="1,2,3")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--audio", action="store_true", help="only sentences with native audio")
    args = parser.parse_args()
    levels = tuple(int(x) for x in args.levels.split(","))
    for row in search(args.pattern, levels, args.limit, args.audio):
        mark = " (native audio)" if row.get("audio") else ""
        print(f"[{row['id']}] L{row['level']}{mark}  {row['chinese']}")
        print(f"        {sentence_jyutping(row)}")
        print(f"        {row['english']}" + (f"  [note: {row['note']}]" if row["note"] else ""))
