"""KTools Standoff: goBILDA standoffs or square beam between two plates, from hole edges on one plate.

For each picked hole, rays beside the hole run along its axis to find the facing plate. core.standoff picks
the part that is never longer than the gap, the screws, and a printed shim when the part is well short.
"""
import math
import adsk.core
import adsk.fusion
from . import common
from .common import MM, add_dd, add_len, dd_value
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


def _hits(centre, n, radius):
    """Hits (t mm along n from the hole centre, body key) for RAYS rays just outside the hole."""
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
            p = _v(pts.item(i))
            hits.append((_dot(_add(p, start, -1), n) - back, body.entityToken))
        rays.append(sorted(hits))
    return rays


class StandoffCommand(common.Command):
    ID, NAME, ICON = 'KToolsStandoff', 'Standoff', 'standoff'
    DELAY = 0.30
    TIP = 'Place goBILDA standoffs or square beam between two plates, with screws and a shim where needed.'

    def build(self, command, inputs):
        tip = common.tip
        self.hw = fits.load()
        self.parts = {k: v for k, v in self.hw['standoffs'].items() if not k.startswith('_')}
        sel = inputs.addSelectionInput('holes', 'Holes', 'Pick round hole edges on one plate')
        sel.addSelectionFilter('CircularEdges')
        sel.setSelectionLimits(1, 0)
        tip(add_dd(inputs, 'part', 'Part', list(self.parts), next(iter(self.parts)), icons='part'), 'Lengths come from config/hardware.json.')
        common.add_bool(inputs, 'flip', 'Flip direction', False)
        g = common.group(inputs, 'g_fit', 'Fit', expanded=False)
        add_len(g, 'shim_at', 'Shim when short by more than', 0.5)
        common.add_bool(g, 'stack', 'Allow two parts end to end', False)
        add_len(g, 'engage', 'Thread into each end', 6)
        common.add_footer(inputs, '', 3)
        self.changed(inputs, None)

    def _read(self, inputs):
        f = lambda k: common.find_input(inputs, k)
        name = dd_value(f('part'))
        return dict(name=name, part=self.parts[name], flip=bool(f('flip').value), shim_at=f('shim_at').value / MM,
                    stack=bool(f('stack').value), engage=f('engage').value / MM)

    def valid(self, inputs):
        a = self._read(inputs)
        return common.find_input(inputs, 'holes').selectionCount > 0 and a['shim_at'] >= 0 and a['engage'] > 0

    def _edges(self, inputs):
        """Picked circular edges, one per hole axis (top and bottom edges of one hole count once)."""
        sel = common.find_input(inputs, 'holes')
        out = []
        for i in range(sel.selectionCount):
            edge = sel.selection(i).entity
            c, n, r = _axis(edge)
            if any(abs(_dot(_cross(_add(c, c0, -1), n0), _cross(_add(c, c0, -1), n0))) < 0.25 for c0, n0, _ in out):
                continue
            out.append((c, n, r))
        return out

    def _results(self, inputs):
        a = self._read(inputs)
        part = a['part']
        stock = self.hw['screws'][part['thread']]
        out = []
        for k, (c, n, r) in enumerate(self._edges(inputs), 1):
            rays = _hits(c, n, r)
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
                ch = standoff.choose(m['gap'], part['lengths'], a['shim_at'], a['stack'])
            except standoff.StandoffError as e:
                out.append(dict(error='Hole %d: %s.' % (k, e)))
                continue
            first = ch['parts'][0]
            last = ch['parts'][-1]
            near, w1 = standoff.screw(stock, m['a'][1] - m['a'][0], 0.0, a['engage'], first)
            far, w2 = standoff.screw(stock, m['b'][1] - m['b'][0], ch['shim'], a['engage'], last)
            warns = ['Hole %d: %s.' % (k, w) for w in {w1, w2} if w]
            out.append(dict(choice=ch, screws=(near, far), gap=m['gap'], centre=c, dir=d, m=m, warnings=warns))
        return out

    def changed(self, inputs, changed_input):
        if common.find_input(inputs, 'holes').selectionCount == 0:
            self.note(inputs, 'Pick the hole edges on one plate.')
            return
        try:
            self.note(inputs, standoff.summary(self._results(inputs)))
        except Exception as e:
            self.note(inputs, common.support.inline(self.NAME, 'measuring the gaps', e))

    def execute(self, inputs, preview):
        a = self._read(inputs)
        results = self._results(inputs)
        good = [r for r in results if 'choice' in r]
        if not good:
            raise ValueError(' '.join(r['error'] for r in results) or 'Pick the hole edges on one plate.')
        part = a['part']
        head = self.hw['fasteners'][part['thread']]['head']
        thread = float(part['thread'][1:])
        clear = fits.sizes(self.hw, part['thread'], 'Clearance', '3D print')[0]['dia']
        tb = adsk.fusion.TemporaryBRepManager.get()
        union = adsk.fusion.BooleanTypes.UnionBooleanType
        minus = adsk.fusion.BooleanTypes.DifferenceBooleanType
        made = []

        def cyl(p0, p1, dia):
            return tb.createCylinderOrCone(_pt(p0), dia * MM / 2, _pt(p1), dia * MM / 2)

        def prism(p0, p1, d, u):
            mid = _add(p0, p1)
            mid = tuple(x / 2 for x in mid)
            length = math.sqrt(_dot(_add(p1, p0, -1), _add(p1, p0, -1)))
            box = adsk.core.OrientedBoundingBox3D.create(_pt(mid), _vec(d), _vec(u), length * MM, part['size'] * MM, part['size'] * MM)
            return tb.createBox(box)

        def outline(p0, p1, d, u):
            return cyl(p0, p1, part['size']) if part['shape'] == 'round' else prism(p0, p1, d, u)

        for r in good:
            c, d, m, ch = r['centre'], r['dir'], r['m'], r['choice']
            u = _perp(d)
            at = lambda t: _add(c, d, t)
            t = m['a'][1]
            for L in ch['parts']:
                made.append((outline(at(t), at(t + L), d, u), '%s %g mm' % (a['name'].split()[0], L)))
                t += L
            if ch['shim']:
                s = outline(at(t), at(m['b'][0]), d, u)
                tb.booleanOperation(s, cyl(at(t - 1), at(m['b'][0] + 1), clear), minus)
                made.append((s, 'Shim %s mm' % standoff._mm(ch['shim'])))
            for length, face, sign in ((r['screws'][0], m['a'][0], 1), (r['screws'][1], m['b'][1], -1)):
                if not length:
                    continue
                body = cyl(at(face), at(face + sign * length), thread)
                tb.booleanOperation(body, cyl(at(face - sign * head['height']), at(face), head['dia']), union)
                made.append((body, '%s x %g' % (part['thread'], length)))

        occ = common.new_component('Standoffs')
        comp = occ.component
        comp.attributes.add('KTools', 'standoff', a['name'])
        if common.design().designType == adsk.fusion.DesignTypes.ParametricDesignType:
            base = comp.features.baseFeatures.add()
            base.startEdit()
            for body, name in made:
                comp.bRepBodies.add(body, base).name = name
            base.finishEdit()
        else:
            for body, name in made:
                comp.bRepBodies.add(body).name = name
        self.note(inputs, standoff.summary(results))
