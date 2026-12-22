# Laser Sheet

Pack flat parts onto a piece of wood, around whatever has already been cut out of it, and save one DXF for LightBurn. Status:
**spec approved 2026-12-21; plan in `design/laser-sheet-plan.md`; built, but hidden until it has run in Fusion and LightBurn.** Mock-up: `design/laser-sheet-ui.html`. Icon: C,
`design/art-src/laser_icon.py`, PNGs in `resources/laser/`.

## What the user does

1. **Pick.** Select flat faces, whole flat bodies or sketch profiles, then OK. A body uses its largest flat face.
2. **Arrange.** A panel opens with the parts already packed. Draw the used areas, set copies, drag or turn parts.
3. **Save DXF.** One file goes to Downloads; a number is added if the name is taken. Nothing is saved before this button.

## Rules

| What | Rule | Source |
| --- | --- | --- |
| Sheet | 19.75 x 11 in, long side left to right. Editable; the last size is remembered | Team |
| Gap | 2 mm between parts, around used areas and along the edges. Editable | Team |
| Copies | Any number, typed or with - and +. No limit | Team |
| Used areas | Drawn only: a box, one freehand stroke, or clicked corners. Exact position and size can be typed. Never stored between sheets | Team: piles of odd scraps cannot be matched to files |
| Lengths | Shown in inches or mm. Typing `3 in` or `40 mm` always works | Mock-up |
| Packing | Parts drawn at an angle are straightened. Largest part first, turned in 90 degree steps, pushed to the left so the leftover stays in one piece. Small parts may go inside large openings | Mock-up |
| Moved parts | Stay where the user put them, unless a new used area covers them. Arrange again repacks everything | Mock-up |
| Changing a used area, the sheet, the gap or copies | Repacks at once. Undo and redo cover every change | Mock-up |
| Look | Flat and plain, like Fusion's own canvas, in its light and dark themes. Blue only for what is selected | Team |

## Problems it must catch

- **Blocks saving:** a part that overlaps another, touches a used area, or is off the sheet. It turns red and the reason is shown.
- **Shown, still saves:** parts that do not fit. The button says how many are saved ("Save 34 of 160 parts").
- **Warned at Pick:** parts of different thickness. Sketch profiles have no thickness, so they are not compared.
- **Refused at Pick:** a face that is not flat, or an outline that is not closed.
- **Checked again in Python before writing**, so a mistake in the panel cannot reach the laser: no overlaps, right gap, all on the sheet,
  every outline closed, part count as shown. If it fails, no file is written and the reason is shown.

## The DXF

- Millimeters, full size, with the unit written in the file (`$INSUNITS` = 4). LightBurn reads it when "Auto-detect units if possible" is on
  (Settings > Import / Export).
- Cut lines only, one layer. Every outline is one closed shape: LightBurn's Kerf Offset and "Cut inner shapes first" only work on closed shapes.
- Circles stay circles and arcs stay arcs. Other curves become short lines within 0.02 mm.
- Exact sizes, no allowance for the beam. LightBurn does that with Kerf Offset and reverses it for holes. Doing both would make parts too big.
- Inner shapes are written first: holes, then parts lying in an opening, then the outline around them. "Cut inner shapes first" should also be on in
  LightBurn, or a part in an opening may drop out before it is cut.
- The sheet's lower left corner is 0, 0.

## Check first in LightBurn

LightBurn's documentation does not answer two things, and the first one can ruin a cut on used wood. Make a small sample DXF and import it before building
the panel:

1. **Does the import keep its position?** The layout only lines up with the old holes if 0, 0 lands at the corner of the wood. If LightBurn moves it,
   the file gets a sheet outline on a second layer, to line up with and then switch off.
2. **A part inside another part's opening:** does Kerf Offset go the right way on all levels? Look in Preview. If not, keep parts out of openings.

## How it will work

| Piece | Where |
| --- | --- |
| Reading the picked shapes | `commands/laser_cmd.py`, using the edge reading in `lighten_cmd._curve_edge` |
| Panel | `resources/laser_panel/`, opened through `PanelCommand` (`commands/panel.py`), as a floating window |
| Packing and drawing | JavaScript in the panel, from the mock-up, so dragging and repacking are instant |
| Final check and DXF writing | `core/laser.py` (no Fusion, no new dependencies) |

The panel gets simplified outlines to draw and pack. It sends back only part number, position and turn for each copy. Python places the exact curves, checks
them and writes the file, so what is cut never depends on the simplified outlines.

## Tests

- `tests/test_laser.py`: a saved file read back gives the same sizes, arcs, count and order; the check refuses overlaps, a gap that is too small, parts
  off the sheet and open outlines.
- `tools/check_laser.cjs`: random sheets, used areas and copies packed in the real panel code, then checked by `core/laser.py`, which shares no code with it.
- In Fusion: pick each kind of shape, both themes, Windows and Mac. In LightBurn: measure one imported part. First real cut: cardboard, then a used scrap.

## Not included

Remembering sheets, tracing photos, engraving, several sheets at once, beam width settings, sending to LightBurn directly.

## Decided by the team (2026-12-21)

Icon C; used areas drawn only; plain Fusion look; no copy limit; 2 mm gap; LightBurn.
