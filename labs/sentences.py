#!/usr/bin/env python3
"""The sentence factory: typed slots in, Cantonese + English out.

    python3 labs/sentences.py build --subj ngo5 --time ting1 jat6 --place uk1 kei2 --verb sik6 --obj faan6
    python3 labs/sentences.py build --subj ngo5 --verb sik6 --obj faan6 --aspect zo2 --neg
    python3 labs/sentences.py drill --chapter 7 --n 10
    python3 labs/sentences.py dump --n 200 --seed 1 > labs/_scratch/dump.md

Slot order (the skeleton from chapter 6):
    SUBJ TIME PLACE(喺+place) ADV [NEG] MODAL VERB ASPECT OBJ COMP PARTICLE
Cantonese has no tense: the TIME word and the ASPECT marker carry it, and the English
line is derived from them. Every entry comes from data/lexicon.json.
"""
import argparse
import json
import random
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audio  # noqa: E402

LEXICON_PATH = audio.DATA_DIR / "lexicon.json"
POS_CATS = ("PRON", "PERSON", "TIME", "PLACE", "V", "N", "ADJ", "ADV", "MODAL", "PARTICLE", "WH", "ASPECT")
NEG_WORDS = {"m4": ("唔", "m4"), "mou5": ("冇", "mou5"), "mei6": ("未", "mei6"), "sai2": ("唔使", "m4 sai2")}
DETS = {"ni1": ("呢", "ni1", "this"), "go2": ("嗰", "go2", "that"), "bin1": ("邊", "bin1", "which")}
NUMS = {"1": ("一", "jat1", "one"), "2": ("兩", "loeng5", "two"), "3": ("三", "saam1", "three"),
        "4": ("四", "sei3", "four"), "5": ("五", "ng5", "five")}
NEGC = {"do": "don't", "does": "doesn't", "did": "didn't", "will": "won't", "can": "can't", "have": "haven't",
        "has": "hasn't", "is": "isn't", "are": "aren't", "was": "wasn't", "were": "weren't", "am": "am not"}
IRREGULAR_PLURALS = {"fish": "fish", "shrimp": "shrimp", "piece of clothing": "pieces of clothing"}
COMP_KINDS = ("bei2", "jat1joeng6", "zeoi3", "gwo3", "gam3")
ASK_KINDS = ("anota", "yaumou", "mei", "part")


class SpecError(ValueError):
    """The slots don't fit together; the message says which rule they break."""


# ---------------------------------------------------------------- lexicon

def load_lexicon():
    raw = json.loads(LEXICON_PATH.read_text(encoding="utf-8"))
    lex = {}
    for cat in POS_CATS:
        entries = raw[cat]
        for entry in entries:
            entry["cat"] = cat
            if cat in ("PRON", "PERSON"):
                entry.setdefault("tags", ["person"])
                entry.setdefault("p", 3)
                entry.setdefault("pl", False)
                entry.setdefault("be", "is")
                entry.setdefault("was", "was")
                entry.setdefault("obj", entry["en"])
            if cat == "N":
                entry.setdefault("mass", False)
        lex[cat] = entries
    return lex


LEX = load_lexicon()


def _key(text):
    return re.sub(r"\s+", "", text).lower()


def find(cats, text):
    """All entries in the given categories whose characters or jyutping equal text."""
    key = _key(text if isinstance(text, str) else " ".join(text))
    hits = []
    for cat in cats:
        for entry in LEX[cat]:
            if key in (_key(entry["zh"]), _key(entry.get("jp", ""))):
                hits.append(entry)
    return hits


def lookup(cats, text, slot):
    hits = find(cats, text)
    if hits:
        return hits[0] if len(hits) == 1 else hits
    shown = " ".join(text) if not isinstance(text, str) else text
    other = find([c for c in POS_CATS if c not in cats], shown)
    if other:
        raise SpecError(f"--{slot}: {shown!r} is a {other[0]['cat']}, but this slot takes {'/'.join(cats)}")
    raise SpecError(f"--{slot}: {shown!r} isn't in data/lexicon.json (try characters or jyutping like 'sik6')")


def tags(entry):
    return set(entry.get("tags", []))


# ---------------------------------------------------------------- spec

@dataclass
class Spec:
    subj: object = None
    time: object = None
    place: object = None
    verb: object = None
    obj: object = None
    modal: object = None
    aspect: str = None
    adv: object = None
    neg: str = None
    ask: str = None
    wh: str = None
    particle: object = None
    recip: object = None
    comp: tuple = None
    det: str = None
    num: str = None
    poss: object = None


@dataclass
class Slot:
    name: str
    zh: str
    jp: str
    gloss: str = ""


@dataclass
class Result:
    slots: list = field(default_factory=list)
    zh: str = ""
    jp: str = ""
    en: str = ""
    notes: list = field(default_factory=list)


def _pluralize(word):
    if word in IRREGULAR_PLURALS:
        return IRREGULAR_PLURALS[word]
    return word + "s"


