"""KTools Parts Library: search goBILDA parts in a docked panel and add them beside the design.

The panel (resources/parts_panel/) is a web page in a Fusion palette; it does the searching. This file downloads the
STEP file on a worker thread and imports it. Jointing is left to Fusion's own tools.

Fusion refuses importToTarget2 inside any command event, so the import runs from a custom event. A part that is
already in the design is copied instead of imported, which is quick and shares one component.
"""
import json
import threading
import adsk.core
from . import common
from .common import support
from .panel import PanelCommand
from ..core import parts

GAP = 2.0            # cm between the design and a part added beside it


def move(occ, matrix):
    """Put an imported part in its place without leaving a position to capture or revert."""
    def there():
        return all(abs(a - b) < 1e-6 for a, b in zip(occ.transform2.asArray(), matrix.asArray()))
    try:
        occ.initialTransform = matrix
        if there():
            return
        why = 'no effect'
    except Exception as err:         # "Cannot be edited before rolling back" (Fusion, 2026-12-21)
        why = str(err)
    try:
        timeline = common.design().timeline
        end = timeline.markerPosition
        try:
            occ.timelineObject.rollTo(True)
            occ.initialTransform = matrix
        finally:
            timeline.markerPosition = end
        if there():
            return
    except Exception as err:
        why += ' | rolled back: ' + str(err)
    support.record('Parts Library', 'Position', 'Moved the part and captured its position instead.', why)
    occ.transform2 = matrix
    snaps = common.design().snapshots
    if snaps.hasPendingSnapshot:
        snaps.add()


def look(name):
    """The design's appearance for one of parts.COLORS, made the first time it is needed."""
    have = common.design().appearances
    title = 'KTools ' + name
    a = have.itemByName(title)
    if not a:
        r, g, b, rough, metal = parts.COLORS[name]
        kinds = adsk.core.AppearanceSurfaceTypes
        a = have.add(title, kinds.MetallicAppearanceSurface if metal else kinds.OpaqueAppearanceSurface)
        a.color = adsk.core.Color.create(r, g, b, 255)
        a.roughness = rough
    return a


def color(comp, job):
    """Color a part whose STEP file has no colors, once. All copies share the component, so they change together."""
    if comp.attributes.itemByName('KTools', 'color'):
        return
    if not parts.has_colors(parts.cached(job['s'])):
        pieces = {o.component.id: o.component for o in comp.allOccurrences}
        for piece, c in [('', comp)] + [(c.name, c) for c in pieces.values()]:
            name = parts.paint(piece, job.get('n') or '')
            for body in c.bRepBodies if name else ():
                body.appearance = look(name)
    comp.attributes.add('KTools', 'color', '1')


def size(comp):
    """'56 x 8 x 8 mm', longest first, as Fusion measures the part: a quick check that it came in at the right scale."""
    box = getattr(comp, 'preciseBoundingBox', None) or comp.boundingBox          # the plain box can be a little loose
    return ' x '.join('%g' % round(v * 10, 1) for v in sorted((getattr(box.maxPoint, k) - getattr(box.minPoint, k) for k in 'xyz'), reverse=True)) + ' mm'


def one_step(start, occ):
    """Fold everything since start into one collapsed timeline group named after the part."""
    common.created[:] = [occ]
    common.tidy(start, occ.component.name)
    common.created.clear()


