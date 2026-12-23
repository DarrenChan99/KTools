# Design Review (spec)

Status: built, the panel has not run in Fusion yet. Plan: `design/design-review-plan.md`.
Experimental: the limits come from the robot run at the end of this file.

## Goal

One click checks the whole assembly for dumb mistakes before anyone cuts or prints parts. It goes further than Fusion's
Interference tool: it also finds gaps that are too tight, thin beams, floating parts and wrong holes, using the team's own sizes.

It works if:

- A full check of the team's real robot takes under 30 seconds.
- Most of what it lists is worth looking at (target: at least 3 in 4 findings on the real robot).
- An ignored finding stays ignored.

## Decisions

- Plain geometry checks, no AI inside KTools. No key, account, model download or cost.
- **Copy for Agent** hands the findings to whatever AI the user already has.
- KTools picks the checks (the team left this to the agent). The rule: one scan feeds many checks.
- It reports only and never changes geometry. The one thing saved in the design is the ignore list.

## What the user does

- **Design Review** on Solid tab > KTools opens a panel docked on the right, built like Parts Library. It stays open while
  the user fixes things.
- **Check all** checks every visible body. **Check selected** checks the selected parts against everything near them, and leaves
  out Floating, which needs the whole robot.
- The panel shows progress and a **Stop** button. Stopping keeps the findings so far, marked "not finished".
- Findings are listed worst first, in two levels: **Must fix** and **Look at**. The same problem on the same part, or between
  the same two components, is one line with a count.
- Clicking a finding selects the parts and zooms to the spot. If a part has gone, the line says "Changed, check again".
- **One by one** (2026-12-22, user request): a card above the list with Previous, Next, Next place, Ignore and Close. The parts are drawn
  over the view in red and yellow with a blue ball on the spot, seen through what is in front (`ReviewCommand.mark`: custom graphics with
  `CustomGraphicsShowThroughColorEffect`). Custom graphics are not saved and not in the timeline. If Fusion refuses them, the parts are
  still selected and the card has no color key. Not run in Fusion.
- **Ignore** on a line hides it. "3 ignored" at the bottom shows them again, each with Restore.
- **Limits** holds the numbers from the tables below. They are saved per user, with a reset button.
- The list is a snapshot. The panel shows when it was made; it does not update by itself.
- With no problems it says "No problems found in 84 bodies" and names any check that could not run.

## Checks

Every limit is a starting guess, to be tuned with the probe's results.

| Check | Finding | Level | Default limit |
| --- | --- | --- | --- |
| Overlap | Two bodies share space | Must fix | over 10 mm³ |
| Tight gap | Closest distance is small but the parts do not touch | Look at | 0.01 to 0.2 mm |
| Floating | A body or group is not connected to the main robot | Must fix | none |
| Thin spot | Material between two edges, holes or walls is thin | Must fix below half the limit, else Look at | 3D print 1.2 mm, CNC and laser 2.0 mm |
| Hole size | A plain hole is near, but not equal to, a Smart Hole size | Look at | off by 0.03 to 0.3 mm |
| Hole without clearance | A plain hole is exactly a screw's nominal size (M3 = 3.0, M4 = 4.0) | Look at | within 0.03 mm |
| Holes out of line | Parallel holes in two connected parts almost line up | Must fix | 0.1 to 1.5 mm apart |
| Duplicate | Two copies of a component in exactly the same place | Must fix | 0.01 mm |
| Stray body | A tiny body | Look at | under 5 mm³ |

### Rules that keep false alarms down

- **Bought part**: the topmost component that has the attribute `KTools/part` or `KTools/standoff`, has a goBILDA number
  (1234-0001-0002) in its name, holds mostly parts with such numbers, or is an import: 3 or more bodies and no sketches or features
  anywhere in it, or 5 or more bodies of its own with one base feature. It counts as one part with everything inside it. Thin
  spot, hole size, tight gap between two bought parts, and everything inside one are skipped.
- **Material**: Steel is Fusion's default, so it (or no material) means "not known". Then holes may be right for CNC or 3D print,
  and only what is thin for a 3D print is reported.
- **A hole size on 3 or more different parts** is the team's choice and is not reported as Hole size.
- **Hole without clearance** is reported however common it is. It suggests the clearance size used on most of the team's parts, or
  KTools' own size if none is on 3 parts.
