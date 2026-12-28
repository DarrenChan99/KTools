"""Make, edit and edit again every part with a timeline icon, against a stand-in Fusion timeline.

The stand-in enforces what real Fusion refused in tools/GearIconTest: see the list at the top of commands/icon.py.
It checks the order of the calls and that nothing is left behind, not the shapes. Run in a fresh Python process.
"""
import json
import math
import os
import sys
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_dialogs as cd  # noqa: E402  (installs the stand-in adsk modules)
from KTools.commands import common, icon  # noqa: E402

core, fusion = sys.modules['adsk.core'], sys.modules['adsk.fusion']
tl = []                       # every step, in order; a packed step has .box set to its icon
mark = [0]                    # the marker: steps before this index are computed


class Thing(object):
    """A Fusion object: compared by identity, any attribute can be set."""
    def __init__(self, **kw):
        self.__dict__.update(kw)


def shown():
    return [s for s in tl if not s.box]


class Step(Thing):
    kind = 'feature'
    box = group = None
    healthState = 0
    errorOrWarningMessage = ''
    isLightBulbOn = True

    def __init__(self, comp, name='Step', **kw):
        super().__init__(comp=comp, _name=name, **kw)
        tl.insert(mark[0], self)
        mark[0] += 1

    @property
    def name(self):
        return self._name

    @name.setter
    def name(self, v):
        taken = {s._name for s in tl if s is not self and s.comp is self.comp and s.kind != 'icon'}
        self._name = v + ' (1)' if v in taken else v

    @property
    def timelineObject(self):
        me = self

        def roll(before):
            assert not me.box, 'a step inside an icon cannot be rolled to'
            mark[0] = tl.index(me) + (0 if before else 1)
            return True
        return NS(index=tl.index(me), rollTo=roll, parentGroup=self.group)

    def deleteMe(self):
        assert self in tl and not self.box, self._name
        assert not (self.group and self.group.isCollapsed), 'inside a closed group'
        assert not any(getattr(s, 'sketch', None) is self for s in tl), 'deleted a sketch that a step still uses: ' + self._name
        k = tl.index(self)
        tl.remove(self)
        if k < mark[0]:
            mark[0] -= 1
        return True

    def ready(self):
        assert mark[0] == tl.index(self), 'roll the timeline to just before "%s" first' % self._name


class Feature(Step):
    def __init__(self, comp, inp):
        super().__init__(comp, 'Extrude1', sketch=inp.sketch, inp=inp)
        if inp.op == 'new':
            comp.made.append(Thing(name='Body1', opacity=1.0, boundingBox=box()))
        self.bodies = NS(item=lambda i: comp.made[0])

    @property
    def profile(self):
        return self.sketch

    @profile.setter
    def profile(self, sk):
        self.ready()
        assert self.sketch in tl, 'curProfile: the old outline was deleted first'
        self.sketch = first(sk)

    def __getattr__(self, name):
        if name.startswith('set'):
            return lambda *a: self.ready() or setattr(self, 'extent', (name, a))
        raise AttributeError(name)


def box():
    return NS(minPoint=NS(distanceTo=lambda q: 5.0), maxPoint=0)


def first(prof):
    return (prof[0] if isinstance(prof, list) else prof).sketch


class Input(Thing):
    def __getattr__(self, name):
        if name.startswith('set'):
            return lambda *a: self.__dict__.__setitem__('extent', (name, a))
        raise AttributeError(name)


class Features(object):
    def __init__(self, comp, op=None):
        self.comp = comp

    def createInput(self, prof, *rest):
        return Input(sketch=first(prof), op=rest[-1])

    def add(self, inp):
        assert inp.sketch in tl
        return Feature(self.comp, inp)


class Sweep(Feature):
    def __init__(self, comp, inp):
        super().__init__(comp, inp)
        self.twistAngle = NS(expression=inp.twistAngle)


class Sweeps(Features):
    def createInput(self, prof, path, op):
        return Input(sketch=first(prof), op=op)

    def add(self, inp):
        return Sweep(self.comp, inp)


class Mirrors(object):
    def __init__(self, comp):
        self.comp = comp

    def createInput(self, things, plane):
        return NS()

    def add(self, inp):
        return Step(self.comp, 'Mirror1', bodies=None)


