"""KTools Herringbone Gear: the whole double-helical gear as one body, with an optional mating gear."""
import json
import math
import adsk.core
import adsk.fusion
from . import common, icon, pair
from .common import MM, vreal, add_dd, add_len, dd_value
from ..core import drive, gear, geom

AUTO = 'Automatic'


class GearCommand(common.Command):
    ID, NAME, ICON = 'KToolsGear', 'Herringbone Gear', 'gear'
    DELAY = 0.45
    EDITABLE = True
    TIP = 'Create a herringbone gear from its teeth, or a matching pair from a centre distance and a ratio.'

    def build(self, command, inputs):
        pair.add_by(inputs)
        pair.add_fields(inputs, 60)
        inputs.addIntegerSpinnerCommandInput('teeth', 'Teeth', 6, 300, 1, 24)
        inputs.addFloatSpinnerCommandInput('module', 'Module', '', 0.3, 10.0, 0.25, 1.0)
        add_len(inputs, 'width', 'Face width', 12)
        add_dd(inputs, 'bore_type', 'Bore', ['Round', 'Hex', 'None'], 'Hex', icons='bore')
        add_len(inputs, 'bore', 'Bore size', 8)

        g = common.group(inputs, 'g_more', 'More options', expanded=False)
        common.add_bool(g, 'mate', 'Add mating gear', False)
        g.addIntegerSpinnerCommandInput('mate_teeth', 'Mating gear teeth', 6, 300, 1, 48)
        pair.add_second_bore(g, 'gear', none=True)
        add_dd(g, 'size', 'Module', [AUTO] + ['%g' % m for m in drive.MODULES], AUTO)
        add_len(g, 'extra', 'Extra spacing', 0)
        common.add_angle(g, 'helix', 'Helix angle', 30)
        add_dd(g, 'mount', 'Mounting holes', ['None', 'goBILDA 16 mm (M4)'], 'None')
        add_len(g, 'tol', 'Fit allowance', 0.2)
        add_len(g, 'backlash', 'Backlash', 0.15)
        g.addFloatSpinnerCommandInput('shift', 'Profile shift', '', -0.5, 1.0, 0.05, 0.0)
        common.add_angle(g, 'pressure', 'Pressure angle', 20)

        common.add_footer(inputs, '', 3, auto=False)
        self.changed(inputs, None)

    def _read(self, inputs):
        v = lambda i: common.find_input(inputs, i).value
        a = dict(module=float(v('module')), teeth=int(v('teeth')), width=v('width') / MM, helix=math.degrees(v('helix')),
                 bore_type=dd_value(common.find_input(inputs, 'bore_type')), bore=v('bore') / MM, tol=v('tol') / MM,
                 mount='None' if dd_value(common.find_input(inputs, 'mount')) == 'None' else 'M4',
                 mate=v('mate'), mate_teeth=int(v('mate_teeth')), pressure=math.degrees(v('pressure')),
                 shift=float(v('shift')), backlash=v('backlash') / MM)
        if a['bore_type'] == 'None':
            a['bore'] = 0
        return a

    @staticmethod
    def _match(o):
        return '%dT : %dT, module %g' % (o['t1'], o['t2'], o['module'])

    def _options(self, inputs, a, c, ratio):
        size = dd_value(common.find_input(inputs, 'size'))
        second = pair.second_bore(inputs, a)

        def ok(o):
            b = dict(a, module=o['module'], helix=o['helix'], shift=0.0, mate=False)
            try:
                warn = gear.check(dict(b, teeth=o['t1']))[0] + gear.check(dict({**b, **second}, teeth=o['t2']))[0]
            except gear.GearError:
                return False
            return not any('mounting holes' in w for w in warn)
        extra = common.find_input(inputs, 'extra').value / MM
        return drive.gears(c - extra, ratio, None if size == AUTO else float(size), ok)

    def _plan(self, inputs):
        """(settings of each gear, centre distance or None, stays, warnings, info, options)."""
        a = self._read(inputs)
        c, stays, options = None, False, None
        if pair.by_distance(inputs):
            c, ratio, stays = pair.wanted(inputs, self.part)
            options = self._options(inputs, a, c, ratio)
            o = pair.choose(inputs, options, self._match)
            a.update(module=o['module'], helix=o['helix'], teeth=o['t1'], mate=True, mate_teeth=o['t2'], shift=0.0)
        warn, info = gear.check(a)
        gears = [a]
        if a['mate']:
            gears.append(dict({**a, **pair.second_bore(inputs, a)}, teeth=a['mate_teeth'], mate=False, shift=0.0))
            warn += [w for w in gear.check(gears[1])[0] if w not in warn]
            c = c or info['centre']
        if options:             # profile shift is not offered here
            warn = ['Fewer than 17 teeth may undercut. Try another match or a smaller module.' if 'undercut' in w else w for w in warn]
        return gears, c, stays, warn, info, options

    def changed(self, inputs, ci):
        try:
            on = pair.show(self, inputs)
            mate = on or common.find_input(inputs, 'mate').value
            pair.visible(inputs, not on, 'teeth', 'module', 'helix', 'shift')
            pair.visible(inputs, on, 'size', 'extra')
            pair.visible(inputs, not on and not self.part, 'mate')
            pair.visible(inputs, mate and not on, 'mate_teeth')
            pair.visible(inputs, mate, 'bore2_type')
            pair.visible(inputs, mate and dd_value(common.find_input(inputs, 'bore2_type')) in ('Round', 'Hex'), 'bore2')
            pair.visible(inputs, dd_value(common.find_input(inputs, 'bore_type')) != 'None', 'bore')
            gears, c, stays, warn, info, options = self._plan(inputs)
            if options:
                pair.fill_matches(inputs, options, self._match)
                a = gears[0]
                text = '<b>%dT : %dT, exactly %.2f mm apart</b><br>%s  ·  helix %.1f°<br>Outside %.1f and %.1f mm' % (
                    a['teeth'], a['mate_teeth'], c, drive.ratio_text(pair.wanted(inputs, self.part)[1], info['ratio']),
                    a['helix'], info['od'], info['mate_od'])
            else:
                text = '<b>OD %.2f</b>  ·  pitch %.2f  ·  twist %.1f° per half' % (info['od'], info['pitch_d'], info['twist'])
                if c:
                    text += '<br><b>Centre distance %.3f mm</b>  ·  ratio 1 : %.3f' % (c, info['ratio'])
            if warn:
                text += '<br><b>Check:</b> ' + ' '.join(warn)
            self.note(inputs, text + pair.missing(self, 'gear'))
        except Exception as e:
            self.note(inputs, common.support.inline(self.NAME, 'checking the gear', e))

    def reopen(self, inputs):
        super().reopen(inputs)
        pair.reopen(self, inputs)

    def valid(self, inputs):
        try:
            self._plan(inputs)
            return True
        except ValueError:
            return False

    def execute(self, inputs, preview):
        gears, c, stays, warn, _, _ = self._plan(inputs)
        saved = icon.settings(inputs)

        def make(role, part, place, parent, extra):
            self._make(gears[role], role, saved, preview, part, place, parent, extra)
        warn = warn + pair.run(self, inputs, range(len(gears)), make, preview, c, stays)
        if warn and not preview:
            common.ui().messageBox('\n'.join(warn), 'KTools Herringbone Gear')

    def _make(self, a, role, saved, preview, part, place, parent, extra):
        """One gear. The second of a pair (role 1) has the opposite hand and is turned into mesh."""
        teeth, hand = a['teeth'], -1.0 if role else 1.0
        p = gear.params(a['module'], teeth, a['helix'], a['pressure'], a['shift'], a['backlash'])
        half = a['width'] / 2.0
        tw = gear.twist(p, half) * hand
        name = 'Herringbone M%g %dT' % (a['module'], teeth)
        occ = None if part else common.new_component(name, place, parent)
        comp = part.comp if part else occ.component
        segs = gear.outline(p)
        if role:
            segs = geom.transform_segs(segs, geom.turn(gear.mate_phase(teeth)))
        op = adsk.fusion.FeatureOperations
        steps = icon.Steps(comp, part)
        draw = lambda: steps.sketch(comp.xYConstructionPlane, [segs], 'tooth outline', 1)
        if preview:
            # Straight teeth at full width: shows size and mesh without the slow twisted sweep and mirror.
            steps.extrude('Teeth', draw, op.NewBodyFeatureOperation, lambda f: f.setSymmetricExtent(vreal(a['width']), True))
        elif part:
            self._change(steps, draw, half, tw)
        else:
            sk = steps.keep('Teeth sketch', draw())
            prof = sk.profiles.item(0)
            try:
                body = self._sweep(steps, prof, half, tw)
            except Exception as exc:
                common.support.record(self.NAME, 'Twist sweep', 'Falling back to a loft through rotated sections.', str(exc))
                body = self._loft(comp, segs, half, tw)
            # Mirror the half across XY: the copy has the opposite hand, which makes the herringbone.
            mf = comp.features.mirrorFeatures
            mi = mf.createInput(common.collection([body]), comp.xYConstructionPlane)
            try:
                mi.isCombine = True
                steps.keep('Second half', mf.add(mi))
            except Exception:
                mirrored = steps.keep('Second half', mf.add(mf.createInput(common.collection([body]), comp.xYConstructionPlane)))
                cf = comp.features.combineFeatures
                ci = cf.createInput(body, common.collection([mirrored.bodies.item(0)]))
                ci.operation = op.JoinFeatureOperation
                steps.keep('Join halves', cf.add(ci))
        if a['bore'] > 0:
            steps.cut('Bore', [common.bore_loop(a['bore_type'], a['bore'] + a['tol'])], through=a['width'])
        if a['mount'] != 'None':
            pts = [(8, -8), (8, 8), (-8, -8), (-8, 8)]
            steps.cut('Mounting holes', [[('C', q, 4.3 / 2.0)] for q in pts], through=a['width'])
        if not preview:
            steps.finish(self, name, saved, extra)
        icon.rename(comp, part, name)
        try:
            comp.attributes.add('KTools', 'gear', json.dumps(dict(module=a['module'], teeth=teeth, helix=a['helix'],
                                                               width=a['width'], hand=hand)))
        except Exception as exc:
            common.support.record(self.NAME, 'Gear data', 'Could not store the gear settings.', str(exc))
        if occ:
            common.opaque(occ)

    def _change(self, steps, draw, half, tw):
        """New tooth outline, width and twist for the sweep of a gear being edited. The mirrored half follows."""
        sweep = adsk.fusion.SweepFeature.cast(steps.old.get('Teeth'))
        path = steps.old.get('Sweep path')
        if not sweep or not path:
            raise ValueError('This gear was made without a twisted sweep, so it cannot be edited. Make a new one.')
        steps.shape('Teeth', draw, None)
        line = path.sketchCurves.sketchLines.item(0)
        end = path.modelToSketchSpace(adsk.core.Point3D.create(0, 0, half * MM))
        far = max((line.startSketchPoint, line.endSketchPoint), key=lambda q: math.hypot(q.geometry.x, q.geometry.y))
        far.move(adsk.core.Vector3D.create(end.x - far.geometry.x, end.y - far.geometry.y, 0))
        sweep.timelineObject.rollTo(False)
        sweep.twistAngle.expression = '%.6f deg' % tw
        for name in ('Sweep path', 'Second half', 'Join halves'):
            if name in steps.old:
                steps.keep(name, steps.old[name])

    def _path(self, comp, half):
        sk = comp.sketches.add(comp.xZConstructionPlane)
        sk.name = 'Sweep path'
        a = sk.modelToSketchSpace(adsk.core.Point3D.create(0, 0, 0))
        b = sk.modelToSketchSpace(adsk.core.Point3D.create(0, 0, half * MM))
        line = sk.sketchCurves.sketchLines.addByTwoPoints(a, b)
        line.isConstruction = False
        return sk, comp.features.createPath(line)

    def _sweep(self, steps, prof, half, tw):
        sw = steps.comp.features.sweepFeatures
        sk, path = self._path(steps.comp, half)
        steps.keep('Sweep path', sk)
        si = sw.createInput(prof, path, adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
        si.orientation = adsk.fusion.SweepOrientationTypes.PerpendicularOrientationType
        si.twistAngle = adsk.core.ValueInput.createByString('%.6f deg' % tw)
        return steps.keep('Teeth', sw.add(si)).bodies.item(0)

    def _loft(self, comp, segs, half, tw, n=4):
        lf = comp.features.loftFeatures
        li = lf.createInput(adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
        for k in range(n + 1):
            z = half * k / n
            rs = geom.transform_segs(segs, geom.turn(tw * k / n))
            sk = comp.sketches.add(common.offset_plane(comp, z))
            sk.name = 'Section %d' % k
            common.draw_loops(sk, [rs])
            li.loftSections.add(sk.profiles.item(0))
        return common.label(lf.add(li), 'Lofted teeth').bodies.item(0)
