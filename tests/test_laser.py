"""Laser Sheet without Fusion: exact shapes in the DXF, the check before saving, and saving."""
import math
import os
import sys
import time

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core import laser  # noqa: E402

SHEET = (501.65, 279.4)


def rect(x, y, w, h):
    p = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    return [('L', p[i], p[(i + 1) % 4]) for i in range(4)]


def plate():
    """60 x 40, corner of radius 5 at the top right, a 30 x 20 opening and a 4 mm hole. Drawn y up, off the origin."""
    k = 5 * math.sqrt(0.5)
    outer = [('L', (10, 10), (70, 10)), ('L', (70, 10), (70, 45)), ('A', (70, 45), (65 + k, 45 + k), (65, 50)),
             ('L', (65, 50), (10, 50)), ('L', (10, 50), (10, 10))]
    return laser.part('Plate', [outer, rect(15, 20, 30, 20), [('C', (60, 20), 2)]])


ELL = [(0, 0), (30, 0), (30, 6), (8, 6), (8, 20), (0, 20)]


def ell():
    return laser.part('Ell', [[('L', ELL[i], ELL[(i + 1) % 6]) for i in range(6)]])


def disc(d, hole=0):
    return laser.part('Washer', [[('C', (0, 0), d / 2.0)]] + ([[('C', (0, 0), hole / 2.0)]] if hole else []))


def layout(*poses, **kw):
    return dict(dict(sheet=SHEET, gap=2.0, used=[], poses=list(poses)), **kw)


def shapes(parts, lay, **kw):
    return laser.read_dxf(laser.dxf(parts, lay, **kw))['shapes']


def size(s):
    xs, ys = [p[0] for p in s['points']], [p[1] for p in s['points']]
    return min(xs), min(ys), max(xs), max(ys)


# ---- the file

def test_units_and_layer():
    d = laser.read_dxf(laser.dxf([plate()], layout((0, 50, 30, 0))))
    assert d['units'] == 4 and len(d['shapes']) == 3
    assert all(s['layer'] == 'CUT' and s.get('closed', True) for s in d['shapes'])
    guide = shapes([plate()], layout((0, 50, 30, 0)), guide=True)
    assert [size(s) for s in guide if s['layer'] == 'SHEET'] == [pytest.approx((0, 0) + SHEET)]


def test_exact_shapes():
    s = shapes([plate()], layout((0, 50, 30, 90)))
    circles = [c for c in s if c['kind'] == 'CIRCLE']
    assert len(circles) == 1 and circles[0]['r'] == pytest.approx(2)
    assert [b for c in s for b in c.get('bulges', []) if b] == [pytest.approx(math.tan(math.pi / 8), abs=1e-6)]


def test_position_and_size():
    s = shapes([plate()], layout((0, 50, 30, 0)))
    assert size(s[-1]) == pytest.approx((50, 209.4, 110, 249.4))
    hole = [c for c in s if c['kind'] == 'CIRCLE'][0]
    assert hole['c'] == pytest.approx((100, 219.4))          # 50 right of and 10 above the plate's lower left corner


@pytest.mark.parametrize('turn', [0, 90, 180, 270])
def test_not_mirrored(turn):
    def walk(pts):
        n = len(pts)
        if sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n)) < 0:
            pts = pts[::-1]
        side = [round(math.dist(pts[i], pts[(i + 1) % n]), 3) for i in range(n)]
        k = side.index(max(side))
        return side[k:] + side[:k]
    assert walk(shapes([ell()], layout((0, 100, 100, turn)))[0]['points']) == walk(ELL)


def test_inner_first():
    # the opening's middle is 20 right of and 20 below the plate's top left corner
    s = shapes([plate(), disc(10, 4)], layout((0, 50, 30, 0), (1, 65, 45, 0)))
    order = [round(2 * c['r']) if c['kind'] == 'CIRCLE' else round(size(c)[2] - size(c)[0]) for c in s]
    assert order == [4, 10, 30, 4, 60]        # washer hole, washer, then the plate's opening and hole, then its outline


