"""Offline command smoke test with simulated inputs. Run in a fresh Python process."""
import os
import sys
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ktools_pkg  # noqa: E402,F401  (import KTools = this checkout)
core = NS(CommandCreatedEventHandler=object, CommandEventHandler=object,
          InputChangedEventHandler=object, ValidateInputsEventHandler=object,
          ValueInput=NS(createByReal=float, createByString=lambda s:__import__('math').radians(float(s.split()[0])) if s.strip().endswith('deg') else float(s.split()[0])),
          GroupCommandInput=NS(cast=lambda x:x if hasattr(x,'children') else None),
          CustomEventHandler=object,DropDownStyles=NS(TextListDropDownStyle=1,LabeledIconDropDownStyle=0), Line3D=NS(classType=lambda:'line'),
          Circle3D=NS(classType=lambda:'circle'), Point3D=NS(create=lambda x,y,z:NS(x=x,y=y,z=z)), Command=NS(cast=lambda x:x))
sys.modules['adsk']=NS(core=core, fusion=NS())
sys.modules['adsk.core']=core
sys.modules['adsk.fusion']=sys.modules['adsk'].fusion
from KTools.KTools import COMMANDS
from KTools.commands import common
from KTools.core.lighten import MODES as STYLES

class Items(list):
    def add(self,name,selected,icon):
        self.append(NS(name=name,isSelected=selected,icon=icon))

class Input(NS):
    @property
    def formattedText(self): return self.text
    @formattedText.setter
    def formattedText(self,v): self.text=v
    @property
    def selectedItem(self):
        return next(x for x in self.listItems if x.isSelected)

class Inputs(dict):
    itemById=dict.get
    def item(self,i): return list(self.values())[i]
    @property
    def count(self): return len(self)
    def __getattr__(self,method):
        assert method.startswith('add')
        def add(name,title,*args):
            obj=Input(id=name,selectionCount=0,listItems=Items(),addSelectionFilter=lambda *a:None,
                      setSelectionLimits=lambda *a:None,value=args[-1] if args else None)
            if method=='addGroupCommandInput':
                obj.children=Inputs()
            self[name]=obj
            return obj
        return add

def find(inputs,k):
    if k in inputs: return inputs[k]
    for v in inputs.values():
        if hasattr(v,'children') and k in v.children: return v.children[k]

class Lines:
    def __init__(self): self.count=0
    def addByTwoPoints(self,a,b):
        self.count+=1
        point=lambda q:q if hasattr(q,'geometry') else NS(geometry=q)
        return NS(startSketchPoint=point(a),endSketchPoint=point(b))
    def addByThreePoints(self,a,m,b): return self.addByTwoPoints(a,b)

def segment(a,b):
    return NS(geometry=NS(objectType='line'),evaluator=NS(getParameterExtents=lambda:(True,0,1),
              getPointAtParameter=lambda i:(True,core.Point3D.create(*(a,b)[i],0))))

def footer(name,inputs):
    """Every dialog ends with Auto preview (off), the Update preview button, then the info line."""
    assert list(inputs)[-3:]==['preview','update','info'], (name,list(inputs)[-3:])
    assert inputs['preview'].value is False and inputs['update'].value is False, name


ICONS={'Pulley':('bore_type','mount'),'Belt':('config',),'Herringbone Gear':('bore_type',),'Smart Hole':('fit','process'),
       'Standoff':('part',),'Bolt Pattern':('kind','fit','process'),'Lighten':('level','output')}

def art(name,inputs):
    """Lists with pictures have one for every item, and the Update preview button has its glyph."""
    for k in ICONS.get(name,()):
        for x in find(inputs,k).listItems:
            assert x.icon and all(os.path.isfile(os.path.join(x.icon,f)) for f in ('16x16.png','16x16@2x.png','32x32.png','32x32@2x.png')), (name,k,x.name)
    assert os.path.isfile(os.path.join(common.ROOT,'resources','options','footer','update-preview','16x16.png'))

def tool_clips():
    """Every released command has its hover picture at 1x and 2x."""
    for c in COMMANDS:
        if c.NAME=='Wheel Mold':
            continue
        for f in ('toolclip.png','toolclip@2x.png'):
            assert os.path.isfile(os.path.join(common.ROOT,'resources',c.ICON,f)), (c.NAME,f)
    for i in range(len(STYLES)+1):
        assert os.path.isfile(os.path.join(common.ROOT,'resources','patterns',str(i),'16x16.png')), i

