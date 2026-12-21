"""Pocketing engine shared by every Lighten pattern.

Everything that must stay solid is described as "thick curves": a line or arc with a half width.
Hole rings, the border and every web are thick curves. A pocket is whatever is left over,
rounded with the corner radius r (a morphological opening), so no inside corner is ever
tighter than the cutter. The outlines come out as true lines and arcs lying exactly on the
thick curves, with fillet arcs between them. Free-form webs come out as splines.
"""
import math
from .geom import TAU, dist, norm, scan_mask, sample_seg, segs_to_poly, poly_area, smooth_open, simplify


class Prim(object):
    __slots__ = ('kind', 'ax', 'ay', 'bx', 'by', 'cx', 'cy', 'R', 'a0', 'sweep', 'w', 'free', 'bbox', 'idx')


def seg(ax, ay, bx, by, w, free=False):
    p = Prim()
    p.kind = 0
    p.ax, p.ay, p.bx, p.by, p.w, p.free = float(ax), float(ay), float(bx), float(by), float(w), free
    p.bbox = (min(ax, bx), min(ay, by), max(ax, bx), max(ay, by))
    p.idx = -1
    return p


def disc(cx, cy, R):
    return seg(cx, cy, cx, cy, R)


def arc(cx, cy, R, a0, sweep, w, free=False):
    p = Prim()
    p.kind = 1
    p.cx, p.cy, p.R, p.a0, p.sweep, p.w, p.free = float(cx), float(cy), float(R), a0, min(sweep, TAU), float(w), free
    p.ax, p.ay = cx + R * math.cos(a0), cy + R * math.sin(a0)
    p.bx, p.by = cx + R * math.cos(a0 + sweep), cy + R * math.sin(a0 + sweep)
    p.bbox = (cx - R, cy - R, cx + R, cy + R)
    p.idx = -1
    return p


def prim_eval(P, x, y):
    """Signed distance to the thick curve's surface (negative inside) and which face is nearest."""
    if P.kind == 0:
        vx = P.bx - P.ax
        vy = P.by - P.ay
        l2 = vx * vx + vy * vy
        px = x - P.ax
        py = y - P.ay
        if l2 < 1e-18:
            return math.hypot(px, py) - P.w, 'A'
        t = (px * vx + py * vy) / l2
        if t <= 0.0:
            return math.hypot(px, py) - P.w, 'A'
        if t >= 1.0:
            return math.hypot(x - P.bx, y - P.by) - P.w, 'B'
        cr = vx * py - vy * px
        return abs(cr) / math.sqrt(l2) - P.w, ('+' if cr >= 0 else '-')
    dx = x - P.cx
    dy = y - P.cy
    rho = math.hypot(dx, dy)
    if P.sweep >= TAU - 1e-9 or (math.atan2(dy, dx) - P.a0) % TAU <= P.sweep:
        return abs(rho - P.R) - P.w, ('o' if rho >= P.R else 'i')
    da = math.hypot(x - P.ax, y - P.ay)
    db = math.hypot(x - P.bx, y - P.by)
    return (da - P.w, 'A') if da <= db else (db - P.w, 'B')


def feature(P, code):
    """The exact face as ('L', x0, y0, nx, ny) or ('C', cx, cy, R, sign). d = distance outside the face."""
    if code == 'A':
        return ('C', P.ax, P.ay, P.w, 1.0)
    if code == 'B':
        return ('C', P.bx, P.by, P.w, 1.0)
    if P.kind == 0:
        vx, vy = norm(P.bx - P.ax, P.by - P.ay)
        nx, ny = (-vy, vx) if code == '+' else (vy, -vx)
        return ('L', P.ax + nx * P.w, P.ay + ny * P.w, nx, ny)
    if code == 'o':
        return ('C', P.cx, P.cy, P.R + P.w, 1.0)
    return ('C', P.cx, P.cy, P.R - P.w, -1.0)


def f_d(f, x, y):
    if f[0] == 'L':
        return (x - f[1]) * f[3] + (y - f[2]) * f[4]
    return f[4] * (math.hypot(x - f[1], y - f[2]) - f[3])


def f_grad(f, x, y):
    if f[0] == 'L':
        return f[3], f[4]
    gx, gy = norm(x - f[1], y - f[2])
    return f[4] * gx, f[4] * gy


def f_proj(f, x, y):
    if f[0] == 'L':
        d = (x - f[1]) * f[3] + (y - f[2]) * f[4]
        return (x - d * f[3], y - d * f[4])
    gx, gy = norm(x - f[1], y - f[2])
    return (f[1] + f[3] * gx, f[2] + f[3] * gy)


