# HTD Pulley: Onshape definition handoff

Source: https://cad.onshape.com/documents/e1803fb8319a414d63739185/w/5fe7c65f916a18ac485c87f7/e/d37d27b28f157837d38f50dd
Document: "HTD Pulley - Copy" (link-shared, view only). Extracted 2026-12-20, source microversion of the pulley tab `32bb6e47200f8a20706ca473`.

| Tab | Type | Element ID |
|---|---|---|
| HTD Pulley | Part Studio, covered in section 1 | `d37d27b28f157837d38f50dd` |
| 5mm Belt Tooth | Part Studio, covered in section 2 | `72c69b885a56dc328f06ba49` |
| Belt Movement Test | Assembly, not exported | `b87445a0309b15e7ae5dcaae` |

**There is no hand-written FeatureScript in this document.** Both parts are built from standard Onshape features (`onshape/std/geometry.fs`, version 2491.0). The code blocks below are a readable transcription of the stored feature definitions, not runnable source.

How to read this file:

- Expressions such as `#Tooth_Height * (1 - #Compression_Factor)` are copied exactly, including the author's spelling (`#Expiremental_Valley`).
- Default or inactive options are left out (for example, second-direction settings when second direction is off).
- Onshape stores face and edge picks as opaque IDs (such as `JHD`). Where a description of a pick is my reading and not stored data, it is marked **[inferred]**.
- Full JSON for either tab: `GET https://cad.onshape.com/api/partstudios/d/e1803fb8319a414d63739185/w/5fe7c65f916a18ac485c87f7/e/<element ID>/features`. This worked from a signed-out browser session on the document.

---

## 1. HTD Pulley

Part axis is Z. The part is symmetric about the Top plane (z = 0) before the hub cuts.

### 1.1 Configuration inputs

| Input (UI label) | Referenced as | Current value | Options |
|---|---|---|---|
| HTD Profile | `List_mfHRh8Lwovg6rz` | 5mm | 3mm, 5mm |
| Teeth | `#Teeth` | 22 | number |
| Length | `#Length` | 10 mm | toothed width between flanges |
| Flange Offset | `#Flange_Offset` | 0.5 mm | length |
| Slant Length | `#Slant_Length` | 1 mm | length |
| Slant Slope | `#Slant_Slope` | 55 deg | angle |
| Flat Length | `#Flat_Length` | 0.5 mm | length |
| Bore Type | `List_ZyRGv0OR9oYpdz` | Round | Round, Hex |
| Bore Size | `#Bore` | 12 mm | length |
| Mounting Hole Type | `List_c0TkWWmNJiIm4e` | Simple | Simple, Counterbore, Countersink, None |
| Hub Recess | `Hub_Recess` | off | checkbox |
| Hub Pilot | `Hub_Pilot` | on | checkbox |

Internal option IDs do not match the UI labels:

| Input | Internal ID -> UI label |
|---|---|
| HTD Profile | `Default` -> 3mm, `Drive` -> 5mm |
| Bore Type | `Default` -> Round, `Hex` -> Hex |
| Mounting Hole Type | `Default` -> Simple, `Counterbore` -> Counterbore, **`Simple` -> Countersink**, `None` -> None |

### 1.2 Variables, in feature order

```text
// Driven by HTD Profile          3mm        5mm
#Pitch                          = 3 mm     | 5 mm
#b                              = 1.14353 mm            // same for both profiles
#Tooth_Diameter                 = 1.78 mm  | 3.05 mm
#Tooth_Height                   = 1.22 mm  | 2.06 mm
#Valley                         = .54 mm   | 0.86 mm

#Print_Tolerance                = 0.2 mm
#Teeth                          = 22        // SUPPRESSED, config input used instead
#Pitch_Diameter                 = (#Pitch *#Teeth) / PI - #b
#Length                         = 10 mm     // SUPPRESSED, config input used instead
#Flange_Offset                  = 0.5 mm    // SUPPRESSED, config input used instead
#Slant_Length                   = 1 mm      // SUPPRESSED, config input used instead
#Slant_Slope                    = 55 deg    // SUPPRESSED, config input used instead
#Flat_Length                    = 0.5 mm    // SUPPRESSED, config input used instead
#Expiremental_Valley            = #Tooth_Diameter - #Tooth_Height   // not used by any feature
#ToothTravel                    = 0.051 mm                          // not used by any feature
#Expansion                      = 1.1
#Compression_Factor             = 0.03
```

`#Pitch_Diameter` is misnamed. True pitch diameter is `#Pitch * #Teeth / PI`. Subtracting `#b` makes this variable the pulley **outside diameter**.

### 1.3 Features, in build order

#### Tooth Sketch (sketch on Top plane)

One tooth groove, centered on the +Y axis. Names below are aliases for Onshape's random entity IDs.