class Icon(Step):
    kind = 'icon'
    assemblyContext = nativeObject = None

    def __init__(self, comp, definition):
        super().__init__(comp, 'Icon1', definition=definition, values={}, parentComponent=comp)
        self.customNamedValues = NS(value=self.values.get, addOrSetValue=self.values.__setitem__)

    @property
    def features(self):
        return [s for s in tl if s.box is self]

    def setStartAndEndFeatures(self, a, b):
        self.ready()
        if a is None:
            for s in self.features:
                s.box = None
            return True
        self.wrap(a, b)
        return True

    def wrap(self, a, b):
        i, j = tl.index(a), tl.index(b)
        for s in tl[i:j + 1]:
            assert s.kind not in ('component', 'icon') and s.comp is self.comp, 'Not a valid feature type: ' + s._name
            s.box = self


class Icons(object):
    def __init__(self, comp):
        self.comp = comp

    def createInput(self, definition):
        return Input(definition=definition)

    @property
    def count(self):
        return len(self._all())

    def item(self, i):
        return self._all()[i]

    def _all(self):
        return [s for s in tl if s.kind == 'icon' and s.comp is self.comp]

    def add(self, inp):
        _, (a, b) = inp.extent
        cf = Icon(self.comp, inp.definition)
        tl.remove(cf)                                      # Fusion lists the icon before the steps it holds
        tl.insert(tl.index(a), cf)
        cf.wrap(a, b)
        return cf


class Point(Thing):
    def move(self, v):
        self.geometry = NS(x=self.geometry.x + v.x, y=self.geometry.y + v.y)
        return True


class Sketch(Step):
    kind = 'sketch'

    def __init__(self, comp, plane):
        super().__init__(comp, 'Sketch1', loops=[], plane=plane)
        self.xDirection, self.yDirection = cd.Vec(1, 0, 0), cd.Vec(0, 1, 0)
        self.sketchCurves = NS(sketchLines=NS(addByTwoPoints=self._line, item=lambda i: self.line))

    def _line(self, a, b):
        self.line = NS(startSketchPoint=Point(geometry=a), endSketchPoint=Point(geometry=b), isConstruction=False)
        return self.line

    def modelToSketchSpace(self, p):
        return NS(x=p.x, y=p.z if self.plane == 'xz' else p.y, z=0)

    @property
    def profiles(self):
        out = [NS(sketch=self, profileLoops=NS(count=1)) for _ in self.loops]
        if len(out) == 2 and self.plane == 'xy' and self.comp.root.belt:
            out[0].profileLoops.count = 2
        return cd.Bag(out)


class Component(object):
    def __init__(self, root=None):
        self.root, self.made, self._name = root or self, [], ''
        self.belt = False
        self.attributes = Attributes()
        self.xYConstructionPlane, self.xZConstructionPlane, self.zConstructionAxis = 'xy', 'xz', 'z'
        self.sketches = NS(add=lambda plane: Sketch(self, plane), addWithoutEdges=lambda face: Sketch(self, 'face'))
        self.constructionPlanes = NS(createInput=lambda: NS(setByOffset=lambda *a: None), add=lambda i: Plane(self, 'Plane1'))
        self.features = NS(extrudeFeatures=Features(self), revolveFeatures=Features(self), sweepFeatures=Sweeps(self),
                           mirrorFeatures=Mirrors(self), customFeatures=Icons(self), createPath=lambda line: line)
        self.occurrences = NS(addNewComponent=lambda m: self._new(m))

    @property
    def name(self):
        return self._name

    @name.setter
    def name(self, v):
        self._name = v + ' (1)' if v in [o.component._name for o in occs if o.component is not self] else v

    def _new(self, matrix):
        occ = Occurrence(component=Component(self.root), initialTransform=matrix.copy(), isLightBulbOn=True)
        occ.step = Step(occ.component, 'Component')
        occ.step.kind = 'component'
        occs.append(occ)
        return occ

    def allOccurrencesByComponent(self, comp):
        return [o for o in occs if o.component is comp]

    @property
    def bRepBodies(self):
        return cd.Bag(self.made)


class Plane(Step):
    kind = 'plane'


class Occurrence(Thing):
    """Placed by its first position until it is dragged; a drag leaves a position to capture."""
    nativeObject = None
    fullPathName = 'Part:1'
    isGrounded = False
    dragged = None

    def __init__(self, **kw):
        super().__init__(**kw)
        self.joints, self.asBuiltJoints, self.rigidGroups = NS(count=0), NS(count=0), NS(count=0)

    @property
    def transform2(self):
        return (self.dragged or self.initialTransform).copy()

    @transform2.setter
    def transform2(self, m):
        self.dragged = m.copy()
        shots.hasPendingSnapshot = True


