"""KTools Laser Sheet: pack flat parts onto a piece of wood and save one DXF for LightBurn (design/laser-sheet-spec.md).

The dialog only picks the parts. resources/laser_panel/ arranges simplified outlines and sends back where each part goes;
core/laser.py places the exact shapes, checks them and writes the file. Nothing in the Fusion design changes.
"""
import html
import json
import os
import re
import adsk.core
import adsk.fusion
from . import common
from .common import MM
from .lighten_cmd import _curve_edge, _native, _normal, _plate_face
from .panel import PanelCommand
from ..core import laser

GUIDE = False                # add the sheet's outline on its own layer, if LightBurn does not keep a file's position


def _plain(name):
    return re.sub(r' v\d+$', '', name)


def _body_name(body):
    comp = body.parentComponent
    return _plain(comp.name if comp.bRepBodies.count == 1 else body.name)


def _flat(face, up=None):
    """A point in space -> mm on the face, seen from outside the part, or from the side up points to."""
    n, o = _normal(face), face.pointOnFace
    n = (n.x, n.y, n.z)
    if up and sum(a * b for a, b in zip(n, up)) < 0:
        n = tuple(-v for v in n)
    k = 0 if abs(n[0]) < 0.9 else 1
    u = [(1.0 if i == k else 0.0) - n[i] * n[k] for i in range(3)]
    size = sum(v * v for v in u) ** 0.5
    u = [v / size for v in u]
    v = (n[1] * u[2] - n[2] * u[1], n[2] * u[0] - n[0] * u[2], n[0] * u[1] - n[1] * u[0])

    def to2d(p):
        d = (p.x - o.x, p.y - o.y, p.z - o.z)
        return sum(a * b for a, b in zip(d, u)) / MM, sum(a * b for a, b in zip(d, v)) / MM
    return to2d


def _loops(face, to2d):
    """The face's outlines as exact edges, the outer one first."""
    return [[_curve_edge(e.geometry, e.evaluator, to2d) for e in lp.edges] for lp in sorted(face.loops, key=lambda lp: not lp.isOuter)]


def _opposite(face):
    """(largest flat face looking the other way, distance in mm), or (None, None)."""
    n, p, best, away = _normal(face), face.pointOnFace, None, None
    for f in face.body.faces:
        if f.geometry.surfaceType != adsk.core.SurfaceTypes.PlaneSurfaceType or _normal(f).dotProduct(n) > -0.999:
            continue
        q = f.pointOnFace
        d = abs((q.x - p.x) * n.x + (q.y - p.y) * n.y + (q.z - p.z) * n.z) / MM
        if d > 1e-3 and (best is None or f.area > best.area):
            best, away = f, d
    return best, away


def read(entity):
    """(part, warnings) for a picked body, flat face or sketch profile. Raises ValueError with what is wrong."""
    profile = adsk.fusion.Profile.cast(entity)
    if profile:
        name = _plain(profile.parentSketch.name)
        face, x, y = profile.face, profile.parentSketch.xDirection, profile.parentSketch.yDirection
        up = (x.y * y.z - x.z * y.y, x.z * y.x - x.x * y.z, x.x * y.y - x.y * y.x)
        return laser.part(name, laser.straighten(_loops(face, _flat(face, up)))), []
    body = adsk.fusion.BRepBody.cast(entity)
    face = _plate_face(body) if body else entity
    name = _body_name(body or face.body)
    if face is None or face.geometry.surfaceType != adsk.core.SurfaceTypes.PlaneSurfaceType:
        raise ValueError('%s: pick a flat face. The laser cuts flat parts only.' % name)
    to2d, notes = _flat(face), []
    loops = _loops(face, to2d)
    back, thick = _opposite(face)
    if back is None:
        notes.append('%s has no flat side opposite the picked one, so KTools cannot tell how thick it is.' % name)
    elif not laser.same_sides(loops, _loops(back, to2d)):
        notes.append('%s is not the same on both sides: it has a pocket, countersink, step or beveled edge. The laser cuts the picked side straight through.' % name)
    return laser.part(name, laser.straighten(loops), thick), notes


