"""Wheel Mold hover picture: a real mold from core.mold with the wheel lifted out. Not used by the add-in.

    python mold_toolclip.py <folder with vector_Wheel.npz, vector_Insert.npz, ...> /full/path/toolclip@2x.png

Each .npz holds v (points, mm) and f (triangles) of one part from core.mold.build. Needs `pip install bpy numpy`.
"""
import os,sys,numpy as np,bpy
from mathutils import Vector
d,out=sys.argv[1:3]
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene
def mat(n,c,rough=.45,metal=0):
    m=bpy.data.materials.new(n); m.use_nodes=True; p=m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value=(*c,1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metal; return m
grey=mat('mold',(.42,.46,.52)); blue=mat('wheel',(.03,.27,.68),.4); white=mat('insert',(.85,.86,.88))
def part(n,m,up=0,turn=0):
    z=np.load('%s/vector_%s.npz'%(d,n)); v=(z['v']+[0,0,5+up])/10; me=bpy.data.meshes.new(n); me.from_pydata(v.tolist(),[],z['f'].tolist())
    me.materials.append(m); o=bpy.data.objects.new(n,me); o.rotation_euler[2]=np.radians(turn); sc.collection.objects.link(o)
    b=o.modifiers.new('w','WELD'); b.merge_threshold=.002
    me.polygons.foreach_set('use_smooth',[True]*len(me.polygons)); me.set_sharp_from_angle(angle=.6)
part('Mold_base',grey); part('Mold_ring',grey)
part('Wheel',blue,27,1.53*27); part('Insert',white,27,1.53*27)
def new(n,data,loc,to=(0,0,0)):
    o=bpy.data.objects.new(n,data); sc.collection.objects.link(o); o.location=loc; o.rotation_euler=(Vector(to)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); return o
bpy.ops.mesh.primitive_plane_add(size=400); fl=bpy.context.object; fl.data.materials.append(mat('floor',(.72,.77,.83),.55))
def light(loc,size,e):
    l=bpy.data.lights.new('l','AREA'); l.size=size; l.energy=e; new('l',l,loc,(0,0,2))
light((-9,-9,13),6,1300); light((11,-7,7),8,300); light((3,12,10),6,800)
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; b=w.node_tree.nodes['Background']; b.inputs[0].default_value=(.75,.83,.93,1); b.inputs[1].default_value=.45
cam=bpy.data.cameras.new('c'); cam.lens=55; sc.camera=new('c',cam,(7.6,-13.7,14.2),(0,0,1.45))
sc.render.engine='CYCLES'; sc.cycles.samples=96; sc.cycles.use_denoising=True; sc.view_settings.view_transform='Standard'
sc.render.resolution_x=600; sc.render.resolution_y=400; sc.render.filepath=out
try:
    q=bpy.context.preferences.addons['cycles'].preferences; q.compute_device_type='METAL'; q.get_devices(); [setattr(x,'use',True) for x in q.devices]; sc.cycles.device='GPU'
except Exception as e: print('cpu',e)
bpy.ops.render.render(write_still=True)
