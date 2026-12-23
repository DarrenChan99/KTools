"""Helpers shared by the KTools commands. Fusion works in centimetres; the KTools core works in millimetres."""
import math
import os
import re
import time
from . import support
import sys
import adsk.core
import adsk.fusion

MM = 0.1                      # mm -> cm
handlers = []                 # keeps event handlers alive
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STALE = 'Settings changed. Press Update preview to see them.'
MIN_DIALOG = (300, 200)       # px: wide enough for labels such as "Auto preview" and the 240 px preset picture


def app():
    return adsk.core.Application.get()


def ui():
    return app().userInterface


def design():
    return adsk.fusion.Design.cast(app().activeProduct)


def fail(title='KTools'):
    ui().messageBox(support.explain(title, 'opening', sys.exc_info()[1]), 'KTools')


def p3(pt):
    return adsk.core.Point3D.create(pt[0] * MM, pt[1] * MM, 0)


def vreal(mm):
    return adsk.core.ValueInput.createByReal(mm * MM)


def find_input(inputs, name):
    """Look in top-level inputs and in the one-level option groups used here."""
    inp = inputs.itemById(name)
    if inp is None:
        for k in range(inputs.count):
            group = adsk.core.GroupCommandInput.cast(inputs.item(k))
            if group:
                inp = group.children.itemById(name)
                if inp is not None:
                    break
    return inp


def dd_value(inp):
    return inp.selectedItem.name if inp.selectedItem else None


def slug(name):
    """'Sketch + through cut' -> 'sketch-through-cut': the file name for a list item's picture."""
    return re.sub('[^a-z0-9]+', '-', name.lower()).strip('-')


def option_icon(icons, item):
    """Folder of the small picture beside a list item, from resources/options/<icons>/<slug>/, or ''."""
    folder = os.path.join(ROOT, 'resources', 'options', icons, slug(item))
    return folder if os.path.isdir(folder) else ''


def preset_picture(dropdown, item):
    """resources/presets/<dropdown>/<slug>.png for the selected preset, or ''."""
    path = os.path.join(ROOT, 'resources', 'presets', dropdown, slug(item) + '.png')
    return path if os.path.isfile(path) else ''


def add_dd(inputs, id_, name, items, selected, icons=None):
    """A dropdown; with icons='fit' etc. each item gets its picture from resources/options/fit/."""
    style = adsk.core.DropDownStyles
    d = inputs.addDropDownCommandInput(id_, name, style.LabeledIconDropDownStyle if icons else style.TextListDropDownStyle)
    for it in items:
        d.listItems.add(it, it == selected, option_icon(icons, it) if icons else '')
    return d


def add_len(inputs, id_, name, mm):
    return inputs.addValueInput(id_, name, 'mm', adsk.core.ValueInput.createByReal(mm * MM))


def _near(sp, pt):
    g = sp.geometry
    return math.hypot(g.x - pt[0] * MM, g.y - pt[1] * MM)


def draw_loop(sketch, segs):
    """Draw one closed chain of KTools segs into a sketch. Neighbouring curves share their end points."""
    curves = sketch.sketchCurves
    first = cur = None
    n = len(segs)
    for idx, s in enumerate(segs):
        k = s[0]
        if k == 'C':
            curves.sketchCircles.addByCenterRadius(p3(s[1]), s[2] * MM)
            continue
        if k == 'S':
            # Run through the neighbours' end points: a merge afterwards is slow on gears with many teeth.
            ends = [p3(q) for q in s[1]]
            if not (len(s) > 2 and s[2]):
                if cur is not None:
                    ends[0] = cur
                if idx == n - 1 and first is not None:
                    ends[-1] = first
            try:
                sp = curves.sketchFittedSplines.add(collection(ends))
            except Exception:
                sp = None
            if not sp:              # draw it apart; the merges below join it
                sp = curves.sketchFittedSplines.add(collection([p3(q) for q in s[1]]))
            if len(s) > 2 and s[2]:
                sp.isClosed = True
                continue
            a, b = sp.startSketchPoint, sp.endSketchPoint
            start_pt, end_pt = s[1][0], s[1][-1]
            if _near(a, start_pt) > _near(b, start_pt):
                a, b = b, a
            if cur is not None and a != cur:
                if cur.merge(a) is False:
                    raise ValueError('Could not join a spline to the preceding curve.')
            if idx == n - 1 and first is not None and b != first:
                if first.merge(b) is False:
                    raise ValueError('Could not close a spline loop.')
            if first is None:
                first = a
            cur = b
            continue
        start_pt, end_pt = s[1], s[-1]
        start = cur if cur is not None else p3(start_pt)
        end = first if (idx == n - 1 and first is not None) else p3(end_pt)
        try:
            if k == 'L':
                ent = curves.sketchLines.addByTwoPoints(start, end)
            else:
                ent = curves.sketchArcs.addByThreePoints(start, p3(s[2]), end)
        except Exception:
            if k == 'L':
                ent = curves.sketchLines.addByTwoPoints(p3(start_pt), p3(end_pt))
            else:
                ent = curves.sketchArcs.addByThreePoints(p3(start_pt), p3(s[2]), p3(end_pt))
        a, b = ent.startSketchPoint, ent.endSketchPoint
        if _near(a, start_pt) > _near(b, start_pt):
            a, b = b, a
        if first is None:
            first = a
        cur = b


