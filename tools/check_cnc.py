"""CNC Plate from picked plates to saved files, against a stand-in Fusion (cm, like Fusion). Run in a fresh Python process.

The stand-in cuts for real: its post writes the path a bit would take, on the side the edge direction gives, so a wrong turn, corner,
or side shows up as metal cut from a plate. What it cannot show is whether Fusion itself behaves this way.
"""
import json
import math
import os
import sys
import tempfile
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ktools_pkg  # noqa: E402,F401  (import KTools = this checkout)

HOME = tempfile.mkdtemp()
os.makedirs(os.path.join(HOME, 'Downloads'))
os.environ.update(HOME=HOME, USERPROFILE=HOME)


class V(NS):
    def __init__(self, x, y, z):
        super().__init__(x=x, y=y, z=z)


class Matrix:
    create = staticmethod(lambda: Matrix())

    def setWithArray(self, a):
        self.a = a


def kind(name):
    return NS(cast=lambda g: g if getattr(g, 'kind', '') == name else None)


core = NS(Point3D=NS(create=V), Matrix3D=Matrix, Plane=kind('plane'), Cylinder=kind('cylinder'), Circle3D=kind('circle'), Arc3D=kind('arc'),
          ValueInput=NS(createByReal=float), GroupCommandInput=NS(cast=lambda x: x if hasattr(x, 'children') else None),
          DropDownStyles=NS(TextListDropDownStyle=1, LabeledIconDropDownStyle=0), DocumentTypes=NS(FusionDesignDocumentType=0))
for name in ('CommandCreated', 'Command', 'InputChanged', 'ValidateInputs', 'Custom', 'HTML', 'UserInterfaceGeneral'):
    setattr(core, name + 'EventHandler', object)
fusion = NS(Design=NS(cast=lambda d: d), DesignTypes=NS(ParametricDesignType=1))
cam = NS(CAM=NS(cast=lambda c: c), OperationTypes=NS(MillingOperation=0), SetupStockModes=NS(RelativeBoxStock=1), Operation=NS(cast=lambda o: o),
         LibraryLocations=NS(LocalLibraryLocation=0, CloudLibraryLocation=1), NCProgramPostProcessOptions=NS(create=lambda: None))
adsk = NS(core=core, fusion=fusion, cam=cam, doEvents=lambda: None)
sys.modules.update({'adsk': adsk, 'adsk.core': core, 'adsk.fusion': fusion, 'adsk.cam': cam})
from KTools.commands import cnc_job, common  # noqa: E402
from KTools.commands.cnc_cmd import CncCommand  # noqa: E402
from KTools.core import cnc  # noqa: E402

T = 3.175


class Body:
    """An extruded plate: loops = [(points or (x, y, d))], first the outline. m places it (rows of a 4 x 4 matrix, mm)."""

    def __init__(self, loops, t=T, m=None, extra=()):
        self.loops2, self.t, self.m, self.extra = loops, t, m or [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0], extra
        self.name, self.entityToken, self.nativeObject = 'Body1', str(id(self)), None

    def at(self, p):
        m = self.m
        return V(*[(m[4 * r] * p[0] + m[4 * r + 1] * p[1] + m[4 * r + 2] * p[2] + m[4 * r + 3]) / 10 for r in range(3)])

    def way(self, n):
        m = self.m
        return V(*[sum(m[4 * r + k] * n[k] for k in range(3)) for r in range(3)])

    def face(self, geometry, normal, on, **more):
        return NS(geometry=NS(kind=geometry), pointOnFace=self.at(on), evaluator=NS(getNormalAtPoint=lambda p: (True, self.way(normal))), **more)

    @property
    def faces(self):
        out, area = [], abs(cnc.area(self.loops2[0]))
        for z, n in ((self.t, 1), (0, -1)):
            loops = []
            for k, lp in enumerate(self.loops2):
                if len(lp) == 3 and not isinstance(lp[0], tuple):
                    x, y, d = lp
                    wall = self.face('cylinder', (1, 0, 0), (x + d / 2, y, 1), hole=(self, x, y, d))
                    edges = [self.edge(cnc_circle(x, y, d), z, 'circle', NS(center=self.at((x, y, z)), radius=d / 20), [wall])]
                else:
                    edges = [self.edge([a, b] if (i + k) % 3 else [b, a], z, 'line', NS(), []) for i, (a, b) in enumerate(zip(lp, lp[1:] + lp[:1]))]
                    edges = edges[1::2] + edges[::2]                 # Fusion promises no order
                loops.append(NS(isOuter=k == 0, edges=edges))
            class Loops(list):
                count = property(len)
            out.append(self.face('plane', (0, 0, n), (0, 0, z), area=area, loops=Loops(loops)))
        out += [self.face(*e, area=1.0) for e in self.extra]
        return out

    def edge(self, pts, z, geometry, g, faces):
        g.kind = geometry
        return NS(geometry=g, faces=faces, body=self, pts=[self.at((x, y, z)) for x, y in pts],
                  evaluator=NS(getParameterExtents=lambda: (True, 0, 1), getStrokes=lambda a, b, tol: (True, [self.at((x, y, z)) for x, y in pts])))


