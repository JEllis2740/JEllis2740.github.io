# Localized app pages and home page

The marketing, support, and privacy pages for **Flex Fuel**, **Ultimate Dice Bag**, **Graveyard Cartographer**, **Brink Tracker**, **Clue Worksheet** (`/clue-tracker/`), **Seed Timer**, **Trail Marker**, and **Pine River Football** are generated from templates plus per-language string files.
Each app includes the standard site languages en, es-419, es, pt-BR, pt-PT, fr, fr-CA, de, it, nl, pl, cs, sv, nb, da, fi, tr, vi, ja, ko, zh-Hans, and zh-Hant, plus any extra languages that app already offered.
Don't hand-edit the generated HTML; edit the sources here and regenerate.

## Layout

- `config.json`: apps, language list, `<html lang>` / `hreflang` codes, native language names, and the switcher label per language.
- `templates/<app>-<page>.html`: snapshot of the English page the template was made from.
- `templates/<app>-<page>.tpl.html`: the same page with `{{t:English text}}` placeholders.
- `strings/<app>/_source.en.json`: every translatable English string, in page order.
- `strings/<app>/<lang>.json`: `{ "English text": "translation" }`. Paragraphs that contain links include the `<a ...>` markup, so the link can move to fit the language. Blocks with inline `<span>`, `<strong>`, or `<em>` markup are kept whole for the same reason. Keep every `href` unchanged.
- `lang-switch.css`: styling for the language switcher bar.

Review quotes, reviewer names, and product names are not placeholders; they stay as written.

## URLs

English stays at the root (`/flex-fuel/`, `/flex-fuel/support/`, `/flex-fuel/privacy/`).
Other languages live in subfolders (`/flex-fuel/fr/`, `/flex-fuel/fr/support/`, `/flex-fuel/fr/privacy/`,
`/ultimate-dice-bag/es-419/`, ...). Every page gets `hreflang` alternates for all of that app's languages
plus `x-default` (English), and a language switcher that stays on the same page type.

## Commands (from the repo root)

```bash
python3 scripts/build_localized_pages.py          # regenerate all pages
python3 scripts/build_localized_pages.py --app brink-tracker --app clue-tracker  # only these apps
python3 scripts/build_localized_pages.py --check  # fail if generated output differs from disk
python3 scripts/build_site_languages.py           # recompute i18n/site-languages.json from every app locale
python3 scripts/build_home_pages.py               # English home page plus one home page per site language
python3 scripts/build_home_pages.py --check
python3 scripts/verify_localized_pages.py        # UTF-8, lang, hreflang, links/assets, placeholders, leftovers
```

The home page language list is the union of every locale used by any app. Localized home pages live at `/<folder>/`, for example `/de/` and `/zh-hant/`. English stays at `/`. Each localized home page links an app to that language when the app has it, and otherwise to the English app page with a translated English note. Apps that support the language are listed first.

## Changing the layout or English text

1. Edit the English root page as usual.
2. Copy it over the snapshot: `cp flex-fuel/index.html i18n/templates/flex-fuel-marketing.html` (same for `support/index.html` and `privacy/index.html`).
3. `python3 scripts/extract_strings.py` refreshes the `.tpl.html` files and `_source.en.json`.
4. Add translations for any new strings to each `strings/<app>/<lang>.json` (the build fails and names any missing string).
5. `python3 scripts/build_localized_pages.py`, then `python3 scripts/verify_localized_pages.py`.

## Adding a language

Add it to `languages` in `config.json` (and the app's `languages` list, plus a `ui` label), create
`strings/<app>/<lang>.json`, and rebuild.

Brink Tracker, Clue Worksheet, Seed Timer, and Pine River Football canonical and hreflang URLs use `https://pinerivercodeworks.com`.
Their generated pages include the `© 2026 Pine River Codeworks LLC.` footer. Do not regenerate every app
from the older templates unless those templates have been refreshed, because a full rebuild can restore
earlier footers and layout on Flex Fuel, Ultimate Dice Bag, and Graveyard Cartographer.
