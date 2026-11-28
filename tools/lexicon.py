"""Reading sources for validating jyutping: rime-cantonese, CantoDict, PyCantonese.

rime-cantonese dictionaries (CC BY 4.0) are downloaded to data/rime/ by
``python tools/lexicon.py --download``; the CantoDict cache is optional.
"""

import argparse
import json
import os
import pickle
import re
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RIME = ROOT / "data" / "rime"
CANTODICT = ROOT / "data" / "cantodict"
CACHE = ROOT / "data" / "lexicon.pickle"
RIME_FILES = ("jyut6ping3.chars.dict.yaml", "jyut6ping3.words.dict.yaml")
RIME_URL = "https://raw.githubusercontent.com/rime/rime-cantonese/main/{}"

SYLLABLE = re.compile(
    r"^(?:(b|p|m|f|d|t|n|l|g|k|ng|h|gw|kw|w|z|c|s|j)?"
    r"(aa|aai|aau|aam|aan|aang|aap|aat|aak|ai|au|am|an|ang|ap|at|ak|"
    r"e|ei|eu|em|en|eng|ep|et|ek|i|iu|im|in|ing|ip|it|ik|o|oi|ou|on|ong|ot|ok|"
    r"u|ui|un|ung|ut|uk|oe|oeng|oek|eoi|eon|eot|yu|yun|yut)|(m|ng))([1-6])$"
)

# Sentence-final particles and other function words whose tone shifts with
# mood; any of these readings is acceptable.
PARTICLES = {
    "呀": "aa1 aa2 aa3 aa4 aa5", "啊": "aa1 aa3 aa4 aa5", "吖": "aa1 aa4",
    "啦": "laa1 laa3 laa4", "喇": "laa3 laa1", "嘞": "laak3 lak3", "囉": "lo1 lo3 lo4",
    "咯": "lok3 lo3", "喎": "wo3 wo4 wo5", "㗎": "gaa3 gaa4 gaa2 gaa1", "嘅": "ge3 ge2 ge4",
    "咩": "me1 me3", "啩": "gwaa3", "咋": "zaa3 zaa4", "嘛": "maa3 maa1 maa4",
    "吓": "haa2 haa5 haa1", "呢": "ne1 le1 ni1", "啫": "ze1 zek1", "噃": "bo3",
    "咧": "le1 le4 le5", "囖": "lo1", "喳": "zaa1", "唧": "zek1", "嚱": "hei3",
    "嗱": "naa4", "哩": "li1", "啵": "bo3", "嘑": "fu4", "喺": "hai2", "噉": "gam2",
    "咁": "gam3 gam2", "嘢": "je5", "唔": "m4", "嗰": "go2", "嚟": "lai4 lei4",
}


def download():
    RIME.mkdir(parents=True, exist_ok=True)
    for name in RIME_FILES:
        with urllib.request.urlopen(RIME_URL.format(name), timeout=60) as response:
            (RIME / name).write_bytes(response.read())
        print("downloaded", name)


def _rime_entries(name):
    path = RIME / name
    if not path.exists():
        return
    body = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line == "...":
            body = True
            continue
        if not body or not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) >= 2:
            weight = parts[2].strip() if len(parts) > 2 else ""
            yield parts[0], parts[1].strip(), weight


def _cantodict_variants(reading):
    """CantoDict writes changed tones as 'joeng6*2'; accept both tones."""
    out = []
    for syllable in reading.split():
        match = re.match(r"^([a-z]+)([1-6])\*([1-6])$", syllable)
        out.append((match.group(1) + match.group(2), match.group(1) + match.group(3))
                   if match else (syllable,))
    return out


def build():
    chars = defaultdict(set)
    words = defaultdict(set)
    primary = {}
    for char, reading, weight in _rime_entries(RIME_FILES[0]):
        chars[char].add(reading)
        score = 1000.0 if not weight else float(weight.rstrip("%") or 0)
        if score > primary.get(char, ("", -1.0))[1]:
            primary[char] = (reading, score)
    for word, reading, _ in _rime_entries(RIME_FILES[1]):
        words[word].add(reading)
    sources = ["rime-cantonese"] if chars else []
    path = CANTODICT / "characters.json"
    if path.exists():
        for row in json.loads(path.read_text(encoding="utf-8")):
            for form in (row["char"], row.get("simplified")):
                if form:
                    chars[form].update(row["jyutping"])
        sources.append("CantoDict characters")
    path = CANTODICT / "words.json"
    if path.exists():
        for row in json.loads(path.read_text(encoding="utf-8")):
            variants = _cantodict_variants(row["jyutping"])
            if row["word"] and variants and len(variants) == len(row["word"]):
                words[row["word"]].add(" ".join(v[-1] for v in variants))
                words[row["word"]].add(" ".join(v[0] for v in variants))
        sources.append("CantoDict words")
    simplified, traditional = {}, set()
    path = CANTODICT / "characters.json"
    if path.exists():
        for row in json.loads(path.read_text(encoding="utf-8")):
            traditional.add(row["char"])
            if row.get("simplified") and row["simplified"] != row["char"]:
                simplified[row["simplified"]] = row["char"]
    lexicon = {
        "chars": {key: sorted(value) for key, value in chars.items()},
        "words": {key: sorted(value) for key, value in words.items()},
        "simplified": simplified,
        "traditional": sorted(traditional),
        "primary": {char: reading for char, (reading, _) in primary.items()},
        "sources": sources,
        "stamp": [p.stat().st_mtime for p in (RIME / RIME_FILES[0], CANTODICT / "characters.json",
                                               CANTODICT / "words.json") if p.exists()],
    }
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    temp = CACHE.with_suffix(f".{os.getpid()}.tmp")
    temp.write_bytes(pickle.dumps(lexicon))
    os.replace(temp, CACHE)
    return lexicon


def load():
    stamp = [p.stat().st_mtime for p in (RIME / RIME_FILES[0], CANTODICT / "characters.json",
                                          CANTODICT / "words.json") if p.exists()]
    if CACHE.exists():
        lexicon = pickle.loads(CACHE.read_bytes())
        if lexicon.get("stamp") == stamp:
            lexicon["traditional"] = set(lexicon["traditional"])
            return lexicon
    lexicon = build()
    lexicon["traditional"] = set(lexicon["traditional"])
    return lexicon


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--download", action="store_true")
    parser.add_argument("lookup", nargs="*", help="characters or words to look up")
    args = parser.parse_args()
    if args.download:
        download()
    lexicon = load()
    print("sources:", ", ".join(lexicon["sources"]),
          f"| {len(lexicon['chars'])} chars, {len(lexicon['words'])} words")
    for item in args.lookup:
        print(item, "->", lexicon["words"].get(item) or lexicon["chars"].get(item)
              or [lexicon["chars"].get(c) for c in item])
