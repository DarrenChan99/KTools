"""Delighten: the Delighten action of the Lighten dialog. Makes a plate solid again; screw, bearing and shaft holes stay open.

The result is a normal Fusion Delete Face step: delete it in the timeline and the pockets are back."""
import math
import adsk.core
import adsk.fusion
from . import common
from .common import MM
from .lighten_cmd import _curve_edge, _height, _native, _normal
from .smooth_cmd import _flat, _is_hole

SHAFT = 7.5                   # mm: a regular opening with its corners this close to the middle takes a hex or square shaft


def _is_opening(edges):
    """A hole that does a job: round, a slot, or a hex or square shaft hole. edges: KTools edges of one loop, in mm."""
    if all(e[0] in 'CA' for e in edges):                        # one circle, or a circle in pieces
        rounds = [(e[1], e[2]) if e[0] == 'C' else _circle(e) for e in edges]
        c, r = rounds[0]
        return all(math.dist(c, c2) < 0.02 and abs(r - r2) < 0.02 for c2, r2 in rounds)
    if any(e[0] == 'P' for e in edges):
        return False
    lines, arcs = [e for e in edges if e[0] == 'L'], [e for e in edges if e[0] == 'A']
    if len(lines) == 2 and len(arcs) == 2:                      # a slot: each end is half a circle
        return all(abs(math.dist(a[1], a[3]) - 2 * _circle(a)[1]) < 0.02 for a in arcs)
    corners = [p for e in lines for p in (e[1], e[2])]          # a goBILDA REX bore is a hexagon with round corners
    if len(lines) in (4, 6):
        mid = tuple(sum(q[k] for q in corners) / len(corners) for k in (0, 1))
        far = [math.dist(q, mid) for q in corners]
        return max(far) <= SHAFT and max(far) - min(far) < 0.05
    return False


def _circle(e):
    """(centre, radius) of an arc through three points."""
    from ..core.geom import arc_from_3pts
    a = arc_from_3pts(e[1], e[2], e[3])
    return ((a[0], a[1]), a[2]) if a else ((0.0, 0.0), 1e9)


def _flatten(face):
    """Function from component space to millimetres on the face."""
    n, o = _normal(face), face.pointOnFace
    a = (0.0, -n.z, n.y) if abs(n.x) < 0.7 else (-n.z, 0.0, n.x)            # any direction in the face, then the one across it
    size = math.hypot(*a)
    u = tuple(k / size for k in a)
    v = (n.y * u[2] - n.z * u[1], n.z * u[0] - n.x * u[2], n.x * u[1] - n.y * u[0])
    return lambda p: tuple(((p.x - o.x) * w[0] + (p.y - o.y) * w[1] + (p.z - o.z) * w[2]) / MM for w in (u, v))


class Pocket(object):
    def __init__(self, faces, middle, opening, blocked):
        self.faces, self.middle, self.opening, self.blocked = faces, middle, opening, blocked

    def touches(self, picks):
        return any(q.tempId in self.faces for q in picks)


def pockets(body, face):
    """Every recess that opens on a flat side of the plate, on both sides and inside other pockets."""
    axis = _normal(face)
    out, seen = [], set()
    for f in body.faces:
        if not _flat(f) or abs(_normal(f).dotProduct(axis)) < 0.999:
            continue
        n, to2d = _normal(f), _flatten(f)
        border = {g.tempId for lp in f.loops if lp.isOuter for e in lp.edges for g in e.faces}
        for lp in f.loops:
            if lp.isOuter:
                continue
            walls = [g for e in lp.edges for g in e.faces if g.tempId != f.tempId]
            if _height(walls[0].pointOnFace, f, n) > -1e-6:                 # a boss, not a recess
                continue
            found, todo = {}, list(walls)
            while todo:
                g = todo.pop()
                if g.tempId in found:
                    continue
                found[g.tempId] = g
                for e in g.edges:
                    for h in e.faces:
                        if _flat(h):
                            m = _normal(h).dotProduct(n)
                            if m < -0.999 or (m > 0.999 and _height(h.pointOnFace, f, n) > -1e-6):
                                continue                                    # the far side of the plate, or this side again
                        elif _is_hole(h):
                            continue                                        # a screw hole in the floor stays
                        todo.append(h)
            key = frozenset(found)
            if key in seen:                                                 # a through pocket opens on both sides
                continue
            seen.add(key)
            edges = [_curve_edge(e.geometry, e.evaluator, to2d) for e in lp.edges]
            pts = [w.pointOnFace for w in walls]
            middle = tuple(sum(getattr(q, k) for q in pts) / len(pts) for k in 'xyz')
            out.append(Pocket(found, middle, _is_opening(edges), bool(border & key)))
    return out


