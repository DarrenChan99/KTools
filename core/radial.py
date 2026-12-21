"""Round parts with a centre bore: gears, sprockets, pulleys and discs.

A toothed outline is useless as a border for pockets: an inset that follows every tooth leaves
a scalloped, weak rim. Instead, measure the part around its centre and pocket the clean band
between a solid rim under the tooth roots and a hub around the bore, split by evenly spaced
spokes. Everything here is in millimetres.
"""
import math
from .geom import TAU, dist, poly_area, seg_point_dist


def _centroid(pts):
    a = cx = cy = 0.0
    n = len(pts)
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        c = x0 * y1 - x1 * y0
        a += c
        cx += (x0 + x1) * c
        cy += (y0 + y1) * c
    if abs(a) < 1e-12:
        return None
    return cx / (3 * a), cy / (3 * a)


def frame(dom):
    """(cx, cy, r_min, r_max, lobes) if the outline is a circle or a toothed ring, else None.

    r_min is the distance from the centre to the nearest point of the outline (the tooth roots),
    r_max the farthest (the tips). lobes counts the teeth; 0 means a plain circle.
    """
    if getattr(dom, '_radial', False) is not False:
        return dom._radial
    dom._radial = None
    pts = dom.outer
    if len(pts) < 12:
        return None
    c = _centroid(pts)
    if c is None:
        return None
    n = len(pts)
    rs = [dist(c, p) for p in pts]
    rmax = max(rs)
    rmin = min(seg_point_dist(pts[i], pts[(i + 1) % n], c)[0] for i in range(n))
    if rmax <= 0 or rmin < 0.6 * rmax:
        return None
    # the outline must go once around the centre, never doubling back
    turn = 0.0
    for i in range(n):
        a = math.atan2(pts[i][1] - c[1], pts[i][0] - c[0])
        b = math.atan2(pts[(i + 1) % n][1] - c[1], pts[(i + 1) % n][0] - c[0])
        turn += (b - a + math.pi) % TAU - math.pi
    if abs(abs(turn) - TAU) > 0.05:
        return None
    lobes = 0
    if rmax - rmin > 0.03 * rmax:
        mid = (rmin + rmax) / 2.0
        lobes = sum(1 for i in range(n) if rs[i - 1] < mid <= rs[i])
        # squares and hexagons are plates, not gears
        if lobes < 8:
            return None
    dom._radial = (c[0], c[1], rmin, rmax, lobes)
    return dom._radial


def is_gear(dom):
    f = frame(dom)
    return bool(f and f[4])


class Ring(object):
    """The pocketable band: centre, rim and hub radii, and where the spokes go."""
    __slots__ = ('x', 'y', 'r_root', 'r_tip', 'r_in', 'r_hub', 'hub_holes', 'outer_holes', 'phase', 'sym', 'lobes')


def ring(dom, P):
    """Gears only. Plain round discs keep the normal Lighten styles, unchanged."""
    f = frame(dom)
    if f is None or not f[4]:
        return None
    x, y, rmin, rmax, lobes = f
    R = Ring()
    R.x, R.y, R.r_root, R.r_tip, R.lobes = x, y, rmin, rmax, lobes
    # Rim under the teeth: at least the border, and for gears at least one tooth depth.
    depth = rmax - rmin if lobes else 0.0
    R.r_in = rmin - max(P.margin, 1.2 * depth)
    # Hub: everything at the centre (bore, hex, D, keyway) plus a bolt circle close to it.
    hub = 0.0
    for lp in dom.cutouts:
        cc = _centroid(lp)
        if cc and dist(cc, (x, y)) < 0.15 * rmin:
            hub = max(hub, max(dist(q, (x, y)) for q in lp) + P.ring)
    centre = []
    for i, h in enumerate(dom.holes):
        d = math.hypot(h.x - x, h.y - y)
        if d < h.r or d < 0.1 * rmin:
            centre.append(i)
            hub = max(hub, d + h.r + P.ring * (P.key_ring if h.key else 1.0))
    if not hub:
        hub = max(2 * P.ring, 0.18 * R.r_in)        # no bore: a solid boss
    R.hub_holes, R.outer_holes = list(centre), []
    rest = sorted((i for i in range(len(dom.holes)) if i not in centre),
                  key=lambda i: math.hypot(dom.holes[i].x - x, dom.holes[i].y - y))
    for i in rest:
        h = dom.holes[i]
        d = math.hypot(h.x - x, h.y - y)
        reach = d + h.r + P.ring * (P.key_ring if h.key else 1.0)
        # a bolt circle that sits near the bore becomes part of the hub
        if d - h.r - P.ring <= hub + P.web and reach <= 0.6 * R.r_in:
            hub = max(hub, reach)
            R.hub_holes.append(i)
        else:
            R.outer_holes.append(i)
    R.r_hub = hub
    R.phase, R.sym = 0.0, 0
    # Line the spokes up with the bolt holes (they carry the load) when they form a pattern.
    for group in (R.hub_holes[len(centre):], R.outer_holes):
        if len(group) >= 2:
            angs = sorted(math.atan2(dom.holes[i].y - y, dom.holes[i].x - x) % TAU for i in group)
            k = len(angs)
            if all(abs((angs[(j + 1) % k] - angs[j]) % TAU - TAU / k) < 0.05 for j in range(k)):
                R.phase, R.sym = angs[0], k
                break
    return R


def gear_spokes(R, P):
    """Gears: a few thick straight spokes, twice the normal rib width, with big pockets between."""
    a = R.r_in - R.r_hub
    mid = (R.r_in + R.r_hub) / 2.0
    width = 2.0 * P.web
    level = P.span / P.span_base if P.span_base else 1.0
    n = max(4, int(round(TAU * mid / (0.85 * a * level + width))))
    # the pocket's narrow end at the hub must still fit the cutter
    most = max(3, int(TAU * R.r_hub / (width + 2 * P.r + 1.0)))
    n = max(3, min(n, most))
    if R.sym and R.sym <= most:
        n = max(R.sym, int(round(n / float(R.sym))) * R.sym)
    return n, width / 2.0
