#!/usr/bin/env python3
"""Tone lab: see the six tones on a staff, hear them as hums, ladder drills and an ear-training quiz.

    python3 labs/tones.py staff "do1 ze6"
    python3 labs/tones.py hum "do1 ze6" -o dojeh.wav [--play]
    python3 labs/tones.py ladder -o ladder.wav [--syllable si|fu|ji|fan]
    python3 labs/tones.py quiz [--n 10] [--pairs] [--speak] [--no-audio]
"""

import argparse
import math
import random
import re
import struct
import sys
import wave
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audio  # noqa: E402
import jyutping  # noqa: E402

SAMPLE_RATE = 22050
GAP = 0.060
LEVEL_SEMITONES = {1: 0, 2: 2, 3: 4, 4: 5, 5: 7}
ROW_NAMES = {5: "sol", 4: "fa", 3: "mi", 2: "re", 1: "do"}
HARMONICS = (1.0, 0.5, 0.28, 0.14)
NOTE_OFFSETS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
DEFAULT_KEY = "A2"

# (tone, characters, jyutping, English); every reading checked against the repo's validator.
LADDERS = {
    "si": [(1, "詩", "si1", "poem"), (2, "史", "si2", "history"), (3, "試", "si3", "to try"),
           (4, "時", "si4", "time"), (5, "市", "si5", "city; market"), (6, "事", "si6", "matter; affair")],
    "fu": [(1, "夫", "fu1", "husband"), (2, "苦", "fu2", "bitter"), (3, "富", "fu3", "rich"),
           (4, "扶", "fu4", "to support"), (5, "婦", "fu5", "woman; wife"), (6, "父", "fu6", "father")],
    "ji": [(1, "衣", "ji1", "clothes"), (2, "椅", "ji2", "chair"), (3, "意", "ji3", "meaning"),
           (4, "兒", "ji4", "child"), (5, "耳", "ji5", "ear"), (6, "二", "ji6", "two")],
    "fan": [(1, "分", "fan1", "to divide"), (2, "粉", "fan2", "powder"), (3, "訓", "fan3", "to sleep"),
            (4, "焚", "fan4", "to burn"), (5, "憤", "fan5", "anger"), (6, "份", "fan6", "portion; share")],
}


def parse_key(text):
    """Frequency in Hz for the pitch of 'do': a note name like A2 / C#3 / Bb2, or a number of Hz."""
    text = str(text).strip()
    try:
        hz = float(text)
    except ValueError:
        hz = None
    if hz is not None:
        if hz <= 0:
            raise ValueError("key must be a positive frequency")
        return hz
    match = re.fullmatch(r"([A-Ga-g])([#b]?)(-?\d)", text)
    if not match:
        raise ValueError(f"cannot read key {text!r}: use a note like A2 or C#3, or a frequency in Hz")
    letter, accidental, octave = match.group(1).upper(), match.group(2), int(match.group(3))
    midi = 12 * (octave + 1) + NOTE_OFFSETS[letter] + {"#": 1, "b": -1, "": 0}[accidental]
    return 440.0 * 2 ** ((midi - 69) / 12)


def contour_hz(levels, key_hz=110.0, range_scale=1.0):
    """Frequencies (Hz) of each level of a contour, e.g. tone 2 = levels [3, 5]."""
    return [key_hz * 2 ** (LEVEL_SEMITONES[level] * range_scale / 12) for level in levels]


def synth_syllable(levels, seconds, key_hz=110.0, range_scale=1.0, sample_rate=SAMPLE_RATE):
    """Samples (floats -1..1) of one hummed syllable: a glide, linear in semitones, over `levels`."""
    count = max(1, int(seconds * sample_rate))
    semis = [LEVEL_SEMITONES[level] * range_scale for level in levels]
    attack, release = min(0.02, seconds / 4), min(0.04, seconds / 3)
    phase, out = 0.0, []
    norm = sum(HARMONICS)
    for i in range(count):
        t = i / sample_rate
        frac = i / max(1, count - 1)
        semi = semis[0] if len(semis) == 1 else semis[0] + (semis[-1] - semis[0]) * frac
        freq = key_hz * 2 ** (semi / 12)
        phase += 2 * math.pi * freq / sample_rate
        value = sum(a * math.sin((k + 1) * phase) for k, a in enumerate(HARMONICS)) / norm
        env = max(0.0, min(1.0, t / attack, (seconds - t) / release))
        out.append(0.6 * value * env)
    return out


def synth_sequence(items, key_hz=110.0, range_scale=1.0, tempo=80, sample_rate=SAMPLE_RATE):
    """items: list of (levels, checked). One syllable per beat; checked syllables get half a beat."""
    beat = 60.0 / tempo
    samples = []
    for levels, checked in items:
        slot = beat / 2 if checked else beat
        samples.extend(synth_syllable(levels, max(0.05, slot - GAP), key_hz, range_scale, sample_rate))
        samples.extend([0.0] * int(GAP * sample_rate))
    return samples


