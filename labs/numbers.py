#!/usr/bin/env python3
"""Numbers lab: say numbers, years, phone numbers, prices and times in Cantonese.

    python3 labs/numbers.py say 2026 [--as number|colloquial|year|phone|count CL]
    python3 labs/numbers.py price 38.5
    python3 labs/numbers.py time 15:15
    python3 labs/numbers.py quiz [--kind number|price|time] [--speak]
    python3 labs/numbers.py --buggy say 2        # planted-bug exercise, see labs/README.md

Output is always jyutping first, then characters.
"""

import argparse
import os
import random
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audio  # noqa: E402

LIMIT = 10 ** 12
DIGITS = [("零", "ling4"), ("一", "jat1"), ("二", "ji6"), ("三", "saam1"), ("四", "sei3"),
          ("五", "ng5"), ("六", "luk6"), ("七", "cat1"), ("八", "baat3"), ("九", "gau2")]
LING = DIGITS[0]
UNITS = {1: ("十", "sap6"), 2: ("百", "baak3"), 3: ("千", "cin1")}
GROUP_UNITS = {1: ("萬", "maan6"), 2: ("億", "jik1")}
LIANG = ("兩", "loeng5")
JAA = ("廿", "jaa6")
SAA = ("卅", "saa1 aa6")
AA = ("呀", "aa6")
NIN = ("年", "nin4")
MODES = ("number", "colloquial", "year", "phone", "count")

CLASSIFIERS = {
    "個": "go3", "件": "gin6", "張": "zoeng1", "隻": "zek3", "碗": "wun2", "杯": "bui1", "本": "bun2",
    "架": "gaa3", "條": "tiu4", "位": "wai2", "枝": "zi1", "部": "bou6", "次": "ci3", "蚊": "man1",
    "點": "dim2", "分": "fan1", "毫": "hou4", "仙": "sin1",
}


def _buggy():
    return os.environ.get("CANTO_NUMBERS_BUGGY") == "1"


def _use_liang():
    """Should a quantity of 2 before a measure word, or a leading 2 before 百/千/萬/億, be 兩 loeng5?"""
    return True


def _need_ling():
    """Should an internal run of zeros be spoken as one 零 ling4?"""
    return True


# ---------------------------------------------------------------- planted bugs (don't peek: see README)
# Selected with --buggy or CANTO_NUMBERS_BUGGY=1; the case study in labs/README.md walks through them.

def _buggy_use_liang():
    return False


def _buggy_need_ling():
    return False


def _liang():
    return (_buggy_use_liang if _buggy() else _use_liang)()


def _ling():
    return (_buggy_need_ling if _buggy() else _need_ling)()


# ---------------------------------------------------------------- core

def _digit(d):
    return DIGITS[d]


def _join(tokens):
    return "".join(zh for zh, _ in tokens), " ".join(jp for _, jp in tokens)


def _contraction(n):
    """Colloquial D×unit + E×unit/10 (110, 150, 1500, 12000, 250, 2500): drop the last unit and a leading 一."""
    digits = str(n)
    nonzero = [(len(digits) - 1 - i, int(ch)) for i, ch in enumerate(digits) if ch != "0"]
    if len(nonzero) != 2:
        return None
    (high, lead), (low, tail) = nonzero
    if high not in (2, 3, 4) or low != high - 1:
        return None
    unit = UNITS[high] if high < 4 else GROUP_UNITS[1]
    tokens = []
    if lead != 1:
        tokens.append(LIANG if lead == 2 and _liang() else _digit(lead))
    tokens += [unit, _digit(tail)]
    return tokens


def _integer_tokens(n, colloquial=False):
    if colloquial:
        short = _contraction(n)
        if short:
            return short
    digits = str(n)
    length = len(digits)
    at = {length - 1 - i: int(ch) for i, ch in enumerate(digits)}
    tokens, gap = [], False
    for pos in range(length - 1, -1, -1):
        d, u, g = at[pos], pos % 4, pos // 4
        if d == 0:
            gap = gap or bool(tokens)
            continue
        if gap and _ling():
            tokens.append(LING)
        gap = False
        higher = any(at.get(g * 4 + k, 0) for k in range(u + 1, 4))
        lower = any(at.get(g * 4 + k, 0) for k in range(u))
        ones = at.get(pos - 1, 0) if u == 1 else 0
        if u == 1:
            if colloquial and d == 2 and ones:
                tokens.append(JAA)
            elif colloquial and d == 3 and ones:
                tokens.append(SAA)
            elif colloquial and n < 100 and d >= 4 and ones:
                tokens += [_digit(d), AA]
            elif d == 1 and not tokens:
                tokens.append(UNITS[1])
            else:
                tokens += [_digit(d), UNITS[1]]
        elif u in (2, 3):
            two = d == 2 and not higher and _liang()
            tokens += [LIANG if two else _digit(d), UNITS[u]]
        else:
            two = d == 2 and g > 0 and not higher and _liang()
            tokens.append(LIANG if two else _digit(d))
        if g > 0 and not lower:
            tokens.append(GROUP_UNITS[g])
    return tokens


