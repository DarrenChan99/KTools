"""KTools Smooth: round every corner of plates and prints, each with its own radius. The result is a normal Fusion fillet."""
import math
import adsk.core
import adsk.fusion
from . import common
from .common import MM, vreal, add_dd, add_len, dd_value
from ..core import fits, lighten, smooth

FINE = 0.005                  # cm: how closely points follow a curved edge
SLACK = 0.1                   # mm: an inside curve must be this much wider than the cutter
THICK = 8.0                   # mm: an unknown material thinner than this is taken for a plate


def _v(p):
    return (p.x / MM, p.y / MM, p.z / MM)


def _d(p):
    return (p.x, p.y, p.z)


def _pt(p):
    return adsk.core.Point3D.create(p[0] * MM, p[1] * MM, p[2] * MM)


def _native(e):
    try:
        return e.nativeObject or e
    except Exception:
        return e


def _normal(face, p):
    return _d(face.evaluator.getNormalAtPoint(p)[1])


def _points(edge):
    ev = edge.evaluator
    _, a, b = ev.getParameterExtents()
    if edge.geometry.objectType == adsk.core.Line3D.classType():
        return [_v(ev.getPointAtParameter(t)[1]) for t in (a, b)]
    return [_v(p) for p in ev.getStrokes(a, b, FINE)[1]]


def _flat(face):
    return face.geometry.surfaceType == adsk.core.SurfaceTypes.PlaneSurfaceType


def _is_hole(face):
    """The wall of a hole or slot end: a cylinder or cone seen from inside, going at least half way round."""
    kinds = adsk.core.SurfaceTypes
    g = face.geometry
    if g.surfaceType not in (kinds.CylinderSurfaceType, kinds.ConeSurfaceType):
        return False
    p, o, axis = _v(face.pointOnFace), _v(g.origin), smooth.unit(_d(g.axis))
    out = smooth.sub(p, o)
    out = smooth.sub(out, tuple(x * smooth.dot(out, axis) for x in axis))
    if smooth.dot(_normal(face, face.pointOnFace), out) > 0:
        return False
    sweep = 0.0
    for e in face.edges:
        kind = e.geometry.objectType
        if kind == adsk.core.Circle3D.classType():
            return True
        if kind == adsk.core.Arc3D.classType():
            sweep = max(sweep, abs(e.geometry.endAngle - e.geometry.startAngle))
    return sweep > 0.95 * math.pi


class Body(object):
    """One body read into plain numbers: corners and faces for core/smooth.py, and the way back to Fusion's edges."""

    def __init__(self, body, occ):
        self.body, self.occ = body, occ
        self.comp = body.parentComponent
        self.name = body.name
        self.edges, self.tokens, self.corners, self.faces = [], [], [], {}
        inside = adsk.fusion.PointContainment.PointInsidePointContainment
        holes, points = {}, {}
        for f in body.faces:
            holes[f.tempId] = _is_hole(f)
        for e in body.edges:
            points[e.tempId] = _points(e)
        for f in body.faces:
            rims = []
            for e in f.edges:
                if e.geometry.objectType == adsk.core.Circle3D.classType() and any(holes[g.tempId] for g in e.faces if g.tempId != f.tempId):
                    rims.append((_v(e.geometry.center), e.geometry.radius / MM))
            self.faces[f.tempId] = dict(flat=_flat(f), runs=[points[e.tempId] for e in f.edges], holes=rims)
        for e in body.edges:
            pair = list(e.faces)
            if len(pair) != 2:
                continue
            ev = e.evaluator
            _, a, b = ev.getParameterExtents()
            at = []
            for k in (0.1, 0.5, 0.9):
                p = ev.getPointAtParameter(a + (b - a) * k)[1]
                at.append((_v(p), _normal(pair[0], p), _normal(pair[1], p)))
            p, n1, n2 = at[1]
            across = smooth.unit(smooth.sub(n1, n2))
            # beside an inside corner both of these are in the material, beside an outside corner neither is
            solid = smooth.turn(n1, n2) > 0.02 and any(body.pointContainment(_pt(smooth.along(p, across, k))) == inside for k in (0.02, -0.02))
            own = [f.tempId for f in pair]
            ends = set()
            for v in (e.startVertex, e.endVertex):
                ends |= {f.tempId for f in (v.faces if v else ())}
            self.corners.append(dict(pts=points[e.tempId], at=at, inside=solid, faces=own, ends=ends - set(own), hole=any(holes[k] for k in own)))
            self.edges.append(e)
            self.tokens.append(e.entityToken)

    def through(self, p, d):
        """Material from p along d until the first way out. Holes count as a way out."""
        pts = adsk.core.ObjectCollection.create()
        hits = self.comp.findBRepUsingRay(_pt(p), adsk.core.Vector3D.create(*d), adsk.fusion.BRepEntityTypes.BRepFaceEntityType, -1.0, False, pts)
        best = None
        for i in range(hits.count if hits else 0):
            f = adsk.fusion.BRepFace.cast(hits.item(i))
            if f and _native(f.body) == self.body:
                s = smooth.dot(smooth.sub(_v(pts.item(i)), p), d)
                if s > 0.05 and (best is None or s < best):
                    best = s
        return best or 0.0

    def outward(self, p):
        """A point of this body in the space of the whole design."""
        q = _pt(p)
        if self.occ:
            q.transformBy(self.occ.transform2)
        return q

    def inward(self, q):
        q = q.copy()
        if self.occ:
            m = self.occ.transform2
            m.invert()
            q.transformBy(m)
        return _v(q)

    def edge(self, i):
        """Edges can go stale once a trial fillet has been taken back out."""
        if not self.edges[i].isValid:
            self.edges[i] = _native(common.design().findEntityByToken(self.tokens[i])[0])
        return self.edges[i]

    def flattest(self):
        return max((f for f in self.body.faces if _flat(f)), key=lambda f: f.area, default=None)


