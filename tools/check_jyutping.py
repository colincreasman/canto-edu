#!/usr/bin/env python3
"""Check every Chinese/jyutping pairing in the manuscript.

    .venv/bin/python tools/check_jyutping.py books/cantonese-out-loud/chapters/*.md

Errors (exit 1): malformed jyutping, syllable/character count mismatch,
characters outside the Basic Multilingual Plane, a reading that no source
knows for that character.
Warnings: a changed tone (e.g. 女 neoi2) or particle-style reading that should
be intentional, unknown characters, simplified forms, Mandarin-only words.

Silence a deliberate reading with an HTML comment anywhere in the same file:
    <!-- allow: 女=neoi2, 你=lei5 -->
"""

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from canto_markup import HAN_CHAR, iter_pairs, unmarked_chinese  # noqa: E402
from lexicon import PARTICLES, SYLLABLE, load  # noqa: E402

ALLOW = re.compile(r"<!--\s*allow:\s*(.*?)-->", re.S)
WRITTEN_ONLY = {
    "是": "係", "的": "嘅", "他": "佢", "她": "佢", "們": "哋", "不": "唔", "沒有": "冇",
    "沒": "冇", "在": "喺", "看": "睇", "說": "講", "這": "呢", "那": "嗰", "哪": "邊",
    "什麼": "乜嘢", "東西": "嘢", "現在": "而家", "很": "好", "了": "咗/喇",
}
WRITTEN_OK = (
    "不過", "是但", "的士", "的確", "實在", "存在", "自在", "現在", "不如", "不嬲", "看護",
    "東西南北", "了解", "了不起", "好在", "不得了", "不停", "不同", "不錯", "目的",
    "東西方", "在意", "那麼", "說明", "看法", "看病", "沒收", "不斷", "不准", "不論", "利是",
)


def tokens(jyutping):
    """Split a jyutping line into syllables, dropping punctuation."""
    cleaned = re.sub(r"[,.;:!?\"“”‘’()（）\[\]…—–\-/·、，。！？：；]", " ", jyutping)
    return [token for token in cleaned.split() if token]


# Single characters that are spoken as two syllables (contracted tens).
MULTI_SYLLABLE = {"卅": ("saa1", "aa6"), "卌": ("sei3", "aa6")}


def slots(chinese):
    """Han characters and embedded Latin words (code-mixing) in order."""
    return re.findall(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0002ffff]|[A-Za-z][A-Za-z']*",
                      chinese)


def merge_multi(chinese_slots, syllables):
    """Fold 'saa1 aa6' into one syllable slot when the character is 卅."""
    merged, index = [], 0
    for slot in chinese_slots:
        reading = MULTI_SYLLABLE.get(slot)
        if reading and tuple(s.lower() for s in syllables[index:index + 2]) == reading:
            merged.append("+".join(reading))
            index += 2
        elif index < len(syllables):
            merged.append(syllables[index])
            index += 1
    return merged + syllables[index:]


def word_readings(lexicon, chinese_slots, index):
    """Readings implied by any dictionary word covering position ``index``."""
    found = set()
    han = "".join(chinese_slots)
    for start in range(max(0, index - 5), index + 1):
        for end in range(index + 1, min(len(chinese_slots), start + 7) + 1):
            word = "".join(chinese_slots[start:end])
            if len(word) < 2 or word not in lexicon["words"]:
                continue
            for reading in lexicon["words"][word]:
                parts = reading.split()
                if len(parts) == end - start:
                    found.add(parts[index - start])
    return found, han