def draw_loops(sketch, loops):
    sketch.isComputeDeferred = True
    try:
        for segs in loops:
            draw_loop(sketch, segs)
    finally:
        sketch.isComputeDeferred = False


def all_profiles(sketch):
    coll = adsk.core.ObjectCollection.create()
    for i in range(sketch.profiles.count):
        coll.add(sketch.profiles.item(i))
    return coll


def add_footer(inputs, text='', rows=3, auto=True):
    """Auto preview, the Update preview button and the info line, at the bottom of every dialog.
    auto=False for tools that rebuild a whole solid part, where every pause in typing would cost seconds."""
    add_bool(inputs, 'preview', 'Auto preview', auto)
    # No label (it was cut off to "Update p..."): the words go on the button itself, next to the glyph.
    b = inputs.addBoolValueInput('update', '', False, os.path.join(ROOT, 'resources', 'options', 'footer', 'update-preview'), False)
    try:
        b.text = 'Update preview'
    except Exception:
        pass
    inputs.addTextBoxCommandInput('info', '', text, rows, True)


def info_text(inputs):
    box = inputs.itemById('info')
    if not box:
        return ''
    return getattr(box, 'formattedText', None) or getattr(box, 'text', '') or ''


def tip(inp, text):
    """Hover help on an input. Fusion shows tooltipDescription under the name."""
    try:
        inp.tooltip = inp.name
        inp.tooltipDescription = text
    except Exception:
        pass
    return inp


def group(inputs, id_, name, expanded=True):
    g = inputs.addGroupCommandInput(id_, name)
    try:
        g.isExpanded = expanded
    except Exception:
        pass
    return g.children


def add_spin(inputs, id_, name, lo, hi, step, value):
    return inputs.addIntegerSpinnerCommandInput(id_, name, lo, hi, step, value)


def add_angle(inputs, id_, name, deg):
    return inputs.addValueInput(id_, name, 'deg', adsk.core.ValueInput.createByString('%g deg' % deg))


def add_bool(inputs, id_, name, value):
    return inputs.addBoolValueInput(id_, name, True, '', value)


def dd_select(inp, name):
    for it in inp.listItems:
        if it.name == name:
            it.isSelected = True
    for it in inp.listItems:         # after the new choice, so a list is never left without one
        if it.name != name and it.isSelected:
            it.isSelected = False


def collection(items):
    c = adsk.core.ObjectCollection.create()
    for it in items:
        c.add(it)
    return c


def offset_plane(comp, z):
    """Hidden construction plane parallel to XY at height z mm."""
    if not z:
        return comp.xYConstructionPlane
    pi = comp.constructionPlanes.createInput()
    pi.setByOffset(comp.xYConstructionPlane, vreal(z))
    plane = comp.constructionPlanes.add(pi)
    plane.isLightBulbOn = False
    return plane


def check_health(feature, what='The cut'):
    """Raise if Fusion made the feature with an error or warning, e.g. "No target body", instead of reporting success."""
    try:
        healthy = feature.healthState == adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState
        message = feature.errorOrWarningMessage
    except Exception:
        return feature
    if not healthy:
        raise ValueError('%s did not work in Fusion: %s' % (what, message or 'the feature has a warning'))
    return feature


