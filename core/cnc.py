"""CNC Plate, the parts that need no Fusion: sorting a plate's openings, arranging plates, placing tabs, and reading posted
cut files back to check them (design/cnc-plate-spec.md). Millimeters throughout."""
import json
import math
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIT, BIT4 = 3.175, 4.0
R = BIT / 2

WORD = re.compile(r'([A-Z])(-?\d*\.?\d+)')


def _arc(x, y, nx, ny, cx, cy, cw):
    """Points along an arc, close enough together to find its extent."""
    r, a, b = math.hypot(x - cx, y - cy), math.atan2(y - cy, x - cx), math.atan2(ny - cy, nx - cx)
    if cw and b >= a - 1e-9:
        b -= 2 * math.pi
    if not cw and b <= a + 1e-9:
        b += 2 * math.pi
    n = max(2, int(abs(b - a) / (2 * math.acos(max(0.0, 1 - 0.01 / max(r, 0.01)))) + 1))      # within 0.01 mm of the arc
    return [(cx + r * math.cos(a + (b - a) * k / n), cy + r * math.sin(a + (b - a) * k / n)) for k in range(1, n + 1)]


def _hits_metal(a, b, cuts):
    """Whether a fast move from a to b (x, y, z), below the top, touches metal that is still there. cuts = every cutting move
    before it, as (x0, y0, x1, y1, height it cleared down to)."""
    lo = [min(a[k], b[k]) - 2 * R - 1 for k in (0, 1)]
    hi = [max(a[k], b[k]) + 2 * R + 1 for k in (0, 1)]
    near = [c for c in cuts if min(c[0], c[2]) < hi[0] and max(c[0], c[2]) > lo[0] and min(c[1], c[3]) < hi[1] and max(c[1], c[3]) > lo[1]]
    n = max(1, int(math.dist(a[:2], b[:2]) / 0.5))
    for k in range(n + 1):
        x, y, z = [p + (q - p) * k / n for p, q in zip(a, b)]
        if z >= 0:
            continue
        done = [c for c in near if c[4] <= z + 0.01]
        for r in (0, R / 2, R - 0.1):                       # points under the bit
            for i in range(16 if r else 1):
                p = x + r * math.cos(i * math.pi / 8), y + r * math.sin(i * math.pi / 8)
                if not any(_dist(p, c[:2], c[2:4]) <= R for c in done):
                    return True
    return False


def read_tap(text):
    """What a Mach3 cut file does: bits, speeds, depth, holes, and the area the bit's edge reaches below the metal's top.

    Handles what mach3mill.cps writes: absolute mm, G0-G3 with I and J, G83 with repeated positions.
    """
    bits = {int(t): float(d) for t, d in re.findall(r'\(T(\d+)\s+D=([\d.]+)', text)}
    out = dict(bits=bits, tools=[], spindle=[], holes=[], zmin=0.0, box=None, crashes=[], tabs=0, ended=False, mm=False, moves=[], plunges=[])
    x = y = z = 0.0
    move, cycle, tabs, pts, plane, cuts = 0, None, [], [], 17, []
    for number, raw in enumerate(text.splitlines(), 1):
        line = re.sub(r'\(.*?\)', '', raw).strip()
        if not line:
            continue
        words = WORD.findall(line)
        gs = [float(v) for k, v in words if k == 'G']
        val = {k: float(v) for k, v in words if k not in 'GM'}
        ms = [int(float(v)) for k, v in words if k == 'M']
        out['ended'] |= 30 in ms
        out['mm'] |= 21 in gs
        if 'T' in val and int(val['T']) not in out['tools']:
            out['tools'].append(int(val['T']))
        if 'S' in val and val['S'] not in out['spindle']:
            out['spindle'].append(val['S'])
        if 28 in gs:                                    # goes home: position no longer matters
            z = 1e3
            continue
        if 80 in gs:
            cycle = None
        for g in gs:
            if g in (17, 18, 19):
                plane = g
            if g in (0, 1, 2, 3):
                move, cycle = int(g), None
            elif g in (81, 82, 83, 73):
                cycle = val.get('Z', 0.0)
        nx, ny = val.get('X', x), val.get('Y', y)
        if cycle is not None:
            if 'X' in val or 'Y' in val:
                out['holes'].append((nx, ny))
                pts.append((nx, ny))
                out['zmin'] = min(out['zmin'], cycle)
            x, y = nx, ny
            continue
        nz = val.get('Z', z)
        flat_arc = move > 1 and plane == 17                 # lead-ins are small upright arcs: a straight line is close enough
        path = [(x, y)] + (_arc(x, y, nx, ny, x + val.get('I', 0), y + val.get('J', 0), move == 2) if flat_arc else [(nx, ny)])
        if nz < 0 or z < 0:
            if move == 0 and (nx, ny) != (x, y) and _hits_metal((x, y, z), (nx, ny, nz), cuts):
                out['crashes'].append((number, line, x, y, z))
            if move:
                cuts += [a + b + (max(z, nz),) for a, b in zip(path, path[1:])]
            if z >= 0:
                out['plunges'].append((x, y))
            pts += path
            out['zmin'] = min(out['zmin'], nz)
        elif move == 1 and nz == z and 0 <= z < 2 and (nx, ny) != (x, y):
            m = ((x + nx) / 2, (y + ny) / 2)
            if all(math.dist(m, q) > 3 for q in tabs):
                tabs.append(m)
        if move and min(z, nz) < 2 and (nx, ny) != (x, y):
            out['moves'] += [a + b + (min(z, nz) < 0,) for a, b in zip(path, path[1:])]
        x, y, z = nx, ny, nz
    out['tabs'] = len(tabs)
    if pts:
        r = max([bits.get(t, 0) for t in out['tools']] or [0]) / 2
        out['box'] = (min(p[0] for p in pts) - r, min(p[1] for p in pts) - r, max(p[0] for p in pts) + r, max(p[1] for p in pts) + r)
    return out


