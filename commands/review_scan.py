"""Read the open design for Design Review, in small steps so Fusion stays usable.

Scan.steps() is a generator: the caller runs it a little at a time. All measuring here is in Fusion's cm and is
converted to mm as it goes into core/review.py, which holds the rules. Nothing in the design is changed.

Shapes are read once per component, from its own body, and then placed at every copy.
"""
import math
import re
import time
import adsk.core
import adsk.fusion
from . import common
from ..core import fits, geom, review

MM = 0.1
RAYS = 200                          # per body that is not a flat plate
HOLE = (2.0, 30.0)                  # hole diameters looked at, mm
ONE = (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)
BELT = re.compile(r' belt \d+T')    # belts made by KTools carry no attribute, but their name says it


def _v(p):
    return (p.x / MM, p.y / MM, p.z / MM)


def _dir(p):
    n = math.sqrt(p.x * p.x + p.y * p.y + p.z * p.z)
    return (p.x / n, p.y / n, p.z / n)


def _place(m, p):
    """A point in mm through an occurrence's matrix (cm, row by row)."""
    return tuple(m[4 * r] * p[0] + m[4 * r + 1] * p[1] + m[4 * r + 2] * p[2] + m[4 * r + 3] / MM for r in range(3)) if m else p


def _swing(m, d):
    return tuple(m[4 * r] * d[0] + m[4 * r + 1] * d[1] + m[4 * r + 2] * d[2] for r in range(3)) if m else d


def _unplace(m, p):
    """The other way: a point in the design as the component sees it."""
    if not m:
        return p
    d = [p[r] - m[4 * r + 3] / MM for r in range(3)]
    return tuple(sum(m[4 * r + c] * d[r] for r in range(3)) for c in range(3))


def _between(m, k):
    """Where k is as seen from m, rounded so that the same arrangement gives the same answer: 0.0001 mm."""
    m, k = m or ONE, k or ONE
    d = [k[4 * r + 3] - m[4 * r + 3] for r in range(3)]
    turn = [round(sum(m[4 * r + i] * k[4 * r + c] for r in range(3)), 6) + 0.0 for i in range(3) for c in range(3)]
    return tuple(turn + [round(sum(m[4 * r + i] * d[r] for r in range(3)), 5) + 0.0 for i in range(3)])


def _times(m, k):
    return [sum(m[4 * r + i] * k[4 * i + c] for i in range(4)) for r in range(4) for c in range(4)]


def _matrix(body, occ):
    """Where a copy is in the design. Fusion's transform2 may be relative to the design or to the subassembly, so it is
    checked against a real corner of the body."""
    m, native = occ.transform2.asArray(), body.nativeObject
    if not body.vertices.count:                  # a ball or ring has no corner to check with
        return m
    want, have = _v(body.vertices.item(0).geometry), _v(native.vertices.item(0).geometry)
    up = occ.assemblyContext
    while math.dist(_place(m, have), want) > 0.01:
        if not up:
            raise ValueError('the position of %s does not match its shape' % occ.fullPathName)
        m, up = _times(up.transform2.asArray(), m), up.assemblyContext
    return m


def _normal(face, p=None):
    return _dir(face.evaluator.getNormalAtPoint(p or face.pointOnFace)[1])


def _edge_points(edge, few=False):
    """Points along an edge in mm: enough to follow a curve, or just what tells how far a cylinder goes along its axis."""
    if few and edge.geometry.objectType in (adsk.core.Circle3D.classType(), adsk.core.Arc3D.classType()):
        return [_v(edge.geometry.center)]        # round edges of a cylinder are square to its axis
    ev = edge.evaluator
    _, t0, t1 = ev.getParameterExtents()
    at = lambda t: ev.getPointAtParameter(t)[1]
    if edge.geometry.objectType == adsk.core.Line3D.classType() or few:
        return [_v(at(t)) for t in ((t0, (t0 + t1) / 2.0, t1) if few else (t0, t1))]
    if edge.geometry.objectType in (adsk.core.Circle3D.classType(), adsk.core.Arc3D.classType()):
        return [_v(at(min(t1, t0 + (t1 - t0) * k / 48.0))) for k in range(49)]     # Fusion refuses t1 plus a rounding error
    return [_v(p) for p in ev.getStrokes(t0, t1, 0.002)[1]]