def _others(own):
    """[(body, box)] of every other visible body, in the space of the whole design."""
    root = common.design().rootComponent
    out = [b for b in root.bRepBodies] + [b for o in root.allOccurrences for b in o.bRepBodies]
    return [(b, b.boundingBox) for b in out if b.isVisible and _native(b) not in own]


def _build(part, items):
    """One fillet feature with every item, or None if Fusion refuses. items: (indexes, radius, cap, inside, G2)."""
    feats = part.comp.features.filletFeatures
    before = common.marker()
    made = None
    try:
        inp = feats.createInput()
        inp.isRollingBallCorner = True
        kinds = adsk.fusion.SurfaceContinuityTypes
        groups = {}
        for chain, r, _, _, g2 in items:
            groups.setdefault((round(r, 4), g2), []).extend(chain)
        for (r, g2), idx in sorted(groups.items(), reverse=True):
            es = inp.edgeSetInputs.addConstantRadiusEdgeSet(common.collection([part.edge(i) for i in idx]), vreal(r), False)
            es.continuity = kinds.CurvatureSurfaceContinuityType if g2 else kinds.TangentSurfaceContinuityType
        made = feats.add(inp)
        if not made:
            return None
        return common.check_health(made, 'The fillet')
    except Exception:
        if made:
            made.deleteMe()
        elif before is not None and common.marker() != before:      # Fusion can leave the failed step behind
            common.design().timeline.item(before).entity.deleteMe()
        return None


def _tightest(face):
    """Smallest radius anywhere on a face, in mm, or None if Fusion will not say."""
    ev = face.evaluator
    box = ev.parametricRange()
    lo, hi = box.minPoint, box.maxPoint
    worst = 0.0
    for i in range(1, 12):
        for j in (0.25, 0.5, 0.75):
            for u, v in ((i / 12.0, j), (j, i / 12.0)):
                q = adsk.core.Point2D.create(lo.x + (hi.x - lo.x) * u, lo.y + (hi.y - lo.y) * v)
                ok, _, a, b = ev.getCurvature(q)
                if ok:
                    worst = max(worst, abs(a), abs(b))
    return 1.0 / worst / MM if worst > 1e-9 else None


def _shape(feature, corners, items):
    """{item number: tightest / radius} for the inside corners of a finished fillet; None where it cannot be read."""
    out = {k: None for k, x in enumerate(items) if x[3]}
    for f in feature.faces:
        p = _v(f.pointOnFace)
        near = min(range(len(items)), key=lambda k: min(smooth.to_line(p, corners[i]['pts']) for i in items[k][0]))
        if items[near][3]:
            r = _tightest(f)
            if r is not None:
                out[near] = min(out[near] or 1e9, r / items[near][1])
    return out


def round_body(part, todo, need):
    """Build the fillets. Returns (feature, items built, how many were refused, how many could not be checked for the cutter)."""
    def attempt(items):
        f = _build(part, items)
        if f:
            f.deleteMe()
        return bool(f)

    def settle(items):
        f = _build(part, items) if items else None
        if f or not items:
            return f, items
        good = smooth.workable(items, attempt)
        rest = [x for x in items if x not in good]
        good = smooth.workable(good + [x[:4] + (False,) for x in rest], attempt)      # a plain arc often works where G2 does not
        return (_build(part, good) if good else None), good

    items = [x + (True,) for x in todo]
    feature, good = settle(items)
    unread = 0
    if feature and need:
        fitted = list(good)
        for k, ratio in _shape(feature, part.corners, good).items():
            chain, r, cap, inside, g2 = good[k]
            if ratio is None:
                unread += 1
            elif g2:
                r, g2 = smooth.refit(r, cap, ratio * r, need)
                fitted[k] = (chain, r, cap, inside, g2)
        if fitted != good:
            feature.deleteMe()
            feature, good = settle(fitted)
    return feature, good, len(todo) - len(good), unread


