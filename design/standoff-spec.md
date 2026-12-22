# Standoff command (spec)

Status: approved in chat 2026-12-20. Plan: `design/standoff-plan.md`.

**Changed 2026-12-21 by the team; this section wins over the rest of the file.**

- No screws and no shim. Only the real goBILDA part, jointed in the design. Leftover gap over 0.5 mm is reported.
- Shape: parametric, copied from goBILDA's STEP files (`core/standoff.shape`, sizes in `hardware.json`), so it works
  offline. Measured from the files: 1501 is 5.95 mm OD, tapped right through up to 22 mm, and from 24 mm drilled
  10.1 mm deep per end (8 mm of thread) with a solid middle. 1106 has 4 mm holes every 8 mm on both side axes and
  is tapped from each end to the second cross hole. Volumes fall between an M4 minor and major diameter bore on 12
  files, from 3 to 60 mm. The thread itself is a plain 3.3 mm hole, so mass reads 1 to 9 % high.
- One component per part number in the top level, reused by later runs, so the parts list counts copies. Named
  `Standoff 32 mm` or `Square Beam 4 Hole 32 mm`; the goBILDA number is the Part Number.
- Rigid as-built joints: every part to the picked plate, one to the far plate if a part reaches it. A plate that is a
  loose body in the top level cannot be jointed, so the part is grounded.
- Square beam sides follow the longest straight edge of the plate face around the hole.

## Goal

Pick round hole edges on one plate. For each hole KTools measures the gap straight out to the next plate,
chooses the goBILDA standoff or square beam that fits, and places it with screws and, when needed, a printed
shim. Fast to use: one pick, one OK.

## Decisions (from the team)

- Parts: goBILDA **1501 Series M4 standoff** (6 mm OD) and **1106 Series Square Beam** (8 mm square).
- Pick: round hole edges on one plate; the ray goes straight out along the hole axis.
- Output: full assembly in a new component: part bodies, screws, shim bodies.
- Tolerance: **never longer than the gap.** Short by up to the shim threshold (default 0.5 mm, editable):
  use it, the screw pulls the plate in. Short by more: add a printed shim of exactly the shortfall.

## Stock data (`config/hardware.json`, new `standoffs` and `screws` sections)

From gobilda.com, 2026-12-20:

- 1501 lengths (mm): 3–12 every 1, 14, 16, 18, 19, 20, 22, 24, 26, 27, 28, 30, 32, 34, 36, 38, 40, 42, 43, 44,
  46, 48, 50, 52, 54, 56, 58, 60. M4 x 0.7 female both ends, 6 mm OD.
- 1106 lengths (mm): 16, 24, 32, 40, 48, 56, 64, 72, 80, 88, 96, 104, 120, 136, 152, 168, 184, 232, 264, 280, 328.
  8 mm square, threaded ends.
- M4 socket head screw lengths (2800 series): 5–12 every 1, 14, 16, 18, 20, 22, 25, 30, 35, 40, 45, 50, 55, 60.

Marked `check: true` (not confirmed): 1106 end thread size and depth, 1501 thread depth, the 19 mm 1501 SKU.

## Measuring (per hole)

```
     plate A               gap G                plate B
  ┃▓▓▓▓┃ ◯ ── ray beside the hole ─────────▶ ┃▓▓▓▓┃
  tA0  tA1                                  tB0  tB1
```

