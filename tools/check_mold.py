"""Run the real Wheel Mold command on a stand-in Fusion whose solids are manifold3d bodies: two-part and peel-off,
with the wheel inside a moved component. Needs `pip install manifold3d numpy`. Lengths in the API are cm."""
import math
import os
import sys
from types import SimpleNamespace as NS

try:
    import manifold3d as mf
    import numpy as np
except ImportError:
    sys.exit('Skipped: needs manifold3d and numpy')

from check_dialogs import COMMANDS, Inputs, common, core

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tests'))
from mold_kernel import triangles

fusion = sys.modules['adsk.fusion']


class Vec(NS):
    def __init__(self, x, y, z):
        super().__init__(x=x, y=y, z=z)


class Matrix(object):
    def __init__(self, a=None):
        self.a = np.eye(4) if a is None else np.array(a, float)

    create = staticmethod(lambda: Matrix())

    def setWithCoordinateSystem(self, o, u, v, w):
        self.a = np.eye(4)
        for i, d in enumerate((u, v, w, o)):
            self.a[:3, i] = d.x, d.y, d.z

    def copy(self):
        return Matrix(self.a)

    def invert(self):
        self.a = np.linalg.inv(self.a)

    def asArray(self):
        return [float(x) for x in self.a.ravel()]


class Bag(list):
    count = property(len)

    def item(self, i):
        return self[i]

    add = list.append


class Body(object):
    """A solid with only the parts of BRepBody the command uses."""
    assemblyContext = nativeObject = None
    revisionId = '1'

    def __init__(self, m, token='new'):
        self.m, self.entityToken, self.name = m, token, ''

    @property
    def meshManager(self):
        def calculate():
            v, f = triangles(self.m)
            return NS(triangleCount=len(f), nodeCoordinatesAsDouble=[c for p in v for c in p], nodeIndices=[i for t in f for i in t])
        return NS(createMeshCalculator=lambda: NS(calculate=calculate))

    @property
    def lumps(self):
        def lump(m):
            probe = lambda p: m ^ mf.Manifold.cube((.01, .01, .01), True).translate((p.x, p.y, p.z))
            one = NS(pointContainment=lambda p: 1 if probe(p).volume() > 0 else 0)
            one.faces = [NS(lump=one, m=m, body=self)]
            return one
        return Bag(lump(m) for m in self.m.decompose())

    @property
    def faces(self):
        """Flat faces only: triangles grouped by plane."""
        v, f = triangles(self.m)
        out = {}
        for t in f:
            a, b, c = (np.array(v[i]) for i in t)
            n = np.cross(b - a, c - a)
            if np.linalg.norm(n) > 1e-9:
                n = n / np.linalg.norm(n)
                out.setdefault(tuple(np.round(n, 3)) + (round(float(n @ a), 3),), (Vec(*n), Vec(*((a + b + c) / 3))))
        return [NS(geometry=NS(surfaceType=1), pointOnFace=p, evaluator=NS(getNormalAtPoint=lambda q, n=n: (True, n))) for n, p in out.values()]


class Solids(object):
    def createCylinderOrCone(self, a, r, b, r2):
        assert b.z > a.z and r > 0
        return Body(mf.Manifold.cylinder(b.z - a.z, r, r2, 288).translate((a.x, a.y, a.z)))

    def createBox(self, b):
        c, u, v, l, w, h = b
        return Body(mf.Manifold.cube((l, w, h), True).rotate((0, 0, math.degrees(math.atan2(u.y, u.x)))).translate((c.x, c.y, c.z)))

    def booleanOperation(self, a, b, kind):
        a.m = {'union': a.m + b.m, 'difference': a.m - b.m, 'intersection': a.m ^ b.m}[kind]
        return True

    def copy(self, b):
        assert isinstance(b, Body), 'Fusion copies bodies, faces and edges, not lumps'
        return Body(b.m)

    def transform(self, b, m):
        b.m = b.m.transform(m.a[:3])
        return True

    def deleteFaces(self, faces, these):
        assert these is False
        faces[0].body.m = faces[0].m
        return True


