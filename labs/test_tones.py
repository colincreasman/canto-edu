import io
import sys
import tempfile
import unittest
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import jyutping  # noqa: E402
import tones  # noqa: E402


class TestKeysAndContours(unittest.TestCase):
    def test_parse_key(self):
        self.assertAlmostEqual(tones.parse_key("A2"), 110.0)
        self.assertAlmostEqual(tones.parse_key("220"), 220.0)
        self.assertAlmostEqual(tones.parse_key("C4"), 261.63, places=1)
        with self.assertRaises(ValueError):
            tones.parse_key("zzz")

    def test_contours_follow_the_levels(self):
        flat = tones.contour_hz(jyutping.levels(1))
        self.assertEqual(flat[0], flat[1])
        rising = tones.contour_hz(jyutping.levels(2))
        self.assertLess(rising[0], rising[1])
        falling = tones.contour_hz(jyutping.levels(4))
        self.assertGreater(falling[0], falling[1])

    def test_level_5_sits_above_level_1(self):
        self.assertGreater(tones.contour_hz([5])[0], tones.contour_hz([1])[0])


class TestAudioFile(unittest.TestCase):
    def test_wav_header(self):
        samples = tones.synth_syllable([3, 5], 0.3)
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            path = Path(tmp) / "t.wav"
            tones.write_wav(path, samples)
            with wave.open(str(path)) as wav:
                self.assertEqual((wav.getnchannels(), wav.getsampwidth(), wav.getframerate()), (1, 2, 22050))
                self.assertEqual(wav.getnframes(), len(samples))

    def test_sequence_is_longer_than_one_syllable(self):
        one = tones.synth_sequence(tones.items_from_text("do1"))
        two = tones.synth_sequence(tones.items_from_text("do1 ze6"))
        self.assertGreater(len(two), len(one))


class TestStaff(unittest.TestCase):
    def test_staff_labels_every_syllable(self):
        art = tones.draw_staff(jyutping.parse("do1 ze6"))
        self.assertIn("do1", art)
        self.assertIn("ze6", art)
        self.assertIn("sol", art)

    def test_ladders_cover_six_tones(self):
        for name, words in tones.LADDERS.items():
            self.assertEqual([w[0] for w in words][:6], [1, 2, 3, 4, 5, 6], name)


class TestQuizCore(unittest.TestCase):
    def test_parse_answer(self):
        self.assertEqual(tones.parse_answer("3 5", 2), (3, 5))
        self.assertEqual(tones.parse_answer("35", 2), (3, 5))
        self.assertIsNone(tones.parse_answer("3", 2))
        self.assertIsNone(tones.parse_answer("seven", 1))

    def test_run_quiz_with_fake_io(self):
        questions = [tones.Question("hum", (3,)), tones.Question("hum", (5,)), tones.Question("hum", (1,))]
        replies = iter(["3", "2", "q"])
        shown, presented = [], []
        results = tones.run_quiz(questions, presented.append, lambda prompt: next(replies), shown.append)
        self.assertEqual([ok for _, _, ok in results], [True, False])
        self.assertEqual(len(presented), 3)
        self.assertTrue(any("it was 5" in line for line in shown))
        summary = tones.format_summary(results)
        self.assertIn("Score: 1/2", summary)
        self.assertIn("5->2", summary)

    def test_make_questions_are_reproducible(self):
        import random
        a = tones.make_questions(5, "pairs", random.Random(3))
        b = tones.make_questions(5, "pairs", random.Random(3))
        self.assertEqual(a, b)
        self.assertTrue(all(len(q.tones) == 2 for q in a))


if __name__ == "__main__":
    unittest.main()