def write_wav(path, samples, sample_rate=SAMPLE_RATE):
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(b"".join(struct.pack("<h", int(max(-1.0, min(1.0, s)) * 32767)) for s in samples))


def items_from_text(text):
    return [(s.levels, s.checked) for s in jyutping.parse(text)]


# ---------------------------------------------------------------- staff

def segment(levels, width):
    """{row: text} for one syllable drawn `width` columns wide."""
    if len(levels) == 1 or levels[0] == levels[-1]:
        return {levels[0]: "━" * width}
    start, end = levels[0], levels[-1]
    step = 1 if end > start else -1
    rows = list(range(start, end + step, step))
    glyph = "╱" if end > start else "╲"
    base, extra = divmod(width, len(rows))
    out, used = {}, 0
    for index, row in enumerate(rows):
        size = base + (1 if index < extra else 0)
        out[row] = " " * used + glyph * size
        used += size
    return out


def draw_staff(syllables, max_width=60):
    """ASCII staff for parsed Syllables; wraps at max_width columns."""
    prefix = 7
    columns = []
    for syl in syllables:
        width = 4 if syl.checked else 6
        label = str(syl)
        solf = jyutping.solfege(syl.tone, syl.checked)
        col = max(width, len(label), audio.display_width(solf)) + 1
        columns.append((segment(syl.levels, width), col, label, solf))
    groups, chunk, used = [], [], prefix
    for column in columns:
        if chunk and used + column[1] > max_width:
            groups.append(chunk)
            chunk, used = [], prefix
        chunk.append(column)
        used += column[1]
    if chunk:
        groups.append(chunk)
    out = []
    for group in groups:
        for row in (5, 4, 3, 2, 1):
            cells = "".join(cell.get(row, "").ljust(col) for cell, col, _, _ in group)
            out.append(f"{ROW_NAMES[row]:<3} {row} │{cells}".rstrip())
        out.append("      └" + "─" * sum(col for _, col, _, _ in group))
        out.append("       " + "".join(label.ljust(col) for _, col, label, _ in group).rstrip())
        out.append("       " + "".join(solf.ljust(col) for _, col, _, solf in group).rstrip())
        out.append("")
    return "\n".join(out).rstrip()


# ---------------------------------------------------------------- quiz (testable core)

@dataclass
class Question:
    kind: str
    tones: tuple
    word: tuple = None


def make_questions(n, kind="hum", rng=None, syllable=None):
    """kind: hum (one tone), pairs (two hums), word (spoken ladder word), visual (contour drawing)."""
    rng = rng or random.Random()
    questions = []
    for _ in range(n):
        if kind == "pairs":
            questions.append(Question("pairs", (rng.randint(1, 6), rng.randint(1, 6))))
        elif kind == "word":
            name = syllable or rng.choice(sorted(LADDERS))
            tone, zh, jp, en = rng.choice(LADDERS[name])
            questions.append(Question("word", (tone,), (zh, jp, en)))
        else:
            questions.append(Question(kind, (rng.randint(1, 6),)))
    return questions


def parse_answer(text, count):
    """Digits 1-6 from the reply ('3', '3 5', '35'); None if it does not hold exactly `count` tones."""
    digits = re.findall(r"[1-6]", text or "")
    return tuple(int(d) for d in digits) if len(digits) == count else None


def grade(question, reply):
    answer = parse_answer(reply, len(question.tones))
    return answer == question.tones, answer


def format_summary(results):
    """results: list of (Question, answer tuple or None, correct)."""
    total = len(results)
    right = sum(1 for _, _, ok in results if ok)
    lines = [f"Score: {right}/{total}" + (f" ({100 * right // total}%)" if total else "")]
    confusions = Counter()
    for question, answer, ok in results:
        if not ok and answer:
            for expected, said in zip(question.tones, answer):
                if expected != said:
                    confusions[(expected, said)] += 1
    if confusions:
        lines.append("Mix-ups (heard -> you said): " + ", ".join(
            f"{a}->{b} x{c}" for (a, b), c in confusions.most_common(5)))
        lines.append("Re-run `ladder` on the tones you mix up, then quiz again.")
    elif total and right == total:
        lines.append("Clean sheet. Try --pairs or --speak for a harder round.")
    return "\n".join(lines)


def run_quiz(questions, present, ask, show=print):
    """Core loop: present(question), ask(prompt) -> reply or None (end of input). Returns results list."""
    results = []
    for number, question in enumerate(questions, 1):
        present(question)
        plural = "s" if len(question.tones) > 1 else ""
        reply = ask(f"[{number}/{len(questions)}] tone number{plural} (q to quit)? ")
        if reply is None or reply.strip().lower() in ("q", "quit"):
            break
        ok, answer = grade(question, reply)
        results.append((question, answer, ok))
        shown = " ".join(str(t) for t in question.tones)
        extra = f"  {question.word[1]} {question.word[0]} ({question.word[2]})" if question.word else ""
        show(("  correct" if ok else f"  not quite: it was {shown}") + extra)
    return results