class KeepField(object):
    def __init__(self, loops, bbox, r, h, min_width=1.5, depth=0):
        """loops: polygons of the part outline and its cut-outs (even-odd). r: corner radius. h: grid step.
        min_width: pockets must be at least 2r + min_width wide somewhere, or they are skipped."""
        self.r, self.h = r, h
        self.loops, self.min_width, self.depth = loops, min_width, depth
        pad = 3 * h
        self.x0, self.y0 = bbox[0] - pad, bbox[1] - pad
        self.nx = int((bbox[2] - bbox[0] + 2 * pad) / h) + 2
        self.ny = int((bbox[3] - bbox[1] + 2 * pad) / h) + 2
        self.dcap = r + max(3.0 * h, min_width / 2.0 + 1.5 * h)
        self.inside = scan_mask(loops, self.x0, self.y0, h, self.nx, self.ny)
        self.D = [[(self.dcap if m else -self.dcap) for m in row] for row in self.inside]
        self.xs = [self.x0 + i * h for i in range(self.nx)]
        self.prims = []
        self.bs = max(8.0 * h, 6.0)
        self.buckets = {}
        self.bridges = 0

    def copy(self):
        """The same field, free to take more prims without touching this one."""
        new = KeepField.__new__(KeepField)
        new.__dict__.update(self.__dict__)
        new.D = [list(row) for row in self.D]
        new.prims = list(self.prims)
        new.buckets = {k: list(v) for k, v in self.buckets.items()}
        return new

    # ---- building -------------------------------------------------------------------------
    def add(self, prims, keep_idx=False):
        for P in prims:
            if not keep_idx:
                P.idx = len(self.prims)
            self.prims.append(P)
            self._raster(P)
            # what exact() needs, worked out once: kind 0 is a segment
            vx, vy = P.bx - P.ax, P.by - P.ay
            item = (P, P.kind, P.ax, P.ay, vx, vy, vx * vx + vy * vy, P.w)
            pad = P.w + self.dcap + self.h
            bs = self.bs
            for bi in range(int(math.floor((P.bbox[0] - pad) / bs)), int(math.floor((P.bbox[2] + pad) / bs)) + 1):
                for bj in range(int(math.floor((P.bbox[1] - pad) / bs)), int(math.floor((P.bbox[3] + pad) / bs)) + 1):
                    if P.kind == 0 and (P.bx != P.ax or P.by != P.ay):
                        # skip buckets a slanted segment cannot reach
                        cxb, cyb = (bi + 0.5) * bs, (bj + 0.5) * bs
                        d, _ = prim_eval(P, cxb, cyb)
                        if d > self.dcap + self.h + 0.7072 * bs:
                            continue
                    self.buckets.setdefault((bi, bj), []).append(item)

    def _raster(self, P):
        h, x0, y0, nx, ny, D, ins = self.h, self.x0, self.y0, self.nx, self.ny, self.D, self.inside
        xs, sqrt = self.xs, math.sqrt
        pad = P.w + self.dcap
        j0 = max(0, int((P.bbox[1] - pad - y0) / h))
        j1 = min(ny - 1, int((P.bbox[3] + pad - y0) / h) + 1)
        gi0 = max(0, int((P.bbox[0] - pad - x0) / h))
        gi1 = min(nx - 1, int((P.bbox[2] + pad - x0) / h) + 1)
        if P.kind == 0:
            ax, ay, bx, by, w = P.ax, P.ay, P.bx, P.by, P.w
            vx, vy = bx - ax, by - ay
            l2 = vx * vx + vy * vy
            il = 1.0 / math.sqrt(l2) if l2 > 1e-18 else 0.0
            for j in range(j0, j1 + 1):
                y = y0 + j * h
                i0, i1 = gi0, gi1
                if abs(vy) > 1e-9 and l2 > 1e-18:
                    ta, tb = (y - pad - ay) / vy, (y + pad - ay) / vy
                    if ta > tb:
                        ta, tb = tb, ta
                    ta, tb = max(ta, 0.0), min(tb, 1.0)
                    if ta > tb:
                        continue
                    xa, xb = ax + vx * ta, ax + vx * tb
                    if xa > xb:
                        xa, xb = xb, xa
                    i0 = max(gi0, int((xa - pad - x0) / h))
                    i1 = min(gi1, int((xb + pad - x0) / h) + 1)
                row, irow = D[j], ins[j]
                py = y - ay
                py2, pyvy, vxpy = py * py, py * vy, vx * py
                qy = py - vy
                qy2 = qy * qy
                i = i0 - 1
                for x, in_, was in zip(xs[i0:i1 + 1], irow[i0:i1 + 1], row[i0:i1 + 1]):
                    i += 1
                    if not in_:
                        continue
                    px = x - ax
                    if l2 < 1e-18:
                        d = sqrt(px * px + py2) - w
                    else:
                        t = (px * vx + pyvy) / l2
                        if t <= 0.0:
                            d = sqrt(px * px + py2) - w
                        elif t >= 1.0:
                            qx = px - vx
                            d = sqrt(qx * qx + qy2) - w
                        else:
                            d = abs(vxpy - vy * px) * il - w
                    if d < was:
                        row[i] = d
        else:
            hypot, full, cx, cy, R, w = math.hypot, P.sweep >= TAU - 1e-9, P.cx, P.cy, P.R, P.w
            for j in range(j0, j1 + 1):
                y = y0 + j * h
                dy = y - cy
                row, irow = D[j], ins[j]
                i = gi0 - 1
                for x, in_, was in zip(xs[gi0:gi1 + 1], irow[gi0:gi1 + 1], row[gi0:gi1 + 1]):
                    i += 1
                    if in_:
                        d = abs(hypot(x - cx, dy) - R) - w if full else prim_eval(P, x, y)[0]
                        if d < was:
                            row[i] = d

    def exact(self, x, y):
        """Nearest prim: the same sums as prim_eval, inlined because this runs tens of thousands of times."""
        bd, bp, bc = 1e9, None, None
        hypot, bs = math.hypot, self.bs
        for P, kind, ax, ay, vx, vy, l2, w in self.buckets.get((int(math.floor(x / bs)), int(math.floor(y / bs))), ()):
            if kind == 0:
                px, py = x - ax, y - ay
                t = (px * vx + py * vy) / l2 if l2 >= 1e-18 else 0.0
                if t <= 0.0:
                    d, c = hypot(px, py) - w, 'A'
                elif t >= 1.0:
                    d, c = hypot(x - P.bx, y - P.by) - w, 'B'
                else:
                    cr = vx * py - vy * px
                    d, c = abs(cr) / math.sqrt(l2) - w, ('+' if cr >= 0 else '-')
            else:
                d, c = prim_eval(P, x, y)
            if d < bd:
                bd, bp, bc = d, P, c
        return bd, bp, bc

    # ---- connectivity ---------------------------------------------------------------------
    def _solid_rows(self, rad):
        """Rows of bytes, 1 = kept material: inside the part and out of the cutter's reach. rad: disc radius in cells.
        Works on runs of cells, so a row costs a few slices instead of a test per cell."""
        nx, ny, r = self.nx, self.ny, self.r
        k = int(rad) + 1
        disc_rows = [(dj, max(di for di in range(k + 1) if di * di + dj * dj <= rad * rad))
                     for dj in range(-k, k + 1) if dj * dj <= rad * rad]
        fits = [bytes([v >= r for v in row]) for row in self.D]      # a cutter centre fits here
        opened = [bytearray(nx) for _ in range(ny)]
        ones = b'\1' * nx
        for j in range(1, ny - 1):
            row, end = fits[j], nx - 1
            i = row.find(1, 1, end)
            while i >= 0:
                e = row.find(0, i, end)
                if e < 0:
                    e = end
                opened[j][i:e] = ones[:e - i]
                rim = []                                             # cells with a neighbour where it does not fit
                if not row[i - 1]:
                    rim.append((i, i + 1))
                if not row[e]:
                    rim.append((e - 1, e))
                for near in (fits[j - 1], fits[j + 1]):
                    a = near.find(0, i, e)
                    while a >= 0:
                        b = near.find(1, a, e)
                        if b < 0:
                            b = e
                        rim.append((a, b))
                        a = near.find(0, b, e)
                for a, b in rim:
                    for dj, w in disc_rows:
                        if 0 <= j + dj < ny:
                            lo, hi = max(0, a - w), min(nx, b + w)
                            opened[j + dj][lo:hi] = ones[:hi - lo]
                i = row.find(1, e, end)
        # inside and not opened, a whole row at a time
        whole = int.from_bytes(ones, 'little')
        return [(int.from_bytes(ins, 'little') & (int.from_bytes(op, 'little') ^ whole)).to_bytes(nx, 'little')
                for ins, op in zip(self.inside, opened)]

    @staticmethod
    def _pieces(rows):
        """How many separate (4-connected) pieces the 1s in rows make."""
        parent = []

        def root(a):
            while parent[a] != a:
                parent[a] = a = parent[parent[a]]
            return a
        above = []
        for row in rows:
            runs, p = [], 0
            i = row.find(1)
            while i >= 0:
                e = row.find(0, i)
                if e < 0:
                    e = len(row)
                n = len(parent)
                parent.append(n)
                while p < len(above) and above[p][1] <= i:
                    p += 1
                q = p
                while q < len(above) and above[q][0] < e:
                    parent[root(above[q][2])] = root(n)
                    q += 1
                runs.append((i, e, n))
                i = row.find(1, e)
            above = runs
        return sum(1 for k, a in enumerate(parent) if k == a)

    def connect_islands(self, web):
        """Join any piece of kept material that would otherwise fall out. Returns the number of bridges added."""
        nx, ny, ins, h = self.nx, self.ny, self.inside, self.h
        total = 0
        rad = (self.r + 0.25 * web) / h
        for _ in range(6):
            # what the cutter can reach: every cell within r of a place where a cutter-sized disc fits
            solid = self._solid_rows(rad)
            if self._pieces(solid) <= 1:
                break
            lab = [[0] * nx for _ in range(ny)]
            sizes = [0]
            for j in range(ny):
                for i in range(nx):
                    if solid[j][i] and not lab[j][i]:
                        c = len(sizes)
                        sizes.append(0)
                        stack = [(i, j)]
                        lab[j][i] = c
                        while stack:
                            a, b = stack.pop()
                            sizes[c] += 1
                            for a2, b2 in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                                if 0 <= a2 < nx and 0 <= b2 < ny and not lab[b2][a2] and solid[b2][a2]:
                                    lab[b2][a2] = c
                                    stack.append((a2, b2))
            if len(sizes) <= 2:
                break
            main = max(range(1, len(sizes)), key=lambda c: sizes[c])
            new = []
            for c in range(1, len(sizes)):
                if c == main:
                    continue
                # breadth-first search outward from this island until other material is reached
                origin = {}
                front = []
                for j in range(ny):
                    rowl = lab[j]
                    for i in range(nx):
                        if rowl[i] == c:
                            origin[(i, j)] = (i, j)
                            front.append((i, j))
                hit = None
                while front and hit is None:
                    nf = []
                    for (a, b) in front:
                        o = origin[(a, b)]
                        for a2, b2 in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1),
                                       (a + 1, b + 1), (a - 1, b - 1), (a + 1, b - 1), (a - 1, b + 1)):
                            if not (0 <= a2 < nx and 0 <= b2 < ny) or not ins[b2][a2] or (a2, b2) in origin:
                                continue
                            if lab[b2][a2] and lab[b2][a2] != c:
                                hit = (o, (a2, b2))
                                break
                            origin[(a2, b2)] = o
                            nf.append((a2, b2))
                        if hit:
                            break
                    front = nf
                if hit:
                    (a, b), (a2, b2) = hit
                    p = (self.x0 + a * h, self.y0 + b * h)
                    q = (self.x0 + a2 * h, self.y0 + b2 * h)
                    ux, uy = norm(q[0] - p[0], q[1] - p[1])
                    e = web
                    new.append(seg(p[0] - ux * e, p[1] - uy * e, q[0] + ux * e, q[1] + uy * e, web / 2.0))
            if not new:
                break
            self.add(new)
            total += len(new)
        self.bridges += total
        return total

    # ---- contours -------------------------------------------------------------------------
    def _contours(self, level):
        nx, ny, D, h, x0, y0 = self.nx, self.ny, self.D, self.h, self.x0, self.y0
        pts, adj = {}, {}
        table = {1: ((3, 0),), 2: ((0, 1),), 3: ((3, 1),), 4: ((1, 2),), 6: ((0, 2),), 7: ((3, 2),),
                 8: ((2, 3),), 9: ((0, 2),), 11: ((1, 2),), 12: ((1, 3),), 13: ((0, 1),), 14: ((3, 0),)}

        def ept(i, j, e):
            if e == 0:
                key, a, b, hz, bi, bj = (i, j, 0), D[j][i], D[j][i + 1], True, i, j
            elif e == 2:
                key, a, b, hz, bi, bj = (i, j + 1, 0), D[j + 1][i], D[j + 1][i + 1], True, i, j + 1
            elif e == 3:
                key, a, b, hz, bi, bj = (i, j, 1), D[j][i], D[j + 1][i], False, i, j
            else:
                key, a, b, hz, bi, bj = (i + 1, j, 1), D[j][i + 1], D[j + 1][i + 1], False, i + 1, j
            if key not in pts:
                t = (level - a) / (b - a)
                pts[key] = (x0 + (bi + t) * h, y0 + bj * h) if hz else (x0 + bi * h, y0 + (bj + t) * h)
            return key

        cells = (1 << 8 * (nx - 1)) - 1
        bits = [int.from_bytes(bytes([v > level for v in row]), 'little') for row in D]
        for j in range(ny - 1):
            r0, r1 = D[j], D[j + 1]
            # only cells whose four corners are not all on the same side hold a piece of the contour
            b0, b1 = bits[j], bits[j + 1]
            mixed = (((b0 ^ b1) | (b0 ^ (b0 >> 8)) | (b1 ^ (b1 >> 8))) & cells).to_bytes(nx, 'little')
            for i in [i for i, m in enumerate(mixed) if m] if any(mixed) else ():
                case = (r0[i] > level) | ((r0[i + 1] > level) << 1) | ((r1[i + 1] > level) << 2) | ((r1[i] > level) << 3)
                if case == 5 or case == 10:
                    mid = (r0[i] + r0[i + 1] + r1[i] + r1[i + 1]) / 4.0 > level
                    if case == 5:
                        pairs = ((0, 1), (2, 3)) if mid else ((3, 0), (1, 2))
                    else:
                        pairs = ((3, 0), (1, 2)) if mid else ((0, 1), (2, 3))
                else:
                    pairs = table[case]
                for e1, e2 in pairs:
                    k1, k2 = ept(i, j, e1), ept(i, j, e2)
                    adj.setdefault(k1, []).append(k2)
                    adj.setdefault(k2, []).append(k1)
        loops, seen = [], set()
        for start in adj:
            if start in seen or len(adj[start]) != 2:
                continue
            loop, prev, cur, closed = [], None, start, False
            while True:
                seen.add(cur)
                loop.append(pts[cur])
                nb = adj[cur]
                if len(nb) != 2:
                    break
                nxt = nb[0] if nb[0] != prev else nb[1]
                if nxt == start:
                    closed = True
                    break
                if nxt in seen:
                    break
                prev, cur = cur, nxt
            if closed and len(loop) >= 4:
                loops.append(loop)
        return loops

    # ---- outlines -------------------------------------------------------------------------
    def _refine(self, x, y):
        r = self.r
        ox, oy = x, y
        for _ in range(5):
            d, P, c = self.exact(x, y)
            if P is None:
                return None
            if abs(d - r) < 1e-9:
                break                           # x, y did not move, so d, P, c still hold
            gx, gy = f_grad(feature(P, c), x, y)
            x += (r - d) * gx
            y += (r - d) * gy
        else:
            d, P, c = self.exact(x, y)
        if P is None or abs(d - r) > 0.25 * self.h or math.hypot(x - ox, y - oy) > 0.6 * self.h:
            return None
        return [x, y, P, c]

    @staticmethod
    def _key(P, c):
        return 'F' if P.free else (P.idx, c)

    def _outline(self, loop):
        r, key = self.r, self._key
        V = []
        for (x, y) in loop:
            v = self._refine(x, y)
            if v is not None and (not V or dist(V[-1], v) > 1e-4):
                V.append(v)
        if len(V) < 4:
            return None
        for _attempt in range(40):
            built = self._transitions(V)
            if built is None:
                return None
            if built[0] == 'insert':
                V.insert(built[1], built[2])
                continue
            if built[0] == 'delete':
                for i in sorted(built[1], reverse=True):
                    del V[i]
                if len(V) < 4:
                    return None
                continue
            break
        else:
            return None
        if built[0] == 'done':
            return built[1]
        _, runs, trans = built
        m = len(runs)
        segs = []
        for k in range(m):
            S, E = trans[k - 1][2], trans[k][0]
            kk, vs = runs[k]
            if kk == 'F':
                pts = [S] + [f_proj(feature(v[2], v[3]), v[0], v[1]) for v in vs] + [E]
                pts = [p for i, p in enumerate(pts) if i == 0 or dist(p, pts[i - 1]) > 1e-4]
                pts = simplify(smooth_open(pts, 3), 0.03)
                if len(pts) == 2:
                    if dist(pts[0], pts[1]) > 1e-4:
                        segs.append(('L', pts[0], pts[1]))
                elif len(pts) > 2:
                    segs.append(('S', pts, False))
            else:
                f = feature(vs[0][2], vs[0][3])
                if f[0] == 'L':
                    if dist(S, E) > 1e-4:
                        segs.append(('L', S, E))
                elif f[3] > 1e-6:
                    v = vs[len(vs) // 2]
                    mid = f_proj(f, v[0], v[1])
                    if dist(S, E) > 1e-4 or len(vs) > 3:
                        if dist(mid, S) < 1e-5 or dist(mid, E) < 1e-5:
                            gx, gy = norm((S[0] + E[0]) / 2.0 - f[1], (S[1] + E[1]) / 2.0 - f[2])
                            mid = (f[1] + f[3] * gx, f[2] + f[3] * gy)
                        segs.append(('A', S, mid, E))
            ta, tm, tb = trans[k][:3]
            if tm is not None:
                segs.append(('A', ta, tm, tb))
        if len(segs) < 2:
            return None
        # snap ends so the chain is exactly closed, and turn hair-thin arcs into lines
        out = []
        for i, s in enumerate(segs):
            start = out[-1][-1] if out and out[-1][0] != 'S' else (out[-1][1][-1] if out else None)
            if s[0] == 'S':
                pts = list(s[1])
                if start is not None:
                    pts[0] = start
                out.append(('S', pts, False))
            elif s[0] == 'L':
                out.append(('L', start if start is not None else s[1], s[2]))
            else:
                a = start if start is not None else s[1]
                chord = dist(a, s[3])
                d2 = abs((s[3][0] - a[0]) * (s[2][1] - a[1]) - (s[3][1] - a[1]) * (s[2][0] - a[0])) / max(chord, 1e-12)
                out.append(('L', a, s[3]) if (chord < 0.02 and d2 < 0.01) or d2 < 2e-4 else ('A', a, s[2], s[3]))
        first = out[0]
        endp = out[-1][1][-1] if out[-1][0] == 'S' else out[-1][-1]
        if first[0] == 'S':
            first[1][0] = endp
        else:
            out[0] = (first[0], endp) + tuple(first[2:])
        return out

    def _corner(self, fa, fb, cx, cy):
        r = self.r
        for _ in range(14):
            ga, gb = f_grad(fa, cx, cy), f_grad(fb, cx, cy)
            det = ga[0] * gb[1] - ga[1] * gb[0]
            if abs(det) < 1e-9:
                return None
            ea, eb = r - f_d(fa, cx, cy), r - f_d(fb, cx, cy)
            cx += (ea * gb[1] - eb * ga[1]) / det
            cy += (ga[0] * eb - gb[0] * ea) / det
        return cx, cy

    def _pick(self, cands, va, vb, ka, kb):
        """A new contour vertex between va and vb that lies on some other face, or None."""
        lim = dist(va, vb) + 3.0 * self.h
        mid = ((va[0] + vb[0]) / 2.0, (va[1] + vb[1]) / 2.0)
        for p in cands:
            v = self._refine(p[0], p[1])
            if v is None or self._key(v[2], v[3]) in (ka, kb):
                continue
            if dist(v, mid) > lim or dist(v, va) < 1e-5 or dist(v, vb) < 1e-5:
                continue
            return v
        return None

    def _transitions(self, V):
        """Split the refined contour into runs that each follow one face, and solve the joint between runs.
        Returns ('ok', runs, trans), ('done', segs) for a one-face loop, ('insert', i, vertex) or None."""
        r, key = self.r, self._key
        n = len(V)
        keys = [key(v[2], v[3]) for v in V]
        if all(k == keys[0] for k in keys):
            if keys[0] == 'F':
                pts = [f_proj(feature(v[2], v[3]), v[0], v[1]) for v in V]
                pts = simplify(smooth_open(pts + pts[:1], 2), 0.04)[:-1]
                return ('done', [('S', pts, True)])
            f = feature(V[0][2], V[0][3])
            return ('done', [('C', (f[1], f[2]), f[3])]) if f[0] == 'C' and f[3] > 1e-6 else None
        s = next(i for i in range(n) if keys[i - 1] != keys[i])
        order = list(range(s, n)) + list(range(s))
        runs = []
        for i in order:
            if runs and runs[-1][0] == keys[i]:
                runs[-1][1].append(V[i])
                runs[-1][2].append(i)
            else:
                runs.append([keys[i], [V[i]], [i]])
        m = len(runs)
        trans = []
        for k in range(m):
            va, vb = runs[k][1][-1], runs[(k + 1) % m][1][0]
            ka, kb = runs[k][0], runs[(k + 1) % m][0]
            a, b = (va[0], va[1]), (vb[0], vb[1])
            fa, fb = feature(va[2], va[3]), feature(vb[2], vb[3])
            for _ in range(44):
                mx, my = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
                d, P, c = self.exact(mx, my)
                if P is None:
                    return None
                kk = key(P, c)
                if kk == ka:
                    a = (mx, my)
                    if ka == 'F':
                        fa = feature(P, c)
                else:
                    b = (mx, my)
                    if kk == kb and kb == 'F':
                        fb = feature(P, c)
            cx, cy = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
            lim = dist(va, vb) + 3.0 * self.h
            ga, gb = f_grad(fa, cx, cy), f_grad(fb, cx, cy)
            corner = ga[0] * gb[0] + ga[1] * gb[1] < 0.99996
            if corner:
                for _ in range(14):
                    ga, gb = f_grad(fa, cx, cy), f_grad(fb, cx, cy)
                    det = ga[0] * gb[1] - ga[1] * gb[0]
                    if abs(det) < 1e-9:
                        corner = False
                        break
                    ea, eb = r - f_d(fa, cx, cy), r - f_d(fb, cx, cy)
                    cx += (ea * gb[1] - eb * ga[1]) / det
                    cy += (ga[0] * eb - gb[0] * ea) / det
            if corner:
                d, P, c = self.exact(cx, cy)
                if P is None:
                    return None
                if d < r - 2e-3 and key(P, c) not in (ka, kb):
                    # another face cuts this corner off: add a vertex on it and start again
                    fc = feature(P, c)
                    c1, c2 = self._corner(fa, fc, cx, cy), self._corner(fc, fb, cx, cy)
                    cands = [((c1[0] + c2[0]) / 2.0, (c1[1] + c2[1]) / 2.0)] if c1 and c2 else []
                    v = self._pick(cands + [(cx, cy), b], va, vb, ka, kb)
                    if v is not None:
                        return ('insert', runs[k][2][-1] + 1, v)
                    if dist((cx, cy), a) > lim:
                        return None
                ta, tb = f_proj(fa, cx, cy), f_proj(fb, cx, cy)
                if dist(ta, tb) < 1e-5:
                    trans.append((ta, None, ta, (cx, cy)))
                else:
                    mx, my = ta[0] + tb[0] - 2 * cx, ta[1] + tb[1] - 2 * cy
                    if math.hypot(mx, my) < 0.02 * r:
                        # an exact half circle: aim away from the two contour legs instead
                        qa, qb = runs[k][1][-3:], runs[(k + 1) % m][1][:3]
                        la = norm(sum(q[0] for q in qa) / len(qa) - cx, sum(q[1] for q in qa) / len(qa) - cy)
                        lb = norm(sum(q[0] for q in qb) / len(qb) - cx, sum(q[1] for q in qb) / len(qb) - cy)
                        mx, my = -(la[0] + lb[0]), -(la[1] + lb[1])
                    mx, my = norm(mx, my)
                    trans.append((ta, (cx + r * mx, cy + r * my), tb, (cx, cy)))
            else:
                pa, pb = f_proj(fa, a[0], a[1]), f_proj(fb, a[0], a[1])
                if dist(pa, pb) > 0.05:
                    v = self._pick([b], va, vb, ka, kb)
                    if v is None:
                        return None
                    return ('insert', runs[k][2][-1] + 1, v)
                t = ((pa[0] + pb[0]) / 2.0, (pa[1] + pb[1]) / 2.0)
                trans.append((t, None, t, None))
        if m > 2:
            for k in range(m):
                c1, c2 = trans[k][3], trans[(k + 1) % m][3]
                if c1 is not None and c2 is not None and dist(c1, c2) < 1e-5:
                    return ('delete', runs[(k + 1) % m][2])     # vertices that swapped places at a corner
        return ('ok', [(rk[0], rk[1]) for rk in runs], trans)

    def _wide_enough(self, loop):
        """True if some grid point inside the loop is at least r + min_width/2 from all kept material."""
        need = self.r + self.min_width / 2.0
        xs, ys = [p[0] for p in loop], [p[1] for p in loop]
        i0, i1 = int((min(xs) - self.x0) / self.h), int((max(xs) - self.x0) / self.h) + 1
        j0, j1 = int((min(ys) - self.y0) / self.h), int((max(ys) - self.y0) / self.h) + 1
        n = len(loop)
        for j in range(max(0, j0), min(self.ny - 1, j1) + 1):
            row = self.D[j]
            if max(row[max(0, i0):min(self.nx - 1, i1) + 1], default=need - 1.0) < need:
                continue
            y = self.y0 + j * self.h
            for i in range(max(0, i0), min(self.nx - 1, i1) + 1):
                if row[i] < need:
                    continue
                x = self.x0 + i * self.h
                inside = False
                for k in range(n):
                    a, b = loop[k], loop[k - 1]
                    if (a[1] > y) != (b[1] > y) and x < a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]):
                        inside = not inside
                if inside:
                    return True
        return False

    def _try(self, loop, min_area):
        segs = self._outline(loop)
        if segs is None:
            return None
        poly = segs_to_poly(segs, 0.4)
        area = abs(poly_area(poly))
        for s in segs:
            tol = 0.35 if s[0] == 'S' else 0.03
            for p in segs_to_poly([s], 1.0):
                d, P, _ = self.exact(p[0], p[1])
                if P is None or d < -tol:
                    return None
        # no inside corner may be tighter than the cutter (this also catches outlines that double back)
        fine, soft = [], []
        for s in segs:                              # free-form (spline) stretches are exempt
            pts = sample_seg(s, 0.3)
            if fine and dist(fine[-1], pts[0]) < 1e-9:
                pts = pts[1:]
            fine.extend(pts)
            soft.extend([s[0] == 'S'] * len(pts))
        # A repeated closing point makes both seam edges look zero length,
        # skipping the turn at the seam. Match segs_to_poly's cyclic convention.
        if len(fine) > 1 and dist(fine[0], fine[-1]) < 1e-9:
            fine.pop()
            soft.pop()
        m = len(fine)
        sgn = 1.0 if poly_area(fine) > 0 else -1.0
        for i in range(m):
            if soft[i - 1] or soft[i] or soft[(i + 1) % m]:
                continue
            a, b2, c = fine[i - 1], fine[i], fine[(i + 1) % m]
            l1, l2 = dist(a, b2), dist(b2, c)
            if l1 < 0.05 or l2 < 0.05:
                continue
            cr = (b2[0] - a[0]) * (c[1] - b2[1]) - (b2[1] - a[1]) * (c[0] - b2[0])
            dt = (b2[0] - a[0]) * (c[0] - b2[0]) + (b2[1] - a[1]) * (c[1] - b2[1])
            if sgn * math.atan2(cr, dt) > (l1 + l2) / 2.0 / self.r * 1.5 + 0.1:
                return None
        # a traced outline must not cross itself
        m = len(poly)
        cs = 2.0
        grid = {}
        for i in range(m):
            a, b2 = poly[i], poly[(i + 1) % m]
            for gi in range(int(math.floor(min(a[0], b2[0]) / cs)), int(math.floor(max(a[0], b2[0]) / cs)) + 1):
                for gj in range(int(math.floor(min(a[1], b2[1]) / cs)), int(math.floor(max(a[1], b2[1]) / cs)) + 1):
                    grid.setdefault((gi, gj), []).append(i)
        for ids in grid.values():
            for x in range(len(ids)):
                i = ids[x]
                a, b2 = poly[i], poly[(i + 1) % m]
                for y in range(x + 1, len(ids)):
                    j = ids[y]
                    if abs(i - j) < 2 or abs(i - j) > m - 2:
                        continue
                    c, d2 = poly[j], poly[(j + 1) % m]
                    o1 = (b2[0] - a[0]) * (c[1] - a[1]) - (b2[1] - a[1]) * (c[0] - a[0])
                    o2 = (b2[0] - a[0]) * (d2[1] - a[1]) - (b2[1] - a[1]) * (d2[0] - a[0])
                    if (o1 > 0) == (o2 > 0) or abs(o1) < 1e-9 or abs(o2) < 1e-9:
                        continue
                    o3 = (d2[0] - c[0]) * (a[1] - c[1]) - (d2[1] - c[1]) * (a[0] - c[0])
                    o4 = (d2[0] - c[0]) * (b2[1] - c[1]) - (d2[1] - c[1]) * (b2[0] - c[0])
                    if (o3 > 0) != (o4 > 0) and abs(o3) > 1e-9 and abs(o4) > 1e-9:
                        return None
        return dict(segs=segs, area=area, poly=poly) if area >= min_area else False

    def _fine(self, loop, min_area):
        """Retrace one troublesome pocket on a three times finer local grid."""
        if self.depth >= 2:
            return None
        pad = self.r + 3 * self.h
        xs, ys = [p[0] for p in loop], [p[1] for p in loop]
        bb = (min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad)
        if (bb[2] - bb[0]) * (bb[3] - bb[1]) / (self.h / 3.0) ** 2 > 600000:
            return None
        kid = KeepField(self.loops, bb, self.r, self.h / 3.0, self.min_width, self.depth + 1)
        near = [P for P in self.prims
                if P.bbox[0] - P.w - kid.dcap < bb[2] and P.bbox[2] + P.w + kid.dcap > bb[0]
                and P.bbox[1] - P.w - kid.dcap < bb[3] and P.bbox[3] + P.w + kid.dcap > bb[1]]
        kid.add(near, keep_idx=True)
        # the region outside the original loop's neighbourhood belongs to other pockets: wall it off
        res, _ = kid.pockets(min_area, clip=(min(xs) - self.h, min(ys) - self.h, max(xs) + self.h, max(ys) + self.h))
        return res

    def pockets(self, min_area=12.0, clip=None):
        """Returns (pockets, dropped). Each pocket is a dict with closed segs and its area in mm^2."""
        res, dropped = [], 0
        for loop in self._contours(self.r):
            if abs(poly_area(loop)) < 0.5 * self.h * self.h:
                continue
            if clip is not None:
                cx, cy = sum(p[0] for p in loop) / len(loop), sum(p[1] for p in loop) / len(loop)
                if not (clip[0] <= cx <= clip[2] and clip[1] <= cy <= clip[3]):
                    continue
                if any(abs(p[0] - e) < 1.5 * self.h for p in loop for e in (self.x0 + 3 * self.h, self.x0 + (self.nx - 4) * self.h)) or \
                        any(abs(p[1] - e) < 1.5 * self.h for p in loop for e in (self.y0 + 3 * self.h, self.y0 + (self.ny - 4) * self.h)):
                    continue                      # runs off the local window: it is a different pocket
            if not self._wide_enough(loop):
                continue
            got = self._try(loop, min_area)
            if got is None:
                sub = self._fine(loop, min_area)
                if sub:
                    res.extend(sub)
                elif sub is None or self.depth == 0:
                    dropped += 1
            elif got:
                res.append(got)
        return res, dropped
