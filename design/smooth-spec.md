# Smooth: fillets sized corner by corner

Approved in chat 2026-12-23. Pick parts, say how they are made, press OK. Every corner gets its own radius, and the result is
one ordinary Fusion fillet per body that anyone can edit.

## Team decisions

- Easy first: one pick and OK must give a good part. Do not overdo the fillets.
- The tool finds load from the shape, plus optional **Strong spots** the user picks. No stress simulation.
- Curves are G2 (curvature continuous).
- Strength uses Lighten's names: Default, Reinforced, Competition. It means stronger relative to this part, not a load in newtons.

## Sizing

Inside corners concentrate stress. A fillet lowers it with falling returns while its area grows with the radius squared, so
the best radius is a fixed share of the material beside the corner:

    r = level x width x (load / angle cost) ^ 0.4

- `level`: 0.20, 0.25, 0.30.
- `width`: the least material behind either wall or along the corner's bisector, measured with rays through the solid.
- `angle cost`: area a fillet adds at this angle, `cot(a/2) - (pi - a)/2`, relative to a 90 degree corner.
- `load`: 1 for a square corner, less for shallow ones; x 2.5 beside a strong spot; x 2 where a printed wall or post stands on a
  face, because layers pull apart there.
- Sizes snap to 0.5 mm. Limits: half the width, 40% of either side, the Largest radius setting (6 mm), and room for a screw head.

These numbers are starting values. They are not calibrated against broken parts yet.

Outside corners carry little stress but are rounded by default, on thin frames too. Only a Keep square pick, or turning off
Outside corners, leaves them square. On a plate, an outline edge keeps the corners at both its ends and the top face keeps all. Plates get up to 3 mm, prints up to 1 mm, never more than a quarter of a side.

## Left alone

Hole rims and seats, hex, square and REX shaft holes, the top and bottom rims of plates, print edges on the bed or facing down, gear teeth, corners that turn less
than 20 degrees, corners where another part sits, and anything picked under Keep square. The result line counts the ones a user
might wonder about and says why.

## Plates and the cutter

A G2 curve is tighter in the middle than its radius says. After building, the tool reads the real curvature. Where the cutter does
not fit, the corner grows; where it cannot grow, it becomes a plain arc.

## When Fusion refuses a corner

The run is retried in halves to find the corner at fault. The rest is built and the result line says how many were skipped.

## Code

| Part | File |
| --- | --- |
| Which corners, how large, retry in halves | `core/smooth.py` (no Fusion) |
| Reading bodies, dialog, fillet feature | `commands/smooth_cmd.py` |
| Checks on real solids (OpenCascade) and the stand-in dialog | `tests/test_smooth.py`, `tools/check_smooth.py` with `tools/occ_fusion.py` |
