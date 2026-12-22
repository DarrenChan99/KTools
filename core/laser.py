"""Laser Sheet, the parts that need no Fusion: exact shapes on the sheet and the DXF for LightBurn (design/laser-sheet-spec.md).

Sheet coordinates are mm, x right and y DOWN from the top left corner, as in the panel. part() turns a picked shape y down and
dxf() turns the whole sheet back to y up, with 0, 0 at the lower left, so nothing is mirrored.
A pose is (part index, x, y, degrees): turn about the part's own 0, 0, then move.
"""
import json
import math
import os
import re
from . import fits
from .domain import as_hole, order_loop
from .geom import TAU, arc_from_3pts, dist, poly_area, poly_bbox

CURVE = 0.02                 # how far a line may stray from the curve it stands for
SLACK = 0.1                  # the panel packs simplified outlines, each up to 0.05 mm off
SHEET, GAP = (501.65, 279.4), 2.0        # 19.75 x 11 in


# ---- shapes

def _map(edge, fn):
    if edge[0] == 'C':
        return ('C', fn(edge[1]), edge[2])
    if edge[0] == 'P':
        return ('P', [fn(p) for p in edge[1]])
    return (edge[0],) + tuple(fn(p) for p in edge[1:])


def _ends(edge):
    return (edge[1][0], edge[1][-1]) if edge[0] == 'P' else (edge[1], edge[-1])


def _points(edge, tol):
    """An edge as points, both ends included, no further than tol from the curve."""
    if edge[0] == 'P':
        return list(edge[1])
    if edge[0] == 'L':
        return [edge[1], edge[2]]
    if edge[0] == 'C':
        cx, cy, r, a0, sweep = edge[1][0], edge[1][1], edge[2], 0.0, TAU
    else:
        arc = arc_from_3pts(*edge[1:])
        if arc is None:
            return [edge[1], edge[3]]
        cx, cy, r, a0, sweep = arc
    n = max(3, int(math.ceil(sweep / (2 * math.acos(max(0.0, 1 - tol / r))))))
    pts = [(cx + r * math.cos(a0 + sweep * i / n), cy + r * math.sin(a0 + sweep * i / n)) for i in range(n + 1)]
    if edge[0] == 'A' and dist(pts[0], edge[1]) > dist(pts[-1], edge[1]):
        pts.reverse()
    return pts


def polygon(loop, tol=CURVE):
    """A closed loop as corner points, without repeating the first."""
    out = []
    for e in loop:
        for p in _points(e, tol):
            if not out or dist(out[-1], p) > 1e-6:
                out.append(p)
    while len(out) > 1 and dist(out[0], out[-1]) < 1e-6:
        out.pop()
    return out


def outline(prt):
    """Simplified polygons for the panel to draw and pack."""
    return [polygon(lp, 0.05) for lp in prt['loops']]


def straighten(loops):
    """Turn a shape drawn at an angle so its box is smallest: packing only turns parts by 90 degrees."""
    angles = {0.0}
    for e in loops[0]:
        if e[0] == 'L' and dist(e[1], e[2]) > 1:
            angles.add(round(math.atan2(e[2][1] - e[1][1], e[2][0] - e[1][0]) % (math.pi / 2), 6))
    pts, best = polygon(loops[0]), None
    for a in sorted(angles):
        c, s = math.cos(a), math.sin(a)
        x0, y0, x1, y1 = poly_bbox([(x * c + y * s, y * c - x * s) for x, y in pts])
        if best is None or (x1 - x0) * (y1 - y0) < best[0] * 0.999:
            best = ((x1 - x0) * (y1 - y0), a, c, s)
    _, a, c, s = best
    return [[_map(e, lambda p: (p[0] * c + p[1] * s, p[1] * c - p[0] * s)) for e in lp] for lp in loops] if a else loops


def same_sides(front, back):
    """Whether two opposite faces, read in one frame, have the same outline and openings. A pocket, countersink or step differs."""
    def close(a, b):
        p, q = polygon(a), polygon(b)
        return (all(abs(u - v) <= 0.05 for u, v in zip(poly_bbox(p), poly_bbox(q)))
                and abs(abs(poly_area(p)) - abs(poly_area(q))) <= 0.01 * abs(poly_area(q)))
    left = list(back[1:])
    if len(front) != len(back) or not close(front[0], back[0]):
        return False
    for loop in front[1:]:
        same = next((b for b in left if close(loop, b)), None)
        if same is None:
            return False
        left.remove(same)
    return True


