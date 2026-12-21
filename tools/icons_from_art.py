"""Cut toolbar icons out of the approved icon sheet (a PNG with dark cards) and write Fusion's PNG sizes.

    python3 tools/icons_from_art.py SHEET.png

The card colour is removed with an edge-only matte: the art stays opaque and only its anti-aliased rim
is blended, so the icons read on light and dark toolbars. Masters are saved to resources/icons_src/art/<name>.png.
Smart Hole and Bolt Pattern are not taken from the sheet: tools/icons.py draws them.
Standoff ("Drilled beam") and mold ("B Raised cores") come from their own 281 x 315 cards,
resources/icons_src/art/<name>-card.png, cut with master(card, (8, 8, 273, 250)) and scaled() like the sheet icons.
"""
import os
import sys
import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARD = (43, 48, 54)
# name: card box (x0, y0, x1, y1) on the 1680 x 1120 sheet, label excluded
BOXES = {
    'pulley': (92, 165, 412, 402),
    'belt': (484, 165, 804, 402),
    'gear': (876, 165, 1196, 402),
    'lighten': (1268, 165, 1588, 402),
    'ccdist': (680, 535, 1000, 770),
}
SIZES = [(16, '16x16.png'), (32, '16x16@2x.png'), (32, '32x32.png'), (64, '32x32@2x.png'), (64, '64x64.png'), (128, '64x64@2x.png')]


def matte(rgb, bg, soft=64.0):
    """Opaque where the art differs clearly from the card; only the anti-aliased rim is partly
    transparent, with the card colour taken back out of it. Pockets that show the card go clear."""
    c = rgb.astype(np.float64)
    b = np.array(bg, np.float64)
    d = np.abs(c - b).max(axis=2)
    a = np.clip(d / soft, 0, 1)
    safe = np.where(a > 1e-6, a, 1)[..., None]
    col = np.clip((c - (1 - a[..., None]) * b) / safe, 0, 255)
    return np.dstack([col, a * 255]).astype(np.uint8)


def master(sheet, box):
    crop = np.asarray(sheet.convert('RGB').crop(box))
    rgba = matte(crop, CARD)
    alpha = rgba[..., 3]
    ys, xs = np.nonzero(alpha > 24)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    rgba = rgba[y0:y1, x0:x1]
    h, w = rgba.shape[:2]
    s = int(max(w, h) * 1.04) + 2
    out = np.zeros((s, s, 4), np.uint8)
    oy, ox = (s - h) // 2, (s - w) // 2
    out[oy:oy + h, ox:ox + w] = rgba
    return Image.fromarray(out, 'RGBA')


def scaled(img, px):
    small = img.convert('RGBa').resize((px, px), Image.LANCZOS).convert('RGBA')
    if px <= 32:
        small = small.filter(ImageFilter.UnsharpMask(radius=0.6, percent=60, threshold=0))
    return small


def main(sheet_path):
    sheet = Image.open(sheet_path)
    if sheet.size != (1680, 1120):
        sheet = sheet.resize((1680, 1120), Image.LANCZOS)
    art = os.path.join(ROOT, 'resources', 'icons_src', 'art')
    os.makedirs(art, exist_ok=True)
    for name, box in BOXES.items():
        m = master(sheet, box)
        m.save(os.path.join(art, name + '.png'))
        d = os.path.join(ROOT, 'resources', name)
        os.makedirs(d, exist_ok=True)
        for px, fn in SIZES:
            scaled(m, px).save(os.path.join(d, fn))
        print(name, m.size)


if __name__ == '__main__':
    main(sys.argv[1])
