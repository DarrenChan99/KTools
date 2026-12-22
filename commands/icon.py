"""One timeline icon per KTools part. Double-click it to change the part.

Uses Fusion's Custom Feature API. Autodesk still calls it a preview, so everything here falls back to the plain timeline
group if Fusion refuses it. What Fusion insists on, learned in tools/GearIconTest (2026-12-21):
  - The step that makes a new component cannot go inside an icon.
  - Roll the timeline to just before the icon before taking steps out or putting them back.
  - comp.features does not list the steps inside an icon; ask the icon.
  - A feature must own a profile when it is given another: draw the new sketch, switch, then delete the old one.
"""
import json
import os
import adsk.core
import adsk.fusion
from . import common
from .common import MM, support, vreal

SKIP = ('preview', 'update', 'info')     # inputs that are not settings
definitions = {}                         # command ID -> Fusion's CustomFeatureDefinition
packed = []                              # icons made by the run in progress


def edit_id(cmd):
    return cmd.ID + 'Edit'


def register(cmd):
    """Tell Fusion about this command's icon. Runs when KTools starts, so icons in saved designs work too."""
    try:
        folder = os.path.join(common.ROOT, 'resources', cmd.ICON)
        d = common.ui().commandDefinitions.addButtonDefinition(edit_id(cmd), 'Edit ' + cmd.NAME, '', folder)
        h = common._Created(cmd, True)
        d.commandCreated.add(h)
        common.handlers.append(h)
        made = adsk.fusion.CustomFeatureDefinition.create('KTools23346.' + cmd.ID, cmd.NAME, folder)
        made.editCommandId = edit_id(cmd)        # only accepted once the edit command exists
        definitions[cmd.ID] = made
        for key, (name, picture) in cmd.MORE_ICONS.items():      # other parts this dialog makes
            made = adsk.fusion.CustomFeatureDefinition.create('KTools23346.' + key, name, os.path.join(common.ROOT, 'resources', picture))
            made.editCommandId = edit_id(cmd)
            definitions[key] = made
    except Exception as err:
        definitions.pop(cmd.ID, None)
        support.record(cmd.NAME, 'Timeline icon', 'New parts get a timeline group instead of an icon.', str(err))


def unregister(cmd):
    d = common.ui().commandDefinitions.itemById(edit_id(cmd))
    if d:
        d.deleteMe()
    for key in (cmd.ID, *cmd.MORE_ICONS):
        definitions.pop(key, None)


# ---- settings

def settings(inputs):
    """{input id: saved value} for every setting in a dialog. Typed lengths keep their text, so 'Width / 2' stays a formula."""
    out = {}
    for inp in walk(inputs):
        if inp.id in SKIP:
            continue
        if getattr(inp, 'listItems', None):
            out[inp.id] = common.dd_value(inp)
        elif hasattr(inp, 'expression'):
            out[inp.id] = [inp.value, inp.expression]
        elif isinstance(getattr(inp, 'value', None), (bool, int, float, str)):
            out[inp.id] = inp.value
    return out


def walk(inputs):
    for k in range(inputs.count):
        inp = inputs.item(k)
        g = adsk.core.GroupCommandInput.cast(inp)
        if g:
            yield from walk(g.children)
        else:
            yield inp


def fill(inputs, saved):
    """Put saved settings back. A setting added in a later version keeps its default."""
    for inp in walk(inputs):
        if inp.id not in saved:
            continue
        v = saved[inp.id]
        if getattr(inp, 'listItems', None):
            common.dd_select(inp, v)
        elif isinstance(v, list):
            try:
                inp.expression = v[1]
            except Exception:                    # its user parameter is gone
                inp.value = v[0]
        else:
            inp.value = v