core.Point3D = core.Vector3D = NS(create=Vec)
core.Matrix3D = Matrix
core.ObjectCollection = NS(create=Bag)
core.OrientedBoundingBox3D = NS(create=lambda *a: a)
core.SurfaceTypes = NS(PlaneSurfaceType=1)
fusion.BRepBody = NS(cast=lambda b: b)
fusion.BooleanTypes = NS(UnionBooleanType='union', DifferenceBooleanType='difference', IntersectionBooleanType='intersection')
fusion.PointContainment = NS(PointInsidePointContainment=1)
fusion.DesignTypes = NS(ParametricDesignType=1)
fusion.FeatureOperations = NS(CutFeatureOperation='cut', JoinFeatureOperation='join')
fusion.FeatureHealthStates = NS(HealthyFeatureHealthState=0)
fusion.TemporaryBRepManager = NS(get=Solids)


def component(log):
    comp = NS(name='', attributes=NS(add=lambda *a: None), bRepBodies=Bag())

    class Base(object):
        def __init__(self):
            self.open, self.bodies = False, Bag()

        def startEdit(self):
            self.open = True

        def finishEdit(self):
            self.open = False

    class Bodies(Bag):
        def add(self, b, base=None):
            assert base.open
            base.bodies.append(b)
            self.append(b)
            return b

    def shell(si):
        t = si.outsideThickness
        log.append(('shell', len(si.items), t))
        body = log.body = comp.bRepBodies[-1]
        body.cavity = body.m
        body.m = body.m.minkowski_sum(mf.Manifold.sphere(t, 8)) - body.m
        return NS(healthState=0)

    def combine(ci):
        log.append((ci.operation, len(ci.tools)))
        for t in ci.tools:
            ci.target.m = ci.target.m - t.m if ci.operation == 'cut' else ci.target.m + t.m
        return NS(healthState=0)
    comp.bRepBodies = Bodies()
    comp.features = NS(baseFeatures=NS(add=Base), shellFeatures=NS(createInput=lambda c, chain: NS(items=c), add=shell),
                       combineFeatures=NS(createInput=lambda b, c: NS(target=b, tools=c), add=combine))
    return comp


class Log(list):
    pass


def run(name, wheel, kind, parts):
    log = Log()
    comps = []

    def new(matrix):
        comps.append(component(log))
        return NS(component=comps[-1])
    common.design = lambda: NS(designType=1, rootComponent=NS(occurrences=NS(addNewComponent=new)))
    at = Matrix(np.array([[0, 0, 1, 3], [1, 0, 0, -4], [0, 1, 0, 5], [0, 0, 0, 1]]))     # the wheel's component is moved
    native = Body(wheel, name)
    proxy = NS(assemblyContext=NS(transform2=at), nativeObject=native)
    cmd = next(c for c in COMMANDS if c.NAME == 'Wheel Mold')
    inputs = Inputs()
    cmd.build(None, inputs)
    inputs['wheel'].selectionCount = 1
    inputs['wheel'].selection = lambda i: NS(entity=proxy)
    cmd.changed(inputs, inputs['wheel'])
    text = inputs['info'].text
    assert kind in text and cmd.valid(inputs), (name, text)
    cmd.execute(inputs, False)
    got = {b.name: b.m for b in comps[0].bRepBodies if b.name}
    assert list(got) == parts, (name, list(got))
    placed = wheel.transform(at.a[:3])
    for n, m in got.items():
        assert m.volume() > 0.1 and (m ^ placed).volume() < 0.002 * placed.volume(), (name, n, 'overlaps the wheel')
    if 'peel' in kind:
        assert [x[0] for x in log] == ['shell', 'join'], log
    print('%-14s %s' % (name, ', '.join('%s %.1f cm3' % (n, m.volume()) for n, m in got.items())))


if __name__ == '__main__':
    cyl = lambda r, z0, z1: mf.Manifold.cylinder(z1 - z0, r, r, 288).translate((0, 0, z0))
    bore = cyl(.7, -1, 4)
    spokes = cyl(1.2, 0, 1.6)
    for i in range(3):
        spokes += mf.Manifold.cube((3, .5, 1.6)).translate((0, -.25, 0)).rotate((0, 0, 120 * i))
    run('three spokes', spokes - bore, 'two-part', ['Insert', 'Mold base', 'Mold ring'])
    run('long hub', cyl(3, .4, 1.2) + cyl(1.2, 0, 1.6) - bore, 'peel-off', ['Insert', 'Peel-off mold'])
    run('grooved tread', cyl(3, 0, 1.6) - (cyl(3.1, .6, 1) - cyl(2.6, .6, 1)) - bore, 'peel-off', ['Insert', 'Peel-off mold'])
    print('Wheel Mold: every kind builds on the stand-in Fusion')
