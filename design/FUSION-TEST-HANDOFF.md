# KTools: Fusion test handoff (for an agent that can drive Fusion)

You are testing **KTools 1.5.1**, a Fusion add-in made by FTC team 23346 (Kalipso). You control the user's Fusion through
an MCP connection. The code was only ever tested outside Fusion. Your job is to run every test below inside real
Fusion, measure the results and write one report. **Lighten matters most:** do section L first and do it thoroughly.

## Rules

- Work only in **new, unsaved designs** you create (File > New Design). Never open, edit or save the user's own designs, not even to restore them afterwards.
- Do not edit any file in `/Users/darren/KTools` except your report. Do not commit anything.
- A failure is a finding, not a blocker: record it and move to the next test.
- Units are mm. Fusion's API works in cm: divide API lengths by 0.1 to get mm.
- If your MCP can only run Python scripts and cannot click dialogs, say so at the top of the report. Still do the
  setup, fixtures, measurements and art checks. For each dialog test, write the steps for the user to click
  instead, then measure what they made.

## Setup

1. Scripts and Add-Ins (Shift+S) > Add-Ins. If an older KTools is listed, select it and press **Stop**.
2. The easiest setup for repeated testing is to run KTools straight from the repo. Add the folder
   `/Users/darren/KTools` (plus sign > pick that folder), then Run. Remove any other KTools entry first:
   two copies share one ID and clash.
3. Check that a **KTools** panel is on the Solid tab with 8 buttons: Pulley, Belt, Herringbone Gear, Lighten,
   Smart Hole, Standoff, Centre Distance and Bolt Pattern. Wheel Mold is hidden on purpose. Also check Sketch tab >
   Create > KTools for Centre Distance and Bolt Pattern.
4. Log file: `/Users/darren/KTools/KTools.log` (`~/KTools/KTools.log`, which sits inside the repo folder). Before each test, note how many lines it
   has. After the test, copy any new entries, with their help code, into the report.

## Fixtures (build these with the API or the UI)

| id | what |
|---|---|
| F1 | Plate 120 x 60 x 3.175 on XY. Material: Aluminum 6061 (Physical Material). Holes all the way through: Ø4.5 at (10,10), (110,10), (10,50), (110,50); Ø14 at (60,30). |
| F2 | Same as F1, but Physical Material PLA. |
| F3 | Sphere Ø30. It has no flat face at all. |
| F4 | Two parallel plates 80 x 80 x 3.175. Gap between them 32 mm. The bottom plate has Ø4.5 through holes at (20,20) and (60,20). |
| F5 | Sketch on the top face of F1 with three sketch points at (30,15), (60,45) and (90,15). |

## How to judge a result

For each test, record **pass / fail / blocked**. Record what you saw: body count, volume before and after
(`body.physicalProperties.volume`), the timeline features added and their health (any red or yellow), the info
line text at the bottom of the dialog, and the time OK took. Take a screenshot of the dialog and of the result
when your MCP allows it. Save screenshots in `design/test-reports/img/`.

## D. By distance, pairs and existing timelines (new in 1.5.0)

Start with a design that already has a few features of its own, saved.

| id | steps | expect |
|---|---|---|
| D1 | Herringbone Gear, By distance, 60 mm, ratio 3, OK | Two gears in mesh, centres 60.00 mm apart. Two icons per gear (component, gear). No "capture position" message. Your earlier features are still in the timeline |
| D2 | Double-click the second gear's icon, set 48 mm and ratio 2.35, OK | Both gears change and the second moves to 48.00 mm. Undo once restores all of it |
| D3 | Pulley, By distance, 120 mm, ratio 2, OK | Two pulleys and a belt. Measured distance matches the dialog's, and the belt teeth sit in both pulleys |
| D4 | Pick two holes in Between, then OK | Parts are centred on the holes. The dialog says how loose or tight the belt is |
| D5 | Drag the second gear of D1 round the first, then edit the distance | It stays on its new side at the new distance |
| D6 | Joint the second gear, then edit the distance | It stays put and a message gives the distance to set |
| D7 | Turn on Hide all inactive features (gear icon at the right of the timeline). Activate one of your components, make a gear | The same component is still active, with its history showing. The gear is inside it |
| D8 | Drag the timeline marker back between your own features, make a gear, then edit it | The marker is just after the gear both times and your later features are still there |
| D9 | Edit, press Update preview, then Cancel | Both original parts are visible again |
| D10 | Save, close and reopen, then edit | Same as D2 |

## A. Art (new in 1.4.0)

