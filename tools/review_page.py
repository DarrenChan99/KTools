"""Build the KTools review page (Tools, Screens, Icons) as one HTML file.

    python3 tools/review_page.py out.html

The dialog mock-ups below mirror the build() methods in commands/. Change both together.
"""
import base64
import html
import json
import subprocess
import tempfile
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from core import gear, geom, fits  # noqa: E402

VERSION = json.load(open(os.path.join(ROOT, 'KTools.manifest')))['version']

TOOLS = [
    # name, icon, status, where, what, notes
    ('Pulley', 'pulley', 'Cleaned up', 'Solid > KTools', 'HTD 3 and 5 mm pulleys with filleted teeth, flanges, bore and goBILDA hub holes.',
     'Logo removed. Grouped into Bore, Flanges and Hub. Preview is always on. Result line shows OD, pitch and root.'),
    ('Belt', 'belt', 'Cleaned up', 'Solid > KTools', 'Toothed belt around 2 or 3 pulleys and idlers, as one body.',
     'New: build straight from a Centre Distance line. Spacing set by distance or stock belt. Preview draws the band only, so it is fast.'),
    ('Herringbone Gear', 'gear', 'New', 'Solid > KTools', 'The whole double-helical gear in one step, plus an optional mating gear placed at the right spacing.',
     'Involute teeth with root fillets, backlash and profile shift. One half is swept with a twist and mirrored, so both halves always match.'),
    ('Lighten', 'lighten', 'Cleaned up', 'Solid > KTools', 'Automatic pockets around holes for your materials and strength levels, and Delighten to make a plate solid again.',
     'Logo removed. Strength replaces Material retention. Result sits next to Style. Fine tune is ordered pattern first, then sizes.'),
    ('Smooth', 'smooth', 'New', 'Solid > KTools', 'Rounds every corner of plates and 3D prints in one go, each with its own radius.',
     'Inside corners are sized from the material beside them and the strength level. Holes, shaft bores, gear teeth and print-bed edges are left alone. The result is a normal Fusion fillet.'),
    ('Smart Hole', 'hole', 'New', 'Solid > KTools', 'Pick sketch points, choose fastener and fit, get the right size for printing or CNC.',
     'Clearance, tap, heat-set insert, counterbore and bearing press fit. Uses Fusion\'s own Hole feature, so it stays editable.'),
    ('Standoff', 'standoff', 'New', 'Solid > KTools', 'Pick hole edges on one plate: real goBILDA standoffs or square beam fill the gap to the next plate, jointed in place.',
     'Shaped like goBILDA\'s own CAD files and named by size, with the goBILDA part number for the parts list. Never longer than the gap; any gap left over is shown.'),
    ('CNC Plate', 'cnc', 'New', 'Solid > KTools', 'Pick aluminum plates: they are arranged on a sheet in a new file, with toolpaths made and one cut file per bit saved to Downloads.',
     'Every cut file is read back before it is saved. One that uses the wrong bit, speed or depth, enters the clamp border or cuts into a plate is refused.'),
    ('Laser Sheet', 'laser', 'New', 'Solid > KTools', 'Pick flat parts, draw what is already cut out of the wood, and they pack around it. Saves one DXF for LightBurn.',
     'Any number of copies. Drag or turn parts; anything that overlaps turns red and cannot be saved. The exact shapes are checked again before the file is written.'),
    ('Wheel Mold', 'mold', 'New', 'Solid > KTools', 'Pick a wheel body: a printable mold around it, with a cast-in gear insert for the shaft.',
     'Works from the body itself, so any wheel design works. Picks a reusable two-part or a peel-off mold by checking how the wheel comes out. Every mold is open at the top.'),
    ('Centre Distance', 'ccdist', 'New', 'Sketch > Create > KTools', 'Exact spacing for HTD, GT2, #25 chain and gear pairs, drawn and dimensioned in your sketch.',
     'Pick the line again to edit it. Belt can build from it.'),
    ('Bolt Pattern', 'bolt', 'New', 'Sketch > Create > KTools', 'Stamp a goBILDA Sonic Hub, channel, square beam, motor, servo or bearing pattern around a point, then cut Smart Holes there.',
     'goBILDA channel faces are built from the goBILDA rules: 4 mm holes on an 8 mm grid with 14 mm bearing holes every 24 mm. Set the bearing-hole count and rows to match any length.'),
]
LATER = [
    ('Lighten keep-outs', 'Areas the pockets must avoid, such as under a motor or a bumper.'),
    ('Export plates', 'One DXF per flat part for the router, named with material and thickness.'),
    ('Weight report', 'Mass per part and total, from the KTools densities.'),
    ('Settings screen', 'Edit materials and hardware inside Fusion instead of in JSON files.'),
    ('Sprockets', '#25 chain sprockets to go with the chain option in Centre Distance.'),
]