def cnc_circle(x, y, d, n=60):
    return [(x + d / 2 * math.cos(2 * math.pi * k / n), y + d / 2 * math.sin(2 * math.pi * k / n)) for k in range(n)] + [(x + d / 2, y)]


def times(a, b):
    """Matrix a after matrix b, 3 x 4 rows, mm."""
    a, b = a + [0, 0, 0, 1], b + [0, 0, 0, 1]
    return [sum(a[4 * r + k] * b[4 * k + c] for k in range(4)) for r in range(3) for c in range(4)]


class TB:
    @staticmethod
    def copy(b):
        c = Body(b.loops2, b.t, list(b.m), b.extra)
        c.name = b.name
        return c

    @staticmethod
    def transform(b, m):
        a = [v * 10 if k % 4 == 3 else v for k, v in enumerate(m.a[:12])]
        rows = [a[0:3], a[4:7], a[8:11]]
        for i in range(3):
            for j in range(3):
                assert abs(sum(p * q for p, q in zip(rows[i], rows[j])) - (i == j)) < 1e-9, 'not a plain move and turn'
        det = sum(rows[0][i] * (rows[1][(i + 1) % 3] * rows[2][(i + 2) % 3] - rows[1][(i + 2) % 3] * rows[2][(i + 1) % 3]) for i in range(3))
        assert abs(det - 1) < 1e-9, 'the plate was mirrored'
        b.m = times(a, b.m)
        return True


fusion.TemporaryBRepManager = NS(get=lambda: TB)


# ---- Manufacture ----

class Param:
    def __init__(self, expression=''):
        self.expression = expression
        self.value = NS(value=None)


class Params(dict):
    def __missing__(self, k):
        self[k] = Param()
        return self[k]

    itemByName = dict.__getitem__


class Curves:
    def __init__(self):
        self.chains = []
        self.value = None

    def getCurveSelections(self):
        class Sel(list):
            def createNewChainSelection(self):
                self.append(NS())
                return self[-1]
        return Sel(self.chains)

    def applyCurveSelections(self, sel):
        self.chains = list(sel)


class Op:
    error = warning = ''

    def __init__(self, template):
        self.template, self.parameters, self.tool, self.hasToolpath, self.isToolpathValid = template, Params(), NS(toJson=lambda: MILL), False, False
        for k in ('contours', 'pockets'):
            self.parameters[k] = NS(value=Curves())

    def deleteMe(self):
        WORLD.ops.remove(self)


MILL = json.dumps({'description': 'Kalipso', 'geometry': {'DC': 3.175}, 'post-process': {'number': 1}, 'expressions': {}, 'guid': 'x'})
cam.Tool = NS(createFromJson=lambda t: NS(toJson=lambda: t))
cam.CAMTemplate = NS(createFromFile=lambda p: os.path.basename(p).split('.')[0] if os.path.isfile(p) else 1 / 0)
cam.CreateFromCAMTemplateInput = NS(create=lambda: NS())