def check_file(path, lexicon, strict_written):
    text = path.read_text(encoding="utf-8")
    allowed = {}
    for block in ALLOW.findall(text):
        for item in block.split(","):
            if "=" in item:
                key, value = (part.strip() for part in item.split("=", 1))
                allowed.setdefault(key, set()).update(value.split("/"))
    errors, warnings, count = [], [], 0
    for pair in iter_pairs(text):
        where = f"{path.name}:{pair.line}"
        if pair.kind.endswith("malformed"):
            errors.append(f"{where}: malformed {pair.kind.split('-')[0]} line: {pair.chinese!r}")
            continue
        if not HAN_CHAR.search(pair.chinese):
            continue
        count += 1
        if any(ord(ch) > 0xFFFF for ch in pair.chinese):
            errors.append(f"{where}: non-BMP character in {pair.chinese!r} (PDF font cannot draw it)")
        chinese_slots = slots(pair.chinese)
        syllables = merge_multi(chinese_slots, tokens(pair.jyutping))
        if len(chinese_slots) != len(syllables):
            errors.append(
                f"{where}: {len(chinese_slots)} characters vs {len(syllables)} syllables: "
                f"{pair.chinese!r} | {pair.jyutping!r}"
            )
            continue
        for index, (slot, syllable) in enumerate(zip(chinese_slots, syllables)):
            if re.match(r"[A-Za-z]", slot):
                if slot.lower() != syllable.lower():
                    errors.append(f"{where}: Latin word {slot!r} should repeat verbatim, got {syllable!r}")
                continue
            syllable = syllable.lower()
            if "+".join(MULTI_SYLLABLE.get(slot, ())) == syllable:
                continue
            if not SYLLABLE.match(syllable):
                errors.append(f"{where}: invalid jyutping syllable {syllable!r} for {slot} in {pair.chinese!r}")
                continue
            if syllable in allowed.get(slot, ()):
                continue
            readings = set(lexicon["chars"].get(slot, ()))
            if slot in PARTICLES:
                readings.update(PARTICLES[slot].split())
            if syllable in readings:
                continue
            from_words, _ = word_readings(lexicon, chinese_slots, index)
            if syllable in from_words:
                continue
            if not readings:
                warnings.append(f"{where}: no dictionary reading for {slot} (you wrote {syllable})")
                continue
            base = {re.sub(r"\d$", "", r) for r in readings}
            stem = syllable[:-1]
            if stem in base and syllable[-1] in "12":
                warnings.append(
                    f"{where}: {slot}={syllable} looks like a changed tone (dictionary: "
                    f"{', '.join(sorted(readings))}); add <!-- allow: {slot}={syllable} --> if intended"
                )
            else:
                errors.append(
                    f"{where}: {slot}={syllable} not a known reading (dictionary: "
                    f"{', '.join(sorted(readings))}) in {pair.chinese!r}"
                )
        for char in set(pair.chinese):
            if char in lexicon["simplified"] and char not in lexicon["traditional"]:
                warnings.append(
                    f"{where}: {char} is a simplified form (traditional {lexicon['simplified'][char]})"
                )
        if strict_written and pair.kind in ("ex", "dialogue"):
            for written, spoken in WRITTEN_ONLY.items():
                if written in pair.chinese and not any(ok in pair.chinese for ok in WRITTEN_OK):
                    warnings.append(
                        f"{where}: {written!r} is written/Mandarin style; spoken Cantonese uses {spoken} "
                        f"in {pair.chinese!r}"
                    )
    for number, snippet in unmarked_chinese(text):
        warnings.append(f"{path.name}:{number}: Chinese without jyutping markup "
                        f"(use {{漢字|jyutping|gloss}}): {snippet}")
    return count, errors, warnings


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+", type=Path)
    parser.add_argument("--no-written-check", action="store_true")
    parser.add_argument("--quiet", action="store_true", help="only print the summary and errors")
    args = parser.parse_args()
    lexicon = load()
    total_pairs = total_errors = total_warnings = 0
    for path in args.files:
        count, errors, warnings = check_file(path, lexicon, not args.no_written_check)
        total_pairs += count
        total_errors += len(errors)
        total_warnings += len(warnings)
        for line in errors:
            print("ERROR  ", line)
        if not args.quiet:
            for line in warnings:
                print("warning", line)
    print(f"checked {total_pairs} pairs in {len(args.files)} files: "
          f"{total_errors} errors, {total_warnings} warnings "
          f"(sources: {', '.join(lexicon['sources'])})")
    return 1 if total_errors else 0


if __name__ == "__main__":
    sys.exit(main())
