import math
import os
import random
import sys
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import fits, review  # noqa: E402
from core.review import Body, Cyl, Finding, Pair, LIMITS, MUST, LOOK  # noqa: E402

Z = (0.0, 0.0, 1.0)


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv('KTOOLS_USER_DIR', str(tmp_path))
    return tmp_path


def body(i, name='Plate', box=None, volume=1000.0, material='PLA', bought=False, kind=None, comp=None, occ=None):
    box = box or ((i * 100.0, 0.0, 0.0), (i * 100.0 + 50, 50.0, 3.0))
    return Body(i, comp or 'c%d' % i, occ or 'o%d' % i, name, box, volume, material, bought, kind)


def bodies(*items):
    return {b.id: b for b in items}


def hole(b, x=0.0, y=0.0, dia=4.5, z=0.0, length=3.0, inside=True, made=False, axis=Z):
    return Cyl(b, (x, y, z), axis, dia, length, inside, made)


def touch(a, b):
    return Pair(a, b, 0.0, 0.0, (0, 0, 0))


def over(a, b, mm3):
    return Pair(a, b, 0.0, mm3, (1, 2, 3))


def gap(a, b, mm):
    return Pair(a, b, mm, 0.0, (0, 0, 0))


# ---- pairs ----

def test_nearby_matches_brute_force():
    r = random.Random(4)
    items = []
    for i in range(200):
        lo = [r.uniform(0, 200) for _ in range(3)]
        items.append(body(i, box=(tuple(lo), tuple(v + r.uniform(1, 40) for v in lo))))
    apart = lambda a, b: any(a.box[0][k] > b.box[1][k] + 0.2 or b.box[0][k] > a.box[1][k] + 0.2 for k in range(3))
    want = {(a.id, b.id) for a in items for b in items if a.id < b.id and not apart(a, b)}
    assert want and set(review.nearby(bodies(*items), 0.2)) == want


def test_motor_in_channel_is_found():
    b = bodies(body(1, 'Yellow Jacket Motor 312 RPM', bought=True), body(2, 'U-Channel', bought=True))
    f, = review.overlaps(b, [over(1, 2, 500)], [], LIMITS)
    assert (f.check, f.level, f.bodies, f.value, f.at) == ('Overlap', MUST, (1, 2), 500, (1, 2, 3))


def test_screw_overlap_is_fine_only_in_its_own_hole():
    b = bodies(body(1, 'M4 Socket Head Screw', bought=True), body(2))
    shank = hole(1, dia=4.0, z=2, length=10, inside=False)
    found = lambda *holes: review.overlaps(b, [over(1, 2, 40)], [shank] + list(holes), LIMITS)
    assert not found(hole(2, dia=3.3))
    assert len(found()) == 1                                  # through solid material
    assert len(found(hole(2, x=10))) == 1                     # its hole is somewhere else
    assert len(found(hole(2, z=60))) == 1                     # on the same line, but in another wall
    assert len(found(hole(2, dia=2.5))) == 1                  # hole far too small


def test_ktools_gears_and_belts_may_overlap():
    b = bodies(body(1, kind='gear'), body(2, kind='gear'), body(3, kind='pulley'), body(4, kind='belt'), body(5))
    f = review.overlaps(b, [over(1, 2, 90), over(3, 4, 90), over(1, 5, 90)], [], LIMITS)
    assert [x.bodies for x in f] == [(1, 5)]


def test_tiny_overlap_is_skipped():
    b = bodies(body(1), body(2))
    assert not review.overlaps(b, [over(1, 2, 9.9)], [], LIMITS)
    assert review.overlaps(b, [over(1, 2, 10.1)], [], LIMITS)


