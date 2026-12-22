"""KTools Standoff: goBILDA standoffs or square beam between two plates, from hole edges on one plate.

For each picked hole, rays beside the hole run along its axis to find the facing plate. core.standoff picks the
goBILDA part that is never longer than the gap and gives its shape. Every part number is one component, copied to
each hole (so the parts list counts them) and rigidly jointed to the plates.
"""
import math
import adsk.core
import adsk.fusion
from . import common
from .common import MM, add_dd, dd_value
from ..core import fits, standoff

RAYS = 4
OFFSET = 0.5      # mm outside the hole edge, where the part's end face sits on the plate


def _v(p):
    return (p.x / MM, p.y / MM, p.z / MM)


def _add(a, b, k=1.0):
    return tuple(x + k * y for x, y in zip(a, b))


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a):
    n = math.sqrt(_dot(a, a))
    return tuple(x / n for x in a)


def _perp(n):
    """Any unit vector at right angles to n."""
    return _unit(_cross(n, (1, 0, 0) if abs(n[0]) < 0.9 else (0, 1, 0)))


def _pt(p):
    return adsk.core.Point3D.create(p[0] * MM, p[1] * MM, p[2] * MM)


def _vec(p):
    return adsk.core.Vector3D.create(p[0], p[1], p[2])


def _ours(body):
    try:
        return body.parentComponent.attributes.itemByName('KTools', 'standoff') is not None
    except Exception:
        return False


def _axis(edge):
    """(centre mm, unit normal, radius mm) of a circular edge, in model space."""
    g = edge.geometry
    return _v(g.center), _unit((g.normal.x, g.normal.y, g.normal.z)), g.radius / MM


def _along(edge, n):
    """Direction for a square beam's sides: the longest straight edge of the plate face around the hole."""
    best = None
    try:
        for face in edge.faces:
            if not adsk.core.Plane.cast(face.geometry):
                continue
            for e in face.edges:
                if adsk.core.Line3D.cast(e.geometry) and (best is None or e.length > best[0]):
                    d = _add(_v(e.endVertex.geometry), _v(e.startVertex.geometry), -1)
                    if abs(_dot(_unit(d), n)) < 0.01:
                        best = (e.length, _unit(d))
    except Exception as err:
        common.support.record('Standoff', 'Lining up', 'Could not line the part up with the plate.', str(err))
    return best[1] if best else _perp(n)


def _hits(centre, n, radius, bodies):
    """Hits (t mm along n from the hole centre, body key) for RAYS rays just outside the hole.
    Fills bodies with body key -> body."""
    root = common.design().rootComponent
    u = _perp(n)
    w = _cross(n, u)
    r = radius + OFFSET
    back = standoff.REACH + 50.0
    rays = []
    for k in range(RAYS):
        a = 2 * math.pi * k / RAYS
        side = _add(_add((0, 0, 0), u, r * math.cos(a)), w, r * math.sin(a))
        start = _add(_add(centre, side), n, -back)
        pts = adsk.core.ObjectCollection.create()
        faces = root.findBRepUsingRay(_pt(start), _vec(n), adsk.fusion.BRepEntityTypes.BRepFaceEntityType, -1.0, True, pts)
        hits = []
        for i in range(faces.count if faces else 0):
            body = adsk.fusion.BRepFace.cast(faces.item(i)).body
            if _ours(body):
                continue
            key = body.entityToken
            bodies[key] = body
            hits.append((_dot(_add(_v(pts.item(i)), start, -1), n) - back, key))
        rays.append(sorted(hits))
    return rays


def _solid(part, length):
    """core.standoff.shape as one temporary body, standing on the origin along +Z."""
    tb = adsk.fusion.TemporaryBRepManager.get()
    kind = adsk.fusion.BooleanTypes

    def make(op):
        if op[0] == 'box':
            side, high = op[1] * MM, op[2] * MM
            return tb.createBox(adsk.core.OrientedBoundingBox3D.create(
                _pt((0, 0, op[2] / 2.0)), _vec((1, 0, 0)), _vec((0, 1, 0)), side, side, high))
        _, p0, r0, p1, r1 = op
        return tb.createCylinderOrCone(_pt(p0), r0 * MM, _pt(p1), r1 * MM)

    add, cut = standoff.shape(part, length)
    body = make(add[0])
    for ops, how in ((add[1:], kind.UnionBooleanType), (cut, kind.DifferenceBooleanType)):
        for op in ops:
            if not tb.booleanOperation(body, make(op), how):
                raise ValueError('Fusion could not build the %g mm part.' % length)
    return body