def check_tap(tap, dia, depth, holes, area, rpm=24000):
    """Reasons not to cut this file; empty if it matches the plan. holes = planned centres of straight holes;
    area = (x0, y0, x1, y1) inside the clamp border."""
    t, bad = read_tap(tap) if isinstance(tap, str) else tap, []
    if len(t['tools']) != 1:
        bad.append('uses %d bits, must be 1' % len(t['tools']))
    elif abs(t['bits'].get(t['tools'][0], 0) - dia) > 0.001:
        bad.append('bit is %s mm, planned %s mm' % (t['bits'].get(t['tools'][0]), dia))
    if not t['mm']:
        bad.append('not in millimeters')
    if t['spindle'] != [rpm]:
        bad.append('spindle %s, planned %s' % (t['spindle'], rpm))
    if abs(t['zmin'] + depth) > 0.02:
        bad.append('cuts to %.3f mm, planned %.3f mm' % (t['zmin'], -depth))
    if len(t['holes']) != len(holes):
        bad.append('%d straight holes, planned %d' % (len(t['holes']), len(holes)))
    elif not _same_places(t['holes'], holes):
        bad.append('straight holes are not where the plates have them')
    if t['crashes']:
        n, line, x, y, z = t['crashes'][0]
        bad.append('moves fast through uncut metal %s, first in line %d (%s) from X %.1f, Y %.1f, Z %.2f' % (count(len(t['crashes']), 'time'), n, line, x, y, z))
    b = t['box']
    if b is None:
        bad.append('cuts nothing')
    elif b[0] < area[0] - 0.01 or b[1] < area[1] - 0.01 or b[2] > area[2] + 0.01 or b[3] > area[3] + 0.01:
        bad.append('cuts X %.1f to %.1f, Y %.1f to %.1f: outside the clamp border' % (b[0], b[2], b[1], b[3]))
    if not t['ended']:
        bad.append('file is cut short (no M30)')
    return bad


