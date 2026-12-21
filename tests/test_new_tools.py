import pytest
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import gear, ccdist, fits, belt, geom  # noqa: E402


def _ends(s):
    return (s[1][0], s[1][-1]) if s[0] == 'S' else (s[1], s[-1])


def test_gear_outline_closes_and_spans_root_to_tip():
    for z in (8, 12, 17, 24, 40, 90):
        for m in (0.8, 1.0, 2.0):
            p = gear.params(m, z, 30, shift=0.3 if z < 17 else 0)
            segs = gear.outline(p)
            for i in range(len(segs)):
                assert math.dist(_ends(segs[i])[1], _ends(segs[(i + 1) % len(segs)])[0]) < 1e-6
            r = [math.hypot(*q) for q in geom.segs_to_poly(segs, 0.05)]
            assert abs(min(r) - p['rf']) < 1e-3 and abs(max(r) - p['ra']) < 1e-3


def test_gear_pair_meshes_without_overlap():
    from PIL import Image, ImageDraw, ImageChops
    import numpy as np

    def overlap(z1, z2, m, phase, sc=150):
        C = gear.centre_distance(m, z1, z2, 30)
        p1, p2 = gear.params(m, z1, 30, backlash=0.05), gear.params(m, z2, 30, backlash=0.05)
        P1 = np.array(geom.segs_to_poly(gear.outline(p1), 0.01))
        P2 = np.array(geom.segs_to_poly(gear.outline(p2), 0.01))
        x0, y0, W, H = p1['r'] - 4 * m, -5 * m, int(8 * m * sc), int(10 * m * sc)

        def ras(P, a, cx):
            c, s = math.cos(a), math.sin(a)
            Q = np.c_[cx + P[:, 0] * c - P[:, 1] * s, P[:, 0] * s + P[:, 1] * c]
            im = Image.new('1', (W, H))
            ImageDraw.Draw(im).polygon([((x - x0) * sc, (y - y0) * sc) for x, y in Q], fill=1)
            return im
        worst = 0
        for k in range(6):
            t = k / 6 * 2 * math.pi / z1
            o = ImageChops.logical_and(ras(P1, t, 0), ras(P2, math.radians(phase) - t * z1 / z2, C))
            worst = max(worst, np.array(o).sum() / sc / sc)
        return worst
    assert overlap(20, 40, 1.0, gear.mate_phase(40)) < 1e-3
    assert overlap(13, 31, 1.5, gear.mate_phase(31)) < 1e-3
    assert overlap(20, 40, 1.0, 0.0) > 1.0          # wrong phase must collide


def test_gear_check_rules():
    a = dict(module=1, teeth=24, width=12, helix=30, bore=8, bore_type='Hex', tol=0.2, mount='None', mate=True, mate_teeth=48)
    warn, info = gear.check(a)
    assert abs(info['centre'] - 36 / math.cos(math.radians(30))) < 1e-9
    a['bore'] = 30
    try:
        gear.check(a)
        assert False
    except gear.GearError:
        pass


def test_ccdist_matches_belt_solver():
    for t1, t2, n in ((16, 16, 104), (16, 36, 104), (20, 60, 150)):
        mk = lambda c: belt.layout('2 Pulleys', False, c, t1, t2)
        assert abs(ccdist.solve('HTD 5mm', t1, t2, n) - belt.fit_c2c('HTD 5mm', mk, n, 40, 900)) < 1e-6
    assert abs(ccdist.solve('Gear', 20, 40, module=1.5) - 45.0) < 1e-12
    c = ccdist.solve('#25 chain', 15, 30, 60)
    p = 6.35
    links = 2 * c / p + 22.5 + ((15) / (2 * math.pi)) ** 2 * p / c
    assert abs(links - 60) < 1e-6


def test_fits_and_patterns():
    hw = fits.load()
    for f in hw['fasteners']:
        for proc in fits.PROCESSES:
            s = fits.hole(hw, f, 'Clearance', proc)
            t = fits.hole(hw, f, 'Tap', proc)
            assert s['dia'] > t['dia'] > 0
    assert fits.hole(hw, 'M4', 'Clearance', '3D print')['dia'] > fits.hole(hw, 'M4', 'Clearance', 'CNC')['dia']
    for name, p in hw['patterns'].items():
        if not name.startswith('_'):
            fits.pattern_points(p, 15)
    pts = fits.pattern_points(dict(kind='square', side=16))
    assert sorted(round(math.hypot(*q), 6) for q in pts) == [round(8 * math.sqrt(2), 6)] * 4