def test_tight_gap():
    b = bodies(body(1), body(2), body(3, occ='o1'))
    n = lambda p, cyls=(): len(review.tight(b, [p], cyls, LIMITS))
    assert [n(gap(1, 2, g)) for g in (0.0, 0.01, 0.15, 0.25)] == [0, 0, 1, 0]
    assert n(gap(1, 3, 0.15)) == 0                            # two bodies of one part
    assert not review.tight(bodies(body(1, bought=True), body(2, bought=True)), [gap(1, 2, 0.15)], (), LIMITS)
    assert n(gap(1, 2, 0.15), [hole(1, dia=8.3), hole(2, dia=8.0, inside=False)]) == 0      # a shaft in its hole
    assert n(gap(1, 2, 0.15), [hole(1, dia=8.3), hole(2, x=9, dia=8.0, inside=False)]) == 1


def test_floating_group_is_one_finding():
    b = bodies(*[body(i, volume=5000.0 if i < 3 else 10.0) for i in range(1, 6)])
    f, = review.floating(b, [touch(1, 2), touch(3, 4), over(4, 5, 50)], [], LIMITS)
    assert f.level == MUST and set(f.bodies) == {3, 4, 5}


def test_joint_or_small_gap_connects():
    b = bodies(body(1), body(2))
    assert review.floating(b, [], [], LIMITS)
    assert not review.floating(b, [], [(2, 1)], LIMITS)
    assert not review.floating(b, [gap(1, 2, 0.15)], [], LIMITS)
    assert review.floating(b, [gap(1, 2, 0.5)], [], LIMITS)


def test_nothing_or_one_body_does_not_float():
    assert not review.floating({}, [], [], LIMITS) and not review.floating(bodies(body(1)), [], [], LIMITS)


# ---- holes ----

def checks(b, *cyls, hw=None):
    return [f.check for f in review.hole_sizes(bodies(b), cyls, hw or fits.load(), LIMITS)]


def test_hole_near_a_size():
    f, = review.hole_sizes(bodies(body(1)), [hole(1, dia=4.38)], fits.load(), LIMITS)
    assert f.check == 'Hole size' and f.level == LOOK and '4.38' in f.text and 'M4 clearance' in f.text and '4.50' in f.text
    assert checks(body(1), hole(1, dia=4.5)) == []
    assert checks(body(1), hole(1, dia=4.38, made=True)) == []
    assert checks(body(1), hole(1, dia=4.38, inside=False)) == []
    assert checks(body(1, bought=True), hole(1, dia=4.38)) == []
    assert checks(body(1), hole(1, dia=11.4)) == []          # nothing like a screw


def test_the_process_and_the_users_saved_sizes_count():
    assert checks(body(1, material='Aluminum 6061'), hole(1, dia=4.3)) == []
    hw = fits.load()
    assert checks(body(1), hole(1, dia=4.38), hw=hw) == ['Hole size']
    hw['_user'] = {fits.user_key('M4', 'Clearance', '3D print'): {'dia': 4.38}}
    assert checks(body(1), hole(1, dia=4.38), hw=hw) == []


def test_without_a_real_material_both_processes_count():
    ok = lambda d, m: not checks(body(1, material=m), hole(1, dia=d))
    assert ok(4.3, 'Steel') and ok(4.5, 'Steel') and ok(14.1, '') and not ok(4.4, 'Steel')      # Steel is Fusion's default
    assert not ok(4.5, 'Aluminum 6061') and not ok(3.3, 'PETG')


def test_hole_without_clearance_is_found_however_common():
    b = bodies(*[body(i) for i in range(1, 10)])
    tight, usual = [hole(i, dia=4.0) for i in range(1, 6)], [hole(i, dia=4.1) for i in range(6, 9)]
    found = review.hole_sizes(b, tight + usual, fits.load(), LIMITS)
    assert [(f.check, f.bodies) for f in found] == [('Hole without clearance', (i,)) for i in range(1, 6)]
    assert all('use 4.10 mm' in f.text for f in found)                 # the size this team uses
    f, = review.hole_sizes(b, tight[:1] + usual[:2], fits.load(), LIMITS)[:1]
    assert 'use 4.50 mm' in f.text                                     # too few to go by: KTools' own size


