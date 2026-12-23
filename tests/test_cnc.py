"""CNC Plate without Fusion. The cut file snippets follow the team's own motormountdrill4.tap and motormountcontour4.tap."""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import cnc  # noqa: E402

HEAD = '(%s)\nG90 G94 G91.1 G40 G49 G17\nG21\nG28 G91 Z0.\nG90\nT%d\nS24000 M3\nG54\n'
TAIL = 'Z15.\nG28 G91 Z0.\nG90\nG28 G91 X0. Y0.\nG90\nM30\n'
DRILL = HEAD % ('T5  D=4. CR=0. TAPER=118DEG - ZMIN=-5.39 - DRILL', 5) + '''G0 X-62. Y-7.
G43 Z15. H5
Z5.
G98 G83 X-62. Y-7. Z-5.39 R4. Q2.5 F1000.
X-70. Y-16.27
Y-32.27
G80
''' + TAIL
CONTOUR = HEAD % ('T1  D=3.175 CR=0. - ZMIN=-5.39 - FLAT END MILL', 1) + '''G0 X-54.412 Y-6.
G43 Z15. H1
Z5.
G1 Z-5.39 F300.
Y-30.193 F600.
Z0.11
Y-34.868
Z-5.39 F300.
Y-100.626 F600.
G2 X-61. Y-107.214 I-6.588 J0.
G0 Z5.
''' + TAIL
AREA = (-120, -120, 0, 0)
HOLES = [(-70, -32.27), (-62, -7), (-70, -16.27)]


def test_drill_file():
    t = cnc.read_tap(DRILL)
    assert t['holes'] == [(-62, -7), (-70, -16.27), (-70, -32.27)] and t['tools'] == [5] and t['zmin'] == -5.39
    assert cnc.check_tap(DRILL, 4, 5.39, HOLES, AREA) == []


def test_holes_match_whatever_their_last_digit():
    """A real plate with holes at X -34.85 was refused: the posted and the planned position rounded different ways."""
    text = DRILL.replace('X-70.', 'X-34.85')
    for e in (-1e-6, 1e-6):
        plan = [(-34.85 + e, -32.27 - e), (-62 - e, -7 + e), (-34.85 - e, -16.27 + e)]
        assert cnc.check_tap(text, 4, 5.39, plan, AREA) == []
        assert any('not where' in p for p in cnc.check_tap(text, 4, 5.39, plan[:2] + [(-34.95, -16.27)], AREA))
        assert any('not where' in p for p in cnc.check_tap(text, 4, 5.39, plan[:2] + plan[:1], AREA))      # one twice, one missing


def test_contour_file():
    t = cnc.read_tap(CONTOUR)
    assert t['tabs'] == 1 and t['holes'] == []
    assert max(abs(a - b) for a, b in zip(t['box'], (-62.5875, -108.8015, -52.8245, -4.4125))) < 0.01
    assert cnc.check_tap(CONTOUR, 3.175, 5.39, [], AREA) == []


def test_arc_bulge_counts():
    """A half circle reaches further than its two ends."""
    s = HEAD % ('T1  D=2. CR=0.', 1) + 'G0 X-20. Y-10.\nG1 Z-1. F300.\nG2 X-10. Y-10. I5. J0.\nG0 Z5.\n' + TAIL
    assert abs(cnc.read_tap(s)['box'][3] - -4) < 0.01


def problems(text, **kw):
    a = dict(dia=4, depth=5.39, holes=HOLES, area=AREA)
    a.update(kw)
    return cnc.check_tap(text, **a)


