import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core import standoff  # noqa: E402
from core.standoff import StandoffError, choose, measure  # noqa: E402

HW = json.load(open(os.path.join(ROOT, 'config', 'hardware.json')))
P1501 = HW['standoffs']['1501 Standoff (6 mm, M4)']
PBEAM = HW['standoffs']['1106 Square Beam (8 mm)']
S1501, BEAM = P1501['lengths'], PBEAM['lengths']


def test_exact_fit():
    c = choose(30.0, S1501)
    assert c['parts'] == [30] and c['short'] == 0


def test_float_noise_still_exact():
    assert choose(29.9999999, S1501)['parts'] == [30]


def test_short_gap_reports_leftover():
    c = choose(31.4, S1501)
    assert c['parts'] == [30] and abs(c['short'] - 1.4) < 1e-9


def test_never_longer_than_gap():
    for g in (3.0, 12.7, 19.5, 43.2, 59.99):
        assert choose(g, S1501)['length'] <= g + 1e-6


def test_stack_beats_single():
    c = choose(75.0, S1501, stack=True)
    assert len(c['parts']) == 2 and c['length'] == 75


def test_single_preferred_on_tie():
    assert choose(30.0, S1501, stack=True)['parts'] == [30]


def test_gap_too_small():
    with pytest.raises(StandoffError, match='shortest'):
        choose(2.0, S1501)


def test_gap_too_large_names_longest():
    with pytest.raises(StandoffError, match='60'):
        choose(100.0, S1501)


def test_beam_gap_in_stock_jump_places_nearest_shorter():
    c = choose(115.0, BEAM)
    assert c['parts'] == [104] and abs(c['short'] - 11.0) < 1e-9
    assert choose(115.0, BEAM, stack=True)['length'] == 112


def test_every_length_has_a_gobilda_part_number():
    for part, prefix in ((P1501, '1501-0006-'), (PBEAM, '1106-')):
        for L in part['lengths']:
            assert standoff.sku(part, L).startswith(prefix)
    assert standoff.sku(P1501, 32) == '1501-0006-0320' and standoff.sku(PBEAM, 32) == '1106-0004-0032'
    with pytest.raises(StandoffError):
        standoff.sku(P1501, 33)


def test_names_say_what_the_part_is():
    assert standoff.name(P1501, 32) == 'Standoff 32 mm'
    # goBILDA's own hole count is the second block of the part number
    for L in BEAM:
        assert standoff.name(PBEAM, L) == 'Square Beam %d Hole %d mm' % (int(standoff.sku(PBEAM, L).split('-')[1]), L)


def _depth_on_axis(part, length):
    """Deepest point the hole reaches from the z = 0 end, along the axis."""
    add, cut = standoff.shape(part, length)
    zs = [z for op in cut for z in (op[1][2], op[3][2]) if op[1][:2] == op[3][:2] == (0, 0)]
    return max(z for z in zs if z < length / 2) if length > part['through_to'] else max(zs)


def test_shape_matches_goBILDA_step_files():
    # measured from goBILDA's STEP files: through-tapped up to 22 mm, then 10.1 mm drilled plus the drill tip
    assert _depth_on_axis(P1501, 22) > 22 and 11.0 < _depth_on_axis(P1501, 24) < 11.2
    assert _depth_on_axis(PBEAM, 24) > 24 and 12.9 < _depth_on_axis(PBEAM, 32) < 13.1
    holes = [op for op in standoff.shape(PBEAM, 32)[1] if op[1][2] == op[3][2]]
    assert sorted({op[1][2] for op in holes}) == [4, 12, 20, 28] and len(holes) == 8


def _ray(*spans):
    """Hits for one ray: spans of (t0, t1, body)."""
    return sorted([(t0, b) for t0, t1, b in spans] + [(t1, b) for t0, t1, b in spans])


def test_measure_simple_gap():
    m = measure([_ray((-3.175, 0, 'A'), (30.2, 33.4, 'B'))] * 4)
    assert abs(m['gap'] - 30.2) < 1e-9 and abs(m['b'][1] - m['b'][0] - 3.2) < 1e-9
    assert abs(m['a'][1] - m['a'][0] - 3.175) < 1e-9


def test_measure_hole_in_plate_b_beside_axis():
    # rays beside the hole all hit B; a ray down the axis would not
    m = measure([_ray((-3, 0, 'A'), (30, 33, 'B'))] * 4)
    assert m['gap'] == 30


def test_measure_takes_min_over_rays():
    rays = [_ray((-3, 0, 'A'), (30 + k * 0.3, 33 + k * 0.3, 'B')) for k in range(4)]
    assert measure(rays)['gap'] == 30


def test_measure_nothing_facing():
    assert measure([_ray((-3, 0, 'A'))] * 4) is None


def test_measure_ignores_far_plate():
    assert measure([_ray((-3, 0, 'A'), (500, 503, 'B'))] * 4) is None


def test_measure_ignores_behind():
    m = measure([_ray((-40, -37, 'C'), (-3, 0, 'A'), (20, 23, 'B'))] * 4)
    assert m['gap'] == 20


def test_summary_counts_parts_and_leftover_gap():
    short = dict(choice=choose(31.4, S1501), gap=31.4, hole=3)
    ok = dict(choice=choose(30.0, S1501), gap=30.0, hole=1)
    text = standoff.summary([ok, ok, short, dict(error='Hole 4: no facing plate.')], P1501)
    assert '3 holes' in text and '3 × 1501-0006-0300 (30 mm)' in text and 'no facing plate' in text
    assert 'Hole 3: 1.4 mm short' in text and 'shim' not in text and 'M4 ×' not in text


def test_too_long_with_stack_names_longest_pair():
    with pytest.raises(StandoffError, match='longest'):
        choose(200.0, S1501, stack=True)


def test_measure_two_walls_of_one_body():
    # a printed U-bracket: both walls are the same body
    m = measure([[(-3, 'U'), (0, 'U'), (30, 'U'), (33, 'U')]] * 4)
    assert m['gap'] == 30 and m['b'] == (30, 33) and m['b_body'] == 'U'
