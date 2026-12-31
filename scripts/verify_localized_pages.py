#!/usr/bin/env python3
"""Verify generated localized pages: UTF-8, <html lang>, hreflang set, internal links/assets,
no leftover placeholders, language switcher targets, and leftover English UI labels."""
import json, re, sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse, unquote

ROOT = Path(__file__).resolve().parent.parent
cfg = json.loads((ROOT / "i18n" / "config.json").read_text(encoding="utf-8"))

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []
        self.lang = None
        self.alts = []
        self.switch = []
        self.in_switch = False
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "link" and a.get("rel") == "alternate" and "hreflang" in a:
            self.alts.append((a["hreflang"], a.get("href")))
        if tag == "nav" and "lang-switch" in (a.get("class") or ""):
            self.in_switch = True
        if tag == "a" and self.in_switch:
            self.switch.append(a.get("href"))
        for k in ("href", "src", "srcset"):
            if a.get(k):
                self.refs.append(a[k])
    def handle_endtag(self, tag):
        if tag == "nav":
            self.in_switch = False

def resolve(ref, page_file, BASE):
    if ref.startswith(("http://", "https://", "mailto:")):
        u = urlparse(ref)
        if not ref.startswith(BASE):
            return None  # external
        path = u.path
    elif ref.startswith("#"):
        return None
    elif ref.startswith("/"):
        path = urlparse(ref).path
    else:
        path = "/" + str((page_file.parent / urlparse(ref).path).resolve().relative_to(ROOT))
    p = ROOT / unquote(path).lstrip("/")
    if path.endswith("/"):
        p = p / "index.html"
    return p

SWITCH_RE = re.compile(r'<nav class="lang-switch".*?</nav>', re.S)
ENGLISH_LABELS = ["Privacy Policy", "Support</a>", ">Home<", "Open a support issue", "View on the App Store",
                  "Frequently asked questions", "What users say", "doing business as", "Effective date",
                  "Contact</h2>", "Pricing</h2>", "Language</", 'aria-label="Language"']

errors = []
checked = 0
for app_name, app in cfg["apps"].items():
    BASE = app.get("baseUrl", cfg["baseUrl"])
    expected_alts = [cfg["languages"][l]["hreflang"] for l in app["languages"]] + ["x-default"]
    for lang in app["languages"]:
        for page, sub in cfg["pages"].items():
            prefix = f"/{app['dir']}/" + ("" if lang == "en" else f"{lang}/")
            f = ROOT / (prefix + sub + "index.html").lstrip("/")
            checked += 1
            tag = str(f.relative_to(ROOT))
            try:
                html = f.read_bytes().decode("utf-8")
            except Exception as e:
                errors.append(f"{tag}: not valid UTF-8 ({e})"); continue
            p = Links(); p.feed(html)
            # Links outside the language switcher (the switcher intentionally links to other languages).
            q = Links(); q.feed(SWITCH_RE.sub("", html))
            if p.lang != cfg["languages"][lang]["htmlLang"]:
                errors.append(f"{tag}: html lang={p.lang!r}, expected {cfg['languages'][lang]['htmlLang']!r}")
            got = [h for h, _ in p.alts]
            if got != expected_alts:
                errors.append(f"{tag}: hreflang set {got} != {expected_alts}")
            for h, href in p.alts:
                want_lang = "en" if h == "x-default" else next(l for l in app["languages"] if cfg["languages"][l]["hreflang"] == h)
                want = BASE + f"/{app['dir']}/" + ("" if want_lang == "en" else f"{want_lang}/") + sub
                if href != want:
                    errors.append(f"{tag}: hreflang {h} -> {href}, expected {want}")
            if "{{t:" in html or "{{{" in html or "TODO" in html or "TBD" in html or re.search(r"\blorem\b", html, re.I):
                errors.append(f"{tag}: leftover placeholder token")
            for ref in p.refs:
                target = resolve(ref, f, BASE)
                if target is not None and not target.exists():
                    errors.append(f"{tag}: broken internal reference {ref}")
            # switcher: one link per language, same page type
            want_switch = [f"/{app['dir']}/" + ("" if l == "en" else f"{l}/") + sub for l in app["languages"]]
            if p.switch != want_switch:
                errors.append(f"{tag}: switcher links {p.switch} != {want_switch}")
            # localized page links to this app must stay in this language
            if lang != "en":
                for ref in q.refs:
                    if ref.startswith(f"/{app['dir']}/") and not ref.startswith(f"/{app['dir']}/{lang}/") and "/data/" not in ref and not ref.startswith(f"/{app['dir']}/mac/") and not ref.endswith(".css"):
                        errors.append(f"{tag}: link to English app page {ref}")
                body = re.sub(r"<nav class=\"lang-switch\".*?</nav>", "", html, flags=re.S)
                body = re.sub(r"<blockquote>.*?</blockquote>", "", body, flags=re.S)
                allowed = {"fr": ["Contact</h2>"], "sv": ["Support</a>"], "de": ["Support</a>"], "da": ["Support</a>"], "nl": ["Contact</h2>"], "ro": ["Contact</h2>"]}.get(lang, [])
                for lab in ENGLISH_LABELS:
                    if lab in body and lab not in allowed:
                        errors.append(f"{tag}: leftover English label {lab!r}")
            if "issues/new" in (ROOT / "i18n" / "templates" / f"{app_name}-{page}.html").read_text() and "https://github.com/JEllis2740/JEllis2740.github.io/issues/new" not in html:
                errors.append(f"{tag}: GitHub Issues support link missing")

