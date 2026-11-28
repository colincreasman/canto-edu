"""Tests for numbers.py.

numbers.py shares its name with the standard-library `numbers` module, so it is
loaded here by file path under another name. Never `import numbers` in labs/.
"""
import importlib.util
import os
import unittest
from pathlib import Path

_PATH = Path(__file__).with_name("numbers.py")
_spec = importlib.util.spec_from_file_location("canto_numbers", _PATH)
cn = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cn)


class NumbersBase(unittest.TestCase):
    def setUp(self):
        self._saved = os.environ.pop("CANTO_NUMBERS_BUGGY", None)
        if os.environ.get("TEST_NUMBERS_BUGGY") == "1" or self._saved == "1":
            os.environ["CANTO_NUMBERS_BUGGY"] = "1"

    def tearDown(self):
        os.environ.pop("CANTO_NUMBERS_BUGGY", None)
        if self._saved is not None:
            os.environ["CANTO_NUMBERS_BUGGY"] = self._saved

    def say(self, n, mode="number", cl=None, colloquial=False):
        return cn.to_cantonese(n, mode, cl, colloquial)


class TestBasics(NumbersBase):
    def test_small_numbers(self):
        self.assertEqual(self.say(1), ("一", "jat1"))
        self.assertEqual(self.say(10), ("十", "sap6"))
        self.assertEqual(self.say(11), ("十一", "sap6 jat1"))
        self.assertEqual(self.say(20)[0], "二十")
        self.assertEqual(self.say(99)[0], "九十九")

    def test_two_stays_ji6_when_counting(self):
        zh, jp = self.say(2)
        self.assertEqual((zh, jp), ("二", "ji6"), "a bare 2 (counting, phone numbers) is 二 ji6, not 兩")
        self.assertTrue(self.say(12)[1].endswith("ji6"), "the 2 in 十二 is 二 ji6")
        self.assertEqual(self.say(22)[0], "二十二")

    def test_colloquial_contractions(self):
        self.assertEqual(self.say(21, "colloquial")[0], "廿一")
        self.assertEqual(self.say(35, "colloquial")[0], "卅五")


class TestLiangRule(NumbersBase):
    MSG = ("兩 loeng5, not 二 ji6, is used for a quantity of 2 before a measure word "
           "and for a leading 2 before 百/千/萬/億")

    def test_two_before_measure_word(self):
        zh, jp = self.say(2, "count", "個")
        self.assertEqual(zh, "兩個", self.MSG)
        self.assertEqual(jp, "loeng5 go3", self.MSG)

    def test_two_before_measure_word_other_classifiers(self):
        for cl, jp in (("張", "zoeng1"), ("碗", "wun2"), ("杯", "bui1")):
            with self.subTest(cl=cl):
                self.assertEqual(self.say(2, "count", cl)[0], "兩" + cl, self.MSG)
                self.assertTrue(self.say(2, "count", cl)[1].startswith("loeng5"), self.MSG)

    def test_two_before_hundred_thousand(self):
        self.assertEqual(self.say(200)[0], "兩百", self.MSG)
        self.assertEqual(self.say(2000)[0], "兩千", self.MSG)
        self.assertEqual(self.say(20000)[0], "兩萬", self.MSG)

    def test_two_inside_larger_numbers_stays_ji6(self):
        self.assertEqual(self.say(22, "count", "個")[0], "二十二個",
                         "only a quantity of exactly 2 takes 兩; the 2s in 二十二 stay 二 ji6")
        self.assertEqual(self.say(12, "count", "個")[0], "十二個")

    def test_liang_never_in_tens_place(self):
        self.assertNotIn("兩十", self.say(20)[0], "20 is 二十 ji6 sap6, never 兩十")


class TestLingRule(NumbersBase):
    MSG = ("零 ling4 is spoken once for any run of internal zeros "
           "(101 = 一百零一, 1005 = 一千零五); trailing zeros are dropped")

    def test_single_internal_zero(self):
        self.assertEqual(self.say(101)[0], "一百零一", self.MSG)
        self.assertEqual(self.say(101)[1], "jat1 baak3 ling4 jat1", self.MSG)
        self.assertEqual(self.say(205)[0], "兩百零五", self.MSG)

    def test_double_zero_is_one_ling(self):
        self.assertEqual(self.say(1005)[0], "一千零五", self.MSG)
        self.assertEqual(self.say(10005)[0], "一萬零五", self.MSG)

    def test_no_ling_for_trailing_zeros(self):
        self.assertEqual(self.say(100)[0], "一百", self.MSG)
        self.assertEqual(self.say(1000)[0], "一千", self.MSG)

    def test_no_ling_when_tens_digit_present(self):
        self.assertEqual(self.say(110, "number")[0], "一百一十", self.MSG)
        self.assertEqual(self.say(120)[0], "一百二十")

    def test_big_numbers(self):
        self.assertEqual(self.say(100500)[0], "十萬零五百", self.MSG)
        self.assertEqual(self.say(100010000)[0], "一億零一萬", self.MSG)

    def test_zero(self):
        self.assertEqual(self.say(0), ("零", "ling4"))


class TestColloquial(NumbersBase):
    def test_trailing_unit_dropped(self):
        self.assertEqual(self.say(110, "colloquial")[0], "百一")
        self.assertEqual(self.say(1500, "colloquial")[0], "千五")
        self.assertEqual(self.say(12000, "colloquial")[0], "萬二")


class TestPriceAndTime(NumbersBase):
    def test_parse_price(self):
        self.assertEqual(cn.parse_price("$12.50"), 1250)
        self.assertEqual(cn.parse_price("$5"), 500)

    def test_price_has_variants(self):
        cents, variants = cn.price_variants("$12.50")
        self.assertEqual(cents, 1250)
        self.assertTrue(variants)
        self.assertTrue(any("個半" in v.characters for v in variants))

    def test_time_variants(self):
        spoken = cn.time_variants(7, 30)[0]
        self.assertIn("七點半", spoken.characters)
        self.assertIn("dim2 bun3", spoken.jyutping)
        two = cn.time_variants(14, 0)[0]
        self.assertIn("兩點", two.characters, "2 o'clock is 兩點 loeng5 dim2")

    def test_formal_minutes_use_ling(self):
        formal = cn.time_variants(9, 5)[-1]
        self.assertIn("零五分", formal.characters, "9:05 formal is 九點零五分: 零 before a single-digit minute")

    def test_parse_time(self):
        self.assertEqual(tuple(cn.parse_time("7:30")), (7, 30))


class TestQuiz(NumbersBase):
    def test_question_roundtrip(self):
        import random
        rng = random.Random(1)
        for _ in range(20):
            q = cn.make_question("number", rng)
            self.assertTrue(cn.check_answer(q, q.show.replace(",", "")), q)
        q = cn.make_question("time", rng)
        self.assertTrue(cn.check_answer(q, q.show.split()[0]))
        self.assertFalse(cn.check_answer(cn.Question("number", "", "", 42, "42"), "43"))


if __name__ == "__main__":
    unittest.main()