class Shots(object):
    hasPendingSnapshot, count = False, 0

    def add(self):
        assert self.hasPendingSnapshot
        self.hasPendingSnapshot, self.count = False, self.count + 1


shots = Shots()


class Attributes(dict):
    def add(self, group, name, value):
        self[name] = value

    def itemByName(self, group, name):
        return NS(value=self[name]) if name in self else None


def attributes(group, name):
    return [NS(value=o.component.attributes[name], parent=o.component) for o in occs if name in o.component.attributes]


occs = []


class Matrix(object):
    def __init__(self, axes=None):
        self.axes = axes or (cd.Vec(0, 0, 0), cd.Vec(1, 0, 0), cd.Vec(0, 1, 0), cd.Vec(0, 0, 1))

    @staticmethod
    def create():
        return Matrix()

    def copy(self):
        return Matrix(tuple(cd.Vec(v.x, v.y, v.z) for v in self.axes))

    def setWithCoordinateSystem(self, *axes):
        self.axes = tuple(cd.Vec(v.x, v.y, v.z) for v in axes)

    def getAsCoordinateSystem(self):
        return self.copy().axes

    def asArray(self):
        return [getattr(v, k) for v in self.axes for k in 'xyz']

    @property
    def translation(self):
        return self.copy().axes[0]

    @translation.setter
    def translation(self, v):
        self.axes = (cd.Vec(v.x, v.y, v.z),) + self.axes[1:]


def cast(cls):
    return NS(cast=lambda x: x if isinstance(x, cls) else None)


def scene():
    """An empty design."""
    tl.clear(), occs.clear()
    shots.__dict__.clear()
    mark[0] = 0
    root = Component()
    timeline = Line()
    active[0] = None
    picked = []
    core.Matrix3D, core.ObjectCollection = Matrix, NS(create=cd.Bag)
    core.Vector3D = NS(create=cd.Vec)
    fusion.FeatureOperations = NS(NewBodyFeatureOperation='new', JoinFeatureOperation='join', CutFeatureOperation='cut')
    fusion.DistanceExtentDefinition = NS(create=lambda v: v)
    fusion.ExtentDirections = NS(PositiveExtentDirection=0, NegativeExtentDirection=1)
    fusion.SweepOrientationTypes = NS(PerpendicularOrientationType=0)
    fusion.FeatureHealthStates = NS(HealthyFeatureHealthState=0)
    fusion.Sketch, fusion.SweepFeature, fusion.CustomFeature = cast(Sketch), cast(Sweep), cast(Icon)
    common.design = lambda: NS(rootComponent=root, activeOccurrence=active[0], activateRootComponent=lambda: active.__setitem__(0, None), timeline=timeline, findEntityByToken=tokens.get,
                               findAttributes=attributes, snapshots=shots)
    boxes = []
    common.ui = lambda: NS(messageBox=lambda text, title: boxes.append(text),
                           activeSelections=NS(count=len(picked), item=lambda i: NS(entity=picked[i])))
    common.draw_loops = lambda sk, loops: sk.loops.extend(loops)
    return root, picked


tokens = {}
active = [None]               # the active occurrence


class Line(object):
    """The timeline as the user sees it: steps inside an icon do not count."""
    timelineGroups = NS(add=lambda a, b: NS())
    count = property(lambda self: len(shown()))

    def moveToEnd(self):
        mark[0] = len(tl)

    @property
    def markerPosition(self):
        return len([s for s in tl[:mark[0]] if not s.box])

    @markerPosition.setter
    def markerPosition(self, k):
        mark[0] = tl.index(shown()[k]) if k < self.count else len(tl)


def setting(inputs, **kw):
    for k, v in kw.items():
        inp = cd.find(inputs, k)
        if getattr(inp, 'listItems', None):
            common.dd_select(inp, v)
        else:
            inp.value = v


def dialog(cmd, part=None):
    """Open the dialog as common._Created does."""
    inputs = cd.Inputs()
    cmd.part = part
    cmd.build(None, inputs)
    if part:
        cmd.reopen(inputs)
    return inputs


