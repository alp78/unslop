#!/usr/bin/env python3
"""Compare the facts of a text before and after a rewrite.

    facts.py BEFORE AFTER [--source FILE...] [--json]

BEFORE and AFTER are two files, or two folders with the same file names (for a
site: a copy of the built pages taken before the edit, and the new build). It
reads the same formats as scan.py, writes nothing and uses no network.

  ADDED    in the rewrite and nowhere in the original. Each one needs a source
           you can name. This is where an invented figure or client shows up.
  SOURCED  added as well, but found in a document given with --source.
  LOST     in the original and gone from the rewrite. Each one needs a reason.
  SHIFT    negations, limits, degrees of certainty and duties that moved, with
           the original sentences that have no counterpart any more. The new
           wording may claim more, or less, than the original did.

Exit code 1 when something was added, when a number, date or quotation was
lost, or when a file exists on one side only. Exit code 2 when a text could not
be read: nothing was compared, which is not the same as no difference.
Presence is all it checks: a number can survive next to the wrong claim. SHIFT
counts words, so « ne doit pas » turned into « sans droit de » can raise it for
nothing, and two changes can cancel out: read the sentences it prints.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scan import EXT, language, load, sentences  # noqa: E402

UNITS = r"(?:%|‰|CHF|EUR|USD|€|\$|£|Fr\.?|[kMGT]?o\b|[KMGT]B\b|km|m²|kWh?|MWh|ms|h\b)"
NUMWORDS = {
    "fr": "deux trois quatre cinq six sept huit neuf dix onze douze quinze vingt trente quarante cinquante soixante cent mille moitié tiers quart double",
    "en": "two three four five six seven eight nine ten eleven twelve fifteen twenty thirty forty fifty sixty hundred thousand half third quarter twice double",
}
SHIFTS = {
    "fr": {"negation": r"\b(?:ne|ni|sans|aucune?|jamais|rien|interdi\w+)\b|\bn['’]",
           "limit": r"\b(?:sauf|hors|hormis|excepté(?:e|s|es)?|(?<!sans )exception|seule?s?|seulement|uniquement|au (?:moins|plus)|jusqu['’]|maximum|minimum|à moins (?:de\b|du\b|d['’]|que\b|qu['’])|tant (?:que\b|qu['’])|à condition|sous réserve|à défaut|faute de|dans la limite|si|lorsque|environ|près de|presque|la plupart|certaine?s)(?:\b|(?<=['’]))",
           "certainty": r"\b(?:peut|peuvent|pourrai(?:t|ent)|devrai(?:t|ent)|semble(?:nt)?|probablement|prévu(?:e|s|es)?|estimé(?:e|s|es)?|proposé(?:e|s|es)?)\b",
           "duty": r"\b(?:doit|doivent|oblige(?:nt)?|obligatoire|interdit(?:e|s)?|exige(?:nt)?|impose(?:nt)?)\b"},
    "en": {"negation": r"\b(?:not|no|never|none|nobody|nothing|without|nor|cannot|forbidden|prohibited)\b|n['’]t\b",
           "limit": r"\b(?:except|unless|until|only|excluding|apart from|other than|subject to|as long as|at (?:least|most)|up to|maximum|minimum|provided|if|when|about|around|nearly|almost|most|some)\b",
           "certainty": r"\b(?:may|might|could|should|seems?|probably|likely|planned|estimated|proposed|expected)\b",
           "duty": r"\b(?:must|shall|has to|have to|required|mandatory|forbidden|prohibited)\b"},
}
MONTHS = r"janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre|january|february|march|april|may|june|july|august|september|october|november|december"


NOT = r"(?:pas|plus|jamais|rien|aucune?|personne|point|ni|guère)\b"


def plain(t: str) -> str:
    """Rewrite the turns whose negation word does not deny: « ne garde que » limits, « à moins qu'il ne » is a set phrase."""
    t = re.sub(rf"\bn(?:e\s+|['’])((?:(?!{NOT})[\w-]+\s+){{1,4}})qu(?:e\b|['’])", r"\1seulement ", t, flags=re.I)
    t = re.sub(rf"(\b(?:à moins|avant) qu(?:e\b|['’])[^.;:,]{{0,60}}?)\bn(?:e\s+|['’])(?!(?:[\w-]+\s+){{1,2}}{NOT})", r"\1", t, flags=re.I)
    return re.sub(r"\b(?:no|not) (?:more|later|longer) than\b", "at most", t, flags=re.I)


