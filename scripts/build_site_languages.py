#!/usr/bin/env python3
"""Recompute the site-wide language list from every app's locales.

Sources, unioned:
  - i18n/config.json apps.*.languages
  - i18n/strings/<app>/<lang>.json (except English source and promo overlays)
  - locale folders that contain index.html under each app directory

Writes i18n/site-languages.json. Native names, html lang, hreflang, and text
direction come from i18n/config.json. Folder names are the repo locale codes.

Usage:
  python3 scripts/build_site_languages.py
  python3 scripts/build_site_languages.py --check
"""
import argparse, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
I18N = ROOT / "i18n"
SKIP_JSON = {"_source.en.json", "promo-overlays.json"}
SKIP_DIRS = {"support", "privacy", "mac", "data"}


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def app_languages(cfg):
    """Return {app_name: set(locale codes)} including English."""
    found = {}
    for app_name, app in cfg["apps"].items():
        langs = set(app.get("languages", []))
        strings = I18N / "strings" / app_name
        if strings.is_dir():
            for path in strings.glob("*.json"):
                if path.name not in SKIP_JSON:
                    langs.add(path.stem)
        app_dir = ROOT / app["dir"]
        if app_dir.is_dir():
            for child in app_dir.iterdir():
                if child.is_dir() and child.name not in SKIP_DIRS and (child / "index.html").exists():
                    langs.add(child.name)
        langs.add("en")
        found[app_name] = langs
    # Apps that have pages but no i18n config entry, such as Trail Marker.
    known_dirs = {app["dir"] for app in cfg["apps"].values()}
    for child in ROOT.iterdir():
        if not child.is_dir() or child.name in known_dirs or child.name.startswith("."):
            continue
        if (child / "index.html").exists() and child.name not in {"assets", "i18n", "scripts"}:
            langs = {"en"}
            for sub in child.iterdir():
                if sub.is_dir() and sub.name not in SKIP_DIRS and (sub / "index.html").exists():
                    langs.add(sub.name)
            found[child.name] = langs
    return found


def build(cfg):
    per_app = app_languages(cfg)
    codes = set()
    for langs in per_app.values():
        codes.update(langs)
    unknown = sorted(code for code in codes if code not in cfg["languages"])
    if unknown:
        raise SystemExit("locale codes missing from i18n/config.json languages: " + ", ".join(unknown))

    # Keep the order already used in config.json, with English first.
    ordered = ["en"] + [code for code in cfg["languages"] if code != "en" and code in codes]
    languages = []
    for code in ordered:
        meta = cfg["languages"][code]
        entry = {
            "code": code,
            "folder": "" if code == "en" else code,
            "name": meta["name"],
            "htmlLang": meta["htmlLang"],
            "hreflang": meta["hreflang"],
            "apps": sorted(app for app, langs in per_app.items() if code in langs),
        }
        if meta.get("dir"):
            entry["dir"] = meta["dir"]
        languages.append(entry)
    return {
        "baseUrl": "https://pinerivercodeworks.com",
        "languages": languages,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    cfg = load_json(I18N / "config.json")
    data = build(cfg)
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    out = I18N / "site-languages.json"
    if args.check:
        current = out.read_text(encoding="utf-8") if out.exists() else ""
        if current != text:
            print("OUT OF DATE: i18n/site-languages.json")
            sys.exit(1)
        print("site languages: OK")
        return
    out.write_text(text, encoding="utf-8")
    print(f"wrote {out.relative_to(ROOT)} ({len(data['languages'])} languages)")


if __name__ == "__main__":
    main()
