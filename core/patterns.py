"""Web generators for Lighten."""
import math
import random
from .geom import dist, norm, seg_point_dist
from .field import seg
from .domain import delaunay, tri_edges


def _hw(P, dom, i, j=None, scale=1.0):
    """Half width of a web between nodes i and j (hole indices or None)."""
    k = any(n is not None and n < len(dom.holes) and dom.holes[n].key for n in (i, j))
    return P.web / 2.0 * scale * (P.key_web if k else 1.0)


def _key_links(dom, P, out, have=()):
    """Guarantee direct webs between key holes (a spanning tree over them)."""
    keys = [i for i, h in enumerate(dom.holes) if h.key]
    if len(keys) < 2:
        return
    done, rest = [keys[0]], keys[1:]
    while rest:
        best = None
        for a in done:
            for b in rest:
                d = math.hypot(dom.holes[a].x - dom.holes[b].x, dom.holes[a].y - dom.holes[b].y)
                if best is None or d < best[0]:
                    path = _route(dom, a, b, P.ring * 0.5)
                    if path:
                        best = (d, b, path)
        if best is None:
            break
        _, b, path = best
        rest.remove(b)
        done.append(b)
        for i, j in zip(path, path[1:]):
            if (min(i, j), max(i, j)) not in have:
                out.append(seg(dom.holes[i].x, dom.holes[i].y, dom.holes[j].x, dom.holes[j].y, _hw(P, dom, a, b)))


def _route(dom, a, b, clr):
    """Hole indices from a to b: straight if possible, otherwise through the holes that are in the way."""
    pa, pb = (dom.holes[a].x, dom.holes[a].y), (dom.holes[b].x, dom.holes[b].y)
    if dom.seg_ok(pa, pb, skip=(a, b), clearance=clr):
        return [a, b]
    ux, uy = norm(pb[0] - pa[0], pb[1] - pa[1])
    mids = []
    for k, h in enumerate(dom.holes):
        if k in (a, b):
            continue
        d, _ = seg_point_dist(pa, pb, (h.x, h.y))
        if d < h.r + clr:
            mids.append(((h.x - pa[0]) * ux + (h.y - pa[1]) * uy, k))
    path = [a] + [k for _, k in sorted(mids)] + [b]
    for i, j in zip(path, path[1:]):
        if not dom.seg_ok((dom.holes[i].x, dom.holes[i].y), (dom.holes[j].x, dom.holes[j].y), skip=(i, j), clearance=clr):
            return None
    return path if mids else None


def _clip(dom, a, b, min_len=1.0):
    """Parts of the line a-b that lie inside the part."""
    L = dist(a, b)
    n = max(2, int(L / dom.g))
    out, run = [], None
    for k in range(n + 1):
        t = k / float(n)
        p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        inside = dom.in_material_area(p[0], p[1])
        if inside:
            run = [p, p] if run is None else [run[0], p]
        if run is not None and (k == n or not inside):
            if dist(run[0], run[1]) > min_len:
                out.append((run[0], run[1]))
            run = None
    return out


def _hold_holes(dom, P, walls, out):
    """Tie in every hole that fewer than two walls reach, using short spokes to the nearest walls."""
    for i, h in enumerate(dom.holes):
        c = (h.x, h.y)
        if dom.nearest_boundary(c)[0] - h.r - P.ring - P.margin < 2 * P.r:
            continue                                   # already part of the border
        touching = sum(1 for a, b in walls if seg_point_dist(a, b, c)[0] < h.r + 0.6 * P.ring)
        if touching >= 2:
            continue
        near = sorted(((seg_point_dist(a, b, c)) for a, b in walls), key=lambda t: t[0])
        dirs = []
        for d, q in near[:40]:
            if d <= h.r or len(dirs) >= 3 - touching:
                continue
            u = norm(q[0] - c[0], q[1] - c[1])
            if any(u[0] * v[0] + u[1] * v[1] > 0.5 for v in dirs):
                continue
            if dom.seg_ok(c, q, skip=(i,), clearance=P.ring * 0.3):
                out.append(seg(c[0], c[1], q[0], q[1], _hw(P, dom, i)))
                dirs.append(u)


