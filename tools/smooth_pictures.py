"""Pictures of Smooth's results: before on the left, after on the right, new surfaces in blue. Used by check_smooth.py."""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from OCP.BRep import BRep_Tool
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.TopAbs import TopAbs_REVERSED
from OCP.TopLoc import TopLoc_Location
from occ_fusion import Body

GREY, BLUE, LINE = np.array([203, 210, 218.]), np.array([108, 192, 250.]), (77, 89, 101)
AZ, EL = math.radians(-35), math.radians(40)
SS = 3


def camera(p):
    """World points -> (right, up, towards the viewer)."""
    c, s = math.cos(AZ), math.sin(AZ)
    x, y, z = p[:, 0] * c - p[:, 1] * s, p[:, 0] * s + p[:, 1] * c, p[:, 2]
    return np.stack([x, z * math.cos(EL) + y * math.sin(EL), z * math.sin(EL) - y * math.cos(EL)], 1)


def kind(f):
    """What tells an old face from a new one: flat, or its kind and radius."""
    t = f.ad.GetType()
    return 'flat' if f.geometry.surfaceType == 0 else (str(t), round(f.ad.Cylinder().Radius(), 4) if f.geometry.surfaceType == 1 else 0)


def faces_of(body, old):
    """[(triangles in camera space, is this face new)]"""
    BRepMesh_IncrementalMesh(body.shape, 0.003, False, 0.15, True)
    out = []
    for f in body.faces:
        loc = TopLoc_Location()
        t = BRep_Tool.Triangulation_s(f.shape, loc)
        nodes = [t.Node(i).Transformed(loc.Transformation()) for i in range(1, t.NbNodes() + 1)]
        pts = np.array([[q.X(), q.Y(), q.Z()] for q in nodes])
        idx = np.array([[t.Triangle(i).Value(k) for k in (1, 2, 3)] for i in range(1, t.NbTriangles() + 1)]) - 1
        if f.shape.Orientation() == TopAbs_REVERSED:
            idx = idx[:, ::-1]
        out.append((camera(pts)[idx], old is not None and kind(f) not in {kind(o) for o in old.faces}))
    return out


def picture(body, w, h, old=None):
    parts = faces_of(body, old)
    every = np.concatenate([t.reshape(-1, 3) for t, _ in parts])
    lo, hi = every.min(0), every.max(0)
    W, H = w * SS, h * SS
    k = min(W * 0.88 / (hi[0] - lo[0]), H * 0.88 / (hi[1] - lo[1]))
    mid = (lo + hi) / 2
    to = lambda p: np.stack([W / 2 + (p[..., 0] - mid[0]) * k, H / 2 - (p[..., 1] - mid[1]) * k, p[..., 2]], -1)
    img = np.zeros((H, W, 4))
    deep = np.full((H, W), -1e9)
    light = np.array([-0.45, 0.62, 0.64])
    light /= np.linalg.norm(light)
    for tris, new in parts:
        base = BLUE if new else GREY
        for tri in tris:
            n = np.cross(tri[1] - tri[0], tri[2] - tri[0])
            if n[2] <= 0:
                continue
            col = np.clip(base * (0.62 + 0.52 * max(0.0, n @ light / np.linalg.norm(n))), 0, 255)
            q = to(tri)
            x0, x1 = max(int(q[:, 0].min()), 0), min(int(q[:, 0].max()) + 2, W)
            y0, y1 = max(int(q[:, 1].min()), 0), min(int(q[:, 1].max()) + 2, H)
            gx, gy = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5)
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = q
            den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) < 1e-9:
                continue
            u = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / den
            v = ((cy - ay) * (gx - cx) + (ax - cx) * (gy - cy)) / den
            z = u * az + v * bz + (1 - u - v) * cz
            hit = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (z > deep[y0:y1, x0:x1])
            deep[y0:y1, x0:x1][hit] = z[hit]
            img[y0:y1, x0:x1][hit] = (*col, 255)
    im = Image.fromarray(img.astype('uint8'), 'RGBA')
    d = ImageDraw.Draw(im)
    for e in body.edges:
        _, a, b = e.getParameterExtents()
        pts = to(camera(np.array([[p.x, p.y, p.z] for p in e.getStrokes(a, b, 0)[1]])))
        for p, q in zip(pts, pts[1:]):
            m = max(2, int(math.hypot(*(q - p)[:2]) / 3))
            run = [p + (q - p) * i / m for i in range(m + 1)]
            for s, t in zip(run, run[1:]):
                x, y, z = (s + t) / 2
                near = deep[max(int(y) - 2, 0):int(y) + 3, max(int(x) - 2, 0):int(x) + 3]
                if near.size and z > near.min() - 0.02 and z > np.median(near[near > -1e8]) - 0.06 if (near > -1e8).any() else True:
                    d.line([tuple(s[:2]), tuple(t[:2])], fill=LINE + (255,), width=SS + 1)
    return im.resize((w, h), Image.LANCZOS)


def draw(results, folder, names=('L bracket', 'Printed post', 'Round boss', 'Thin frame', 'Frame, one side square')):
    os.makedirs(folder, exist_ok=True)
    w, h, top = 420, 300, 44
    rows = [r for r in results if r[0] in names]
    sheet = Image.new('RGB', (2 * w + 40, (h + top) * len(rows) + 20), '#f4f5f7')
    d = ImageDraw.Draw(sheet)
    try:
        bold, small = (ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', s) for s in (18, 14))
    except OSError:
        bold = small = ImageFont.load_default()
    for i, (name, body, before, text) in enumerate(rows):
        y = 14 + i * (h + top)
        d.text((20, y), name, font=bold, fill='#2c3640')
        d.text((20 + w, y + 3), text.replace('<b>', '').replace('</b>', '').replace(' · weight stays the same', '').replace('<br>', '  |  ')[:70], font=small, fill='#1a62a0')
        old = Body('Before', before)
        for x, im in ((20, picture(old, w, h)), (20 + w, picture(body, w, h, old))):
            sheet.paste(im, (x, y + 28), im)
    path = os.path.join(folder, 'smooth-results.png')
    sheet.save(path)
    print(path)
