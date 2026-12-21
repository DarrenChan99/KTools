# Update-preview button Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Previews run only when you press Update preview (or with Auto preview ticked), previews of
Gear and Lighten are simplified, and OK always runs the full build.

**Architecture:** A shared footer helper in `commands/common.py` adds Auto preview, Update preview
and the info line to every dialog. `_Preview.notify` alone decides whether to build. `_Changed` records
a button press. `live.PreviewQueue` stays, for Auto mode only. Gear and Lighten branch on `preview` in
`execute` to skip their expensive features.

**Tech Stack:** Python 3 inside Fusion's `adsk` API; offline checks use the stand-ins in `tools/`.

**Spec:** `design/preview-button-spec.md`

## Global Constraints

- Button id `update`, label `Update preview`, push button (`addBoolValueInput('update', 'Update preview', False, '', False)`).
- Checkbox id `preview`, label `Auto preview`, default **off**.
- Stale message, exact: `Settings changed. Press Update preview to see them.`
- Timing suffix, exact format: `<br>Preview %.1f s`.
- `args.isValidResult` is always `False` in `_Preview.notify`.
- Fusion is not run by agents. Say "tested outside Fusion only" in HANDOFF.

## Review Focus

1. **Button pressed while the inputs are invalid.** No build, and the info line keeps the validation message, not the stale text. Test: `check_live`, invalid inputs plus the button, means no `execute`.
2. **A change after a button press.** It must not keep `requested` set, or the next unrelated edit would build. Test: button, then preview fires, then an edit; the second preview event does not build.
3. **Auto on, typing.** Behaves like 1.2.0: the timer is scheduled, and an `executePreview` while it is pending does nothing. Already covered by the existing `check_live` flow, with Auto ticked first.
4. **The command's `changed()` writes its own message.** Gear's OD line and Smart Hole's "saved on OK" must survive. When `changed()` wrote new text, the stale prompt goes below it instead of replacing it. Test: the `check_dialogs` Gear mate assertion still passes.
5. **Preview throws.** The error shows in the info line and `isValidResult` stays False. This is the existing `check_live` Lighten error case, kept.

---

### Task 1: Shared footer, preview gate, OK always full

**Files:**
- Modify: `commands/common.py` (`_Preview`, `_Changed`, `Command.after_change`, `Command.wants_preview`, new `add_footer`)
- Modify: every `*_cmd.py`. Replace `inputs.addTextBoxCommandInput('info', ...)` with `common.add_footer(inputs, text, rows)`. Remove the `preview` checkbox lines in gear (39), belt (54) and lighten (141). Remove the `wants_preview` overrides in pulley, bolt, ccdist and hole.
- Modify: `commands/help_text.py`. Add a `COMMON` dict for `preview` and `update`. `apply` uses `{**COMMON, **HELP.get(id, {})}`. Delete the per-command `preview` entries.
- Test: `tools/check_live.py`, `tools/check_dialogs.py`

**Interfaces:**
- Produces: `common.add_footer(inputs, text='', rows=3) -> None`, which adds `preview`, `update` and `info` in that order. `Command.requested: bool`. `Command.wants_preview(inputs)` now means "Auto preview on and `valid()`".

- [ ] **Step 1: Write the failing checks.**
  - `check_dialogs`: for every command after `build`:
    - `inputs['preview'].value is False`;
    - `inputs['update'].isCheckBox is False` (the stand-in stores `args[0]`);
    - the keys end with `['preview', 'update', 'info']`.
  - `check_live`: rewrite the opening.
    - Auto off: an edit means `timer.call_count == 0`, the info text equals the stale message, and `_Preview` means no `_generate` call with `isValidResult is False`.
    - Press `update` (`change(inputs['update'])`), then `_Preview` gives exactly one `_generate` call, and `isValidResult is False`.
    - A further `_Preview` with no new press gives no `_generate`.
    - Tick `preview`, then run the 1.2.0 timer flow unchanged, except that `isValidResult` is now asserted False after a successful preview.
- [ ] **Step 2: Run both checks and confirm they fail** (no `update` input).
- [ ] **Step 3: Implement.**
  - `_Changed.notify`:
    - Save the info text, then call `changed`.
    - Set `cmd.requested = (args.input.id == 'update')`.
    - Call `after_change`.
    - If Auto is off and the input is not `update`: replace unchanged info text with the stale message, or add it below new text.
  - `after_change` schedules the timer only when `wants_preview`, as now.
  - `_Preview.notify`:
    - Set `isValidResult = False`.
    - `go = cmd.requested or (auto on and not q.pending)`.
    - Clear `requested`.
    - If `go and valid`: time `execute(inputs, True)` with `time.perf_counter()`, then append the timing suffix to the info text.
- [ ] **Step 4: Run** `python3 tools/check_dialogs.py` and `cd tools && python3 check_live.py`. Expected: both print PASS lines, with no traceback.

### Task 2: Simplified Gear and Lighten previews

**Files:**
- Modify: `commands/gear_cmd.py`. `_make(a, teeth, hand, phase_deg, offset, shift, preview=False)`. When previewing, extrude the outline symmetrically to the full `a['width']` (`setSymmetricExtent(vreal(a['width']), True)`, as Pulley does) instead of `_sweep`/`_loft` plus the mirror. The bore and mounting holes are unchanged.
- Modify: `commands/lighten_cmd.py`. In `_generate`, skip the profile check and the cut when `preview`, and note "Preview shows outlines; OK cuts them." on the info line when the Result is not Sketch only. Drop the old `cid=='preview'` note in `changed`.
- Test: `tools/check_dialogs.py`. The Lighten loop already runs `execute(inputs, True)` with Sketch only. Add a run with Result `Cut through` and preview True, asserting that the stand-in sketch has no `profiles` access. The stand-in has no `profiles`, so any access raises.

- [ ] **Step 1:** Add the Lighten "Cut through" preview call to `check_dialogs`. Run it and confirm it fails with AttributeError on `profiles`.
- [ ] **Step 2:** Implement the Lighten skip and the Gear preview branch.
- [ ] **Step 3:** Run `check_dialogs`. Expected: PASS.

### Task 3: Docs, review page, handoff, full verification

- [ ] Run `python3 -m pytest -q tests`. Expected: all pass.
- [ ] Run `python3 tools/make_docs.py` and `python3 tools/review_page.py`. Both must exit 0.
- [ ] Update `design/HANDOFF.md`:
  - version 1.3.0 entry;
  - the fixed OK-reuses-preview bug;
  - "not run in Fusion": the button input, and the Gear straight-extrude preview.
- [ ] Bump the version in `KTools.manifest` to 1.3.0.
