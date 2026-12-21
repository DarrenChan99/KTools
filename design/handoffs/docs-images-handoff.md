> Superseded by `design/art-brief/KTools-art-brief.md` (adds option glyphs, per-setting pictures and 2.0 slots).

# KTools documentation images: handoff for the art agent

You are making the pictures for KTools, a Fusion 360 add-in for FTC robotics team 23346. KTools adds eight
commands to Fusion's Solid tab. Your images are for two places: the hover pictures that pop up over a KTools
button (Fusion calls them tool clips) and the help and dialog pictures that explain settings and presets.

The bar is Autodesk's own tool clips: clean, calm, instantly readable, and the same style across the set.
You make the art. An engineer wires it into the code afterwards. Do not edit any `.py` or `.json` file.

## Ground rules

- **Real numbers only.** Every hole position, diameter and size below comes from the add-in's own data.
  Draw to those values (to scale). Never invent a dimension. If something is missing, list it in your
  report instead of guessing.
- **`check` items:** some presets are marked *check*. Their values are not yet confirmed against the real
  part. Draw them exactly as given and list them in your report. Do not "correct" them from memory or the web.
- **Look:** Fusion-native. Bodies are light grey, and the thing KTools creates is light blue. Sketch lines are
  dark slate. Use a soft light background, gentle shading, and a 3/4 view from above unless a flat view
  explains it better. No logos and no Autodesk or goBILDA branding. Don't trace or copy screenshots of
  Autodesk's tool clips.
