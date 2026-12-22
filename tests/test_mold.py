import json
import math
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.dirname(os.path.abspath(__file__))]
from core import mold  # noqa: E402
from core.mold import AUTO, PEEL, TWO, MoldError  # noqa: E402

HW = json.load(open(os.path.join(ROOT, 'config', 'hardware.json')))
OK = dict(type=AUTO, insert=mold.INSERTS[0], shaft=mold.SHAFTS[0], skin=1.2, wall=4.0, base=5.0, fit=0.2, screws=4, size='M4')


# --- settings ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize('key,bad', [('skin', 0.5), ('skin', 6), ('wall', 1.0), ('wall', 25), ('base', 1.0),
                                     ('fit', -0.1), ('fit', 1.5), ('screws', 2), ('screws', 13)])
def test_out_of_range_settings_are_errors(key, bad):
    with pytest.raises(MoldError, match=mold.LIMITS[key][2]):
        mold.check(dict(OK, **{key: bad}))


def test_limits_inclusive():
    mold.check(dict(OK, skin=0.8, wall=20, screws=12, fit=0))


def test_rev_hex_is_sized_across_flats():
    assert mold.shaft_radius('REV 5 mm hex') == pytest.approx(5 / math.sqrt(3))


def test_hole_too_small_for_shaft():
    with pytest.raises(MoldError, match='too small'):
        mold.hole_fits(dict(clear=5.0), 'goBILDA 8 mm REX', 0.2)
    mold.hole_fits(dict(clear=5.65), 'goBILDA 8 mm REX', 0.2)      # the team's vector wheel


def test_screws_clear_the_ring_and_each_other():
    lay = mold.layout(29.3, OK, HW)
    assert lay['length'] == 7 and lay['pitch'] - HW['fasteners']['M4']['head']['dia'] / 2 >= lay['out']
    with pytest.raises(MoldError, match='use fewer'):
        mold.layout(6.0, dict(OK, screws=12), HW)


@pytest.mark.parametrize('R,change,match', [(29.3, dict(base=3.0), 'too thin'), (29.3, dict(size='M3'), 'M3'), (1.5, {}, 'too small')])
def test_layout_errors(R, change, match):
    with pytest.raises(MoldError, match=match):
        mold.layout(R, dict(OK, **change), HW)


# --- whole molds for very different wheels ----------------------------------------------------------------
# Each wheel is tilted and moved first, measured from its triangles, and its mold is really built.

mf = pytest.importorskip('manifold3d')
from mold_kernel import Kernel, pull, solid, to_frame, triangles  # noqa: E402

K = Kernel()
CS = mf.CrossSection
H = 16.0


def disc(r, z0=0.0, z1=H):
    return K.cyl(r, z0, z1)


def ext(cs, h=H, twist=0.0, z=0.0):
    return mf.Manifold.extrude(cs, h, max(1, int(abs(twist) / 2)), twist).translate((0, 0, z))


def spokes(n, R=30.0, hub=12.0, width=5.0):
    s = CS.circle(hub, 96)
    for i in range(n):
        s += CS.square((R, width), True).translate((R / 2, 0)).rotate(360.0 / n * i)
    return s ^ CS.circle(R, 192)


def lathe(*pts):
    """Turned wheel from (radius, height) points."""
    return mf.Manifold.revolve(CS([list(pts)]), 128)


def crowned():
    arc = [(26 + 4 * math.sin(math.pi * i / 16), H * i / 16) for i in range(17)]
    return lathe((7, 0), *arc, (7, H))


def donut():
    return lathe(*[(18 + 8 * math.cos(2 * math.pi * i / 48), 8 * math.sin(2 * math.pi * i / 48)) for i in range(48)])


def knobbly():
    """Square knobs around the tread in two staggered rows: neither row can pass the other."""
    b = disc(24) - disc(7, -1, H + 1)
    for i in range(10):
        b += K.box(26, 0, 0, 6, 8, 6, 0).rotate((0, 0, 36 * i)) + K.box(26, 0, 10, 16, 8, 6, 0).rotate((0, 0, 36 * i + 18))
    return b


BORE = disc(7, -20, 40)
WHEELS = {
    # name: (body, mold type Automatic should choose, release)
    'plain disc': (disc(30) - BORE, TWO, 'straight'),
    'three spokes': (ext(spokes(3)) - BORE, TWO, 'straight'),
    'five spokes and a rim': (ext(spokes(5) + (CS.circle(30, 192) - CS.circle(26, 192))) - BORE, TWO, 'straight'),
    'eight thin fins': (ext(spokes(8, width=2.5)) - BORE, TWO, 'straight'),
    'twisted blades': (ext(spokes(6), twist=24) - BORE, TWO, 'twist'),
    'steep twist the other way': (ext(spokes(6), twist=-70) - BORE, TWO, 'twist'),
    'herringbone blades': (ext(spokes(6), 8, 20) + ext(spokes(6).rotate(20), 8, -20, 8) - BORE, PEEL, 'locked'),
    'crowned tread': (crowned(), PEEL, 'locked'),
    'rounded edges': (lathe((7, 0), (27, 0), (29, 1), (30, 3), (30, 13), (29, 15), (27, 16), (7, 16)), PEEL, 'locked'),
    'donut, no flat face': (donut(), PEEL, 'locked'),
    'long hub': (disc(30, 4, 12) + disc(12) - BORE, PEEL, 'locked'),
    'hub off to one side': (disc(30, 0, 8) + disc(12) - BORE, PEEL, 'locked'),
    'sunk hub': (disc(30) - disc(24, -1, H + 1) + disc(25, 6, 10) - BORE, PEEL, 'locked'),
    'counterbored hole': (disc(30) - BORE - disc(11, 11, 20), PEEL, 'locked'),
    'gear hole': (disc(30) - ext(spokes(10, 10, 7, 2.5), 40, z=-10), TWO, 'straight'),
    'grooved tread': (lathe((7, 0), (30, 0), (30, 6), (26, 6), (26, 10), (30, 10), (30, 16), (7, 16)), PEEL, 'locked'),
    'staggered knobs': (knobbly(), PEEL, 'locked'),
    'cross hole for a set screw': (disc(30) - BORE - K.cyl(2, 0, 40).rotate((0, 90, 0)).translate((0, 0, 8)), PEEL, 'locked'),
}


