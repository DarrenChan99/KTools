# Standoff command Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Standoff command that places goBILDA 1501 standoffs or 1106 square beams, screws and shims between two plates from picked hole edges.

**Architecture:** Fusion-free selection and measuring logic in `core/standoff.py` (tested with pytest); the dialog,
ray casting and body building in `commands/standoff_cmd.py`; stock tables in `config/hardware.json`.

**Tech Stack:** Python 3, Fusion API (`adsk.core`, `adsk.fusion`), pytest.

**Spec:** `design/standoff-spec.md`

## Global Constraints

- Never choose a part longer than the gap. Shim only when short by more than `shim_at` (default 0.5 mm).
- Stock lengths exactly as listed in the spec; unconfirmed values carry `"check": true`.
- Plain-language UI text; every input gets hover help in `commands/help_text.py`.
- `core/` has no Fusion imports.
- No git commits unless the user asks (repo has none yet).

## Review Focus

1. Plate B has its own hole on the same axis → rays beside the hole still hit plate B (test in Task 1).
2. Gap exactly equal to a stock length (float noise like 29.9999999) → that length, no shim (Task 1, `EPS = 1e-6`).
3. Very short part (3 mm standoff) → screws capped so they don't meet (Task 1 `screw` test).
4. Mixed holes where one has no facing plate → others still build, skipped hole named (Task 1 `measure` returns None; Task 2 result line).
5. Gap longer than every part with stacking off → clear error naming the longest part (Task 1).

---

### Task 1: Stock data and core logic

**Files:**
- Modify: `config/hardware.json` (add `standoffs`, `screws`)
- Create: `core/standoff.py`
- Test: `tests/test_standoff.py`

**Interfaces:**
- Produces:
  - `hardware.json["standoffs"][name] = {"shape": "round"|"square", "size": mm, "thread": "M4", "lengths": [...], "check": bool}`; names `"1501 Standoff (6 mm, M4)"`, `"1106 Square Beam (8 mm)"`.
  - `hardware.json["screws"]["M4"] = [5, ..., 60]`
  - `class StandoffError(ValueError)`
  - `choose(gap, lengths, shim_at=0.5, stack=False) -> dict(parts=[mm,...], length, short, shim)` (shim 0.0 when none)
  - `measure(rays, limit=400.0) -> dict(gap, a=(t0, t1), b=(t0, t1)) | None`; `rays` = list of rays, each a list of `(t, body_key)` hits along +direction; plate A is the body whose interval contains t = 0.
  - `screw(stock, plate, shim, engage, part_len) -> (length, warning_or_None)`
  - `summary(results) -> str` result line, `results` = list of `dict(choice=..., screws=(near, far), gap=...)` or `dict(error=str)`.

- [ ] **Step 1: Tests** — `test_exact_fit` (choose(30.0) → parts [30], shim 0), `test_float_noise` (29.9999999 → [30]),
  `test_short_under_threshold` (30.4 → [30], shim 0), `test_short_over_threshold` (31.4 with beam lengths → 1106: [24] … use 1501: 31.4 → [30], shim 1.4),
  `test_stack_beats_single` (75.0 stack on → sum 74 or 75 ≤ 75, 2 parts), `test_gap_too_small` (2.0 → StandoffError),
  `test_gap_too_large` (100.0 stack off → StandoffError mentioning "60"), `test_screw_capped_on_short_part`
  (screw(stock, 3.175, 0, 6, 3) → length ≤ 3.175 + 1.0), `test_measure_hole_in_plate_b`, `test_measure_nothing_facing` (None),
  `test_measure_takes_min_over_rays` (tilted plate).
- [ ] **Step 2:** `python3 -m pytest -q tests/test_standoff.py` → fails (no module).
- [ ] **Step 3:** Implement. Lengths loaded from JSON by the caller; `choose` builds candidates (singles, plus pair sums if stack), filters `≤ gap + EPS`.
- [ ] **Step 4:** tests pass.

### Task 2: Dialog and Fusion layer

**Files:**
- Create: `commands/standoff_cmd.py`
- Modify: `KTools.py` (import, add to `COMMANDS` after `SmartHoleCommand()`), `commands/help_text.py` (`'KToolsStandoff'` entry), `tools/check_dialogs.py` (add `'Standoff'` to the name loop; assert info says "Pick")

**Interfaces:**
- Consumes: Task 1 functions; `common.Command`, `add_dd`, `add_len`, `group`, `add_bool`, `tip`, `new_component`, `fits.load`, `fits.sizes`.
- Produces: `StandoffCommand` with `ID='KToolsStandoff'`, `NAME='Standoff'`, `ICON='standoff'`, `DELAY=0.30`.

- [ ] **Step 1:** Add `'Standoff'` to `tools/check_dialogs.py`; run → fails (no command).
- [ ] **Step 2:** Implement `build` (inputs per spec table, selection filter `CircularEdges`), `valid`, `wants_preview = valid`, `changed` (no picks → "Pick the hole edges on one plate."; with picks → measure + summary), `execute` (measure, choose, build bodies via `TemporaryBRepManager` into one base feature in a new `Standoffs` component).
- Fusion ray helper `_rays(edge, flip)`: axis from `edge.geometry` (center, normal); 4 origins at r = hole radius + 0.5 mm, each cast from `origin - dir*500` along `dir` with `root.findBRepUsingRay(..., BRepFaceEntityType, -1, False, hitPoints)`; convert hits to `(t - 500, body.entityToken)`. Auto direction: measure both signs, nearer wins; flip takes the other.
- [ ] **Step 3:** `python3 tools/check_dialogs.py` passes; full `pytest` passes; `cd tools && python3 check_live.py` passes.

### Task 3: Icon, docs, handoff

**Files:** `tools/icons.py` (`icon_standoff`, register in `ICONS`, `OUTPUT`), `resources/standoff/*`, `design/SETTINGS.md`, `design/review/review.html`, `design/HANDOFF.md`, `README.md`.

- [ ] **Step 1:** `python3 tools/icons.py` (needs node + Playwright); if unavailable, note it and leave the icon folder missing (command still registers without an icon).
- [ ] **Step 2:** `python3 tools/make_docs.py`, `python3 tools/review_page.py`.
- [ ] **Step 3:** HANDOFF: 1.3.0 entry, eight commands, Standoff Fusion calls under "Not verified", `check` values listed.
