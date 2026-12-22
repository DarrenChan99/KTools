"""Design Review rules. Everything here is plain data in mm, read from Fusion by commands/review_scan.py.

A check gets bodies (id -> Body), measured pairs and cylinders, and returns Findings. Limits are starting guesses
until the probe has run on the team's robot (design/design-review-spec.md).
"""
import json
import math
import os
import re
from collections import namedtuple

from . import fits, geom

MUST, LOOK = 'must', 'look'
LIMITS = dict(overlap=10.0, touch=0.01, gap=0.2, thin_print=1.2, thin_cut=2.0, hole_lo=0.03, hole_hi=0.3,
              line_lo=0.1, line_hi=1.5, stray=5.0)
ORDERED = (('touch', 'gap'), ('hole_lo', 'hole_hi'), ('line_lo', 'line_hi'))
CHECKS = ('Overlap', 'Tight gap', 'Floating', 'Thin spot', 'Hole size', 'Hole without clearance', 'Holes out of line',
          'Duplicate', 'Stray body')
SMALLER_IS_WORSE = ('Tight gap', 'Thin spot')

# occ: the occurrence it sits in; every body of one bought part has the same one. box: (min, max), upright in the design.
# kind: None, 'gear', 'pulley' or 'belt' when KTools made it.
Body = namedtuple('Body', 'id comp occ name box volume material bought kind')
Pair = namedtuple('Pair', 'a b gap overlap at')                  # gap 0 = touching or overlapping; overlap in mm³
Cyl = namedtuple('Cyl', 'body at axis dia length inside made')   # at: middle. inside: a hole. made: by a KTools hole tool
Finding = namedtuple('Finding', 'check level bodies value limit at text')

# file names use underscores and numbers around the word; goBILDA's 28xx parts are screws, nuts and washers
FASTENER = re.compile(r'(?<![a-z])(screw|bolt|nut|locknut|washer|insert|standoff|[sbf]hcs)s?(?![a-z])|\b28\d\d-\d{4}-\d{4}\b', re.I)
PART_NUMBER = re.compile(r'(?<!\d)\d{4}-\d{4}-\d{4}(?!\d)')             # goBILDA
ON_PURPOSE = 3                      # a hole size on this many different parts is the team's choice, not a slip
PARALLEL = math.cos(math.radians(1.0))
FACING = -math.cos(math.radians(30.0))


def is_bought(name, kids, parts):
    """Is this part or assembly bought, going by how it was modelled?

    name: its own; kids: names of what is directly in it; parts: (sketches, features, bodies) of itself and then of
    everything in it, read only as far as needed.
    """
    if PART_NUMBER.search(name) or kids and 2 * sum(bool(PART_NUMBER.search(k)) for k in kids) >= len(kids):
        return True
    total = 0
    for n, (sketches, features, count) in enumerate(parts):
        if n == 0 and not sketches and features <= 1 and count >= 5:       # an import with one base feature
            return True
        if sketches or features:
            return False
        total += count
    return total >= 3


# ---- small geometry ----

def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _offset(a, b):
    """(distance between two parallel axes, gap between the cylinders' ends along them), or None if not parallel."""
    if abs(_dot(a.axis, b.axis)) < PARALLEL:
        return None
    d = [q - p for p, q in zip(a.at, b.at)]
    along = _dot(d, a.axis)
    side = math.sqrt(max(0.0, _dot(d, d) - along * along))
    return side, abs(along) - (a.length + b.length) / 2.0


def _by_body(cyls):
    out = {}
    for c in cyls:
        out.setdefault(c.body, []).append(c)
    return out


def coaxial(cyls_a, cyls_b, slack=0.5):
    """A shaft of one part sits in a hole of the other. A thread may be up to 1 mm wider than its tapped hole."""
    for shafts, holes in ((cyls_a, cyls_b), (cyls_b, cyls_a)):
        for s in shafts:
            for h in holes:
                if s.inside or not h.inside or s.dia > h.dia + 1.0:
                    continue
                off = _offset(s, h)
                if off and off[0] <= slack and off[1] < 0:
                    return True
    return False


