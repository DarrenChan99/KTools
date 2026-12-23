"""Design Review's model reader against a stand-in Fusion scene (cm, like Fusion). Run in a fresh Python process."""
import json
import math
import os
import sys
import tempfile
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ktools_pkg  # noqa: E402,F401  (import KTools = this checkout)


class P(NS):
    def __init__(self, x, y, z):
        super().__init__(x=x, y=y, z=z)


class Bag(list):
    count = property(len)

    def item(self, i):
        return self[i]

    def add(self, x):
        self.append(x)


core = NS(Point3D=NS(create=P), Vector3D=NS(create=P), ObjectCollection=NS(create=Bag),
          SurfaceTypes=NS(PlaneSurfaceType=0, CylinderSurfaceType=1),
          Line3D=NS(classType=lambda: 'line'), Circle3D=NS(classType=lambda: 'circle'), Arc3D=NS(classType=lambda: 'arc'))
for name in ('CommandCreated', 'Command', 'InputChanged', 'ValidateInputs', 'Custom', 'HTML', 'UserInterfaceGeneral'):
    setattr(core, name + ('EventHandler'), object)
fusion = NS(PointContainment=NS(PointInsidePointContainment=0), BRepEntityTypes=NS(BRepFaceEntityType=1), BRepFace=NS(cast=lambda f: f))
sys.modules['adsk'] = NS(core=core, fusion=fusion)
sys.modules['adsk.core'], sys.modules['adsk.fusion'] = core, fusion
os.environ['KTOOLS_USER_DIR'] = tempfile.mkdtemp()
from KTools.commands import common, review_scan  # noqa: E402
from KTools.core import fits, review  # noqa: E402

FLAT = (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)


def turned(x, y, z):
    """A quarter turn about Z, then moved."""
    return (0, -1, 0, x, 1, 0, 0, y, 0, 0, 1, z, 0, 0, 0, 1)


def put(m, p):
    return P(*[m[4 * r] * p.x + m[4 * r + 1] * p.y + m[4 * r + 2] * p.z + m[4 * r + 3] for r in range(3)])


def line(a, b):
    return NS(geometry=NS(objectType='line'), evaluator=NS(getParameterExtents=lambda: (True, 0, 1),
              getPointAtParameter=lambda t: (True, P(*[p + (q - p) * t for p, q in zip(a, b)]))))


def circle(x, y, z, r):
    begin, end = 0.1, 0.1 + 2 * math.pi

    def on_circle(t):
        if not begin <= t <= end:                # Fusion refuses a parameter that is only a rounding error too far
            raise RuntimeError('3 : invalid argument parameter')
        return P(x + r * math.cos(t), y + r * math.sin(t), z)
    return NS(geometry=NS(objectType='circle', center=P(x, y, z), radius=r), evaluator=NS(getParameterExtents=lambda: (True, begin, end),
              getPointAtParameter=lambda t: (True, on_circle(t))))


class Comp:
    """A component holding one plate (w x h x t, with round holes) or a plain block with no readable faces."""
    def __init__(self, name, w, h, t, holes=(), material='Aluminum 6061', pockets=(), floor=0, **attributes):
        self.name = self.id = name
        self.sketches, self.features, self.occurrences, self.allOccurrences = Bag([1]), Bag([1]), Bag(), Bag()
        self.bRepBodies = Bag([1])
        self.reads = 0
        self.attributes = NS(itemByName=lambda g, k: NS(value=attributes[k]) if k in attributes else None)
        self.size, self.holes, self.material = (w, h, t), holes, material
        self.pockets, self.floor, self.wall = pockets, floor, floor           # pockets: (x0, y0, x1, y1), cut from the top
        self.body = Native(self)

    def findBRepUsingRay(self, start, way, kind, tolerance, visible_only, points):
        """A box with walls of self.wall: a ray from just inside a face meets the inside of that wall."""
        n = (way.x, way.y, way.z)
        at = P(*[getattr(start, k) + v * self.wall for k, v in zip('xyz', n)])
        points.add(start)                     # Fusion may also report the face the ray starts on
        points.add(at)
        return Bag([NS(body=self.body, evaluator=NS(getNormalAtPoint=lambda p, s=s: (True, P(*[s * v for v in n])))) for s in (-1, 1)])


