#!/usr/bin/env python3
"""Find candidate slop in finished text, French or English.

    scan.py TARGET... [--lang fr|en] [--max 4] [--json] [--rank]

TARGET is a file (.md .mdx .html .txt .docx), a folder, a glob, or - for
standard input. The script reads those files and prints. It writes nothing,
uses no network and starts no other program.

Three sections come out for each text:
  fix      wording that is almost never worth keeping
  judge    wording that is fine once and a habit in numbers
  repeats  frames the text uses again and again, whatever the words: this is
           what catches a habit nobody has listed yet, your own repairs included

A finding is a candidate. Quotations and code are masked. The script cannot
see an empty argument, an invented fact or a cold opening: read the text.

Exit code 2 when a text could not be read: nothing is known about that text,
which is not the same as a clean one.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import glob
import html
import json
import os
import re
import statistics
import sys
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET

EXT = {".md", ".mdx", ".markdown", ".html", ".htm", ".txt", ".docx"}
SKIP_DIRS = {"node_modules", ".git", ".venv", "__pycache__", "_astro"}
A = "['’]"


@dataclass
class Block:
    kind: str   # title, para, item, cell, quote
    text: str
    line: int = 0
    level: int = 0


# ------------------------------------------------------------------ reading

def clean(t: str) -> str:
    t = html.unescape(t).replace("\u00a0", " ").replace("\u202f", " ")
    return re.sub(r"\s+", " ", t).strip()


def md_inline(t: str) -> str:
    t = re.sub(r"!\[([^\]]*)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"\[\^[^\]]+\]:?", "", t)
    t = re.sub(r"</?[A-Za-z][^>]*>", " ", t)
    return t


def read_markdown(src: str) -> list[Block]:
    out: list[Block] = []
    lines = src.split("\n")
    i, buf, start = 0, [], 0
    if lines and lines[0].strip() == "---":
        for j in range(1, min(len(lines), 60)):
            if lines[j].strip() == "---":
                for k in range(1, j):
                    m = re.match(r"(title|description|summary)\s*:\s*(.+)$", lines[k])
                    if m:
                        out.append(Block("title" if m[1] == "title" else "para", clean(m[2].strip("\"' ")), k + 1, 1))
                i = j + 1
                break

    def flush():
        nonlocal buf
        if buf:
            out.append(Block("para", clean(md_inline(" ".join(buf))), start))
            buf = []

    fence = False
    while i < len(lines):
        raw, s = lines[i], lines[i].strip()
        i += 1
        if s.startswith(("```", "~~~")):
            flush()
            fence = not fence
            continue
        if fence or re.match(r"(import|export)\s.+", s):
            continue
        if not s or re.fullmatch(r"[-*_]{3,}", s):
            flush()
            continue
        if m := re.match(r"(#{1,6})\s+(.*)", s):
            flush()
            out.append(Block("title", clean(md_inline(m[2])), i, len(m[1])))
        elif s.startswith("|"):
            flush()
            if not re.fullmatch(r"\|[\s:|-]+\|?", s):
                out += [Block("cell", clean(md_inline(c)), i) for c in s.strip("|").split("|") if c.strip()]
        elif s.startswith(">"):
            flush()
            out.append(Block("quote", clean(md_inline(s.lstrip("> "))), i))
        elif m := re.match(r"(?:[-*+]|\d+[.)])\s+(.*)", s):
            flush()
            out.append(Block("item", clean(md_inline(m[1])), i, len(raw) - len(raw.lstrip())))
        else:
            if not buf:
                start = i
            buf.append(s)
    flush()
    return [b for b in out if b.text]


class Page(HTMLParser):
    DROP = {"script", "style", "svg", "noscript", "template", "code", "pre", "nav", "footer", "select"}
    KIND = {**{f"h{n}": "title" for n in range(1, 7)}, "p": "para", "li": "item", "td": "cell", "th": "cell",
            "dt": "item", "dd": "para", "figcaption": "para", "summary": "title", "blockquote": "quote"}
    BREAK = {"div", "section", "article", "main", "ul", "ol", "table", "tr", "br", "header", "figure", "button", "label"}

    def __init__(self, only_main: bool):
        super().__init__(convert_charrefs=True)
        self.only_main, self.in_main, self.drop = only_main, 0, 0
        self.out: list[Block] = []
        self.stack: list[str] = []
        self.buf, self.line, self.edge = "", 1, False

    def flush(self):
        t = clean(self.buf)
        self.buf = ""
        if t and (self.in_main or not self.only_main):
            tag = next((x for x in reversed(self.stack) if x in self.KIND), None)
            kind = self.KIND.get(tag, "para")
            self.out.append(Block(kind, t, self.line, int(tag[1]) if kind == "title" and tag[1:].isdigit() else 0))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.edge = True
        if tag == "meta" and a.get("name") == "description" and a.get("content"):
            self.out.append(Block("para", clean(a["content"]), self.getpos()[0]))
        if tag in self.DROP:
            self.drop += 1
        if tag == "main":
            self.in_main += 1
        if tag in self.KIND or tag in self.BREAK:
            self.flush()
            self.line = self.getpos()[0]
        if tag in self.KIND:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        self.edge = True
        if tag in self.DROP and self.drop:
            self.drop -= 1
        if tag in self.KIND or tag in self.BREAK:
            self.flush()
        if tag in self.KIND and tag in self.stack:
            while self.stack.pop() != tag:
                pass
        if tag == "main":
            self.in_main -= 1

    def handle_data(self, data):
        if not self.drop:
            if self.edge and data[:1].isupper() and re.search(r"[a-zà-ÿ0-9.!?»]$", self.buf):
                self.flush()      # two neighbouring labels, not one word
            self.edge = False
            self.buf += data


def read_html(src: str) -> list[Block]:
    p = Page("<main" in src)
    p.feed(src)
    p.flush()
    return p.out


def read_docx(path: Path) -> list[Block]:
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    out, n = [], 0
    with zipfile.ZipFile(path) as z:
        parts = ["word/document.xml"] + sorted(x for x in z.namelist() if re.match(r"word/(header|footer)\d*\.xml", x))
        for part in parts:
            root = ET.fromstring(z.read(part))
            cells = {id(p) for tc in root.iter(w + "tc") for p in tc.iter(w + "p")}
            for p in root.iter(w + "p"):
                n += 1
                t = clean("".join(x.text or "" for x in p.iter(w + "t")))
                if not t:
                    continue
                st = p.find(f"{w}pPr/{w}pStyle")
                style = (st.get(w + "val") or "") if st is not None else ""
                if re.match(r"(Heading|Titre|Title)", style):
                    kind = "title"
                elif p.find(f"{w}pPr/{w}numPr") is not None or "List" in style:
                    kind = "item"
                else:
                    kind = "cell" if id(p) in cells else "para"
                out.append(Block(kind, t, n))
    return out


def read_plain(src: str) -> list[Block]:
    out, line = [], 1
    for chunk in re.split(r"(\n\s*\n)", src):
        if chunk.strip():
            out.append(Block("para", clean(chunk), line))
        line += chunk.count("\n")
    return out


def load(target: str) -> list[Block]:
    if target == "-":
        return read_markdown(sys.stdin.read())
    if re.match(r"https?://", target):
        raise ValueError("this script does not open web pages; save the page as a file first")
    p = Path(target)
    ext = p.suffix.lower()
    if ext == ".docx":
        return read_docx(p)
    if ext == ".pdf":
        raise ValueError("this script does not read PDF files; extract the text first")
    s = p.read_text(encoding="utf-8", errors="replace")
    if ext in (".html", ".htm"):
        return read_html(s)
    return read_plain(s) if ext == ".txt" else read_markdown(s)


def expand(targets: list[str]) -> list[str]:
    out: list[str] = []
    for t in targets:
        if t == "-" or re.match(r"https?://", t):
            out.append(t)
        else:
            t = os.path.expanduser(t)
            for g in ([t] if os.path.exists(t) else sorted(glob.glob(t, recursive=True)) or [t]):   # a wrong path is reported, not dropped
                if os.path.isdir(g):
                    out += [str(f) for f in sorted(Path(g).rglob("*"))
                            if f.suffix.lower() in EXT and not SKIP_DIRS & set(f.parts)]
                else:
                    out.append(g)
    return list(dict.fromkeys(out))


# ----------------------------------------------------------------- language

FR_WORDS = r"\b(?:le|la|les|des|une?|est|et|dans|pour|sur|qui|que|avec|par|du|au|aux|ce|cette|vous|nous|sont|pas)\b"
EN_WORDS = r"\b(?:the|and|of|to|is|are|in|that|for|with|you|it|on|as|this|be|we|not|or|from|your)\b"


def language(text: str, default: str = "en") -> str:
    fr, en = len(re.findall(FR_WORDS, text, re.I)), len(re.findall(EN_WORDS, text, re.I))
    if len(text) > 400 and max(fr, en) / max(1, len(text.split())) < 0.12:
        return "other"      # neither French nor English: only the language-free rules apply
    return default if fr == en else ("fr" if fr > en else "en")


# -------------------------------------------------------------------- rules
# (name, severity, where, pattern, repair). where: "" any block, "title", "first", "last", "item"

FR = [
    ("stock opening", "fix", "", rf"\bdans un monde (?:où|en|qui|de plus)\b|\bà l{A}(?:ère|heure) (?:du|de la|de l{A}|des|où)\b|\bplus que jamais\b|\bil n{A}a jamais été aussi\b|^(?:Face (?:à|aux?)|Dans le paysage|Dans un contexte)\b", "start on the subject itself"),
    ("announcement", "fix", "", rf"\bdans (?:cet article|ce guide|ce billet|cette page|ce document),? (?:nous|on|je|vous)\b|\b(?:nous allons|on va|je vais) (?:voir|découvrir|explorer|parcourir)\b|\b(?:découvrons|explorons|plongeons|plongez)\b|\bsans plus (?:attendre|tarder)\b|\bvif du sujet\b|\btout ce qu{A}il faut savoir\b", "delete, say the thing"),
    ("empty preamble", "fix", "", rf"\bil (?:convient|importe) de\b|\bil (?:est|faut) (?:important|essentiel|crucial|primordial|intéressant|noter|rappeler|souligner)\b|\bnotons que\b|\bà noter que\b|\bforce est de\b|\bil va sans dire\b|\bn{A}est plus à (?:prouver|démontrer|présenter)\b", "delete the preamble, keep the fact"),
    ("staged reveal", "fix", "", rf"\bet voici (?:pourquoi|comment)\b|\bmais ce n{A}est pas tout\b|\bla réponse est simple\b|\bconstat est sans appel\b|\bune chose est sûre\b|\bet si je vous disais\b|(?:^|[.!?]\s+)(?:Résultat|Bilan|Verdict|Conséquence|Le constat|La réalité|Bonne nouvelle)\s*[:?]|\b(?:le|la) vraie? (?:question|sujet|enjeu|problème|défi)\b|\bc{A}est là que\b|\bqui change tout\b", "state the point without the drum roll"),
    ("not X but Y", "fix", "", rf"\bn{A}est pas (?:qu{A}|seulement |juste |simplement |un simple |une simple )?[^.!?;:]{{1,60}}[,:.;]\s*(?:c{A}est|mais|il s{A}agit)\b|\bnon seulement\b|\bne se (?:limite|résume|réduit) pas à\b|\bplus qu{A}un[e]? (?:simple )?\w+, |\bbien plus qu{A}une?\b", "keep the half that is true"),
    ("inflated importance", "fix", "", rf"\bjou(?:e|ent|er|ant) un rôle\b|\bau cœur d(?:e|u|es)\b|\b(?:clé de voûte|pierre angulaire|fer de lance|nerf de la guerre|colonne vertébrale)\b|\b(?:tournant|moment) (?:majeur|décisif|historique|charnière)\b|\bchange(?:r|nt)? la donne\b|\bnouvelle ère\b|\bs{A}inscri(?:t|vent) dans\b|\b(?:redéfini(?:t|r|ssent)|révolutionn(?:e|er|ent|é)|réinvent(?:e|er|ent)|sublime(?:nt|r)?)\b|\btémoigne(?:nt)? d(?:e|u)\b|\bsans précédent\b|\bfai(?:t|re) toute? la différence\b", "give the fact that shows it, or delete"),
    ("vague authority", "fix", "", rf"\b(?:des|de nombreuses|plusieurs|certaines|les) études (?:montrent|prouvent|démontrent|suggèrent|révèlent|indiquent)\b|\b(?:les|de nombreux|certains) (?:experts|spécialistes|observateurs)\b|\bil est (?:prouvé|largement admis|reconnu) que\b|\btout le monde sait\b", "name the source, or delete the claim"),
    ("performed sincerity", "fix", "", rf"\b(?:soyons|restons) (?:honnêtes?|francs?|clairs?|lucides?|réalistes?)\b|(?:^|[.!?]\s+)Honnêtement\b|\bla vérité,? c{A}est\b|\ben toute (?:transparence|honnêteté)\b|\bsans langue de bois\b|\bavouons-le\b", "delete"),
    ("ritual ending", "fix", "", rf"^(?:En (?:conclusion|somme|définitive|résumé|bref)|Pour (?:conclure|résumer)|Au final|En fin de compte)\b|\bn{A}hésitez pas à\b|\btout dépend de (?:vos|votre)\b|\bl{A}avenir (?:nous le dira|s{A}annonce|appartient)\b|\bprêts? à [^.?!]{{3,50}}\?|\bà vous de jouer\b|\bouvre(?:nt)? (?:la voie|de nouvelles perspectives)\b", "end on the last useful fact"),
    ("chat residue", "fix", "", rf"\bj{A}espère que (?:cela|ça|ces)\b|\bbien sûr\s*!|\ben tant qu{A}(?:IA|assistant|intelligence)\b|\bvoici (?:une|la) version\b|\bselon les informations disponibles\b|\bsouhaitez-vous que je\b", "delete"),
    ("tail participle that comments", "fix", "", r",\s+(?:tout en |ainsi )?(?:soulignant|garantissant|renforçant|favorisant|illustrant|marquant|témoignant|contribuant|reflétant|optimisant|démontrant|valorisant|consolidant|transformant)\b", "cut it: the fact before the comma is enough"),
    ("tail participle", "judge", "", r",\s+(?:tout en |ainsi )?(?:permettant|offrant|assurant|facilitant|améliorant|ouvrant|apportant|créant|générant|confirmant)\b", "keep a real consequence, give it its own sentence"),
    ("literal English", "fix", "", rf"\bfai(?:t|re|sait) (?:du )?sens\b|\badresser (?:un|le|les|des|ces|ce) (?:problèmes?|enjeux?|sujets?|défis?|besoins?)\b|\bdélivrer (?:de la |une )?valeur\b|\ben termes de\b|\bdigital\w*\b|\bimpact(?:er|e|ent|é)\b|\ben charge de\b|\bdrastiquement\b|\bnaviguer (?:dans |la |les )?(?:la |les )?(?:complexité|incertitude|changement)\w*", "use the verb a French professional uses"),
    ("em dash", "judge", "", "—", "one is fine; in numbers, use a comma, parentheses or a new sentence"),
    ("puffed adjective", "judge", "", rf"\b(?:véritables?|incontournables?|cruci(?:al|ale|aux|ales)|primordia(?:l|le|ux|les)|essentiel(?:le)?s?|majeure?s?|exceptionnel(?:le)?s?|robustes?|innovante?s?|holistiques?|puissante?s?|inégalée?s?|optimale?s?|fluides?|intuiti(?:f|ve)s?)\b", "replace with the fact, or delete"),
    ("brochure noun", "judge", "", rf"\b(?:leviers?|écosystèmes?|synergies?|atouts?|enjeux|solutions? (?:adaptée?s?|globale?s?|innovante?s?|clé)|accompagnement|valeur ajoutée|expertise|excellence|sérénité|transformation (?:digitale|numérique)|panoplie|large éventail)\b", "name the object"),
    ("all-purpose verb", "judge", "", rf"\b(?:permet(?:tent)? (?:de|d{A})|garanti(?:t|ssent)|assure(?:nt)?|favorise(?:nt)?|optimise(?:nt|r)?|facilite(?:nt|r)?|valorise(?:nt|r)?|accompagne(?:nt|r)?|renforce(?:nt|r)?|propose(?:nt)?|bénéficie(?:nt|r)? d)", "say the operation: who does what to which object"),
    ("dressed-up is/has", "judge", "", rf"\b(?:constitue(?:nt)?|représente(?:nt)?|s{A}impose(?:nt)? comme|se présente(?:nt)? comme|se positionne(?:nt)? comme|fait office de|fait figure de|se veut|se veulent|s{A}avère(?:nt)?|dispose(?:nt)? d|possède(?:nt)?)\b", "write est, a, or the real verb"),
    ("essay connector", "judge", "", rf"(?:^|[.!?]\s+)(?:De plus|En outre|Par ailleurs|En effet|Ainsi|Dès lors|De ce fait|Par conséquent|Toutefois|Néanmoins|Cependant|Enfin|Autrement dit),? ", "keep it only if the link would be lost"),
    ("rather than", "judge", "", rf",\s*(?:et non(?: pas)?|plutôt que|au lieu de)\b|\bmoins [^,.;]{{2,30}},? (?:et )?plus \w+", "drop the half nobody claimed"),
    ("false range", "judge", "", rf"\bde (?:la |l{A}|le )?\w+ à (?:la |l{A}|le )?\w+,? (?:en passant par|jusqu)|\bqu{A}il s{A}agisse d|\bque vous soyez\b", "give the real extent"),
    ("promise with no cost", "judge", "", r"\bsans (?:sacrifier|compromettre|compromis|effort|contrainte|friction|prise de tête)\b|\bclés? en mains?\b|\ben (?:un clin d.œil|quelques clics)\b", "say what it costs or drop it"),
    ("filler", "judge", "", rf"\b(?:dans le cadre de|au niveau d(?:e|u|es)|en matière de|afin de pouvoir|le fait que|de manière (?:générale|globale)|à la fois|notamment|vraiment|réellement|tout simplement|littéralement|pleinement|parfaitement)\b", "delete and reread"),
    ("riddle title", "judge", "title", rf"^(?:Ce qu[ei{A}’]|Ce dont|Ce à quoi)|\bqui \w+ quoi\b|\bça\b|\bcela\b|\b(?:menace|mythe|risque) ou (?:opportunité|réalité)\b|\bguide (?:ultime|complet|définitif)\b|\bde [Aa] à [Zz]\b", "name the subject with a noun phrase"),
    ("counted title", "judge", "title", r"^\W*(?:\d+(?-i:\s+[a-zà-ÿ])|(?:deux|trois|quatre|cinq|six|sept|huit|neuf|dix)\s)(?<!\d j)(?!anv|évr|ars|vril|ai\b|uin|uil|oût|ept|ct|ov|éc)", "say what is counted and why, or drop the count"),
    ("recap title", "fix", "title", r"^(?:Conclusion|En (?:conclusion|résumé|bref)|Pour (?:conclure|résumer)|À retenir|Points? clés?|Le mot de la fin|Défis et perspectives|Perspectives d.avenir)\s*:?$", "delete the section or name what it adds"),
]

EN = [
    ("stock opening", "fix", "", rf"\bin today{A}s\b|\bin (?:an|the) (?:era|age|world) (?:of|where)\b|\bever[- ](?:evolving|changing)\b|\bfast[- ]paced\b|\bnow more than ever\b|\brapidly (?:evolving|changing)\b|\bin the (?:realm|landscape) of\b", "start on the subject itself"),
    ("announcement", "fix", "", rf"\bin this (?:article|guide|post|section|document),? (?:we|you|I)\b|\blet{A}s (?:dive|explore|take a (?:closer )?look|unpack|break (?:it|this) down)\b|\bdive (?:in|into|deep)\b|\bwithout further ado\b|\beverything you need to know\b|\bhere{A}s what you need to know\b", "delete, say the thing"),
    ("empty preamble", "fix", "", rf"\bit(?:{A}s| is) (?:worth|important|crucial|essential|vital) (?:noting|to|that|mentioning|remembering)\b|\bnotably,|\bneedless to say\b|\bwhen it comes to\b|\bat its core\b|\bat the end of the day\b", "delete the preamble, keep the fact"),
    ("staged reveal", "fix", "", rf"\bhere{A}s (?:the (?:thing|catch|kicker|twist)|why|how)\b|\bthe (?:result|takeaway|best part|catch|kicker|answer|problem)\?|\bbut (?:that{A}s not all|there{A}s a catch|wait)\b|\bthe (?:real|deeper) (?:question|issue|problem|story|win) (?:is|isn)|\band that{A}s (?:the point|okay|what matters)\b|\blet that sink in\b|\bfull stop\.", "state the point without the drum roll"),
    ("not X but Y", "fix", "", rf"\b(?:it|this|that|they)(?:{A}s| is|{A}re| are) (?:not|more than) (?:just |only |merely |simply |about )*[^.!?;:]{{1,60}}[,.;:]\s*(?:it|this|that|they)(?:{A}s| is|{A}re| are)\b|\b(?:isn{A}t|aren{A}t|doesn{A}t|don{A}t) (?:just|only|merely|simply) [^.!?;:]{{1,60}}[,.;:]\s*(?:it|this|that|they)\b|\bmore than just\b|\bno \w+[.,] no \w+[.,] just\b", "keep the half that is true"),
    ("not just", "judge", "", rf"\bnot (?:just|only|merely|simply)\b|n{A}t (?:just|only|merely|simply)\b", "fine when somebody did think it was only that"),
    ("inflated importance", "fix", "", rf"\b(?:play|plays|playing|played) an? (?:\w+ )?role\b|\b(?:testament|cornerstone|game[- ]chang\w+|paradigm shift|turning point|new era|pivotal moment|deeply rooted|indelible mark|treasure trove|north star)\b|\b(?:setting|sets) the stage\b|\bmarks? a (?:shift|turning|significant|new)\b|\b(?:heart|core|forefront) of (?:our|the|every)\b|\brich (?:tapestry|history|heritage)\b", "give the fact that shows it, or delete"),
    ("vague authority", "fix", "", r"\b(?:studies|research|reports?|data|experts?|analysts?|observers|critics|many) (?:show|shows|suggest|suggests|indicate|indicates|agree|argue|say|believe|have noted)\b|\bis widely (?:regarded|considered|known|accepted)\b", "name the source, or delete the claim"),
    ("performed sincerity", "fix", "", rf"(?:^|[.!?]\s+)(?:Honestly|Frankly|Truthfully|To be (?:honest|clear|fair)|Let{A}s be (?:honest|clear|real))\b|\bthe (?:honest|simple|hard) truth\b|\bI{A}ll be honest\b", "delete"),
    ("ritual ending", "fix", "", rf"^(?:In (?:conclusion|summary|short|essence)|To (?:sum up|conclude|summarize)|Overall|Ultimately|All in all)\b|\b(?:feel free|don{A}t hesitate) to\b|\bonly time will tell\b|\bthe future (?:looks|of \w+ is)\b|\bdespite (?:these|its|the) challenges\b|\bready to [^.?!]{{3,50}}\?", "end on the last useful fact"),
    ("chat residue", "fix", "", rf"\bI hope this (?:helps|finds you)\b|\b(?:Great question|Certainly|Absolutely|Of course)!|\bas an AI\b|\blet me know if you{A}d like\b|\bbased on (?:the )?available information\b|\bas of my last\b", "delete"),
    ("tail participle that comments", "fix", "", r",\s+(?:thereby |thus |further |ultimately )?(?:highlighting|underscoring|emphasi[sz]ing|reflecting|symboli[sz]ing|showcasing|ensuring|fostering|contributing|cementing|solidifying|demonstrating|reinforcing|paving|enhancing|marking|signal(?:l)?ing|illustrating|empowering|driving)\b", "cut it: the fact before the comma is enough"),
    ("tail participle", "judge", "", r",\s+(?:thereby |thus )?(?:enabling|allowing|making (?:it|them)|providing|offering|creating|helping|resulting in|leading to)\b", "keep a real consequence, give it its own sentence"),
    ("model vocabulary", "fix", "", r"\b(?:delv\w+|leverag(?:es|ed|ing)|leverage (?:the|our|your|its|their|this|these|AI|data)|seamless\w*|holistic\w*|myriad|plethora|utili[sz]\w+|facilitat\w+|paramount|streamlin\w+|empower\w*|elevat(?:e|es|ing) (?:your|the|our)|spearhead\w*|tapestry|underscor\w+|bolster\w*|garner\w*|showcas\w+|meticulous\w*|intricac\w+|interplay|multifaceted|groundbreaking|cutting[- ]edge|best[- ]in[- ]class|world[- ]class|state[- ]of[- ]the[- ]art|unlock (?:the|your|new)|harness\w* the|resonat\w+|transformative|synerg\w+|supercharg\w+)\b", "use the everyday word"),
    ("wordy phrase", "judge", "", rf"\bin order to\b|\bdue to the fact that\b|\bat this point in time\b|\bfor the purpose of\b|\bin the event that\b|\bhas the ability to\b|\bwith regards? to\b|\ba (?:wide|broad|diverse) (?:range|array|variety) of\b|\bin terms of\b", "to, because, now, for, if, can, about"),
    ("em dash", "judge", "", "—", "one is fine; in numbers, use a comma, parentheses or a new sentence"),
    ("puffed adjective", "judge", "", r"\b(?:crucial|vital|pivotal|comprehensive|robust|tailored|essential|key|significant|powerful|innovative|vibrant|valuable|enduring|profound|critical|meaningful|unparalleled|exciting|intuitive)\b", "replace with the fact, or delete"),
    ("all-purpose verb", "judge", "", r"\b(?:ensur\w+|enhanc\w+|foster\w*|navigat\w+|optimi[sz]\w+|enabl\w+|align\w* with|address(?:es|ing)? (?:the|this|these|your)|support(?:s|ing)? (?:the|your|our)|driv(?:e|es|ing) (?:growth|value|results|innovation|change))\b", "say the operation: who does what to which object"),
    ("dressed-up is/has", "judge", "", r"\b(?:serv(?:e|es|ing|ed) as|stands? as|acts? as|functions? as|represents? an?|boasts?|features? an?|offers? an?|constitutes?|is (?:designed|aimed) (?:to|at))\b", "write is, has, or the real verb"),
    ("essay connector", "judge", "", r"(?:^|[.!?]\s+)(?:Moreover|Furthermore|Additionally|Consequently|However|Therefore|Thus|Indeed|In addition|As a result|That said|Similarly),? ", "keep it only if the link would be lost"),
    ("rather than", "judge", "", r",\s*(?:not|rather than|instead of) (?:an? |the )?\w+|\bless \w+[,;]? (?:and )?more \w+", "drop the half nobody claimed"),
    ("false range", "judge", "", rf"\bfrom \w+(?: \w+)? to \w+(?: \w+)?,? (?:and (?:everything|beyond)|to )|\bwhether you{A}re\b", "give the real extent"),
    ("promise with no cost", "judge", "", r"\bwithout (?:sacrificing|compromising|the hassle)\b|\beffortless\w*\b|\bhassle[- ]free\b|\bpeace of mind\b|\bin just a few (?:clicks|minutes)\b", "say what it costs or drop it"),
    ("filler", "judge", "", r"\b(?:really|truly|simply|actually|basically|literally|incredibly|quite|very|various|numerous|as well as|the fact that|a number of)\b", "delete and reread"),
    ("riddle title", "judge", "title", r"^(?:What|Who)\b(?! is\b| are\b)|\b(?:threat|myth|hype) or (?:opportunity|reality)\b|\b(?:ultimate|complete|definitive) guide\b", "name the subject with a noun phrase"),
    ("counted title", "judge", "title", r"^\W*(?:\d+(?-i:\s+[a-z])|(?:two|three|four|five|six|seven|eight|nine|ten)\s)", "say what is counted and why, or drop the count"),
    ("recap title", "fix", "title", r"^(?:Conclusion|Summary|Key takeaways?|Takeaways?|TL;?DR|Final thoughts|In (?:summary|conclusion)|Challenges and (?:opportunities|future)|Future (?:outlook|prospects))\s*:?$", "delete the section or name what it adds"),
]

BOTH = [
    ("machine artefact", "fix", "", r"oaicite|contentReference\[|utm_source=(?:chatgpt|openai|copilot)|turn\d+(?:search|view|news)\d+|【\d+†|\[(?:Your|Votre|Insert|Insérer|Nom|Name|Company|Entreprise|Date|Lien|Link)\b[^\]]{0,40}\]", "remove, and check the source it points to"),
    ("emoji lead", "fix", "", r"^\W{0,3}[\U0001F300-\U0001FAFF\u2705\u2728\u26A1\u2B50\u27A1]", "delete"),
    ("middle dot separator", "judge", "", r"\S · \S", "write a phrase or a list"),
    ("empty contrast colon", "judge", "", r"(?:^|[.!?]\s+)[A-ZÀ-Ý][^.!?:]{2,28}\s?: [a-zà-ÿ][^.!?]{3,60}[.!](?:\s|$)", "write the sentence with its verb"),
]
HEDGE = {"fr": r"\b(?:peut(?:-être)?|peuvent|pourrai(?:t|ent)|semble(?:nt|rait)?|souvent|généralement|parfois|potentiellement|probablement|éventuellement|en général|a priori)\b",
         "en": r"\b(?:may|might|could|can|often|typically|generally|usually|potentially|likely|perhaps|possibly|arguably|somewhat)\b"}
TRIAD = {"fr": r"([^,;:.!?()]{2,45}),\s([^,;:.!?()]{2,45}?)\s(?:et|ou)\s([^,;:.!?()]{2,45})",
         "en": r"([^,;:.!?()]{2,45}),\s([^,;:.!?()]{2,45}?),?\s(?:and|or)\s([^,;:.!?()]{2,45})"}
LINK = {"fr": r"^(?:qui|que|qu['’]|dont|où|mais|car|puis|si|lorsqu|quand|alors|comme|avec|sans|par|pour|dans|sur|en|à|au|aux|de|du|des|d['’]|et|ou|soit|selon|après|avant)\b",
        "en": r"^(?:which|that|who|where|when|but|then|if|as|with|without|by|for|in|on|at|to|from|of|so|because|while|and|or|after|before|not)\b"}
STOP = set("""le la les l un une des de du d et ou à au aux en dans sur sous pour par avec sans ce cet cette ces son sa ses leur leurs
que qui quoi dont où ne pas plus est sont a ont être avoir se s il elle ils elles on nous vous je tu y n c qu si mais comme
the a an of to in on at for with without by from and or but as is are was were be been has have had it its this that these those
they we you i he she not no do does did can will would there their our your his her which who what when where than then so if""".split())


def mask(t: str) -> str:
    """Quotations and code are the author's material, not candidates. Length is preserved."""
    blank = lambda m: m[0][0] + "\u0000" * (len(m[0]) - 2) + m[0][-1]
    t = re.sub(r"`[^`]*`|«[^»]*»|“[^”]*”|\"[^\"\n]{2,400}\"", blank, t)
    return re.sub(r"https?://\S+", lambda m: "\u0000" * len(m[0]), t)


