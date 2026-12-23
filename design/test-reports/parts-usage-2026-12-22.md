# Parts usage, 2026-12-22

**Partial: two of the five planned designs.** Both are robots from the 2026-27 season. The three older robots were not read,
because reading the designs in Fusion took too long. The counts are in `config/team_parts.json`.

- 51 different goBILDA parts recognized, 391 pieces.
- The team builds almost everything on **8 mm REX**.
- The ranking is a good guide to what this season uses. The piece counts are too high in places (see Limits).

## 30 most used parts

| # | Part number | Part | Designs | Pieces |
|---|---|---|---|---|
| 1 | 1205-0002-0001 | 1205 Series Dual Block Mount (2-1) - 2 Pack | 2 | 41 |
| 2 | 1501-0006-0340 | 1501 Series M4 x 0.7mm Standoff (6mm OD, 34mm Length) - 4 Pack | 2 | 34 |
| 3 | 3307-4008-0010 | 3307 Series 8mm Pitch Steel Set-Screw Sprocket (8mm REX Bore, 10 Tooth) | 2 | 33 |
| 4 | 1309-0016-4008 | 1309 Series Sonic Hub (8mm REX Bore) | 2 | 25 |
| 5 | 1611-0514-4008 | 1611 Series Flanged Ball Bearing (8mm REX ID x 14mm OD, 5mm Thickness) - 2 Pack | 2 | 23 |
| 6 | 5203-2402-0019 | 5203 Series Yellow Jacket Planetary Gear Motor (19.2:1 Ratio, 24mm Length 8mm REX Shaft, 312 RPM, 3.3 - 5V Encoder) | 2 | 23 |
| 7 | 1106-0007-0056 | 1106 Series Square Beam (7 Hole, 56mm Length) | 2 | 22 |
| 8 | 3613-4008-0048 | GripForce Gecko Wheel (8mm REX Bore, 48mm Diameter, 30A Durometer) | 2 | 22 |
| 9 | 3110-0001-0002 | 4-Bar Odometry Pod (32mm Wheel) | 2 | 17 |
| 10 | 3217-2701-2501 | Compact ServoBlock (27mm Width, For Standard Size H25T Spline Servo, Hub-Shaft) | 2 | 17 |
| 11 | 2806-0005-0004 | 2806 Series Black Oxide Steel Cup-Point Set-Screw (M5 x 0.8mm, 4mm Length) - 25 Pack | 2 | 10 |
| 12 | 3625-0202-0104 | GripForce Mecanum Wheel Set (Ø104mm, 40A Durometer Rollers) | 2 | 8 |
| 13 | 2106-4008-0560 | 8mm REX Shaft with E-Clip (Stainless Steel, 56mm Length) | 2 | 6 |
| 14 | 2920-0001-4008 | 2920 Series Steel Set-Screw Collar (8mm REX Bore) - 2 Pack | 2 | 6 |
| 15 | 5000-0002-4008 | 5000 Series 12VDC Motor with 8mm REX Pinion Shaft | 2 | 6 |
| 16 | 1121-0008-0216 | 1121 Series Low-Side U-Channel (8 Hole, 216mm Length) | 2 | 4 |
| 17 | 1704-1632-0001 | Motor Mount for 5000 Series Motor | 2 | 3 |
| 18 | 2106-4008-1440 | 8mm REX Shaft with E-Clip (Stainless Steel, 144mm Length) | 2 | 3 |
| 19 | 1201-0043-0002 | 1201 Series Quad Block Pattern Mount (43-2) | 2 | 2 |
| 20 | 3613-0014-0072 | GripForce Gecko Wheel (14mm Bore, 72mm Diameter, 30A Durometer) | 1 | 21 |
| 21 | 1501-0006-0560 | 1501 Series M4 x 0.7mm Standoff (6mm OD, 56mm Length) - 4 Pack | 1 | 5 |
| 22 | 2303-4008-0020 | 2303 Series Steel, MOD 0.8 Pinion Gear (8mm REX Bore, 20 Tooth) | 1 | 5 |
| 23 | 1106-0015-0120 | 1106 Series Square Beam (15 Hole, 120mm Length) | 1 | 4 |
| 24 | 1922-0025-0036 | 8mm REX Servo Shaft (25 Tooth Spline, 36mm Length) | 1 | 4 |
| 25 | 2106-4008-0540 | 8mm REX Shaft with E-Clip (Stainless Steel, 54mm Length) | 1 | 4 |
| 26 | 2800-0004-0012 | M4 x 0.7mm Zinc-Plated Socket Head Screw (12mm Length) | 1 | 4 |
| 27 | 3103-0005-0001 | Floodgate Power Switch (XT30, Current Sensing) | 1 | 3 |
| 28 | 1106-0002-0016 | 1106 Series Square Beam (2 Hole, 16mm Length) | 1 | 2 |
| 29 | 1106-0010-0080 | 1106 Series Square Beam (10 Hole, 80mm Length) | 1 | 2 |
| 30 | 1203-0001-0001 | 1203 Series Block Mount (1-1) - 4 Pack | 1 | 2 |

## Most used bores

Pieces of the recognized parts whose shop name gives a bore or shaft size. Rough count.

| Size | Pieces |
|---|---|
| 8 mm REX | 172 |
| 14 mm | 24 |
| 12 mm REX | 2 |
| 6 mm D | 1 |

## Limits

- **Too many motors.** The tool counts 23 of the 312 RPM motor in two robots, more than two FTC robots can carry (8 each). An older
  drivetrain is nested inside the current one, and subassemblies seem to carry their own reference copies. Odometry pods (17) look too high
  for the same reason. Other parts in those subassemblies may be too high as well.
- 5000-0002-4008 is counted twice per motor (6 pieces are 3 motors): the motor body and its sticker are separate components.
- The two robots share a drivetrain, so "2 designs" is weaker evidence than two separate robots.
- The mecanum wheels carry single-wheel numbers that are not in the parts list. They are counted as the 104 mm set, 3625-0202-0104,
  one per wheel.
- Some parts were matched by name and size (for example the 34 mm standoff and the 8 hole low-side channel), not measured in Fusion.
- Not placed, so not counted: a dual block mount, a quad block, a 60 tooth gear, a small bevel gear, a 144 mm aluminum axle, mirrored
  block mounts and nylock nuts. Their exact part number was not clear. The full list of unknown names was not worked through.

## goBILDA numbers missing from the KTools parts list

Bought parts found in the designs. Pieces inside other bought parts are left out where they were recognized.

| Number | Pieces |
|---|---|
| 2815-0026-0012 | 4 |
| 3614-0014-0072 | 4 |
| 2107-4008-0001 | 3 |
| 1805-0027-0001 | 2 |
| 3117-0032-0016 | 1 |

## Panel checks

| id | Result |
|---|---|
| U1-U6 | Blocked: not run. The panel has not been opened with these counts. |

The automated tests were not run either: pytest is not installed for the Python used here.

## For the next run

`tools/PartsUsage/PartsUsage.py` needed more than 30 minutes on a full robot, longer than the Fusion connection waits for a reply. The
list is still written, so check the `usage` folder before running it again. A sample of Fusion during the run showed it searching for each
occurrence's component. Reading each component once and reusing the result should be much faster (not tried).