class Part(object):
    """The icon being edited."""

    def __init__(self, cf=None):
        if cf is None:
            picks = common.ui().activeSelections
            cf = adsk.fusion.CustomFeature.cast(picks.item(0).entity) if picks.count else None
        if not cf:
            raise ValueError('Double-click the KTools icon in the timeline to edit it.')
        self.occ = cf.assemblyContext
        self.cf = cf.nativeObject or cf
        self.comp = self.cf.parentComponent
        saved = json.loads(self.cf.customNamedValues.value('ktools'))
        self.inputs, self.extra, self.name = saved['inputs'], saved.get('extra') or {}, saved['name']

    def mates(self):
        """{role: Part} of the pair this part belongs to, itself included."""
        out, pid = {self.extra.get('role', 0): self}, self.extra.get('pair')
        for at in common.design().findAttributes('KTools', 'pair') if pid else ():
            comp = at.parent
            if at.value != pid or not comp or comp == self.comp:
                continue
            if not self._occurrences(comp):
                line = common.design().timeline
                if line.markerPosition < line.count:
                    raise ValueError('Part of this pair is rolled back. Drag the timeline marker to the end, then edit it.')
                continue
            icons = comp.features.customFeatures
            for k in range(icons.count):
                p = Part(icons.item(k))
                if p.extra.get('pair') != pid:
                    continue
                if p.extra['role'] in out:
                    raise ValueError('This pair was copied, so KTools cannot tell which parts belong together. Delete the copy, or make a new pair.')
                out[p.extra['role']] = p
        return out

    @staticmethod
    def _occurrences(comp):
        return list(common.design().rootComponent.allOccurrencesByComponent(comp))

    def only(self):
        """Where the part is, or None when the design has several copies of it."""
        occs = self._occurrences(self.comp)
        return occs[0] if len(occs) == 1 else None

    def before(self):
        """Roll the timeline to just before the icon."""
        group = self.cf.timelineObject.parentGroup
        if group and group.isCollapsed:          # nothing inside a closed group can be rolled to
            group.isCollapsed = False
            if common.place:
                common.place.opened.append(group)
        if self.cf.timelineObject.rollTo(True) is False:
            raise ValueError('Fusion could not roll the timeline back to this part.')

    def unpack(self):
        """Take the steps out of the icon: {name: step}."""
        steps = {q.name: q for q in self.cf.features}
        self.before()
        self.cf.setStartAndEndFeatures(None, None)
        return steps

    def stand_in(self):
        """For a preview: hide the part and say where to build the preview, as (matrix, parent component)."""
        root = common.design().rootComponent
        occ = self.occ or next(iter(self._occurrences(self.comp)), None)
        if not occ:
            return None, root
        occ.isLightBulbOn = False                # undone with the rest of the preview
        return occ.transform2, root


