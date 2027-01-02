#!/usr/bin/env python3
"""Generate the English home page and a localized home page for every site language.

Reads i18n/site-languages.json, i18n/templates/home.tpl.html, and
i18n/strings/home/<lang>.json. Writes /index.html, /<folder>/index.html, and
sitemap.xml.

App cards and links stay in the visitor's language when that app has a page in
that language. Otherwise they point at the English app page and the card says so.
Apps that support the language are listed first.

Usage:
  python3 scripts/build_site_languages.py
  python3 scripts/build_home_pages.py
  python3 scripts/build_home_pages.py --check
"""
import argparse, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
I18N = ROOT / "i18n"
PLACEHOLDER = re.compile(r"\{\{t:(.*?)\}\}", re.S)
CARD_RE = re.compile(r'\n          <article class="app-card .*?</article>', re.S)
SUPPORT_RE = re.compile(r'\n          <li data-app="[^"]+">.*?</li>', re.S)

# App folder names used in home-page links. Trail Marker has no localized pages.
APP_DIRS = {
    "flex-fuel": "flex-fuel",
    "ultimate-dice-bag": "ultimate-dice-bag",
    "clue-tracker": "clue-tracker",
    "graveyard-cartographer": "graveyard-cartographer",
    "trail-marker": "trail-marker",
    "brink-tracker": "brink-tracker",
    "seed-timer": "seed-timer",
    "pine-river-football": "pine-river-football",
}


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def home_path(lang):
    return "/" if lang["code"] == "en" else f"/{lang['folder']}/"


def app_langs(site):
    langs = {}
    for lang in site["languages"]:
        for app in lang["apps"]:
            langs.setdefault(app, set()).add(lang["code"])
    return langs


def translate(html, lang, strings, errors):
    def repl(match):
        src = match.group(1)
        if lang["code"] == "en":
            return src
        if src not in strings:
            errors.append(f"home/{lang['code']}: missing translation for: {src[:80]}")
            return src
        return strings[src]
    return PLACEHOLDER.sub(repl, html)


def ui(strings, lang, key):
    if lang["code"] == "en":
        return key
    return strings[key]


def localize_app_href(href, app, lang, available):
    if lang["code"] == "en" or lang["code"] not in available.get(app, set()):
        return href
    folder = APP_DIRS[app]
    prefix = f"/{folder}/"
    if not href.startswith(prefix):
        return href
    rest = href[len(prefix):]
    return f"/{folder}/{lang['folder']}/{rest}"


def rewrite_links(html, lang, available):
    def repl(match):
        href = match.group(1)
        for app, folder in APP_DIRS.items():
            if href == f"/{folder}/" or href.startswith(f"/{folder}/"):
                return 'href="' + localize_app_href(href, app, lang, available) + '"'
        if href == "/":
            return 'href="' + home_path(lang) + '"'
        return match.group(0)
    return re.sub(r'href="([^"]*)"', repl, html)


def reorder_and_note(html, lang, available, strings):
    if lang["code"] == "en":
        return html
    note = ui(strings, lang, "English")

    def split(pattern, block):
        items = pattern.findall(block)
        supported, fallback = [], []
        for item in items:
            app = re.search(r'data-app="([^"]+)"', item).group(1)
            if lang["code"] in available.get(app, set()):
                supported.append(item)
            else:
                if item.lstrip().startswith("<article"):
                    item = item.replace(
                        '<div class="card-meta">',
                        f'<div class="card-meta">\n              <p class="lang-note">{note}</p>',
                        1,
                    )
                else:
                    item = item.replace("</li>", f' <span class="lang-note">{note}</span></li>', 1)
                fallback.append(item)
        return "".join(supported + fallback)

    cards = CARD_RE.findall(html)
    if len(cards) != 8:
        raise SystemExit(f"expected 8 app cards, found {len(cards)}")
    html = CARD_RE.sub("", html, count=8)
    html = html.replace('<div class="app-cards">', '<div class="app-cards">' + split(CARD_RE, "".join(cards)), 1)

    items = SUPPORT_RE.findall(html)
    if len(items) != 8:
        raise SystemExit(f"expected 8 support rows, found {len(items)}")
    html = SUPPORT_RE.sub("", html, count=8)
    html = html.replace('<ul class="support-list">', '<ul class="support-list">' + split(SUPPORT_RE, "".join(items)), 1)
    return html


def hreflang_block(site):
    base = site["baseUrl"]
    lines = []
    for lang in site["languages"]:
        lines.append(f'  <link rel="alternate" hreflang="{lang["hreflang"]}" href="{base}{home_path(lang)}">')
    lines.append(f'  <link rel="alternate" hreflang="x-default" href="{base}/">')
    return "\n".join(lines) + "\n"