def ok(cmd, inputs):
    assert cmd.valid(inputs), inputs['info'].text
    common.created.clear(), icon.packed.clear()
    cmd.execute(inputs, False)
    assert icon.packed
    assert mark[0] == len(tl), 'the timeline marker was left behind'
    loose = [s.name for s in tl if not s.box and s.kind not in ('component', 'icon') and s.comp is not cmd_root[0]]
    assert not loose, loose
    for s in tl:
        if s.box:
            assert '(1)' not in s.name and s.name != 'Step', s.name
    return [s.name for s in tl if s.box is icon.packed[0]]


cmd_root = [None]


def edit(cmd, picked, cf, **change):
    picked[:] = [cf]
    inputs = dialog(cmd, icon.Part())
    setting(inputs, **change)
    cmd.changed(inputs, None)
    return ok(cmd, inputs)


def check(cmd, first_settings, changes, belt=False):
    root, picked = scene()
    root.belt = belt
    cmd_root[0] = root
    icon.definitions[cmd.ID] = cmd.ID
    inputs = dialog(cmd)
    setting(inputs, **first_settings)
    cmd.changed(inputs, None)
    names = [ok(cmd, inputs)]
    cf = icon.packed[0]
    later = Step(root, 'Users fillet')                     # the user's own work after the part
    for change in changes:
        names.append(edit(cmd, picked, cf, **change))
        assert tl[-1] is later and later in tl and len(occs) == 1 and len(cf.comp.made) == 1
        saved = json.loads(cf.values['ktools'])
        for k, v in change.items():
            got = saved['inputs'][k]
            assert (got[0] if isinstance(got, list) else got) == v, (k, got, v)
    # an edit preview builds a stand-in beside the hidden part; Fusion undoes both
    picked[:] = [cf]
    inputs = dialog(cmd, icon.Part())
    before = [s.name for s in tl if s.box is cf]
    cmd.execute(inputs, True)
    assert not occs[0].isLightBulbOn and len(occs) == 2 and [s.name for s in tl if s.box is cf] == before
    print(cmd.NAME, *('\n    ' + ', '.join(n) for n in names))
    return names, cf


def lighten_edit(cmd):
    """Pockets on the user's own plate: cut, then edit on the remembered face without any picks."""
    from KTools.commands import lighten_cmd
    root, picked = scene()
    icon.definitions[cmd.ID] = cmd.ID
    plate = Step(root, 'Users plate')
    body = Thing(name='Plate', parentComponent=root, boundingBox=box(), volume=1,
                 material=NS(name='Aluminum 6061'), physicalProperties=NS(mass=1, volume=1))
    pts = [(0, 0), (12, 0), (12, 6), (0, 6)]
    edges = [cd.segment(pts[i], pts[(i + 1) % 4]) for i in range(4)]
    face = Thing(entityToken='FACE', body=body, pointOnFace=cd.Vec(0, 0, 0), loops=[NS(isOuter=True, edges=edges)])
    body.faces = [face]

    def find(token):
        cf = next(s for s in tl if s.kind == 'icon')
        assert mark[0] <= tl.index(cf) or not [s for s in tl[:mark[0]] if s.name == 'Pockets'], 'the face is read after it was cut'
        return [face]
    keep = lighten_cmd._thickness, lighten_cmd._normal, lighten_cmd._rank_face
    lighten_cmd._thickness, lighten_cmd._normal = lambda b, f: 3.0, lambda f: cd.Vec(0, 0, 1)
    lighten_cmd._rank_face = lambda f: ['Voronoi', 'Truss', 'Honeycomb']
    lighten_cmd._native = lambda e: e
    fusion.BRepFace, fusion.BRepBody = NS(cast=lambda x: x if x is face else None), NS(cast=lambda x: x)
    design = common.design
    common.design = lambda: NS(**dict(vars(design()), findEntityByToken=find))
    cmd_root[0] = None
    inputs = dialog(cmd)
    inputs['part'].selectionCount, inputs['part'].selection = 1, lambda i: NS(entity=face)
    cmd.changed(inputs, inputs['part'])
    setting(inputs, output=lighten_cmd.OUTPUTS[0])
    cmd.changed(inputs, inputs['output'])
    assert cmd.valid(inputs), inputs['info'].text
    icon.packed.clear()
    cmd.execute(inputs, False)
    cf = icon.packed[0]
    steps = lambda: [s.name for s in tl if s.box is cf]
    assert steps() == ['Pockets sketch', 'Pockets'], steps()
    later = Step(root, 'Users fillet')
    was = tl[-2].sketch
    picked[:] = [cf]
    inputs = dialog(cmd, icon.Part())
    assert common.dd_value(inputs['mode']) == 'Voronoi' and cmd.thickness == 3.0
    setting(inputs, mode='Truss', output=lighten_cmd.OUTPUTS[1])
    cmd.changed(inputs, inputs['mode'])
    cmd.execute(inputs, True)                              # preview: outlines only, undone by Fusion
    for s in [s for s in tl if s.kind == 'sketch' and not s.box]:
        s.deleteMe()
    icon.packed.clear()
    cmd.execute(inputs, False)
    assert icon.packed == [cf] and steps() == ['Pockets sketch', 'Pockets'] and tl[0] is plate and tl[-1] is later and was not in tl
    assert len(tl) == 5 and mark[0] == 5
    lighten_cmd._thickness, lighten_cmd._normal, lighten_cmd._rank_face = keep
    print('Lighten\n    ' + ', '.join(steps()))