def number(raw: str) -> str:
    """1 284, 1'284, 1’284 and 1,284 are one number; 76,8 and 76.8 as well."""
    s = re.sub(r"(?<=\d)[\s'’](?=\d{3}\b)", "", raw)
    s = re.sub(r"(?<=\d)[.,](?=\d{3}(?:\D|$))(?!\d{3}[.,]?\d{0,2}$)", "", s) if re.search(r"\d[.,]\d{3}[.,]", s) else s
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+", s):
        s = s.replace(",", "")
    s = s.replace(",", ".")
    return re.sub(r"\.0+$", "", s)


def facts(text: str, lang: str) -> dict[str, Counter]:
    text = re.sub(r"\[(?:TO COMPLETE|À COMPLÉTER)\b[^\]]*\]", " ", text)      # a gap left on purpose is not a fact
    out: dict[str, Counter] = {k: Counter() for k in ("quotation", "link", "e-mail", "date", "number", "name", "number word")}
    t = re.sub(r"\s+", " ", text.replace("\u00a0", " ").replace("\u202f", " "))
    for q in re.findall(r"«\s*([^»]{12,400}?)\s*»|“([^”]{12,400})”", t):
        out["quotation"][(q[0] or q[1]).strip().replace("’", "'")] += 1
    for u in re.findall(r"https?://[^\s)\]>\"'»]+", t):
        out["link"][u.rstrip(".,;")] += 1
    t = re.sub(r"https?://\S+", " ", t)
    for m in re.findall(r"[\w.+-]+@[\w-]+\.[\w.]+", t):
        out["e-mail"][m.lower()] += 1
    t = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", " ", t)
    dates = rf"\b\d{{1,2}}\.\d{{1,2}}\.\d{{2,4}}\b|\b\d{{4}}-\d{{2}}-\d{{2}}\b|\b(?:\d{{1,2}}(?:er|st|nd|rd|th)?\s+)?(?:{MONTHS})\s+\d{{4}}\b|\b\d{{1,2}}(?:er)?\s+(?:{MONTHS})\b|\b(?:{MONTHS})\s+\d{{1,2}}(?:,\s*\d{{4}})?\b"
    for m in re.findall(dates, t, re.I):
        out["date"][re.sub(r"(?<=\d)(?:er|st|nd|rd|th)\b", "", m.lower())] += 1
    t = re.sub(dates, " ", t, flags=re.I)
    for m in re.finditer(r"(?<![\w.])\d+(?:[\s'’]\d{3}\b)*(?:[.,]\d+)*", t):
        near = t[max(0, m.start() - 5):m.end() + 5]
        unit = re.search(UNITS, near)
        out["number"][number(m[0]) + (" " + unit[0].strip(".") if unit and unit[0] in ("%", "‰") else "")] += 1
    for w in re.findall(r"\b(?:" + "|".join(NUMWORDS[lang].split()) + r")\b", t, re.I):
        out["number word"][w.lower()] += 1
    for s in (x for line in text.replace("\u00a0", " ").split("\n") for x in sentences(re.sub(r"https?://\S+|[\w.+-]+@\S+", " ", line))):
        first = True
        for m in re.finditer(r"\b[A-ZÀ-Ý][\w&+.-]*(?:\s+(?:de |du |des |of |the )?[A-ZÀ-Ý0-9][\w&+.-]*)*", s):
            w = re.sub(r"^(?:CHF|EUR|USD|Fr)\b[\s\d.,'’]*", "", m[0]).strip(".- ")
            solo = first and m.start() < 3 and " " not in w and not re.search(r"[A-Z].*[A-Z]|\d", w)
            first = False
            if not solo and len(w) > 1:
                out["name"][re.sub(r"^(?:Le|La|Les|Un|Une|Des|The|A|An|In|On|At|En|Pour|Avec|With|For)\s+", "", w)] += 1
    return out


def orphans(a: str, b: str, rx_a: str, rx_b: str) -> list[str]:
    """Original sentences that carry the marker and match no marked sentence of the rewrite."""
    key = lambda s: {w for w in re.findall(r"[a-zà-ÿ0-9]{4,}", s.lower())}
    after = [key(s) for line in b.split("\n") for s in sentences(line) if re.search(rx_b, plain(s), re.I)]
    out = []
    for line in a.split("\n"):
        for s in sentences(line):
            k = key(s)
            if k and re.search(rx_a, plain(s), re.I) and not any(len(k & x) >= max(2, 0.4 * min(len(k), len(x))) for x in after):
                out.append(s.strip())
    return out