def picker_block(site, lang, strings):
    label = ui(strings, lang, "Language")
    items = []
    for other in site["languages"]:
        href = home_path(other)
        current = ' aria-current="true"' if other["code"] == lang["code"] else ""
        items.append(
            f'        <li><a href="{href}" lang="{other["htmlLang"]}" hreflang="{other["hreflang"]}"{current}>{other["name"]}</a></li>'
        )
    return (
        f'\n      <details class="lang-picker">\n'
        f'        <summary aria-label="{label}">{lang["name"]}</summary>\n'
        f'        <ul>\n' + "\n".join(items) + "\n        </ul>\n"
        f'      </details>'
    )


def suggestion_block(site, lang, strings):
    # Hidden until the optional script finds a closer language. No redirect.
    template = ui(strings, lang, "This page is also available in {language}.")
    action = ui(strings, lang, "Show this page in {language}")
    dismiss = ui(strings, lang, "Dismiss language suggestion")
    payload = {
        "current": lang["code"],
        "languages": [
            {
                "code": item["code"],
                "htmlLang": item["htmlLang"],
                "name": item["name"],
                "href": home_path(item),
            }
            for item in site["languages"]
        ],
        "message": template,
        "action": action,
        "dismiss": dismiss,
        "englishName": ui(strings, lang, "English"),
    }
    data = json.dumps(payload, ensure_ascii=False)
    return (
        '\n  <div class="lang-suggest" hidden></div>\n'
        f'  <script type="application/json" id="lang-suggest-data">{data}</script>\n'
        '  <script src="/i18n/home-lang.js" defer></script>\n'
    )


def build_page(site, lang, available, errors):
    tpl = (I18N / "templates" / "home.tpl.html").read_text(encoding="utf-8")
    strings = {} if lang["code"] == "en" else load_json(I18N / "strings" / "home" / f"{lang['code']}.json")
    if lang["code"] != "en":
        source = load_json(I18N / "strings" / "home" / "_source.en.json")
        for key in source:
            if key not in strings:
                errors.append(f"home/{lang['code']}: missing translation for: {key[:80]}")
    html = translate(tpl, lang, strings, errors)
    html = rewrite_links(html, lang, available)
    html = reorder_and_note(html, lang, available, strings)

    dir_attr = f' dir="{lang["dir"]}"' if lang.get("dir") else ""
    html, n = re.subn(r'<html lang="[^"]*">', f'<html lang="{lang["htmlLang"]}"{dir_attr}>', html, count=1)
    if n != 1:
        errors.append(f"home/{lang['code']}: missing html lang")

    url = site["baseUrl"] + home_path(lang)
    html = re.sub(r'(<link rel="canonical" href=")[^"]*(">)', lambda m: m.group(1) + url + m.group(2), html)
    html = re.sub(r'(<meta property="og:url" content=")[^"]*(">)', lambda m: m.group(1) + url + m.group(2), html)
    if lang["code"] != "en":
        locale = lang["htmlLang"].replace("-", "_")
        html = html.replace(
            '<meta property="og:type" content="website">',
            f'<meta property="og:type" content="website">\n  <meta property="og:locale" content="{locale}">',
            1,
        )

    html = html.replace(
        "</head>",
        hreflang_block(site) + '  <link rel="stylesheet" href="/i18n/lang-switch.css">\n</head>',
        1,
    )
    html = html.replace("</nav>\n    </div>\n  </header>", "</nav>" + picker_block(site, lang, strings) + "\n    </div>\n  </header>", 1)
    html = html.replace("</header>\n", "</header>\n" + suggestion_block(site, lang, strings), 1)
    return html


def sitemap(site):
    base = site["baseUrl"]
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for lang in site["languages"]:
        lines.append("  <url>")
        lines.append(f"    <loc>{base}{home_path(lang)}</loc>")
        lines.append("  </url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def outputs(site, errors):
    available = app_langs(site)
    pages = {}
    for lang in site["languages"]:
        rel = "index.html" if lang["code"] == "en" else f"{lang['folder']}/index.html"
        pages[rel] = build_page(site, lang, available, errors)
    pages["sitemap.xml"] = sitemap(site)
    return pages


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    site = load_json(I18N / "site-languages.json")
    errors = []
    pages = outputs(site, errors)
    for err in errors:
        print("ERROR:", err, file=sys.stderr)
    if errors:
        sys.exit(1)
    stale = []
    written = []
    for rel, html in pages.items():
        out = ROOT / rel
        if args.check:
            if not out.exists() or out.read_text(encoding="utf-8") != html:
                stale.append("/" + rel)
        else:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(html, encoding="utf-8")
            written.append("/" + rel)
    if args.check:
        for rel in stale:
            print("OUT OF DATE:", rel)
        print("home check:", "OK" if not stale else f"{len(stale)} stale")
        sys.exit(1 if stale else 0)
    print(f"wrote {len(written)} home files")
    for rel in written:
        print(" ", rel)


if __name__ == "__main__":
    main()
