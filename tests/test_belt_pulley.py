import sys, os, math
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from core import belt, pulley
from core.geom import segs_to_poly, poly_area, dist

def close(a, b, tol): assert abs(a - b) <= tol, (a, b)

def test_belt_lengths():
    cases = [('2 Pulleys', False, 16, 512.000), ('2 Pulleys 1 Idler', False, 16, 516.454),
             ('2 Pulleys 2 Idlers', False, 16, 519.713), ('3 Pulleys', False, 16, 515.672),
             ('3 Pulleys 1 Idler', False, 16, 525.381), ('3 Pulleys 2 Idlers', False, 16, 535.090)]
    for cfg, both, p3t, want in cases:
        ws = belt.layout(cfg, both, 216, 16, 16, (p3t, 108, 20), (8, 30, 3), (8, 186, 3))
        r = belt.build('HTD 5mm', ws)
        close(r['length'], want, 0.002)
    ws = belt.layout('3 Pulleys', True, 216, 16, 16, (24, 108, 0))
    close(belt.build('HTD 5mm', ws)['length'], 512.751, 0.002)

def test_tangent_points():
    ws = belt.layout('2 Pulleys 2 Idlers', False, 216, 16, 16, None, (8, 30, 5), (8, 186, 5))
    r = belt.build('HTD 5mm', ws)
    lines = [p for p in r['pieces'] if p[0] == 'line']
    want = [((-102.30, 11.38), (-80.31, 0.38)), ((-78.00, -0.17), (78.00, -0.17)),
            ((80.31, 0.38), (102.30, 11.38)), ((108.00, -12.73), (-108.00, -12.73))]
    for (_, p, q), (wp, wq) in zip(lines, want):
        assert dist(p, wp) < 0.01 and dist(q, wq) < 0.01, (p, q)

def test_all_profiles_and_layouts_close():
    for prof in belt.PROFILES:
        for cfg in belt.LAYOUTS:
            for both in (False, True):
                ws = belt.layout(cfg, both, 216, 16, 20, (30, 108, 0 if both else 20), (8, 30, 3), (8, 186, 3))
                r = belt.build(prof, ws)
                for loop in [r['back'], r['land']] + r['teeth']:
                    for a, b in zip(loop, loop[1:] + loop[:1]):
                        assert dist(a[-1] if a[0] != 'A' else a[3], b[1]) < 1e-9
                P = belt.PROFILES[prof]
                # tip to back on a straight span
                t = r['teeth'][0]
                pts = segs_to_poly(t, 0.02)
                assert len(r['teeth']) == r['teeth_count']
        tp = segs_to_poly(belt.tooth_profile(prof), 0.01)
        close(max(p[1] for p in tp), belt.PROFILES[prof]['tbd'], 1e-3)
        assert min(p[1] for p in tp) < belt.PROFILES[prof]['bd'] - 0.2

def test_fit_c2c():
    c = belt.fit_c2c('HTD 5mm', lambda c: belt.layout('2 Pulleys', False, c, 16, 16), 104, 20, 1000)
    close(c, 220.0, 1e-6)

def test_pulley_matches_onshape_cache():
    g = pulley.groove('HTD 5mm', 18)
    close(g['Ro'], 13.75218, 2e-5); close(g['Rr'], 11.75398, 2e-5)
    close(g['S'][0], 0.0568, 2e-4); close(g['S'][1], 13.49083, 2e-4)
    close(g['Cv'][0], -0.08731, 2e-4); close(g['Cv'][1], 13.5151, 2e-4); close(g['rv'], 1.82365, 2e-4)
    close(g['u'][0], 0.16603, 2e-5); close(g['T'][0], 1.71102, 2e-4)

def test_pulley_outline():
    for prof in pulley.PROFILES:
        for n in (9, 10, 12, 16, 22, 40, 72, 120):
            segs, info = pulley.outline(prof, n)
            for a, b in zip(segs, segs[1:] + segs[:1]):
                assert dist(a[-1], b[1]) < 1e-9, (prof, n)
            poly = segs_to_poly(segs, 0.05)
            r = [math.hypot(*p) for p in poly]
            close(max(r), info['od'] / 2, 1e-3)
            assert min(r) > info['root_d'] / 2 - 0.06, (prof, n, min(r), info['root_d'] / 2)
            a = abs(poly_area(poly))
            assert math.pi * (info['root_d'] / 2) ** 2 < a < math.pi * (info['od'] / 2) ** 2
    _, info = pulley.outline('HTD 5mm', 22)
    close(info['od'], 33.871, 1e-3); close(info['root_d'], 29.874, 2e-3)
    close(2 * pulley.flange_radii(info['od'], 0.5, 1, 55)[1], 37.727, 1e-3)
    _, i3 = pulley.outline('HTD 3mm', 22)
    close(i3['od'], 3 * 22 / math.pi - 0.762, 1e-9)


def _inside(poly, x, y):
    r = False
    for (a, b), (c, d) in zip(poly, poly[1:] + poly[:1]):
        if (b > y) != (d > y) and x < (c - a) * (y - b) / (d - b) + a:
            r = not r
    return r


def _clash(r, profile, wheel, teeth, turn):
    """Deepest a belt tooth tip corner reaches into a pulley turned by `turn` (a groove starts at +Y), in mm."""
    segs, info = pulley.outline(profile, teeth)
    c, s = math.cos(turn), math.sin(turn)
    poly = [(wheel[1] + x * c - y * s, wheel[2] + x * s + y * c) for x, y in segs_to_poly(segs, 0.1)]
    worst = 0.0
    for tooth in r['teeth']:
        for x, y in segs_to_poly(tooth, 0.2):
            if math.hypot(x - wheel[1], y - wheel[2]) < info['od'] / 2 and _inside(poly, x, y):
                worst = max(worst, min(math.hypot(x - a, y - b) for a, b in poly))
    return worst


def test_belt_teeth_sit_in_the_pulley_grooves():
    """Fusion test B1: the belt was half a pitch off and cut into both pulleys."""
    for prof, t1, t2, belt_t in (('HTD 5mm', 16, 16, 54), ('HTD 5mm', 18, 40, 104), ('HTD 3mm', 20, 33, 90)):
        c = belt.fit_c2c(prof, lambda c: belt.layout('2 Pulleys', False, c, t1, t2), belt_t, 30, 1000)
        ws = belt.layout('2 Pulleys', False, c, t1, t2)
        for groove in (math.pi / 2, 0.3):                     # as made, and with pulley 1 turned by hand
            r = belt.build(prof, ws, belt_t, True, groove)
            assert _clash(r, prof, ws[0], t1, groove - math.pi / 2) < 0.12
            turn = belt.mesh_turn(r, 1, t2, math.pi / 2)
            assert abs(turn) <= math.pi / t2 + 1e-9
            assert _clash(r, prof, ws[1], t2, turn) < 0.12
            assert _clash(r, prof, ws[1], t2, turn + math.pi / t2) > 0.3      # half a tooth off does clash