def _parts():
    """goBILDA parts KTools already made in this design: part number -> component."""
    out = {}
    for comp in common.design().allComponents:
        at = comp.attributes.itemByName('KTools', 'standoff')
        if at:
            out.setdefault(at.value, comp)
    return out


def _name(comp, number, name):
    try:
        comp.name = name
    except Exception:                    # another component already has it
        comp.name = '%s %s' % (name, number)


def _place(root, parts, number, title, part, length, matrix):
    """One copy of a goBILDA part. The component is made once per design and reused, so the parts list counts copies."""
    name = standoff.name(part, length)
    if number in parts:
        if parts[number].name == number:     # made by an older KTools, which used part numbers as names
            _name(parts[number], number, name)
        return root.occurrences.addExistingComponent(parts[number], matrix)
    occ = root.occurrences.addNewComponent(matrix)
    comp = occ.component
    _name(comp, number, name)
    comp.partNumber = number
    comp.description = 'goBILDA %s, %g mm' % (title, length)
    body = _solid(part, length)
    if common.design().designType == adsk.fusion.DesignTypes.ParametricDesignType:
        base = comp.features.baseFeatures.add()
        base.startEdit()
        try:
            comp.bRepBodies.add(body, base).name = name
        finally:
            base.finishEdit()
    else:
        comp.bRepBodies.add(body).name = name
    comp.attributes.add('KTools', 'standoff', number)
    parts[number] = comp
    return occ


def _join(root, occ, other):
    """Rigid as-built joint: nothing moves. A plate that is a loose body in the top level has no occurrence to
    joint to, so the part is grounded there instead."""
    if other is None:
        occ.isGrounded = True
        return
    try:
        occ.isGroundToParent = False     # newer Fusion pins new parts to their parent, which would fight the joint
    except Exception:
        pass
    joints = root.asBuiltJoints
    joints.add(joints.createInput(occ, other, None))


