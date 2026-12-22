"""Small 2D helpers shared by every KTools module (mm, radians).

Curve lists ("segs") use these tuples everywhere:
    ('L', p0, p1)            straight line
    ('A', p0, pm, p1)        circular arc through three points
    ('S', [p...], closed)    fitted spline through points
    ('C', c, r)              full circle
"""
import math

TAU = 2.0 * math.pi


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def norm(x, y):
    l = math.hypot(x, y)
    return (x / l, y / l) if l > 1e-15 else (0.0, 0.0)


def circumcenter(a, b, c):
    d = 2.0 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
    if abs(d) < 1e-14:
        return None
    a2, b2, c2 = a[0] ** 2 + a[1] ** 2, b[0] ** 2 + b[1] ** 2, c[0] ** 2 + c[1] ** 2
    ux = (a2 * (b[1] - c[1]) + b2 * (c[1] - a[1]) + c2 * (a[1] - b[1])) / d
    uy = (a2 * (c[0] - b[0]) + b2 * (a[0] - c[0]) + c2 * (b[0] - a[0])) / d
    return ux, uy


def arc_from_3pts(p0, pm, p1):
    """Return (cx, cy, R, a0, sweep) with sweep > 0 counter-clockwise from a0, or None if straight."""
    c = circumcenter(p0, pm, p1)
    if c is None:
        return None
    R = dist(c, p0)
    if R > 1e7:
        return None
    a0 = math.atan2(p0[1] - c[1], p0[0] - c[0])
    am = math.atan2(pm[1] - c[1], pm[0] - c[0])
    a1 = math.atan2(p1[1] - c[1], p1[0] - c[0])
    if (am - a0) % TAU <= (a1 - a0) % TAU:      # counter-clockwise p0 -> pm -> p1
        return c[0], c[1], R, a0, (a1 - a0) % TAU
    return c[0], c[1], R, a1, (a0 - a1) % TAU   # clockwise: store reversed


def sample_seg(s, step=0.5):
    """Points along one seg, including both ends."""
    k = s[0]
    if k == 'L':
        return [s[1], s[2]]
    if k == 'A':
        arc = arc_from_3pts(s[1], s[2], s[3])
        if arc is None:
            return [s[1], s[3]]
        cx, cy, R, a0, sw = arc
        n = max(2, int(R * sw / step) + 1)
        pts = [(cx + R * math.cos(a0 + sw * i / n), cy + R * math.sin(a0 + sw * i / n)) for i in range(n + 1)]
        if dist(pts[0], s[1]) > dist(pts[-1], s[1]):
            pts.reverse()
        pts[0], pts[-1] = s[1], s[3]
        return pts
    if k == 'S':
        pts = list(s[1])
        if len(s) > 2 and s[2]:
            pts.append(pts[0])
        return pts
    if k == 'C':
        (cx, cy), R = s[1], s[2]
        n = max(12, int(TAU * R / step))
        return [(cx + R * math.cos(TAU * i / n), cy + R * math.sin(TAU * i / n)) for i in range(n + 1)]
    raise ValueError(k)


def segs_to_poly(segs, step=0.5):
    out = []
    for s in segs:
        pts = sample_seg(s, step)
        if out and dist(out[-1], pts[0]) < 1e-9:
            pts = pts[1:]
        out.extend(pts)
    if len(out) > 1 and dist(out[0], out[-1]) < 1e-9:
        out.pop()
    return out


def poly_area(pts):
    a = 0.0
    n = len(pts)
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        a += x0 * y1 - x1 * y0
    return 0.5 * a


def poly_bbox(pts):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def seg_point_dist(a, b, p):
    """Distance from p to segment ab, and the closest point."""
    vx, vy = b[0] - a[0], b[1] - a[1]
    l2 = vx * vx + vy * vy
    if l2 < 1e-18:
        return dist(a, p), a
    t = ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / l2
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    q = (a[0] + vx * t, a[1] + vy * t)
    return dist(p, q), q