def test_free_curve():
    pts = [(20 * math.cos(t * math.pi / 20), 8 * math.sin(t * math.pi / 20)) for t in range(21)]
    p = laser.part('Lens', [[('P', pts), ('L', pts[-1], pts[0])]])
    s = shapes([p], layout((0, 0, 0, 0)))[0]
    assert len(s['points']) == 21 and not any(s['bulges'])
    want = sorted((x + 20, SHEET[1] - 8 + y) for x, y in pts)
    assert [c for p in sorted(s['points']) for c in p] == pytest.approx([c for p in want for c in p], abs=1e-4)


def test_open_outline_refused():
    with pytest.raises(ValueError, match='Gusset'):
        laser.part('Gusset', [[('L', (0, 0), (10, 0)), ('L', (10, 0), (10, 10)), ('L', (10, 10), (0, 10)), ('L', (0, 10), (0, 0.5))]])


# ---- the check before saving

def said(parts, lay):
    return ' / '.join(laser.check(parts, lay))


@pytest.mark.parametrize('poses, kw, word', [
    ([(0, 50, 50, 0), (0, 109, 50, 0)], {}, 'overlap'),
    ([(0, 50, 50, 0), (0, 111.5, 50, 0)], {}, 'gap'),
    ([(0, 50, 50, 0)], dict(used=[[(100, 80), (140, 80), (120, 120)]]), 'used area'),
    ([(0, 50, 50, 0)], dict(used=[[(111, 40), (140, 40), (140, 100), (111, 100)]]), 'used area'),
    ([(0, 1, 50, 0)], {}, 'off the sheet'),
    ([(0, 450, 50, 0)], {}, 'off the sheet'),
])
def test_check(poses, kw, word):
    assert word in said([plate()], layout(*poses, **kw))


def test_exact_gap_is_fine():
    assert laser.check([plate()], layout((0, 2, 2, 0), (0, 64, 2, 0), (0, 2, 44, 0))) == []


def test_inside_is_an_overlap():
    big = laser.part('Panel', [rect(0, 0, 100, 100)])
    assert 'overlap' in said([big, disc(10)], layout((0, 50, 50, 0), (1, 90, 90, 0)))
    assert 'used area' in said([big], layout((0, 50, 50, 0), used=[[(90, 90), (95, 90), (92, 95)]]))
    assert 'used area' in said([big], layout((0, 50, 50, 0), used=[[(10, 10), (200, 10), (200, 200), (10, 200)]]))


def test_part_in_opening_is_fine():
    frame = laser.part('Frame', [rect(0, 0, 60, 60), rect(10, 10, 40, 40)])
    assert laser.check([frame, disc(36)], layout((0, 50, 50, 0), (1, 62, 62, 0))) == []
    assert 'gap' in said([frame, disc(38)], layout((0, 50, 50, 0), (1, 61, 61, 0)))


def test_two_parts_in_the_same_place():
    assert laser.check([plate()], layout((0, 50, 50, 0), (0, 50, 50, 0), gap=0))


def test_bad_numbers_are_refused():
    for bad in (dict(sheet=(0, 100)), dict(gap=float('nan')), dict(poses=[(0, float('nan'), 5, 0)]), dict(poses=[(3, 5, 5, 0)]), dict(poses=[])):
        assert laser.check([plate()], layout((0, 50, 50, 0), **{k: v for k, v in bad.items() if k != 'poses'}) if 'poses' not in bad else dict(layout(), **bad))


