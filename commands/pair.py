"""Parts sized by a centre distance and a ratio, and keeping a pair together when one of them is edited.

Each part of a pair has its own component and icon. They store the same settings and a shared pair ID, so opening
any one of them finds and changes them all. Roles: 0 and 1 are the two gears or pulleys, 'belt' is the belt.
"""
import uuid
import adsk.core
import adsk.fusion
from . import common
from .common import MM, dd_value, find_input

BY = ('By teeth', 'By distance')
FIELDS = ('between', 'dist', 'ratio', 'match')
BORES = ('Same as first', 'Round', 'Hex')


# ---- dialog fields

def add_by(inputs):
    g = inputs.addRadioButtonGroupCommandInput('by', 'Size by')
    for name in BY:
        g.listItems.add(name, name == BY[0], '')


def add_fields(inputs, c):
    sel = inputs.addSelectionInput('between', 'Between', 'Optional: two holes, sketch circles or sketch points')
    for f in ('CircularEdges', 'SketchCircles', 'SketchPoints'):
        sel.addSelectionFilter(f)
    sel.setSelectionLimits(0, 2)
    common.add_len(inputs, 'dist', 'Centre distance', c)
    inputs.addValueInput('ratio', 'Ratio    1 :', '', adsk.core.ValueInput.createByReal(1))
    common.add_dd(inputs, 'match', 'Best match', [], '')


def add_second_bore(group, what, none=False):
    common.add_dd(group, 'bore2_type', 'Bore of %s 2' % what, BORES + (('None',) if none else ()), BORES[0])
    common.add_len(group, 'bore2', 'Size', 8)


def second_bore(inputs, a):
    """Settings of the second part's bore."""
    kind = dd_value(find_input(inputs, 'bore2_type'))
    if kind == BORES[0]:
        return dict(bore_type=a['bore_type'], bore=a['bore'])
    return dict(bore_type=kind, bore=0 if kind == 'None' else find_input(inputs, 'bore2').value / MM)


def by_distance(inputs):
    return dd_value(find_input(inputs, 'by')) == BY[1]


def visible(inputs, on, *names):
    for n in names:
        find_input(inputs, n).isVisible = bool(on)


def wanted(inputs, part):
    """(centre distance in mm, ratio, stays): stays is True for parts that sit on picked holes."""
    h = holes(inputs)
    c = h[4] if h else find_input(inputs, 'dist').value / MM
    kept = part.extra.get('fixed') if part else None
    return c, float(find_input(inputs, 'ratio').value), bool(h) or (kept is not None and abs(kept - c) < 1e-4)


def choose(inputs, options, name):
    """The option picked in Best match, or the best one."""
    now = dd_value(find_input(inputs, 'match'))
    return next((o for o in options if name(o) == now), options[0])


def show(cmd, inputs):
    """Show the fields of the chosen way to size, and the distance between picked holes. Call first in changed()."""
    on = by_distance(inputs)
    visible(inputs, on, 'dist', 'ratio', 'match')
    visible(inputs, on and not cmd.part, 'between')
    dist = find_input(inputs, 'dist')
    dist.isEnabled = True
    if on and not cmd.part and find_input(inputs, 'between').selectionCount == 2:
        dist.value = holes(inputs)[4] * MM
        dist.isEnabled = False
    return on


def fill_matches(inputs, options, name):
    """Refill Best match, keeping the choice while it still fits."""
    d = find_input(inputs, 'match')
    names = [name(o) for o in options]
    if [it.name for it in d.listItems] != names:
        pick = name(choose(inputs, options, name))
        d.listItems.clear()
        for n in names:
            d.listItems.add(n, n == pick, '')


def reopen(cmd, inputs):
    """After the saved settings are back: pick the saved match, which was not in the list yet."""
    find_input(inputs, 'by').isVisible = False
    saved = cmd.part.inputs.get('match')
    if by_distance(inputs) and saved in [it.name for it in find_input(inputs, 'match').listItems]:
        common.dd_select(find_input(inputs, 'match'), saved)
        cmd.changed(inputs, None)


# ---- picked holes and positions

def _spot(e):
    """(centre, axis) of a picked hole edge, sketch circle or sketch point, in model space."""
    p = adsk.fusion.SketchPoint.cast(e)
    if p:
        return p.worldGeometry, p.parentSketch.transform.getAsCoordinateSystem()[3]
    c = adsk.fusion.SketchCircle.cast(e)
    g = c.worldGeometry if c else e.geometry
    return g.center, g.normal


def holes(inputs):
    """(first centre, x, y, z, distance in mm) of the two picked holes, or None. The parts go on the first one's plane."""
    sel = find_input(inputs, 'between')
    if not by_distance(inputs) or not sel.selectionCount:
        return None
    if sel.selectionCount != 2:
        raise ValueError('Pick the second hole, or clear the first to type the distance.')
    (a, za), (b, zb) = (_spot(sel.selection(i).entity) for i in range(2))
    vec = adsk.core.Vector3D.create
    z = vec(za.x, za.y, za.z)
    z.normalize()
    if abs(z.x * zb.x + z.y * zb.y + z.z * zb.z) < 0.99999 * vec(zb.x, zb.y, zb.z).length:
        raise ValueError('The two holes are not parallel. Pick holes that face the same way.')
    if max((z.x, z.y, z.z), key=abs) < 0:           # a hole edge can point either way: choose up
        z = vec(-z.x, -z.y, -z.z)
    x = _across(a, b, z)
    d = x.length
    if d < 1e-6:
        raise ValueError('The two holes have the same centre. Pick two different holes.')
    x.normalize()
    return vec(a.x, a.y, a.z), x, z.crossProduct(x), z, d / MM


