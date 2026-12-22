import math
import pytest
from core import belt, ccdist, drive, gear


@pytest.mark.parametrize('c, ratio', [(60, 3), (48, 2.35), (75.5, 1.0), (40, 0.5), (52.37, 84 / 26)])
def test_gears_land_exactly_on_the_distance(c, ratio):
    for o in drive.gears(c, ratio):
        assert gear.centre_distance(o['module'], o['t1'], o['t2'], o['helix']) == pytest.approx(c, abs=1e-9)
        assert 15 <= o['helix'] <= 35
    assert drive.gears(c, ratio)[0]['ratio'] == pytest.approx(ratio, rel=0.01)


@pytest.mark.parametrize('kind', ['HTD 5mm', 'HTD 3mm'])
@pytest.mark.parametrize('c, ratio', [(120, 2), (150, 2.35), (200, 1), (90.4, 1.62)])
def test_belts_really_fit_at_their_own_distance(kind, c, ratio):
    best = drive.belts(kind, c, ratio)[0]
    r = belt.build(kind, belt.layout('2 Pulleys', False, best['c'], best['t1'], best['t2']), None, False)
    assert r['exact_teeth'] == pytest.approx(best['teeth'], abs=1e-4)
    assert best['ratio'] == pytest.approx(ratio, rel=0.03)
    # equal pulleys only fit every half pitch, so the nearest can be a quarter pitch away
    assert abs(best['c'] - c) <= (belt.PROFILES[kind]['pitch'] / 4 if ratio == 1 else 0.3)


def test_a_belt_that_cannot_get_close_is_flagged():
    text, near = drive.closeness(200, drive.belts('HTD 3mm', 200, 1)[0])
    assert not near and 'within 0.50 mm' in text


def test_choices_that_cannot_hold_the_bore_are_skipped():
    assert all(o['t1'] >= 30 for o in drive.gears(80, 2, ok=lambda o: o['t1'] >= 30))
    with pytest.raises(drive.DriveError, match='smaller bore'):
        drive.belts('HTD 5mm', 60, 1, ok=lambda o: False)


@pytest.mark.parametrize('c, ratio', [(0, 2), (60, 0), (60, 50), (5, 1), (math.nan, 1)])
def test_impossible_requests_say_why(c, ratio):
    with pytest.raises(drive.DriveError):
        drive.gears(c, ratio)
    with pytest.raises(drive.DriveError):
        drive.belts('HTD 5mm', c, ratio)


def test_the_tolerance_is_reported_and_never_understated():
    assert drive.closeness(120, dict(c=120.0853)) == ('120.09 mm apart: within 0.09 mm of the 120.00 mm you asked for', True)
    assert drive.closeness(120, dict(c=120.101))[1] is False
    assert drive.closeness(120, dict(c=120.0))[0].startswith('Exactly')
    assert 'tight' in drive.closeness(120, dict(c=119.8), fixed=True)[0]
    assert '%' not in drive.ratio_text(2.35, 2.35) and '%' in drive.ratio_text(2.35, 2.3)
