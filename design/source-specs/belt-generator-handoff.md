# Belt generator: how the Onshape version works, for a Fusion port

Source: Onshape document "Belt Gen V2 - Copy", tab "Part Studio 1".
https://cad.onshape.com/documents/c9c8bd92eac24cb7b2966ee9/w/5c39e2e56f201575a38b9150/e/f49c85c61196843bb0ae2e67

**There is no custom FeatureScript to translate.** The document has two tabs, a Part Studio and an Assembly, and no Feature Studio. The generator is a configured Part Studio: 7 variables and 51 ordinary features (sketches, extrudes, curve patterns, mate connectors), switched on and off by configuration inputs. Port the geometry, not the feature tree.

How each claim below was established:

- **Read**: taken from the feature definitions (constraints, expressions, suppression rules, references).
- **Tested**: observed by switching configurations in Onshape.
- **Suggested**: my recommendation for Fusion. Not run in Fusion.

"Assembly 1" was not inspected.

## 1. What it builds

One solid belt: a constant-thickness closed band with N teeth joined to its inner face.

1. Build the **pitch line**, a closed loop of tangent lines and arcs around the pulleys and idlers.
2. Offset it inward by `Pitch_Offset` to get the **land** (the inner face between teeth).
3. Offset the land outward by `Belt_Depth` to get the **back** (the outer face).
4. Extrude the region between land and back, symmetric about the sketch plane. `Thickness` is the total belt width, not the half width.
5. Sketch one tooth on the land of a straight span and extrude it the same way.
6. Pattern the tooth along the pitch line, `Teeth` instances, joined to the band.

The sketch is on the Front plane. Pulley 1 is at (-C2C/2, 0) and pulley 2 is at (+C2C/2, 0). Two mate connectors sit at those centers, with their Z axis along the pulley axis.

## 2. Inputs

| UI label | Variable | Default | Notes |
|---|---|---|---|
| Belt Type | (list) | 5mm HTD | 5mm HTD, 3mm HTD, 3mm GT2, 2mm GT2, XL |
| Thickness | `Thickness` | 6 mm | belt width |
| C2C | `C2C` | 216 mm | pulley 1 to pulley 2 |
| Pulley 1 Teeth | `Pulley_1` | 16 | left |
| Pulley 2 Teeth | `Pulley_2` | 16 | right |
| Teeth | `Teeth` | 104 | belt tooth count, used only as the pattern count |
| Belt Config | (list) | 2 Pulleys | see section 5 |
| Idler 1 Dia, X, Y | `Idler_Diameter`, `Idler_X`, `Idler_Y` | 8, 30, 3 mm | |
| Idler 2 Dia, X, Y | `Idler_2_Diameter`, `Idler_2_X`, `Idler_2_Y` | 8, 186, 3 mm | |
| Pulley 3 | `Pulley_3` | 16 | tooth count |
| Pulley 3 X, Y | `Pulley_3_X`, `Pulley_3_Y` | 108, 20 mm | |
| Pulley 3 on both sides of belt | (boolean) | false | see section 5 |

**All X and Y values are measured from the center of pulley 1, not from the origin.** Subtract C2C/2 from X to get sketch coordinates.

## 3. Belt profile constants

| Variable | 5mm HTD | 3mm HTD | 3mm GT2 | 2mm GT2 | XL |
|---|---|---|---|---|---|
| `Tooth_Separation` (pitch) | 5 mm | 3 mm | 3 mm | 2 mm | 0.2 in |
| `Pitch_Offset` (pitch line to land) | 0.57 mm | 0.381 mm | 0.381 mm | 0.254 mm | 0.01 in |
| `Belt_Depth` (land to back) | 1.74 mm | 1.18 mm | 1.26 mm | 0.63 mm | 0.04 in |
| `Total_Belt_Depth` (tooth tip to back) | 3.8 mm | 2.4 mm | 2.4 mm | 1.38 mm | 0.09 in |
| `Tooth_Dia` | 3.05 mm | 1.78 mm | 1.7 mm | 1.11 mm | unused by the XL tooth |
| `Tooth_Dia2` | unused | unused | 3.04 mm | 2 mm | unused |
| `Tooth_Dia_Offset` | unused | unused | 0.61 mm | 0.4 mm | unused |