def noun_phrase(entry, det=None, num=None, poss=None, role="obj", definite=False):
    """(zh, jp, en, plural) for a noun phrase; N entries take classifiers, PRON/PERSON/PLACE stand alone."""
    if entry["cat"] != "N":
        if det or num or poss:
            raise SpecError(f"{entry['zh']} is a {entry['cat']}: 呢/嗰/number/possessor + classifier only go with ordinary nouns")
        en = entry["obj"] if role == "obj" and entry["cat"] in ("PRON", "PERSON") else entry["en"]
        return entry["zh"], entry["jp"], en, entry.get("pl", False)
    cl = entry.get("cl")
    if (det or num or poss or definite) and not cl:
        raise SpecError(f"{entry['zh']} has no everyday classifier in the lexicon; use it bare (e.g. {entry['zh']} on its own)")
    if not (det or num or poss or definite):
        return entry["zh"], entry["jp"], entry["bare"], True
    measure = cl["en"] if entry["mass"] else entry["en"]
    base = entry["en"]
    if det:
        d_zh, d_jp, d_en = DETS[det]
        what = f"{measure} of {base}" if entry["mass"] else base
        return d_zh + cl["zh"] + entry["zh"], f"{d_jp} {cl['jp']} {entry['jp']}", f"{d_en} {what}", False
    if num:
        n_zh, n_jp, n_en = NUMS[num]
        what = base
        if entry["mass"]:
            what = f"{measure if num == '1' else _pluralize(measure)} of {base}"
        elif num != "1":
            what = _pluralize(base)
        return n_zh + cl["zh"] + entry["zh"], f"{n_jp} {cl['jp']} {entry['jp']}", f"{n_en} {what}", num != "1"
    if poss:
        what = f"{measure} of {base}" if entry["mass"] else base
        return (poss["zh"] + cl["zh"] + entry["zh"], f"{poss['jp']} {cl['jp']} {entry['jp']}",
                f"{poss['poss']} {what}", False)
    return cl["zh"] + entry["zh"], f"{cl['jp']} {entry['jp']}", f"the {base}", False


# ---------------------------------------------------------------- English engine

def english(c):
    """Assemble one English clause from a plan; see realize() for how the plan is made."""
    subj, p3, tense, neg = c["subj"], c["p3"], c["tense"], c["neg"]
    q, wh, wh_subj = c["q"], c.get("wh"), c.get("wh_subj", False)
    pre = list(c["pre"])
    if c.get("never"):
        neg = False
        pre.append("never")
    aux, rest, base, fin, after = None, [], None, None, []
    if c["kind"] == "be":
        if tense == "past":
            aux = c["was"]
        elif tense == "fut":
            aux, rest = "will", ["be"]
        else:
            aux = c["be"]
    else:
        modal, forms = c.get("modal"), c["forms"]
        if modal and modal.get("aux"):
            aux, rest = modal["aux"], [forms["base"]]
        elif modal:
            base, fin = modal["head"], modal["head3"] if p3 else modal["head"]
            after = [modal["comp"], forms["base"]]
        elif tense == "fut":
            aux, rest = "will", [forms["base"]]
        elif tense == "perf":
            aux, rest = ("has" if p3 else "have"), [forms["pp"]]
        elif tense in ("prog", "pastprog"):
            aux = c["was"] if tense == "pastprog" else c["be"]
            rest = [forms["ing"]]
        elif tense == "futprog":
            aux, rest = "will", ["be", forms["ing"]]
        else:
            base = forms["base"]
            fin = forms["past"] if tense == "past" else (forms["en3"] if p3 else forms["base"])
    dosup = None if aux else ("did" if tense == "past" else "does" if p3 else "do")
    first = aux or dosup
    words = []
    if q and not wh_subj:
        if wh:
            words.append(wh)
        if neg and first == "am":
            words += ["am", subj, "not"]
        else:
            words += [NEGC[first] if neg else first, subj]
        words += pre + (rest if aux else [base] + after)
    elif aux:
        words = [subj, NEGC[aux] if neg else aux] + pre + rest
    elif not neg:
        words = [subj] + pre + [fin] + after
    else:
        words = [subj, NEGC[dosup]] + pre + [base] + after
    words += c["tail"]
    return " ".join(w for w in words if w)


def _finish_en(text, question):
    text = text.strip()
    return text[:1].upper() + text[1:] + ("?" if question else ".")


# ---------------------------------------------------------------- realize

def _first_syllable(zh, jp):
    return zh[0], jp.split()[0]


def _need(cond, message):
    if not cond:
        raise SpecError(message() if callable(message) else message)