def opaque(occ):
    """Undo any opacity override on a new component and its bodies (gears sometimes came out see-through)."""
    try:
        comp = occ.component
        was = [comp.opacity] + [b.opacity for b in comp.bRepBodies]
        if min(was) < 1.0:
            support.record('KTools', 'Opacity', 'A new part was see-through; set it back to opaque.', str(was))
        comp.opacity = 1.0
        for b in comp.bRepBodies:
            b.opacity = 1.0
    except Exception as err:
        support.record('KTools', 'Opacity', 'Could not set the part to fully opaque.', str(err))


def bore_loop(bore_type, size):
    """Round or hex (size across flats) bore as one closed loop of segs."""
    if bore_type == 'Hex':
        R = size / math.sqrt(3.0)
        hx = [(R * math.cos(math.radians(60 * k)), R * math.sin(math.radians(60 * k))) for k in range(6)]
        return [('L', hx[k], hx[(k + 1) % 6]) for k in range(6)]
    return [('C', (0, 0), size / 2.0)]


def sketch_of(entity):
    """Parent sketch of a selected sketch entity, or None."""
    try:
        return entity.parentSketch
    except Exception:
        return None


def active_parent():
    """(component new parts go into, its position or None): the active component, as Fusion's own New Component does."""
    d = design()
    try:
        occ = d.activeOccurrence
        if occ and not occ.isReferencedComponent:       # a linked file cannot take new parts from here
            return occ.component, occ.transform2
    except Exception as err:
        support.record('KTools', 'Active component', 'Using the top level for the new part.', str(err))
    return d.rootComponent, None


def new_component(name, matrix=None, parent=None):
    """matrix: position inside the parent. Set it here, not by moving the part later: a moved part leaves Fusion
    asking to capture or revert its position."""
    parent = parent or active_parent()[0]
    occ = parent.occurrences.addNewComponent(matrix or adsk.core.Matrix3D.create())
    occ.component.name = name
    created.append(occ)
    return occ


created = []                  # components made by the command that is running


def label(feature, name):
    """Name a feature so the timeline says what it is."""
    try:
        feature.name = name
    except Exception:
        pass
    return feature


def marker():
    """Where the next timeline item goes, or None in a design without a timeline."""
    try:
        return design().timeline.markerPosition
    except Exception:
        return None


class Place(object):
    """Where the user was working: the active component and a rolled-back timeline marker. Fusion can show only the active
    component's history, so leaving either one changed looks as if the design's history had gone or come back."""

    def __init__(self):
        self.opened = []                 # timeline groups an edit had to open
        self.marker = None               # only when the user had rolled back
        d = design()
        self.active = d.activeOccurrence
        try:
            if d.timeline.markerPosition < d.timeline.count:
                self.marker = d.timeline.markerPosition
        except Exception:                # a design without a timeline
            pass

    def restore(self, edited):
        try:
            d = design()
            if d.activeOccurrence != self.active:
                if self.active:
                    self.active.activate()
                else:
                    d.activateRootComponent()
            for g in self.opened:
                g.isCollapsed = True
            if edited and self.marker is not None:       # new steps move the marker along by themselves
                d.timeline.markerPosition = self.marker
        except Exception as err:
            support.record('KTools', 'Timeline', 'The part is complete, but the timeline marker or active component changed.', str(err))


place = None                  # the Place of the command that is running


def tidy(start, name):
    """After OK: hide the sketches inside new components and fold this run's timeline items into one named group."""
    try:
        for occ in created:
            for sk in occ.component.sketches:
                sk.isLightBulbOn = False
        end = marker()
        if start is None or end is None or end - start < 2:
            return
        group = design().timeline.timelineGroups.add(start, end - 1)
        if not group:
            raise RuntimeError('Fusion made no group for steps %d to %d' % (start, end - 1))
        group.name = ' + '.join(occ.component.name for occ in created) or name
        group.isCollapsed = True
    except Exception as err:         # for example, the timeline marker sits inside another group
        support.record(name, 'Timeline group', 'The part is complete, but its steps are not grouped.', str(err))