def lattice(dom, P, kind):
    """Fixed repeating patterns: 'Honeycomb', 'Square Grid', 'Diamond Grid'."""
    x0, y0, x1, y1 = dom.bbox
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    phase = getattr(P,'phase',0) * P.span_base * P.cell_scale
    cx += phase
    cy += phase
    R = math.hypot(x1 - x0, y1 - y0) / 2.0 + 1.0 + 2*abs(phase)
    rot = math.radians(getattr(P, 'angle', 0.0))
    lines = []
    if kind == 'Honeycomb':
        s = P.span_base * 0.32 * P.cell_scale            # hexagon side
        dx, dy = s * math.sqrt(3), s * 1.5
        nj = int(R / dy) + 2
        ni = int(R / dx) + 2
        for j in range(-nj, nj + 1):
            for i in range(-ni, ni + 1):
                hx = i * dx + (dx / 2.0 if j % 2 else 0.0)
                hy = j * dy
                v = [(hx + s * math.cos(math.pi / 6 + k * math.pi / 3), hy + s * math.sin(math.pi / 6 + k * math.pi / 3)) for k in range(6)]
                for k in (0, 1, 2):                      # three edges per cell cover the whole tiling once
                    lines.append((v[k], v[k + 1]))
    else:
        if kind == 'Square Grid':
            sp, angs = P.span_base * 0.5 * P.cell_scale, (0.0, 90.0)
        else:
            sp, angs = P.span_base * 0.5 * P.cell_scale, (45.0, 135.0)
        n = int(R / sp) + 2
        for a in angs:
            a = math.radians(a)
            ux, uy = math.cos(a), math.sin(a)
            for k in range(-n, n + 1):
                o = (k + 0.5) * sp
                lines.append(((-R * ux - o * uy, -R * uy + o * ux), (R * ux - o * uy, R * uy + o * ux)))
    c, s_ = math.cos(rot), math.sin(rot)
    tr = lambda p: (cx + p[0] * c - p[1] * s_, cy + p[0] * s_ + p[1] * c)
    walls = []
    for a, b in lines:
        walls.extend(_clip(dom, tr(a), tr(b)))
    out = [seg(a[0], a[1], b[0], b[1], P.web / 2.0) for a, b in walls]
    _hold_holes(dom, P, walls, out)
    _key_links(dom, P, out)
    return out


