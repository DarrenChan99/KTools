# CNC Plate

One command from finished aluminum plates to a checked, ready-to-cut job on the team's OMIO X8 router (Mach3). Status:
**built 2026-12-21; the finished command has not run in Fusion.** Mock-up: `design/cnc-plate-ui.html`. Icons: `design/art-src/cnc_icon.py`.

## What the user does

1. **Pick** (Design workspace). Select one or more flat plates and set copies. Stock thickness comes from the plates. Sheet
   size (12 x 24 in to start) and clamp border are remembered. With no sheet size KTools gives the smallest piece that works.
2. **Check** (Manufacture workspace). OK opens a new file holding only the arranged plates, with the setup and toolpaths made.
   The robot design is not changed. A short checklist sits beside Fusion's own simulation.
3. **Cut.** Save cut files writes one `.tap` per bit to Downloads (a number is added if the name is taken) and shows the steps at the machine. Nothing is saved before this button.

## Rules

| What | Rule | Source |
| --- | --- | --- |
| Bits | 4 mm and 3.175 mm end mills, 1 flute, 12 mm cutting length, 50 mm long | Labels in the team's photo |
| Files | One per bit, 4 mm first. **Never two bits in one file** | The post writes `T5` with no `M6`, so Mach3 would not stop |
| Holes 4.0-4.3 mm | 4 mm bit, `G83`, 2.5 mm pecks, 1000 mm/min, 24000 rpm | `motormountdrill4.tap`, `topfenderdrill4.tap` |
| Holes 3.0-3.4 mm | 3.175 mm bit, same cycle, first in the second file | `cnc temu m3 drilling.tap` |
| Holes under 3.0, or between 3.4 and 4.0 mm | Not cut; flagged | No bit fits |
| Openings up to two bits wide (6.35 mm) | 2D Contour without tabs: one trip round clears it | Ours |
| Larger holes, small openings | 2D Adaptive, 1 mm load, 1.85 mm stepdown, 600 mm/min, no stock to leave | Guide, aluminum template |
| Large openings | 2D Contour with tabs, so the loose middle stays put. Starting limit 40 mm, editable | Guide; the number is ours |
| Outlines | 2D Contour, last, 1 mm stepdown, 600 mm/min | Guide, contour files |
| Tabs | 1.5 mm wide, full thickness, six per plate: two on each long side, one on each short side; kept off corners and holes | Contour files. The guide says 1 mm wide |
| Cut-through | 2.1 mm below the plate | Guide, cut files |
| Layout | Neat rows, 90 degree turns only, long side on Y, copies together, 11 mm between plates | `motormountcontour4.tap` |
| Sheet | 12 x 24 in (304.8 x 609.6 mm), 24 in side on Y | Team, 2026-12-21 |
| Clamp border | Same width on all four sides, 1.5 in (38.1 mm) to start, editable. No cut enters it: plates start 5 mm inside, because the bit swings in from 4.1 mm outside a plate | Team; 4.1 mm measured in `motormountcontour4.tap` |
| Zero | Back right corner of the area inside the clamp border, top of the metal. The machine steps say how far in to move | Corner from the guide and cut files; the border is new. The old files left 1 mm to the plates |
| Largest sheet | 565 x 770 mm | WCProducts docs for the X8; confirm on the machine |

The Drive cut files show what was posted, not how the cuts turned out. The team's plates are often about 3.29 mm thick in CAD
(depth 5.39 less 2.1), so the thickness goes to the nearest of 3.175 and 2.6 mm within 0.2 mm; anything else is flagged.

## Problems it must catch

- Stops: not a flat plate, mixed thicknesses, plates that do not fit, a toolpath with an error or no moves.
- Needs a tick before saving: slots and inside corners too tight for the bit, holes no bit fits, countersinks and pockets that
  do not go through.
- **Reads every `.tap` back after saving**: one bit, right spindle speed, deepest Z as planned, no part of the bit inside the
  clamp border while cutting, hole count as planned. A file that fails is deleted and the reason shown.

## How it will work