# Dialog mock-ups: rows are (kind, label, value) — kind: sel, dd, num, chk, grp (label, expanded), info, end
D = {
    'Pulley': [
        ('dd', 'Size by', 'By distance'), ('sel', 'Between', 'Optional'), ('num', 'Centre distance', '120 mm'), ('num', 'Ratio    1 :', '2'),
        ('dd', 'Best match', '30T : 60T, 94T belt'), ('dd', 'Belt type', 'HTD 5mm'), ('num', 'Belt width', '9 mm'),
        ('dd', 'Bore', 'Round'), ('num', 'Bore size', '12 mm'), ('chk', 'Add the belt', True),
        ('grp', 'More options', False), ('end',),
        ('info', '<b>30T : 60T, 94T belt</b><br>120.12 mm apart: within 0.12 mm of the 120.00 mm you asked for<br>Ratio 1 : 2.000'),
    ],
    'Belt': [
        ('dd', 'Size by', 'By teeth'), ('sel', 'Place on', 'Optional'), ('num', 'Pulley 1 teeth', '16'), ('num', 'Pulley 2 teeth', '16'),
        ('num', 'Centre distance', '220 mm'), ('dd', 'Belt type', 'HTD 5mm'), ('num', 'Belt width', '9 mm'),
        ('grp', 'More options', False), ('end',),
        ('info', '<b>104 T belt</b> · pitch length 520.00 mm · C 220.000 mm'),
    ],
    'Herringbone Gear': [
        ('dd', 'Size by', 'By distance'), ('sel', 'Between', 'Optional'), ('num', 'Centre distance', '60 mm'), ('num', 'Ratio    1 :', '3'),
        ('dd', 'Best match', '27T : 81T, module 1'), ('num', 'Face width', '12 mm'), ('dd', 'Bore', 'Hex'), ('num', 'Bore size', '8 mm'),
        ('grp', 'More options', False), ('end',),
        ('info', '<b>27T : 81T, exactly 60.00 mm apart</b><br>Ratio 1 : 3.000 · helix 25.8°<br>Outside 32.0 and 92.0 mm'),
    ],
    'Lighten': [
        ('dd', 'Action', 'Lighten'), ('sel', 'Part', '1 selected'), ('dd', 'Material', 'Aluminum'), ('dd', 'Strength', 'Default'), ('style', 'Style', 'Bearing anchors'),
        ('dd', 'Result', 'Sketch only'), ('sel', 'Key holes', 'Optional'),
        ('grp', 'Fine tune', False), ('end',),
        ('chk', 'Live preview', True),
        ('info', '<b>If cut through · 103.4 g · 71.1% of plate mass</b><br>9 pockets · 0 key holes'),
    ],
    'Smooth': [
        ('sel', 'Parts', '2 selected'), ('dd', 'Made as', 'Plate'), ('dd', 'Strength', 'Default'), ('sel', 'Strong spots', 'Optional'), ('sel', 'Keep square', 'Optional'),
        ('grp', 'Fine tune', False), ('end',),
        ('info', '<b>12 corners, 2.5 to 3 mm</b> · about -0.1 g'),
    ],
    'Smart Hole': [
        ('sel', 'Points', '4 selected'), ('dd', 'Fastener', 'M4'), ('dd', 'Fit', 'Heat-set insert'), ('dd', 'Made by', '3D print'),
        ('grp', 'Sizes', True), ('num', 'Hole or seat', '5.5 mm'), ('num', 'Depth', '9.1 mm'), ('chk', 'Remember my sizes', True), ('chk', 'Use KTools sizes', False), ('end',),
        ('grp', 'Options', False), ('end',),
        ('info', '<b>M4 insert 5.50 mm x 9.1 deep</b> · part 12.00 mm<br>Your new size is saved on OK.'),
    ],
    'Centre Distance': [
        ('sel', 'Start', '1 selected'), ('sel', 'Direction', 'Optional'), ('dd', 'Drive', 'HTD 5mm'),
        ('num', 'Teeth at start', '16'), ('num', 'Teeth at end', '36'), ('num', 'Belt teeth or links', '104'), ('num', 'Extra spacing', '0 mm'),
        ('chk', 'Draw outside circles', True),
        ('info', '<b>C 194.348 mm</b> · HTD 5mm 16T : 36T 104 T belt'),
    ],
    'Bolt Pattern': [
        ('sel', 'Centre', '1 selected'), ('dd', 'Pattern', 'goBILDA U-Channel face (1120)'), ('num', 'Rotation', '0 deg'),
        ('grp', 'Layout', False), ('end',),
        ('grp', 'Holes', True), ('chk', 'Cut holes', True), ('dd', 'Fastener', 'M4'), ('dd', 'Fit', 'Clearance'), ('dd', 'Made by', 'CNC'), ('end',),
        ('info', '<b>20 holes</b> · M4 clearance 4.30 mm · 2 bearing holes 13.98'),
    ],
}
CHANGES = {
    'Pulley': ['Logo removed from every dialog.', '“Length (belt width + clearance)” is now “Tooth width”, with the hint in its tooltip.',
               'By distance makes two pulleys and their belt from a centre distance and a ratio.', 'Flanges, hub and fit settings wait under More options.'],
    'Belt': ['Pick two pulleys or one Centre Distance line at the top.', 'The fit-to-belt checkbox became “Set spacing by”, which shows only the field you need.',
             'Preview draws the plain band; teeth are added on OK.'],
    'Herringbone Gear': ['One command, one body: no halves to copy.', 'By distance makes a pair in mesh, exactly at your centre distance.',
                         'Helix, backlash, profile shift and the mating gear by teeth wait under More options.'],
    'Lighten': ['New: Action, Delighten makes a pocketed plate solid again. Clicking a part uses the side you clicked.', '“Material retention” is now “Strength”.', 'Result and depth sit right after Style, where you decide them.',
                'Fine tune lists spacing, angle and variation first, then the sizes. Key-hole controls appear only when key holes are picked.'],
    'Smooth': ['New. Click the parts and press OK; everything else is optional.', 'Made as is filled in from the material. Print bed shows only for prints, Cutter diameter only for plates.',
               'The result line says how many corners were rounded, the sizes, the weight change, and why any were left sharp.'],
    'Smart Hole': ['New Sizes group shows the real numbers. Change one (say 5.5 mm for an M4 insert) and KTools remembers it for you, per fastener, fit and process.',
                   'Saved sizes live in your user folder (my_sizes.json), so KTools updates never wipe them. Bolt Pattern uses them too.',
                   'New Countersink fit for flat-head screws (90° metric, 82° #10), with a check that the cone fits the plate.',
                   'Made by is filled in from the body material. Flip moved under Options.'],
    'CNC Plate': ['New. The sheet size, clamp border and tabs you used last are remembered.', 'After OK, a panel beside the toolpaths shows a checklist, then the steps at the machine.'],
    'Laser Sheet': ['New. The dialog only picks parts; everything else is on the sheet that opens after OK.', 'Warns about pockets and countersinks, which a laser would cut right through, and about mixed thicknesses.'],
    'Wheel Mold': ['New. Mold type, Insert and Shaft are dropdowns, and only the settings for your choice are shown.',
                   'Errors say what to change: hole too small for the shaft, base too thin for the screws, wheel locks in the chosen mold.'],
    'Centre Distance': ['Pick a KTools line as Start to edit it.', 'Belt teeth or links takes chain links for chain. Module and Helix appear for gears.'],
    'Bolt Pattern': ['Layout is open: pick a preset, then change its numbers right there (e.g. rows and columns for the goBILDA 8 mm grid).', 'New goBILDA face layout: set the number of 14 mm bearing holes and rows of 4 mm holes for any channel length.',
                     'Holes are real Smart Holes with the fit you choose; bearing holes get the press-fit allowance for the process.'],
}

