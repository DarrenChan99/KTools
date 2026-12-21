"""KTools Herringbone Gear: the whole double-helical gear as one body, with an optional mating gear."""
import json
import math
import adsk.core
import adsk.fusion
from . import common
from .common import MM, vreal, add_dd, add_len, dd_value
from ..core import gear


class GearCommand(common.Command):
    ID, NAME, ICON = 'KToolsGear', 'Herringbone Gear', 'gear'
    DELAY = 0.45
    TIP = 'Create a complete herringbone gear in one step, with an optional mating gear at the right spacing.'

    def build(self, command, inputs):
        tip = common.tip
        m = inputs.addFloatSpinnerCommandInput('module', 'Module', '', 0.3, 10.0, 0.25, 1.0)
        tip(m, 'Tooth size. Pitch diameter = teeth x module / cos(helix). 1.0 to 1.5 suits most printed FTC gears.')
        inputs.addIntegerSpinnerCommandInput('teeth', 'Teeth', 6, 300, 1, 24)
        tip(add_len(inputs, 'width', 'Face width', 12), 'Total thickness of both halves.')
        tip(common.add_angle(inputs, 'helix', 'Helix angle', 30), '20 to 30 degrees is typical. Higher is smoother but pushes harder on the bearings.')

        g = common.group(inputs, 'g_bore', 'Bore')
        add_dd(g, 'bore_type', 'Shape', ['Round', 'Hex', 'None'], 'Hex', icons='bore')
        tip(add_len(g, 'bore', 'Size', 8), 'Diameter, or across flats for hex. 8 mm hex suits goBILDA REX; 5 mm hex suits REV.')
        tip(add_len(g, 'tol', 'Fit allowance', 0.2), 'Added to the bore. About 0.2 mm for prints.')
        add_dd(g, 'mount', 'Mounting holes', ['None', 'goBILDA 16 mm (M4)'], 'None')

        g = common.group(inputs, 'g_mate', 'Mating gear', expanded=True)
        common.add_bool(g, 'mate', 'Add mating gear', False)
        g.addIntegerSpinnerCommandInput('mate_teeth', 'Teeth', 6, 300, 1, 48)

        g = common.group(inputs, 'g_adv', 'Advanced', expanded=False)
        common.add_angle(g, 'pressure', 'Pressure angle', 20)
        tip(g.addFloatSpinnerCommandInput('shift', 'Profile shift', '', -0.5, 1.0, 0.05, 0.0), 'Positive values thicken small gears and stop undercut. Try 0.3 below 17 teeth.')
        tip(add_len(g, 'backlash', 'Backlash', 0.15), 'Total play at the pitch circle, taken off each tooth. 0.1 to 0.2 mm for prints.')

        common.add_footer(inputs, '', 3)
        self.changed(inputs, None)

    def _read(self, inputs):
        v = lambda i: common.find_input(inputs, i).value
        return dict(module=float(v('module')), teeth=int(v('teeth')), width=v('width') / MM, helix=math.degrees(v('helix')),
                    bore_type=dd_value(common.find_input(inputs, 'bore_type')), bore=v('bore') / MM, tol=v('tol') / MM,
                    mount='None' if dd_value(common.find_input(inputs, 'mount')) == 'None' else 'M4',
                    mate=v('mate'), mate_teeth=int(v('mate_teeth')), pressure=math.degrees(v('pressure')),
                    shift=float(v('shift')), backlash=v('backlash') / MM)

    def changed(self, inputs, ci):
        common.find_input(inputs, 'mate_teeth').isVisible = common.find_input(inputs, 'mate').value
        none = dd_value(common.find_input(inputs, 'bore_type')) == 'None'
        for k in ('bore', 'tol'):
            common.find_input(inputs, k).isVisible = not none
        try:
            a = self._read(inputs)
            if none:
                a['bore'] = 0
            warn, info = gear.check(a)
            text = '<b>OD %.2f</b>  ·  pitch %.2f  ·  twist %.1f° per half' % (info['od'], info['pitch_d'], info['twist'])
            if a['mate']:
                text += '<br><b>Centre distance %.3f mm</b>  ·  ratio %.3f : 1' % (info['centre'], info['ratio'])
            if warn:
                text += '<br><b>Check:</b> ' + ' '.join(warn)
            self.note(inputs, text)
        except Exception as e:
            self.note(inputs, common.support.inline(self.NAME, 'checking the gear', e))

    def valid(self, inputs):
        try:
            a = self._read(inputs)
            if a['bore_type'] == 'None':
                a['bore'] = 0
            gear.check(a)
            return True
        except ValueError:
            return False

    def execute(self, inputs, preview):
        a = self._read(inputs)
        if a['bore_type'] == 'None':
            a['bore'] = 0
        warn, info = gear.check(a)
        g1 = self._make(a, a['teeth'], 1.0, 0.0, None, a['shift'], preview)
        if a['mate']:
            occ = self._make(a, a['mate_teeth'], -1.0, gear.mate_phase(a['mate_teeth']), info['centre'], 0.0, preview)
        if warn and not preview:
            common.ui().messageBox('\n'.join(warn), 'KTools Herringbone Gear')

    def _make(self, a, teeth, hand, phase_deg, offset, shift, preview=False):
        p = gear.params(a['module'], teeth, a['helix'], a['pressure'], shift, a['backlash'])
        half = a['width'] / 2.0
        tw = gear.twist(p, half) * hand
        name = 'Herringbone M%g %dT' % (a['module'], teeth)
        place = adsk.core.Matrix3D.create()
        if offset:
            place.translation = adsk.core.Vector3D.create(offset * MM, 0, 0)
        occ = common.new_component(name, place)
        comp = occ.component
        segs = gear.outline(p)
        if phase_deg:
            c, s = math.cos(math.radians(phase_deg)), math.sin(math.radians(phase_deg))
            r = lambda q: (q[0] * c - q[1] * s, q[0] * s + q[1] * c)
            segs = [('S', [r(q) for q in sg[1]], False) if sg[0] == 'S' else (sg[0],) + tuple(r(q) for q in sg[1:]) for sg in segs]
        sk = comp.sketches.add(comp.xYConstructionPlane)
        sk.name = 'Tooth outline'
        common.draw_loops(sk, [segs])
        if sk.profiles.count != 1:
            raise ValueError('The tooth outline did not close. Try a different tooth count or reset Advanced.')
        prof = sk.profiles.item(0)
        if preview:
            # Straight teeth at full width: shows size and mesh without the slow twisted sweep and mirror.
            ext = comp.features.extrudeFeatures
            ei = ext.createInput(prof, adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
            ei.setSymmetricExtent(vreal(a['width']), True)
            body = ext.add(ei).bodies.item(0)
            body.name = name
        else:
            try:
                body = self._sweep(comp, prof, half, tw)
            except Exception as exc:
                common.support.record(self.NAME, 'Twist sweep', 'Falling back to a loft through rotated sections.', str(exc))
                body = self._loft(comp, segs, half, tw)
            body.name = name
            # Mirror the half across XY: the copy has the opposite hand, which makes the herringbone.
            mf = comp.features.mirrorFeatures
            mi = mf.createInput(common.collection([body]), comp.xYConstructionPlane)
            try:
                mi.isCombine = True
                common.label(mf.add(mi), 'Second half')
            except Exception:
                mirrored = mf.add(mf.createInput(common.collection([body]), comp.xYConstructionPlane))
                cf = comp.features.combineFeatures
                ci = cf.createInput(body, common.collection([mirrored.bodies.item(0)]))
                ci.operation = adsk.fusion.FeatureOperations.JoinFeatureOperation
                cf.add(ci)
        if a['bore'] > 0:
            common.cut_loops(comp, body, [common.bore_loop(a['bore_type'], a['bore'] + a['tol'])], label='Bore')
        if a['mount'] != 'None':
            pts = [(8, -8), (8, 8), (-8, -8), (-8, 8)]
            common.cut_loops(comp, body, [[('C', q, 4.3 / 2.0)] for q in pts], label='Mounting holes')
        try:
            comp.attributes.add('KTools', 'gear', json.dumps(dict(module=a['module'], teeth=teeth, helix=a['helix'],
                                                               width=a['width'], hand=hand)))
        except Exception as exc:
            common.support.record(self.NAME, 'Gear data', 'Could not store the gear settings.', str(exc))
        common.opaque(occ)
        return occ

    def _path(self, comp, half):
        sk = comp.sketches.add(comp.xZConstructionPlane)
        sk.name = 'Sweep path'
        a = sk.modelToSketchSpace(adsk.core.Point3D.create(0, 0, 0))
        b = sk.modelToSketchSpace(adsk.core.Point3D.create(0, 0, half * MM))
        line = sk.sketchCurves.sketchLines.addByTwoPoints(a, b)
        line.isConstruction = False
        return comp.features.createPath(line)

    def _sweep(self, comp, prof, half, tw):
        sw = comp.features.sweepFeatures
        si = sw.createInput(prof, self._path(comp, half), adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
        si.orientation = adsk.fusion.SweepOrientationTypes.PerpendicularOrientationType
        si.twistAngle = adsk.core.ValueInput.createByString('%.6f deg' % tw)
        f = common.label(sw.add(si), 'Teeth')
        return f.bodies.item(0)

    def _loft(self, comp, segs, half, tw, n=4):
        lf = comp.features.loftFeatures
        li = lf.createInput(adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
        for k in range(n + 1):
            z = half * k / n
            ang = math.radians(tw * k / n)
            c, s = math.cos(ang), math.sin(ang)
            r = lambda q: (q[0] * c - q[1] * s, q[0] * s + q[1] * c)
            rs = [('S', [r(q) for q in sg[1]], False) if sg[0] == 'S' else (sg[0],) + tuple(r(q) for q in sg[1:]) for sg in segs]
            sk = comp.sketches.add(common.offset_plane(comp, z))
            sk.name = 'Section %d' % k
            common.draw_loops(sk, [rs])
            li.loftSections.add(sk.profiles.item(0))
        return common.label(lf.add(li), 'Teeth').bodies.item(0)