The internal option IDs are misleading: `_5mm_GT2` is the **3mm** GT2 option and `_3mm_GT2` is the **2mm** GT2 option. The table uses the UI labels, which match the pitch values.

`Tooth_Dia_Offset` is defined, but no feature references it. See the GT2 tooth in section 6.

## 4. Pitch line

Wheel radii on the pitch line:

- **Toothed pulley:** `r = teeth * pitch / (2*pi)`. The belt's inner side touches it.
- **Idler:** `r = dia/2 + (Belt_Depth - Pitch_Offset)`. The belt's back touches it, so the belt bends the opposite way.

Offsets by wheel type. The signs flip on an idler because the pulley side of the belt is now the far side:

| Radius | Toothed pulley | Idler |
|---|---|---|
| pitch | `r` | `r` |
| land | `r - Pitch_Offset` | `r + Pitch_Offset` |
| back | `r - Pitch_Offset + Belt_Depth` | `dia/2` |

Onshape gets all of this from sketch tangent and offset constraints. In Fusion, compute it in closed form. That avoids the sketch solver choosing the wrong tangent branch, and one function covers every layout:

```python
from math import *

# mm: pitch, pitch_offset, belt_depth, total_depth
BELTS = {
    "HTD5":  (5.0,  0.57,  1.74,  3.8),
    "HTD3":  (3.0,  0.381, 1.18,  2.4),
    "GT2_3": (3.0,  0.381, 1.26,  2.4),
    "GT2_2": (2.0,  0.254, 0.63,  1.38),
    "XL":    (5.08, 0.254, 1.016, 2.286),
}

def toothed(x, y, teeth, belt):
    return (x, y, teeth * BELTS[belt][0] / (2 * pi))   # signed radius > 0

def idler(x, y, dia, belt):
    _, po, bd, _ = BELTS[belt]
    return (x, y, -(dia / 2 + bd - po))                # signed radius < 0

def solve(wheels):
    """wheels: clockwise belt order, starting at pulley 1.
    Returns (segments, pitch_length). Angles in radians."""
    n = len(wheels)
    th = []                                            # heading of each span
    for i in range(n):
        (x1, y1, r1), (x2, y2, r2) = wheels[i], wheels[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1
        th.append(atan2(dy, dx) - asin((r1 - r2) / hypot(dx, dy)))
    pt = lambda w, t: (w[0] - w[2] * sin(t), w[1] + w[2] * cos(t))
    segs, length = [], 0.0
    for i in range(n):
        w, tin, tout = wheels[i], th[i - 1], th[i]
        # clockwise around toothed pulleys, counterclockwise around idlers
        sweep = -((tin - tout) % (2 * pi)) if w[2] > 0 else (tout - tin) % (2 * pi)
        start = tin + (pi / 2 if w[2] > 0 else -pi / 2)
        segs.append(("arc", w[:2], abs(w[2]), start, sweep))
        length += abs(w[2] * sweep)
        p, q = pt(w, tout), pt(wheels[(i + 1) % n], tout)
        segs.append(("line", p, q))
        length += dist(p, q)
    return segs, length
```

I ran this against 8 layouts stored in the Onshape sketches: 2 pulleys with unequal sizes, 2P+1I, 2P+2I, 3P one side, 3P both sides, 3P+1I both sides, 3P+2I one side, and 3P+2I both sides. The tangent points matched to 0.01 mm.

Validate inputs before calling it:

- `asin` fails if `abs(r1 - r2) > distance`, meaning no tangent exists.
- Signed sweeps should total -360 degrees. A different total means the loop is wrong. The modulo also turns a wheel the belt misses into a wrap of nearly 360 degrees, so reject those.

## 5. Belt configurations

