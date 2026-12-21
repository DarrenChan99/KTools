"""KTools Centre Distance: exact spacing for belts, chain and gears, drawn in a sketch.

Draws a dimensioned line from a picked sketch point, pitch circles and outside circles at both
ends, and a text label. Every entity is tagged, so picking the line again edits the set, and
Belt can build straight from it.
"""
import json
import math
import uuid
import adsk.core
import adsk.fusion
from . import common
from .common import MM, add_dd, add_len, dd_value
from ..core import ccdist


def _tagged(sketch, tag):
    out = []
    for coll in (sketch.sketchCurves, sketch.sketchPoints, sketch.sketchTexts):
        try:
            items = list(coll)
        except Exception:
            continue
        for e in items:
            try:
                at = e.attributes.itemByName('KTools', 'cc')
                if at and at.value == tag:
                    out.append(e)
            except Exception:
                pass
    return out


class CCDistanceCommand(common.Command):
    ID, NAME, ICON = 'KToolsCCDistance', 'Centre Distance', 'ccdist'
    DELAY = 0.25
    TIP = 'Draw the exact centre distance for a belt, chain or gear pair in a sketch. Pick the line again to edit it.'
    PROMOTED = False

    def build(self, command, inputs):
        tip = common.tip
        sel = inputs.addSelectionInput('start', 'Start', 'Pick a sketch point, or an existing KTools centre distance line to edit')
        sel.addSelectionFilter('SketchPoints')
        sel.addSelectionFilter('SketchLines')
        sel.setSelectionLimits(1, 1)
        d = inputs.addSelectionInput('dir', 'Direction', 'Optional: a sketch line or point to aim at')
        d.addSelectionFilter('SketchLines')
        d.addSelectionFilter('SketchPoints')
        d.setSelectionLimits(0, 1)
        tip(d, 'Optional. Defaults to the sketch X axis. A line keeps the centre distance parallel to it.')
        add_dd(inputs, 'kind', 'Drive', ccdist.KINDS, 'HTD 5mm')
        inputs.addIntegerSpinnerCommandInput('t1', 'Teeth at start', 6, 400, 1, 16)
        inputs.addIntegerSpinnerCommandInput('t2', 'Teeth at end', 6, 400, 1, 36)
        tip(inputs.addIntegerSpinnerCommandInput('length', 'Belt teeth', 10, 2000, 1, 104), 'Teeth on the stock belt, or links for chain (even numbers).')
        inputs.addFloatSpinnerCommandInput('module', 'Module', '', 0.3, 10.0, 0.25, 1.0)
        common.add_angle(inputs, 'helix', 'Helix angle', 30)
        tip(add_len(inputs, 'extra', 'Extra spacing', 0), 'Added to the exact distance, e.g. 0.1 mm for a printed gear pair or belt tension.')
        common.add_bool(inputs, 'od', 'Draw outside circles', True)
        common.add_footer(inputs, '', 3)
        self.edit = None
        self.changed(inputs, None)

    def _read(self, inputs):
        v = lambda i: inputs.itemById(i).value
        kind = dd_value(inputs.itemById('kind'))
        return dict(kind=kind, t1=int(v('t1')), t2=int(v('t2')), length=int(v('length')), module=float(v('module')),
                    helix=math.degrees(v('helix')), extra=v('extra') / MM, od=v('od'))

    def _solve(self, a):
        gear = a['kind'] == 'Gear'
        c = ccdist.solve(a['kind'], a['t1'], a['t2'], None if gear else a['length'], a['module'], a['helix'] if gear else 0, a['extra'])
        return c

    def _load_edit(self, inputs):
        """If the start pick is a tagged line, fill the inputs from it."""
        sel = inputs.itemById('start')
        self.edit = None
        if sel.selectionCount != 1:
            return
        line = adsk.fusion.SketchLine.cast(sel.selection(0).entity)
        if not line:
            return
        at = line.attributes.itemByName('KTools', 'ccdata')
        if not at:
            raise ValueError('Pick a sketch point to start from. Only KTools centre distance lines can be edited here.')
        data = json.loads(at.value)
        self.edit = (line, data)
        common.dd_select(inputs.itemById('kind'), data['kind'])
        for k in ('t1', 't2', 'length', 'od'):
            if k in data:
                inputs.itemById(k).value = data[k]
        inputs.itemById('module').value = data.get('module', 1.0)
        inputs.itemById('helix').value = math.radians(data.get('helix', 30))
        inputs.itemById('extra').value = data.get('extra', 0) * MM

    def changed(self, inputs, ci):
        cid = ci.id if ci else ''
        try:
            if cid == 'start':
                self._load_edit(inputs)
            kind = dd_value(inputs.itemById('kind'))
            gear = kind == 'Gear'
            inputs.itemById('length').isVisible = not gear
            inputs.itemById('length').name = 'Chain links' if kind in ccdist.CHAINS else 'Belt teeth'
            inputs.itemById('module').isVisible = gear
            inputs.itemById('helix').isVisible = gear
            a = self._read(inputs)
            c = self._solve(a)
            text = '<b>C %.3f mm</b>  ·  %s' % (c, ccdist.label(a['kind'], a['t1'], a['t2'], c, a['length'], a['module'], a['helix'] if gear else 0))
            if self.edit:
                text += '<br>Editing the selected line. OK replaces it.'
            self.note(inputs, text)
        except Exception as e:
            self.note(inputs, common.support.inline(self.NAME, 'checking the drive', e))

    def valid(self, inputs):
        try:
            self._solve(self._read(inputs))
            return inputs.itemById('start').selectionCount == 1
        except ValueError:
            return False

    def execute(self, inputs, preview):
        a = self._read(inputs)
        c = self._solve(a)
        gear = a['kind'] == 'Gear'
        sel = inputs.itemById('start').selection(0).entity
        dsel = inputs.itemById('dir')     # read picks before deleting anything: Fusion can drop them after edits
        ent = dsel.selection(0).entity if dsel.selectionCount else None
        if self.edit:
            line, old = self.edit
            sketch = line.parentSketch
            p1 = line.startSketchPoint
            g0, g1 = p1.geometry, line.endSketchPoint.geometry
            u = (g1.x - g0.x, g1.y - g0.y)
            tag = old['tag']
            for e in _tagged(sketch, tag):
                if e != p1:
                    try:
                        e.deleteMe()
                    except Exception:
                        pass
            if not p1.isValid:   # a free start point goes with its line: put it back where it was
                p1 = sketch.sketchPoints.add(g0)
        else:
            p1 = adsk.fusion.SketchPoint.cast(sel)
            sketch = p1.parentSketch
            u = (1.0, 0.0)
            tag = uuid.uuid4().hex[:12]
        dline = None
        if ent is not None:
            dline = adsk.fusion.SketchLine.cast(ent)
            if dline:
                if dline.parentSketch != sketch:
                    raise ValueError('Pick a direction line in the same sketch as the start point.')
                s0, s1 = dline.startSketchPoint.geometry, dline.endSketchPoint.geometry
                u = (s1.x - s0.x, s1.y - s0.y)
            else:
                q = adsk.fusion.SketchPoint.cast(ent)
                if q.parentSketch != sketch:
                    raise ValueError('Pick a direction point in the same sketch as the start point.')
                u = (q.geometry.x - p1.geometry.x, q.geometry.y - p1.geometry.y)
        L = math.hypot(*u)
        if L < 1e-9:
            raise ValueError('The direction has no length. Pick a different line or point.')
        u = (u[0] / L, u[1] / L)
        o = p1.geometry
        cm = c * MM
        end = adsk.core.Point3D.create(o.x + u[0] * cm, o.y + u[1] * cm, 0)
        sketch.isComputeDeferred = True
        made = []
        try:
            lines = sketch.sketchCurves.sketchLines
            line = lines.addByTwoPoints(p1, end)
            line.isConstruction = True
            made.append(line)
            p2 = line.endSketchPoint
            made.append(p2)
            nrm = (-u[1], u[0])
            mid = adsk.core.Point3D.create(o.x + u[0] * cm / 2 + nrm[0] * 0.4, o.y + u[1] * cm / 2 + nrm[1] * 0.4, 0)
            dims = sketch.sketchDimensions
            try:
                dim = dims.addDistanceDimension(line.startSketchPoint, line.endSketchPoint,
                                                adsk.fusion.DimensionOrientations.AlignedDimensionOrientation, mid)
                dim.parameter.expression = '%.4f mm' % c
            except Exception as exc:
                common.support.record(self.NAME, 'Dimension', 'The length dimension was not added.', str(exc))
            if dline:
                try:
                    sketch.geometricConstraints.addParallel(line, dline)
                except Exception:
                    pass
            circles = sketch.sketchCurves.sketchCircles
            for pt, t, s in ((p1, a['t1'], 1), (p2, a['t2'], -1)):
                pd = ccdist.pitch_dia(a['kind'], t, a['module'], a['helix'] if gear else 0)
                ci = circles.addByCenterRadius(pt, pd * MM / 2)
                ci.isConstruction = True
                made.append(ci)
                try:
                    g = pt.geometry
                    tp = adsk.core.Point3D.create(g.x - s * u[0] * pd * MM * 0.2 + nrm[0] * pd * MM * 0.6,
                                                  g.y - s * u[1] * pd * MM * 0.2 + nrm[1] * pd * MM * 0.6, 0)
                    dims.addDiameterDimension(ci, tp)
                except Exception:
                    pass
                if a['od']:
                    od = ccdist.outside_dia(a['kind'], t, a['module'], a['helix'] if gear else 0)
                    co = circles.addByCenterRadius(pt, od * MM / 2)
                    made.append(co)
            text = ccdist.label(a['kind'], a['t1'], a['t2'], c, a['length'], a['module'], a['helix'] if gear else 0)
            try:
                h = max(0.15, min(0.6, c * MM / 30))
                tpos = adsk.core.Point3D.create(o.x + nrm[0] * h * 3, o.y + nrm[1] * h * 3, 0)
                ti = sketch.sketchTexts.createInput2(text, h)
                ti.setAsMultiLine(tpos, adsk.core.Point3D.create(tpos.x + max(cm, h * len(text) * 0.7), tpos.y + h * 1.6, 0),
                                  adsk.core.HorizontalAlignments.LeftHorizontalAlignment,
                                  adsk.core.VerticalAlignments.BottomVerticalAlignment, 0)
                made.append(sketch.sketchTexts.add(ti))
            except Exception as exc:
                common.support.record(self.NAME, 'Label', 'The text label was not added.', str(exc))
        finally:
            sketch.isComputeDeferred = False
        for e in made:
            try:
                e.attributes.add('KTools', 'cc', tag)
            except Exception:
                pass
        data = dict(a, tag=tag, c=c)
        line.attributes.add('KTools', 'ccdata', json.dumps(data))
