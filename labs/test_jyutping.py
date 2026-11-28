import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jyutping as jp  # noqa: E402


class TestParse(unittest.TestCase):
    def test_parts_of_a_syllable(self):
        syl = jp.parse_syllable("gwong2")
        self.assertEqual((syl.initial, syl.final, syl.tone), ("gw", "ong", 2))
        self.assertFalse(syl.checked)

    def test_checked_syllables_only_take_tones_1_3_6(self):
        self.assertTrue(jp.parse_syllable("sik6").checked)
        with self.assertRaisesRegex(ValueError, "1, 3 and 6"):
            jp.parse_syllable("sik2")

    def test_rejects_non_syllables(self):
        for bad in ("xyz1", "si", "si7"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    jp.parse_syllable(bad)

    def test_phrase_ignores_punctuation(self):
        self.assertEqual([str(s) for s in jp.parse("nei5 hou2 aa3?")], ["nei5", "hou2", "aa3"])


class TestYale(unittest.TestCase):
    def test_tone_marks_and_h(self):
        self.assertEqual(jp.to_yale("ngo5 dei6"), "ngóh deih")
        self.assertEqual(jp.to_yale("sam1 saan1"), "sām sāan")
        self.assertEqual(jp.to_yale("m4 goi1"), "m̀h gōi")

    def test_yale_with_numbers(self):
        self.assertEqual(jp.to_yale("ngo5 dei6", numbers=True), "ngo5 dei6")


class TestTones(unittest.TestCase):
    def test_pitch_levels(self):
        self.assertEqual(jp.levels(1), [5, 5])
        self.assertEqual(jp.levels(2), [3, 5])
        self.assertEqual(jp.levels(4), [2, 1])
        self.assertEqual(jp.levels(6), [2, 2])

    def test_checked_tone_is_short(self):
        self.assertEqual(jp.levels(3, True), [3])


class TestGuess(unittest.TestCase):
    def top(self, text, n=3):
        return [m.entry.jyutping for m in jp.guess(text).matches[:n]]

    def test_informal_spellings_find_vocabulary(self):
        for informal, expected in (("dor jeh", "do1 ze6"), ("m goi", "m4 goi1"), ("lei ho", "nei5 hou2"),
                                   ("yum cha", "jam2 caa4"), ("har gow", "haa1 gaau2"), ("siu mai", "siu1 maai2")):
            with self.subTest(informal=informal):
                self.assertIn(expected, self.top(informal))

    def test_syllable_candidates_are_ranked(self):
        candidates = [syl for syl, _ in jp.guess_syllable("jeh")]
        self.assertEqual(candidates[:2], ["je", "ze"])


if __name__ == "__main__":
    unittest.main()
