"""Just enough of Fusion's solid API on real OpenCascade solids to run Smooth, Lighten and Delighten outside Fusion.

    pip install cadquery-ocp

Lengths are centimetres, as in Fusion. OpenCascade fillets are plain arcs, so a G2 fillet is imitated by reporting its curvature
G2_TIGHT times too high. The real figure for Fusion is not known.
"""
import math
import sys
from types import SimpleNamespace as NS

from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Defeaturing, BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeWire
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepGProp import BRepGProp
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCP.BRepTools import BRepTools
from OCP.GC import GC_MakeArcOfCircle
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Line, GeomAbs_Plane
from OCP.GeomLProp import GeomLProp_SLProps
from OCP.GProp import GProp_GProps
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.ShapeAnalysis import ShapeAnalysis_Surface
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_IN, TopAbs_ON, TopAbs_REVERSED, TopAbs_SOLID, TopAbs_VERTEX, TopAbs_WIRE
from OCP.TopExp import TopExp, TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Dir, gp_Lin, gp_Pnt, gp_Vec
try:
    from OCP.TopTools import TopTools_IndexedMapOfShape
except ImportError:                       # OpenCascade 8
    from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as TopTools_IndexedMapOfShape

_face, _edge = getattr(TopoDS, "Face_s", None) or TopoDS.Face, getattr(TopoDS, "Edge_s", None) or TopoDS.Edge
G2_TIGHT = 1.4


class P(object):
    def __init__(self, x, y, z=0.0):
        self.x, self.y, self.z = x, y, z

    def copy(self):
        return P(self.x, self.y, self.z)

    def dotProduct(self, o):
        return self.x * o.x + self.y * o.y + self.z * o.z

    def crossProduct(self, o):
        return P(self.y * o.z - self.z * o.y, self.z * o.x - self.x * o.z, self.x * o.y - self.y * o.x)

    def transformBy(self, m):
        self.x, self.y, self.z = self.x + m.t[0], self.y + m.t[1], self.z + m.t[2]


class Move(object):
    def __init__(self, *t):
        self.t = t

    def invert(self):
        self.t = tuple(-x for x in self.t)


class Bag(list):
    count = property(len)

    def item(self, i):
        return self[i]

    def add(self, x):
        self.append(x)


def _p(q):
    return P(q.X(), q.Y(), q.Z())


class Face(object):
    def __init__(self, body, i, shape):
        self.body, self.tempId, self.shape = body, i, _face(shape)
        self.nativeObject = None
        self.ad = BRepAdaptor_Surface(self.shape)
        self.evaluator = self
        self.g2 = False

    def __eq__(self, o):
        return isinstance(o, Face) and self.shape.IsSame(o.shape)

    __hash__ = None

    @property
    def geometry(self):
        t = self.ad.GetType()
        if t in (GeomAbs_Cylinder, GeomAbs_Cone):
            g = self.ad.Cylinder() if t == GeomAbs_Cylinder else self.ad.Cone()
            d = g.Axis().Direction()
            return NS(surfaceType=1 if t == GeomAbs_Cylinder else 2, origin=_p(g.Location()), axis=P(d.X(), d.Y(), d.Z()))
        return NS(surfaceType=0 if t == GeomAbs_Plane else 9)

    @property
    def entityToken(self):
        p, n = self.pointOnFace, self.getNormalAtPoint(self.pointOnFace)[1]
        return 'face|%s|%r|%r|%r|%r' % (self.body.name, n.x, n.y, n.z, p.dotProduct(n))

    @property
    def loops(self):
        outer, out = BRepTools.OuterWire_s(self.shape), []
        x = TopExp_Explorer(self.shape, TopAbs_WIRE)
        while x.More():
            out.append(NS(isOuter=x.Current().IsSame(outer), edges=self._edges(x.Current())))
            x.Next()
        return out

    def getParameterAtPoint(self, p):
        return True, p                           # the point itself stands in for its (u, v)

    def isParameterOnFace(self, p):
        return BRepClass_FaceClassifier(self.shape, gp_Pnt(p.x, p.y, p.z), 1e-6).State() in (TopAbs_IN, TopAbs_ON)

    @property
    def edges(self):
        return self._edges(self.shape)

    def _edges(self, shape):
        m = TopTools_IndexedMapOfShape()
        TopExp.MapShapes_s(shape, TopAbs_EDGE, m)
        real = self.body.real = self.body.real or {e.tempId: e for e in self.body.edges}
        return [real[k] for k in (self.body.em.FindIndex(m.FindKey(i)) for i in range(1, m.Extent() + 1)) if k in real]

    @property
    def area(self):
        g = GProp_GProps()
        BRepGProp.SurfaceProperties_s(self.shape, g)
        return g.Mass()

    @property
    def pointOnFace(self):
        a = self.ad
        return _p(a.Value((a.FirstUParameter() + a.LastUParameter()) / 2, (a.FirstVParameter() + a.LastVParameter()) / 2))

    def parametricRange(self):
        a = self.ad
        return NS(minPoint=P(a.FirstUParameter(), a.FirstVParameter()), maxPoint=P(a.LastUParameter(), a.LastVParameter()))

    def getNormalAtPoint(self, p):
        s = BRep_Tool.Surface_s(self.shape)
        uv = ShapeAnalysis_Surface(s).ValueOfUV(gp_Pnt(p.x, p.y, p.z), 1e-6)
        n = GeomLProp_SLProps(s, uv.X(), uv.Y(), 1, 1e-9).Normal()
        k = -1 if self.shape.Orientation() == TopAbs_REVERSED else 1
        return True, P(n.X() * k, n.Y() * k, n.Z() * k)

    def getCurvature(self, q):
        k = G2_TIGHT if self.g2 else 1.0
        if self.ad.GetType() == GeomAbs_Cylinder:           # SLProps gives 0 for some of these
            return True, None, k / self.ad.Cylinder().Radius(), 0.0
        s = GeomLProp_SLProps(BRep_Tool.Surface_s(self.shape), q.x, q.y, 2, 1e-9)
        return True, None, s.MaxCurvature() * k, s.MinCurvature() * k


