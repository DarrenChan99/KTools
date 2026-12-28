# KTools handoff

Current state of the KTools Fusion add-in, for whoever (person or agent) picks it up next.
Read this first, then `design/README.md` for the rest of this folder.

## What KTools is

A Fusion (Autodesk Fusion 360) Python add-in for FTC team 23346 (Kalipso). Fourteen commands, thirteen released:

| Command | Where | What it does |
| --- | --- | --- |
| Pulley | Solid tab > KTools | HTD 3/5 mm pulley, filleted teeth, flanges, bore, goBILDA hub holes |
| Belt | Solid tab > KTools | Timing belt around 2 or 3 pulleys and idlers, as one body; can build from a Centre Distance line |
| Herringbone Gear | Solid tab > KTools | Whole herringbone gear in one command, optional mating gear placed in mesh |
| Lighten | Solid tab > KTools | Automatic pockets on a flat part, by material and strength level, several pattern styles. Action: Delighten makes any plate solid again |
| Smooth | Solid tab > KTools | Fillets on every corner of plates and prints, each sized for its strength and weight |
| Smart Hole | Solid tab > KTools | Hole sized by fastener, fit and process; remembers each user's sizes |
| Standoff | Solid tab > KTools | goBILDA 1501 standoffs or 1106 square beam between two plates, by part number, jointed in place |
| Parts Library | Solid tab > KTools | goBILDA parts: search panel, double-click to add |
| Design Review | Solid tab > KTools | Checks the design for overlaps, tight gaps, thin spots, wrong holes and loose parts, in a panel |
| Laser Sheet | Solid tab > KTools | Flat parts packed onto a piece of wood around what is already cut out, one DXF for LightBurn |
| CNC Plate | Solid tab > KTools | Aluminum plates arranged on a sheet in a new file, toolpaths made, one checked cut file per bit in Downloads |
| Wheel Mold | Solid tab > KTools | Two-part (screwed ring) or peel-off mold around any wheel body, with a cast-in gear insert (unreleased) |
| Centre Distance | Sketch > Create > KTools | Exact centre distance for belts, chain or gears, drawn as an editable sketch line |
| Bolt Pattern | Sketch > Create > KTools | goBILDA, motor, servo and custom patterns, cut as Smart Holes |

The team: own CNC router, mostly 3D printing. Stock: Delrin, aluminium, Eucaboard ("euchre board"),
PLA/PETG; plates mostly 3.175 mm, some 2.6 mm. goBILDA hardware first, REV second.

## Version history

