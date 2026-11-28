# canto-edu

Personal tools and learning resources for spoken Cantonese: a jyutping-first
ebook pipeline, a pronunciation validator, offline practice labs and a polite,
personal-use cache of the CantoDict dictionary.

| Path | What it is |
|---|---|
| `books/STYLE.md` | House style and the Cantonese markup used by every book |
| `books/<slug>/manuscript/` | Book manuscripts (gitignored: they are personalised) |
| `tools/check_jyutping.py` | Validates every Chinese/jyutping pairing in a manuscript |
| `tools/lexicon.py` | Reading lookups from rime-cantonese, CantoDict and PyCantonese |
| `tools/build_book.py` | Manuscript → EPUB 3 (with audio) + A5 PDF + flashcard deck |
| `cantodict/` | Crawler, parser and example search for a local CantoDict cache |
| `labs/` | Offline Python labs: jyutping, tones, numbers, sentence factory, drills |

## Setup

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python tools/lexicon.py --download     # rime-cantonese dictionaries (CC BY 4.0)
```

Building needs macOS for audio (`say -v Sinji`, `afconvert`, `sips`) and Java
plus [EPUBCheck](https://github.com/w3c/epubcheck/releases) unpacked at
`.tools/epubcheck-5.4.0/` for validation. The labs need only `python3` (3.12+).

## The CantoDict cache (personal use only)

```sh
.venv/bin/python -m cantodict.crawl --phase examples chars words-core static
.venv/bin/python -m cantodict.crawl --phase words-all       # ~3,000 list pages
.venv/bin/python -m cantodict.parse
.venv/bin/python -m cantodict.examples "咗" --levels 1,2     # search example sentences
```

The crawler makes one request at a time with a one-second delay, identifies
itself, and caches every page so re-runs fetch only what is missing. The site's
[copyright page](https://cantonese.sheik.co.uk/copyright.htm) allows personal and
educational use but not republishing, so everything fetched or derived (raw
pages, JSON, native-speaker recordings, built books) lives in the gitignored
`data/`, `build/` and `dist/` directories and must never be committed.

## Writing and building a book

```sh
.venv/bin/python tools/check_jyutping.py books/cantonese-out-loud/manuscript/*.md
.venv/bin/python tools/build_book.py cantonese-out-loud            # personal edition
.venv/bin/python tools/build_book.py cantonese-out-loud --public   # no CantoDict excerpts
```

The build writes `dist/<slug>.epub`, `dist/<slug>.pdf`,
`dist/<slug>.validation.json` (word and page counts, EPUBCheck result) and
`dist/decks/<slug>.tsv`, a flashcard deck of every example that
`labs/drill.py` picks up. Audio is cached in `build/audio/`.

## Labs

See [`labs/README.md`](labs/README.md). They use only the Python standard
library, need no network, and keep your progress in `~/.canto-edu/`.

## Credits

- Readings: [rime-cantonese](https://github.com/rime/rime-cantonese) (CC BY 4.0)
  and [PyCantonese](https://pycantonese.org/).
- Dictionary data and example sentences:
  [CantoDict](https://cantonese.sheik.co.uk/), cached locally for personal study only.
