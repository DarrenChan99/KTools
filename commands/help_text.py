"""Hover help for every KTools dialog input, in one place.

Fusion shows the input name and this text when you hover over an input. tools/make_docs.py turns the
same text into design/SETTINGS.md, so the dialog and the guide never disagree. Keep each entry to what
the setting does, when to change it, and a sensible starting value.
"""

COMMON = {
    'preview': 'Rebuilds the preview by itself after you pause typing. On for the quick tools. Off for Pulley, Herringbone Gear '
               'and Wheel Mold, which take longer to rebuild: change everything first, then press Update preview. '
               'Untick it on a slow computer. OK always builds the full part either way.',
    'by': 'By teeth makes one part from its tooth count. By distance makes parts that fit a centre distance and a ratio.',
    'between': 'Optional. Pick two holes, sketch circles or sketch points: KTools measures the distance and puts the parts there, centred on the first pick\'s plane.',
    'dist': 'Distance between the two centres. Gears hit it exactly. Belts have whole teeth, so the parts go to the nearest distance the belt fits; the result line says how close that is.',
    'ratio': 'First part to second part. 1 : 2 gives the second part twice the teeth, so it turns at half the speed. Decimals and sums work: 2, 2.35 or 84/26. Below 1 makes the second part the smaller one.',
    'match': 'Tooth counts that fit your distance and ratio, best first. The first one is right for most uses.',
    'bore2_type': 'Centre hole of the second part. Change it when the two shafts differ.',
    'bore2': 'Size of the second centre hole: diameter for round, across flats for hex.',
    'update': 'Shows a quick preview of the current settings. Gears preview with straight teeth, belts without '
              'teeth, and Lighten as pocket outlines; OK builds the full part.',
}

