"""Smart Hole and Bolt Pattern sizing from config/hardware.json."""
import json
import re
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FITS = ['Clearance', 'Tap', 'Heat-set insert', 'Counterbore', 'Countersink', 'Press fit']
PROCESSES = ['3D print', 'Laser', 'CNC']        # Laser and CNC share one set of sizes

# Size fields a user can change per fit. Key, label, unit ('mm' or 'deg').
SIZE_FIELDS = {
    'Clearance': [('dia', 'Hole', 'mm')],
    'Tap': [('dia', 'Hole', 'mm')],
    'Heat-set insert': [('dia', 'Hole', 'mm'), ('depth', 'Depth', 'mm')],
    'Counterbore': [('dia', 'Hole', 'mm'), ('cbore_dia', 'Head pocket', 'mm'), ('cbore_depth', 'Pocket depth', 'mm')],
    'Countersink': [('dia', 'Hole', 'mm'), ('csk_dia', 'Countersink', 'mm'), ('csk_angle', 'Angle', 'deg')],
    'Press fit': [('dia', 'Seat', 'mm')],
}
USER_FILE = 'my_sizes.json'


class FitError(ValueError):
    pass


def user_dir():
    """Per-user folder outside the add-in, so saved sizes survive KTools updates."""
    if os.environ.get('KTOOLS_USER_DIR'):
        return os.environ['KTOOLS_USER_DIR']
    if os.name == 'nt':
        return os.path.join(os.environ.get('APPDATA') or os.path.expanduser('~'), 'KTools')
    mac = os.path.expanduser('~/Library/Application Support')
    return os.path.join(mac if os.path.isdir(mac) else os.path.expanduser('~/.config'), 'KTools')


def user_path():
    return os.path.join(user_dir(), USER_FILE)


