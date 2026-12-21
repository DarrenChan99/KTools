"""KTools Pulley: HTD timing pulley with filleted teeth, flanges, bore, mounting holes and hub cuts."""
import json
import math
import adsk.core
import adsk.fusion
from . import common
from .common import MM, vreal, add_dd, add_len, dd_value
from ..core import pulley


class PulleyCommand(common.Command):
    ID, NAME, ICON = 'KToolsPulley', 'Pulley', 'pulley'
    DELAY = 0.35
    TIP = 'Create an HTD timing pulley with clean filleted teeth.'

    def build(self, command, inputs):
        tip = common.tip
        tip(add_dd(inputs, 'profile', 'Belt profile', list(pulley.PROFILES), 'HTD 5mm'), 'Tooth shape. Must match the belt.')
        tip(inputs.addIntegerSpinnerCommandInput('teeth', 'Teeth', 9, 300, 1, 22), 'Number of teeth. The result line shows the diameters.')
        tip(add_len(inputs, 'length', 'Tooth width', 10), 'Width of the toothed section: belt width plus about 1 mm.')

        g = common.group(inputs, 'g_bore', 'Bore')
        add_dd(g, 'bore_type', 'Shape', ['Round', 'Hex'], 'Round', icons='bore')
        tip(add_len(g, 'bore', 'Size', 12), 'Diameter, or across flats for hex.')
        tip(add_len(g, 'tol', 'Fit allowance', 0.2), 'Added to the bore and hub cuts. About 0.2 mm for prints, 0 to 0.05 mm for machined parts.')

        g = common.group(inputs, 'g_flange', 'Flanges', expanded=False)
        common.add_bool(g, 'flanges', 'Add flanges', True)
        tip(add_len(g, 'flange_offset', 'Lip above teeth', 0.5), 'How far the flange rises above the tooth tips before the slope.')
        add_len(g, 'slant_length', 'Slope height', 1.0)
        common.add_angle(g, 'slant_slope', 'Slope angle', 55)
        add_len(g, 'flat_length', 'Flat thickness', 0.5)

        g = common.group(inputs, 'g_mount', 'Hub and mounting', expanded=False)
        tip(add_dd(g, 'mount', 'Mounting holes', ['Simple', 'Counterbore', 'Countersink', 'None'], 'Simple', icons='mounting-holes'), 'Four M4 holes on the goBILDA 16 mm square pattern.')
        common.add_bool(g, 'hub_recess', 'Hub recess (32 x 8 mm)', False)
        common.add_bool(g, 'hub_pilot', 'Hub pilot (14 x 2.5 mm)', True)

        common.add_footer(inputs, '', 3)
        self.changed(inputs, None)

    def _read(self, inputs):
        v = lambda i: common.find_input(inputs, i).value
        return dict(profile=dd_value(common.find_input(inputs, 'profile')), teeth=int(v('teeth')), length=v('length') / MM,
                    flanges=v('flanges'), fo=v('flange_offset') / MM, sl=v('slant_length') / MM,
                    slope=math.degrees(v('slant_slope')), fl=v('flat_length') / MM,
                    bore_type=dd_value(common.find_input(inputs, 'bore_type')), bore=v('bore') / MM,
                    mount=dd_value(common.find_input(inputs, 'mount')), recess=v('hub_recess'), pilot=v('hub_pilot'), tol=v('tol') / MM)

    def changed(self, inputs, changed_input):
        on = common.find_input(inputs, 'flanges').value
        for k in ('flange_offset', 'slant_length', 'slant_slope', 'flat_length'):
            common.find_input(inputs, k).isVisible = on
        try:
            a = self._read(inputs)
            warn, info = pulley.validate(a)
            text = '<b>OD %.2f</b>  ·  pitch %.2f  ·  root %.2f mm' % (info['od'], info['pitch_d'], info['root_d'])
            if warn:
                text += '<br><b>Check:</b> ' + ' '.join(warn)
            self.note(inputs, text)
        except Exception as e:
            self.note(inputs, common.support.inline(self.NAME, 'checking the pulley', e))

    def valid(self, inputs):
        try:
            pulley.validate(self._read(inputs))
            return True
        except ValueError:
            return False

    def execute(self, inputs, preview):
        a = self._read(inputs)
        warnings, _ = pulley.validate(a)
        segs, info = pulley.outline(a['profile'], a['teeth'])
        name = 'HTD-%s-%dT-Pulley' % (a['profile'].split()[1], a['teeth'])
        occ = common.new_component(name)
        comp = occ.component
        ext = comp.features.extrudeFeatures
        op = adsk.fusion.FeatureOperations

        sk = comp.sketches.add(comp.xYConstructionPlane)
        sk.name = 'Teeth'
        common.draw_loops(sk, [segs])
        if sk.profiles.count != 1:
            raise ValueError('The tooth outline did not close. Please report this tooth count and profile.')
        prof = max((sk.profiles.item(i) for i in range(sk.profiles.count)), key=lambda p: p.areaProperties().area)
        ei = ext.createInput(prof, op.NewBodyFeatureOperation)
        ei.setSymmetricExtent(vreal(a['length']), True)
        body = ext.add(ei).bodies.item(0)
        body.name = name
        half = a['length'] / 2.0
        top = half

        if a['flanges']:
            r0, r1 = pulley.flange_radii(info['od'], a['fo'], a['sl'], a['slope'])
            top = half + a['sl'] + a['fl']
            sk2 = comp.sketches.add(comp.xZConstructionPlane)
            sk2.name = 'Flanges'
            loops = []
            for sg in (1.0, -1.0):
                pts = [(0, sg * half), (r0, sg * half), (r1, sg * (half + a['sl'])), (r1, sg * top), (0, sg * top)]
                sp = []
                for r, z in pts:
                    q = sk2.modelToSketchSpace(adsk.core.Point3D.create(r * MM, 0, z * MM))
                    sp.append((q.x / MM, q.y / MM))
                loops.append([('L', sp[i], sp[(i + 1) % len(sp)]) for i in range(len(sp))])
            common.draw_loops(sk2, loops)
            ri = comp.features.revolveFeatures.createInput(common.all_profiles(sk2), comp.zConstructionAxis, op.JoinFeatureOperation)
            ri.setAngleExtent(False, adsk.core.ValueInput.createByString('360 deg'))
            comp.features.revolveFeatures.add(ri)

        notes = list(warnings)

        def cut(loops, z=None, depth=None, label='Cut', taper=None):
            """Cut closed loops drawn on a plane at height z. depth None = through everything, both ways."""
            if z is None:
                plane = comp.xYConstructionPlane
            else:
                pi = comp.constructionPlanes.createInput()
                pi.setByOffset(comp.xYConstructionPlane, vreal(z))
                plane = comp.constructionPlanes.add(pi)
                plane.isLightBulbOn = False
            s = comp.sketches.add(plane)
            s.name = label
            common.draw_loops(s, loops)
            if s.profiles.count != len(loops):
                raise ValueError('The '+label.lower()+' sketch did not close. Check the dimensions.')
            ci = ext.createInput(common.all_profiles(s), op.CutFeatureOperation)
            if depth is None:
                ci.setTwoSidesExtent(adsk.fusion.ThroughAllExtentDefinition.create(),
                                     adsk.fusion.ThroughAllExtentDefinition.create())
            else:
                extent = adsk.fusion.DistanceExtentDefinition.create(vreal(depth))
                angle = adsk.core.ValueInput.createByString('%g deg' % (taper or 0))
                ci.setOneSideExtent(extent, adsk.fusion.ExtentDirections.PositiveExtentDirection, angle)
            ci.participantBodies = [body]
            ext.add(ci)

        b = a['bore'] + a['tol']
        if a['bore_type'] == 'Hex':
            R = b / math.sqrt(3.0)
            hx = [(R * math.cos(math.radians(60 * k)), R * math.sin(math.radians(60 * k))) for k in range(6)]
            cut([[('L', hx[k], hx[(k + 1) % 6]) for k in range(6)]], label='Hex bore')
        else:
            cut([[('C', (0, 0), b / 2.0)]], label='Round bore')
        if a['mount'] != 'None':
            pts = [(8, -8), (8, 8), (-8, -8), (-8, 8)]
            cut([[('C', p, 4.3 / 2.0)] for p in pts], label='Mounting holes')
            try:
                if a['mount'] == 'Counterbore':
                    cut([[('C', p, 8.25 / 2.0)] for p in pts], z=top - 4.0, depth=4.0, label='Counterbores')
                elif a['mount'] == 'Countersink':
                    d = (8.96 - 4.3) / 2.0
                    cut([[('C', p, 4.3 / 2.0)] for p in pts], z=top - d, depth=d, label='Countersinks', taper=45)
            except Exception as exc:
                common.support.record(self.NAME, 'Mounting holes', 'Only simple holes were made.', str(exc))
                notes.append('The %s could not be added; the holes are plain.' % a['mount'].lower())
        if a['recess']:
            cut([[('C', (0, 0), (32 + a['tol']) / 2.0)]], z=-top, depth=8.0, label='Hub recess')
        if a['pilot']:
            cut([[('C', (0, 0), (14 + a['tol']) / 2.0)]], z=-top, depth=2.5, label='Hub pilot')
        try:
            comp.attributes.add('KTools', 'pulley', json.dumps(dict(profile=a['profile'], teeth=a['teeth'], length=a['length'])))
        except Exception as exc:
            notes.append('The pulley was created, but its tooth count could not be saved. Enter the count manually in Belt.')
            common.support.record(self.NAME,'Pulley data',notes[-1],str(exc))
        if notes and not preview:
            common.ui().messageBox('\n'.join(notes), 'KTools Pulley')
