"""Wheel mold planning and building for any wheel body. No Fusion imports.

Wheel reads the wheel from a triangle mesh: axis, centre, size, centre hole and whether it lifts or twists out of a hard
mold. Every mold is open at the top (team decision): no closed halves, pour holes or air holes. build() makes the parts through a small set of solid operations (the `k` argument), so the
same steps run in Fusion (commands/mold_cmd.py) and in the tests (tests/mold_kernel.py).
All sizes in mm. Spec: design/mold-spec.md.
"""
import math
from bisect import bisect

MIN_WALL = 0.8          # printable minimum: base islands stop this far inside the tread
INSERT_WALL = 1.2       # insert material between the centre hole and the shaft bore
FLANGE = 3.0            # material under each screw head
FAIL_FRAC = 0.005       # release: share of sample points allowed to fail (slight squeeze)
MAX_RATE = 6.0          # deg/mm, fastest twist the release check tries
RATE_STEP = 0.1
INSET = 0.3             # release samples sit this far inside the surface: smaller undercuts just squeeze past
TOP_ROOM = 1.5          # a domed wheel is cut off where its top is at least twice this wide, to pour into

TYPES = ('Automatic', 'Two-part (reusable)', 'Peel-off (one use)')
AUTO, TWO, PEEL = TYPES
INSERTS = ('From the centre hole', 'Pick a body', 'None')
SHAFTS = ('goBILDA 8 mm REX', 'REV 5 mm hex', '8 mm round')
LIMITS = dict(skin=(0.8, 5.0, 'Skin'), wall=(1.5, 20.0, 'Ring wall'), base=(1.5, 20.0, 'Base'),
              fit=(0.0, 1.0, 'Fit allowance'), screws=(3, 12, 'Screw count'))


class MoldError(ValueError):
    pass


def check(a):
    """Raise MoldError for the first setting out of range. a: dict with the LIMITS keys."""
    for k, (lo, hi, name) in LIMITS.items():
        if k in a and not lo - 1e-9 <= a[k] <= hi + 1e-9:
            raise MoldError('%s must be %g to %g%s' % (name, lo, hi, '' if k == 'screws' else ' mm'))
    return a


# --- shaft bores ------------------------------------------------------------------------------------------

def shaft_profile(name):
    """(round diameter or None, across flats or None). The bore is where both hold."""
    try:                                  # REX checked against goBILDA's 2106-4008-0400 STEP file
        return {'goBILDA 8 mm REX': (8.0, 7.0), 'REV 5 mm hex': (None, 5.0), '8 mm round': (8.0, None)}[name]
    except KeyError:
        raise MoldError('unknown shaft %r' % name)


def shaft_radius(name, extra=0.0):
    """Largest radius of the bore grown by extra (the fit allowance)."""
    d, af = shaft_profile(name)
    return d / 2 + extra if d else (af / 2 + extra) / math.cos(math.pi / 6)


# --- frame: which way the wheel turns, and about what ------------------------------------------------------

def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a):
    n = math.sqrt(_dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n)


def _across(w):
    """Two directions square to w and to each other."""
    u = _unit(_cross(w, (1.0, 0, 0) if abs(w[0]) < 0.9 else (0, 1.0, 0)))
    return u, _cross(w, u)


def _eigenvectors(m):
    """Eigenvectors of a symmetric 3 x 3 matrix (Jacobi rotations)."""
    a = [list(r) for r in m]
    v = [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]]
    for _ in range(30):
        p, q = max(((0, 1), (0, 2), (1, 2)), key=lambda ij: abs(a[ij[0]][ij[1]]))
        if abs(a[p][q]) < 1e-14:
            break
        t = 0.5 * math.atan2(2 * a[p][q], a[q][q] - a[p][p])
        c, s = math.cos(t), math.sin(t)
        for k in range(3):
            a[k][p], a[k][q] = c * a[k][p] - s * a[k][q], s * a[k][p] + c * a[k][q]
        for k in range(3):
            a[p][k], a[q][k] = c * a[p][k] - s * a[q][k], s * a[p][k] + c * a[q][k]
        for k in range(3):
            v[k][p], v[k][q] = c * v[k][p] - s * v[k][q], s * v[k][p] + c * v[k][q]
    return [_unit(tuple(v[k][i] for k in range(3))) for i in range(3)]