class Native:
    nativeObject = assemblyContext = None
    isSolid = isVisible = True
    name, revisionId = 'Body1', 'r1'

    def __init__(self, comp):
        self.parentComponent, self.material = comp, NS(name=comp.material)
        w, h, t = comp.size
        self.cut = sum((c - a) * (d - b) for a, b, c, d in comp.pockets)
        self.volume = w * h * t - self.cut * (t - comp.floor)
        self.vertices = Bag([NS(geometry=P(w, 0, t))])
        self.boundingBox = NS(minPoint=P(0, 0, 0), maxPoint=P(w, h, t))

    def pointContainment(self, p):
        return 0 if all(0 < getattr(p, k) < v for k, v in zip('xyz', self.parentComponent.size)) else 2

    @property
    def faces(self):
        c = self.parentComponent
        c.reads += 1
        w, h, t = c.size
        out = Bag()
        for z, n in ((0, -1), (t, 1)):
            pts = [(0, 0, z), (w, 0, z), (w, h, z), (0, h, z)]
            loops = [NS(isOuter=True, edges=[line(pts[k], pts[(k + 1) % 4]) for k in range(4)])]
            loops += [NS(isOuter=False, edges=[circle(x, y, z, r)]) for x, y, r in c.holes]
            if z:
                loops += [NS(isOuter=False, edges=[line(q[k], q[(k + 1) % 4]) for k in range(4)])
                          for a, b, c2, d in c.pockets for q in [[(a, b, z), (c2, b, z), (c2, d, z), (a, d, z)]]]
            out.append(NS(geometry=NS(surfaceType=0), area=w * h - (self.cut if z else 0), pointOnFace=P(w / 2, h / 2, z), loops=loops, body=self,
                          evaluator=NS(getNormalAtPoint=lambda p, n=n: (True, P(0, 0, n)))))
        for a, b, c2, d in c.pockets:
            out.append(NS(geometry=NS(surfaceType=0), area=(c2 - a) * (d - b), pointOnFace=P((a + c2) / 2, (b + d) / 2, c.floor), loops=[], body=self,
                          evaluator=NS(getNormalAtPoint=lambda p: (True, P(0, 0, 1)))))
        for x, y, r in c.holes:
            for half in (1, -1):              # imported parts have holes in two halves
                out.append(NS(geometry=NS(surfaceType=1, origin=P(x, y, 0), axis=P(0, 0, 1), radius=r), area=math.pi * r * t,
                              pointOnFace=P(x, y + r * half, t / 2), edges=[circle(x, y, 0, r), circle(x, y, t, r)], body=self,
                              evaluator=NS(getNormalAtPoint=lambda p, half=half: (True, P(0, -half, 0)))))
        return out


class Placed:
    """The same body in the design, at one copy's position."""
    isSolid = isVisible = True
    name = 'Body1'

    def __init__(self, occ):
        self.assemblyContext, self.nativeObject, self.revisionId = occ, occ.component.body, 'r1'
        self.parentComponent, self.volume, self.material = occ.component, self.nativeObject.volume, self.nativeObject.material
        world, up = occ.transform2.asArray(), occ.assemblyContext
        at = put(world, self.nativeObject.vertices[0].geometry)
        self.vertices = Bag([NS(geometry=put(up.transform2.asArray(), at) if up else at)])

    @property
    def boundingBox(self):
        up = self.assemblyContext.assemblyContext
        out = lambda p: put(up.transform2.asArray(), p) if up else p
        ends = [out(put(self.assemblyContext.transform2.asArray(), P(x, y, z))) for x in (0, self.parentComponent.size[0])
                for y in (0, self.parentComponent.size[1]) for z in (0, self.parentComponent.size[2])]
        return NS(minPoint=P(*[min(getattr(e, k) for e in ends) for k in 'xyz']), maxPoint=P(*[max(getattr(e, k) for e in ends) for k in 'xyz']))


class Occ:
    isVisible = True

    def __init__(self, comp, matrix, n=1, up=None):
        self.component, self.assemblyContext, self.transform2 = comp, up, NS(asArray=lambda: matrix)
        self.fullPathName = (up.fullPathName + '+' if up else '') + '%s:%d' % (comp.name, n)
        self.bRepBodies, self.childOccurrences = Bag([Placed(self)]), Bag()
        if up:
            up.childOccurrences.append(self)


def box_gap(a, b):
    a, b = a.boundingBox, b.boundingBox
    d = [max(0.0, getattr(b.minPoint, k) - getattr(a.maxPoint, k), getattr(a.minPoint, k) - getattr(b.maxPoint, k)) for k in 'xyz']
    return math.sqrt(sum(v * v for v in d))