def test_a_size_used_on_many_parts_is_on_purpose():
    many = lambda n: review.hole_sizes(bodies(*[body(i) for i in range(1, n + 1)]), [hole(i, dia=4.1) for i in range(1, n + 1)], fits.load(), LIMITS)
    assert len(many(2)) == 2 and not many(3)
    copies = bodies(*[body(i, comp='same') for i in range(1, 5)])
    assert len(review.hole_sizes(copies, [hole(i, dia=4.1) for i in range(1, 5)], fits.load(), LIMITS)) == 4      # one part, four copies


def test_bought_parts_are_recognised():
    own, imported = (3, 12, 1), (0, 0, 1)
    yes = lambda name='Part', kids=(), parts=(own,): review.is_bought(name, kids, iter(parts))
    assert yes('2104-0012-0192') and yes('3110-0001-0002-V1.0 PCB v4 (1)')
    assert yes('4 bar odometry', ['3110-0001-0002 Mount', '2815-0002-0008 v1', 'Belt cover'])
    assert yes('control hub', parts=[(0, 0, 33)]) and yes('Battery', parts=[(0, 1, 11)]) and yes('servo', parts=[(0, 0, 0)] + [imported] * 3)
    assert not yes() and not yes(parts=[imported]) and not yes(parts=[(0, 0, 0), imported, own, imported, imported])
    assert not yes('Robot', ['2104-0012-0192', 'Arm', 'Plate']) and not yes('Arm(Mirror)', parts=[(0, 1, 2)]) and not yes('12345-0001-0001')


def test_only_the_smallest_step_of_a_hole_is_judged():
    assert checks(body(1), hole(1, dia=4.5), hole(1, dia=5.3, z=3)) == []


def test_out_of_line():
    b = bodies(body(1), body(2), body(3, bought=True), body(4, bought=True))
    n = lambda off, pairs, a=1, c=2, **k: len(review.out_of_line(b, pairs, [hole(a), hole(c, x=off, z=3, **k)], LIMITS))
    assert [n(o, [touch(1, 2)]) for o in (0.05, 0.4, 2.0)] == [0, 1, 0]
    assert n(0.4, [touch(1, 3)], c=3) == 1
    assert n(0.4, [touch(3, 4)], 3, 4) == 0                   # two bought parts
    assert n(0.4, []) == 0 and n(0.4, [touch(1, 2)], length=3.0, axis=(1.0, 0.0, 0.0)) == 0
    far = [hole(1), hole(2, x=0.4, z=40)]
    assert not review.out_of_line(b, [touch(1, 2)], far, LIMITS)


def test_out_of_line_uses_the_nearest_hole():
    b = bodies(body(1), body(2))
    cyls = [hole(1), hole(2, z=3), hole(2, x=1.2, z=3), hole(1, x=20), hole(2, x=20.3, z=3)]
    f, = review.out_of_line(b, [touch(1, 2)], cyls, LIMITS)
    assert f.value == pytest.approx(0.3) and f.level == MUST


def test_duplicates_and_strays():
    box = ((0, 0, 0), (9, 9, 3))
    b = bodies(body(1, box=box, comp='p'), body(2, box=box, comp='p'), body(3, box=box, comp='q'), body(4, volume=4.0))
    dup, stray = review.leftovers(b, LIMITS)
    assert (dup.check, dup.bodies, dup.level) == ('Duplicate', (1, 2), MUST)
    assert (stray.check, stray.bodies, stray.level) == ('Stray body', (4,), LOOK)
    assert not review.overlaps(b, [over(1, 2, 243)], [], LIMITS)      # said once, not twice
    inside = bodies(body(1, box=box, comp='p', occ='o', bought=True, volume=4.0), body(2, box=box, comp='p', occ='o', bought=True, volume=4.0))
    assert not review.leftovers(inside, LIMITS)                        # the maker's business