```text
ENTITIES
  outerCircle        circle
  rootCircle         circle
  toothCircle        circle, construction
  axisLine           line, construction
  tangentLine        line, construction
  tangentPt          point
  dropLine           line, construction
  shiftedCircle      circle, construction
  flankR             line
  flankL             line, mirror of flankR
  flankGuide         line, construction
  valleyArcR         arc
  valleyArcL         arc, mirror of valleyArcR

CONSTRAINTS
  outerCircle.center  coincident  origin
  outerCircle         DIAMETER    #Pitch_Diameter
  rootCircle.center   coincident  outerCircle.center
  rootCircle to outerCircle       DISTANCE  #Tooth_Height * (1 - #Compression_Factor)

  toothCircle.center  vertical with origin
  toothCircle.center to rootCircle  DISTANCE  #Tooth_Diameter / 2 * (#Expansion - #Compression_Factor)
  toothCircle         DIAMETER    #Tooth_Diameter * #Expansion

  axisLine            vertical, starts at origin, ends on outerCircle

  tangentLine.start   on outerCircle, and mirror of flankR.end about axisLine
  tangentLine         tangent to outerCircle
  tangentPt           on tangentLine and on toothCircle
  tangentPt to tangentLine.end    DISTANCE  #Tooth_Diameter * #Expansion / 2

  dropLine.start      coincident  tangentLine.end
  dropLine            perpendicular to tangentLine
  dropLine            LENGTH      #Tooth_Height - #Tooth_Diameter * #Expansion / 2

  shiftedCircle.center  coincident  dropLine.end
  shiftedCircle       equal radius to toothCircle

  flankR.start        on shiftedCircle
  flankR.end          on outerCircle
  flankGuide.start    coincident  flankR.end
  flankGuide.end      on axisLine, vertical with origin
  flankGuide          parallel to flankR
  flankGuide          tangent to shiftedCircle
  flankGuide.end to axisLine.start  DISTANCE  #Tooth_Diameter  (anti-aligned: below the origin)

  valleyArcR.start    on toothCircle and on rootCircle
  valleyArcR.end      coincident  flankR.start
  valleyArcR          tangent to flankR

  flankL, valleyArcL  mirrors of flankR, valleyArcR about axisLine
```

Stored solution for a cross-check. **It is cached for 18 teeth at 5mm, not for the current 22 teeth**, so use it only to check solver output or orientation (mm):

```text
outerCircle    c(0, 0)            r 13.75218
rootCircle     c(0, 0)            r 11.75398
toothCircle    c(0, 13.38573)     r 1.6775
shiftedCircle  c(0.0568, 13.49083) r 1.6775
valleyArcR     c(-0.08731, 13.5151) r 1.82365, angle -1.32040 to -0.16680 rad (CCW)
valleyArcL     c(0.08731, 13.5151)  r 1.82365, mirrored
flankR         through (1.98973, 14.86765), dir (0.16603, 0.98612), param -1.67864 to -1.2488
flankL         through (-1.96619, 14.72782), dir (-0.16603, 0.98612), param -1.53684 to -1.107
axisLine       (0, 0) to (0, 13.75218)
```

#### Solid features

```text
Pulley Base        extrude NEW
  profile          Tooth Sketch regions, full outerCircle disc [inferred]
  depth            #Length/2, blind, +Z

Tooth              extrude REMOVE from Pulley Base
  profile          tooth groove region of Tooth Sketch
  end              up to surface, far face of Pulley Base [inferred]

Fillet 1           fillet, circular, tangent propagation on
  edges            2 edges, groove corners at the outside diameter [inferred]
  radius           #Valley / 2

Teeth              circular FEATURE pattern of [Tooth, Fillet 1]
  axis             pulley axis
  angle            360 deg, equal spacing
  count            #Teeth

Flange Sketch      sketch on the end face of Pulley Base [inferred]
  circle           centered on origin
  constraint       DISTANCE to outside-diameter edge = #Flange_Offset, outward (confirmed by measurement)

Flange Draft       extrude ADD, Flange Sketch
  depth            #Slant_Length, blind
  draft            #Slant_Slope, widening away from the teeth

Flange Flat        extrude ADD, end face of Flange Draft [inferred]
  depth            #Flat_Length, blind

Mirror 1           mirror part, ADD
  plane            z = 0 plane of the Tooth Sketch [inferred]
```

#### Mounting holes

```text
Mounting           sketch on a pulley end face [inferred]
  seed point       8 mm from the Front plane and 8 mm from the Right plane
  pattern          2 x 2 linear, 16 mm x 16 mm spacing
  points           (8, -8) (8, 8) (-8, -8) (-8, 8) mm

Mounting Holes     hole feature, through all, at the 4 points
  standard         ISO M4 clearance, Close fit
  diameter         4.3 mm
  counterbore      8.25 mm dia x 4 mm deep
  countersink      8.96 mm dia, 90 degree
  style            Simple -> SIMPLE | Counterbore -> C_BORE | Countersink -> C_SINK
  suppressed       when Mounting Hole Type = None
```

#### Hub cuts

Hub Pilot is on the bottom (-Z) face, confirmed in the viewer.

