import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sentences as sn  # noqa: E402


def build(**kw):
    """Build from lexicon-friendly strings: build(subj='ngo5', verb='sik6', obj='faan6', neg='auto')."""
    spec = sn.Spec()
    single = {"subj": ("PRON", "PERSON", "N", "PLACE"), "time": ("TIME",), "place": ("PLACE",),
              "adv": ("ADV",), "modal": ("MODAL",), "particle": ("PARTICLE",), "recip": ("PRON", "PERSON"),
              "poss": ("PRON",), "obj": ("N", "PERSON", "PRON", "PLACE")}
    for slot, cats in single.items():
        if slot in kw:
            hit = sn.lookup(cats, kw.pop(slot), slot)
            setattr(spec, slot, hit[0] if isinstance(hit, list) else hit)
    verb = sn.lookup(("V", "ADJ"), kw.pop("verb"), "verb")
    if isinstance(verb, list):
        verb = next((v for v in verb if spec.obj and sn.tags(spec.obj) & set(v.get("obj") or [])), verb[0])
    spec.verb = verb
    for key, value in kw.items():
        setattr(spec, key, value)
    return sn.realize(spec)


class TestBuild(unittest.TestCase):
    def test_skeleton_order(self):
        r = build(subj="ngo5", time="ting1 jat6", place="uk1 kei2", verb="sik6", obj="faan6")
        self.assertEqual(r.zh, "我聽日喺屋企食飯")
        self.assertEqual(r.jp, "ngo5 ting1 jat6 hai2 uk1 kei2 sik6 faan6")
        self.assertEqual(r.en, "I will eat rice at home tomorrow.")
        self.assertEqual([s.name for s in r.slots], ["SUBJ", "TIME", "PLACE", "VERB", "OBJ"])

    def test_negatives(self):
        self.assertEqual(build(subj="ngo5", verb="sik6", obj="faan6", aspect="zo2", neg="auto").zh, "我冇食飯")
        self.assertEqual(build(subj="ngo5", verb="sik6", obj="faan6", neg="auto").zh, "我唔食飯")
        self.assertEqual(build(subj="ngo5", verb="sik6", obj="faan6", neg="mei6").en, "I haven't eaten rice yet.")
        self.assertEqual(build(subj="ngo5", modal="jiu3", verb="sik6", obj="faan6", neg="auto").zh, "我唔使食飯")

    def test_questions(self):
        self.assertEqual(build(subj="nei5", verb="sik6", obj="faan6", ask="auto").zh, "你食唔食飯")
        self.assertEqual(build(subj="nei5", verb="sik6", obj="faan6", aspect="zo2", ask="auto").zh, "你食咗飯未")
        self.assertEqual(build(subj="nei5", modal="ho2 ji5", verb="sik6", obj="faan6", ask="auto").zh, "你可唔可以食飯")
        self.assertEqual(build(subj="nei5", verb="mong4", ask="auto").zh, "你忙唔忙")
        self.assertEqual(build(subj="nei5", verb="sik6", obj="faan6", wh="what").zh, "你食乜嘢")
        self.assertEqual(build(subj="nei5", verb="sik6", obj="faan6", wh="what").en, "What do you eat?")

    def test_aspect_english(self):
        self.assertEqual(build(subj="ngo5", verb="sik6", obj="faan6", aspect="zo2").en, "I ate rice.")
        self.assertEqual(build(subj="ngo5", verb="sik6", obj="faan6", aspect="gwo3").en, "I have eaten rice before.")
        self.assertEqual(build(subj="keoi5", verb="sik6", obj="faan6", aspect="gan2").en, "He/she is eating rice.")

    def test_destination_verbs_take_no_hai2(self):
        r = build(subj="ngo5", verb="heoi3", place="hok6 haau6")
        self.assertEqual(r.zh, "我去學校")
        self.assertEqual(r.en, "I go to school.")

    def test_adjectives_use_hou2_and_no_copula(self):
        self.assertEqual(build(subj="keoi5", verb="mong4").zh, "佢好忙")
        self.assertEqual(build(subj="keoi5", verb="mong4", neg="auto").zh, "佢唔忙")

    def test_comparisons(self):
        self.assertEqual(build(subj="keoi5", verb="gou1", comp=("bei2", sn.find(["PRON"], "ngo5")[0])).zh, "佢比我高")
        self.assertEqual(build(subj="keoi5", verb="gou1", comp=("bei2", sn.find(["PRON"], "ngo5")[0])).en,
                         "He/she is taller than me.")

    def test_measure_words(self):
        self.assertEqual(build(subj="ngo5", verb="sik6", obj="faan6", num="2").zh, "我食兩碗飯")
        self.assertEqual(build(subj="ngo5", verb="sik6", obj="faan6", det="go2").en, "I eat that bowl of rice.")

    def test_find_accepts_characters_and_jyutping(self):
        self.assertIs(sn.find(["V"], "食")[0], sn.find(["V"], "sik6")[0])
        self.assertEqual(sn.find(["TIME"], "ting1jat6")[0]["zh"], "聽日")
        self.assertEqual(len(sn.find(["V"], "睇")), 2)


