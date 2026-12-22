"""Step 2: renders the meshes with KTools' own colors. Needs `pip install bpy numpy`.

    python scene.py mesh /full/path/clip.png 1200 800 128
    python scene.py mesh /full/path/wide.png 1720 1160 128 wide
"""
import os,sys,json,math,numpy as np,bpy
from mathutils import Vector
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','..'))
from core.parts import COLORS
d,out,W,H,S=sys.argv[1],sys.argv[2],*map(int,sys.argv[3:6]); wide='wide' in sys.argv
bpy.ops.wm.read_factory_settings(use_empty=True); sc=bpy.context.scene; mats={}
lin=lambda c:(c/255/12.92 if c<=10 else ((c/255+.055)/1.055)**2.4)
def mat(n):
    if n not in mats:
        r,g,b,rough,metal=COLORS[n]; m=bpy.data.materials.new(n); m.use_nodes=True; p=m.node_tree.nodes['Principled BSDF']
        k=.62 if n=='aluminum' else 1
        p.inputs['Base Color'].default_value=(lin(r)*k,lin(g)*k,lin(b)*k*1.06,1); p.inputs['Roughness'].default_value=max(rough,.42); p.inputs['Metallic'].default_value=.35 if metal else 0
        mats[n]=m
    return mats[n]
def part(name,R,at):
    z=np.load(d+'/'+name+'.npz'); info=json.loads(str(z['info'])); R=np.array(R,float); print(name,'det',np.linalg.det(R))
    for i,(nm,col) in enumerate(info):
        v=(z['v%d'%i]@R.T+np.array(at))/20; me=bpy.data.meshes.new(nm); me.from_pydata(v.tolist(),[],z['f%d'%i].tolist()); me.validate()
        me.polygons.foreach_set('use_smooth',[True]*len(me.polygons)); me.materials.append(mat(col or 'aluminum'))
        sc.collection.objects.link(bpy.data.objects.new(nm,me))
z=np.load(d+'/motor.npz'); v=z['v19']; r=np.hypot(v[:,0]+37.2,v[:,2]+11.1); face=float(v[r>12][:,1].max()); print('motor face',face)
c=np.load(d+'/channel.npz')['v0']; print('web z', np.histogram(c[:,2],8))
# channel on its side, web toward the camera; motor face against the web
part('channel',[[0,1,0],[0,0,-1],[-1,0,0]],(-72,0,24))
part('motor',[[1,0,0],[0,1,0],[0,0,1]],(37.2-24,-2.5-face,24+11.1))
h=np.load(d+'/hub.npz')['v0'].mean(0)
part('hub',[[1,0,0],[0,1,0],[0,0,1]],(56+17,-62-.6,-4.1-0))
a=math.radians(28); part('beam',[[math.cos(a),-math.sin(a),0],[math.sin(a),math.cos(a),0],[0,0,1]],(112,-48,4))
def new(n,data,loc,to=(0,0,0)):
    o=bpy.data.objects.new(n,data); sc.collection.objects.link(o); o.location=loc; o.rotation_euler=(Vector(to)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); return o
bpy.ops.mesh.primitive_plane_add(size=400); fl=bpy.context.object; m=bpy.data.materials.new('floor'); m.use_nodes=True
p=m.node_tree.nodes['Principled BSDF']; p.inputs['Base Color'].default_value=(.72,.77,.83,1); p.inputs['Roughness'].default_value=.55; fl.data.materials.append(m)
def light(loc,size,e,to=(0,0,1)):
    l=bpy.data.lights.new('l','AREA'); l.size=size; l.energy=e; new('l',l,loc,to)
light((-9,-9,13),7,1500); light((11,-7,7),8,420); light((3,12,10),6,900)
w=bpy.data.worlds.new('w'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.75,.83,.93,1); w.node_tree.nodes['Background'].inputs[1].default_value=.55
cam=bpy.data.cameras.new('c'); cam.lens=55; sc.camera=new('c',cam,(9.2,-15.5,9.6),(.25,-1.75,1.82) if not wide else (.35,-1.75,1.35))
if wide: cam.lens=58
sc.render.engine='CYCLES'; sc.cycles.samples=S; sc.cycles.use_denoising=True; sc.view_settings.view_transform='Standard'
sc.render.resolution_x=W; sc.render.resolution_y=H; sc.render.filepath=out
try:
    q=bpy.context.preferences.addons['cycles'].preferences; q.compute_device_type='METAL'; q.get_devices(); [setattr(x,'use',True) for x in q.devices]; sc.cycles.device='GPU'
except Exception as e: print('cpu',e)
bpy.ops.render.render(write_still=True)
