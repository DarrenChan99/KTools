"""The part as the pattern generators see it: outline, cut-outs, holes and fast inside tests."""
import math
from .geom import (TAU, dist, norm, arc_from_3pts, sample_seg, poly_area, poly_bbox, scan_mask, seg_point_dist)


class Hole(object):
    __slots__ = ('x', 'y', 'r', 'key')

    def __init__(self, x, y, r, key=False):
        self.x, self.y, self.r, self.key = x, y, r, key


def loop_poly(edges, step=0.4):
    pts = []
    for e in edges:
        if e[0] == 'P':
            p = list(e[1])
        else:
            p = sample_seg(e, step)
        if pts and dist(pts[-1], p[0]) < 1e-6:
            p = p[1:]
        pts.extend(p)
    if len(pts) > 1 and dist(pts[0], pts[-1]) < 1e-6:
        pts.pop()
    return pts


def as_hole(edges):
    """A loop that is one full circle (possibly split into arcs) -> (cx, cy, r), else None."""
    if len(edges) == 1 and edges[0][0] == 'C':
        return edges[0][1][0], edges[0][1][1], edges[0][2]
    if not edges or any(e[0] != 'A' for e in edges):
        return None
    arcs = [arc_from_3pts(e[1], e[2], e[3]) for e in edges]
    if any(a is None for a in arcs):
        return None
    cx, cy, R = arcs[0][0], arcs[0][1], arcs[0][2]
    tol = 1e-3 + 1e-3 * R
    if all(abs(a[0] - cx) < tol and abs(a[1] - cy) < tol and abs(a[2] - R) < tol for a in arcs) \
            and abs(sum(a[4] for a in arcs) - TAU) < 1e-3:
        return cx, cy, R
    return None


class Domain(object):
    def __init__(self, outer_edges, inner_loops, key_points=()):
        """outer_edges / inner_loops: lists of edges ('L', p0, p1), ('A', p0, pm, p1), ('C', c, r), ('P', [pts])."""
        self.outer_edges = outer_edges
        self.outer = loop_poly(outer_edges)
        self.holes, self.cutouts, self.cutout_edges = [], [], []
        for lp in inner_loops:
            hc = as_hole(lp)
            if hc:
                self.holes.append(Hole(hc[0], hc[1], hc[2]))
            else:
                self.cutouts.append(loop_poly(lp))
                self.cutout_edges.append(lp)
        for kp in key_points:
            best = min(self.holes, key=lambda h: math.hypot(h.x - kp[0], h.y - kp[1]) - h.r, default=None)
            if best is not None and math.hypot(best.x - kp[0], best.y - kp[1]) <= best.r + 0.5:
                best.key = True
        self.bbox = poly_bbox(self.outer)
        self.area = abs(poly_area(self.outer)) - sum(abs(poly_area(c)) for c in self.cutouts) \
            - sum(math.pi * h.r * h.r for h in self.holes)
        w, hgt = self.bbox[2] - self.bbox[0], self.bbox[3] - self.bbox[1]
        self.g = max(0.4, max(w, hgt) / 500.0)
        self.gx0, self.gy0 = self.bbox[0] - 2 * self.g, self.bbox[1] - 2 * self.g
        self.gnx, self.gny = int(w / self.g) + 5, int(hgt / self.g) + 5
        self.mask = scan_mask([self.outer] + self.cutouts, self.gx0, self.gy0, self.g, self.gnx, self.gny)
        self.loops = [self.outer] + self.cutouts
        self.sides = []                          # (start x, y, vector x, y, length squared) of every boundary side
        for lp in self.loops:
            for a, b in zip(lp, lp[1:] + lp[:1]):
                vx, vy = b[0] - a[0], b[1] - a[1]
                self.sides.append((a[0], a[1], vx, vy, vx * vx + vy * vy))

    def in_material_area(self, x, y):
        """Inside the outline and outside the cut-outs (holes are ignored)."""
        i, j = int(round((x - self.gx0) / self.g)), int(round((y - self.gy0) / self.g))
        return 0 <= i < self.gnx and 0 <= j < self.gny and bool(self.mask[j][i])

    def seg_ok(self, a, b, skip=(), clearance=0.0, end_slack=0.0):
        """True if the straight line a-b stays inside the part and clear of holes other than `skip`."""
        L = dist(a, b)
        n = max(2, int(L / (1.5 * self.g)))
        for k in range(n + 1):
            s = L * k / n
            if s < end_slack or s > L - end_slack:
                continue
            t = k / float(n)
            if not self.in_material_area(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t):
                return False
        for i, h in enumerate(self.holes):
            if i in skip:
                continue
            d, _ = seg_point_dist(a, b, (h.x, h.y))
            if d < h.r + clearance:
                return False
        return True

    def nearest_boundary(self, p):
        """Distance from p to the outline or a cut-out, and the closest point: geom.seg_point_dist, inlined."""
        best, bx, by = 1e18, None, None
        px, py = p[0], p[1]
        hypot = math.hypot
        for ax, ay, vx, vy, l2 in self.sides:
            if l2 < 1e-18:
                qx, qy = ax, ay
            else:
                t = ((px - ax) * vx + (py - ay) * vy) / l2
                t = 0.0 if t < 0 else 1.0 if t > 1 else t
                qx, qy = ax + vx * t, ay + vy * t
            d = hypot(px - qx, py - qy)
            if d < best:
                best, bx, by = d, qx, qy
        return best, (bx, by)

    def boundary_anchors(self, spacing):
        """Corner points plus evenly spaced points along every loop."""
        out = []
        for lp in self.loops:
            n = len(lp)
            corners = []
            for i in range(n):
                a, b, c = lp[i - 1], lp[i], lp[(i + 1) % n]
                u, v = norm(b[0] - a[0], b[1] - a[1]), norm(c[0] - b[0], c[1] - b[1])
                if u[0] * v[0] + u[1] * v[1] < math.cos(math.radians(28)):
                    corners.append(b)
            pts = list(corners)
            per = sum(dist(lp[i], lp[(i + 1) % n]) for i in range(n))
            m = max(3, int(round(per / spacing)))
            stepl, acc, nxt = per / m, 0.0, 0.0
            for i in range(n):
                a, b = lp[i], lp[(i + 1) % n]
                l = dist(a, b)
                while nxt <= acc + l and l > 0:
                    t = (nxt - acc) / l
                    q = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                    if all(dist(q, c) > 0.45 * spacing for c in pts):
                        pts.append(q)
                    nxt += stepl
                acc += l
            out.extend(pts)
        return out

    def fill_points(self, spacing, taken, edge_clear):
        """Extra junction points on a hex grid wherever the part has a large empty area."""
        pts = []
        x0, y0, x1, y1 = self.bbox
        dy = spacing * math.sqrt(3) / 2.0
        j = 0
        y = y0 + dy / 2.0
        taken = list(taken)
        while y < y1:
            x = x0 + (spacing / 2.0 if j % 2 else spacing / 4.0)
            while x < x1:
                if self.in_material_area(x, y) and all(dist((x, y), t) > 0.62 * spacing for t in taken):
                    if self.nearest_boundary((x, y))[0] > edge_clear and \
                            all(math.hypot(h.x - x, h.y - y) > h.r + edge_clear for h in self.holes):
                        pts.append((x, y))
                        taken.append((x, y))
                x += spacing
            y += dy
            j += 1
        return pts