def g_code(ops):
    """The cut file for some operations. Left of each chain, one bit radius off, in 1 mm layers."""
    tools = {json.loads(o.tool.toJson())['post-process']['number']: json.loads(o.tool.toJson()) for o in ops}
    assert len({o.tool.toJson() for o in ops}) == len(tools), 'Different tools have the same tool number assigned to them.'
    (n, tool), = tools.items()
    out = ['(T%d  D=%g CR=0. - FLAT END MILL)' % (n, tool['geometry']['DC']), 'G90 G17', 'G21', 'G28 G91 Z0.', 'G90', 'T%d' % n,
           'S%s M3' % ops[0].parameters['tool_spindleSpeed'].expression.split()[0], 'G54']
    for o in ops:
        deep = max(b.t for b in WORLD.bodies) - float(o.parameters['bottomHeight_offset'].expression.split()[0])
        if o.template == 'holes':
            at = [f.hole[0].at((f.hole[1], f.hole[2], 0)) for f in o.parameters['holeFaces'].value.value]
            out += ['G0 X%.3f Y%.3f' % (at[0].x * 10, at[0].y * 10), 'Z5.'] + ['G98 G83 X%.3f Y%.3f Z-%.3f R5. Q2.5 F1000.' % (p.x * 10, p.y * 10, deep) for p in at] + ['G80', 'Z15.']
            continue
        for ch in o.parameters['pockets' if o.template == 'adaptive' else 'contours'].value.chains:
            pts = cnc.chain([[(p.x * 10, p.y * 10) for p in e.pts] for e in ch.inputGeometry])[1]
            if ch.isReverted != WORLD.backwards:
                pts = pts[::-1]
            path = offset(pts, cnc.R)
            tabs = [(p.x, p.y) for p in o.parameters['tabPositions'].value.value or ()]
            out += ['G0 X%.3f Y%.3f' % path[0], 'Z5.', 'G1 Z-1. F300.']
            for z in (deep / 2, deep):
                out.append('G1 Z-%.3f' % z)
                for a, b in zip(path, path[1:] + path[:1]):
                    near = [t for t in tabs if cnc._dist(t, a, b) < 1.7 and math.dist(t, a) > 2.5 and math.dist(t, b) > 2.5]
                    for t in sorted(near, key=lambda t: math.dist(t, a)):
                        u = ((t[0] - a[0]) * (b[0] - a[0]) + (t[1] - a[1]) * (b[1] - a[1])) / math.dist(a, b)
                        out += ['G1 X%.3f Y%.3f' % tuple(p + (q - p) * (u - 2.3) / math.dist(a, b) for p, q in zip(a, b)), 'Z0.1',
                                'X%.3f Y%.3f' % tuple(p + (q - p) * (u + 2.3) / math.dist(a, b) for p, q in zip(a, b)), 'Z-%.3f' % z]
                    out.append('G1 X%.3f Y%.3f F600.' % b)
            out.append('G0 Z5.')
    return '\n'.join(out + ['G28 G91 Z0.', 'G90', 'M30', ''])


def offset(pts, r):
    """Move a closed path r to its left."""
    out = []
    for a, p, b in zip(pts[-1:] + pts[:-1], pts, pts[1:] + pts[:1]):
        n1, n2 = [(-(q[1] - o[1]) / math.dist(o, q), (q[0] - o[0]) / math.dist(o, q)) for o, q in ((a, p), (p, b))]
        k = r / (1 + n1[0] * n2[0] + n1[1] * n2[1])
        out.append((p[0] + k * (n1[0] + n2[0]), p[1] + k * (n1[1] + n2[1])))
    return out


class Bodies(list):
    count = property(len)

    def add(self, b, base=None):
        self.append(b)
        return b


def world(backwards=False):
    """A new, empty Fusion with nothing open."""
    global WORLD
    WORLD = NS(ops=[], bodies=Bodies(), backwards=backwards, posts=0, programs=0, spoil=None)
    points = NS(add=lambda p: V(p.x * 10, p.y * 10, 0))
    sketch = NS(sketchPoints=points, modelToSketchSpace=lambda p: p)
    root = NS(bRepBodies=WORLD.bodies, xYConstructionPlane=0, sketches=NS(add=lambda plane: sketch),
              features=NS(baseFeatures=NS(add=lambda: NS(startEdit=lambda: None, finishEdit=lambda: None))))
    WORLD.setup = NS(parameters=Params(), createFromCAMTemplate2=lambda inp: (WORLD.ops.append(Op(inp.camTemplate)), [WORLD.ops[-1]])[1])

    def generate(what):
        for o in WORLD.ops if what is WORLD.setup else [what]:
            o.hasToolpath = o.isToolpathValid = True
        return NS(isGenerationCompleted=True)

    class Program:
        def __init__(self, inp):
            self.inp, WORLD.programs = inp, WORLD.programs + 1

        def postProcess(self, options):
            v = lambda k: self.inp.parameters[k].value.value
            text = g_code(self.inp.operations)
            WORLD.posts += 1
            with open(os.path.join(v('nc_program_output_folder'), v('nc_program_filename') + '.' + v('nc_program_nc_extension')), 'w') as f:
                f.write(WORLD.spoil(text) if WORLD.spoil else text)

        def deleteMe(self):
            WORLD.programs -= 1
    product = NS(designRootOccurrence=root, setups=NS(createInput=lambda t: NS(), add=lambda i: WORLD.setup), generateToolpath=generate,
                 ncPrograms=NS(createInput=lambda: NS(parameters=Params()), add=Program))
    design = NS(rootComponent=root, designType=1)
    doc = NS(isValid=True, activate=lambda: None, products=NS(itemByProductType=lambda k: product if k == 'CAMProductType' else design))
    library = NS(urlByLocation=lambda p: 'root', childFolderURLs=lambda u: [], postConfigurationAtURL=lambda u: u,
                 childAssetURLs=lambda u: [NS(toString=lambda: 'user://mach3mill.cps')])
    cam.CAMManager = NS(get=lambda: NS(libraryManager=NS(postLibrary=library)))
    common.app = lambda: NS(documents=NS(add=lambda t: doc), activeDocument=NS(name='robot arm v12'))
    common.ui = lambda: NS(workspaces=NS(itemById=lambda k: NS(activate=lambda: None)))