# ---- pairs of bodies ----

def nearby(bodies, reach):
    """Pairs of ids whose boxes are within reach of each other."""
    order = sorted(bodies.values(), key=lambda b: b.box[0][0])
    out, live = [], []
    for b in order:
        live = [a for a in live if a.box[1][0] + reach >= b.box[0][0]]
        for a in live:
            if all(a.box[0][k] <= b.box[1][k] + reach and b.box[0][k] <= a.box[1][k] + reach for k in (1, 2)):
                out.append((min(a.id, b.id), max(a.id, b.id)))
        live.append(b)
    return out


def _same_spot(a, b):
    return (a.comp == b.comp and abs(a.volume - b.volume) <= 1e-6 * max(a.volume, b.volume)
            and all(abs(p - q) <= 0.01 for k in (0, 1) for p, q in zip(a.box[k], b.box[k])))


def on_purpose(a, b):
    """KTools gears mesh and belts sit in their pulley; the same part in the same place is a duplicate, not an overlap."""
    return {a.kind, b.kind} in ({'gear'}, {'pulley', 'belt'}) or _same_spot(a, b)


def overlaps(bodies, pairs, cyls, limits):
    mine, out = _by_body(cyls), []
    for p in pairs:
        if p.overlap <= limits['overlap']:
            continue
        a, b = bodies[p.a], bodies[p.b]
        if on_purpose(a, b):
            continue
        if (FASTENER.search(a.name) or FASTENER.search(b.name)) and coaxial(mine.get(a.id, ()), mine.get(b.id, ())):
            continue
        out.append(Finding('Overlap', MUST, (a.id, b.id), p.overlap, limits['overlap'], p.at,
                           '%.0f mm³ of the two parts is in the same space.' % p.overlap))
    return out


def tight(bodies, pairs, cyls, limits):
    mine, out = _by_body(cyls), []
    for p in pairs:
        a, b = bodies[p.a], bodies[p.b]
        if p.overlap or not limits['touch'] < p.gap <= limits['gap'] or a.occ == b.occ or a.bought and b.bought:
            continue
        if coaxial(mine.get(a.id, ()), mine.get(b.id, ())):
            continue
        out.append(Finding('Tight gap', LOOK, (a.id, b.id), p.gap, limits['gap'], p.at,
                           'Only %.2f mm apart, so they may rub or not fit.' % p.gap))
    return out


def connected(p, limits):
    return p.overlap > 0 or p.gap <= limits['gap']


