#!/usr/bin/env python3
"""Jyutping lab: parse syllables, convert to Yale, and guess jyutping from informal spelling.

    python3 labs/jyutping.py parse "sik6 zo2 faan6 mei6"
    python3 labs/jyutping.py yale "ngo5 dei6"
    python3 labs/jyutping.py guess "dor jeh"
"""

import argparse
import itertools
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audio  # noqa: E402

INITIALS = ["b", "p", "m", "f", "d", "t", "n", "l", "g", "k", "ng", "h", "gw", "kw", "w", "z", "c", "s", "j"]
FINALS = (
    "aa aai aau aam aan aang aap aat aak ai au am an ang ap at ak "
    "e ei eu em en eng ep et ek i iu im in ing ip it ik o oi ou on ong ot ok "
    "u ui un ung ut uk oe oeng oek eoi eon eot yu yun yut"
).split()
SYLLABIC = ["m", "ng"]
NUCLEI = {"aa", "a", "e", "i", "o", "u", "oe", "eo", "yu"}
CODAS = ["ng", "m", "n", "p", "t", "k", "i", "u"]

TONE_NAMES = {1: "high level", 2: "high rising", 3: "mid level", 4: "low falling", 5: "low rising",
              6: "low level"}
CHAO = {1: "55", 2: "35", 3: "33", 4: "21", 5: "23", 6: "22"}
CHAO_CHECKED = {1: "5", 3: "3", 6: "2"}
SOLFEGE = {1: "do", 2: "re", 3: "mi", 4: "fa", 5: "sol"}

SYLLABLE_RE = re.compile(r"[A-Za-z]+[1-6]")


@dataclass(frozen=True)
class Syllable:
    initial: str
    final: str
    nucleus: str
    coda: str
    tone: int
    checked: bool

    @property
    def base(self):
        return self.initial + self.final

    def __str__(self):
        return f"{self.base}{self.tone}"

    @property
    def levels(self):
        return levels(self.tone, self.checked)

    @property
    def contour(self):
        return (CHAO_CHECKED if self.checked else CHAO)[self.tone]


def levels(tone, checked=False):
    """Chao tone levels (1-5) as a list: tone 2 -> [3, 5]; checked tone 1 -> [5]."""
    return [int(ch) for ch in (CHAO_CHECKED if checked else CHAO)[tone]]


def solfege(tone, checked=False):
    """Movable-do solfège of the contour: tone 2 -> 'mi→sol', tone 4 -> 're→do', tone 1 -> 'sol'."""
    names = [SOLFEGE[level] for level in levels(tone, checked)]
    return names[0] if len(set(names)) == 1 else "→".join(names)


def split_base(base):
    """Split a toneless syllable into (initial, final), or None if it is not in the inventory."""
    if base in SYLLABIC:
        return "", base
    for initial in sorted(INITIALS, key=len, reverse=True):
        if base.startswith(initial) and base[len(initial):] in FINALS:
            return initial, base[len(initial):]
    if base in FINALS:
        return "", base
    return None


def valid_base(base):
    return split_base(base) is not None


def split_final(final):
    """Split a final into (nucleus, coda): aai -> (aa, i), eoi -> (eo, i), oeng -> (oe, ng)."""
    if final in SYLLABIC:
        return final, ""
    for coda in CODAS:
        if final.endswith(coda) and final[: -len(coda)] in NUCLEI:
            return final[: -len(coda)], coda
    return final, ""


def parse_syllable(text):
    """Parse one jyutping syllable with a tone digit; ValueError if it is not valid LSHK jyutping."""
    match = re.fullmatch(r"([a-z]+)([1-6])", str(text).strip().lower())
    if not match:
        raise ValueError(f"{text!r}: expected letters followed by a tone digit 1-6, like 'sik6'")
    base, tone = match.group(1), int(match.group(2))
    parts = split_base(base)
    if parts is None:
        raise ValueError(f"{text!r}: {base!r} is not a valid jyutping syllable")
    initial, final = parts
    nucleus, coda = split_final(final)
    checked = coda in ("p", "t", "k")
    if checked and tone in (2, 4, 5):
        raise ValueError(f"{text!r}: syllables ending in -p/-t/-k only carry tones 1, 3 and 6")
    return Syllable(initial, final, nucleus, coda, tone, checked)


def parse(text):
    """Parse a phrase into Syllables, ignoring punctuation (commas, ?, !, quotes...)."""
    out = []
    for token in re.split(r"[^A-Za-z0-9]+", text):
        if token:
            out.append(parse_syllable(token))
    return out


