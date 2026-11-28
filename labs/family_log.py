#!/usr/bin/env python3
"""The Family Dialect Log: write down what you actually hear, in your own family's words.

    python3 labs/family_log.py add --heard "ngoi mo" --jyutping "ngoi6 mou2" --chars 外母 \\
        --meaning "mother-in-law (what I call her)" --who "Mei's mum" --context "dinner" --book-form "ngoi6 mou5"
    python3 labs/family_log.py add            # asks for each field when run in a terminal
    python3 labs/family_log.py list [--who NAME]
    python3 labs/family_log.py export > family.tsv     # a drill deck: jyutping, characters, english, tags

Entries live in ~/.canto-edu/family_log.tsv (CANTO_EDU_HOME moves it) and never leave your machine.
`drill.py --deck family` studies the entries that have jyutping, characters and a meaning.
"""
import argparse
import csv
import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audio  # noqa: E402
import jyutping  # noqa: E402

COLUMNS = ("date", "who", "heard", "jyutping", "characters", "meaning", "context", "book_form")
PROMPTS = (
    ("heard", "what you heard, spelled any way (e.g. 'ngoi mo')"),
    ("jyutping", "jyutping, if you know it (blank to fill in later)"),
    ("characters", "characters, if you know them"),
    ("meaning", "what it meant"),
    ("who", "who said it"),
    ("context", "where/when"),
    ("book_form", "how the book would say it (jyutping or characters)"),
)


def log_path():
    return audio.state_dir() / "family_log.tsv"


def _clean(value):
    return " ".join((value or "").replace("\t", " ").split())


def read_log(path=None):
    path = Path(path) if path else log_path()
    if not path.exists():
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        return [{col: (row.get(col) or "") for col in COLUMNS} for row in csv.DictReader(handle, delimiter="\t")]


def check_jyutping(text):
    """None if text parses as jyutping (or is empty), otherwise the problem."""
    if not text.strip():
        return None
    try:
        jyutping.parse(text)
    except ValueError as err:
        return str(err)
    return None


def add_entry(fields, path=None, today=None):
    """Append one entry; returns the stored row. Needs something heard plus a meaning."""
    row = {col: _clean(fields.get(col)) for col in COLUMNS}
    row["date"] = row["date"] or (today or datetime.date.today()).isoformat()
    if not (row["heard"] or row["jyutping"] or row["characters"]):
        raise ValueError("record at least what you heard (--heard), the jyutping, or the characters")
    if not row["meaning"]:
        raise ValueError("record what it meant (--meaning)")
    problem = check_jyutping(row["jyutping"])
    if problem:
        raise ValueError(f"jyutping doesn't parse: {problem}")
    path = Path(path) if path else log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = not path.exists() or path.stat().st_size == 0
    with path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, delimiter="\t", lineterminator="\n")
        if fresh:
            writer.writeheader()
        writer.writerow(row)
    return row


def export_rows(rows):
    """Drill-deck rows (jyutping, characters, english, tags) for entries complete enough to study."""
    out = []
    for row in rows:
        if row["jyutping"] and row["characters"] and row["meaning"]:
            tags = ["family"] + ([row["who"]] if row["who"] else [])
            out.append((row["jyutping"], row["characters"], row["meaning"], ",".join(tags)))
    return out


def cmd_add(args):
    fields = {
        "heard": args.heard, "jyutping": args.jyutping, "characters": args.chars,
        "meaning": args.meaning, "who": args.who, "context": args.context, "book_form": args.book_form,
    }
    missing = [(key, label) for key, label in PROMPTS if fields.get(key) is None]
    if missing and sys.stdin.isatty():
        for key, label in missing:
            reply = audio.ask(f"{key} - {label}: ")
            if reply is None:
                break
            fields[key] = reply
    try:
        row = add_entry(fields)
    except ValueError as err:
        print(f"not saved: {err}", file=sys.stderr)
        return 2
    print(f"saved to {log_path()}: {row['heard'] or row['jyutping']} = {row['meaning']}")
    return 0


def cmd_list(args):
    rows = read_log()
    if args.who:
        rows = [r for r in rows if args.who.lower() in r["who"].lower()]
    if not rows:
        print("nothing logged yet" + (f" for {args.who!r}" if args.who else "") +
              ". Add one with: python3 labs/family_log.py add")
        return 0
    table_rows = [(r["date"], r["who"], r["heard"], r["jyutping"], r["characters"], r["meaning"], r["book_form"])
                  for r in rows]
    print(audio.table(table_rows, ("date", "who", "heard", "jyutping", "characters", "meaning", "book says")))
    return 0


def cmd_export(args):
    rows = export_rows(read_log())
    out = open(args.output, "w", encoding="utf-8", newline="") if args.output else sys.stdout
    try:
        writer = csv.writer(out, delimiter="\t", lineterminator="\n")
        writer.writerow(("jyutping", "characters", "english", "tags"))
        writer.writerows(rows)
    finally:
        if args.output:
            out.close()
    if args.output:
        print(f"wrote {len(rows)} cards to {args.output}", file=sys.stderr)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("add", help="log something you heard")
    add.add_argument("--heard")
    add.add_argument("--jyutping")
    add.add_argument("--chars")
    add.add_argument("--meaning")
    add.add_argument("--who")
    add.add_argument("--context")
    add.add_argument("--book-form", dest="book_form")
    add.set_defaults(func=cmd_add)
    lst = sub.add_parser("list", help="show the log")
    lst.add_argument("--who")
    lst.set_defaults(func=cmd_list)
    exp = sub.add_parser("export", help="print a drill deck TSV")
    exp.add_argument("-o", "--output")
    exp.set_defaults(func=cmd_export)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
