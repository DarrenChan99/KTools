# Laser Sheet Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A KTools command that packs picked flat parts onto a piece of wood, around used areas the user draws, and saves one checked DXF for LightBurn.

**Architecture:** `core/laser.py` places exact curves, checks the layout and writes the DXF. `resources/laser_panel/` packs and draws simplified
outlines in a Fusion palette. `commands/laser_cmd.py` reads the picks and carries messages between the two. The panel returns only poses, so
the DXF always comes from the exact curves.

**Tech Stack:** Python 3 standard library, Fusion API, plain HTML/JS (Chromium 122), pytest, Node for the packing check.

**Spec:** `design/laser-sheet-spec.md`. Working look and packing code: `design/laser-sheet-ui.html`.

## Global Constraints

- `core/` has no Fusion imports and no new dependencies. Fusion works in cm, everything here in mm; convert only in `commands/laser_cmd.py`.
- Sheet 19.75 x 11 in (501.65 x 279.4 mm) and gap 2 mm to start; both editable. No limit on copies.
- Used areas are never saved to disk.
- DXF: millimeters, `$INSUNITS` 4, one layer, closed shapes, circles and arcs kept, other curves within 0.02 mm, no beam allowance.
- Files go to Downloads and never replace an existing file. Nothing in the Fusion design changes.
- Plain-language text; hover help on every dialog input (`commands/help_text.py`).
- `RELEASED = False` until it has passed in Fusion. No commits, pushes or releases unless the user asks, so tasks end with tests, not a commit.
- Say what was only tested outside Fusion.

## Coordinates and types (used by every task)

- Edge: `('L', p0, p1)`, `('A', p0, pm, p1)`, `('C', c, r)`, `('P', [p...])`, as `_curve_edge` returns them. Loop: a list of edges.
- Part: `dict(name=str, thick=float or None, loops=[outer, inner, ...])`.
- Sheet coordinates: mm, x right, **y down** from the top left corner, as in the panel. `part()` turns the picked shape y down, and `dxf()` turns the
  sheet back to y up with 0, 0 at the lower left, so parts are never mirrored.
- Pose: `(i, x, y, a)`: part index, then turn by `a` degrees about the part's own 0, 0, then move by x, y.
- Layout: `dict(sheet=(w, h), gap=float, used=[polygon, ...], poses=[pose, ...])`.

## Review Focus

1. A face with a blind pocket or countersink: its outline looks like a hole and would be cut right through. The user is warned by name (Task 4).
2. Picking again with the panel open: drawn used areas and the sheet size stay (Task 4).
3. The same component picked several times: one row with that many copies, not many rows (Task 4).
4. A file name with `/`, `:`, or nothing in it: a safe name, still in Downloads (Task 2).
5. Several hundred small parts: the check before saving stays under 3 seconds (Task 2).

---

### Task 1: DXF writer and the LightBurn test file

**Files:** Create `core/laser.py`, `tests/test_laser.py`, `tools/laser_sample.py`.

**Interfaces, produces:**
- `part(name, loops, thick=None) -> dict`: orders each loop with `domain.order_loop`, turns it y down, moves its corner to 0, 0. Raises `ValueError`
  naming the part when a loop's ends are more than 0.01 mm apart.
- `place(part, pose) -> loops`: exact edges on the sheet.
- `dxf(parts, layout, guide=False) -> str`: `guide` adds the sheet outline on a second layer named `SHEET`.
- `read_dxf(text) -> dict(units=int, shapes=[dict(layer, kind, points, bulges, closed) or dict(layer, kind='CIRCLE', c, r)])`: reads what `dxf()` writes.

- [ ] **Step 1: Failing tests** in `tests/test_laser.py`. Fixture `plate()`: 60 x 40 mm, one rounded corner of radius 5, a 30 x 20 opening and a 4 mm hole.
  Fixture `ell()`: an L with arms of 30 and 20 mm, which is not its own mirror image.
  - `test_units_and_layer`: `units == 4`; every shape is closed and on layer `CUT`.
  - `test_exact_shapes`: the 4 mm hole comes back as one `CIRCLE`, `r == 2`; the corner as one bulge, `abs(bulge) == approx(tan(pi / 8))`.
  - `test_position_and_size`: pose `(0, 50, 30, 0)` on a 501.65 x 279.4 sheet gives x 50 to 110, y 209.4 to 249.4.
  - `test_not_mirrored`: `ell()` at 0, 90, 180 and 270 degrees keeps the same turning direction and corner order as the picked shape.
  - `test_inner_first`: a washer placed in the plate's opening gives the order washer hole, washer outline, plate opening, plate outline.
  - `test_free_curve`: a `'P'` edge through points of an ellipse becomes line segments through the same points.
  - `test_open_outline_refused`: a square with a 0.5 mm gap raises `ValueError` with the part's name in it.