# ---------------------------------------------------------------- pronunciation notes

INITIAL_NOTES = {
    "z": 'z = unaspirated "ts"/"dz": no puff of air (some speakers say it like a soft "j")',
    "c": 'c = aspirated "ts/ch": a clear puff of air (hold a hand in front of your mouth)',
    "ng": 'ng- = the "ng" of "singer" at the START of a syllable',
    "j": 'j = English "y" as in "yes"',
    "gw": 'gw- = g + w, as in "Gwen" (unaspirated)',
    "kw": 'kw- = "qu" in "queen" with a puff of air',
    "b": 'b = unaspirated: between English "b" and "p", no puff',
    "d": 'd = unaspirated: between English "d" and "t", no puff',
    "g": 'g = unaspirated: between English "g" and "k", no puff',
    "p": "p = aspirated: a strong English-style puff",
    "t": "t = aspirated: a strong English-style puff",
    "k": "k = aspirated: a strong English-style puff",
    "n": "n- and l- are often swapped in casual speech (nei5 ~ lei5)",
    "l": "l- and n- are often swapped in casual speech (lei5 ~ nei5)",
}
FINAL_NOTES = {
    "aa": 'aa = LONG "ah" as in "father"',
    "aai": 'aai = long "aa" + "ee", like "eye" held longer',
    "aau": 'aau = long "aa" + "oo", like "ow" held longer',
    "ai": 'ai = SHORT "a" (like "u" in "cup") then "i"',
    "au": 'au = SHORT "a" (like "u" in "cup") then "u"',
    "e": 'e = "e" as in "bed", not English "ee"',
    "ei": 'ei = "ay" as in "day"',
    "i": 'i = "ee" as in "see"',
    "o": 'o = "aw" as in "law", rounder than English "oh"',
    "ou": 'ou = "oh" as in "go"',
    "u": 'u = "oo" as in "food"',
    "oe": "oe = rounded front vowel: say 'e' with rounded lips (German ö, French eu)",
    "eoi": "eoi = short rounded ö gliding to 'ee'",
    "eon": "eon = short rounded ö then n",
    "eot": "eot = short rounded ö then unreleased t",
    "yu": "yu = say 'ee' with rounded lips (German ü, French u)",
    "m": "syllabic m = a hummed 'mmm' with no vowel",
    "ng": "syllabic ng = a hummed 'ng' (as in 'sing') with no vowel",
}


def notes_for(syl):
    """Plain-English pronunciation tips for an English speaker."""
    notes = []
    if syl.initial in INITIAL_NOTES:
        notes.append(INITIAL_NOTES[syl.initial])
    final = syl.final
    if final in FINAL_NOTES:
        notes.append(FINAL_NOTES[final])
    elif syl.nucleus in ("a",):
        notes.append('a = SHORT "a" (like "u" in "cup"); long aa is a different sound')
    elif syl.nucleus == "aa":
        notes.append('aa = LONG "ah" as in "father"')
    elif syl.nucleus == "oe":
        notes.append(FINAL_NOTES["oe"])
    elif syl.nucleus == "eo":
        notes.append("eo = short rounded ö (German ö)")
    elif syl.nucleus == "yu":
        notes.append(FINAL_NOTES["yu"])
    if syl.coda == "ng" and syl.final not in SYLLABIC:
        notes.append('-ng = the "ng" of "sing"')
    if syl.checked:
        notes.append(f"-{syl.coda} is unreleased: stop the sound, no puff; short clipped tone")
    return notes


# ---------------------------------------------------------------- Yale

YALE_INITIAL = {"z": "j", "c": "ch", "j": "y"}
YALE_FINAL = {"aa": "a", "oe": "eu", "oeng": "eung", "oek": "euk", "eoi": "eui", "eon": "eun",
              "eot": "eut"}
YALE_MARKS = {1: "\u0304", 2: "\u0301", 4: "\u0300", 5: "\u0301"}


def yale_parts(syl):
    initial = YALE_INITIAL.get(syl.initial, syl.initial)
    final = YALE_FINAL.get(syl.final, syl.final)
    if syl.initial == "j" and final.startswith("yu"):
        initial = ""
    return initial, final