def test_dangerous_files_are_refused():
    both = DRILL.replace('M30\n', '') + CONTOUR
    assert any('2 bits' in p for p in problems(both))
    assert any('planned 3.175' in p for p in problems(DRILL, dia=3.175))
    assert any('cuts to' in p for p in problems(DRILL, depth=4.7))
    assert any('straight holes' in p for p in problems(DRILL, holes=HOLES + [(-1, -1)]))
    assert any('not where' in p for p in problems(DRILL, holes=[(-62, -7), (-70, -16.27), (-70, -31)]))
    assert any('clamp border' in p for p in problems(DRILL, area=(-71, -120, 0, 0)))
    assert any('spindle' in p for p in problems(DRILL.replace('S24000', 'S5000')))
    assert any('cut short' in p for p in problems(DRILL.replace('M30', '')))
    assert any('millimeters' in p for p in problems(DRILL.replace('G21', 'G20')))
    assert any('uncut metal' in p for p in problems(CONTOUR.replace('Y-30.193 F600.', 'G0 Y-30.193'), dia=3.175, holes=[]))


def test_fast_moves_may_only_cross_metal_that_is_gone():
    def crashes(back):
        slot = 'G0 X-60. Y-50.\nZ5.\nG1 Z-2. F300.\nX-20. F600.\n'
        return cnc.read_tap(HEAD % ('T1  D=3.175 CR=0.', 1) + slot + back + 'G0 Z5.\n' + TAIL)['crashes']
    assert crashes('G0 X-60.\n') == [] and crashes('G0 X-40. Z-1.8\n') == []       # back along the slot it just cut
    assert crashes('G0 X-60. Z3.\n') == []                                          # rising out of it
    for back in ('G0 X-65.\n', 'G0 Y-52.\n', 'G1 Z-3.\nG0 X-60.\n', 'G0 X-60. Z-2.5\n'):    # past its end, sideways, deeper
        assert len(crashes(back)) == 1, back


C = cnc.load()


def circle(x, y, d, n=48):
    return [(x + d / 2 * math.cos(2 * math.pi * k / n), y + d / 2 * math.sin(2 * math.pi * k / n)) for k in range(n)]


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def kind(poly, d=None):
    return cnc.sort_loop(dict(outer=False, poly=poly, d=d), C)[0]


def test_every_opening_gets_a_way_to_cut_it():
    assert [kind([], d) for d in (4.0, 4.1, 4.3, 3.2, 3.3)] == ['hole4'] * 3 + ['hole3'] * 2
    assert [kind([], d) for d in (2.5, 3.7)] == ['none'] * 2          # no bit fits: said, not guessed
    assert kind(circle(0, 0, 5), 5) == 'narrow' and kind(circle(0, 0, 14), 14) == 'open' and kind(circle(0, 0, 45), 45) == 'large'
    assert kind(rect(0, 0, 30, 2.5)) == 'none' and kind(rect(0, 0, 30, 5)) == 'narrow' and kind(rect(0, 0, 30, 20)) == 'open'
    # a dumbbell: two wide ends on a thin neck still needs clearing out
    assert kind([(0, 0), (12, 0), (12, 4), (30, 4), (30, 0), (42, 0), (42, 12), (30, 12), (30, 8), (12, 8), (12, 12), (0, 12)]) == 'open'


def test_edges_join_in_any_order_and_the_first_sets_the_direction():
    p = rect(0, 0, 10, 5)
    order, poly = cnc.chain([[p[1], p[0]], [p[2], p[3]], [p[1], p[2]], [p[0], p[3]]])
    assert order == [0, 3, 1, 2] and cnc.area(poly) == -50
    # left of a clockwise path is outside: right for an outline, wrong for an opening
    assert cnc.reverted(poly, True) is False and cnc.reverted(poly, False) is True


def test_plate_is_turned_square_with_its_long_side_on_y():
    p = [cnc.turn(q, 0.4) for q in rect(0, 0, 80, 30)]
    x0, y0, x1, y1 = cnc.box([cnc.turn(q, cnc.best_angle(p)) for q in p])
    assert abs(x1 - x0 - 30) < 1e-6 and abs(y1 - y0 - 80) < 1e-6