def _chain(runs):
    """Edges in any order and direction -> one closed polyline."""
    runs = [list(r) for r in runs]
    out = runs.pop(0)
    while runs:
        d, k, back = min((geom.dist(out[-1], r[-e]), i, e) for i, r in enumerate(runs) for e in (0, 1))
        if d > 0.05:
            raise ValueError('an outline is not closed')
        r = runs.pop(k)
        out += r[::-1][1:] if back else r[1:]
    return out[:-1] if geom.dist(out[0], out[-1]) < 0.05 else out


def cylinders(faces, made=()):
    """Full round holes and shafts: [(middle, axis, diameter, length, is a hole, made by KTools)]. Halves are put together."""
    groups = []
    for f in faces:
        g = f.geometry
        if g.surfaceType != adsk.core.SurfaceTypes.CylinderSurfaceType or not HOLE[0] <= 2 * g.radius / MM <= HOLE[1]:
            continue
        o, a, r = _v(g.origin), _dir(g.axis), g.radius / MM
        p = f.pointOnFace
        q = [x - y for x, y in zip(_v(p), o)]
        along = sum(x * y for x, y in zip(q, a))
        out = [x - along * y for x, y in zip(q, a)]                       # from the axis to the face
        inside = sum(x * y for x, y in zip(out, _normal(f, p))) < 0
        ends = [sum((x - y) * z for x, y, z in zip(c, o, a)) for e in f.edges for c in _edge_points(e, True)]
        if not ends:
            continue
        for h in groups:
            back = sum(x * y for x, y in zip(a, h['a']))
            d = [x - y for x, y in zip(o, h['o'])]
            t = sum(x * y for x, y in zip(d, h['a']))
            span = sorted((min(ends) * back + t, max(ends) * back + t))
            if (inside == h['in'] and abs(r - h['r']) < 1e-3 and abs(back) > 0.99999 and sum(x * x for x in d) - t * t < 1e-4
                    and span[0] <= h['hi'] + 1e-3 and span[1] >= h['lo'] - 1e-3):
                h.update(area=h['area'] + f.area / MM ** 2, lo=min(h['lo'], span[0]), hi=max(h['hi'], span[1]))
                break
        else:
            groups.append(dict(o=o, a=a, r=r, area=f.area / MM ** 2, lo=min(ends), hi=max(ends)))
            groups[-1]['in'] = inside
    out = []
    for h in groups:
        long = h['hi'] - h['lo']
        if long < 1e-3 or h['area'] < 0.75 * 2 * math.pi * h['r'] * long:      # a rounded corner or the end of a slot
            continue
        ours = any(abs(m[1] - h['r']) < 1e-3 and math.dist(m[0], [o + a * sum((x - y) * z for x, y, z in zip(m[0], h['o'], h['a']))
                                                                  for o, a in zip(h['o'], h['a'])]) < 1e-2 for m in made)
        out.append((tuple(o + a * (h['lo'] + h['hi']) / 2.0 for o, a in zip(h['o'], h['a'])), h['a'], 2 * h['r'], long, h['in'], ours))
    return out


def thin_places(body, faces, reach):
    """Places where the body is thinner than reach: ([(width, point)] in the component's own space, every face was looked at)."""
    flat = [f for f in faces if f.geometry.surfaceType == adsk.core.SurfaceTypes.PlaneSurfaceType]
    if flat:
        back = max(flat, key=lambda f: f.area)
        o, n = _v(back.pointOnFace), _normal(back)
        level = [(sum((a - b) * c for a, b, c in zip(o, _v(f.pointOnFace), n)), sum(a * b for a, b in zip(n, _normal(f))), f) for f in flat]
        thick = max([h for h, turn, _ in level if turn < -0.9999] or [0.0])
        fronts = [f for h, turn, f in level if turn < -0.9999 and thick - h < 0.01] if thick > 0.01 else []
        area, volume = sum(f.area for f in fronts) / MM ** 2, body.volume / MM ** 3
        # A plate holds at least what is under its smaller side and at most what is under its larger one. A hollow box does not.
        if fronts and 0.9 * area * thick < volume < 1.1 * back.area / MM ** 2 * thick:
            out = [x for f in fronts for x in _thin_plate(f, back, _normal(f), reach)]
            if area < 0.9 * back.area / MM ** 2:           # pockets on one side: the other side has its own outline
                out += _thin_plate(back, fronts[0], n, reach)
            floors = [f for h, turn, f in level if abs(turn) > 0.9999 and 0.01 < h < thick - 0.01]
            deep, whole = _thin_walls(body, floors, reach)
            return out + deep, whole
    return _thin_walls(body, faces, reach)