class _Created(adsk.core.CommandCreatedEventHandler):
    def __init__(self, cmd, edit=False):
        super().__init__()
        self.cmd, self.edit = cmd, edit

    def notify(self, args):
        try:
            command = args.command
            try:   # Fusion's default width cut labels off ("Auto pre...", test report 2026-12-21)
                command.setDialogMinimumSize(*MIN_DIALOG)
                if self.cmd.DIALOG:
                    command.setDialogInitialSize(*self.cmd.DIALOG)
            except Exception as err:
                support.record(self.cmd.NAME, 'Layout', 'Using the standard Fusion dialog size.', str(err))
            self.cmd.shutdown()
            try:
                from .live import PreviewQueue
                self.cmd.queue = PreviewQueue(command, self.cmd.NAME, self.cmd.DELAY)
            except Exception as err:
                support.record(self.cmd.NAME, 'Preview', 'Using immediate previews instead of the timer.', str(err))
            self.cmd.part = None
            if self.edit:
                from . import icon
                self.cmd.part = icon.Part()      # read the pick first: the dialog can drop it
            self.cmd.build(command, command.commandInputs)
            if self.edit:
                self.cmd.reopen(command.commandInputs)
            from . import help_text
            help_text.apply(self.cmd.ID, command.commandInputs)
            for evt, cls in ((command.execute, _Execute), (command.executePreview, _Preview),
                             (command.inputChanged, _Changed), (command.validateInputs, _Validate)):
                h = cls(self.cmd)
                evt.add(h)
                handlers.append(h)
        except Exception:
            fail(self.cmd.NAME)


class _Execute(adsk.core.CommandEventHandler):
    def __init__(self, cmd):
        super().__init__()
        self.cmd = cmd

    def notify(self, args):
        global place
        try:
            from . import icon
            created.clear()
            icon.packed.clear()
            place = Place()
            start = marker()
            self.cmd.execute(args.command.commandInputs, False)
            if not icon.packed:          # an icon already holds the steps; a group would hide it
                tidy(start, self.cmd.NAME)
            place.restore(bool(self.cmd.part))
        except Exception as e:
            args.executeFailed = True
            args.executeFailedMessage = support.explain(self.cmd.NAME, 'creating the part', e)


class _Preview(adsk.core.CommandEventHandler):
    def __init__(self, cmd):
        super().__init__()
        self.cmd = cmd

    def notify(self, args):
        inputs = args.command.commandInputs
        try:
            args.isValidResult = False      # never keep a preview: OK always runs the full build
            asked, self.cmd.requested = self.cmd.requested, False
            q = self.cmd.queue
            auto = self.cmd.wants_preview(inputs) and not (q and q.pending)
            if (asked or auto) and self.cmd.valid(inputs):
                start = time.perf_counter()
                self.cmd.execute(inputs, True)
                text = re.sub(r'(<br ?/?>)?Preview [\d.]+ s$', '', info_text(inputs))     # Fusion can preview twice in a row
                self.cmd.note(inputs, (text + '<br>' if text else '') + 'Preview %.1f s' % (time.perf_counter() - start))
        except Exception as e:
            self.cmd.note(inputs, support.inline(self.cmd.NAME,'previewing',e))


class _Changed(adsk.core.InputChangedEventHandler):
    def __init__(self, cmd):
        super().__init__()
        self.cmd = cmd

    def notify(self, args):
        try:
            inputs = adsk.core.Command.cast(args.firingEvent.sender).commandInputs
            inp = args.input
            before = info_text(inputs)
            self.cmd.changed(inputs, inp)
            self.cmd.requested = bool(inp is not None and inp.id == 'update')
            self.cmd.after_change(inputs, inp)
            auto = inputs.itemById('preview')
            if auto and inp is not None and inp.id not in ('update', 'info') and not auto.value:
                now = info_text(inputs)       # keep a message changed() just wrote, and add the prompt
                self.cmd.note(inputs, STALE if now == before or not now else now + '<br>' + STALE)
        except Exception as exc:
            msg = support.inline(self.cmd.NAME,'updating settings',exc)
            if 'inputs' in locals():
                self.cmd.note(inputs,msg)