def realize(spec):
    s = spec
    notes = []
    verb = s.verb
    _need(verb is not None, "a sentence needs a --verb (or an adjective)")
    is_adj = verb["cat"] == "ADJ"
    stative = is_adj or verb.get("stative", False)
    cop = verb.get("cop", False)
    dest = verb.get("dest", False)
    fixed = verb.get("fixed")
    modal, asp, wh = s.modal, s.aspect, s.wh
    time = s.time
    tcls = time["cls"] if time else None
    today = bool(time and time.get("today"))
    adv = s.adv
    name = verb["zh"] + (fixed["zh"] if fixed else "")

    # ---- subject
    if wh == "who":
        subj_zh, subj_jp, subj_en, subj_pl = "邊個", "bin1 go3", "who", False
        subj_entry = None
    else:
        _need(s.subj is not None, "a sentence needs a --subj")
        subj_entry = s.subj
        if is_adj:
            ok = tags(subj_entry) & set(verb["for"]) or (subj_entry["cat"] in ("PRON", "PERSON") and "person" in verb["for"])
            _need(ok, lambda: f"{verb['zh']} ({verb['en']}) describes {'/'.join(verb['for'])}; {subj_entry['zh']} isn't one")
        else:
            _need(subj_entry["cat"] in ("PRON", "PERSON"),
                  lambda: f"{subj_entry['zh']} can't be the subject of {name}: use a person (or an adjective sentence)")
        on_subj = subj_entry["cat"] == "N" and not (s.obj is not None and s.obj["cat"] == "N")
        subj_zh, subj_jp, subj_en, subj_pl = noun_phrase(
            subj_entry, s.det if on_subj else None, None, s.poss if on_subj else None,
            role="subj", definite=subj_entry["cat"] == "N")
        _need(not (s.num and on_subj), "a number + classifier belongs on the object, not the subject")
    p3 = (subj_entry is None) or (subj_entry["cat"] != "PRON" and not subj_pl) or \
         (subj_entry["cat"] == "PRON" and subj_entry["p"] == 3 and not subj_entry["pl"])
    be_form = subj_entry["be"] if subj_entry and subj_entry["cat"] == "PRON" else "is"
    was_form = subj_entry["was"] if subj_entry and subj_entry["cat"] == "PRON" else "was"
    if subj_entry and subj_entry["cat"] == "N":
        p3, be_form, was_form = True, "is", "was"
        if subj_entry.get("plural_en") and not (on_subj and (s.det or s.poss)):
            p3, be_form, was_form = False, "are", "were"

    if cop and not verb.get("prep"):
        _need(not subj_pl, "係 equates two single things: 佢係老師 (he/she is the teacher)")
    # ---- aspect, modal, time
    if modal:
        _need(not is_adj and not cop, lambda: f"a modal ({modal['zh']}) goes before an action verb, not before {verb['zh']}")
        _need(not stative, lambda: f"{verb['zh']} is a state, so it doesn't combine with the modal {modal['zh']}")
        _need(tcls != "past", lambda: f"{modal['zh']} looks forward ({modal['note']}); it doesn't go with a past time word")
        _need(not asp, "a modal and an aspect marker don't combine in this lab (add them in separate sentences)")
    if asp:
        _need(not stative, lambda: f"{verb['zh']} is a state: aspect markers 咗/過/緊 only go on action verbs")
        if asp == "zo2":
            _need(tcls in (None, "past") or today,
                  "咗 marks a completed action: use no time word or a past/'today' one (not 而家 or a future word)")
        if asp == "gwo3":
            _need(tcls is None, "過 means 'at some time in life': it doesn't take a specific time word")
        if asp == "gan2":
            _need(tcls in (None, "now", "past"), "緊 (in progress) needs 而家, a past time word, or none")
    if adv:
        _need(not (adv.get("pl_subj") and not subj_pl and wh != "who"),
              lambda: f"{adv['zh']} ({adv['en']}) needs a plural subject: 我哋, 你哋 or 佢哋")
        _need(not (adv.get("no_aspect") and asp), lambda: f"{adv['zh']} describes habits, so it doesn't go with 咗/過/緊")
        _need(not (adv.get("needs_aspect") and asp != adv["needs_aspect"]), lambda: f"{adv['zh']} goes with 咗")

    # ---- negation
    neg = s.neg
    if neg == "auto":
        if modal and modal.get("neg"):
            neg = "sai2"
        elif asp or verb.get("have") or (tcls == "past" and not stative):
            neg = "mou5"
        else:
            neg = "m4"
    if neg:
        _need(neg in NEG_WORDS, lambda: f"unknown negation {neg!r}")
        if neg == "m4":
            _need(asp != "zo2", "唔 can't negate a completed action: use 冇 (and drop the 咗)")
            _need(not verb.get("have"), "有 is negated by 冇, not 唔有")
            _need(not (modal and modal.get("neg")), lambda: f"{modal['zh']} ('need to') is negated as 唔使 m4 sai2")
            _need(tcls != "past" or stative, "for a past action say 冇 + verb (我尋日冇食飯)")
        if neg == "mou5":
            _need(not (is_adj or cop or modal), "冇 negates 有 and past actions; use 唔 for states, adjectives and modals")
            _need(not stative or verb.get("have"), lambda: f"{verb['zh']} is a state: negate it with 唔")
        if neg == "mei6":
            _need(not stative and not modal and not is_adj, "未 ('not yet') goes with action verbs")
            _need(asp in (None, "zo2"), "未 already means 'not yet done': it doesn't combine with 過 or 緊")
            _need(tcls in (None, "now") or today, "未 takes no time word, or 而家/今日")
            if asp == "zo2":
                notes.append("未 replaces 咗: negative 'not yet' never keeps 咗")
        if neg == "sai2":
            _need(modal and modal.get("neg"), "唔使 is the negative of the modal 要 ('need to')")
        if adv:
            _need(not adv.get("no_neg"), lambda: f"{adv['zh']} doesn't go in a negative sentence")
        if verb.get("have") and neg != "mou5":
            raise SpecError("有 is negated by 冇")
    # ---- question type
    ask = s.ask
    _need(not (ask and wh), "pick --ask or --wh, not both")
    if wh == "why":
        _need(neg, "點解 (why) is only used with negatives in this lab: 點解你唔食飯?")
    if ask == "auto":
        if neg or (asp == "gan2"):
            ask = "part"
        elif asp == "zo2":
            ask = "mei" if (tcls is None or today or tcls == "now") else "yaumou"
        elif asp == "gwo3":
            ask = "yaumou"
        elif tcls == "past" and not stative and not modal:
            ask = "yaumou"
        else:
            ask = "anota"
    if ask in ("anota", "yaumou", "mei"):
        _need(not neg, "A-not-A, 有冇 and 未 questions are already negatives inside: ask the positive sentence")
    if ask == "anota":
        _need(not asp, "A唔A can't carry an aspect marker: use 有冇 + verb (過) or verb + 咗 + 未")
    if ask == "yaumou":
        _need(not stative and not modal and not is_adj, "有冇 + verb asks about past events: not for states, adjectives or modals")
        _need(asp in (None, "zo2", "gwo3"), "有冇 doesn't take 緊: ask with 咩 (--ask part)")
    if ask == "mei":
        _need(not stative and not modal and not is_adj, "…未? asks 'yet?' about actions")
        _need(asp in (None, "zo2"), "…咗…未 only takes 咗")
        _need(tcls in (None, "now") or today, "…咗…未 takes no time word, or 今日/而家")
    _need(ask in (None,) + ASK_KINDS, lambda: f"unknown question type {ask!r}")
    if wh in ("how",):
        _need(not stative and not is_adj and not dest, "點樣 asks about the way an action is done: not for states, adjectives or going")
    if wh == "what":
        _need(not (is_adj or cop or dest or fixed or verb.get("prep")), lambda: f"{name} has no object slot for 乜嘢 to replace")
    if wh in ("where",):
        _need(not is_adj and (dest or verb.get("prep") or verb.get("place") != []), lambda: f"{name} doesn't take a place")
    if wh == "who":
        _need(not is_adj or "person" in verb["for"], lambda: f"邊個 asks about people; {verb['zh']} describes {'/'.join(verb['for'])}")

    # ---- object / place checks
    target = None
    if dest or verb.get("prep"):
        target = s.place or s.obj
        _need(target is not None or wh == "where", lambda: f"{name} needs a place: --place uk1 kei2")
        if target is not None:
            _need(target["cat"] == "PLACE", lambda: f"{name} needs a PLACE")
            allowed = set(verb["obj"])
            _need("place" in allowed or tags(target) & allowed,
                  lambda: f"{name} ({verb['en']}) doesn't take {target['zh']}: it needs {'/'.join(sorted(allowed))}")
        obj = None
        place = None
    else:
        obj, place = s.obj, s.place
        if fixed:
            _need(obj is None, lambda: f"{name} already contains its object; drop --obj")
        elif is_adj:
            _need(obj is None, "adjectives take no object")
        elif obj is None:
            _need(not verb.get("need_obj") or wh == "what", lambda: f"{name} ({verb['en']}) needs an object: --obj")
        else:
            _need(verb.get("obj"), lambda: f"{name} takes no object")
            _need(tags(obj) & set(verb["obj"]),
                  lambda: f"{name} ({verb['en']}) can't take {obj['zh']} ({obj['en']}): it needs {'/'.join(verb['obj'])}")
        if place is not None:
            allowed = verb.get("place") if not is_adj else None
            _need(allowed != [] and not is_adj, lambda: f"{name} doesn't take a 喺 + place phrase")
            _need(allowed is None or tags(place) & set(allowed),
                  lambda: f"{name} doesn't happen at {place['zh']} ({place['en']}): try {'/'.join(allowed or [])}")
    if verb.get("ditrans"):
        _need(s.recip is not None, lambda: f"{verb['zh']} ({verb['en']}) needs a recipient: --recip keoi5")
    else:
        _need(s.recip is None, lambda: f"--recip only goes with 畀/送")
    if s.comp:
        _need(is_adj, "comparison words (比, 一樣, 最, 過, 冇咁) go with an adjective")
        kind, ref = s.comp
        _need(kind in COMP_KINDS, lambda: f"comparison type must be one of {', '.join(COMP_KINDS)}")
        if kind != "zeoi3":
            _need(ref is not None, lambda: f"{kind} needs something to compare with: --comp {kind} ngo5")
            _need(ref["cat"] in ("PRON", "PERSON", "PLACE"), "compare people with people, places with places")
            _need(not wh or wh == "who", "comparisons and question words don't combine in this lab")
            _need(ref is not subj_entry, "compare two different things")
        if neg:
            _need(kind in ("bei2", "jat1joeng6"), "negate comparisons with 唔比 / 唔一樣, or use 冇咁 (--comp gam3)")
        _need(kind != "gam3" or not neg, "冇咁 is already negative")
    if s.det or s.num or s.poss:
        _need(not (s.det and s.num), "use either 呢/嗰/邊 or a number, not both")

    if s.particle:
        part = s.particle
        isq = bool(ask or wh)
        _need(part["kind"] != "q" or isq, lambda: f"{part['zh']} {part['jp']} belongs on questions")
        _need(part["kind"] != "stmt" or not isq, lambda: f"{part['zh']} {part['jp']} ends statements; questions take 呀 or 呢")
        _need(not (part.get("no_neg") and neg), lambda: f"{part['zh']} doesn't go with a negative")
        _need(not (part.get("no_aspect") and asp == part["no_aspect"]), lambda: f"{part['zh']} doesn't follow 咗")
        if part.get("needs") == "change":
            _need(asp == "zo2" or tcls == "now", lambda: f"{part['zh']} marks a change of state: pair it with 咗 or 而家")

    # ---- tense plan for English
    already = bool(adv and adv["zh"] == "已經")
    if stative:
        tense = "past" if tcls == "past" else "fut" if tcls == "future" else "pres"
    elif asp == "zo2":
        tense = "perf" if already or ask == "mei" else "past"
    elif asp == "gwo3":
        tense = "perf"
    elif asp == "gan2":
        tense = "pastprog" if tcls == "past" else "prog"
    elif neg == "mei6":
        tense = "perf"
    elif neg == "mou5":
        tense = "past"
    elif ask == "yaumou":
        tense = "past"
    elif ask == "mei":
        tense = "perf"
    elif tcls == "past":
        tense = "past"
    elif tcls == "future":
        tense = "fut"
    elif tcls == "now" and not modal:
        tense = "prog"
    else:
        tense = "pres"
    if neg == "m4" and tcls == "future" and not stative and not modal:
        tense = "fut"
    if neg == "m4" and tcls == "now" and not modal and not stative:
        tense = "prog"

    # ---- build Cantonese slots
    slots = []

    def add(slot, zh, jp, gloss=""):
        slots.append(Slot(slot, zh, jp, gloss))

    if wh == "why":
        add("WH", "點解", "dim2 gaai2", "why")
    add("SUBJ", subj_zh, subj_jp, subj_en)
    if wh == "when":
        add("TIME", "幾時", "gei2 si4", "when")
    elif time:
        add("TIME", time["zh"], time["jp"], time["en"])
    place_en = ""
    if place is not None or (wh == "where" and not (dest or verb.get("prep"))):
        if wh == "where":
            add("PLACE", "喺邊度", "hai2 bin1 dou6", "where")
        else:
            add("PLACE", "喺" + place["zh"], "hai2 " + place["jp"], place["at"])
            place_en = place["at"]
    if adv:
        add("ADV", adv["zh"], adv["jp"], adv["en"])
    if wh == "how":
        add("MANNER", "點樣", "dim2 joeng2", "how")

    def neg_slot():
        zh, jp = NEG_WORDS[neg]
        add("NEG", zh, jp, "not" if neg != "mei6" else "not yet")

    def adj_word():
        return verb["zh"], verb["jp"]

    obj_en = ""
    obj_slot = None
    if wh == "what" and not (dest or fixed):
        person_obj = obj is not None and obj["cat"] in ("PERSON", "PRON")
        obj_slot = ("邊個", "bin1 go3", "who") if person_obj else ("乜嘢", "mat1 je5", "what")
    elif obj is not None:
        zh, jp, en, _ = noun_phrase(obj, s.det, s.num, s.poss, role="obj")
        obj_slot = (zh, jp, en)
        obj_en = en
    wh_word = {"what": obj_slot[2] if obj_slot else None, "who": None, "where": "where", "when": "when",
               "why": "why", "how": "how"}.get(wh)

    zo_dropped = asp == "zo2" and (neg in ("mou5", "mei6") or ask == "yaumou")
    asp_slot = None
    if asp and not zo_dropped:
        a = next(x for x in LEX["ASPECT"] if x["key"] == asp)
        asp_slot = (a["zh"], a["jp"], a["note"])
    elif asp == "zo2" and neg == "mou5":
        notes.append("冇 replaces 咗: the negative of 咗 never keeps it")

    if is_adj:
        adj_zh, adj_jp = adj_word()
        comp = s.comp
        kind = comp[0] if comp else None
        ref = comp[1] if comp else None
        ref_en = noun_phrase(ref, role="obj")[2] if ref else ""
        if neg and not comp:
            neg_slot()
        if ask == "anota":
            add("VERB", adj_zh + "唔" + adj_zh, f"{adj_jp} m4 {adj_jp}", verb["en"])
        elif comp:
            if kind == "bei2":
                if neg:
                    neg_slot()
                add("COMP", "比" + ref["zh"], "bei2 " + ref["jp"], "than " + ref_en)
                add("VERB", adj_zh, adj_jp, verb["comp"])
            elif kind == "jat1joeng6":
                add("COMP", "同" + ref["zh"], "tung4 " + ref["jp"], "with " + ref_en)
                if neg:
                    neg_slot()
                add("COMP", "一樣", "jat1 joeng6", "the same")
                add("VERB", adj_zh, adj_jp, verb["en"])
            elif kind == "zeoi3":
                add("COMP", "最", "zeoi3", "most")
                add("VERB", adj_zh, adj_jp, verb["sup"])
            elif kind == "gwo3":
                add("VERB", adj_zh, adj_jp, verb["comp"])
                add("COMP", "過" + ref["zh"], "gwo3 " + ref["jp"], "than " + ref_en)
            else:
                add("NEG", "冇", "mou5", "not")
                add("COMP", ref["zh"] + "咁", ref["jp"] + " gam3", "as ... as " + ref_en)
                add("VERB", adj_zh, adj_jp, verb["en"])
        else:
            if not neg and ask != "anota":
                add("DEGREE", "好", "hou2", "(very)")
            add("VERB", adj_zh, adj_jp, verb["en"])
    else:
        if neg and not (ask in ("anota",)):
            if modal and neg == "sai2":
                pass
            else:
                neg_slot()
        if neg == "sai2":
            add("MODAL", "使" if False else modal["neg"]["zh"], modal["neg"]["jp"], "don't need to")
        elif modal:
            if ask == "anota":
                zh, jp = _first_syllable(modal["zh"], modal["jp"])
                add("MODAL", zh + "唔" + modal["zh"], f"{jp} m4 {modal['jp']}", modal["note"])
            else:
                add("MODAL", modal["zh"], modal["jp"], modal["note"])
        if ask == "yaumou":
            add("ASK", "有冇", "jau5 mou5", "did you...")
        if ask == "anota" and not modal:
            if verb.get("have"):
                add("VERB", "有冇", "jau5 mou5", "have?")
            else:
                zh, jp = _first_syllable(verb["zh"], verb["jp"])
                tail_zh = verb["zh"] + (fixed["zh"] if fixed else "")
                tail_jp = verb["jp"] + (" " + fixed["jp"] if fixed else "")
                add("VERB", zh + "唔" + tail_zh, f"{jp} m4 {tail_jp}", verb["en"])
        elif verb.get("have") is None or ask != "anota":
            add("VERB", verb["zh"], verb["jp"], verb["en"])
        if asp_slot:
            add("ASPECT", *asp_slot)
        if fixed and not (ask == "anota" and not modal):
            add("OBJ", fixed["zh"], fixed["jp"], "(built into the verb)")
        if dest or verb.get("prep"):
            if target is not None:
                add("PLACE", target["zh"], target["jp"], target["to"] if dest else target["at"])
            else:
                add("PLACE", "邊度", "bin1 dou6", "where")
        elif obj_slot:
            add("OBJ", *obj_slot)
        if s.recip is not None:
            r_zh, r_jp, r_en, _ = noun_phrase(s.recip, role="obj")
            add("RECIP", r_zh, r_jp, "to " + r_en)
    if ask == "mei":
        add("ASK", "未", "mei6", "yet?")
    if ask == "part":
        add("PARTICLE", "咩", "me1", "(surprised/doubtful)")
    if s.particle:
        add("PARTICLE", s.particle["zh"], s.particle["jp"], s.particle["note"])
        notes.append(f"{s.particle['zh']} {s.particle['jp']}: {s.particle['note']}")

    # ---- English
    tail = []
    obj_phrase = obj_en
    if wh == "what" and not (dest or fixed):
        obj_phrase = ""
    if s.recip is not None:
        r_en = noun_phrase(s.recip, role="obj")[2]
        obj_phrase = f"{obj_phrase} to {r_en}".strip()
    if cop and not verb.get("prep"):
        obj_phrase = noun_phrase(obj, role="obj")[2] if obj is not None else ""
    if is_adj:
        comp = s.comp
        if comp:
            kind, ref = comp
            ref_en = noun_phrase(ref, role="obj")[2] if ref else ""
            tail = {"bei2": [verb["comp"], "than", ref_en],
                    "gwo3": [verb["comp"], "than", ref_en],
                    "jat1joeng6": ["as", verb["en"], "as", ref_en],
                    "gam3": ["as", verb["en"], "as", ref_en],
                    "zeoi3": [verb["sup"]]}[kind]
        else:
            tail = [verb["en"]]
    elif dest:
        if target is not None and wh != "where":
            tail = [target["to"] if verb["zh"] != "返" or target["to"] == "home" else target["to"]]
        tail = [t for t in tail]
    elif verb.get("prep"):
        tail = [target["at"]] if target is not None and wh != "where" else []
    else:
        tail = [obj_phrase]
    if adv and adv["pos"] == "end":
        tail.append(adv["en"])
    if place is not None and wh != "where" and not dest and not verb.get("prep") and not is_adj:
        tail.append(place_en)
    if asp == "gwo3" and neg != "mou5":
        tail.append("before")
    if neg == "mei6" or ask == "mei":
        tail.append("yet")
    if wh != "when" and time:
        tail.append(time["en"])
    pre = []
    either = False
    if adv and adv["pos"] == "pre":
        if adv["zh"] == "都" and neg:
            either = True
        else:
            pre.append(adv["en"])
    if either:
        tail.insert(max(len(tail) - (1 if time and wh != "when" else 0), 0), "either")
    plan = dict(
        subj=subj_en, p3=p3, be=be_form, was=was_form, tense=tense,
        neg=bool(neg) and ask != "part" or (bool(neg) and ask == "part"),
        kind="be" if (cop or is_adj) else "lex", modal=modal if not is_adj else None,
        forms=None if (cop or is_adj) else {
            "base": verb["en"], "en3": verb.get("en3", verb["en"]), "past": verb.get("past", verb["en"]),
            "pp": verb.get("pp", verb["en"]), "ing": verb.get("ing", verb["en"])},
        pre=pre, tail=[t for t in tail if t], never=(asp == "gwo3" and neg == "mou5"),
        q=None, wh=wh_word if wh in ("what", "where", "when", "why", "how") else None, wh_subj=wh == "who",
    )
    if neg == "sai2":
        plan["modal"] = dict(modal, head="need", head3="needs", comp="to", aux=None)
    if ask in ("anota", "yaumou", "mei"):
        plan["q"] = "yn"
    elif wh:
        plan["q"] = "wh"
    if tense == "past" and cop:
        plan["tense"] = "past"
    text = english(plan)
    question = bool(ask or wh or s.det == "bin1")
    en = _finish_en(text, question)
    if ask == "part":
        notes.append("咩 me1 turns a statement into a surprised/doubtful question")
    if is_adj and not neg and not s.comp and ask != "anota":
        notes.append("好 hou2 is the default degree word: 佢好忙 is just 'he/she is busy', not necessarily 'very busy'")

    zh = "".join(x.zh for x in slots)
    jp = " ".join(x.jp for x in slots)
    return Result(slots, zh, jp.replace("  ", " "), en, notes)