def find_axis(faces):
    """Mold axis, pointing down (out of the largest flat end). faces: [(area, unit normal, centre)] of the triangles.

    A wheel looks the same from every side of its axis, so its surface is spread evenly around it. That holds with or
    without flat faces, for three or more spokes."""
    total = sum(f[0] for f in faces)
    if not total:
        raise MoldError('The wheel has no surface to measure')
    c0 = [sum(a * c[i] for a, _, c in faces) / total for i in range(3)]
    spread = []
    for vecs in (((a, n) for a, n, _ in faces), ((a, [c[i] - c0[i] for i in range(3)]) for a, _, c in faces)):
        m = [[0.0] * 3 for _ in range(3)]
        for a, d in vecs:
            for i in range(3):
                for j in range(3):
                    m[i][j] += a * d[i] * d[j]
        tr = m[0][0] + m[1][1] + m[2][2]
        spread.append([[x / tr for x in r] for r in m])

    def uneven(d):
        u, v = _across(d)
        s = 0.0
        for m in spread:
            q = lambda a, b: sum(a[i] * m[i][j] * b[j] for i in range(3) for j in range(3))
            s += math.sqrt((q(u, u) - q(v, v)) ** 2 + 4 * (q(u, v) ** 2 + q(u, d) ** 2 + q(v, d) ** 2))
        return s

    flats = {}
    for a, n, _ in faces:
        n = tuple(n)
        if n < tuple(-x for x in n):
            n = tuple(-x for x in n)
        e = flats.setdefault(tuple(round(x, 2) + 0.0 for x in n), [0.0, 0.0, 0.0, 0.0])
        e[0] += a
        for i in range(3):
            e[i + 1] += a * n[i]
    flats = sorted(((e[0], _unit(e[1:])) for e in flats.values() if e[0] > 0.01 * total), key=lambda f: -f[0])[:12]
    loose = min((d for m in spread for d in _eigenvectors(m)), key=uneven)
    best = min([uneven(loose)] + [uneven(n) for _, n in flats])
    w = next((n for _, n in flats if uneven(n) <= best + 0.01), loose)     # a real flat face beats a computed direction
    level = {}                      # area of each flat face square to the axis, by side and height
    for a, n, c in faces:
        if abs(_dot(n, w)) > 0.9999:
            key = _dot(n, w) > 0, round(_dot(c, w), 1)
            level[key] = level.get(key, 0.0) + a
    return w if not level or max(level, key=level.get)[0] else tuple(-x for x in w)


def enclosing_circle(pts):
    """Smallest circle around the points: (x, y, r). This is the tread, whatever the spoke count or the bore shape."""
    pts = sorted(set(pts))
    hull = []
    for run in (pts, pts[::-1]):
        part = []
        for p in run:
            while len(part) > 1 and ((part[-1][0] - part[-2][0]) * (p[1] - part[-2][1])
                                     - (part[-1][1] - part[-2][1]) * (p[0] - part[-2][0])) <= 0:
                part.pop()
            part.append(p)
        hull += part[:-1]
    pts = hull[::7] + [p for i, p in enumerate(hull) if i % 7]      # spread out: far fewer restarts below

    def two(a, b):
        return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, math.hypot(a[0] - b[0], a[1] - b[1]) / 2

    def three(a, b, c):
        bx, by, cx, cy = b[0] - a[0], b[1] - a[1], c[0] - a[0], c[1] - a[1]
        d = 2 * (bx * cy - by * cx)
        if abs(d) < 1e-12:
            return max((two(a, b), two(a, c), two(b, c)), key=lambda q: q[2])
        x = (cy * (bx * bx + by * by) - by * (cx * cx + cy * cy)) / d
        y = (bx * (cx * cx + cy * cy) - cx * (bx * bx + by * by)) / d
        return a[0] + x, a[1] + y, math.hypot(x, y)

    out = lambda q, p: math.hypot(p[0] - q[0], p[1] - q[1]) > q[2] + 1e-7
    c = (pts[0][0], pts[0][1], 0.0)
    for i, p in enumerate(pts):
        if out(c, p):
            c = (p[0], p[1], 0.0)
            for j, q in enumerate(pts[:i]):
                if out(c, q):
                    c = two(p, q)
                    for r in pts[:j]:
                        if out(c, r):
                            c = three(p, q, r)
    return c


