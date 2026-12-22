"""CNC Plate icon candidates, drawn with the shared renderer in tools/icons.py.

    python3 design/art-src/cnc_icon.py OUT_DIR     # one SVG per candidate and size
The team chose D on 2026-12-21; its PNGs are in resources/cnc/.
"""
import math
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'tools'))
from icons import PAL, Icon, circle, rounded_rect  # noqa: E402

PAL['pale'] = dict(PAL['grey'], line='#f3f5f7')          # no dark outline: at 16 px it swallows the part


def bit(I, x, y, r, z0, cut, shank, order=50):
    """Bit standing at x, y: dark cutting end, notch, grey shank."""
    I.extrude(circle(r, 32, (x, y)), z0, z0 + cut, 'dark', order=order)
    I.extrude(circle(r * 1.0, 32, (x, y)), z0 + cut, z0 + cut + shank, 'grey', wall_pal='grey', order=order + 1)

    def spiral(lw):
        from icons import proj
        out, bb = '', []
        for turn in range(2):
            pts = []
            for k in range(13):
                a = math.radians(-160 + 140 * k / 12.0)      # the side the camera sees
                z = z0 + cut * (0.12 + 0.42 * turn + 0.34 * k / 12.0)
                q = proj((x + r * math.cos(a), y + r * math.sin(a), z))
                pts.append('%.2f,%.2f' % (q[0], q[1]))
            out += '<path d="M%s" fill="none" stroke="#f3f5f7" stroke-width="LWB" stroke-linecap="round"/>' % 'L'.join(pts)
        return out, bb
    I.flat(spiral, order + 0.5)


def outline_cut(size, big=False):
    """A: a part being cut out of a plate; the cut is blue, the bit is in it."""
    I = Icon()
    w, h, k = 44, 34, 5.0 if big else 3.4
    ow, oh = 26, 17
    I.extrude(rounded_rect(w, h, 2), 0, 1.5, 'blue', order=0)
    I.extrude(rounded_rect(w, h, 2), 1.5, 6, 'grey', holes=[rounded_rect(ow + 2 * k, oh + 2 * k, 4 + k)], wall_pal='blue', order=1)
    holes = [] if big else [circle(2.6, 24, (-7.5, 0)), circle(2.6, 24, (5.5, 0))]
    I.extrude(rounded_rect(ow, oh, 4), 1.5, 6, 'grey', holes=holes, wall_pal='grey', order=2)
    bit(I, ow / 2 + k / 2, -oh / 2 + 3, 3.4 if big else 2.6, 1.5, 13, 13)
    return I


def pocket_cut(size, big=False):
    """B: one plate, one blue pocket, a large bit standing in it."""
    I = Icon()
    I.extrude(rounded_rect(42, 32, 3), 0, 1.5, 'blue', order=0)
    holes = [rounded_rect(26, 13, 6.4)] + ([] if big else [circle(2, 20, (p, q)) for p in (-16.5, 16.5) for q in (-11.5, 11.5)])
    I.extrude(rounded_rect(42, 32, 3), 1.5, 8, 'grey', holes=holes, wall_pal='blue', order=1)
    bit(I, 5.5, 0, 5.4, 2, 17, 11)
    return I


def sheet(size, big=False):
    """C: several parts laid out on one sheet, cuts in blue, no bit."""
    I = Icon()
    k = 3.2 if big else 2.2
    I.extrude(rounded_rect(46, 38, 2), 0, 1.5, 'blue', order=0)
    parts = [((-11, 0), 14, 26), ((9.5, 7.6), 17, 11), ((9.5, -7.6), 17, 11)]
    I.extrude(rounded_rect(46, 38, 2), 1.5, 5.5, 'grey', holes=[rounded_rect(w + 2 * k, h + 2 * k, 3 + k / 2, c=c) for c, w, h in parts] if not big else
              [rounded_rect(14 + 2 * k, 26 + 2 * k, 4, c=(-11, 0)), rounded_rect(17 + 2 * k, 26 + 2 * k, 4, c=(9.5, 0))], wall_pal='blue', order=1)
    for i, (c, w, h) in enumerate(parts if not big else [parts[0], ((9.5, 0), 17, 26)]):
        hs = [] if big else [circle(1.9, 20, (c[0] + dx, c[1] + dy)) for dx, dy in (((0, 7), (0, -7)) if i == 0 else ((-4, 0), (4, 0)))]
        I.extrude(rounded_rect(w, h, 3, c=c), 1.5, 5.5, 'grey', holes=hs, order=2 + i - c[1] / 100.0)
    return I


def sheet_bit(size, big=False):
    """D (chosen): the sheet of parts with the bit finishing the front one. 32 px drops the holes, 16 px keeps two blocks and a fat bit."""
    I = Icon()
    if size == 16:
        I.extrude(rounded_rect(36, 32, 1), 0, 5, 'blue', order=0)
        for i, c in enumerate(((-8.7, 0), (8.7, 0))):
            I.extrude(rounded_rect(8, 23, 1, c=c), 5, 6, 'pale', order=2 + i)
        plain_bit(I, 9.5, 5, 5.6, 6, 11, 19)
        return I
    small = size == 32
    k = 4.0 if small else 2.6
    I.extrude(rounded_rect(46, 36, 2), 0, 1.5, 'blue', order=0)
    parts = [((-10.5, 0), 13 if small else 14, 24), ((10.5, 0), 13 if small else 14, 24)]
    I.extrude(rounded_rect(46, 36, 2), 1.5, 6, 'grey', holes=[rounded_rect(w + 2 * k, h + 2 * k, 4, c=c) for c, w, h in parts], wall_pal='blue', order=1)
    for i, (c, w, h) in enumerate(parts):
        hs = [] if small else [circle(2.1, 20, (c[0], 6.5)), circle(2.1, 20, (c[0], -6.5))]
        I.extrude(rounded_rect(w, h, 3, c=c), 1.5, 6, 'grey', holes=hs, order=2 + i)
    (plain_bit if small else bit)(I, 10.5, -12 - k / 2, 4.6 if small else 2.9, 1.5, 12, 13)
    return I


def plain_bit(I, x, y, r, z0, cut, shank):
    """Bit without the spiral, which turns to noise when small."""
    I.extrude(circle(r, 32, (x, y)), z0, z0 + cut, 'dark', order=50)
    I.extrude(circle(r, 32, (x, y)), z0 + cut, z0 + cut + shank, 'grey', order=51)


CANDIDATES = {'A': outline_cut, 'B': pocket_cut, 'C': sheet, 'D': sheet_bit}

if __name__ == '__main__':
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for name, fn in CANDIDATES.items():
        for size in (16, 32, 64):
            with open(os.path.join(out, '%s-%d.svg' % (name, size)), 'w') as f:
                f.write(fn(size, size == 16).svg(size))