- [ ] **Step 2:** Run `python3 -m pytest -q tests/test_laser.py`. Expected: fails, no module `core.laser`.
- [ ] **Step 3: Implement.** ASCII DXF, version `AC1009`: `CIRCLE`, and closed `POLYLINE` with `VERTEX` bulges for everything else. Bulge is
  `tan(sweep / 4)`, negative when clockwise. Order shapes by how many other shapes contain them, deepest first.
- [ ] **Step 4:** Run the tests. Expected: all pass.
- [ ] **Step 5: Sample files.** `tools/laser_sample.py` writes `KTools laser test.dxf` and `KTools laser test with sheet.dxf` (`guide=True`) to
  Downloads: the plate at `(50, 30)` with a washer in its opening, and `ell()` near the lower right corner. It prints the X, Y, width and height LightBurn should show.
- [ ] **Step 6: The user imports both into LightBurn** and reports the size, the position, whether the plate has one outline, and, with Kerf Offset at 1 mm,
  whether Preview grows both outlines and shrinks both holes.

**Decisions from the result, before Task 4:**

| Result | Do |
| --- | --- |
| Position kept | `guide=False` |
| Position lost | `guide=True`, and the saved message says to line up `SHEET`, then turn its output off |
| Size wrong with auto-detect units on | Write `AC1015` with `LWPOLYLINE` and test again |
| Washer offset the wrong way | The packing map in Task 3 fills part openings, and `check()` refuses a part inside another |

### Task 2: Check and save

**Files:** Modify `core/laser.py`, `tests/test_laser.py`.

**Interfaces, produces:**
- `check(parts, layout) -> [str]`: reasons not to cut; empty when it is fine.
- `save(parts, layout, name, folder=None, guide=False) -> path`: runs `check`, writes, reads the file back and compares shapes; `folder` defaults to `~/Downloads`.
- `load_settings() -> dict(sheet, gap)` and `save_settings(sheet, gap)`: `laser_sheet.json` in `fits.user_dir()`, written as in `review.save_limits`.

- [ ] **Step 1: Failing tests**
  - `test_check`: one case each, matched on the words `overlap`, `gap`, `used area`, `off the sheet`: two plates 1 mm into each other; 1.5 mm apart with gap
    2; a plate over a used triangle; a plate 1 mm from the edge. Plates exactly 2 mm apart return `[]`.
  - `test_inside_is_an_overlap`: a washer wholly on a plate's solid wood, touching no outline, is an overlap; so is a used area wholly inside a part.
  - `test_part_in_opening_is_fine`: a washer in the opening with 2 mm all round returns `[]`.
  - `test_save_never_replaces`: saving `robot` twice gives `robot.dxf` and `robot 2.dxf`.
  - `test_names`: `'a/b:c'` and `''` both give a file directly inside the folder; the empty one is `laser sheet.dxf`.
  - `test_bad_layout_writes_nothing`: overlapping parts raise `ValueError` and the folder stays empty.
  - `test_bad_file_is_removed`: with `read_dxf` patched to lose a shape, `save` raises and leaves no file.
  - `test_many_parts`: 400 discs of 10 mm in a grid are checked in under 3 seconds.
  - `test_settings`: a broken file gives 501.65 x 279.4 and 2; saved values come back.
- [ ] **Step 2:** Run. Expected: the new tests fail.
- [ ] **Step 3: Implement.** Compare polylines within 0.02 mm of the curves, allow 0.1 mm below the gap (both panel outlines may be 0.05 mm off), and skip pairs whose
  boxes are further apart than the gap.
- [ ] **Step 4:** Run. Expected: all pass.

### Task 3: The panel

**Files:** Create `resources/laser_panel/pack.js`, `panel.js`, `panel.html`, and `tools/check_laser.cjs`.

**Interfaces:**
- Consumes: `check()` from Task 2.
- `pack.js` works in the page and in Node: `pack(state) -> {put, out}` and `wrong(pose, state) -> string`, moved from the mock-up.
- To Python: `ready {}`; `save {name, sheet, gap, used, poses}`; `settings {sheet, gap}`; `pick {}`.
- From Python: `theme {name}`; `parts {parts: [{name, copies, loops: [[[x, y], ...], ...]}], sheet, gap, warnings: [str]}`; `status {text, error, busy}`; `saved {file, count}`.