class Vec(NS):
    def __init__(self,x,y,z): super().__init__(x=x,y=y,z=z)
    def dotProduct(self,o): return self.x*o.x+self.y*o.y+self.z*o.z
    def crossProduct(self,o): return Vec(self.y*o.z-self.z*o.y,self.z*o.x-self.x*o.z,self.x*o.y-self.y*o.x)
    @property
    def length(self): return self.dotProduct(self)**.5
    def normalize(self):
        n=self.length; self.x/=n; self.y/=n; self.z/=n

class Bag(list):
    count=property(len)
    def item(self,i): return self[i]
    def add(self,x):
        self.append(x)
        return x

class Matrix:
    @staticmethod
    def create(): return Matrix()
    def setWithCoordinateSystem(self,*axes): self.axes=axes
    @property
    def translation(self): return self.axes[0]
    def getAsCoordinateSystem(self): return self.axes

def standoff_build(cmd):
    """Two plates 32 mm apart (cm in the API), two holes picked: real parts, one component, jointed."""
    fusion=sys.modules['adsk.fusion']
    core.Vector3D=NS(create=Vec); core.Matrix3D=Matrix; core.ObjectCollection=NS(create=Bag)
    core.OrientedBoundingBox3D=NS(create=lambda *a:a)
    core.Plane=core.Line3D=NS(cast=lambda g:g)
    fusion.BRepFace=NS(cast=lambda f:f)
    fusion.BRepEntityTypes=NS(BRepFaceEntityType=1)
    fusion.BooleanTypes=NS(UnionBooleanType=0,DifferenceBooleanType=1)
    fusion.DesignTypes=NS(ParametricDesignType=1)
    solids=[]
    tb=NS(createCylinderOrCone=lambda *a:solids.append(a) or NS(),createBox=lambda b:solids.append(b) or NS(),booleanOperation=lambda *a:True)
    fusion.TemporaryBRepManager=NS(get=lambda:tb)
    class Attr(dict):
        def itemByName(self,g,n): return self.get(n)
        def add(self,g,n,v): self[n]=NS(value=v)
    def component():
        return NS(attributes=Attr(),bRepBodies=NS(add=lambda b,base=None:b),
                  features=NS(baseFeatures=NS(add=lambda:NS(startEdit=lambda:None,finishEdit=lambda:None))))
    comps,occs,joints=[],[],[]
    class Occs:
        def addNewComponent(self,m):
            comps.append(component())
            return self.addExistingComponent(comps[-1],m)
        def addExistingComponent(self,c,m):
            occs.append(NS(component=c,at=m.axes))
            return occs[-1]
    def plates(contexts):
        return [NS(isValid=True,entityToken=str(i),parentComponent=component(),assemblyContext=o) for i,o in enumerate(contexts)]
    def scene(contexts):
        a,b=plates(contexts)
        cast=[]
        def ray(start,d,kind,tol,visible,pts):
            cast.append(1)
            faces=Bag()
            for z,body in ((-.3175,a),(0,a),(3.2,b),(3.5175,b)):
                pts.add(NS(x=start.x,y=start.y,z=z)); faces.add(NS(body=body))
            return faces
        root=NS(findBRepUsingRay=ray,occurrences=Occs(),asBuiltJoints=NS(createInput=lambda *x:x,add=joints.append))
        common.design=lambda:NS(rootComponent=root,designType=1,allComponents=list(comps))
        corner=NS(length=5,geometry=1,startVertex=NS(geometry=NS(x=0,y=0,z=0)),endVertex=NS(geometry=NS(x=3,y=4,z=0)))
        edges=[NS(geometry=NS(center=NS(x=x,y=2,z=0),normal=NS(x=0,y=0,z=1),radius=.225),body=a,
                  faces=[NS(geometry=1,edges=[corner])]) for x in (2,6)]
        inputs=Inputs()
        cmd.build(None,inputs)
        inputs['holes'].selectionCount=2
        inputs['holes'].selection=lambda i:NS(entity=edges[i])
        cmd.changed(inputs,inputs['holes'])
        assert '2 × 1501-0006-0320 (32 mm)' in inputs['info'].text, inputs['info'].text
        seen=len(cast)
        inputs['joint'].value=False
        cmd.changed(inputs,inputs['joint'])
        assert len(cast)==seen, 'a setting that does not move the holes measured them again'
        inputs['joint'].value=True
        cmd.execute(inputs,False)
        assert len(cast)==2*seen, 'OK must measure afresh'
        return inputs
    keep=common.design
    A,B=NS(fullPathName='A:1'),NS(fullPathName='B:1')
    scene((A,B))
    assert len(comps)==1 and comps[0].partNumber=='1501-0006-0320' and [round(o.at[0].x,3) for o in occs]==[2,6]
    assert all(abs(o.at[0].z)<1e-9 and o.at[3].z==1 and round(o.at[1].x,3)==.6 for o in occs)      # on the plate, square to it
    assert [(j[0],j[1]) for j in joints]==[(occs[0],A),(occs[0],B),(occs[1],A)], joints
    # a second run reuses the component; loose plates in the top level ground the parts instead
    joints.clear()
    scene((None,None))
    assert len(comps)==1 and len(occs)==4 and not joints and occs[2].isGrounded and occs[3].isGrounded
    common.design=keep