def part(name, loops, thick=None):
    """A picked shape, drawn y up, as a part: outline first, closed loops, y down, corner at 0, 0."""
    done = []
    for loop in loops:
        circle = as_hole(loop)
        if circle:
            loop = [('C', circle[:2], circle[2])]
        else:
            loop = order_loop(loop)
            if not loop or any(dist(_ends(a)[1], _ends(b)[0]) > 0.01 for a, b in zip(loop, loop[1:] + loop[:1])):
                raise ValueError('%s: an outline is not closed. Close the gap in it, then pick it again.' % name)
        done.append([_map(e, lambda p: (p[0], -p[1])) for e in loop])
    if not done:
        raise ValueError('%s has no outline.' % name)
    x0, y0 = poly_bbox(polygon(done[0]))[:2]
    return dict(name=name, thick=thick, loops=[[_map(e, lambda p: (p[0] - x0, p[1] - y0)) for e in lp] for lp in done])


def place(prt, pose):
    """The part's exact loops on the sheet."""
    _, x, y, deg = pose
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [[_map(e, lambda p: (p[0] * c - p[1] * s + x, p[0] * s + p[1] * c + y)) for e in lp] for lp in prt['loops']]


def inside(poly, p):
    """Counted by turns, so an area drawn round twice in one stroke is still filled, as the panel shows it."""
    turns, (px, py) = 0, p
    bx, by = poly[-1]
    for ax, ay in poly:
        if (ay > py) != (by > py) and px < (bx - ax) * (py - ay) / (by - ay) + ax:
            turns += 1 if ay > by else -1
        bx, by = ax, ay
    return turns != 0


def _depths(polys):
    """How many of the others contain each shape. They never touch, so one point is enough."""
    boxes, out, near = [poly_bbox(p) for p in polys], [0] * len(polys), []
    for i in sorted(range(len(polys)), key=lambda k: boxes[k][0]):          # left to right, so only shapes this far right are compared
        a = boxes[i]
        near = [j for j in near if boxes[j][2] > a[0]]
        out[i] = sum(1 for j in near if boxes[j][1] < a[1] and a[3] < boxes[j][3] and a[2] < boxes[j][2] and inside(polys[j], polys[i][0]))
        near.append(i)
    return out


# ---- the file

def _bulge(edge):
    arc = arc_from_3pts(*edge[1:])
    if arc is None:
        return 0.0
    (ax, ay), (bx, by), (cx, cy) = edge[1:]
    return math.copysign(math.tan(arc[4] / 4), (bx - ax) * (cy - by) - (by - ay) * (cx - bx))


def _corners(loop):
    """[(point, bulge to the next point)] of a closed loop."""
    out = []
    for e in loop:
        pts = e[1] if e[0] == 'P' else [e[1], e[-1]]
        for a, b in zip(pts, pts[1:]):
            if dist(a, b) > 1e-6:
                out.append((a, _bulge(e) if e[0] == 'A' else 0.0))
    return out


def _entity(loop, layer):
    if loop[0][0] == 'C':
        (x, y), r = loop[0][1:]
        return [(0, 'CIRCLE'), (8, layer), (10, x), (20, y), (30, 0.0), (40, r)]
    out = [(0, 'POLYLINE'), (8, layer), (66, 1), (10, 0.0), (20, 0.0), (30, 0.0), (70, 1)]
    for (x, y), bulge in _corners(loop):
        out += [(0, 'VERTEX'), (8, layer), (10, x), (20, y), (30, 0.0), (42, bulge)]
    return out + [(0, 'SEQEND'), (8, layer)]


def dxf(parts, layout, guide=False):
    """The layout as DXF text: mm, y up, 0, 0 at the sheet's lower left, inner shapes first. guide adds the sheet on its own layer."""
    w, h = layout['sheet']
    loops = [[_map(e, lambda p: (p[0], h - p[1])) for e in lp] for pose in layout['poses'] for lp in place(parts[pose[0]], pose)]
    depth = _depths([polygon(lp) for lp in loops])
    rows = [(0, 'SECTION'), (2, 'HEADER'), (9, '$ACADVER'), (1, 'AC1009'), (9, '$INSUNITS'), (70, 4), (9, '$MEASUREMENT'), (70, 1), (0, 'ENDSEC'),
            (0, 'SECTION'), (2, 'TABLES'), (0, 'TABLE'), (2, 'LAYER'), (70, 2)]
    for name, color in [('CUT', 7)] + ([('SHEET', 1)] if guide else []):
        rows += [(0, 'LAYER'), (2, name), (70, 0), (62, color), (6, 'CONTINUOUS')]
    rows += [(0, 'ENDTAB'), (0, 'ENDSEC'), (0, 'SECTION'), (2, 'ENTITIES')]
    if guide:
        box = [(0.0, 0.0), (w, 0.0), (w, h), (0.0, h)]
        rows += _entity([('L', box[i], box[(i + 1) % 4]) for i in range(4)], 'SHEET')
    for i in sorted(range(len(loops)), key=lambda k: -depth[k]):
        rows += _entity(loops[i], 'CUT')
    rows += [(0, 'ENDSEC'), (0, 'EOF')]
    return ''.join('%3d\r\n%s\r\n' % (c, '%.6f' % v if isinstance(v, float) else v) for c, v in rows)


