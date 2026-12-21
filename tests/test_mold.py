import json
import math
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core import mold  # noqa: E402
from core.mold import MoldError  # noqa: E402

HW = json.load(open(os.path.join(ROOT, 'config', 'hardware.json')))
OK = dict(skin=1.2, wall=4.0, base=5.0, fit=0.2, screws=4, size='M4')


def circle(r, n=60, c=(0, 0)):
    return [(c[0] + r * math.cos(2 * math.pi * k / n), c[1] + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


# --- limits -----------------------------------------------------------------------------------------------

@pytest.mark.parametrize('key,bad', [('skin', 0.5), ('skin', 6), ('wall', 1.0), ('wall', 25), ('base', 1.0),
                                     ('fit', -0.1), ('fit', 1.5), ('screws', 2), ('screws', 13)])
def test_out_of_range_settings_are_errors(key, bad):
    with pytest.raises(MoldError, match=mold.LIMITS[key][2]):
        mold.check(dict(OK, **{key: bad}))


def test_limits_inclusive():
    mold.check(dict(OK, skin=0.8, wall=20, screws=12, fit=0))


# --- shaft bores ------------------------------------------------------------------------------------------

def test_rex_is_round_clipped_by_flats():
    pts = mold.shaft_polygon('goBILDA 8 mm REX', 0.0)
    assert max(math.hypot(x, y) for x, y in pts) == pytest.approx(4.0, abs=0.01)
    assert mold.inradius(pts) == pytest.approx(3.5, abs=0.02)


def test_fit_grows_every_bore():
    for s in mold.SHAFTS:
        assert mold.shaft_radius(s, 0.2) == pytest.approx(mold.shaft_radius(s, 0.0) + 0.2 / (
            math.cos(math.pi / 6) if s == 'REV 5 mm hex' else 1), abs=0.02)


def test_rev_hex_across_flats():
    assert mold.inradius(mold.shaft_polygon('REV 5 mm hex', 0.0)) == pytest.approx(2.5, abs=1e-6)


def test_unknown_shaft():
    with pytest.raises(MoldError):
        mold.shaft_polygon('1/2 in hex')


# --- centre hole ------------------------------------------------------------------------------------------

def test_centre_hole_picks_loop_around_axis():
    outer, hole, side = circle(30), circle(9), circle(3, c=(20, 0))
    assert mold.centre_hole([[outer, hole, side]] * 5) == hole


def test_no_centre_hole_is_error():
    with pytest.raises(MoldError, match='No hole'):
        mold.centre_hole([[circle(30), circle(3, c=(20, 0))]] * 3)


def test_hole_missing_at_one_level_is_error():
    with pytest.raises(MoldError, match='No hole'):
        mold.centre_hole([[circle(30), circle(9)], [circle(30)], [circle(30), circle(9)]])


def test_tapered_hole_is_error():
    with pytest.raises(MoldError, match='changes shape'):
        mold.centre_hole([[circle(30), circle(9)], [circle(30), circle(9.6)]])


def test_hole_too_small_for_shaft():
    with pytest.raises(MoldError, match='too small'):
        mold.hole_fits(circle(5), 'goBILDA 8 mm REX', 0.2)
    mold.hole_fits(circle(7), 'goBILDA 8 mm REX', 0.2)


def test_axis_needs_flat_face():
    with pytest.raises(MoldError, match='no flat face'):
        mold.axis([])
    assert mold.axis([(10, (0, 0, 1)), (50, (0, 0, -1))]) == (0, 0, -1)


# --- two-part layout ----------------------------------------------------------------------------------------

def test_layout_default_m4():
    lay = mold.layout(29.3, 14.1, OK, HW)
    assert lay['length'] == 7 and len(lay['screws']) == 4
    assert lay['ring_in'] == 29.3 and lay['ring_out'] == pytest.approx(33.3)


def test_base_islands_never_thinner_than_print_minimum():
    """Regression: islands out to R + gap/2 left a 0.1 mm skin over each spoke tip."""
    lay = mold.layout(29.3, 14.1, OK, HW)
    assert lay['ring_in'] - lay['base_r'] >= mold.MIN_WALL


def test_screws_clear_the_ring():
    lay = mold.layout(29.3, 14.1, OK, HW)
    head = HW['fasteners']['M4']['head']['dia']
    for x, y in lay['screws']:
        assert math.hypot(x, y) - head / 2 >= lay['ring_out']


def test_thin_base_is_error():
    with pytest.raises(MoldError, match='too thin'):
        mold.layout(29.3, 14.1, dict(OK, base=3.0), HW)


def test_missing_screw_stock_is_error():
    with pytest.raises(MoldError, match='M3'):
        mold.layout(29.3, 14.1, dict(OK, size='M3'), HW)


def test_tiny_wheel_is_error():
    with pytest.raises(MoldError, match='too small'):
        mold.layout(2.0, 5.0, OK, HW)


# --- release check on synthetic shapes ----------------------------------------------------------------------

LEVELS = [0.5 + k for k in range(14)]


def star(r, twist_deg_per_mm, taper=0.0):
    """Five-lobed prism 14 mm tall: inside test and points just inside the lobe tips."""
    def rad(a):
        return 10 + 8 * max(0.0, math.cos(5 * a)) ** 3

    def inside(x, y, z):
        if not 0 <= z <= 14:
            return False
        a = math.atan2(y, x) - math.radians(twist_deg_per_mm * z)
        return math.hypot(x, y) <= rad(a) * (1 + taper * (z - 7))

    pts = []
    for z in LEVELS[:-1]:
        for k in range(40):
            a = 2 * math.pi * k / 40 + math.radians(twist_deg_per_mm * z)
            rr = 0.97 * rad(a - math.radians(twist_deg_per_mm * z)) * (1 + taper * (z - 7))
            pts.append((rr * math.cos(a), rr * math.sin(a), z))
    return pts, inside


def test_straight_prism_lifts_out():
    pts, inside = star(1, 0.0)
    assert mold.release(pts, inside, LEVELS)['kind'] == 'straight'


def test_twisted_prism_twists_out_at_its_rate():
    pts, inside = star(1, 1.5)
    r = mold.release(pts, inside, LEVELS)
    assert r['kind'] == 'twist' and r['rate'] == pytest.approx(1.5)


def test_wider_at_bottom_locks():
    pts, inside = star(1, 0.0, taper=-0.02)
    assert mold.release(pts, inside, LEVELS)['kind'] == 'locked'


def test_locked_wheel_refuses_two_part_but_allows_peel():
    rel = dict(kind='locked', rate=0, fail=0.3)
    with pytest.raises(MoldError, match='Peel-off'):
        mold.summary(29.3, 14.1, rel, mold.TYPES[0], mold.layout(29.3, 14.1, OK, HW))
    assert 'peel-off' in mold.summary(29.3, 14.1, rel, mold.TYPES[1])