ABBR = re.compile(r"\b(?:M|MM|Mme|Dr|Prof|art|al|ch|cf|vol|no|p|pp|e\.g|i\.e|etc|vs|Mr|Mrs|Ms|St|Fig|Inc|Ltd)\.$")


def sentences(t: str) -> list[str]:
    out: list[str] = []
    for part in re.split(r"(?<=[.!?…])\s+(?=[\"«“(]?\s?[A-ZÀ-Ý0-9])", t):
        if out and ABBR.search(out[-1]):
            out[-1] += " " + part
        else:
            out.append(part)
    return [s for s in out if re.search(r"\w", s)]


def words(t: str) -> list[str]:
    return re.findall(r"[A-Za-zÀ-ÿ0-9œŒ]+(?:[-'’][A-Za-zÀ-ÿœŒ]+)*", t)


def excerpt(t: str, a: int, b: int) -> str:
    s = max(0, t.rfind(" ", 0, max(0, a - 28)) + 1)
    e = t.find(" ", min(len(t), b + 34))
    return t[s:e if e > 0 else len(t)].replace("\u0000", "").strip()


# ------------------------------------------------------------------ checks

def scan(blocks: list[Block], lang: str | None, name: str) -> dict:
    whole = " ".join(b.text for b in blocks)
    lang = lang or language(whole)
    hits: dict[tuple, list] = defaultdict(list)
    prose = [b for b in blocks if b.kind != "quote"]
    body = [b for b in prose if b.kind in ("para", "item")]
    sents = [(b.line, s) for b in body for s in sentences(b.text)]
    full = [(l, s) for l, s in sents if len(words(s)) > 3]
    triads = 0

    for b in prose:
        t = mask(b.text)
        bl = language(b.text, lang) if len(words(b.text)) > 11 and lang != "other" else lang
        for rule, sev, where, pat, tip in {"fr": FR, "en": EN}.get(bl, []) + BOTH:
            if where == "title" and b.kind != "title":
                continue
            if rule == "empty contrast colon" and b.kind != "para":
                continue
            for m in re.finditer(pat, t, 0 if rule in ("empty contrast colon", "emoji lead") else re.I):
                hits[(sev, rule, tip)].append((b.line, excerpt(b.text, m.start(), m.end())))
        if b.kind == "title" and re.search(r"[^.]\.$", b.text) and len(words(b.text)) > 1:
            hits[("fix", "full stop after a title", "remove it")].append((b.line, b.text[:90]))
        if b.kind in ("para", "item") and bl in HEDGE:
            for s in sentences(t):
                if len(re.findall(HEDGE[bl], s, re.I)) >= 3:
                    hits[("judge", "stacked hedges", "hedge once, on the uncertain part")].append((b.line, s[:110]))
                for m in re.finditer(TRIAD[bl], re.sub(r"\([^)]*\)", "", s)):
                    if re.match(r"\w+(?:és?|ées?|ites?|ues?|ent)\s(?!d[eu]s?\b)", m[2].strip()):      # participles and verbs: steps, not items
                        continue
                    if not re.match(LINK[bl], m[2].strip(), re.I) and len(words(m[2])) <= 6 and not re.match(r"^[A-ZÀ-Ý0-9]", m[2].strip()):
                        triads += 1
                        hits[("judge", "list of three in a sentence", "two items, a real list, or a general noun")].append((b.line, m[0].strip()[:100]))
                        break

    repeats = []
    n = max(1, len(full))

    def rep(what: str, items: list, share: float, least: int, tip: str):
        for key, lines in items:
            k = 2.5 if re.search(r"(?:et|and|but|mais|or|ou)$", key) else 1   # coordination is ordinary up to a point
            if len(lines) >= least * k and len(lines) / n >= share * k:
                repeats.append({"what": what, "frame": key, "count": len(lines), "of": n, "lines": lines[:8], "repair": tip})

    openers, tails, grams = defaultdict(list), defaultdict(list), defaultdict(set)
    for line, s in full:
        w = [x.lower().replace("’", "'") for x in words(mask(s))]
        if len(w) > 4:
            openers[" ".join(w[:2])].append(line)
        if "," in s:
            tail = words(s.rsplit(",", 1)[1])
            if 1 < len(tail) < 14:
                tails["…, " + tail[0].lower()].append(line)
        if w and re.match(r"(?:compris|incluse?s?|comprise?s?|included)$", w[-1]):
            tails["… " + re.sub(r"(?:e?s?)$", "", w[-1])].append(line)
        for i in range(len(w) - 4):
            g = w[i:i + 5]
            if sum(x not in STOP for x in g) >= 2:
                grams[" ".join(g)].add(line)
    rep("sentences that open on", sorted(openers.items(), key=lambda x: -len(x[1])), 0.05, 5, "merge two, or start from the fact")
    rep("sentences that end on", sorted(tails.items(), key=lambda x: -len(x[1])), 0.06, 5, "split, subordinate, or cut the tail")
    kept: list[str] = []
    for g, lines in sorted(grams.items(), key=lambda x: -len(x[1])):
        if len(lines) >= (3 if n < 150 else 5) and not any(len(set(g.split()) & set(k.split())) >= 4 for k in kept):
            kept.append(g)
            if len(kept) <= 5:
                repeats.append({"what": "same words", "frame": g, "count": len(lines), "of": n, "lines": sorted(lines)[:8], "repair": "say it once, where it matters"})

    lens = [len(words(s)) for _, s in full]
    run = best = 1
    for a, b_ in zip(lens, lens[1:]):
        run = run + 1 if abs(a - b_) <= 2 else 1
        best = max(best, run)
    if best >= (5 if n < 25 else 6 if n < 80 else 7 if n < 200 else 8):
        repeats.append({"what": "rhythm", "frame": f"{best} sentences in a row of the same length", "count": best, "of": n, "lines": [], "repair": "join two that belong together, or let one stand alone"})
    paras = [len(sentences(b.text)) for b in body if b.kind == "para" and len(words(b.text)) > 15]
    if len(paras) >= 8:
        c, k = Counter(paras).most_common(1)[0]
        if k / len(paras) >= 0.6 and c > 1:
            repeats.append({"what": "rhythm", "frame": f"{k} of {len(paras)} paragraphs have {c} sentences", "count": k, "of": len(paras), "lines": [], "repair": "let the content set the length"})
    lists, cur = [], 0
    for b in blocks + [Block("para", "")]:
        if b.kind == "item":
            cur += 1
        elif cur:
            lists.append(cur)
            cur = 0
    size, k = Counter(lists).most_common(1)[0] if lists else (0, 0)
    if len(lists) >= 4 and size > 2 and k / len(lists) >= 0.7:
        repeats.append({"what": "layout", "frame": f"{k} of {len(lists)} lists have {size} items", "count": k, "of": len(lists), "lines": [], "repair": "check that no item was added or cut to fit"})
    for t, nxt in zip(prose, prose[1:]):
        if t.kind == "title" and nxt.kind == "para":
            tw = {x.lower() for x in words(t.text)} - STOP
            fw = {x.lower() for x in words(sentences(nxt.text)[0])} - STOP if sentences(nxt.text) else set()
            if len(tw) >= 2 and len(fw) <= 14 and len(tw & fw) / len(tw) >= 0.8:
                hits[("judge", "title repeated in the first sentence", "start with what the title does not say")].append((nxt.line, nxt.text[:100]))

    nw = len(words(whole))
    fixes = sum(len(v) for k, v in hits.items() if k[0] == "fix")
    return {"name": name, "lang": lang, "words": nw, "sentences": len(full),
            "mean": round(statistics.mean(lens), 1) if lens else 0,
            "variation": round(statistics.pstdev(lens) / statistics.mean(lens), 2) if len(lens) > 1 else 0,
            "fix": fixes, "judge": sum(len(v) for k, v in hits.items() if k[0] == "judge"),
            "fix_per_1000": round(fixes / max(nw, 1) * 1000, 1), "triads": triads,
            "hits": [{"severity": s, "rule": r, "repair": tip, "count": len(v), "where": v} for (s, r, tip), v in
                     sorted(hits.items(), key=lambda x: (["fix", "judge"].index(x[0][0]), -len(x[1])))],
            "repeats": repeats}