# ---------------------------------------------------------------- slot table

def slot_table(result):
    rows = [(x.name, x.zh, x.jp, x.gloss) for x in result.slots]
    return audio.table(rows, ("slot", "characters", "jyutping", "English"))


# ---------------------------------------------------------------- random specs for drill/dump

PEOPLE = LEX["PRON"] + LEX["PERSON"]
ACTION_V = [v for v in LEX["V"] if not v.get("stative") and not v.get("cop")]
STATE_V = [v for v in LEX["V"] if v.get("stative") and not v.get("cop")]
COP_V = [v for v in LEX["V"] if v.get("cop")]
NOUNS = LEX["N"]
CHAPTERS = (6, 7, 8, 9, 10, 11, 12)


def _compatible_objects(verb):
    if verb.get("dest") or verb.get("prep"):
        return LEX["PLACE"]
    if verb.get("fixed"):
        return []
    wanted = set(verb.get("obj") or [])
    pool = [n for n in NOUNS + LEX["PERSON"] + LEX["PRON"] if tags(n) & wanted]
    return pool


def _base_spec(rng, kind=None):
    kind = kind or rng.choice(["act", "act", "act", "state", "adj", "cop"])
    sp = Spec(subj=rng.choice(PEOPLE))
    if kind == "adj":
        sp.verb = rng.choice(LEX["ADJ"])
        pool = [e for e in PEOPLE + NOUNS + LEX["PLACE"] if tags(e) & set(sp.verb["for"])]
        sp.subj = rng.choice(pool)
        if sp.subj["cat"] == "PRON" and sp.subj["pl"]:
            sp.subj = rng.choice(PEOPLE)
    else:
        sp.verb = rng.choice({"act": ACTION_V, "state": STATE_V, "cop": COP_V}[kind])
        pool = _compatible_objects(sp.verb)
        if sp.verb.get("dest") or sp.verb.get("prep"):
            allowed = set(sp.verb["obj"])
            pool = [p for p in pool if "place" in allowed or tags(p) & allowed]
            sp.place = rng.choice(pool)
        elif pool and (sp.verb.get("need_obj") or rng.random() < 0.7):
            pool = [p for p in pool if p["cat"] == "N" or p["zh"][0] != sp.subj["zh"][0]]
            sp.obj = rng.choice(pool)
        if sp.verb.get("cop") and not sp.verb.get("prep"):
            sp.obj = rng.choice([p for p in LEX["PERSON"] if "role" in p["tags"]])
        if sp.verb.get("ditrans"):
            sp.recip = rng.choice([p for p in PEOPLE if p["zh"][0] != sp.subj["zh"][0] and
                                   not (sp.obj and sp.obj["zh"][0] == p["zh"][0])])
        if not sp.verb.get("dest") and not sp.verb.get("prep") and sp.verb.get("place") != [] and rng.random() < 0.5:
            allowed = sp.verb.get("place")
            places = [p for p in LEX["PLACE"] if allowed is None or tags(p) & set(allowed)]
            if places:
                sp.place = rng.choice(places)
    if rng.random() < 0.5:
        sp.time = rng.choice(LEX["TIME"])
    return sp