def _thin_plate(face, back, n, reach):
    o = _v(face.pointOnFace)
    ax = (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0)
    u = (n[1] * ax[2] - n[2] * ax[1], n[2] * ax[0] - n[0] * ax[2], n[0] * ax[1] - n[1] * ax[0])
    size = math.sqrt(sum(x * x for x in u))
    u = tuple(x / size for x in u)
    w = (n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0])
    flat = lambda p: tuple(sum((p[k] - o[k]) * d[k] for k in range(3)) for d in (u, w))
    loops = []
    for lp in sorted(face.loops, key=lambda x: not x.isOuter):
        loops.append(_chain([[flat(p) for p in _edge_points(e)] for e in lp.edges]))
    deep = sum((a - b) * c for a, b, c in zip(_v(back.pointOnFace), o, n)) / 2.0            # half way into the plate
    return [(width, tuple(o[k] + x * u[k] + y * w[k] + deep * n[k] for k in range(3))) for width, (x, y), _ in review.widths(loops, reach)]


def _thin_walls(body, faces, reach):
    """Look straight in from points on the faces: the thinnest place found per face, and whether there were rays for them all."""
    P, V = adsk.core.Point3D.create, adsk.core.Vector3D.create
    comp, out = body.parentComponent, []
    each = max(1, min(10, RAYS // max(len(faces), 1)))      # many faces: fewer points on each, not fewer faces
    for f in sorted(faces, key=lambda f: -f.area)[:RAYS]:
        ev, best = f.evaluator, None
        spots = [f.pointOnFace]
        try:
            box = ev.parametricRange()
            for i in (0.2, 0.5, 0.8):
                for j in (0.2, 0.5, 0.8):
                    uv = adsk.core.Point2D.create(box.minPoint.x + (box.maxPoint.x - box.minPoint.x) * i,
                                                  box.minPoint.y + (box.maxPoint.y - box.minPoint.y) * j)
                    if ev.isParameterOnFace(uv):
                        spots.append(ev.getPointAtParameter(uv)[1])
        except Exception:
            pass                                 # an odd surface: its one sure point will do
        for p in spots[:each]:
            n = _normal(f, p)
            start = P(p.x - n[0] * 1e-4, p.y - n[1] * 1e-4, p.z - n[2] * 1e-4)
            hits = adsk.core.ObjectCollection.create()
            found = comp.findBRepUsingRay(start, V(-n[0], -n[1], -n[2]), adsk.fusion.BRepEntityTypes.BRepFaceEntityType, -1.0, False, hits)
            near = []
            for k in range(found.count if found else 0):
                q = hits.item(k)
                d = math.dist(_v(p), _v(q))
                if 0.01 < d < reach:             # not the face the ray starts on. Farther ones do not matter, so they are not looked up
                    g = adsk.fusion.BRepFace.cast(found.item(k))
                    if g and g.body == body:
                        near.append((d, k, g, q))
            if not near:
                continue
            d, _, g, q = min(near, key=lambda x: x[:2])
            if (best is None or d < best[0]) and sum(a * b for a, b in zip(n, _normal(g, q))) < review.FACING:
                best = (d, tuple((a + b) / 2.0 for a, b in zip(_v(p), _v(q))))
        if best:
            out.append(best)
    return out, len(faces) <= RAYS


class Scan(object):
    def __init__(self, design, limits, hw, only=()):
        self.design, self.limits, self.hw, self.only = design, limits, hw, list(only)
        self.bodies, self.entities = {}, {}
        self.findings, self.failed, self.errors, self.seconds, self.counts = [], {}, {}, {}, {}
        self.hidden = []                         # assemblies and parts that are not shown, so not checked
        self.sampled = set()                     # ids of bodies with more faces than thin spots could look at
        self.finished = False
        self.pairs, self.cyls = {}, []
        self._where, self._path, self._part, self._shapes = {}, {}, {}, {}
        self._start = self._state()
        self.document = self._start[0]
        self._revisions = {}

    def placed(self, i):
        """A body as its component has it, and the matrix (cm) that puts it where this copy is, or None. KeyError if not known."""
        return self.entities[i].nativeObject or self.entities[i], self._where[i]

    # ---- keeping track ----

    def _state(self):
        try:
            line = self.design.timeline
            return common.app().activeDocument, line.count, line.markerPosition
        except Exception:                        # a design without history
            return common.app().activeDocument, 0, 0

    def changed(self, quick=False):
        """quick: only the document and its timeline, not every body."""
        try:
            return self._state() != self._start or not quick and any(self.entities[i].revisionId != r for i, r in self._revisions.items())
        except Exception:                        # a body is gone
            return True

    def _fail(self, check, err, n=1):
        self.failed[check] = self.failed.get(check, 0) + n
        if check not in self.errors:             # one log entry per check, not one per pair
            self.errors[check] = str(err)
            common.support.record('Design Review', check, 'Part of this check could not run.', str(err))

    def _each(self, step, items, work, check):
        """Run work(item) for every item, about 50 ms at a time. An item that fails is counted and passed over."""
        items = list(items)
        spent, i = self.seconds.get(step, 0.0), 0
        while i < len(items):
            t = time.perf_counter()
            while i < len(items) and time.perf_counter() - t < 0.05:
                try:
                    work(items[i])
                except Exception as err:
                    self._fail(check, err)
                i += 1
            spent += time.perf_counter() - t
            self.seconds[step] = spent
            yield step, i, len(items)
        self.seconds[step] = spent

    def _rule(self, check, run):
        try:
            self.findings += run()
        except Exception as err:
            self._fail(check, err)

    # ---- the scan ----

    def steps(self):
        lim = self.limits
        yield 'Reading parts', 0, 1
        t, found = time.perf_counter(), []
        begin = t
        for item in self._visible():
            found.append(item)
            if time.perf_counter() - t > 0.05:
                yield 'Reading parts', 0, 1
                t = time.perf_counter()
        self.seconds['Reading parts'] = time.perf_counter() - begin
        yield from self._each('Reading parts', found, self._collect, 'Reading parts')
        chosen = self._chosen()
        t = time.perf_counter()
        near = [(a, b) for a, b in review.nearby(self.bodies, lim['gap'])
                if not (self.bodies[a].bought and self.bodies[a].occ == self.bodies[b].occ) and (not self.only or a in chosen or b in chosen)]
        self.seconds['Finding neighbours'] = time.perf_counter() - t
        self.counts.update(bodies=len(self.bodies), nearby=len(near))

        groups = self._alike(near)
        yield from self._each('Measuring gaps', groups, self._distance, 'Tight gap')
        meet = self._meeting(groups)
        self.counts.update(measured=len(groups), touching=len(meet))
        yield 'Looking for overlaps', 0, max(1, len(meet))
        yield from self._overlaps(meet)

        own = {i for i, b in self.bodies.items() if not b.bought and (not self.only or i in chosen)}
        wanted = set(own)
        for p in self.pairs.values():
            if p.overlap > lim['overlap'] or lim['touch'] < p.gap <= lim['gap'] or (
                    review.connected(p, lim) and not (self.bodies[p.a].bought and self.bodies[p.b].bought)):
                wanted |= {p.a, p.b}
        made = self._made()
        yield from self._each('Reading holes', sorted(wanted), lambda i: self._holes(i, made), 'Hole size')
        yield from self._each('Looking for thin spots', sorted(i for i in own if not self.bodies[i].kind), self._thin, 'Thin spot')

        yield 'Sorting', 0, 1
        self.finished = True
        self.judge()
        yield 'Finished', 1, 1

    def judge(self):
        """Turn what was measured into findings. After Stop, only what does not depend on the missing part."""
        lim, pairs = self.limits, list(self.pairs.values())
        chosen, own = self._chosen(), {i for i, b in self.bodies.items() if not b.bought}
        screw = lambda f: not self.finished and any(review.FASTENER.search(self.bodies[i].name) for i in f.bodies)     # its hole may not be read yet
        self._rule('Overlap', lambda: [f for f in review.overlaps(self.bodies, pairs, self.cyls, lim) if not screw(f)])
        self._rule('Tight gap', lambda: review.tight(self.bodies, pairs, self.cyls, lim))
        if self.finished and not self.only:
            self._rule('Floating', lambda: review.floating(self.bodies, pairs, self._joints(), lim, self.hidden))
        self._rule('Hole size', lambda: [f for f in review.hole_sizes(self.bodies, [c for c in self.cyls if c.body in own], self.hw, lim) if not self.only or chosen & set(f.bodies)])
        self._rule('Holes out of line', lambda: review.out_of_line(self.bodies, pairs, self.cyls, lim))
        self._rule('Duplicate', lambda: [f for f in review.leftovers(self.bodies, lim) if not self.only or chosen & set(f.bodies)])

    def _visible(self):
        """(body, its copy or None, the bought part it belongs to or None) for every visible solid."""
        root, known = self.design.rootComponent, {}
        yield from [(b, None, None) for b in root.bRepBodies]
        todo = [(o, None) for o in root.occurrences][::-1]
        while todo:                              # from the top down, so nothing inside a hidden assembly is read
            occ, unit = todo.pop()
            try:
                comp = occ.component
                if not occ.isVisible:
                    self.hidden.append(comp.name)
                    continue
                if unit is None:
                    if comp.id not in known:
                        known[comp.id] = self._is_bought(comp)
                    unit = occ if known[comp.id] else None
                found = [(b, occ, unit) for b in occ.bRepBodies]
                todo += [(o, unit) for o in occ.childOccurrences][::-1]
            except Exception as err:             # a linked file that is missing or did not load
                self._fail('Reading parts', err)
                continue
            yield from found

    @staticmethod
    def _is_bought(comp):
        if any(comp.attributes.itemByName('KTools', k) for k in ('part', 'standoff')):
            return True

        def parts():
            yield comp.sketches.count, comp.features.count, comp.bRepBodies.count
            for o in comp.allOccurrences:
                yield o.component.sketches.count, o.component.features.count, o.component.bRepBodies.count
        return review.is_bought(comp.name, [o.component.name for o in comp.occurrences], parts())

    def _collect(self, item):
        body, occ, unit = item
        if not (body.isVisible and body.isSolid):
            return
        box, comp = body.boundingBox, body.parentComponent
        whole = unit.component if unit else comp
        path = unit.fullPathName if unit else occ.fullPathName if occ else ''
        kind = next((k for k in ('gear', 'pulley') if comp.attributes.itemByName('KTools', k)), 'belt' if BELT.search(comp.name) else None)
        i = len(self.bodies) + 1
        name = whole.name if occ else body.name          # a loose body in the top level goes by its own name
        self.bodies[i] = review.Body(i, whole.id if occ else 'loose ' + body.name, path, name, (_v(box.minPoint), _v(box.maxPoint)),
                                     body.volume / MM ** 3, body.material.name if body.material else '', bool(unit), kind)
        self.entities[i] = body
        self._path[i] = occ.fullPathName if occ else ''
        self._revisions[i] = body.revisionId
        self._part[i] = (comp.id, body.name, round(body.volume, 9))              # two bodies can have one name
        self._where[i] = _matrix(body, occ) if occ else None

    def _chosen(self):
        """Ids of the bodies in the user's selection of copies and bodies."""
        out = set()
        for e in self.only:
            path = getattr(e, 'fullPathName', None)
            out |= {i for i, p in self._path.items() if (p == path or p.startswith(path + '+') if path else self.entities[i] == e)}
        return out

    @staticmethod
    def _key(body):
        body = body.nativeObject or body
        return body.parentComponent.id, body.name, body.revisionId

    # ---- pairs: every arrangement of two parts is measured once ----

    def _alike(self, near):
        """Pairs of the same two parts in the same arrangement, wherever they are: [[(a, b), ...]], a being the same part in each."""
        groups = {}
        for a, b in near:
            m, k = self._where.get(a, 0), self._where.get(b, 0)
            if m == 0 or k == 0:                 # its place is not known: on its own
                groups[a, b] = [(a, b)]
                continue
            one, two = self._part[a], self._part[b]
            sig, back = (one, two, _between(m, k)), (two, one, _between(k, m))
            if back in groups:
                groups[back].append((b, a))
            else:
                groups.setdefault(sig, []).append((a, b))
        return list(groups.values())

    def _keep(self, group, gap, overlap, at):
        """Store what was measured on the first pair of a group for all of them."""
        first = self._where.get(group[0][0])
        for a, b in group:
            here = at if (a, b) == group[0] else _place(self._where[a], _unplace(first, at))
            self.pairs[min(a, b), max(a, b)] = review.Pair(min(a, b), max(a, b), gap, overlap, here)

    def _distance(self, group):
        a, b = group[0]
        r = common.app().measureManager.measureMinimumDistance(self.entities[a], self.entities[b])
        gap, on_a, on_b = r.value / MM, _v(r.positionOne), _v(r.positionTwo)
        sunk = 0.0
        if gap > self.limits['touch']:           # Fusion measures to the skin, also from inside a solid part
            sunk = self._sunk(a, b, on_a) or self._sunk(b, a, on_b)
        self._keep(group, 0.0 if sunk else gap, sunk, on_a)

    def _sunk(self, a, b, at):
        """The volume of a in mm³ if it lies completely inside the solid of b, or 0."""
        (lo, hi), (low, high) = self.bodies[a].box, self.bodies[b].box
        if not all(p >= q - 0.01 for p, q in zip(lo, low)) or not all(p <= q + 0.01 for p, q in zip(hi, high)):
            return 0.0
        body = self.entities[b].nativeObject or self.entities[b]
        p = adsk.core.Point3D.create(*[v * MM for v in _unplace(self._where[b], at)])
        inside = body.pointContainment(p) == adsk.fusion.PointContainment.PointInsidePointContainment
        return self.bodies[a].volume if inside else 0.0

    def _meeting(self, groups):
        """The groups where parts touch, so may overlap, and where that would be reported."""
        out = []
        for g in groups:
            p = self.pairs.get((min(g[0]), max(g[0])))
            if p and not p.overlap and p.gap <= self.limits['touch'] and not review.on_purpose(self.bodies[p.a], self.bodies[p.b]):
                out.append(g)
        return out

    def _overlaps(self, groups):
        """Fusion works out many overlaps in one call and cannot be interrupted in it, so the calls are kept short: more pairs
        in one while that is quick on this computer, fewer when it is not."""
        left, size, spent = list(groups), 1, 0.0
        while left:
            part, t = self._batch(left, size), time.perf_counter()
            try:
                self._interference(part)
            except Exception as err:
                if len(part) > 1:                # find out which one it is
                    size = 1
                    continue
                self._fail('Overlap', err)
            left = [g for g in left if g not in part]
            took = time.perf_counter() - t
            spent += took
            self.seconds['Looking for overlaps'] = spent
            size = size * 2 if took < 0.2 else max(1, size // 2) if took > 0.5 else size
            yield 'Looking for overlaps', len(groups) - len(left), len(groups)

    def _batch(self, left, size):
        """Up to `size` groups for one call. Fusion answers with the original body, not the copy, so there is one copy of each
        part in a call: then it is clear which one is meant."""
        part, held = [], {}
        for g in left:
            keys = {self._key(self.entities[i]): i for i in g[0]}
            if len(keys) == 1:                   # two copies of one part: a call of their own
                if not part:
                    return [g]
            elif all(held.get(k, i) == i for k, i in keys.items()):
                held.update(keys)
                part.append(g)
                if len(part) == size:
                    break
        return part

    def _interference(self, groups):
        want = {(min(g[0]), max(g[0])): g for g in groups}
        things, who = adsk.core.ObjectCollection.create(), {}
        for i in sorted({i for p in want for i in p}):
            things.add(self.entities[i])
            who.setdefault(self._key(self.entities[i]), []).append(i)
        res = self.design.analyzeInterference(self.design.createInterferenceInput(things))
        found, bad = {}, []
        for k in range(res.count):
            try:
                r = res.item(k)
                shared = r.interferenceBody
                if not shared:
                    continue
                box = (_v(shared.boundingBox.minPoint), _v(shared.boundingBox.maxPoint))
                pair = tuple(sorted({*who[self._key(r.entityOne)], *who[self._key(r.entityTwo)]}))
                if pair in want:
                    found.setdefault(pair, []).append((shared.volume / MM ** 3, tuple((p + q) / 2.0 for p, q in zip(*box))))
            except Exception as err:             # they do meet, but how much is not known
                bad.append(err)
        for pair, places in found.items():       # parts can meet in several places: all of them count, the largest is shown
            self._keep(want[pair], 0.0, sum(v for v, _ in places), max(places)[1])
        for err in bad:
            self._fail('Overlap', err)

    def _made(self):
        """Holes made by Smart Hole and Bolt Pattern: component id -> [(a point on the axis, radius)]."""
        out = {}
        for at in self.design.findAttributes('KTools', 'hole'):
            try:
                for f in at.parent.faces:
                    if f.geometry.surfaceType == adsk.core.SurfaceTypes.CylinderSurfaceType:
                        out.setdefault(at.parent.parentComponent.id, []).append((_v(f.geometry.origin), f.geometry.radius / MM))
            except Exception:                    # rolled back or suppressed
                continue
        return out

    def _shape(self, i):
        """The component's own body, its faces, and what was worked out from them. Shared by all its copies."""
        key = self._part[i]
        if key not in self._shapes:
            body = self.entities[i].nativeObject or self.entities[i]
            self._shapes[key] = dict(body=body, faces=list(body.faces))
        return self._shapes[key]

    def _holes(self, i, made):
        s, m = self._shape(i), self._where[i]              # a body whose place is unknown fails here and is counted
        if 'cyls' not in s:
            s['cyls'] = cylinders(s['faces'], made.get(s['body'].parentComponent.id, ()))
        self.cyls += [review.Cyl(i, _place(m, at), _swing(m, axis), dia, long, inside, ours) for at, axis, dia, long, inside, ours in s['cyls']]

    def _thin(self, i):
        s, m, b = self._shape(i), self._where[i], self.bodies[i]
        if 'thin' not in s:
            s['thin'], s['whole'] = thin_places(s['body'], s['faces'], review.thin_limit(b.material, self.limits))
        if not s['whole']:
            self.sampled.add(i)
        self.findings += review.thin(b, [(w, _place(m, at)) for w, at in s['thin']], self.limits)

    def _joints(self):
        """Pairs of ids held together by joints, by rigid groups, or by being one bought part."""
        root, out, units = self.design.rootComponent, [], {}
        below = {}                               # path of a copy -> the bodies in it, at any depth
        for i, b in self.bodies.items():
            path = self._path.get(i, '')
            for k in [m.start() for m in re.finditer(r'\+', path)] + [len(path)]:
                below.setdefault(path[:k], []).append(i)
        inside = lambda occ: below.get(occ.fullPathName, [])
        for i, b in self.bodies.items():
            if b.bought:
                units.setdefault(b.occ, []).append(i)
        held = list(units.values())

        def every(name):
            all_, found = getattr(root, name), []
            for k in range(all_.count):
                try:
                    found.append(all_.item(k))
                except Exception as err:         # in a plain loop one bad joint ends the list
                    self._fail('Floating', err)
            return found
        for joint in every('allJoints') + every('allAsBuiltJoints'):
            try:
                held.append([i for occ in (joint.occurrenceOne, joint.occurrenceTwo) if occ for i in inside(occ)])
            except Exception as err:
                self._fail('Floating', err)
        for group in every('allRigidGroups'):
            try:
                held.append([i for occ in group.occurrences for i in inside(occ)])
            except Exception as err:
                self._fail('Floating', err)
        for ids in held:
            out += [(ids[0], i) for i in ids[1:]]
        return out