class _Validate(adsk.core.ValidateInputsEventHandler):
    def __init__(self, cmd):
        super().__init__()
        self.cmd = cmd

    def notify(self, args):
        try:
            args.areInputsValid = bool(self.cmd.valid(args.inputs))
        except Exception as exc:
            args.areInputsValid = False
            self.cmd.note(args.inputs, support.inline(self.cmd.NAME,'checking the settings',exc))


class Command(object):
    """Base class: subclasses set ID, NAME, TIP and implement build() and execute()."""
    ID = NAME = TIP = ''
    ICON = ''
    TIP_IMAGE = 'toolclip.png'   # hover picture in resources/<ICON>/, used when the file exists
    PROMOTED = True
    RELEASED = True           # False keeps the button off the toolbar (still built by the checks and review page)
    DIALOG = None             # (width, height) or None to let Fusion size the dialog
    DELAY = .35               # seconds to wait after typing before the preview runs
    EDITABLE = False          # True: the part becomes one timeline icon that reopens this dialog (icon.py)
    MORE_ICONS = {}           # {key: (name, picture folder)}: icons for other parts this dialog makes
    part = None               # the icon.Part being edited, or None for a new part
    queue = None
    requested = False         # the Update preview button was just pressed
    TYPED = ('ValueCommandInput', 'IntegerSpinnerCommandInput', 'FloatSpinnerCommandInput', 'StringValueCommandInput',
             'IntegerSliderCommandInput', 'FloatSliderCommandInput')   # exact names: BoolValueCommandInput is a click

    def shutdown(self):
        if self.queue:
            self.queue.close()
            self.queue = None

    def after_change(self, inputs, inp):
        """Typed numbers wait for a pause; picks, lists and checkboxes preview at once."""
        q = self.queue
        if not q or inp is None or inp.id == 'info':
            return
        try:
            typed = inp.objectType.split('::')[-1] in self.TYPED
        except Exception:
            typed = False
        if typed and self.wants_preview(inputs):
            q.schedule()
            self.waiting(inputs)
        else:
            q.cancel()

    def waiting(self, inputs):
        pass

    def build(self, command, inputs):
        pass

    def reopen(self, inputs):
        """Fill a new dialog with the settings of the part being edited."""
        from . import icon
        icon.fill(inputs, self.part.inputs)
        self.changed(inputs, None)

    def execute(self, inputs, preview):
        pass

    def changed(self, inputs, changed_input):
        pass

    def valid(self, inputs):
        return True

    def wants_preview(self, inputs):
        """Auto preview is ticked and the settings are usable. The Update preview button ignores this."""
        p = inputs.itemById('preview')
        return bool(p and p.value and self.valid(inputs))

    def note(self, inputs, text):
        box = inputs.itemById('info')
        if box:
            box.formattedText = text      # .text shows <br> and <b> as raw tags

    def opener(self):
        """What the button does: open the dialog."""
        return _Created(self)

    def definition(self):
        defs = ui().commandDefinitions
        d = defs.itemById(self.ID)
        if d:
            return d
        icon = os.path.join(ROOT, 'resources', self.ICON)
        d = defs.addButtonDefinition(self.ID, self.NAME, self.TIP, icon if os.path.isdir(icon) else '')
        clip = os.path.join(ROOT, 'resources', self.ICON, self.TIP_IMAGE)
        try:
            if self.TIP_IMAGE and os.path.isfile(clip):
                d.toolClipFilename = clip
        except Exception:
            pass
        h = self.opener()
        d.commandCreated.add(h)
        handlers.append(h)
        if self.EDITABLE:
            from . import icon
            icon.register(self)
        return d

    def register(self, panel, promoted=None):
        defs = ui().commandDefinitions
        old = defs.itemById(self.ID)
        if old and not getattr(self, '_defined', False):
            old.deleteMe()
        self._defined = True
        ctl = panel.controls.addCommand(self.definition())
        try:
            ctl.isPromoted = self.PROMOTED if promoted is None else promoted
        except Exception:
            pass
        return ctl

    def unregister(self, panel):
        ctl = panel.controls.itemById(self.ID) if panel else None
        if ctl:
            ctl.deleteMe()

    def undefine(self):
        d = ui().commandDefinitions.itemById(self.ID)
        if d:
            d.deleteMe()
        if self.EDITABLE:
            from . import icon
            icon.unregister(self)
        self._defined = False
