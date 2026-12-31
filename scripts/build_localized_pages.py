#!/usr/bin/env python3
"""Generate the localized marketing, support, and privacy pages.

Inputs (all under i18n/):
  config.json                      apps, languages, page types, UI labels
  templates/<app>-<page>.tpl.html  English pages with {{t:English text}} placeholders
  strings/<app>/<lang>.json        {"English text": "translation"} for each language

Outputs:
  <app>/<page>/index.html                 English (root) pages, with hreflang + switcher
  <app>/<lang>/<page>/index.html          localized pages

Usage:
  python3 scripts/build_localized_pages.py            # write pages
  python3 scripts/build_localized_pages.py --check    # fail if output differs from files on disk

To change layout: edit the English page, copy it over i18n/templates/<app>-<page>.html,
run scripts/extract_strings.py to refresh the .tpl.html and _source.en.json, translate any
new strings in each strings/<app>/<lang>.json, then run this script.
"""
import argparse, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
I18N = ROOT / "i18n"
PLACEHOLDER = re.compile(r"\{\{t:(.*?)\}\}", re.S)


def load_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def page_path(app_dir, lang, page_sub):
    prefix = f"/{app_dir}/" + ("" if lang == "en" else f"{lang}/")
    return prefix + page_sub


def hreflang_block(cfg, app, page_sub):
    base = app.get("baseUrl", cfg["baseUrl"])
    lines = []
    for lang in app["languages"]:
        L = cfg["languages"][lang]
        lines.append(f'  <link rel="alternate" hreflang="{L["hreflang"]}" href="{base}{page_path(app["dir"], lang, page_sub)}">')
    lines.append(f'  <link rel="alternate" hreflang="x-default" href="{base}{page_path(app["dir"], "en", page_sub)}">')
    return "\n".join(lines) + "\n"


def switcher_block(cfg, app, lang, page_sub):
    label = cfg["ui"][lang]["language"]
    names = app.get("languageNames", {})
    items = []
    for other in app["languages"]:
        L = cfg["languages"][other]
        name = names.get(other, L["name"])
        href = page_path(app["dir"], other, page_sub)
        if other == lang:
            items.append(f'      <li><a href="{href}" lang="{L["htmlLang"]}" hreflang="{L["hreflang"]}" aria-current="true">{name}</a></li>')
        else:
            items.append(f'      <li><a href="{href}" lang="{L["htmlLang"]}" hreflang="{L["hreflang"]}">{name}</a></li>')
    return (
        f'\n  <nav class="lang-switch" aria-label="{label}">\n'
        f'    <div class="wrap wide">\n'
        f'      <span class="lang-switch-label">{label}</span>\n'
        f'      <ul>\n' + "\n".join(items) + "\n      </ul>\n"
        f'    </div>\n'
        f'  </nav>\n'
    )


def localize_links(html, app_dir, lang):
    if lang == "en":
        return html
    # Point this app's own page links at the same language; assets and other apps stay as they are.
    pattern = re.compile(r'(href=")/' + re.escape(app_dir) + r'/(?=(?:support/|privacy/)?(?:#[^"]*)?")')
    return pattern.sub(lambda m: m.group(1) + f"/{app_dir}/{lang}/", html)


def build_page(cfg, app_name, app, lang, page, page_sub, errors):
    tpl = (I18N / "templates" / f"{app_name}-{page}.tpl.html").read_text(encoding="utf-8")
    if lang == "en":
        strings = {}
    else:
        strings = load_json(I18N / "strings" / app_name / f"{lang}.json")

    def repl(m):
        src = m.group(1)
        if lang == "en":
            return src
        if src not in strings:
            errors.append(f"{app_name}/{lang}/{page}: missing translation for: {src[:80]}")
            return src
        return strings[src]

    html = PLACEHOLDER.sub(repl, tpl)
    L = cfg["languages"][lang]
    dir_attr = f' dir="{L["dir"]}"' if L.get("dir") else ""
    html, n = re.subn(r'<html lang="[^"]*">', f'<html lang="{L["htmlLang"]}"{dir_attr}>', html, count=1)
    assert n == 1
    html = localize_links(html, app["dir"], lang)
    html = localize_screenshots(html, app_name, lang, page, errors)
    html = drop_flex_fuel_map_section(html, app_name, lang, page, errors)

    url = app.get("baseUrl", cfg["baseUrl"]) + page_path(app["dir"], lang, page_sub)
    if lang != "en":
        html = re.sub(r'(<link rel="canonical" href=")[^"]*(">)', lambda m: m.group(1) + url + m.group(2), html)
        html = re.sub(r'(<meta property="og:url" content=")[^"]*(">)', lambda m: m.group(1) + url + m.group(2), html)
        html = re.sub(r'(<meta property="og:locale" content=")[^"]*(">)', lambda m: m.group(1) + L["htmlLang"].replace("-", "_") + m.group(2), html)

    html = html.replace("</head>", hreflang_block(cfg, app, page_sub) + '  <link rel="stylesheet" href="/i18n/lang-switch.css">\n</head>', 1)
    # Keep the live Cartographer support stylesheet after the generated switcher CSS.
    support_css = '  <link rel="stylesheet" href="/graveyard-cartographer/support/support-docs.css">\n'
    if support_css in html:
        html = html.replace(support_css, "", 1)
        html = html.replace(
            '  <link rel="stylesheet" href="/i18n/lang-switch.css">\n',
            '  <link rel="stylesheet" href="/i18n/lang-switch.css">\n' + support_css,
            1,
        )
    html, n = re.subn(r"</header>\n", lambda m: "</header>\n" + switcher_block(cfg, app, lang, page_sub), html, count=1)
    assert n == 1
    return html