- **1.0.1** (team's own build): Pulley, Belt, Lighten. Ran in Fusion and mostly worked.
- **1.1.0**: cleaned-up dialogs (no logo, grouped inputs, one result line); new Herringbone Gear, Smart Hole,
  Centre Distance, Bolt Pattern; Fusion-style icons; goBILDA presets.
- **1.2.0** (not run in Fusion):
  - Smart Hole remembers sizes per user (`my_sizes.json` in `%APPDATA%\KTools` or
    `~/Library/Application Support/KTools`), has a Countersink fit, and a Laser process that shares CNC sizes.
  - All dialogs wait for a pause in typing before previewing (`DELAY` on each command, shared code in
    `commands/live.py` and `commands/common.py`).
  - Icons for Pulley, Belt, Gear, Lighten and Centre Distance come from the approved sheet
    (`resources/icons_src/art/sheet.png`); Smart Hole and Bolt Pattern are drawn by `tools/icons.py`.
  - Hover help on every input (`commands/help_text.py`), also written to `design/SETTINGS.md`.
  - Lighten style names have no number prefixes; Bolt Pattern opens with Layout expanded.

- **1.2.0, added before release**: Lighten on gear faces.
  - `core/radial.py` detects a round outline with teeth (top face of a herringbone, spur gear, sprocket,
    pulley flange with teeth) by its centre, root and tip radii and tooth count.
  - Team decision: gears get **one style only, "Gear spokes"**: always four wide straight beams
    (half width = rib width + 7.5% of the rim radius) crossing at the centre, inside a solid rim. The rim is at least the border and at least 1.2 tooth depths below
    the tooth roots. A round hub wraps the bore (round, hex, D) where it is wider than the beams. Four evenly spaced
    mounting holes turn the beams onto them and are covered by them; other bolt circles near the bore join the hub. The style list shows only Gear spokes for a gear; any other style
    asked for is ignored. Do not add fancy patterns for gears.
  - Everything that is not a gear (plates, arms, plain round discs) goes through the old code path:
    checked identical, pocket for pocket, against the previous commit for every style and level.
  - Too small a gear raises a clear "Not enough room" message giving the rim, hub and band sizes.
  - Preview of all three levels on three gears: `design/review/gear-lighten.png`.

- **1.3.0** (released 2026-12-21, not yet run in Fusion): preview on demand (spec `design/preview-button-spec.md`, plan `design/preview-button-plan.md`).
  - Every dialog ends with **Auto preview** (off by default until after 1.6.1), an **Update preview** button and the info line
    (`common.add_footer`). With Auto off an edit builds nothing; the info line says to press Update preview.
    Auto on brings back the 1.2.0 typing timer. The preview decision lives only in `common._Preview`; commands
    no longer override `wants_preview`.
  - Previews are simplified: Gear is a straight extrude (no twisted sweep or mirror), Lighten draws pocket
    outlines without cutting, Belt stays a plain band. The info line ends with "Preview 0.8 s".
  - OK always runs the full build (`isValidResult` is always False). This fixes a 1.2.0 bug: OK kept the
    preview, so belts lost their teeth, Smart Hole sizes were not saved and warning boxes never showed.
  - Fixed: checkboxes were treated as typed fields (`BoolValueCommandInput` matched `ValueCommandInput`), so
    they waited for the typing timer.
  - Speed: the Python geometry takes 0.1-0.5 s (measured); the time on slow laptops is Fusion features,
    which previews now mostly skip.
  - New **Standoff** command (spec `design/standoff-spec.md`, plan `design/standoff-plan.md`). Pick round
    hole edges on one plate; rays beside each hole find the facing plate. `core/standoff.py` picks the
    longest goBILDA part not longer than the gap; short by more than 0.5 mm (editable) adds a printed shim.
    Screws are the longest stock M4 that fits. Bodies are simple stand-ins (cylinder or square prism, screw,
    shim) made with `TemporaryBRepManager` in one base feature, in a new `Standoffs` component.
    Stock lengths are from gobilda.com (2026-12-20) in `hardware.json` `standoffs` and `screws`.
    Icon: the approved "Drilled beam" card (`resources/icons_src/art/standoff-card.png`), cut with the
    `tools/icons_from_art.py` matte; not drawn by `tools/icons.py`.

- **1.4.0** (released 2026-12-21): the art pack (`~/Downloads/KTools-art.zip`, brief
  `design/art-brief/KTools-art-brief.md`; the art agent's notes and SVG/Blender sources are in `design/art-src/`).
  - Tool clips `resources/<icon>/toolclip.png` (+ `@2x`) for the eight released commands. `Command.TIP_IMAGE`
    now defaults to `toolclip.png` and is used only if the file exists (Wheel Mold's is a real generated mold, `design/art-src/mold_toolclip.py`).
  - Option glyphs in `resources/options/<list>/<slug(item)>/` (16, 32 px, each with `@2x`). `common.add_dd(...,
    icons='fit')` switches a list to `LabeledIconDropDownStyle`; `common.slug()` turns an item label into the folder
    name. On import the art agent's slugs for two Standoff parts and three presets were renamed to `slug(label)`, so
    the code has a single naming rule. Renaming a list item means renaming its folder; `check_dialogs.py` fails if
    any item of a pictured list has no folder.
  - Lighten styles `resources/patterns/0`-`7` redrawn (old mint-on-navy set and its unused 24/48/64 px files
    removed); `7` is Gear spokes.
  - Update preview button has the refresh glyph (`resources/options/footer/update-preview`).
  - Bolt Pattern: an `ImageCommandInput` (`pic`) under Pattern shows `resources/presets/pattern/<slug>.png`
    and is hidden for presets without one (608 bearing seat). It follows the preset, not later edits to the
    Shape or numbers.
  - Diagrams DG1-DG9 in `design/img/`, shown in `design/SETTINGS.md` (`tools/make_docs.py` `DIAGRAMS`).
  - Wheel Mold stays off the toolbar (`MoldCommand.RELEASED = False`) until its build has run in Fusion; it is
    still built by the checks and the review page.
  - Not delivered yet: per-setting hover pictures (ST), priority-2 glyphs (belt profile, material, set spacing
    by, gear mounting), Wheel Mold icon variants, TC9 and DG10.

- **After 1.4.0 (first Fusion run, 2026-12-21)**: Lighten failed on OK with "Select a flat part" (help code
  182419C1). `_generate` re-checked the part pick after creating its sketch, and by then Fusion had dropped
  the dialog's selection. Every pick is now read and checked before the model changes (Lighten, and Centre
  Distance's Direction pick when editing a line); `check_dialogs.py` simulates the dropped pick. Rule for new
  commands: read all selections at the top of `execute`. The log's version now comes from `KTools.manifest`
  (it said 1.3.0 in 1.4.0). Released as 1.4.1. Fusion test plan for an MCP agent: `design/FUSION-TEST-HANDOFF.md`;
  its reports land in `design/test-reports/`.

- **Fixes from the first Fusion test report** (`design/test-reports/fusion-2026-12-21.md`, released as 1.4.2, not run in Fusion):
  - Lighten: no progress dialog or `adsk.doEvents()` inside execute (suspected cause of the crash on OK).
    Through cut is a fixed distance past the body's bounding box, not Through All ("No target body" on gears).
    `common.check_health()` raises when a feature comes out unhealthy; `cut_loops` uses it and the same
    bounding-box distance. Gear hint text fixed. Savings use the body's real density; unknown materials say so
    (`lighten.match_material`).
  - Smart Hole / Bolt Pattern: `body_of_sketch(sketch, point)` falls back to `findBRepUsingPoint` when
    `referencePlane` throws "need to roll timeline back".
  - Centre Distance edit: re-creates a free start point deleted with its old line.
  - Info line uses `formattedText` (raw `<br>` showed). Update preview has no label, its words are on the button.
    Dialogs get a 300 x 200 minimum size (`common.MIN_DIALOG`).
  - `fits.guess_process` matches short codes as whole words ("Plated" is not PLA).
  - Gears sometimes rendered see-through: cause unknown (KTools sets no opacity). `common.opaque()` forces the
    component and bodies to opacity 1 and logs any override it finds. Ask the tester to read
    `body.opacity`, `visibleOpacity`, appearance, and whether Preferences > Active Component Visibility is on.
  - Lighten Bearing anchors kept fewer bolt-hole-to-hub ribs at higher Strength (4/3/2): `delaunay_styles.ribs()`
    now tries hole-to-hole ribs before rim-anchor ribs, so the angle filter drops the rim rib instead
    (test `test_bearing_anchors_keep_hole_to_hub_ribs_at_every_strength`). Staggered and Voronoi may have the same
    load-path loss at higher strength; not yet judged (needs a connectivity check that follows ribs via junctions).
  - Staggered and Voronoi checked for the same loss (120 x 60 plate, ribs leaving each corner hole): Voronoi leaves
    one of four without a rib at Competition only. Staggered at Reinforced and Competition, and Truss at Default and Reinforced, leave some
    corner holes held only by the solid plate corner. Not changed: it is a pattern choice, and Bearing anchors is the
    style for bolted plates. No strength analysis was run.
  - Belt teeth were half a pitch off the pulley grooves. `belt.build(groove=)` now puts a tooth in a groove of pulley 1,
    using the real rotation of picked pulleys; the result line gives the turn that meshes pulley 2
    (`belt.mesh_turn`). A belt on a Centre Distance line assumes the pulley groove is square to the line.
  - **Standoff rebuilt** (top of `design/standoff-spec.md`): real goBILDA shapes, one component per
    length, named by size since 2026-12-21 (`standoff.name`; unreleased, not run in Fusion) with the goBILDA number as Part Number, rigid as-built joints; no screws or shim. `check_dialogs.py` runs the build against a stand-in scene.
    Not run in Fusion; check first: `asBuiltJoints.createInput(occ, plate, None)`, `isGroundToParent`, the 0.001 mm
    drill-tip cone, and build time of long square beams (two booleans per 8 mm).

- **1.4.3** (released 2026-12-21, not run in Fusion): README rewritten as a front page; the long tool notes moved to `design/GUIDE.md` and
  the version notes to `CHANGELOG.md` (add new versions there). README pictures come from `tools/readme_art.py`, drawn from
  `core/`. The Standoff hover picture (`design/art-src/standoff_toolclip.py`, edits the original Blender scene) and DG7
  (`tools/dg7.py`) no longer show screws or a shim, and DG7 is back in SETTINGS.
  Lighten: Square Grid and Diamond Grid removed (team request), so Gear spokes is now icon folder `5`; Gear spokes
  redrawn as four wide beams (was 2 x rib width, with a count that changed with size and a bump at each bolt).

- **1.4.4** (released 2026-12-21, not run in Fusion): performance steps 1 and 2, and tidy output.
  - Lighten: `core/field.py` works on whole rows and inlines `prim_eval`; retries share one mapped part (`shared` in
    `lighten._generate`); `LightenCommand.solved` keeps the last layout. `tools/golden.py` compares every result bit for bit with
    a released version: run it after any change to `core/`, and keep the order of arithmetic when speeding things up.
  - `common.draw_loop` runs splines through existing sketch points instead of merging (falls back to merging).
  - Standoff: ray hits are kept while the dialog is open (`_rays`); OK always measures afresh.
  - `common.tidy()` runs after every OK: hides sketches in new components and makes one collapsed timeline group, named after the new
    component(s) or the command. A run with one step gets no group. Commands only need `common.new_component` and `common.label`.
  - Pulley, belt and gear go into the active component (`common.active_parent`); a linked file falls back to the top level.
    Standoff parts stay in the top level because they are jointed to both plates.
  - Pass the position to `new_component`; do not set `transform2` afterwards (that leaves a position to capture or revert).
  - Check first in Fusion: the group is made on OK and undoes in one step; a belt on two pulleys inside an active, moved component
    lands on them; the mating gear sits at the centre distance; gear teeth close with shared spline points.

- **1.5.0** (released 2026-12-21; adding parts, their names and colors, and By distance were tried in Fusion by the user, the rest was not):
  - **Parts Library** (spec `design/parts-library-spec.md`): a palette that searches goBILDA parts (REV left out for now: `SHOPS` in
    `tools/parts_catalog.py`) and adds them beside the design (no joints: team decision). First run in Fusion 2026-12-21: adding works;
    outlines, colors, names and timeline position were fixed after it; the user confirmed names and colors, the rest is not reported yet. **Fusion panels are Chromium 122
    (Qt WebEngine 6.8.3)**: check panel CSS there (PySide6 6.8.3 is the same engine), not in a current browser. Test
    plan PL1-PL6 in `design/FUSION-TEST-HANDOFF.md`. Checks: `tests/test_parts.py`, `parts_library()` in `check_dialogs.py`,
    `node tools/check_search.cjs`. Fusion calls to check first: the palette page loads and `fusionSendData` answers;
    `importToTarget2` from a custom event gives exactly one new occurrence; `initialTransform` on an import, after rolling the timeline to before it, leaves nothing to capture. Hover picture and
    `design/readme/parts-library.webp` are rendered from goBILDA's own STEP files with KTools' colors: `design/art-src/parts_library/`.
  - First Fusion run of 1.4.4 failed at startup (`addCommand`: "InternalValidationError : res"), most likely because an older copy
    was still loaded. `KTools._clear()` now removes leftover buttons before adding ours. The user's gear screenshot with no
    collapsed group probably came from the old copy, so the 1.4.4 timeline group is still unconfirmed.
  - **Editable timeline icons** (`commands/icon.py`): Gear, Pulley, Belt and Lighten cuts become one icon that reopens the dialog.
    `Steps` makes the steps and, on an edit, changes the same ones in place; `Part` is the icon being edited; `settings`/`fill` save and
    restore every input. A command opts in with `EDITABLE = True` and calls `steps.finish()`. If Fusion refuses the icon, the run falls back
    to the timeline group. Standoff, Smart Hole and Bolt Pattern stay as they are. `python3 tools/check_editing.py` runs make, edit and
    re-edit against a stand-in timeline that enforces the rules listed at the top of `icon.py`.
  - Proven in real Fusion only by `tools/GearIconTest` (throwaway, not in the repo or the zip): make, icon, double-click, width edit, teeth edit.
    `icon.py` itself has not run in Fusion. Check first: swapping an extrude's or revolve's profile, turning a step on or off in an edit, the
    hidden part during an edit preview comes back after Cancel, Lighten finding its face again, reopening a saved file.
    The API is an Autodesk preview that they say not to ship; the user chose to go ahead after being told a Fusion update could break it.
  - Smart Hole did not open in Fusion and Centre Distance had the same bug: `CommandInput.name` is read-only. Fixed; `check_dialogs.py`
    now fails on it.
  - **By distance** (approved 2026-12-21, mock-up `design/distance-ratio-ui.html`): `core/drive.py` finds tooth counts for a
    distance and ratio, `commands/pair.py` holds the dialog fields, picked holes, positions and pair edits. Gears are exact
    because the helix angle (15 to 35 degrees) takes up the remainder. Belts have their own exact distance: typed distance
    moves the pulleys there, picked holes keep them on the holes and the info line says how loose or tight the belt is.
    More than 0.1 mm off (`drive.NEAR`) gets a "Check".
  - A pair shares an ID (component attribute `KTools/pair`, and `extra` in each icon) and every icon stores the same settings.
    An edit finds the others, changes them all, then `pair.settle` moves the second part and the belt along the line between
    the first two. It leaves parts with joints or several copies where they are and tells the user the distance.
    A single part cannot be turned into a pair by editing. A pulley pair's belt opens the Pulley dialog.
  - The second pulley's teeth are turned so the belt meshes with both; `turn` in its `pulley` attribute tells Belt.
  - **Existing timelines** (`common.Place`): users of 1.4.3 reported their history showing up or going missing after a
    gear. Not reproduced. Fusion's "Hide all inactive features" shows only the active component's history, and 1.4.3
    always built at the top level, moved the mating gear afterwards and left loose steps; 1.4.4 changed those three.
    Every run now also restores the active component, and an edit restores a rolled-back marker and closed groups.
  - `tools/GearIconTest` has done its job and no longer matches the code. Delete it once the icons are confirmed in Fusion.

- **1.5.1** (released 2026-12-21): Parts Library hover picture, README and guide picture. The button now goes through
  `common.Command.definition`; `opener()` decides what a click does. Not run in Fusion.

- **1.6.0** (released 2026-12-21, on the user's word that Design Review, CNC Plate and Laser Sheet work): three new tools, Standoff names by size, fresh code
  after Stop and Run. Not all of tests DR, C and L in `design/FUSION-TEST-HANDOFF.md` were done, and nothing has been cut. The user reports bugs as they come.
  Wheel Mold is in the code but hidden.
- **1.6.1** (released 2026-12-21): new README and hover pictures for those three tools, nothing else.
- **1.7.0** (released 2026-12-23, not run in Fusion): the items below, `config/team_parts.json` (two robots, `design/test-reports/parts-usage-2026-12-22.md`), and CNC Plate no longer refuses good hole files (`design/cnc-plate-spec.md`, third run).
- **Design Review one by one, 1.7.0** (2026-12-22, not run in Fusion): card with Previous and Next, parts colored in the view with custom
  graphics (`design/design-review-spec.md`; tests DR9 and DR10). Check first: the colors sit exactly on moved copies, and Undo.
- **Parts Library sizes, 1.7.0** (2026-12-22): the STEP files are at the right scale (`design/parts-library-spec.md`, Scale), and the panel now
  shows each part's size (test PL9). Still failing in Fusion on 1.6.1 (log, 2026-12-22): setting the position of a first import ("Associated
  feature is invalid"), so the position is captured instead, and the timeline group ("dcFeature").
- **Smooth, 1.7.0** (2026-12-23, not run in Fusion; spec `design/smooth-spec.md`, tests S1-S9): `core/smooth.py` chooses corners and sizes,
  `commands/smooth_cmd.py` reads the solids and makes one native fillet per body. `tools/check_smooth.py` runs the real command on OpenCascade
  solids (`pip install cadquery-ocp`; `tools/occ_fusion.py` is the stand-in) and draws before and after pictures if given a folder. Check first:
  S2, because how tight Fusion's G2 curve is decides plate corner sizes. The strength shares are starting values, not calibrated on real parts.
- **Auto preview, 1.7.0**: it starts on in the quick tools (Belt, Lighten, Smooth, Smart Hole, Standoff, Bolt
  Pattern, Centre Distance) and off in Pulley, Herringbone Gear and Wheel Mold (`common.add_footer(..., auto=False)`). Team decision:
  tools that rebuild a whole part wait for Update preview. Tests L12, L14 and L15.
- **Parts Library by use, 1.7.0**: stars on single sizes, **Used most** on the start page, and use before best sellers
  in searches and sizes (`design/parts-library-spec.md`). `config/team_parts.json` was made by a Fusion agent from two of five
  planned robots (`design/handoffs/parts-usage-handoff.md`); piece counts of motors and pods are too high, the ranking is usable. U1-U6 are not done. Checks: `tools/check_search.cjs`, `tests/test_parts.py`,
  `tests/test_team_parts.py`; the panel was also clicked through in Chrome, not in Fusion's Chromium 122.
- **1.8.0** (released 2026-12-27, not run in Fusion): **Lighten picks and Delighten.** Users saw pockets on the wrong plane. Cause: picking a whole body used the
  largest flat face (`_plate_face`), so a plain plate gave its bottom and a pocketed plate always its back. `picked_face` in
  `commands/lighten_cmd.py` now uses the click point (`Selection.point`), then the camera, then the largest face. `_reach` measures the wall
  with rays so a through cut spares the far wall of a tube; `_thickness` takes the nearest large face behind (Smart Hole uses it too).
  Known gap: Lighten does not see blind holes or pockets on the far side, so a through cut can run into them.
  Delighten is an Action in the Lighten dialog, not a button (user: keep it compact). `commands/delighten.py` deletes pocket faces and lets Fusion heal (`deleteFaceFeatures`), all in one step, else one by one.
  `tools/check_delighten.py` runs both actions on OpenCascade solids; pictures come from `design/art-src/delighten_art.py` and `lighten_results.py`. Not run in Fusion: tests L16-L18 and D1-D5.

## Not verified

1.4.1 had one test run inside Fusion (`design/test-reports/`), mostly without real dialogs. The 1.4.2 fixes and the 1.4.3 and 1.4.4 changes have not run in Fusion. For 1.3.0 check first: the Update preview push button
(`addBoolValueInput(..., False, ...)`) fires a preview; the gear straight-extrude preview; and that
`TextBoxCommandInput.formattedText` reads back the info line. Agents cannot run Fusion; everything here is tested
with plain Python and a stand-in for Fusion's input API. Expect first-run fixes. Riskiest Fusion calls:
the gear's twisted sweep (falls back to a loft), Centre Distance's sketch text, countersink holes
(`createCountersinkInput`), the sketch panel id `SketchCreatePanel`, and the custom-event preview timer
now used by every dialog. For 1.4.0 check first: the hover tool clip shows at all and whether Fusion uses
the `@2x` file; the 240 px Bolt Pattern picture fits the default dialog width (about 250 px) and changing
`imageFile` swaps it; the `LabeledIconDropDownStyle` lists show their glyphs on both themes; the Update preview
button still shows its words next to its glyph. Standoff: `findBRepUsingRay` (hit order and hit points), circular edge
`geometry.center/normal` on proxies, `TemporaryBRepManager` bodies added through a base feature, and the
square beam's rotation (follows the plate's longest straight edge).

Values not confirmed against real parts (marked `check` in `config/hardware.json`): goBILDA channel row
counts, Sonic Hub centre hole, Yellow Jacket / REV / servo presets, flat-head and insert sizes.

## Planned next (plan first, no code until approved)

- **CNC Plate** (`design/cnc-plate-spec.md`): plates to a checked Manufacture job and one `.tap` per bit in Downloads. **Released in 1.6.0; nothing
  cut yet** (what ran in Fusion: see the spec). `core/cnc.py` rules and file checks,
  `commands/cnc_cmd.py` dialog, `commands/cnc_job.py` Manufacture and panel, `config/cnc.json` feeds and sizes. Checks: `tests/test_cnc.py`,
  `tools/check_cnc.py`. Next: tests C1-C6 in `design/FUSION-TEST-HANDOFF.md`, then an air cut.
- **Design Review** (`design/design-review-spec.md`): all of the plan is built. `core/review.py` holds the rules, `commands/review_scan.py`
  reads the design, `commands/review_cmd.py` and `resources/review_panel/` are the panel, `commands/panel.py` is shared with Parts Library.
  Checks: `tests/test_review.py`, `tools/check_review.py`. The scan ran on the real robot (results at the end of the spec); **the panel and
  the fixes after the third run have not run in Fusion** (tests DR1-DR8). First to check: the time, and Floating with the drivetrain shown.
  Released in 1.6.0. The hover pictures of Design Review, Laser Sheet and CNC Plate are cut from the user's `design/art-src/toolclips_1.6.png`; `laser_toolclip.svg` and `cnc_toolclip.svg` there are older drafts.
- **Performance pass, step 3** (`design/performance-spec.md`): needs `tools/KToolsBench` run in Fusion on 1.4.3 and on this code first.
  Team rule for this pass: nothing the user sees may change except speed.
- **Wheel mold**: rebuilt for any wheel, unreleased, **not run in Fusion** (tests M1-M6 in `design/FUSION-TEST-HANDOFF.md`). Spec
  `design/mold-spec.md`. `core/mold.py` measures the wheel from its triangle mesh, chooses the mold and holds the build steps;
  `commands/mold_cmd.py` only carries them out with Fusion solids. `tests/test_mold.py` builds the molds for 18 kinds of wheel on
  manifold3d and pulls the wheel out of each part (`pip install manifold3d`; skipped without it). `tools/check_mold.py` runs the
  real command on a stand-in Fusion. Team decision: every mold is open at the top, no closed molds or air holes. The peel-off skin (Shell, outside only) is the step most likely to fail in Fusion.
- **Laser Sheet** (`design/laser-sheet-spec.md`, plan `design/laser-sheet-plan.md`): flat parts packed onto a sheet around used areas the user draws, one
  DXF for LightBurn in Downloads. **Released in 1.6.0; tests L1-L6 and the LightBurn import are not done.** `core/laser.py` exact shapes, final
  check and DXF; `resources/laser_panel/` packing (`pack.js`, in short slices so slow computers stay smooth) and drawing; `commands/laser_cmd.py` picks and panel. Checks: `tests/test_laser.py`,
  `tools/check_laser.py`, `tools/check_laser.cjs`. **Next: the user imports the two files from `tools/laser_sample.py` into LightBurn.** If the position is
  not kept, set `GUIDE = True` in `laser_cmd.py`; the plan has the other cases. Then tests L1-L6 in `design/FUSION-TEST-HANDOFF.md`.
- **Picture docs, rest of the art brief** (`design/art-brief/KTools-art-brief.md`): per-setting hover
  pictures (extend `common.tip()` to set `toolClipFilename` from `resources/settings/<command>/<slug>.png`),
  priority-2 glyphs, and the Wheel Mold diagram. The 1.4.0 art is wired in (see above).

## Open questions for the team

1. Remove the "608 bearing seat" Bolt Pattern preset? It is only a plain 22 mm hole; Smart Hole's
   Press fit does it properly (sized per process, 7 mm deep). Recommended: remove.
2. "Laser and CNC tolerance is like 0.1": currently Laser uses the CNC table (M4 clearance 4.30 mm).
   Confirm whether holes should instead be nominal + 0.1 mm.
3. Check goBILDA channel presets against a real channel.

## How to work on it

```bash
python3 -m pytest -q tests          # about a minute; needs pytest, pillow, numpy
python3 tools/golden.py             # core/ gives exactly the same geometry as v1.4.3, with timings (under a minute)
python3 tools/check_editing.py      # make, edit, pairs and existing history on a stand-in timeline
python3 tools/check_dialogs.py      # builds every dialog with simulated Fusion inputs
python3 tools/check_laser.py        # Laser Sheet from picks to a saved DXF, stand-in Fusion
node tools/check_laser.cjs          # Laser Sheet: 200 random sheets packed by the panel, checked by core/laser.py
python3 tools/check_cnc.py         # CNC Plate from picked plates to saved files, stand-in Fusion
python3 tools/check_delighten.py   # Lighten and Delighten on real solids; needs cadquery-ocp
python3 tools/check_smooth.py      # Smooth command on real solids; needs cadquery-ocp
python3 tools/check_mold.py        # Wheel Mold command on real solids; needs manifold3d
cd tools && python3 check_live.py   # preview timer and event handling
node tools/check_search.cjs         # Parts Library search: quality and speed
python3 tools/make_docs.py          # regenerate design/SETTINGS.md from commands/help_text.py
python3 tools/review_page.py        # regenerate design/review/review.html (clickable dialogs)
python3 tools/icons_from_art.py resources/icons_src/art/sheet.png && python3 tools/icons.py   # icons
```

`tools/review_page.py` and `tools/icons*.py` need Playwright with Chromium for screenshots and icon
rendering. The review page is also kept as a claude.ai artifact ("KTools 1.1 review").

Layout: `KTools.py` registers commands; `commands/` holds one file per dialog plus `common.py`
(shared dialog base, preview delay, helpers), `live.py` (preview timer), `help_text.py`, `support.py`
(error log and messages); `core/` is Fusion-free geometry (pulley, belt, gear, ccdist, fits, lighten);
`config/` holds editable JSON (materials, hardware); `resources/` holds icons.

## Ways of working agreed with the team

- Review in the clickable review page first, then ship the zip / commit.
- Plain-language UI text; every setting gets hover help.
- Fusion-native look: grey bodies with light-blue features; no logo in dialogs.
- Install by copying the repo folder (named `KTools`) into Fusion's add-ins and running it.