ICON_ORDER = ['pulley', 'belt', 'gear', 'lighten', 'smooth', 'hole', 'standoff', 'cnc', 'laser', 'mold', 'ccdist', 'bolt']
ICON_NAMES = dict(pulley='Pulley', belt='Belt', gear='Herringbone Gear', lighten='Lighten', smooth='Smooth', hole='Smart Hole', standoff='Standoff', cnc='CNC Plate', laser='Laser Sheet', mold='Wheel Mold', ccdist='Centre Distance', bolt='Bolt Pattern')


def img(name, f):
    with open(os.path.join(ROOT, 'resources', name, f), 'rb') as fh:
        return 'data:image/png;base64,' + base64.b64encode(fh.read()).decode()


def gear_svg():
    p = gear.params(1.0, 24, 30)
    pts = geom.segs_to_poly(gear.outline(p), 0.05)
    q = gear.params(1.0, 48, 30)
    c = gear.centre_distance(1, 24, 48, 30)
    ph = math.radians(gear.mate_phase(48))
    pts2 = [(c + x * math.cos(ph) - y * math.sin(ph), x * math.sin(ph) + y * math.cos(ph)) for x, y in geom.segs_to_poly(gear.outline(q), 0.05)]
    d1 = 'M' + 'L'.join('%.2f,%.2f' % (x, -y) for x, y in pts) + 'Z'
    d2 = 'M' + 'L'.join('%.2f,%.2f' % (x, -y) for x, y in pts2) + 'Z'
    return ('<svg viewBox="-16 -29 92 58" class="gsvg" role="img" aria-label="24 and 48 tooth gear outlines in mesh">'
            '<path d="%s" class="g1"/><path d="%s" class="g2"/>'
            '<path d="M0,0H%.2f" class="cl"/><circle r="1" class="cp"/><circle cx="%.2f" r="1" class="cp"/>'
            '<text x="%.2f" y="-1.5" class="ct">C %.3f</text></svg>') % (d1, d2, c, c, c * 0.62, c)


def pattern_svgs():
    hw = fits.load()
    names = ['goBILDA Sonic Hub (16 mm pattern)', 'goBILDA U-Channel face (1120), 2 bearing holes',
             'goBILDA Mini Low-Side U-Channel face (1143)', 'goBILDA Square Beam (1106), 3 holes', '608 bearing seat']
    out = []
    for n in names:
        p = hw['patterns'][n]
        pts = fits.pattern_points(p)
        bores = fits.pattern_bores(p)
        cd = p.get('centre', 0) if p['kind'] != 'gobilda' else 0
        xs = [q[0] for q in pts + bores] + [0]
        ys = [q[1] for q in pts + bores] + [0]
        pad = 12
        x0, x1, y0, y1 = min(xs) - pad, max(xs) + pad, min(ys) - pad, max(ys) + pad
        body = ''.join('<circle cx="%.1f" cy="%.1f" r="2" class="ph"/>' % (x, -y) for x, y in pts)
        body += ''.join('<circle cx="%.1f" cy="%.1f" r="7" class="pb"/>' % (x, -y) for x, y in bores)
        if cd:
            body += '<circle r="%.1f" class="pb"/>' % (cd / 2)
        body += '<path d="M%.1f,0H%.1fM0,%.1fV%.1f" class="pc"/>' % (x0 + 4, x1 - 4, y0 + 4, y1 - 4)
        out.append('<figure class="pat"><svg viewBox="%.1f %.1f %.1f %.1f" style="width:min(100%%,%.0fpx)" role="img" aria-label="%s">%s</svg><figcaption>%s<br><span>%d x 4 mm%s</span></figcaption></figure>'
                   % (x0, y0, x1 - x0, y1 - y0, (x1 - x0) * 3.2, html.escape(n), body, html.escape(n), len(pts),
                      (' · %d x 14 mm' % len(bores)) if bores else (' · %g mm centre' % cd if cd else '')))
    return ''.join(out).replace('<span>0 x 4 mm · ', '<span>No bolt holes · ')


def dialog_specs():
    """Real dialog definitions, recorded by tools/dialog_spec.py in a separate process."""
    with tempfile.TemporaryDirectory() as t:
        out = os.path.join(t, 'spec.json')
        subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'dialog_spec.py'), out], check=True)
        with open(out) as f:
            return json.load(f)


