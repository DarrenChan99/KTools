"""KTools Wheel Mold: a printable two-part or peel-off mold around any wheel body, with a cast-in gear insert.

Works from the body's own shape: the axis is the largest flat face, the insert is the hole that runs straight
through the centre, and a slice-by-slice check says whether the wheel lifts out, twists out or locks.
core.mold holds every number and error; this file only measures the body and builds the parts.
Spec: design/mold-spec.md. Not yet run inside Fusion.
"""
import math
import adsk.core
import adsk.fusion
from . import common
from .common import MM, add_dd, add_len, dd_value
from ..core import fits, mold
from ..core.mold import MoldError

CUTS = 6            # slices for the centre hole and the release check
SAMPLES = 24        # release sample points per slice
INSET = 0.3         # mm inside the surface for release samples


def _p(x, y, z):
    return adsk.core.Point3D.create(x * MM, y * MM, z * MM)


class _Frame(object):
    """Wheel frame in mm: origin on the bottom face at the axis, z up out of the pour side."""

    def __init__(self, o, u, v, w):
        self.o, self.u, self.v, self.w = o, u, v, w

    def model(self, x, y, z):
        return adsk.core.Point3D.create(*[(self.o[i] + x * self.u[i] + y * self.v[i] + z * self.w[i]) * MM for i in range(3)])

    def local(self, p):
        d = [p.x / MM - self.o[0], p.y / MM - self.o[1], p.z / MM - self.o[2]]
        return tuple(sum(d[i] * a[i] for i in range(3)) for a in (self.u, self.v, self.w))

    def matrix(self):
        """Local (mm, as cm units scaled) to model transform."""
        m = adsk.core.Matrix3D.create()
        vec = lambda a: adsk.core.Vector3D.create(*a)
        m.setWithCoordinateSystem(adsk.core.Point3D.create(*[c * MM for c in self.o]), vec(self.u), vec(self.v), vec(self.w))
        return m


