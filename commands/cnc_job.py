"""The second half of CNC Plate: a new file with the arranged plates, its Manufacture setup and toolpaths, the checklist panel,
and saving. Every cut file is posted to a temporary folder and read back by core.cnc before it may reach Downloads."""
import json
import math
import os
import shutil
import tempfile
import threading
import time
import adsk
import adsk.core
import adsk.fusion
from . import common
from .common import MM, support
from .panel import PanelCommand
from ..core import cnc, fits

FILES = (('holes 4mm', '4 mm bit (orange)', cnc.BIT4), ('cut 3.175mm', '3.175 mm bit (blue)', cnc.BIT))
WAIT = 900                   # seconds for toolpaths before giving up


# ---- reading a plate ----

def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _mm(p):
    return (p.x / MM, p.y / MM, p.z / MM)


def _normal(face):
    n = face.evaluator.getNormalAtPoint(face.pointOnFace)[1]
    return (n.x, n.y, n.z)


def read_plate(body, c, placed=False):
    """What there is to cut in a flat plate: dict(t, w, h, frame, loops, notes). placed: it already lies on the sheet, top at
    Z 0, so points are machine positions. Raises ValueError if it is not a flat plate."""
    flat, other = [], []
    for f in body.faces:
        (flat if adsk.core.Plane.cast(f.geometry) else other).append((f, _normal(f)))
    if not flat:
        raise ValueError('it has no flat face')
    if placed:
        up = (0.0, 0.0, 1.0)
        top = max((f for f in flat if f[1][2] > 0.999), key=lambda f: f[0].area)[0]
    else:
        top, up = max(flat, key=lambda f: f[0].area)
    level = lambda f: _dot(_mm(f.pointOnFace), up)
    high = level(top)
    under = [f for f, n in flat if _dot(n, up) < -0.999]
    if not under:
        raise ValueError('its largest flat face has no flat face opposite')
    bottom = max(under, key=lambda f: f.area)
    t = high - level(bottom)
    notes = []
    for f, n in flat:
        tilt = abs(_dot(n, up))
        if f in (top, bottom) or tilt < 0.01:
            continue
        if tilt > 0.999 and min(abs(level(f) - high), abs(level(f) - high + t)) < 0.01:
            raise ValueError('its flat face is split into pieces. Join them, or pick one plate')
        notes.append('has a pocket, step or bevel. CNC Plate cuts straight through only')
    if any(abs(_dot(n, up)) > 0.01 for _, n in other):
        notes.append('has a countersink, chamfer or rounded edge that is not cut')
    if top.loops.count != bottom.loops.count:
        notes.append('has an opening that does not go all the way through')

    # points of the bottom loops, along two directions in the plate
    ex, ey = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)
    if not placed:
        ex = _cross((0.0, 1.0, 0.0) if abs(up[1]) < 0.9 else (1.0, 0.0, 0.0), up)
        n = math.sqrt(_dot(ex, ex))
        ex = tuple(v / n for v in ex)
        ey = _cross(up, ex)
    loops = []
    for lp in bottom.loops:
        edges, strokes = [e for e in lp.edges], []
        g = adsk.core.Circle3D.cast(edges[0].geometry) if len(edges) == 1 and not lp.isOuter else None
        if g:                                               # a plain hole for a bit: no need to trace hundreds of them
            loop = dict(outer=False, d=g.radius * 2 / MM, at=(_dot(_mm(g.center), ex), _dot(_mm(g.center), ey)), edges=edges, poly=None)
            loop['kind'], problem = cnc.sort_loop(loop, c, True)
            if loop['kind'] in ('hole4', 'hole3', 'none'):
                loop['poly'] = [(loop['at'][0] + loop['d'] / 2 * math.cos(k * math.pi / 12), loop['at'][1] + loop['d'] / 2 * math.sin(k * math.pi / 12)) for k in range(24)]
                if problem:
                    notes.append(problem)
                loops.append(loop)
                continue
        for e in edges:
            _, a, b = e.evaluator.getParameterExtents()
            ok, pts = e.evaluator.getStrokes(a, b, 0.001)
            if not ok:
                raise ValueError('Fusion could not read one of its edges')
            strokes.append([(_dot(_mm(p), ex), _dot(_mm(p), ey)) for p in pts])
        order, poly = cnc.chain(strokes)
        round_ = [adsk.core.Circle3D.cast(e.geometry) or adsk.core.Arc3D.cast(e.geometry) for e in edges]
        d = at = None
        if all(round_):
            centres = [(_dot(_mm(g.center), ex), _dot(_mm(g.center), ey)) for g in round_]
            if all(math.dist(p, centres[0]) < 0.01 and abs(g.radius - round_[0].radius) < 0.001 for p, g in zip(centres, round_)):
                d, at = round_[0].radius * 2 / MM, centres[0]
        loop = dict(outer=lp.isOuter, poly=poly, d=d, at=at, edges=[edges[k] for k in order])
        loop['kind'], problem = cnc.sort_loop(loop, c)
        if problem:
            notes.append(problem)
        loops.append(loop)
    if sum(lp['outer'] for lp in loops) != 1:
        raise ValueError('it does not have a single outline')
    outline = next(lp['poly'] for lp in loops if lp['outer'])
    if not placed:
        a = cnc.best_angle(outline)
        s, k = math.sin(a), math.cos(a)
        ex, ey = tuple(k * u - s * v for u, v in zip(ex, ey)), tuple(s * u + k * v for u, v in zip(ex, ey))
        for lp in loops:                                    # everything in the turned frame
            lp['poly'], lp['at'] = [cnc.turn(p, a) for p in lp['poly']], lp['at'] and cnc.turn(lp['at'], a)
        outline = next(lp['poly'] for lp in loops if lp['outer'])
    x0, y0, x1, y1 = cnc.box(outline)
    return dict(t=t, w=x1 - x0, h=y1 - y0, corner=(x1, y1, x0), high=high, frame=(ex, ey, up), loops=loops, notes=list(dict.fromkeys(notes)))


