# Parts Library

Search goBILDA parts inside Fusion and add them, like the FTC parts library in Onshape. Agreed with the team on
2026-12-21 from a clickable mockup: search quality decides whether the tool is worth having.

## What the user does

- **Panel.** Parts Library opens a panel docked on the right of the Fusion window. It stays open while modelling and can
  be resized, floated or closed.
- **Search.** Names, sizes, part numbers, team slang and typos. One result per family ("1120 Series U-Channel, 26 sizes"),
  with the size that was typed already chosen.
- **Order.** How well the words fit, then favorites, how often the team and this user use the part, and the shops' best sellers. Unused
  parts are lower, not hidden.
- **Sizes** (2026-12-21). The size offered is the starred one, else the best mix of use, most used bore and best seller. A typed size wins. The size list
  starts with the starred and most used sizes. The bore preference comes from use and stars over all parts.
- **Favorites.** A star on every part and every size, and a Favorites tab. Start page: favorites, used most, recently added, browse.
- **Add.** Double-click (on a part or a size) or Enter clears the search and puts the part beside the design with no joint, and leaves it selected.

Putting parts on holes with a joint was built and then removed the same day (team decision): Fusion's own Joint and Align do it,
and the panel stays simpler.

- **Names.** Components get the shop's name without the series number, plus as much of the size as tells it from its siblings
  ("Yellow Jacket Motor 312 RPM"). The part number is the component's Part Number, the full name its Description.
- **Color parts** (on by default, remembered). Most goBILDA files have no colors, so KTools adds them by name.

REV was in the first version and was taken out for now (team decision, 2026-12-21). `SHOPS` in `tools/parts_catalog.py` brings it back.

## How it works

| Piece | Where |
|---|---|
| Panel, search | `resources/parts_panel/` (`panel.html`, `panel.js`, `search.js`) |
| Part list | `resources/parts_panel/catalog.js`, made by `tools/parts_catalog.py` |
| Downloads, favorites, color rules | `core/parts.py` (no Fusion) |
| Palette, import | `commands/parts_cmd.py` |

1. The panel sends the part number. A worker thread downloads the STEP file from the shop once and keeps it in the user's
   KTools folder (`parts/`). The add-in ships no CAD files.
2. A custom event brings the work back to Fusion's thread and imports the file. **Fusion refuses `importToTarget2` in any
   command event**.
3. The component is marked with its part number in the attribute `KTools/part`. Adding it again copies the component,
   which skips the import.
4. The position is set with `Occurrence.initialTransform`, so there is no position to capture. Fusion can refuse this
   ("Cannot be edited before rolling back"), so KTools then rolls the timeline to before the part and tries again. Only if that
   fails is the part moved and a snapshot added. Copies are placed as they are made.
   Colors are appearances made with `Appearances.add` (`COLORS`, `PIECES` and `PRODUCTS` in `core/parts.py`), set on the bodies
   of the component, so all copies share them. A STEP file with its own colors is left alone.
5. Everything since the import goes into one collapsed timeline group named after the part.

Parts always go in the top level.

**Scale** (checked 2026-12-22 after a part looked odd on import). 31 STEP files (30 from goBILDA in 28 series, 1 REV) were measured with
OpenCascade outside Fusion: the overall sizes in the shop names match, M4 holes are 4.00 mm and grid holes are 8.00 mm apart. Names without
an overall size (1205 mounts, ServoBlock, motors) were only checked by their holes and for being plausible. All files are
in mm except 1400-0032-0006, which mixes inch and mm units and still measures right. KTools only moves parts, it never scales them. The
size Fusion itself reads is shown when a part is added (`parts_cmd.size`).

## The part list

`tools/parts_catalog.py fetch` reads the shops' category pages, best sellers first, 10 seconds apart as their robots.txt asks
(about an hour). goBILDA has no overall sales order, so its popularity is the rank inside a category plus a short list of common
FTC series (`COMMON`, our own choice).

`config/team_parts.json` holds the team's own counts, `{part number: [designs, pieces]}`, made from the robot designs with
`tools/PartsUsage` (in Fusion) and `tools/team_parts.py`; steps in `design/handoffs/parts-usage-handoff.md`. Without the file only the user's own
use counts. The weights are in `like`, `find` and `prefer` in `search.js`. Favorites, starred sizes (`sizes`) and use counts are in `my_parts.json` in the user's KTools folder.

## Not included

Other shops (REV, AndyMark, ServoCity) and parts without a STEP file.
