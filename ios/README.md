# Out Loud: iPhone companion to *Cantonese Out Loud*

A personal iPhone app for practising what the book teaches: listening and speaking,
Jyutping first, characters only when you want them. Nothing to buy, no accounts, no
tracking. Everything stays on the phone.

## What's in it

| Tab | What you do there | Book link |
|---|---|---|
| **Today** | Daily spaced-repetition practice ("Say it": English → you say it → check; "Hear it": listen → understand → check), streak, your next Sunday Dinner checkpoint, a ten-minute warm-up | Ch 25 |
| **Learn** | Every chapter's dialogues, examples and word tables (play, slow, add to practice); nine phrase decks; forgiving search that understands your own spellings ("dor jeh", "sik fan mei", "lei ho") as well as English and Jyutping | all |
| **Labs** | Tone lab (the six tones as solfège, ladders, hum any melody), ear training with a confusion grid, **pitch mirror** (say a tone, see your pitch against the target, get coaching), the Sound lab (ng-, z/c, aspiration, aa/a, -p/-t/-k, rounded vowels, lazy sounds), the **sentence builder** (the Ch 6 skeleton with Ch 7/10 negation, questions and aspect markers, type-checked, with English), numbers, prices and clock times (Ch 13-15 rules) | Ch 2-15 |
| **Family** | The Family Dialect Log (type what you heard in your own spelling, see what it probably is, record the relative, practise it) and the seven Sunday Dinner checkpoints | Ch 1, 16-24 |

Every phrase screen also has **Record yourself**, **Model, then you**, **Hum the melody**
and **Would Siri understand me?** (Hong Kong Cantonese speech recognition as an
intelligibility check).

## Put it on your iPhone (one-time setup, about 30 minutes)

You need a Mac with Xcode. It's free, but it's big (allow 15+ GB and some download time).

1. **Install Xcode** from the Mac App Store, open it once and let it install its components.
2. **Sign in:** Xcode › Settings › Accounts › **+** › Apple ID. Your normal Apple ID works.
   It becomes a free "Personal Team".
3. **Open the project:** `ios/CantoCompanion.xcodeproj`.
4. **Signing:** click the blue **CantoCompanion** project › target **CantoCompanion** ›
   **Signing & Capabilities** › Team: pick your Personal Team. If Xcode says the bundle
   identifier is taken, change it to anything unique, e.g.
   `io.github.<you>.cantoedu.companion2`.
5. **Connect the iPhone** with a cable, unlock it, tap **Trust**.
6. **Developer Mode** on the iPhone: Settings › Privacy & Security › Developer Mode › on,
   then restart when asked. (The option appears after step 5.)
7. In Xcode's toolbar choose your iPhone as the run destination, then press **⌘R**.
8. First launch only: on the iPhone open Settings › General › VPN & Device Management ›
   your Apple ID › **Trust**. Then open **Out Loud** from the home screen.
9. **Get a good Cantonese voice:** iPhone Settings › Accessibility › Spoken Content ›
   Voices › Chinese (Hong Kong) › download the Enhanced voice. The app picks the best one.

**The 7-day catch.** With a free Apple ID, apps you install this way stop opening after
7 days. Your data is kept. Plug the phone in and press ⌘R again to renew it. A paid Apple
Developer account ($99/year) makes each install last a year. There's no App Store step either way.

After the first install, Xcode can also install over Wi-Fi: Window › Devices and Simulators ›
your iPhone › "Connect via network".

## Keeping it in step with the book

Every Xcode build runs `scripts/export_content.py` first:

- `Resources/Content/core.json`: generic decks, sound lessons, tones and the builder's
  word list, from `ios/Content/*.md`. This file is committed.
- `book.json`: every chapter, from your local manuscript (`books/cantonese-out-loud/manuscript/`).
- `cantodict-personal.json`: example sentences from your local CantoDict cache.

The last two are **gitignored on purpose**. The manuscript is personal, and CantoDict allows
personal use but not republishing. They only exist in builds made on your Mac, which is
exactly what you install on your phone.

All app content uses the book's markup. Validate edits with
`.venv/bin/python tools/check_jyutping.py ios/Content/*.md ios/Content/decks/*.md`.

## Working on it without Xcode

The logic lives in the `CantoKit` Swift package. Its tests run with just the Command Line Tools:

```sh
cd ios/CantoKit && swift test          # 35 tests: Jyutping, search, numbers, sentence builder, SRS, pitch
```

If `swift test` ever reports `plugin for module 'TestingMacros' not found`, run it again
(or `rm -rf .build` first). The Command Line Tools' macro plugin server is occasionally
flaky under heavy load.

The whole iPhone app also builds as a Mac Catalyst app with the Command Line Tools. That
type-checks every iOS API it uses and lets you try the UI on the Mac:

```sh
ios/scripts/build_catalyst.sh --run                 # build and open it
ios/scripts/build_catalyst.sh --snapshots builder   # render screens to ios/build/snapshots/
```

After editing `project.yml`, regenerate the Xcode project with `cd ios && xcodegen generate`
(`brew install xcodegen`).

## Layout

```
ios/
  CantoKit/            Swift package: Jyutping parsing and loose-spelling search, tones and
                       solfège, numbers/prices/times, the sentence builder, spaced
                       repetition, YIN pitch tracking and tone scoring, the tone synth
  CantoCompanion/      the SwiftUI app (Sources/, Resources/Content, Assets.xcassets)
  Content/             decks, sounds, tones and builder word list in the book's markup
  scripts/             export_content.py, build_catalyst.sh, make_icon.swift
  project.yml          XcodeGen spec → CantoCompanion.xcodeproj
```

## Limits

- Audio is Apple's synthetic Hong Kong Cantonese voice. It occasionally misreads a
  character with several readings. Your family is the reference: log what they actually say.
- The pitch mirror's intervals (tone 1 a fifth above your floor, and so on) are a teaching
  approximation. Real speakers vary, so aim for the right shape and height, not an exact pitch.
- The sentence builder covers the book's core frames (Ch 6, 7, 10, 11). It checks grammar,
  not sense: it will happily build "let's play mahjong at the hospital".