def gap(a=0, b=1):
    """Distance between two parts, mm."""
    p, q = occs[a].transform2.translation, occs[b].transform2.translation
    return math.dist((p.x, p.y, p.z), (q.x, q.y, q.z)) * 10


def make(cmd, picked=None, **settings):
    inputs = dialog(cmd)
    setting(inputs, by='By distance')
    if picked:
        sel = cd.find(inputs, 'between')
        sel.selectionCount, sel.selection = 2, lambda i: NS(entity=picked[i])
    setting(inputs, **settings)
    cmd.changed(inputs, None)
    ok(cmd, inputs)
    return inputs, list(icon.packed)


def teeth(cf):
    data = cf.comp.attributes.get('gear') or cf.comp.attributes['pulley']
    return json.loads(data)['teeth']


def existing_history(gear):
    """Making or editing a part leaves the user's timeline as it was: marker, groups and active component."""
    root, picked = scene()
    cmd_root[0] = root
    run = lambda inputs: common._Execute(gear).notify(args(inputs))

    def args(inputs):
        return Thing(command=NS(commandInputs=inputs), executeFailed=False, executeFailedMessage='')
    mine = [Step(root, 'Mine %d' % k) for k in range(4)]
    work = Occurrence(component=Component(root), initialTransform=Matrix(), isReferencedComponent=False)
    work.activate = lambda: active.__setitem__(0, work)
    added = Component._new

    def steals(self, matrix):                               # as if Fusion switched to each new component
        occ = added(self, matrix)
        active[0] = occ
        return occ
    parent = common.active_parent
    common.active_parent = lambda: (root, None)
    Component._new = steals
    try:
        for was in (None, work):
            active[0] = was
            run(dialog(gear))
            assert icon.packed and active[0] is was
        # rolled back between the user's steps: the gear goes there and later steps stay behind the marker
        mark[0] = 2
        run(dialog(gear))
        assert [s for s in shown() if s in mine] == mine and tl.index(mine[2]) == mark[0] and active[0] is work
        cf = icon.packed[0]
        # edit it inside a closed group with the marker still rolled back
        cf.group = NS(isCollapsed=True)
        at, before = Line().markerPosition, shown()
        picked[:] = [cf]
        inputs = dialog(gear, icon.Part())
        setting(inputs, teeth=33)
        gear.changed(inputs, None)
        run(inputs)
        assert icon.packed == [cf] and teeth(cf) == 33
        assert Line().markerPosition == at and shown() == before and cf.group.isCollapsed and active[0] is work
    finally:
        Component._new, common.active_parent = added, parent
        gear.part = None
    print('Existing history\n    marker, closed group and active component stay as they were')


