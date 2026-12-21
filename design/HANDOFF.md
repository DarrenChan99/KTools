# KTools handoff

Current state of the KTools Fusion add-in, for whoever (person or agent) picks it up next.
Read this first, then `design/README.md` for the rest of this folder.

## What KTools is

A Fusion (Autodesk Fusion 360) Python add-in for FTC team 23346 (Kalipso). Eight commands:

| Command | Where | What it does |
| --- | --- | --- |
| Pulley | Solid tab > KTools | HTD 3/5 mm pulley, filleted teeth, flanges, bore, goBILDA hub holes |
| Belt | Solid tab > KTools | Timing belt around 2 or 3 pulleys and idlers, as one body; can build from a Centre Distance line |
| Herringbone Gear | Solid tab > KTools | Whole herringbone gear in one command, optional mating gear placed in mesh |
| Lighten | Solid tab > KTools | Automatic pockets on a flat part, by material and strength level, several pattern styles |
| Smart Hole | Solid tab > KTools | Hole sized by fastener, fit and process; remembers each user's sizes |
| Standoff | Solid tab > KTools | goBILDA 1501 standoffs or 1106 square beam between two plates, with screws and shims |
| Centre Distance | Sketch > Create > KTools | Exact centre distance for belts, chain or gears, drawn as an editable sketch line |
| Bolt Pattern | Sketch > Create > KTools | goBILDA, motor, servo and custom patterns, cut as Smart Holes |

The team: own CNC router, mostly 3D printing. Stock: Delrin, aluminium, Eucaboard ("euchre board"),
PLA/PETG; plates mostly 3.175 mm, some 2.6 mm. goBILDA hardware first, REV second.

## Version history