# Localized marketing screenshots. Each non-English marketing page shows that
# language's own promo screenshots where a localized capture exists. Keys are the
# English asset stems; values map a language folder to its localized stem under
# /assets/screenshots/. Languages or screens not listed keep the English image
# (no localized capture exists for them yet).
LOCALIZED_SHOTS = {
    "flex-fuel": {
        "flex-fuel-iphone": {l: f"flex-fuel-iphone-{l}" for l in ["es", "es-419", "pt-br", "fr", "sv", "fi", "de", "hu", "th", "cs"]},
        "flex-fuel-ipad": {l: f"flex-fuel-ipad-{l}" for l in ["es", "es-419", "pt-br", "fr", "sv", "fi", "de", "hu", "th", "cs"]},
    },
    "ultimate-dice-bag": {
        stem: {
            **({"es-419": f"{stem}-es-419"} if stem in {
                "dice-home", "dice-characters", "dice-custom", "dice-tracker", "dice-ipad-bags", "dice-ipad-keep"
            } else {}),
            **{lang: f"{stem}-{lang}" for lang in [
                "ja", "de", "fr", "it", "es", "pt-br", "zh-hant", "pl", "ko", "nl",
                "sv", "da", "nb", "fi", "cs", "hu", "ro", "pt-pt", "tr", "zh-hans",
            ]},
        }
        for stem in [
            "dice-home", "dice-characters", "dice-reroll", "dice-custom",
            "dice-advantage", "dice-tracker", "dice-ipad-bags", "dice-ipad-keep",
        ]
    },
}

# Localized marketing banners. English and es-419 keep the English banner.
LOCALIZED_BANNERS = {
    "ultimate-dice-bag": {
        lang: f"ultimate-dice-bag-{lang}"
        for lang in [
            "ja", "de", "fr", "it", "es", "pt-br", "zh-hant", "pl", "ko", "nl",
            "sv", "da", "nb", "fi", "cs", "hu", "ro", "pt-pt", "tr", "zh-hans",
        ]
    },
}


def localize_screenshots(html, app_name, lang, page, errors):
    if lang == "en" or page != "marketing":
        return html
    for stem, per_lang in LOCALIZED_SHOTS.get(app_name, {}).items():
        new = per_lang.get(lang)
        if not new:
            continue
        for ext in ("jpg", "webp"):
            old_ref = f"/assets/screenshots/{stem}.{ext}"
            new_ref = f"/assets/screenshots/{new}.{ext}"
            if not (ROOT / new_ref.lstrip("/")).exists():
                errors.append(f"{app_name}/{lang}/{page}: localized screenshot missing: {new_ref}")
                continue
            if old_ref not in html:
                errors.append(f"{app_name}/{lang}/{page}: expected screenshot reference not found: {old_ref}")
                continue
            html = html.replace(old_ref, new_ref)
    banner = LOCALIZED_BANNERS.get(app_name, {}).get(lang)
    if banner:
        for ext in ("jpg", "webp"):
            old_ref = f"/assets/banners/ultimate-dice-bag.{ext}"
            new_ref = f"/assets/banners/{banner}.{ext}"
            if app_name == "ultimate-dice-bag":
                if not (ROOT / new_ref.lstrip("/")).exists():
                    errors.append(f"{app_name}/{lang}/{page}: localized banner missing: {new_ref}")
                elif old_ref not in html and f"ultimate-dice-bag.{ext}" not in html:
                    errors.append(f"{app_name}/{lang}/{page}: expected banner reference not found: {old_ref}")
                else:
                    html = html.replace(f"ultimate-dice-bag.{ext}", f"{banner}.{ext}")
    return html


# Flex Fuel's Find E85 Nearby (map) section is shown on the English marketing page
# only. Every non-English Flex Fuel marketing page drops that whole section (the
# "New in version 2.1: Find E85 Nearby" text and the two E85 Nearby screenshots).
FLEX_FUEL_MAP_SECTION = re.compile(
    r'\n    <section class="section">\n      <div class="coming">.*?</section>\n',
    re.S,
)


def drop_flex_fuel_map_section(html, app_name, lang, page, errors):
    if app_name != "flex-fuel" or page != "marketing" or lang == "en":
        return html
    html, n = FLEX_FUEL_MAP_SECTION.subn("", html, count=1)
    if n != 1 or "flex-fuel-e85-" in html or 'class="coming"' in html:
        errors.append(f"{app_name}/{lang}/{page}: could not remove the Find E85 Nearby section")
    return html


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--app", action="append", help="only build this app (repeatable)")
    args = ap.parse_args()
    cfg = load_json(I18N / "config.json")
    errors, written, stale = [], [], []
    for app_name, app in cfg["apps"].items():
        if args.app and app_name not in args.app:
            continue
        for lang in app["languages"]:
            for page, sub in cfg["pages"].items():
                html = build_page(cfg, app_name, app, lang, page, sub, errors)
                rel = page_path(app["dir"], lang, sub) + "index.html"
                out = ROOT / rel.lstrip("/")
                if args.check:
                    if not out.exists() or out.read_text(encoding="utf-8") != html:
                        stale.append(rel)
                else:
                    out.parent.mkdir(parents=True, exist_ok=True)
                    out.write_text(html, encoding="utf-8")
                    written.append(rel)
    for e in errors:
        print("ERROR:", e, file=sys.stderr)
    if errors:
        sys.exit(1)
    if args.check:
        for s in stale:
            print("OUT OF DATE:", s)
        print("check:", "OK" if not stale else f"{len(stale)} stale")
        sys.exit(1 if stale else 0)
    print(f"wrote {len(written)} pages")
    for w in written:
        print(" ", w)


if __name__ == "__main__":
    main()
