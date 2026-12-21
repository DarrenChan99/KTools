# KTools art brief: every picture, icon and diagram for 2.0

This file is the whole brief. You have no other files, repo or screenshots, and need none: everything is described
here in words and numbers. If the user attaches screenshots, treat them as extra reference.

**Your job:** make all the visual assets for KTools 2.0: toolbar icons, small icons for dropdown options, hover
pictures, preset pictures and help diagrams. Hand them back as one zip (section 11). An engineer puts them into the
code afterwards; you write no code.

**The goal:** KTools should look like it ships with Fusion. A user who opens the Solid tab should not be able to tell
which buttons, dropdowns, tooltips and pictures are Autodesk's and which are KTools'.

---

## The project

**What KTools is.** A Python add-in for **Autodesk Fusion** (often called Fusion 360), the CAD program. It is made
by **FTC team 23346, Kalipso**, a high-school robotics team in *FIRST* Tech Challenge. The add-in puts eight buttons
in Fusion that build robot parts in one step, parts that take many manual steps otherwise.

**Who uses it.** The team's students, designing competition robots in Fusion. The team cuts parts on its own CNC
router, but mostly 3D prints them. Its stock is aluminium, Delrin (acetal), Eucaboard (hardboard) and PLA/PETG
plastic. Plates are mostly 3.175 mm thick, some 2.6 mm. Hardware is goBILDA first (metric: M4 screws, an 8 mm hole
grid, 1120 U-channel, 1501 round standoffs, 1106 square beam, Yellow Jacket motors, 8 mm "REX" hex shafts), and REV
second.

**Where it appears in Fusion.**
- Six commands are on the **Solid** tab, in a KTools group of the Create menu: Pulley, Belt, Herringbone Gear,
  Lighten, Smart Hole, Standoff.
- Two are in the **Sketch** tab's Create menu: Centre Distance, Bolt Pattern.

Each opens a Fusion command dialog: a dark panel with labelled rows (text boxes, dropdowns, checkboxes, selection
buttons) and collapsible groups. At the bottom of every dialog are an "Auto preview" checkbox, an "Update preview"
button and a one-line result readout, then OK and Cancel.

**The eight commands (plus one coming):**

| command | what it builds |
|---|---|
| **Pulley** | an HTD 3 mm or 5 mm timing-belt pulley with filleted teeth, flanges, a round or hex bore, and goBILDA hub holes |
| **Belt** | a timing belt wrapped around 2 or 3 pulleys and up to 2 idlers, as one solid body; can be placed on two existing pulleys |
| **Herringbone Gear** | a complete herringbone (double-helical, V-tooth) gear, with an optional mating gear placed in mesh |
| **Lighten** | automatic weight-saving pockets in a flat plate, around its holes; the material and strength level set the rib sizes; several pocket patterns |
| **Smart Hole** | holes sized for the fastener, the fit (clearance, tap, insert, counterbore, countersink, bearing press fit) and the process (3D print, laser, CNC) |
| **Standoff** | goBILDA standoffs or square beam placed between two plates, with screws, plus a printed shim where the gap isn't a stock length |
| **Centre Distance** | an exact centre-distance sketch line for a belt, chain or gear pair |
| **Bolt Pattern** | motor, servo, hub, channel or custom hole patterns stamped around sketch points |
| **Wheel Mold** (2.0, in design) | a 3D-printable mold built around a wheel, so the team can cast urethane or silicone wheels. Two types: *Peel-off* (a thin cup, no screws) and *Two-part* (a base plate and a ring screwed together through tabs) |

**History.** 1.0 had Pulley, Belt and Lighten. 1.1 added four commands and Fusion-style icons. 1.2 added hover help
on every setting. 1.3 (current) added Standoff and on-demand previews. **2.0** is about looking finished and
professional: this art, plus Wheel Mold.

---

## What the reference pictures look like

**Fusion's Create menu (dark theme).** A dark slate menu (about `#3b4453`) with white text. Each item has a 16 px
icon on its left: Extrude is a light-blue box with a white edge rising from a sketch; Revolve is a blue arc solid; Hole
is a grey block with a dark hole; Box, Cylinder, Sphere and Torus are light-blue primitives. The icons are soft 3D with
gentle gradients, light blue (`#94d0f6` → `#2f8ad3`) on light grey, with a thin darker outline. A green "+" marks
"create" (Create Sketch). The toolbar icons above the menu are the same style at 32 px.

**Fusion's Extrude tooltip.** A rounded light panel (pale blue-grey, about `#e4ebf3`) with a bold title, a bold
one-line summary, a short paragraph, and a picture: a 3/4 view from above of a beige/grey part. The new extrude shows
as a translucent blue (`#5a8fe0` at about 70 %) with a small blue arrow handle and a faint dimension. The picture
is calm, flat-lit and uncluttered, about 600 x 380 px. A footer reads "Press ⌘/ for more help."

**Fusion's Extrude dialog.** A dark panel titled "EXTRUDE". Rows have a label on the left and a control on the right:
- **Type:** a row of two icon buttons; the selected one has a blue outline.
- **Profiles:** a "Select" button with a cursor-arrow icon.
- **Start, Direction, Extent Type, Operation:** dropdowns. Each shows a **small flat glyph** beside the chosen option:
  - Start: a vertical bar with an arrow ("Profile Plane").
  - Direction: an orange shape with a diagonal double arrow ("One Side").
  - Extent Type: a double arrow between two blue bars ("Distance").
  - Operation: a blue cylinder with a green "+" ("New Body").

These glyphs are 16–20 px: simple, 1–2 colours, bold shapes, readable on dark grey. **This is the look for KTools'
option icons.**

**KTools' approved toolbar icons (keep them).** A sheet of 3D icons on dark cards, same style as Fusion's toolbar.
Each is a white/light-grey object with the KTools part in saturated blue (`#2f8ad3`–`#55aeea`), soft gradients and a
dark outline:
- **Pulley:** a white flanged pulley seen from above, with blue teeth round its middle.
- **Belt:** two white pulleys in a blue belt loop.
- **Herringbone Gear:** a gear with a white top face and hex bore, and blue slanted teeth down the side.
- **Lighten:** a white plate with blue triangular pockets.
- **Smart Hole:** a white square plate with a blue counterbored hole.
- **Centre Distance:** two white circles joined by a dashed line, with a blue dimension arrow above.
- **Bolt Pattern:** a white disc with six blue holes round a centre hole.
- **Standoff:** a grey square beam with a blue top, beside a blue round standoff, with a blue height arrow.

All of them stay readable at 16 px on both a dark and a light toolbar.

**KTools' current Lighten style icons (to be replaced).** Seven flat squares, mint/teal (`#7fe0c8`) on dark navy with
a dark outline: Truss (triangles), Bearing anchors (a circle with radiating ribs), Staggered (offset triangles),
Voronoi (irregular cells), Honeycomb (hexagons), Square Grid, and Diamond Grid. Their colours match nothing else in
Fusion or KTools.

