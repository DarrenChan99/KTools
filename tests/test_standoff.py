import json
import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core import standoff  # noqa: E402
from core.standoff import StandoffError, choose, measure, screw  # noqa: E402

HW = json.load(open(os.path.join(ROOT, 'config', 'hardware.json')))
S1501 = HW['standoffs']['1501 Standoff (6 mm, M4)']['lengths']
BEAM = HW['standoffs']['1106 Square Beam (8 mm)']['lengths']
M4 = HW['screws']['M4']


def test_exact_fit():
    c = choose(30.0, S1501)
    assert c['parts'] == [30] and c['shim'] == 0


def test_float_noise_still_exact():
    assert choose(29.9999999, S1501)['parts'] == [30]


def test_short_under_threshold_no_shim():
    c = choose(30.4, S1501)
    assert c['parts'] == [30] and c['shim'] == 0 and abs(c['short'] - 0.4) < 1e-9


def test_short_over_threshold_gets_shim():
    c = choose(31.4, S1501)
    assert c['parts'] == [30] and abs(c['shim'] - 1.4) < 1e-9


def test_never_longer_than_gap():
    for g in (3.0, 12.7, 19.5, 43.2, 59.99):
        assert choose(g, S1501)['length'] <= g + 1e-6


def test_stack_beats_single():
    c = choose(75.0, S1501, stack=True)
    assert len(c['parts']) == 2 and c['length'] == 75


def test_single_preferred_on_tie():
    assert choose(30.0, S1501, stack=True)['parts'] == [30]


def test_gap_too_small():
    with pytest.raises(StandoffError, match='shim'):
        choose(2.0, S1501)


def test_gap_too_large_names_longest():
    with pytest.raises(StandoffError, match='60'):
        choose(100.0, S1501)


def test_beam_with_shim():
    c = choose(100.0, BEAM)
    assert c['parts'] == [96] and abs(c['shim'] - 4.0) < 1e-9


def test_screw_normal():
    length, warn = screw(M4, 3.175, 0.0, 6.0, 30)
    assert length == 9 and warn is None


def test_screw_includes_shim():
    assert screw(M4, 3.175, 1.4, 6.0, 30)[0] == 10


def test_screw_capped_on_short_part():
    # 3 mm standoff: each screw may go 1 mm in, so no stock M4 (shortest 5 mm) fits
    length, warn = screw(M4, 3.175, 0.0, 6.0, 3)
    assert length is None and 'too short' in warn


def test_screw_warns_on_shallow_bite():
    length, warn = screw(M4, 3.175, 0.0, 6.0, 6)    # cap 2.5 mm in
    assert length == 5 and 'only' in warn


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


def test_summary_counts_and_skips():
    good = dict(choice=choose(31.4, S1501), screws=(9, 10), gap=31.4)
    ok = dict(choice=choose(30.0, S1501), screws=(9, 9), gap=30.0)
    text = standoff.summary([ok, ok, good, dict(error='hole 4: no facing plate')])
    assert '3 holes' in text and '1.4 mm shim' in text and 'no facing plate' in text


def test_beam_gap_in_stock_jump_says_how_short():
    for gap, near in ((115.0, 104), (220.0, 184)):
        with pytest.raises(StandoffError) as e:
            choose(gap, BEAM)
        msg = str(e.value)
        assert 'nearest shorter part is %d mm' % near in msg and 'Allow two parts' in msg
        assert 'longest' not in msg and 'beam' not in msg


def test_beam_jump_with_stack_uses_pair():
    c = choose(115.0, BEAM, stack=True)
    assert c['length'] == 112 and abs(c['shim'] - 3.0) < 1e-9


def test_too_long_with_stack_names_longest_pair():
    with pytest.raises(StandoffError, match='longest'):
        choose(200.0, S1501, stack=True)


def test_measure_two_walls_of_one_body():
    # a printed U-bracket: both walls are the same body
    m = measure([[(-3, 'U'), (0, 'U'), (30, 'U'), (33, 'U')]] * 4)
    assert m['gap'] == 30 and m['b'] == (30, 33)
