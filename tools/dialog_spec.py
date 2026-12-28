"""Record every KTools dialog for the clickable review page.

    python3 tools/dialog_spec.py OUT.json

Runs each command's real build() and changed() against a stand-in for Fusion's input API, so the
labels, defaults, lists, groups, tooltips and show/hide rules on the page are the add-in's own.
For each dialog it walks the dropdown and checkbox choices (breadth first, from the defaults) and
records what every input shows after each change, plus the result line. Typed numbers are not
recomputed on the page.
"""
import json
import math
import os
import sys
import tempfile
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import ktools_pkg  # noqa: E402,F401  (import KTools = this checkout)
os.environ['KTOOLS_USER_DIR'] = tempfile.mkdtemp()

core = NS(CommandCreatedEventHandler=object, CommandEventHandler=object,
          InputChangedEventHandler=object, ValidateInputsEventHandler=object,
          ValueInput=NS(createByReal=float,
                        createByString=lambda s: math.radians(float(s.split()[0])) if s.strip().endswith('deg') else float(s.split()[0])),
          GroupCommandInput=NS(cast=lambda x: x if getattr(x, 'kind', '') == 'group' else None),
          CustomEventHandler=object, HTMLEventHandler=object, UserInterfaceGeneralEventHandler=object, DropDownStyles=NS(TextListDropDownStyle=1, LabeledIconDropDownStyle=0),
          Line3D=NS(classType=lambda: 'line'), Circle3D=NS(classType=lambda: 'circle'),
          Point3D=NS(create=lambda x, y, z: NS(x=x, y=y, z=z)))
sys.modules['adsk'] = NS(core=core, fusion=NS())
sys.modules['adsk.core'] = core
sys.modules['adsk.fusion'] = sys.modules['adsk'].fusion
from KTools.KTools import COMMANDS  # noqa: E402

KINDS = {'addValueInput': 'value', 'addIntegerSpinnerCommandInput': 'int', 'addFloatSpinnerCommandInput': 'float',
         'addBoolValueInput': 'bool', 'addDropDownCommandInput': 'dd', 'addRadioButtonGroupCommandInput': 'dd', 'addSelectionInput': 'sel',
         'addTextBoxCommandInput': 'text', 'addStringValueInput': 'string', 'addGroupCommandInput': 'group',
         'addImageCommandInput': 'image'}


class Items(list):
    def add(self, name, selected, icon=''):
        it = NS(name=name, isSelected=selected, icon=icon)
        self.append(it)
        return it


class Input(NS):
    @property
    def formattedText(self):
        return self.text

    @formattedText.setter
    def formattedText(self, v):
        self.text = v

    @property
    def selectedItem(self):
        return next((x for x in self.listItems if x.isSelected), None)


class Inputs(dict):
    itemById = dict.get

    def item(self, i):
        return list(self.values())[i]

    @property
    def count(self):
        return len(self)

    def __getattr__(self, method):
        if method not in KINDS:
            raise AttributeError(method)
        kind = KINDS[method]

        def add(id_, name, *args):
            obj = Input(id=id_, name=name, kind=kind, isVisible=True, selectionCount=0, listItems=Items(),
                        addSelectionFilter=lambda *a: None, setSelectionLimits=lambda *a: None,
                        tooltip='', tooltipDescription='', isExpanded=True, unit='', text='', value=None, isCheckBox=True)
            if kind == 'value':
                obj.unit, obj.value = args[0], args[1]
            elif kind == 'int':
                obj.value = args[3]
            elif kind == 'float':
                obj.unit, obj.value = args[0], args[4]
            elif kind == 'bool':
                obj.isCheckBox, obj.value = args[0], args[2]
            elif kind == 'text':
                obj.text = args[0]
            elif kind == 'string':
                obj.value = args[0]
            elif kind == 'sel':
                obj.prompt = args[0] if args else ''
            elif kind == 'group':
                obj.children = Inputs()
            elif kind == 'image':
                obj.imageFile = args[0]
            self[id_] = obj
            return obj
        return add


