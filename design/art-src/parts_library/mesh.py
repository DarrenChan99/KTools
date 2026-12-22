"""Step 1 of the Parts Library pictures: a goBILDA STEP file to coloured meshes, one per piece. Not used by the add-in.

    python mesh.py 5203-2402-0019.step mesh/motor.npz "5203 Series Yellow Jacket Planetary Gear Motor"

Needs `pip install cadquery-ocp numpy`. Also make channel (1120-0005-0144), hub (1309-0016-0008) and beam (1106-0007-0056).
Then scene.py renders clip.png and wide.png, and compose.cjs adds the search bar and the real panel.
"""
import os,sys,json,numpy as np
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.XCAFDoc import XCAFDoc_DocumentTool
from OCP.TDF import TDF_Label
try: from OCP.collections import Sequence_TDF_Label as TDF_LabelSequence
except ImportError: from OCP.OCP.collections import Sequence_TDF_Label as TDF_LabelSequence
from OCP.TDataStd import TDataStd_Name
from OCP.TopLoc import TopLoc_Location
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_FACE,TopAbs_REVERSED
from OCP.TopoDS import TopoDS
from OCP.BRep import BRep_Tool
from OCP.BRepMesh import BRepMesh_IncrementalMesh
src,out,product=sys.argv[1:4]
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','..'))
from core.parts import paint
doc=TDocStd_Document(TCollection_ExtendedString('d')); r=STEPCAFControl_Reader(); r.SetNameMode(True); r.ReadFile(src); r.Transfer(doc)
st=XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
def name(l):
    a=TDataStd_Name()
    return a.Get().ToExtString() if l.FindAttribute(TDataStd_Name.GetID_s(),a) else ''
data={};info=[]
def leaf(shape,nm):
    BRepMesh_IncrementalMesh(shape,0.04,False,0.15,True)
    V=[];F=[];n=0;ex=TopExp_Explorer(shape,TopAbs_FACE)
    while ex.More():
        f=TopoDS.Face(ex.Current()); L=TopLoc_Location(); t=BRep_Tool.Triangulation_s(f,L)
        if t:
            tr=L.Transformation()
            for i in range(1,t.NbNodes()+1):
                p=t.Node(i).Transformed(tr); V.append((p.X(),p.Y(),p.Z()))
            for i in range(1,t.NbTriangles()+1):
                a,b,c=t.Triangle(i).Get(); F.append((n+a-1,n+c-1,n+b-1) if f.Orientation()==TopAbs_REVERSED else (n+a-1,n+b-1,n+c-1))
            n+=t.NbNodes()
        ex.Next()
    if not V: return
    V=np.array(V,'f4');k=len(info);data['v%d'%k]=V;data['f%d'%k]=np.array(F,'i4')
    info.append([nm,paint(nm,product)]); print(k,repr(nm),paint(nm,product),V.min(0).round(1),V.max(0).round(1),len(F))
def walk(l,loc,nm):
    if st.IsReference_s(l):
        q=TDF_Label(); st.GetReferredShape_s(l,q); walk(q,loc.Multiplied(st.GetLocation_s(l)),name(q) or name(l)); return
    if st.IsAssembly_s(l):
        s=TDF_LabelSequence(); st.GetComponents_s(l,s)
        for i in range(1,s.Length()+1): walk(s.Value(i),loc,nm)
        return
    leaf(st.GetShape_s(l).Moved(loc),name(l) or nm)
s=TDF_LabelSequence(); st.GetFreeShapes(s)
for i in range(1,s.Length()+1): walk(s.Value(i),TopLoc_Location(),name(s.Value(i)))
data['info']=np.array(json.dumps(info)); np.savez(out,**data)