def floating(bodies, pairs, joints, limits, hidden=()):
    """Groups that nothing connects to the main robot, the group with the most material. They may hang on something hidden."""
    up = {i: i for i in bodies}

    def top(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for a, b in [(p.a, p.b) for p in pairs if connected(p, limits)] + list(joints):
        up[top(a)] = top(b)
    groups = {}
    for i in bodies:
        groups.setdefault(top(i), []).append(i)
    weight = lambda g: sum(bodies[i].volume for i in g)
    out = []
    for g in sorted(groups.values(), key=weight, reverse=True)[1:]:
        g.sort(key=lambda i: -bodies[i].volume)
        box = bodies[g[0]].box
        out.append(Finding('Floating', LOOK if hidden else MUST, tuple(g), len(g), None, tuple((p + q) / 2.0 for p, q in zip(*box)),
                           'Nothing touches %s or joins %s to the main robot.' % (('it', 'it') if len(g) == 1 else ('these %d bodies' % len(g), 'them')) + (' It may be held by something that is hidden.' if hidden else '')))
    return out


# ---- holes ----

def _known(hw, process):
    """[(diameter, label)] of every hole that is right for something in this process."""
    out = []
    for fit in fits.FITS:
        for item in hw['bearings'] if fit == 'Press fit' else hw['fasteners']:
            try:
                v, _ = fits.sizes(hw, item, fit, process, item if fit == 'Press fit' else None)
            except fits.FitError:
                continue
            out.append((v['dia'], '%s %s' % (item.split(' (')[0], fit.lower())))
    return out


def _nominal(hw):
    """Screw size -> its real diameter. Numbered inch screws are 0.060 in + 0.013 in per number."""
    return {f: (0.060 + 0.013 * int(f[1:])) * 25.4 if f.startswith('#') else float(f[1:]) for f in hw['fasteners']}


def processes(material):
    """How a part may be made. Steel is what Fusion gives a part when nobody chose a material, so it says nothing."""
    return ('CNC', '3D print') if material in ('', 'Steel') else (fits.guess_process(material),)


def hole_sizes(bodies, cyls, hw, limits):
    out, known, users, nominal = [], {}, {}, _nominal(hw)
    for c in cyls:
        if c.inside and not bodies[c.body].bought and not bodies[c.body].kind:
            users.setdefault(round(c.dia, 2), set()).add(bodies[c.body].comp)
    for i, mine in _by_body(cyls).items():
        b = bodies[i]
        if b.bought or b.kind:                       # a KTools gear or pulley: its bore was sized when it was made
            continue
        process = processes(b.material)
        if process not in known:
            known[process] = [x for p in process for x in _known(hw, p)]
        holes = [c for c in mine if c.inside]
        for h in holes:
            under = [_offset(o, h) for o in holes if o.dia < h.dia - 1e-6]
            if h.made or any(o and o[0] < 0.05 and o[1] <= 5.0 for o in under):
                continue                                  # a head pocket or bearing seat: the hole inside it is the one to judge
            screw = next((f for f, d in nominal.items() if abs(h.dia - d) <= limits['hole_lo']), None)
            if screw:                                     # however many there are: the screw does not go through
                usual = [d for d, who in users.items() if len(who) >= ON_PURPOSE and limits['hole_lo'] < d - nominal[screw] <= 0.5]
                right = max(usual, key=lambda d: len(users[d])) if usual else min(fits.sizes(hw, screw, 'Clearance', p)[0]['dia'] for p in process)
                out.append(Finding('Hole without clearance', LOOK, (i,), right - h.dia, limits['hole_lo'], h.at,
                                   '%.2f mm hole is exactly the size of an %s screw. To let the screw through, use %.2f mm%s.' % (
                                       h.dia, screw, right, ', like your other parts' if usual else '')))
                continue
            if len(users[round(h.dia, 2)]) >= ON_PURPOSE:
                continue
            near = sorted((abs(h.dia - d), d, name) for d, name in known[process])
            if near and limits['hole_lo'] < near[0][0] <= limits['hole_hi']:
                sizes = {}
                for off, d, name in near:
                    if off <= limits['hole_hi'] and len(sizes) < 3:
                        sizes.setdefault(d, name)
                out.append(Finding('Hole size', LOOK, (i,), near[0][0], limits['hole_hi'], h.at, '%.2f mm hole is close to, but not, a size KTools uses: %s (%s).' % (
                    h.dia, ', '.join('%s %.2f' % (n, d) for d, n in sizes.items()), ' or '.join(process))))
    return out


def out_of_line(bodies, pairs, cyls, limits):
    mine, out = _by_body([c for c in cyls if c.inside]), []
    for p in pairs:
        if not connected(p, limits) or (bodies[p.a].bought and bodies[p.b].bought) or bodies[p.a].occ == bodies[p.b].occ:
            continue
        off = []
        for h in mine.get(p.a, ()):
            near = [(o[0], k.at) for k in mine.get(p.b, ()) for o in (_offset(h, k),) if o and o[1] <= 5.0]
            if near:
                d = min(near)[0]
                if limits['line_lo'] <= d <= limits['line_hi']:
                    off.append((d, h.at))
        if off:
            d, at = max(off)
            out.append(Finding('Holes out of line', MUST, (p.a, p.b), d, limits['line_lo'], at, '%s almost line up: %.2f mm off.' % (
                'Two holes' if len(off) == 1 else '%d pairs of holes' % len(off), d)))
    return out


# ---- leftovers ----

def leftovers(bodies, limits):
    out, spots = [], {}
    for b in bodies.values():
        spots.setdefault((b.comp, round(b.volume, 1)), []).append(b)
    for same in spots.values():
        while same:
            first = same.pop(0)
            twins = [b for b in same if _same_spot(first, b) and not (b.bought and b.occ == first.occ)]
            if twins:
                same = [b for b in same if b not in twins]
                out.append(Finding('Duplicate', MUST, (first.id,) + tuple(b.id for b in twins), len(twins) + 1, None, first.box[0],
                                   '%d copies are in exactly the same place.' % (len(twins) + 1)))
    for b in bodies.values():
        if b.volume < limits['stray'] and not b.bought:
            out.append(Finding('Stray body', LOOK, (b.id,), b.volume, limits['stray'], b.box[0],
                               'Only %.2f mm³. It may be a leftover from a cut.' % b.volume))
    return out


# ---- thin spots ----

def widths(loops, reach, step=0.5):
    """Material narrower than reach in a flat outline: [(width, (x, y), (loop, loop))], thinnest first, one per pair of loops.

    loops: closed polylines, the outline first. From points along every loop, look straight into the material for the
    next edge. Edges must face each other, and a corner does not count: there the way round is short for the width.
    """
    cell = reach * 1.25                # so that looking in the 9 cells around a point is enough (see the walk below)
    grid, segs, starts = {}, [], []
    for i, lp in enumerate(loops):
        lp = [p for k, p in enumerate(lp) if geom.dist(p, lp[k - 1]) > 1e-9]
        if (geom.poly_area(lp) > 0) != (i == 0):
            lp = lp[::-1]              # material on the left everywhere
        s = 0.0
        for k, a in enumerate(lp):
            b = lp[(k + 1) % len(lp)]
            d = geom.dist(a, b)
            u = ((b[0] - a[0]) / d, (b[1] - a[1]) / d)
            n = len(segs)
            segs.append((a, u, d, i, s))
            s += d
            walk = int(d / (cell / 4.0)) + 1
            for m in range(walk + 1):
                t = d * m / walk
                key = (int((a[0] + u[0] * t) // cell), int((a[1] + u[1] * t) // cell))
                if n not in grid.setdefault(key, []):
                    grid[key].append(n)
        starts.append(s)
    best = {}
    for n, (a, u, d, i, s) in enumerate(segs):
        count = max(1, int(math.ceil(d / min(step, starts[i] / 24.0))))
        nx, ny = -u[1], u[0]
        for m in range(count):
            t = d * (m + 0.5) / count
            px, py = a[0] + u[0] * t, a[1] + u[1] * t
            cx, cy = int(px // cell), int(py // cell)
            hit = None
            for key in ((cx + x, cy + y) for x in (-1, 0, 1) for y in (-1, 0, 1)):
                for k in grid.get(key, ()):
                    if k == n:
                        continue
                    q, v, e, _, _ = segs[k]
                    turn = nx * v[1] - ny * v[0]
                    if abs(turn) < 1e-9:
                        continue
                    wx, wy = q[0] - px, q[1] - py
                    far, along = (wx * v[1] - wy * v[0]) / turn, (wx * ny - wy * nx) / turn
                    if 1e-6 < far < reach and -1e-9 <= along <= e + 1e-9 and (hit is None or far < hit[0]):
                        hit = (far, k, along)
            if not hit:
                continue
            w, k, along = hit
            v, j, s2 = segs[k][1], segs[k][3], segs[k][4]
            if u[0] * v[0] + u[1] * v[1] > FACING:
                continue
            if i == j:
                way = abs(s + t - s2 - along)
                if min(way, starts[i] - way) < 8.0 * w:
                    continue
            pair = (min(i, j), max(i, j))
            if pair not in best or w < best[pair][0]:
                best[pair] = (w, (px + nx * w / 2.0, py + ny * w / 2.0), pair)
    return sorted(best.values())


def thin_limit(material, limits):
    return limits['thin_print' if '3D print' in processes(material) else 'thin_cut']


def thin(body, found, limits):
    lim = thin_limit(body.material, limits)
    return [Finding('Thin spot', MUST if w < lim / 2.0 else LOOK, (body.id,), w, lim, at,
                    'Only %.2f mm of material here. The limit for %s is %.1f mm.' % (w, ' or '.join(processes(body.material)), lim))
            for w, at in found if w < lim]


# ---- the list ----

def badness(f):
    if not f.limit:
        return f.value
    return f.limit / max(f.value, 1e-9) if f.check in SMALLER_IS_WORSE else f.value / f.limit


def rank(findings, bodies):
    """One row for the same problem on the same component (or two components), must-fix rows and the worst first."""
    rows = {}
    for f in findings:
        rows.setdefault((f.check, tuple(sorted({bodies[i].comp for i in f.bodies}))), []).append(f)
    out = []
    for (check, comps), items in rows.items():
        items.sort(key=lambda f: (f.level != MUST, -badness(f)))
        names = list(dict.fromkeys(bodies[i].name for i in items[0].bodies))
        more = len(names) - 3
        title = ' and '.join(names) if more <= 0 else '%s and %d more' % (', '.join(names[:3]), more)
        out.append(dict(check=check, level=items[0].level, title=title, text=items[0].text, count=len(items), items=items, comps=list(comps)))
    out.sort(key=lambda r: (r['level'] != MUST, CHECKS.index(r['check']), -badness(r['items'][0])))
    return out


# ---- ignored lines, kept in the design ----

def entry(row):
    """What is saved to ignore a line. Component ids stay the same between sessions and copies of the file."""
    return dict(check=row['check'], comps=row['comps'], count=row['count'], value=row['items'][0].value)


def same_line(row, saved):
    return saved.get('check') == row['check'] and sorted(saved.get('comps') or ()) == row['comps']


def ignored(row, saved, worse=0.2):
    """Is this line ignored? It comes back when there are more of them, or the worst is more than 20 % worse."""
    now = row['items'][0].value
    for e in saved:
        if same_line(row, e):
            was = e.get('value') or 0
            if row['count'] <= (e.get('count') or 0) and (now >= was * (1 - worse) if row['check'] in SMALLER_IS_WORSE else now <= was * (1 + worse)):
                return True
    return False


# ---- text for an AI agent ----

ABOUT = (
    ('Overlap', 'two parts share more than {overlap:g} mm³. Screws in their own hole are left out.'),
    ('Tight gap', 'parts closer than {gap:g} mm that do not touch. Not checked between two bought parts.'),
    ('Floating', 'nothing touches or joins the part to the largest group of parts.'),
    ('Thin spot', 'less than {thin_print:g} mm of material (3D print, or no material set) or {thin_cut:g} mm (CNC). Sampled, so a small spot can be missed.'),
    ('Hole size', 'a hole {hole_lo:g} to {hole_hi:g} mm away from every size KTools uses. A size on 3 or more parts is taken as meant.'),
    ('Hole without clearance', 'a hole that is exactly the screw size, so the screw may not go through.'),
    ('Holes out of line', 'holes in two touching parts that miss each other by {line_lo:g} to {line_hi:g} mm.'),
    ('Duplicate', 'copies of a part in exactly the same place.'),
    ('Stray body', 'a body under {stray:g} mm³.'),
)


def _cell(text):
    return re.sub(r'\s+', ' ', str(text)).replace('\\', '\\\\').replace('|', '\\|').strip()


def agent_text(info, rows, bodies, limits, failed, folder):
    """The findings as Markdown. info: name, date, finished, hidden, sampled (names) and ignored (how many lines)."""
    out = ['# Design review of %s' % _cell(info['name']), '',
           'Made by the KTools add-in for Fusion on %s. Units are mm. The parts belong to a robot for the FIRST Tech Challenge.' % info['date'], '']
    if not info['finished']:
        out += ['**NOT FINISHED: the check was stopped, so problems are missing from this list.**', '']
    for check, n in failed.items():
        out.append('- %s: %d could not be checked.' % (check, n))
    if info['hidden']:
        out.append('- Hidden in the design, so not checked: %s.' % ', '.join(_cell(n) for n in info['hidden']))
    if info['sampled']:
        out.append('- Only partly checked for thin spots: %s.' % ', '.join(_cell(n) for n in info['sampled']))
    if info['ignored']:
        out.append('- The team chose to ignore %d more lines.' % info['ignored'])
    out += ['', '## What was checked', ''] + ['- **%s**: %s' % (name, text.format(**limits)) for name, text in ABOUT]
    out += ['', 'Only the position on screen was checked, not movement. Nothing here is a strength calculation. '
            'Gear and belt distances were not checked. Material "Steel" is Fusion\'s default and mostly means nobody chose one.', '',
            '## %d findings' % len(rows), '', '| # | Level | Check | Parts | Times | Worst case | At x, y, z |', '| --- | --- | --- | --- | --- | --- | --- |']
    for n, r in enumerate(rows, 1):
        out.append('| %d | %s | %s | %s | %d | %s | %s |' % (n, 'Must fix' if r['level'] == MUST else 'Look at', r['check'], _cell(r['title']), r['count'],
                                                          _cell(r['text']), ', '.join('%.0f' % v for v in r['items'][0].at)))
    seen = {}
    for b in bodies.values():
        seen.setdefault((b.name, b.bought, b.material), []).append(b)
    out += ['', '## Parts', '', '| Part | Count | Made or bought | Material | Size of one body |', '| --- | --- | --- | --- | --- |']
    for (name, bought, material), same in sorted(seen.items()):
        big = max(same, key=lambda b: b.volume)
        out.append('| %s | %d | %s | %s | %s |' % (_cell(name), len({b.occ or b.id for b in same}), 'bought' if bought else 'made', _cell(material) or 'none',
                                                  ' x '.join('%.0f' % (q - p) for p, q in zip(*big.box))))
    if folder:
        out += ['', '## Pictures', '', 'Pictures of the first findings (finding-1.png is number 1): %s' % folder]
    out += ['', '## What to do', '', 'Rank these by how likely they are to break or stop the robot. For each one, give the likely cause and a fix in Fusion. '
            'Point out findings that are probably on purpose. When the text or a picture is not enough to tell, say so instead of guessing.', '']
    return '\n'.join(out)


# ---- limits, kept per user ----

def _path():
    return os.path.join(fits.user_dir(), 'my_review.json')


def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0


def _ordered(d):
    return all(d[lo] < d[hi] for lo, hi in ORDERED)


def load_limits():
    try:
        with open(_path(), encoding='utf8') as f:
            saved = json.load(f)
    except (OSError, ValueError):
        saved = {}
    out = dict(LIMITS)
    for k, v in saved.items() if isinstance(saved, dict) else ():
        if k in out and _number(v) and _ordered(dict(out, **{k: v})):
            out[k] = float(v)
    return out


def save_limits(changes):
    now = load_limits()
    for k, v in changes.items():
        if k not in LIMITS or not _number(v):
            raise ValueError('Every limit must be a number above zero.')
        now[k] = float(v)
    if not _ordered(now):
        raise ValueError('The lower limit must be smaller than the upper one.')
    os.makedirs(fits.user_dir(), exist_ok=True)
    tmp = _path() + '.tmp'
    with open(tmp, 'w', encoding='utf8') as f:
        json.dump(now, f, indent=2, sort_keys=True)
    os.replace(tmp, _path())
    return now


def reset_limits():
    if os.path.exists(_path()):
        os.remove(_path())
    return dict(LIMITS)