class Edge(object):
    def __init__(self, body, i, shape):
        self.body, self.tempId, self.shape, self.version = body, i, _edge(shape), body.version
        self.nativeObject = None
        self.ad = BRepAdaptor_Curve(self.shape)
        self.evaluator = self
        self.entityToken = '%s:%d' % (body.name, i)

    def __eq__(self, o):
        return isinstance(o, Edge) and self.shape.IsSame(o.shape)

    __hash__ = None
    isValid = property(lambda s: s.version == s.body.version)

    @property
    def faces(self):
        return self.body.around[self.tempId]

    @property
    def geometry(self):
        t = self.ad.GetType()
        if t == GeomAbs_Circle:
            c = self.ad.Circle()
            a, b = self.ad.FirstParameter(), self.ad.LastParameter()
            return NS(objectType='circle' if b - a > 2 * math.pi - 1e-6 else 'arc', center=_p(c.Location()), radius=c.Radius(), startAngle=a, endAngle=b)
        return NS(objectType='line' if t == GeomAbs_Line else 'curve')

    def getParameterExtents(self):
        return True, self.ad.FirstParameter(), self.ad.LastParameter()

    def getPointAtParameter(self, t):
        return True, _p(self.ad.Value(t))

    def getStrokes(self, a, b, tol):
        n = 32
        if self.ad.GetType() == GeomAbs_Circle:              # as coarse as Fusion may be for this tolerance
            n = max(2, math.ceil((b - a) / (2 * math.acos(1 - min(tol, self.ad.Circle().Radius()) / self.ad.Circle().Radius())))) if tol else 32
        return True, [_p(self.ad.Value(a + (b - a) * k / n)) for k in range(n + 1)]

    def _vertex(self, first):
        v = TopExp.FirstVertex_s(self.shape) if first else TopExp.LastVertex_s(self.shape)
        return NS(faces=self.body.corners[self.body.vm.FindIndex(v)])

    startVertex = property(lambda s: s._vertex(True))
    endVertex = property(lambda s: s._vertex(False))


