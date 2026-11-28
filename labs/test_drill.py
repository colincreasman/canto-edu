import datetime
import random
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import drill  # noqa: E402

TODAY = datetime.date(2026, 1, 10)
CARD = drill.Card("ze6 ze6", "謝謝", "thanks")


def scripted(replies):
    it = iter(replies)
    return lambda prompt: next(it, None)


class TestDecks(unittest.TestCase):
    def test_starter_deck_loads(self):
        cards = drill.load_deck(drill.audio.DATA_DIR / "starter.tsv")
        self.assertGreater(len(cards), 100)
        self.assertTrue(all(c.syllables() for c in cards))

    def test_family_log_rows_become_cards(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            path = Path(tmp) / "family_log.tsv"
            path.write_text("date\twho\theard\tjyutping\tcharacters\tmeaning\tcontext\tbook_form\n"
                            "2026-01-01\tMum\tx\tngoi6 mou2\t外母\tmother-in-law\t\t\n"
                            "2026-01-02\tMum\ty\t\t\tno jyutping yet\t\t\n", encoding="utf-8")
            cards = drill.load_deck(path, "family")
            self.assertEqual([c.english for c in cards], ["mother-in-law"])


class TestLeitner(unittest.TestCase):
    def setUp(self):
        self.progress = drill.Progress({}, Path("unused.json"))

    def test_right_answers_climb_and_wrong_ones_reset(self):
        for expected_box, expected_days in ((2, 1), (3, 3), (4, 7), (5, 21), (5, 21)):
            self.progress.record(CARD, True, TODAY)
            entry = self.progress.cards[CARD.id]
            self.assertEqual(entry["box"], expected_box)
            self.assertEqual(entry["due"], (TODAY + datetime.timedelta(days=expected_days)).isoformat())
        self.progress.record(CARD, False, TODAY)
        self.assertEqual(self.progress.cards[CARD.id]["box"], 1)
        self.assertEqual(self.progress.cards[CARD.id]["due"], TODAY.isoformat())

    def test_due_cards_skip_future_and_prefer_low_boxes(self):
        low, high, later = drill.Card("a1", "一", "one"), drill.Card("b1", "二", "two"), drill.Card("c1", "三", "three")
        self.progress.cards = {high.id: {"box": 4, "due": TODAY.isoformat(), "seen": 1, "right": 1},
                               later.id: {"box": 2, "due": "2026-02-01", "seen": 1, "right": 1}}
        due = self.progress.due_cards([high, later, low], TODAY, 5, random.Random(1))
        self.assertEqual(due, [low, high])

    def test_progress_roundtrip(self):
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            path = Path(tmp) / "p" / "progress.json"
            first = drill.Progress({}, path)
            first.record(CARD, True, TODAY)
            first.save()
            again = drill.Progress.load(path)
            self.assertEqual(again.box(CARD), 2)


class TestDictationDiff(unittest.TestCase):
    def test_aspiration_confusion_is_named(self):
        ok, messages = drill.diff_syllables("ze6", "ce6")
        self.assertFalse(ok)
        self.assertIn("ze6 vs ce6", messages[0])
        self.assertIn("initial z≠c (aspiration", messages[0])

    def test_tone_and_count_errors(self):
        ok, messages = drill.diff_syllables("nei5 hou2", "nei5 hou3")
        self.assertFalse(ok)
        self.assertIn("tone 2≠3", messages[0])
        ok, messages = drill.diff_syllables("nei5 hou2", "nei5")
        self.assertIn("1 syllables", messages[0])

    def test_exact_match_and_unreadable_answer(self):
        self.assertEqual(drill.diff_syllables("nei5 hou2", "nei5, hou2!"), (True, []))
        self.assertFalse(drill.diff_syllables("nei5 hou2", "hello")[0])


class TestSession(unittest.TestCase):
    def setUp(self):
        self.progress = drill.Progress({}, Path("unused.json"))
        self.lines = []

    def run_one(self, mode, replies):
        return drill.run_session([CARD], mode, self.progress, TODAY, scripted(replies), self.lines.append)

    def test_recall_self_grade(self):
        self.assertEqual(self.run_one("recall", ["", "y"]), (1, 1))
        self.assertEqual(self.progress.box(CARD), 2)

    def test_tones_mode_is_auto_graded(self):
        self.assertEqual(self.run_one("tones", ["66"]), (1, 1))
        self.progress.cards.clear()
        self.assertEqual(self.run_one("tones", ["1 1"]), (0, 1))
        self.assertTrue(any("6 6" in line for line in self.lines))

    def test_dictation_reports_the_syllable(self):
        self.assertEqual(self.run_one("dictation", ["ze6 ce6"]), (0, 1))
        self.assertTrue(any("initial z≠c" in line for line in self.lines))

    def test_end_of_input_stops_without_recording(self):
        self.assertEqual(self.run_one("recall", []), (0, 0))
        self.assertEqual(self.progress.cards, {})


if __name__ == "__main__":
    unittest.main()