| id | steps | expect |
|---|---|---|
| A1 | Hover each KTools toolbar button for 2 s | A picture appears under the hover text. Note any that are missing, blurry or cut off, and the picture's size on screen. |
| A2 | Open Smart Hole. Open the Fit and Made by lists | A small picture is beside every item |
| A3 | Repeat A2 for Pulley (Shape, Mounting holes), Belt (Layout), Herringbone Gear (Shape), Lighten (Strength, Style, Result), Standoff (Part) and Bolt Pattern (Shape, Fit, Made by) | Pictures beside every item. Check both the light and the dark Fusion theme (Preferences > General > UI theme). |
| A4 | Any dialog: look at the Update preview button | Refresh icon, and the words "Update preview" still show |
| A5 | Bolt Pattern: change Pattern through all 14 presets | The hole picture under Pattern changes each time and is not cut off by the dialog edge. It is hidden for "608 bearing seat". |

## L. Lighten (most important)

Defaults for F1 (Aluminum, 3.175 mm), Default strength: Rib width 3.75, Ring around holes 4.0, Border width 4.5,
Corner radius 1.8. Reinforced: 4.31 / 4.48 / 4.95. Competition: 4.88 / 5.0 / 5.4.

| id | steps | expect |
|---|---|---|
| L1 | F1: Lighten, pick the plate body. Result = Sketch only. OK | Info line said "Part found: 3.18 mm thick" after the pick. A sketch "KTools Lighten" with closed pocket outlines. Body volume unchanged. No log entry. |
| L2 | F1: Result = Sketch + through cut. OK. **This failed in 1.4.0 with "Select a flat part" (help code 182419C1).** | Pockets are cut through. Volume drops by about the percentage the info line gave. Every pocket stays at least 4.0 mm from each hole edge and 4.5 mm from the outer edge. All timeline features are healthy. |
| L3 | F1 fresh: pick the top **face** instead of the body. Through cut. OK | Same as L2 |
| L4 | F1 fresh: Sketch + depth cut, Pocket depth 1.5. OK | Pockets have floors 1.5 mm deep. The plate is not cut through. |
| L5 | F1 fresh: pick the Ø14 hole's edge under Key holes. Through cut. OK | Works. The ring around the Ø14 hole is wider (about 6 mm, 150 %) and ribs run from it to the other holes |
| L6 | F1 fresh, Sketch only, one run per Style: Truss, Bearing anchors, Staggered, Voronoi, Honeycomb | Each finishes without an error. Note the pocket count and time for each. |
| L7 | F1 fresh: Strength = Competition, through cut | The Fine tune numbers change to the Competition values above. The ribs are visibly thicker than in L2. |
| L8 | F2 (PLA): pick it | Material changes to a PLA entry by itself. Note the new Fine tune numbers. |
| L9 | Herringbone Gear 48 teeth, module 1 (defaults otherwise), then Lighten on its face | The Style list shows only Gear spokes, with its icon. The info line says "Gear found". OK gives four wide straight beams between a solid rim and the bore. On a gear with the goBILDA 16 mm holes, the beams line up with the holes and nothing bulges into the pockets. |
| L10 | F3: pick it | The message says the part has no flat face to pocket. OK stays disabled. No crash. (A flat-ended cylinder is fine to pocket: its end is flat.) |
| L11 | F1: Fine tune > Rib width = 2 | The message says Rib width must be at least 3.75. OK is disabled. |
| L12 | F1: change a value (Auto preview starts ticked) | Outlines appear after a short pause and the line ends "Preview x.x s". Untick Auto preview, change a value: nothing rebuilds and the line says to press Update preview. Press it: outlines appear. |
| L14 | Belt, Smart Hole, Standoff, Bolt Pattern, Centre Distance: pick, then change a number three times, pausing each time | Each change previews by itself. The picks stay selected and only one preview shows. Repeat on Centre Distance while editing an existing line, then Cancel: the old line is still there |
| L15 | Pulley and Herringbone Gear: change a number | Auto preview is unticked. Nothing rebuilds until Update preview is pressed |
| L16 | F1 fresh: click the top of the plate, then repeat clicking the bottom. Then pick the body in the browser | Outlines appear on the side that was clicked. From the browser: the side facing you |
| L17 | F1 inside a component that was moved and turned, and a second copy of it: Lighten each side | Outlines lie on the clicked face, inside its edges. No "away from this face" message |
| L18 | A 40 x 40 x 2 mm tube: Lighten one side, through cut | Says 2.00 mm thick. Only that wall is cut |
| L13 | After L2: Ctrl+Z | Note how many undo steps remove the whole Lighten result |