def one_timeline_group():
    """OK folds everything a command made into one named group; one step, or no timeline, is left alone."""
    class Command(common.Command):
        NAME='Lighten'
        def execute(self,inputs,preview):
            timeline.markerPosition+=self.steps
            for n in self.parts:
                common.new_component(n)
    groups=[]
    def add(a,b):
        groups.append(NS(span=(a,b),name='Group1',isCollapsed=False))
        return groups[-1]
    timeline=NS(markerPosition=4,timelineGroups=NS(add=add))
    sketches=[NS(isLightBulbOn=True)]
    made=NS(occurrences=NS(addNewComponent=lambda m:NS(component=NS(name='',sketches=sketches))))
    core.Matrix3D=Matrix
    keep=common.design
    common.design=lambda:NS(timeline=timeline,rootComponent=made,activeOccurrence=None)
    args=NS(command=NS(commandInputs=None),executeFailed=False)
    def ok(steps,*parts):
        cmd=Command(); cmd.steps,cmd.parts=steps,parts
        common._Execute(cmd).notify(args)
        assert not args.executeFailed
    ok(5,'Belt 90T')
    assert [(g.span,g.name,g.isCollapsed) for g in groups]==[((4,8),'Belt 90T',True)] and not sketches[0].isLightBulbOn
    ok(1)
    assert len(groups)==1
    ok(2)
    assert groups[-1].span==(10,11) and groups[-1].name=='Lighten'
    ok(6,'Gear 24T','Gear 48T')
    assert groups[-1].name=='Gear 24T + Gear 48T'
    common.design=lambda:NS(rootComponent=made,activeOccurrence=None)      # direct modelling: no timeline
    ok(3,'Pulley')
    # new parts go into the active component, but never into a linked file
    inside=NS()
    for linked,want in ((False,inside),(True,made)):
        common.design=lambda:NS(rootComponent=made,activeOccurrence=NS(isReferencedComponent=linked,component=inside,transform2='T'))
        assert common.active_parent()[0] is want
    common.design=keep

def splines_share_points():
    """Tooth flanks run through their neighbours' end points, so nothing is merged; if Fusion refuses, they are merged as before."""
    from KTools.core import gear
    core.ObjectCollection=NS(create=Bag)
    merged=[]
    class P:                          # not NS: two points in one place are still two points
        def __init__(self,geometry): self.geometry=geometry
        def merge(self,o): merged.append(o)
    def pt(q): return q if isinstance(q,P) else P(geometry=q)
    for refuse in (False,True):
        merged.clear()
        def spline(pts):
            if refuse and any(isinstance(q,P) for q in pts): raise RuntimeError
            return NS(startSketchPoint=pt(pts[0]),endSketchPoint=pt(pts[-1]))
        curve=lambda *q:NS(startSketchPoint=pt(q[0]),endSketchPoint=pt(q[-1]))
        sk=NS(sketchCurves=NS(sketchFittedSplines=NS(add=spline),sketchLines=NS(addByTwoPoints=curve),sketchArcs=NS(addByThreePoints=curve)))
        common.draw_loops(sk,[gear.outline(gear.params(1.0,12))])
        assert bool(merged)==refuse, len(merged)

def belt_on_turned_pulleys(cmd):
    """Picked pulleys: the belt follows pulley 1's rotation and the info line says how far to turn pulley 2."""
    import json,math
    def pulley(x,turn):
        c,s=math.cos(turn),math.sin(turn)
        m=Matrix(); m.setWithCoordinateSystem(Vec(x,0,0),Vec(c,s,0),Vec(-s,c,0),Vec(0,0,1))
        meta=NS(value=json.dumps(dict(profile='HTD 5mm',teeth=16)))
        return NS(transform2=m,component=NS(attributes=NS(itemByName=lambda g,n:meta)))
    core.Vector3D=NS(create=Vec)
    fusion=sys.modules['adsk.fusion']
    fusion.SketchLine=NS(cast=lambda e:None); fusion.Occurrence=NS(cast=lambda e:e)
    for turns,want in (((0,0),None),((.1,.1),None),((0,.1),'Turn pulley 2 by 5.7° clockwise'),((.1,0),'Turn pulley 2 by 5.7° anticlockwise')):
        occ=[pulley(0,turns[0]),pulley(22,turns[1])]           # 220 mm: a whole number of teeth between them
        inputs=Inputs()
        cmd.build(None,inputs)
        inputs['pick'].selectionCount=2
        inputs['pick'].selection=lambda i:NS(entity=occ[i])
        cmd.changed(inputs,None)
        text=inputs['info'].text
        assert '104 T' in text and (want in text if want else 'Turn pulley' not in text), (turns,text)