def _same_places(a, b):
    """Every point of one list has its own point of the other within 0.05 mm. Do not round to compare: -34.85 rounds either way."""
    left = _cells(b, 1.0)
    for x, y in a:
        d, q = _nearest(left, 1.0, x, y)
        if d > 0.05:
            return False
        left[int(q[0] // 1.0), int(q[1] // 1.0)].remove(q)
    return True


# ---- settings ----

def load(user=None):
    """config/cnc.json, with the sheet, border and tabs this user chose last."""
    with open(os.path.join(ROOT, 'config', 'cnc.json'), encoding='utf8') as f:
        c = json.load(f)
    try:
        with open(user, encoding='utf8') as f:
            mine = json.load(f)
        w, h = [max(0.0, float(v)) for v in mine['sheet']]
        c.update(sheet=[w, h], border=max(0.0, float(mine['border'])), tabs=int(mine['tabs']), large_opening=float(mine['large_opening']))
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return c


# ---- the shape of a plate ----

def area(poly):
    """Signed area: positive if the points run counterclockwise."""
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(poly, poly[1:] + poly[:1])) / 2.0


def chain(strokes):
    """Join the edges of one loop, given in any order and direction. The first edge keeps its own direction.
    Returns (order of the edges, closed list of points without the repeated end)."""
    left = list(range(1, len(strokes)))
    order, pts = [0], list(strokes[0])
    while left:
        k, back = min(((k, b) for k in left for b in (False, True)), key=lambda o: math.dist(pts[-1], strokes[o[0]][-1 if o[1] else 0]))
        s = strokes[k][::-1] if back else strokes[k]
        if math.dist(pts[-1], s[0]) > 0.05:
            raise ValueError('An outline of the plate is not closed.')
        pts += s[1:]
        order.append(k)
        left.remove(k)
    if math.dist(pts[0], pts[-1]) > 0.05:
        raise ValueError('An outline of the plate is not closed.')
    return order, pts[:-1]


def reverted(poly, outer):
    """Whether Fusion must run a loop against its first edge, to keep the bit (left of its path) out of the plate."""
    return (area(poly) > 0) == outer


def _segs(poly):
    return zip(poly, poly[1:] + poly[:1])


def _dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n)) if n else 0.0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def inside(p, poly):
    hit = False
    for a, b in _segs(poly):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            hit = not hit
    return hit


def box(poly):
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


def roomiest(poly, enough=1e9):
    """Radius of the largest circle that fits in an opening: a grid, then finer grids around its best points. Stops at the
    first circle of radius `enough`: most openings are far wider than the bit, and exact widths are slow."""
    x0, y0, x1, y1 = box(poly)

    def score(p):
        return min(_dist(p, a, b) for a, b in _segs(poly)) if inside(p, poly) else 0.0
    n, sx, sy = 24, (x1 - x0) / 24.0, (y1 - y0) / 24.0
    best = []
    for i, j in sorted(((i, j) for i in range(n) for j in range(n)), key=lambda q: abs(q[0] - 11.5) + abs(q[1] - 11.5)):     # middle first
        x, y = x0 + sx * (i + .5), y0 + sy * (j + .5)
        best.append((score((x, y)), x, y))
        if best[-1][0] >= enough:
            return best[-1][0]
    best = sorted(best, reverse=True)[:4]
    for _ in range(5):
        best = sorted(((score((x + sx * i / 3.0, y + sy * j / 3.0)), x + sx * i / 3.0, y + sy * j / 3.0) for _, x, y in best for i in range(-3, 4) for j in range(-3, 4)),
                      reverse=True)[:4]
        sx, sy = sx / 3, sy / 3
    return best[0][0]


def sort_loop(loop, c, holes_only=False):
    """How to cut one loop: outline, hole4, hole3, narrow (once around clears it), open (cleared out), large (cut around,
    with tabs) or none. Returns (kind, problem or '')."""
    if loop['outer']:
        return 'outline', ''
    d = loop.get('d')
    if d:
        for kind, (lo, hi) in (('hole4', c['holes_4mm']), ('hole3', c['holes_3mm'])):
            if lo <= d <= hi:
                return kind, ''
        if d < c['holes_4mm'][1]:
            return 'none', 'a %.2f mm hole fits neither bit and is not cut' % d
    if holes_only:
        return '', ''
    r = d / 2.0 if d else roomiest(loop['poly'], BIT + 0.01)
    if r < R + 0.02:
        return 'none', 'an opening %.1f mm wide is too narrow for the %g mm bit and is not cut' % (2 * r, BIT)
    if r <= BIT:
        return 'narrow', ''
    x0, y0, x1, y1 = box(loop['poly'])
    return ('large' if min(x1 - x0, y1 - y0) >= c['large_opening'] else 'open'), ''


