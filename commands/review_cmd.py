"""KTools Design Review: check the whole assembly for simple mistakes, in a docked panel.

commands/review_scan.py reads the design, core/review.py holds the rules, resources/review_panel/ is the page. The scan
runs a tenth of a second at a time from a custom event, so Fusion stays usable and Stop works.
"""
import datetime
import json
import math
import os
import subprocess
import sys
import threading
import time
import adsk
import adsk.core
import adsk.fusion
from . import common, review_scan
from .common import support
from .panel import PanelCommand
from ..core import fits, review

MM = review_scan.MM
PICTURES = 6
WIDE = (30.0, 90.0)          # how much to show around a finding, mm
RED, YELLOW, BLUE = (225, 45, 45), (255, 205, 0), (0, 80, 255)       # first part, second part, the spot. Same as in panel.html
MARKED = 40                  # ponytail: a larger loose group gets only its first 40 bodies colored; all of them are selected


class ReviewCommand(PanelCommand):
    ID, NAME, ICON = 'KToolsReview', 'Design Review', 'review'
    TIP = 'Check the design for overlaps, tight gaps, thin spots, wrong holes and loose parts.'
    PALETTE, EVENT, PAGE = 'KToolsReviewPanel', 'KTools.Review', 'review_panel'
    WORK = 'checking the design'

    def __init__(self):
        super().__init__()
        self.run = 0                 # events of an earlier run are not for this one
        self.scan = self.steps = None
        self.rows, self.turn, self.made, self.step = [], {}, '', ''
        self.marks = self.at = None  # the colors in the view, and the (line, place) they show

    def shutdown(self):
        self.steps = None
        self.leave()
        super().shutdown()

    def closed(self):
        self.leave()
        self.send('end', {})

    def problem(self, stage, err):
        self.steps = None
        super().problem(stage, err)

    def message(self, action, data):
        if action == 'ready':
            self.send('theme', dict(name=self.theme()))
            self.send('limits', review.load_limits())
            if self.scan and not self.steps:
                self.result()
        elif action == 'check':
            self.begin(bool(data.get('selected')))
        elif action == 'stop':
            self.stop()
        elif action in ('limits', 'reset'):
            try:
                self.send('limits', review.reset_limits() if action == 'reset' else review.save_limits(data['changes']))
                self.say('Limits saved. Check again to use them.' if action == 'limits' else 'Limits are back to the KTools values. Check again to use them.')
            except ValueError as err:
                self.send('limits', review.load_limits())
                self.say(str(err), error=True)
        elif self.scan and not self.steps:
            if action == 'show':
                self.point_at(int(data['row']), data.get('place'))
            elif action == 'end':
                self.leave()
                common.ui().activeSelections.clear()
            elif action in ('ignore', 'restore'):
                self.ignore(int(data['row']), action == 'ignore')
            elif action == 'copy':
                self.copy()

    # ---- the check ----

    def begin(self, selected):
        design = common.design()
        if not design:
            self.say('Open a design first.', error=True)
            return
        only = self.selected() if selected else []
        if selected and not only:
            self.say('Select one or more parts first.', error=True)
            return
        self.leave()
        self.scan = review_scan.Scan(design, review.load_limits(), fits.load(), only)
        self.steps, self.rows, self.turn, self.step = self.scan.steps(), [], {}, ''
        self.run += 1
        self.began, self.took = time.perf_counter(), 0
        self.later(0.02)

    @staticmethod
    def selected():
        """The copies and bodies in the selection. A face or edge counts as its body."""
        out, sel = [], common.ui().activeSelections
        for k in range(sel.count):
            e = sel.item(k).entity
            e = adsk.fusion.Occurrence.cast(e) or adsk.fusion.BRepBody.cast(e) or getattr(e, 'body', None)
            if e:
                out.append(e)
        return out

    def later(self, wait):
        # only fireCustomEvent may be used outside Fusion's own thread
        t = threading.Timer(wait, common.app().fireCustomEvent, (self.EVENT, json.dumps(dict(run=self.run))))
        t.daemon = True
        t.start()

    def fired(self, data):
        if not self.steps or data.get('run') != self.run:
            return
        if self.scan.changed(quick=True):
            self.end_changed()
            return
        begin = time.perf_counter()
        while time.perf_counter() - begin < 0.1:
            now = next(self.steps, None)
            if now is None:
                if self.scan.changed():
                    self.end_changed()
                else:
                    self.finish()
                return
            text, done, total = now
            if text != self.step:            # show the name of a step before it starts: one of them cannot be cut up
                self.step = text
                self.progress(text, done, total)
                self.later(0.15)
                return
        self.progress(text, done, total)
        self.later(0.01)

    def progress(self, text, done, total):
        self.send('progress', dict(text=text, done=done, total=total))

    def stop(self):
        if self.steps:
            self.steps = None
            self.scan.judge()
            self.finish()

    def end_changed(self):
        self.steps = self.scan = None
        self.say('The design changed. Check again.', error=True)

    def finish(self):
        self.steps = None
        self.took = round(time.perf_counter() - self.began)
        support.record(self.NAME, 'Time', '%d s for %d bodies.' % (self.took, len(self.scan.bodies)),
                       json.dumps(dict(self.scan.counts, **{k: round(v, 1) for k, v in self.scan.seconds.items()})))
        self.made = datetime.datetime.now().strftime('%H:%M')
        self.rows = review.rank(self.scan.findings, self.scan.bodies)
        self.result()

    def result(self):
        s, saved = self.scan, self.saved()
        for r in self.rows:
            r['hidden'] = review.ignored(r, saved)
        self.send('result', dict(rows=[dict(id=k, **{f: r[f] for f in ('check', 'level', 'title', 'text', 'count', 'hidden')}) for k, r in enumerate(self.rows)],
                                 bodies=len(s.bodies), time=self.made, seconds=self.took, finished=s.finished, selected=bool(s.only), failed=s.failed,
                                 unseen=sorted(set(s.hidden)), sampled=self.sampled()))

    def sampled(self):
        return sorted({self.scan.bodies[i].name for i in self.scan.sampled})

    # ---- ignored lines ----

    def saved(self):
        at = self.scan.design.rootComponent.attributes.itemByName('KTools', 'review')
        try:
            return [e for e in json.loads(at.value) if isinstance(e, dict)] if at else []
        except (ValueError, TypeError):
            return []

    def ignore(self, k, on):
        row = self.rows[k]
        keep = [e for e in self.saved() if not review.same_line(row, e)]
        self.scan.design.rootComponent.attributes.add('KTools', 'review', json.dumps(keep + [review.entry(row)] if on else keep))
        self.result()

    # ---- showing a finding ----

    def point_at(self, k, place=None):
        """Select, color and zoom to a finding. Without a place, the same line again goes to its next place."""
        row = self.rows[k]
        n = self.turn[k] = (self.turn.get(k, -1) + 1 if place is None else int(place)) % row['count']
        finding = row['items'][n]
        self.leave()
        try:
            self.look(finding)
        except Exception:                        # a body was deleted, or the design is closed
            self.say('This part has changed. Check again.', error=True)
            return
        self.at = (k, n)
        parts = [dict(name=self.scan.bodies[i].name, second=c == YELLOW) for i, c in self.colors(finding)] if self.marks else []
        self.send('at', dict(row=k, place=n, text=finding.text, parts=parts))

    @staticmethod
    def colors(finding):
        """[(body id, color)]: two parts get a color each, a loose group one color."""
        ids = list(finding.bodies)
        return list(zip(ids, (RED, YELLOW))) if len(ids) == 2 else [(i, RED) for i in ids[:MARKED]]

    def mark(self, finding, wide):
        """Color the parts and the spot in the view, seen through whatever is in front. Only drawn: nothing goes into the design."""
        self.unmark()
        try:
            group = self.marks = self.scan.design.rootComponent.customGraphicsGroups.add()

            def draw(body, rgb, opacity, at=None):
                g = group.addBRepBody(body)
                if at:
                    m = adsk.core.Matrix3D.create()
                    m.setWithArray(list(at))
                    g.transform = m
                g.color = adsk.fusion.CustomGraphicsShowThroughColorEffect.create(adsk.core.Color.create(*rgb, 255), opacity)
                g.isSelectable = False           # a click still picks the part itself
            for i, rgb in self.colors(finding):
                body, at = self.scan.placed(i)
                draw(body, rgb, 0.45, at)
            if finding.check != 'Floating':      # that is about the whole part, not a spot
                p = adsk.core.Point3D.create(*[v * MM for v in finding.at])
                draw(adsk.fusion.TemporaryBRepManager.get().createSphere(p, wide * 0.025 * MM), BLUE, 1.0)
        except Exception as err:                 # the parts are still selected
            self.unmark()
            support.record(self.NAME, 'Colors', 'The parts could not be colored in the view.', str(err))

    def unmark(self):
        group, self.marks = self.marks, None
        try:
            if group and group.isValid:
                group.deleteMe()
                common.app().activeViewport.refresh()
        except Exception:                        # its design is closed, and the colors with it
            pass

    def leave(self):
        """Take the colors out of the view."""
        self.unmark()
        self.at = None

    def look(self, finding):
        things = [self.scan.entities[i] for i in finding.bodies]
        if not all(e.isValid for e in things) or common.app().activeDocument != self.scan.document:
            raise ValueError('changed')
        sel = common.ui().activeSelections
        sel.clear()
        for e in things:
            sel.add(e)
        boxes = [self.scan.bodies[i].box for i in finding.bodies]
        if finding.check == 'Floating':          # all of it
            wide = math.dist([min(b[0][k] for b in boxes) for k in range(3)], [max(b[1][k] for b in boxes) for k in range(3)])
        else:
            wide = min(WIDE[1], min(math.dist(*b) for b in boxes))
        wide = max(WIDE[0], wide)
        self.mark(finding, wide)
        self.aim(finding.at, wide)

    @staticmethod
    def aim(at, wide):
        """Look at a point from the same side as now, with about `wide` mm in view."""
        view = common.app().activeViewport
        cam = view.camera
        way = [getattr(cam.eye, k) - getattr(cam.target, k) for k in 'xyz']
        far = math.sqrt(sum(v * v for v in way)) or 1.0
        wide *= MM
        if cam.cameraType == adsk.core.CameraTypes.OrthographicCameraType:
            cam.setExtents(wide, wide)
            reach = far
        else:
            reach = wide / 2.0 / math.tan(cam.perspectiveAngle / 2.0)
        p = [v * MM for v in at]
        cam.target = adsk.core.Point3D.create(*p)
        cam.eye = adsk.core.Point3D.create(*[v + w / far * reach for v, w in zip(p, way)])
        cam.isSmoothTransition = False
        view.camera = cam
        view.refresh()

    # ---- Copy for Agent ----

    def copy(self):
        s, rows = self.scan, [r for r in self.rows if not r['hidden']]
        folder = os.path.join(fits.user_dir(), 'review')
        os.makedirs(folder, exist_ok=True)
        taken = self.pictures(rows[:PICTURES], folder)
        info = dict(name=s.document.name, date=datetime.date.today().isoformat(), finished=s.finished, hidden=sorted(set(s.hidden)),
                    sampled=self.sampled(), ignored=len(self.rows) - len(rows))
        text = review.agent_text(info, rows, s.bodies, s.limits, s.failed, folder if taken else '')
        path = os.path.join(folder, 'review.md')
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)
        lost = '' if taken == min(PICTURES, len(rows)) else ' Some pictures could not be made.'
        if self.clip(text):
            self.say('Copied. It includes part names and pictures of your design. Paste it into any AI chat; the pictures are in %s.%s' % (folder, lost))
        else:
            self.say('The clipboard did not work. The text is in %s.%s' % (path, lost), error=True)

    def pictures(self, rows, folder):
        """finding-1.png and so on, with the view and selection put back afterwards. How many worked."""
        for k in range(PICTURES):
            old = os.path.join(folder, 'finding-%d.png' % (k + 1))
            if os.path.isfile(old):
                os.remove(old)
        view, sel, done = common.app().activeViewport, common.ui().activeSelections, 0
        camera, picked = view.camera, [sel.item(k).entity for k in range(sel.count)]
        try:
            for k, r in enumerate(rows):
                try:
                    self.look(r['items'][0])
                    adsk.doEvents()
                    done += bool(view.saveAsImageFile(os.path.join(folder, 'finding-%d.png' % (k + 1)), 1280, 800))
                except Exception as err:
                    support.record(self.NAME, 'Pictures', 'A picture could not be made.', str(err))
        finally:
            self.unmark()
            if self.at:                          # the line the user was at
                self.mark(self.rows[self.at[0]]['items'][self.at[1]], WIDE[0])
            sel.clear()
            for e in picked:
                try:
                    sel.add(e)
                except Exception:
                    pass
            camera.isSmoothTransition = False
            view.camera = camera
            view.refresh()
        return done

    @staticmethod
    def clip(text):
        """Python sets the clipboard, because the panel's browser may refuse to."""
        try:
            if sys.platform == 'darwin':
                subprocess.run(['pbcopy'], input=text.encode('utf-8'), check=True, timeout=10, env=dict(os.environ, LC_CTYPE='UTF-8'))
            else:
                subprocess.run(['clip'], input=text.encode('utf-16'), check=True, timeout=10, creationflags=0x08000000)     # no console window
            return True
        except Exception as err:
            support.record('Design Review', 'Clipboard', 'The text was saved to a file instead.', str(err))
            return False