**Lighten strength on gears (team-approved look).** Flat slate-grey gear outlines (`#4b5a6b`) on white, in three rows.
Default, Reinforced and Competition run left to right, and the spokes get thicker in each. A large gear has 8 straight
spokes, a hex bore and 4 bolt holes in the hub; smaller gears have 4 straight spokes from a small round hub to a solid
rim inside the teeth.

---

## 0. Assumptions (correct these before starting)

1. Fusion's own UI is the quality bar: the Create menu, the Extrude dialog and the Extrude tooltip, described above.
2. The approved 3D toolbar icons (described above) stay as they are. Only Wheel Mold needs a new toolbar icon.
3. A dropdown either has an icon on **every** item or on **none**. A half-iconed list looks broken.
4. The 2.0 additions are the ones written down so far: the Wheel Mold command, pictures for each setting, and
   option icons. Anything else in section 9 is a **candidate**. Draw it only after the team says yes.
5. The current Lighten style icons (mint on navy) are replaced with new tier B glyphs. Say no if the team wants to keep them.
6. Delivery comes in phases, each with a check-in, because some sizes can only be confirmed inside Fusion (section 10).

---

## 1. The three art styles: never mix them

Fusion uses three different visual languages. Each KTools asset belongs to exactly one. Drawing a 16 px dropdown
glyph in the rich 3D toolbar style is the most likely mistake, so check this table for every asset.

