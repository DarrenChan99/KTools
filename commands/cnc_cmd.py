"""KTools CNC Plate: aluminum plates to a checked Manufacture job and one cut file per bit (design/cnc-plate-spec.md).

This is the dialog: it reads the picked plates and arranges them. commands/cnc_job.py makes the job, core/cnc.py has the rules.
"""
import json
import os
import re
import adsk.core
import adsk.fusion
from . import cnc_job, common
from .common import MM, add_dd, dd_value
from ..core import cnc, fits

TABS = ('4', '6', '8', '10')


def _saved():
    return os.path.join(fits.user_dir(), 'cnc.json')


class CncCommand(common.Command):
    ID, NAME, ICON = 'KToolsCnc', 'CNC Plate', 'cnc'
    TIP = 'Arrange aluminum plates on a sheet, make the toolpaths and save the cut files.'

    def __init__(self):
        self.panel = cnc_job.JobPanel()

    def undefine(self):
        self.panel.shutdown()                    # KTools is stopping or starting over
        super().undefine()

    def build(self, command, inputs):
        self.c = cnc.load(_saved())
        self.read, self.rows, self.layouts, self.kinds = {}, {}, {}, {}
        sel = inputs.addSelectionInput('plates', 'Plates', 'Pick flat aluminum plates')
        sel.addSelectionFilter('SolidBodies')
        sel.setSelectionLimits(1, 0)
        self.copies = common.group(inputs, 'copies', 'Copies')
        inputs.itemById('copies').isVisible = False
        for id_, name, mm in (('sheet_w', 'Sheet width', self.c['sheet'][0]), ('sheet_h', 'Sheet length', self.c['sheet'][1]), ('border', 'Clamp border', self.c['border'])):
            inputs.addValueInput(id_, name, 'in', common.vreal(mm))
        inputs.addStringValueInput('job', 'Job name', self._job_name())
        more = common.group(inputs, 'g_tabs', 'Tabs and openings', False)
        add_dd(more, 'tabs', 'Tabs per plate', TABS, str(self.c['tabs']) if str(self.c['tabs']) in TABS else '6')
        common.add_len(more, 'large', 'Tabs in openings from', self.c['large_opening'])
        inputs.addTextBoxCommandInput('info', '', '', 5, True)
        self.changed(inputs, None)

    @staticmethod
    def _job_name():
        try:
            return cnc.clean_name(re.sub(r' v\d+$', '', common.app().activeDocument.name))
        except Exception:
            return 'plates'

    # ---- picked plates ----

    def _picked(self, inputs):
        """{key: [body, how many picked]}: copies of one part in an assembly are one row."""
        sel, out = common.find_input(inputs, 'plates'), {}
        for i in range(sel.selectionCount):
            body = sel.selection(i).entity
            key = (getattr(body, 'nativeObject', None) or body).entityToken
            out.setdefault(key, [body, 0])[1] += 1
        return out

    def _plate(self, key, body):
        """The plate as core.cnc wants it, read once while the dialog is open. A string says what is wrong with it."""
        if key not in self.read:
            comp = body.parentComponent
            name = comp.name if comp.bRepBodies.count == 1 and comp != common.design().rootComponent else body.name
            name = re.sub(r' v\d+$', '', name)
            try:
                copy = adsk.fusion.TemporaryBRepManager.get().copy(body)
                self.read[key] = dict(cnc_job.read_plate(copy, self.c), name=name, copy=copy)
            except ValueError as err:
                self.read[key] = '%s: %s.' % (name, err)
        return self.read[key]

    def _rows(self, picked):
        """One copies field per plate. Fields stay while the dialog is open and hide when their plate is not picked."""
        for key, (_, n) in picked.items():
            plate = self.read[key]
            if key not in self.rows:
                name = plate['name'] if isinstance(plate, dict) else plate.split(':')[0]
                self.rows[key] = [common.add_spin(self.copies, 'copies%d' % len(self.rows), name, 0, cnc.MOST, 1, n), n]
            row = self.rows[key]
            if row[1] != n:                      # picked one more or one fewer
                row[0].value, row[1] = n, n
        for key, (field, _) in self.rows.items():
            field.isVisible = key in picked

    def _read(self, inputs):
        mm = lambda k: max(0.0, round(common.find_input(inputs, k).value / MM, 3))
        return dict(self.c, sheet=[mm('sheet_w'), mm('sheet_h')], border=mm('border'), tabs=int(dd_value(common.find_input(inputs, 'tabs'))), large_opening=mm('large'))

    def _plan(self, inputs):
        """dict(c, sheet, put, plates, notes). Raises ValueError with what to change."""
        picked = self._picked(inputs)
        if not picked:
            raise ValueError('Pick at least one plate.')
        c = self._read(inputs)
        plates = {k: self._plate(k, body) for k, (body, _) in picked.items()}
        wrong = [p for p in plates.values() if not isinstance(p, dict)]
        if wrong:
            raise ValueError(' '.join(wrong))
        many = {k: int(self.rows[k][0].value) if k in self.rows else n for k, (_, n) in picked.items()}
        use = {k: p for k, p in plates.items() if many[k] > 0}
        if not use:
            raise ValueError('Every plate is set to 0 copies.')
        stock = {}
        for p in use.values():
            near = min(c['stock'], key=lambda t: abs(t - p['t']))
            if abs(near - p['t']) > c['stock_tolerance']:
                raise ValueError('%s is %.2f mm thick. CNC Plate cuts %s mm aluminum.' % (p['name'], p['t'], ' and '.join('%g' % t for t in c['stock'])))
            stock.setdefault(near, p['name'])
        if len(stock) > 1:
            raise ValueError('%s. Make one job for each thickness.' % ', '.join('%s is %g mm' % (n, t) for t, n in stock.items()))
        edge, (mw, mh) = c['border'] + c['inset'], c['machine']
        w, h = c['sheet']
        if w > mw + 0.1 or h > mh + 0.1:
            raise ValueError('The machine reaches %g x %g mm. Use a smaller sheet.' % (mw, mh))
        items = tuple((k, round(p['w'], 3), round(p['h'], 3)) for k, p in use.items() for _ in range(many[k]))
        room = ((w or mw) - 2 * edge, (h or mh) - 2 * edge)
        if (items, room) not in self.layouts:
            self.layouts[items, room] = cnc.arrange(items, room[0], room[1], c['gap'])
        put, out = self.layouts[items, room]
        if out:
            raise ValueError('Does not fit: %s. Use fewer copies, a bigger sheet or a smaller clamp border.' % ', '.join(dict.fromkeys(use[k]['name'] for k in out)))
        used = [max(a['x'] + a['w'] for a in put) + 2 * edge, max(a['y'] + a['h'] for a in put) + 2 * edge]
        for k, p in use.items():
            if (k, c['large_opening']) not in self.kinds:
                self.kinds[k, c['large_opening']] = [dict(kind=cnc.sort_loop(lp, c)[0]) for lp in p['loops']]
        return dict(c=c, stock=next(iter(stock)), sheet=[w or used[0], h or used[1]], used=used, put=put, plates=use, loops=[lp for k in use for lp in self.kinds[k, c['large_opening']] * many[k]],
                    notes=['%s %s' % (p['name'], n) if n.startswith('has') else '%s: %s' % (p['name'], n) for p in use.values() for n in p['notes']])

    # ---- dialog ----

    def valid(self, inputs):
        try:
            self._plan(inputs)
            return True
        except ValueError:
            return False

    def changed(self, inputs, changed_input):
        if changed_input is None or changed_input.id == 'plates':
            picked = self._picked(inputs)
            for k, (body, _) in picked.items():
                self._plate(k, body)
            self._rows(picked)
            inputs.itemById('copies').isVisible = bool(picked)
        try:
            p = self._plan(inputs)
        except ValueError as err:
            text = str(err)
            self.note(inputs, text if text.startswith('Pick') else '<b>Check this</b><br>' + common.support.escape(text))
            return
        lines = ['<b>%s of %g mm aluminum</b>' % (cnc.count(len(p['put']), 'plate'), p['stock']), cnc.contents(p['loops']),
                 '2 cut files, 1 bit change' if any(lp['kind'] == 'hole4' for lp in p['loops']) else '1 cut file, no bit change']
        size = '%.0f x %.0f mm (%.1f x %.1f in)' % (p['used'][0], p['used'][1], p['used'][0] / 25.4, p['used'][1] / 25.4)
        lines.append(('Uses %s of the sheet, clamp borders included' if all(p['c']['sheet']) else 'Smallest sheet that works: %s') % size)
        self.note(inputs, '<br>'.join(lines + ['<b>Check:</b> ' + common.support.escape(n) for n in p['notes']]))

    def execute(self, inputs, preview):
        if preview:
            return
        p = self._plan(inputs)
        tb, bodies, seen = adsk.fusion.TemporaryBRepManager.get(), [], {}
        for spot in p['put']:
            plate = p['plates'][spot['key']]
            body = tb.copy(plate['copy'])
            if not tb.transform(body, cnc_job.placement(plate, spot, p['c']['inset'])):
                raise ValueError('Fusion could not move a copy of %s.' % plate['name'])
            n = seen[plate['name']] = seen.get(plate['name'], 0) + 1
            bodies.append((plate['name'] if n == 1 else '%s %d' % (plate['name'], n), body))
        self._remember(p['c'])
        self.panel.begin(dict(c=p['c'], sheet=p['sheet'], bodies=bodies, spots=[(p['plates'][s['key']], s) for s in p['put']], notes=p['notes'], name=cnc.clean_name(common.find_input(inputs, 'job').value)))

    def _remember(self, c):
        try:
            os.makedirs(fits.user_dir(), exist_ok=True)
            with open(_saved(), 'w', encoding='utf8') as f:
                json.dump({k: c[k] for k in ('sheet', 'border', 'tabs', 'large_opening')}, f, indent=2)
        except OSError as err:
            common.support.record(self.NAME, 'Settings', 'The sheet size was not remembered.', str(err))