def show(r: dict, most: int):
    print(f"\n== {r['name']}\n   {r['lang']}, {r['words']} words, {r['sentences']} sentences of {r['mean']} words on average, length variation {r['variation']}")
    print(f"   {r['fix']} to fix ({r['fix_per_1000']} per 1000 words), {r['judge']} to judge, {len(r['repeats'])} repeated frames")
    for h in r["hits"]:
        print(f"\n  {h['severity'].upper():5} {h['rule']} x{h['count']}  ->  {h['repair']}")
        for line, ex in h["where"][:most]:
            print(f"        l.{line}: {ex}")
    if r["repeats"]:
        print("\n  REPEATS")
        for x in r["repeats"]:
            at = f"  (l.{', '.join(map(str, x['lines']))})" if x["lines"] else ""
            print(f"        {x['what']} « {x['frame']} »: {x['count']} of {x['of']}  ->  {x['repair']}{at}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("targets", nargs="+")
    ap.add_argument("--lang", choices=("fr", "en"))
    ap.add_argument("--max", type=int, default=4, help="examples shown per finding")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--rank", action="store_true", help="one line per text, worst first, then the frames shared by the whole set")
    a = ap.parse_args()
    try:
        names = expand(a.targets)
    except Exception as e:
        print(f"not read: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    if not names:
        print("nothing to scan: no text file there", file=sys.stderr)
        return 2

    def one(t):
        try:
            b = load(t)
            return scan(b, a.lang, t) if b else {"name": t, "error": "no readable text"}
        except Exception as e:
            return {"name": t, "error": f"{type(e).__name__}: {e}"}
    with cf.ThreadPoolExecutor(6) as ex:
        res = list(ex.map(one, names))
    ok = [r for r in res if "error" not in r]
    code = 0 if len(ok) == len(res) else 2
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return code
    if a.rank:
        for r in sorted([r for r in ok if r["words"] >= 30], key=lambda r: (-r["fix_per_1000"], -r["judge"])):
            print(f"{r['fix_per_1000']:6} fix/1000  {r['fix']:4} fix  {r['judge']:4} judge  {r['words']:6} words  {r['name']}")
        total = Counter()
        for r in ok:
            for h in r["hits"]:
                total[(h["severity"], h["rule"])] += h["count"]
        print("\nwhole set:", ", ".join(f"{rule} {c}" for (s, rule), c in total.most_common(14)))
        fr = Counter()
        for r in ok:
            for x in r["repeats"]:
                fr[f"{x['what']} « {x['frame']} »"] += 1
        print("frames repeated in several texts:", "; ".join(f"{k} ({c})" for k, c in fr.most_common(10) if c > 1) or "none")
    else:
        for r in ok:
            show(r, a.max)
    for r in res:
        if "error" in r:
            print(f"\n== {r['name']}\n   NOT READ: {r['error']}")
    if code:
        print(f"\n{len(res) - len(ok)} of {len(res)} texts not read: nothing is known about them")
    return code


if __name__ == "__main__":
    sys.exit(main())