def segment(a, b):
    return NS(geometry=NS(objectType='line'), evaluator=NS(getParameterExtents=lambda: (True, 0, 1),
              getPointAtParameter=lambda i: (True, core.Point3D.create(*(a, b)[i], 0))))


def lighten_part(cmd, inputs):
    """Give Lighten the test plate from check_dialogs, so its style list is filled in."""
    corners = [(0, 0), (18, 0), (18, 5.6), (9.7, 11.6), (0, 11.6)]
    loops = [NS(isOuter=True, edges=[segment(a, b) for a, b in zip(corners, corners[1:] + corners[:1])])]
    for x, y, r in [(4.5, 5.9, 1.5), (9.9, 8.8, 0.9), (15.5, 2.9, 1.2)]:
        g = NS(objectType='circle', center=core.Point3D.create(x, y, 0), radius=r)
        loops.append(NS(isOuter=False, edges=[NS(geometry=g, evaluator=NS(getParameterExtents=lambda: (True, 0, 1)))]))
    face = NS(loops=loops, pointOnFace=NS(x=0, y=0, z=0), evaluator=NS(getNormalAtPoint=lambda p: (True, NS(x=0, y=0, z=1))))
    body = NS(material=NS(name='Aluminum'))
    cmd._target = lambda inputs: (body, face)
    from KTools.commands import delighten, lighten_cmd
    delighten.read = lambda inputs, body, face: ([0] * 10, [0] * 5, [])
    lighten_cmd._thickness = lambda b, f: 3.175
    inputs['part'].selectionCount = 1
    cmd.changed(inputs, inputs['part'])


def walk(inputs):
    for inp in inputs.values():
        yield inp
        if inp.kind == 'group':
            for c in inp.children.values():
                yield c


def find(inputs, id_):
    return next(i for i in walk(inputs) if i.id == id_)


def shown(inp):
    if inp.kind in ('value', 'float'):
        v = inp.value or 0.0
        if inp.unit == 'mm':
            return '%g mm' % round(v / 0.1, 3)
        if inp.unit == 'in':
            return '%g in' % round(v / 2.54, 4)
        if inp.unit == 'deg':
            return '%g deg' % round(math.degrees(v), 2)
        return '%g' % round(v, 4)
    if inp.kind == 'int':
        return str(inp.value)
    if inp.kind == 'bool':
        return bool(inp.value)
    if inp.kind == 'dd':
        s = inp.selectedItem
        return s.name if s else ''
    if inp.kind == 'string':
        return str(inp.value)
    if inp.kind == 'sel':
        return inp.selectionCount
    if inp.kind == 'image':
        return os.path.relpath(inp.imageFile, ROOT) if inp.imageFile else ''
    return None


def discrete(inp):
    return inp.kind == 'dd' or (inp.kind == 'bool' and inp.isCheckBox)


def snapshot(inputs):
    s = {}
    for inp in walk(inputs):
        if inp.kind == 'text':
            continue
        e = dict(v=shown(inp), vis=bool(inp.isVisible), label=inp.name)
        if inp.kind == 'dd':
            e['items'] = [x.name for x in inp.listItems]
        s[inp.id] = e
    info = inputs.get('info')
    return s, (info.text if info else '')


INERT = set()


def key_of(inputs):
    return '|'.join('%s=%s' % (i.id, shown(i)) for i in walk(inputs) if discrete(i) and i.id not in INERT)


def fresh(cmd):
    inputs = Inputs()
    cmd.build(None, inputs)
    from KTools.commands import help_text
    help_text.apply(cmd.ID, inputs)
    if cmd.NAME == 'Lighten':
        lighten_part(cmd, inputs)
    return inputs


def apply(cmd, inputs, step):
    id_, val = step
    inp = find(inputs, id_)
    if inp.kind == 'dd':
        for x in inp.listItems:
            x.isSelected = x.name == val
    else:
        inp.value = val
    cmd.changed(inputs, inp)


