# Wheel Mold command (spec)

Status: designed with the team 2026-12-21 through picture rounds. Geometry was prototyped outside Fusion
with manifold3d on the team's vector wheel STL and a five-spoke wheel. The Fusion build is **not yet run in
Fusion**.

## Goal

Pick a wheel body and get a printable mold for casting it, with a printed gear insert in the centre for the
shaft. The mold works from the body's own shape, so any wheel design works. It does not use per-wheel
templates.

## Mold types (from the team's own molds)

- **Two-part (reusable).** A base plate with islands that fill the spaces between spokes, and a ring
  that forms the tread. The ring has a flange with screw tabs that sits on the base plate's tabs. Screws go
  down through the ring tab (clearance hole) into the base tab (printed tap hole).
- **Peel-off (one use).** A thin skin grown outward from the cavity, open at the top, with no screws.
  Pour, then pry the wheel out or break the skin. In Fusion this is a Shell feature with the thickness
  outside, on the wheel plus the filled centre hole.

## Insert

- **From the centre hole** (default). This is the region open through the wheel at every height, found by
  cutting the wheel at several heights. The hole must keep the same shape through the wheel (area within
  5 %). If it changes shape, the command reports an error and suggests "Pick a body" or "None".
- **Pick a body.** The user's own insert body.
- **None.**
- The cavity fills the whole hole, so the insert gets cast in. The fit allowance only applies to the shaft
  bore. An earlier prototype left a 0.2 mm gap around the insert, which made a 0.2 mm mold tube.
- Shaft bore choices:
  - goBILDA 8 mm REX: 8 mm round cut by 7 mm across flats. This profile is an **assumption to check**.
  - REV 5 mm hex.
  - 8 mm round.
- The bore is grown by the fit allowance (default 0.2 mm, the same as Pulley and Gear hex bores).
- The insert wall between the hole and the bore must be at least 1.5 mm. If it isn't, the error names the
  smallest hole that works.

## Release check (cut by slices)

The wheel leaves the mold upward, out of the open top. For sample points just inside the wheel at each height,
every higher cut must still contain the point. If the wheel turns as it rises, the point is rotated by
rate × rise first.

- **Lifts straight out**: at most 2 % of the points fail with no turn. The centre post is the shaft profile.
- **Twists out**: some rate up to 3°/mm brings the failures to 2 % or less. The centre post is round so the
  wheel can turn off it.
- **Locked**: two-part is refused ("locks in a rigid base: use Peel-off"). Peel-off is still allowed.

The check runs once per wheel pick and is cached. It does not rerun when spinners change.

## Two-part layout (mm; R = wheel radius, H = wheel height)

- The base islands stop at R − 0.8, the printable minimum wall. The ring's inner wall is at R.
  - An earlier prototype took the islands to R + 0.1, which left a 0.1 mm skin over each spoke tip.
  - A wheel with open spoke tips gets a 0.8 mm skin of cast material joining the tips. The info line says to
    trim it.
- The ring runs from R to R + wall and is H tall. The ring flange is 3 mm thick.
- Each screw centre sits at R + wall + head Ø / 2 + 1, at equal angles starting at 45°.
- The screw length is the longest stock length ≤ flange + base − 0.5 that threads in at least one screw
  diameter. Otherwise: "Base N mm is too thin for M4 screws: needs at least X mm".
- Screw sizes come from the `screws` stock in `config/hardware.json`. Only M4 (goBILDA) is listed today.

## Orientation

The axis is the normal of the largest flat face, and the centre is the body's centre of mass. That face goes
down. "Flip pour side" flips it. A body with no flat face is an error.

## Limits (errors in the info line, and OK disabled)

- Skin: 0.8–5 mm
- Ring wall: 1.5–20 mm
- Base: 1.5–20 mm
- Fit: 0–1 mm
- Screws: 3–12

## Dialog

1. Wheel: pick one solid body
2. Mold type: Two-part / Peel-off
3. Insert: From the centre hole / Pick a body / None
4. Insert body: shown for "Pick a body" only
5. Flip pour side
6. Walls group:
   - Ring wall and Base (two-part only)
   - Skin (peel-off only)
7. Screws group (two-part only): Count and Size
8. Insert group: Shaft and Fit allowance (hidden when Insert is None)
9. Footer

The info line gives the size, the release verdict and the parts, for example
"Ø58.6 × 14.1 mm · twists out at 1.5°/mm, round post · base + ring, 4 × M4 × 7".

## Out of scope for V1

Twisted outer tread and pour-side features. Wheels that lock in a rigid base still get a peel-off mold.
