"""KTools Belt: timing belt around pulleys and idlers, one solid body, with a length check."""
import json
import math
import adsk.core
import adsk.fusion
from . import common, icon, pair
from .common import MM, vreal, add_dd, add_len, dd_value
from ..core import belt, drive

STAYS = '<br>The belt stays centred where it is. Move it if the spacing changes.'
EXTRA = {'idler1': ('2 Pulleys 1 Idler', '2 Pulleys 2 Idlers', '3 Pulleys 1 Idler', '3 Pulleys 2 Idlers'),
         'idler2': ('2 Pulleys 2 Idlers', '3 Pulleys 2 Idlers'),
         'pulley3': ('3 Pulleys', '3 Pulleys 1 Idler', '3 Pulleys 2 Idlers')}


def match(o):
    return '%dT : %dT, %dT belt' % (o['t1'], o['t2'], o['teeth'])


def summary(inputs, part, o):
    """Info lines for a belt found from a distance and ratio: how close it gets is always shown."""
    c, ratio, stays = pair.wanted(inputs, part)
    text, near = drive.closeness(c, o, stays)
    return '<b>%s</b><br>%s%s<br>%s' % (match(o), '' if near else '<b>Check:</b> ', text, drive.ratio_text(ratio, o['ratio']))


def band(steps, r, width):
    """The belt body of a belt.build() result."""
    op, xy = adsk.fusion.FeatureOperations, steps.comp.xYConstructionPlane
    full = lambda f: f.setSymmetricExtent(vreal(width), True)

    def ring(sk):
        rings = [p for p in sk.profiles if p.profileLoops.count == 2]
        if len(rings) > 1:
            raise ValueError('The band formed multiple rings. Check for crossed spans or overlapping wheels.')
        if not rings:
            raise ValueError('The belt band did not form a closed ring. Check the wheel positions.')
        return rings[0]
    steps.extrude('Band', lambda: steps.sketch(xy, [r['back'], r['land']], 'band'), op.NewBodyFeatureOperation, full, pick=ring)
    if r['teeth']:
        steps.extrude('Teeth', lambda: steps.sketch(xy, r['teeth'], 'belt teeth'), op.JoinFeatureOperation, full, join=True)


