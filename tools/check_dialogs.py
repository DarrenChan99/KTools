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
    for i in range(8):
        assert os.path.isfile(os.path.join(common.ROOT,'resources','patterns',str(i),'16x16.png')), i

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
        assert tune['span'].isVisible and tune['min_area'].isVisible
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

if __name__=='__main__':
    main()