def delaunay(points):
    """Bowyer-Watson triangulation. Returns a list of (i, j, k)."""
    n = len(points)
    if n < 3:
        return []
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    span = max(max(xs) - min(xs), max(ys) - min(ys), 1.0)
    cx, cy = (max(xs) + min(xs)) / 2.0, (max(ys) + min(ys)) / 2.0
    # tiny deterministic jitter so regular hole grids are not degenerate
    pts = [(p[0] + span * 1e-7 * math.sin(12.9898 * i + 1.0), p[1] + span * 1e-7 * math.cos(78.233 * i + 2.0))
           for i, p in enumerate(points)]
    pts += [(cx - 30 * span, cy - 20 * span), (cx + 30 * span, cy - 20 * span), (cx, cy + 40 * span)]

    def circ(t):
        a, b, c = pts[t[0]], pts[t[1]], pts[t[2]]
        d = 2.0 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
        if abs(d) < 1e-30:
            return (0.0, 0.0, 1e300)
        a2, b2, c2 = a[0] ** 2 + a[1] ** 2, b[0] ** 2 + b[1] ** 2, c[0] ** 2 + c[1] ** 2
        ux = (a2 * (b[1] - c[1]) + b2 * (c[1] - a[1]) + c2 * (a[1] - b[1])) / d
        uy = (a2 * (c[0] - b[0]) + b2 * (a[0] - c[0]) + c2 * (b[0] - a[0])) / d
        return (ux, uy, (a[0] - ux) ** 2 + (a[1] - uy) ** 2)

    tris = {(n, n + 1, n + 2): circ((n, n + 1, n + 2))}
    for i in range(n):
        px, py = pts[i]
        bad = [t for t, c in tris.items() if (px - c[0]) ** 2 + (py - c[1]) ** 2 < c[2]]
        cnt = {}
        for t in bad:
            for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                k = (min(e), max(e))
                cnt[k] = cnt.get(k, 0) + 1
            del tris[t]
        for e, c in cnt.items():
            if c == 1:
                t = (e[0], e[1], i)
                tris[t] = circ(t)
    return [t for t in tris if t[0] < n and t[1] < n and t[2] < n]


def tri_edges(tris):
    es = set()
    for t in tris:
        for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            es.add((min(e), max(e)))
    return es


def order_loop(edges, tol=1e-3):
    """Chain a loop's edges head to tail (flipping where needed). Full circles pass through untouched."""
    if len(edges) <= 1 or any(e[0] == 'C' for e in edges):
        return list(edges)

    def ends(e):
        return (e[1][0], e[1][-1]) if e[0] == 'P' else (e[1], e[-1])

    def flip(e):
        if e[0] == 'P':
            return ('P', list(reversed(e[1])))
        return (e[0],) + tuple(reversed(e[1:]))
    rest = list(edges)
    out = [rest.pop(0)]
    while rest:
        tail = ends(out[-1])[1]
        best, bi, bf = 1e18, -1, False
        for i, e in enumerate(rest):
            a, b = ends(e)
            da, db = dist(a, tail), dist(b, tail)
            if da < best:
                best, bi, bf = da, i, False
            if db < best:
                best, bi, bf = db, i, True
        e = rest.pop(bi)
        out.append(flip(e) if bf else e)
    return out