def compare(a: str, b: str, sources: str = "") -> dict:
    known = lambda x: x if x in SHIFTS else "en"
    lang, after = known(language(a)), known(language(b, language(a)))
    fa, fb = facts(a, lang), facts(b, after)
    low_a, low_b = re.sub(r"\s+", " ", a.lower()), re.sub(r"\s+", " ", b.lower())
    added, lost, sourced = {}, {}, {}
    known_facts = facts(sources, known(language(sources, lang))) if sources else None
    low_s = re.sub(r"\s+", " ", sources.lower())
    for k in fa:
        plus = [x for x in fb[k] if x not in fa[k]]
        minus = [x for x in fa[k] if x not in fb[k]]
        if k == "name":      # a name that merely moved to or from the start of a sentence did not change
            plus = [x for x in plus if x.lower() not in low_a]
            minus = [x for x in minus if x.lower() not in low_b]
        if known_facts:
            found = [x for x in plus if x in known_facts[k] or (k in ("name", "number word") and x.lower() in low_s)]
            plus = [x for x in plus if x not in found]
            if found:
                sourced[k] = sorted(found)
        if plus:
            added[k] = sorted(plus)
        if minus:
            lost[k] = sorted(minus)
    wa, wb = max(1, len(a.split())), max(1, len(b.split()))
    shift = {}
    for k, rx in SHIFTS[lang].items():
        x, y = len(re.findall(rx, plain(a), re.I)), len(re.findall(SHIFTS[after][k], plain(b), re.I))
        least = 1 if wa < 400 else 2      # in a short text one lost "not" is the whole meaning
        if abs(x - y) >= least and abs(x / wa - y / wb) * wa >= max(0.7 * least, 0.25 * max(x, y)):
            shift[k] = {"before": x, "after": y, "gone": orphans(a, b, rx, SHIFTS[after][k])[:6] if x > y else []}
    return {"added": added, "sourced": sourced, "lost": lost, "shift": shift, "words": [wa, wb]}


def text_of(target: str) -> str:
    out = []
    for b in load(target):
        w = re.findall(r"[^\W\d_]{3,}", b.text)
        capitals = b.kind == "title" and len(w) > 1 and sum(x[0].isupper() for x in w) / len(w) > 0.7
        out.append(b.text.capitalize() if capitals else b.text)      # Title Case Hides The Real Names
    if not out:
        raise ValueError("no readable text")
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--source", nargs="+", default=[], help="documents the rewrite may take facts from")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        sources = "\n".join(text_of(x) for x in a.source)
    except Exception as e:
        print(f"NOT COMPARED, a source cannot be read: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    pairs, alone, unread = [(a.before, a.after, a.after)], 0, []
    before, after = Path(a.before), Path(a.after)
    if before.is_dir() and after.is_dir():
        rel = lambda d: {str(f.relative_to(d)) for f in d.rglob("*") if f.suffix.lower() in EXT}
        x, y = rel(before), rel(after)
        for gone in sorted(x - y):
            print(f"ONLY BEFORE: {gone}", file=sys.stderr if a.json else sys.stdout)
        for new in sorted(y - x):
            print(f"ONLY AFTER: {new}", file=sys.stderr if a.json else sys.stdout)
        pairs, alone = [(str(before / f), str(after / f), f) for f in sorted(x & y)], len(x ^ y)
        if not pairs:
            unread.append("the two folders have no file name in common")
    code, res = 0, {}
    for p, q, name in pairs:
        try:
            r = compare(text_of(p), text_of(q), sources)
        except Exception as e:
            unread.append(f"{name}: {type(e).__name__}: {e}")
            continue
        res[name] = r
        if r["added"] or set(r["lost"]) & {"number", "date", "quotation"}:
            code = 1
        if a.json or not (r["added"] or r["sourced"] or r["lost"] or r["shift"]):
            continue
        print(f"\n== {name}  ({r['words'][0]} -> {r['words'][1]} words)")
        for label, d in (("ADDED", r["added"]), ("SOURCED", r["sourced"]), ("LOST", r["lost"])):
            for k, v in d.items():
                print(f"  {label:7} {k}: " + " | ".join(x[:80] for x in v[:20]) + (f" and {len(v) - 20} more" if len(v) > 20 else ""))
        for k, v in r["shift"].items():
            print(f"  SHIFT   {k}: {v['before']} -> {v['after']}")
            for s in v["gone"]:
                print(f"            gone: {s[:170]}")
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    elif res and not any(r["added"] or r["sourced"] or r["lost"] or r["shift"] for r in res.values()):
        print(f"no fact added, lost or shifted in the {len(res)} text{'s' if len(res) > 1 else ''} compared")
    if alone:
        print(f"{alone} file{'s' if alone > 1 else ''} on one side only", file=sys.stderr if a.json else sys.stdout)
    for u in unread:
        print(f"NOT COMPARED: {u}", file=sys.stderr if a.json else sys.stdout)
    return 2 if unread else 1 if alone else code


if __name__ == "__main__":
    sys.exit(main())