FLIPS = ('hub off to one side', 'counterbored hole')      # turned over, these fit the reusable mold


def measured(body, flip=False):
    nodes, tris = triangles(body.rotate((25, 40, 10)).translate((12, -30, 55)))
    w = mold.Wheel(nodes, tris, flip)
    return w, to_frame(solid(nodes, tris), w)


def pieces(b):
    """Separate pieces, ignoring the empty films rounding leaves where two faces coincide."""
    return [q for q in b.decompose() if q.volume() > 0.01]


@pytest.mark.parametrize('flip', [False, True])
@pytest.mark.parametrize('name', WHEELS)
def test_any_wheel(name, flip):
    body, kind, release = WHEELS[name]
    w, wheel = measured(body, flip)
    box = body.bounding_box()
    tips = max(math.hypot(x, y) for x, y, _ in triangles(body)[0])
    assert w.H == pytest.approx(box[5] - box[2], abs=0.02)
    assert w.R == pytest.approx(tips, abs=0.02)

    p = mold.plan(w, OK, HW)
    if not (flip and name in FLIPS):
        assert (p['kind'], p['rel']['kind']) == (kind, release), p['text']
        assert ('Flip pour side' in p['text']) == (name in FLIPS)
    out = mold.build(K, w, p, wheel)
    parts = dict(out['parts'])
    hole = p['hole']
    insert = parts['Insert']
    assert len(pieces(insert)) == 1 and (insert ^ wheel).volume() < 2

    if p['kind'] == PEEL:
        assert list(parts) == ['Insert'] and len(pieces(out['cavity'])) == 1
        assert (out['cavity'] - wheel - K.cyl(hole['r'] + 0.1, -1, w.H + 1)).volume() < 1
        assert (out['post'] ^ insert).volume() < 0.01
        # shelled outward and opened, the top must have a way in
        skin = out['cavity'].minkowski_sum(mf.Manifold.sphere(1.2, 6)) if name.startswith('donut') else None
        assert (out['open'] is None) == (not name.startswith('donut'))
        if skin:
            assert w.H - w.top < 1.0
            mouth = (wheel ^ K.cyl(w.R, w.top - 0.05, w.top)).volume() / 0.05
            assert mouth > 200 and ((skin - out['cavity'] - out['open']) ^ K.cyl(w.R + 2, w.top + 0.01, w.H + 2)).volume() < 0.01
        return

    low, up = parts['Mold base'], parts['Mold ring']
    for b in (low, up):
        assert len(pieces(b)) == 1, 'a mold part fell apart'
        assert (b ^ wheel).volume() < 2 and (b ^ insert).volume() < 0.01
    assert (low ^ up).volume() < 0.01
    # open at the top: nothing of the mold above the wheel
    assert low.bounding_box()[5] < w.H + 0.01 and up.bounding_box()[5] < w.H + 0.01

    # what gets cast is the wheel, plus at most the thin skin at the tread
    cast = K.cyl(w.R + 1, 0, w.H) - low - up - insert - K.cyl(hole['r'], -1, w.H + 1)
    want = (wheel - K.cyl(hole['r'], -1, w.H + 1)).volume()
    skin = math.pi * (w.R ** 2 - (w.R - mold.MIN_WALL) ** 2) * w.H
    assert -0.005 * want <= cast.volume() - want <= skin + 0.01 * want + 60, 'the casting is not the wheel'

    # pull the finished wheel, insert included, out of the base
    assert pull(wheel + insert, low, 1, p['rel']['rate'], w.H) < 0.01 * want


def test_twist_rate_is_found():
    w, _ = measured(WHEELS['twisted blades'][0])
    assert abs(w.release(7.0)['rate']) == pytest.approx(1.5, abs=0.05)


@pytest.mark.parametrize('name,advice', [('grooved tread', 'Peel-off'), ('counterbored hole', 'Flip pour side')])
def test_wrong_choice_says_what_to_do(name, advice):
    w, _ = measured(WHEELS[name][0])
    with pytest.raises(MoldError, match=advice):
        mold.plan(w, dict(OK, type=TWO), HW)


def test_solid_wheel_needs_an_insert_body_or_none():
    w, wheel = measured(disc(30))
    with pytest.raises(MoldError, match='No hole'):
        mold.plan(w, OK, HW)
    p = mold.plan(w, dict(OK, insert=mold.INSERTS[2]), HW)
    assert [n for n, _ in mold.build(K, w, p, wheel)['parts']] == ['Mold base', 'Mold ring']


@pytest.mark.parametrize('bored', [False, True])
def test_picked_insert_leaves_room_for_the_shaft(bored):
    w, wheel = measured(WHEELS['plain disc'][0])
    own = disc(7) - (K.cyl(4.2, -1, H + 1) if bored else disc(0.1, 0, 0.1))
    a = dict(OK, insert=mold.INSERTS[1])
    p = mold.plan(w, a, HW, dict(r=7.0, z0=0.0, z1=H))
    low = dict(mold.build(K, w, p, wheel, own)['parts'])['Mold base']
    shaft = low ^ K.cyl(7.0, 1, H - 1)
    assert shaft.volume() < math.pi * 16 * (H - 2)      # only the post, not a filled hole