def classifier(cl):
    """Return (characters, jyutping) for a classifier given as characters or jyutping."""
    if cl in CLASSIFIERS:
        return cl, CLASSIFIERS[cl]
    for zh, jp in CLASSIFIERS.items():
        if cl.strip().lower() == jp:
            return zh, jp
    known = ", ".join(f"{zh} {jp}" for zh, jp in CLASSIFIERS.items())
    raise ValueError(f"unknown classifier {cl!r}; known: {known}")


def to_cantonese(n, mode="number", cl=None, colloquial=False):
    """Return (characters, jyutping) for 0 <= n < 10**12.

    modes: number (formal), colloquial, year, phone, count (needs cl; colloquial=True for 廿/百五 style).
    """
    if not isinstance(n, int) or isinstance(n, bool) or not 0 <= n < LIMIT:
        raise ValueError("n must be an integer with 0 <= n < 10**12")
    if mode in ("year", "phone"):
        tokens = [_digit(int(ch)) for ch in str(n)]
        return _join(tokens + [NIN] if mode == "year" else tokens)
    if mode == "count":
        if cl is None:
            raise ValueError("count mode needs a classifier, e.g. cl='個'")
        if n == 2 and _liang():
            tokens = [LIANG]
        else:
            tokens = [LING] if n == 0 else _integer_tokens(n, colloquial)
        return _join(tokens + [classifier(cl)])
    if mode not in ("number", "colloquial"):
        raise ValueError(f"unknown mode {mode!r}; choose from {', '.join(MODES)}")
    if n == 0:
        return _join([LING])
    return _join(_integer_tokens(n, mode == "colloquial"))


# ---------------------------------------------------------------- price

@dataclass
class Variant:
    label: str
    characters: str
    jyutping: str


def _amount(n, colloquial=False, cl=None):
    if cl:
        return to_cantonese(n, "count", cl, colloquial)
    return to_cantonese(n, "colloquial" if colloquial else "number")


def parse_price(text):
    """Price text like '38.5' or '$12.05' -> whole cents (int)."""
    match = re.fullmatch(r"\$?(\d{1,11})(?:\.(\d{1,2}))?", str(text).strip())
    if not match:
        raise ValueError(f"cannot read {text!r} as a price like 38.5 (at most two decimals)")
    cents = int(match.group(1)) * 100 + int((match.group(2) or "0").ljust(2, "0"))
    if cents <= 0:
        raise ValueError("price must be greater than zero")
    return cents


def format_price(cents):
    dollars, rest = divmod(cents, 100)
    return f"{dollars}.{rest:02d}".rstrip("0").rstrip(".") if rest else str(dollars)


def _split_price(cents):
    dollars, rest = divmod(cents, 100)
    dime, cent = divmod(rest, 10)
    return dollars, dime, cent


def price_variants(text):
    """Ways to say a price in Hong Kong dollars: 蚊 man1, 個 go3 for X.Y, 毫 hou4 and 仙 sin1 for small change."""
    cents = parse_price(text)
    dollars, dime, cent = _split_price(cents)
    out = []
    for colloquial in (False, True):
        label = "colloquial" if colloquial else "standard"
        if dollars and not dime and not cent:
            parts = [_amount(dollars, colloquial, "蚊")]
        elif dollars and not cent and dime == 5:
            parts = [_amount(dollars, colloquial), ("個", "go3"), ("半", "bun3")]
        elif dollars and not cent:
            parts = [_amount(dollars, colloquial), ("個", "go3"), to_cantonese(dime, "number")]
        else:
            parts = [_amount(dollars, colloquial, "蚊")] if dollars else []
            if dime:
                parts.append(_amount(dime, False, "毫"))
            if cent:
                parts.append(_amount(cent, False, "仙"))
        zh, jp = _join(parts)
        if all(v.characters != zh for v in out):
            out.append(Variant(label, zh, jp))
    return cents, out


