# Changelog

Downloads are on the [releases page](https://github.com/DarrenChan99/KTools/releases).

## 1.8.0

Tested on real solids outside Fusion. The changes have not been run inside Fusion yet, so try them in a copy of your design.

- New: **Delighten**, under **Action** in the Lighten window. Click a pocketed plate and it is solid again. Screw, bearing and
  shaft holes and slots stay open. It works on any plate, also imported ones, and on both sides. See the [guide](design/GUIDE.md#delighten).
- **Lighten** pockets the side you click. Clicking a whole part used to pick its largest face, which was often the hidden back, so the
  pockets looked as if they were on the wrong plane.
- Lighten's through cut stops after the wall you clicked. On a tube or channel it used to cut the far side too, and the thickness shown
  was the size of the whole tube.
- Lighten stops with a message if Fusion places the sketch away from the face, and for parts from linked files.
- Smart Hole measures the wall thickness of tubes and channels the same way.

## 1.7.0

Tested outside Fusion. The new parts of this version have not been run inside Fusion yet, so try them in a copy of your design.

- New: **Smooth**. Click plates or 3D prints and every corner gets its own fillet, sized from the material beside it and the strength
  level. Pick **Strong spots** for larger corners and **Keep square** for corners that must not change. Holes, shaft bores, gear teeth
  and edges on the print bed stay as they are, and inside corners of plates are sized to fit your cutter. The result is a normal Fusion
  fillet. See the [guide](design/GUIDE.md#smooth).
- **Parts Library** puts the parts you use most first, on the start page and in searches, and opens each part on the size you use most.
  Star a single size, such as the 8 mm REX bore, to always get that one. Starred sizes are under Favorites. Until you star your own, the
  order comes from the parts in two of our robots this season.
- **Design Review** can go through the mistakes one by one: Previous and Next show each one in the design with its parts colored and a
  blue ball on the spot, visible through the parts in front.
- **Parts Library** shows the size of each part as it is added, so a wrong scale is easy to see.
- Belt, Lighten, Smooth, Smart Hole, Standoff, Bolt Pattern and Centre Distance now preview by themselves shortly after you change a setting.
  Pulley and Herringbone Gear still wait for **Update preview**, because they take longer to rebuild. Untick **Auto preview** to turn it off.
- CNC Plate no longer refuses a correct cut file with "straight holes are not where the plates have them".

## 1.6.1

- New README and hover pictures for **Design Review**, **CNC Plate** and **Laser Sheet**. The tools themselves are unchanged.

## 1.6.0

Three new tools. The team has opened them in Fusion, but not every test has been done, and no part has been cut with them yet.

- New: **Design Review**. Checks the whole design in a docked panel for overlaps, tight gaps, floating parts, thin spots, wrong hole
  sizes, holes out of line and leftovers. Click a finding to zoom to it, Ignore the ones that are meant, or Copy for Agent to
  paste the list into an AI chat. KTools sends nothing itself.
- New: **CNC Plate**. Arranges aluminum plates on a sheet in a new file, makes the toolpaths, and saves one checked Mach3 file
  per bit. Made for the team's OMIO X8 router and its bits. Simulate and do an air cut before cutting metal.
- New: **Laser Sheet**. Packs flat parts onto a piece of wood around what is already cut out and saves one DXF for LightBurn.
- **Standoff** parts are named by size, such as Standoff 32 mm or Square Beam 4 Hole 32 mm, with the goBILDA number as Part Number.
- Stopping and running KTools again now loads the new code after an update, without restarting Fusion.

## 1.5.1

- **Parts Library** has a hover picture, like the other tools, and a picture in the README and guide.

## 1.5.0

Adding parts, their names and colors, and By distance were tried in Fusion. Editing from the timeline and the Smart Hole and
Centre Distance fixes were not yet.

- New: **Parts Library**. Search goBILDA parts in a panel docked in Fusion and add them, named and colored, with a double-click.
  1,635 parts, best sellers first, with favorites.
- **By distance**: Herringbone Gear, Pulley and Belt can start from a centre distance and a ratio, decimals included.
  Type the distance or pick two holes. Gears land exactly on it. Pulleys go to the nearest distance a whole-tooth belt
  fits, and the dialog says how close that is. The ratio is written 1 : x and starts at 1 : 1.
- Pairs stay together: editing one gear, pulley or belt of a pair updates all of it and moves the parts to the new distance.
- Shorter Gear, Pulley and Belt dialogs: the less common settings are under More options.
- Making or editing a part leaves the rest of your timeline alone: a rolled-back marker, closed groups and the active
  component stay as they were.
- **Edit parts from the timeline**: gears, pulleys, belts and Lighten cuts are one icon each. Double-click it to change any setting.
- **Smart Hole** and **Centre Distance** open again: both tried to rename a field, which Fusion does not allow.
- Starting KTools while an older copy is still loaded now replaces the old buttons. 1.4.4 showed "KTools could not finish
  starting" and left the old version's buttons in use.
- Steps are named Bore, not Bore (1): their sketches now have their own names, such as Bore sketch.
- KTools logs it when Fusion makes no timeline group.

## 1.4.4

Not run in Fusion yet.

- **Faster**: Lighten works out its pockets in about 40 % less time on average, and OK after a preview does not work them out
  again. Gears, pulleys and Standoff make fewer calls to Fusion. Shapes are unchanged.
- **One timeline group per run**: OK folds the new steps into one group named after the part. Expand it to edit any step.
  Steps have names such as Teeth, Flanges and Round bore instead of Extrude1.
- New pulleys, belts and gears go into the active component, like Fusion's own New Component, with their sketches hidden.
- Belts and mating gears are created in position, so Fusion should not ask to capture or revert it.

## 1.4.3

- **Lighten** on gears always makes four wide, straight beams. Four mounting holes no longer bulge into the pockets.
- **Lighten** no longer has Square Grid and Diamond Grid.
- **Standoff** hover picture and settings diagram show what the tool makes now: no screws or shim.
- New README, with the tool details moved to `design/GUIDE.md`.

## 1.4.2

Fixes from the first test inside Fusion, and a rebuilt Standoff. The fixes themselves have not been run in Fusion yet.

- **Standoff** places parts shaped like goBILDA's own CAD files, named by part number and jointed to the plates. No screws or shims.
- **Lighten**: removed the likely cause of the crash on OK; through cuts now work on gears; failed cuts say so; Bearing anchors keeps every bolt-hole rib at higher Strength; savings use the part's real density.
- **Belt** teeth sit in the pulley grooves; the result line says how far to turn pulley 2.
- **Smart Hole** and **Bolt Pattern** find the part under the picked point. **Centre Distance** lines from a free point can be edited.
- Result lines no longer show raw tags, dialogs open wide enough for their labels, and new gears are forced opaque.

## 1.4.1

Fixes Lighten stopping on OK with "Select a flat part" (and the same risk in Centre Distance when editing a line).

## 1.4.0

KTools now looks like part of Fusion. Hover over a KTools button for a picture of what it makes. Dropdowns such as
Fit, Made by, Bore shape, Mounting holes, Belt layout, Strength, Result, Standoff part and Bolt Pattern shape show a
small picture next to each choice, and Lighten's styles are redrawn to match (plus a Gear spokes icon). Bolt Pattern
shows a hole picture of the selected preset under the Pattern list. `design/SETTINGS.md` now has a diagram for each
tool's settings.

## 1.3.0

Nothing rebuilds while you edit. Every dialog ends with **Update preview** (press it to see your settings) and
**Auto preview** (off; tick it for the 1.2.0 rebuild-after-typing behaviour). Previews are quick versions: Gear with
straight teeth, Belt without teeth, Lighten as pocket outlines. OK always builds the full part; in 1.2.0 OK could keep the
preview instead (belts without teeth, Smart Hole sizes not saved). New command: **Standoff**.

## 1.2.0

Smart Hole remembers sizes you change (per user, outside the add-in folder), has a Countersink fit, and a Laser option that shares the CNC sizes. Every setting has hover help; the same text is in `design/SETTINGS.md` (regenerate with `python3 tools/make_docs.py`). Lighten style names lost their number prefixes. Bolt Pattern opens with Layout expanded, so rows and columns for the goBILDA 8 mm grid are right there. Every dialog now waits
for a short pause after you type a number before it rebuilds the preview. Pulley, Belt, Herringbone Gear, Lighten and Centre Distance icons now come from the approved icon sheet (`resources/icons_src/art`, cut by `tools/icons_from_art.py`); Smart Hole and Bolt Pattern are drawn by `tools/icons.py`.

## 1.1.0

New: Herringbone Gear, Smart Hole, Centre Distance and Bolt Pattern. Cleaned-up dialogs (no logo, grouped inputs, one result line)
and a new Fusion-style icon set generated by `tools/icons.py`. Belt can now build from a Centre Distance line.
The new commands have not run in Fusion yet; 1.0.1's commands have. Use a duplicate part for the first run. In Lighten choose **Sketch only**, select the intended planar face, and inspect the closed profiles before attempting a cut. If switching from an older copy, stop it first and select the new folder. The two builds share an add-in ID.

## 1.0.1

The first version the team used: Pulley, Belt and Lighten.
