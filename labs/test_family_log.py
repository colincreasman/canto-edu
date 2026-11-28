import datetime
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import family_log as fl  # noqa: E402

DAY = datetime.date(2026, 3, 4)


class TestFamilyLog(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(self._tmp.cleanup)
        self.path = Path(self._tmp.name) / "log" / "family_log.tsv"

    def add(self, **fields):
        return fl.add_entry(fields, self.path, DAY)

    def test_add_then_read_back(self):
        self.add(heard="ngoi mo", jyutping="ngoi6 mou2", characters="外母", meaning="mother-in-law",
                 who="Mei's mum", book_form="ngoi6 mou5")
        rows = fl.read_log(self.path)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["date"], "2026-03-04")
        self.assertEqual(rows[0]["book_form"], "ngoi6 mou5")
        self.assertEqual(self.path.read_text(encoding="utf-8").splitlines()[0].split("\t"), list(fl.COLUMNS))

    def test_header_written_once_and_tabs_cleaned(self):
        self.add(heard="a\tb", meaning="one")
        self.add(heard="c", meaning="two")
        lines = self.path.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 3)
        self.assertEqual(fl.read_log(self.path)[0]["heard"], "a b")

    def test_rejects_incomplete_or_bad_jyutping(self):
        with self.assertRaisesRegex(ValueError, "meant"):
            self.add(heard="x")
        with self.assertRaisesRegex(ValueError, "at least"):
            self.add(meaning="x")
        with self.assertRaisesRegex(ValueError, "doesn't parse"):
            self.add(heard="x", meaning="y", jyutping="zz9")
        self.assertFalse(self.path.exists())

    def test_export_only_complete_cards(self):
        self.add(heard="a", jyutping="ngoi6 mou2", characters="外母", meaning="mother-in-law", who="Mum")
        self.add(heard="b", meaning="half-known")
        rows = fl.export_rows(fl.read_log(self.path))
        self.assertEqual(rows, [("ngoi6 mou2", "外母", "mother-in-law", "family,Mum")])

    def test_cli_list_filters_by_who(self):
        import contextlib
        import io
        import os
        self.add(heard="a", meaning="m1", who="Mum")
        self.add(heard="b", meaning="m2", who="Dad")
        old = os.environ.get("CANTO_EDU_HOME")
        os.environ["CANTO_EDU_HOME"] = str(self.path.parent)
        self.addCleanup(lambda: os.environ.pop("CANTO_EDU_HOME") if old is None else os.environ.update(CANTO_EDU_HOME=old))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            fl.main(["list", "--who", "dad"])
        self.assertIn("m2", out.getvalue())
        self.assertNotIn("m1", out.getvalue())


if __name__ == "__main__":
    unittest.main()
