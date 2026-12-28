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
core.HTMLEventHandler=core.UserInterfaceGeneralEventHandler=object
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
    def __setattr__(self,k,v):
        assert k!='name', 'Fusion inputs cannot be renamed after they are made'
        super().__setattr__(k,v)
    @property
    def formattedText(self): return self.text
    @formattedText.setter
    def formattedText(self,v): self.text=v
    @property
    def selectedItem(self):
        return next((x for x in self.listItems if x.isSelected),None)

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
    """Every dialog ends with Auto preview (off only where a preview is slow), the Update preview button, then the info line."""
    assert list(inputs)[-3:]==['preview','update','info'], (name,list(inputs)[-3:])
    assert inputs['preview'].value is (name not in ('Pulley','Herringbone Gear','Wheel Mold')) and inputs['update'].value is False, name


ICONS={'Pulley':('bore_type','mount'),'Belt':('config',),'Herringbone Gear':('bore_type',),'Smart Hole':('fit','process'),
       'Standoff':('part',),'Bolt Pattern':('kind','fit','process'),'Lighten':('action','level','output'),'Smooth':('made','level')}

def art(name,inputs):
    """Lists with pictures have one for every item, and the Update preview button has its glyph."""
    for k in ICONS.get(name,()):
        for x in find(inputs,k).listItems:
            assert x.icon and all(os.path.isfile(os.path.join(x.icon,f)) for f in ('16x16.png','16x16@2x.png','32x32.png','32x32@2x.png')), (name,k,x.name)
    assert os.path.isfile(os.path.join(common.ROOT,'resources','options','footer','update-preview','16x16.png'))

def tool_clips():
    """Every released command has its hover picture at 1x and 2x."""
    for c in COMMANDS:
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
    assert len(comps)==1 and comps[0].partNumber=='1501-0006-0320' and comps[0].name=='Standoff 32 mm' and [round(o.at[0].x,3) for o in occs]==[2,6]
    assert all(abs(o.at[0].z)<1e-9 and o.at[3].z==1 and round(o.at[1].x,3)==.6 for o in occs)      # on the plate, square to it
    assert [(j[0],j[1]) for j in joints]==[(occs[0],A),(occs[0],B),(occs[1],A)], joints
    # a second run reuses the component; loose plates in the top level ground the parts instead
    joints.clear()
    comps[0].name='1501-0006-0320'        # as an older KTools named it
    scene((None,None))
    assert comps[0].name=='Standoff 32 mm'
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

def starts_over_an_older_copy():
    """An older KTools that is still loaded keeps its buttons; starting replaces them instead of failing like 1.4.4 did."""
    from KTools import KTools as addin
    class Registry(dict):
        def itemById(self,k): return self.get(k)
        def put(self,k,**kw):
            assert k not in self, 'InternalValidationError : res'      # Fusion refuses a second control with the same id
            self[k]=NS(id=k,deleteMe=lambda:self.pop(k),**kw)
            return self[k]
        def addButtonDefinition(self,k,*a): return self.put(k,commandCreated=NS(add=lambda h:opens.__setitem__(k,type(h).__name__)),owner=owner)
        def addCommand(self,d): return self.put(d.id,definition=d)
        def addSeparator(self,k): return self.put(k)
        def addDropDown(self,n,icon,k): return self.put(k,controls=Registry())
        def add(self,k,*a): return self.put(k,controls=Registry())
    opens={}
    defs,panels,sketch=Registry(),Registry(),NS(controls=Registry())
    boxes=[]
    tab=NS(toolbarPanels=panels)
    ui=NS(commandDefinitions=defs,messageBox=boxes.append,allToolbarPanels=NS(itemById=lambda k:sketch),
          workspaces=NS(itemById=lambda k:NS(toolbarTabs=NS(itemById=lambda k:tab))))
    keep,keep_app=common.ui,getattr(core,'Application',None)
    common.ui=lambda:ui
    core.Application=NS(get=lambda:NS(userInterface=ui))
    owner='old'
    addin.run(None)
    for c in COMMANDS: c._defined=False      # the new copy is a separate load: it knows nothing of the old one
    owner='new'
    addin.run(None)
    assert not boxes, boxes
    shown=panels['KToolsPanel'].controls
    assert [k for k in shown if k!='KToolsSep']==[c.ID for c in COMMANDS if c.RELEASED]
    assert all(c.definition.owner=='new' for k,c in shown.items() if k!='KToolsSep')
    assert all(os.path.isfile(c.definition.toolClipFilename) for k,c in shown.items() if k!='KToolsSep')   # hover pictures
    assert opens['KToolsParts']=='_Open' and opens['KToolsBelt']=='_Created'       # the panel, not an empty dialog
    loaded=dict(sys.modules)
    addin.stop(None)
    left=[n for n in sys.modules if n.startswith(('KTools.commands','KTools.core'))]
    sys.modules.update(loaded)               # the checks below go on with the same copy
    assert not left, left                    # Run after an update must read the new files
    assert not boxes and not defs and not panels and not sketch.controls
    common.ui,core.Application=keep,keep_app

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