# --- slices -----------------------------------------------------------------------------------------------

class Cut(object):
    """One slice through the wheel: its outline as line pieces, with a fast inside test."""

    def __init__(self, z, segs, R):
        self.z, self.segs, self.R = z, segs, R
        self.dy = max(0.05, R / 500.0)
        self.rows = {}
        for x0, y0, x1, y1 in segs:
            if y0 > y1:
                x0, y0, x1, y1 = x1, y1, x0, y0
            for i in range(int(math.ceil(y0 / self.dy - 0.5)), int(math.ceil(y1 / self.dy - 0.5))):
                self.rows.setdefault(i, []).append(x0 + ((i + 0.5) * self.dy - y0) * (x1 - x0) / (y1 - y0))
        for r in self.rows.values():
            r.sort()

    def inside(self, x, y):
        r = self.rows.get(int(math.floor(y / self.dy)))
        return bool(r) and bisect(r, x) % 2 == 1

    def distance(self, x, y):
        """To the nearest edge."""
        best = float('inf')
        for x0, y0, x1, y1 in self.segs:
            dx, dy = x1 - x0, y1 - y0
            t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy or 1)))
            best = min(best, (x0 + t * dx - x) ** 2 + (y0 + t * dy - y) ** 2)
        return math.sqrt(best)

    def hole(self, n=360):
        """Distance from the axis to the first edge in n directions, or None if the axis is in material."""
        if self.inside(0.0, 0.0):
            return None
        r = [float('inf')] * n
        for x0, y0, x1, y1 in self.segs:
            a0, da = math.atan2(y0, x0), 0.0
            da = (math.atan2(y1, x1) - a0 + math.pi) % (2 * math.pi) - math.pi
            lo, hi = min(a0, a0 + da) * n / (2 * math.pi), max(a0, a0 + da) * n / (2 * math.pi)
            k = x0 * y1 - x1 * y0
            for i in range(int(math.ceil(lo)), int(math.floor(hi)) + 1):
                t = 2 * math.pi * i / n
                d = math.cos(t) * (y1 - y0) - math.sin(t) * (x1 - x0)
                if abs(d) > 1e-12:
                    r[i % n] = min(r[i % n], abs(k / d))
        return r


def _slice(tris, z):
    segs = []
    for t in tris:
        up = [p for p in t if p[2] > z]
        if not up or len(up) == 3:
            continue
        cut = []
        for p, q in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            if (p[2] > z) != (q[2] > z):
                if p > q:                       # same order from both triangles, so the ends meet exactly
                    p, q = q, p
                s = (z - p[2]) / (q[2] - p[2])
                cut.append((p[0] + s * (q[0] - p[0]), p[1] + s * (q[1] - p[1])))
        segs.append(cut[0] + cut[1])
    return segs


def _heights(H, steps):
    """Where to cut: evenly, and just either side of every flat step, so a thin lip is never missed."""
    zs = [H * (i + 0.5) / 12 for i in range(12)] + [min(0.2, H / 20), H - min(0.2, H / 20)]
    zs += [s + d for s in steps for d in (-0.1, 0.1)]
    out = []
    for z in sorted(z for z in zs if 0.02 < z < H - 0.02):
        if not out or z - out[-1] > 0.05:
            out.append(z)
    return out


# --- centre hole ------------------------------------------------------------------------------------------