| Piece | Where |
| --- | --- |
| Sorting features, layout, tabs, `.tap` check | `core/cnc.py` (no Fusion) |
| Dialog: reads and arranges the picked plates | `commands/cnc_cmd.py` |
| New file, setup, toolpaths, checks, saving | `commands/cnc_job.py` |
| Progress, checklist and machine steps | `resources/cnc_panel/` |
| Bits, feeds, limits | `config/cnc.json` |
| Cleaned copies of the team's three templates, with the real bits | `resources/cnc/` |

1. Copy each body with `TemporaryBRepManager`, lay it flat, place it, and add it to a new document in a base feature. The plates
   are already lined up with X, Y and Z, so the setup needs no picked axes.
2. Activate `CAMEnvironment`, add the setup, and make the operations with `createFromCAMTemplate2`. Set geometry with
   `CurveSelections` (`pockets`, `contours`), `holeFaces` and `tabPositions`. Through openings are picked by their bottom edges:
   `PocketSelection` takes flat faces only.
3. Generate toolpaths, wait on `GenerateToolpathFuture`, and show warnings in the checklist.
4. Save with `NCProgram.postProcess` and the team's `mach3mill.cps`, one program per bit.

The new document and workspace change run from a custom event, as in Parts Library, not inside the command's own event.

## What has run in Fusion

A probe script (deleted since) ran on 2026-12-21 in Fusion 2707.1.38. **Worked:** a new file and the workspace change from a custom event,
the zero corner, the three templates, a bit set from code, hole faces, chains on bottom edges, 12 of 12 tab points accepted, toolpaths for
all five operations, and posting with `mach3mill.cps`. The 4 mm hole file passed the checker.

It also found two faults, both fixed in the tool but **not run in Fusion again**:

- Fusion refuses a file in which one tool number is described in two ways. Every 3.175 mm operation now gets the same bit, word for word.
- Setting a bit resets pecks and layers to the bit's own 1.2 mm. They are now set after the bit.

**Not yet confirmed by eye:** the side of cut, the tabs in the cut, and saving. Fusion does not say which side of an
edge it will cut, so `Job.post_all()` looks in the posted
3.175 mm file for loops where the bit enters a plate, turns only those round (`turned_round`), and posts again. If a loop is still wrong the job stops.

**Second run (the real command, 2026-12-21 19:43):** the 3.175 mm file now posts and passed every check but one, a sideways fast move below the
top of the metal. The file was not kept, so the move was never seen. The check now follows the cut in order and refuses only fast moves that
touch metal still there; refused files are kept as `.txt` in the user's KTools folder, `cnc-refused`.

**Reloading:** Stop used to leave the old modules in memory, so a second run at 19:46 still used the old check. `KTools.py` now drops them on Stop.

**Speed (2026-12-21, stand-in Fusion, 2 plates of 301 holes and one with 24 pockets):** KTools' own work after OK went from 10 s to under 2 s.
Posting is the slow part KTools cannot shorten, so each file is posted once to check it and once to save it. Do not add trial posts or extra
`read_plate` calls: each Fusion call costs far more on a slow computer.

**Third run (1.6.1, 2026-12-21 21:05):** the 3.175 mm file passed every check, fast moves included, with six tabs. The hole file was refused by
mistake: the check rounded positions to 0.1 mm and -34.85 rounds either way. Fixed in 1.7.0 by matching each hole to its nearest one.

First real use: simulate, then an air cut above the metal, then one plate.

Tests outside Fusion: `tests/test_cnc.py` (rules and file checks) and `tools/check_cnc.py` (the whole command against a stand-in Fusion that
cuts on either side of an edge).

## Not included

Tight nesting, other materials, two-sided parts, uploading to Drive.

## Decided by the team (2026-12-21)

Icon D (PNGs in `resources/cnc/`, with simpler 32 and 16 px drawings); M4 holes cut at 4.0 mm; six tabs per plate; 24000 rpm for the 4 mm bit;
12 x 24 in sheet; 1.5 in clamp border; files go to Downloads.