## Other commands (one main test each, plus the error case)

| id | command | steps | expect |
|---|---|---|---|
| P1 | Pulley | Defaults (22 T, HTD 5 mm, 10 mm, 12 mm round bore). OK | One body with teeth and both flanges. Outside diameter matches the info line. |
| B1 | Belt | Make two pulleys with Pulley, 80 mm apart. Belt, pick both, Model the teeth on. OK | A toothed belt wraps both pulleys. The preview was a plain band. Belt teeth sit in pulley 1's grooves; the result line gives the turn that meshes pulley 2. Turn pulley 1 by 5 degrees first and repeat: still meshed. Measure the interference on both |
| G1 | Herringbone Gear | Module 1, 24 T, 12 mm, 30°, Hex 8 mm, Add mating gear on. OK | Two bodies, with a V on every tooth. In a section view at mid-face the teeth mesh without overlap. Note if the log says "Twist sweep" (loft fallback). |
| H1 | Smart Hole | F5 points, M3, Heat-set insert, 3D print. OK | Three holes into the plate, with the diameter and depth the info line showed. Then repeat with M4 Counterbore and M4 Countersink. |
| H2 | Smart Hole | Change Hole to 5.5 mm, OK, then reopen Smart Hole | It opens at 5.5. "Use KTools sizes" puts it back. |
| S1 | Standoff | F4: pick both hole edges on the bottom plate | It finds the 32 mm gap and places two copies of one component `Standoff 32 mm`, Part Number `1501-0006-0320` (OD 5.95, hole 10.1 mm deep in each end, solid between), no screws or shim. F4's plates must be components: each standoff has a rigid as-built joint to the bottom plate, one also to the top plate. Drag the bottom plate: everything moves together. Nothing is see-through or out of place |
| S2 | Standoff | F4 with Part = 1106 Square Beam | Two copies of `Square Beam 4 Hole 32 mm`, Part Number `1106-0004-0032`, 8 mm square, Ø4 cross holes at 4, 12, 20 and 28 mm on both side axes, sides parallel to the plate edges |
| S3 | Standoff | F4 again, but with the plates as loose bodies in the top level | Same parts, grounded (pin icon) instead of jointed. No error |
| S4 | Standoff | Run S1 twice in one design on different holes | Still one `Standoff 32 mm` component; the second run adds copies |
| S5 | Standoff | F4 with a 33 mm gap | A 32 mm part; the result line says 1 mm short; no joint to the far plate |
| C1 | Centre Distance | A sketch point. HTD 5 mm, 16 T and 36 T, 104 T belt. OK | Line length 194.35 mm, two circles and a label |
| C2 | Centre Distance | **Fixed in 1.4.2:** pick the C1 line again, change the belt to 120 T, pick a Direction line in the same sketch. OK | The line updates with no error |
| BP1 | Bolt Pattern | A sketch point on F1's face, preset goBILDA Sonic Hub. OK | Four Ø4.5 holes on a 16 mm square, plus a Ø14 centre hole |
| R1 | All | Stop KTools and Run it again | One KTools panel and one sketch menu, no duplicates |

## M. Wheel Mold (never run in Fusion)

Hidden by default. First set `RELEASED = True` in `MoldCommand` (`commands/mold_cmd.py`), then stop and run KTools. Set it back
to `False` afterwards. Leave Mold type on Automatic, Shaft on goBILDA 8 mm REX. After each OK, check with Inspect > Interference
that the mold parts, the insert and the wheel do not overlap, and note the seconds from picking the wheel to the info line.

| id | steps | expect |
|---|---|---|
| M1 | Ø60 x 16 disc with a Ø14 centre hole. OK | "two-part mold", "lifts straight out". Bodies `Insert`, `Mold base`, `Mold ring`. The centre post is REX shaped, with 0.2 mm around it inside the insert |
| M2 | M1 with 3 mm fillets on both tread edges | "peel-off mold". The skin follows both fillets and is open across the flat top |
| M3 | M1 with a 4 x 4 mm groove around the tread | "peel-off mold". `Insert` and `Peel-off mold`: a 1.2 mm skin, open at the top, with the post joined in |
| M4 | The team's vector wheel as a solid body | "twists out at about 1.5°/mm", round centre post |
| M5 | M1 inside a component that has been moved and turned | Same as M1, and the mold is around the wheel, not at the origin |
| M6 | A donut (torus) with no flat face, Insert = None | "peel-off mold", "domed top cast flat" by under 1 mm. The skin is open at the top |

## PL. Parts Library (adding worked on 2026-12-21; fixes since then not yet run)