def _unit(a):
    n = math.sqrt(sum(x * x for x in a))
    return tuple(x / n for x in a)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _measure(body, flip):
    """Frame, radius, height, centre-hole loop (or the MoldError) and release verdict of a wheel body."""
    faces = []
    for f in body.faces:
        if f.geometry.surfaceType == adsk.core.SurfaceTypes.PlaneSurfaceType:
            ok, n = f.evaluator.getNormalAtPoint(f.pointOnFace)
            faces.append((f.area, (n.x, n.y, n.z), f))
    down = mold.axis([(a, n) for a, n, _ in faces])
    face = next(f for a, n, f in faces if n == down)
    w = tuple(x if flip else -x for x in down)
    u = _unit(_cross(w, (1, 0, 0) if abs(w[0]) < 0.9 else (0, 1, 0)))
    v = _cross(w, u)
    box = common.app().measureManager.getOrientedBoundingBox(body, adsk.core.Vector3D.create(*w), adsk.core.Vector3D.create(*u))
    cm = body.physicalProperties.centerOfMass
    c = (cm.x / MM, cm.y / MM, cm.z / MM)
    H = box.length / MM
    o = tuple(c[i] - w[i] * H / 2 for i in range(3))
    fr = _Frame(o, u, v, w)
    if flip:        # bottom is now the face opposite the largest flat face
        p = fr.local(face.pointOnFace)
        fr.o = tuple(fr.o[i] + w[i] * (p[2] - H) for i in range(3))
    R = max(box.width, box.height) / MM / 2
    tb = adsk.fusion.TemporaryBRepManager.get()
    levels = [H * (k + 0.5) / CUTS for k in range(CUTS)]
    loops_by_level = []
    for z in levels:
        plane = adsk.core.Plane.create(fr.model(0, 0, z), adsk.core.Vector3D.create(*w))
        loops_by_level.append(_loops(tb.planeIntersection(body, plane), fr))
    try:
        hole = mold.centre_hole(loops_by_level)
    except MoldError as e:
        hole = e
    inside_t = (adsk.fusion.PointContainment.PointInsidePointContainment, adsk.fusion.PointContainment.PointOnPointContainment)
    inside = lambda x, y, z: body.pointContainment(fr.model(x, y, z)) in inside_t
    samples = []
    for z, loops in zip(levels, loops_by_level):
        pts = [p for l in loops for p in l]
        for p0, p1 in [(pts[i], pts[(i + 1) % len(pts)]) for i in range(0, len(pts), max(1, len(pts) // SAMPLES))]:
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]
            L = math.hypot(dx, dy) or 1
            for s in (1, -1):
                q = (p0[0] - s * dy / L * INSET, p0[1] + s * dx / L * INSET, z)
                if inside(*q):
                    samples.append(q)
                    break
    rel = mold.release(samples, inside, levels)
    ring = [((R - mold.MIN_WALL / 2) * math.cos(math.pi * k / 36), (R - mold.MIN_WALL / 2) * math.sin(math.pi * k / 36)) for k in range(72)]
    open_tips = not all(inside(x, y, H / 2) for x, y in ring)    # no solid tread: the ring leaves a skin at the tips
    return dict(frame=fr, R=R, H=H, hole=hole, rel=rel, open_tips=open_tips)


def _loops(wires_body, fr):
    """Closed loops in a plane-intersection body, as local (x, y) mm points."""
    tb = adsk.fusion.TemporaryBRepManager.get()
    out = []
    if wires_body is None:
        return out
    for wire in wires_body.wires:
        try:
            faces = tb.createFaceFromPlanarWires([wire])
        except Exception:
            continue
        for face in faces.faces:
            for loop in face.loops:
                pts = []
                for ce in loop.coEdges:
                    ev = ce.edge.evaluator
                    ok, t0, t1 = ev.getParameterExtents()
                    ok, strokes = ev.getStrokes(t0, t1, 0.005)
                    seg = [fr.local(p)[:2] for p in strokes]
                    pts += (seg[::-1] if ce.isOpposedToEdge else seg)[:-1]
                out.append(pts)
    return out


class MoldCommand(common.Command):
    ID, NAME, ICON = 'KToolsMold', 'Wheel Mold', 'mold'
    RELEASED = False          # not run in Fusion yet: hidden until a first real build passes
    DELAY = 0.30
    TIP = 'Make a printable two-part or peel-off mold around a wheel body, with a cast-in gear insert for the shaft.'

    def build(self, command, inputs):
        tip = common.tip
        self.hw = fits.load()
        self.cache = {}
        sel = inputs.addSelectionInput('wheel', 'Wheel', 'Pick the wheel body')
        sel.addSelectionFilter('SolidBodies')
        sel.setSelectionLimits(1, 1)
        add_dd(inputs, 'type', 'Mold type', list(mold.TYPES), mold.TYPES[0])
        add_dd(inputs, 'insert', 'Insert', list(mold.INSERTS), mold.INSERTS[0])
        ins = inputs.addSelectionInput('insert_body', 'Insert body', 'Pick the insert body')
        ins.addSelectionFilter('SolidBodies')
        ins.setSelectionLimits(0, 1)
        common.add_bool(inputs, 'flip', 'Flip pour side', False)
        g = common.group(inputs, 'g_walls', 'Walls')
        add_len(g, 'wall', 'Ring wall', 4)
        add_len(g, 'base', 'Base', 5)
        add_len(g, 'skin', 'Skin', 1.2)
        g = common.group(inputs, 'g_screws', 'Screws')
        common.add_spin(g, 'screws', 'Count', 3, 12, 1, 4)
        sizes = [k for k in self.hw['screws'] if not k.startswith('_')]
        tip(add_dd(g, 'size', 'Size', sizes, sizes[0]), 'Lengths come from config/hardware.json.')
        g = common.group(inputs, 'g_insert', 'Insert')
        add_dd(g, 'shaft', 'Shaft', list(mold.SHAFTS), mold.SHAFTS[0])
        add_len(g, 'fit', 'Fit allowance', 0.2)
        common.add_footer(inputs, '', 3)
        self.changed(inputs, None)

    def _read(self, inputs):
        f = lambda k: common.find_input(inputs, k)
        return dict(type=dd_value(f('type')), insert=dd_value(f('insert')), flip=bool(f('flip').value),
                    wall=f('wall').value / MM, base=f('base').value / MM, skin=f('skin').value / MM,
                    screws=int(f('screws').value), size=dd_value(f('size')), shaft=dd_value(f('shaft')), fit=f('fit').value / MM)

    def _shapes(self, inputs, a):
        """Show only what the chosen mold type and insert use."""
        f = lambda k: common.find_input(inputs, k)
        two = a['type'] == mold.TYPES[0]
        f('wall').isVisible = f('base').isVisible = two
        f('skin').isVisible = not two
        f('g_screws').isVisible = two
        f('insert_body').isVisible = a['insert'] == mold.INSERTS[1]
        f('g_insert').isVisible = a['insert'] != mold.INSERTS[2]

    def _plan(self, inputs):
        """Everything execute needs, or MoldError with the message for the info line."""
        a = mold.check(self._read(inputs))
        sel = common.find_input(inputs, 'wheel')
        if sel.selectionCount == 0:
            raise MoldError('Pick the wheel body')
        body = adsk.fusion.BRepBody.cast(sel.selection(0).entity)
        key = (body.entityToken, a['flip'])
        if key not in self.cache:          # slicing and the release check run once per pick, not per spinner tick
            self.cache = {key: _measure(body, a['flip'])}
        m = self.cache[key]
        if a['insert'] == mold.INSERTS[0]:
            if isinstance(m['hole'], MoldError):
                raise m['hole']
            mold.hole_fits(m['hole'], a['shaft'], a['fit'])
        if a['insert'] == mold.INSERTS[1] and common.find_input(inputs, 'insert_body').selectionCount == 0:
            raise MoldError('Pick the insert body, or choose another Insert')
        lay = mold.layout(m['R'], m['H'], a, self.hw) if a['type'] == mold.TYPES[0] else None
        text = mold.summary(m['R'], m['H'], m['rel'], a['type'], lay, a['size'], m['open_tips'])
        return dict(a=a, body=body, m=m, lay=lay, text=text)

    def valid(self, inputs):
        try:
            self._plan(inputs)
            return True
        except Exception:
            return False

    def changed(self, inputs, changed_input):
        self._shapes(inputs, self._read(inputs))
        try:
            self.note(inputs, self._plan(inputs)['text'])
        except MoldError as e:
            self.note(inputs, '%s.' % e)
        except Exception as e:
            self.note(inputs, common.support.inline(self.NAME, 'measuring the wheel', e))

    # --- build (not yet run in Fusion) ----------------------------------------------------------------------

    def execute(self, inputs, preview):
        plan = self._plan(inputs)
        a, m, lay = plan['a'], plan['m'], plan['lay']
        fr, R, H = m['frame'], m['R'], m['H']
        tb = adsk.fusion.TemporaryBRepManager.get()
        B = adsk.fusion.BooleanTypes
        to_local = fr.matrix()
        to_local.invert()

        def local(body):
            c = tb.copy(body)
            tb.transform(c, to_local)
            return c

        def op(a_, b_, kind):
            tb.booleanOperation(a_, b_, kind)
            return a_

        def cyl(r, z0, z1, x=0.0, y=0.0):
            return tb.createCylinderOrCone(_p(x, y, z0), r * MM, _p(x, y, z1), r * MM)

        def box(cx, cy, z0, z1, length, width, ang):
            t = math.radians(ang)
            ob = adsk.core.OrientedBoundingBox3D.create(_p(cx, cy, (z0 + z1) / 2), adsk.core.Vector3D.create(math.cos(t), math.sin(t), 0),
                                                        adsk.core.Vector3D.create(-math.sin(t), math.cos(t), 0), length * MM, width * MM, (z1 - z0) * MM)
            return tb.createBox(ob)

        def shaft(extra, z0, z1, round_=False):
            """Shaft prism: hex from three boxes, clipped by a circle for REX."""
            if round_ or a['shaft'] == '8 mm round':
                return cyl(mold.inradius(mold.shaft_polygon(a['shaft'], extra)) if round_ else 4.0 + extra, z0, z1)
            flat = (5.0 if a['shaft'] == 'REV 5 mm hex' else 7.0) + 2 * extra
            s = box(0, 0, z0, z1, 3 * flat, flat, 0)
            for ang in (60, 120):
                op(s, box(0, 0, z0, z1, 3 * flat, flat, ang), B.IntersectionBooleanType)
            if a['shaft'] == 'goBILDA 8 mm REX':
                op(s, cyl(4.0 + extra, z0, z1), B.IntersectionBooleanType)
            return s

        wheel = local(plan['body'])
        made = []
        insert = None
        if a['insert'] == mold.INSERTS[0]:
            hr = max(math.hypot(x, y) for x, y in m['hole']) + 0.01
            fill = op(cyl(hr, 0, H), tb.copy(wheel), B.DifferenceBooleanType)
            for lump in fill.lumps:     # keep the piece on the axis: other gaps inside hr are not the hole
                piece = tb.copy(lump)
                if piece.pointContainment(_p(0, 0, H / 2)) == adsk.fusion.PointContainment.PointInsidePointContainment:
                    fill = piece
                    break
            insert = op(fill, shaft(a['fit'], -1, H + 1), B.DifferenceBooleanType)
        elif a['insert'] == mold.INSERTS[1]:
            insert = local(common.find_input(inputs, 'insert_body').selection(0).entity)
        cavity = tb.copy(wheel)
        if insert is not None:
            op(cavity, tb.copy(insert), B.UnionBooleanType)
            made.append((insert, 'Insert'))
        twist = m['rel']['kind'] == 'twist'
        post_h = H

        if lay:
            base = cyl(lay['base_r'], 0, H)
            op(base, tb.copy(cavity), B.DifferenceBooleanType)
            plate = cyl(lay['ring_out'], -a['base'], 0)
            flange = cyl(lay['ring_out'], 0, lay['flange'])
            for ang, (x, y) in zip(lay['angles'], lay['screws']):
                L = lay['pitch_r'] - lay['ring_out'] + lay['tab_w'] / 2 + 1
                mid = lay['ring_out'] - 1 + L / 2
                cx, cy = mid * math.cos(math.radians(ang)), mid * math.sin(math.radians(ang))
                op(plate, box(cx, cy, -a['base'], 0, L, lay['tab_w'], ang), B.UnionBooleanType)
                op(flange, box(cx, cy, 0, lay['flange'], L, lay['tab_w'], ang), B.UnionBooleanType)
            for x, y in lay['screws']:
                op(plate, cyl(lay['tap'] / 2, -a['base'] - 1, 1, x, y), B.DifferenceBooleanType)
                op(flange, cyl(lay['clear'] / 2, -1, lay['flange'] + 1, x, y), B.DifferenceBooleanType)
            op(base, plate, B.UnionBooleanType)
            if insert is not None:
                op(base, shaft(0.0, 0, post_h, round_=twist), B.UnionBooleanType)
            ring = op(cyl(lay['ring_out'], 0, H), cyl(R, -1, H + 1), B.DifferenceBooleanType)
            op(ring, op(flange, cyl(R, -1, H + 1), B.DifferenceBooleanType), B.UnionBooleanType)
            made += [(base, 'Mold base'), (ring, 'Mold ring')]

        to_model = fr.matrix()
        for body, _ in made:
            tb.transform(body, to_model)
        occ = common.new_component('Wheel Mold', parent=common.design().rootComponent)
        comp = occ.component
        comp.attributes.add('KTools', 'mold', a['type'])
        peel = None
        if not lay:
            tb.transform(cavity, to_model)
            peel = cavity
        param = common.design().designType == adsk.fusion.DesignTypes.ParametricDesignType
        base_f = comp.features.baseFeatures.add() if param else None
        if base_f:
            base_f.startEdit()
        added = {}
        for body, name in made + ([(peel, 'Peel-off mold')] if peel else []):
            b = comp.bRepBodies.add(body, base_f) if base_f else comp.bRepBodies.add(body)
            b.name = name
            added[name] = b
        if base_f:
            base_f.finishEdit()
            added = {b.name: b for b in comp.bRepBodies}
        if peel:
            post_body = None
            if insert is not None:
                post_body = shaft(0.0, -a['skin'], H, round_=twist)
                tb.transform(post_body, to_model)
            self._shell(comp, added['Peel-off mold'], fr, H, a, post_body)
        self.note(inputs, plan['text'])

    def _shell(self, comp, body, fr, H, a, post):
        """Peel-off: shell the cavity outward with the top faces open, then join the centre post."""
        top = adsk.core.ObjectCollection.create()
        for f in body.faces:
            if f.geometry.surfaceType != adsk.core.SurfaceTypes.PlaneSurfaceType:
                continue
            ok, n = f.evaluator.getNormalAtPoint(f.pointOnFace)
            if abs(fr.local(f.pointOnFace)[2] - H) < 1e-3 and n.x * fr.w[0] + n.y * fr.w[1] + n.z * fr.w[2] > 0.99:
                top.add(f)
        if top.count == 0:
            raise MoldError('The wheel has no flat top to pour into: try Flip pour side')
        shells = comp.features.shellFeatures
        si = shells.createInput(top, False)
        si.insideThickness = adsk.core.ValueInput.createByReal(0)
        si.outsideThickness = adsk.core.ValueInput.createByReal(a['skin'] * MM)
        shells.add(si)
        if post is None:
            return
        param = common.design().designType == adsk.fusion.DesignTypes.ParametricDesignType
        base_f = comp.features.baseFeatures.add() if param else None
        if base_f:
            base_f.startEdit()
        p = comp.bRepBodies.add(post, base_f) if base_f else comp.bRepBodies.add(post)
        if base_f:
            base_f.finishEdit()
            p = comp.bRepBodies.item(comp.bRepBodies.count - 1)
        ci = comp.features.combineFeatures.createInput(body, common.collection([p]))
        ci.operation = adsk.fusion.FeatureOperations.JoinFeatureOperation
        comp.features.combineFeatures.add(ci)