class SmoothCommand(common.Command):
    ID, NAME, ICON = 'KToolsSmooth', 'Smooth', 'smooth'
    TIP = 'Round the corners of plates and 3D prints in one go. Every corner gets a size that suits its strength and weight.'

    def build(self, command, inputs):
        def sel(where, id_, name, prompt, filters, least=0, most=0):
            s = where.addSelectionInput(id_, name, prompt)
            for f in filters:
                s.addSelectionFilter(f)
            s.setSelectionLimits(least, most)
            return s
        sel(inputs, 'parts', 'Parts', 'Click one or more parts', ['SolidBodies'], 1)
        add_dd(inputs, 'made', 'Made as', smooth.MADE, smooth.PLATE, icons='made')
        add_dd(inputs, 'level', 'Strength', list(smooth.LEVELS), 'Default', icons='strength')
        sel(inputs, 'strong', 'Strong spots', 'Optional: holes, faces or edges that take the most load', ['Faces', 'Edges'])
        sel(inputs, 'sharp', 'Keep square', 'Optional: edges or faces whose corners must stay square', ['Faces', 'Edges'])
        sel(inputs, 'bed', 'Print bed', 'Optional: the face that sits on the printer', ['PlanarFaces'], 0, 1)
        g = common.group(inputs, 'g_tune', 'Fine tune', expanded=False)
        common.add_bool(g, 'outside', 'Outside corners', True)
        add_len(g, 'outside_r', 'Outside radius', smooth.OUTSIDE[smooth.PLATE])
        add_len(g, 'largest', 'Largest radius', smooth.LARGEST)
        add_len(g, 'cutter', 'Cutter diameter', 3.175)
        common.add_footer(inputs, 'Click the parts to smooth.', 4)
        self.changed(inputs, None)

    def _guess(self, body):
        """Plate or print, from the material; from the thickness when the material says nothing."""
        name = body.material.name
        if fits.guess_process(name) == '3D print':
            return smooth.PRINT
        if lighten.match_material(lighten.load_config(), name) is not None:
            return smooth.PLATE
        box = body.boundingBox
        thin = min(box.maxPoint.x - box.minPoint.x, box.maxPoint.y - box.minPoint.y, box.maxPoint.z - box.minPoint.z) / MM
        return smooth.PLATE if thin <= THICK else smooth.PRINT

    def changed(self, inputs, ci):
        cid = ci.id if ci else ''
        f = lambda k: common.find_input(inputs, k)
        parts = f('parts')
        if cid == 'parts' and parts.selectionCount == 1:         # the first pick sets it; later picks leave the user's choice
            try:
                guess = self._guess(_native(parts.selection(0).entity))
                if guess != dd_value(f('made')):
                    common.dd_select(f('made'), guess)
                    cid = 'made'
            except Exception as err:
                common.support.record(self.NAME, 'Material', 'Could not tell a plate from a print. Check Made as.', str(err))
        made = dd_value(f('made'))
        if cid == 'made':
            f('outside_r').value = smooth.OUTSIDE[made] * MM
        f('bed').isVisible = made == smooth.PRINT
        f('cutter').isVisible = made == smooth.PLATE
        f('outside_r').isVisible = bool(f('outside').value)
        if cid not in ('info', 'update', 'preview'):
            self.note(inputs, self._issue(inputs) or ('%d part%s picked.' % (parts.selectionCount, '' if parts.selectionCount == 1 else 's')
                                                      if parts.selectionCount else 'Click the parts to smooth.'))

    def _issue(self, inputs):
        f = lambda k: common.find_input(inputs, k)
        if f('largest').value / MM < smooth.SMALLEST:
            return 'Largest radius must be at least %g mm.' % smooth.SMALLEST
        if f('outside').value and f('outside_r').value / MM < smooth.SMALLEST:
            return 'Outside radius must be at least %g mm. Untick Outside corners to leave them sharp.' % smooth.SMALLEST
        if f('cutter').value < 0:
            return 'Cutter diameter cannot be negative. Use 0 for a laser.'
        return ''

    def valid(self, inputs):
        return inputs.itemById('parts').selectionCount > 0 and not self._issue(inputs)

    def execute(self, inputs, preview):
        f = lambda k: common.find_input(inputs, k)
        picks = lambda k: [f(k).selection(i).entity for i in range(f(k).selectionCount)]
        # Read every pick before the model changes: Fusion can drop them.
        bodies, strong, sharp, bed = picks('parts'), picks('strong'), picks('sharp'), picks('bed')
        made, level = dd_value(f('made')), dd_value(f('level'))
        outside = f('outside_r').value / MM if f('outside').value else 0.0
        largest = f('largest').value / MM
        cutter = f('cutter').value / MM if made == smooth.PLATE else 0.0
        need = cutter / 2 + SLACK if cutter else 0.0

        parts, seen = [], []
        for b in bodies:
            occ, own = b.assemblyContext, _native(b)
            if own in seen:                          # two copies of one component share their shape
                continue
            seen.append(own)
            if occ and occ.isReferencedComponent:
                raise ValueError('%s comes from a linked file. Open that file and smooth it there.' % b.name)
            parts.append(Body(own, occ))
        spots = []
        for e in strong:
            if adsk.fusion.BRepFace.cast(e):
                spots += [_pt(q) for edge in e.edges for q in _points(edge)] or [e.pointOnFace]
            else:
                spots += [_pt(q) for q in _points(e)]
        strong_own, sharp_own, bed_own = [[_native(e) for e in x] for x in (strong, sharp, bed)]
        others = _others(seen)

        todo_all, left_all, grams, known, failed, unread = [], {}, 0.0, True, [], 0
        for part in parts:
            face = next((b for b in bed_own if _native(b.body) == part.body), None) if made == smooth.PRINT else None
            face = face or part.flattest()
            if not face:
                failed.append('%s has no flat face.' % part.name)
                continue
            up = _normal(face, face.pointOnFace)
            height = None
            if made == smooth.PRINT:
                up = tuple(-x for x in up)
                height = smooth.dot(_v(face.pointOnFace), up)
            kept = {x.tempId for x in sharp_own if adsk.fusion.BRepFace.cast(x) and _native(x.body) == part.body}
            keep = {i for i, c in enumerate(part.corners) if kept & set(c['faces']) or any(part.edges[i] == x for x in sharp_own)}
            if made == smooth.PLATE:                 # an outline edge means the corners at its ends, the top face means all of them
                lines = [_points(x) for x in sharp_own if adsk.fusion.BRepEdge.cast(x) and _native(x.body) == part.body]
                tips = [q for pts in lines for q in (pts[0], pts[-1])]
                keep |= {i for i, c in enumerate(part.corners) if kept & c['ends'] or any(smooth.dist(q, p) < 0.01 for q in tips for p in (c['pts'][0], c['pts'][-1]))}
            hard = {x.tempId for x in strong_own if adsk.fusion.BRepFace.cast(x) and _native(x.body) == part.body}

            def occupied(p):
                q = part.outward(p)
                inside = adsk.fusion.PointContainment.PointInsidePointContainment
                return any(all(getattr(b.minPoint, k) <= getattr(q, k) <= getattr(b.maxPoint, k) for k in 'xyz') and o.pointContainment(q) == inside
                           for o, b in others)
            todo, left = smooth.plan(part.corners, part.faces, part.through, made, level, up, height, need, largest, outside,
                                     [part.inward(q) for q in spots], hard, keep, occupied)
            was = part.body.volume
            try:
                pp = part.body.physicalProperties
                rho = pp.mass * 1000.0 / pp.volume
            except Exception:
                known = False
                rho = 0.0
            feature, good, refused, dark = round_body(part, todo, need)
            if refused:
                left[smooth.REFUSED] = left.get(smooth.REFUSED, 0) + refused
            for why, n in left.items():
                left_all[why] = left_all.get(why, 0) + n
            todo_all += good
            unread += dark
            if feature:
                common.label(feature, 'Smooth')
                grams += (part.body.volume - was) * rho
        arcs = sum(1 for x in todo_all if not x[4])
        text = smooth.summary(todo_all, left_all, grams if known and todo_all else None)
        if arcs:
            text += '<br>%d made as plain arcs, where a G2 curve does not fit' % arcs
        if unread:
            text += '<br><b>Check:</b> could not measure %d inside corner%s. Make sure your bit fits.' % (unread, '' if unread == 1 else 's')
        self.note(inputs, '<br>'.join([text] + failed))
        if not todo_all and not preview:
            raise ValueError('No corner here can be rounded. ' + ' '.join(failed + ['%d left sharp: %s.' % (n, w) for w, n in left_all.items()]))
