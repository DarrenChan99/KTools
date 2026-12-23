"""Laser Sheet's command against stand-in Fusion shapes (cm, like Fusion). Run in a fresh Python process."""
import json
import math
import os
import sys
import tempfile
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ktools_pkg  # noqa: E402,F401  (import KTools = this checkout)


class V(NS):
    def __init__(self, x, y, z=0.0):
        super().__init__(x=x, y=y, z=z)

    def dotProduct(self, o):
        return self.x * o.x + self.y * o.y + self.z * o.z


core = NS(Point3D=NS(create=V), SurfaceTypes=NS(PlaneSurfaceType=0), PaletteDockingStates=NS(PaletteDockStateRight=1, PaletteDockStateFloating=4),
          UserInterfaceThemes=NS(DarkBlueUserInterfaceTheme=1), Line3D=NS(classType=lambda: 'line'), Circle3D=NS(classType=lambda: 'circle'), Arc3D=NS(classType=lambda: 'arc'))
for name in ('CommandCreated', 'Command', 'InputChanged', 'ValidateInputs', 'Custom', 'HTML', 'UserInterfaceGeneral'):
    setattr(core, name + 'EventHandler', object)
fusion = NS(BRepBody=NS(cast=lambda e: e if isinstance(e, Body) else None), BRepFace=NS(cast=lambda e: e if isinstance(e, Face) else None),
            Profile=NS(cast=lambda e: e if isinstance(e, Profile) else None))
sys.modules['adsk'] = NS(core=core, fusion=fusion)
sys.modules['adsk.core'], sys.modules['adsk.fusion'] = core, fusion
os.environ['KTOOLS_USER_DIR'] = tempfile.mkdtemp()
HOME = tempfile.mkdtemp()


def line(a, b):
    at = lambda t: V(*[p + (q - p) * t for p, q in zip(a, b)])
    return NS(objectType='line', evaluator=NS(getParameterExtents=lambda: (True, 0, 1), getPointAtParameter=lambda t: (True, at(t))))