def price_notes(cents):
    dollars, dime, cent = _split_price(cents)
    notes = []
    if dollars and dime and not cent:
        notes.append("X個Y: 個 go3 stands in for 蚊 man1 when a dime digit follows; 個半 = and a half")
    if not dollars:
        notes.append("under one dollar: 毫 hou4 (a dime); 仙 sin1 are cents, now rare in real prices")
    if dollars == 2 or (not dollars and dime == 2):
        notes.append("a quantity of 2 before a measure word is 兩 loeng5, not 二 ji6")
    return notes


# ---------------------------------------------------------------- time

PARTS_OF_DAY = [(0, 5, "凌晨", "ling4 san4", "early hours"), (5, 12, "朝早", "ziu1 zou2", "morning"),
                (12, 13, "中午", "zung1 ng5", "noon"), (13, 18, "下晝", "haa6 zau3", "afternoon"),
                (18, 24, "夜晚", "je6 maan5", "evening/night")]
FIVE_MINUTE_WORDS = {5: 1, 10: 2, 15: 3, 20: 4, 25: 5, 35: 7, 40: 8, 45: 9, 50: 10, 55: 11}


def part_of_day(hour):
    for low, high, zh, jp, en in PARTS_OF_DAY:
        if low <= hour < high:
            return zh, jp, en
    raise ValueError("hour must be 0-23")


def parse_time(text):
    match = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", text)
    if not match:
        raise ValueError(f"cannot read {text!r} as a 24-hour time like 15:15")
    hour, minute = int(match.group(1)), int(match.group(2))
    if hour > 23 or minute > 59:
        raise ValueError("time out of range (00:00-23:59)")
    return hour, minute


def time_variants(hour, minute):
    """Spoken (字 system when minutes are a multiple of 5) and formal X點Y分 readings."""
    pod_zh, pod_jp, _ = part_of_day(hour)
    hour_zh, hour_jp = to_cantonese(hour % 12 or 12, "count", "點")
    out = []

    def add(label, zh, jp):
        out.append(Variant(label, pod_zh + zh, f"{pod_jp} {jp}"))

    if minute == 0:
        add("spoken", hour_zh, hour_jp)
        add("formal", hour_zh + "正", hour_jp + " zing3")
        return out
    if minute == 30:
        add("spoken", hour_zh + "半", hour_jp + " bun3")
    elif minute in FIVE_MINUTE_WORDS:
        zh, jp = to_cantonese(FIVE_MINUTE_WORDS[minute], "number")
        add("spoken (字 system)", hour_zh + zh, f"{hour_jp} {jp}")
    if minute < 10:
        min_zh, min_jp = _join([LING, _digit(minute)])
    else:
        min_zh, min_jp = to_cantonese(minute, "number")
    add("formal" if out else "spoken = formal", hour_zh + min_zh + "分", f"{hour_jp} {min_jp} fan1")
    return out


def english_time(hour, minute):
    return f"{hour % 12 or 12}:{minute:02d} {'am' if hour < 12 else 'pm'} ({part_of_day(hour)[2]})"


# ---------------------------------------------------------------- quiz (testable core)

@dataclass
class Question:
    kind: str
    characters: str
    jyutping: str
    answer: object
    show: str


def make_question(kind="number", rng=None):
    rng = rng or random.Random()
    if kind == "number":
        size = rng.choice([2, 2, 3, 3, 4, 4, 5])
        n = rng.randint(10 ** (size - 1), 10 ** size - 1)
        zh, jp = to_cantonese(n, "colloquial")
        return Question("number", zh, jp, n, f"{n:,}")
    if kind == "price":
        cents = rng.randint(1, 250) * 100 + rng.choice([0, 0, 50, 20, 30, 80])
        variant = price_variants(format_price(cents))[1][-1]
        return Question("price", variant.characters, variant.jyutping, cents, f"${format_price(cents)}")
    if kind == "time":
        hour, minute = rng.randint(0, 23), rng.choice(range(0, 60, 5))
        variant = time_variants(hour, minute)[0]
        return Question("time", variant.characters, variant.jyutping, (hour, minute),
                        english_time(hour, minute))
    raise ValueError("kind must be number, price or time")


def check_answer(question, reply):
    text = (reply or "").strip().lower().replace(",", "").replace("$", "")
    try:
        if question.kind == "number":
            return int(text) == question.answer
        if question.kind == "price":
            return parse_price(text) == question.answer
    except ValueError:
        return False
    match = re.fullmatch(r"(\d{1,2})[:.](\d{2})\s*(am|pm)?", text)
    if not match:
        return False
    hour, minute, suffix = int(match.group(1)), int(match.group(2)), match.group(3)
    if suffix == "pm" and hour < 12:
        hour += 12
    elif suffix == "am" and hour == 12:
        hour = 0
    if suffix or hour > 12:
        return (hour, minute) == question.answer
    return minute == question.answer[1] and hour % 12 == question.answer[0] % 12