def random_spec(rng, chapter):
    for _ in range(400):
        sp = _base_spec(rng)
        if chapter == 7:
            if rng.random() < 0.5:
                sp.neg = "auto"
            else:
                sp.ask = "auto"
        elif chapter == 8:
            sp.wh = rng.choice(["what", "who", "where", "when", "why", "how"])
            if sp.wh == "why":
                sp.neg = "auto"
        elif chapter == 9:
            if sp.obj is not None and sp.obj["cat"] == "N":
                kind = rng.choice(["det", "num", "poss"])
                if kind == "det":
                    sp.det = rng.choice(list(DETS))
                elif kind == "num":
                    sp.num = rng.choice(list(NUMS))
                else:
                    sp.poss = rng.choice([p for p in LEX["PRON"] if not p["pl"]])
            elif sp.verb["cat"] == "ADJ" and sp.subj["cat"] == "N":
                if rng.random() < 0.5:
                    sp.det = rng.choice(list(DETS))
                else:
                    sp.poss = rng.choice([p for p in LEX["PRON"] if not p["pl"]])
            else:
                continue
        elif chapter == 10:
            sp.aspect = rng.choice(["zo2", "gwo3", "gan2"])
            if rng.random() < 0.3:
                sp.neg = "auto"
            elif rng.random() < 0.3:
                sp.ask = "auto"
        elif chapter == 11:
            sp.particle = rng.choice(LEX["PARTICLE"])
            if sp.particle["kind"] in ("q", "both"):
                sp.ask = "auto" if rng.random() < 0.5 else None
                if sp.ask is None:
                    sp.wh = rng.choice(["what", "where", "when", "who"])
        elif chapter == 12:
            roll = rng.random()
            if roll < 0.5:
                sp.verb = rng.choice(LEX["ADJ"])
                pool = [e for e in PEOPLE + LEX["PLACE"] if tags(e) & set(sp.verb["for"]) or
                        (e["cat"] in ("PRON", "PERSON") and "person" in sp.verb["for"])]
                if not pool:
                    continue
                sp.subj = rng.choice([p for p in pool if p.get("pl") is not True] or pool)
                sp.obj = sp.place = sp.recip = None
                kind = rng.choice(COMP_KINDS)
                refs = [p for p in pool if p["zh"][0] != sp.subj["zh"][0] and p["cat"] == sp.subj["cat"]]
                if not refs:
                    continue
                ref = rng.choice(refs)
                sp.comp = (kind, None if kind == "zeoi3" else ref)
                sp.time = None
            elif roll < 0.8:
                sp.modal = rng.choice(LEX["MODAL"])
                sp.verb = rng.choice(ACTION_V)
                pool = _compatible_objects(sp.verb)
                sp.obj = rng.choice(pool) if pool and not sp.verb.get("fixed") and not sp.verb.get("dest") else None
                sp.place = rng.choice(LEX["PLACE"]) if sp.verb.get("dest") else sp.place
                if rng.random() < 0.3:
                    sp.neg = "auto"
            else:
                sp.adv = rng.choice(LEX["ADV"])
                if sp.adv.get("pl_subj"):
                    sp.subj = rng.choice([p for p in LEX["PRON"] if p["pl"]])
        try:
            if sp.verb.get("fixed") is None and sp.verb["cat"] == "V" and sp.obj is None and sp.verb.get("need_obj") \
                    and sp.wh != "what":
                continue
            realize(sp)
            return sp
        except SpecError:
            continue
    raise RuntimeError(f"could not build a chapter {chapter} sentence")