class Design:
    """Boxes stand in for shapes: Fusion's interference and distance are worked out from the bounding boxes."""
    def __init__(self, *occs):
        self.asked, self.calls, self.broken, self.joints = [], [], False, Bag()
        self.timeline = NS(count=5, markerPosition=5)
        self.rootComponent = NS(bRepBodies=Bag(), occurrences=Bag([o for o in occs if not o.assemblyContext]), allJoints=self.joints, allAsBuiltJoints=Bag(), allRigidGroups=Bag())
        common.app = lambda: NS(activeDocument='doc', measureManager=NS(measureMinimumDistance=self.distance))

    def distance(self, a, b):
        self.asked.append((a, b))
        g = box_gap(a, b)
        return NS(value=g, positionOne=a.boundingBox.maxPoint, positionTwo=b.boundingBox.minPoint)

    def findAttributes(self, group, name):
        return []

    def createInterferenceInput(self, bodies):
        return NS(bodies=bodies, areCoincidentFacesIncluded=False)

    def analyzeInterference(self, inp):
        if self.broken:
            raise RuntimeError('3 : InternalValidationError')
        self.calls.append(len(inp.bodies))
        out = Bag()
        for i, a in enumerate(inp.bodies):
            for b in inp.bodies[:i]:
                p, q = a.boundingBox, b.boundingBox
                d = [min(getattr(p.maxPoint, k), getattr(q.maxPoint, k)) - max(getattr(p.minPoint, k), getattr(q.minPoint, k)) for k in 'xyz']
                if min(d) > 1e-9:
                    lo = [max(getattr(p.minPoint, k), getattr(q.minPoint, k)) for k in 'xyz']
                    # as on the real robot: Fusion names the original bodies, not the copies that were asked about
                    out.append(NS(entityOne=a.nativeObject, entityTwo=b.nativeObject, interferenceBody=NS(volume=max(0, d[0]) * max(0, d[1]) * max(0, d[2]),
                                  boundingBox=NS(minPoint=P(*lo), maxPoint=P(*[v + max(0, w) for v, w in zip(lo, d)])))))
        return out


def scan(design, only=(), limits=review.LIMITS):
    s = review_scan.Scan(design, limits, fits.load(), only)
    seen = [(text, done, total) for text, done, total in s.steps()]
    assert all(0 <= done <= total for _, done, total in seen), seen
    assert s.finished
    return s


def names(s, check):
    return [tuple(s.bodies[i].name for i in f.bodies) for f in s.findings if f.check == check]