# ---------------------------------------------------------------- CLI

def show_variants(rows):
    """rows: (label, characters, jyutping); jyutping first, aligned."""
    width = max(len(jp) for _, _, jp in rows)
    for label, zh, jp in rows:
        print(f"  {jp:<{width}}   {zh}   [{label}]")


def cmd_say(args):
    mode = args.mode[0]
    try:
        n = int(args.n.replace(",", ""))
        if mode == "count":
            if len(args.mode) < 2:
                print("count needs a classifier: say 12 --as count 個   (or go3)")
                return 1
            variants = [("count", *to_cantonese(n, "count", args.mode[1]))]
        elif mode == "number":
            variants = [("number", *to_cantonese(n, "number"))]
            colloquial = to_cantonese(n, "colloquial")
            if colloquial != to_cantonese(n, "number"):
                variants.append(("colloquial", *colloquial))
        else:
            variants = [(mode, *to_cantonese(n, mode))]
    except ValueError as err:
        print(f"error: {err}")
        return 1
    print(f"{n}")
    show_variants(variants)
    if args.speak:
        audio.say(variants[-1][1])
    return 0


def cmd_price(args):
    try:
        cents, variants = price_variants(args.amount)
    except ValueError as err:
        print(f"error: {err}")
        return 1
    print(f"HK${format_price(cents)}")
    show_variants([(v.label, v.characters, v.jyutping) for v in variants])
    for note in price_notes(cents):
        print(f"  note: {note}")
    if args.speak:
        audio.say(variants[-1].characters)
    return 0


def cmd_time(args):
    try:
        hour, minute = parse_time(args.clock)
    except ValueError as err:
        print(f"error: {err}")
        return 1
    print(f"{hour:02d}:{minute:02d} = {english_time(hour, minute)}")
    variants = time_variants(hour, minute)
    show_variants([(v.label, v.characters, v.jyutping) for v in variants])
    if args.speak:
        audio.say(variants[0].characters)
    return 0


def cmd_quiz(args):
    if not audio.interactive(args.stdin):
        return 0
    speak = args.speak and audio.have_say()
    if args.speak and not speak:
        print("(no `say` here: showing jyutping instead)")
    hint = {"number": "type the number, e.g. 1500", "price": "type the price, e.g. 38.5",
            "time": "type the 24-hour time, e.g. 15:15 (or 3:15pm)"}[args.kind]
    print(f"{args.n} questions: {hint}. Enter 'q' to stop.\n")
    right = done = 0
    for i in range(1, args.n + 1):
        q = make_question(args.kind)
        if speak:
            audio.say(q.characters)
        else:
            print(f"  {q.jyutping}   {q.characters}")
        reply = audio.ask(f"[{i}/{args.n}] ? ")
        if reply is None or reply.strip().lower() == "q":
            break
        done += 1
        if check_answer(q, reply):
            right += 1
            print("  correct")
        else:
            print(f"  it was {q.show}   ({q.jyutping})")
    print(f"\nScore: {right}/{done}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--buggy", action="store_true", help="run the planted-bug variant (exercise)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("say", help="say a number")
    p.add_argument("n")
    p.add_argument("--as", dest="mode", nargs="+", default=["number"], metavar="MODE",
                   help="number | colloquial | year | phone | count CL")
    p.add_argument("--speak", action="store_true")
    p.set_defaults(func=cmd_say)
    p = sub.add_parser("price", help="say a price in HK dollars")
    p.add_argument("amount")
    p.add_argument("--speak", action="store_true")
    p.set_defaults(func=cmd_price)
    p = sub.add_parser("time", help="say a clock time (24-hour input)")
    p.add_argument("clock")
    p.add_argument("--speak", action="store_true")
    p.set_defaults(func=cmd_time)
    p = sub.add_parser("quiz", help="listen/read and type the number, price or time")
    p.add_argument("--kind", choices=["number", "price", "time"], default="number")
    p.add_argument("--n", type=int, default=10)
    p.add_argument("--speak", action="store_true")
    p.add_argument("--stdin", action="store_true")
    p.set_defaults(func=cmd_quiz)
    args = parser.parse_args(argv)
    if args.buggy:
        os.environ["CANTO_NUMBERS_BUGGY"] = "1"
        print("** BUGGY MODE: two planted bugs are active (see labs/README.md) **")
    if args.cmd == "say" and args.mode[0] not in MODES:
        parser.error(f"--as must be one of {', '.join(MODES)}")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
