"""KTools Pulley: HTD timing pulley with filleted teeth, flanges, bore, mounting holes and hub cuts."""
import json
import math
import adsk.core
import adsk.fusion
from . import belt_cmd, common, icon, pair
from .common import MM, vreal, add_dd, add_len, dd_value
from ..core import belt, drive, geom, pulley


class PulleyCommand(common.Command):
    ID, NAME, ICON = 'KToolsPulley', 'Pulley', 'pulley'
    DELAY = 0.35
    EDITABLE = True
    TIP = 'Create an HTD timing pulley, or two pulleys and their belt from a centre distance and a ratio.'
    MORE_ICONS = {'KToolsPulleyBelt': ('Pulley belt', 'belt')}

    def build(self, command, inputs):
        pair.add_by(inputs)
        pair.add_fields(inputs, 120)
        inputs.addIntegerSpinnerCommandInput('teeth', 'Teeth', 9, 300, 1, 22)
        add_dd(inputs, 'profile', 'Belt type', list(pulley.PROFILES), 'HTD 5mm')
        add_len(inputs, 'length', 'Tooth width', 10)
        add_len(inputs, 'belt_w', 'Belt width', 9)
        add_dd(inputs, 'bore_type', 'Bore', ['Round', 'Hex'], 'Round', icons='bore')
        add_len(inputs, 'bore', 'Bore size', 12)
        common.add_bool(inputs, 'belt', 'Add the belt', True)

        g = common.group(inputs, 'g_more', 'More options', expanded=False)
        pair.add_second_bore(g, 'pulley')
        common.add_bool(g, 'flanges', 'Add flanges', True)
        add_len(g, 'flange_offset', 'Lip above teeth', 0.5)
        add_len(g, 'slant_length', 'Slope height', 1.0)
        common.add_angle(g, 'slant_slope', 'Slope angle', 55)
        add_len(g, 'flat_length', 'Flat thickness', 0.5)
        add_dd(g, 'mount', 'Mounting holes', ['Simple', 'Counterbore', 'Countersink', 'None'], 'Simple', icons='mounting-holes')
        common.add_bool(g, 'hub_recess', 'Hub recess (32 x 8 mm)', False)
        common.add_bool(g, 'hub_pilot', 'Hub pilot (14 x 2.5 mm)', True)
        add_len(g, 'tol', 'Fit allowance', 0.2)

        common.add_footer(inputs, '', 3, auto=False)
        self.changed(inputs, None)

    def _read(self, inputs):
        v = lambda i: common.find_input(inputs, i).value
        length = v('belt_w') / MM + 1.0 if pair.by_distance(inputs) else v('length') / MM
        return dict(profile=dd_value(common.find_input(inputs, 'profile')), teeth=int(v('teeth')), length=length,
                    flanges=v('flanges'), fo=v('flange_offset') / MM, sl=v('slant_length') / MM,
                    slope=math.degrees(v('slant_slope')), fl=v('flat_length') / MM,
                    bore_type=dd_value(common.find_input(inputs, 'bore_type')), bore=v('bore') / MM,
                    mount=dd_value(common.find_input(inputs, 'mount')), recess=v('hub_recess'), pilot=v('hub_pilot'), tol=v('tol') / MM)

    def _plan(self, inputs):
        """(settings of each pulley, warnings, info, option or None, options)."""
        a = self._read(inputs)
        if not pair.by_distance(inputs):
            warn, info = pulley.validate(a)
            return [a], warn, info, None, None
        if common.find_input(inputs, 'belt_w').value <= 0:
            raise ValueError('Enter a belt width greater than zero.')
        second = pair.second_bore(inputs, a)
        two = lambda o: [dict(a, teeth=o['t1']), dict({**a, **second}, teeth=o['t2'])]

        def ok(o, clean=True):
            try:
                return not any([pulley.validate(q)[0] for q in two(o)]) or not clean
            except pulley.PulleyError:
                return False
        c, ratio, _ = pair.wanted(inputs, self.part)
        try:
            options = drive.belts(a['profile'], c, ratio, ok)
        except drive.DriveError:            # nothing without a warning: offer what can be made
            options = drive.belts(a['profile'], c, ratio, lambda o: ok(o, False))
        o = pair.choose(inputs, options, belt_cmd.match)
        pulleys, warn = two(o), []
        for q in pulleys:
            warn += [w for w in pulley.validate(q)[0] if w not in warn]
        return pulleys, warn, None, o, options

    def changed(self, inputs, changed_input):
        try:
            on = pair.show(self, inputs)
            pair.visible(inputs, not on, 'teeth', 'length')
            pair.visible(inputs, on, 'belt_w', 'bore2_type')
            pair.visible(inputs, on and not self.part, 'belt')
            pair.visible(inputs, on and dd_value(common.find_input(inputs, 'bore2_type')) != pair.BORES[0], 'bore2')
            pair.visible(inputs, common.find_input(inputs, 'flanges').value, 'flange_offset', 'slant_length', 'slant_slope', 'flat_length')
            _, warn, info, o, options = self._plan(inputs)
            if on:
                pair.fill_matches(inputs, options, belt_cmd.match)
                text = belt_cmd.summary(inputs, self.part, o)
            else:
                text = '<b>OD %.2f</b>  ·  pitch %.2f  ·  root %.2f mm' % (info['od'], info['pitch_d'], info['root_d'])
            if warn:
                text += '<br><b>Check:</b> ' + ' '.join(warn)
            self.note(inputs, text + pair.missing(self, 'pulley'))
        except Exception as e:
            self.note(inputs, common.support.inline(self.NAME, 'checking the pulley', e))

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
        pulleys, notes, _, o, _ = self._plan(inputs)
        notes = list(notes)
        saved = icon.settings(inputs)
        roles, c, stays, r, turn = [0], None, False, None, 0.0
        if o:
            c, _, stays = pair.wanted(inputs, self.part)
            if not stays:
                c = o['c']               # the distance this belt really fits
            roles = [0, 1] + (['belt'] if common.find_input(inputs, 'belt').value else [])
            r = belt.build(pulleys[0]['profile'], belt.layout('2 Pulleys', False, c, o['t1'], o['t2']), o['teeth'], not preview)
            turn = math.degrees(belt.mesh_turn(r, 1, o['t2'], math.pi / 2))      # so the second pulley meshes too

        def make(role, part, place, parent, extra):
            if role == 'belt':
                self._belt(r, pulleys[0], saved, preview, part, place, parent, extra)
            else:
                self._make(pulleys[role], turn if role else 0.0, saved, preview, part, place, parent, extra, notes)
        notes += pair.run(self, inputs, roles, make, preview, c, stays)
        if notes and not preview:
            common.ui().messageBox('\n'.join(dict.fromkeys(notes)), 'KTools Pulley')

    def _belt(self, r, a, saved, preview, part, place, parent, extra):
        name = '%s belt %dT' % (a['profile'], r['teeth_count'])
        comp = part.comp if part else common.new_component(name, place, parent).component
        steps = icon.Steps(comp, part)
        belt_cmd.band(steps, r, a['length'] - 1.0)
        if not preview:
            steps.finish(self, name, saved, extra, 'KToolsPulleyBelt')
        icon.rename(comp, part, name)

    def _make(self, a, turn, saved, preview, part, place, parent, extra, notes):
        """One pulley, its teeth turned by `turn` degrees."""
        segs, info = pulley.outline(a['profile'], a['teeth'])
        if turn:
            segs = geom.transform_segs(segs, geom.turn(turn))
        name = 'HTD-%s-%dT-Pulley' % (a['profile'].split()[1], a['teeth'])
        comp = part.comp if part else common.new_component(name, place, parent).component
        op = adsk.fusion.FeatureOperations
        steps = icon.Steps(comp, part)
        steps.extrude('Teeth', lambda: steps.sketch(comp.xYConstructionPlane, [segs], 'tooth outline', 1),
                      op.NewBodyFeatureOperation, lambda f: f.setSymmetricExtent(vreal(a['length']), True))
        half = a['length'] / 2.0
        top = half

        if a['flanges']:
            r0, r1 = pulley.flange_radii(info['od'], a['fo'], a['sl'], a['slope'])
            top = half + a['sl'] + a['fl']

            def flanges():
                sk = comp.sketches.add(comp.xZConstructionPlane)
                loops = []
                for sg in (1.0, -1.0):
                    pts = [(0, sg * half), (r0, sg * half), (r1, sg * (half + a['sl'])), (r1, sg * top), (0, sg * top)]
                    sp = []
                    for r, z in pts:
                        q = sk.modelToSketchSpace(adsk.core.Point3D.create(r * MM, 0, z * MM))
                        sp.append((q.x / MM, q.y / MM))
                    loops.append([('L', sp[i], sp[(i + 1) % len(sp)]) for i in range(len(sp))])
                common.draw_loops(sk, loops)
                return sk

            def revolve(prof):
                rv = comp.features.revolveFeatures
                ri = rv.createInput(prof, comp.zConstructionAxis, op.JoinFeatureOperation)
                ri.setAngleExtent(False, adsk.core.ValueInput.createByString('360 deg'))
                return rv, ri
            steps.shape('Flanges', flanges, revolve)

        through = 2 * top          # past both ends
        steps.cut('Bore', [common.bore_loop(a['bore_type'], a['bore'] + a['tol'])], through=through)
        if a['mount'] != 'None':
            pts = [(8, -8), (8, 8), (-8, -8), (-8, 8)]
            holes = lambda d: [[('C', p, d / 2.0)] for p in pts]
            steps.cut('Mounting holes', holes(4.3), through=through)
            try:
                if a['mount'] == 'Counterbore':
                    steps.cut('Counterbores', holes(8.25), z=top - 4.0, depth=4.0)
                elif a['mount'] == 'Countersink':
                    d = (8.96 - 4.3) / 2.0
                    steps.cut('Countersinks', holes(4.3), z=top - d, depth=d, taper=45)
            except Exception as exc:
                if part:                 # an edit that half works is undone, not kept
                    raise
                common.support.record(self.NAME, 'Mounting holes', 'Only simple holes were made.', str(exc))
                notes.append('The %s could not be added; the holes are plain.' % a['mount'].lower())
        if a['recess']:
            steps.cut('Hub recess', [[('C', (0, 0), (32 + a['tol']) / 2.0)]], z=-top, depth=8.0)
        if a['pilot']:
            steps.cut('Hub pilot', [[('C', (0, 0), (14 + a['tol']) / 2.0)]], z=-top, depth=2.5)
        if not preview:
            steps.finish(self, name, saved, extra)
        icon.rename(comp, part, name)
        try:
            comp.attributes.add('KTools', 'pulley', json.dumps(dict(profile=a['profile'], teeth=a['teeth'], length=a['length'], turn=turn)))
        except Exception as exc:
            notes.append('The pulley was created, but its tooth count could not be saved. Enter the count manually in Belt.')
            common.support.record(self.NAME,'Pulley data',notes[-1],str(exc))