Needs internet. Write down seconds for PL2, PL3 and PL4, and a screenshot of the timeline for PL2 and PL4.

| id | steps | expect |
|---|---|---|
| PL1 | KTools > Parts Library | A panel docks on the right with pictures, and clear outlines on the search box, buttons, parts and sizes. Clicking the button again keeps one panel |
| PL2 | New design. Search `uchannel 5 hole`, double-click the first result | `U-Channel 5 Hole` appears once, selected, silver. The search box is empty again. One timeline item or one collapsed group. No "capture position" message |
| PL3 | Double-click it again | A copy beside the first, almost at once, same component |
| PL4 | Add `312 rpm motor` (17 MB file) | `Yellow Jacket Motor 312 RPM`: yellow label, black gearbox, silver front. One item or one collapsed group. Time it. No new "Position" or "Timeline group" lines in KTools.log |
| PL5 | Star two parts, restart Fusion | Both are under Favorites; recent parts are on the start page |
| PL7 | Untick Color parts, add a part that is not in the design yet; tick it and add the part again | Plain first, then both copies colored |
| PL8 | U1-U6 in `design/handoffs/parts-usage-handoff.md` | As written there (U1 and U2 need `config/team_parts.json`) |
| PL9 | Add `1106-0007-0056`, `1205-0001-0003`, `1120-0001-0048`, `1400-0032-0006`. Compare the size in the panel and Inspect > Measure | 56 x 8 x 8, 43 x 12 x 6, 48 x 48 x 48, 38 x 33 x 8 mm |
| PL6 | Wi-Fi off, add a part never used before; then one used before | A plain message in the panel; the used one still works |

## DR. Design Review (the scan ran on the real robot three times as a script; the panel has not run)

| id | steps | expect |
|---|---|---|
| DR1 | KTools > Design Review | A panel docks on the right. Clicking the button again keeps one panel |
| DR2 | Show the whole robot. Check all. Write down the time in the status line and whether Fusion hangs. Best on the slowest laptop too. `KTools.log` has the seconds per step | Progress moves, then a list. No "Could not check everything", or write down what it says |
| DR3 | Click an Overlap line, then a line with several places a few times | Both parts are selected and the view zooms to the spot, from the same side. The next click goes to the next place |
| DR4 | Check all, then Stop during "Looking for overlaps" | "Not finished", with the tight gaps and the overlaps found so far. No Floating |
| DR5 | Ignore a line, save, close, open, Check all | The line is still ignored. Restore brings it back |
| DR6 | Copy for Agent, paste in a text editor (Mac, then Windows) | The whole list, parts as named in Fusion. `finding-1.png` to `finding-6.png` show the first six. The view and selection come back |
| DR7 | New design with one mistake each: two plates overlapping, 0.1 mm apart, one away from the rest, a 1 mm beam in a PLA plate, a 4.00 hole, two plates with holes 0.5 mm off | One line for each. Nothing else |
| DR9 | Check all, then Go through them one by one. Next, Previous, Next place, Ignore, arrow keys | Each mistake is zoomed in on. First part red, second yellow, exactly on the real parts (also copies that are moved or turned), blue ball on the spot, all visible through parts in front. Selecting a part in the view still works |
| DR10 | Close on the card; then show one again and close the panel; then show one and Check all | The colors go away each time. No new timeline step. Write down what Undo does after showing a mistake |
| DR8 | Edit something during a check | "The design changed. Check again." |

## C. CNC Plate (single steps ran in a probe on 2026-12-21; the finished command has not)

Never cut a file made in these tests. Fixture C: a 60 x 100 x 3.175 plate with four Ø4.1 holes, two Ø3.3 holes, a Ø5 hole, a Ø12 hole and a 42 x 42 opening.

| id | do | expect |
|---|---|---|
| C1 | CNC Plate, pick C, 2 copies, OK | Panel shows progress, then the checklist. New file in Manufacture with 2 plates and six operations, none red. Time it. |
| C2 | Look at the toolpaths | Outlines run outside the plates, openings inside. Six tabs per plate, four in the 42 mm opening. Zero is at the back right, top. |
| C3 | Simulate | No red. The bit never enters a plate. |
| C4 | Tick everything, Save cut files | Two files in Downloads. File 1 has only `T5`, file 2 only `T1`. Holes peck 2.5 mm (`Q2.5`). |
| C5 | Save the same job name again from a second run | New files get (2); the first ones are untouched. |
| C6 | Pick a 5 mm thick plate; pick a plate with a countersink | The first is refused with its thickness. The second warns and needs a tick. |

