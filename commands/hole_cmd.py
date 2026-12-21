"""KTools Smart Hole: pick sketch points, choose fastener and fit, get the right size for the process.

Uses Fusion's own Hole feature, so the result stays editable in the timeline.
"""
import json
import math
import adsk.core
import adsk.fusion
from . import common
from .common import MM, vreal, add_dd, add_len, dd_value
from ..core import fits


def body_of_sketch(sketch, point=None):
    """Body and face a sketch sits on, or (None, None) for a sketch on a construction plane.

    Fusion refuses sketch.referencePlane once the face has changed after the sketch ("need to roll timeline
    back before sketch"), so fall back to the flat face under the picked point."""
    try:
        face = adsk.fusion.BRepFace.cast(sketch.referencePlane)
        if face:
            return face.body, face
        return None, None
    except RuntimeError:
        pass
    if point is None:
        return None, None
    try:
        hits = common.design().rootComponent.findBRepUsingPoint(
            point.worldGeometry, adsk.fusion.BRepEntityTypes.BRepFaceEntityType, 0.001, True)
        for k in range(hits.count):
            face = adsk.fusion.BRepFace.cast(hits.item(k))
            if face and adsk.core.Plane.cast(face.geometry):
                return face.body, face
    except Exception as err:
        common.support.record('Smart Hole', 'Finding the part', 'Could not find the face under the point.', str(err))
    return None, None


def thickness(body, face):
    if not body or not face:
        return None
    try:
        from .lighten_cmd import _thickness
        return _thickness(body, face)
    except Exception:
        return None


def make_holes(points, spec, flip=False, name='KTools hole'):
    """Hole features at sketch points (grouped by sketch). spec from fits.hole(). Returns features."""
    by_sketch = {}
    for p in points:
        by_sketch.setdefault(p.parentSketch.entityToken, (p.parentSketch, []))[1].append(p)
    made = []
    for sketch, pts in by_sketch.values():
        comp = sketch.parentComponent
        holes = comp.features.holeFeatures
        feat = None
        for attempt in (flip, not flip):
            if spec.get('csk'):
                hi = holes.createCountersinkInput(vreal(spec['dia']), vreal(spec['csk'][0]),
                                                  adsk.core.ValueInput.createByString('%g deg' % spec['csk'][1]))
            elif spec.get('cbore'):
                hi = holes.createCounterboreInput(vreal(spec['dia']), vreal(spec['cbore'][0]), vreal(spec['cbore'][1]))
            else:
                hi = holes.createSimpleInput(vreal(spec['dia']))
            hi.setPositionBySketchPoints(common.collection(pts))
            try:
                hi.tipAngle = adsk.core.ValueInput.createByString('118 deg' if spec['depth'] is None else '180 deg')
            except Exception:
                pass
            hi.isDefaultDirection = not attempt
            if spec['depth'] is None:
                hi.setAllExtent(adsk.fusion.ExtentDirections.PositiveExtentDirection)
            else:
                hi.setDistanceExtent(vreal(spec['depth']))
            try:
                feat = holes.add(hi)
            except Exception:
                feat = None
                continue
            ok = feat.healthState == adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState
            try:
                ok = ok and feat.bodies.count > 0
            except Exception:
                pass
            if ok:
                break
            feat.deleteMe()
            feat = None
        if feat is None:
            raise ValueError('The hole did not reach a body. Put the sketch on the part face, or turn on Flip.')
        try:
            feat.name = name
            feat.attributes.add('KTools', 'hole', json.dumps(spec))
        except Exception:
            pass
        made.append(feat)
    return made


SIZE_IDS = {'dia', 'depth', 'cbore_dia', 'cbore_depth', 'csk_dia', 'csk_angle'}
CHOICE_IDS = {'fastener', 'fit', 'process', 'bearing'}