def on_sheet(plate, spot, inset):
    """Function from a point of the plate to its place on the sheet."""
    right, back, left = plate['corner']
    x, y = -(inset + spot['x']), -(inset + spot['y'])
    if spot['rot']:
        return lambda p: (p[1] + x - back, -p[0] + y + left)
    return lambda p: (p[0] + x - right, p[1] + y - back)


def placement(plate, spot, inset):
    """Matrix that lays a plate on the sheet: spot from core.cnc.arrange, zero at the back right corner, top at Z 0."""
    ex, ey, up = plate['frame']
    if spot['rot']:                          # a quarter turn: the old left side becomes the back
        ex, ey = ey, tuple(-v for v in ex)
    move = on_sheet(plate, spot, inset)((0.0, 0.0)) + (-plate['high'],)
    m = adsk.core.Matrix3D.create()
    m.setWithArray([v for axis, d in zip((ex, ey, up), move) for v in axis + (d * MM,)] + [0.0, 0.0, 0.0, 1.0])
    return m


# ---- Manufacture ----

def put(thing, name, expression):
    """Set one setting of a setup or operation. A setting this Fusion does not have, or refuses, is an error: a silent miss could cut wrong."""
    p = thing.parameters.itemByName(name)
    if p is None:
        raise ValueError('Fusion has no setting called %s. KTools needs an update for this Fusion version.' % name)
    p.expression = expression