def best_angle(poly):
    """Turn, in radians, that gives the smallest box around a plate with its long side on Y."""
    best = None
    for a, b in _segs(poly):
        if math.dist(a, b) < 1.0 and len(poly) > 8:         # bits of arcs: a straight edge decides, unless there is none
            continue
        t = -math.atan2(b[1] - a[1], b[0] - a[0])
        x0, y0, x1, y1 = box([turn(p, t) for p in poly])
        k = round((x1 - x0) * (y1 - y0), 3)
        if best is None or k < best[0]:
            best = k, t if y1 - y0 >= x1 - x0 else t + math.pi / 2
    if best is None:
        x0, y0, x1, y1 = box(poly)
        return 0.0 if y1 - y0 >= x1 - x0 else math.pi / 2
    return best[1]


def turn(p, t):
    c, s = math.cos(t), math.sin(t)
    return p[0] * c - p[1] * s, p[0] * s + p[1] * c


# ---- arranging ----

MOST = 40


def arrange(items, w, h, gap):
    """Neat rows from the zero corner. items = [(key, width, height)], long side on Y. A plate turns 90 degrees only if that helps.
    Returns ([dict(key, x, y, w, h, rot)], [keys that do not fit]); x and y count away from zero."""
    if len(items) > MOST:
        raise ValueError('That is %d plates. CNC Plate arranges up to %d at a time.' % (len(items), MOST))
    put, out = [], []
    for key, iw, ih in sorted(items, key=lambda i: (-i[2], -i[1], str(i[0]))):
        best = None
        xs = sorted({0.0} | {a['x'] + a['w'] + gap for a in put})
        ys = sorted({0.0} | {a['y'] + a['h'] + gap for a in put})
        bw, bh = max([a['x'] + a['w'] for a in put] or [0]), max([a['y'] + a['h'] for a in put] or [0])
        same = [a for a in put if a['key'] == key]
        for rot in (False, True):
            pw, ph = (ih, iw) if rot else (iw, ih)
            for x in xs:
                if x + pw > w + 1e-6:
                    break
                for y in ys:
                    if y + ph > h + 1e-6:
                        break
                    if any(x < a['x'] + a['w'] + gap - 1e-6 and a['x'] < x + pw + gap - 1e-6 and y < a['y'] + a['h'] + gap - 1e-6 and a['y'] < y + ph + gap - 1e-6 for a in put):
                        continue
                    cost = max(bw, x + pw) * max(bh, y + ph) + rot * 400 + (x + y) * 0.5
                    if same:                                # copies stay together
                        cost += 160 * min(max(0, x - a['x'] - a['w'], a['x'] - x - pw) + max(0, y - a['y'] - a['h'], a['y'] - y - ph)
                                          + (0 if a['rot'] == rot else 80) + min(abs(x - a['x']), abs(y - a['y'])) for a in same)
                    if best is None or cost < best[0]:
                        best = cost, dict(key=key, x=x, y=y, w=pw, h=ph, rot=rot)
        if best:
            put.append(best[1])
        else:
            out.append(key)
    return put, out


# ---- tabs ----

