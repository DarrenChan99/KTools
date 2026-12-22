# Design Review Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A docked KTools panel that checks an assembly for overlaps, tight gaps, thin spots, floating parts, wrong holes and leftovers, with a Copy for Agent button.

**Architecture:** `core/review.py` holds every rule and works on plain data in mm. `commands/review_scan.py` reads the
Fusion model as a generator, so it can run in short pieces. `commands/review_cmd.py` drives the scan and the panel.
Tasks 1 to 4 end in a probe the user runs on the real robot; **Tasks 5 to 8 do not start until its results are in.**

**Tech Stack:** Python 3 standard library, Fusion API, plain HTML/JS in a Fusion palette (Chromium 122), pytest.

**Spec:** `design/design-review-spec.md`

## Global Constraints

- `core/` has no Fusion imports and no numpy (Fusion's Python has neither pytest nor numpy).
- Fusion works in cm; `core/review.py` works in mm. Convert only in `review_scan.py`.
- Reports only. Nothing in the model changes except the `KTools/review` attribute on the root component.
- Nothing is sent anywhere by KTools.
- Plain-language text in the panel; a failed check never reads as "no problems".
- Starting limits (mm): overlap 10 mm³, touch 0.01, gap 0.2, thin 1.2 (3D print) and 2.0 (CNC, laser), hole 0.03 to 0.3,
  out of line 0.1 to 1.5, stray 5 mm³.
- No git commits, pushes or releases unless the user asks.
- Fusion cannot run in agent sessions: say what was only tested outside Fusion.

## Review Focus

1. A design with one loose body and no components: no Floating finding, no crash (Task 1).
2. Several copies of one component, moved and rotated: holes and thin spots land at each copy's real position (Task 3).
3. An ignored pair found again in the other order (B, A) stays ignored (Task 7).
4. Part names with `<`, `&` or `|`: shown as typed in the panel and do not break the copied table (Tasks 6 and 7).
5. The design is edited or closed in the middle of a scan: the scan stops with a message and no stale "all clear" (Task 6).

## Files

| File | Job |
| --- | --- |
| `core/review.py` (new) | Limits, rules, grouping, ignore matching, agent text |
| `commands/review_scan.py` (new) | Read bodies, holes, outlines and distances from Fusion |
| `commands/review_cmd.py` (new) | Button, timer, messages, zoom, pictures, clipboard |
| `commands/panel.py` (new) | Palette and event code shared with Parts Library |
| `resources/review_panel/panel.html`, `panel.js` (new) | The panel |
| `tools/ReviewProbe/` (new, deleted after Task 4) | Timing run on the real robot |
| `tests/test_review.py` (new), `tools/check_dialogs.py` | Checks |

---

### Task 1: Rules for pairs, holes and leftovers

**Files:** Create `core/review.py`, `tests/test_review.py`

**Interfaces, produced:**

```python
MUST, LOOK = 'must', 'look'
LIMITS = dict(overlap=10.0, touch=0.01, gap=0.2, thin_print=1.2, thin_cut=2.0, hole_lo=0.03, hole_hi=0.3,
              line_lo=0.1, line_hi=1.5, stray=5.0)
Body = namedtuple('Body', 'id comp name box volume material bought kind matrix')
    # id: int. comp: component id. box: (min xyz, max xyz). kind: None, 'gear', 'pulley' or 'belt' (made by KTools).
    # matrix: 16 numbers, row by row, translation in mm.
Pair = namedtuple('Pair', 'a b gap overlap at')     # body ids, gap mm (0 = touching), overlap mm³, point
Cyl = namedtuple('Cyl', 'body at axis dia inside made')   # inside: a hole. made: by Smart Hole or Bolt Pattern
Finding = namedtuple('Finding', 'check level bodies value limit at text')   # bodies: tuple of ids

nearby(bodies, reach) -> [(id, id)]
coaxial(cyls_a, cyls_b, slack=0.5) -> bool          # a hole on one side, a shaft or hole on the other, same axis
overlaps(bodies, pairs, cyls, limits) -> [Finding]
tight(bodies, pairs, cyls, limits) -> [Finding]
floating(bodies, pairs, joints, limits) -> [Finding]      # joints: [(id, id)]
hole_sizes(bodies, cyls, hw, limits) -> [Finding]         # both hole checks; hw from fits.load()
out_of_line(bodies, pairs, cyls, limits) -> [Finding]
leftovers(bodies, limits) -> [Finding]                    # duplicates and stray bodies
```

`bodies` is always a dict of id to `Body`. Check names are the spec's: Overlap, Tight gap, Floating, Thin spot, Hole size,
Hole without clearance, Holes out of line, Duplicate, Stray body.

- [ ] **Step 1: Write the failing tests**, one found and one not found per rule, using small helpers `body(...)` and `hole(...)`:

| Test | Asserts |
| --- | --- |
| `test_nearby_matches_brute_force` | 200 random boxes give the same pairs as comparing every box |
| `test_motor_in_channel_is_found` | bought + bought, 500 mm³ → one Overlap, `MUST` |
| `test_screw_in_its_hole_is_not_an_overlap` | "M4 Socket Head Screw", coaxial with a hole → none |
| `test_screw_through_solid_is_an_overlap` | same screw, no coaxial hole → one |
| `test_ktools_gears_may_overlap` | gear + gear and pulley + belt → none; gear + plate → one |
| `test_tiny_overlap_is_skipped` | 9.9 mm³ none, 10.1 mm³ one |
| `test_tight_gap` | 0.15 → one; 0.0, 0.01 and 0.25 → none; same `comp` → none; shaft in coaxial hole → none |
| `test_floating_group_is_one_finding` | three connected bodies away from the robot → one finding naming three ids |
| `test_joint_or_small_gap_connects` | joint only → none; gap 0.15 only → none |
| `test_single_body_does_not_float` | one body → none |
| `test_hole_near_a_size` | printed 4.35 → Hole size, text names M4 clearance 4.5; 4.5 → none; `made=True` → none; bought → none |
| `test_users_saved_size_counts` | with `hw['_user']` M4 clearance 4.35 for 3D print → none |
| `test_nominal_hole` | plain 4.0 → Hole without clearance, not also Hole size |
| `test_out_of_line` | touching plates, axes 0.4 apart → one; 0.05 and 2.0 → none; plates not connected → none |
| `test_duplicates_and_strays` | same comp and matrix → one Duplicate; 4 mm³ → one Stray body |

- [ ] **Step 2:** `python3 -m pytest -q tests/test_review.py` → fails, no module `core.review`.
- [ ] **Step 3: Implement.** `nearby` sorts by minimum x and sweeps. A fastener is a name with one of screw, bolt, nut, washer,
  insert, standoff as a whole word, plural allowed. Connected means overlapping, gap up to `limits['gap']`, or jointed. The process is
  `fits.guess_process(material)`. Out of line compares holes whose axes are within 1 degree and that face each other
  (ends within 5 mm along the axis), taking only the nearest hole on the other part.
- [ ] **Step 4:** Tests pass.

### Task 2: Thin spots, limits and grouping

**Files:** Modify `core/review.py`, `tests/test_review.py`

**Interfaces, produced:**

```python
widths(loops, samples=1200) -> [(width, (x, y), (i, j))]   # loops: closed polylines, outline first; thinnest per loop pair
thin(body, found, limits) -> [Finding]                     # found: [(width, xyz)]; MUST below half the limit
rank(findings, bodies) -> [dict(check, level, title, text, count, items=[Finding])]   # MUST first, then worst value/limit
load_limits() / save_limits(changes) / reset_limits()      # my_review.json in fits.user_dir()
```

- [ ] **Step 1: Write the failing tests**

| Test | Asserts |
| --- | --- |
| `test_known_beam` | 60 x 40 plate, two 20 x 30 windows 1.5 apart → thinnest 1.5 ± 0.02 between those loops |
| `test_hole_near_edge` | 4 mm hole centred 3.0 from an edge → 1.0 ± 0.05 |
| `test_narrow_neck_in_the_outline` | a waist 1.8 wide in one outline → 1.8 ± 0.02 |
| `test_sharp_corner_is_not_thin` | a 20 degree triangle tip → nothing under 2.0 at the tip |
| `test_gap_between_parts_of_a_slot_is_not_material` | 1 mm wide slot in a wide plate → no width near 1.0 |
| `test_limit_follows_the_process` | 1.5 wide: PLA none, Aluminum one `LOOK`; 0.9 in aluminum `MUST` |
| `test_same_problem_is_one_line` | four copies of one plate, same thin spot → one row, count 4 |
| `test_limits_are_kept_per_user` | save, load, reset; zero, negative, text and unknown keys are refused with `ValueError` |

- [ ] **Step 2:** Run them; the new ones fail.
- [ ] **Step 3: Implement.** `widths`: orient the loops so the inward normal points into material; spread the samples over the loops by length,
  at least 24 each; from each sample find the nearest segment along the inward normal; keep the hit only if the two normals
  are within 30 degrees of opposite. Files are written like `fits._write_user` (temporary file, then replace).
- [ ] **Step 4:** All tests pass, and a 40-hole plate takes under 1 second (print the time, do not assert it).

### Task 3: Read the Fusion model

**Files:** Create `commands/review_scan.py`; modify `tools/check_dialogs.py` (new function `design_review`)

**Interfaces, produced:**

```python
class Scan:
    def __init__(self, design, limits, hw, only=()):    # only: selected occurrences or bodies; empty = everything visible
    def steps(self):          # generator; yields (text, done, total) after each small piece of work
    bodies, entities          # {id: Body}, {id: BRepBody in the root's context}
    findings                  # list, grows during the scan
    failed                    # {check name: number of bodies or pairs that could not be checked}
    seconds                   # {step name: float}
    finished                  # True only after the last step
    def changed(self):        # True if the document, timeline length, marker or any body's revisionId differs from the start
```

Steps, in the spec's order: collect, nearby, overlap, distance, holes, thin spots. A check whose whole step fails gets a
`failed` entry and the next step still runs.

- [ ] **Step 1: Write the failing check** `design_review()` in `check_dialogs.py`, with a stand-in scene in cm: two copies of a plate
  (one moved 100 mm and turned 90 degrees), one motor inside a channel, one far-away body. Assert:
  - one Overlap, one Floating; positions in mm.
  - the plate's off-size hole is reported once per copy, at each copy's own position.
  - the plate's faces are read once, not twice.
  - `measureMinimumDistance` is not called for pairs the interference call settled.
  - with `analyzeInterference` raising, `failed` names Overlap, the distance step measures every nearby pair, and
    `finished` is still True.
  - an empty design finishes with no findings.
- [ ] **Step 2:** `python3 tools/check_dialogs.py` → fails on the import.
- [ ] **Step 3: Implement.** Visible bodies come from `root.bRepBodies` and each visible occurrence in `root.allOccurrences`, as
  proxies. `bought` is the attribute `KTools/part` or `KTools/standoff` on the component or any parent. `kind` comes from the
  attributes `gear` and `pulley`, and for belts from the icon's component (add `KTools/belt` in `belt_cmd.py` if there is no attribute yet).
  Holes made by KTools are the faces of the features from `design.findAttributes('KTools', 'hole')`. Holes must be full cylinders of
  2 to 30 mm. A body is a flat plate if its two largest faces are parallel planes with almost equal area.
  With `only` set, keep only pairs with a selected body, and skip Floating (it needs the whole robot).
- [ ] **Step 4:** `python3 tools/check_dialogs.py` and `python3 -m pytest -q tests` pass.

### Task 4: The probe, then stop

**Files:** Create `tools/ReviewProbe/ReviewProbe.py`, `ReviewProbe.manifest`

**Consumes:** `Scan`, `review.rank`, `review.load_limits`. Loads a KTools folder the way `tools/KToolsBench` does (`load`).

- [ ] **Step 1: Write the script.** It runs one full scan on the open design and writes `~/KTools-review-probe.txt`: Fusion version, body and nearby
  pair counts, seconds per step, `failed`, then the ranked findings, each numbered with an empty "real? y/n". It also runs the overlap
  step's pairs through `measureMinimumDistance` (at most 200) and reports how often touching disagrees. It changes nothing in the design.
- [ ] **Step 2:** Run it against the Task 3 stand-in scene from `check_dialogs.py`; the file has all sections.
- [ ] **Step 3: STOP.** Give the user the steps: save the robot, Utilities > Scripts and Add-Ins > + > `tools/ReviewProbe` > Run, mark y or n, send
  the file back.
- [ ] **Step 4: Decide with the user**, and write the outcome into the spec:
  - Over 30 s: thin spots only with Check selected. Still over: distance only for pairs with one of the team's own parts.
  - Touching disagrees: measure every nearby pair.
  - A check under half useful after tuning its limits: leave it out.
- [ ] **Step 5:** Delete `tools/ReviewProbe/`.

---

### Task 5: Shared panel code

**Files:** Create `commands/panel.py`; modify `commands/parts_cmd.py`

**Interfaces, produced:**

```python
class PanelCommand(common.Command):
    PALETTE = EVENT = PAGE = ''        # PAGE: folder in resources/ that holds panel.html
    SIZE, MIN = (340, 720), (280, 420)
    def show(self); def send(self, action, data); def theme(self); def shutdown(self)
    def message(self, action, data)    # from the page
    def fired(self, data)              # custom event, on Fusion's thread
    def problem(self, stage, err)      # shown in the page through support.explain
```

- [ ] **Step 1:** Run `python3 tools/check_dialogs.py`; the Parts Library line passes (the baseline).
- [ ] **Step 2:** Move `show`, `_listen`, `shutdown`, `send`, `theme`, `opener` and the three handlers out of `parts_cmd.py`. Ids stay
  `KToolsPartsPanel` and `KTools.Parts`. `opens['KToolsParts']=='_Open'` still holds.
- [ ] **Step 3:** The same check passes with no change to `parts_library()`.

### Task 6: The Design Review panel

**Files:** Create `commands/review_cmd.py`, `resources/review_panel/panel.html`, `panel.js`; modify `KTools.py`, `tools/dialog_spec.py`,
`tools/check_dialogs.py`

**Interfaces:**
- Consumes: `PanelCommand`, `Scan`, `rank`, `load_limits`, `save_limits`, `reset_limits`.
- Produces: `class ReviewCommand(PanelCommand)` with `ID='KToolsReview'`, `NAME='Design Review'`, `ICON='review'`, `PALETTE='KToolsReviewPanel'`,
  `EVENT='KTools.Review'`, `PAGE='review_panel'`.
- Page to Python: `ready`, `check {selected}`, `stop`, `show {row}`, `limits {changes}`, `reset`.
- Python to page: `theme`, `limits`, `progress {text, done, total}`, `result {rows, bodies, time, finished, failed, note}`, `status {text, error}`.

- [ ] **Step 1: Write the failing checks** in `design_review()`:
  - `check` runs to the end through repeated events and sends one `result`; `stop` halfway sends `finished: false` with the findings so far.
  - `check` with nothing selected and `selected: true` → "Select one or more parts first."; no design → "Open a design first."
  - a changed `revisionId` during the scan → "The design changed. Check again.", `finished: false`.
  - a failed check gives a `result` whose `failed` names it.
  - `show` selects the bodies and moves the camera to the finding; a deleted body → "Changed, check again".
- [ ] **Step 2:** They fail.
- [ ] **Step 3: Implement the command.** Each event runs `next()` on the generator for up to 0.2 s, then a 20 ms `threading.Timer` fires the next event.
  Only `fireCustomEvent` runs off Fusion's thread. Zoom keeps the view direction, sets `camera.target` to the finding and sizes the view to
  the smaller body, at least 30 mm.
- [ ] **Step 4: Implement the page.** Reuse the colors and control styles from `parts_panel/panel.html`. All names go in with `textContent`.
  Rows are buttons, so the keyboard works; the level is a word as well as a color. States: not run yet, checking, results, no problems,
  stopped, failed checks.
- [ ] **Step 5:** Check the page in headless Chrome with sample data in both themes at 280 and 340 px, including a part named `<b>A&B|C</b>`.
  Look at the screenshots. Nothing is cut off and the name shows as typed.
- [ ] **Step 6:** All checks pass.

### Task 7: Ignore and Copy for Agent

**Files:** Modify `core/review.py`, `commands/review_cmd.py`, `resources/review_panel/*`, `tests/test_review.py`, `tools/check_dialogs.py`

**Interfaces, produced:**

```python
ignored(finding, entries, worse=0.2) -> bool     # entries: [dict(check, bodies=[ids], value)], ids already resolved
agent_text(info, rows, bodies, limits, failed, folder) -> str     # info: dict(name, date, finished)
ReviewCommand.clip(text) -> bool                 # pbcopy on Mac, clip (UTF-16) on Windows
```

- Page to Python: `ignore {row}`, `restore {row}`, `copy`. `result` gains `hidden`, the ignored rows.
- Attribute `KTools/review` holds JSON `[{"check", "tokens": [...], "value"}]`. An entry on the team's own copied component covers all copies.

- [ ] **Step 1: Write the failing tests**
  - `test_ignored_in_either_order`: (1, 2) saved, (2, 1) found → True.
  - `test_ignored_comes_back_when_worse`: gap 0.15 saved: 0.14 → True, 0.11 → False; overlap 100 saved: 115 → True, 130 → False.
  - `test_agent_text`: contains every shown finding, each limit, the failed check, "not finished" when stopped, the known gaps, the picture folder, and
    no ignored finding; a `|` in a name is escaped so each table row keeps its columns.
  - In `design_review()`: ignore, check again, still hidden; tokens are never compared as strings (the stand-in returns a new token string
    each time); restore brings it back; copy saves at most six pictures, puts camera and selection back even when a picture fails, and
    writes `review.md` in the folder when the clipboard fails.
- [ ] **Step 2:** They fail.
- [ ] **Step 3: Implement.** Pictures go to `fits.user_dir()/review/`; only KTools' own `finding-1.png` to `finding-6.png` and `review.md` there are
  replaced. The request text at the end of `agent_text` is the one in the spec's Copy for Agent section.
- [ ] **Step 4:** All checks pass.

### Task 8: Icon, help and handoff

**Files:** Modify `tools/icons.py`, `commands/help_text.py`, `design/GUIDE.md`, `design/HANDOFF.md`, `design/FUSION-TEST-HANDOFF.md`,
`design/README.md`, `README.md`, `CHANGELOG.md`

- [ ] **Step 1:** Draw `resources/review/` in `tools/icons.py` (a plate with a magnifier, same style and sizes as Smart Hole). Look at 16 and 32 px on both themes.
- [ ] **Step 2:** Write the button's hover text and a GUIDE section: each check, its limit, the known gaps, and that ignoring marks the design changed.
- [ ] **Step 3:** Add Fusion tests DR1 to DR8: one planted mistake per check group, Stop, click to zoom, ignore after reopening a saved file, Copy for Agent on Mac and Windows.
- [ ] **Step 4:** Run everything: `python3 -m pytest -q tests`, `python3 tools/check_dialogs.py`, `python3 tools/check_editing.py`,
  `cd tools && python3 check_live.py`, `python3 tools/golden.py`, then `make_docs.py` and `review_page.py`.
- [ ] **Step 5:** Update HANDOFF: what was built, what ran in Fusion (only the probe) and what to check first. Ask the user before any commit or release.