def panel():
    """The docked panel: messages from the page in, messages to the page out."""
    from KTools.commands import review_cmd
    cmd, sent, queue, picked, shots, clipped = review_cmd.ReviewCommand(), [], [], [], [], []
    plate = Comp('Side plate', 10, 4, .3, holes=[(2, 2, .2), (6, 2, .2)], material='PLA')
    channel, motor, lost = Comp('Channel', 6, 6, 6, part='1120'), Comp('Motor', 3, 3, 3, part='5203'), Comp('Lost bracket', 2, 2, 2)
    lift = lambda z: FLAT[:11] + (z,) + FLAT[12:]
    occs = [Occ(plate, FLAT), Occ(channel, lift(.3)), Occ(motor, lift(1.0)), Occ(lost, turned(90, 90, 90))]
    design, kept = Design(*occs), {}
    design.rootComponent.attributes = NS(itemByName=lambda g, k: kept.get(k), add=lambda g, k, v: kept.__setitem__(k, NS(value=v)))
    doc = NS(name='Robot')
    start = lambda: NS(eye=P(0, 0, 100), target=P(0, 0, 0), cameraType=0, setExtents=lambda w, h: setattr(view, 'wide', w), isSmoothTransition=True)

    class View:
        camera, wide = None, None

        def refresh(self):
            pass

        def saveAsImageFile(self, path, w, h):
            if len(shots) == 1:
                shots.append(None)
                raise RuntimeError('no picture')
            shots.append(path)
            open(path, 'w').close()
            return True
    view = View()
    view.camera = start()

    class Selection(Bag):
        def item(self, i):
            return NS(entity=self[i])
    chosen = Selection()
    app = NS(activeDocument=doc, activeViewport=view, fireCustomEvent=lambda e, d: queue.append(json.loads(d)),
             measureManager=NS(measureMinimumDistance=design.distance),
             preferences=NS(generalPreferences=NS(activeUserInterfaceTheme=1)))
    page = NS(sendInfoToHTML=lambda a, d: sent.append((a, json.loads(d))))
    common.app, common.design = lambda: app, lambda: design
    common.ui = lambda: NS(palettes=NS(itemById=lambda k: page), activeSelections=chosen)
    core.UserInterfaceThemes, core.CameraTypes = NS(DarkBlueUserInterfaceTheme=1), NS(OrthographicCameraType=0)
    fusion.Occurrence, fusion.BRepBody = NS(cast=lambda e: e if isinstance(e, Occ) else None), NS(cast=lambda e: e if isinstance(e, Placed) else None)
    sys.modules['adsk'].doEvents = lambda: None
    review_cmd.adsk.doEvents = lambda: None
    review_cmd.threading = NS(Timer=lambda wait, f, args: NS(start=lambda: f(*args)))
    Placed.isValid = True
    drawn = []                                   # the overlay groups that are in the view now

    class Group:
        isValid = True

        def __init__(self):
            self.bodies = []
            drawn.append(self)

        def addBRepBody(self, body):
            if overlay[0]:
                raise RuntimeError('no graphics')
            self.bodies.append(NS(body=body, transform=None))
            return self.bodies[-1]

        def deleteMe(self):
            drawn.remove(self)
    overlay = [False]
    design.rootComponent.customGraphicsGroups = NS(add=Group)
    core.Color = NS(create=lambda *c: c)
    core.Matrix3D = NS(create=lambda: NS(setWithArray=lambda a: None))
    fusion.CustomGraphicsShowThroughColorEffect = NS(create=lambda c, o: c[:3])
    fusion.TemporaryBRepManager = NS(get=lambda: NS(createSphere=lambda p, r: ('ball', p.x, p.y, p.z)))

    def go(selected=False, until=lambda: False):
        cmd.message('check', dict(selected=selected))
        while queue and not until():
            cmd.fired(queue.pop(0))
        return sent[-1]

    cmd.message('ready', {})
    assert [a for a, _ in sent] == ['theme', 'limits'], sent
    action, r = go()
    by = {x['check']: x for x in r['rows']}
    assert action == 'result' and r['finished'] and r['bodies'] == 4 and not r['failed'], r
    assert set(by) == {'Overlap', 'Floating', 'Hole without clearance'} and by['Hole without clearance']['count'] == 2, by
    steps = [d['text'] for a, d in sent if a == 'progress']
    assert 'Looking for overlaps' in steps and 'Reading holes' in steps and r['seconds'] >= 0, steps

    # a click selects both parts and looks at the spot from the same side; the next click goes to the next hole
    cmd.message('show', dict(row=by['Overlap']['id']))
    assert chosen == [occs[1].bRepBodies[0], occs[2].bRepBodies[0]] and abs(view.wide - 5.196) < .01, (chosen, view.wide)
    t = view.camera.target
    assert (t.x, t.y, round(t.z, 6)) == (1.5, 1.5, 2.5) and view.camera.eye.z == t.z + 100, view.camera
    # both parts are colored where they are, and the spot has a ball
    red, yellow, ball = drawn[0].bodies
    assert (red.body, yellow.body) == (channel.body, motor.body) and red.transform and red.color != yellow.color, vars(red)
    assert ball.body == ('ball', 1.5, 1.5, 2.5) and not ball.isSelectable and len(drawn) == 1, ball
    assert sent[-1] == ('at', dict(row=by['Overlap']['id'], place=0, text=by['Overlap']['text'],
                                   parts=[dict(name='Channel', second=False), dict(name='Motor', second=True)])), sent[-1]
    cmd.message('show', dict(row=by['Floating']['id'], place=0))
    assert len(drawn) == 1 and [b.body for b in drawn[0].bodies] == [lost.body], 'a loose part has no spot'
    overlay[0] = True                            # no colors: still selected, no legend that would be wrong
    cmd.message('show', dict(row=by['Overlap']['id'], place=0))
    assert not drawn and len(chosen) == 2 and sent[-1][1]['parts'] == [], (drawn, sent[-1])
    overlay[0] = False
    cmd.message('show', dict(row=by['Overlap']['id'], place=0))
    cmd.message('end', {})
    assert not drawn and not chosen
    cmd.message('show', dict(row=by['Overlap']['id'], place=0))
    cmd.closed()
    assert not drawn and sent[-1] == ('end', {})
    spots = []
    for _ in range(3):
        cmd.message('show', dict(row=by['Hole without clearance']['id']))
        spots.append(view.camera.target.x)
    assert spots[0] == spots[2] != spots[1] and sent[-1][1]['place'] == 0, (spots, sent[-1])
    cmd.message('show', dict(row=by['Hole without clearance']['id'], place=0))
    assert view.camera.target.x == spots[0], 'Next and Previous always start at the first place'
    Placed.isValid = False
    cmd.message('show', dict(row=0))
    assert sent[-1][1] == dict(text='This part has changed. Check again.', error=True, busy=False) and not drawn, sent[-1]
    Placed.isValid = True

    # ignored: kept in the design, still ignored after another check, and back again
    cmd.message('ignore', dict(row=by['Overlap']['id']))
    hidden = lambda: [x['check'] for x in sent[-1][1]['rows'] if x['hidden']]
    assert hidden() == ['Overlap'] and json.loads(kept['review'].value)[0]['comps'] == ['Channel', 'Motor']
    go()
    assert hidden() == ['Overlap']

    # Copy for Agent: no ignored line, a picture that fails is said, view and selection come back
    chosen[:] = [occs[3].bRepBodies[0]]
    before = view.camera
    review_cmd.ReviewCommand.clip = staticmethod(lambda text: clipped.append(text) or len(clipped) == 1)
    cmd.message('copy', {})
    assert not drawn
    assert 'Copied' in sent[-1][1]['text'] and 'Some pictures' in sent[-1][1]['text'] and chosen == [occs[3].bRepBodies[0]] and view.camera == before
    assert 'Lost bracket' in clipped[0] and 'Channel and Motor' not in clipped[0] and 'ignore 1 more' in clipped[0], clipped[0]
    cmd.message('copy', {})
    where = sent[-1][1]['text']
    assert sent[-1][1]['error'] and 'review.md' in where and os.path.isfile(os.path.join(os.environ['KTOOLS_USER_DIR'], 'review', 'review.md')), where
    cmd.message('restore', dict(row=by['Overlap']['id']))
    assert sent[-1][0] == 'result' and not hidden()

    cmd.message('show', dict(row=by['Overlap']['id'], place=0))
    # stopped halfway: what was measured is kept, Floating is not guessed
    go(until=lambda: sent[-1][1].get('text') == 'Reading holes')
    assert not drawn, 'a new check starts with a clean view'
    n = len(sent)
    cmd.message('stop', {})
    action, r = sent[-1]
    assert action == 'result' and not r['finished'] and 'Overlap' in [x['check'] for x in r['rows']] and 'Floating' not in [x['check'] for x in r['rows']], r
    while queue:
        cmd.fired(queue.pop(0))
    assert len(sent) == n + 1, 'an event left from a stopped check does nothing'

    # the design changes during a check, a failed check, only the selection, nothing to check
    cmd.message('check', {})
    design.timeline.count += 1
    cmd.fired(queue.pop(0))
    assert sent[-1][1]['text'] == 'The design changed. Check again.' and not queue, sent[-1]
    design.broken = True
    assert go()[1]['failed'].get('Overlap')
    design.broken = False
    chosen[:] = [NS(body=occs[2].bRepBodies[0])]              # a face
    action, r = go(selected=True)
    assert r['selected'] and [x['check'] for x in r['rows']] == ['Overlap'], r
    chosen.clear()
    assert go(selected=True)[1]['text'] == 'Select one or more parts first.'
    common.design = lambda: None
    assert go()[1]['text'] == 'Open a design first.'

    cmd.message('limits', dict(changes=dict(gap=0.5)))
    assert sent[-2][1]['gap'] == .5
    cmd.message('limits', dict(changes=dict(gap=0)))
    assert sent[-1][1]['error'] and sent[-2][1]['gap'] == .5
    cmd.message('reset', {})
    assert sent[-2][1] == review.LIMITS
    print('Design Review panel -> run, stop, zoom, ignore, copy, limits, changed design ok')