class SmartHoleCommand(common.Command):
    ID, NAME, ICON = 'KToolsHole', 'Smart Hole', 'hole'
    DELAY = 0.25
    TIP = ('Pick sketch points, choose the fastener and fit. KTools sizes the hole for 3D printing or CNC, '
           'and remembers any size you change.')

    def build(self, command, inputs):
        tip = common.tip
        self.hw = fits.load()
        sel = inputs.addSelectionInput('points', 'Points', 'Pick sketch points on the part face')
        sel.addSelectionFilter('SketchPoints')
        sel.setSelectionLimits(1, 0)
        names = [k for k in self.hw['fasteners']]
        add_dd(inputs, 'fastener', 'Fastener', names, 'M4' if 'M4' in names else names[0])
        tip(add_dd(inputs, 'fit', 'Fit', fits.FITS, 'Clearance', icons='fit'), '\n'.join('%s: %s' % kv for kv in self.hw['fits'].items()))
        add_dd(inputs, 'bearing', 'Bearing', [k for k in self.hw['bearings']], next(iter(self.hw['bearings'])))
        tip(add_dd(inputs, 'process', 'Made by', fits.PROCESSES, '3D print', icons='process'), 'Filled in from the body material. Printed holes come out small, so they get a larger size.')

        g = common.group(inputs, 'g_sizes', 'Sizes')
        tip(add_len(g, 'dia', 'Hole', 4), 'Change it to suit your printer or inserts. KTools remembers it for this fastener, fit and process.')
        add_len(g, 'depth', 'Depth', 5)
        add_len(g, 'cbore_dia', 'Head pocket', 8)
        add_len(g, 'cbore_depth', 'Pocket depth', 4)
        add_len(g, 'csk_dia', 'Countersink', 9)
        common.add_angle(g, 'csk_angle', 'Angle', 90)
        tip(common.add_bool(g, 'remember', 'Remember my sizes', True),
            'Saved for you only, in my_sizes.json in your user folder. KTools updates never overwrite it. '
            'Bolt Pattern uses the same sizes.')
        tip(g.addBoolValueInput('reset', 'Use KTools sizes', False, '', False), 'Forget your saved sizes for this fastener, fit and process.')

        g = common.group(inputs, 'g_more', 'Options', expanded=False)
        tip(common.add_bool(g, 'flip', 'Flip direction', False), 'KTools tries both directions. Use this only if the hole goes the wrong way.')
        common.add_footer(inputs, '', 2)
        self.thick = None
        self._fill(inputs)
        self.changed(inputs, None)

    # ---- sizes
    def _choice(self, inputs):
        f = lambda k: dd_value(common.find_input(inputs, k))
        return f('fastener'), f('fit'), f('process'), f('bearing')

    def _fill(self, inputs):
        """Put KTools' size (or this user's saved size) for the current choice into the Sizes fields."""
        fastener, fit, process, bearing = self._choice(inputs)
        shown = {k for k, _, _ in fits.SIZE_FIELDS.get(fit, [])}
        for k in SIZE_IDS:
            common.find_input(inputs, k).isVisible = k in shown
        try:
            values, self.saved = fits.sizes(self.hw, fastener, fit, process, bearing)
        except fits.FitError:
            self.base = {}
            return
        self.base = dict(values)
        for k, v in values.items():
            inp = common.find_input(inputs, k)
            inp.value = math.radians(v) if k == 'csk_angle' else v * MM
        common.find_input(inputs, 'dia').name = 'Seat' if fit == 'Press fit' else 'Hole'

    def _values(self, inputs):
        out = {}
        for k in self.base:
            v = common.find_input(inputs, k).value
            out[k] = round(math.degrees(v), 3) if k == 'csk_angle' else round(v / MM, 4)
        return out

    def _edited(self, inputs):
        v = self._values(inputs)
        return any(abs(v[k] - self.base[k]) > 1e-6 for k in v)

    def _spec(self, inputs):
        fastener, fit, process, bearing = self._choice(inputs)
        fits.defaults(self.hw, fastener, fit, process, bearing)      # raises for impossible choices
        label = bearing.split(' (')[0] if fit == 'Press fit' else fastener
        s = fits.spec(fit, label, self._values(inputs), self.thick)
        if fit == 'Press fit':
            s['check'] = bool(self.hw['bearings'][bearing].get('check'))
        return s

    def changed(self, inputs, ci):
        cid = ci.id if ci else ''
        fit = dd_value(inputs.itemById('fit'))
        inputs.itemById('bearing').isVisible = fit == 'Press fit'
        inputs.itemById('fastener').isVisible = fit != 'Press fit'
        sel = inputs.itemById('points')
        if cid == 'points' and sel.selectionCount:
            pick = adsk.fusion.SketchPoint.cast(sel.selection(0).entity)
            body, face = body_of_sketch(pick.parentSketch, pick)
            self.thick = thickness(body, face)
            if body:
                try:
                    common.dd_select(inputs.itemById('process'), fits.guess_process(body.material.name))
                    cid = 'process'
                except Exception:
                    pass
        if cid == 'reset':
            fastener, fit_, process, bearing = self._choice(inputs)
            fits.reset_sizes(self.hw, fastener, fit_, process, bearing)
            self._fill(inputs)
        elif cid in CHOICE_IDS:
            self._fill(inputs)
        try:
            s = self._spec(inputs)
            text = '<b>%s</b>' % s['note']
            if self.thick:
                text += '  ·  part %.2f mm' % self.thick
            if self._edited(inputs):
                text += '<br>' + ('Your new size is saved on OK.' if common.find_input(inputs, 'remember').value
                                  else 'Used this time only.')
            elif self.saved:
                text += '<br>Using your saved size. <i>Use KTools sizes</i> resets it.'
            if s.get('check'):
                text += '<br><b>Check:</b> this bearing size is from memory. Measure it first.'
            self.note(inputs, text)
        except Exception as e:
            self.note(inputs, common.support.inline(self.NAME, 'sizing the hole', e))

    def valid(self, inputs):
        try:
            self._spec(inputs)
            return inputs.itemById('points').selectionCount > 0
        except ValueError:
            return False

    def execute(self, inputs, preview):
        sel = inputs.itemById('points')
        pts = [adsk.fusion.SketchPoint.cast(sel.selection(i).entity) for i in range(sel.selectionCount)]
        s = self._spec(inputs)
        make_holes(pts, s, common.find_input(inputs, 'flip').value, s['note'])
        if not preview and common.find_input(inputs, 'remember').value and self._edited(inputs):
            fastener, fit, process, bearing = self._choice(inputs)
            try:
                fits.save_sizes(self.hw, fastener, fit, process, bearing, self._values(inputs))
            except OSError as e:
                common.support.record(self.NAME, 'Saving sizes', 'The hole was made, but your size was not saved.', str(e))
