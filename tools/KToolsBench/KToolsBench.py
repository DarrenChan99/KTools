"""Time KTools' real builds inside Fusion and record the shapes, so two versions can be compared.

Fusion: Utilities > Scripts and Add-Ins > + > pick this folder > Run, then choose the KTools folder to test.
Everything is built in new unsaved designs that are closed again. Run it once per KTools version. Results:
~/KTools-bench-<version>.csv: seconds per stage, then volume, area, faces and size. Times differ; shapes must not.
"""
import importlib.machinery
import importlib.util
import json
import os
import sys
import time
import traceback
from types import SimpleNamespace as NS

import adsk.core
import adsk.fusion

RUNS = 3
stages = {}


class Items(list):
    def add(self, name, selected, icon):
        self.append(NS(name=name, isSelected=selected, icon=icon))


class Inputs(dict):
    """Stands in for a dialog: remembers each input's starting value."""
    itemById = dict.get

    def __getattr__(self, method):
        if not method.startswith('add'):
            raise AttributeError(method)

        def add(name, title, *args):
            value = args[-1] if args else None
            if isinstance(value, adsk.core.ValueInput):
                if value.valueType == adsk.core.ValueTypes.RealValueType:
                    value = value.realValue
                else:                                   # '30 deg' and the like
                    value = adsk.fusion.Design.cast(adsk.core.Application.get().activeProduct).unitsManager.evaluateExpression(value.stringValue, 'rad')
            obj = Input(id=name, name=title, value=value, listItems=Items(), selectionCount=0, addSelectionFilter=lambda *a: None,
                        setSelectionLimits=lambda *a: None, text='', formattedText='')
            if method == 'addGroupCommandInput':
                obj.children = Inputs()
            self[name] = obj
            return obj
        return add


class Input(NS):
    @property
    def selectedItem(self):
        return next((x for x in self.listItems if x.isSelected), None)


def find(inputs, name):
    if name in inputs:
        return inputs[name]
    for v in inputs.values():
        if hasattr(v, 'children') and name in v.children:
            return v.children[name]


def timed(cls, method, stage):
    """Add the time spent in one Fusion call to a stage. Returns a function that undoes it."""
    real = getattr(cls, method)

    def call(*a, **k):
        t = time.perf_counter()
        try:
            return real(*a, **k)
        finally:
            stages[stage] = stages.get(stage, 0.0) + time.perf_counter() - t
    setattr(cls, method, call)
    return lambda: setattr(cls, method, real)


def load(folder):
    name = 'KToolsBenchTarget'
    for k in [k for k in sys.modules if k.split('.')[0] == name]:
        del sys.modules[k]
    spec = importlib.util.spec_from_file_location(name, os.path.join(folder, '__init__.py'), submodule_search_locations=[folder])
    if not os.path.isfile(os.path.join(folder, '__init__.py')):
        spec = importlib.machinery.ModuleSpec(name, None, is_package=True)
        spec.submodule_search_locations = [folder]
    sys.modules[name] = importlib.util.module_from_spec(spec)
    get = lambda m: importlib.import_module('%s.commands.%s' % (name, m))
    return get


def plate(comp, z, holes=()):
    """120 x 60 x 3 mm plate with 5 mm holes. Returns its body."""
    P = adsk.core.Point3D.create
    pi = comp.constructionPlanes.createInput()
    pi.setByOffset(comp.xYConstructionPlane, adsk.core.ValueInput.createByReal(z))
    sk = comp.sketches.add(comp.constructionPlanes.add(pi))
    sk.sketchCurves.sketchLines.addTwoPointRectangle(P(0, 0, 0), P(12, 6, 0))
    for x, y in holes:
        sk.sketchCurves.sketchCircles.addByCenterRadius(P(x, y, 0), 0.25)
    prof = next(p for p in sk.profiles if p.profileLoops.count == 1 + len(holes))
    return comp.features.extrudeFeatures.addSimple(prof, adsk.core.ValueInput.createByReal(0.3),
                                                   adsk.fusion.FeatureOperations.NewBodyFeatureOperation).bodies.item(0)


HOLES = [(1, 1), (11, 1), (1, 5), (11, 5)]


def lighten_setup(root, inputs, find_):
    body = plate(root, 0, HOLES)
    inputs['part'].selectionCount = 1
    inputs['part'].selection = lambda i: NS(entity=body)
    for x in inputs['output'].listItems:
        x.isSelected = x.name == 'Sketch + through cut'