- Hole axis = the picked circular edge's centre and normal.
- Rays run parallel to the axis at **radius r = hole radius + 0.5 mm** (inside the part's end face), at 4
  angles, along the whole line (both directions), so a matching hole in plate B does not let the ray through.
- Each ray gives hits (distance t along the axis, body). Pure function `measure()` in `core/standoff.py` pairs
  each body's hits in order (in, out, in, out), so two walls of one printed bracket count as two plates; plate A
  is the interval containing t = 0, plate B the nearest interval ahead of it.
- Gap per direction = minimum over the 4 rays (the part touches the nearest point, so a tilted plate is safe).
- Direction **Auto** takes the side with the nearer plate within 400 mm; **Flip** takes the other side.
- No plate within 400 mm: the hole is listed as "no facing plate" and skipped; other holes still build.

## Choosing (`core/standoff.py`, no Fusion)

`choose(gap, lengths, shim_at, stack)`:

- Candidates: every single length, plus every pair sum when `stack` is on.
- Best = longest candidate ≤ gap (ties: fewer parts). `short = gap − best`.
- `short ≤ shim_at`: no shim. Otherwise shim = `short`.
- Gap below the shortest part: error "gap X mm: shorter than any part, use a shim only".
- Gap more than 10 mm (`MAX_SHIM`) past the longest candidate: error naming the longest part, suggesting
  Allow two parts. Up to 10 mm past it is just a thicker shim.
- Gap inside a stock jump (1106: 104 → 120, 184 → 232, 280 → 328) where the shim would pass 10 mm: error naming
  the nearest shorter part and how short it is, suggesting Allow two parts (115 mm with pairs: 112 + 3 mm shim).

`screw(stock, plate, shim, engage, part_len)`:

- Wanted = plate + shim (far end only) + engagement, engagement capped at `part_len / 2 − 0.5` so two screws
  never meet inside the part.
- Screw = longest stock length ≤ wanted. Warn if it bites less than 3 mm into the part.

Stacked pairs are joined by an M4 set screw (named in the result line, not modelled).

## Dialog (`commands/standoff_cmd.py`, Solid tab > KTools, after Smart Hole)

| id | Input | Default |
| --- | --- | --- |
| `holes` | Holes (circular edges, 1 or more) | |
| `part` | Part: 1501 Standoff / 1106 Square Beam (from hardware.json) | 1501 |
| `flip` | Flip direction | off |
| `g_fit` group "Fit" | | collapsed |
| `shim_at` | Shim when short by more than | 0.5 mm |
| `stack` | Allow two parts end to end | off |
| `engage` | Thread into each end | 6 mm |
| `preview`, `update`, `info` | Shared footer: Auto preview, Update preview, result line | off |

Result line examples: `4 holes · 3 × 30 mm · 1 × 30 mm + 1.4 mm shim · M4 × 10 · gaps 30.2–31.4 mm`, plus
one line per skipped hole. With nothing picked: `Pick the hole edges on one plate.`

Preview follows the shared 1.3.0 footer (`design/preview-button-spec.md`): Update preview button, Auto preview
off by default, `DELAY = 0.3` when on.

## Geometry

New component `Standoffs`, bodies made with `TemporaryBRepManager` and added through one base feature (fast,
one timeline entry):

- Part: 6 mm cylinder, or 8 × 8 mm square prism, from plate A's face to plate B minus any shim.
- Shim (far end): same outline as the part, M4 clearance hole from Smart Hole's sizes (3D print), named
  `Shim 1.4 mm`.
- Screws: M4 shank (4 mm) plus head (from hardware.json `head`), head on the outside face of each plate.
  Named `M4 x 10`.

## Errors

Per-hole problems go in the result line and skip that hole. If no hole can be built, OK is refused with
the reason. Failures in Fusion calls go through `support.explain` like other commands.

## Testing (outside Fusion)

- `tests/test_standoff.py`: exact fit; short under threshold; short over threshold gives shim; stack beats
  single; gap too small; gap too large; screw cap on a short part; `measure()` with a hole in plate B, both
  sides, nothing facing.
- `tools/check_dialogs.py` builds the dialog; `dialog_spec.py` / review page pick it up from `COMMANDS`.

Not testable here (add to HANDOFF "Not verified"): `findBRepUsingRay`, circular-edge axis, base-feature
body placement, square beam orientation (aligned to an arbitrary perpendicular; rotate by hand if needed).

## Out of scope

goBILDA STEP models, cutting holes from sketch points, REV parts, the wheel mold and picture docs (planned
separately).
