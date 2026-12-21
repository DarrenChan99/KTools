"""Edits the original Standoff hover-picture scene (Blender) to match what KTools builds since 1.4.2 and renders it.

    python standoff_toolclip.py toolclip.blend out.png     # needs `pip install bpy`; not used by the add-in

The scene is src/resources/standoff/toolclip.blend (and @2x) in the art pack, KTools-art.zip. Screws and shim go,
the post that stood on the shim becomes full length, and plates and standoffs get their holes.
"""
import sys
import bpy

bpy.ops.wm.open_mainfile(filepath=sys.argv[1], load_ui=False, use_scripts=False)
scene = bpy.context.scene


def hole(o, x, y, r):
    """Cut a round hole straight through o along Z."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=r, depth=60, location=(x, y, 0))
    cutter = bpy.context.object
    cutter.hide_render = True
    m = o.modifiers.new('hole', 'BOOLEAN')
    m.operation, m.solver, m.object = 'DIFFERENCE', 'EXACT', cutter


def to_mesh(o):
    bpy.ops.object.select_all(action='DESELECT')
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.convert(target='MESH')
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.remove_doubles(threshold=1e-4)           # curves convert with open seams; booleans need a closed mesh
    bpy.ops.mesh.normals_make_consistent()
    bpy.ops.object.mode_set(mode='OBJECT')


for o in [o for o in scene.objects if o.type == 'CURVE']:
    w, _, h = (round(v, 2) for v in o.dimensions)
    if w == 36:                                       # plates: four M4 clearance holes
        to_mesh(o)
        for x in (-12, 12):
            for y in (-8, 8):
                hole(o, x, y, 2.25)
    elif w == 6:                                      # standoffs
        o.location.z = 0
        o.data = o.data.copy()
        o.data.extrude *= 20.0 / h
        to_mesh(o)
        hole(o, o.location.x, o.location.y, 1.65)
    else:                                             # screw heads, screw shanks and the shim
        bpy.data.objects.remove(o)
scene.objects['Plane'].location.z = -13.2             # floor: the lower plate now sits on it
scene.render.filepath = sys.argv[2]
bpy.ops.render.render(write_still=True)
