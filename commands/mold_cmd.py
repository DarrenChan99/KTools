"""KTools Wheel Mold: a printable mold around any wheel body, with a cast-in gear insert for the shaft.

core.mold measures the wheel from its triangle mesh, picks the kind of mold and lists the build steps. This file reads
the dialog, hands over the mesh and carries the steps out with Fusion solids. The same steps are built and pulled apart
outside Fusion by tests/test_mold.py. Spec: design/mold-spec.md. Not yet run inside Fusion.
"""
import math
import adsk.core
import adsk.fusion
from . import common
from .common import MM, add_dd, add_len, dd_value
from ..core import fits, mold
from ..core.mold import MoldError

MESH_TOL = 0.03      # mm between the wheel and the triangles it is measured from


def _p(x, y, z):
    return adsk.core.Point3D.create(x * MM, y * MM, z * MM)


def _where(body):
    """(body in its own component's coordinates, matrix from there to the top level or None)."""
    occ = body.assemblyContext
    return (body.nativeObject or body, occ.transform2) if occ else (body, None)


def _key(body):
    """Changes when the body is edited or moved."""
    body, at = _where(body)
    return body.entityToken, body.revisionId, tuple(at.asArray()) if at else None


def _mesh(body):
    """(nodes in mm, triangles) of a body, in top-level coordinates."""
    body, at = _where(body)
    calc = body.meshManager.createMeshCalculator()
    calc.surfaceTolerance = MESH_TOL * MM
    m = calc.calculate()
    if not m or not m.triangleCount:
        raise MoldError('Fusion could not measure this body')
    c, i = list(m.nodeCoordinatesAsDouble), list(m.nodeIndices)
    pts = [c[k:k + 3] for k in range(0, len(c), 3)]
    if at:
        t = at.asArray()
        pts = [[sum(t[4 * r + q] * p[q] for q in range(3)) + t[4 * r + 3] for r in range(3)] for p in pts]
    return ([(x / MM, y / MM, z / MM) for x, y, z in pts],
            [tuple(i[k:k + 3]) for k in range(0, len(i), 3)])


class _Solids(object):
    """core.mold's solid operations, on Fusion temporary bodies."""

    def __init__(self):
        self.tb = adsk.fusion.TemporaryBRepManager.get()

    def cyl(self, r, z0, z1, x=0.0, y=0.0):
        return self.tb.createCylinderOrCone(_p(x, y, z0), r * MM, _p(x, y, z1), r * MM)

    def box(self, cx, cy, z0, z1, length, width, angle):
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        vec = adsk.core.Vector3D.create
        return self.tb.createBox(adsk.core.OrientedBoundingBox3D.create(
            _p(cx, cy, (z0 + z1) / 2), vec(c, s, 0), vec(-s, c, 0), length * MM, width * MM, (z1 - z0) * MM))

    def _op(self, a, b, kind, what):
        if not self.tb.booleanOperation(a, b, kind):
            raise MoldError('Fusion could not %s two shapes while building the mold' % what)
        return a

    def add(self, a, b):
        return self._op(a, b, adsk.fusion.BooleanTypes.UnionBooleanType, 'join')

    def cut(self, a, b):
        return self._op(a, b, adsk.fusion.BooleanTypes.DifferenceBooleanType, 'cut')

    def common(self, a, b):
        return self._op(a, b, adsk.fusion.BooleanTypes.IntersectionBooleanType, 'cross')

    def copy(self, a):
        return self.tb.copy(a)

    def at_axis(self, a, z):
        """Only the piece on the axis: other gaps in the hub are not the shaft hole."""
        if a.lumps.count > 1:
            inside = adsk.fusion.PointContainment.PointInsidePointContainment
            for lump in a.lumps:
                if lump.pointContainment(_p(0, 0, z)) == inside:
                    self.tb.deleteFaces(list(lump.faces), False)        # False: delete all the others
                    break
        return a


def _matrix(w):
    """From the wheel's own frame to the model."""
    m = adsk.core.Matrix3D.create()
    vec = lambda a: adsk.core.Vector3D.create(*a)
    m.setWithCoordinateSystem(_p(*w.o), vec(w.u), vec(w.v), vec(w.w))
    return m