def test_arranging_never_overlaps_or_loses_a_plate():
    rng = random.Random(1)
    for _ in range(300):
        items = [(k, 10 + rng.random() * 90, 20 + rng.random() * 250) for k in range(rng.randint(1, 10))]
        w, h = 100 + rng.random() * 460, 100 + rng.random() * 660
        put, out = cnc.arrange(items, w, h, 11)
        assert len(put) + len(out) == len(items)
        for i, a in enumerate(put):
            assert a['x'] >= 0 and a['y'] >= 0 and a['x'] + a['w'] <= w + 1e-3 and a['y'] + a['h'] <= h + 1e-3
            for b in put[i + 1:]:
                assert a['x'] >= b['x'] + b['w'] + 10.99 or b['x'] >= a['x'] + a['w'] + 10.99 or a['y'] >= b['y'] + b['h'] + 10.99 or b['y'] >= a['y'] + a['h'] + 10.99


def test_tabs_hold_every_side_and_avoid_corners():
    plate = rect(-49, -109.6, -5, -5)
    t = cnc.tabs(plate, 6)
    assert len(t) == 6 and [sum(abs(p[0] - x) < 1e-6 for p in t) for x in (-49, -5)] == [2, 2]
    assert [sum(abs(p[1] - y) < 1e-6 for p in t) for y in (-109.6, -5)] == [1, 1]
    assert all(math.dist(p, q) > 6 for p in t for q in plate)
    # a step in the long side right where a tab would go: it moves off the corner
    stepped = [(0, 0), (30, 0), (30, 33.4), (25, 33.4), (25, 100), (0, 100)]
    assert all(math.dist(p, (30, 33.4)) > 3 and math.dist(p, (25, 33.4)) > 3 for p in cnc.tabs(stepped, 6))
    assert len(cnc.tabs(circle(0, 0, 60), 4)) == 4


def around(poly, off):
    """A cut file going around a counterclockwise polygon with square corners, off mm outside it."""
    x0, y0, x1, y1 = cnc.box(poly)
    p = rect(x0 - off, y0 - off, x1 + off, y1 + off)
    go = 'G0 X%.3f Y%.3f\nG0 Z5.\nG1 Z-5.275 F300.\n' % p[0] + ''.join('X%.3f Y%.3f F600.\n' % q for q in p[1:] + p[:1])
    return cnc.read_tap(HEAD % ('T1  D=3.175 CR=0.', 1) + go + 'G0 Z5.\n' + TAIL)


def test_cutting_into_a_plate_is_caught():
    outline, hole = dict(outer=True, poly=rect(-75, -115, -5, -5)), dict(outer=False, poly=rect(-60, -80, -20, -40))
    loops = [outline, hole]
    assert cnc.gouged(around(outline['poly'], cnc.R), loops) == {} and cnc.gouged(around(hole['poly'], -cnc.R), loops) == {}
    assert list(cnc.gouged(around(outline['poly'], -cnc.R), loops)) == [0]        # wrong side of the outline
    assert list(cnc.gouged(around(hole['poly'], cnc.R), loops)) == [1]           # wrong side of the opening
    assert set(cnc.gouged(around(outline['poly'], -8), loops)) == {0}             # far inside, near no edge
    assert cnc.missed(around(outline['poly'], cnc.R), loops, [0, 1]) == [1]


def test_file_names_never_overwrite_or_mix_jobs():
    assert cnc.clean_name(' robot/plates: v2 ') == 'robot plates v2' and cnc.clean_name('??') == 'plates'
    want = ['holes 4mm', 'cut 3.175mm']
    assert cnc.free_names('arm', want, []) == ['arm 1 holes 4mm.tap', 'arm 2 cut 3.175mm.tap']
    assert cnc.free_names('arm', want, ['ARM 2 cut 3.175mm.tap']) == ['arm (2) 1 holes 4mm.tap', 'arm (2) 2 cut 3.175mm.tap']
