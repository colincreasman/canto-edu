# Cantonese labs

Small command-line tools for the book. Python 3.12+, standard library only, nothing to install.
On macOS, `say` (voice Sinji) and `afplay` give audio; without them everything still works silently.
Run from the repo root (`python3 labs/X.py`) or from inside `labs/` (`python3 X.py`).

Your own data (progress, family log) lives in `~/.canto-edu/`, outside the repo and never committed.
Set `CANTO_EDU_HOME` to use another folder.

## Tests

    python3 -m unittest discover -s labs -v

All tests should pass (75 at time of writing).

## jyutping.py

    python3 labs/jyutping.py parse "sik6 zo2 faan6 mei6"   # initial / final / tone / pitch per syllable
    python3 labs/jyutping.py yale "ngo5 dei6"              # Yale conversion
    python3 labs/jyutping.py guess "dor jeh"               # informal spelling -> likely jyutping

Look for: the tone numbers match what you hear, and `guess` lists `do1 ze6` first.

## tones.py

    python3 labs/tones.py staff "do1 ze6"                  # tones drawn on a five-line staff
    python3 labs/tones.py hum "do1 ze6" -o dojeh.wav --play
    python3 labs/tones.py ladder -o ladder.wav --syllable si
    python3 labs/tones.py quiz --n 10 [--pairs] [--speak] [--no-audio]

Options `--key`, `--range`, `--tempo` go before the subcommand. Quiz answers are tone numbers (1-6).

## numbers.py

    python3 labs/numbers.py say 2026 --as year
    python3 labs/numbers.py say 2 --as count 個
    python3 labs/numbers.py price 38.5
    python3 labs/numbers.py time 15:15
    python3 labs/numbers.py quiz --kind price

Output is jyutping first, then characters. Look for 兩 before measure words, 零 for internal zeros,
and the shortened forms (百一, 千五) in prices.

### Debugging exercise: the planted bugs

`--buggy` (or `CANTO_NUMBERS_BUGGY=1`) switches on two planted bugs: `2` before a measure word comes
out as 二 instead of 兩, and internal zeros lose their 零.

1. Run `CANTO_NUMBERS_BUGGY=1 python3 -m unittest labs/test_numbers.py` (or
   `python3 labs/numbers.py --buggy say 2 --as count 個` to see one wrong answer). Read which
   tests fail and why: each assertion message states the rule it checks.
2. Find the "planted bugs" section in `numbers.py` (`_buggy_use_liang`, `_buggy_need_ling`).
3. Fix them to match `_use_liang` / `_need_ling`, rerun, all green.

### Naming gotcha

`labs/numbers.py` has the same name as the standard library's `numbers` module. With `labs/` on
`sys.path` it shadows the real one, so `test_numbers.py` loads it by file path, and nothing in
`labs/` imports `decimal`, `fractions` or `statistics`. Rename it if you extend the labs that way.

## sentences.py (the sentence factory)

    python3 labs/sentences.py build --subj ngo5 --verb sik6 --obj faan6 --aspect zo2 --ask mei
    python3 labs/sentences.py build --subj 我 --verb 去 --place 香港 --neg --speak
    python3 labs/sentences.py drill --n 10                 # English prompt, you say it, then reveal
    python3 labs/sentences.py dump --n 700 > dump.md       # a ::: ex block for the validator

Other slot flags: `--time --modal --adv --particle --recip --poss --wh --comp KIND REF --det --num`.
Slots take jyutping or characters. Words come from `data/lexicon.json`: each entry has jyutping,
characters, English, a type tag (used to keep sentences sensible) and optional classifier/notes.
Add words by adding entries there. Check generated output with:

    .venv/bin/python tools/check_jyutping.py dump.md

## drill.py

    python3 labs/drill.py                                  # 10 due cards, recall mode
    python3 labs/drill.py --mode listen|tones|dictation --n 5
    python3 labs/drill.py --deck family
    python3 labs/drill.py --list                           # decks and due counts

Leitner boxes 1-5 come back after 0, 1, 3, 7, 21 days; a miss returns the card to box 1.
Use `--stdin` for piped answers and `--no-audio` for silence.

Files:
- Deck: `data/starter.tsv`, columns `jyutping`, `characters`, `english`, `tags` (tab-separated, header row).
- Progress: `~/.canto-edu/progress.json`, `{"version":1,"cards":{id:{"box","seen","right","due"}}}`.

## family_log.py

    python3 labs/family_log.py add --heard "lei ho" --jyutping "lei5 hou2" --chars 你好 \
        --meaning "hello" --who "Mum" --context arrival --book-form "nei5 hou2"
    python3 labs/family_log.py list [--who NAME]
    python3 labs/family_log.py export > family.tsv

The log is `~/.canto-edu/family_log.tsv` with columns `date, who, heard, jyutping, characters,
meaning, context, book_form`. `drill.py --deck family` reads it directly.

## Known limitations

- Sentence sensibility is only checked by word type tags, not real meaning.
- `好` is the default adjective; 呢 and particle notes describe tendencies, not rules.
- The English side of sentences uses a heuristic tense engine and can read oddly.
- The lexicon is small; 細路仔 is used instead of BB (the validator counts characters per syllable).