Wheel order for `solve()`, clockwise from pulley 1. Idlers bear on the back of the top run.

| Belt Config | One side (default) | Pulley 3 on both sides |
|---|---|---|
| 2 Pulleys | P1, P2 | n/a |
| 2 Pulleys 1 Idler | P1, I1, P2 | n/a |
| 2 Pulleys 2 Idlers | P1, I1, I2, P2 | n/a |
| 3 Pulleys | P1, P3, P2 | P1, P3, P2, P3 |
| 3 Pulleys 1 Idler | P1, I1, P3, P2 | P1, I1, P3, P2, P3 |
| 3 Pulleys 2 Idlers | P1, I1, P3, I2, P2 | P1, I1, P3, I2, P2, P3 |

- **One side:** only the top run wraps pulley 3. The bottom run goes straight from P2 to P1.
- **Both sides:** the top and bottom runs both wrap pulley 3, so it appears twice in the list.

The order assumes X increases P1, I1, P3, I2, P2.

Onshape has a separate copy of the band sketch, tooth sketch and path sketch for each of these cases. That duplication is the source of most of the bugs in section 8.

## 6. Tooth profiles

Local frame: `u` along the belt, `v` measured from the **back face** toward the pulleys. The land is at `v = Belt_Depth` and the tip is at `v = Total_Belt_Depth`.

**HTD (5mm and 3mm).** One circle plus an anchor block:

- Circle: diameter `Tooth_Dia`, center `v = Total_Belt_Depth - Tooth_Dia/2`.
- Block: width `Tooth_Dia`, from the circle's center to `v = Total_Belt_Depth - Tooth_Dia`. It is buried in the band so the join is solid.
- There is no root fillet.

**GT2 (3mm and 2mm).** A tip circle plus two flank arcs:

- Tip circle: diameter `Tooth_Dia`, center `v = Total_Belt_Depth - Tooth_Dia/2`.
- Flanks: two arcs of diameter `Tooth_Dia2`, internally tangent to the tip circle, ending on the land. Each arc's center is on the opposite side of the tooth from the flank it draws.
- Block: from the ends of the flanks down to `v = Total_Belt_Depth - Tooth_Dia`.
- **The Onshape sketch never dimensions the flank center position.** Put the centers at `u = +/-Tooth_Dia_Offset` (0.61 or 0.4 mm). This is inferred, but well supported: tangency then puts both centers on the land line, within 0.013 mm for 3mm GT2 and exactly for 2mm GT2. The half width at the land is `Tooth_Dia2/2 - Tooth_Dia_Offset`.

**XL.** A trapezoid sitting on the land:

- Height 0.05 in, included flank angle 50 degrees.
- Top width 0.05 in, measured between the sharp corners before rounding. Base width works out to 0.0966 in.
- Tip corner radius 0.381 mm.
- No anchor block. **Suggested:** extend the base into the band so the join does not depend on coincident faces.

## 7. Tooth placement

- The patterned path is the **pitch line**, not the land or the back.
- The count is `Teeth`, including the first tooth, spread evenly around the closed loop.
- Actual spacing is therefore `pitch_length / Teeth`. Nothing forces it to equal the belt pitch.
- Each tooth is rotated to follow the path tangent.
- The first tooth is on a straight span, near its end. It is not phased to the pulley teeth, so do not expect belt and pulley teeth to mesh visually.

**The default configuration is already inconsistent.** 216 mm C2C with two 16T pulleys gives a 512 mm pitch length, but 104 teeth at 5 mm is 520 mm. The model spaces teeth at 4.923 mm and gives no warning. The correct C2C is 220 mm, or 102.4 teeth at 216 mm.

**Suggested:** always report `pitch_length`, `pitch_length / pitch` and the spacing error. Offer a mode that solves C2C from a stock tooth count by bisection on `solve()`. For two equal pulleys, `C2C = (Teeth - pulley_teeth) * pitch / 2`.

## 8. Bugs in the Onshape version: do not port these

