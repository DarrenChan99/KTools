import sys, os, math
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'tools'))
import pytest, render
from core import lighten
from core.geom import segs_to_poly, dist, seg_point_dist, poly_area

CFG = lighten.load_config()
BEAMS = [('L', (20, 20), (130, 70)), ('A', (20, 70), (75, 40), (130, 20))]
CASES = [(m, l, p) for m in lighten.MODES for l in lighten.LEVELS for p in ('a', 'b')]


def _inpoly(poly, x, y):
    c = False
    for k in range(len(poly)):
        a, b = poly[k], poly[k - 1]
        if (a[1] > y) != (b[1] > y) and x < a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]):
            c = not c
    return c


def _check(res, P, corners=True):
    dom = res['domain']
    assert res['pockets'], res['warnings']
    polys = []
    for segs in res['pockets']:
        for a, b in zip(segs, segs[1:] + segs[:1]):          # closed chain
            ea = a[1][-1] if a[0] == 'S' else a[-1]
            sb = b[1][0] if b[0] == 'S' else b[1]
            if a[0] != 'C' and not (a[0] == 'S' and a[2]):
                assert dist(ea, sb) < 1e-9
        poly = segs_to_poly(segs, 0.3)
        polys.append(poly)
        for p in poly:
            # ring around every hole, margin along the outline
            for h in dom.holes:
                ring = P.ring * (P.key_ring if h.key else 1.0)
                assert math.hypot(p[0] - h.x, p[1] - h.y) >= h.r + ring - 0.05
            d, _ = dom.nearest_boundary(p)
            assert d >= min(P.margin, P.ring) - 0.05
        # no inside corner tighter than the cutter: turning per unit length is bounded by 1/r
        n = len(poly)
        sgn = 1.0 if poly_area(poly) > 0 else -1.0
        for i in range(n if corners else 0):
            a, b, c = poly[i - 1], poly[i], poly[(i + 1) % n]
            l1, l2 = dist(a, b), dist(b, c)
            if l1 < 0.05 or l2 < 0.05:
                continue
            cr = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
            dt = (b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1])
            turn = sgn * math.atan2(cr, dt)      # positive where the cutter has to turn inside the pocket
            assert turn <= (l1 + l2) / 2.0 / P.r * 1.6 + 0.12, (turn, l1, l2)
    # what is left is one connected piece
    g = 0.5
    x0, y0, x1, y1 = dom.bbox
    nx, ny = int((x1 - x0) / g) + 1, int((y1 - y0) / g) + 1
    M = [[False] * nx for _ in range(ny)]
    for j in range(ny):
        y = y0 + j * g
        for i in range(nx):
            x = x0 + i * g
            M[j][i] = dom.in_material_area(x, y) and not any(math.hypot(h.x - x, h.y - y) < h.r for h in dom.holes)
    for poly in polys:
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        for j in range(max(0, int((min(ys) - y0) / g)), min(ny, int((max(ys) - y0) / g) + 2)):
            for i in range(max(0, int((min(xs) - x0) / g)), min(nx, int((max(xs) - x0) / g) + 2)):
                if M[j][i] and _inpoly(poly, x0 + i * g, y0 + j * g):
                    M[j][i] = False
    comps = 0
    for j in range(ny):
        for i in range(nx):
            if M[j][i]:
                comps += 1
                st = [(i, j)]
                M[j][i] = False
                while st:
                    a, b = st.pop()
                    for a2, b2 in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                        if 0 <= a2 < nx and 0 <= b2 < ny and M[b2][a2]:
                            M[b2][a2] = False
                            st.append((a2, b2))
    assert comps == 1


@pytest.mark.parametrize('mode,level,part', CASES)
def test_modes(mode, level, part):
    outer, inner, keys = render.plate_a() if part == 'a' else render.plate_b()
    if part == "b" and mode == "Truss":
        try:
            lighten.run(outer,inner,lighten.Params(),mode,keys)
        except lighten.LightenError as exc:
            assert "L-arms" in str(exc)
            return
        raise AssertionError("Truss must be disabled for L-arms")
    for mat in ('Aluminum', 'PLA (3D print)'):
        P = lighten.make_params(CFG, mat, level, 3.175)
        res = lighten.run(outer, inner, P, mode, keys, beams=BEAMS)
        _check(res, P)


def test_levels_keep_more_material():
    outer, inner, keys = render.plate_a()
    for mode in ('Truss', 'Voronoi', 'Honeycomb'):
        pct = [lighten.run(outer, inner, lighten.make_params(CFG, 'Aluminum', l, 3.175), mode, keys)['stats']['removed_pct']
               for l in lighten.LEVELS]
        assert pct[0] > pct[1] > pct[2], (mode, pct)