def syllable_to_yale(syl, numbers=False):
    initial, final = yale_parts(syl)
    if numbers:
        return f"{initial}{final}{syl.tone}"
    if syl.final in SYLLABIC:
        vowel_at, last_vowel = 0, len(final) - 1
    else:
        vowels = [i for i, ch in enumerate(final) if ch in "aeiou"]
        vowel_at, last_vowel = vowels[0], vowels[-1]
    mark = YALE_MARKS.get(syl.tone, "")
    marked = final[: vowel_at + 1] + mark + final[vowel_at + 1:]
    if syl.tone >= 4:
        position = last_vowel + 1 + len(mark)
        marked = marked[:position] + "h" + marked[position:]
    return unicodedata.normalize("NFC", initial + marked)


def to_yale(text, numbers=False):
    """Convert jyutping to Cantonese Yale (diacritics + h for low tones, or digits with numbers=True)."""
    return SYLLABLE_RE.sub(lambda m: syllable_to_yale(parse_syllable(m.group()), numbers), text)


# ---------------------------------------------------------------- guessing informal spellings

# (regex, replacement, cost): applied anywhere the regex matches; costs add up along a path.
GUESS_RULES = [
    (r"^ch", "c", 0.5), (r"^ch", "z", 1.0), (r"^j", "z", 0.5), (r"^y", "j", 0.3),
    (r"^sh", "s", 0.3), (r"^x", "s", 0.5), (r"^ts", "c", 0.5), (r"^ts", "z", 1.0),
    (r"^tz", "z", 0.5), (r"^dz", "z", 0.3), (r"^kh", "k", 0.3), (r"^ph", "p", 0.3),
    (r"^th", "t", 0.3), (r"^qu", "kw", 0.5), (r"^n", "l", 1.0), (r"^l", "n", 1.0),
    (r"oo", "u", 0.5), (r"oo", "ou", 1.0), (r"ee", "i", 0.5), (r"ii", "i", 0.3),
    (r"or", "o", 0.5), (r"aw", "o", 1.0), (r"ow", "ou", 1.0), (r"ow", "au", 1.0),
    (r"ah$", "aa", 0.4), (r"ar", "aa", 0.5), (r"er$", "e", 0.7), (r"er", "oe", 1.0),
    (r"ur", "oe", 1.0), (r"(?<=[aeiou])h$", "", 0.4), (r"(?<=[aeiou])h(?=[mnptk])", "", 0.4),
    (r"ay", "ei", 0.6), (r"ay", "ai", 0.9), (r"ey", "ei", 0.3), (r"oy", "oi", 0.3),
    (r"uy", "ui", 0.5), (r"ui", "eoi", 1.0), (r"eui", "eoi", 0.3), (r"ue", "yu", 1.0),
    (r"eu(?!ng)", "yu", 1.2), (r"eu", "oe", 0.8), (r"eu", "eoi", 1.2), (r"eun", "eon", 0.3),
    (r"(?<!a)a(?!a)", "aa", 0.5), (r"aa", "a", 0.5), (r"([a-z])\1", r"\1", 0.5),
    (r"u(?=[mnpt]$)", "a", 1.0), (r"o$", "ou", 0.8), (r"ck$", "k", 0.3),
    (r"ung", "ong", 1.2), (r"ong", "ung", 1.2),
]
MAX_GUESS_DEPTH = 4
MAX_GUESS_COST = 3.0

_attested = None


def attested_syllables():
    """Toneless syllables attested in the reading sources (data/syllables.txt), if available."""
    global _attested
    if _attested is None:
        path = audio.DATA_DIR / "syllables.txt"
        names = set()
        if path.exists():
            names = {ln.strip() for ln in path.read_text(encoding="utf-8").splitlines()
                     if ln.strip() and not ln.startswith("#")}
        _attested = {n for n in names if valid_base(n)}
    return _attested


def normalise_informal(token):
    token = re.sub(r"[0-9]", "", token.lower())
    token = re.sub(r"[^a-z]", "", token)
    return token


def guess_syllable(token, limit=8):
    """Ranked toneless jyutping candidates for one informally spelled syllable: [(syllable, cost)]."""
    start = normalise_informal(token)
    if not start:
        return []
    best = {start: 0.0}
    frontier = {start: 0.0}
    for _ in range(MAX_GUESS_DEPTH):
        nxt = {}
        for word, cost in frontier.items():
            for pattern, repl, step in GUESS_RULES:
                for match in re.finditer(pattern, word):
                    new = word[: match.start()] + match.expand(repl) + word[match.end():]
                    total = cost + step
                    if new and total <= MAX_GUESS_COST and total < best.get(new, 99):
                        best[new] = total
                        nxt[new] = total
        frontier = nxt
        if not frontier:
            break
    known = attested_syllables()
    pool = [(w, c) for w, c in best.items() if w in known] or \
           [(w, c) for w, c in best.items() if valid_base(w)]
    pool.sort(key=lambda item: (item[1], item[0]))
    return pool[:limit]