- **1.0.1** (team's own build): Pulley, Belt, Lighten. Ran in Fusion and mostly worked.
- **1.1.0**: cleaned-up dialogs (no logo, grouped inputs, one result line); new Herringbone Gear, Smart Hole,
  Centre Distance, Bolt Pattern; Fusion-style icons; goBILDA presets.
- **1.2.0** (not run in Fusion):
  - Smart Hole remembers sizes per user (`my_sizes.json` in `%APPDATA%\KTools` or
    `~/Library/Application Support/KTools`), has a Countersink fit, and a Laser process that shares CNC sizes.
  - All dialogs wait for a pause in typing before previewing (`DELAY` on each command, shared code in
    `commands/live.py` and `commands/common.py`).
  - Icons for Pulley, Belt, Gear, Lighten and Centre Distance come from the approved sheet
    (`resources/icons_src/art/sheet.png`); Smart Hole and Bolt Pattern are drawn by `tools/icons.py`.
  - Hover help on every input (`commands/help_text.py`), also written to `design/SETTINGS.md`.
  - Lighten style names have no number prefixes; Bolt Pattern opens with Layout expanded.

- **1.2.0, added before release**: Lighten on gear faces.
  - `core/radial.py` detects a round outline with teeth (top face of a herringbone, spur gear, sprocket,
    pulley flange with teeth) by its centre, root and tip radii and tooth count.
  - Team decision: gears get **one style only, "Gear spokes"**: thick straight spokes (2 x rib width)
    from a round hub to a solid rim. The rim is at least the border and at least 1.2 tooth depths below
    the tooth roots. The hub wraps the bore (round, hex, D) plus any bolt circle near it, and the spokes
    line up with that bolt pattern. The style list shows only Gear spokes for a gear; any other style
    asked for is ignored. Do not add fancy patterns for gears.
  - Everything that is not a gear (plates, arms, plain round discs) goes through the old code path:
    checked identical, pocket for pocket, against the previous commit for every style and level.
  - Too small a gear raises a clear "Not enough room" message giving the rim, hub and band sizes.
  - Preview of all three levels on three gears: `design/review/gear-lighten.png`.

- **1.3.0** (released 2026-12-21, not yet run in Fusion): preview on demand (spec `design/preview-button-spec.md`, plan `design/preview-button-plan.md`).
  - Every dialog ends with **Auto preview** (off by default), an **Update preview** button and the info line
    (`common.add_footer`). With Auto off an edit builds nothing; the info line says to press Update preview.
    Auto on brings back the 1.2.0 typing timer. The preview decision lives only in `common._Preview`; commands
    no longer override `wants_preview`.
  - Previews are simplified: Gear is a straight extrude (no twisted sweep or mirror), Lighten draws pocket
    outlines without cutting, Belt stays a plain band. The info line ends with "Preview 0.8 s".
  - OK always runs the full build (`isValidResult` is always False). This fixes a 1.2.0 bug: OK kept the
    preview, so belts lost their teeth, Smart Hole sizes were not saved and warning boxes never showed.
  - Fixed: checkboxes were treated as typed fields (`BoolValueCommandInput` matched `ValueCommandInput`), so
    they waited for the typing timer.
  - Speed: the Python geometry takes 0.1-0.5 s (measured); the time on slow laptops is Fusion features,
    which previews now mostly skip.
  - New **Standoff** command (spec `design/standoff-spec.md`, plan `design/standoff-plan.md`). Pick round
    hole edges on one plate; rays beside each hole find the facing plate. `core/standoff.py` picks the
    longest goBILDA part not longer than the gap; short by more than 0.5 mm (editable) adds a printed shim.
    Screws are the longest stock M4 that fits. Bodies are simple stand-ins (cylinder or square prism, screw,
    shim) made with `TemporaryBRepManager` in one base feature, in a new `Standoffs` component.
    Stock lengths are from gobilda.com (2026-12-20) in `hardware.json` `standoffs` and `screws`.

## Not verified

Nothing from 1.1.0, 1.2.0 or 1.3.0 has run inside Fusion. For 1.3.0 check first: the Update preview push button
(`addBoolValueInput(..., False, ...)`) fires a preview; the gear straight-extrude preview; and that
`TextBoxCommandInput.formattedText` reads back the info line. Agents cannot run Fusion; everything here is tested
with plain Python and a stand-in for Fusion's input API. Expect first-run fixes. Riskiest Fusion calls:
the gear's twisted sweep (falls back to a loft), Centre Distance's sketch text, countersink holes
(`createCountersinkInput`), the sketch panel id `SketchCreatePanel`, and the custom-event preview timer
now used by every dialog. Standoff: `findBRepUsingRay` (hit order and hit points), circular edge
`geometry.center/normal` on proxies, `TemporaryBRepManager` bodies added through a base feature, and the
square beam's rotation (set to an arbitrary perpendicular; rotate by hand if needed).

Values not confirmed against real parts (marked `check` in `config/hardware.json`): goBILDA channel row
counts, Sonic Hub centre hole, Yellow Jacket / REV / servo presets, flat-head and insert sizes, 1501 and 1106 thread depth (6 mm assumed),
1106 end thread size (M4 assumed), 1501 19 mm SKU.

## Planned next (plan first, no code until approved)

- **Wheel mold**: two-part mold built around a wheel and its core (overmold), parametric number of screws.
  Needs: what is poured (urethane, silicone), pour and vent placement.
- **Picture docs**: an image list (`design/IMAGES.md`) for every tool, setting and preset; hover tool clips
  per command (`TIP_IMAGE` exists); a picture in the dialog that follows the selected preset, since Fusion
  cannot show a picture per dropdown item.

## Open questions for the team

1. Remove the "608 bearing seat" Bolt Pattern preset? It is only a plain 22 mm hole; Smart Hole's
   Press fit does it properly (sized per process, 7 mm deep). Recommended: remove.
2. "Laser and CNC tolerance is like 0.1": currently Laser uses the CNC table (M4 clearance 4.30 mm).
   Confirm whether holes should instead be nominal + 0.1 mm.
3. Check goBILDA channel presets against a real channel.

## How to work on it

```bash
python3 -m pytest -q tests          # about a minute; needs pytest, pillow, numpy
python3 tools/check_dialogs.py      # builds every dialog with simulated Fusion inputs
cd tools && python3 check_live.py   # preview timer and event handling
python3 tools/make_docs.py          # regenerate design/SETTINGS.md from commands/help_text.py
python3 tools/review_page.py        # regenerate design/review/review.html (clickable dialogs)
python3 tools/icons_from_art.py resources/icons_src/art/sheet.png && python3 tools/icons.py   # icons
```

`tools/review_page.py` and `tools/icons*.py` need Playwright with Chromium for screenshots and icon
rendering. The review page is also kept as a claude.ai artifact ("KTools 1.1 review").

Layout: `KTools.py` registers commands; `commands/` holds one file per dialog plus `common.py`
(shared dialog base, preview delay, helpers), `live.py` (preview timer), `help_text.py`, `support.py`
(error log and messages); `core/` is Fusion-free geometry (pulley, belt, gear, ccdist, fits, lighten);
`config/` holds editable JSON (materials, hardware); `resources/` holds icons.

## Ways of working agreed with the team

- Review in the clickable review page first, then ship the zip / commit.
- Plain-language UI text; every setting gets hover help.
- Fusion-native look: grey bodies with light-blue features; no logo in dialogs.
- Install by copying the repo folder (named `KTools`) into Fusion's add-ins and running it.