def visual_text(question):
    """A contour picture for the --no-audio quiz: draw the tone(s) and ask for the number."""
    pieces = []
    for tone in question.tones:
        art = draw_staff([jyutping.parse_syllable(f"si{tone}")]).splitlines()
        pieces.append("\n".join(art[:5]))
    return "\n\n".join(pieces)


# ---------------------------------------------------------------- CLI

def audio_args(args):
    return parse_key(args.key), args.range, args.tempo


def cmd_staff(args):
    try:
        syllables = jyutping.parse(" ".join(args.text))
    except ValueError as err:
        print(f"error: {err}")
        return 1
    print(draw_staff(syllables))
    return 0


def emit(args, items, label):
    key_hz, range_scale, tempo = audio_args(args)
    samples = synth_sequence(items, key_hz, range_scale, tempo)
    if args.output:
        write_wav(args.output, samples)
        print(f"wrote {args.output} ({len(samples) / SAMPLE_RATE:.1f} s) {label}".rstrip())
    if args.play or not args.output:
        audio.play_samples(write_wav, samples)
    return 0


def cmd_hum(args):
    try:
        items = items_from_text(" ".join(args.text))
    except ValueError as err:
        print(f"error: {err}")
        return 1
    return emit(args, items, "")


def cmd_ladder(args):
    ladder = LADDERS[args.syllable]
    print(f"Tone ladder on '{args.syllable}': each tone twice, 1 to 6.\n")
    print(audio.table([(jp, zh, f"tone {tone}", en) for tone, zh, jp, en in ladder],
                      ("jyutping", "characters", "tone", "meaning")))
    items = []
    for tone, *_ in ladder:
        items += [(jyutping.levels(tone), False)] * 2
    print()
    return emit(args, items, "(tones 1-6, twice each)")


def cmd_quiz(args):
    if not audio.interactive(args.stdin):
        return 0
    kind = "word" if args.speak else "pairs" if args.pairs else "hum"
    visual = args.no_audio
    key_hz, range_scale, tempo = audio_args(args)
    if kind == "word" and not audio.have_say():
        print("(no `say` here: falling back to contour pictures)")
        visual, kind = True, "hum"
    if not visual and kind != "word" and not audio.have_afplay():
        print("(no `afplay` here: falling back to contour pictures)")
        visual = True
    if visual and kind == "hum":
        kind = "visual"
    questions = make_questions(args.n, kind, syllable=args.syllable)
    print("Name the tone number(s) (1-6). Tone 1 high level, 2 high rising, 3 mid level, "
          "4 low falling, 5 low rising, 6 low level.\n")

    def present(question):
        if visual:
            print(visual_text(question))
        elif question.kind == "word":
            audio.say(question.word[0])
        else:
            for tone in question.tones:
                samples = synth_sequence([(jyutping.levels(tone), False)], key_hz, range_scale, tempo)
                audio.play_samples(write_wav, samples)

    results = run_quiz(questions, present, audio.ask)
    print()
    print(format_summary(results))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--key", default=DEFAULT_KEY, help="pitch of 'do' as a note or Hz (default A2 = 110 Hz)")
    parser.add_argument("--range", type=float, default=1.0, help="scale the pitch range (default 1.0)")
    parser.add_argument("--tempo", type=float, default=80, help="beats per minute, one syllable per beat")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--key", default=argparse.SUPPRESS)
    common.add_argument("--range", type=float, default=argparse.SUPPRESS)
    common.add_argument("--tempo", type=float, default=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("staff", parents=[common], help="ASCII staff")
    p.add_argument("text", nargs="+")
    p.set_defaults(func=cmd_staff)

    p = sub.add_parser("hum", parents=[common], help="hum the tone melody")
    p.add_argument("text", nargs="+")
    p.add_argument("-o", "--output")
    p.add_argument("--play", action="store_true")
    p.set_defaults(func=cmd_hum)

    p = sub.add_parser("ladder", parents=[common], help="tones 1-6 on one syllable")
    p.add_argument("-o", "--output")
    p.add_argument("--play", action="store_true")
    p.add_argument("--syllable", default="si", choices=sorted(LADDERS))
    p.set_defaults(func=cmd_ladder)

    p = sub.add_parser("quiz", parents=[common], help="ear training")
    p.add_argument("--n", type=int, default=10)
    p.add_argument("--pairs", action="store_true", help="two hums per question")
    p.add_argument("--speak", action="store_true", help="speak ladder words with say -v Sinji")
    p.add_argument("--no-audio", action="store_true", help="show contours instead of playing sound")
    p.add_argument("--syllable", choices=sorted(LADDERS), help="restrict --speak to one ladder")
    p.add_argument("--stdin", action="store_true", help="read answers from a pipe")
    p.set_defaults(func=cmd_quiz)

    args = parser.parse_args(argv)
    try:
        parse_key(args.key)
    except ValueError as err:
        parser.error(str(err))
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