- **Fastener**: a component whose name contains screw, bolt, nut, locknut, washer, insert, standoff or SHCS/BHCS/FHCS as its own word
  (`M4_Screw` and `Screw1` count), or a goBILDA 28xx part number.
- **Overlap** skips a fastener that is coaxial with a hole in the other part, because threads always overlap. A screw through
  solid material is still reported. It also skips gear with gear and belt with pulley, when both were made by KTools.
- **Bought against bought is checked.** The chat design skipped it, but that would hide a motor sitting inside a channel.
- **Tight gap** skips a shaft or fastener inside a coaxial hole.
- **Floating**: two bodies are connected if they overlap, touch, are closer than the tight gap limit, or have a joint between
  them. The main robot is the connected group with the largest volume. Each other group is one finding.
- **Hole size** skips holes made by Smart Hole or Bolt Pattern (attribute `KTools/hole`). Sizes come
  from `fits.sizes()`, so the user's saved sizes count. The process comes from the body's material (`fits.guess_process`).
  A size that is correct for any fastener in that process is not reported as Hole size.
- **Bodies inside one component** are not checked against each other for tight gaps.

### Known gaps in version 1

- A gear pair or belt at the wrong centre distance is not found, and its overlap is hidden by the rule above.
- Thin spots are sampled, not proven: a very small thin place between samples can be missed.
- A part with more than 200 faces is only partly checked for thin spots. The result says which parts those were.
- KTools gears and pulleys are left out of Hole size, because their bore was sized when they were made.
- No motion: only the position on screen is checked.
- Not a strength analysis. "Thin" means thinner than the limit, nothing more.

## How it works

| Piece | Where | Depends on |
| --- | --- | --- |
| Rules, limits, grouping, ignore matching, agent text | `core/review.py` | Nothing from Fusion |
| Reading the model in small pieces | `commands/review_scan.py` | Fusion, `core/review.py` |
| Button, timing, zoom, pictures, clipboard | `commands/review_cmd.py` | Fusion, the scan |
| Panel | `resources/review_panel/` | Messages from the command |
| Hover text, icon | `commands/help_text.py`, `resources/review/` | |

`core/review.py` gets plain data (boxes, distances, cylinders, outlines) and returns findings, so every rule can be tested
without Fusion. A finding holds: check, level, part names, measured value, limit, position and one sentence of text.
The panel code Parts Library and this tool both need (open, dock, listen, send, theme) moves out of `parts_cmd.py` into
`commands/panel.py`; Parts Library must behave exactly as before.

### The scan, cheapest first

1. **Collect** each visible body once: box, volume, material, component, attributes and position. Finds duplicates and strays.
2. **Nearby pairs**: sort boxes along one axis and keep pairs whose boxes are within the tight gap limit. Pure Python.
3. **Distance**: `measureMinimumDistance`, once for every arrangement of two parts. The same two parts placed the same way
   elsewhere get the same answer. 0 means touching or overlapping. A part completely inside a solid one has a distance too, so a
   point of it is checked with `pointContainment`.
4. **Overlap**: `Design.analyzeInterference`, only for arrangements that touch, a few per call. The number per call doubles while calls
   take under 0.2 s and halves above 0.5 s, so a slow computer gets short calls. Never two copies of one part in a call, because Fusion
   answers with the original body.
5. **Holes**: full concave cylinders on the team's own parts, and on parts found touching or overlapping. Each component is read once
   and its copies reuse the result.
6. **Thin spots**, own parts only, each component once:
   - Flat plates: take the outline loops of the two largest parallel faces and shoot a 2D ray inward from points along every
     loop. The distance to the opposite edge is the width there. This one method covers beams, hole to edge and hole to hole.
     A hit counts only if the edges face each other within 30 degrees, so pointed corners are not reported.
   - Other bodies: `findBRepUsingRay` inward from points on the larger faces, at most 200 rays per body.

Fusion's API runs on its main thread, so the scan is cut into short pieces started by a custom event. That keeps Stop
and progress working between pieces. One Fusion call cannot be interrupted, so step 4 keeps them short. If the design changes or another document is
opened during a scan, the scan stops and says so.

### Ignore list

Saved as one attribute, `KTools/review`, on the root component, so it travels with the design and the whole team shares it.
Each entry is one line of the list: the check, the component ids (`Component.id`, which never changes), the count and the worst
value. An ignored line comes back if the worst gets more than 20 % worse or there are more of them. Saving it marks the design as changed, which the hover text says.

