#!/usr/bin/env python3
"""Turn the English page templates into placeholder templates and list translatable units.

Units are text nodes, translatable attributes (content/alt/aria-label), and whole
paragraphs or footer lines that contain inline <a> links (so translators can move
the link to suit their language's word order). Blocks that contain other inline
markup (<span>, <strong>, <em>) are kept as one unit for the same reason.
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TPL = ROOT / "i18n" / "templates"
APPS = ["flex-fuel", "ultimate-dice-bag", "graveyard-cartographer", "brink-tracker", "clue-tracker", "seed-timer", "trail-marker", "pine-river-football"]
PAGES = ["marketing", "support", "privacy"]

KEEP = {
    "width=device-width, initial-scale=1", "website",
    "", "Pine River Codeworks", "Flex Fuel", "Ultimate Dice Bag", "Clue Worksheet",
    "Graveyard Cartographer", "Trail Marker", "Brink Tracker", "Seed Timer",
    "Pine River Football",
}
# Review titles, quotes and reviewer names stay as written on the App Store.
KEEP_REVIEWS = {
    "brink-tracker": [],
    "clue-tracker": [],
    "seed-timer": [],
    "trail-marker": [],
    "pine-river-football": [],
    "graveyard-cartographer": [],
    "flex-fuel": ["The Road Hog", "Awesome app, really easy to use, takes the guessing out of which one to buy!",
                  "The Gear Floater", "Flannel shirt", "Easy to use. First time you fuel up you save enough to pay for app purchase.",
                  "BUB DJ", "Mophandler", "What a great app a real savings", "mophandler"],
    "ultimate-dice-bag": ["Nice app", "Of all the dice apps this one gives the best layout and variety of info. also Love how you can set up a full page of combos and name them.",
                          "Gr8-T", "Nice app!", "Really handy. The custom dice and ability to save specific combinations have proved to be useful.",
                          "Bryyyyyyannnnnn", "Great", "Great App!", "TheMihos", "Ok", "Fa quel che promette", "Asdq22"],
}

TOKEN_RE = re.compile(
    r"(?P<block><!--.*?-->|<p(?:\s[^>]*)?>(?:[^<]|<a\s[^>]*>[^<]*</a>)*</p>"
    r'|<div class="page-footer-links">(?:\s|<a\s[^>]*>[^<]*</a>)*</div>)'
    r"|(?P<tag></?(?P<tname>[a-zA-Z0-9]+|!DOCTYPE)(?P<attrs>[^>]*)>)",
    re.S)
ATTR_RE = re.compile(r'(?P<name>content|alt|aria-label)="(?P<val>[^"]*)"')
BLOCK_TAGS = {"p", "li", "h1", "h2", "h3", "figcaption", "summary", "dt", "dd"}
INLINE_INNER_RE = re.compile(r"^(?:[^<]|</?(?:a|span|strong|em)(?:\s[^>]*)?>)*$", re.S)

def ph(s):
    return "{{t:" + s + "}}"

def placeholder_inner(inner, units):
    units.append(inner.strip())
    lead = inner[:len(inner) - len(inner.lstrip())]
    trail = inner[len(inner.rstrip()):]
    return lead + ph(inner.strip()) + trail

def process(html, units, keep=frozenset()):
    out = []
    pos = 0
    skip_until = 0
    in_head_title = False
    for m in TOKEN_RE.finditer(html):
        if m.start() < skip_until:
            continue
        # text between previous token and this one
        text = html[pos:m.start()]
        out.append(replace_text(text, units, html, pos, keep))
        pos = m.end()
        if m.group("block"):
            blk = m.group("block")
            if blk.startswith("<!--"):
                out.append(blk)
                continue
            if "<a" not in blk:
                open_end = blk.index(">") + 1
                close_start = blk.rindex("</")
                out.append(blk[:open_end] + replace_text(blk[open_end:close_start], units, html, pos, keep) + blk[close_start:])
                continue
            open_end = blk.index(">") + 1
            close_start = blk.rindex("</")
            inner = blk[open_end:close_start]
            out.append(blk[:open_end] + placeholder_inner(inner, units) + blk[close_start:])
            continue
        tag = m.group("tag")
        tname = (m.group("tname") or "").lower()
        if tname in ("script", "style") and not tag.startswith("</"):
            close = re.search(rf"</{tname}\s*>", html[m.end():], re.I)
            if not close:
                raise SystemExit(f"unclosed <{tname}>")
            out.append(tag)
            out.append(html[m.end():m.end()+close.start()])
            out.append(close.group(0))
            pos = m.end() + close.end()
            skip_until = pos
            continue
        if tname in BLOCK_TAGS and not tag.startswith("</"):
            close = re.search(rf"</{tname}\s*>", html[m.end():], re.I)
            if close:
                inner = html[m.end():m.end()+close.start()]
                if "<" in inner and INLINE_INNER_RE.fullmatch(inner):
                    out.append(tag)
                    out.append(placeholder_inner(inner, units))
                    out.append(close.group(0))
                    pos = m.end() + close.end()
                    skip_until = pos
                    continue
        def arepl(a):
            v = a.group("val")
            if v in KEEP or v in keep or v.startswith("http"):
                return a.group(0)
            units.append(v)
            return f'{a.group("name")}="{ph(v)}"'
        out.append(ATTR_RE.sub(arepl, tag) if not tag.startswith("</") else tag)
    out.append(replace_text(html[pos:], units, html, pos))
    return "".join(out)

def replace_text(text, units, html, pos, keep=frozenset()):
    if not text.strip():
        return text
    # skip text inside <script>/<style> (none expected)
    s = text.strip()
    lead = text[:len(text) - len(text.lstrip())]
    trail = text[len(text.rstrip()):]
    if s in KEEP or s in keep or s.startswith("http") or re.fullmatch(r"(&[#a-zA-Z0-9]+;|\s)+", s):
        return text
    units.append(s)
    return lead + ph(s) + trail

def main():
    apps = sys.argv[1:] or APPS
    for app in apps:
        units = []
        keep = KEEP | set(KEEP_REVIEWS[app]) | {"&mdash; " + n for n in KEEP_REVIEWS[app]} | {"&ldquo;" + n + "&rdquo;" for n in KEEP_REVIEWS[app]}
        for pg in PAGES:
            src = (TPL / f"{app}-{pg}.html").read_text(encoding="utf-8")
            res = process(src, units, keep)
            (TPL / f"{app}-{pg}.tpl.html").write_text(res, encoding="utf-8")
        uniq = []
        for u in units:
            if u not in uniq and u not in keep:
                uniq.append(u)
        (ROOT / "i18n" / "strings" / app).mkdir(parents=True, exist_ok=True)
        (ROOT / "i18n" / "strings" / app / "_source.en.json").write_text(
            json.dumps(uniq, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(app, len(uniq))

if __name__ == "__main__":
    main()