def test_gobilda_face_pattern():
    p = dict(kind='gobilda', bores=2, rows=5)
    pts, bores = fits.pattern_points(p), fits.pattern_bores(p)
    assert bores == [(-12.0, 0.0), (12.0, 0.0)]
    for q in pts:
        assert abs(q[0] / 8 - round(q[0] / 8 + 0.5) + 0.5) < 1e-9 or abs((q[0] - 4) / 8 - round((q[0] - 4) / 8)) < 1e-9
        assert all(math.dist(q, b) >= 2 + 7 + 1 - 1e-9 for b in bores)
    assert fits.check_pattern(pts, 4.5, 0) == []


def test_saved_sizes_and_countersink(tmp_path, monkeypatch):
    monkeypatch.setenv('KTOOLS_USER_DIR', str(tmp_path))
    hw = fits.load()
    assert hw['_user'] == {}
    base = fits.hole(hw, 'M4', 'Heat-set insert', '3D print')
    assert not base['saved']
    assert fits.save_sizes(hw, 'M4', 'Heat-set insert', '3D print', None, dict(dia=5.5, depth=base['depth']))
    hw = fits.load()                      # a new dialog reads the saved size
    s = fits.hole(hw, 'M4', 'Heat-set insert', '3D print')
    assert s['dia'] == 5.5 and s['saved'] and s['depth'] == base['depth']
    assert fits.load_user() == {'M4 | Heat-set insert': {'dia': 5.5}}
    # other fasteners and fits keep KTools sizes
    assert fits.hole(hw, 'M3', 'Heat-set insert', '3D print')['dia'] == hw['fasteners']['M3']['insert']['hole']
    fits.reset_sizes(hw, 'M4', 'Heat-set insert', '3D print')
    assert fits.hole(fits.load(), 'M4', 'Heat-set insert', '3D print')['dia'] == base['dia']
    # countersink: cone fits a 3.175 plate for M3 and M4, too thin for M5
    for f in ('M3', 'M4'):
        c = fits.hole(hw, f, 'Countersink', 'CNC', thickness=3.175)
        assert c['csk'][0] > c['dia'] and c['csk'][1] == 90
    with pytest.raises(fits.FitError):
        fits.hole(hw, 'M5', 'Countersink', 'CNC', thickness=3.175)
    assert fits.hole(hw, '#10', 'Countersink', 'CNC')['csk'][1] == 82
    # saved countersink size per process
    fits.save_sizes(hw, 'M4', 'Countersink', 'CNC', None, dict(dia=4.3, csk_dia=9.0, csk_angle=90))
    assert fits.hole(fits.load(), 'M4', 'Countersink', 'CNC')['csk'][0] == 9.0
    assert fits.hole(fits.load(), 'M4', 'Countersink', '3D print')['csk'][0] != 9.0


def test_laser_shares_cnc_sizes(tmp_path, monkeypatch):
    monkeypatch.setenv('KTOOLS_USER_DIR', str(tmp_path))
    hw = fits.load()
    assert 'Laser' in fits.PROCESSES
    for fit in ('Clearance', 'Tap', 'Countersink'):
        assert fits.hole(hw, 'M4', fit, 'Laser') == fits.hole(hw, 'M4', fit, 'CNC')
    fits.save_sizes(hw, 'M4', 'Clearance', 'Laser', None, dict(dia=4.2))
    assert fits.hole(fits.load(), 'M4', 'Clearance', 'CNC')['dia'] == 4.2
    assert fits.hole(fits.load(), 'M4', 'Clearance', '3D print')['dia'] != 4.2


def test_process_guess_matches_whole_words():
    assert fits.guess_process('PLA') == '3D print' and fits.guess_process('PETG Plastic') == '3D print'
    for name in ('Steel, Chrome Plated', 'Poplar', 'Platinum', 'Aluminum 6061'):
        assert fits.guess_process(name) == 'CNC', name