Send the KTools log if any step fails, and both `.tap` files.

## L. Laser Sheet (released in 1.6.0, not all of this has been done)

First, without Fusion: `python3 tools/laser_sample.py`, import both files into LightBurn, compare sizes and positions with what it printed.

| id | do | expect |
|---|---|---|
| L1 | Laser Sheet, pick a flat body, one face of another part, a sketch profile on a slanted plane, a part with a spline or ellipse edge, and a second copy of the body. OK | A floating window opens with four rows, each the right shape, the body at 2 copies, all packed and none red. Names match Fusion. |
| L2 | Draw a used box, a freehand shape and a clicked shape. Drag a part onto another, then undo | Parts repack around each shape. The overlap turns red and Save is off until the undo. |
| L3 | Pick parts, choose other parts, OK | The same window, still with the used areas and sheet size, now with the new parts. |
| L4 | Pick the pocket side of a plate with a blind pocket; pick parts of 3 and 6 mm; pick a cylinder's side | A warning names the pocketed part. A warning gives both thicknesses. The cylinder side cannot be picked or is refused. |
| L5 | Repeat L1 and L2 in the other Fusion theme, and on Windows | Text is readable; the ruler, hatching and buttons all show. |
| L6 | Save DXF twice with one name. Import into LightBurn and measure a part and a hole | Two files, the second numbered. Sizes match Fusion within 0.05 mm. Preview cuts holes before outlines. |

Only then a real cut: cardboard first, then a used scrap.

## D. Delighten (never run in Fusion)

Lighten with Action = Delighten.

| id | steps | expect |
|---|---|---|
| D1 | F1 after a Lighten through cut. Lighten again, Action = Delighten, click the plate, OK | Only Part, Keep open and Also fill show. The preview shows a solid plate. All holes stay. Volume equals the plate before Lighten. One timeline step named Delighten |
| D2 | Same after a 1.5 mm depth cut, clicking the back | Same result |
| D3 | An imported STEP plate with pockets | Pockets filled, round holes, slots and hex bores open |
| D4 | D1 with one pocket under Keep open and one screw hole under Also fill | That pocket stays, that hole is gone |
| D5 | Delete the Delighten step in the timeline | The pockets are back |

## S. Smooth (never run in Fusion)

Outside Fusion the real command ran on OpenCascade solids (`tools/check_smooth.py`). Not known until it runs here: how much tighter a
Fusion G2 fillet is than its radius, and how often Fusion refuses a set of edges.

| id | do | expect |
|---|---|---|
| S1 | L-shaped 3.175 mm aluminum plate, 15 mm arms, M4 holes. Smooth, click it | Made as says Plate. The preview rounds six corners, holes and rims untouched. OK adds one fillet named Smooth, with G2 edge sets. |
| S2 | On S1, read the smallest radius of the inside fillet face (Inspect, or `evaluator.getCurvature`) | At least 1.69 mm. **Report the ratio of that radius to the fillet's radius.** The line must not say it could not measure a corner. |
| S3 | A PLA base plate with a post on it and two screw holes. Smooth | Made as says 3D print. The post grows into the base, top edges get 1 mm, the edges on the bed and at the holes stay sharp. |
| S4 | Change Strength, then pick a hole as Strong spot | The inside corner grows each time, unless the cutter already sets it (use Cutter diameter 0 to see it). |
| S5 | A plate with an 8 mm REX or hex bore; a KTools gear | The bore keeps its shape and the line says shaft hole. The gear says gear teeth. |
| S6 | Two parts at once, one of them a moved copy of a component used twice; then a part from a linked file | Both copies change. The linked part is refused with its name. |
| S7 | A complicated printed part from the robot | It finishes in a few seconds, or says how many corners Fusion could not build. No failed fillets left in the timeline. |
| S8 | Undo once after S1 | The part is back as it was. |
| S9 | A thin rectangular frame plate. Smooth, then pick one top outline edge under Keep square | First all eight corners round. After the pick, the two corners at that edge's ends are square and the line says 2 left sharp: kept square by you. |

## Report

Write `/Users/darren/KTools/design/test-reports/fusion-<YYYY-MM-DD>.md`:

1. At the top: Fusion version, macOS version, KTools version from the log, and whether you could click dialogs or
   only run scripts.
2. A table: id | pass/fail/blocked | what you saw (numbers) | help code | screenshot.
3. Every new KTools.log entry, in full.
4. Your top 5 problems, worst first, each with the exact steps to reproduce it.

Then tell the user where the report is. The engineering agent will fix what it shows.