def test_fastener_names_from_step_files():
    for name in ('M4_Screw', 'M4_Socket_Head_Cap_Screw', '92095A_Locknut', 'Screw1', 'SHCS M4x8', 'M4 washers', '2800-0004-0008'):
        assert review.FASTENER.search(name), name
    for name in ('Nutcracker arm', 'Screwdriver holder', 'Inserter', '1120-0001-0048', 'Donut'):
        assert not review.FASTENER.search(name), name


def test_smaller_hole_in_another_wall_hides_nothing():
    b = bodies(body(1))
    dias = lambda z: {round(f.at[2]) for f in review.hole_sizes(b, [hole(1, dia=4.38), hole(1, dia=3.0, z=z)], fits.load(), LIMITS) if '4.38' in f.text}
    assert dias(45) == {0} and dias(3) == set()               # the other wall; the hole under a head pocket


def test_ktools_gear_and_pulley_bores_are_right():
    b = bodies(body(1, kind='pulley'), body(2, kind='gear'), body(3))
    f = review.hole_sizes(b, [hole(i, dia=12.2) for i in (1, 2, 3)], fits.load(), LIMITS)
    assert [x.bodies for x in f] == [(3,)]


# ---- thin spots ----

def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def ring(x, y, r, n=48):
    return [(x + r * math.cos(2 * math.pi * k / n), y + r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def test_known_beam():
    loops = [rect(0, 0, 60, 40), rect(8, 5, 28, 35), rect(29.5, 5, 49.5, 35)]
    w, at, pair = review.widths(loops, 3.0)[0]
    assert w == pytest.approx(1.5, abs=0.02) and pair == (1, 2) and 28 < at[0] < 29.5 and 5 <= at[1] <= 35


def test_loops_may_run_either_way():
    loops = [rect(0, 0, 60, 40)[::-1], rect(8, 5, 28, 35)[::-1], rect(29.5, 5, 49.5, 35)]
    assert review.widths(loops, 3.0)[0][0] == pytest.approx(1.5, abs=0.02)


def test_hole_near_edge():
    w, _, pair = review.widths([rect(0, 0, 60, 40), ring(30, 3, 2)], 3.0)[0]
    assert w == pytest.approx(1.0, abs=0.05) and pair == (0, 1)


def test_narrow_neck_in_the_outline():
    neck = [(0, 0), (20, 0), (20, 9.1), (40, 9.1), (40, 0), (60, 0), (60, 20), (40, 20), (40, 10.9), (20, 10.9), (20, 20), (0, 20)]
    (w, at, pair), = review.widths([neck], 3.0)
    assert w == pytest.approx(1.8, abs=0.02) and pair == (0, 0) and 20 < at[0] < 40


def test_corners_and_slots_are_not_thin():
    assert not review.widths([[(0, 0), (60, -10.6), (60, 10.6)]], 3.0)                  # a 20 degree tip
    assert not review.widths([rect(0, 0, 60, 40), rect(10, 20, 50, 21)], 3.0)           # a 1 mm slot in a wide plate


def test_limit_follows_the_process():
    assert review.thin_limit('Steel', LIMITS) == LIMITS['thin_print']      # not known: only what is thin for every process
    level = lambda m, w: [f.level for f in review.thin(body(1, material=m), [(w, (0, 0, 0))], LIMITS)]
    assert level('PLA', 1.5) == [] and level('Aluminum 6061', 1.5) == [LOOK] and level('Aluminum 6061', 0.9) == [MUST]


# ---- list and limits ----

def test_same_problem_is_one_line_and_the_worst_comes_first():
    b = bodies(*([body(i, 'Side plate', material='Aluminum', comp='side') for i in range(1, 5)] + [body(5, 'Arm'), body(6, 'Motor')]))
    found = [f for i in range(1, 5) for f in review.thin(b[i], [(1.5 - i / 10.0, (i, 0, 0))], LIMITS)]
    rows = review.rank(found + review.overlaps(b, [over(5, 6, 50)], [], LIMITS), b)
    assert [(r['check'], r['count']) for r in rows] == [('Overlap', 1), ('Thin spot', 4)]
    assert rows[0]['title'] == 'Arm and Motor' and rows[1]['title'] == 'Side plate'
    assert rows[1]['items'][0].value == pytest.approx(1.1) and '1.10' in rows[1]['text']


def test_limits_are_kept_per_user(home):
    assert review.load_limits() == LIMITS
    assert review.save_limits({'gap': 0.4})['gap'] == 0.4 and review.load_limits()['gap'] == 0.4
    for bad in ({'gap': 0}, {'gap': -1}, {'gap': 'x'}, {'gap': True}, {'gap': float('nan')}, {'nope': 1}, {'line_lo': 9}, {'touch': 5}):
        with pytest.raises(ValueError):
            review.save_limits(bad)
    assert review.load_limits()['gap'] == 0.4
    (home / 'my_review.json').write_text('{"gap": "x", "stray": 7, "line_lo": 9}')
    kept = review.load_limits()
    assert kept['gap'] == 0.2 and kept['stray'] == 7 and kept['line_lo'] == 0.1
    assert review.reset_limits() == LIMITS == review.load_limits()


def row(b, *found):
    r, = review.rank(list(found), b)
    return r


def test_ignored_in_either_order_and_back_when_worse():
    b = bodies(body(1, 'Arm'), body(2, 'Motor'))
    say = lambda x, y, mm3: row(b, *review.overlaps(b, [over(x, y, mm3)], [], LIMITS))
    kept = [review.entry(say(1, 2, 100))]
    assert review.ignored(say(2, 1, 100), kept) and review.ignored(say(1, 2, 115), kept) and not review.ignored(say(1, 2, 130), kept)
    near = lambda mm: row(b, *review.tight(b, [gap(1, 2, mm)], (), LIMITS))
    kept = [review.entry(near(0.15))]
    assert review.ignored(near(0.14), kept) and not review.ignored(near(0.11), kept)
    assert not review.ignored(say(1, 2, 100), kept)                    # another check


def test_ignored_comes_back_when_there_are_more():
    b = bodies(body(1, comp='p'), body(2, comp='p'))
    of = lambda n: row(b, *review.hole_sizes(b, [hole(1 + k % 2, x=9.0 * k, dia=4.0) for k in range(n)], fits.load(), LIMITS))
    kept = [review.entry(of(2))]
    assert review.ignored(of(2), kept) and review.ignored(of(1), kept) and not review.ignored(of(3), kept)


def test_agent_text():
    b = bodies(body(1, 'Arm|left', material='PLA'), body(2, 'Motor', bought=True, material='Steel'), body(3, 'Motor', bought=True, comp='c2', material='Steel'))
    rows = review.rank(review.overlaps(b, [over(1, 2, 50)], [], LIMITS) + review.thin(b[1], [(0.4, (7, 8, 9))], LIMITS), b)
    info = dict(name='Robot', date='2026-12-21', finished=False, hidden=['Drivetrain'], sampled=['Hub'], ignored=2)
    text = review.agent_text(info, rows, b, LIMITS, {'Floating': 3}, '/tmp/review')
    for want in ('Robot', 'NOT FINISHED', 'Drivetrain', 'Hub', 'Floating', '50 mm³', '0.40 mm', '7, 8, 9', 'Arm\\|left', '/tmp/review', '2 findings', 'default'):
        assert want in text, want
    assert all('%g' % LIMITS[k] in text for k in ('overlap', 'gap', 'thin_print', 'thin_cut'))
    table = [l for l in text.splitlines() if l.startswith('|') and 'Motor' in l and 'bought' in l]
    assert len(table) == 1 and '| 2 |' in table[0]
    plain = review.agent_text(dict(info, finished=True, hidden=[], sampled=[], ignored=0), rows, b, LIMITS, {}, '')
    assert 'NOT FINISHED' not in plain and 'Drivetrain' not in plain and 'pictures' not in plain.lower()
