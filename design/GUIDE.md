# KTools guide

How each tool works, its limits, and the numbers behind it. For a table of every setting in every dialog see
[SETTINGS.md](SETTINGS.md). To install, see the [README](../README.md#install).

## Preview

Press **Update preview** to see the current settings. With **Auto preview** ticked, typing in a number field waits for a
short pause (0.25 s for holes and Centre Distance, 0.3 to 0.35 s for most tools, 0.45 s for the gear) and then previews
once; picks, lists and checkboxes preview at once. Change `DELAY` on a command class to tune it.

## By teeth or By distance

Gear, Pulley and Belt start with this choice. By teeth makes one part from its tooth count. By distance takes a centre
distance and a ratio such as 2, 2.35 or 84/26, and lists the tooth counts that fit under Best match. Pick two holes under
Between to measure the distance and put the parts there. Gears hit the distance exactly. Belts have whole teeth, so pulleys
go to the nearest distance the belt fits and the result line says how close it is. On picked holes they stay on the holes,
and the line says how loose or tight the belt is. Double-click any part of a pair in the timeline to change all of it.

## Pulley

HTD 3 mm and 5 mm, built as one clean outline (filleted groove corners) plus flanges, round or hex bore, 16 mm M4 mounting
pattern, hub recess and hub pilot. The dialog shows the outside, pitch and root diameters and warns when a hole pattern or
recess would break into the tooth grooves.

The 3 mm profile uses a 0.762 mm pitch-line allowance (the Onshape original reused the 5 mm value). Check a printed 3 mm
pulley against a real belt before making a batch.

## Belt

HTD 5/3, GT2 3/2 and XL. Layouts: two or three pulleys with up to two back-side idlers, and pulley 3 on one or both runs.
The dialog reports pitch length and how many teeth that is. Under More options, "Set spacing by: Stock belt" solves the centre distance
for a tooth count. Pick two KTools pulleys to measure the distance and place the belt between them (two-pulley layout).

## Herringbone Gear

Module, teeth, face width and helix angle make the whole double-helical gear as one body. One half is swept with a twist and
mirrored, so the halves always match; if the twist sweep fails, KTools retries with a loft through rotated sections. Bore
(round, hex or none) with a fit allowance, optional goBILDA 16 mm M4 holes. "Add mating gear" under More options places the second gear at the
exact centre distance, already in mesh and with the opposite hand. Advanced holds pressure angle, profile shift (try 0.3
below 17 teeth) and backlash (taken off each tooth; 0.1 to 0.2 mm for prints).

## Smart Hole

Pick sketch points on a part face, then choose fastener, fit (clearance, tap, heat-set insert, counterbore, countersink,
bearing press fit) and Made by (3D print or CNC, filled in from the body material). The Sizes group shows the numbers KTools
will use. Change one and, with **Remember my sizes** on, it is saved on OK for that fastener, fit and process (inserts: per
fastener) and filled in next time; **Use KTools sizes** forgets it. Saved sizes are yours only, in `my_sizes.json` under
`%APPDATA%\KTools` (Windows) or `~/Library/Application Support/KTools` (Mac), so updating KTools never overwrites them.
Bolt Pattern uses the same saved sizes. Base sizes come from `config/hardware.json`. Holes are Fusion Hole features, so they stay editable. KTools tries both directions.

## Parts Library

![goBILDA parts in color, beside the Parts Library panel with a search for 312 rpm motor](readme/parts-library.webp)

Opens a panel on the right with goBILDA parts. Type a name, size or part number; typos are fine. Double-click a part (or
press Enter) to add it beside your design; click it once to see its sizes, and double-click a size to add that one. The search
clears itself after each part. Joint or align parts with Fusion's own tools. Star the parts you use most.

Parts get a short name ("U-Channel 5 Hole"); the part number is in the component's properties and the parts list. **Color parts**
gives them their real colors as you add them. To color a part that is already in the design, add it again with the box ticked.
**All** clears the search.

The first time you add a part KTools downloads it from the shop, so you need internet. After that it is kept on your computer.

## Standoff

Pick the round edges of holes on one plate. KTools looks straight out from each hole to the next plate, measures the gap and
places the goBILDA 1501 standoff (or 1106 square beam) that fits. Parts are shaped like goBILDA's own CAD files and named by
part number (`1501-0006-0320`), one component per length, so the parts list counts them. They are rigidly jointed to the
plates; if the plate is a loose body instead of a component, they are grounded in place. No screws are added.
A part is never longer than the gap; when it is more than 0.5 mm short, the result line says how much is left. Turn on Allow
two parts to stack a pair end to end in long gaps. Standoffs of 24 mm and longer have 8 mm of thread in each end, so check screw lengths.
Stock lengths and part numbers are in `config/hardware.json`.

## Centre Distance

Pick a sketch point and, optionally, a line or point for direction. Choose HTD 5/3, GT2 3/2, #25 chain or a gear pair, the
teeth and the belt length. KTools draws a dimensioned construction line, pitch circles, outside circles and a label. Pick the
line as Start to edit it. In Belt, pick the line under "Place on" to build the belt there.

## Bolt Pattern

Pick one or more sketch points and a preset (goBILDA hub, 8 mm grid, motor faces, servo, bearing seat) or a custom circle,
square, rectangle or grid. Holes are cut as Smart Holes with the chosen fit. Presets marked `check` in hardware.json are
from memory: measure the part before cutting.

## Lighten

Select a flat face and choose a thumbnail, then press Update preview. The first result is Sketch only. The preview always shows pocket outlines only; OK cuts them as Result says (through cut or depth cut). Cancel discards the preview. With Auto preview ticked, style changes preview immediately and numeric edits wait 300 ms after the last edit. The time to compute the pockets is additional. The Fusion status bar shows activity while the preview is calculated. If the timer cannot be set up, Fusion's normal immediate previews still work.

The estimate assumes uniform solid stock. Removed grams equal pocket area in mm² times cut depth in mm times density in g/cm³ divided by 1,000. The percentage is relative to the selected face extruded by the detected plate thickness. Sketch only shows the potential savings from a through cut. A depth cut scales the mass percentage by depth divided by thickness. Verify thickness and density on stepped, hollow or printed parts. Fine tune lets you change the preset density. Material and part selection reset it. The preset densities are estimates, especially for hardboard and printed stock. Unknown thickness suppresses unavailable estimates.

Selecting a new part orders the style list and selects its first entry. The order reflects the six review shapes and visual preferences. It does not estimate loads or run a stress analysis.

| Recognized outline | First choice |
|---|---|
| Bracket or general plate | Bearing anchors |
| Long arm | Staggered |
| Motor plate | Voronoi |
| L-arm | Voronoi, with Truss disabled |
| Round plate | Bearing anchors |
| Narrow strip | Bearing anchors |

An L-arm is identified by its missing corner in the frame of its longest straight side. This works with or without a slot. Unusual outlines, large fillets and complex imported curves can affect recognition. On an unrecognized elbow, choose Voronoi manually.

Corner bridges apply across all patterns before pocket tracing. The rule looks for sharp or rounded convex corners with a round hole pointing into both adjoining sides. The distance from the hole edge to the corner must be within 21 mm, with a clear route through the plate. A slot or intervening hole can block the route. Check the actual sketch, particularly on chamfered parts, spline edges and split curves.

Select a planar face, verify the material, then choose a pattern. Use Staggered at 40–42 mm for long aluminum arms, Bearing anchors near bores, Truss for diagonal bracing and Voronoi for irregular outlines. Honeycomb can be rotated. Gears always get four wide beams; if the gear has four evenly spaced mounting holes, the beams line up with them and cover them. Centered round plates and narrow strips have symmetric layouts. On simple strips several styles share one layout. Variation has no effect on fixed symmetric Voronoi layouts.

Choose Default, Reinforced or Competition. Default sets the minimum rib, ring, border and corner radius values for the selected material and thickness. For 3.175 mm aluminum these are 3.75, 4, 4.5 and 1.8 mm respectively. Changing the part, material or level refreshes preset dimensions. Switching styles resets pattern spacing. Check the resulting area each time, as moving the cells may change how many fit.

Under Fine tune, adjust dimensions, spacing, extra cutter clearance and minimum opening area. Set the area to zero for automatic filtering. Select key holes to expose extra ring and rib controls. Preview the result before cutting. Holes and slots can block small pockets. When a contour fails verification the add-in may retry, then leave the area solid and report it. Settings in config/materials.json are starting points. Check fastener access, cutter diameter and loads separately.

## Logs and support

The START-HERE file in the download has sample runs to try first. For logs look in the KTools folder under your user home directory. The add-in writes KTools.log locally when reporting execution failures or warnings. The latest backup is KTools.previous.log. Match the short help code in Fusion to the entry in the log. A log can include local paths and exception text. Review it before sharing. Routine inline input corrections do not require a log.

Lighten opens with Sketch only selected. Belts selected from components require two KTools pulleys with matching profile and aligned center planes. Manual layouts still work without linked components. Pulley checks account for screw-head diameter.