def fillet_polygon(verts, radii):
    """Closed polygon with a rounding radius per vertex -> segs (lines and 3-point arcs)."""
    n = len(verts)
    corners = []
    for i in range(n):
        v, r = verts[i], radii[i]
        p, q = verts[i - 1], verts[(i + 1) % n]
        ui = norm(v[0] - p[0], v[1] - p[1])
        uo = norm(q[0] - v[0], q[1] - v[1])
        cosang = -(ui[0] * uo[0] + ui[1] * uo[1])            # cos of the interior wedge angle
        cosang = max(-1.0, min(1.0, cosang))
        th = math.acos(cosang)
        if r <= 1e-9 or th < 1e-6 or abs(th - math.pi) < 1e-6:
            corners.append((v, None, v))
            continue
        t = r / math.tan(th / 2.0)
        a = (v[0] - ui[0] * t, v[1] - ui[1] * t)
        b = (v[0] + uo[0] * t, v[1] + uo[1] * t)
        bx, by = norm(uo[0] - ui[0], uo[1] - ui[1])
        h = r / math.sin(th / 2.0)
        c = (v[0] + bx * h, v[1] + by * h)
        m = (c[0] - bx * r, c[1] - by * r)
        corners.append((a, m, b))
    segs = []
    for i in range(n):
        a, m, b = corners[i]
        if m is not None:
            segs.append(('A', a, m, b))
        nxt = corners[(i + 1) % n][0]
        if dist(b, nxt) > 1e-9:
            segs.append(('L', b, nxt))
    return segs


def transform_segs(segs, fn):
    out = []
    for s in segs:
        if s[0] == 'L':
            out.append(('L', fn(s[1]), fn(s[2])))
        elif s[0] == 'A':
            out.append(('A', fn(s[1]), fn(s[2]), fn(s[3])))
        elif s[0] == 'S':
            out.append(('S', [fn(p) for p in s[1]], s[2] if len(s) > 2 else False))
        else:
            out.append(('C', fn(s[1]), s[2]))
    return out


def turn(deg):
    """Point function for transform_segs: rotate about the origin."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return lambda q: (q[0] * c - q[1] * s, q[0] * s + q[1] * c)


def scan_mask(loops, x0, y0, h, nx, ny):
    """Even-odd fill of polygon loops onto a grid of points. Returns rows of bytearray (1 = inside)."""
    rows = [bytearray(nx) for _ in range(ny)]
    edges = []
    for lp in loops:
        n = len(lp)
        for i in range(n):
            a, b = lp[i], lp[(i + 1) % n]
            if a[1] != b[1]:
                edges.append((a, b) if a[1] < b[1] else (b, a))
    for j in range(ny):
        y = y0 + j * h + 1e-7          # nudge so vertices never sit exactly on a scan line
        xs = []
        for a, b in edges:
            if a[1] <= y < b[1]:
                xs.append(a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]))
        xs.sort()
        row = rows[j]
        for k in range(0, len(xs) - 1, 2):
            i0 = int(math.ceil((xs[k] - x0) / h))
            i1 = int(math.floor((xs[k + 1] - x0) / h))
            if i0 < 0:
                i0 = 0
            if i1 > nx - 1:
                i1 = nx - 1
            if i1 >= i0:
                row[i0:i1 + 1] = b'\1' * (i1 + 1 - i0)
    return rows


def smooth_open(pts, passes=2):
    """Laplacian smoothing of an open polyline with the ends held."""
    pts = list(pts)
    for _ in range(passes):
        new = [pts[0]]
        for i in range(1, len(pts) - 1):
            new.append(((pts[i - 1][0] + 2 * pts[i][0] + pts[i + 1][0]) / 4.0,
                        (pts[i - 1][1] + 2 * pts[i][1] + pts[i + 1][1]) / 4.0))
        new.append(pts[-1])
        pts = new
    return pts


def simplify(pts, tol):
    """Douglas-Peucker on an open polyline."""
    if len(pts) < 3:
        return list(pts)
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i0, i1 = stack.pop()
        a, b = pts[i0], pts[i1]
        worst, wi = 0.0, -1
        for i in range(i0 + 1, i1):
            d, _ = seg_point_dist(a, b, pts[i])
            if d > worst:
                worst, wi = d, i
        if worst > tol:
            keep[wi] = True
            stack.append((i0, wi))
            stack.append((wi, i1))
    return [p for p, k in zip(pts, keep) if k]