class Steps(object):
    """The steps of one part. The same calls make them the first time and change them in place on an edit, so holes, joints
    and other work that depends on the part have the best chance to survive."""

    def __init__(self, comp, part=None):
        self.comp, self.part = comp, part
        self.old = part.unpack() if part else {}
        self.now = {}

    def _order(self, steps):
        return sorted(steps, key=lambda q: q.timelineObject.index)

    def at(self, name):
        """Go to where this step belongs. Returns the step, or None when it is new."""
        old = self.old.get(name)
        if old:
            old.timelineObject.rollTo(True)
        elif self.part:                          # in build order: flanges added after the bore would fill it
            self._order(self.now.values())[-1].timelineObject.rollTo(False)
        return old

    def keep(self, name, step):
        """Name a step and note that the part still uses it. Replaces an older sketch or plane of that name."""
        was = self.old.get(name)
        if was is not None and was is not step:
            was.deleteMe()
        self.old.pop(name, None)
        common.label(step, name)
        self.now[name] = step
        return step

    def body(self):
        return self.comp.bRepBodies.item(0)

    def sketch(self, plane, loops, what, profiles=None):
        sk = self.comp.sketches.add(plane)
        common.draw_loops(sk, loops)
        if profiles is not None and sk.profiles.count != profiles:
            raise ValueError('The %s did not close. Check the dimensions.' % what)
        return sk

    def shape(self, name, draw, make, extent=None, pick=common.all_profiles, join=False):
        """One feature made from one sketch. draw() -> sketch, make(profile) -> feature input, extent(feature or input)."""
        old = self.at(name)
        sk = draw()
        prof = pick(sk)
        if old:
            old.profile = prof
            if extent:
                extent(old)
            step = old
        else:
            owner, inp = make(prof)
            if extent:
                extent(inp)
            if join:
                inp.participantBodies = [self.body()]
            step = common.check_health(owner.add(inp), 'The ' + name.lower())
        self.keep(name + ' sketch', sk)
        return self.keep(name, step)

    def extrude(self, name, draw, operation, extent, pick=common.all_profiles, join=False):
        ext = self.comp.features.extrudeFeatures
        return self.shape(name, draw, lambda prof: (ext, ext.createInput(prof, operation)), extent, pick, join)

    def cut(self, name, loops, through=None, z=None, depth=None, taper=0):
        """Cut closed loops drawn on XY: `through` mm both ways, or from height z, `depth` mm up with an optional taper."""
        plane = [None]

        def draw():
            base = self.comp.xYConstructionPlane
            if z is not None:
                pi = self.comp.constructionPlanes.createInput()
                pi.setByOffset(base, vreal(z))
                base = plane[0] = self.comp.constructionPlanes.add(pi)
                base.isLightBulbOn = False
            return self.sketch(base, loops, name.lower() + ' sketch', len(loops))

        def extent(f):
            far = adsk.fusion.DistanceExtentDefinition.create(vreal(depth if through is None else through))
            if through is None:
                f.setOneSideExtent(far, adsk.fusion.ExtentDirections.PositiveExtentDirection,
                                   adsk.core.ValueInput.createByString('%g deg' % taper))
            else:       # a fixed distance past the part: Through All can fail with "No target body"
                f.setTwoSidesExtent(far, far)

        step = self.extrude(name, draw, adsk.fusion.FeatureOperations.CutFeatureOperation, extent, join=True)
        if plane[0]:
            self.keep(name + ' plane', plane[0])
        return step

    def finish(self, cmd, name, inputs, extra=None, kind=None):
        """Put the steps into one icon that remembers its settings. kind: a key of cmd.MORE_ICONS."""
        kind = kind or cmd.ID
        if self.part:
            common.design().timeline.moveToEnd()
            for step in reversed(self._order(self.old.values())):      # steps the new settings no longer need
                step.deleteMe()
        for step in self.now.values():
            if adsk.fusion.Sketch.cast(step):
                step.isLightBulbOn = False
            elif self.part:
                common.check_health(step, 'The ' + step.name.lower())
        saved = json.dumps(dict(v=1, name=name, inputs=inputs, extra=extra or {}))
        if self.part:
            cf = self.part.cf
            self.part.before()
            steps = self._order(self.now.values())
            cf.setStartAndEndFeatures(steps[0], steps[-1])
            common.design().timeline.moveToEnd()
        else:
            if kind not in definitions:
                return False
            try:
                steps = self._order(self.now.values())
                owner = self.comp.features.customFeatures
                inp = owner.createInput(definitions[kind])
                inp.setStartAndEndFeatures(steps[0], steps[-1])
                cf = owner.add(inp)
                if not cf:
                    raise RuntimeError('Fusion made no icon')
            except Exception as err:             # no timeline in this design, or Fusion changed the preview API
                support.record(cmd.NAME, 'Timeline icon', 'The part is complete, but it has no icon to edit it with.', str(err))
                return False
        cf.name = name
        cf.customNamedValues.addOrSetValue('ktools', saved)
        if (extra or {}).get('pair'):
            self.comp.attributes.add('KTools', 'pair', extra['pair'])
        packed.append(cf)
        return True


def rename(comp, part, name):
    """New name after an edit, unless the user chose their own."""
    if not part or comp.name == part.name:
        comp.name = name
        if comp.name != name:                    # taken, as in a 1 : 1 pair: Fusion added a number, so remember that
            name = comp.name
            cf = packed[-1] if packed else None
            if cf and cf.parentComponent == comp:
                values = cf.customNamedValues
                values.addOrSetValue('ktools', json.dumps(dict(json.loads(values.value('ktools')), name=name)))
    for b in comp.bRepBodies:
        if not part or b.name == part.name:
            b.name = name