class PartsCommand(PanelCommand):
    ID, NAME, ICON = 'KToolsParts', 'Parts Library', 'parts'
    TIP = 'Search goBILDA parts and add them to the design.'

    PALETTE, EVENT, PAGE = 'KToolsPartsPanel', 'KTools.Parts', 'parts_panel'
    WORK = 'adding the part'

    def __init__(self):
        super().__init__()
        self.jobs = []
        self.busy = False

    def shutdown(self):
        self.jobs, self.busy = [], False
        super().shutdown()

    def problem(self, stage, err):
        if stage == self.WORK:
            self.finish(support.explain(self.NAME, stage, err), error=True)
        else:
            super().problem(stage, err)

    def message(self, action, data):
        if action == 'ready':
            self.send('theme', dict(name=self.theme()))
            self.send('team', parts.load_team())         # before mine, which draws the start page
            self.send('mine', parts.load_mine())
        elif action == 'favorite':
            self.send('mine', parts.favorite(str(data['key'])[:200], bool(data['on'])))
        elif action == 'star':
            parts.star(str(data['s']), bool(data['on']))         # the page already shows it; an answer would redraw its lists
        elif action == 'color':
            parts.color(bool(data['on']))
        elif action == 'add':
            parts.step_urls(data.get('v'), data.get('s'))        # raises for anything that is not a part number
            self.jobs.append({k: data.get(k) for k in ('v', 's', 'n', 'u', 't')})
            self.next()

    # ---- download, then import ----

    def next(self):
        if self.busy or not self.jobs:
            return
        job = self.jobs.pop(0)
        self.busy = True
        self.say(('Adding %s' if common.os.path.isfile(parts.cached(job['s'])) else 'Downloading %s') % parts.tidy_name(job.get('t'), job['s']), busy=True)
        threading.Thread(target=self._work, args=(job, common.app()), daemon=True).start()

    @staticmethod
    def _work(job, app):
        """Worker thread: nothing of Fusion may be used here except fireCustomEvent."""
        try:
            job['path'] = parts.fetch(job['v'], job['s'], job.get('u') or '')
        except Exception as err:
            job['error'] = str(err)
        app.fireCustomEvent(PartsCommand.EVENT, json.dumps(job))

    def finish(self, text, error=False):
        self.busy = False
        self.say(text, error=error)
        self.next()

    def fired(self, job):
        if job.get('error'):
            self.finish(job['error'], error=True)
            return
        if not common.design():
            self.finish('Open a design first, then add the part again.', error=True)
            return
        start = common.marker()
        occ = self.bring_in(job)
        mine = parts.used(job['s'])
        self.send('mine', mine)
        done = 'Added %s, %s.' % (occ.component.name, size(occ.component))
        if mine['color']:
            try:
                color(occ.component, job)
            except Exception as err:
                support.record('Parts Library', 'Color', 'The part was added without colors.', str(err))
                done = 'Added %s, but Fusion could not color it.' % occ.component.name
        one_step(start, occ)
        sel = common.ui().activeSelections
        sel.clear()
        sel.add(occ)
        self.finish(done)
        common.app().activeViewport.refresh()

    def bring_in(self, job):
        """The part as a new occurrence in the top level, beside the design."""
        root = common.design().rootComponent
        edge = None
        if root.occurrences.count or root.bRepBodies.count:
            bb = root.boundingBox
            edge = (bb.maxPoint.x + GAP, (bb.minPoint.y + bb.maxPoint.y) / 2.0, bb.minPoint.z)
        comp = self._have(job['s'])
        if comp:
            occ = root.occurrences.addExistingComponent(comp, self._beside(edge, comp.boundingBox))
            if comp.name == job['s']:            # added by an older KTools, which used part numbers as names
                self._name(comp, job)
            return occ
        occ = self._import(root, job)
        if edge:
            move(occ, self._beside(edge, occ.boundingBox))
        return occ

    @staticmethod
    def _beside(edge, box):
        """The move that takes a part with this box from the origin to the side of the design."""
        m = adsk.core.Matrix3D.create()
        if edge:
            m.translation = adsk.core.Vector3D.create(edge[0] - box.minPoint.x, edge[1] - (box.minPoint.y + box.maxPoint.y) / 2.0,
                                                      edge[2] - box.minPoint.z)
        return m

    @staticmethod
    def _name(comp, job):
        name = parts.tidy_name(job.get('t'), job['s'])
        try:
            comp.name = name
        except Exception:                        # another component already has it
            comp.name = '%s %s' % (name, job['s'])

    def _have(self, sku):
        for comp in common.design().allComponents:
            at = comp.attributes.itemByName('KTools', 'part')
            if at and at.value == sku:
                return comp
        return None

    def _import(self, root, job):
        manager = common.app().importManager

        def load(target):
            before = target.occurrences.count
            options = manager.createSTEPImportOptions(job['path'])
            options.isViewFit = False
            if not manager.importToTarget2(options, target):
                raise ValueError('Fusion could not read the STEP file for %s.' % job['s'])
            return [target.occurrences.item(i) for i in range(before, target.occurrences.count)]
        bodies = root.bRepBodies.count
        new = load(root)
        if len(new) != 1 or root.bRepBodies.count != bodies:      # several loose pieces: keep them in one component
            for occ in new:
                occ.deleteMe()
            for i in range(root.bRepBodies.count - 1, bodies - 1, -1):
                root.bRepBodies.item(i).deleteMe()
            occ = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
            load(occ.component)
        else:
            occ = new[0]
        comp = occ.component
        self._name(comp, job)
        comp.partNumber = job['s']
        comp.description = '%s %s' % (parts.VENDORS[job['v']], job.get('n') or '')
        comp.attributes.add('KTools', 'part', job['s'])
        return occ
