"""Smooth: which corners of a solid to round, and how much. Millimetres, no Fusion.

A corner is one edge between two faces, described by the caller as a dict:
    pts      points along the edge, in order
    at       [(p, n1, n2)] at a few places: the point and the outward normals of both faces there
    inside   True where the material wraps around the air (a fillet adds material)
    faces    keys of the two faces; ends: keys of the faces the edge runs into at its ends
    hole     True for the rim or seat of a hole, which is never touched
Faces are {key: dict(flat, runs=[the points of each edge], holes=[(centre, radius)])}. `through(p, d)` gives the material from p along d.
"""
import math

LEVELS = {'Default': 0.20, 'Reinforced': 0.25, 'Competition': 0.30}
PLATE, PRINT = 'Plate', '3D print'
MADE = [PLATE, PRINT]
OUTSIDE = {PLATE: 3.0, PRINT: 1.0}
LARGEST = 6.0
SMALLEST = 0.5
STEP = 0.5
STRONG, LAYERS = 2.5, 2.0       # how much harder these corners work
NEAR = 25.0                     # mm from a strong spot that still counts
FLAT_TURN = 20.0                # degrees: anything straighter is not a corner
SIDE, WALL, EDGE = 0.40, 0.50, 0.25
HEAD = 0.9                      # a screw head reaches about this many hole radii past the hole
NARROW = 0.2                    # curved edges are read as short lines, which lie up to 0.05 mm inside the real curve
RIM = 2.0                       # material kept between a rounded outside corner and a hole
TEETH = 16                      # this many equal corners around one centre are gear teeth
BORE = 15.0                     # an opening with equal corners this close to its centre holds a shaft

SHORT, HOLE, OTHER = 'not enough room', 'too close to a hole', 'another part sits there'
KEPT, TOOTH, SHAFT, REFUSED = 'kept square by you', 'gear teeth', 'shaft hole', 'Fusion could not build them'


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def along(p, d, s):
    return (p[0] + d[0] * s, p[1] + d[1] * s, p[2] + d[2] * s)