# ---- the dialog ----

_adsk = {k: sys.modules[k] for k in ('adsk', 'adsk.core', 'adsk.fusion')}
from dialog_spec import Inputs  # noqa: E402
sys.modules.update(_adsk)
os.environ['KTOOLS_USER_DIR'] = os.path.join(HOME, 'user')          # dialog_spec sets its own


def plate(w, h, holes, openings=(), m=None, t=T, name='Plate', extra=()):
    b = Body([[(0, 0), (w, 0), (w, h), (0, h)]] + list(holes) + list(openings), t, m, extra)
    b.parentComponent = NS(name=name, bRepBodies=NS(count=1))
    return b


def dialog(bodies, **settings):
    cmd, inputs = CncCommand(), Inputs()
    common.design = lambda: NS(rootComponent=None)
    cmd.build(None, inputs)
    inputs['plates'].selectionCount = len(bodies)
    inputs['plates'].selection = lambda i: NS(entity=bodies[i])
    for k, v in settings.items():
        inputs[k].value = v
    cmd.changed(inputs, inputs['plates'])
    return cmd, inputs


def run(cmd, inputs):
    """OK, then the panel's two events. Returns the states the panel showed."""
    states, panel = [], cmd.panel
    panel.show = lambda: None
    panel.send = lambda action, data: states.append(json.loads(json.dumps(data)))
    panel.later = lambda do: (setattr(panel, 'run', panel.run + 1), setattr(panel, 'todo', do))
    fire = lambda: panel.fired(dict(run=panel.run, do=panel.todo))
    cmd.execute(inputs, False)
    fire()
    if panel.state['step'] == 'check':
        panel.message('save', {})
        fire()
    return states


TILTED = [0, 0, 1, 40, .6, -.8, 0, -7, .8, .6, 0, 12]          # standing up and turned in the assembly
ARM = lambda **k: plate(110, 44, [(6, 6, 4.1), (104, 6, 4.3), (6, 38, 3.3), (30, 38, 5)],
                        [(80, 22, 12), [(20, 10), (20, 30), (50, 30), (50, 10)]], TILTED, name='Arm v3', **k)
SIDE = lambda **k: plate(60, 150, [(8, 8, 4), (52, 142, 4)], [[(10, 40), (52, 40), (52, 100), (10, 100)]], name='Side', **k)