class MoldCommand(common.Command):
    ID, NAME, ICON = 'KToolsMold', 'Wheel Mold', 'mold'
    RELEASED = False          # not run in Fusion yet: hidden until a first real build passes
    DELAY = 0.30
    TIP = 'Make a printable mold around any wheel body, with a cast-in gear insert for the shaft.'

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
        common.add_footer(inputs, '', 3, auto=False)
        self.changed(inputs, None)

    def _read(self, inputs):
        f = lambda k: common.find_input(inputs, k)
        return dict(type=dd_value(f('type')), insert=dd_value(f('insert')), flip=bool(f('flip').value),
                    wall=f('wall').value / MM, base=f('base').value / MM, skin=f('skin').value / MM,
                    screws=int(f('screws').value), size=dd_value(f('size')), shaft=dd_value(f('shaft')), fit=f('fit').value / MM)

    def _shapes(self, inputs, a):
        """Show only what the chosen mold type and insert use."""
        f = lambda k: common.find_input(inputs, k)
        f('wall').isVisible = f('base').isVisible = f('g_screws').isVisible = a['type'] != mold.PEEL
        f('skin').isVisible = a['type'] in (mold.AUTO, mold.PEEL)
        f('insert_body').isVisible = a['insert'] == mold.INSERTS[1]
        f('g_insert').isVisible = a['insert'] != mold.INSERTS[2]

    def _body(self, inputs, name):
        sel = common.find_input(inputs, name)
        return adsk.fusion.BRepBody.cast(sel.selection(0).entity) if sel.selectionCount else None

    def _plan(self, inputs):
        """(measured wheel, plan, wheel body, insert body or None), or MoldError with the message for the info line."""
        a = mold.check(self._read(inputs))
        body = self._body(inputs, 'wheel')
        if not body:
            raise MoldError('Pick the wheel body')
        # measuring and the release check run once per pick, not per spinner tick
        w = self._once('wheel', (_key(body), a['flip']), lambda: mold.Wheel(*_mesh(body), flip=a['flip']))
        own = self._body(inputs, 'insert_body') if a['insert'] == mold.INSERTS[1] else None
        size = None
        if own:
            pts = [w.local(p) for p in self._once('insert', _key(own), lambda: _mesh(own)[0])]
            size = dict(r=max(math.hypot(x, y) for x, y, _ in pts), z0=min(p[2] for p in pts), z1=max(p[2] for p in pts))
        return w, mold.plan(w, a, self.hw, size), body, own

    def _once(self, name, key, make):
        if self.cache.get(name, (None,))[0] != key:
            self.cache[name] = key, make()
        return self.cache[name][1]

    def valid(self, inputs):
        try:
            self._plan(inputs)
            return True
        except Exception:
            return False

    def changed(self, inputs, changed_input):
        self._shapes(inputs, self._read(inputs))
        try:
            self.note(inputs, self._plan(inputs)[1]['text'])
        except MoldError as e:
            self.note(inputs, '%s.' % e)
        except Exception as e:
            self.note(inputs, common.support.inline(self.NAME, 'measuring the wheel', e))

    # --- build (not yet run in Fusion) ----------------------------------------------------------------------

    def execute(self, inputs, preview):
        w, plan, wheel, own = self._plan(inputs)
        k = _Solids()
        out = _matrix(w)
        to_wheel = out.copy()
        to_wheel.invert()

        def local(body):
            body, at = _where(body)
            c = k.copy(body)
            if at:
                k.tb.transform(c, at)
            k.tb.transform(c, to_wheel)
            return c

        made = mold.build(k, w, plan, local(wheel), local(own) if own else None)
        occ = common.new_component('Wheel Mold', parent=common.design().rootComponent)
        comp = occ.component
        comp.attributes.add('KTools', 'mold', plan['kind'])

        def place(solids):
            for s in solids:
                k.tb.transform(s, out)
            return self._add(comp, solids)

        for (name, _), body in zip(made['parts'], place([s for _, s in made['parts']])):
            body.name = name
        if plan['kind'] == mold.PEEL:
            self._peel(comp, w, plan['a']['skin'], made, place)
        self.note(inputs, plan['text'])

    def _add(self, comp, solids):
        """Temporary solids as real bodies, in one base feature when the design keeps history."""
        if common.design().designType != adsk.fusion.DesignTypes.ParametricDesignType:
            return [comp.bRepBodies.add(s) for s in solids]
        base = comp.features.baseFeatures.add()
        base.startEdit()
        try:
            for s in solids:
                comp.bRepBodies.add(s, base)
        finally:
            base.finishEdit()
        return [base.bodies.item(i) for i in range(base.bodies.count)]

    def _peel(self, comp, w, skin, made, place):
        """Shell the cavity outward, open at the top, then join the centre post."""
        body = place([made['cavity']])[0]
        body.name = 'Peel-off mold'
        top = []
        for f in body.faces:
            if f.geometry.surfaceType == adsk.core.SurfaceTypes.PlaneSurfaceType:
                ok, n = f.evaluator.getNormalAtPoint(f.pointOnFace)
                p = f.pointOnFace
                z = w.local((p.x / MM, p.y / MM, p.z / MM))[2]
                if w.top == w.H and z > w.H - 0.01 and n.x * w.w[0] + n.y * w.w[1] + n.z * w.w[2] > 0.99:
                    top.append(f)
        shells = comp.features.shellFeatures
        si = shells.createInput(common.collection(top or [body]), False)
        si.outsideThickness = common.vreal(skin)
        try:
            common.check_health(shells.add(si), 'The skin')
        except Exception as e:
            raise MoldError('Fusion could not wrap a %g mm skin around this wheel: try a different Skin (%s)' % (skin, e))
        for solids, how in (([made['open']] if made['open'] else [], adsk.fusion.FeatureOperations.CutFeatureOperation),
                            ([made['post']] if made['post'] else [], adsk.fusion.FeatureOperations.JoinFeatureOperation)):
            if solids:
                ci = comp.features.combineFeatures.createInput(body, common.collection(place(solids)))
                ci.operation = how
                common.check_health(comp.features.combineFeatures.add(ci), 'The mold')