def main():
    # two copies of a plate, one moved and turned, each with a 4.38 mm hole 2.9 mm from its edge (1.91 cm... in cm: 0.41, 2)
    plate = Comp('Side plate', 10, 4, .3, holes=[(.39, 2, .219)], material='PLA')
    channel = Comp('Channel', 6, 6, 6, part='1120')
    motor = Comp('Motor', 3, 3, 3, part='5203')
    lost = Comp('Lost bracket', 2, 2, 2)
    flat, away = Occ(plate, FLAT), Occ(plate, turned(20, 0, .3), 2)
    occs = [flat, away, Occ(channel, FLAT[:11] + (.3,) + FLAT[12:]), Occ(motor, FLAT[:11] + (1.0,) + FLAT[12:]), Occ(lost, turned(90, 90, 90))]
    d = Design(*occs)
    away_joint = NS(occurrenceOne=away, occurrenceTwo=flat)
    d.joints.append(away_joint)
    s = scan(d)
    assert names(s, 'Overlap') == [('Channel', 'Motor')] and names(s, 'Floating') == [('Lost bracket',)], s.findings
    assert abs(next(f.value for f in s.findings if f.check == 'Overlap') - 27000) < 1, 'mm³'
    spots = sorted(tuple(round(v, 2) for v in f.at) for f in s.findings if f.check == 'Hole size')
    assert spots == [(3.9, 20.0, 1.5), (180.0, 3.9, 4.5)], spots                       # each copy's own place, in mm
    assert plate.reads <= 2, 'the plate is read once, not once per copy (%d)' % plate.reads
    assert not s.failed, s.failed
    assert not names(s, 'Thin spot')                                                    # 1.71 mm is fine for PLA...
    tightened = scan(d, limits=dict(review.LIMITS, thin_print=1.9))
    thin = [f for f in tightened.findings if f.check == 'Thin spot']
    assert len(thin) == 2 and all(abs(f.value - 1.71) < .02 for f in thin), thin
    assert all(abs(a - b) < .3 for a, b in zip(thin[0].at, (.855, 20, 1.5))) and abs(thin[1].at[1] - .855) < .3, thin     # ... in the right place

    # only the motor: its overlap, and nothing about the lost bracket or the plates
    s = scan(d, only=[occs[3]])
    assert {f.check for f in s.findings} == {'Overlap'}, s.findings

    # the design changes
    assert not s.changed()
    occs[0].bRepBodies[0].revisionId = 'r2'
    assert s.changed()
    occs[0].bRepBodies[0].revisionId = 'r1'
    d.timeline.count = 6
    assert s.changed()

    # Fusion refuses the interference call: say so, measure every nearby pair, carry on
    d.broken = True
    d.asked.clear()
    s = scan(d)
    assert s.failed.get('Overlap') and names(s, 'Hole size') and len(d.asked) >= 2, (s.failed, len(d.asked))
    assert names(s, 'Floating') == [('Lost bracket',)]

    # a part inside a subassembly, with its position given relative to that subassembly
    arm = Occ(Comp('Arm', 1, 1, 1), turned(50, 0, 0))
    inner = Occ(plate, FLAT, up=arm)
    s = scan(Design(arm, inner))
    assert [tuple(round(v, 1) for v in f.at) for f in s.findings if f.check == 'Hole size'] == [(480.0, 3.9, 1.5)] and not s.failed, (s.findings, s.failed)

    # a hollow printed box is not a flat plate: its walls are measured
    box = Comp('Cover', 8, 6, 4, material='PETG')
    box.body.volume, box.wall = 12.0, .08
    s = scan(Design(Occ(box, FLAT)))
    assert names(s, 'Thin spot') and all(abs(f.value - .8) < .01 for f in s.findings) and not s.failed, (s.findings, s.failed)

    # pockets that do not go through: a thin floor, and a thin rib between two deep ones
    s = scan(Design(Occ(Comp('Dented plate', 10, 6, .3, material='PLA', pockets=[(2, 2, 3, 3)], floor=.03), FLAT)))
    assert [round(f.value, 2) for f in s.findings] == [.3] and not s.failed, (s.findings, s.failed)
    ribbed = Comp('Ribbed plate', 10, 6, .6, material='PLA', pockets=[(1, 1, 4.9, 5), (5, 1, 9, 5)], floor=.2)
    s = scan(Design(Occ(ribbed, FLAT)))
    assert [round(f.value, 2) for f in s.findings] == [1.0] and not s.failed, (s.findings, s.failed)

    # more faces than rays: say that it was only partly looked at
    many = Comp('Lattice', 8, 6, 4, material='PETG', holes=[(1, 1, .2)] * 120)
    many.body.volume, many.wall = 12.0, 1.0
    s = scan(Design(Occ(many, FLAT)))
    assert s.sampled == {1} and not s.failed, (s.sampled, s.failed)

    # one part Fusion cannot read, and one result that belongs to nothing: both are counted, the rest goes on
    class Broken(Occ):
        component = property(lambda self: 1 / 0, lambda self, v: None)

        def __init__(self):
            self.assemblyContext, self.fullPathName = None, 'Lost file:1'
    s = scan(Design(Broken(), *occs))
    assert s.failed == {'Reading parts': 1} and 'zero' in s.errors['Reading parts'] and names(s, 'Overlap'), (s.failed, s.findings)
    d = Design(*occs)
    real = d.analyzeInterference
    d.analyzeInterference = lambda inp: Bag([NS(entityOne=NS(assemblyContext=None, name='?'), entityTwo=occs[0].bRepBodies[0],
                                                     interferenceBody=NS(volume=1, boundingBox=occs[0].bRepBodies[0].boundingBox))] + real(inp))
    s = scan(d)
    assert set(s.failed) == {'Overlap'} and names(s, 'Overlap') == [('Channel', 'Motor')], (s.failed, s.findings)

    # overlaps land on the right copies, though Fusion only names the original
    pin, block = Comp('Pin', 1, 1, 1), Comp('Block', 2, 2, 2)
    at = lambda x: FLAT[:3] + (x,) + FLAT[4:]
    s = scan(Design(Occ(pin, at(0), 1), Occ(pin, at(30), 2), Occ(block, at(29.5), 1), Occ(block, at(60), 2), Occ(pin, at(61.5), 3)))
    assert sorted(f.bodies for f in s.findings if f.check == 'Overlap') == [(2, 3), (4, 5)] and not s.failed, (s.findings, s.failed)

    # the same two parts in the same arrangement, moved and turned: measured once, and each found in its own place
    many = [o for k in range(12) for up in [Occ(Comp('Row', 1, 1, 1), turned(100 * k, 7, 0), k + 1)] for o in (up, Occ(pin, at(20), 1, up), Occ(block, at(20.5), 1, up))]
    d = Design(*many)
    s = scan(d)
    found = [f for f in s.findings if f.check == 'Overlap']
    assert len(d.asked) == 1 and sum(d.calls) == 2, (len(d.asked), d.calls)
    assert len(found) == 12 and not s.failed and all(abs(f.value - 500) < 1e-6 for f in found), found
    assert sorted(round(f.at[0]) for f in found) == [1000 * k - 5 for k in range(12)] and {round(f.at[1], 1) for f in found} == {277.5}, found
    # turned against each other they are not the same arrangement
    d = Design(Occ(pin, at(0), 1), Occ(block, at(.5), 1), Occ(pin, at(50), 2), Occ(block, turned(51.5, 0, 0), 2))
    scan(d)
    assert len(d.asked) == 2

    # a part completely inside another: Fusion measures a distance to the skin, but it is an overlap
    big, small = Comp('Solid block', 10, 10, 10), Comp('Sunk part', 1, 1, 1)
    d = Design(Occ(big, at(0)), Occ(small, FLAT[:3] + (4,) + FLAT[4:7] + (4,) + FLAT[8:11] + (4,) + FLAT[12:]))
    common.app = lambda: NS(activeDocument='doc', measureManager=NS(measureMinimumDistance=lambda a, b: NS(value=4, positionOne=P(0, 4, 4), positionTwo=P(4, 4, 4))))
    f, = scan(d).findings
    assert f.check == 'Overlap' and abs(f.value - 1000) < 1e-6 and not d.calls, f

    # one pair Fusion cannot work out does not take the others in its batch with it
    d = Design(*[o for k in range(8) for o in (Occ(Comp('Pin %d' % k, 1, 1, 1), at(10 * k)), Occ(Comp('Block %d' % k, 2, 2, 2), at(10 * k + .5)))])
    works = d.analyzeInterference

    def picky(inp):
        if any(b.parentComponent.name == 'Block 5' for b in inp.bodies):
            raise RuntimeError('no')
        return works(inp)
    d.analyzeInterference = picky
    s = scan(d)
    assert s.failed == {'Overlap': 1} and len(names(s, 'Overlap')) == 7 and len(d.calls) < 7, (s.failed, d.calls, names(s, 'Overlap'))

    # what is inside a hidden assembly is not even read
    class Unread(Occ):
        isVisible = property(lambda self: 1 / 0)
    closed = Occ(Comp('Closed', 1, 1, 1), at(0))
    closed.isVisible = False
    s = scan(Design(closed, Unread(pin, at(0), 1, closed)))
    assert s.hidden == ['Closed'] and not s.failed and not s.bodies, (s.hidden, s.failed)

    # copies in one place with other neighbours: each overlap goes to its own copy
    d = Design(Occ(pin, at(0), 1), Occ(pin, at(0), 2), Occ(block, at(.5), 1), Occ(Comp('Post', 1, 1, 1), at(-.25)), Occ(pin, at(.25), 3))
    s = scan(d)
    for (a, b), p in s.pairs.items():
        lo, hi = [max(s.bodies[i].box[0][0] for i in (a, b))], [min(s.bodies[i].box[1][0] for i in (a, b))]
        assert review.on_purpose(s.bodies[a], s.bodies[b]) or abs(p.overlap - 100 * max(0, hi[0] - lo[0])) < 1e-6, (a, b, p)

    # Fusion cannot work out the volume of one overlap: the others are still found
    class NoVolume:
        boundingBox = NS(minPoint=P(.5, 0, 0), maxPoint=P(1, 1, 1))
        volume = property(lambda self: 1 / 0)
    d = Design(Occ(pin, at(0), 1), Occ(pin, at(.5), 2), Occ(block, at(29.5), 1), Occ(pin, at(30), 3))
    real_call = d.analyzeInterference
    d.analyzeInterference = lambda inp: Bag([NS(entityOne=pin.body, entityTwo=pin.body, interferenceBody=NoVolume())] * (sum(b.parentComponent is pin for b in inp.bodies) == 2) + [r for r in real_call(inp) if block.body in (r.entityOne, r.entityTwo)])
    s = scan(d)
    assert s.failed == {'Overlap': 1} and names(s, 'Overlap') == [('Block', 'Pin')], (s.failed, s.findings)

    # a hidden assembly is named, not checked, and Floating is no longer certain
    left, right, base = Occ(pin, at(0), 1), Occ(pin, at(30), 2), Occ(Comp('Drivetrain', 40, 1, 1), at(0))
    base.isVisible = base.bRepBodies[0].isVisible = False
    s = scan(Design(left, right, base))
    f, = s.findings
    assert s.hidden == ['Drivetrain'] and f.check == 'Floating' and f.level == review.LOOK and 'hidden' in f.text, (s.hidden, s.findings)

    # a joint Fusion cannot read is counted, and the other joints still hold
    class BadJoint:
        occurrenceOne = property(lambda self: 1 / 0)
    class BadList(Bag):
        def item(self, i):
            if self[i] is None:
                raise RuntimeError("object does not belong to the occurrence's component")
            return self[i]

        def __iter__(self):
            raise RuntimeError('one bad item stops the whole loop')
    left, right = Occ(pin, at(0), 1), Occ(pin, at(30), 2)
    d = Design(left, right)
    d.rootComponent.allJoints = BadList([BadJoint(), None, NS(occurrenceOne=left, occurrenceTwo=right)])
    s = scan(d)
    assert s.failed == {'Floating': 2} and not s.findings, (s.failed, s.findings)

    # an imported assembly is one bought part, from its top copy down
    lid = Comp('Lid', 1, 1, 1)
    hub = Comp('Hub', 1, 1, 1)
    hub.allOccurrences = Bag([NS(component=lid), NS(component=lid)])
    for c in (lid, hub):
        c.sketches, c.features = Bag(), Bag()
    top = Occ(hub, FLAT)
    s = scan(Design(top, Occ(lid, FLAT, 1, top), Occ(lid, at(5), 2, top)))
    assert all(b.bought and b.name == 'Hub' and b.occ == 'Hub:1' for b in s.bodies.values()) and not s.findings and not s.failed, (s.bodies, s.findings, s.failed)

    # bodies inside one bought part are not compared; a design with nothing in it is fine
    occs = [Occ(channel, FLAT)]
    occs[0].bRepBodies.append(Placed(occs[0]))
    assert not scan(Design(*occs)).findings
    assert scan(Design()).findings == []
    panel()
    print('Design Review -> positions, copies, bought parts, joints, subassembly, hollow box, pockets, unreadable part, selected only, changed design, failed call ok')


if __name__ == '__main__':
    main()