def _across(a, b, z):
    """From a to b, without the part along z."""
    d = adsk.core.Vector3D.create(b.x - a.x, b.y - a.y, b.z - a.z)
    k = d.dotProduct(z)
    return adsk.core.Vector3D.create(d.x - z.x * k, d.y - z.y * k, d.z - z.z * k)


def frame(a, x, y, z):
    """(position, parent) for a new part at these model-space axes, inside the active component."""
    parent, at = common.active_parent()
    org = adsk.core.Point3D.create(a.x, a.y, a.z)
    if at:
        at.invert()
        for v in (org, x, y, z):
            v.transformBy(at)
    m = adsk.core.Matrix3D.create()
    m.setWithCoordinateSystem(org, x, y, z)
    return m, parent


def start(inputs):
    """(position of the first part, parent component)."""
    h = holes(inputs)
    return frame(*h[:4]) if h else (adsk.core.Matrix3D.create(), common.active_parent()[0])


def spread(first, second, c):
    """{role: position} for parts c mm apart. The second keeps its own turn and height, and its side of the first."""
    org, x, y, z = first.getAsCoordinateSystem()
    lift = 0.0
    if second:
        q = second.translation
        d = _across(org, q, z)
        if d.length > 1e-6:
            d.normalize()
            x, y = d, z.crossProduct(d)
        lift = (q.x - org.x) * z.x + (q.y - org.y) * z.y + (q.z - org.z) * z.z

    def at(k, up):
        return [o + v * k + w * up for o, v, w in ((org.x, x.x, z.x), (org.y, x.y, z.y), (org.z, x.z, z.z))]
    two = (second or first).copy()
    two.translation = adsk.core.Vector3D.create(*at(c * MM, lift))
    belt = adsk.core.Matrix3D.create()
    belt.setWithCoordinateSystem(adsk.core.Point3D.create(*at(c * MM / 2, 0.0)), x, y, z)
    return {0: first, 1: two, 'belt': belt}


# ---- making and editing

def run(cmd, inputs, roles, make, preview, c=None, stays=False):
    """Make the parts, or change the ones being edited. make(role, part, place, parent, extra). Returns notes for the user."""
    if not cmd.part:
        first, parent = start(inputs)
        spots = spread(first, None, c) if c else {0: first}
        pid = uuid.uuid4().hex
        for role in roles:
            make(role, None, spots[role], parent, dict(pair=pid, role=role, c=c, fixed=c if stays else None) if c else {})
        return []
    parts = cmd.part.mates()
    if preview:
        old = {role: p.stand_in() for role, p in parts.items()}
        spots = {role: m for role, (m, _) in old.items()}
        if c and moved(cmd.part, c) and spots.get(0) and spots.get(1):
            spots.update({r: m for r, m in spread(spots[0], spots[1], c).items() if r in spots})
        for role, (_, parent) in old.items():
            make(role, None, spots[role], parent, {})
        return []
    move = c and moved(cmd.part, c)
    for role, p in parts.items():
        make(role, p, None, None, dict(p.extra, c=c, fixed=c if stays else None) if c else p.extra)
    return settle(parts, c) if move else []


def moved(part, c):
    return abs(part.extra.get('c', c) - c) > 1e-6


def missing(cmd, roles):
    """Text for the dialog when a part of the pair was deleted."""
    if not cmd.part or 'pair' not in cmd.part.extra:
        return ''
    have = cmd.part.mates()
    if 0 in have and 1 in have:
        return ''
    return '<br>The other %s was deleted, so only what is left changes.' % roles


def settle(parts, c):
    """Move the second part, and the belt, to the new distance."""
    if 0 not in parts or 1 not in parts:
        return []
    occs = {role: p.only() for role, p in parts.items()}
    done = all(occs.values()) and len({o.fullPathName.rpartition('+')[0] for o in occs.values()}) == 1
    if done:
        occs = {role: o.nativeObject or o for role, o in occs.items()}
        want = spread(occs[0].transform2, occs[1].transform2, c)
        for role, o in occs.items():
            if role != 0:
                done = _move(o, want[role]) and done
    if done:
        return []
    return ['The parts are updated, but KTools could not move them because of a joint, a copy or a fixed position. '
            'Set their centre distance to %.2f mm yourself.' % c]


def _same(a, b):
    return all(abs(p - q) < 1e-6 for p, q in zip(a.asArray(), b.asArray()))


def _move(occ, m):
    if _same(occ.transform2, m):
        return True
    if occ.isGrounded or occ.joints.count or occ.asBuiltJoints.count or occ.rigidGroups.count:
        return False
    try:
        if _same(occ.initialTransform, occ.transform2):      # never moved by hand: no position to capture
            occ.initialTransform = m
        if not _same(occ.transform2, m):
            occ.transform2 = m
            shots = common.design().snapshots
            if shots.hasPendingSnapshot:
                shots.add()
        return _same(occ.transform2, m)
    except Exception as err:
        common.support.record('KTools', 'Moving the pair', 'The second part stays where it was.', str(err))
        return False