# ---------------------------------------------------------------- CLI

def _parse_entry(cats, words, slot):
    if words is None:
        return None
    hit = lookup(cats, words, slot)
    return hit


def spec_from_args(args):
    s = Spec()
    s.subj = _parse_entry(("PRON", "PERSON", "N", "PLACE"), args.subj, "subj")
    s.time = _parse_entry(("TIME",), args.time, "time")
    s.place = _parse_entry(("PLACE",), args.place, "place")
    s.adv = _parse_entry(("ADV",), args.adv, "adv")
    s.modal = _parse_entry(("MODAL",), args.modal, "modal")
    s.particle = _parse_entry(("PARTICLE",), args.particle, "particle")
    s.recip = _parse_entry(("PRON", "PERSON"), args.recip, "recip")
    s.poss = _parse_entry(("PRON",), args.poss, "poss")
    obj = _parse_entry(("N", "PERSON", "PRON", "PLACE"), args.obj, "obj")
    verbs = _parse_entry(("V", "ADJ"), args.verb, "verb")
    if isinstance(verbs, list):
        s.verb = verbs[0]
        if obj is not None and not isinstance(obj, list):
            for cand in verbs:
                if cand.get("obj") and tags(obj) & set(cand["obj"]):
                    s.verb = cand
                    break
    else:
        s.verb = verbs
    for slot in ("subj", "time", "place", "adv", "modal", "particle", "recip", "poss"):
        value = getattr(s, slot)
        if isinstance(value, list):
            setattr(s, slot, value[0])
    s.obj = obj[0] if isinstance(obj, list) else obj
    if args.aspect:
        key = _key(" ".join(args.aspect))
        match = [a for a in LEX["ASPECT"] if key in (a["key"], a["zh"], a["jp"])]
        if not match:
            raise SpecError("--aspect must be zo2/咗, gwo3/過 or gan2/緊")
        s.aspect = match[0]["key"]
    s.neg = {None: None, "auto": "auto"}.get(args.neg, args.neg)
    if args.neg is not None and args.neg not in ("auto", "m4", "mou5", "mei6", "sai2"):
        zh = {"唔": "m4", "冇": "mou5", "未": "mei6", "唔使": "sai2"}
        if args.neg in zh:
            s.neg = zh[args.neg]
        else:
            raise SpecError("--neg takes m4, mou5, mei6, sai2 (or no value to choose automatically)")
    s.ask = args.ask
    if args.wh:
        keys = [w["key"] for w in LEX["WH"]]
        if args.wh not in keys:
            raise SpecError(f"--wh takes one of {', '.join(keys)}")
        s.wh = args.wh
    if args.comp:
        kind = args.comp[0]
        ref = _parse_entry(("PRON", "PERSON", "PLACE"), args.comp[1:], "comp") if len(args.comp) > 1 else None
        if isinstance(ref, list):
            ref = ref[0]
        s.comp = (kind, ref)
    s.det = args.det
    s.num = args.num
    if s.det and s.det not in DETS:
        raise SpecError("--det takes ni1 (呢), go2 (嗰) or bin1 (邊)")
    if s.num and s.num not in NUMS:
        raise SpecError("--num takes 1-5")
    return s