class BeltCommand(common.Command):
    ID, NAME, ICON = 'KToolsBelt', 'Belt', 'belt'
    DELAY = 0.35
    EDITABLE = True
    TIP = 'Create a timing belt around pulleys and idlers, or from a centre distance and a ratio.'

    def build(self, command, inputs):
        pair.add_by(inputs)
        pair.add_fields(inputs, 120)
        sel = inputs.addSelectionInput('pick', 'Place on', 'Optional: two KTools pulleys, or a KTools centre distance line')
        sel.addSelectionFilter('Occurrences')
        sel.addSelectionFilter('SketchLines')
        sel.setSelectionLimits(0, 2)
        inputs.addIntegerSpinnerCommandInput('p1', 'Pulley 1 teeth', 6, 400, 1, 16)
        inputs.addIntegerSpinnerCommandInput('p2', 'Pulley 2 teeth', 6, 400, 1, 16)
        add_len(inputs, 'c2c', 'Centre distance', 220)
        inputs.addIntegerSpinnerCommandInput('belt_teeth', 'Belt teeth', 10, 2000, 1, 104)
        add_dd(inputs, 'profile', 'Belt type', list(belt.PROFILES), 'HTD 5mm')
        add_len(inputs, 'width', 'Belt width', 9)

        g = common.group(inputs, 'g_more', 'More options', expanded=False)
        add_dd(g, 'set_by', 'Set spacing by', ['Centre distance', 'Stock belt'], 'Centre distance')
        add_dd(g, 'config', 'Layout', belt.LAYOUTS, '2 Pulleys', icons='layout')
        common.add_bool(g, 'teeth_on', 'Model the teeth', True)

        g = inputs.addGroupCommandInput('g_p3', 'Pulley 3 (from pulley 1)')
        g.children.addIntegerSpinnerCommandInput('p3', 'Teeth', 6, 400, 1, 16)
        add_len(g.children, 'p3_x', 'X', 108)
        add_len(g.children, 'p3_y', 'Y', 20)
        g.children.addBoolValueInput('both', 'Wrap both runs', True, '', False)
        g = inputs.addGroupCommandInput('g_i1', 'Idler 1 (from pulley 1)')
        add_len(g.children, 'i1_d', 'Diameter', 8)
        add_len(g.children, 'i1_x', 'X', 30)
        add_len(g.children, 'i1_y', 'Y', 3)
        g = inputs.addGroupCommandInput('g_i2', 'Idler 2 (from pulley 1)')
        add_len(g.children, 'i2_d', 'Diameter', 8)
        add_len(g.children, 'i2_x', 'X', 186)
        add_len(g.children, 'i2_y', 'Y', 3)

        common.add_footer(inputs, '', 3)
        self.changed(inputs, None)

    def _fit(self, inputs):
        return dd_value(common.find_input(inputs, 'set_by')) == 'Stock belt'

    def _ccline(self, inputs):
        """A selected KTools centre-distance line -> its data dict and the line, or None."""
        sel = common.find_input(inputs, 'pick')
        for i in range(sel.selectionCount):
            line = adsk.fusion.SketchLine.cast(sel.selection(i).entity)
            if line:
                at = line.attributes.itemByName('KTools', 'ccdata')
                if not at:
                    raise ValueError('This line is not a KTools centre distance. Pick one made with Centre Distance, or clear the selection.')
                if sel.selectionCount != 1:
                    raise ValueError('Pick either one centre distance line or two pulleys.')
                return json.loads(at.value), line
        return None

    def _picked(self, inputs):
        """Two picked pulley occurrences -> (occ1, occ2, teeth1, teeth2, c2c in mm), or None."""
        sel = common.find_input(inputs, 'pick')
        if pair.by_distance(inputs):
            return None
        cc = self._ccline(inputs)
        if cc:
            data, line = cc
            if data['kind'] not in belt.PROFILES:
                raise ValueError('That centre distance is for %s, not a belt.' % data['kind'])
            if data['kind'] != dd_value(common.find_input(inputs, 'profile')):
                raise ValueError('The line is for %s. Select that belt type.' % data['kind'])
            a = line.startSketchPoint.worldGeometry
            b = line.endSketchPoint.worldGeometry
            return line, None, data['t1'], data['t2'], a.distanceTo(b) / MM
        if sel.selectionCount == 1:
            raise ValueError('Pick the second pulley, or clear the first selection to enter the distance yourself.')
        if sel.selectionCount != 2:
            return None
        o = [adsk.fusion.Occurrence.cast(sel.selection(i).entity) for i in range(2)]
        if not all(o):
            raise ValueError('Select two pulley components.')
        t = []
        for oc in o:
            at = oc.component.attributes.itemByName('KTools', 'pulley')
            if not at:
                raise ValueError('This component has no KTools pulley data. Clear both selections and enter the tooth counts and distance.')
            meta = json.loads(at.value)
            if meta['profile'] != dd_value(common.find_input(inputs,'profile')):
                raise ValueError('The belt and pulley tooth types differ. Select '+meta['profile']+' or pick matching pulleys.')
            t.append(meta['teeth'])
        m1, m2 = o[0].transform2, o[1].transform2
        a, b = m1.translation, m2.translation
        (_, _, _, z) = m1.getAsCoordinateSystem()
        d = adsk.core.Vector3D.create(b.x - a.x, b.y - a.y, b.z - a.z)
        along = d.dotProduct(z)
        z2 = m2.getAsCoordinateSystem()[-1]
        if abs(z.dotProduct(z2)) < 0.99999 or abs(along) > .01:
            raise ValueError('The pulleys are tilted or at different heights. Align their axes and center planes first.')
        flat = math.sqrt(max(d.length ** 2 - along ** 2, 0.0))
        return o[0], o[1], t[0], t[1], flat / MM

    @staticmethod
    def _axes(picked):
        """(first centre, x, y, z) of the belt on the picked pulleys or centre distance line, in model space."""
        if picked[1] is None:
            line = picked[0]
            pa, pb = line.startSketchPoint.worldGeometry, line.endSketchPoint.worldGeometry
            a = adsk.core.Vector3D.create(pa.x, pa.y, pa.z)
            b = adsk.core.Vector3D.create(pb.x, pb.y, pb.z)
            (_, _, _, z) = line.parentSketch.transform.getAsCoordinateSystem()
        else:
            m1 = picked[0].transform2
            a, b = m1.translation, picked[1].transform2.translation
            (_, _, _, z) = m1.getAsCoordinateSystem()
        d = adsk.core.Vector3D.create(b.x - a.x, b.y - a.y, b.z - a.z)
        along = d.dotProduct(z)
        x = adsk.core.Vector3D.create(d.x - z.x * along, d.y - z.y * along, d.z - z.z * along)
        x.normalize()
        return a, x, z.crossProduct(x), z

    def _solve(self, inputs, report_only=False, preview=False):
        v = lambda i: common.find_input(inputs, i).value
        prof = dd_value(common.find_input(inputs, 'profile'))
        cfg = dd_value(common.find_input(inputs, 'config'))
        p1, p2 = int(v('p1')), int(v('p2'))
        c2c = v('c2c') / MM
        if v('width') <= 0:
            raise ValueError('Enter a belt width greater than zero.')
        if pair.by_distance(inputs):
            c, ratio, stays = pair.wanted(inputs, self.part)
            options = drive.belts(prof, c, ratio)
            o = pair.choose(inputs, options, match)
            c2c = c if stays else o['c']
            r = belt.build(prof, belt.layout('2 Pulleys', False, c2c, o['t1'], o['t2']), o['teeth'],
                           v('teeth_on') and not report_only and not preview)
            r.update(turn=0.0, grooves=None, p=(o['t1'], o['t2']), warnings=[], options=options, option=o, stays=stays)
            return r, c2c, prof, None
        picked = self._picked(inputs)
        if picked and (cfg!='2 Pulleys' or self._fit(inputs)):
            raise ValueError('For picked pulleys, choose 2 Pulleys and turn off fitting. Their actual spacing sets the belt length.')
        if picked:
            p1, p2, c2c = picked[2] or p1, picked[3] or p2, picked[4]
        i1 = (v('i1_d') / MM, v('i1_x') / MM, v('i1_y') / MM)
        i2 = (v('i2_d') / MM, v('i2_x') / MM, v('i2_y') / MM)
        p3 = (int(v('p3')), v('p3_x') / MM, v('p3_y') / MM)
        make = lambda c: belt.layout(cfg, v('both'), c, p1, p2, p3, i1, i2)
        teeth = None
        if self._fit(inputs) and not picked:
            teeth = int(v('belt_teeth'))
            pitch = belt.PROFILES[prof]['pitch']
            c2c = belt.fit_c2c(prof, make, teeth, (p1 + p2) * pitch / 6.283 + 1.0, teeth * pitch)
        grooves = [math.pi / 2] * 2          # a KTools pulley has a groove on its own +Y
        if picked and picked[1]:             # real pulleys can be turned: follow where that groove points now
            _, x, y, _ = self._axes(picked)
            up = [o.transform2.getAsCoordinateSystem()[2] for o in picked[:2]]
            grooves = [math.atan2(u.dotProduct(y), u.dotProduct(x)) + math.radians(
                json.loads(o.component.attributes.itemByName('KTools', 'pulley').value).get('turn', 0.0)) for u, o in zip(up, picked)]
        turned = bool(picked and picked[1])
        if self.part and 'grooves' in self.part.extra:     # made on real pulleys: keep meshing with them
            grooves, turned = self.part.extra['grooves'], True
        r = belt.build(prof, make(c2c), teeth, v('teeth_on') and not report_only and not preview, grooves[0])
        r['turn'] = math.degrees(belt.mesh_turn(r, 1, p2, grooves[1])) if turned else 0.0
        r['grooves'], r['p'] = (grooves if turned else None), (p1, p2)
        return r, c2c, prof, picked

    def changed(self, inputs, changed_input):
        try:
            on = pair.show(self, inputs)
            cfg = None if on else dd_value(common.find_input(inputs, 'config'))
            for g, name in (('g_i1', 'idler1'), ('g_i2', 'idler2'), ('g_p3', 'pulley3')):
                common.find_input(inputs, g).isVisible = cfg in EXTRA[name]
            fit = self._fit(inputs)
            pair.visible(inputs, not on, 'p1', 'p2', 'set_by', 'config')
            pair.visible(inputs, not on and fit, 'belt_teeth')
            pair.visible(inputs, not on and not fit, 'c2c')
            pair.visible(inputs, not on and not self.part, 'pick')          # an edited belt stays where it is
            r, c2c, prof, _ = self._solve(inputs, True)
            if on:
                pair.fill_matches(inputs, r['options'], match)
                self.note(inputs, summary(inputs, self.part, r['option']) + (STAYS if self.part else ''))
                return
            text = '<b>%d T belt</b>  ·  pitch length %.2f mm (%.2f T)  ·  C %.3f mm' % (
                r['teeth_count'], r['length'], r['exact_teeth'], c2c)
            if r['warnings']:
                text += '<br><b>Check:</b> ' + ' '.join(r['warnings'])
            if abs(r['turn']) >= 0.1:
                text += '<br>The belt meshes with pulley 1. Turn pulley 2 by %.1f° %s (seen from the +Z side of pulley 1) to mesh it too.' % (
                    abs(r['turn']), 'anticlockwise' if r['turn'] > 0 else 'clockwise')
            if self.part:
                text += STAYS
            self.note(inputs, text)
        except Exception as e:
            self.note(inputs, common.support.inline(self.NAME,'checking the layout',e))

    def reopen(self, inputs):
        super().reopen(inputs)
        pair.reopen(self, inputs)

    def valid(self, inputs):
        try:
            self._solve(inputs, True)
            return True
        except ValueError:
            return False

    def execute(self, inputs, preview):
        r, c2c, prof, picked = self._solve(inputs, preview=preview)
        width = common.find_input(inputs, 'width').value / MM
        name = '%s belt %dT' % (prof, r['teeth_count'])
        part = None if preview else self.part
        place = parent = None
        if self.part:
            if not part:
                place, parent = self.part.stand_in()
        elif picked:
            try:
                a, x, y, z = self._axes(picked)
                h = c2c * MM / 2.0
                place, parent = pair.frame(adsk.core.Point3D.create(a.x + x.x * h, a.y + x.y * h, a.z + x.z * h), x, y, z)
            except Exception as exc:
                raise ValueError('The belt could not be placed on the selection. Check the alignment or clear the selection.') from exc
        elif pair.holes(inputs):
            first, parent = pair.start(inputs)
            place = pair.spread(first, None, c2c)['belt']
        comp = part.comp if part else common.new_component(name, place, parent).component
        steps = icon.Steps(comp, part)
        band(steps, r, width)
        if not preview:
            saved = icon.settings(inputs)
            if picked:       # the dialog that reopens has no picks, so keep what they gave
                saved.update(p1=r['p'][0], p2=r['p'][1], c2c=[c2c * MM, '%.6f mm' % c2c], set_by='Centre distance')
            steps.finish(self, name, saved, dict(grooves=r['grooves']) if r['grooves'] else dict(fixed=c2c) if r.get('stays') else {})
        icon.rename(comp, part, name)
        if r['warnings'] and not preview:
            common.ui().messageBox('\n'.join(r['warnings']), 'KTools Belt')