### Copy for Agent

Copies Markdown text to the clipboard:

- Design name, date, units, and which checks ran, failed or were stopped.
- The limits used and what each check means, including the known gaps, so the agent does not overtrust the list.
- Every finding that is not ignored: level, parts, material, measured value, limit, position in mm.
- The part list with counts, sizes and materials.
- A short request: rank these, explain the likely cause and suggest a fix, and say when a picture is not enough to tell.
- The full path of a folder with up to six pictures, one for each of the worst findings.

Pictures are 1280 x 800 PNGs from `Viewport.saveAsImageFile`, in `review/` in the user's KTools folder. Each copy replaces the
last set. The camera and selection are put back afterwards. An agent on the same computer can open the path; for a web chat
the user drags the pictures in. The panel says "Copied. It includes part names and pictures of your design." KTools sends
nothing anywhere itself.

The clipboard is set from Python (`pbcopy` on Mac, `clip` on Windows), because the panel's browser may refuse it. If that
fails, the text is saved in the same folder and the panel gives its path.

### When something fails

- One body or pair failing does not stop the scan. It is counted, and the panel says "2 pairs could not be checked".
- If a whole check fails, the others continue and the panel names the one that is missing. A failed check never reads as "no
  problems".
- No open design: "Open a design first."

## Step 0: the probe

A throwaway script, `tools/ReviewProbe/`, run once by the user on the real robot. It runs the real scan and rules, which are
built first, without a panel. It reports bodies, nearby pairs, seconds per
step and findings per check, and writes them to a text file. It answers:

1. Is the full scan under 30 seconds? If not, thin spots run only with Check selected, and then the distance step is limited to
   the team's own parts.
2. Does `areCoincidentFacesIncluded` report touching parts reliably, with a volume near zero? If not, step 4 measures every
   nearby pair.
3. How many findings are real? The user marks them, and the limits are tuned from that.

If fewer than half the findings of a check are useful after tuning, that check is left out of version 1.

## Testing

- `tests/test_review.py`: each rule with one case that must be found and one that must not, using plain data. Includes a plate
  with a known thin beam, a motor inside a channel, a screw in its own hole and a screw through solid material.
- `tools/check_dialogs.py`: the panel opens, a scan runs on a stand-in scene, Stop works, and a failed check is reported.
- Parts Library checks still pass after the shared panel code moves.
- In Fusion, by the user: a small test assembly with one planted mistake per check, then the real robot.

## Later, if version 1 earns it

Gear and belt centre distances (KTools already stores the teeth), missing or wrong-length screws, collisions through a joint's
travel, robot size limit, and re-checking only changed bodies (`BRepBody.revisionId`). AI inside the panel only if Copy for
Agent proves useful first.

## API sources

Checked against Autodesk's reference on 2026-12-21, not run in Fusion: `InterferenceInput` (entities must be in the root
component's context), `InterferenceResult`, `MeasureManager.measureMinimumDistance`, `Component.findBRepUsingRay`,
`BRepBody.entityToken`, `Viewport.saveAsImageFile`, all under
https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/.

## Results on the real robot

Run on 2026-12-21, 651 bodies. The first rules gave 6,951 findings in 190 s and matched none of Fusion's 936 overlap results: Fusion
names the original body, not the copy, so the copy is now found from where the overlap is. Joints and circular edges also failed.
After the changes above, the saved measurements give about 65 lines without Floating, which needs the joints from the next run.

- The team's M4 hole is 4.10 mm (29 different parts). The 4.00 mm holes on 16 parts are mistakes to report, the user said.
- The third run took 173 s: assemblies were not seen as bought, because Fusion lists what is inside a part before the part. One overlap
  without a volume ended that check. Both are fixed. Replaying the measurements leaves under 600 of the 2,754 pairs to measure.
- Only 2 of the 11 top-level assemblies were shown, so Floating was not certain. The panel names what is hidden.
- Speed pass after the third run: with bought assemblies grouped, 779 nearby pairs are left, about 527 different arrangements (2,368 were
  measured in the run, 37 ms each), and about 125 of those touch (the overlap call had all 2,505 pairs, 44 s). All 142 overlapping pairs had
  a measured distance of 0, which is what step 4 relies on. Hidden assemblies are not read inside. Not yet timed in Fusion.
- Still open: the time (goal 30 s) and Floating on the whole robot, both to be seen in the panel.