def parts_library(lib):
    """Panel message -> download -> import, against a stand-in design (cm)."""
    import json,threading
    from KTools.core import parts
    core.Vector3D=NS(create=Vec)
    class M:
        def __init__(self): self.translation=Vec(0,0,0)
        create=staticmethod(lambda:M())
        def asArray(self): return (self.translation.x,self.translation.y,self.translation.z)
    core.Matrix3D=M
    log=[]
    class Occ:
        def __init__(self,comp): self.component,self.m,self.moves,self.stuck=comp,M(),[],False
        def _initial(self,m):
            if self.stuck: raise RuntimeError('3 : Cannot be edited before rolling back')
            self.moves.append('initial'); self.m=m
        timelineObject=property(lambda s:NS(rollTo=lambda before:(s.moves.append('roll'),setattr(s,'stuck',False),setattr(timeline,'markerPosition',0))))
        transform2=property(lambda s:s.m,lambda s,m:(s.moves.append('drag'),setattr(s,'m',m)))
        initialTransform=property(lambda s:s.m,_initial)
        @property
        def boundingBox(self):
            t=self.m.translation
            return NS(minPoint=Vec(t.x,t.y-.4,t.z-.4),maxPoint=Vec(t.x+7.2,t.y+.4,t.z+.4))
    piece=lambda n:NS(component=NS(id=n,name=n,bRepBodies=[NS(appearance=None)]))
    def beam():
        a={}
        return NS(name='',bRepBodies=[NS(appearance=None)],allOccurrences=[piece(n) for n in inside],boundingBox=NS(minPoint=Vec(0,-.4,-.4),maxPoint=Vec(7.2,.4,.4)),sketches=[],attributes=NS(itemByName=lambda g,k:a.get(k),add=lambda g,k,v:a.__setitem__(k,NS(value=v))))
    timeline=NS(markerPosition=3,timelineGroups=NS(add=lambda a,b:groups.append(NS(span=(a,b))) or groups[-1]))
    class Occs(list):
        count=property(len)
        def item(self,i): return self[i]
        def addExistingComponent(self,c,m): log.append('copy'); self.append(Occ(c)); self[-1].m=m; timeline.markerPosition+=1; return self[-1]
    occs,comps,groups,sent,queue,picked=Occs([NS()]),[],[],[],[],[]
    root=NS(occurrences=occs,bRepBodies=NS(count=0),boundingBox=NS(minPoint=Vec(0,0,0),maxPoint=Vec(14.4,4.8,.25)))
    steps,stuck,inside,looks=[1],[False],[],{}
    core.AppearanceSurfaceTypes=NS(MetallicAppearanceSurface=1,OpaqueAppearanceSurface=0)
    core.Color=NS(create=lambda *c:c)
    colors=NS(itemByName=looks.get,add=lambda n,k:looks.setdefault(n,NS(name=n,metal=k)))
    def imported(options,target):
        assert options.isViewFit is False
        log.append('import'); comps.append(beam()); occs.append(Occ(comps[-1])); occs[-1].stuck=stuck[0]; timeline.markerPosition+=steps[0]
        return True
    panel=NS(sendInfoToHTML=lambda a,d:sent.append((a,json.loads(d))))
    app=NS(fireCustomEvent=lambda i,d:queue.append(d),activeViewport=NS(refresh=lambda:None),
           importManager=NS(createSTEPImportOptions=lambda p:NS(path=p),importToTarget2=imported))
    keep=common.design,common.app,common.ui,parts.fetch,threading.Thread,parts.has_colors
    parts.has_colors=lambda p:'2004' in p
    common.design=lambda:NS(rootComponent=root,allComponents=comps,timeline=timeline,appearances=colors)
    common.app=lambda:app
    common.ui=lambda:NS(palettes=NS(itemById=lambda k:panel),activeSelections=NS(clear=picked.clear,add=picked.append))
    parts.fetch=lambda v,s,u:'/tmp/%s.step'%s
    threading.Thread=lambda target,args,daemon:NS(start=lambda:target(*args))
    def ask(sku,name='Square Beam 9 Hole',full='1106 Series Square Beam (9 Hole)'):
        lib.message('add',dict(v='g',s=sku,n=full,u='',t=name))
        assert not log or log[-1]!='import' or queue, 'the import must wait for the custom event'
        lib.fired(json.loads(queue.pop()))
    try:
        # beside the design, one timeline step, selected, no position to capture
        ask('1106-0009-0072')
        occ=occs[-1]
        assert log==['import'] and picked==[occ] and occ.moves==['initial'], (log,occ.moves)
        assert abs(occ.boundingBox.minPoint.x-16.4)<1e-9 and not groups and occ.component.partNumber=='1106-0009-0072'
        assert parts.load_mine()['used']=={'1106-0009-0072':1} and sent[-1][1]['text']=='Added Square Beam 9 Hole, 72 x 8 x 8 mm.'
        assert occ.component.name=='Square Beam 9 Hole' and occ.component.bRepBodies[0].appearance.name=='KTools aluminum'
        # again: a copy of the same component, not another import
        ask('1106-0009-0072')
        assert log==['import','copy'] and occs[-1].component is occ.component and not occs[-1].moves
        assert abs(occs[-1].m.translation.x-16.4)<1e-9
        # an import that makes several steps becomes one collapsed group
        # (a Fusion that wants the timeline rolled back first gets that, and its marker back)
        steps[0]=3; stuck[0]=True; inside[:]=['5000-0002-0001 motor shield','5103 Gearbox Barrel']; at=timeline.markerPosition
        ask('5203-2402-0019','Yellow Jacket Motor 312 RPM','5203 Series Yellow Jacket Planetary Gear Motor (312 RPM)')
        assert occs[-1].moves==['roll','initial'] and timeline.markerPosition==at+3, occs[-1].moves
        assert [o.component.bRepBodies[0].appearance.name for o in occs[-1].component.allOccurrences]==['KTools yellow','KTools black']
        steps[0]=1; stuck[0]=False; inside.clear()
        assert [g.span for g in groups]==[(5,7)] and groups[0].isCollapsed and groups[0].name=='Yellow Jacket Motor 312 RPM'
        # a file with its own colors keeps them, and so does everything while Color parts is off
        ask('2004-0025-0002'); assert occs[-1].component.bRepBodies[0].appearance is None
        lib.message('color',dict(on=False)); ask('1106-0002-0016'); assert occs[-1].component.bRepBodies[0].appearance is None
        lib.message('color',dict(on=True)); ask('1106-0002-0016'); assert occs[-1].component.bRepBodies[0].appearance.name=='KTools aluminum'
        # a failed download says so and the next part still works
        def refuse(*a): raise parts.PartsError('goBILDA has no STEP file for X-1.')
        good,parts.fetch=parts.fetch,refuse
        ask('X-1-2'); assert sent[-1][1]==dict(text='goBILDA has no STEP file for X-1.',error=True,busy=False)
        parts.fetch=good; n=len(occs); ask('1106-0009-0072'); assert len(occs)==n+1
    finally:
        common.design,common.app,common.ui,parts.fetch,threading.Thread,parts.has_colors=keep
    print('Parts Library -> import, copy, name, color, group, failed download ok')