HELP = {
    'KToolsSmooth': {
        'parts': 'Click one or more parts. Copies of the same component change together.',
        'made': 'Filled in from the material. Plate rounds only the corners you see from above, and never tighter than your cutter. '
                '3D print rounds edges in every direction and makes corners larger where layers could pull apart.',
        'level': 'How much material goes into inside corners. Default suits most parts. Higher levels are stronger and slightly heavier.',
        'strong': 'Optional. Pick the holes, faces or edges that take the most load. Inside corners within 25 mm get a radius about 1.4 times larger.',
        'bed': 'Optional. The face that sits on the printer. Left empty, KTools uses the largest flat face. Edges on the bed stay sharp so they print cleanly.',
        'outside': 'Also rounds corners that stick out. This removes sharp points and a little weight; it hardly changes strength.',
        'outside_r': 'Radius for corners that stick out: 3 mm for plates, 1 mm for prints. Small parts and corners near a hole get less.',
        'largest': 'No inside corner gets a larger radius than this. Lower it if the fillets get in the way of other parts.',
        'cutter': 'The bit that cuts the outline: 3.175 mm on our router. Inside corners are kept wide enough for it. Use 0 for a laser.',
        'sharp': 'Optional. Corners round unless you pick them here. On a plate, an outline edge keeps the corners at both ends, and the top face keeps all of them.',
    },
    'KToolsPulley': {
        'profile': 'Tooth shape. Must match your belt: HTD 5 mm for most goBILDA and REV belts, HTD 3 mm for small, light drives.',
        'teeth': 'Number of teeth around the pulley. More teeth make a bigger pulley; the result line shows the outside, pitch and root diameters.',
        'length': 'Height of the toothed part. Use the belt width plus about 1 mm, so a 9 mm belt gets 10 mm.',
        'belt_w': 'Width of the belt. The toothed part of each pulley is made 1 mm wider.',
        'belt': 'Also makes the belt, already in mesh with both pulleys.',
        'bore_type': 'Shape of the centre hole. Hex locks onto a hex shaft with no set screw; round needs a hub, key or set screw.',
        'bore': 'Size of the centre hole: the diameter for round, or the distance across flats for hex (8 mm for goBILDA REX, 5 mm for REV hex).',
        'tol': 'Extra size added to the bore and hub cuts so parts slide together. About 0.2 mm for 3D prints, 0 to 0.05 mm for machined parts.',
        'flanges': 'Adds a rim on each side so the belt cannot walk off. Leave on unless another part already guides the belt.',
        'flange_offset': 'How far the flange stands above the tooth tips before it starts to slope outwards. 0.5 mm is enough to start guiding the belt.',
        'slant_length': 'Height of the sloped part of each flange. The slope gently pushes a wandering belt back onto the teeth.',
        'slant_slope': 'Angle of the flange slope, measured from the pulley face. Lower is a gentler ramp; 55 degrees prints without supports.',
        'flat_length': 'Thickness of the flat outer ring of each flange, after the slope. Thicker is stronger but makes the pulley taller.',
        'mount': 'Four M4 holes on the goBILDA 16 mm square pattern, so the pulley bolts to a hub. Counterbore or Countersink hides the screw heads.',
        'hub_recess': 'Cuts a 32 mm wide, 8 mm deep pocket so a goBILDA hub sits inside the pulley instead of on its face. Needs a tall enough pulley.',
        'hub_pilot': 'Cuts a 14 mm wide, 2.5 mm deep step that centres the pulley on the boss of a goBILDA hub.',
    },
    'KToolsBelt': {
        'pick': 'Optional. Pick two KTools pulleys, or one Centre Distance line, and the belt is measured and placed there. Leave empty to type the layout.',
        'profile': 'Tooth profile of the belt. Must match the pulleys.',
        'width': 'Width of the belt across its back. Common sizes are 9 and 15 mm for HTD 5 mm.',
        'config': 'How the belt runs: around 2 or 3 pulleys, with or without idlers pressing on the back of the belt.',
        'p1': 'Teeth on the first pulley. The belt is drawn with this pulley at the origin.',
        'p2': 'Teeth on the second pulley, placed along X at the centre distance.',
        'set_by': 'Centre distance: you type the spacing and KTools finds the belt length. Stock belt: you type a belt you can buy and KTools finds the spacing.',
        'c2c': 'Distance between the centres of pulley 1 and pulley 2.',
        'belt_teeth': 'Teeth on the stock belt you will buy (the number on the packet, e.g. 104 for an HTD 5 mm 520 mm belt).',
        'p3': 'Teeth on the third pulley.',
        'p3_x': 'Position of the third pulley, measured from pulley 1 along X.',
        'p3_y': 'Position of the third pulley, measured from pulley 1 along Y.',
        'both': 'On: the belt wraps around pulley 3 on both runs. Off: pulley 3 touches only the near run.',
        'i1_d': 'Diameter of the first idler. Idlers ride on the smooth back of the belt to add tension or wrap.',
        'i1_x': 'Position of the first idler, measured from pulley 1 along X.',
        'i1_y': 'Position of the first idler, measured from pulley 1 along Y.',
        'i2_d': 'Diameter of the second idler.',
        'i2_x': 'Position of the second idler, measured from pulley 1 along X.',
        'i2_y': 'Position of the second idler, measured from pulley 1 along Y.',
        'teeth_on': 'On models every belt tooth. Off makes a plain band, which is much faster and fine for checking the layout.',
    },
    'KToolsGear': {
        'module': 'Tooth size. Bigger module means bigger, stronger teeth. Pitch diameter = teeth x module / cos(helix). 1 to 1.5 suits most printed robot gears.',
        'teeth': 'Number of teeth. Under about 14 teeth the teeth get undercut and weak; raise Profile shift under More options to fix that.',
        'width': 'Total thickness of the gear, both halves of the herringbone together.',
        'helix': 'How steeply the teeth slant. 20 to 30 degrees is typical; more is smoother and quieter. Herringbone cancels the side push.',
        'bore_type': 'Shape of the centre hole: Hex locks to a hex shaft, Round needs a hub or set screw, None leaves the gear solid.',
        'bore': 'Size of the centre hole: diameter for round, across flats for hex. 8 mm hex suits goBILDA REX, 5 mm hex suits REV.',
        'tol': 'Extra size added to the bore so the gear slides onto the shaft. About 0.2 mm for prints.',
        'mount': 'Adds four M4 holes on the goBILDA 16 mm pattern so the gear bolts to a hub.',
        'mate': 'Also builds the gear it meshes with, placed at the exact centre distance and already turned into mesh.',
        'mate_teeth': 'Teeth on the mating gear. Ratio = mating teeth / teeth; the result line shows it and the centre distance.',
        'size': 'Tooth size for the pair. Automatic picks one near 1; choose a larger one for stronger teeth.',
        'extra': 'Extra room between the gears: they are sized for this much less than the centre distance. 0 suits most prints, since Backlash already gives play.',
        'pressure': 'Angle of the tooth flanks. 20 degrees is the standard; only change it to match an existing gear.',
        'shift': 'Moves the teeth outwards to thicken small gears and stop undercut. Try 0.3 for gears under 17 teeth; 0 otherwise.',
        'backlash': 'Total play between meshing teeth, taken off each tooth. 0.1 to 0.2 mm for prints so they do not bind.',
    },
    'KToolsLighten': {
        'action': 'Lighten pockets a plate. Delighten makes a pocketed plate solid again. It works on any plate, made by KTools or not, and on both sides. '
                  'Screw, bearing and shaft holes and slots stay open.',
        'keep': 'Optional. Click a wall or floor of each pocket or window that must stay.',
        'fill': 'Optional. Click the wall of a round hole or slot that should be filled too, such as a round lightening hole.',
        'part': 'Click the side to pocket. Clicking the whole part uses the side you clicked. Holes already in the part are found automatically.',
        'material': 'Sets the minimum rib, ring and border sizes for that material and stock thickness. Filled in from the body material when it is known.',
        'level': 'How much material to keep. Default is the lightest, Reinforced keeps more, and Competition keeps the most meat around holes and between pockets.',
        'mode': 'Pocket pattern. Truss makes triangles between holes; Voronoi and Staggered are organic; Honeycomb repeats one hexagon. The list is sorted best first for this part. A gear face gets only Gear spokes: four wide beams between a solid rim and the hub.',
        'output': 'Sketch only draws the pockets so you can check them first. Sketch + through cut also cuts them out of the wall you clicked, not the far wall of a tube; Sketch + depth cut pockets to the depth below.',
        'depth': 'How deep the pockets go with Sketch + depth cut. Leave at least 1 mm of floor under them.',
        'keys': 'Optional. Pick bearing, shaft or main mounting holes: they get a thicker ring and direct ribs to the other holes.',
        'span': 'Distance between pattern cells. Smaller makes more, smaller pockets; larger makes fewer, bigger ones. 40 to 45 mm suits a typical arm.',
        'angle': 'Rotates the pattern. Line the ribs up with the main load, for example along an arm.',
        'seed': 'Picks a different but equally valid layout. 0 lets KTools choose; try 1, 2, 3 to see alternatives.',
        'web': 'Width of the ribs left between pockets. Wider is stiffer and heavier.',
        'ring': 'Width of the solid ring kept around every hole. Wider spreads bolt and bearing loads.',
        'margin': 'Width of the solid band kept along the outside edge of the part. On a gear it is measured from the tooth roots, and is never less than one tooth depth.',
        'r': 'Radius of the pocket corners. Must be at least your cutter radius; larger corners are stronger and cut faster.',
        'min_width': 'Extra width added to the narrowest pocket so your cutter fits with room to spare. Pockets narrower than the cutter are dropped.',
        'min_area': 'Pockets smaller than this area are left solid, since they save little weight. 0 picks a size from the cutter automatically.',
        'key_extra': 'Width of ribs that touch key holes, as a percentage of the normal rib width. 135% makes them about a third wider.',
        'key_ring': 'Width of the ring around key holes, as a percentage of the normal ring. 150% makes it half again as wide.',
        'rho': 'Material density, used only for the weight estimate in the result line. 2.70 for aluminium, 1.41 for Delrin, 1.24 for PLA.',
    },
    'KToolsHole': {
        'points': 'Pick sketch points on the face of the part. One hole is made at each point.',
        'fastener': 'Screw size. Sets the clearance, tap, insert and head sizes.',
        'fit': 'What the hole is for: Clearance (bolt passes through), Tap (screw cuts its own thread), Heat-set insert, Counterbore (socket head sits below the surface), Countersink (flat head sits flush), or Press fit (bearing).',
        'bearing': 'Bearing or bushing to press in. The seat is sized from its outside diameter and depth.',
        'process': 'How the part is made. 3D printed holes come out small, so they get bigger sizes. Laser and CNC share the same sizes.',
        'dia': 'Diameter that will be cut. Change it to suit your printer or inserts; with Remember on, KTools uses your size next time.',
        'depth': 'How deep the hole goes. If the part is thinner than this, the hole goes all the way through.',
        'cbore_dia': 'Diameter of the pocket for the screw head.',
        'cbore_depth': 'Depth of the pocket for the screw head. A little more than the head height so it sits below the surface.',
        'csk_dia': 'Diameter of the cone at the surface. A little more than the flat head, so the head sits flush.',
        'csk_angle': 'Angle of the cone: 90 degrees for metric flat heads, 82 degrees for inch (#10) screws.',
        'remember': 'Saves sizes you change, just for you, in my_sizes.json in your user folder. KTools updates never overwrite them. Bolt Pattern uses them too.',
        'reset': 'Forgets your saved sizes for this fastener, fit and process and goes back to the KTools sizes.',
        'flip': 'KTools tries both directions on its own. Use this only if a hole still goes the wrong way.',
    },
    'KToolsCCDistance': {
        'start': 'Sketch point at the centre of the first pulley, sprocket or gear. Pick an existing KTools line to edit it.',
        'dir': 'Optional line that sets the direction to the second centre. Without it, KTools uses the sketch X axis.',
        'kind': 'What connects the two parts: a belt type, #25 chain, or a gear pair. Sets which formula is used.',
        't1': 'Teeth on the part at the start point.',
        't2': 'Teeth on the part at the other end.',
        'length': 'Teeth on the stock belt you will buy, or links in the chain (must be even). KTools finds the spacing that fits it exactly.',
        'module': 'Gear tooth size; must match the gears. Same meaning as in Herringbone Gear.',
        'helix': 'Helix angle of the gears; 0 for spur gears. Same meaning as in Herringbone Gear.',
        'extra': 'Added to the exact distance: about 0.1 mm for a printed gear pair, or a little belt tension allowance.',
        'od': 'Also draws the outside circles, so you can check that the parts clear the frame and each other.',
    },
    'KToolsStandoff': {
        'holes': 'Click the round edge of each hole on one plate. KTools looks straight out from each hole to the next plate and measures the gap there.',
        'part': 'goBILDA 1501 standoffs (6 mm round) or 1106 square beam (8 mm, 4 mm holes every 8 mm), M4 thread in each end. Shaped like goBILDA\'s own CAD files and named by size, such as Standoff 32 mm; the goBILDA number is the Part Number. Standoffs of 24 mm and longer have 8 mm of thread in each end.',
        'flip': 'KTools uses the nearer plate. Turn this on if the hole has a plate on both sides and you want the other one.',
        'stack': 'Lets KTools put two parts end to end (joined with an M4 set screw) when one part is too short or a pair fits better.',
        'joint': 'Adds rigid joints from each part to the plate you picked, and one to the far plate if a part reaches it, so everything moves together. If the plate is a loose body, not a component, the parts are grounded instead.',
    },
    'KToolsCnc': {
        'plates': 'Click each flat aluminum plate to cut, 3.175 or 2.6 mm thick. Plates of one job must have the same thickness. The design is not changed: KTools copies the plates into a new file.',
        'sheet_w': 'Side of the aluminum sheet that runs left to right on the machine. You can type mm or in. 0 for both sides finds the smallest piece that works.',
        'sheet_h': 'Side of the aluminum sheet that runs front to back on the machine.',
        'border': 'Kept clear on all four sides for the clamps. The bit never enters it while cutting. Make it a little wider than your longest clamp reaches in, including its bolt.',
        'job': 'Start of the cut file names in Downloads.',
        'tabs': 'Small bridges that hold each plate in the sheet until you snap them. Six is what the team has used; use more for long plates.',
        'large': 'Openings at least this wide are cut around and held with four tabs, so the loose middle cannot jump. Smaller ones are cleared out completely.',
    },
    'KToolsLaser': {
        'parts': 'Click the parts to cut: a whole flat part, one flat face, or a closed sketch profile. Picking copies of a part sets how many to cut; you can change that on the next screen. Nothing in the design changes.',
    },
    'KToolsMold': {
        'wheel': 'The wheel body to cast. Any shape with three or more spokes, or a solid one: KTools finds its axis and centre by itself, then checks how the wheel comes out of the mold.',
        'type': 'Every mold is open at the top. Two-part: a base and a screwed-on ring you can reuse, for wheels that lift or twist out. Peel-off: a thin one-use skin, for wheels that lock in a hard mold, such as ones with rounded or grooved treads. Automatic uses two-part when it works.',
        'insert': 'The printed gear insert that is cast into the wheel centre for the shaft. From the centre hole fills the narrowest part of the hole through the wheel.',
        'insert_body': 'Your own insert body. It is cast into the wheel as it is.',
        'flip': 'The largest flat face goes down and you pour into the other side. Turn this on to pour into the largest flat face instead.',
        'wall': 'Thickness of the ring that forms the tread.',
        'base': 'Thickness of the base under the wheel. The screws thread into it, so it sets the screw length.',
        'skin': 'Thickness of the peel-off skin. Thinner is easier to peel; 1.2 mm is three lines on a 0.4 mm nozzle.',
        'screws': 'Screws holding the ring to the base, spaced evenly around the wheel.',
        'size': 'Screw size. Lengths come from config/hardware.json.',
        'shaft': 'The shaft the insert slides onto. goBILDA REX is 8 mm round with six flats 7 mm apart.',
        'fit': 'Added all round to the shaft hole in the insert, like the hex bores in Pulley and Gear. 0.2 mm suits most printers.',
    },
    'KToolsBolt': {
        'centre': 'Sketch points where patterns go. One pattern is placed at each point.',
        'preset': 'Ready-made hole patterns for motors, hubs, goBILDA channel and grid, servos and bearings. Pick one, then adjust it under Layout.',
        'angle': 'Turns the whole pattern around its centre.',
        'kind': 'Layout of the holes: a circle, square, rectangle, grid, or a goBILDA channel face.',
        'n': 'Number of holes around the circle.',
        'dia': 'Diameter of the circle the hole centres sit on.',
        'side': 'Side length of the square the four holes sit on.',
        'w': 'Width of the rectangle the four holes sit on.',
        'h': 'Height of the rectangle the four holes sit on.',
        'nx': 'Number of holes across. The goBILDA grid uses an 8 mm pitch.',
        'ny': 'Number of holes up. The goBILDA grid uses an 8 mm pitch.',
        'pitch': 'Distance between neighbouring holes in the grid. 8 mm for goBILDA.',
        'bores': '14 mm bearing holes along the face, 24 mm apart, as on goBILDA channel.',
        'rows': 'Rows of 4 mm holes across the face on the 8 mm grid: 5 for a full channel face, 3 for the mini channel.',
        'centre_d': 'Hole in the middle of the pattern, for a shaft or motor boss. 0 for none.',
        'make': 'On cuts real Smart Holes at every point. Off only draws the points and circles, for you to use later.',
        'fastener': 'Screw size for the holes.',
        'fit': 'What the holes are for: Clearance, Tap, Heat-set insert, Counterbore or Countersink. Sizes match Smart Hole, including your saved sizes.',
        'process': 'How the part is made. 3D printed holes get bigger sizes; Laser and CNC share the same sizes.',
    },
}


def apply(command_id, inputs):
    """Set the hover help on every input of a dialog that has an entry here."""
    texts = dict(COMMON, **HELP.get(command_id, {}))

    import adsk.core

    def walk(coll):
        for k in range(coll.count):
            inp = coll.item(k)
            group = adsk.core.GroupCommandInput.cast(inp)
            if group:
                walk(group.children)
            text = texts.get(inp.id)
            if text:
                try:
                    inp.tooltip = inp.name
                    inp.tooltipDescription = text
                except Exception:
                    pass
    walk(inputs)