def square(turn, x0, y0, x1, y1, z):
    q = [turn(x, y, z) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    return [line(q[k], q[(k + 1) % 4]) for k in range(4)]


def circle(turn, x, y, z, r):
    return [NS(objectType='circle', center=V(*turn(x, y, z)), radius=r, evaluator=NS(getParameterExtents=lambda: (True, 0, 1), getPointAtParameter=lambda t: (True, V(*turn(x + r, y, z)))))]


class Face:
    assemblyContext = nativeObject = None

    def __init__(self, body, loops, normal, at, area, surface=0):
        self.body, self.geometry, self.area, self.pointOnFace = body, NS(surfaceType=surface), area, V(*at)
        self.evaluator = NS(getNormalAtPoint=lambda p: (True, V(*normal)))
        self.loops = [NS(isOuter=k == 0, edges=[NS(geometry=c, evaluator=c.evaluator) for c in lp]) for k, lp in enumerate(loops)]


class Body:
    """A plate w x h x t cm with a hole of 0.4 cm, and optionally a pocket in the top that does not go through."""
    assemblyContext = nativeObject = None

    def __init__(self, name, w, h, t, pocket=False, tilt=0.0, alone=True):
        c, s = math.cos(tilt), math.sin(tilt)
        turn = lambda x, y, z: (x * c + z * s, y, -x * s + z * c)
        self.name = 'Body1'
        self.parentComponent = NS(name=name, bRepBodies=NS(count=1 if alone else 2))
        self.faces = []
        for z, up in ((0, -1), (t, 1)):
            loops = [square(turn, 0, 0, w, h, z), circle(turn, 1, 1, z, 0.2)] + ([square(turn, 2, 1, 3, 2, z)] if pocket and up > 0 else [])
            self.faces.append(Face(self, loops, turn(0, 0, up), turn(w / 2, h / 2, z), w * h + (0.1 if up > 0 and not pocket else 0) - (0 if up < 0 else pocket)))
        self.faces.append(Face(self, [], turn(1, 0, 0), turn(w, h / 2, t / 2), h * t))


class Copy:
    """The same body in another place of the assembly."""
    def __new__(cls, body):
        c = object.__new__(Body)
        c.__dict__.update(body.__dict__, nativeObject=body, assemblyContext='occurrence')
        return c


ELL = [(0, 0), (6, 0), (6, 1), (2, 1), (2, 4), (0, 4)]


class Profile:
    """An L in a sketch. Fusion gives a profile as a flat face; turn puts it on any plane."""
    def __init__(self, turn, facing=1):
        q, unit = [turn(x, y, 0) for x, y in ELL], lambda x, y, z: V(*[b - a for a, b in zip(turn(0, 0, 0), turn(x, y, z))])
        self.parentSketch = NS(name='Logo', xDirection=unit(1, 0, 0), yDirection=unit(0, 1, 0))
        self.face = Face(None, [[line(q[k], q[(k + 1) % 6]) for k in range(6)], circle(turn, 1, 2, 0, 0.2)], (lambda n: (n.x, n.y, n.z))(unit(0, 0, facing)), q[0], 12)


class Inputs(dict):
    itemById = dict.get

    @property
    def count(self):
        return len(self)

    def item(self, i):
        return list(self.values())[i]

    def addSelectionInput(self, id_, name, tip):
        self[id_] = NS(id=id_, selectionCount=0, filters=[])
        s = self[id_]
        s.addSelectionFilter, s.setSelectionLimits = s.filters.append, lambda *a: setattr(s, 'limits', a)
        return s

    def addTextBoxCommandInput(self, id_, *a):
        self[id_] = NS(id=id_, text='', formattedText='')
        return self[id_]


from KTools.commands import common, laser_cmd  # noqa: E402
from KTools.core import laser  # noqa: E402

core.GroupCommandInput = NS(cast=lambda x: None)
ran, events, palettes = [], [], {}


class Palette:
    def __init__(self, id_):
        self.id, self.sent, self.isVisible, self.incomingFromHTML, self.closed = id_, [], True, NS(add=lambda h: None), NS(add=lambda h: None)

    def sendInfoToHTML(self, action, data):
        self.sent.append((action, json.loads(data)))

    def setMinimumSize(self, *a):
        pass

    def deleteMe(self):
        del palettes[self.id]


def add_palette(id_, *a):
    palettes[id_] = Palette(id_)
    return palettes[id_]


definitions = NS(itemById=lambda k: NS(execute=lambda: ran.append(k), deleteMe=lambda: None))
common.ui = lambda: NS(palettes=NS(itemById=palettes.get, add=add_palette), commandDefinitions=definitions)
listened = []
common.app = lambda: NS(registerCustomEvent=lambda k: listened.append(k) or NS(add=lambda h: None), unregisterCustomEvent=lambda k: None, fireCustomEvent=lambda k, d: events.append(json.loads(d)),
                        preferences=NS(generalPreferences=NS(activeUserInterfaceTheme=1)))


def dialog(cmd, *picks):
    inputs = Inputs()
    cmd.build(None, inputs)
    sel = inputs['parts']
    sel.selectionCount, sel.selection = len(picks), lambda i: NS(entity=picks[i])
    cmd.changed(inputs, sel)
    return inputs


def size(part):
    b = laser.poly_bbox(laser.polygon(part['loops'][0]))
    return tuple(sorted(round(v, 3) for v in (b[2] - b[0], b[3] - b[1])))


def main():
    cmd = laser_cmd.LaserCommand()
    flat = lambda x, y, z: (x, y, z)
    plate, tilted, thick = Body('Side plate v12', 8, 5, 0.3), Body('Tilted', 8, 5, 0.3, tilt=0.6), Body('Thick', 4, 3, 0.6)

    # nothing picked
    inputs = dialog(cmd)
    assert not cmd.valid(inputs) and list(inputs) == ['parts', 'info'], list(inputs)
    assert set(inputs['parts'].filters) == {'PlanarFaces', 'SolidBodies', 'Profiles'}

    # a body, a face and a profile all give true sizes, also when tilted in space
    for pick, want, name in ((plate, (50, 80), 'Side plate'), (tilted.faces[0], (50, 80), 'Tilted'), (Profile(flat), (40, 60), 'Logo')):
        inputs = dialog(cmd, pick)
        assert cmd.valid(inputs), inputs['info'].formattedText
        rows, warnings = cmd.read_all(inputs)
        assert [size(r['part']) for r in rows] == [want] and rows[0]['part']['name'] == name and not warnings, (rows, warnings)
        assert len(rows[0]['part']['loops']) == 2

    # never mirrored, on any plane and whichever way Fusion's face looks
    def corners(part, a):
        pts = [q for e in laser.place(part, (0, 0, 0, a))[0] for q in e[1:]]
        x, y = min(q[0] for q in pts), min(q[1] for q in pts)
        return sorted({(round(q[0] - x, 2), round(q[1] - y, 2)) for q in pts})
    want = laser.part('L', [[('L', tuple(10 * v for v in ELL[k]), tuple(10 * v for v in ELL[(k + 1) % 6])) for k in range(6)]])
    for turn in (flat, lambda x, y, z: (x, -z, y), lambda x, y, z: (x * 0.8 + z * 0.6, y, -x * 0.6 + z * 0.8)):
        for facing in (1, -1):
            got = cmd.read_all(dialog(cmd, Profile(turn, facing)))[0][0]['part']
            assert any(corners(got, a) == corners(want, 0) for a in (0, 90, 180, 270)), (corners(got, 0), facing)

    # copies of one component are one row; a body of a part with several bodies uses its own name
    rows, warnings = cmd.read_all(dialog(cmd, Copy(plate), Copy(plate), Profile(flat)))
    assert [r['copies'] for r in rows] == [2, 1] and not warnings, (rows, warnings)
    assert cmd.read_all(dialog(cmd, Body('Frame', 8, 5, 0.3, alone=False)))[0][0]['part']['name'] == 'Body1'

    # warnings
    text = ' '.join(cmd.read_all(dialog(cmd, plate, thick))[1])
    assert 'thick' in text and '3 mm' in text and '6 mm' in text, text
    pocket = Body('Pocketed', 8, 5, 0.3, pocket=True)
    text = ' '.join(cmd.read_all(dialog(cmd, pocket.faces[1]))[1])
    assert 'Pocketed' in text and 'through' in text, text
    assert 'Pocketed' in ' '.join(cmd.read_all(dialog(cmd, pocket.faces[0]))[1])         # the pocket is on the other side

    # a curved face is refused, and the dialog says why
    inputs = dialog(cmd, Face(plate, [], (0, 0, 1), (0, 0, 0), 1, surface=1))
    assert not cmd.valid(inputs) and 'flat' in inputs['info'].formattedText, inputs['info'].formattedText

    # OK opens the panel from a custom event; the page asks for its data when it has loaded
    add_palette('KToolsLaserPanel')                # left by an older copy of KTools: its handlers are gone
    inputs = dialog(cmd, plate, plate, thick)
    cmd.execute(inputs, False)
    assert events.pop() == {'do': 'open'} and not palettes
    cmd.panel.fired({'do': 'open'})
    p = palettes['KToolsLaserPanel']
    assert listened == ['KTools.Laser'], listened        # not again from inside its own event
    assert p.dockingState == core.PaletteDockingStates.PaletteDockStateFloating
    cmd.panel.message('ready', {})
    sent = dict(p.sent)
    assert sent['theme'] == {'name': 'dark'} and [x['copies'] for x in sent['parts']['parts']] == [2, 1] and sent['parts']['gap'] == 2 and len(sent['parts']['warnings']) == 1

    # saving: exact shapes, to Downloads, and a refused layout writes nothing
    real, os.path.expanduser = os.path.expanduser, lambda s: s.replace('~', HOME)
    os.mkdir(os.path.join(HOME, 'Downloads'))
    job = dict(name='robot', sheet=[501.65, 279.4], gap=2, used=[], pick=sent['parts']['pick'], poses=[[0, 10, 10, 0], [0, 100, 10, 0], [1, 200, 10, 0]])
    p.sent.clear()
    cmd.panel.message('save', job)
    assert p.sent[0][0] == 'saved' and p.sent[0][1]['file'] == 'robot.dxf' and p.sent[0][1]['count'] == 3, p.sent
    p.sent.clear()
    cmd.panel.message('save', dict(job, poses=[[0, 10, 10, 0], [0, 20, 10, 0]]))
    assert p.sent[0][0] == 'status' and p.sent[0][1]['error'] and 'overlap' in p.sent[0][1]['text'], p.sent
    assert os.listdir(os.path.join(HOME, 'Downloads')) == ['robot.dxf']
    cmd.panel.message('settings', dict(sheet=[300, 200], gap=1.5))
    assert laser.load_settings() == dict(sheet=[300.0, 200.0], gap=1.5)

    # Pick parts opens the dialog again. The panel, with what was drawn on it, stays; new parts go straight to it
    cmd.panel.message('pick', {})
    assert events.pop() == {'do': 'pick'}
    cmd.panel.fired({'do': 'pick'})
    assert ran == ['KToolsLaser']
    cmd.shutdown()                                       # common._Created calls this whenever the dialog opens
    assert palettes['KToolsLaserPanel'] is p
    p.sent.clear()
    cmd.execute(dialog(cmd, thick, plate), False)
    cmd.panel.message('save', job)                       # the page still shows the parts picked before
    assert p.sent[-1][0] == 'status' and p.sent[-1][1]['error'], p.sent
    assert os.listdir(os.path.join(HOME, 'Downloads')) == ['robot.dxf']
    cmd.panel.fired(events.pop())
    assert palettes['KToolsLaserPanel'] is p and [len(x[1]['parts']) for x in p.sent if x[0] == 'parts'] == [2]
    cmd.undefine()                                       # KTools stops
    assert not palettes
    os.path.expanduser = real
    print('Laser Sheet command: all checks passed')


main()