class Job(object):
    """One sheet: the file, its operations and the checks."""

    def __init__(self, plan, tell):
        self.plan, self.c, self.tell = plan, plan['c'], tell
        self.doc = self.cam = self.setup = None
        self.ops = {}
        self.warnings = []

    def make(self):
        self.tell('Making a new file with the plates')
        self.new_file()
        self.tell('Setting up Manufacture')
        self.new_setup()
        self.tell('Making the toolpaths')
        self.generate(self.setup)
        self.tell('Checking the cut files')
        folder = tempfile.mkdtemp(prefix='ktools-cnc-')
        try:
            self.post_all(folder, first=True)
        finally:
            shutil.rmtree(folder, ignore_errors=True)

    def new_file(self):
        p = self.plan
        self.doc = common.app().documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        design = adsk.fusion.Design.cast(self.doc.products.itemByProductType('DesignProductType'))
        root, base = design.rootComponent, None
        if design.designType == adsk.fusion.DesignTypes.ParametricDesignType:
            base = root.features.baseFeatures.add()
            base.startEdit()
        try:
            for name, body in p['bodies']:
                (root.bRepBodies.add(body, base) if base else root.bRepBodies.add(body)).name = name
        finally:
            if base:
                base.finishEdit()
        sk = root.sketches.add(root.xYConstructionPlane)
        sk.name = 'Tabs'
        self.points = {'outline': [], 'large': []}
        for plate, spot in p['spots']:
            to = on_sheet(plate, spot, self.c['inset'])
            for lp in plate['loops']:
                if cnc.sort_loop(lp, self.c)[0] in self.points:
                    lp = dict(lp, poly=[to(q) for q in lp['poly']], kind='outline' if lp['outer'] else 'large')
                    for x, y in cnc.tabs(lp['poly'], self.c['tabs'] if lp['outer'] else 4):
                        self.points[lp['kind']].append(sk.sketchPoints.add(sk.modelToSketchSpace(adsk.core.Point3D.create(x * MM, y * MM, 0))))

    def new_setup(self):
        common.ui().workspaces.itemById('CAMEnvironment').activate()
        adsk.doEvents()
        self.cam = adsk.cam.CAM.cast(self.doc.products.itemByProductType('CAMProductType'))
        if self.cam is None:
            raise ValueError('Fusion did not open the Manufacture workspace.')
        bodies = [b for b in self.cam.designRootOccurrence.bRepBodies]
        # read again: Manufacture wants the edges and faces of its own copy of the model
        self.plates = [dict(read_plate(b, self.c, placed=True), name=b.name) for b in bodies]
        self.loops = [dict(lp, plate=p['name'], t=p['t']) for p in self.plates for lp in p['loops']]
        inp = self.cam.setups.createInput(adsk.cam.OperationTypes.MillingOperation)
        inp.models = bodies
        s = self.setup = self.cam.setups.add(inp)
        s.name = self.plan['name']
        s.stockMode = adsk.cam.SetupStockModes.RelativeBoxStock
        for k, v in (('job_stockOffsetMode', "'simple'"), ('job_stockOffsetSides', '%g mm' % self.c['inset']), ('job_stockOffsetTop', '0 mm'),
                     ('job_stockOffsetBottom', '0 mm')):
            put(s, k, v)
        s.parameters.itemByName('wcs_origin_boxPoint').value.value = 'top 4'         # right and back

        c, mill = self.c, None
        for kind, name, template in (('hole4', 'Holes, 4 mm bit', 'holes'), ('hole3', 'M3 holes', 'holes'), ('narrow', 'Small openings', 'contour'),
                                     ('open', 'Openings', 'adaptive'), ('large', 'Large openings', 'contour'), ('outline', 'Outlines', 'contour')):
            mine = self.of(kind)
            if not mine:
                continue
            if mill is None:
                mill = self.mill()
            op = self.ops[kind] = self.add(template, name)
            # the same bit, word for word, in every operation: Fusion refuses a file in which bit 1 is described in two ways
            op.tool = adsk.cam.Tool.createFromJson(json.dumps(mill[1 if kind == 'hole4' else 0]))
            put(op, 'tool_spindleSpeed', '%g rpm' % c['rpm'])
            put(op, 'tool_feedPlunge', '%g mm/min' % c['plunge_holes' if template == 'holes' else 'plunge_cut'])
            if template == 'holes':
                put(op, 'tool_coolant', "'flood'")                                      # as in the team's own drill files
                put(op, 'holeMode', "'selection-faces'")
                put(op, 'peckingDepth', '%g mm' % c['peck'])
                put(op, 'bottomHeight_offset', '-%g mm' % c['cut_through'])
                op.parameters.itemByName('holeFaces').value.value = [self.wall(lp) for lp in mine]
                continue
            put(op, 'tool_feedCutting', '%g mm/min' % c['feed'])
            put(op, 'maximumStepdown', '%g mm' % c['layer_opening' if template == 'adaptive' else 'layer_outline'])
            put(op, 'bottomHeight_offset', '-%g mm' % c['cut_through'])
            if template == 'adaptive':
                put(op, 'optimalLoad', '%g mm' % c['load'])
            self.pick(kind)
            if kind in self.points:
                put(op, 'group_tabs', 'true')
                put(op, 'tabWidth', '%g mm' % c['tab_width'])
                put(op, 'tabHeight', '%.3f mm' % (max(lp['t'] for lp in mine) + c['cut_through'] + 0.1))
                op.parameters.itemByName('tabPositions').value.value = self.points[kind]
            elif template == 'contour':
                put(op, 'group_tabs', 'false')

    def of(self, *kinds):
        return [lp for lp in self.loops if lp['kind'] in kinds]

    def add(self, template, name):
        inp = adsk.cam.CreateFromCAMTemplateInput.create()
        inp.camTemplate = adsk.cam.CAMTemplate.createFromFile(os.path.join(common.ROOT, 'resources', 'cnc', template + '.f3dhsm-template'))
        op = self.setup.createFromCAMTemplate2(inp)[0]
        op = adsk.cam.Operation.cast(op) or op
        op.name = name
        return op

    @staticmethod
    def mill():
        """(3.175 mm bit, 4 mm bit), from resources/cnc/bit.json: the team's bit as Fusion writes it out."""
        with open(os.path.join(common.ROOT, 'resources', 'cnc', 'bit.json'), encoding='utf8') as f:
            text = f.read()
        out = []
        for dia, number in ((cnc.BIT, 1), (cnc.BIT4, 5)):
            t = json.loads(text)
            t['description'] = '%g mm end mill, 1 flute' % dia
            t['guid'] = '%08d-2334-4600-8000-0000000c2c00' % number
            t['geometry'].update({'DC': dia, 'SFDM': dia, 'OAL': 50, 'LCF': 12, 'NOF': 1, 'shoulder-diameter': dia, 'tip-diameter': dia})
            t['post-process'].update({'number': number, 'diameter-offset': number, 'length-offset': number})
            t['expressions'].update({'tool_description': "'%s'" % t['description'], 'tool_diameter': '%g mm' % dia, 'tool_shaftDiameter': '%g mm' % dia,
                                     'tool_overallLength': '50 mm', 'tool_number': str(number), 'tool_diameterOffset': str(number), 'tool_lengthOffset': str(number)})
            out.append(t)
        return out

    @staticmethod
    def wall(loop):
        for f in loop['edges'][0].faces:
            if adsk.core.Cylinder.cast(f.geometry):
                return f
        raise ValueError('A hole in one plate has no round wall.')

    def pick(self, kind):
        """Give an operation its loops, each with the direction that keeps the bit out of the plate."""
        v = self.ops[kind].parameters.itemByName('pockets' if kind == 'open' else 'contours').value
        sel = v.getCurveSelections()
        sel.clear()
        for lp in self.of(kind):
            ch = sel.createNewChainSelection()
            ch.isOpen = False
            ch.isReverted = cnc.reverted(lp['poly'], lp['outer']) != lp.get('flip', False)
            ch.inputGeometry = lp['edges']
        v.applyCurveSelections(sel)

    def generate(self, what):
        f, t = self.cam.generateToolpath(what), time.time()
        while not f.isGenerationCompleted:
            if time.time() - t > WAIT:
                raise ValueError('Fusion did not finish the toolpaths in %d minutes. Try fewer plates.' % (WAIT / 60))
            adsk.doEvents()
            time.sleep(0.05)

    def turned_round(self, bad):
        """Which side of an edge Fusion cuts on depends on rules it does not report. Turn round the loops that came out wrong,
        each at most once, and make those toolpaths again. False if there is nothing left to turn."""
        mine = [self.loops[k] for k in bad if self.loops[k]['kind'] in ('narrow', 'open', 'large', 'outline') and not self.loops[k].get('flip')]
        for lp in mine:
            lp['flip'] = True
        for kind in {lp['kind'] for lp in mine}:
            self.pick(kind)
            self.generate(self.ops[kind])
        return bool(mine)

    # ---- posting and checking ----

    def post(self, ops, name, folder):
        """Post operations with the team's Mach3 post and return the text of the file."""
        path = os.path.join(folder, name + '.tap')
        if os.path.exists(path):
            os.remove(path)
        lib = adsk.cam.CAMManager.get().libraryManager.postLibrary
        url = self._post_url(lib)
        inp = self.cam.ncPrograms.createInput()
        inp.displayName = name
        for k, v in (('nc_program_filename', name), ('nc_program_openInEditor', False), ('nc_program_nc_extension', 'tap'),
                     ('nc_program_output_folder', folder.replace('\\', '/'))):
            inp.parameters.itemByName(k).value.value = v
        inp.operations = ops
        prog = self.cam.ncPrograms.add(inp)
        try:
            prog.postConfiguration = lib.postConfigurationAtURL(url)
            prog.postProcess(adsk.cam.NCProgramPostProcessOptions.create())
            text, t = '', time.time()
            while 'M30' not in text:                     # Fusion may still be writing
                if time.time() - t > 60:
                    raise ValueError('Fusion did not write the cut file %s.' % name)
                if os.path.exists(path):
                    with open(path, encoding='utf8', errors='replace') as f:
                        text = f.read()
                adsk.doEvents()
                time.sleep(0.05)
            return text
        finally:
            prog.deleteMe()

    @staticmethod
    def _post_url(lib):
        def find(folder, depth):
            for u in lib.childAssetURLs(folder):
                if 'mach3mill' in u.toString().lower():
                    return u
            for f in (lib.childFolderURLs(folder) if depth else []):
                u = find(f, depth - 1)
                if u:
                    return u
        for place in (adsk.cam.LibraryLocations.LocalLibraryLocation, adsk.cam.LibraryLocations.CloudLibraryLocation):
            try:
                u = find(lib.urlByLocation(place), 3)
            except Exception:                            # this Fusion account has no such library
                u = None
            if u:
                return u
        raise ValueError('The mach3mill post is not in your Fusion post library. In Manufacture, open Manage > Post Library and import the team\'s mach3mill.cps into Local.')

    def post_all(self, folder, first=False):
        """Post one file per bit into folder and check each. Returns [(label, bit, what it cuts, path)]; raises if one must not be cut."""
        out, bad, texts = [], [], []
        c, s, b = self.c, self.plan['sheet'], self.c['border']
        room = (-(s[0] - 2 * b), -(s[1] - 2 * b), 0.0, 0.0)
        for (label, bit, dia), kinds in zip(FILES, (('hole4',), ('hole3', 'narrow', 'open', 'large', 'outline'))):
            ops = [self.ops[k] for k in kinds if k in self.ops and self.ops[k].hasToolpath]
            if dia == cnc.BIT and ('outline' not in self.ops or not self.ops['outline'].hasToolpath):
                op = self.ops.get('outline')
                raise ValueError('Fusion made no toolpath for the outlines. %s' % ((op.error or op.warning) if op else ''))
            for k in ('hole4', 'hole3'):
                if k in kinds and k in self.ops and self.ops[k] not in ops:
                    raise ValueError('Fusion made no toolpath for %s. %s' % (self.ops[k].name, self.ops[k].error or self.ops[k].warning))
            if not ops:
                continue
            name = '%d %s' % (len(out) + 1, label)
            text = self.post(ops, name, folder)
            tap, cut_into = cnc.read_tap(text), {}
            if dia == cnc.BIT:
                cut_into = cnc.gouged(tap, self.loops)
                while first and cut_into and self.turned_round(cut_into):
                    text = self.post(ops, name, folder)
                    tap = cnc.read_tap(text)
                    cut_into = cnc.gouged(tap, self.loops)
            mine = self.of(*kinds)
            problems = cnc.check_tap(tap, dia, max(lp['t'] for lp in mine) + c['cut_through'],
                                     [lp['at'] for lp in mine if lp['kind'].startswith('hole')], room, c['rpm'])
            if dia == cnc.BIT:
                for k, (x, y) in sorted(cut_into.items()):
                    problems.append('cuts into %s at X %.1f, Y %.1f' % (self.loops[k]['plate'], x, y))
                planned = sum(len(v) for v in self.points.values())
                if not tap['tabs']:
                    problems.append('has no tabs, so the plates would come loose')
                if first:
                    if 0 < tap['tabs'] < planned:
                        self.warnings.append('Fusion made %d of %d tabs. Look at each plate before cutting' % (tap['tabs'], planned))
                    wanted = [k for k, lp in enumerate(self.loops) if lp['kind'] in ('narrow', 'open', 'large', 'outline')]
                    skipped = [self.loops[k] for k in cnc.missed(tap, self.loops, wanted)]
                    if any(lp['outer'] for lp in skipped):
                        problems.append('does not go all the way around %s' % ', '.join(lp['plate'] for lp in skipped if lp['outer']))
                    for plate in sorted({lp['plate'] for lp in skipped if not lp['outer']}):
                        self.warnings.append('%s: part of an opening is too tight for the bit and stays uncut' % plate)
            bad += ['File %s %s.' % (name, p) for p in problems]
            texts.append((name, text))
            out.append((label, bit, cnc.contents(mine), os.path.join(folder, name + '.tap')))
        if bad:
            self.keep(texts, bad)
            raise ValueError('These cut files are not safe, so nothing was saved. ' + ' '.join(bad)[:290])       # support.explain shows up to 370
        return out

    @staticmethod
    def keep(texts, bad):
        """Keep refused files for finding out why. As .txt, so that nobody cuts them."""
        folder = os.path.join(fits.user_dir(), 'cnc-refused')
        try:
            os.makedirs(folder, exist_ok=True)
            for name, text in texts:
                with open(os.path.join(folder, name + ' REFUSED.txt'), 'w', encoding='utf8') as f:
                    f.write(text)
            support.record('CNC Plate', 'Refused', 'Copies for checking are in %s' % folder, '\n'.join(bad))
        except OSError:
            pass

    def save(self):
        """Post again, because the toolpaths may have been edited, and move the files to Downloads only if all of them pass."""
        self.doc.activate()
        common.ui().workspaces.itemById('CAMEnvironment').activate()
        if not all(op.isToolpathValid for op in self.ops.values()):
            self.tell('Updating the toolpaths')
            self.generate(self.setup)
        self.tell('Checking and saving')
        folder = tempfile.mkdtemp(prefix='ktools-cnc-')
        try:
            made = self.post_all(folder)
            downloads = os.path.join(os.path.expanduser('~'), 'Downloads')
            if not os.path.isdir(downloads):
                raise ValueError('There is no Downloads folder at %s.' % downloads)
            names = cnc.free_names(self.plan['name'], [m[0] for m in made], os.listdir(downloads))
            for name, m in zip(names, made):
                shutil.move(m[3], os.path.join(downloads, name))
            return [dict(name=n, bit=m[1], cuts=m[2]) for n, m in zip(names, made)]
        finally:
            shutil.rmtree(folder, ignore_errors=True)