def pairs(by):
    gear, pulley, belt = by['Herringbone Gear'], by['Pulley'], by['Belt']

    # gears: exact distance, decimal ratio, each with an icon; editing the second one changes both and moves it
    root, picked = scene()
    cmd_root[0] = root
    inputs, cfs = make(gear, dist=6.0, ratio=2.35)
    assert len(cfs) == 2 and [s.kind for s in shown()] == ['component', 'icon'] * 2 and abs(gap() - 60) < 1e-6
    assert abs(teeth(cfs[1]) / teeth(cfs[0]) - 2.35) < 0.03, inputs['info'].text
    cfs[1].comp.name = 'Arm gear'
    was = teeth(cfs[0])
    edit(gear, picked, cfs[1], dist=8.0, ratio=1.5)
    assert set(icon.packed) == set(cfs) and len(occs) == 2 and teeth(cfs[0]) != was and abs(gap() - 80) < 1e-6
    assert abs(teeth(cfs[1]) / teeth(cfs[0]) - 1.5) < 0.02 and cfs[1].comp.name == 'Arm gear' and not shots.count
    assert cfs[0].values['ktools'] != cfs[1].values['ktools'] and occs[1].dragged is None

    # a match other than the first survives reopening
    picked[:] = [cfs[0]]
    inputs = dialog(gear, icon.Part())
    second = cd.find(inputs, 'match').listItems[1].name
    setting(inputs, match=second)
    gear.changed(inputs, None)
    ok(gear, inputs)
    picked[:] = [cfs[1]]
    assert common.dd_value(cd.find(dialog(gear, icon.Part()), 'match')) == second

    # preview of an edit: both hidden, both rebuilt at the new distance, nothing changed for real
    inputs = dialog(gear, icon.Part())
    setting(inputs, dist=10.0)
    gear.changed(inputs, None)
    gear.execute(inputs, True)
    assert not occs[0].isLightBulbOn and not occs[1].isLightBulbOn and len(occs) == 4 and abs(gap(2, 3) - 100) < 1e-6 and abs(gap() - 80) < 1e-6

    # dragged parts keep their direction; jointed parts are left alone and the user is told
    root, picked = scene()
    cmd_root[0] = root
    _, cfs = make(gear, dist=6.0, ratio=2.0)
    turned = occs[1].transform2
    turned.translation = cd.Vec(0, 6.0, 1.0)
    occs[1].transform2 = turned
    edit(gear, picked, cfs[0], dist=9.0)
    t = occs[1].transform2.translation
    assert abs(t.x) < 1e-9 and abs(t.y - 9) < 1e-9 and abs(t.z - 1) < 1e-9 and shots.count == 1
    occs[1].joints.count = 1
    said = []
    ui = common.ui
    common.ui = lambda: NS(**dict(vars(ui()), messageBox=lambda text, title: said.append(text)))
    edit(gear, picked, cfs[0], dist=7.0)
    assert abs(occs[1].transform2.translation.y - 9) < 1e-9 and 'yourself' in said[-1] and '70.00' in said[-1]

    # a copied pair is refused, a deleted partner is not brought back
    copy = Component(root)
    copy.attributes.update(cfs[1].comp.attributes)
    occs.append(Occurrence(component=copy, initialTransform=Matrix()))
    mark[0] = len(tl)
    extra = Icon(copy, 'x')
    extra.values.update(cfs[1].values)
    picked[:] = [cfs[0]]
    try:
        dialog(gear, icon.Part())['info'].text.index('copied')
    except (ValueError, AssertionError) as err:
        assert 'copied' in str(err), err
    tl.remove(extra), occs.pop(), occs.pop()
    mark[0] = len(tl)
    picked[:] = [cfs[0]]
    inputs = dialog(gear, icon.Part())
    assert 'was deleted' in inputs['info'].text
    ok(gear, inputs)
    assert icon.packed == [cfs[0]] and len(occs) == 1

    # teeth mode with a mating gear is a pair too
    root, picked = scene()
    cmd_root[0] = root
    inputs = dialog(gear)
    setting(inputs, mate=True)
    gear.changed(inputs, None)
    ok(gear, inputs)
    cfs = list(icon.packed)
    assert [teeth(c) for c in cfs] == [24, 48] and abs(gap() - 41.569) < 1e-3
    edit(gear, picked, cfs[1], mate_teeth=60)
    assert [teeth(c) for c in cfs] == [24, 60] and abs(gap() - 48.497) < 1e-3

    # pulleys go to the distance the belt fits, the belt sits between them, and any icon edits all three
    icon.definitions['KToolsPulleyBelt'] = 'belt'
    root, picked = scene()
    root.belt = True
    cmd_root[0] = root
    inputs, cfs = make(pulley, dist=12.0, ratio=2.0)
    assert 'within 0.12 mm of the 120.00 mm' in inputs['info'].text, inputs['info'].text
    assert len(cfs) == 3 and cfs[2].definition == 'belt' and abs(gap() - 120.12) < 1e-2 and abs(gap(0, 2) - gap() / 2) < 1e-6
    edit(pulley, picked, cfs[2], dist=15.0, ratio=2.35)
    assert set(icon.packed) == set(cfs) and abs(gap() - 150) < 0.3 and abs(gap(0, 2) - gap() / 2) < 1e-6
    make(pulley, dist=12.0, ratio=1.0, belt=False)
    assert len(icon.packed) == 2 and icon.packed[1].comp.name.endswith('(1)')
    edit(pulley, picked, icon.packed[1], ratio=1.5)
    assert '(1)' not in icon.packed[1].comp.name                 # Fusion's number is not mistaken for a name the user chose

    # picked holes: the parts sit on them, and the belt says how loose or tight it is
    def hole(x, y, z, up=1):
        return NS(geometry=NS(center=cd.Vec(x, y, z), normal=cd.Vec(0, 0, up)))
    fusion.SketchPoint = fusion.SketchCircle = NS(cast=lambda e: None)
    root, picked = scene()
    root.belt = True
    cmd_root[0] = root
    inputs, cfs = make(pulley, [hole(1, 2, 3), hole(1, 14, 3.5, -1)], ratio=2.0)
    a, b, c = (o.transform2.translation for o in occs)
    assert (a.x, a.y, a.z) == (1, 2, 3) and abs(b.y - 14) < 1e-9 and b.z == 3 and abs(c.y - 8) < 1e-9
    assert 'holes are 120.00 mm apart' in inputs['info'].text and 'loose' in inputs['info'].text, inputs['info'].text
    edit(pulley, picked, cfs[1], belt_w=1.5)
    assert abs(gap() - 120) < 1e-9
    try:
        make(gear, [hole(0, 0, 0), NS(geometry=NS(center=cd.Vec(5, 0, 0), normal=cd.Vec(0, 1, 0)))])
        raise SystemExit('tilted holes were accepted')
    except AssertionError as err:
        assert 'not parallel' in str(err)

    # the Belt tool makes only the belt
    root, picked = scene()
    root.belt = True
    cmd_root[0] = root
    inputs, cfs = make(belt, dist=20.0, ratio=1.5)
    assert len(cfs) == 1 and 'you asked for' in inputs['info'].text
    edit(belt, picked, cfs[0], ratio=1.62)
    print('Pairs\n    gears, mating gear, pulleys and belt, holes, joints, copies, deleted partner')