@dataclass
class VocabEntry:
    jyutping: str
    characters: str
    english: str

    @property
    def key(self):
        return tuple(re.sub(r"[1-6]", "", s) for s in self.jyutping.split())


_vocab = None


def load_vocab(path=None):
    global _vocab
    if path is None and _vocab is not None:
        return _vocab
    path = Path(path) if path else audio.DATA_DIR / "starter.tsv"
    entries = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines()[1:]:
            cols = line.split("\t")
            if len(cols) >= 3 and cols[0].strip():
                entries.append(VocabEntry(cols[0].strip(), cols[1].strip(), cols[2].strip()))
    if path == audio.DATA_DIR / "starter.tsv":
        _vocab = entries
    return entries


@dataclass
class Match:
    start: int
    end: int
    entry: VocabEntry
    cost: float


@dataclass
class Guess:
    tokens: list
    candidates: list
    matches: list


def guess(informal, limit=8, vocab=None):
    """Guess jyutping for informal romanisation ('dor jeh') and match it against the starter vocabulary."""
    tokens = [t for t in re.split(r"[\s,;/\-]+", informal.strip()) if t]
    candidates = [guess_syllable(t, limit) for t in tokens]
    lookup = [dict(c) for c in candidates]
    matches = []
    for entry in (vocab if vocab is not None else load_vocab()):
        size = len(entry.key)
        for start in range(len(tokens) - size + 1):
            costs = [lookup[start + i].get(syl) for i, syl in enumerate(entry.key)]
            if all(c is not None for c in costs):
                matches.append(Match(start, start + size, entry, sum(costs)))
    matches.sort(key=lambda m: (-(m.end - m.start), m.cost, m.entry.jyutping))
    return Guess(tokens, candidates, matches)


# ---------------------------------------------------------------- CLI

def cmd_parse(args):
    text = " ".join(args.text)
    try:
        syllables = parse(text)
    except ValueError as err:
        print(f"error: {err}")
        return 1
    rows, tips = [], []
    for syl in syllables:
        contour = syl.contour + (" short" if syl.checked else "")
        rows.append((str(syl), syl.initial or "(none)", syl.final, f"{syl.tone} {TONE_NAMES[syl.tone]}",
                     contour, solfege(syl.tone, syl.checked)))
        tips.append(notes_for(syl))
    header = ("syllable", "initial", "final", "tone", "contour", "solfège")
    lines = audio.table(rows, header).splitlines()
    print(lines[0])
    print(lines[1])
    for line, tip in zip(lines[2:], tips):
        print(line)
        for note in tip:
            print(f"      - {note}")
    return 0


def cmd_yale(args):
    text = " ".join(args.text)
    try:
        print(f"Jyutping:       {text}")
        print(f"Yale:           {to_yale(text)}")
        print(f"Yale (numbers): {to_yale(text, numbers=True)}")
    except ValueError as err:
        print(f"error: {err}")
        return 1
    return 0


def cmd_guess(args):
    result = guess(" ".join(args.text))
    if not result.tokens:
        print("Give an informal spelling such as: guess \"dor jeh\"")
        return 1
    for token, cands in zip(result.tokens, result.candidates):
        shown = "  ".join(f"{s}" for s, _ in cands[:6]) or "(no candidates)"
        print(f"{token:<10} -> {shown}")
    if result.matches:
        whole = [m for m in result.matches if m.end - m.start == len(result.tokens)]
        chosen = whole[:3] if whole else result.matches[:5]
        print()
        for m in chosen:
            span = " ".join(result.tokens[m.start:m.end])
            print(f"probably {m.entry.characters} {m.entry.jyutping} ({m.entry.english})   [{span}]")
    else:
        print("\nNo match in the starter vocabulary: say the candidates aloud and ask someone, "
              "or look the word up in a dictionary.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    for name, func, help_text in (("parse", cmd_parse, "initial/final/tone table with notes"),
                                  ("yale", cmd_yale, "jyutping to Yale"),
                                  ("guess", cmd_guess, "informal spelling to jyutping")):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("text", nargs="+")
        p.set_defaults(func=func)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