def load_user():
    try:
        with open(user_path(), encoding='utf8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_user(data):
    os.makedirs(user_dir(), exist_ok=True)
    tmp = user_path() + '.tmp'
    with open(tmp, 'w', encoding='utf8') as f:
        json.dump(data, f, indent=2, sort_keys=True)
    os.replace(tmp, user_path())


def load(path=None):
    """hardware.json plus this user's saved sizes under '_user'."""
    with open(path or os.path.join(ROOT, 'config', 'hardware.json'), encoding='utf8') as f:
        hw = json.load(f)
    hw['_user'] = load_user()
    return hw


def _proc(process):
    return 'print' if process.lower().startswith('3d') or process == 'print' else 'cnc'


def user_key(fastener, fit, process, bearing=None):
    """Key a saved size is stored under. Inserts are printed only, so they ignore the process.
    Laser and CNC share sizes, so they share saved sizes too (stored under CNC)."""
    process = '3D print' if _proc(process) == 'print' else 'CNC'
    if fit == 'Press fit':
        return '%s | Press fit | %s' % (bearing, process)
    if fit == 'Heat-set insert':
        return '%s | Heat-set insert' % fastener
    return '%s | %s | %s' % (fastener, fit, process)


def defaults(hw, fastener, fit, process, bearing=None):
    """KTools' own sizes for one combination, before the user's saved values."""
    proc = _proc(process)
    if fit == 'Press fit':
        if not bearing or bearing not in hw['bearings']:
            raise FitError('Choose a bearing for a press fit.')
        b = hw['bearings'][bearing]
        return dict(dia=round(b['od'] + hw['press'][proc], 3), depth=b['width'])
    if fastener not in hw['fasteners']:
        raise FitError('Unknown fastener ' + str(fastener) + '.')
    f = hw['fasteners'][fastener]
    if fit == 'Clearance':
        return dict(dia=f['clearance'][proc])
    if fit == 'Tap':
        return dict(dia=f['tap'][proc])
    if fit == 'Heat-set insert':
        if proc == 'cnc':
            raise FitError('Heat-set inserts are for printed parts. Choose 3D print or another fit.')
        return dict(dia=f['insert']['hole'], depth=f['insert']['depth'])
    if fit == 'Counterbore':
        return dict(dia=f['clearance'][proc], cbore_dia=round(f['head']['dia'] + hw['head_clearance'][proc], 3),
                    cbore_depth=round(f['head']['height'] + 0.2, 3))
    if fit == 'Countersink':
        c = f.get('countersink')
        if not c:
            raise FitError('No flat-head size for %s in hardware.json.' % fastener)
        return dict(dia=f['clearance'][proc], csk_dia=round(c['dia'] + hw.get('csk_clearance', {}).get(proc, 0.3), 3),
                    csk_angle=c['angle'])
    raise FitError('Unknown fit ' + str(fit) + '.')


def sizes(hw, fastener, fit, process, bearing=None):
    """(values, saved): KTools sizes with this user's saved values on top."""
    v = defaults(hw, fastener, fit, process, bearing)
    saved = hw.get('_user', {}).get(user_key(fastener, fit, process, bearing), {})
    for k in v:
        if isinstance(saved.get(k), (int, float)) and saved[k] > 0:
            v[k] = float(saved[k])
    return v, any(k in v for k in saved)


def save_sizes(hw, fastener, fit, process, bearing, values):
    """Remember values that differ from KTools' sizes. Returns True when something was saved or cleared."""
    base = defaults(hw, fastener, fit, process, bearing)
    key = user_key(fastener, fit, process, bearing)
    keep = {k: round(float(values[k]), 4) for k in base if k in values and abs(float(values[k]) - base[k]) > 1e-6}
    data = load_user()
    if data.get(key, {}) == keep:
        return False
    if keep:
        data[key] = keep
    else:
        data.pop(key, None)
    _write_user(data)
    hw['_user'] = data
    return True


def reset_sizes(hw, fastener, fit, process, bearing=None):
    data = load_user()
    if data.pop(user_key(fastener, fit, process, bearing), None) is not None:
        _write_user(data)
    hw['_user'] = data


def spec(fit, label, v, thickness=None):
    """Hole spec from final sizes: dia, depth (None = through), cbore, csk, note. Checks the part thickness."""
    for k, val in v.items():
        if val is None or val <= 0:
            raise FitError('Every size must be above zero.')
    d = v['dia']
    out = dict(dia=d, depth=None, cbore=None, csk=None)
    if fit == 'Press fit':
        depth = v['depth'] if thickness is None or v['depth'] < thickness - 0.4 else None
        out.update(depth=depth, note='%s seat %.2f mm' % (label, d) + (' x %.1f deep' % depth if depth else ' through'))
    elif fit == 'Heat-set insert':
        depth = v['depth'] if thickness is None or v['depth'] < thickness - 0.8 else None
        out.update(depth=depth, note='%s insert %.2f mm' % (label, d) + (' x %.1f deep' % depth if depth else ' through'))
    elif fit == 'Counterbore':
        cd, ch = v['cbore_dia'], v['cbore_depth']
        if cd <= d:
            raise FitError('The head pocket must be wider than the hole.')
        if thickness is not None and ch > thickness - 1.0:
            raise FitError('The part is too thin to counterbore an %s head. Use Countersink or Clearance.' % label)
        out.update(cbore=(cd, ch), note='%s clearance %.2f, counterbore %.2f x %.1f' % (label, d, cd, ch))
    elif fit == 'Countersink':
        cd, ang = v['csk_dia'], v['csk_angle']
        if cd <= d:
            raise FitError('The countersink must be wider than the hole.')
        if not 60 <= ang <= 120:
            raise FitError('Countersink angle should be 60 to 120 degrees (90 for metric, 82 for inch).')
        cdep = (cd - d) / 2.0 / math.tan(math.radians(ang / 2.0))
        if thickness is not None and cdep > thickness - 0.3:
            raise FitError('The part is too thin to countersink an %s head (needs %.1f mm). Use Clearance.' % (label, cdep + 0.3))
        out.update(csk=(cd, ang), note='%s clearance %.2f, countersink %.2f x %g°' % (label, d, cd, ang))
    else:
        out['note'] = '%s %s %.2f mm' % (label, fit.lower(), d)
    return out


def hole(hw, fastener, fit, process, bearing=None, thickness=None):
    """Hole spec for one combination, using this user's saved sizes when there are any."""
    v, saved = sizes(hw, fastener, fit, process, bearing)
    label = bearing.split(' (')[0] if fit == 'Press fit' and bearing else fastener
    s = spec(fit, label, v, thickness)
    if fit == 'Press fit':
        s['check'] = bool(hw['bearings'][bearing].get('check'))
    s['saved'] = saved
    return s


def pattern_points(p, angle=0.0):
    """Hole centres in mm for a preset or custom pattern dict, rotated by angle degrees."""
    k = p['kind']
    pts = []
    if k == 'circle':
        n = int(p.get('n', 0))
        r = p.get('dia', 0) / 2.0
        a0 = math.radians(p.get('angle', 0))
        pts = [(r * math.cos(a0 + 2 * math.pi * i / n), r * math.sin(a0 + 2 * math.pi * i / n)) for i in range(n)] if n and r else []
    elif k == 'square':
        s = p['side'] / 2.0
        pts = [(s, s), (-s, s), (-s, -s), (s, -s)]
    elif k == 'rect':
        w, h = p['w'] / 2.0, p['h'] / 2.0
        pts = [(w, h), (-w, h), (-w, -h), (w, -h)]
    elif k == 'grid':
        nx, ny, q = int(p['nx']), int(p['ny']), p['pitch']
        pts = [((i - (nx - 1) / 2.0) * q, (j - (ny - 1) / 2.0) * q) for j in range(ny) for i in range(nx)]
        pts = [t for t in pts if not (abs(t[0]) < 1e-9 and abs(t[1]) < 1e-9 and p.get('centre'))]
    elif k == 'gobilda':
        bores = pattern_bores(p)
        nb, rows = int(p.get('bores', 1)), int(p.get('rows', 5))
        span = 24.0 * (nb - 1) + 16.0          # grid reaches 8 mm past the end bearing holes
        cols = int(round(span / 8.0)) + 1
        bd = p.get('bore_dia', 14.0)
        hd = p.get('hole_dia', 4.0)
        for j in range(rows):
            for i in range(cols):
                q = (-span / 2.0 + 8.0 * i, 8.0 * (j - (rows - 1) / 2.0))
                if all(math.dist(q, b) - hd / 2 - bd / 2 >= 1.0 for b in bores):
                    pts.append(q)
    else:
        raise FitError('Unknown pattern kind ' + str(k) + '.')
    a = math.radians(angle)
    c, s = math.cos(a), math.sin(a)
    return [(x * c - y * s, x * s + y * c) for x, y in pts]


def pattern_bores(p, angle=0.0):
    """Centres of the 14 mm bearing holes of a goBILDA face pattern (empty for other kinds)."""
    if p.get('kind') != 'gobilda':
        return []
    nb = int(p.get('bores', 1))
    a = math.radians(angle)
    c, s = math.cos(a), math.sin(a)
    out = []
    for i in range(nb):
        x = 24.0 * (i - (nb - 1) / 2.0)
        out.append((x * c, x * s))
    return out


def check_pattern(points, hole_dia, centre_dia):
    """Warnings for holes that overlap each other or the centre hole."""
    warn = []
    for i in range(len(points)):
        for j in range(i + 1, len(points)):
            if math.dist(points[i], points[j]) < hole_dia + 0.8:
                warn.append('Some holes are closer than 0.8 mm wall. Increase the spacing.')
                return warn
    if centre_dia:
        for q in points:
            if math.hypot(*q) - hole_dia / 2 < centre_dia / 2 + 0.8:
                warn.append('A hole breaks into the centre hole.')
                break
    return warn


def guess_process(material_name):
    n = (material_name or '').lower()
    words = set(re.split(r'[^a-z0-9]+', n))     # whole words for short codes: "Plated" and "Poplar" are not PLA
    short = any(k in words for k in ('pla', 'abs', 'asa', 'tpu', 'cf'))
    return '3D print' if short or any(k in n for k in ('petg', 'nylon', 'print')) else 'CNC'