| tier | used for | look | reference |
|---|---|---|---|
| **A. Command icon** | toolbar buttons, Create-menu entries | Rich, soft 3D object in a 3/4 view from above. White/grey body with a saturated blue for the part KTools makes. Gentle gradients and a thin dark outline. | the approved KTools toolbar icons; Fusion's toolbar and Create menu |
| **B. Option glyph** | the small icon beside a dropdown item, a button-row choice (like Extrude's "Type"), or a dialog button | Flat or near-flat pictogram, 1–2 colours plus **one** blue accent. Bold silhouette, no tiny detail, no text. Must read at **16 px** on **both** the dark and the light dialog theme. | Fusion's Extrude dialog: the Start, Direction, Extent Type and Operation glyphs |
| **C. Illustration** | tool clips (hover pictures), preset pictures, help diagrams | Calm, technical, light background. Grey existing part, blue new geometry, slate sketch lines, soft shading. Few labels. | the picture in Fusion's Extrude tooltip |

### Palette (shared by all tiers)

| use | fill | shade | outline |
|---|---|---|---|
| existing part (grey) | `#dfe4e9` | `#bcc5ce` / `#98a4b0` | `#56616c` |
| KTools result (blue) | `#94d0f6` | `#55aeea` / `#2f8ad3` | `#1a62a0` |
| dark parts (screws, motor, bearing) | `#6c7884` | `#5c6773` / `#4b5560` | `#38414a` |
| sketch lines, dimension lines | | | `#4d5965` |
| highlight / selection / accent | `#2b8ee0` | | |
| "adds material" accent (like Fusion's green +) | `#3cb44b` | | |
| "removes material" accent (like Fusion's red −) | `#e0463c` | | |
| dark dialog background (test against it) | `#3b4453` | | |
| light dialog background (test against it) | `#f2f4f6` | | |

Use the green and red accents only in option glyphs that mean "add" or "cut", the way Fusion's Operation
glyphs do.

### Global rules

- **Real numbers only.** Every size below comes from the add-in's data. Draw to scale. Never invent a
  dimension. If a value is missing, list it in your report instead of guessing.
- **`check` values** are not yet confirmed against the real part. Draw them exactly as given, and list each one in
  your report. Don't "correct" them from memory or the web.
- **No logos or branding** (Autodesk, goBILDA, REV). Don't trace or copy Autodesk artwork. Match the *style*, not the pixels.
- **Text in images:** as little as possible: dimension labels only, plain sans-serif, at least 12 px at 1x. No sentences.
- **Check every asset at its real pixel size** on both background colours before handing it in.
- Keep an editable source (SVG preferred) for every PNG, in `src/` in the zip, with the same name as the PNG.

---

## 2. Sizes and file layout

| set | sizes | files |
|---|---|---|
| Tier A command icon | 16, 32, 64 px, each with `@2x` | `resources/<icon>/16x16.png`, `16x16@2x.png`, `32x32.png`, `32x32@2x.png`, `64x64.png`, `64x64@2x.png` (the existing layout) |
| Tier B option glyph | `16x16.png`, `16x16@2x.png` (32 px), `32x32.png`, `32x32@2x.png` (64 px). Fusion shows the 16 px set in dropdowns. An SVG in place of the PNGs is also accepted (`16x16.svg`, `32x32.svg`; no `@2x` for SVG) | one folder per item: `resources/options/<dropdown>/<item-slug>/` |
| Exception: Lighten **Style** glyphs | same sizes as tier B | keep the existing numbered folders `resources/patterns/0` … `6`, plus `7` for Gear spokes (the code already loads them by number) |
| TC tool clip | 300 x 200 px + `@2x` 600 x 400 | `resources/<icon>/toolclip.png`, `toolclip@2x.png` |
| PR preset picture (shown in the dialog at actual size) | 240 x 150 px + `@2x` 480 x 300 (a default Fusion dialog is only about 250 px wide) | `resources/presets/<dropdown>/<item-slug>.png` |
| ST per-setting hover picture | 300 x 200 px + `@2x` (same as tool clips) | `resources/settings/<command>/<setting-slug>.png` |
| DG concept diagram (help docs) | 900 x 600 px + `@2x` | `docs/img/<id>.png` |

Slugs are lower case with hyphens: `heat-set-insert`, `gobilda-yellow-jacket-face`.
Icon folders: `pulley`, `belt`, `gear`, `lighten`, `hole`, `standoff`, `ccdist`, `bolt`, and later `mold`.

**Why these sizes (checked against Autodesk's Fusion API docs and a screenshot of Fusion):**
- **Icons:** Fusion loads `16x16` (small: dropdowns, menus) and `32x32` (large: toolbar panels), each with a `@2x` file for high-DPI screens.
  It scales a missing size from another one. So 24 and 48 px files are never used; don't make them.
- **Themes:** an icon file can carry a theme suffix, `-light_gray` or `-dark_blue` (e.g. `16x16-dark_blue.png`). A file with no suffix is used for both.
  Make one glyph that works on both backgrounds. Add a `-dark_blue` variant only if a glyph truly can't.
- **Tool clips:** Autodesk gives no size. Fusion's own Extrude tooltip is about 336 px wide, and its picture about 255 x 190 px at 1x.
  So 300 x 200 at 1x matches what Fusion shows. Whether Fusion uses the `@2x` file for tool clips is undocumented: TC1 tests it.

Tier B glyphs sit on a transparent background with about 1 px of padding at 16 px. Keep stroke weights consistent
across a whole dropdown. All glyphs in one list share the same viewpoint and scale.

---

## 3. Tier A: command icons

| command | status |
|---|---|
| Pulley, Belt, Herringbone Gear, Lighten, Smart Hole, Centre Distance, Bolt Pattern | **Approved.** Don't redraw. |
| Standoff | **Approved.** Don't redraw. |
| **Wheel Mold (2.0)** | **New.** Show a two-part mold: a grey base plate and ring, with a blue cast wheel (straight-walled spokes, hex centre) sitting in it. Same style as the sheet. Deliver a 512 px preview card plus all six PNGs. |
| KTools toolbar panel / group | Candidate, only if the team wants a KTools submenu (like "FRCTools" at the bottom of Fusion's Create menu). A small "K" mark in the house style. |

Question for the report (don't fix it yourself): the Herringbone Gear icon reads as a *single* helix, not a
V-shaped herringbone, at 16 px. Say whether a V would read at that size.

---

## 4. Tier B: option glyphs, the full inventory

Fusion puts a small picture beside each dropdown item (like Start, Direction, Extent Type and Operation in the Extrude
dialog). Today KTools has icons only on the Lighten **Style** list, and they are mint on
navy: a third style that matches nothing else. **Redraw them** in tier B.

Every dropdown in KTools is listed below by its exact dialog label. Shared lists are drawn **once** and reused.
The **Priority** column says which lists to do: **1** = draw now, **2** = after priority 1 is approved,
**no icon** = leave the list as text (sizes and part numbers don't picture well).

### 4.1 Shared lists (draw once)

| list (`<dropdown>` slug) | used in | items, with what each glyph shows | priority |
|---|---|---|---|
| **Fit** (`fit`) | Smart Hole, Bolt Pattern (Bolt Pattern has no Press fit) | **Clearance**: a section through a plate, a plain hole wider than the grey screw shank. **Tap**: a narrow hole with thread zig-zag. **Heat-set insert**: a hole with a knurled brass-coloured insert (`#c9a13b`, the only non-palette colour; ask if unsure). **Counterbore**: a stepped hole with a socket head sitting below the surface. **Countersink**: a cone hole with a flat head flush. **Press fit**: a bearing ring pressed into a shallow bore. | 1 |
| **Made by** (`process`) | Smart Hole, Bolt Pattern | **3D print**: a nozzle over layer lines. **Laser**: a beam cone hitting a sheet. **CNC**: an end mill cutting a sheet. | 1 |
| **Bore shape** (`bore`) | Pulley (Round, Hex), Gear (Round, Hex, None) | **Round**: a ring with a round hole. **Hex**: a ring with a hex hole. **None**: a solid disc. | 1 |
| **Belt / drive profile** (`profile`) | Pulley (HTD 5mm, HTD 3mm), Belt (+ GT2 3mm, GT2 2mm, XL), Centre Distance "Drive" (belts + #25 chain, Gear) | One tooth-profile silhouette per type: **HTD** round-bottomed teeth (5 mm larger than 3 mm); **GT2** shallower, rounder teeth; **XL** trapezoid teeth. **#25 chain**: two chain links. **Gear**: two meshing gear segments. | 2 |
| **Fastener** (`fastener`) | Smart Hole, Bolt Pattern | M2.5, M3, M4, M5, #10 | no icon |

### 4.2 Per-command lists

| command | dropdown (exact label) | items, with what each glyph shows | priority |
|---|---|---|---|
| Pulley | **Mounting holes** | **Simple**: four holes on a square. **Counterbore**: four stepped holes. **Countersink**: four cone holes. **None**: a plain face. | 1 |
| Belt | **Layout** | Six small top views: **2 Pulleys**; **2 Pulleys 1 Idler**; **2 Pulleys 2 Idlers**; **3 Pulleys**; **3 Pulleys 1 Idler**; **3 Pulleys 2 Idlers**. Pulleys are blue circles, idlers small grey circles, the belt a dark loop. | 1 |
| Belt | **Set spacing by** | **Centre distance**: two circles with a dimension arrow between centres. **Stock belt**: a belt loop with a tag. | 2 |
| Herringbone Gear | **Mounting holes** | **None**: a plain gear face. **goBILDA 16 mm (M4)**: a gear face with four holes on a square. | 2 |
| Lighten | **Material** | **Aluminum**, **Delrin**, **Eucaboard**, **PLA (3D print)**, **PETG (3D print)**: a small material swatch each (metal sheen, off-white plastic, brown board, printed layers in two plastic tints). | 2 |
| Lighten | **Strength** | **Default**, **Reinforced**, **Competition**: the same small pocketed plate with ribs getting thicker. | 1 |
| Lighten | **Style** | **Truss**, **Bearing anchors**, **Staggered**, **Voronoi**, **Honeycomb**, **Square Grid**, **Diamond Grid**, **Gear spokes**. Redraw the existing seven (the same subjects as the current icons described above) and add **Gear spokes**: a gear outline with 4 thick straight spokes from a round hub to a solid rim. Folder numbers, in this order: `resources/patterns/0` Truss, `1` Bearing anchors, `2` Staggered, `3` Voronoi, `4` Honeycomb, `5` Square Grid, `6` Diamond Grid, `7` Gear spokes. | 1 |
| Lighten | **Result** | **Sketch + through cut**: a pocket outline with a red cut arrow going through. **Sketch + depth cut**: the same with a shallow pocket and a floor. **Sketch only**: a dashed outline only. | 1 |
| Smart Hole | **Bearing** | 608, 6801, 6802, MR105, 8 mm REX flanged, 5 mm hex flanged | no icon (a picture of the selected bearing goes in PR instead, if wanted) |
| Standoff | **Part** | **1501 Standoff (6 mm, M4)**: a round standoff. **1106 Square Beam (8 mm)**: a square beam with end holes. | 1 |
| Bolt Pattern | **Pattern** | 14 presets: shown as **preset pictures** (section 6), not glyphs. A 16 px glyph can't show 20 holes. | PR set |
| Bolt Pattern | **Shape** | **Bolt circle**: holes on a circle. **Square**: 4 holes on a square. **Rectangle**: 4 holes on a rectangle. **Grid**: 3 x 3 holes. **goBILDA face**: two large holes with rows of small holes. | 1 |
| Centre Distance | **Drive** | uses the shared **profile** list. | 2 |
| Wheel Mold (2.0) | **Mold type** | **Peel-off**: a thin cup with a wheel inside. **Two-part**: a base plate plus an outer ring with screw tabs. | with TC9 |

### 4.3 Buttons and checkboxes

| where | item | glyph | priority |
|---|---|---|---|
| every dialog's footer | **Update preview** button | a circular refresh arrow over a small blue part | 1 |
| every dialog's footer | **Auto preview** checkbox | no glyph (Fusion checkboxes have none) | — |
| Smart Hole | **Use KTools sizes** button | an undo / reset arrow | 2 |
| Standoff / Smart Hole | **Flip direction** checkbox | a candidate for a Fusion-style flip button (two opposed arrows) if the engineer changes it to a button | 2 |

---

## 5. TC: tool clips (the hover picture for each command)

Shown when the user hovers over a KTools button, like the Extrude tooltip described above. Each clip is a before → after
moment in one frame: the grey part, with the new KTools geometry in blue. Light background, 3/4 view from above.

**Make TC1 first, hand it over on its own and wait.** The engineer checks its size and the `@2x` file inside Fusion.

| id | command | hover text today | show |
|---|---|---|---|
| TC1 | Pulley | Create an HTD timing pulley with clean filleted teeth. | A 22-tooth HTD 5 mm pulley in blue: 10 mm wide teeth, flanges both sides, 12 mm round bore (the defaults). |
| TC2 | Belt | Create a timing belt around two or three pulleys and up to two idlers. | Two grey pulleys with a blue toothed belt wrapped round them (2 Pulleys layout). |
| TC3 | Herringbone Gear | Create a complete herringbone gear in one step, with an optional mating gear at the right spacing. | A blue 24-tooth herringbone gear (30° helix, 12 mm wide, hex bore) meshing with a grey 48-tooth gear. |
| TC4 | Lighten | Pocket a flat part automatically around its holes, tuned to your material and strength level. | A grey flat plate with bolt holes, before and after: blue Voronoi pockets with rounded corners, and a ring kept around every hole. |
| TC5 | Smart Hole | Pick sketch points, choose the fastener and fit. KTools sizes the hole for 3D printing or CNC. | Sketch points on a grey plate turning into blue M4 counterbored holes; a small cutaway shows the pocket. |
| TC6 | Standoff | Place goBILDA standoffs or square beam between two plates, with screws and a shim where needed. | Two grey plates with blue round standoffs between them, M4 screws in each end, and one thin shim. |
| TC7 | Centre Distance | Draw the exact centre distance for a belt, chain or gear pair in a sketch. | A sketch line between two points, with the two pulley outside circles drawn and the distance labelled. Flat sketch view. |
| TC8 | Bolt Pattern | Stamp a motor, servo, hub or bearing hole pattern around a sketch point, sized for your process. | A sketch point on a grey plate with a blue Yellow Jacket motor pattern around it (PR9 values). |
| TC9 | Wheel Mold (2.0) | (text to come with its spec) | A blue straight-spoked wheel lifting out of a grey two-part mold. Wait for the Wheel Mold spec before drawing. |

---

## 6. PR: preset pictures (shown inside the dialog)

Fusion can't show a picture per dropdown item, so the dialog shows **one** picture below the list that changes
with the selected preset. Each picture must read on its own at 240 x 150 px.

- **View:** flat, face-on, the way the holes go into a plate.
- **Holes:** grey plate outline, blue holes, and a small cross at the centre (0, 0).
- **Labels:** one or two dimensions only (the circle diameter or the spacing), plus the screw size.
- **Coordinates:** mm, origin at the centre point, X to the right and Y up.
- **Hole sizes:** M4 holes are drawn Ø4.5 and M3 holes Ø3.4 (3D-print clearance). Centre hole diameters are given.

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

"608 bearing seat" gets no picture; the team may remove that preset.

Optional, priority 2: the same kind of picture for Smart Hole's **Bearing** list (a face-on and an edge-on bearing,
with its bore x OD x width), and for Standoff's **Part** list.

---

## 7. ST: per-setting hover pictures (2.0, "small pictures next to each setting")

Confirmed possible: Fusion's API lets **every dialog setting** have its own hover picture, shown when the user keeps
the mouse on the setting under its hover text, the same way Fusion's own settings work. Dropdown **items** can't have
a hover picture or hover text of their own: only the whole dropdown can.


Fusion's own dialogs show a small picture when you hover over some settings. These come after TC and PR. Each one
explains **one** setting at 300 x 200 px; most are close-ups cropped from a DG diagram. Draw the starred ones first:

- **Pulley:** Tooth width\*, Lip above teeth\*, Slope height, Slope angle\*, Flat thickness, Hub recess\*, Hub pilot\*, Fit allowance
- **Belt:** Place on, Wrap both runs\*, Model the teeth, Idler X/Y
- **Gear:** Module\*, Helix angle\*, Face width, Profile shift\*, Backlash, Pressure angle, Add mating gear\*
- **Lighten:** Rib width\*, Ring around holes\*, Border width\*, Corner radius\*, Extra cutter clearance, Smallest pocket, Pattern spacing\*, Pattern angle, Key holes\*, Key rib / ring width, Pocket depth
- **Smart Hole:** Hole, Depth, Head pocket\*, Pocket depth, Countersink\*, Angle
- **Standoff:** Holes\*, Shim when short by more than\*, Allow two parts end to end\*, Thread into each end\*
- **Centre Distance:** Start, Direction, Extra spacing\*, Draw outside circles
- **Bolt Pattern:** Rotation\*, Circle diameter, Square side, Pitch, 14 mm holes\*, Rows of 4 mm holes, Centre hole, Cut holes

Default values for every setting are in the **Appendix** at the end of this brief. Use them as the drawn values.

---

## 8. DG: concept diagrams (help docs)

Each diagram explains a group of settings. The setting names in quotes are exact dialog labels; use them as the labels.

| id | for | shows |
|---|---|---|
| DG1 | Pulley flanges | A half cross-section of a flanged pulley, labelled "Lip above teeth" (0.5 mm), "Slope height" (1.0 mm), "Slope angle" (55°), "Flat thickness" (0.5 mm) and "Tooth width" (10 mm). Small insets: round vs hex bore; "Hub pilot" (Ø14 x 2.5 mm step); "Hub recess" (Ø32 x 8 mm pocket). |
| DG2 | Belt layouts | One sheet with six small top views: 2 Pulleys; 2 Pulleys 1 Idler; 2 Pulleys 2 Idlers; 3 Pulleys; 3 Pulleys 1 Idler; 3 Pulleys 2 Idlers. Mark pulley 1 at the origin and pulley 2 along +X, with the X/Y of pulley 3 and the idlers measured from pulley 1. One extra panel shows "Wrap both runs" off vs on. |
| DG3 | Gear | (a) The herringbone helix angle (30°) seen from the face. (b) "Profile shift" 0 vs +0.5 on a small gear: the shifted tooth is fatter at the root. (c) The "Add mating gear" pair placed at the right spacing. (d) The "goBILDA 16 mm (M4)" mount: 4 holes on a 16 mm square. |
| DG4 | Lighten dimensions | A close-up of one pocketed corner of a plate, labelled "Rib width", "Ring around holes", "Border width" and "Corner radius", plus "Pattern spacing" and "Pattern angle" on the pattern. Inset: a "Key hole" with its wider ring and ribs (135 % rib, 150 % ring). |
| DG5 | Lighten strength | The same plate at "Default", "Reinforced" and "Competition" side by side, with the ribs getting thicker. Reference: the Lighten-on-gears look described above. |
| DG6 | Smart Hole fits | Six M4 cross-sections in one row, each labelled with its fit: Clearance Ø4.5; Tap Ø3.7; Heat-set insert Ø5.6 x 9.1 deep (brass insert ghosted); Counterbore Ø4.5 with a Ø8 x 4 deep pocket (screw head ghosted); Countersink Ø4.5 with a Ø9 cone at 90°; Press fit 608 bearing seat Ø22 x 7 (bearing ghosted). All are 3D-print sizes. |
| DG7 | Standoff stack-up | Side view of plate, standoff, shim and plate, with screws in both ends. Labels: "gap", "part length", "shim", "Thread into each end" (6 mm). Second panel: "Allow two parts end to end", with two standoffs joined by a set screw. Third panel: round 1501 (Ø6 mm) vs square 1106 (8 mm) stock. |
| DG8 | Bolt Pattern shapes | Five small flat views, one per "Shape": Bolt circle, Square, Rectangle, Grid, goBILDA face. Each shows the settings that shape uses: Holes + Circle diameter; Square side; Width + Height; Columns + Rows + Pitch; 14 mm holes + Rows of 4 mm holes. |
| DG9 | Dialog footer (every command) | The bottom of a KTools dialog: the "Auto preview" checkbox, the "Update preview" button and the info line under them. Show the flow: change a value → press Update preview → the blue preview appears. Draw it as a clean diagram, not a screenshot. |
| DG10 | Wheel Mold (2.0) | Exploded view of both mold types: Peel-off (thin cup, hollow window cores, REX boss, no screws) and Two-part (base plate with window cores and insert socket, outer ring with screw tabs). Wait for the Wheel Mold spec. |

---

## 9. 2.0 and later: slots to reserve

**Planned (written down by the team):**

| item | assets |
|---|---|
| Wheel Mold command | Tier A icon (section 3), TC9, DG10, the Mold type glyphs (section 4.2) |
| Pictures for each setting | the ST set (section 7) |
| Option icons on every visual dropdown | section 4 |
| Lighten "Gear spokes" style | in the Style list (section 4.2) |

**Candidates (confirm with the team before drawing):**

| item | assets |
|---|---|
| Vector (twisted-spoke) wheels in Wheel Mold | one more Mold glyph, a TC9 variant |
| KTools submenu in the Create menu | a small "K" mark (section 3) |
| Release / README art | a 1280 x 640 banner showing the eight icons on a Fusion-dark background, and a dark-and-light toolbar strip like the bottom of the approved sheet |
| Empty / error states | a small "nothing selected" picture for dialogs whose first input is a selection (Lighten, Smart Hole, Standoff, Bolt Pattern) |

---

## 10. Order of work and check-ins

1. **TC1 alone**, then stop. The engineer checks it inside Fusion.
2. **One tier B list** (Smart Hole **Fit**) plus the **Update preview** glyph, then stop. Check both at 16 px on dark and light.
3. All the other priority 1 option glyphs, TC2–TC8 and PR1–PR13.
4. DG1–DG9.
5. Priority 2 glyphs and the starred ST pictures.
6. Wheel Mold assets once its spec is approved; then any candidates the team picks.

## 11. What to hand back

1. One zip, `KTools-art.zip`, containing the PNGs at exactly the paths in section 2 (they mirror the add-in's folders) and their sources in `src/`.
2. `MANIFEST.md` at the top of the zip: one line per asset with id or slug, file, size, and "done" or "question".
3. A short report covering:
   - every `check` value you drew
   - PR3 and PR5 being identical
   - any value you needed but did not have
   - anything that did not read at 1x or 16 px
   - the Herringbone icon question (section 3)

---

## 12. Wiring notes (for the engineer; art agent, skip this section)

- **Option icons:** `commands/common.add_dd` creates every dropdown with `TextListDropDownStyle` and an empty icon.
  To get per-item icons, use `LabeledIconDropDownStyle` and pass a resource folder to each `listItems.add(name, selected, folder)`.
  `commands/lighten_cmd.py` `_styles()` already does this for the Style list; copy that. A good change is to give
  `add_dd` an optional `icons=` folder argument.
- **Gear spokes:** folder `resources/patterns/7`. `lighten_cmd._styles` indexes `lighten.MODES`, and Gear spokes is not
  in that list (it falls back to folder 0), so map it to `7`.
- **Update preview glyph:** `common.add_footer` calls `addBoolValueInput('update', 'Update preview', False, '', False)`.
  The 4th argument is the resource folder, so pass `resources/options/footer/update-preview`.
- **Tool clips:** set `TIP_IMAGE = 'toolclip.png'` on each command class. `common.Command.definition()` then sets
  `CommandDefinition.toolClipFilename`. Check TC1 in Fusion first: its size, and whether `@2x` is picked up (undocumented).
  If not, point it at the `@2x` file on high-DPI screens or ship one size.
- **Preset pictures:** add an `ImageCommandInput` under the Bolt Pattern dropdown and swap its image in `changed()`
  when the preset changes by setting `ImageCommandInput.imageFile` (re-adding the input doesn't refresh it).
  Fusion shows it at the image's actual size (`isFullWidth = True` centres it). Whether it uses `@2x` on Retina is
  undocumented: check in Fusion, then pick the file in code if needed. All dialogs use Fusion's default width (`DIALOG = None`), about 250 px.
- **Per-setting pictures:** supported. `CommandInput.toolClipFilename` is on the base class, next to `tooltip` and
  `tooltipDescription`, which `common.tip()` already sets. Extend `tip()` to set `toolClipFilename` when
  `resources/settings/<command>/<setting-slug>.png` exists. `ListItem` has no tooltip or tool clip.
- **Button-row choices:** Fusion's Extrude "Type" row is a `ButtonRowCommandInput`. It suits two- or three-way choices
  like Bore shape or Standoff Part, and uses the same tier B glyph folders.
- **Docs:** the DG and ST images go into `design/SETTINGS.md` (`tools/make_docs.py`) next to the matching settings.
  After any dialog change, regenerate `design/review/review.html`.

---

## Appendix: every dialog setting, its default and its hover text

Every setting in every KTools dialog, and what it does. This is the same text Fusion shows when you
hover over a setting. Defaults are what the dialog opens with; some change when you pick a part or preset.


### Pulley

Create an HTD timing pulley with clean filleted teeth.

| Setting | Default | What it does |
| --- | --- | --- |
| **Belt profile** | HTD 5mm | Tooth shape. Must match your belt: HTD 5 mm for most goBILDA and REV belts, HTD 3 mm for small, light drives. |
| **Teeth** | 22 | Number of teeth around the pulley. More teeth make a bigger pulley; the result line shows the outside, pitch and root diameters. |
| **Tooth width** | 10 mm | Height of the toothed part. Use the belt width plus about 1 mm, so a 9 mm belt gets 10 mm. |
| **Auto preview** | Off | Rebuilds the preview by itself after you pause typing. Off by default: on a slow computer, change everything first and press Update preview. OK always builds the full part either way. |
| **Update preview** |  | Shows a quick preview of the current settings. Gears preview with straight teeth, belts without teeth, and Lighten as pocket outlines; OK builds the full part. |

#### Bore

| Setting | Default | What it does |
| --- | --- | --- |
| **Shape** | Round | Shape of the centre hole. Hex locks onto a hex shaft with no set screw; round needs a hub, key or set screw. |
| **Size** | 12 mm | Size of the centre hole: the diameter for round, or the distance across flats for hex (8 mm for goBILDA REX, 5 mm for REV hex). |
| **Fit allowance** | 0.2 mm | Extra size added to the bore and hub cuts so parts slide together. About 0.2 mm for 3D prints, 0 to 0.05 mm for machined parts. |

#### Flanges (collapsed at first)

| Setting | Default | What it does |
| --- | --- | --- |
| **Add flanges** | On | Adds a rim on each side so the belt cannot walk off. Leave on unless another part already guides the belt. |
| **Lip above teeth** | 0.5 mm | How far the flange stands above the tooth tips before it starts to slope outwards. 0.5 mm is enough to start guiding the belt. |
| **Slope height** | 1 mm | Height of the sloped part of each flange. The slope gently pushes a wandering belt back onto the teeth. |
| **Slope angle** | 55 deg | Angle of the flange slope, measured from the pulley face. Lower is a gentler ramp; 55 degrees prints without supports. |
| **Flat thickness** | 0.5 mm | Thickness of the flat outer ring of each flange, after the slope. Thicker is stronger but makes the pulley taller. |

#### Hub and mounting (collapsed at first)

| Setting | Default | What it does |
| --- | --- | --- |
| **Mounting holes** | Simple | Four M4 holes on the goBILDA 16 mm square pattern, so the pulley bolts to a hub. Counterbore or Countersink hides the screw heads. |
| **Hub recess (32 x 8 mm)** | Off | Cuts a 32 mm wide, 8 mm deep pocket so a goBILDA hub sits inside the pulley instead of on its face. Needs a tall enough pulley. |
| **Hub pilot (14 x 2.5 mm)** | On | Cuts a 14 mm wide, 2.5 mm deep step that centres the pulley on the boss of a goBILDA hub. |

### Belt

Create a timing belt around two or three pulleys and up to two idlers.

| Setting | Default | What it does |
| --- | --- | --- |
| **Place on** |  | Optional. Pick two KTools pulleys, or one Centre Distance line, and the belt is measured and placed there. Leave empty to type the layout. |
| **Belt type** | HTD 5mm | Tooth profile of the belt. Must match the pulleys. |
| **Belt width** | 9 mm | Width of the belt across its back. Common sizes are 9 and 15 mm for HTD 5 mm. |
| **Layout** | 2 Pulleys | How the belt runs: around 2 or 3 pulleys, with or without idlers pressing on the back of the belt. |
| **Model the teeth** | On | On models every belt tooth. Off makes a plain band, which is much faster and fine for checking the layout. |
| **Auto preview** | Off | Rebuilds the preview by itself after you pause typing. Off by default: on a slow computer, change everything first and press Update preview. OK always builds the full part either way. |
| **Update preview** |  | Shows a quick preview of the current settings. Gears preview with straight teeth, belts without teeth, and Lighten as pocket outlines; OK builds the full part. |

#### Pulleys and spacing

| Setting | Default | What it does |
| --- | --- | --- |
| **Pulley 1 teeth** | 16 | Teeth on the first pulley. The belt is drawn with this pulley at the origin. |
| **Pulley 2 teeth** | 16 | Teeth on the second pulley, placed along X at the centre distance. |
| **Set spacing by** | Centre distance | Centre distance: you type the spacing and KTools finds the belt length. Stock belt: you type a belt you can buy and KTools finds the spacing. |
| **Centre distance** | 220 mm | Distance between the centres of pulley 1 and pulley 2. |
| **Belt teeth** | 104 | Teeth on the stock belt you will buy (the number on the packet, e.g. 104 for an HTD 5 mm 520 mm belt). |

#### Pulley 3 (from pulley 1)

| Setting | Default | What it does |
| --- | --- | --- |
| **Teeth** | 16 | Teeth on the third pulley. |
| **X** | 108 mm | Position of the third pulley, measured from pulley 1 along X. |
| **Y** | 20 mm | Position of the third pulley, measured from pulley 1 along Y. |
| **Wrap both runs** | Off | On: the belt wraps around pulley 3 on both runs. Off: pulley 3 touches only the near run. |

#### Idler 1 (from pulley 1)

| Setting | Default | What it does |
| --- | --- | --- |
| **Diameter** | 8 mm | Diameter of the first idler. Idlers ride on the smooth back of the belt to add tension or wrap. |
| **X** | 30 mm | Position of the first idler, measured from pulley 1 along X. |
| **Y** | 3 mm | Position of the first idler, measured from pulley 1 along Y. |

#### Idler 2 (from pulley 1)

| Setting | Default | What it does |
| --- | --- | --- |
| **Diameter** | 8 mm | Diameter of the second idler. |
| **X** | 186 mm | Position of the second idler, measured from pulley 1 along X. |
| **Y** | 3 mm | Position of the second idler, measured from pulley 1 along Y. |

### Herringbone Gear

Create a complete herringbone gear in one step, with an optional mating gear at the right spacing.

| Setting | Default | What it does |
| --- | --- | --- |
| **Module** | 1 | Tooth size. Bigger module means bigger, stronger teeth. Pitch diameter = teeth x module / cos(helix). 1 to 1.5 suits most printed robot gears. |
| **Teeth** | 24 | Number of teeth. Under about 14 teeth the teeth get undercut and weak; raise Profile shift under Advanced to fix that. |
| **Face width** | 12 mm | Total thickness of the gear, both halves of the herringbone together. |
| **Helix angle** | 30 deg | How steeply the teeth slant. 20 to 30 degrees is typical; more is smoother and quieter. Herringbone cancels the side push. |
| **Auto preview** | Off | Rebuilds the preview by itself after you pause typing. Off by default: on a slow computer, change everything first and press Update preview. OK always builds the full part either way. |
| **Update preview** |  | Shows a quick preview of the current settings. Gears preview with straight teeth, belts without teeth, and Lighten as pocket outlines; OK builds the full part. |

#### Bore

| Setting | Default | What it does |
| --- | --- | --- |
| **Shape** | Hex | Shape of the centre hole: Hex locks to a hex shaft, Round needs a hub or set screw, None leaves the gear solid. |
| **Size** | 8 mm | Size of the centre hole: diameter for round, across flats for hex. 8 mm hex suits goBILDA REX, 5 mm hex suits REV. |
| **Fit allowance** | 0.2 mm | Extra size added to the bore so the gear slides onto the shaft. About 0.2 mm for prints. |
| **Mounting holes** | None | Adds four M4 holes on the goBILDA 16 mm pattern so the gear bolts to a hub. |

#### Mating gear

| Setting | Default | What it does |
| --- | --- | --- |
| **Add mating gear** | Off | Also builds the gear it meshes with, placed at the exact centre distance and already turned into mesh. |
| **Teeth** | 48 | Teeth on the mating gear. Ratio = mating teeth / teeth; the result line shows it and the centre distance. |

#### Advanced (collapsed at first)

| Setting | Default | What it does |
| --- | --- | --- |
| **Pressure angle** | 20 deg | Angle of the tooth flanks. 20 degrees is the standard; only change it to match an existing gear. |
| **Profile shift** | 0 | Moves the teeth outwards to thicken small gears and stop undercut. Try 0.3 for gears under 17 teeth; 0 otherwise. |
| **Backlash** | 0.15 mm | Total play between meshing teeth, taken off each tooth. 0.1 to 0.2 mm for prints so they do not bind. |

### Lighten

Pocket a flat part automatically around its holes, tuned to your material and strength level.

| Setting | Default | What it does |
| --- | --- | --- |
| **Part** |  | Click the flat part to lighten, or the exact face to pocket. Holes already in the part are found automatically. |
| **Material** | Aluminum | Sets the minimum rib, ring and border sizes for that material and stock thickness. Filled in from the body material when it is known. |
| **Strength** | Default | How much material to keep. Default is the lightest, Reinforced keeps more, and Competition keeps the most meat around holes and between pockets. |
| **Style** | Bearing anchors | Pocket pattern. Truss makes triangles between holes; Voronoi and Staggered are organic; the grids repeat one cell. The list is sorted best first for this part. A gear face gets only Gear spokes: thick straight spokes between a solid rim and the hub. |
| **Result** | Sketch only | Sketch only draws the pockets so you can check them first. Sketch + through cut also cuts them out; Sketch + depth cut pockets to the depth below. |
| **Pocket depth** | 1.587 mm | How deep the pockets go with Sketch + depth cut. Leave at least 1 mm of floor under them. |
| **Key holes** |  | Optional. Pick bearing, shaft or main mounting holes: they get a thicker ring and direct ribs to the other holes. |
| **Auto preview** | Off | Rebuilds the preview by itself after you pause typing. Off by default: on a slow computer, change everything first and press Update preview. OK always builds the full part either way. |
| **Update preview** |  | Shows a quick preview of the current settings. Gears preview with straight teeth, belts without teeth, and Lighten as pocket outlines; OK builds the full part. |

#### Fine tune (collapsed at first)

| Setting | Default | What it does |
| --- | --- | --- |
| **Pattern spacing** | 42 mm | Distance between pattern cells. Smaller makes more, smaller pockets; larger makes fewer, bigger ones. 40 to 45 mm suits a typical arm. |
| **Pattern angle** | 0 deg | Rotates the pattern. Line the ribs up with the main load, for example along an arm. |
| **Variation** | 0 | Picks a different but equally valid layout. 0 lets KTools choose; try 1, 2, 3 to see alternatives. |
| **Rib width** | 3.75 mm | Width of the ribs left between pockets. Wider is stiffer and heavier. |
| **Ring around holes** | 4 mm | Width of the solid ring kept around every hole. Wider spreads bolt and bearing loads. |
| **Border width** | 4.5 mm | Width of the solid band kept along the outside edge of the part. On a gear it is measured from the tooth roots, and is never less than one tooth depth. |
| **Corner radius** | 1.8 mm | Radius of the pocket corners. Must be at least your cutter radius; larger corners are stronger and cut faster. |
| **Extra cutter clearance** | 1.5 mm | Extra width added to the narrowest pocket so your cutter fits with room to spare. Pockets narrower than the cutter are dropped. |
| **Smallest pocket (mm², 0 = auto)** | 0 | Pockets smaller than this area are left solid, since they save little weight. 0 picks a size from the cutter automatically. |
| **Key rib width (%)** | 135 | Width of ribs that touch key holes, as a percentage of the normal rib width. 135% makes them about a third wider. |
| **Key ring width (%)** | 150 | Width of the ring around key holes, as a percentage of the normal ring. 150% makes it half again as wide. |
| **Density (g/cm³)** | 2.7 | Material density, used only for the weight estimate in the result line. 2.70 for aluminium, 1.41 for Delrin, 1.24 for PLA. |

### Smart Hole

Pick sketch points, choose the fastener and fit. KTools sizes the hole for 3D printing or CNC, and remembers any size you change.

| Setting | Default | What it does |
| --- | --- | --- |
| **Points** |  | Pick sketch points on the face of the part. One hole is made at each point. |
| **Fastener** | M4 | Screw size. Sets the clearance, tap, insert and head sizes. |
| **Fit** | Clearance | What the hole is for: Clearance (bolt passes through), Tap (screw cuts its own thread), Heat-set insert, Counterbore (socket head sits below the surface), Countersink (flat head sits flush), or Press fit (bearing). |
| **Bearing** | 608 (8 x 22 x 7) | Bearing or bushing to press in. The seat is sized from its outside diameter and depth. |
| **Made by** | 3D print | How the part is made. 3D printed holes come out small, so they get bigger sizes. Laser and CNC share the same sizes. |
| **Auto preview** | Off | Rebuilds the preview by itself after you pause typing. Off by default: on a slow computer, change everything first and press Update preview. OK always builds the full part either way. |
| **Update preview** |  | Shows a quick preview of the current settings. Gears preview with straight teeth, belts without teeth, and Lighten as pocket outlines; OK builds the full part. |

#### Sizes

| Setting | Default | What it does |
| --- | --- | --- |
| **Hole** | 4.5 mm | Diameter that will be cut. Change it to suit your printer or inserts; with Remember on, KTools uses your size next time. |
| **Depth** | 5 mm | How deep the hole goes. If the part is thinner than this, the hole goes all the way through. |
| **Head pocket** | 8 mm | Diameter of the pocket for the screw head. |
| **Pocket depth** | 4 mm | Depth of the pocket for the screw head. A little more than the head height so it sits below the surface. |
| **Countersink** | 9 mm | Diameter of the cone at the surface. A little more than the flat head, so the head sits flush. |
| **Angle** | 90 deg | Angle of the cone: 90 degrees for metric flat heads, 82 degrees for inch (#10) screws. |
| **Remember my sizes** | On | Saves sizes you change, just for you, in my_sizes.json in your user folder. KTools updates never overwrite them. Bolt Pattern uses them too. |
| **Use KTools sizes** |  | Forgets your saved sizes for this fastener, fit and process and goes back to the KTools sizes. |

#### Options (collapsed at first)

| Setting | Default | What it does |
| --- | --- | --- |
| **Flip direction** | Off | KTools tries both directions on its own. Use this only if a hole still goes the wrong way. |

### Standoff

Place goBILDA standoffs or square beam between two plates, with screws and a shim where needed.

| Setting | Default | What it does |
| --- | --- | --- |
| **Holes** |  | Click the round edge of each hole on one plate. KTools looks straight out from each hole to the next plate and measures the gap there. |
| **Part** | 1501 Standoff (6 mm, M4) | goBILDA 1501 standoffs (6 mm round, M4 thread in each end) or 1106 square beam (8 mm). Lengths come from config/hardware.json. |
| **Flip direction** | Off | KTools uses the nearer plate. Turn this on if the hole has a plate on both sides and you want the other one. |
| **Auto preview** | Off | Rebuilds the preview by itself after you pause typing. Off by default: on a slow computer, change everything first and press Update preview. OK always builds the full part either way. |
| **Update preview** |  | Shows a quick preview of the current settings. Gears preview with straight teeth, belts without teeth, and Lighten as pocket outlines; OK builds the full part. |

#### Fit (collapsed at first)

| Setting | Default | What it does |
| --- | --- | --- |
| **Shim when short by more than** | 0.5 mm | A part is never longer than the gap. If it is short by less than this, the screw pulls the plates together. Short by more, KTools adds a printed shim to fill the rest. |
| **Allow two parts end to end** | Off | Lets KTools put two parts end to end (joined with an M4 set screw) when one part is too short or a pair fits better. |
| **Thread into each end** | 6 mm | How far each screw goes into the end of the part. KTools picks the longest stock screw that does not go deeper; on short parts it stops before the two screws meet. |

### Centre Distance

Draw the exact centre distance for a belt, chain or gear pair in a sketch. Pick the line again to edit it.

| Setting | Default | What it does |
| --- | --- | --- |
| **Start** |  | Sketch point at the centre of the first pulley, sprocket or gear. Pick an existing KTools line to edit it. |
| **Direction** |  | Optional line that sets the direction to the second centre. Without it, KTools uses the sketch X axis. |
| **Drive** | HTD 5mm | What connects the two parts: a belt type, #25 chain, or a gear pair. Sets which formula is used. |
| **Teeth at start** | 16 | Teeth on the part at the start point. |
| **Teeth at end** | 36 | Teeth on the part at the other end. |
| **Belt teeth** | 104 | Teeth on the stock belt you will buy, or links in the chain (must be even). KTools finds the spacing that fits it exactly. |
| **Module** | 1 | Gear tooth size; must match the gears. Same meaning as in Herringbone Gear. |
| **Helix angle** | 30 deg | Helix angle of the gears; 0 for spur gears. Same meaning as in Herringbone Gear. |
| **Extra spacing** | 0 mm | Added to the exact distance: about 0.1 mm for a printed gear pair, or a little belt tension allowance. |
| **Draw outside circles** | On | Also draws the outside circles, so you can check that the parts clear the frame and each other. |
| **Auto preview** | Off | Rebuilds the preview by itself after you pause typing. Off by default: on a slow computer, change everything first and press Update preview. OK always builds the full part either way. |
| **Update preview** |  | Shows a quick preview of the current settings. Gears preview with straight teeth, belts without teeth, and Lighten as pocket outlines; OK builds the full part. |

### Bolt Pattern

Stamp a motor, servo, hub or bearing hole pattern around a sketch point, sized for your process.

| Setting | Default | What it does |
| --- | --- | --- |
| **Centre** |  | Sketch points where patterns go. One pattern is placed at each point. |
| **Pattern** | goBILDA Sonic Hub (16 mm pattern) | Ready-made hole patterns for motors, hubs, goBILDA channel and grid, servos and bearings. Pick one, then adjust it under Layout. |
| **Rotation** | 0 deg | Turns the whole pattern around its centre. |
| **Auto preview** | Off | Rebuilds the preview by itself after you pause typing. Off by default: on a slow computer, change everything first and press Update preview. OK always builds the full part either way. |
| **Update preview** |  | Shows a quick preview of the current settings. Gears preview with straight teeth, belts without teeth, and Lighten as pocket outlines; OK builds the full part. |

#### Layout

| Setting | Default | What it does |
| --- | --- | --- |
| **Shape** | Square | Layout of the holes: a circle, square, rectangle, grid, or a goBILDA channel face. |
| **Holes** | 4 | Number of holes around the circle. |
| **Circle diameter** | 32 mm | Diameter of the circle the hole centres sit on. |
| **Square side** | 16 mm | Side length of the square the four holes sit on. |
| **Width** | 24 mm | Width of the rectangle the four holes sit on. |
| **Height** | 24 mm | Height of the rectangle the four holes sit on. |
| **Columns** | 3 | Number of holes across. The goBILDA grid uses an 8 mm pitch. |
| **Rows** | 3 | Number of holes up. The goBILDA grid uses an 8 mm pitch. |
| **Pitch** | 8 mm | Distance between neighbouring holes in the grid. 8 mm for goBILDA. |
| **14 mm holes** | 2 | 14 mm bearing holes along the face, 24 mm apart, as on goBILDA channel. |
| **Rows of 4 mm holes** | 5 | Rows of 4 mm holes across the face on the 8 mm grid: 5 for a full channel face, 3 for the mini channel. |
| **Centre hole** | 14 mm | Hole in the middle of the pattern, for a shaft or motor boss. 0 for none. |

#### Holes

| Setting | Default | What it does |
| --- | --- | --- |
| **Cut holes** | On | On cuts real Smart Holes at every point. Off only draws the points and circles, for you to use later. |
| **Fastener** | M4 | Screw size for the holes. |
| **Fit** | Clearance | What the holes are for: Clearance, Tap, Heat-set insert, Counterbore or Countersink. Sizes match Smart Hole, including your saved sizes. |
| **Made by** | 3D print | How the part is made. 3D printed holes get bigger sizes; Laser and CNC share the same sizes. |
