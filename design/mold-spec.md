# Wheel Mold command (spec)

Status: designed with the team 2026-12-21, then rebuilt the same day to handle any wheel by measuring its mesh. Tested outside
Fusion on 18 kinds of wheel. **Not yet run in Fusion**.

## Goal

Pick any wheel body and get a printable mold for casting it, with a printed gear insert in the centre for the
shaft. The mold works from the body's own shape. It does not use per-wheel templates.

## Mold types

Team decision: every mold is open at the top. No closed molds, pour holes or air holes.

- **Automatic** (default). Two-part if the wheel comes out of it, else peel-off. If turning the wheel over would allow
  two-part, the info line says to use Flip pour side.
- **Two-part (reusable).** A base plate with islands that fill the spaces between spokes, and a ring
  that forms the tread. Screws go down through the ring's tabs (clearance hole) into the base (printed tap hole).
- **Peel-off (one use).** A thin skin grown outward from the cavity, with no screws. In Fusion this is a Shell feature with
  the thickness outside, open at the wheel's highest flat face and above the insert. A domed top is cut off at the highest
  point where it is at least 3 mm wide, so it casts slightly flat; the info line says by how much.

## Measuring the wheel (from its triangle mesh)

- **Axis**: the direction the surface is spread evenly around. Works with no flat face, for solid wheels and three or more
  spokes. The largest flat end goes down; "Flip pour side" turns it over.
- **Centre and radius**: the smallest circle around the wheel. A bounding box is too small for three or five spokes.
- **Cuts**: 14 heights plus one just either side of every flat step, so thin lips are seen.

## Insert

- **From the centre hole** (default). Fills the narrowest part of the hole around the axis. Hubs shorter than the wheel,
  counterbores and set-screw holes are fine. A hub with no hole, or one open to the side, is an error.
- **Pick a body.** The user's own insert body.
- **None.**
- The cavity fills the whole hole, so the insert gets cast in. The fit allowance only applies to the shaft
  bore. An earlier prototype left a 0.2 mm gap around the insert, which made a 0.2 mm mold tube.
- Shaft bore choices:
  - goBILDA 8 mm REX: 8 mm round cut by 7 mm across flats, checked against goBILDA's 2106-4008-0400 STEP file.
  - REV 5 mm hex.
  - 8 mm round.
- The bore is grown by the fit allowance (default 0.2 mm, the same as Pulley and Gear hex bores).
- The insert wall between the hole and the bore must be at least 1.2 mm (the team's vector wheel leaves 1.45). If it isn't, the error names the
  smallest hole that works.

## Release check

Points are taken along every cut's outline, 0.3 mm inside the wheel and 0.3 mm outside it. As the wheel leaves, a wheel point
must stay inside the wheel's shape in every cut it passes, and a mold point must not run into the wheel. At most 0.5 % may
fail, so undercuts under 0.3 mm squeeze past. The cast-in insert is left out: it moves with the wheel.

- **Straight**: no turn. The centre post is the shaft profile.
- **Twist**: a steady turn up to 6°/mm, found to 0.01°/mm. The centre post is round so the wheel can turn on it.
- **Locked**: Automatic moves on to the next mold type. A mold type picked by hand is refused, naming the one to use.

## Two-part layout (mm; R = wheel radius, H = wheel height)

- The base islands stop at R − 0.8, the printable minimum wall. The ring's inner wall is at R.
  - An earlier prototype took the islands to R + 0.1, which left a 0.1 mm skin over each spoke tip.
  - A wheel with open spoke tips gets a 0.8 mm skin of cast material joining the tips. The info line says to
    trim it.
- The ring runs from R to R + wall and is H tall. There is 3 mm of material under each screw head.
- Screws that would overlap are an error.
- Each screw centre sits at R + wall + head Ø / 2 + 1, at equal angles starting at 45°.
- The screw length is the longest stock length ≤ flange + base − 0.5 that threads in at least one screw
  diameter. Otherwise: "Base N mm is too thin for M4 screws: needs at least X mm".
- Screw sizes come from the `screws` stock in `config/hardware.json`. Only M4 (goBILDA) is listed today.

## Limits (errors in the info line, and OK disabled)

- Skin: 0.8–5 mm
- Ring wall: 1.5–20 mm
- Base: 1.5–20 mm
- Fit: 0–1 mm
- Screws: 3–12

## Dialog

1. Wheel: pick one solid body
2. Mold type: Automatic / Two-part / Peel-off
3. Insert: From the centre hole / Pick a body / None
4. Insert body: shown for "Pick a body" only
5. Flip pour side
6. Walls group:
   - Ring wall and Base (two-part)
   - Skin (peel-off); Automatic shows all three
7. Screws group (two-part): Count and Size
8. Insert group: Shaft and Fit allowance (hidden when Insert is None)
9. Footer

The info line gives the size, the mold, how the wheel comes out and what to trim, for example
"Ø58.6 × 14.1 mm wheel · two-part mold: base + ring, 4 × M4 × 7 · twists out at 1.5°/mm · trim the 0.8 mm skin around the
tread · round centre post".

## Known limits

- A wheel with a rounded, crowned or grooved tread, or a hub that sticks out on both sides, only gets the one-use mold.
- In a peel-off mold, flats lower than the highest one are covered by skin. With a tall narrow hub, that leaves only the hub
  to pour into.
- Solid (B-Rep) bodies only: convert an STL mesh in Fusion first.
- Fusion's Shell may refuse some twisted wheels at some skin thicknesses.
