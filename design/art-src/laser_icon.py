"""Laser Sheet icon candidates, drawn with the shared renderer in tools/icons.py.

    python3 design/art-src/laser_icon.py OUT_DIR     # one SVG per candidate and size
The team chose C on 2026-12-21; its PNGs are in resources/laser/. The red beam is what tells it apart from CNC Plate, whose icon has a grey bit in a sheet.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'tools'))
from icons import PAL, Icon, circle, proj, rounded_rect  # noqa: E402

PAL['solid'] = dict(PAL['blue'], cap='#55aeea', line='#55aeea')
PAL['pale'] = dict(PAL['grey'], cap='#dfe4e9', line='#8b97a3')          # 16 px: softer outline, so it does not swallow the parts


def head(I, x, y, z0, size, order=60):
    """Laser head over x, y: red beam, spot on the sheet, dark cone, grey barrel."""
    r, tip, beam, cone, barrel, bw = {16: (6.6, 3.2, 9, 8, 8, 5.4), 32: (5.2, 1.5, 8, 9, 8, 2.6), 64: (4.8, 1.1, 9, 9, 9, 1.7)}[size]

    def draw(lw):
        sx, sy, _ = proj((x, y, z0))
        _, y1, _ = proj((x, y, z0 + beam))
        _, y2, _ = proj((x, y, z0 + beam + cone))
        k = abs(proj((0, 1, 0))[1])                      # how flat a circle looks from the camera
        d = PAL['dark']
        spot = '' if size == 16 else '<ellipse cx="%.2f" cy="%.2f" rx="%.2f" ry="%.2f" fill="#e0463c" opacity=".35"/>' % (sx, sy, bw * 2, bw * 2 * k)
        out = spot + '<path d="M%.2f,%.2fV%.2f" stroke="#e0463c" stroke-width="%.2f" stroke-linecap="round"/>' % (sx, sy, y1, bw)
        for a, b, c in ((-1, 1, d['hi']), (-0.1, 1, d['mid']), (0.5, 1, d['lo'])):
            out += '<path d="M%.2f,%.2fL%.2f,%.2fL%.2f,%.2fL%.2f,%.2fZ" fill="%s"/>' % (sx + a * tip, y1, sx + b * tip, y1, sx + b * r, y2 + r * k * .4, sx + a * r, y2 + r * k * .4, c)
        if size > 16:
            out += '<path d="M%.2f,%.2fL%.2f,%.2fH%.2fL%.2f,%.2f" fill="none" stroke="%s" stroke-width="LW" stroke-linejoin="round"/>' % (
                sx - r, y2, sx - tip, y1, sx + tip, sx + r, y2, d['line'])
        return out, [(sx - r, sy), (sx + r, y2)]
    I.flat(draw, order)
    I.extrude(circle(r, 32, (x, y)), z0 + beam + cone, z0 + beam + cone + barrel, 'pale' if size == 16 else 'grey', order=order + 1)


def board(I, w, h, size, cuts=(), order=0):
    I.extrude(rounded_rect(w, h, 1.5), 0, 4.5, 'pale' if size == 16 else 'grey', holes=cuts, order=order)


def slab(I, size, poly, order, holes=()):
    I.extrude(poly, 4.5, 6, 'solid' if size == 16 else 'blue', holes=holes, order=order)


def ell(cx, cy, s=1):
    """L-shaped part; s=-1 turns it half round so two lock together."""
    return [(cx + s * x, cy + s * y) for x, y in ((-10, -10), (10, -10), (10, -3), (-3, -3), (-3, 10), (-10, 10))]


def parts(size):
    """A: two finished parts on a sheet, the laser on the front one."""
    I = Icon()
    board(I, 46, 34, size)
    for i, x in enumerate((-10.7, 10.7)):
        slab(I, size, rounded_rect(16, 25, 3, c=(x, 0)), 2 + i, [] if size == 16 else [circle(2.5 if size == 32 else 2.1, 20, (x, y)) for y in (-6.5, 6.5)])
    head(I, 10.7, -12.5, 6, size)
    return I


def locked(size):
    """B: two L-shaped parts packed tight."""
    I = Icon()
    board(I, 40, 38, size)
    slab(I, size, ell(-5, -5), 3)
    slab(I, size, ell(5, 5, -1), 2)
    head(I, 5, -14, 6, size)
    return I


def used(size):
    """C (chosen): a used sheet, holes on the left, the new part in the space that is left. Below 64 px: one hole, plain part."""
    I = Icon()
    gone = {16: [rounded_rect(13, 23, 3, c=(-13, 0))], 32: [rounded_rect(13, 23, 4, c=(-13, 0))]}.get(
        size, [circle(5.6, 32, (-13, 6.5)), rounded_rect(12, 10, 2, c=(-13, -7.5))])
    board(I, 46, 34, size, gone)
    slab(I, size, rounded_rect(19, 25, 3, c=(9.5, 0)), 2, [circle(3, 24, (9.5, 5))] if size == 64 else [])
    head(I, 9.5, -12.5, 6, size)
    return I


def bitten(size):
    """D: a scrap with its corner gone, new parts packed around the gap."""
    I = Icon()
    I.extrude([(-22, -17), (22, -17), (22, 17), (0, 17), (0, 3), (-22, 3)], 0, 4.5, 'pale' if size == 16 else 'grey', order=0)
    slab(I, size, rounded_rect(17, 13, 2.5, c=(-11, -7)), 3)
    slab(I, size, rounded_rect(15, 27, 2.5, c=(11, 0)), 2, [] if size == 16 else [circle(3, 24, (11, 6))])
    head(I, 11, -13.5, 6, size)
    return I


CANDIDATES = {'A': parts, 'B': locked, 'C': used, 'D': bitten}

if __name__ == '__main__':
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for name, fn in CANDIDATES.items():
        for size in (16, 32, 64):
            with open(os.path.join(out, '%s-%d.svg' % (name, size)), 'w') as f:
                f.write(fn(size).svg(size))