def main():
    import tempfile
    os.environ['KTOOLS_USER_DIR']=tempfile.mkdtemp()
    by={c.NAME:c for c in COMMANDS}
    tool_clips()
    for name in ('Pulley','Belt','Herringbone Gear','Smooth','Smart Hole','Standoff','Wheel Mold','Bolt Pattern','Centre Distance'):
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
            assert find(inputs,'skin').isVisible and find(inputs,'wall').isVisible and find(inputs,'insert_body').isVisible is False
            for x in inputs['type'].listItems:
                x.isSelected=x.name.startswith('Peel')
            for x in inputs['insert'].listItems:
                x.isSelected=x.name=='None'
            cmd.changed(inputs,inputs['type'])
            assert find(inputs,'skin').isVisible and not find(inputs,'wall').isVisible and not find(inputs,'g_screws').isVisible
            assert not find(inputs,'g_insert').isVisible
        if name=='Smooth':
            assert inputs['info'].text=='Click the parts to smooth.' and not cmd.valid(inputs)
            assert find(inputs,'cutter').isVisible and not inputs['bed'].isVisible
            inputs['parts'].selectionCount=2
            common.dd_select(inputs['made'],'3D print'); cmd.changed(inputs,inputs['made'])
            assert cmd.valid(inputs) and inputs['bed'].isVisible and not find(inputs,'cutter').isVisible and abs(find(inputs,'outside_r').value-.1)<1e-9
            find(inputs,'largest').value=0; cmd.changed(inputs,find(inputs,'largest'))
            assert not cmd.valid(inputs) and 'at least 0.5 mm' in inputs['info'].text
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
    # Fill pockets shows only its own two picks; going back brings everything else back
    seen=lambda:[k for k in inputs if getattr(inputs[k],'isVisible',True)]
    adding=seen()
    common.dd_select(inputs['action'],'Delighten'); cmd.changed(inputs,inputs['action'])
    assert seen()==['action','part','keep','fill','preview','update','info'] and not cmd.valid(inputs), seen()
    assert inputs['info'].text=='Click a plate with pockets.'
    common.dd_select(inputs['action'],'Lighten'); cmd.changed(inputs,inputs['action'])
    assert seen()==adding and 'keep' not in adding, (seen(),adding)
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
    starts_over_an_older_copy()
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
    inputs=Inputs(); by['CNC Plate'].build(None,inputs)
    assert inputs['info'].text=='Pick at least one plate.' and not by['CNC Plate'].valid(inputs) and list(inputs)[-1]=='info'
    parts_library(by['Parts Library'])
    belt_on_turned_pulleys(by['Belt'])

if __name__=='__main__':
    main()