def show(result):
    print(slot_table(result))
    print()
    print(f"  {result.jp}")
    print(f"  {result.zh}")
    print(f"  {result.en}")
    for note in result.notes:
        print(f"  note: {note}")


def cmd_build(args):
    try:
        result = realize(spec_from_args(args))
    except SpecError as err:
        print(f"type error: {err}", file=sys.stderr)
        return 2
    show(result)
    if args.speak:
        audio.say(result.zh)
    return 0


def run_drill(rng, chapters, n, ask, show_out, speak=None):
    """Core of the drill loop, testable with fake io: ask() returns reply text or None."""
    got = 0
    done = 0
    for _ in range(n):
        chapter = rng.choice(chapters)
        result = realize(random_spec(rng, chapter))
        show_out(f"\n[ch {chapter}] Say in Cantonese: {result.en}")
        if ask("  (press Enter to reveal) ") is None:
            break
        show_out(slot_table(result))
        show_out(f"  {result.jp}\n  {result.zh}")
        for note in result.notes:
            show_out(f"  note: {note}")
        if speak:
            speak(result.zh)
        reply = ask("  Did you get it? [y/n] ")
        if reply is None:
            break
        done += 1
        got += reply.strip().lower().startswith("y")
    return got, done


def cmd_drill(args):
    chapters = [args.chapter] if args.chapter else list(CHAPTERS)
    rng = random.Random(args.seed)
    if not audio.interactive(args.stdin):
        return 2
    got, done = run_drill(rng, chapters, args.n, audio.ask, print, audio.say if args.speak else None)
    print(f"\n{got}/{done} correct.")
    return 0