def read_dxf(text):
    """What dxf() wrote, read from the text alone."""
    lines = text.splitlines()
    rows = [(int(c), v.strip()) for c, v in zip(lines[::2], lines[1::2])]
    out, now, body = dict(units=None, shapes=[]), None, False
    for i, (c, v) in enumerate(rows):
        if (c, v) == (9, '$INSUNITS'):
            out['units'] = int(rows[i + 1][1])
        body = body or (c, v) == (2, 'ENTITIES')
        if not body:
            continue
        if c == 0:
            kind = v
            if v == 'CIRCLE':
                now = dict(layer='', kind=v, c=[0.0, 0.0], r=0.0)
            elif v == 'POLYLINE':
                now = dict(layer='', kind=v, points=[], bulges=[], closed=False)
            elif v == 'VERTEX':
                now['points'].append([0.0, 0.0])
                now['bulges'].append(0.0)
                continue
            else:
                continue
            out['shapes'].append(now)
        elif now is None:
            continue
        elif c == 8:
            now['layer'] = v
        elif kind == 'CIRCLE' and c in (10, 20):
            now['c'][c // 10 - 1] = float(v)
        elif kind == 'CIRCLE' and c == 40:
            now['r'] = float(v)
        elif kind == 'POLYLINE' and c == 70:
            now['closed'] = bool(int(v) & 1)
        elif kind == 'VERTEX' and c in (10, 20):
            now['points'][-1][c // 10 - 1] = float(v)
        elif kind == 'VERTEX' and c == 42:
            now['bulges'][-1] = float(v)
    return out


# ---- the check before saving. It shares no code with the panel's own check.

def _cross(a, b, c, d):
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0


def _near(p, a, b):
    """Squared distance from p to the line a-b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    q = dx * dx + dy * dy
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / q)) if q else 0.0
    return (p[0] - a[0] - t * dx) ** 2 + (p[1] - a[1] - t * dy) ** 2


def _apart(one, two, a, b, gap):
    """'overlap', 'gap' or '' for two shapes, each a list of polygons with openings, with boxes a and b."""
    if a[0] > b[2] + gap or b[0] > a[2] + gap or a[1] > b[3] + gap or b[1] > a[3] + gap:
        return ''

    def edges(polys, box):
        """Only the lines that come near the other shape."""
        out = []
        for poly in polys:
            for p, q in zip(poly, poly[1:] + poly[:1]):
                if (max(p[0], q[0]) >= box[0] - gap and min(p[0], q[0]) <= box[2] + gap
                        and max(p[1], q[1]) >= box[1] - gap and min(p[1], q[1]) <= box[3] + gap):
                    out.append((p, q))
        return out
    close, g2, far = False, gap * gap, edges(two, a)
    for p, q in edges(one, b):
        x0, x1, y0, y1 = min(p[0], q[0]) - gap, max(p[0], q[0]) + gap, min(p[1], q[1]) - gap, max(p[1], q[1]) + gap
        for c, d in far:
            if (c[0] < x0 and d[0] < x0) or (c[0] > x1 and d[0] > x1) or (c[1] < y0 and d[1] < y0) or (c[1] > y1 and d[1] > y1):
                continue
            if _cross(p, q, c, d):
                return 'overlap'
            close = close or min(_near(p, c, d), _near(q, c, d), _near(c, p, q), _near(d, p, q)) < g2

    def on(polys, p):
        return sum(inside(poly, p) for poly in polys) % 2 == 1
    if on(two, one[0][0]) or on(one, two[0][0]):
        return 'overlap'
    return 'gap' if close else ''


def _numbers(*values):
    return all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in values)


def check(parts, layout):
    """Reasons not to cut this layout; empty when it is fine."""
    try:
        (w, h), gap, used, poses = layout['sheet'], layout['gap'], layout['used'], layout['poses']
        good = _numbers(w, h, gap, *[v for u in used for p in u for v in p]) and w > 0 and h > 0 and gap >= 0 and all(
            _numbers(*p) and len(p) == 4 and p[0] == int(p[0]) and 0 <= p[0] < len(parts) for p in poses)
    except (KeyError, TypeError, ValueError):
        good = False
    if not good:
        return ['The layout has a number KTools cannot use. Press Arrange again.']
    if not poses:
        return ['There are no parts on the sheet.']
    need, bad = max(0.01, gap - SLACK), []         # never 0: parts exactly on top of each other touch but do not cross
    items = []
    for pose in poses:
        prt = parts[int(pose[0])]
        polys = [polygon(lp) for lp in place(prt, (int(pose[0]),) + tuple(pose[1:]))]
        items.append((poly_bbox(polys[0]), polys, prt['name']))
    gone = [(poly_bbox(u), [[tuple(p) for p in u]]) for u in used if len(u) > 2]
    items.sort(key=lambda it: it[0][0])
    for i, (box, polys, name) in enumerate(items):
        if box[0] < need or box[1] < need or box[2] > w - need or box[3] > h - need:
            bad.append('%s is off the sheet or too close to its edge.' % name)
        if any(_apart(polys, u, box, b, need) for b, u in gone):
            bad.append('%s is on a used area or too close to one.' % name)
        for other, polys2, name2 in items[i + 1:]:
            if other[0] > box[2] + need:
                break
            how = _apart(polys, polys2, box, other, need)
            if how:
                bad.append(('%s and %s overlap.' if how == 'overlap' else '%s and %s are closer than the gap.') % (name, name2))
    return list(dict.fromkeys(bad))


# ---- saving

def _name(name):
    name = re.sub(r'\.dxf$', '', str(name).strip(), flags=re.I)
    return re.sub(r'\s+', ' ', re.sub(r'[\\/:*?"<>|\x00-\x1f]', ' ', name)).strip(' .')[:100].strip(' .') or 'laser sheet'


def save(parts, layout, name, folder=None, guide=False):
    """Check the layout, write it without replacing anything, and read the file back. Returns its path."""
    bad = check(parts, layout)
    if bad:
        raise ValueError(' '.join(bad[:3]))
    layout = dict(layout, poses=[(int(p[0]),) + tuple(p[1:]) for p in layout['poses']])
    text = dxf(parts, layout, guide)
    folder, base, n = folder or os.path.join(os.path.expanduser('~'), 'Downloads'), _name(name), 1
    while True:
        path = os.path.join(folder, '%s%s.dxf' % (base, ' %d' % n if n > 1 else ''))
        try:
            with open(path, 'x', encoding='ascii', newline='') as f:
                f.write(text)
            break
        except FileExistsError:
            n += 1
    try:
        with open(path, encoding='ascii') as f:
            back = read_dxf(f.read())
        cuts = [s for s in back['shapes'] if s['layer'] == 'CUT']
        want = sum(len(parts[p[0]]['loops']) for p in layout['poses'])
        if back['units'] != 4 or len(cuts) != want or not all(s.get('closed', True) for s in cuts):
            raise ValueError('The saved file does not match the layout, so KTools removed it. Try saving again.')
    except Exception:
        os.remove(path)
        raise
    return path


# ---- the sheet size and gap of last time. Used areas are never stored.

def _settings():
    return os.path.join(fits.user_dir(), 'laser_sheet.json')


def load_settings():
    try:
        with open(_settings(), encoding='utf8') as f:
            d = json.load(f)
        (w, h), gap = d['sheet'], d['gap']
        if _numbers(w, h, gap) and w > 0 and h > 0 and gap >= 0:
            return dict(sheet=[float(w), float(h)], gap=float(gap))
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return dict(sheet=list(SHEET), gap=GAP)


def save_settings(sheet, gap):
    if not _numbers(*list(sheet) + [gap]) or len(sheet) != 2 or min(sheet) <= 0 or gap < 0:
        raise ValueError('The sheet size and gap must be numbers above zero.')
    os.makedirs(fits.user_dir(), exist_ok=True)
    tmp = _settings() + '.tmp'
    with open(tmp, 'w', encoding='utf8') as f:
        json.dump(dict(sheet=[float(v) for v in sheet], gap=float(gap)), f)
    os.replace(tmp, _settings())