- [ ] **Step 1: Failing check** `tools/check_laser.cjs`: 200 random jobs with a fixed seed (sheet, gap 0 to 6 mm, up to 5 used areas, up to 60 copies of 5 shapes), packed
  by `pack.js`, then sent as JSON to `core.laser.check` in one Python process. It fails on any reason returned, or if `put` and `out` do not add up to the copies asked for.
- [ ] **Step 2:** Run `node tools/check_laser.cjs`. Expected: fails, no `pack.js`.
- [ ] **Step 3: Implement `pack.js`** from the mock-up's packing and distance code. Poses sent to Python turn about the part's 0, 0, not its corner.
- [ ] **Step 4:** Run. Expected: `200 jobs, 0 problems`, in under a minute.
- [ ] **Step 5: Build `panel.html` and `panel.js`** from the mock-up's second screen, without the page around it. Changes: parts and warnings come from the `parts` message; Back
  becomes Pick parts; Save sends `save`, then shows what Python answers; a second `parts` message keeps the sheet and used areas and clears undo.
- [ ] **Step 6:** Drive it in Chrome with a stand-in `adsk`: draw all three kinds of used area, drag a part onto another (Save is off), undo, type 150 copies, save.
  Check the `save` message with `core.laser.check`. Look at both themes.

### Task 4: The Fusion command

**Files:** Create `commands/laser_cmd.py`, `tools/check_laser.py`. Modify `commands/common.py`, `commands/lighten_cmd.py`, `commands/panel.py`, `KTools.py`,
`commands/help_text.py`, `tools/check_dialogs.py`, `core/laser.py`, `tests/test_laser.py`.

**Interfaces:**
- Consumes: `part`, `save`, `load_settings`, `save_settings`; the messages in Task 3.
- `common.curve_edge(geom, ev, to2d)`: `_curve_edge` moved from `lighten_cmd.py`, which now imports it.
- `common.Command.close_queue()`: the current body of `shutdown()`. `_Created` calls it in place of `shutdown()`, because `PanelCommand.shutdown()` closes the panel and would lose
  the drawn areas each time the dialog opens.
- `PanelCommand.DOCK = True`; `LaserCommand` sets it to `False` for a floating window, `SIZE` 1180 x 760.
- `laser.not_through(front, back) -> int`: how many inner loops on the picked face have no match (area within 1%) on the opposite face.
- `laser.outline(part) -> polygons` within 0.05 mm, for the panel.

- [ ] **Step 1: Failing tests.** In `tests/test_laser.py`: `not_through` is 0 for a plain plate, 1 for a blind pocket and 1 for a countersink. In `tools/check_laser.py`, on
  stand-in Fusion objects as in `tools/check_review.py`: a face, a body and a sketch profile each give the right size in mm; a tilted face gives its true size; two copies
  of one component give one part with 2 copies; 3 mm and 6 mm parts give one thickness warning; a pocket gives a warning naming the part; a curved face is refused; opening
  the dialog again leaves the panel in place.
- [ ] **Step 2:** Run both. Expected: they fail.
- [ ] **Step 3: Implement.** One selection input `parts` taking `PlanarFaces`, `SolidBodies` and `Profiles`, and the info line; no preview. OK fires the custom event, which shows the
  panel and sends `parts` when the page says `ready`. `pick` runs the command again from `fired()`.
- [ ] **Step 4:** Run `tools/check_laser.py`, then `tools/check_dialogs.py`, `cd tools && python3 check_live.py`, and the tests for Lighten. Expected: all pass, and
  `python3 tools/golden.py` still matches.

### Task 5: Docs, review page and hand-off

**Files:** Modify `tools/review_page.py`, `design/GUIDE.md`, `design/HANDOFF.md`, `design/FUSION-TEST-HANDOFF.md`, `CHANGELOG.md`; regenerate `design/SETTINGS.md` and
`design/review/review.html`.

- [ ] **Step 1:** Add the command, its icon and the LightBurn settings it relies on: Auto-detect units, Cut inner shapes first, Kerf Offset.
- [ ] **Step 2:** Add tests L1 to L6 to `FUSION-TEST-HANDOFF.md`: pick each kind of shape; pick again keeps the used areas; both themes; Windows and Mac; one part
  measured in LightBurn; a cardboard cut, then a used scrap.
- [ ] **Step 3:** Run every check in the "How to work on it" section of `HANDOFF.md`. Expected: all pass.
- [ ] **Step 4:** The user runs L1 to L6. Only then set `RELEASED = True`.