def main():
    for backwards in (False, True):              # whichever side Fusion turns out to cut on, the plates survive
        world(backwards)
        cmd, inputs = dialog([ARM(), SIDE()], border=2.54)
        rows = [i for i in inputs['copies'].children.values()]
        assert [r.name for r in rows] == ['Arm', 'Side'] and all(r.isVisible for r in rows) and inputs['copies'].isVisible
        rows[0].value = 2
        cmd.changed(inputs, rows[0])
        text = inputs['info'].text
        assert '3 plates of 3.175 mm' in text and '6 holes, 2 M3 holes, 7 openings, 3 outlines' in text and '2 cut files' in text, text
        assert 'Settings changed' not in text and cmd.valid(inputs)
        states = run(cmd, inputs)
        last = states[-1]
        assert last['step'] == 'saved', last
        assert not [s for s in states if s['step'] == 'check'][0]['warnings'], states
        assert '25.4 mm' in last['steps'][0] and [o['name'] for s in states if s['step'] == 'check' for o in s['ops']] == [
            'Holes, 4 mm bit', 'M3 holes', 'Small openings', 'Openings', 'Large openings', 'Outlines']
        assert WORLD.programs == 0 and WORLD.setup.parameters['wcs_origin_boxPoint'].value.value == 'top 4'
        assert all(o.parameters['maximumStepdown'].expression == ('1.85 mm' if o.template == 'adaptive' else '1 mm') for o in WORLD.ops if o.template != 'holes')
        assert all(o.parameters['peckingDepth'].expression == '2.5 mm' and o.parameters['tool_feedPlunge'].expression == '1000 mm/min' for o in WORLD.ops if o.template == 'holes')
    files = sorted(os.listdir(os.path.join(HOME, 'Downloads')))
    assert files == ['robot arm (2) 1 holes 4mm.tap', 'robot arm (2) 2 cut 3.175mm.tap', 'robot arm 1 holes 4mm.tap', 'robot arm 2 cut 3.175mm.tap'], files
    assert cnc.load(os.path.join(HOME, 'user', 'cnc.json'))['border'] == 25.4            # remembered
    tap = cnc.read_tap(open(os.path.join(HOME, 'Downloads', files[3])).read())
    assert tap['tabs'] == 3 * 6 + 4, tap['tabs']

    # two bits: two files, each with only its own bit. One bit: one file
    for name in files:
        t = cnc.read_tap(open(os.path.join(HOME, 'Downloads', name)).read())
        assert t['bits'] == ({5: 4.0} if 'holes 4mm' in name else {1: 3.175}) and len(t['tools']) == 1, name
    world()
    cmd, inputs = dialog([plate(60, 80, [(8, 8, 3.3)], name='One bit')])
    inputs['job'].value = 'single'
    assert '1 cut file, no bit change' in inputs['info'].text and [f['name'] for f in run(cmd, inputs)[-1]['files']] == ['single 1 cut 3.175mm.tap']

    # nothing unsafe reaches Downloads
    for spoil, why in ((lambda t: t.replace('S24000', 'S5000'), 'spindle'), (lambda t: t.replace('Z-5.275', 'Z-7.'), 'cuts to'),
                       (lambda t: t.replace('T1  D=3.175', 'T1  D=4.'), 'bit is'), (lambda t: t.replace('Z0.1\n', 'Z-5.275\n'), 'no tabs')):
        world()
        WORLD.spoil = spoil
        states = run(*dialog([ARM()]))
        assert states[-1]['step'] == 'failed' and why in states[-1]['text'] and not states[-1]['retry'], states[-1]
    assert len(os.listdir(os.path.join(HOME, 'Downloads'))) == 5
    kept = os.listdir(os.path.join(HOME, 'user', 'cnc-refused'))
    assert kept and all(k.endswith('.txt') for k in kept), kept              # to look at, not to cut

    # what the dialog refuses, and what it only warns about
    def says(bodies, **k):
        cmd, inputs = dialog(bodies, **k)
        return cmd.valid(inputs), inputs['info'].text
    world()
    for bodies, k, why in (([], {}, 'Pick at least one'), ([ARM(t=5)], {}, '5.00 mm thick'), ([ARM(), SIDE(t=2.6)], {}, 'one job for each thickness'),
                           ([ARM()], dict(sheet_w=12, sheet_h=12), 'Does not fit: Arm'), ([ARM()], dict(sheet_w=70), 'machine reaches')):
        ok, text = says(bodies, **k)
        assert not ok and why in text, (why, text)
    ok, text = says([plate(50, 60, [(7, 7, 3.7)], [[(10, 40), (30, 40), (30, 42.5), (10, 42.5)]], extra=[('cone', (0.7, 0, 0.7), (3, 3, 3))], name='Odd')])
    assert ok and all(w in text for w in ('3.70 mm hole', '2.5 mm wide', 'countersink')), text
    ok, text = says([ARM()], sheet_w=0, sheet_h=0)
    assert ok and 'Smallest sheet' in text, text
    twice = SIDE()
    cmd, inputs = dialog([twice, twice])                     # two copies in the assembly: one row, set to 2
    assert [r.value for r in inputs['copies'].children.values()] == [2] and '2 plates' in inputs['info'].text
    print('CNC Plate -> read, arrange, side of cut, tabs, both files, refusals ok')


if __name__ == '__main__':
    main()