# Home pages: composite language list, picker, hreflang, and localized app links.
site = json.loads((ROOT / "i18n" / "site-languages.json").read_text(encoding="utf-8"))
home_base = site["baseUrl"]
expected_home_alts = [lang["hreflang"] for lang in site["languages"]] + ["x-default"]
for lang in site["languages"]:
    rel = "index.html" if lang["code"] == "en" else f"{lang['folder']}/index.html"
    f = ROOT / rel
    checked += 1
    tag = rel
    try:
        html = f.read_bytes().decode("utf-8")
    except Exception as e:
        errors.append(f"{tag}: not valid UTF-8 ({e})")
        continue
    p = Links(); p.feed(html)
    want_lang = lang["htmlLang"]
    if p.lang != want_lang:
        errors.append(f"{tag}: html lang={p.lang!r}, expected {want_lang!r}")
    html_tag = re.search(r"<html\b[^>]*>", html)
    if lang.get("dir") and (not html_tag or f'dir="{lang["dir"]}"' not in html_tag.group(0)):
        errors.append(f"{tag}: missing dir={lang['dir']}")
    got = [h for h, _ in p.alts]
    if got != expected_home_alts:
        errors.append(f"{tag}: hreflang set {got} != {expected_home_alts}")
    for h, href in p.alts:
        if h == "x-default" or h == "en":
            want = home_base + "/"
        else:
            other = next(item for item in site["languages"] if item["hreflang"] == h)
            want = home_base + f"/{other['folder']}/"
        if href != want:
            errors.append(f"{tag}: hreflang {h} -> {href}, expected {want}")
    if 'class="lang-picker"' not in html:
        errors.append(f"{tag}: language picker missing")
    picker_hrefs = re.findall(r'<details class="lang-picker">.*?</details>', html, re.S)
    if not picker_hrefs:
        errors.append(f"{tag}: language picker markup missing")
    else:
        links = re.findall(r'href="([^"]+)"', picker_hrefs[0])
        want_links = ["/" if item["code"] == "en" else f"/{item['folder']}/" for item in site["languages"]]
        if links != want_links:
            errors.append(f"{tag}: picker links {links} != {want_links}")
    if "{{t:" in html or "TODO" in html or "TBD" in html:
        errors.append(f"{tag}: leftover placeholder token")
    if "&copy; 2026 Pine River Codeworks LLC." not in html:
        errors.append(f"{tag}: copyright line changed")
    for ref in p.refs:
        target = resolve(ref, f, home_base)
        if target is not None and not target.exists():
            errors.append(f"{tag}: broken internal reference {ref}")
    if lang["code"] != "en":
        body = re.sub(r'<details class="lang-picker">.*?</details>', "", html, flags=re.S)
        body = re.sub(r'<script type="application/json" id="lang-suggest-data">.*?</script>', "", body, flags=re.S)
        strings = json.loads((ROOT / "i18n" / "strings" / "home" / f"{lang['code']}.json").read_text(encoding="utf-8"))
        for lab in ["Home", "Privacy Policy", "View on the App Store", "Our Apps"]:
            if strings.get(lab) != lab and (f">{lab}<" in body or lab in body and lab != "Home"):
                errors.append(f"{tag}: leftover English label {lab!r}")
            if lab == "Home" and strings.get("Home") != "Home" and ">Home<" in body:
                errors.append(f"{tag}: leftover English label {lab!r}")
        for app in lang["apps"]:
            if app == "trail-marker":
                continue
            if f'href="/{app}/{lang["folder"]}/"' not in html:
                errors.append(f"{tag}: missing localized link for {app}")

sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
for lang in site["languages"]:
    loc = home_base + ("/" if lang["code"] == "en" else f"/{lang['folder']}/")
    if f"<loc>{loc}</loc>" not in sitemap:
        errors.append(f"sitemap.xml: missing {loc}")

print(f"checked {checked} pages")
for e in errors:
    print("FAIL:", e)
print("OK" if not errors else f"{len(errors)} problems")
sys.exit(1 if errors else 0)