def test_many_parts():
    poses = [(0, 3 + 12 * (i % 25), 3 + 12 * (i // 25), 0) for i in range(400)]
    start = time.perf_counter()
    assert laser.check([disc(10, 4)], layout(*poses)) == []
    assert time.perf_counter() - start < 3


# ---- saving

GOOD = layout((0, 50, 50, 0))


def test_save_never_replaces(tmp_path):
    names = [os.path.basename(laser.save([plate()], GOOD, 'robot', str(tmp_path))) for _ in range(2)]
    assert names == ['robot.dxf', 'robot 2.dxf']
    assert len(laser.read_dxf((tmp_path / 'robot.dxf').read_text())['shapes']) == 3


@pytest.mark.parametrize('name, want', [('a/b:c', 'a b c.dxf'), ('', 'laser sheet.dxf'), ('../..', 'laser sheet.dxf'), ('plates.dxf', 'plates.dxf')])
def test_names(tmp_path, name, want):
    path = laser.save([plate()], GOOD, name, str(tmp_path))
    assert os.path.dirname(path) == str(tmp_path) and os.path.basename(path) == want


def test_bad_layout_writes_nothing(tmp_path):
    with pytest.raises(ValueError, match='overlap'):
        laser.save([plate()], layout((0, 50, 50, 0), (0, 60, 50, 0)), 'x', str(tmp_path))
    assert os.listdir(str(tmp_path)) == []


def test_bad_file_is_removed(tmp_path, monkeypatch):
    real = laser.read_dxf

    def lossy(text):
        d = real(text)
        d['shapes'].pop()
        return d
    monkeypatch.setattr(laser, 'read_dxf', lossy)
    with pytest.raises(ValueError):
        laser.save([plate()], GOOD, 'x', str(tmp_path))
    assert os.listdir(str(tmp_path)) == []


def test_settings(tmp_path, monkeypatch):
    monkeypatch.setenv('KTOOLS_USER_DIR', str(tmp_path / 'user'))
    first = dict(sheet=[501.65, 279.4], gap=2.0)
    assert laser.load_settings() == first
    laser.save_settings([300, 200.5], 3)
    assert laser.load_settings() == dict(sheet=[300.0, 200.5], gap=3.0)
    for junk in ('{', '[]', '{"sheet": [1], "gap": "x"}', '{"sheet": [NaN, 5], "gap": -1}'):
        (tmp_path / 'user' / 'laser_sheet.json').write_text(junk)
        assert laser.load_settings() == first


# ---- for the panel

def test_outline_is_close_to_the_curve():
    polys = laser.outline(disc(100, 10))
    assert len(polys) == 2 and len(polys[0]) < 120
    mids = [((a[0] + b[0]) / 2 - 50, (a[1] + b[1]) / 2 - 50) for a, b in zip(polys[0], polys[0][1:])]
    assert max(50 - math.hypot(*m) for m in mids) <= 0.05


# ---- reading picks

def ring(d, x=0, y=0):
    return [('C', (x, y), d / 2.0)]


def test_same_sides():
    outer = rect(0, 0, 50, 50)
    top = [outer, ring(4, 10, 10), rect(20, 20, 10, 10)]
    assert laser.same_sides(top, [outer, rect(20, 20, 10, 10), ring(4, 10, 10)])
    assert not laser.same_sides(top, [outer, ring(4, 10, 10)])                                   # a pocket
    assert not laser.same_sides([outer, ring(4, 10, 10)], top)                                   # a pocket on the other side
    assert not laser.same_sides([outer, ring(8, 10, 10)], [outer, ring(4, 10, 10)])              # a countersink
    assert not laser.same_sides([outer, ring(4, 10, 10)], [outer, ring(4, 40, 40)])              # one blind hole from each side
    assert not laser.same_sides([rect(1, 1, 48, 48)], [outer])                                   # a stepped or chamfered edge


def test_used_area_drawn_twice_round():
    """One stroke that goes round a hole two times: still gone inside, as it is drawn."""
    once = [(100 + 40 * math.cos(k / 3.0), 100 + 40 * math.sin(k / 3.0)) for k in range(38)]     # 12.7 radians: two turns
    lay = dict(sheet=[300, 200], gap=2, used=[once], poses=[(0, 95, 95, 0)])
    assert laser.check([laser.part('Disc', [ring(10)])], lay) == ['Disc is on a used area or too close to one.']


def test_straighten():
    c, s = math.cos(math.radians(27)), math.sin(math.radians(27))
    tilted = [laser._map(e, lambda p: (p[0] * c - p[1] * s, p[0] * s + p[1] * c)) for e in rect(0, 0, 80, 20)]
    x0, y0, x1, y1 = laser.poly_bbox(laser.polygon(laser.straighten([tilted])[0]))
    assert sorted((x1 - x0, y1 - y0)) == pytest.approx([20, 80])
    assert laser.straighten([rect(0, 0, 80, 20)]) == [rect(0, 0, 80, 20)] and laser.straighten([ring(9)]) == [ring(9)]