def truss(dom, P):
    nh = len(dom.holes)
    pts = [(h.x, h.y) for h in dom.holes]
    anchors = dom.boundary_anchors(P.span)
    fill = dom.fill_points(P.span, pts + anchors, P.margin + P.web + 2 * P.r)
    na0 = nh
    pts = pts + anchors + fill
    na1 = na0 + len(anchors)
    is_anchor = lambda i: na0 <= i < na1
    edges = [e for e in tri_edges(delaunay(pts)) if not (is_anchor(e[0]) and is_anchor(e[1]))]
    keep = []
    for (a, b) in edges:
        pa, pb = pts[a], pts[b]
        L = dist(pa, pb)
        ok = True
        if P.density == 1:                     # Gabriel graph
            mx, my, rr = (pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2, (L / 2) ** 2 * 0.999
            ok = not any(k != a and k != b and (q[0] - mx) ** 2 + (q[1] - my) ** 2 < rr for k, q in enumerate(pts))
        elif P.density == 0:                   # relative neighbourhood graph
            ok = not any(k != a and k != b and max(dist(q, pa), dist(q, pb)) < L * 0.999 for k, q in enumerate(pts))
        if not ok:
            continue
        skip = tuple(i for i in (a, b) if i < nh)
        slack = 2.5 * dom.g if (is_anchor(a) or is_anchor(b)) else 0.0
        if dom.seg_ok(pa, pb, skip=skip, clearance=P.ring * 0.5, end_slack=slack):
            keep.append((a, b, L))
    # drop the longer of two webs that leave a node at a very shallow angle to each other
    changed = True
    while changed:
        changed = False
        at = {}
        for e in keep:
            at.setdefault(e[0], []).append(e)
            at.setdefault(e[1], []).append(e)
        for node, es in at.items():
            if is_anchor(node):
                continue
            angs = []
            for e in es:
                o = e[1] if e[0] == node else e[0]
                angs.append((math.atan2(pts[o][1] - pts[node][1], pts[o][0] - pts[node][0]), e))
            angs.sort(key=lambda t: t[0])
            for k in range(len(angs)):
                a1, e1 = angs[k]
                a2, e2 = angs[(k + 1) % len(angs)]
                if len(angs) > 1 and (a2 - a1) % (2 * math.pi) < math.radians(20):
                    keep.remove(e1 if e1[2] > e2[2] else e2)
                    changed = True
                    break
            if changed:
                break
    out = []
    for a, b, _ in keep:
        out.append(seg(pts[a][0], pts[a][1], pts[b][0], pts[b][1],
                       _hw(P, dom, a if a < nh else None, b if b < nh else None)))
    _key_links(dom, P, out, set((min(a, b), max(a, b)) for a, b, _ in keep))
    return out


def voronoi(dom, P):
    rng = random.Random(1000 + P.seed)
    cell = P.span_base * 0.6 * P.cell_scale
    x0, y0, x1, y1 = dom.bbox
    sites, fixed, hole_rho = [], [], []
    for i, h in enumerate(dom.holes):
        rho = max(0.5 * cell, h.r + P.ring + 0.3 * cell)
        hole_rho.append(rho)
        if dom.nearest_boundary((h.x, h.y))[0] - h.r - P.ring - P.margin < 2 * P.r:
            hole_rho[-1] = 0.0                           # sits in the border already, needs no walls of its own
            continue
        n = max(4 if h.key else 3, int(round(2 * math.pi * rho / (1.05 * cell))))
        others = [o for o in dom.holes if o is not h]
        if others:
            o = min(others, key=lambda o: math.hypot(o.x - h.x, o.y - h.y))
            th = math.atan2(o.y - h.y, o.x - h.x)
        else:
            th = rng.uniform(0, 2 * math.pi)
        for k in range(n):
            a = th + math.pi / n + k * 2 * math.pi / n
            sites.append((h.x + rho * math.cos(a), h.y + rho * math.sin(a)))
    nfixed = len(sites)

    def allowed(p, ignore=-1):
        if not dom.in_material_area(p[0], p[1]):
            return False
        for h, rho in zip(dom.holes, hole_rho):
            if math.hypot(h.x - p[0], h.y - p[1]) < 1.15 * rho:
                return False
        return True

    tries = int(60 * (x1 - x0) * (y1 - y0) / (cell * cell)) + 50
    for _ in range(tries):
        p = (rng.uniform(x0, x1), rng.uniform(y0, y1))
        if allowed(p) and all(dist(p, s) > 0.8 * cell for s in sites):
            sites.append(p)
    if not sites:
        return []
    # a few rounds of relaxation make the free cells even
    st = cell / 5.0
    samples = []
    y = y0
    while y <= y1:
        x = x0
        while x <= x1:
            if dom.in_material_area(x, y):
                samples.append((x, y))
            x += st
        y += st
    for _ in range(3):
        acc = [[0.0, 0.0, 0] for _ in sites]
        for (x, y) in samples:
            bi, bd = 0, 1e18
            for i, s in enumerate(sites):
                d = (s[0] - x) ** 2 + (s[1] - y) ** 2
                if d < bd:
                    bd, bi = d, i
            a = acc[bi]
            a[0] += x
            a[1] += y
            a[2] += 1
        for i in range(nfixed, len(sites)):
            if acc[i][2]:
                p = (acc[i][0] / acc[i][2], acc[i][1] / acc[i][2])
                if allowed(p):
                    sites[i] = p
    nreal = len(sites)
    gx0, gy0, gx1, gy1 = x0 - 2 * cell, y0 - 2 * cell, x1 + 2 * cell, y1 + 2 * cell
    kx, ky = max(2, int((gx1 - gx0) / cell)), max(2, int((gy1 - gy0) / cell))
    for k in range(kx + 1):
        sites.append((gx0 + (gx1 - gx0) * k / kx, gy0))
        sites.append((gx0 + (gx1 - gx0) * k / kx, gy1))
    for k in range(1, ky):
        sites.append((gx0, gy0 + (gy1 - gy0) * k / ky))
        sites.append((gx1, gy0 + (gy1 - gy0) * k / ky))
    tris = delaunay(sites)
    cc = {}
    for t in tris:
        a, b, c = sites[t[0]], sites[t[1]], sites[t[2]]
        d = 2.0 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
        if abs(d) < 1e-12:
            continue
        a2, b2, c2 = a[0] ** 2 + a[1] ** 2, b[0] ** 2 + b[1] ** 2, c[0] ** 2 + c[1] ** 2
        cc[t] = ((a2 * (b[1] - c[1]) + b2 * (c[1] - a[1]) + c2 * (a[1] - b[1])) / d,
                 (a2 * (c[0] - b[0]) + b2 * (a[0] - c[0]) + c2 * (b[0] - a[0])) / d)
    by_edge = {}
    for t in cc:
        for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            by_edge.setdefault((min(e), max(e)), []).append(t)
    walls = []
    diag = math.hypot(x1 - x0, y1 - y0)
    for e, ts in by_edge.items():
        if len(ts) != 2 or (e[0] >= nreal and e[1] >= nreal):
            continue
        a, b = cc[ts[0]], cc[ts[1]]
        L = dist(a, b)
        if L < 0.2 or L > 6 * diag:
            continue
        walls.extend(_clip(dom, a, b, 0.5))
    out = [seg(a[0], a[1], b[0], b[1], P.web / 2.0) for a, b in walls]
    _hold_holes(dom, P, walls, out)
    _key_links(dom, P, out)
    return out