```text
Plane 1            offset plane, 1 mm off a pulley end face (bottom face [inferred])

Hub Recess         sketch on the same end face
  circle           DIAMETER 32mm+#Print_Tolerance, concentric with the pulley
Hub Recess Hole    extrude REMOVE, blind, opposite direction (into the part)
  depth            8 mm
  suppressed       when Hub Recess is off

Hub Pilot          sketch on Plane 1 [inferred]
  circle           DIAMETER 14mm+#Print_Tolerance, centered on origin
Hub Pilot Hole     extrude REMOVE, opposite direction (into the part)
  end              UP_TO_NEXT, offset 2.5 mm with offset direction flipped
  result           2.5 mm deep from the bottom face, measured with Hub Recess off
  suppressed       when Hub Pilot is off
```

#### Bore

```text
Bore Sketch Plane  offset plane, 0 mm from a pulley face

Bore               sketch on Bore Sketch Plane
  circle           DIAMETER #Bore+#Print_Tolerance, centered on origin
  hexagon          regular, circumscribed on the same circle
                   across flats = #Bore+#Print_Tolerance, two flats parallel to X

Hex Bore           extrude REMOVE, through all, symmetric, hexagon region
  suppressed       when Bore Type = Round
Round Bore         extrude REMOVE, through all, symmetric, circle region
  suppressed       when Bore Type = Hex
```

#### Part name

```text
Part Name 1        "HTD-" + ("3mm" | "5mm") + "-" + #Teeth + "T-Pulley"
                   current result: HTD-5mm-22T-Pulley
```

### 1.4 Reference dimensions, current configuration (5mm, 22T)

| Dimension | Formula | Value | Status |
|---|---|---|---|
| Outside diameter | `5*22/PI - 1.14353` | 33.871 mm | calculated |
| Groove depth | `2.06 * 0.97` | 1.998 mm | calculated |
| Root diameter | OD - 2 x groove depth | 29.874 mm | calculated |
| Flange outer diameter | `OD + 2*(0.5 + 1*tan(55 deg))` | 37.727 mm | **measured in Onshape, matches** |
| Overall thickness | `10 + 2*(1 + 0.5)` | 13 mm | calculated |
| Round bore | `12 + 0.2` | 12.2 mm | calculated |
| Hub pilot | `14 + 0.2`, 2.5 deep | 14.2 mm | depth measured, diameter calculated |

### 1.5 Issues to check before reusing

1. **The 3mm profile probably comes out undersized.** `#b` stays at 1.14353 mm for both profiles. That is about right for HTD 5M (2 x 0.5715 mm pitch line offset). HTD 3M normally uses 2 x 0.381 = 0.762 mm, so the 3mm outside diameter would be about 0.38 mm too small. The standard offsets are from general knowledge, so verify them against a belt manufacturer's datasheet.
2. **Hub Recess breaks into the tooth grooves at 5mm, 22T.** The recess is 32.2 mm in diameter and the root diameter is 29.874 mm. It is off in the current configuration.
3. **Mounting holes break into the grooves on small pulleys.** The hole pattern is fixed, and the holes reach a radius of 13.46 mm. The root radius only clears that from 21 teeth at 5mm or 32 teeth at 3mm, and that leaves no allowance for wall thickness.
4. `#Expansion` (1.1) and `#Compression_Factor` (0.03) are fit adjustments, not HTD standard values. The groove is intentionally not the nominal belt profile.

---

## 2. 5mm Belt Tooth

One 5 mm pitch segment of HTD 5M belt. All dimensions are hard-coded: no variables, no configurations. The body is named "Part 1".

```text
Sketch 1           sketch on Top plane
  ENTITIES
    rect           lines bottom, top, left, right (the belt backing)
    toothCircle    circle
    sideL, sideR   vertical lines

  CONSTRAINTS
    rect           rectangle, top horizontal, lower-left corner at origin
    top to bottom               DISTANCE  1 mm
    toothCircle                 DIAMETER  3.05 mm
    toothCircle.center to top   DISTANCE  2.06mm - 3.05mm/2
    toothCircle.center to right DISTANCE  5/2mm
    toothCircle.center to left  DISTANCE  2.5 mm
    sideL.start    on toothCircle, horizontal with toothCircle.center
    sideL          vertical, tangent to toothCircle, ends on rect.top
    sideR.start    on toothCircle
    sideR          vertical, tangent to toothCircle, ends on rect.top

  SOLVED (mm)
    rect           (0, 0) to (5, 1)
    toothCircle    c(2.5, 1.535) r 1.525
    sideL          (0.975, 1.535) to (0.975, 1)
    sideR          (4.025, 1.535) to (4.025, 1)

Extrude 1          extrude NEW, all sketch regions [inferred]
  depth            9 mm, blind

Fillet 1           fillet, circular, tangent propagation on
  edges            2 edges, where the tooth sides meet the backing [inferred]
  radius           0.3 mm
```

Resulting envelope: 5 mm long, 9 mm wide, 3.06 mm tall (1 mm backing plus 2.06 mm tooth).

### How the two parts relate

- The belt tooth's 3.05 mm diameter and 2.06 mm height match the pulley's 5mm `#Tooth_Diameter` and `#Tooth_Height`. They are typed in separately, so changing one does not update the other.
- The pulley's 10 mm default `#Length` leaves 1 mm total clearance for this 9 mm wide belt.