def dialog(name, rows):
    icon = img(ICON_ORDER[[ICON_NAMES[k] for k in ICON_ORDER].index(name)], '16x16@2x.png')
    out = ['<div class="dlg"><div class="dh"><img src="%s" alt="" width="16" height="16">%s</div><div class="db">' % (icon, html.escape(name.upper()))]
    depth = 0
    for r in rows:
        k = r[0]
        pad = ' sub' if depth else ''
        if k == 'grp':
            out.append('<div class="grp%s"><span class="chev">%s</span>%s</div>' % ('' if r[2] else ' shut', '▾' if r[2] else '▸', html.escape(r[1])))
            depth = 1 if r[2] else 0
            if not r[2]:
                depth = 0
        elif k == 'end':
            depth = 0
        elif k == 'info':
            out.append('<div class="inf">%s</div>' % r[1])
        elif k == 'chk':
            out.append('<div class="row%s"><label>%s</label><span class="ck%s"></span></div>' % (pad, html.escape(r[1]), ' on' if r[2] else ''))
        elif k == 'sel':
            on = 'selected' in r[2]
            out.append('<div class="row%s"><label>%s</label><span class="sel%s"><i></i>%s</span></div>' % (pad, html.escape(r[1]), ' on' if on else '', html.escape(r[2])))
        elif k == 'style':
            out.append('<div class="row%s"><label>%s</label><span class="dd"><img src="%s" alt="" width="16" height="16">%s</span></div>' % (pad, html.escape(r[1]), img('lighten', '16x16@2x.png'), html.escape(r[2])))
        else:
            out.append('<div class="row%s"><label>%s</label><span class="%s">%s</span></div>' % (pad, html.escape(r[1]), 'dd' if k == 'dd' else 'num', html.escape(r[2])))
    out.append('</div><div class="df"><span class="ok">OK</span><span class="cx">Cancel</span></div></div>')
    return ''.join(out)


def page():
    status_cls = {'New': 'new', 'Cleaned up': 'upd'}
    toolbar = ''.join('<div class="tb%s"><img src="%s" alt="" width="32" height="32"><span>%s</span></div>'
                      % (' sk' if k in ('ccdist', 'bolt') else '', img(k, '32x32@2x.png'), html.escape(ICON_NAMES[k])) for k in ICON_ORDER)
    cards = ''.join('<article class="tool"><img src="%s" alt="" width="48" height="48"><div><h3>%s <span class="tag %s">%s</span></h3>'
                    '<p class="where">%s</p><p>%s</p><p class="note">%s</p></div></article>'
                    % (img(i, '64x64.png'), html.escape(n), status_cls[s], s, html.escape(w), html.escape(t), html.escape(nt))
                    for n, i, s, w, t, nt in TOOLS)
    later = ''.join('<li><b>%s</b> %s</li>' % (html.escape(a), html.escape(b)) for a, b in LATER)
    specs = dialog_specs()
    names = [d['name'] for d in specs]
    pick = ''.join('<button type="button" class="pk" data-dlg="%d">%s%s</button>'
                   % (i, '<img src="%s" alt="" width="20" height="20">' % img(d['icon'], '16x16@2x.png'), html.escape(d['name']))
                   for i, d in enumerate(specs))
    notes = {n: ''.join('<li>%s</li>' % html.escape(c) for c in CHANGES.get(n, [])) for n in names}
    for d in specs:
        d['iconsrc'] = img(d['icon'], '16x16@2x.png')
        d['notes'] = notes[d['name']]
        d['icons'] = {k: 'data:image/png;base64,' + base64.b64encode(open(os.path.join(ROOT, v), 'rb').read()).decode()
                      for k, v in d['icons'].items() if os.path.exists(os.path.join(ROOT, v))}
        shots = {e['v'] for st in d['states'].values() for e in st['s'].values()
                 if isinstance(e.get('v'), str) and e['v'].endswith('.png')}
        d['pics'] = {v: img(os.path.relpath(os.path.dirname(v), 'resources'), os.path.basename(v)) for v in shots}
    data = json.dumps(specs).replace('</', '<\\/')
    screens = ('<div class="pks" role="tablist" aria-label="Dialogs">%s</div>'
               '<section class="scr"><div class="scrd"><div id="dlg" class="dlg"></div><p id="hint" class="hint"></p></div>'
               '<div class="scrn"><h3 id="dlgname"></h3><p class="note" id="dlgtip"></p><ul id="dlgnotes"></ul>'
               '<div class="ask"><b>Try it:</b> open groups, change lists and checkboxes, and watch fields appear and the result line update. '
               'Hover a label for its tooltip. Typed numbers stay as you type them; the result line recalculates in Fusion.</div></div></section>'
               '<script id="specs" type="application/json">%s</script>') % (pick, data)
    sizes = [('16x16.png', 16), ('32x32.png', 32), ('64x64.png', 64)]
    icons = ''.join('<div class="ic"><div class="icrow">%s</div><p>%s</p></div>'
                    % (''.join('<img src="%s" alt="" width="%d" height="%d">' % (img(k, f), s, s) for f, s in sizes), html.escape(ICON_NAMES[k]))
                    for k in ICON_ORDER)
    big = ''.join('<figure><img src="%s" alt="" width="128" height="128"><figcaption>%s</figcaption></figure>'
                  % (img(k, '64x64@2x.png'), html.escape(ICON_NAMES[k])) for k in ICON_ORDER)
    return TEMPLATE.replace('%TOOLBAR%', toolbar).replace('%CARDS%', cards).replace('%LATER%', later) \
        .replace('%SCREENS%', screens).replace('%ICONS%', icons).replace('%BIG%', big).replace('%GEAR%', gear_svg()) \
        .replace('%VERSION%', VERSION).replace('%PATTERNS%', pattern_svgs())