def centre_hole(cuts, H, steps):
    """The hole around the axis: dict(r: largest radius, clear: smallest, z0, z1: the heights it spans).

    A hub shorter than the wheel, a counterbore or a set-screw hole is fine: the insert fills the narrow part."""
    rings = [c.hole() for c in cuts]
    if any(r is None for r in rings):
        raise MoldError('No hole runs through the wheel centre. Pick an insert body, or choose None')
    mid = [sorted(r)[len(r) // 2] for r in rings]
    closed = [i for i, r in enumerate(rings) if max(r) < 0.95 * cuts[0].R]
    if not closed:
        raise MoldError('The centre hole is open to the side. Pick an insert body, or choose None')
    ref = min(closed, key=lambda i: max(rings[i]))
    lo = hi = ref
    same = lambda i: mid[i] <= 1.1 * mid[ref]
    while lo > 0 and same(lo - 1):
        lo -= 1
    while hi < len(cuts) - 1 and same(hi + 1):
        hi += 1

    def end(i, j, edge):
        """The step between two cuts, or halfway between them. edge: the wheel's own end."""
        if not 0 <= j < len(cuts):
            return edge
        a, b = sorted((cuts[i].z, cuts[j].z))
        return next((s for s in steps if a <= s <= b), (a + b) / 2)
    return dict(r=max(rings[ref]), clear=min(min(rings[i]) for i in range(lo, hi + 1)),
                z0=end(lo, lo - 1, 0.0), z1=end(hi, hi + 1, H))


def hole_fits(hole, shaft, fit):
    """Raise MoldError if the centre hole leaves less than INSERT_WALL around the shaft bore."""
    need = shaft_radius(shaft, fit) + INSERT_WALL
    if hole['clear'] < need - 1e-9:
        raise MoldError('Centre hole is too small for %s: it needs to clear %.1f mm across' % (shaft, 2 * need))


# --- release ----------------------------------------------------------------------------------------------

def _samples(cuts):
    """(x, y, cut index, wheel?) evenly along every outline: just inside the wheel, and just outside it in the mold."""
    out = []
    for i, c in enumerate(cuts):
        step = max(0.4, sum(math.hypot(s[2] - s[0], s[3] - s[1]) for s in c.segs) / 120)
        left = step / 2
        for x0, y0, x1, y1 in c.segs:
            L = math.hypot(x1 - x0, y1 - y0)
            while left <= L and L:
                x, y = x0 + (x1 - x0) * left / L, y0 + (y1 - y0) * left / L
                two = [(x - s * (y1 - y0) / L, y + s * (x1 - x0) / L) for s in (INSET, -INSET)]
                got = [c.inside(*p) for p in two]
                if got[0] != got[1]:            # neither side: a wall or slot thinner than the inset
                    out += [p + (i, g) for p, g in zip(two, got)]
                left += step
            left -= L
    return out


def _stops(cuts, pts, rate, way, core, reach):
    """For each sample, whether it collides as the wheel leaves.

    A wheel sample must stay in the wheel's shape in every cut it passes; a mold sample must never have been inside the
    wheel in the cuts that pass it. way: 1 up, -1 down. core: radius around the axis that is always free (the cast-in
    insert). reach: beyond this radius nothing holds the wheel (the ring lifts off first)."""
    out = []
    for x, y, i, wheel in pts:
        r2, z, hit = x * x + y * y, cuts[i].z, False
        if core * core < r2 < reach * reach:
            step = way if wheel else -way
            j = i + step
            while 0 <= j < len(cuts):
                t = math.radians(rate * (cuts[j].z - z))
                c, s = math.cos(t), math.sin(t)
                if cuts[j].inside(x * c - y * s, x * s + y * c) != wheel:
                    hit = True
                    break
                j += step
        out.append(hit)
    return out


def _rates():
    n = int(round(MAX_RATE / RATE_STEP))
    return [s * RATE_STEP * k for k in range(1, n + 1) for s in (1, -1)]


def _fine(rate):
    return [rate + 0.01 * k for k in range(-10, 11)]


def release(cuts, core=0.0, way=1):
    """How the wheel leaves the base of a two-part mold: dict(kind='straight'|'twist'|'locked', rate deg/mm).

    way: 1 as it sits, -1 as if it were turned over."""
    pts = _samples(cuts)
    reach = cuts[0].R - MIN_WALL

    def fail(rate, some):
        return sum(_stops(cuts, some, rate, way, core, reach)) / float(len(some) or 1)
    if fail(0.0, pts) <= FAIL_FRAC:
        return dict(kind='straight', rate=0.0)
    rate = min(_rates(), key=lambda r: fail(r, pts[::4]))
    rate = min(_fine(rate), key=lambda r: fail(r, pts))
    return dict(kind='twist', rate=rate) if fail(rate, pts) <= FAIL_FRAC else dict(kind='locked', rate=0.0)


# --- measuring --------------------------------------------------------------------------------------------

class Wheel(object):
    """A measured wheel. Its own frame: z up out of the pour side, 0 at the bottom, the axis at x = y = 0."""

    def __init__(self, nodes, tris, flip=False):
        faces = []
        for a, b, c in tris:
            a, b, c = nodes[a], nodes[b], nodes[c]
            n = _cross((b[0] - a[0], b[1] - a[1], b[2] - a[2]), (c[0] - a[0], c[1] - a[1], c[2] - a[2]))
            L = math.sqrt(_dot(n, n))
            if L > 1e-12:
                faces.append((L / 2, (n[0] / L, n[1] / L, n[2] / L),
                              ((a[0] + b[0] + c[0]) / 3, (a[1] + b[1] + c[1]) / 3, (a[2] + b[2] + c[2]) / 3)))
        down = find_axis(faces)
        self.w = w = down if flip else tuple(-x for x in down)
        self.u, self.v = u, v = _across(w)
        flat = [(_dot(p, u), _dot(p, v), _dot(p, w)) for p in nodes]
        cx, cy, self.R = enclosing_circle([(round(x, 4), round(y, 4)) for x, y, _ in flat])
        z0 = min(p[2] for p in flat)
        self.H = max(p[2] for p in flat) - z0
        self.o = tuple(cx * u[i] + cy * v[i] + z0 * w[i] for i in range(3))
        pts = [(x - cx, y - cy, z - z0) for x, y, z in flat]
        self.steps = self._steps(faces, z0)
        solid = [(pts[a], pts[b], pts[c]) for a, b, c in tris]
        self.cuts = [Cut(z, _slice(solid, z), self.R) for z in _heights(self.H, self.steps)]
        try:
            self.hole = centre_hole(self.cuts, self.H, self.steps)
        except MoldError as e:
            self.hole = e
        # the ring is a plain tube, so a tread that is not solid all the way up gets a skin to trim
        r = self.R - MIN_WALL / 2
        rim = [(r * math.cos(math.pi * i / 60), r * math.sin(math.pi * i / 60)) for i in range(120)]
        self.solid_tread = all(c.inside(x, y) for c in self.cuts for x, y in rim)
        # where a peel-off mold opens: the flat top, or for a domed one the highest cut wide enough to pour into
        flat_top = sum(a for a, n, c in faces if _dot(n, w) > 0.9999 and _dot(c, w) - z0 > self.H - 0.02) > 1.0
        self.top = self.H if flat_top else self._open_at()
        self._release = {}

    def _open_at(self):
        g = self.R / 30
        for c in reversed(self.cuts):
            if any(c.inside(i * g, j * g) and c.distance(i * g, j * g) >= TOP_ROOM for i in range(-30, 31) for j in range(-30, 31)):
                return c.z
        return self.cuts[-1].z

    def _steps(self, faces, z0):
        """Heights of the flat faces square to the axis, not counting the ends."""
        area = {}
        for a, n, c in faces:
            if abs(_dot(n, self.w)) > 0.9999:
                z = round(_dot(c, self.w) - z0, 2)
                area[z] = area.get(z, 0.0) + a
        big = sorted((z for z in area if 0.3 < z < self.H - 0.3 and area[z] > 1.0), key=lambda z: -area[z])[:12]
        return sorted(big)

    def model(self, x, y, z):
        return tuple(self.o[i] + x * self.u[i] + y * self.v[i] + z * self.w[i] for i in range(3))

    def local(self, p):
        d = [p[i] - self.o[i] for i in range(3)]
        return _dot(d, self.u), _dot(d, self.v), _dot(d, self.w)

    def release(self, core=0.0, way=1):
        """Verdict for a two-part mold, worked out once. core: radius of the cast-in insert."""
        key = round(core, 3), way
        if key not in self._release:
            self._release[key] = release(self.cuts, core, way)
        return self._release[key]


def choose(w, kind, core=0.0):
    """(mold type, release verdict). Automatic takes the reusable mold if the wheel comes out of it."""
    if kind != PEEL:
        rel = w.release(core)
        if rel['kind'] != 'locked':
            return TWO, rel
        if kind == TWO:
            raise MoldError('This wheel locks in a hard mold: %s' % (
                'turn on Flip pour side' if w.release(core, -1)['kind'] != 'locked' else 'use Peel-off'))
    return PEEL, dict(kind='locked', rate=0.0)


# --- layout -----------------------------------------------------------------------------------------------

def screw(stock, base, dia):
    """Longest stock length through the flange that threads at least one diameter into the base."""
    fits = [L for L in stock if L <= FLANGE + base - 0.5 + 1e-9 and L - FLANGE >= dia - 1e-9]
    if not fits:
        need = min(L for L in stock if L - FLANGE >= dia) - FLANGE + 0.5
        raise MoldError('Base %g mm is too thin for M%g screws: needs at least %g mm' % (base, dia, need))
    return max(fits)


def layout(R, a, hw):
    """Outside and screws of a two-piece mold. a: wall, base, screws, size (e.g. 'M4'). hw: config/hardware.json dict."""
    check(a)
    if R <= MIN_WALL + INSERT_WALL:
        raise MoldError('The wheel is too small to mold (radius %.1f mm)' % R)
    size = a['size']
    if size not in hw.get('screws', {}):
        raise MoldError('No %s screw lengths in config/hardware.json' % size)
    f = hw['fasteners'][size]
    head = f['head']['dia']
    out = R + a['wall']
    pitch = out + head / 2 + 1.0
    n = int(a['screws'])
    if 2 * pitch * math.sin(math.pi / n) < head + 4.5:
        raise MoldError('%d screws do not fit around this wheel: use fewer' % n)
    return dict(out=out, pitch=pitch, tab=head + 4.0, angles=[45.0 + 360.0 / n * i for i in range(n)],
                clear=f['clearance']['print'], tap=f['tap']['print'], length=screw(hw['screws'][size], a['base'], float(size[1:])))


def plan(w, a, hw, insert=None):
    """Check the settings against a measured wheel and settle every choice. insert: a picked insert body measured as
    dict(r, z0, z1) in the wheel's frame."""
    check(a)
    hole = None
    if a['insert'] == INSERTS[0]:
        if isinstance(w.hole, MoldError):
            raise w.hole
        hole_fits(w.hole, a['shaft'], a['fit'])
        hole = w.hole
    elif a['insert'] == INSERTS[1]:
        if insert is None:
            raise MoldError('Pick the insert body, or choose another Insert')
        hole = insert
        if hole['r'] < shaft_radius(a['shaft'], a['fit']):
            raise MoldError('The insert body is too small for %s' % a['shaft'])
        if hole['z1'] <= 0 or hole['z0'] >= w.H:
            raise MoldError('The insert body is not inside the wheel')
    kind, rel = choose(w, a['type'], hole['r'] if hole else 0.0)
    lay = None if kind == PEEL else layout(w.R, a, hw)
    return dict(kind=kind, rel=rel, lay=lay, hole=hole, a=a, text=summary(w, kind, rel, lay, a, hole['r'] if hole else 0.0))


def summary(w, kind, rel, lay, a, core=0.0):
    """Info line for the dialog."""
    parts = ['<b>\u00d8%.1f \u00d7 %.1f mm wheel</b>' % (2 * w.R, w.H)]
    if kind == PEEL:
        parts.append('peel-off mold, breaks when the wheel comes out')
        if w.top < w.H - 0.05:
            parts.append('domed top cast flat, %.1f mm lower' % (w.H - w.top))
        if a['type'] == AUTO and w.release(core, -1)['kind'] != 'locked':
            parts.append('turn on Flip pour side for a reusable mold')
    else:
        parts.append('two-part mold: base + ring, %d \u00d7 %s \u00d7 %g' % (len(lay['angles']), a['size'], lay['length']))
        parts.append('lifts straight out' if rel['kind'] == 'straight' else 'twists out at %.2g\u00b0/mm' % abs(rel['rate']))
        if not w.solid_tread:
            parts.append('trim the %g mm skin around the tread' % MIN_WALL)
    if a['insert'] != INSERTS[2] and rel['kind'] == 'twist':
        parts.append('round centre post')
    return ' \u00b7 '.join(parts)


# --- building ---------------------------------------------------------------------------------------------

def build(k, w, p, wheel, insert=None):
    """Mold parts in the wheel's own frame.

    k: solid operations cyl(r, z0, z1, x, y), box(cx, cy, z0, z1, length, width, angle), add/cut/common(a, b) -> a,
    copy(a) and at_axis(a, z) (the piece of a that holds the axis). wheel, insert: solids in the wheel's frame.
    Returns dict(parts=[(name, solid)], and for a peel-off mold: cavity to shell outward, open: the part
    of a domed top to cut off or None, post to join or None)."""
    a, lay, hole, H, R = p['a'], p['lay'], p['hole'], w.H, w.R
    kind, twist = p['kind'], p['rel']['kind'] == 'twist'

    def shaft(extra, z0, z1, round_=False):
        d, af = shaft_profile(a['shaft'])
        if round_:                                  # a wheel that turns on its way out needs a post it can turn on
            return k.cyl(min(x for x in (d, af) if x) / 2 + extra, z0, z1)
        if not af:
            return k.cyl(d / 2 + extra, z0, z1)
        s = k.box(0, 0, z0, z1, 4 * af, af + 2 * extra, 0)
        for ang in (60, 120):
            s = k.common(s, k.box(0, 0, z0, z1, 4 * af, af + 2 * extra, ang))
        return k.common(s, k.cyl(d / 2 + extra, z0, z1)) if d else s

    parts = []
    cavity = k.copy(wheel)
    if hole:
        z0, z1 = hole['z0'], hole['z1']
        if insert is None:
            plug = k.at_axis(k.cut(k.cyl(hole['r'] + 0.05, z0, z1), wheel), (z0 + z1) / 2)
            insert = k.cut(k.copy(plug), shaft(a['fit'], z0 - 1, z1 + 1))
        else:                                       # the cavity has no bore: the post goes there
            plug = k.add(k.copy(insert), k.cyl(min(hole['r'], shaft_radius(a['shaft'], a['fit']) + INSERT_WALL / 2), z0, z1))
        cavity = k.add(cavity, plug)
        parts.append(('Insert', insert))

    if kind == PEEL:
        post = None
        if hole:                                    # keep the way in for the insert open
            cavity = k.add(cavity, k.cyl(hole['r'] + 0.05, hole['z0'], H))
            post = shaft(0.0, hole['z0'] - a['skin'], max(H, hole['z1']), twist)
        lid = k.cyl(R + a['skin'] + 1, w.top, H + a['skin'] + 1) if w.top < H else None
        return dict(parts=parts, cavity=cavity, open=lid, post=post)

    def tabs(body, z0, z1):
        for t in lay['angles']:
            L = lay['pitch'] - lay['out'] + lay['tab'] / 2 + 1
            m = lay['out'] - 1 + L / 2
            body = k.add(body, k.box(m * math.cos(math.radians(t)), m * math.sin(math.radians(t)), z0, z1, L, lay['tab'], t))
        return body

    def drill(body, dia, z0, z1):
        for t in lay['angles']:
            body = k.cut(body, k.cyl(dia / 2, z0, z1, lay['pitch'] * math.cos(math.radians(t)), lay['pitch'] * math.sin(math.radians(t))))
        return body

    base = a['base']
    low = tabs(k.cyl(lay['out'], -base, 0), -base, 0)
    low = k.add(low, k.cyl(R - MIN_WALL, -0.5, H - 0.05))       # just short, so no film is left on the wheel's top
    low = drill(k.cut(low, cavity), lay['tap'], -base - 1, 1)
    if hole:
        low = k.add(low, shaft(0.0, hole['z0'] - 0.5, hole['z1'], twist))
    up = k.cut(tabs(k.cyl(lay['out'], 0, H), 0, min(FLANGE, H)), k.cyl(R, -1, H + 1))
    return dict(parts=parts + [('Mold base', low), ('Mold ring', drill(up, lay['clear'], -1, H + 1))])
