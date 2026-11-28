# canto-edu book style and markup guide

The house style for every learning book in this repo. Books are written in
Markdown with a small Cantonese markup layer, validated with
`tools/check_jyutping.py`, and published to EPUB (Apple Books) and an A5 PDF
by `tools/build_book.py`.

## Voice

- Plain English for a smart adult beginner: "for dummies, but not total
  dummies". Respectful, warm, a little dry humour, never childish.
- Second person ("you"). Short paragraphs. Concrete before abstract.
- Holistic but concise: every paragraph teaches something; no filler, no
  restating the obvious, no motivational padding.
- Over-explain exactly the points a learner of this profile struggles with;
  move briskly through what they already know.
- Analogies (software, music) only where they genuinely clarify, and always
  say where the analogy breaks.
- Original prose and original examples. Never copy text from CantoDict, other
  books or websites. Facts (a word, its reading, its meaning) are fine; their
  wording and explanations must be ours. Don't use trademarked series names or
  feature names from commercial language-book series.

## Chapter pattern

Chapters follow a predictable rhythm without being template-stamped:

1. A two-to-four sentence hook: why this matters in real conversations.
2. `In this chapter` with three to five concrete outcomes.
3. Mental model first, then the details, then worked examples that build a
   sentence step by step.
4. At least one dialogue scene with a "Words in this scene" table.
5. Where English (or the analogy) misleads you.
6. Say-it-out-loud drills: spoken practice with tempo instructions.
7. `### Practice`: numbered exercises mixing recognition, production and
   transformation. Every exercise has an answer.
8. A family mission: a real-world task for the next family visit.
9. `### Takeaways`: three to six bullets.
10. `### Answers`: worked, explained answers (why, not only what).

## Headings

```
# Part I: Title                 (part page)
## Chapter 3. Title             (chapter: "Chapter N." prefix, sequential)
### Section                     (appears in the EPUB contents)
#### Subsection
# Appendices                    (part page for back matter)
## Appendix A. Title
```

Front matter (`## Before You Start` and similar) comes before the first part.

## Cantonese markup

Every Cantonese word or sentence carries LSHK Jyutping with tone numbers
(1-6) and, unless obvious, an English gloss. Traditional characters, spoken
(colloquial) Cantonese: 係 嘅 佢 唔 冇 喺 睇 講 呢 嗰 乜嘢 嘢 而家 咗 — not the
written/Mandarin forms, except when deliberately contrasting them.

Inline (word, phrase or short sentence):

```
{多謝|do1 ze6|thank you (for a gift or favour)}
{我|ngo5}
```

Romanisation only (a sound, a syllable or a spelling under discussion), styled
like jyutping with tone numbers raised:

```
the long {aa} in {saam1}, the endings {-p}, {-t} and {-k}
```

Example block (one example per line: Chinese | Jyutping | English):

```
::: ex Optional title
食咗飯未呀？ | sik6 zo2 faan6 mei6 aa3? | Have you eaten yet?
我食咗喇。 | ngo5 sik6 zo2 laa3. | I've eaten.
:::
```

Dialogue (one turn per line, `Speaker: Chinese | Jyutping | English`):

```
::: dialogue Arriving for dinner
Mum: 嚟啦？入嚟坐啦。 | lai4 laa4? jap6 lai4 co5 laa1. | You're here? Come in, sit.
You: 好呀，唔該。 | hou2 aa3, m4 goi1. | Sure, thanks.
:::
```

Vocabulary tables: any table whose header contains `Cantonese` and
`Jyutping` columns is validated row by row.

```
| Cantonese | Jyutping | Meaning | Notes |
|---|---|---|---|
| 外母 | ngoi6 mou2 | mother-in-law (wife's mother) | referring to her |
```

Callout boxes (content is ordinary Markdown and may contain inline markup):

| Fence | Use |
|---|---|
| `::: tip` | a shortcut or useful habit |
| `::: remember` | the one thing to keep |
| `::: trap` | a common mistake and how to avoid it |
| `::: engineer` | a software analogy, including where it breaks |
| `::: music` | a musician's way into the idea |
| `::: family` | how it plays out at the family table |
| `::: say` | a speaking drill (always out loud) |
| `::: mission` | a real-world task for the next family visit |
| `::: checkpoint` | a step of the book's running project |
| `::: lab` | a companion lab: exact command and what to look for |

CantoDict excerpts (personal builds only; the IDs come from
`python -m cantodict.examples <regex>`; the text is pulled from the local
cache at build time and never committed):

```
::: cantodict 864 1036
:::
```

Code in labs uses ordinary fenced code blocks (```), which the validator
ignores.

## Accuracy rules

- Run `.venv/bin/python tools/check_jyutping.py <files>` and fix every error.
  Read every warning. Changed tones and deliberately "lazy" pronunciations get
  an allow comment in the same file: `<!-- allow: 女=neoi2 -->`.
- Write the tone that is actually spoken (changed tones included) and say so
  when the change matters.
- Characters outside the Basic Multilingual Plane (e.g. 𠵱, 𨋢) can't be
  printed; use a common alternative.
- Where usage varies by region or family, say so and give the common options
  rather than one "correct" answer.
- No invented statistics, quotations, studies, apps or channels. If you are not
  sure, leave it out or turn it into a question for the learner to check.
