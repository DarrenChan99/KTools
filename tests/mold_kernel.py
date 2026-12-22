"""The solid operations core.mold.build needs, on manifold3d, so real molds can be built and checked outside Fusion."""
import math

import manifold3d as mf
import numpy as np

SEG = 288


class Kernel(object):
    def cyl(self, r, z0, z1, x=0.0, y=0.0):
        return mf.Manifold.cylinder(z1 - z0, r, r, SEG).translate((x, y, z0))

    def box(self, cx, cy, z0, z1, length, width, angle):
        return mf.Manifold.cube((length, width, z1 - z0), True).rotate((0, 0, angle)).translate((cx, cy, (z0 + z1) / 2))

    def add(self, a, b):
        return a + b

    def cut(self, a, b):
        return a - b

    def common(self, a, b):
        return a ^ b

    def copy(self, a):
        return a

    def at_axis(self, a, z):
        probe = mf.Manifold.cube((0.1, 0.1, 0.1), True).translate((0, 0, z))
        return next(p for p in a.decompose() if (p ^ probe).volume() > 0)


def solid(nodes, tris):
    """Manifold from a triangle list, joining the nodes Fusion and STEP files repeat along edges."""
    v = np.asarray(nodes, float)
    uniq, inv = np.unique(np.round(v, 4), axis=0, return_inverse=True)
    f = inv.ravel()[np.asarray(tris, int)]
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    return mf.Manifold(mf.Mesh(vert_properties=uniq.astype(np.float32), tri_verts=f.astype(np.uint32)))


def triangles(m):
    t = m.to_mesh()
    return [tuple(map(float, p)) for p in t.vert_properties[:, :3]], [tuple(map(int, f)) for f in t.tri_verts]


def to_frame(m, w):
    """The body moved into a measured wheel's own frame."""
    rows = [list(d) + [-sum(d[i] * w.o[i] for i in range(3))] for d in (w.u, w.v, w.w)]
    return m.transform(np.array(rows))


def pull(wheel, mold, way, rate, height, steps=16):
    """Largest overlap (mm3) between the wheel and one mold part while the wheel leaves it."""
    worst = 0.0
    for i in range(1, steps + 1):
        z = way * height * i / steps
        worst = max(worst, (wheel.rotate((0, 0, rate * z)).translate((0, 0, z)) ^ mold).volume())
    return worst