class StandoffCommand(common.Command):
    ID, NAME, ICON = 'KToolsStandoff', 'Standoff', 'standoff'
    DELAY = 0.30
    TIP = 'Place goBILDA standoffs or square beam between two plates and joint them in place.'

    def build(self, command, inputs):
        tip = common.tip
        self.hw = fits.load()
        self.measured = {}
        self.parts = {k: v for k, v in self.hw['standoffs'].items() if not k.startswith('_')}
        sel = inputs.addSelectionInput('holes', 'Holes', 'Pick round hole edges on one plate')
        sel.addSelectionFilter('CircularEdges')
        sel.setSelectionLimits(1, 0)
        tip(add_dd(inputs, 'part', 'Part', list(self.parts), next(iter(self.parts)), icons='part'), 'Lengths come from config/hardware.json.')
        common.add_bool(inputs, 'flip', 'Flip direction', False)
        common.add_bool(inputs, 'stack', 'Allow two parts', False)
        common.add_bool(inputs, 'joint', 'Joint to the plates', True)
        common.add_footer(inputs, '', 3)
        self.changed(inputs, None)

    def _read(self, inputs):
        f = lambda k: common.find_input(inputs, k)
        name = dd_value(f('part'))
        return dict(name=name, part=self.parts[name], flip=bool(f('flip').value), stack=bool(f('stack').value),
                    joint=bool(f('joint').value))

    def valid(self, inputs):
        return common.find_input(inputs, 'holes').selectionCount > 0

    def _edges(self, inputs):
        """Picked circular edges, one per hole axis (top and bottom edges of one hole count once)."""
        sel = common.find_input(inputs, 'holes')
        out = []
        for i in range(sel.selectionCount):
            edge = sel.selection(i).entity
            c, n, r = _axis(edge)
            if any(abs(_dot(_cross(_add(c, c0, -1), n0), _cross(_add(c, c0, -1), n0))) < 0.25 for c0, n0, _, _ in out):
                continue
            out.append((c, n, r, edge))
        return out

    def _rays(self, c, n, r):
        """_hits for one hole, kept while the dialog is open so other settings do not search the whole design again."""
        rays, bodies = self.measured.get((c, n, r), (None, {}))
        if rays is None or not all(b.isValid for b in bodies.values()):
            bodies = {}
            rays = _hits(c, n, r, bodies)
            self.measured[(c, n, r)] = rays, bodies
        return rays, bodies

    def _results(self, inputs):
        a = self._read(inputs)
        out = []
        for k, (c, n, r, edge) in enumerate(self._edges(inputs), 1):
            rays, bodies = self._rays(c, n, r)
            ahead = standoff.measure(rays)
            behind = standoff.measure([[(-t, b) for t, b in reversed(ray)] for ray in rays])
            opts = [(m, d) for m, d in ((ahead, n), (behind, tuple(-x for x in n))) if m]
            if not opts:
                out.append(dict(error='Hole %d: no facing plate within %g mm.' % (k, standoff.REACH)))
                continue
            opts.sort(key=lambda o: o[0]['gap'])
            if a['flip']:
                if len(opts) < 2:
                    out.append(dict(error='Hole %d: no plate on the flipped side.' % k))
                    continue
                opts.reverse()
            m, d = opts[0]
            try:
                ch = standoff.choose(m['gap'], a['part']['lengths'], a['stack'])
            except standoff.StandoffError as e:
                out.append(dict(error='Hole %d: %s.' % (k, e)))
                continue
            out.append(dict(hole=k, choice=ch, gap=m['gap'], start=_add(c, d, m['a'][1]), dir=d, side=_along(edge, d),
                            near=edge.body.assemblyContext, far=bodies[m['b_body']].assemblyContext))
        return out

    def changed(self, inputs, changed_input):
        if common.find_input(inputs, 'holes').selectionCount == 0:
            self.note(inputs, 'Pick the hole edges on one plate.')
            return
        try:
            self.note(inputs, standoff.summary(self._results(inputs), self._read(inputs)['part']))
        except Exception as e:
            self.note(inputs, common.support.inline(self.NAME, 'measuring the gaps', e))

    def execute(self, inputs, preview):
        a = self._read(inputs)
        if not preview:
            self.measured = {}                   # OK always measures afresh
        results = self._results(inputs)          # every pick is read here, before the model changes
        good = [r for r in results if 'choice' in r]
        if not good:
            raise ValueError(' '.join(r['error'] for r in results) or 'Pick the hole edges on one plate.')
        part, title = a['part'], a['name'].split(' (')[0]
        root = common.design().rootComponent
        joints = []
        parts = _parts()
        tied = []                                # paths of far plates already held by one standoff
        for r in good:
            x, z, at, prev = r['side'], r['dir'], r['start'], r['near']
            for L in r['choice']['parts']:
                m = adsk.core.Matrix3D.create()
                m.setWithCoordinateSystem(_pt(at), _vec(x), _vec(_cross(z, x)), _vec(z))
                occ = _place(root, parts, standoff.sku(part, L), title, part, L, m)
                joints.append((occ, prev))
                at, prev = _add(at, z, L), occ
            # One joint holds the far plate; more would only repeat it. Not across a leftover gap.
            far, near = r['far'], r['near']
            path = far.fullPathName if far else ''
            if far and path != (near.fullPathName if near else '') and path not in tied and r['choice']['short'] <= standoff.SHORT_WARN:
                joints.append((prev, far))
                tied.append(path)
        if a['joint'] and not preview:
            try:
                for occ, other in joints:
                    _join(root, occ, other)
            except Exception as err:
                common.support.record(self.NAME, 'Joints', 'The parts are in place but not all are jointed.', str(err))
                common.ui().messageBox('The parts are in place, but Fusion refused a joint: %s\nJoint or ground them yourself.' % err,
                                       'KTools Standoff')
        self.note(inputs, standoff.summary(results, part))
