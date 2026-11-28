#!/usr/bin/env python3
"""Spaced repetition (Leitner boxes) over TSV decks.

    python3 labs/drill.py                         # 10 due cards from the starter deck, recall mode
    python3 labs/drill.py --deck family --mode listen
    python3 labs/drill.py --mode tones --n 5      # hear the melody, type the tone numbers
    python3 labs/drill.py --mode dictation        # hear it, type the jyutping, get a per-syllable diff
    python3 labs/drill.py --list                  # decks and how many cards are due

Decks: labs/data/starter.tsv, dist/decks/*.tsv and ~/.canto-edu/family_log.tsv (name `family`).
Progress lives in ~/.canto-edu/progress.json (set CANTO_EDU_HOME to move it). Boxes 1-5 come back
after 0, 1, 3, 7 and 21 days; a miss sends the card back to box 1.
"""
import argparse
import csv
import datetime
import json
import random
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audio  # noqa: E402
import jyutping  # noqa: E402
import tones  # noqa: E402

REPO_DIR = audio.LABS_DIR.parent
INTERVALS = {1: 0, 2: 1, 3: 3, 4: 7, 5: 21}
MODES = ("recall", "listen", "tones", "dictation")
ASPIRATION_PAIRS = {frozenset(p) for p in (("z", "c"), ("d", "t"), ("b", "p"), ("g", "k"), ("gw", "kw"))}


@dataclass
class Card:
    jyutping: str
    characters: str
    english: str
    tags: str = ""
    deck: str = ""

    @property
    def id(self):
        return f"{self.jyutping}|{self.characters}"

    def syllables(self):
        try:
            return jyutping.parse(self.jyutping)
        except ValueError:
            return None


# ---------------------------------------------------------------- decks

def deck_paths():
    paths = {"starter": audio.DATA_DIR / "starter.tsv"}
    for path in sorted((REPO_DIR / "dist" / "decks").glob("*.tsv")):
        paths[path.stem] = path
    paths["family"] = audio.state_dir() / "family_log.tsv"
    return paths


def load_deck(path, name=None):
    """Read a deck TSV. Accepts drill decks (jyutping/characters/english/tags) and the family log."""
    path = Path(path)
    cards = []
    if not path.exists():
        return cards
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle, delimiter="\t"):
            jp = (row.get("jyutping") or "").strip()
            zh = (row.get("characters") or row.get("chars") or "").strip()
            en = (row.get("english") or row.get("meaning") or "").strip()
            if jp and zh and en:
                cards.append(Card(jp, zh, en, (row.get("tags") or "").strip(), name or path.stem))
    return cards


def resolve_deck(name):
    paths = deck_paths()
    if name in paths:
        return load_deck(paths[name], name)
    path = Path(name)
    if path.exists():
        return load_deck(path)
    raise SystemExit(f"no deck {name!r}; known decks: {', '.join(paths)}")


# ---------------------------------------------------------------- progress

@dataclass
class Progress:
    cards: dict = field(default_factory=dict)
    path: Path = None

    @classmethod
    def load(cls, path=None):
        path = Path(path) if path else audio.state_dir() / "progress.json"
        data = {}
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8")).get("cards", {})
            except (ValueError, OSError):
                print(f"(could not read {path}; starting fresh)")
        return cls(data, path)

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({"version": 1, "cards": self.cards}, ensure_ascii=False, indent=1) + "\n",
                             encoding="utf-8")

    def box(self, card):
        return self.cards.get(card.id, {}).get("box", 1)

    def is_due(self, card, today):
        entry = self.cards.get(card.id)
        return entry is None or entry["due"] <= today.isoformat()

    def record(self, card, correct, today):
        entry = self.cards.setdefault(card.id, {"box": 1, "seen": 0, "right": 0})
        entry["box"] = min(entry["box"] + 1, 5) if correct else 1
        entry["seen"] += 1
        entry["right"] += bool(correct)
        entry["due"] = (today + datetime.timedelta(days=INTERVALS[entry["box"]])).isoformat()

    def due_cards(self, cards, today, n, rng):
        """Due cards, lowest box first (new cards count as box 1), shuffled within a box."""
        due = [c for c in cards if self.is_due(c, today)]
        rng.shuffle(due)
        due.sort(key=self.box)
        return due[:n]

    def box_counts(self, cards):
        counts = Counter(self.box(c) for c in cards)
        return [counts.get(b, 0) for b in range(1, 6)]


# ---------------------------------------------------------------- dictation diff

def tone_name(tone):
    return {1: "high level", 2: "high rising", 3: "mid level", 4: "low falling", 5: "low rising", 6: "low level"}[tone]


def describe_difference(expected, typed):
    parts = []
    if expected.initial != typed.initial:
        note = " (aspiration: puff of air vs none)" if frozenset((expected.initial, typed.initial)) in ASPIRATION_PAIRS else ""
        parts.append(f"initial {expected.initial or '-'}≠{typed.initial or '-'}{note}")
    if expected.final != typed.final:
        parts.append(f"final {expected.final}≠{typed.final}")
    if expected.tone != typed.tone:
        parts.append(f"tone {expected.tone}≠{typed.tone} ({tone_name(expected.tone)} vs {tone_name(typed.tone)})")
    return "; ".join(parts)