def main():
    by = {c.NAME: c for c in cd.COMMANDS}
    names, cf = check(by['Herringbone Gear'], {}, [dict(teeth=30), dict(width=2.0, helix=math.radians(25)), dict(bore_type='None'),
                                                  dict(bore_type='Round', mount='goBILDA 16 mm (M4)', teeth=40), dict(mount='None')])
    assert names[0] == ['Sweep path', 'Teeth', 'Second half', 'Bore'] or 'Teeth sketch' in names[0]
    assert 'Bore' not in names[3] and 'Mounting holes' in names[4] and 'Mounting holes' not in names[5]
    assert cf.name == cf.comp.name == cf.comp.made[0].name == 'Herringbone M1 40T'
    names, _ = check(by['Pulley'], {}, [dict(teeth=30), dict(flanges=False, mount='Counterbore'), dict(flanges=True, mount='None', hub_pilot=False),
                             dict(bore_type='Hex', bore=0.8, mount='Countersink', hub_recess=True, length=2.0)])
    order = ['Teeth', 'Flanges', 'Bore', 'Mounting holes', 'Counterbores', 'Countersinks', 'Hub recess', 'Hub pilot']
    for steps in names:                                    # flanges after the bore would fill it
        built = [s for s in steps if s in order]
        assert built == sorted(built, key=order.index), built
    check(by['Belt'], {}, [dict(width=1.5), dict(c2c=25.0, p2=30), dict(teeth_on=False), dict(teeth_on=True)], belt=True)

    lighten_edit(by['Lighten'])

    pairs(by)
    existing_history(by['Herringbone Gear'])
    gear = by['Herringbone Gear']

    # Fusion refuses the icon: the part is still made, and the run falls back to a timeline group
    root, picked = scene()
    icon.definitions.clear()
    icon.packed.clear()
    gear.execute(dialog(gear), False)
    assert not icon.packed and len(occs) == 1
    print('PASS · make, edit, pairs from distance and ratio, own names, fallback')


if __name__ == '__main__':
    main()