class Body(object):
    isVisible, nativeObject, assemblyContext = True, None, None

    def __init__(self, name, shape, material='Aluminum 6061', rho=2.7, at=None):
        """at: place it as an occurrence moved by (x, y, z) cm."""
        self.name, self.material, self.rho, self.version = name, NS(name=material), rho, 0
        self.parentComponent = Component(self)
        self.refuse = lambda edge, r: False
        self.occ = NS(isReferencedComponent=False, transform2=Move(*at)) if at else None
        self._set(shape)

    def _set(self, shape):
        self.shape = shape
        self.version += 1
        fm, em, vm = (TopTools_IndexedMapOfShape() for _ in range(3))
        TopExp.MapShapes_s(shape, TopAbs_FACE, fm)
        TopExp.MapShapes_s(shape, TopAbs_EDGE, em)
        TopExp.MapShapes_s(shape, TopAbs_VERTEX, vm)
        self.fm, self.em, self.vm = fm, em, vm
        self.rays = IntCurvesFace_ShapeIntersector()
        self.rays.Load(shape, 1e-7)
        self.real = None
        self.faces = [Face(self, i, fm.FindKey(i)) for i in range(1, fm.Extent() + 1)]
        self.around, self.corners = {i: [] for i in range(1, em.Extent() + 1)}, {i: [] for i in range(1, vm.Extent() + 1)}
        for f in self.faces:                     # (OpenCascade's own edge-to-face lookup takes 5 ms a call from Python)
            for kind, all_, near in ((TopAbs_EDGE, em, self.around), (TopAbs_VERTEX, vm, self.corners)):
                own = TopTools_IndexedMapOfShape()
                TopExp.MapShapes_s(f.shape, kind, own)
                for i in range(1, own.Extent() + 1):
                    near[all_.FindIndex(own.FindKey(i))].append(f)
        # OpenCascade closes round faces with a seam; Fusion has none
        self.edges = [e for e in (Edge(self, i, em.FindKey(i)) for i in range(1, em.Extent() + 1)
                                  if not BRep_Tool.Degenerated_s(_edge(em.FindKey(i))))
                      if len(self.around[e.tempId]) == 2]      # a seam has one face

    def edge_like(self, s):
        return Edge(self, self.em.FindIndex(s), s)

    def face_like(self, s):
        return self.faces[self.fm.FindIndex(s) - 1]

    @property
    def volume(self):
        g = GProp_GProps()
        BRepGProp.VolumeProperties_s(self.shape, g)
        return g.Mass()

    @property
    def physicalProperties(self):
        return NS(mass=self.volume * self.rho / 1000.0, volume=self.volume)

    @property
    def boundingBox(self):
        pts = [q for e in self.edges for q in e.getStrokes(e.ad.FirstParameter(), e.ad.LastParameter(), 0)[1]]
        t = self.occ.transform2.t if self.occ else (0, 0, 0)
        lim = lambda f: P(*(f(getattr(q, k) for q in pts) + t[i] for i, k in enumerate('xyz')))
        return NS(minPoint=lim(min), maxPoint=lim(max))

    def pointContainment(self, p):
        return 0 if BRepClass3d_SolidClassifier(self.shape, gp_Pnt(p.x, p.y, p.z), 1e-7).State() == TopAbs_IN else 2


class Placed(object):
    """A body seen through its occurrence, in the space of the whole design."""

    def __init__(self, body):
        self.nativeObject, self.assemblyContext, self.name, self.isVisible = body, body.occ, body.name, True
        self.boundingBox = body.boundingBox

    def pointContainment(self, p):
        q = p.copy()
        m = Move(*self.assemblyContext.transform2.t)
        m.invert()
        q.transformBy(m)
        return self.nativeObject.pointContainment(q)


class Component(object):
    def __init__(self, body):
        self.body = body
        self.features = NS(filletFeatures=Fillets(body), deleteFaceFeatures=Deletes(body), extrudeFeatures=Cuts(body))
        self.sketches = NS(addWithoutEdges=lambda face: Sketch(face))

    def findBRepUsingRay(self, p, d, kind, tol, visible, pts):
        hit = self.body.rays
        hit.Perform(gp_Lin(gp_Pnt(p.x, p.y, p.z), gp_Dir(d.x, d.y, d.z)), 0.0, 1e4)
        out = Bag()
        for i in range(1, hit.NbPnt() + 1):
            out.add(self.body.face_like(hit.Face(i)))
            pts.add(_p(hit.Pnt(i)))
        return out