def standoff_setup(root, inputs, find_):
    a = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    b = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
    low = plate(a.component, 0, HOLES).createForAssemblyContext(a)
    plate(b.component, 3.5)
    edges = [e for e in low.edges if adsk.core.Circle3D.cast(e.geometry) and abs(e.geometry.center.z - 0.3) < 1e-6]
    inputs['holes'].selectionCount = len(edges)
    inputs['holes'].selection = lambda i: NS(entity=edges[i])


def values(**kw):
    def setup(root, inputs, find_):
        for k, v in kw.items():
            find_(inputs, k).value = v
    return setup


CASES = [('Gear pair 24/48T', 'gear_cmd', 'GearCommand', values(mate=True)),
         ('Gear 60T', 'gear_cmd', 'GearCommand', values(teeth=60)),
         ('Pulley', 'pulley_cmd', 'PulleyCommand', values()),
         ('Belt', 'belt_cmd', 'BeltCommand', values()),
         ('Lighten through cut', 'lighten_cmd', 'LightenCommand', lighten_setup),
         ('Standoffs', 'standoff_cmd', 'StandoffCommand', standoff_setup)]


def measure(design):
    vol = area = faces = bodies = 0
    for comp in design.allComponents:
        for b in comp.bRepBodies:
            vol, area, faces, bodies = vol + b.volume, area + b.area, faces + b.faces.count, bodies + 1
    bb = design.rootComponent.boundingBox
    size = [getattr(bb.maxPoint, k) - getattr(bb.minPoint, k) for k in 'xyz']
    bad = sum(1 for t in design.timeline if t.healthState != adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState)
    return ['%.9f' % vol, '%.9f' % area, faces, bodies] + ['%.7f' % s for s in size] + [bad]


def run(context):
    app = adsk.core.Application.get()
    ui = app.userInterface
    undo = []
    try:
        dlg = ui.createFolderDialog()
        dlg.title = 'Choose the KTools folder to test'
        if dlg.showDialog() != adsk.core.DialogResults.DialogOK:
            return
        folder = dlg.folder
        version = json.load(open(os.path.join(folder, 'KTools.manifest')))['version']
        get = load(folder)
        common = get('common')
        common.find_input = find
        common.ui = lambda: NS(messageBox=lambda *a: None)
        F = adsk.fusion
        for cls, method, stage in ((F.ExtrudeFeatures, 'add', 'extrude'), (F.SweepFeatures, 'add', 'sweep'), (F.MirrorFeatures, 'add', 'mirror'),
                                   (F.RevolveFeatures, 'add', 'revolve'), (F.LoftFeatures, 'add', 'loft'), (common, 'draw_loops', 'sketch'),
                                   (F.Component, 'findBRepUsingRay', 'rays'), (F.TemporaryBRepManager, 'booleanOperation', 'booleans')):
            undo.append(timed(cls, method, stage))
        names = ['sketch', 'sweep', 'mirror', 'extrude', 'revolve', 'loft', 'rays', 'booleans']
        rows = [['case', 'run', 'total s'] + [n + ' s' for n in names] + ['volume', 'area', 'faces', 'bodies', 'x', 'y', 'z', 'unhealthy']]
        for title, module, cls, setup in CASES:
            for k in range(RUNS):
                doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
                try:
                    design = F.Design.cast(app.activeProduct)
                    design.designType = F.DesignTypes.ParametricDesignType
                    cmd, inputs = getattr(get(module), cls)(), Inputs()
                    cmd.build(None, inputs)
                    setup(design.rootComponent, inputs, find)
                    first = next(iter(inputs.values()))
                    cmd.changed(inputs, first if first.selectionCount else None)
                    stages.clear()
                    start = time.perf_counter()
                    cmd.execute(inputs, False)
                    total = time.perf_counter() - start
                    rows.append([title, k + 1, '%.3f' % total] + ['%.3f' % stages.get(n, 0.0) for n in names] + measure(design))
                except Exception:
                    rows.append([title, k + 1, 'FAILED ' + traceback.format_exc().strip().splitlines()[-1].replace(',', ';')])
                finally:
                    doc.close(False)
        out = os.path.join(os.path.expanduser('~'), 'KTools-bench-%s.csv' % version)
        with open(out, 'w', encoding='utf-8') as f:
            f.write('\n'.join(','.join(str(c) for c in r) for r in rows) + '\n')
        ui.messageBox('Saved %s' % out, 'KTools bench')
    except Exception:
        ui.messageBox(traceback.format_exc(), 'KTools bench')
    finally:
        for u in undo:
            u()