def unit(a):
    n = math.sqrt(dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-12 else (0.0, 0.0, 0.0)


def dist(a, b):
    return math.sqrt(dot(sub(a, b), sub(a, b)))


def to_line(p, pts):
    """Distance from p to a run of points."""
    best = min(dist(p, q) for q in pts)
    for a, b in zip(pts, pts[1:]):
        ab = sub(b, a)
        k = dot(ab, ab)
        if k > 1e-12:
            best = min(best, dist(p, along(a, ab, max(0.0, min(1.0, dot(sub(p, a), ab) / k)))))
    return best


def length(pts):
    return sum(dist(a, b) for a, b in zip(pts, pts[1:]))


def turn(n1, n2):
    """How far the surface turns at the corner, in radians. 0 is smooth."""
    return math.acos(max(-1.0, min(1.0, dot(n1, n2))))


def spare(t):
    """Area between a corner that turns by t and its fillet, for radius 1."""
    return math.tan(t / 2) - t / 2


SQUARE = spare(math.pi / 2)


def ideal(level, width, t, load=1.0):
    """The radius where more fillet stops paying for its weight."""
    load *= min(1.0, t / (math.pi / 2))
    return LEVELS[level] * width * (load * SQUARE / spare(t)) ** 0.4


def walls(n1, n2, inside):
    """Directions along both faces, away from the corner."""
    out = []
    for n, m in ((n1, n2), (n2, n1)):
        d = unit(sub(m, tuple(c * dot(m, n) for c in n)))          # the other face's normal, laid flat on this face
        out.append(d if inside else tuple(-c for c in d))
    return out


def _run(face, p, d, n):
    """How far the face goes on from p along d."""
    if not face['flat']:
        return max([dot(sub(q, p), d) for run in face['runs'] for q in run] + [0.0])
    side = cross(n, d)
    best = None
    for run in face['runs']:
        for a, b in zip(run, run[1:]):
            u, v = dot(sub(a, p), side), dot(sub(b, p), side)
            if (u > 0) == (v > 0):
                continue
            s = dot(sub(a, p), d) + (dot(sub(b, p), d) - dot(sub(a, p), d)) * u / (u - v)
            if s > NARROW and (best is None or s < best):
                best = s
    return best or 0.0


def chains(corners):
    """Groups of edges that run smoothly into each other: Fusion rounds those together, so they share one radius."""
    parent = list(range(len(corners)))

    def top(i):
        while parent[i] != i:
            i = parent[i]
        return i
    ends = {}
    for i, c in enumerate(corners):
        p = c['pts']
        if len(p) < 2 or dist(p[0], p[-1]) < 1e-4:
            continue
        for q, r in ((p[0], p[1]), (p[-1], p[-2])):
            ends.setdefault(tuple(int(round(x * 100)) for x in q), []).append((i, unit(sub(r, q))))
    for group in ends.values():
        for k, (i, a) in enumerate(group):
            for j, b in group[k + 1:]:
                if dot(a, b) < -0.985 and set(corners[i]['faces']) & set(corners[j]['faces']):
                    parent[top(i)] = top(j)
    out = {}
    for i in range(len(corners)):
        out.setdefault(top(i), []).append(i)
    return list(out.values())


def _teeth(corners, use):
    """Corners that repeat around one centre at least TEETH times."""
    alike = {}
    for i in use:
        c = corners[i]
        p, n1, n2 = c['at'][len(c['at']) // 2]
        key = (c['inside'], round(length(c['pts']), 1), round(turn(n1, n2), 1))
        alike.setdefault(key, []).append((i, p))
    out = set()
    for group in alike.values():
        if len(group) < TEETH:
            continue
        m = tuple(sum(p[k] for _, p in group) / len(group) for k in range(3))
        far = [dist(p, m) for _, p in group]
        if max(far) - min(far) < 0.02 * max(far):
            out |= {i for i, _ in group}
    return out


def _bores(corners, use):
    """Faces of hex, square and REX shaft holes: a closed ring of parallel inside corners, all equally far from the middle."""
    parallel = {}
    for i in use:
        c = corners[i]
        if c['inside'] and len(c['pts']) > 1:
            d = unit(sub(c['pts'][-1], c['pts'][0]))
            if d < (0, 0, 0):
                d = tuple(-x for x in d)
            parallel.setdefault(tuple(round(abs(x), 2) for x in d), []).append(i)
    out = set()
    for group in parallel.values():
        left = set(group)
        while left:
            ring, faces, grew = set(), set(), {left.pop()}
            while grew:
                ring |= grew
                faces |= {f for i in grew for f in corners[i]['faces']}
                grew = {i for i in left if faces & set(corners[i]['faces'])}
                left -= grew
            if len(ring) < 4 or len(ring) != len(faces):
                continue
            at = [corners[i]['at'][len(corners[i]['at']) // 2][0] for i in ring]
            m = tuple(sum(p[k] for p in at) / len(at) for k in range(3))
            far = [dist(p, m) for p in at]
            sides = sorted(dist(p, q) for k, p in enumerate(at) for q in at[k + 1:])
            if len(at) == 4 and sides[3] > 1.05 * sides[0]:      # a rectangle is a slot or a window, not a shaft hole
                continue
            if max(far) <= BORE and max(far) - min(far) < 0.02 * max(far):
                out |= faces
    return out


def _snap(r, cap):
    """The nearest STEP that is not over the cap."""
    return STEP * min(math.floor(r / STEP + 0.5), math.floor(cap / STEP + 1e-9))


def plan(corners, faces, through, made=PLATE, level='Default', up=(0.0, 0.0, 1.0), bed=None, floor=0.0, largest=LARGEST,
         outside=None, strong=(), strong_faces=(), sharp=(), occupied=None):
    """([(indexes, radius, cap, inside)] to round, {reason: count} left sharp).

    up: away from the plate face or the print bed; bed: height of the bed along it. floor: smallest inside radius the
    cutter can make. outside: radius for outside corners, 0 for none, None for the usual. strong: points."""
    outside = OUTSIDE[made] if outside is None else outside
    use = []
    for i, c in enumerate(corners):
        p, n1, n2 = c['at'][len(c['at']) // 2]
        if made == PLATE and abs(dot(unit(sub(c['pts'][-1], c['pts'][0])), up)) < 0.98:
            continue
        if turn(n1, n2) >= math.radians(FLAT_TURN):
            use.append(i)
    teeth, bores = _teeth(corners, use), _bores(corners, use)
    use = set(use)
    todo, left = [], {}

    def leave(why):
        left[why] = left.get(why, 0) + 1

    for chain in chains(corners):
        chain = [i for i in chain if i in use]
        if not chain or any(corners[i]['hole'] for i in chain):
            continue
        if any(i in sharp for i in chain):
            leave(KEPT)
            continue
        if any(bores & set(corners[i]['faces']) for i in chain):
            if corners[chain[0]]['inside']:          # its rims stay sharp too, without counting them
                leave(SHAFT)
            continue
        if any(i in teeth for i in chain):
            leave(TOOTH)
            continue
        sizes = [_size(corners[i], faces, through, made, level, up, bed, floor, largest, outside, strong, strong_faces, occupied) for i in chain]
        if any(s is None for s in sizes):            # an edge that is meant to stay as it is
            continue
        why = next((s for s in sizes if isinstance(s, str)), None)
        if why:
            leave(why)
            continue
        cap = min(s[1] for s in sizes)
        todo.append((chain, min(s[0] for s in sizes), cap, corners[chain[0]]['inside']))
    return todo, left


def _size(c, faces, through, made, level, up, bed, floor, largest, outside, strong, strong_faces, occupied):
    p, n1, n2 = c['at'][len(c['at']) // 2]
    t = turn(n1, n2)
    if t > math.radians(170):
        return SHORT
    reach = math.tan(t / 2)                          # a fillet of radius 1 uses this much of each side
    f1, f2 = (faces[k] for k in c['faces'])
    if not c['inside']:
        if not outside:
            return None
        if made == PRINT and (min(dot(n1, up), dot(n2, up)) < -0.7 or bed is not None and max(abs(dot(q, up) - bed) for q in c['pts']) < 0.05):
            return None
    runs, holes = [], []
    for q, a, b in c['at']:
        for f, n, d in zip((f1, f2), (a, b), walls(a, b, c['inside'])):
            runs.append(_run(f, q, d, n))
    side = min(runs)
    if not c['inside']:
        cap = min(outside, EDGE * side / max(reach, 1e-6))
        tip = 1 / math.cos(t / 2) - 1                # how deep rounding cuts in at the corner, for radius 1
        for k in c['ends']:
            for m, hr in faces[k]['holes']:
                holes.append(to_line(m, c['pts']) - hr)
        near = min(holes) if holes else None
        if near is not None and cap * tip > near - RIM:
            cap = max(0.0, (near - RIM) / tip)
            if cap < SMALLEST:
                return HOLE
        r = _snap(cap, cap)
        return (r, cap) if r >= SMALLEST else SHORT
    cap = SIDE * side / reach
    for f in (f1, f2):
        for m, hr in f['holes']:
            holes.append((to_line(m, c['pts']) - (1 + HEAD) * hr) / reach)
    air = unit(tuple(a + b for a, b in zip(n1, n2)))
    d1, d2 = walls(n1, n2, True)
    off = min(1.0, side / 2)
    behind = [through(p, tuple(-x for x in air)), through(along(p, d1, off), tuple(-x for x in n1)), through(along(p, d2, off), tuple(-x for x in n2))]
    width = min(behind)
    cap = min(cap, WALL * width if made == PRINT else max(WALL * width, floor))
    why = SHORT
    if holes and min(holes) < cap:
        cap, why = max(0.0, min(holes)), HOLE
    cap = min(cap, max(largest, floor))
    load = 1.0
    if any(to_line(s, c['pts']) <= NEAR for s in strong) or any(k in strong_faces for k in c['faces']):
        load *= STRONG
    if made == PRINT and max(dot(n1, up), dot(n2, up)) > 0.7 and min(abs(dot(n1, up)), abs(dot(n2, up))) < 0.3:
        load *= LAYERS
    r = _snap(ideal(level, width, t, load), cap)
    if r < floor:                                    # an odd size is better than a corner the cutter cannot make
        r = math.ceil(floor / STEP - 1e-9) * STEP
        r = r if r <= cap + 1e-9 else floor if floor <= cap + 1e-9 else 0.0
    if r < SMALLEST:
        return why
    if occupied and occupied(along(p, air, r * (1 / math.cos(t / 2) - 1) / 2)):
        return OTHER
    return r, cap


def refit(r, cap, tightest, need):
    """A G2 fillet of radius r came out with this tightest curve; the cutter needs `need`. -> (radius, still G2)."""
    if tightest >= need - 1e-6:
        return r, True
    want = math.ceil(r * need / tightest / STEP - 1e-6) * STEP
    if want <= cap + 1e-9:
        return want, True
    return max(r, need), False


def workable(items, attempt, tries=30):
    """The items `attempt(items)` can build together. Halves the list to find the ones it cannot."""
    left = [tries]

    def ok(some):
        left[0] -= 1
        return left[0] >= 0 and bool(attempt(some))

    def good(some):
        if ok(some):
            return some
        if len(some) == 1 or left[0] <= 0:
            return []
        k = len(some) // 2
        a, b = good(some[:k]), good(some[k:])
        if not a or not b or ok(a + b):
            return a + b
        for x in b:                                  # each half works, but not together: add one at a time
            if ok(a + [x]):
                a = a + [x]
        return a
    return good(list(items)) if items else []


def summary(todo, left, grams=None):
    """The result line. todo: anything whose second item is the radius."""
    n = len(todo)
    if n:
        lo, hi = min(x[1] for x in todo), max(x[1] for x in todo)
        text = '<b>%d corner%s, %s mm</b>' % (n, '' if n == 1 else 's', '%g' % round(lo, 2) if hi - lo < 1e-6 else '%g to %g' % (round(lo, 2), round(hi, 2)))
        if grams is not None:
            text += ' · about %+.1f g' % grams if abs(grams) >= 0.05 else ' · weight stays the same'
    else:
        text = '<b>Nothing to round</b>'
    for why, k in sorted(left.items(), key=lambda x: -x[1]):
        text += '<br>%d left sharp: %s' % (k, why)
    return text