def plan(body, face, keep=(), fill=()):
    """(pockets to fill, openings that stay, pockets that run out through the side)."""
    todo, stay, blocked = [], [], []
    for p in pockets(body, face):
        if p.touches(keep) or (p.opening and not p.touches(fill)):
            stay.append(p)
        else:
            (blocked if p.blocked else todo).append(p)
    return todo, stay, blocked


def _delete(comp, some):
    """One Delete Face step for these pockets, or None if Fusion cannot heal the part."""
    before = common.marker()
    made = None
    try:
        faces = {k: g for p in some for k, g in p.faces.items()}
        made = comp.features.deleteFaceFeatures.add(common.collection(faces.values()))
        return common.check_health(made, 'Filling the pockets') if made else None
    except Exception:
        if made:
            made.deleteMe()
        elif before is not None and common.marker() != before:              # Fusion can leave the failed step behind
            common.design().timeline.item(before).entity.deleteMe()
        return None


def fill(body, face, todo):
    """Fill the pockets, all in one step if Fusion can, else one by one. Returns how many it refused."""
    step = _delete(body.parentComponent, todo)
    if step:
        common.label(step, 'Delighten')
        return 0
    token = face.entityToken
    left, refused = [p.middle for p in todo], 0
    while left:
        spot = left.pop()
        found = common.design().findEntityByToken(token)                    # every step gives the part new faces
        side = _native(found[0]) if found else face
        near = min(pockets(body, side), key=lambda p: math.dist(p.middle, spot), default=None)
        if not near or math.dist(near.middle, spot) > 0.01:                 # went away with a pocket it sat in
            continue
        step = _delete(body.parentComponent, [near])
        if step:
            common.label(step, 'Delighten')
        else:
            refused += 1
    return refused


def _s(n, one):
    return '%d %s%s' % (n, one, '' if n == 1 else 's')


def inputs_for(inputs):
    """The two optional picks of the Lighten dialog when it fills pockets."""
    for id_, name, prompt in (('keep', 'Keep open', 'Optional: pockets to leave as they are'),
                              ('fill', 'Also fill', 'Optional: round holes or slots to fill too')):
        s = inputs.addSelectionInput(id_, name, prompt)
        s.addSelectionFilter('Faces')
        s.setSelectionLimits(0, 0)


def read(inputs, body, face):
    """plan() with the picks of the dialog."""
    if not face:
        raise ValueError('Click a plate with at least one flat face.')
    extra = []
    for k in ('keep', 'fill'):
        s = inputs.itemById(k)
        picks = [_native(s.selection(i).entity) for i in range(s.selectionCount)]
        if any(_native(q.body) != body for q in picks):
            raise ValueError('Pick %s on the same part.' % ('Keep open' if k == 'keep' else 'Also fill'))
        extra.append(picks)
    return plan(body, face, *extra)


def found(todo, stay, blocked):
    text = '<b>%s to fill</b> · %s open' % (_s(len(todo), 'pocket'), _s(len(stay), 'opening') + (' stays' if len(stay) == 1 else ' stay'))
    if blocked:
        text += '<br>%s through the side of the part and cannot be filled.' % (_s(len(blocked), 'pocket') + (' runs' if len(blocked) == 1 else ' run'))
    return text


def run(cmd, inputs, body, face, preview):
    """Fill the pockets for the Lighten dialog."""
    todo, stay, blocked = read(inputs, body, face)                          # every pick is read before the model changes
    if not todo:
        raise ValueError('No pockets to fill here. Round holes, slots and shaft holes stay open unless you pick them under Also fill.'
                         + (' Pockets that run out through the side cannot be filled.' if blocked else ''))
    was = body.volume
    try:
        pp = body.physicalProperties
        rho = pp.mass * 1000.0 / pp.volume
    except Exception:
        rho = None
    refused = fill(body, face, todo)
    if refused == len(todo):
        raise ValueError('Fusion could not fill these pockets. If KTools made them, delete the Lighten icon in the timeline instead.')
    text = '<b>%s filled</b>' % _s(len(todo) - refused, 'pocket')
    if rho:
        text += ' · about +%.1f g' % ((body.volume - was) * rho)
    text += '<br>%s left open.' % _s(len(stay), 'opening')
    missed = refused + len(blocked)
    if missed:
        text += '<br><b>Check:</b> %s could not be filled.' % _s(missed, 'pocket')
    cmd.note(inputs, text)
    if missed and not preview:
        common.support.record(cmd.NAME, 'Delighten', '%d pockets could not be filled.' % missed, '')
        common.ui().messageBox(text.replace('<br>', '\n').replace('<b>', '').replace('</b>', ''), 'KTools Lighten')