class Sketch(object):
    """An empty sketch on a flat face. common.draw_loops is replaced by draw() below."""
    skew = 0.0                                   # cm: imitate Fusion putting the sketch off the face

    def __init__(self, face):
        self.o, n = face.pointOnFace, face.getNormalAtPoint(face.pointOnFace)[1]
        self.xDirection = P(0, n.z, -n.y) if abs(n.x) < .7 else P(-n.z, 0, n.x)
        self.yDirection = n.crossProduct(self.xDirection)
        self.n, self.loops, self.profiles = n, [], Bag()

    def draw(self, loops):
        self.loops = list(loops)
        self.profiles[:] = [NS(sketch=self, profileLoops=NS(count=1)) for _ in self.loops]

    def modelToSketchSpace(self, p):
        q = P(p.x - self.o.x, p.y - self.o.y, p.z - self.o.z)
        return P(q.dotProduct(self.xDirection), q.dotProduct(self.yDirection), q.dotProduct(self.n) + self.skew)

    def sketchToModelSpace(self, q):
        u, v = self.xDirection, self.yDirection
        return P(*(getattr(self.o, k) + getattr(u, k) * q.x + getattr(v, k) * q.y for k in 'xyz'))

    def solid(self, segs, depth):
        """One pocket outline (mm) pushed into the part by depth (cm)."""
        at = lambda p: (lambda q: gp_Pnt(q.x, q.y, q.z))(self.sketchToModelSpace(P(p[0] / 10, p[1] / 10)))
        w = BRepBuilderAPI_MakeWire()
        for s in segs:
            if s[0] == 'L':
                w.Add(BRepBuilderAPI_MakeEdge(at(s[1]), at(s[2])).Edge())
            elif s[0] == 'A':
                w.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(at(s[1]), at(s[2]), at(s[3])).Value()).Edge())
            else:
                for a, b in zip(s[1], s[1][1:]):
                    w.Add(BRepBuilderAPI_MakeEdge(at(a), at(b)).Edge())
        return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(w.Wire()).Face(), gp_Vec(*(-getattr(self.n, k) * depth for k in 'xyz'))).Shape()


class Cuts(object):
    def __init__(self, body):
        self.body, self.depths = body, []

    def createInput(self, profiles, op):
        inp = NS(sketch=profiles[0].sketch, participantBodies=[])
        inp.setOneSideExtent = lambda depth, way: vars(inp).update(depth=depth, way=way)
        return inp

    def add(self, inp):
        assert inp.way == 'negative', 'a sketch on a face cuts against its normal'
        self.depths.append(inp.depth)
        self.body._set(cut(self.body.shape, *[inp.sketch.solid(s, inp.depth) for s in inp.sketch.loops]))
        return NS(name='', healthState=0, errorOrWarningMessage='')


class Deletes(object):
    def __init__(self, body):
        self.body, self.made, self.refuse = body, 0, lambda faces: False

    def add(self, faces):
        assert all(f.body is self.body and self.body.fm.Contains(f.shape) for f in faces), 'a stale face was used'
        if self.refuse(faces):
            raise RuntimeError('3 : the body cannot be healed')
        mk = BRepAlgoAPI_Defeaturing()
        mk.SetShape(self.body.shape)
        for f in faces:
            mk.AddFaceToRemove(f.shape)
        mk.Build()
        if not mk.IsDone() or not BRepCheck_Analyzer(mk.Shape()).IsValid():
            raise RuntimeError('3 : the body cannot be healed')
        self.body._set(_clean(mk.Shape()))
        self.made += 1
        return NS(name='', healthState=0, errorOrWarningMessage='')


class Fillets(object):
    def __init__(self, body):
        self.body, self.made, self.tried = body, [], 0

    def createInput(self):
        sets = []

        def add(edges, r, chain):
            assert chain is False and all(e.isValid for e in edges), 'a stale edge was used'
            sets.append(NS(edges=list(edges), r=r, continuity=1))
            return sets[-1]
        return NS(isRollingBallCorner=False, sets=sets, edgeSetInputs=NS(addConstantRadiusEdgeSet=add))

    def add(self, inp):
        b, was = self.body, self.body.shape
        self.tried += 1
        mk = BRepFilletAPI_MakeFillet(was)
        for s in inp.sets:
            for e in s.edges:
                if b.refuse(e, s.r / 0.1):
                    raise RuntimeError('3 : The fillet could not be created at the requested size.')
                mk.Add(s.r, e.shape)
        mk.Build()
        if not mk.IsDone() or not BRepCheck_Analyzer(mk.Shape()).IsValid():
            raise RuntimeError('3 : The fillet could not be created at the requested size.')
        new = [(s, list(mk.Generated(e.shape))) for s in inp.sets for e in s.edges]
        b._set(mk.Shape())
        faces = []
        for s, shapes in new:
            for f in shapes:
                if b.fm.Contains(f):
                    faces.append(b.face_like(f))
                    faces[-1].g2 = s.continuity == 2
        feature = NS(faces=faces, healthState=0, errorOrWarningMessage='', name='', sets=inp.sets)

        def undo():
            b._set(was)
            self.made.remove(feature)
        feature.deleteMe = undo
        self.made.append(feature)
        return feature