TEMPLATE = r'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>KTools 1.1 review</title>
<meta name="claude:search" content="Review board for KTools, a Fusion add-in with pulley, belt, herringbone gear, lighten, smart hole, centre distance and bolt pattern tools. Three tabs show the tool list, mock-ups of every dialog with the changes made, and the toolbar icon set at real sizes. Looks like a Fusion toolbar and command dialogs on a light grey ground.">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Source+Sans+3:wght@400;600;700;800&display=swap" rel="stylesheet">
<style>
:root{color-scheme:light dark;--bg:light-dark(#eceef0,#1d2125);--panel:light-dark(#ffffff,#2a2f35);--ink:light-dark(#2b3036,#e6e9ec);--soft:light-dark(#5d6670,#a9b2bb);--line:light-dark(#d5dade,#3b434b);--blue:#0696d7;--deep:light-dark(#0b5c8a,#7cc8f0);--new:light-dark(#e1f2fc,#173447);--bar:light-dark(#f7f8f9,#23282d)}
:root[data-theme=light]{color-scheme:light}:root[data-theme=dark]{color-scheme:dark}
*{box-sizing:border-box;min-width:0}
html,body{margin:0}
body{background:var(--bg);color:var(--ink);font:16px/1.5 "Source Sans 3",system-ui,sans-serif;overflow-x:clip}
.band{padding:clamp(20px,3vw,40px) max(4vw,16px)}
.wrap{max-width:1240px;margin:0 auto}
header{background:var(--panel);border-bottom:1px solid var(--line)}
h1{font-size:clamp(32px,4.4vw,48px);line-height:1.05;margin:0 0 6px;font-weight:800;letter-spacing:-.01em}
.lede{color:var(--soft);margin:0 0 20px;max-width:70ch}
.toolbar{display:flex;flex-wrap:wrap;gap:2px;background:var(--bar);border:1px solid var(--line);border-radius:6px;padding:8px 8px 4px;width:max-content;max-width:100%}
.tb{display:flex;flex-direction:column;align-items:center;width:84px;padding:6px 2px;border-radius:4px;font-size:13px;text-align:center;line-height:1.2}
.tb:hover{background:var(--new)}.tb span{margin-top:6px}
.tb.sk{border-left:1px solid var(--line)}.tb.sk+.tb.sk{border-left:0}
.tbl{font-size:13px;color:var(--soft);text-align:center;border-top:1px solid var(--line);margin-top:6px;padding-top:2px;width:100%}
nav{display:flex;gap:4px;margin-top:22px}
nav a{padding:10px 18px;border-radius:6px 6px 0 0;color:var(--soft);text-decoration:none;font-weight:600;min-height:44px;display:flex;align-items:center}
nav a[aria-current=page]{background:var(--bg);color:var(--ink);box-shadow:inset 0 3px 0 var(--blue)}
nav a:focus-visible,button:focus-visible{outline:2px solid var(--blue);outline-offset:2px}
.view{display:none}.view.on{display:block}
h2{font-size:28px;line-height:1.1;margin:0 0 6px}
h3{font-size:18px;margin:0 0 2px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,360px),1fr));gap:14px;margin-top:18px}
.tool{display:flex;gap:14px;background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:16px}
.tool img{flex:none}
.tool p{margin:4px 0}.where{font-size:13px;color:var(--soft)}.note{font-size:15px;color:var(--soft)}
.tag{font-size:13px;font-weight:600;padding:1px 8px;border-radius:10px;margin-left:6px;vertical-align:2px}
.tag.new{background:var(--blue);color:#fff}.tag.upd{background:var(--new);color:var(--deep)}
.split{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr);gap:24px;margin-top:30px;align-items:start}
.later{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:18px 22px}
.later ul{margin:8px 0 0;padding-left:18px}.later li{margin:6px 0}
.gbox{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:18px}
.gsvg{width:100%;height:auto}.pats{margin-top:30px}.patrow{display:flex;flex-wrap:wrap;gap:22px;align-items:flex-end}.pat{margin:0;font-size:13px;color:var(--soft);max-width:260px}.pat svg{height:auto;display:block;margin-bottom:6px}.pat span{color:var(--deep)}.ph{fill:light-dark(#d6edfc,#1d4a66);stroke:var(--deep);stroke-width:.6}.pb{fill:light-dark(#eef1f4,#39414a);stroke:var(--soft);stroke-width:.6}.pc{stroke:var(--blue);stroke-width:.3;stroke-dasharray:1.5 1}.g1{fill:light-dark(#cfeafc,#1d4a66);stroke:var(--deep);stroke-width:.25}.g2{fill:light-dark(#eef1f4,#39414a);stroke:var(--soft);stroke-width:.25}
.cl{stroke:var(--blue);stroke-width:.3;stroke-dasharray:1 .8}.cp{fill:var(--blue)}.ct{font-size:3px;fill:var(--deep);font-weight:700}
.scr{display:grid;grid-template-columns:320px minmax(0,1fr);gap:26px;margin:22px 0 34px;align-items:start}
.scrn ul{padding-left:18px;margin:8px 0}.scrn li{margin:6px 0}
.dlg{background:light-dark(#fff,#30353b);border:1px solid light-dark(#b9c0c7,#4a525a);border-radius:4px;box-shadow:0 6px 18px rgba(0,0,0,.14);font-size:13px;width:320px;max-width:100%}
.dh{display:flex;align-items:center;gap:8px;padding:8px 10px;font-weight:700;letter-spacing:.02em;border-bottom:1px solid var(--line);font-size:13px}
.db{padding:6px 0}
.row{display:grid;grid-template-columns:118px minmax(0,1fr);align-items:center;gap:8px;padding:3px 10px}
.row.pic{display:block;text-align:center}.row.pic img{max-width:100%;height:auto}
.row.sub{padding-left:22px;grid-template-columns:106px minmax(0,1fr)}
.row label{color:var(--soft);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dd,.num,.sel{border:1px solid light-dark(#c3c9cf,#555e66);border-radius:2px;padding:2px 6px;background:light-dark(#fff,#262a2f);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;display:flex;align-items:center;gap:6px;min-height:24px}
.dd::after{content:"▾";margin-left:auto;color:var(--soft)}
.sel{border:0;background:none;padding:0}.sel i{width:20px;height:20px;border-radius:2px;background:light-dark(#e6e9ec,#3a4249);border:1px solid light-dark(#c3c9cf,#555e66);flex:none}
.sel.on i{background:var(--blue);border-color:var(--blue)}
.ck{width:14px;height:14px;border:1px solid light-dark(#9aa3ac,#6b747c);border-radius:2px;display:block}
.ck.on{background:var(--blue);border-color:var(--blue);box-shadow:inset 0 0 0 2px light-dark(#fff,#30353b)}
.grp{padding:6px 10px 4px;font-weight:700;border-top:1px solid var(--line);margin-top:4px}
.grp.shut{color:var(--soft)}.chev{display:inline-block;width:14px;color:var(--soft)}
.inf{margin:8px 10px 2px;padding:8px;background:light-dark(#f3f6f8,#262b30);border-radius:3px;line-height:1.45}
.df{display:flex;justify-content:flex-end;gap:6px;padding:8px 10px;border-top:1px solid var(--line)}
.df span{padding:4px 16px;border-radius:3px;border:1px solid light-dark(#c3c9cf,#555e66)}.df .ok{background:var(--blue);border-color:var(--blue);color:#fff}
.ics{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:14px;margin-top:16px}
.ic{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:14px}
.icrow{display:flex;gap:12px;align-items:flex-end}.ic p{margin:8px 0 0;font-weight:600}
.big{display:flex;flex-wrap:wrap;gap:18px;margin-top:22px}
.big figure{margin:0;text-align:center;font-size:13px;color:var(--soft)}
.spec{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,260px),1fr));gap:12px;margin-top:22px}
.sw{display:flex;gap:10px;align-items:center;background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:12px}
.sw i{width:40px;height:40px;border-radius:6px;flex:none;border:1px solid var(--line)}
.ask{background:var(--new);border-radius:8px;padding:14px 18px;margin-top:22px}
.ask b{color:var(--deep)}
.theme{display:flex;gap:4px;align-items:center;margin-top:14px;font-size:14px;color:var(--soft)}
.theme span{margin-right:4px}
.theme button,.pk{font:inherit;color:var(--ink);background:var(--panel);border:1px solid var(--line);border-radius:6px;padding:6px 12px;min-height:36px;cursor:pointer}
.theme button[aria-pressed=true],.pk[aria-selected=true]{background:var(--new);border-color:var(--blue);color:var(--deep);font-weight:600}
.pks{display:flex;flex-wrap:wrap;gap:6px;margin:18px 0 4px}
.pk{display:flex;align-items:center;gap:8px}
.hint{font-size:13px;color:var(--soft);max-width:320px;min-height:3em;margin:10px 0 0}
.dlg select,.dlg input[type=text]{font:inherit;color:var(--ink);border:1px solid light-dark(#c3c9cf,#555e66);border-radius:2px;padding:2px 6px;background:light-dark(#fff,#262a2f);min-height:24px;width:100%}
.dlg select:focus,.dlg input:focus{outline:2px solid var(--blue);outline-offset:-1px}
.dlg input[type=checkbox]{width:15px;height:15px;margin:0;accent-color:var(--blue)}
.row label.tipd{text-decoration:underline dotted light-dark(#9aa3ac,#6b747c);text-underline-offset:3px;cursor:help}
.grp{display:flex;align-items:center;width:100%;font:inherit;font-weight:700;color:var(--ink);background:none;border:0;border-top:1px solid var(--line);cursor:pointer;text-align:left}
.grp[aria-expanded=false]{color:var(--soft)}
.selb{font:inherit;display:flex;align-items:center;gap:6px;background:none;border:0;padding:0;color:var(--ink);cursor:pointer}
.selb i{width:20px;height:20px;border-radius:2px;background:light-dark(#e6e9ec,#3a4249);border:1px solid light-dark(#c3c9cf,#555e66);flex:none}
.selb[aria-pressed=true] i{background:var(--blue);border-color:var(--blue)}
.btn{font:inherit;border:1px solid light-dark(#c3c9cf,#555e66);background:light-dark(#f3f5f7,#3a4249);color:var(--ink);border-radius:2px;padding:2px 10px;cursor:pointer;justify-self:start}
.ddi{display:flex;gap:6px;align-items:center}.ddi img{flex:none}
.df button{font:inherit;padding:4px 16px;border-radius:3px;border:1px solid light-dark(#c3c9cf,#555e66);background:none;color:var(--ink);cursor:pointer}.df .ok{background:var(--blue);border-color:var(--blue);color:#fff}
.dlg .inf b{color:var(--ink)}
@media(max-width:760px){.split,.scr{grid-template-columns:minmax(0,1fr)}.tb{width:72px}}
</style></head><body>
<header class="band"><div class="wrap">
<h1>KTools %VERSION% review</h1>
<p class="lede">Eight tools on one panel. Three are cleaned up, five are new. Comment on any tab; I change it and regenerate. Drawn outside Fusion.</p>
<div class="toolbar" aria-label="KTools panel on the Solid tab">%TOOLBAR%<div class="tbl">KTools ▾</div></div>
<div class="theme" role="group" aria-label="Theme"><span>Theme</span><button type="button" data-t="light">Light</button><button type="button" data-t="dark">Dark</button><button type="button" data-t="">Auto</button></div>
<nav aria-label="Review tabs"><a href="#tools">Tools</a><a href="#screens">Screens</a><a href="#icons">Icons</a></nav>
</div></header>
<main class="band"><div class="wrap">

<section class="view" id="v-tools" data-view="tools">
<h2>What is in KTools</h2>
<p class="lede">The first six sit on the Solid tab. Centre Distance and Bolt Pattern sit in the Sketch tab under Create &gt; KTools, and on the Solid panel's dropdown.</p>
<div class="grid">%CARDS%</div>
<div class="gbox pats"><h3>goBILDA bolt patterns, drawn from the presets at the same scale</h3><p class="note">4 mm holes on the 8 mm grid, 14 mm bearing holes every 24 mm, and the Sonic Hub's 16 mm pattern. Channel row counts are marked check in hardware.json: compare with a real channel before cutting.</p><div class="patrow">%PATTERNS%</div></div>
<div class="split">
<div class="gbox"><h3>Herringbone check</h3><p class="note">24 T and 48 T, module 1, 30° helix, drawn from the add-in's own tooth maths at the spacing Centre Distance reports. The automated test checks that the teeth never overlap through a full tooth of rotation.</p>%GEAR%</div>
<div class="later"><h3>Parked for later</h3><ul>%LATER%</ul>
<div class="ask"><b>Your call:</b> which of these comes next, and is anything in 1.1 not worth keeping?</div></div>
</div>
</section>

<section class="view" id="v-screens" data-view="screens">
<h2>Click through every dialog</h2>
<p class="lede">Built from the add-in's own dialog code: same labels, defaults, lists, groups, tooltips and show/hide rules. Switch Light or Dark at the top to see both Fusion themes.</p>
%SCREENS%
</section>

<section class="view" id="v-icons" data-view="icons">
<h2>Icons</h2>
<p class="lede">Pulley, Belt, Herringbone Gear, Lighten and Centre Distance are cut from your approved icon sheet (tools/icons_from_art.py). Smart Hole and Bolt Pattern are still drawn in code (tools/icons.py), as is the 16 px Centre Distance, where the thin art lines disappear.</p>
<div class="ics">%ICONS%</div>
<div class="big">%BIG%</div>
<div class="spec">
<div class="sw"><i style="background:#f3f5f7"></i><div><b>Cap</b><br>#f3f5f7</div></div>
<div class="sw"><i style="background:#bcc5ce"></i><div><b>Grey side</b><br>#bcc5ce / #98a4b0</div></div>
<div class="sw"><i style="background:#55aeea"></i><div><b>Feature blue</b><br>#cfeafc / #55aeea / #2f8ad3</div></div>
<div class="sw"><i style="background:#56616c"></i><div><b>Edge line</b><br>#56616c</div></div>
</div>
</section>

</div></main>
<script>
{
const views=['tools','screens','icons'];
const show=()=>{const h=location.hash.slice(1);const v=views.includes(h)?h:(h.startsWith('s-')?'screens':'tools');
document.querySelectorAll('.view').forEach(e=>e.classList.toggle('on',e.dataset.view===v));
document.querySelectorAll('nav a').forEach(a=>{if(a.getAttribute('href')==='#'+v)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current')});};
addEventListener('hashchange',show);show();
}
{
const root=document.documentElement;
const setTheme=t=>{if(t)root.dataset.theme=t;else delete root.dataset.theme;
document.querySelectorAll('.theme button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.t===t)));
try{localStorage.setItem('kt-theme',t)}catch(e){}};
let saved='';try{saved=localStorage.getItem('kt-theme')||''}catch(e){}
document.querySelectorAll('.theme button').forEach(b=>b.onclick=()=>setTheme(b.dataset.t));setTheme(saved);

const specs=JSON.parse(document.getElementById('specs').textContent);
const box=document.getElementById('dlg'),hint=document.getElementById('hint');
const esc=t=>String(t).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const rich=t=>esc(t).replace(/&lt;(\/?)(b|i)&gt;/g,'<$1$2>').replace(/&lt;br\s*\/?&gt;/g,'<br>');
let D,cur,view,typed,sels,open,note;

const kv=v=>v===true?'True':v===false?'False':String(v);
function keyOf(){return D.allDiscrete.map(id=>id+'='+kv(cur[id])).join('|')}
function stateView(k){const st=D.states[k];const v={};for(const id in D.base)v[id]=Object.assign({},D.base[id],(st.s[id]||{}));return v}
function parseKey(k){const o={};k.split('|').forEach(p=>{const i=p.indexOf('=');const id=p.slice(0,i),val=p.slice(i+1);o[id]=val==='True'||val==='true'?true:val==='False'||val==='false'?false:val});return o}

function load(i){
  D=specs[i];
  D.allDiscrete=D.start.split('|').map(p=>p.slice(0,p.indexOf('=')));
  cur=parseKey(D.start);view=stateView(D.start);typed={};sels={};open={};note='';
  const walk=a=>a.forEach(e=>{if(e.kind==='group'){open[e.id]=e.open;walk(e.children)}if(e.kind==='sel')sels[e.id]=view[e.id]?view[e.id].v:0});walk(D.inputs);
  document.getElementById('dlgname').textContent=D.name;
  document.getElementById('dlgtip').textContent=D.tip;
  document.getElementById('dlgnotes').innerHTML=D.notes;
  document.querySelectorAll('.pk').forEach(b=>b.setAttribute('aria-selected',String(+b.dataset.dlg===i)));
  hint.textContent='Hover a label for its tooltip.';
  render();
}

function choose(id,val){
  const from=keyOf();
  cur[id]=val;
  const t=D.trans[from]&&D.trans[from][id+'\t'+kv(val)];
  let k=t&&D.states[t]?t:keyOf(),approx=false;
  if(t)cur=parseKey(k);
  if(!D.states[k]){ // closest recorded combination that keeps this change
    let best=null,score=-1;
    for(const kk in D.states){const o=parseKey(kk);if(kv(o[id])!==kv(val))continue;
      let sc=0;for(const d of D.allDiscrete)if(kv(o[d])===kv(cur[d]))sc++;if(sc>score){score=sc;best=kk}}
    if(!best)return render();
    k=best;approx=true;cur=parseKey(k);
  }
  const old=view;view=stateView(k);
  for(const id2 in view)if(old[id2]&&old[id2].v!==view[id2].v)delete typed[id2];
  note=approx?'This exact combination was not recorded, so the closest one is shown.':'';
  render();
}

function row(e,sub){
  const v=view[e.id]||{};if(v.vis===false)return '';
  const lab=esc(v.label||e.label),tip=e.tip?' class="tipd" title="'+esc(e.tip)+'"':'';
  const L='<label for="in-'+e.id+'"'+tip+' data-tip="'+esc(e.tip)+'">'+lab+'</label>';
  const cls='row'+(sub?' sub':'');
  if(e.kind==='dd'){const items=v.items||[];
    const ic=D.icons[v.v]?'<img src="'+D.icons[v.v]+'" alt="" width="16" height="16">':'';
    return '<div class="'+cls+'">'+L+'<span class="ddi">'+ic+'<select id="in-'+e.id+'" data-id="'+e.id+'">'+items.map(n=>'<option'+(n===v.v?' selected':'')+'>'+esc(n)+'</option>').join('')+'</select></span></div>'}
  if(e.kind==='bool'&&e.check)return '<div class="'+cls+'">'+L+'<input type="checkbox" id="in-'+e.id+'" data-id="'+e.id+'"'+(v.v?' checked':'')+'></div>';
  if(e.kind==='bool')return '<div class="'+cls+'"><span></span><button type="button" class="btn" data-btn="'+e.id+'" title="'+esc(e.tip)+'">'+lab+'</button></div>';
  if(e.kind==='sel'){const n=sels[e.id]||0;
    return '<div class="'+cls+'">'+L+'<button type="button" class="selb" id="in-'+e.id+'" data-sel="'+e.id+'" aria-pressed="'+(n>0)+'" title="'+esc(e.prompt||'')+'"><i></i>'+(n?n+' selected':'Select')+'</button></div>'}
  if(e.kind==='text')return '';
  if(e.kind==='image')return D.pics[v.v]?'<div class="row pic"><img src="'+D.pics[v.v]+'" alt="Preset hole layout" width="240" height="150"></div>':'';
  const val=e.id in typed?typed[e.id]:v.v;
  return '<div class="'+cls+'">'+L+'<input type="text" id="in-'+e.id+'" data-num="'+e.id+'" value="'+esc(val)+'"></div>';
}

function render(){
  let h='<div class="dh"><img src="'+D.iconsrc+'" alt="" width="16" height="16">'+esc(D.name.toUpperCase())+'</div><div class="db">';
  let info='';
  for(const e of D.inputs){
    if(e.kind==='group'){const v=view[e.id]||{};if(v.vis===false)continue;
      h+='<button type="button" class="grp" data-grp="'+e.id+'" aria-expanded="'+open[e.id]+'"><span class="chev">'+(open[e.id]?'▾':'▸')+'</span>'+esc(v.label||e.label)+'</button>';
      if(open[e.id])h+=e.children.map(c=>row(c,true)).join('');
    }else if(e.kind==='text'&&e.id==='info'){info=D.states[keyOf()]?D.states[keyOf()].info:'';}
    else h+=row(e,false);
  }
  if(!info){const st=D.states[keyOf()];info=st?st.info:''}
  if(info)h+='<div class="inf" aria-live="polite">'+rich(info)+'</div>';
  h+='</div><div class="df"><button type="button" class="ok">OK</button><button type="button">Cancel</button></div>';
  box.innerHTML=h;
  if(note)hint.textContent=note;
}

box.addEventListener('change',ev=>{const t=ev.target;
  if(t.dataset.id)choose(t.dataset.id,t.type==='checkbox'?t.checked:t.value);});
box.addEventListener('input',ev=>{const t=ev.target;if(t.dataset.num)typed[t.dataset.num]=t.value;});
box.addEventListener('click',ev=>{const b=ev.target.closest('button');if(!b)return;
  if(b.dataset.grp){open[b.dataset.grp]=!open[b.dataset.grp];render();const n=box.querySelector('[data-grp="'+b.dataset.grp+'"]');n&&n.focus();}
  else if(b.dataset.sel){sels[b.dataset.sel]=sels[b.dataset.sel]?0:1;render();}
  else if(b.dataset.btn){hint.textContent='“'+b.textContent+'” runs in Fusion: '+(b.title||'');}
  else if(b.classList.contains('ok')){hint.textContent='In Fusion, OK builds the part with these settings.';}
  else{hint.textContent='Cancel closes the dialog without changes.';}});
const tipShow=ev=>{const l=ev.target.closest('label[data-tip]');if(l&&l.dataset.tip)hint.textContent=l.textContent+': '+l.dataset.tip;};
box.addEventListener('mouseover',tipShow);box.addEventListener('focusin',ev=>{const id=ev.target.id;if(!id)return;const l=box.querySelector('label[for="'+id+'"]');if(l&&l.dataset.tip)hint.textContent=l.textContent+': '+l.dataset.tip;});
document.querySelectorAll('.pk').forEach(b=>b.onclick=()=>load(+b.dataset.dlg));
load(0);
}
</script>
</body></html>
'''

if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'design', 'review', 'review.html')
    with open(out, 'w', encoding='utf8') as f:
        f.write(page())
    print(out)
