# Performance pass: spec

Status: approved 2026-12-21, with one rule from the team: **nothing the user sees may change except speed.** Same dialogs,
messages, shapes, feature names and timeline.

Steps 1 and 2 are done: all 429 `golden.py` cases match 1.4.3 exactly, and Lighten averages 165 ms instead of 285 ms over 311 cases.
Step 3 waits for `tools/KToolsBench` results from Fusion. The timeline groups and part placement added alongside were a separate request.

## Goal

Every KTools command finishes sooner, with the same geometry as 1.4.3 and the same result on every run.
Parts stay editable in the timeline.

Out of scope: looser tolerances, fewer spline points, coarser grids, or replacing sketches and features with
dumb solids. Those are faster, but they cost accuracy or editability.

## Where the time goes

Fusion totals are from the 1.4.1 test report (one run each, arm64 Mac). Python times were measured for this spec on
an M1 Max with Python 3.13, outside Fusion. The two columns come from different runs, so read them as scale only.

| Tool | Total in Fusion | KTools' own Python | So the time is |
| --- | --- | --- | --- |
| Herringbone Gear, with mating gear | 6.4 s | about 1 ms | Fusion: sketch, twisted sweep, mirror, cuts |
| Pulley | 1.6 s | under 1 ms | Fusion: one feature per detail |
| Belt | not timed | under 1 ms | Fusion: 90 separate tooth outlines on a 90 T belt |
| Lighten, normal plate | 0.3 to 0.5 s | 0.14 to 0.22 s | about half Python |
| Lighten, 420 x 300 mm plate | not timed | 0.8 to 1.5 s | mostly Python (estimate) |
| Lighten, Honeycomb on a part with a slot | not timed | 0.6 s | Python: the layout is solved 3 times |
| Standoff | not timed | not measured | Fusion: ray casts, solid booleans |
| Smart Hole, Bolt Pattern, Centre Distance | not timed | not measured | few Fusion calls; nothing slow found by reading |

The split inside the gear's 6.4 s (sketch, sweep, mirror or cuts) is unknown. Step 1 measures it.

## Options

| | A. Rust | B. Faster Python, fewer Fusion calls (recommended) | C. Build solids directly, no sketches |
| --- | --- | --- | --- |
| Gear, pulley, belt | saves about 1 ms | attacks the slow part | could be fast |
| Lighten | could remove most of the 0.15 to 1.5 s | 32 % less so far, more expected | same as B |
| Accuracy | needs a port proven identical | bit-identical, checked | new geometry to prove |
| Timeline | kept | kept | lost |
| Cost | binaries for Windows, Apple and Intel Macs; macOS may block unsigned ones; a second language for the team | small edits | large rewrite |

Rust cannot speed up Fusion's own work: every sketch and feature still goes through the same Fusion API.
numpy is not an easy way out either, because Fusion's Python does not include it.

**Prototype for B:** one Lighten function rewritten in plain Python (the check for loose islands).
60 normal cases went from 245 to 167 ms on average, and 5 large-plate cases from 988 to 751 ms. All 65 outputs were identical.

**Reconsider Rust only if** Lighten's Python still takes over 0.5 s on a part the team really uses after step 2.

## Plan

### Step 1. Measure and lock down

- `tools/golden.py`: saves the exact output of `core/` for a fixed set of gears, pulleys, belts and Lighten parts
  from 1.4.3. Later steps must match it exactly.
- `tools/KToolsBench/`: a script the team runs inside Fusion in an empty design. It builds each tool 3 times and writes the time
  per stage (solve, sketch, each feature) plus volume, area, bounding box and face count. It runs on 1.4.3 and on the new version.

### Step 2. Changes that cannot alter the shape

- **Lighten**
  - Faster island check (the prototype above).
  - Tighter loops in the distance grid and nearest-edge lookup, with the same arithmetic in the same order.
  - Map the part once per run, not once per retry (Honeycomb with slots, Voronoi retries).
  - Remember the last layout, so OK after a preview with the same settings does not solve it again.
- **Gear**: pass the existing sketch point into each tooth spline instead of drawing it apart and merging. That is
  one merge fewer per flank (96 on a 48 T gear). `SketchFittedSplines.add` accepts existing points.
- **Pulley**: drop an area calculation used to choose the largest profile when there is only ever one.
- **Standoff**
  - Cast the rays once per set of picks. Today every setting change, preview and OK casts them again.
  - Look up existing parts once per run, not by scanning every component for every standoff.

### Step 3. Faster Fusion work with the same timeline, each kept only if the benchmark shows a gain

- **Standoff square beam**: build the hole pattern by doubling, instead of two booleans per 8 mm.
- **Gear sweep**: try alternatives to the half sweep plus mirror. This is likely the largest cost and the least certain gain.
  The current method stays unless another is faster, matches it and leaves the same timeline.

Rejected because they change the timeline: one cut for the bore and mounting holes, and one outline for belt band and teeth.

Not planned: Centre Distance, Smart Hole and Bolt Pattern, unless the benchmark shows a slow stage.
Wheel Mold waits until it has run in Fusion once.

## Proof that nothing changed

- Steps 1 and 2, outside Fusion: `golden.py` matches exactly, and all existing tests and dialog checks pass.
- Step 3, inside Fusion: volume and area within 0.0001 %, the same bounding box, one healthy body, and gears that still mesh with
  zero interference. Face counts and timeline match.
- Consistency: the 3 benchmark builds of each part give the same numbers.

Agents cannot run Fusion, so step 3 needs the team to run the benchmark. Its changes stay out of a release until then.