- **Palette** (from the add-in's toolbar icons; match it):

  | use | fill | shade | outline |
  |---|---|---|---|
  | existing part (grey) | `#dfe4e9` | `#bcc5ce` / `#98a4b0` | `#56616c` |
  | KTools result (blue) | `#94d0f6` | `#55aeea` / `#2f8ad3` | `#1a62a0` |
  | dark parts (screws, motor) | `#6c7884` | `#5c6773` / `#4b5560` | `#38414a` |
  | sketch lines | | | `#4d5965` |
  | highlight / selection | `#2b8ee0` | | |

- **Text in images:** as little as possible. Use a few dimension labels in a plain sans-serif at 12 px or
  more at 1x. No sentences; the hover text already explains them.
- **Readable at 1x:** check every image at its real pixel size before you hand it in.
- **Reference art:** `resources/icons_src/art/sheet.png` and `standoff-card.png` are the approved toolbar-icon
  style. `design/review/gear-lighten.png` shows the Lighten strength levels on a real gear.

## Sizes and files

Fusion's API only says a tool clip is a PNG. It gives no size. **Do TC1 (Pulley) first, hand it over on its own
and wait.** The engineer checks it inside Fusion before you make the rest.

| set | 1x size | also export | where it goes |
|---|---|---|---|
| TC tool clips | 300 x 200 px | `@2x` 600 x 400 | `resources/<icon>/toolclip.png` and `toolclip@2x.png` |
| PR preset pictures (shown inside the dialog, at actual size) | 280 x 180 px | `@2x` | `resources/presets/bolt/<slug>.png` |
| DG concept diagrams (help docs) | 900 x 600 px | `@2x` | `docs/img/<id>.png` |
| IC dropdown icon | 16, 24, 32, 48, 64 px squares | | `resources/patterns/7/16x16.png` … `64x64.png` |

Keep your editable source (SVG or project file) next to each PNG in `docs/img/src/`. Slugs are lower case
with hyphens, e.g. `gobilda-yellow-jacket-face`.

Icon folders: pulley, belt, gear, lighten, hole, standoff, ccdist, bolt.

## Priority order

1. TC1 alone, then wait for the go-ahead.
2. TC2–TC8.
3. PR1–PR13.
4. DG1–DG9.
5. IC1.

## TC: tool clips (one per command)

A tool clip shows the result of the command on a typical robot part. It's a before → after moment in one
frame: the grey part, with the new KTools geometry in blue.

| id | command (icon folder) | hover text today | show |
|---|---|---|---|
| TC1 | Pulley (`pulley`) | Create an HTD timing pulley with clean filleted teeth. | A 22-tooth HTD 5 mm pulley in blue: 10 mm wide teeth, flanges both sides, 12 mm round bore (the defaults). |
| TC2 | Belt (`belt`) | Create a timing belt around two or three pulleys and up to two idlers. | Two grey pulleys with a blue toothed belt wrapped round them (2 Pulleys layout). |
| TC3 | Herringbone Gear (`gear`) | Create a complete herringbone gear in one step, with an optional mating gear at the right spacing. | A blue 24-tooth herringbone gear (30° helix, 12 mm wide, hex bore) meshing with a grey 48-tooth gear. |
| TC4 | Lighten (`lighten`) | Pocket a flat part automatically around its holes, tuned to your material and strength level. | A grey flat plate with bolt holes, before and after: blue Voronoi pockets with rounded corners, a ring kept around every hole. |
| TC5 | Smart Hole (`hole`) | Pick sketch points, choose the fastener and fit. KTools sizes the hole for 3D printing or CNC. | Sketch points on a grey plate turning into blue M4 counterbored holes; a small cutaway shows the pocket. |
| TC6 | Standoff (`standoff`) | Place goBILDA standoffs or square beam between two plates, with screws and a shim where needed. | Two grey plates with blue round standoffs between them, M4 screws in each end, and one thin shim. |
| TC7 | Centre Distance (`ccdist`) | Draw the exact centre distance for a belt, chain or gear pair in a sketch. | A sketch line between two points with the two pulley outside circles drawn and the distance labelled. Flat sketch view. |
| TC8 | Bolt Pattern (`bolt`) | Stamp a motor, servo, hub or bearing hole pattern around a sketch point, sized for your process. | A sketch point on a grey plate with a blue Yellow Jacket motor pattern around it (PR9 values). |

## PR: Bolt Pattern preset pictures (shown in the dialog)

The dialog will show the picture for the selected preset, so each picture must read on its own at
280 x 180 px.

- **View:** flat, face-on, the way the holes go into a plate.
- **Holes:** grey plate outline, blue holes, a small cross at the centre (0, 0).
- **Labels:** one or two dimensions only (circle diameter or spacing), plus the screw size.
- **Coordinates:** mm, origin at the centre point, X to the right and Y up.
- **Hole sizes:** M4 holes are drawn Ø4.5 and M3 holes Ø3.4 (3D-print clearance). The centre hole diameter is given.

| id | preset | screw | small holes at (x, y) | centre / bearing holes | check |
|---|---|---|---|---|---|
| PR1 | goBILDA Sonic Hub (16 mm pattern) | M4 | (8,8) (-8,8) (-8,-8) (8,-8) | Ø14 at (0,0) | yes |
| PR2 | goBILDA Sonic Hub, shaft clearance only | M4 | same as PR1 | Ø9 at (0,0) | yes |
| PR3 | goBILDA U-Channel face (1120), 2 bearing holes | M4 | (-20,-16) (-12,-16) (-4,-16) (4,-16) (12,-16) (20,-16) (-20,-8) (-4,-8) (4,-8) (20,-8) (-20,8) (-4,8) (4,8) (20,8) (-20,16) (-12,16) (-4,16) (4,16) (12,16) (20,16) | Ø14 at (-12,0) and (12,0) | yes |
| PR4 | goBILDA U-Channel face (1120), 1 bearing hole | M4 | (-8,-16) (0,-16) (8,-16) (-8,-8) (8,-8) (-8,8) (8,8) (-8,16) (0,16) (8,16) | Ø14 at (0,0) | yes |
| PR5 | goBILDA Low-Side U-Channel face (1121) | M4 | same as PR3 (the data is identical; flag it) | same as PR3 | yes |
| PR6 | goBILDA Mini Low-Side U-Channel face (1143) | M4 | (-20,-8) (-4,-8) (4,-8) (20,-8) (-20,8) (-4,8) (4,8) (20,8) | Ø14 at (-12,0) and (12,0) | yes |
| PR7 | goBILDA Square Beam (1106), 3 holes | M4 | (-8,0) (0,0) (8,0) | none | no |
| PR8 | goBILDA 8 mm grid | M4 | 3 x 3 at 8 mm: x and y each -8, 0, 8 | none | no |
| PR9 | goBILDA Yellow Jacket face | M4 | (11.31,11.31) (-11.31,11.31) (-11.31,-11.31) (11.31,-11.31), i.e. on a 32 mm circle at 45° | Ø22 at (0,0) | yes |
| PR10 | REV UltraPlanetary face | M3 | (10.96,10.96) (-10.96,10.96) (-10.96,-10.96) (10.96,-10.96), i.e. on a 31 mm circle at 45° | Ø22 at (0,0) | yes |
| PR11 | REV Core Hex motor | M3 | (12,12) (-12,12) (-12,-12) (12,-12) | Ø12 at (0,0) | yes |
| PR12 | Standard servo | M3 | (24.75,5) (-24.75,5) (-24.75,-5) (24.75,-5) | none | yes |
| PR13 | Custom bolt circle | M3 | 6 holes on a 30 mm circle starting at (15,0) | none | no |

The preset "608 bearing seat" (a plain Ø22 hole) gets no picture. The team may remove it.

## DG: concept diagrams (help docs)

Each diagram explains a group of settings. The setting names in quotes are the exact dialog labels; use them
as the diagram's labels.

| id | for | shows |
|---|---|---|
| DG1 | Pulley flanges | Half cross-section of a flanged pulley, with labels "Lip above teeth" (0.5 mm), "Slope height" (1.0 mm), "Slope angle" (55°), "Flat thickness" (0.5 mm) and "Tooth width" (10 mm). Small insets: round vs hex bore; "Hub pilot" (Ø14 x 2.5 mm step); "Hub recess" (Ø32 x 8 mm pocket). |
| DG2 | Belt layouts | One sheet with six small top views: 2 Pulleys; 2 Pulleys 1 Idler; 2 Pulleys 2 Idlers; 3 Pulleys; 3 Pulleys 1 Idler; 3 Pulleys 2 Idlers. Mark pulley 1 at the origin, pulley 2 along +X, and the X/Y of pulley 3 and the idlers measured from pulley 1. One extra panel shows "Wrap both runs" off vs on. |
| DG3 | Gear | (a) The herringbone helix angle (30°) seen from the face. (b) "Profile shift" 0 vs +0.5 on a small gear: the shifted tooth is fatter at the root. (c) The "Add mating gear" pair placed at the right spacing. (d) "goBILDA 16 mm (M4)" mount: 4 holes on a 16 mm square. |
| DG4 | Lighten dimensions | A close-up of one pocketed corner of a plate, with labels "Rib width", "Ring around holes", "Border width" and "Corner radius", plus "Pattern spacing" and "Pattern angle" on the pattern. Inset: a "Key hole" with its wider ring and ribs (135 % rib, 150 % ring). |
| DG5 | Lighten strength | The same plate at "Default", "Reinforced" and "Competition", side by side, with ribs getting thicker. Use `design/review/gear-lighten.png` as the reference. |
| DG6 | Smart Hole fits | Six M4 cross-sections in one row, each labelled with its fit name: Clearance Ø4.5; Tap Ø3.7; Heat-set insert Ø5.6 x 9.1 deep (with the brass insert ghosted); Counterbore Ø4.5 with a Ø8 x 4 deep pocket (screw head ghosted); Countersink Ø4.5 with a Ø9 cone at 90°; Press fit 608 bearing seat Ø22 x 7 (bearing ghosted). All values are 3D-print sizes. |
| DG7 | Standoff stack-up | Side view: plate, standoff, shim, plate, with screws in both ends. Labels: "gap", "part length", "shim", "Thread into each end" (6 mm). Second panel: "Allow two parts end to end", two standoffs joined by a set screw. Third panel: round 1501 (Ø6 mm) vs square 1106 (8 mm) stock. |
| DG8 | Bolt Pattern shapes | Five small flat views, one per "Shape": Bolt circle, Square, Rectangle, Grid, goBILDA face. Each shows the settings that shape uses: Holes + Circle diameter; Square side; Width + Height; Columns + Rows + Pitch; 14 mm holes + Rows of 4 mm holes. |
| DG9 | Dialog footer (every command) | The bottom of a KTools dialog: the "Auto preview" checkbox, the "Update preview" button and the info line under them. Show the flow: change a value → press Update preview → the blue preview appears. Draw it as a clean diagram, not a screenshot. |

## IC: missing dropdown icon

| id | what | notes |
|---|---|---|
| IC1 | Lighten style "Gear spokes" | Matches the seven existing style icons in `resources/patterns/0` … `6` (same stroke, size and colours). Shows a gear outline with 5 curved spokes. Five sizes: 16, 24, 32, 48, 64 px. The engineer will hook it up as folder `7`. |

## Not yet: the Wheel Mold command

A ninth command, Wheel Mold, is being designed now. Its tool clip and diagrams will be added to this list
once its design is approved. Leave space for TC9.

## What to hand back

1. The PNGs at the paths above, plus their sources in `docs/img/src/`.
2. `docs/img/MANIFEST.md`: one line per image with id, file, size, and "done" or "question".
3. A short report covering:
   - every *check* preset you drew
   - PR3 vs PR5 being identical
   - any value you needed but did not have
   - anything that looked wrong at 1x

## Wiring notes (for the engineer, not the art agent)

- **Tool clips:** set `TIP_IMAGE = 'toolclip.png'` on each command class. `common.Command.definition()` then
  sets `toolClipFilename` to `resources/<ICON>/toolclip.png`. Check TC1 in Fusion first: its size and
  whether @2x is picked up.
- **Preset pictures:** add an `ImageCommandInput` under the Bolt Pattern dropdown and swap its image in
  `changed()` when the preset changes. Fusion shows an ImageCommandInput at the image's actual size.
- **Gear spokes:** add folder `7` to the Lighten style icon lookup in `commands/lighten_cmd.py`. It
  currently falls back to the Truss icon.
- **Docs:** the DG images go into `design/SETTINGS.md` (generated by `tools/make_docs.py`) next to the
  matching settings.