def structure(inputs, icons):
    out = []
    for inp in inputs.values():
        e = dict(id=inp.id, kind=inp.kind, label=inp.name, tip=inp.tooltipDescription or '')
        if inp.kind == 'group':
            e['open'] = bool(inp.isExpanded)
            e['children'] = structure(inp.children, icons)
        if inp.kind == 'bool':
            e['check'] = bool(inp.isCheckBox)
            if not inp.isCheckBox and getattr(inp, 'text', ''):
                e['label'] = inp.text          # push buttons carry their words on the button
        if inp.kind == 'sel':
            e['prompt'] = getattr(inp, 'prompt', '')
        if inp.kind == 'dd':
            for x in inp.listItems:
                if x.icon and os.path.isdir(x.icon):
                    icons[x.name] = os.path.relpath(os.path.join(x.icon, '32x32.png'), ROOT)
        out.append(e)
    return out


def inert(cmd):
    """Checkboxes whose change shows or hides nothing and leaves the result line alone."""
    out = set()
    inputs = fresh(cmd)
    base, info = snapshot(inputs)
    for inp in list(walk(inputs)):
        if inp.kind != 'bool' or not inp.isCheckBox:
            continue
        other = fresh(cmd)
        apply(cmd, other, (inp.id, not shown(inp)))
        s, i2 = snapshot(other)
        if i2 == info and all(s[k] == base[k] for k in s if k != inp.id):
            out.add(inp.id)
    return out


def record(cmd, max_states=400, max_depth=2):
    INERT.clear()
    INERT.update(inert(cmd))
    inputs = fresh(cmd)
    icons = {}
    spec = dict(name=cmd.NAME, icon=cmd.ICON, tip=cmd.TIP, inputs=structure(inputs, icons))
    base, info = snapshot(inputs)
    start = key_of(inputs)
    states = {start: dict(s=base, info=info)}
    trans = {}
    queue = [([], 0, start)]
    while queue and len(states) < max_states:
        path, depth, here = queue.pop(0)
        if depth >= max_depth:
            continue
        inputs = fresh(cmd)
        for st in path:
            apply(cmd, inputs, st)
        opts = []
        for inp in walk(inputs):
            if not discrete(inp) or not inp.isVisible or inp.id in INERT:
                continue
            cur = shown(inp)
            vals = [x.name for x in inp.listItems] if inp.kind == 'dd' else [not cur]
            opts += [(inp.id, v) for v in vals if v != cur]
        for st in opts:
            if len(states) >= max_states:
                break
            inputs = fresh(cmd)
            try:
                for p in path + [st]:
                    apply(cmd, inputs, p)
            except Exception as e:      # a choice the real dialog would refuse: record it as a message
                print('  skip', cmd.NAME, st, e, file=sys.stderr)
                continue
            k = key_of(inputs)
            trans.setdefault(here, {})['%s\t%s' % (st[0], 'True' if st[1] is True else 'False' if st[1] is False else st[1])] = k
            if k in states:
                continue
            s, info = snapshot(inputs)
            states[k] = dict(s={i: v for i, v in s.items() if v != base.get(i)}, info=info)
            queue.append((path + [st], depth + 1, k))
    spec['start'] = start
    spec['base'] = base
    spec['states'] = states
    spec['trans'] = trans
    spec['discrete'] = [i.id for i in walk(fresh(cmd)) if discrete(i) and i.id not in INERT]
    spec['icons'] = icons
    return spec


def main(out):
    specs = []
    depth = {'Lighten': 2, 'Smart Hole': 3}
    for cmd in COMMANDS:
        if hasattr(cmd, 'PAGE'):                 # a panel (resources/<PAGE>/panel.html), not a dialog
            continue
        spec = record(cmd, max_depth=depth.get(cmd.NAME, 2))
        print('%-18s %4d states' % (cmd.NAME, len(spec['states'])), file=sys.stderr)
        specs.append(spec)
    with open(out, 'w') as f:
        json.dump(specs, f)


if __name__ == '__main__':
    main(sys.argv[1])