class LaserPanel(PanelCommand):
    """Arranging and saving. Opened by Laser Sheet, not by a button of its own."""
    ID = NAME = 'Laser Sheet'
    PALETTE, EVENT, PAGE = 'KToolsLaserPanel', 'KTools.Laser', 'laser_panel'
    WORK = 'opening the panel'
    SIZE, MIN = (1180, 760), (760, 520)

    def __init__(self):
        super().__init__()
        self.rows, self.warnings, self.pick = [], [], 0

    def begin(self, rows, warnings):
        self.rows, self.warnings, self.pick = rows, warnings, self.pick + 1
        if self.event is None:
            old = common.ui().palettes.itemById(self.PALETTE)
            if old:                              # left by an older copy of KTools: its handlers are gone
                old.deleteMe()
            self._listen()
        self.later('open')

    def later(self, do):
        """Fusion does not open panels or commands from inside another event."""
        common.app().fireCustomEvent(self.EVENT, json.dumps(dict(do=do)))

    def show(self):
        fresh = common.ui().palettes.itemById(self.PALETTE) is None
        super().show()
        if fresh:
            common.ui().palettes.itemById(self.PALETTE).dockingState = adsk.core.PaletteDockingStates.PaletteDockStateFloating
        return fresh

    def fired(self, data):
        if data['do'] == 'pick':
            common.ui().commandDefinitions.itemById(LaserCommand.ID).execute()
        elif not self.show():                    # a new page asks for the parts itself, when it has loaded
            self.give()

    def give(self):
        self.send('theme', dict(name=self.theme()))
        if self.rows:
            self.send('parts', dict(laser.load_settings(), warnings=self.warnings, pick=self.pick,
                                    parts=[dict(name=r['part']['name'], copies=r['copies'], loops=laser.outline(r['part'])) for r in self.rows]))

    def message(self, action, data):
        if action == 'ready':
            self.give()
        elif action == 'settings':
            laser.save_settings(data['sheet'], data['gap'])
        elif action == 'pick':
            self.later('pick')
        elif action == 'save':
            try:
                if data.get('pick') != self.pick:
                    raise ValueError('The parts have changed since this sheet was arranged. Pick the parts again.')
                path = laser.save([r['part'] for r in self.rows], data, data.get('name', ''), guide=GUIDE)
            except ValueError as err:
                self.say(str(err), error=True)
            except OSError as err:
                self.say('KTools could not write to your Downloads folder: %s' % (err.strerror or err), error=True)
            else:
                self.send('saved', dict(file=os.path.basename(path), count=len(data['poses']), note='In LightBurn, line up the SHEET layer with the wood, then turn its output off.' if GUIDE else ''))


class LaserCommand(common.Command):
    ID, NAME, ICON = 'KToolsLaser', 'Laser Sheet', 'laser'
    TIP = 'Pack flat parts onto a piece of wood, around what is already cut out, and save one DXF for LightBurn.'

    def __init__(self):
        self.panel = LaserPanel()
        self.cache = []

    def undefine(self):
        self.panel.shutdown()                    # KTools is stopping or starting over
        super().undefine()

    def build(self, command, inputs):
        self.cache = []
        sel = inputs.addSelectionInput('parts', 'Parts', 'Pick flat parts, flat faces or sketch profiles')
        for kind in ('PlanarFaces', 'SolidBodies', 'Profiles'):
            sel.addSelectionFilter(kind)
        sel.setSelectionLimits(1, 0)
        inputs.addTextBoxCommandInput('info', '', '', 4, True)
        self.changed(inputs, None)

    def read_all(self, inputs):
        """([dict(part, copies)], warnings). Copies of one component are one row. Raises ValueError with what is wrong."""
        sel, rows, warnings, thick = inputs.itemById('parts'), [], [], {}
        for i in range(sel.selectionCount):
            entity = _native(sel.selection(i).entity)
            got = next((c for c in self.cache if c['entity'] == entity), None)     # entity tokens can change, so compare the entities
            if got is None:                      # read once while the dialog is open
                got = dict(entity=entity, part=None, notes=[], wrong='')
                try:
                    got['part'], got['notes'] = read(entity)
                except ValueError as err:
                    got['wrong'] = str(err)
                self.cache.append(got)
            if got['wrong']:
                raise ValueError(got['wrong'])
            row = next((r for r in rows if r['part'] is got['part']), None)
            if row is None:
                rows.append(dict(part=got['part'], copies=1))
                warnings += got['notes']
            else:
                row['copies'] += 1
        if not rows:
            raise ValueError('Pick at least one part.')
        for r in rows:
            if r['part']['thick']:
                thick.setdefault(round(r['part']['thick'], 1), r['part']['name'])
        if len(thick) > 1:
            warnings.append('Not all parts are the same thickness: %s. One sheet of wood has one thickness.' % ', '.join('%s is %g mm' % (n, t) for t, n in sorted(thick.items())))
        return rows, warnings

    def valid(self, inputs):
        try:
            return bool(self.read_all(inputs)[0])
        except ValueError:
            return False

    def changed(self, inputs, changed_input):
        try:
            rows, warnings = self.read_all(inputs)
        except ValueError as err:
            self.note(inputs, html.escape(str(err)))
            return
        n = sum(r['copies'] for r in rows)
        self.note(inputs, '<br>'.join(['%d part%s picked. OK opens the sheet.' % (n, '' if n == 1 else 's')] + [html.escape(w) for w in warnings]))

    def execute(self, inputs, preview):
        if not preview:
            self.panel.begin(*self.read_all(inputs))
