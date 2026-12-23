# Spec: Update-preview button, optional auto preview, fast previews

Status: approved by the team lead, 2026-12-20. Target version 1.3.0.

**Changed in 1.7.0 (2026-12-21) by the team lead:** Auto preview now starts **on** in the quick tools (Belt, Lighten, Smart Hole, Standoff,
Bolt Pattern, Centre Distance) and stays off in Pulley, Herringbone Gear and Wheel Mold (`add_footer(..., auto=False)`).
Where the text below says off by default, this replaces it.

## Why

Editing a value in any KTools dialog rebuilds the part about 0.3 s after you stop typing. On the team's
slower laptops that rebuild (Fusion sketches, sweeps, cuts) makes editing lag. People want to change
several settings first and build only when they ask for it.

Measured outside Fusion: the Python geometry in `core/` takes 0.1–0.5 s (Lighten Honeycomb on an L-arm is
the slowest at 0.53 s; gear and pulley outlines about 1 ms). The time goes into Fusion features, so the
fix is fewer Fusion features per preview, not faster Python.

## Behaviour

1. Every dialog ends with two controls, added by the shared base (`commands/common.py`):
   - **Update preview** (push button, id `update`): builds a preview of the current settings.
   - **Auto preview** (checkbox, id `preview`, **off** by default): when on, the old behaviour comes
     back: the preview is rebuilt after a pause in typing (`DELAY`), or at once for picks, lists and checkboxes.
     Gear, Belt and Lighten already have an input with id `preview`. The base relabels it to
     "Auto preview" and sets it off, so their hover help and code keep working.
2. With Auto preview off, changing a setting builds nothing. Fusion removes the old preview (Fusion
   always does this when an input changes), and the info line says
   "Settings changed. Press Update preview to see them." If the command has just written a message
   there (a validation problem, a measurement), the prompt goes on a new line below it.
3. OK always runs the full build (`execute(inputs, False)`). The preview never becomes the final
   result: `_Preview` always sets `args.isValidResult = False`.
   This also fixes a 1.2.0 bug: after a preview, OK kept the preview, so Belt had no teeth, Smart Hole
   did not save sizes, and the Gear, Pulley, Belt and Lighten warning boxes never showed.
4. The decision to preview lives only in `_Preview.notify`: build when the button was just pressed, or
   when Auto preview is on and the typing timer is not pending; in both cases only if `valid()` passes.
   Commands' own `wants_preview` overrides are removed. The base `wants_preview` means "auto preview
   on and inputs valid" and is used only by the typing timer.
5. After a preview the info line ends with "Preview 0.8 s" so a slow step can be reported.

## Simplified previews

| Command | Preview | OK |
| --- | --- | --- |
| Herringbone Gear | Tooth outline extruded straight to full width (and the mating gear the same, in mesh); bore and mounting holes cut. No sweep, twist, mirror or join. | Full herringbone |
| Lighten | Pocket outlines as a sketch only, no cut, whatever Result is set to | Cut as chosen |
| Belt | Plain band (unchanged) | Teeth when "Model the teeth" is on |
| Pulley, Smart Hole, Bolt Pattern, Centre Distance | Unchanged: already a few features | Same |

## Not in scope

- Remembering Auto preview between sessions. Add if people on fast computers ask.
- Keeping the old preview on screen while editing: Fusion does not allow it.
- Rewriting `core/` for speed: it is not where the time goes.

## Testing

- `tools/check_live.py` drives the real handlers with a simulated Fusion:
  - With Auto off, an edit builds nothing and starts no timer.
  - The button builds exactly one preview.
  - With Auto on, the timer behaves as in 1.2.0.
  - `isValidResult` is always False.
- `tools/check_dialogs.py`: every dialog has `update` and `preview`, and `preview` is off.
- `python3 -m pytest -q tests`, then regenerate `design/SETTINGS.md` and `design/review/review.html`.
- Fusion is not available to agents. Nothing here is verified inside Fusion until the team runs it.