def cmd_dump(args):
    rng = random.Random(args.seed)
    lines = ["# Generated sentences", "", "::: ex"]
    for i in range(args.n):
        chapter = CHAPTERS[i % len(CHAPTERS)]
        r = realize(random_spec(rng, chapter))
        lines.append(f"{r.zh} | {r.jp} | {r.en}")
    lines.append(":::")
    print("\n".join(lines))
    return 0


def make_parser():
    p = argparse.ArgumentParser(description="Build and drill Cantonese sentences from typed slots.")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="fill the slots, get the sentence")
    for slot in ("subj", "time", "place", "verb", "obj", "modal", "aspect", "adv", "particle", "recip", "poss"):
        b.add_argument(f"--{slot}", nargs="+", metavar="WORD", help=f"{slot.upper()} slot (jyutping or characters)")
    b.add_argument("--neg", nargs="?", const="auto", help="negate: m4, mou5, mei6, sai2 (default: choose)")
    b.add_argument("--ask", nargs="?", const="auto", choices=("auto",) + ASK_KINDS, help="yes/no question type")
    b.add_argument("--wh", help="question word replacing a slot: what who where when why how")
    b.add_argument("--comp", nargs="+", metavar="KIND REF", help="bei2|jat1joeng6|zeoi3|gwo3|gam3 [reference]")
    b.add_argument("--det", help="ni1/go2/bin1 + classifier before the object (or subject noun)")
    b.add_argument("--num", help="1-5 + classifier before the object")
    b.add_argument("--speak", action="store_true", help="say the result aloud (macOS)")
    b.set_defaults(func=cmd_build)
    d = sub.add_parser("drill", help="English prompt -> you say it -> reveal")
    d.add_argument("--chapter", type=int, choices=CHAPTERS)
    d.add_argument("--n", type=int, default=10)
    d.add_argument("--seed", type=int)
    d.add_argument("--speak", action="store_true")
    d.add_argument("--stdin", action="store_true", help="read answers from piped stdin")
    d.set_defaults(func=cmd_drill)
    m = sub.add_parser("dump", help="print generated sentences as a validator-ready ::: ex block")
    m.add_argument("--n", type=int, default=200)
    m.add_argument("--seed", type=int, default=1)
    m.set_defaults(func=cmd_dump)
    return p


def main(argv=None):
    args = make_parser().parse_args(argv)
    try:
        return args.func(args)
    except SpecError as err:
        print(f"type error: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