class TestTypeErrors(unittest.TestCase):
    def assertRejects(self, fragment, **kw):
        with self.assertRaises(sn.SpecError) as ctx:
            build(**kw)
        self.assertIn(fragment, str(ctx.exception))

    def test_selectional_restrictions(self):
        self.assertRejects("can't take", subj="ngo5", verb="sik6", obj="syu1")
        self.assertRejects("doesn't happen at", subj="ngo5", verb="sik6", obj="faan6", place="gei1 coeng4")

    def test_negation_rules(self):
        self.assertRejects("use 冇", subj="ngo5", verb="sik6", obj="faan6", aspect="zo2", neg="m4")
        self.assertRejects("唔使", subj="ngo5", modal="jiu3", verb="sik6", obj="faan6", neg="m4")
        self.assertRejects("negated by 冇", subj="ngo5", verb="jau5", obj="cin2", neg="m4")

    def test_aspect_and_time_rules(self):
        self.assertRejects("past/'today'", subj="ngo5", verb="sik6", obj="faan6", aspect="zo2", time="ting1 jat6")
        self.assertRejects("state", subj="ngo5", verb="zung1 ji3", obj="faan6", aspect="zo2")
        self.assertRejects("past time word", subj="ngo5", modal="soeng2", verb="sik6", time="cam4 jat6")

    def test_adverb_rules(self):
        self.assertRejects("plural subject", subj="ngo5", adv="jat1 cai4", verb="sik6", obj="faan6")

    def test_why_needs_negative(self):
        self.assertRejects("only used with negatives", subj="nei5", verb="sik6", obj="faan6", wh="why")

    def test_unknown_word_and_wrong_slot(self):
        with self.assertRaises(sn.SpecError):
            sn.lookup(("V",), "zzz", "verb")
        with self.assertRaisesRegex(sn.SpecError, "is a PRON"):
            sn.lookup(("V",), "ngo5", "verb")


class TestGenerator(unittest.TestCase):
    def test_every_chapter_generates_clean_sentences(self):
        rng = random.Random(7)
        for chapter in sn.CHAPTERS:
            for _ in range(25):
                r = sn.realize(sn.random_spec(rng, chapter))
                self.assertTrue(r.zh and r.jp and r.en.endswith((".", "?")))
                self.assertEqual(len(r.zh), len(r.jp.split()), (r.zh, r.jp))

    def test_drill_core_counts_answers(self):
        replies = iter(["", "y", "", "n"])
        shown = []
        got, done = sn.run_drill(random.Random(1), [6], 2, lambda prompt: next(replies), shown.append)
        self.assertEqual((got, done), (1, 2))
        self.assertTrue(any("Say in Cantonese" in line for line in shown))


if __name__ == "__main__":
    unittest.main()
