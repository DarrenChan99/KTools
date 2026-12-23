"""Write the part tree of the open design to the KTools user folder, for tools/team_parts.py. Read only: the design is not changed.

Run it from Scripts and Add-Ins, or have an agent run this file's code. See design/handoffs/parts-usage-handoff.md."""
import json
import os
import re
import traceback
import adsk.core
import adsk.fusion


def folder():
    base = os.environ.get('APPDATA') if os.name == 'nt' else os.path.expanduser('~/Library/Application Support')
    return os.path.join(base, 'KTools', 'usage')


def node(occ):
    """n name, p part number, k the number KTools gave it, c what is inside."""
    try:
        comp = occ.component
        mark = comp.attributes.itemByName('KTools', 'part')
        out = dict(n=comp.name, p=comp.partNumber, k=mark.value if mark else '')
    except Exception:                    # a linked file that is not loaded
        return dict(n=occ.name, p='', k='', missing=True)
    inside = [node(o) for o in occ.childOccurrences]
    if inside:
        out['c'] = inside
    return out


def run(context):
    app = adsk.core.Application.get()
    try:
        design = adsk.fusion.Design.cast(app.activeProduct)
        if not design:
            raise ValueError('Open a design in the Design workspace first.')
        name = app.activeDocument.name
        parts = [node(o) for o in design.rootComponent.occurrences]
        # The same design always lands in the same file, whatever version is open, so running twice does not count twice.
        file = re.sub(r'[^\w-]+', '_', re.sub(r'\s+v\d+$', '', name)).strip('_') or 'design'
        os.makedirs(folder(), exist_ok=True)
        path = os.path.join(folder(), file + '.json')
        with open(path, 'w', encoding='utf8') as f:
            json.dump(dict(design=name, parts=parts), f)
        text = 'Listed %d top-level parts of %s in %s' % (len(parts), name, path)
    except Exception:
        text = 'PartsUsage failed:\n' + traceback.format_exc()
    print(text)
    app.log(text)
