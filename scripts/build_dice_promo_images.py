#!/usr/bin/env python3
"""Build localized Ultimate Dice Bag promotional banners and overlay-only screenshots.

Native app captures already exist for dice-home, dice-characters, dice-custom,
dice-tracker, dice-ipad-bags, and dice-ipad-keep. This script must not rewrite
those files. It only redraws banners and the dice-advantage and dice-reroll
overlays, which have no matching native capture.
"""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OVERLAYS = json.loads((ROOT / "i18n/strings/ultimate-dice-bag/promo-overlays.json").read_text(encoding="utf-8"))
# Native captures live at assets/screenshots/<stem>-<lang>.{jpg,webp}.
# Do not add those stems here, or a rebuild will paint over the app UI.
SHOTS = [
    "dice-reroll",
    "dice-advantage",
]
NATIVE_SHOTS = [
    "dice-home",
    "dice-characters",
    "dice-custom",
    "dice-tracker",
    "dice-ipad-bags",
    "dice-ipad-keep",
]
LANGS = [lang for lang in OVERLAYS if lang != "en"]

FONT_LATIN = "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"
FONT_LATIN_REG = "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"
FONT_CJK = {
    "ja": "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "ko": "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "zh-hans": "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "zh-hant": "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
}
FONT_CJK_REG = {
    "ja": "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "ko": "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "zh-hans": "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "zh-hant": "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
}
CJK_INDEX = {"ja": 0, "ko": 1, "zh-hans": 2, "zh-hant": 3}


def font_for(lang, size, bold=True):
    if lang in FONT_CJK:
        path = FONT_CJK[lang] if bold else FONT_CJK_REG[lang]
        return ImageFont.truetype(path, size=size, index=CJK_INDEX[lang])
    path = FONT_LATIN if bold else FONT_LATIN_REG
    if not Path(path).exists():
        path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    return ImageFont.truetype(path, size=size)


def fit_font(draw, text, lang, max_width, start, bold=True, min_size=16):
    size = start
    while size > min_size:
        font = font_for(lang, size, bold=bold)
        if draw.textlength(text, font=font) <= max_width:
            return font
        size -= 1
    return font_for(lang, min_size, bold=bold)


def paint_header(im, y0, y1):
    """Fill the title band with the header color sampled from the side margins."""
    px = im.load()
    w, _ = im.size
    for y in range(y0, y1):
        samples = [px[8, y], px[w - 9, y], px[20, y], px[w - 21, y]]
        r = sum(c[0] for c in samples) // len(samples)
        g = sum(c[1] for c in samples) // len(samples)
        b = sum(c[2] for c in samples) // len(samples)
        for x in range(w):
            px[x, y] = (r, g, b)


def paint_banner_tagline(im):
    """Cover the English tagline by cloning wood grain from just below it."""
    px = im.load()
    w, h = im.size
    y0, y1 = 140, 182
    src0 = 186
    for y in range(y0, y1):
        src_y = src0 + (y - y0)
        if src_y >= h:
            src_y = h - 1
        # Feather the clone into the original wood at the band edges.
        edge = min(y - y0, y1 - 1 - y)
        mix = 1.0 if edge >= 6 else edge / 6
        for x in range(620, 1420):
            src = px[x, src_y]
            if mix >= 1:
                px[x, y] = src
            else:
                dst = px[x, y]
                px[x, y] = tuple(int(dst[i] * (1 - mix) + src[i] * mix) for i in range(3))


def draw_centered(draw, text, font, y, fill, width):
    tw = draw.textlength(text, font=font)
    draw.text(((width - tw) / 2, y), text, font=font, fill=fill)


def build_banner(lang, dest_jpg, dest_webp):
    im = Image.open(ROOT / "assets/banners/ultimate-dice-bag.jpg").convert("RGB")
    paint_banner_tagline(im)
    draw = ImageDraw.Draw(im)
    tagline = OVERLAYS[lang]["tagline"]
    font = fit_font(draw, tagline, lang, 1100, 28, bold=False, min_size=18)
    draw_centered(draw, tagline, font, 148, (62, 42, 28), im.size[0])
    im.save(dest_jpg, quality=88, optimize=True)
    im.save(dest_webp, quality=82, method=6)


def build_shot(lang, stem, dest_jpg, dest_webp):
    im = Image.open(ROOT / f"assets/screenshots/{stem}.jpg").convert("RGB")
    title, subtitle = OVERLAYS[lang][stem]
    if stem.startswith("dice-ipad"):
        paint_header(im, 48, 156)
        title_y, sub_y, max_w, title_size, sub_size = 58, 108, 900, 42, 24
    else:
        paint_header(im, 52, 156)
        title_y, sub_y, max_w, title_size, sub_size = 64, 112, 540, 34, 20
    draw = ImageDraw.Draw(im)
    title_font = fit_font(draw, title, lang, max_w, title_size, bold=True, min_size=18)
    sub_font = fit_font(draw, subtitle, lang, max_w, sub_size, bold=False, min_size=14)
    draw_centered(draw, title, title_font, title_y, (255, 255, 255), im.size[0])
    draw_centered(draw, subtitle, sub_font, sub_y, (255, 236, 236), im.size[0])
    im.save(dest_jpg, quality=86, optimize=True)
    im.save(dest_webp, quality=80, method=6)


def main():
    out_banner = ROOT / "assets/banners"
    out_shots = ROOT / "assets/screenshots"
    written = []
    for lang in LANGS:
        jpg = out_banner / f"ultimate-dice-bag-{lang}.jpg"
        webp = out_banner / f"ultimate-dice-bag-{lang}.webp"
        build_banner(lang, jpg, webp)
        written.extend([jpg, webp])
        for stem in SHOTS:
            if stem in NATIVE_SHOTS:
                raise SystemExit(f"refusing to overwrite native screenshot stem: {stem}")
            jpg = out_shots / f"{stem}-{lang}.jpg"
            webp = out_shots / f"{stem}-{lang}.webp"
            build_shot(lang, stem, jpg, webp)
            written.extend([jpg, webp])
    print(f"wrote {len(written)} images")


if __name__ == "__main__":
    main()