def install(bodies):
    """Point an already loaded adsk stand-in at these bodies. Returns the design."""
    core, fusion = sys.modules['adsk.core'], sys.modules['adsk.fusion']
    core.Line3D, core.Circle3D, core.Arc3D = (NS(classType=lambda k=k: k) for k in ('line', 'circle', 'arc'))
    core.Point3D = NS(create=P)
    core.Vector3D = NS(create=P)
    core.Point2D = NS(create=P)
    core.ObjectCollection = NS(create=Bag)
    core.SurfaceTypes = NS(PlaneSurfaceType=0, CylinderSurfaceType=1, ConeSurfaceType=2)
    fusion.PointContainment = NS(PointInsidePointContainment=0)
    fusion.BRepEntityTypes = NS(BRepFaceEntityType=1)
    fusion.BRepFace = NS(cast=lambda f: f if isinstance(f, Face) else None)
    fusion.Sketch = NS(cast=lambda s: s if isinstance(s, Sketch) else None)
    fusion.BRepBody = NS(cast=lambda b: b if isinstance(b, Body) else None)
    fusion.FeatureOperations = NS(CutFeatureOperation='cut')
    fusion.ExtentDirections = NS(PositiveExtentDirection='positive', NegativeExtentDirection='negative')
    fusion.DistanceExtentDefinition = NS(create=lambda v: v)
    core.ValueInput = NS(createByReal=lambda v: v, createByString=lambda v: v)
    fusion.BRepEdge = NS(cast=lambda e: e if isinstance(e, Edge) else None)
    fusion.SurfaceContinuityTypes = NS(TangentSurfaceContinuityType=1, CurvatureSurfaceContinuityType=2)
    fusion.FeatureHealthStates = NS(HealthyFeatureHealthState=0)
    by = {b.name: b for b in bodies}

    def find(token):
        if token.startswith('face|'):            # the largest face still on that plane, as Fusion finds a face after other steps
            name, *q = token.split('|')[1:]
            b, h, n = by[name], float(q[3]), P(*map(float, q[:3]))
            on = [f for f in b.faces if f.geometry.surfaceType == 0 and abs(f.pointOnFace.dotProduct(n) - h) < 1e-6 and f.getNormalAtPoint(f.pointOnFace)[1].dotProduct(n) > .999]
            return sorted(on, key=lambda f: -f.area)[:1]
        name, i = token.rsplit(':', 1)
        return [next(e for e in by[name].edges if e.tempId == int(i))]
    return NS(findEntityByToken=find, rootComponent=NS(bRepBodies=[b for b in bodies if not b.occ],
                                                      allOccurrences=[NS(bRepBodies=[Placed(b)]) for b in bodies if b.occ]))


# ---- simple solids, in millimetres

def prism(points, z0, z1):
    mk = BRepBuilderAPI_MakePolygon()
    for x, y in points:
        mk.Add(gp_Pnt(x / 10.0, y / 10.0, z0 / 10.0))
    mk.Close()
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(mk.Wire()).Face(), gp_Vec(0, 0, (z1 - z0) / 10.0)).Shape()


def box(x0, y0, z0, x1, y1, z1):
    return prism([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1)


def rod(x, y, r, z0, z1):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x / 10.0, y / 10.0, z0 / 10.0), gp_Dir(0, 0, 1)), r / 10.0, (z1 - z0) / 10.0).Shape()


def _clean(shape):
    u = ShapeUpgrade_UnifySameDomain(shape, True, True, True)
    u.Build()
    x = TopExp_Explorer(u.Shape(), TopAbs_SOLID)
    return x.Current()


def cut(a, *tools):
    for t in tools:
        a = BRepAlgoAPI_Cut(a, t).Shape()
    return _clean(a)


def fuse(a, *more):
    for t in more:
        a = BRepAlgoAPI_Fuse(a, t).Shape()
    return _clean(a)
