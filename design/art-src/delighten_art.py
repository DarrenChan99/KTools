"""Pictures for Lighten's Action list (add or fill pockets) and its Delighten hover picture, made from Lighten's own: python3 design/art-src/delighten_art.py (needs pillow, numpy)."""
import os
import shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'resources')
BLUE, EDGE = (47, 143, 224, 255), (22, 84, 140, 255)
SIZES = [(16, '16x16.png'), (32, '16x16@2x.png'), (32, '32x32.png'), (64, '32x32@2x.png')]


def icon(px, bold):
    """Lighten's plate with the pockets closed and an undo arrow on top."""
    n = 1024
    im = Image.open(os.path.join(RES, 'lighten', '64x64@2x.png')).convert('RGBA').resize((n, n), Image.LANCZOS)
    k = n / 128.0
    d = ImageDraw.Draw(im)
    top = [(39, 24), (119, 59), (89, 94), (8, 57)]                   # the pocketed part of the top face
    d.polygon([(x * k, y * k) for x, y in top], fill=(246, 249, 251, 255))
    big = 4 if bold else 0
    c, r, w = (63, 57), 21 + big, 9 + big * 1.5                      # the arrow, flattened a little like the plate
    layer = Image.new('RGBA', (n, n))
    a = ImageDraw.Draw(layer)
    for grow, col in ((2.4, EDGE), (0, BLUE)):
        o = r + w / 2 + grow
        a.arc([(c[0] - o) * k, (c[1] - o) * k, (c[0] + o) * k, (c[1] + o) * k], 215 - grow, 505 + grow, fill=col, width=int((w + 2 * grow) * k))
        ang = np.radians(215)
        tip = np.array([c[0] + r * np.cos(ang), c[1] + r * np.sin(ang)])
        out, back = np.array([np.cos(ang), np.sin(ang)]), np.array([np.sin(ang), -np.cos(ang)])
        s = w * 1.25 + grow * 1.6
        a.polygon([tuple(q * k) for q in (tip + out * s - back * grow, tip - out * s - back * grow, tip + back * (s * 1.35))], fill=col)
    flat = layer.resize((n, int(n * .8)), Image.LANCZOS)
    im.alpha_composite(flat, (0, int(58 * k * .2)))
    return im.resize((px, px), Image.LANCZOS)


def clip(name, s):
    """Lighten's hover picture with the two plates changing places."""
    im = Image.open(os.path.join(RES, 'lighten', name)).convert('RGB')
    a = np.asarray(im).astype(float)
    h, w = a.shape[:2]
    y, x = np.mgrid[0:h, 0:w] / float(s)
    base = np.stack([x * 0 + 1, x, y, x * y, x * x, y * y], -1)      # the soft background, fitted around the plates
    plain, holes = (12, 6, 168, 106), (134, 90, 290, 192)
    inside = lambda b: (x >= b[0]) & (x < b[2]) & (y >= b[1]) & (y < b[3])
    ground = ~inside(plain) & ~inside(holes) & ~inside((134, 86, 166, 110))
    back = np.stack([base @ np.linalg.lstsq(base[ground], a[ground][:, c], rcond=None)[0] for c in range(3)], -1)
    out = Image.fromarray(np.clip(back, 0, 255).astype('uint8'))
    cut = lambda b: im.crop([v * s for v in b])

    def mask(b, side):
        """The plate alone: what differs from the background, on its own side of the picture's diagonal."""
        diff = np.abs(a - back).max(-1) > 6
        own = inside(b) & ~inside((138, 90, 161, 106)) & side
        m = Image.fromarray(((diff & own) * 255).astype('uint8')).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
        m = m.crop([v * s for v in b])
        wide = Image.new('L', (m.width + 2, m.height + 2))               # fill it: parts of the plate match the background
        wide.paste(m, (1, 1))
        ImageDraw.floodfill(wide, (0, 0), 128)
        return wide.point(lambda v: 0 if v == 128 else 255).crop((1, 1, m.width + 1, m.height + 1))
    upper = y < 98 - (x - 20) * .235 + 14                             # between the plates
    out.paste(cut(holes), (int(14 * s), int(6 * s)), mask(holes, ~upper))
    out.paste(cut(plain), (int(132 * s), int(92 * s)), mask(plain, upper))
    arrow = (138, 90, 161, 106)
    m = Image.fromarray(((np.abs(a - back).max(-1) > 25) * 255).astype('uint8')).crop([v * s for v in arrow])
    out.paste(cut(arrow), (int(116 * s), int(104 * s)), m)
    return out


if __name__ == '__main__':
    out = os.path.join(RES, 'options', 'action')
    for folder in ('lighten', 'delighten'):
        os.makedirs(os.path.join(out, folder), exist_ok=True)
    for px, name in SIZES:
        shutil.copy(os.path.join(RES, 'lighten', name), os.path.join(out, 'lighten', name))
        icon(px, name.startswith('16')).save(os.path.join(out, 'delighten', name))
    for name, s in (('toolclip.png', 1), ('toolclip@2x.png', 2)):
        clip(name, s).save(os.path.join(out, name.replace('toolclip', 'delighten')))