# ---- the panel ----

class JobPanel(PanelCommand):
    """Shows progress, the checklist and the steps at the machine. Opened by CNC Plate, not by a button of its own."""
    ID = NAME = 'CNC Plate'
    PALETTE, EVENT, PAGE = 'KToolsCncPanel', 'KTools.Cnc', 'cnc_panel'
    WORK = 'making the CNC job'
    SIZE = (330, 620)

    def __init__(self):
        super().__init__()
        self.job, self.busy, self.run, self.state = None, False, 0, dict(step='empty')

    def begin(self, plan):
        if self.busy:
            raise ValueError('CNC Plate is still working on the last sheet.')
        self.job = Job(plan, self.tell)
        self.show()
        self.tell('Starting')
        self.later('make')

    def later(self, do):
        self.run += 1
        t = threading.Timer(0.3, common.app().fireCustomEvent, (self.EVENT, json.dumps(dict(run=self.run, do=do))))
        t.daemon = True
        t.start()

    def set(self, **state):
        self.state = state
        self.send('state', state)

    def tell(self, text):
        self.set(step='busy', text=text)
        adsk.doEvents()

    def message(self, action, data):
        if action == 'ready':
            self.send('theme', dict(name=self.theme()))
            self.send('state', self.state)
        elif action == 'save' and self.job and not self.busy and (self.state['step'] == 'check' or self.state.get('retry')):
            self.set(step='busy', text='Checking and saving')
            self.later('save')

    def fired(self, data):
        if self.busy or data.get('run') != self.run:
            return
        self.busy, job = True, self.job
        try:
            if data['do'] == 'make':
                job.make()
                self.show()                              # Fusion can hide panels when the workspace changes
                self.check()
            elif not job.doc.isValid:
                raise ValueError('The CNC file is closed. Run CNC Plate again.')
            else:
                files = job.save()
                self.set(step='saved', files=files, steps=cnc.steps(len(files), job.c['border']))
        except Exception as err:
            self.problem(self.WORK if data['do'] == 'make' else 'saving the cut files', err)
        finally:
            self.busy = False

    def check(self):
        job = self.job
        self.set(step='check', name=job.plan['name'], ops=[dict(name=job.ops[k].name, bit=4 if k == 'hole4' else 3) for k in job.ops],
                 border=job.c['border'], files=2 if 'hole4' in job.ops else 1,
                 warnings=list(dict.fromkeys(job.plan['notes'] + job.warnings)))

    def problem(self, stage, err):
        text = support.explain(self.NAME, stage, err)
        self.set(step='failed', text=text, retry=bool(self.job and self.job.ops and stage.startswith('saving')))
