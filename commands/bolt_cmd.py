"""KTools Bolt Pattern: stamp a motor, servo or bearing hole pattern around a sketch point.

Draws the pattern as sketch points and construction circles, then (optionally) makes Smart Holes
at those points so the fit matches the process.
"""
import json
import math
import adsk.core
import adsk.fusion
from . import common
from .common import MM, add_dd, add_len, dd_value
from ..core import fits
from .hole_cmd import make_holes, body_of_sketch, thickness

KINDS = {'Bolt circle': 'circle', 'Square': 'square', 'Rectangle': 'rect', 'Grid': 'grid', 'goBILDA face': 'gobilda'}
FIELDS = {'circle': ('n', 'dia'), 'square': ('side',), 'rect': ('w', 'h'), 'grid': ('nx', 'ny', 'pitch'), 'gobilda': ('bores', 'rows')}
BORE = 14.0   # goBILDA bearing hole


class BoltPatternCommand(common.Command):
    ID, NAME, ICON = 'KToolsBolt', 'Bolt Pattern', 'bolt'
    DELAY = 0.30
    TIP = 'Stamp a motor, servo, hub or bearing hole pattern around a sketch point, sized for your process.'
    PROMOTED = False

    def build(self, command, inputs):
        tip = common.tip
        self.hw = fits.load()
        self.presets = {k: v for k, v in self.hw['patterns'].items() if not k.startswith('_')}
        sel = inputs.addSelectionInput('centre', 'Centre', 'Pick one or more sketch points')
        sel.addSelectionFilter('SketchPoints')
        sel.setSelectionLimits(1, 0)
        tip(add_dd(inputs, 'preset', 'Pattern', list(self.presets), next(iter(self.presets))),
            'Presets come from config/hardware.json. Values marked to check are from memory.')
        pic = common.preset_picture('pattern', dd_value(inputs.itemById('preset')))
        if pic:
            img = inputs.addImageCommandInput('pic', '', pic)
            img.isFullWidth = True
        common.add_angle(inputs, 'angle', 'Rotation', 0)

        g = common.group(inputs, 'g_shape', 'Layout')
        add_dd(g, 'kind', 'Shape', list(KINDS), 'Bolt circle', icons='shape')
        g.addIntegerSpinnerCommandInput('n', 'Holes', 0, 64, 1, 4)
        add_len(g, 'dia', 'Circle diameter', 32)
        add_len(g, 'side', 'Square side', 16)
        add_len(g, 'w', 'Width', 24)
        add_len(g, 'h', 'Height', 24)
        g.addIntegerSpinnerCommandInput('nx', 'Columns', 1, 40, 1, 3)
        g.addIntegerSpinnerCommandInput('ny', 'Rows', 1, 40, 1, 3)
        add_len(g, 'pitch', 'Pitch', 8)
        tip(g.addIntegerSpinnerCommandInput('bores', '14 mm holes', 1, 40, 1, 2), 'Bearing holes along the length, 24 mm apart.')
        tip(g.addIntegerSpinnerCommandInput('rows', 'Rows of 4 mm holes', 1, 15, 1, 5), 'Rows across the face on the 8 mm grid. 5 for a 48 mm channel face.')
        tip(add_len(g, 'centre_d', 'Centre hole', 0), '0 for none.')

        g = common.group(inputs, 'g_hole', 'Holes')
        common.add_bool(g, 'make', 'Cut holes', True)
        add_dd(g, 'fastener', 'Fastener', list(self.hw['fasteners']), 'M4')
        add_dd(g, 'fit', 'Fit', [f for f in fits.FITS if f != 'Press fit'], 'Clearance', icons='fit')
        add_dd(g, 'process', 'Made by', fits.PROCESSES, '3D print', icons='process')
        common.add_footer(inputs, '', 2)
        self.thick = None
        self._load_preset(inputs)
        self.changed(inputs, None)

    def _load_preset(self, inputs):
        p = self.presets[dd_value(inputs.itemById('preset'))]
        f = lambda k: common.find_input(inputs, k)
        common.dd_select(f('kind'), next(k for k, v in KINDS.items() if v == p['kind']))
        for k in ('n', 'nx', 'ny', 'bores', 'rows'):
            if k in p:
                f(k).value = int(p[k])
        for k in ('dia', 'side', 'w', 'h', 'pitch'):
            if k in p:
                f(k).value = p[k] * MM
        f('centre_d').value = p.get('centre', 0) * MM
        if p.get('fastener') in self.hw['fasteners']:
            common.dd_select(f('fastener'), p['fastener'])
        self.base_angle = p.get('angle', 0.0)

    def _pattern(self, inputs):
        f = lambda k: common.find_input(inputs, k)
        kind = KINDS[dd_value(f('kind'))]
        p = dict(kind=kind, angle=self.base_angle if kind == 'circle' else 0.0)
        for k in ('n', 'nx', 'ny', 'bores', 'rows'):
            p[k] = int(f(k).value)
        for k in ('dia', 'side', 'w', 'h', 'pitch'):
            p[k] = f(k).value / MM
        ang = math.degrees(f('angle').value)
        pts = fits.pattern_points(p, ang)
        self.bores = fits.pattern_bores(p, ang)
        return kind, pts, f('centre_d').value / MM

    def _spec(self, inputs):
        f = lambda k: common.find_input(inputs, k)
        return fits.hole(self.hw, dd_value(f('fastener')), dd_value(f('fit')), dd_value(f('process')), None, self.thick)

    def _bore_dia(self, inputs):
        proc = 'print' if dd_value(common.find_input(inputs, 'process')).startswith('3D') else 'cnc'
        return BORE + self.hw['press'][proc]

    def _picture(self, inputs):
        """Show the selected preset's hole picture; hide it for presets that have none."""
        img = inputs.itemById('pic')
        if img is None:
            return
        pic = common.preset_picture('pattern', dd_value(inputs.itemById('preset')))
        if pic:
            img.imageFile = pic
        img.isVisible = bool(pic)

    def changed(self, inputs, ci):
        cid = ci.id if ci else ''
        f = lambda k: common.find_input(inputs, k)
        if cid == 'preset':
            self._load_preset(inputs)
            self._picture(inputs)
        kind = KINDS[dd_value(f('kind'))]
        for k in ('n', 'dia', 'side', 'w', 'h', 'nx', 'ny', 'pitch', 'bores', 'rows'):
            f(k).isVisible = k in FIELDS[kind]
        f('centre_d').isVisible = kind != 'gobilda'
        on = f('make').value
        for k in ('fastener', 'fit', 'process'):
            f(k).isVisible = on
        sel = inputs.itemById('centre')
        if cid == 'centre' and sel.selectionCount:
            pick = adsk.fusion.SketchPoint.cast(sel.selection(0).entity)
            body, face = body_of_sketch(pick.parentSketch, pick)
            self.thick = thickness(body, face)
            if body:
                try:
                    common.dd_select(f('process'), fits.guess_process(body.material.name))
                except Exception:
                    pass
        try:
            kind, pts, cd = self._pattern(inputs)
            spec = self._spec(inputs)
            warn = fits.check_pattern(pts, spec['dia'], cd)
            text = '<b>%d holes</b>  ·  %s' % (len(pts), spec['note'] if on else 'sketch only')
            if self.bores:
                text += '  ·  %d bearing hole%s %.2f' % (len(self.bores), '' if len(self.bores) == 1 else 's', self._bore_dia(inputs))
            if cd:
                text += '  ·  centre %.2f' % cd
            if self.presets[dd_value(f('preset'))].get('check'):
                warn.append('Some sizes in this preset are not confirmed. Compare with the part or its STEP file before cutting.')
            if warn:
                text += '<br><b>Check:</b> ' + ' '.join(warn)
            self.note(inputs, text)
        except Exception as e:
            self.note(inputs, common.support.inline(self.NAME, 'checking the pattern', e))

    def valid(self, inputs):
        try:
            kind, pts, cd = self._pattern(inputs)
            self._spec(inputs)
            return inputs.itemById('centre').selectionCount > 0 and bool(pts or cd or self.bores)
        except ValueError:
            return False

    def execute(self, inputs, preview):
        kind, pts, cd = self._pattern(inputs)
        spec = self._spec(inputs)
        make = common.find_input(inputs, 'make').value
        sel = inputs.itemById('centre')
        centres = [adsk.fusion.SketchPoint.cast(sel.selection(i).entity) for i in range(sel.selectionCount)]
        new_pts = []
        bore_pts = []
        bd = self._bore_dia(inputs)
        for c in centres:
            sk = c.parentSketch
            o = c.geometry
            sk.isComputeDeferred = True
            try:
                for x, y in pts:
                    q = adsk.core.Point3D.create(o.x + x * MM, o.y + y * MM, 0)
                    sp = sk.sketchPoints.add(q)
                    ci = sk.sketchCurves.sketchCircles.addByCenterRadius(sp, spec['dia'] * MM / 2)
                    ci.isConstruction = True
                    new_pts.append(sp)
                for x, y in self.bores:
                    q = adsk.core.Point3D.create(o.x + x * MM, o.y + y * MM, 0)
                    sp = sk.sketchPoints.add(q)
                    ci = sk.sketchCurves.sketchCircles.addByCenterRadius(sp, bd * MM / 2)
                    ci.isConstruction = True
                    bore_pts.append(sp)
                if cd and kind != 'gobilda':
                    cc = sk.sketchCurves.sketchCircles.addByCenterRadius(c, cd * MM / 2)
                    cc.isConstruction = not make
            finally:
                sk.isComputeDeferred = False
        if make and new_pts:
            make_holes(new_pts, spec, False, 'Bolt pattern ' + spec['note'])
        if make and bore_pts:
            make_holes(bore_pts, dict(dia=bd, depth=None, cbore=None, note='Bearing hole %.2f' % bd), False, 'Bearing holes %.2f' % bd)
        if make and cd and kind != 'gobilda':
            centre_spec = dict(dia=cd, depth=None, cbore=None, note='Centre hole %.2f' % cd)
            make_holes(centres, centre_spec, False, centre_spec['note'])