| Case | Problem | Basis |
|---|---|---|
| 3 Pulleys 2 Idlers, both sides | The tooth path has only one pulley 3 wrap, while the band has two. With Pulley 3 = 30T and Y = 0, the teeth detached and the part split into 95 bodies. | Read and tested |
| 2 Pulleys + 1 or 2 idlers, with GT2 or XL | The tooth extrude is enabled only for HTD, so the tooth pattern errors and no teeth are made. | Read; pattern error tested on XL + 1 idler, 3mm GT2 + 1 idler, 2mm GT2 + 2 idlers |
| Any 3 Pulleys config, with GT2 or XL | Uses the HTD round tooth for every belt type. | Read |
| 3 Pulleys 2 Idlers, one side | Idler 1's height is driven by `Idler_2_Y`. The `Idler_Y` input is ignored. | Read |
| 3 Pulleys 1 Idler, both sides | Idler 1's diameter is hardcoded to 8 mm. | Read |
| Any 3 Pulleys config, both sides | Both mate connectors fail because their owner part reference is missing. | Tested |
| All | Tooth count and path length are never checked against each other (section 7). | Read |

One path solver plus one tooth function per belt type removes every row except the last, which needs the check in section 7.

## 9. Building it in Fusion (suggested, not run)

1. **Convert units once.** Fusion's API uses centimeters and radians internally. Everything here is in mm.
2. Call `solve()` for the pitch line, then make the land and back loops by changing arc radii with the section 4 offset table. Arc centers and sweep angles stay the same, so a sketch offset is not needed.
3. Draw the two closed loops from shared endpoints, then extrude the ring profile symmetrically. Check whether the extent call wants full or half length: `Thickness` is the full width.
4. Place teeth by arc length: for `k` in `0..Teeth-1`, find the point and tangent at `s = s0 + k * pitch_length / Teeth`. Put the tooth frame there with `v` pointing toward the pulleys. The pitch line itself is at `v = Belt_Depth - Pitch_Offset`.
5. Prefer computed transforms over the path pattern feature. You then control spacing on a closed loop, and there is no path selection to go stale. If you use the path pattern anyway, check that a closed path does not double up the first and last tooth.
6. Join teeth to the band in one combine operation rather than one per tooth.
7. Offer a "no teeth" option. A smooth band is much lighter in large assemblies.

In a clockwise loop with travel direction `t`, the pulley side is to the **right** of `t`. This holds on idlers too, so tooth orientation needs no special case.

## 10. Acceptance tests

All use 5mm HTD, C2C = 216 mm, 16T pulleys 1 and 2, and the section 2 defaults. Lengths come from `solve()`.

| Config | Pitch length (mm) | Length / 5 mm |
|---|---|---|
| 2 Pulleys | 512.000 | 102.400 |
| 2 Pulleys 1 Idler | 516.454 | 103.291 |
| 2 Pulleys 2 Idlers | 519.713 | 103.943 |
| 3 Pulleys, one side | 515.672 | 103.134 |
| 3 Pulleys 1 Idler, one side | 525.381 | 105.076 |
| 3 Pulleys 2 Idlers, one side | 535.090 | 107.018 |
| 3 Pulleys, both sides, P3 = 24T, Y = 0 | 512.751 | 102.550 |

Tangent points for 2 Pulleys 2 Idlers with both idlers at Y = 5, origin-centered. These match the Onshape sketch:

```
(-102.30, 11.38) -> (-80.31,  0.38)
( -78.00, -0.17) -> ( 78.00, -0.17)
(  80.31,  0.38) -> (102.30, 11.38)
( 108.00,-12.73) -> (-108.00,-12.73)
```

Also check:

- The result is exactly one body, for every belt type and every config.
- Tip-to-back distance on a straight span equals `Total_Belt_Depth`.
- On an idler, the back face radius equals `dia/2`.
- 3 Pulleys 2 Idlers, both sides, P3 = 30T, Y = 0 gives one body. Onshape gives 95.