def test_thin_stock_gets_wider_ribs_and_material_guess():
    assert lighten.make_params(CFG, 'Aluminum', 'Default', 2.6).web > lighten.make_params(CFG, 'Aluminum', 'Default', 3.175).web
    assert lighten.guess_material(CFG, 'Aluminum 6061') == 'Aluminum'
    assert lighten.guess_material(CFG, 'PETG Plastic') == 'PETG (3D print)'
    assert lighten.match_material(CFG, 'Steel') is None          # not silently treated as Aluminum
    assert lighten.guess_material(CFG, 'Steel') == 'Aluminum'      # still the default, but the dialog says so




GEARS = [('herringbone, hex bore + bolts', dict(module=1.5, teeth=60)),
         ('round bore', dict(module=1, teeth=72, bore=8.0, bolts=0)),
         ('no bore', dict(module=1.25, teeth=64, bore=None, bolts=0))]


@pytest.mark.parametrize('name,kw', GEARS)
def test_gear_faces(name, kw):
    """A toothed face always gets four wide beams between a round rim under the teeth and a hub round the bore."""
    outer, inner, _ = render.gear_plate(**kw)
    from core.domain import Domain
    assert lighten.ranked_modes(Domain(outer, inner)) == [lighten.GEAR]
    for level in lighten.LEVELS:
        P = lighten.make_params(CFG, 'PLA (3D print)', level, 6.0)
        for asked in ('Honeycomb', lighten.GEAR):          # any style asked for still gives gear spokes
            res = lighten.run(outer, inner, P, asked)
            _check(res, P)
            R = res['domain'].ring
            assert R is not None and R.lobes == kw['teeth']
            assert res['stats']['pockets'] == 4 and all(w.w > P.web for w in res['webs'])      # wider than two ribs
            for segs in res['pockets']:
                for p in segs_to_poly(segs, 0.3):
                    r = math.hypot(p[0] - R.x, p[1] - R.y)
                    assert R.r_hub - 0.05 <= r <= R.r_in + 0.05, (r, R.r_hub, R.r_in)
            assert R.r_root - R.r_in >= P.margin - 1e-9


def test_gear_beams_cover_four_mounting_holes():
    """Four bolts must not bulge into the pockets: pockets keep the same clean shape, turned onto the bolts."""
    outer, inner, _ = render.gear_plate()
    P = lighten.make_params(CFG, 'PLA (3D print)', 'Default', 6.0)
    res = lighten.run(outer, inner, P, lighten.GEAR)
    R = res['domain'].ring
    assert abs(R.phase - math.pi / 4) < 1e-6
    for segs in res['pockets']:
        for x, y in segs_to_poly(segs, 0.3):
            a = (math.atan2(y, x) - R.phase) % (math.pi / 2)
            assert math.hypot(x, y) * min(math.sin(a), math.cos(a)) >= R.beam - 0.1      # straight beam edges


def test_small_gear_explains_itself():
    outer, inner, _ = render.gear_plate(module=1, teeth=30)
    with pytest.raises(lighten.LightenError, match='rim under the teeth'):
        lighten.run(outer, inner, lighten.make_params(CFG, 'PLA (3D print)', 'Default', 6.0), 'Truss')


def test_square_plate_is_not_round():
    from core.domain import Domain
    sq = render.fillet_polygon([(0, 0), (80, 0), (80, 80), (0, 80)], [4] * 4)
    assert lighten.radial.frame(Domain(sq, [])) is None


def test_plain_disc_is_not_a_gear():
    outer, inner = [('C', (0.0, 0.0), 40.0)], [[('C', (0.0, 0.0), 6.0)]]
    res = lighten.run(outer, inner, lighten.make_params(CFG, 'Aluminum', 'Default', 3.175), 'Voronoi')
    assert res['domain'].ring is None and 'round' not in res['stats']


def test_bearing_anchors_keep_hole_to_hub_ribs_at_every_strength():
    """Fusion test L7: higher strength dropped corner-hole-to-hub ribs because a rim-anchor rib won the acute-angle test."""
    outer = [('L', (0, 0), (120, 0)), ('L', (120, 0), (120, 60)), ('L', (120, 60), (0, 60)), ('L', (0, 60), (0, 0))]
    corners = [(10, 10), (110, 10), (10, 50), (110, 50)]
    inner = [[('C', c, 2.25)] for c in corners] + [[('C', (60, 30), 7.0)]]
    counts = []
    for level in lighten.LEVELS:
        res = lighten.run(outer, inner, lighten.make_params(CFG, 'Aluminum', level, 3.175), 'Bearing anchors')
        polys = [segs_to_poly(s, 0.3) for s in res['pockets']]
        n = 0
        for c in corners:
            pts = [(c[0] + (60 - c[0]) * t / 200, c[1] + (30 - c[1]) * t / 200) for t in range(1, 200)]
            pts = [p for p in pts if math.hypot(p[0] - c[0], p[1] - c[1]) > 3.25 and math.hypot(p[0] - 60, p[1] - 30) > 8]
            n += not any(_inpoly(poly, *p) for poly in polys for p in pts)
        counts.append(n)
    assert counts == [4, 4, 4], counts