def diff_syllables(expected_text, typed_text):
    """(all_correct, [message per wrong syllable]) comparing typed jyutping with the expected one."""
    expected = jyutping.parse(expected_text)
    try:
        typed = jyutping.parse(typed_text)
    except ValueError as err:
        return False, [f"couldn't read your answer as jyutping: {err}"]
    messages = []
    if len(typed) != len(expected):
        messages.append(f"you wrote {len(typed)} syllables; the answer has {len(expected)}")
    for want, got in zip(expected, typed):
        if want != got:
            messages.append(f"{want} vs {got}: {describe_difference(want, got)}")
    return not messages, messages


# ---------------------------------------------------------------- one card per mode

def _hear(card, speak, play_melody):
    if speak:
        speak(card.characters)
        return True
    return bool(play_melody and play_melody(card))


def ask_card(card, mode, ask, show, speak=None, play_melody=None):
    """Run one card; returns True/False, or None when input ended. Audio hooks are None without audio."""
    if mode == "recall":
        show(f"\n  {card.english}")
        if ask("  say it, then press Enter to reveal ") is None:
            return None
        show(f"  {card.jyutping}   {card.characters}")
        if speak:
            speak(card.characters)
        reply = ask("  right? [y/n] ")
        return None if reply is None else reply.strip().lower().startswith("y")
    if mode == "listen":
        show("\n  Listen and work out the meaning.")
        if not _hear(card, speak, None):
            show(f"  (no audio here) {card.characters}")
        if ask("  press Enter to reveal ") is None:
            return None
        show(f"  {card.english}   {card.jyutping}   {card.characters}")
        reply = ask("  did you get it? [y/n] ")
        return None if reply is None else reply.strip().lower().startswith("y")
    syllables = card.syllables()
    if mode == "tones":
        show(f"\n  {card.characters}   ({card.english})")
        if not _hear(card, None, play_melody):
            show("  (no audio here: recall how it sounds)")
        reply = ask(f"  tone numbers ({len(syllables)} syllables)? ")
        if reply is None:
            return None
        said = tones.parse_answer(reply, len(syllables))
        want = tuple(s.tone for s in syllables)
        if said == want:
            show("  correct")
            return True
        show(f"  not quite: {' '.join(map(str, want))}   {card.jyutping}")
        return False
    # dictation
    show("\n  Dictation: type the jyutping.")
    if not _hear(card, speak, None):
        show(f"  (no audio here) {card.english}")
    reply = ask("  jyutping? ")
    if reply is None:
        return None
    ok, messages = diff_syllables(card.jyutping, reply)
    show("  correct" if ok else f"  answer: {card.jyutping}")
    for message in messages:
        show(f"    {message}")
    return ok


def run_session(cards, mode, progress, today, ask, show=print, speak=None, play_melody=None):
    """Drill the given cards; updates progress. Returns (right, asked)."""
    right = asked = 0
    for number, card in enumerate(cards, 1):
        show(f"[{number}/{len(cards)}] box {progress.box(card)}")
        ok = ask_card(card, mode, ask, show, speak, play_melody)
        if ok is None:
            break
        progress.record(card, ok, today)
        asked += 1
        right += bool(ok)
    return right, asked


# ---------------------------------------------------------------- CLI

def cmd_list(progress, today):
    for name, path in deck_paths().items():
        cards = load_deck(path, name)
        if not cards and name != "starter":
            continue
        due = sum(progress.is_due(c, today) for c in cards)
        boxes = progress.box_counts(cards)
        print(f"{name:<24} {len(cards):>4} cards, {due:>4} due   boxes 1-5: {boxes}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--deck", default="starter", help="deck name (starter, family, a dist/decks name) or a .tsv path")
    parser.add_argument("--mode", choices=MODES, default="recall")
    parser.add_argument("--n", type=int, default=10, help="cards per session")
    parser.add_argument("--no-audio", action="store_true")
    parser.add_argument("--stdin", action="store_true", help="read answers from piped stdin")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--list", action="store_true", help="list decks and due counts")
    args = parser.parse_args(argv)
    today = datetime.date.today()
    progress = Progress.load()
    if args.list:
        return cmd_list(progress, today)
    cards = resolve_deck(args.deck)
    if args.mode in ("tones", "dictation"):
        cards = [c for c in cards if c.syllables()]
    if not cards:
        print(f"deck {args.deck!r} has no usable cards" +
              (" (add some with: python3 labs/family_log.py add)" if args.deck == "family" else ""))
        return 1
    if not audio.interactive(args.stdin):
        return 2
    chosen = progress.due_cards(cards, today, args.n, random.Random(args.seed))
    if not chosen:
        print("Nothing is due. Come back tomorrow, or try another deck/--mode.")
        return 0
    speak = audio.say if not args.no_audio and audio.have_say() else None

    def play_melody(card):
        if args.no_audio or not audio.have_afplay():
            return False
        samples = tones.synth_sequence(tones.items_from_text(card.jyutping))
        return audio.play_samples(tones.write_wav, samples)

    melody = play_melody if not args.no_audio and audio.have_afplay() else None
    right, asked = run_session(chosen, args.mode, progress, today, audio.ask, print, speak, melody)
    progress.save()
    print(f"\n{right}/{asked} right. Boxes 1-5 in this deck: {progress.box_counts(cards)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
