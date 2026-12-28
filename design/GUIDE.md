# KTools guide

How each tool works, its limits, and the numbers behind it. For a table of every setting in every dialog see
[SETTINGS.md](SETTINGS.md). To install, see the [README](../README.md#install).

## Preview

With **Auto preview** ticked, typing in a number field waits for a short pause (0.25 s for holes and Centre Distance, 0.3 to
0.35 s for most tools, 0.45 s for the gear) and then previews once; picks, lists and checkboxes preview at once. It starts
ticked for the quick tools: Belt, Lighten, Smooth, Smart Hole, Standoff, Bolt Pattern and Centre Distance. Pulley, Herringbone Gear
and Wheel Mold rebuild a whole part, so there you press **Update preview** when you want to look. Untick Auto preview on a
slow computer. Change `DELAY` on a command class to tune it.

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

The start page shows your favorites and the parts used most. Every size has its own star too: a starred size is offered first, then the
size used most. Your most used bore, such as 8 mm REX, is also preferred in parts you have not used yet. A size you type always wins.

Parts get a short name ("U-Channel 5 Hole"); the part number is in the component's properties and the parts list. **Color parts**
gives them their real colors as you add them. To color a part that is already in the design, add it again with the box ticked.
**All** clears the search.

The line at the bottom gives the size of the part that was added, longest side first.

The first time you add a part KTools downloads it from the shop, so you need internet. After that it is kept on your computer.

## Design Review

Opens a panel on the right that checks the whole assembly for simple mistakes. **Check all** looks at everything that is shown;
hidden parts are left out, so show the whole robot first. **Check selected** checks the selected parts against what is near them.
It works in short pieces, so you can press Stop at any time. On a slow computer it takes longer but finds the same things.

| Finding | What it means |
| --- | --- |
| Overlap | Two parts share more than 10 mm³. Screws in their own hole, KTools gears on gears and belts on pulleys are left out |
| Tight gap | Under 0.2 mm apart without touching |
| Floating | Nothing touches or joins the part to the rest. Only "Look at" when something is hidden, because that may be holding it |
| Thin spot | Under 1.2 mm for a 3D print or when no material is set, 2.0 mm for CNC |
| Hole size | Up to 0.3 mm away from a size KTools uses. A size you use on 3 or more parts counts as right |
| Hole without clearance | Exactly the screw size (4.00 for M4). KTools suggests the size most of your parts use |
| Holes out of line | Holes in two touching parts that miss each other by 0.1 to 1.5 mm |
| Duplicate, Stray body | A copy in exactly the same place; a body under 5 mm³ |

**Go through them one by one** shows one mistake at a time, worst first, with Previous and Next (or the arrow keys). The view zooms in, the
parts turn red and yellow and a blue ball marks the spot; you see them through whatever is in front. The colors are only drawn on the
screen and go away with Close, Finish or a new check. Click any finding in the list to jump to it; **Next place** goes to the next spot
of the same mistake. **Ignore** hides a line for everyone who opens the
design, until it gets worse or there are more of them. It is saved in the design, so save the file. **Limits** changes the numbers
above, for you only. **Copy for Agent** copies the list as text for any AI chat and saves pictures of the first six findings in the
`review` folder of your KTools folder. KTools sends nothing anywhere.

Bought parts count as one part and their insides are not checked: parts from the Parts Library, names with a goBILDA number, and
imported models with several bodies and no sketches or features. Not checked at all: parts that hit each other when they move, gear and
belt distances, missing screws, and strength. Thin spots are sampled, so a very small one can be missed.

## CNC Plate

From finished aluminum plates to files for the team's OMIO X8 router (Mach3). Your design is not changed.

1. **Pick** flat plates and set the copies, sheet size and clamp border. The sheet and border are remembered.
2. **Check.** OK opens a new file with the plates arranged and the toolpaths made. A checklist sits beside Fusion's simulation.
3. **Save cut files** puts one `.tap` file per bit in Downloads and shows the steps at the machine. Nothing is saved before that.

> **Simulate every job, then run it once in the air above the metal.** No part has been cut with this tool yet. The feeds, bits and
> machine size are for one router: 4 mm and 3.175 mm single-flute end mills. For another machine, edit `config/cnc.json` first and check it.

- Plates 3.175 or 2.6 mm thick, all the same. Anything else is refused.
- Holes 4.0 to 4.3 mm use the 4 mm bit, holes 3.0 to 3.4 mm the 3.175 mm bit. Holes no bit fits are named and not cut.
- Zero is the back right corner of the area inside the clamp border, on top of the metal.
- KTools reads every file back: one bit, spindle speed, depth, hole count, and no cut into a plate or the clamp border. A file that fails is not
  put in Downloads. It is kept as `.txt` in `cnc-refused` in your KTools folder, to find out why.
- Not included: tight nesting, two-sided parts, other materials.

## Laser Sheet

Packs flat parts onto a piece of wood and saves one DXF for LightBurn.

Pick whole flat parts, flat faces or closed sketch profiles. OK opens the sheet with the parts already packed.

- **Used wood:** drag a box, draw around the gap in one stroke, or click its corners. Select an area to type its exact position and size. The parts
  repack around it. Used areas are not saved: look at the piece in front of you and draw what is gone.
- **Sheet and gap:** 19.75 x 11 in and 2 mm to start. The last ones are remembered. Type `300 mm` or `12 in` in any size field.
- **Copies:** as many as you like. Big jobs show how many parts are placed so far; you can keep drawing meanwhile. When some do not fit, the button says how many will be saved.
- **Moving parts:** drag, use the arrow keys (1 mm, or 10 with Shift), R to turn. Parts you move stay put until you press Arrange again.
- **Red parts** overlap, touch a used area or hang off the wood. Nothing can be saved until they are fixed.
- **Warnings:** a pocket or countersink looks like a hole to a laser and would be cut right through.

In LightBurn: keep **Auto-detect units if possible** and **Cut inner shapes first** on, and set the beam width with **Kerf Offset** in the cut settings. KTools
saves exact sizes, so do not add the beam width in the design too.

## Standoff

Pick the round edges of holes on one plate. KTools looks straight out from each hole to the next plate, measures the gap and
places the goBILDA 1501 standoff (or 1106 square beam) that fits. Parts are shaped like goBILDA's own CAD files and named by
size (`Standoff 32 mm`, `Square Beam 4 Hole 32 mm`), one component per length, so the parts list counts them. The goBILDA
number (`1501-0006-0320`) is the component's Part Number. They are rigidly jointed to the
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

Click the side you want pocketed. If you pick the whole part, KTools uses the side you clicked, or the side facing you when you pick it in the browser. A through cut goes through the wall you clicked and stops before the next one, so the far side of a tube or channel is not touched.

Select a flat face and choose a thumbnail; the preview follows by itself. The first result is Sketch only. The preview always shows pocket outlines only; OK cuts them as Result says (through cut or depth cut). Cancel discards the preview. With Auto preview ticked, style changes preview immediately and numeric edits wait 300 ms after the last edit. The time to compute the pockets is additional. The Fusion status bar shows activity while the preview is calculated. If the timer cannot be set up, Fusion's normal immediate previews still work.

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

### Delighten

Set **Action** to **Delighten** to make a pocketed plate solid again. Click the plate and press OK. It works on any plate,
also one that was imported or pocketed by hand, and fills pockets on both sides.

![Real results: a plate, pockets added, pockets filled; a tube with one wall pocketed; an imported plate before and after Delighten](readme/lighten-results.png)

- Round holes, slots and small hex or square shaft holes stay open. A screw hole in a pocket floor also stays.
- **Keep open**: click a wall or floor of a pocket or window that must stay, such as a cable opening.
- **Also fill**: click the wall of a round hole or slot to fill it too.
- Pockets that run out through the side of the plate cannot be filled. The result line says so.

The result is one Delete Face step named Delighten. Delete it in the timeline to get the pockets back. To change the pockets instead,
double-click the Lighten icon.

## Smooth

Rounds the corners of plates and 3D prints. Click the parts, check **Made as**, press OK. Each part gets one normal Fusion fillet that
holds every radius, so you can edit or delete it like any other.

![Five parts before and after Smooth: an L bracket, a thin frame, the same frame with one side kept square, a printed post and a round boss](review/smooth-results.png)

*Made by running the tool on solid models outside Fusion. New surfaces are blue.*

| Setting | What it does |
| --- | --- |
| Made as | **Plate** rounds the corners you see from above. **3D print** rounds edges in every direction. It is filled in from the material of the first part you click |
| Strength | Inside corners get 0.20, 0.25 or 0.30 of the material's width beside them for Default, Reinforced and Competition |
| Strong spots | Optional. Pick holes, faces or edges that take the most load. Inside corners within 25 mm get larger |
| Keep square | Optional. Pick an edge or a face whose corners must stay square, such as where another part slides in |
| Print bed | 3D prints only. The face on the printer; its edges stay sharp. The largest flat face if you pick nothing |
| Outside corners, Outside radius | Under Fine tune. On, with up to 3 mm for plates and 1 mm for prints |
| Largest radius | Under Fine tune. No inside corner gets larger than this, 6 mm to start, unless the cutter needs it |
| Cutter diameter | Under Fine tune, plates only. Inside corners are made wide enough for it. Use 0 for a laser |

**Keep square on a plate:** an upright edge keeps that corner, an outline edge or a side wall keeps the corners at its ends, and the top
face keeps every corner. On a print, an edge keeps only itself and a face keeps all the edges around it.

**Inside corners** are where parts crack, so their size comes from the material beside them, in 0.5 mm steps. Sharper corners get a
smaller share because their fillets weigh more. In prints, a wall or post standing on a face gets more, because layers pull apart there.
**Outside corners** are rounded for looks and handling, and use at most a quarter of the side beside them.

**Always left alone:** holes, small square, hex and REX bores, gear teeth, the top and bottom rims of plates, print-bed and downward
edges, and corners where another part sits. The line at the bottom says how many corners stayed sharp and why. Parts from a linked file
have to be smoothed in their own file.

**Curves are G2**, so they flow into the sides without a visible line. They are tighter in the middle than their radius says, so on plates
KTools measures the finished curve and enlarges it, or uses a plain arc, until your cutter fits. If it cannot measure one, it says so.

The sizes are rules of thumb, not a stress calculation: a higher level is stronger than a lower one on the same part, nothing more.
Smooth has not been run inside Fusion yet, so look over the preview, and measure an inside corner before you cut a plate.

## Logs and support

The START-HERE file in the download has sample runs to try first. For logs look in the KTools folder under your user home directory. The add-in writes KTools.log locally when reporting execution failures or warnings. The latest backup is KTools.previous.log. Match the short help code in Fusion to the entry in the log. A log can include local paths and exception text. Review it before sharing. Routine inline input corrections do not require a log.

Lighten opens with Sketch only selected. Belts selected from components require two KTools pulleys with matching profile and aligned center planes. Manual layouts still work without linked components. Pulley checks account for screw-head diameter.