def main():
    import tempfile
    os.environ['KTOOLS_USER_DIR']=tempfile.mkdtemp()
    by={c.NAME:c for c in COMMANDS}
    tool_clips()
    for name in ('Pulley','Belt','Herringbone Gear','Smart Hole','Standoff','Wheel Mold','Bolt Pattern','Centre Distance'):
        cmd=by[name]
        inputs=Inputs()
        cmd.build(None,inputs)
        footer(name,inputs)
        art(name,inputs)
        if name=='Belt':
            assert cmd._solve(inputs)[1]==220
        if name=='Pulley':
            assert cmd._read(inputs)['teeth']==22
        if name=='Herringbone Gear':
            assert cmd.valid(inputs)
            find(inputs,'mate').value=True
            cmd.changed(inputs,None)
            assert 'Centre distance' in inputs['info'].text, inputs['info'].text
        if name=='Bolt Pattern':
            for preset in [x.name for x in inputs['preset'].listItems]:
                for x in inputs['preset'].listItems:
                    x.isSelected=x.name==preset
                cmd.changed(inputs,inputs['preset'])
                assert 'Check this' not in inputs['info'].text, (preset,inputs['info'].text)
                pic=inputs['pic']
                assert pic.isVisible==(preset!='608 bearing seat'), preset
                if pic.isVisible:
                    assert pic.imageFile.endswith(os.sep+common.slug(preset)+'.png') and os.path.isfile(pic.imageFile), preset
        if name=='Standoff':
            assert inputs['info'].text=='Pick the hole edges on one plate.', inputs['info'].text
            assert not cmd.valid(inputs) and len(inputs['part'].listItems)==2
        if name=='Wheel Mold':
            assert inputs['info'].text=='Pick the wheel body.', inputs['info'].text
            assert not cmd.valid(inputs)
            assert find(inputs,'skin').isVisible is False and find(inputs,'wall').isVisible and find(inputs,'insert_body').isVisible is False
            for x in inputs['type'].listItems:
                x.isSelected=x.name.startswith('Peel')
            for x in inputs['insert'].listItems:
                x.isSelected=x.name=='None'
            cmd.changed(inputs,inputs['type'])
            assert find(inputs,'skin').isVisible and not find(inputs,'wall').isVisible and not find(inputs,'g_screws').isVisible
            assert not find(inputs,'g_insert').isVisible
        if name=='Smart Hole':
            for fit in [x.name for x in inputs['fit'].listItems]:
                for x in inputs['fit'].listItems:
                    x.isSelected=x.name==fit
                for proc in ('3D print','CNC'):
                    for x in inputs['process'].listItems:
                        x.isSelected=x.name==proc
                    cmd.changed(inputs,inputs['fit'])
                    print('   ',fit,proc,'->',inputs['info'].text)
            # change the insert hole to 5.5 mm: the dialog says it will be saved
            for x in inputs['fit'].listItems:
                x.isSelected=x.name=='Heat-set insert'
            for x in inputs['process'].listItems:
                x.isSelected=x.name=='3D print'
            cmd.changed(inputs,inputs['fit'])
            find(inputs,'dia').value=0.55
            cmd.changed(inputs,find(inputs,'dia'))
            assert 'saved on OK' in inputs['info'].text and '5.50' in inputs['info'].text, inputs['info'].text
            assert cmd._spec(inputs)['dia']==5.5
        # typing waits for a pause, picks preview at once
        calls=[]
        cmd.queue=NS(schedule=lambda:calls.append('wait'),cancel=lambda:calls.append('now'),pending=False)
        cmd.wants_preview=lambda i:True
        cmd.after_change(inputs,NS(id='x',objectType='adsk::core::ValueCommandInput'))
        cmd.after_change(inputs,NS(id='x',objectType='adsk::core::IntegerSpinnerCommandInput'))
        cmd.after_change(inputs,NS(id='x',objectType='adsk::core::DropDownCommandInput'))
        cmd.after_change(inputs,NS(id='update',objectType='adsk::core::BoolValueCommandInput'))
        assert calls==['wait','wait','now','now'], calls
        del cmd.wants_preview
        cmd.queue=None
        if name=='Centre Distance':
            for kind in [x.name for x in inputs['kind'].listItems]:
                for x in inputs['kind'].listItems:
                    x.isSelected=x.name==kind
                if kind=='#25 chain':
                    inputs['length'].value=60
                cmd.changed(inputs,inputs['kind'])
                print('   ',kind,'->',inputs['info'].text)
                assert 'Check this' not in inputs['info'].text
        print(name,'->',inputs['info'].text)
    cmd=by['Lighten']
    inputs=Inputs()
    cmd.build(None,inputs)
    footer('Lighten',inputs)
    art('Lighten',inputs)
    corners=[(0,0),(18,0),(18,5.6),(9.7,11.6),(0,11.6)]
    loops=[NS(isOuter=True,edges=[segment(a,b) for a,b in zip(corners,corners[1:]+corners[:1])])]
    for x,y,r in [(4.5,5.9,1.5),(9.9,8.8,0.9),(15.5,2.9,1.2)]:
        g=NS(objectType='circle',center=core.Point3D.create(x,y,0),radius=r)
        loops.append(NS(isOuter=False,edges=[NS(geometry=g,evaluator=NS(getParameterExtents=lambda:(True,0,1)))]))
    face=NS(loops=loops,pointOnFace=NS(x=0,y=0,z=0),
            evaluator=NS(getNormalAtPoint=lambda p:(True,NS(x=0,y=0,z=1))))
    lines=Lines()
    sketch=NS(modelToSketchSpace=lambda p:p,sketchCurves=NS(sketchLines=lines,sketchArcs=lines))
    body=NS(parentComponent=NS(sketches=NS(addWithoutEdges=lambda face:sketch)))
    cmd._target=lambda inputs:(body,face)
    inputs['part'].selectionCount=1
    from KTools.commands import lighten_cmd
    lighten_cmd._thickness=lambda b,f:3.175
    body.material=NS(name='Aluminum')
    def select(coords):
        loops[0].edges=[segment(a,b) for a,b in zip(coords,coords[1:]+coords[:1])]
        cmd.changed(inputs,inputs['part'])
        return [it.name for it in inputs['mode'].listItems]
    modes=select([(0,0),(16,0),(16,4),(6,4),(6,12),(0,12)])
    assert modes[0]=='Voronoi' and 'Truss' not in modes
    assert select(corners)[0]=='Bearing anchors'
    for mode in STYLES:
        for key,choice in [('mode',mode),('output','Sketch only')]:
            for x in inputs[key].listItems:
                x.isSelected=x.name==choice
        cmd.changed(inputs,inputs['mode'])
        tune=inputs['g_tune'].children
        assert tune['span'].isVisible
        assert cmd.valid(inputs)
        lines.count=0
        width=tune['web'].value
        tune['web'].value=width*.9
        assert not cmd.valid(inputs)
        tune['web'].value=width
        cmd.execute(inputs,True)
        assert lines.count>0 and sketch.isComputeDeferred is False
        print(mode,lines.count,inputs['info'].text)
    # a preview never cuts: the stand-in sketch has no profiles and the part no features
    for x in inputs['output'].listItems:
        x.isSelected=x.name=='Sketch + through cut'
    cmd.changed(inputs,inputs['output'])
    cmd.execute(inputs,True)
    assert 'OK cuts' in inputs['info'].text, inputs['info'].text
    # Fusion can drop the dialog's picks once the sketch is made (seen in 1.4.0: "Select a flat part" on OK),
    # so every pick must be read and checked before the model changes
    def drop_picks(f):
        inputs['part'].selectionCount=0
        return sketch
    body.parentComponent.sketches.addWithoutEdges=drop_picks
    cmd.execute(inputs,True)
    inputs['part'].selectionCount=1

    one_timeline_group()
    splines_share_points()
    # the same settings are solved once (OK after a preview); any change solves again
    from KTools.core import lighten
    body.parentComponent.sketches.addWithoutEdges=lambda face:sketch
    solve,runs=lighten.run,[]
    lighten.run=lambda *a:runs.append(1) or solve(*a)
    cmd.execute(inputs,True)
    before=inputs['info'].text
    cmd.execute(inputs,True)
    assert not runs and inputs['info'].text==before
    inputs['g_tune'].children['web'].value*=1.1
    cmd.execute(inputs,True)
    assert len(runs)==1
    lighten.run=solve

    standoff_build(by['Standoff'])
    belt_on_turned_pulleys(by['Belt'])

if __name__=='__main__':
    main()