def tabs(poly, n):
    """n points around a loop: evenly along both long sides, and with six or more one on each short side. Each moves up to
    a tenth of the side to sit on a straight part, away from corners."""
    x0, y0, x1, y1 = box(poly)
    tall = y1 - y0 >= x1 - x0
    pts = poly if tall else [(y, x) for x, y in poly]
    x0, y0, x1, y1 = box(pts)
    flip = [(y, x) for x, y in pts]

    def spot(p, u, far, reach):
        """The outermost point of the loop at height u, on the high or low side."""
        best = None
        for k in range(-5, 6):
            v, hit = u + reach * k / 5.0, None
            for a, b in _segs(p):
                if (a[1] > v) != (b[1] > v):
                    x = a[0] + (v - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
                    if hit is None or (x > hit[0]) == far:
                        hit = x, min(6.0, math.dist((x, v), a), math.dist((x, v), b)), abs(b[0] - a[0]) / math.dist(a, b)
            if hit:
                score = hit[1] - 6 * hit[2] - 0.2 * abs(k)
                if best is None or score > best[0]:
                    best = score, (hit[0], v)
        return best[1]
    short = 1 if n >= 6 else 0
    per = max(1, (n - 2 * short) // 2)
    out = [spot(pts, y0 + (y1 - y0) * (i + 1) / (per + 1.0), far, (y1 - y0) / 10.0) for far in (False, True) for i in range(per)]
    if short:
        out += [spot(flip, (x0 + x1) / 2.0, far, (x1 - x0) / 10.0)[::-1] for far in (False, True)]
    return out if tall else [(y, x) for x, y in out]


# ---- checking a cut file against the plates ----

def _along(a, b, step):
    n = max(1, int(math.ceil(math.dist(a, b) / step)))
    return [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n)]


def _cells(points, size):
    grid = {}
    for p in points:
        grid.setdefault((int(p[0] // size), int(p[1] // size)), []).append(p)
    return grid


def _nearest(grid, size, x, y):
    i, j = int(x // size), int(y // size)
    best, at = 1e18, None
    for a in (i - 1, i, i + 1):
        for b in (j - 1, j, j + 1):
            for q in grid.get((a, b), ()):
                d = (q[0] - x) * (q[0] - x) + (q[1] - y) * (q[1] - y)
                if d < best:
                    best, at = d, q
    return math.sqrt(best), at


def gouged(tap, loops):
    """Loops the bit cuts into: {index: (x, y)}. loops = every loop of every plate, including holes; tap = read_tap()."""
    grid = _cells([p + (k,) for k, lp in enumerate(loops) for a, b in _segs(lp['poly']) for p in _along(a, b, 0.4)], 2.0)
    seen, bad = set(), {}
    for x0, y0, x1, y1, cutting in tap['moves']:
        if not cutting:
            continue
        for x, y in _along((x0, y0), (x1, y1), 0.25) + [(x1, y1)]:
            key = round(x * 10), round(y * 10)
            if key in seen:
                continue
            seen.add(key)
            d, q = _nearest(grid, 2.0, x, y)
            if d < R - 0.12:                                # finer than any toolpath tolerance used
                bad.setdefault(q[2], (x, y))
    for p in tap['plunges']:                                # a path that never comes near an edge can still start in a plate
        for k, lp in enumerate(loops):
            if lp['outer'] and inside(p, lp['poly']) and not any(not o['outer'] and inside(p, o['poly']) for o in loops):
                near = _nearest(grid, 2.0, *p)[1]           # wrong side of an edge: exactly one radius away from it
                bad.setdefault(near[2] if near else k, p)
    return bad


def missed(tap, loops, wanted):
    """Which of the wanted loops (indexes) the bit does not follow all the way. Tabs count as followed."""
    grid = _cells([p for m in tap['moves'] for p in _along(m[:2], m[2:4], 0.4) + [m[2:4]]], 2.5)
    return [k for k in wanted
            if sum(_nearest(grid, 2.5, *p)[0] > R + 0.75 for a, b in _segs(loops[k]['poly']) for p in _along(a, b, 1.0)) > 3]


# ---- words and file names ----

def count(n, word):
    return '%d %s%s' % (n, word, '' if n == 1 else 's')


def contents(loops):
    kinds = [lp['kind'] for lp in loops]
    n = lambda *ks: sum(k in ks for k in kinds)
    return ', '.join(count(k, w) for k, w in ((n('hole4'), 'hole'), (n('hole3'), 'M3 hole'), (n('narrow', 'open', 'large'), 'opening'), (n('outline'), 'outline')) if k)


def clean_name(text):
    """A job name that works as a file name on Mac and Windows."""
    return re.sub(r'\s+', ' ', re.sub(r'[^\w \-.]', ' ', text)).strip(' .')[:60] or 'plates'


def free_names(job, labels, taken):
    """One name per file. If any is taken, the whole set gets the next number, so files of two jobs are never mixed."""
    taken, n = {t.lower() for t in taken}, 1
    while True:
        base = job if n == 1 else '%s (%d)' % (job, n)
        names = ['%s %d %s.tap' % (base, k, label) for k, label in enumerate(labels, 1)]
        if not any(v.lower() in taken for v in names):
            return names
        n += 1


def steps(files, border):
    zero = 'move to %g mm from both the right and back edges of the sheet and zero X and Y there' % border if border else 'zero X and Y at the back right corner of the sheet'
    last = 'Snap or cut the tabs, then file the edges.'
    if files == 1:
        return ['Fit the 3.175 mm bit. Then %s, and run Auto Tool Zero.' % zero, 'Run the file.', last]
    return ['Fit the 4 mm bit. Then %s, and run Auto Tool Zero.' % zero, 'Run file 1.',
            'Fit the 3.175 mm bit and run Auto Tool Zero again. Do not zero X or Y again.', 'Run file 2.', last]
