"""KTools toolbar icons, Fusion style: shaded grey bodies with the feature in light blue.

    python3 tools/icons_from_art.py SHEET.png   # pulley, belt, gear, lighten, centre distance
    python3 tools/icons.py                      # then Smart Hole, Bolt Pattern and the 16 px centre distance

Each icon is described as 3D extrusions (or flat sketch geometry) in a 64-unit box and drawn
with a fixed camera and three-tone shading, so every icon shares one light and one angle.
Edit the shapes or the palette here and re-run; nothing is hand-drawn.
"""
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

AZ, EL = math.radians(-35), math.radians(38)
LIGHT = (-0.45, 0.35, 0.82)

PAL = {
    'grey': dict(cap='#f3f5f7', hi='#dfe4e9', mid='#bcc5ce', lo='#98a4b0', line='#56616c'),
    'blue': dict(cap='#cfeafc', hi='#94d0f6', mid='#55aeea', lo='#2f8ad3', line='#1a62a0'),
    'dark': dict(cap='#7d8996', hi='#6c7884', mid='#5c6773', lo='#4b5560', line='#38414a'),
}
SKETCH = '#4d5965'
BLUE = '#2b8ee0'


def rot(p, a):
    c, s = math.cos(a), math.sin(a)
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)


def proj(p):
    x, y = rot((p[0], p[1]), AZ)
    z = p[2]
    sx = x
    sy = -(z * math.cos(EL) + y * math.sin(EL))
    depth = -y * math.cos(EL) + z * math.sin(EL)
    return sx, sy, depth


def shade(n, pal):
    L = math.sqrt(sum(c * c for c in LIGHT))
    d = sum(a * b for a, b in zip(n, LIGHT)) / L
    if n[2] > 0.9:
        return pal['cap']
    return pal['hi'] if d > 0.25 else pal['mid'] if d > -0.1 else pal['lo']


def facing_amt(n):
    vx, vy = rot((0.0, -math.cos(EL)), -AZ)
    L = math.hypot(n[0], n[1]) or 1
    return (n[0] * vx + n[1] * vy) / L


def facing(n):
    # camera direction (towards viewer) in world coordinates
    vx, vy = rot((0.0, -math.cos(EL)), -AZ)
    v = (vx, vy, math.sin(EL))
    return sum(a * b for a, b in zip(n, v)) > 1e-6


def circle(r, n=48, c=(0, 0), a0=0.0):
    return [(c[0] + r * math.cos(a0 + 2 * math.pi * k / n), c[1] + r * math.sin(a0 + 2 * math.pi * k / n)) for k in range(n)]


def area(poly):
    return sum(poly[i][0] * poly[i - 1][1] - poly[i - 1][0] * poly[i][1] for i in range(len(poly))) / -2.0


def ccw(poly, want=True):
    return poly if (area(poly) > 0) == want else list(reversed(poly))


class Icon(object):
    def __init__(self):
        self.items = []   # (order, svg-fragment-builder)

    def extrude(self, outer, z0, z1, pal='grey', holes=(), twist=0.0, mid_twist=None, wall_pal=None, order=None, part='all', chevrons=False):
        """Prism (optionally twisted, or herringbone with mid_twist) with holes."""
        self.items.append((z0 if order is None else order, ('ext', dict(outer=ccw(outer), holes=[ccw(h, False) for h in holes],
                                                                          z0=z0, z1=z1, pal=pal, twist=twist, mid=mid_twist,
                                                                          wall=wall_pal or pal, part=part, chev=chevrons))))

    def flat(self, fn, order=1000):
        self.items.append((order, ('flat', fn)))

    def svg(self, size, pad=3.0):
        lw = {16: 1.1, 32: 1.0, 64: 1.25}.get(size, 1.0) * 64.0 / size
        frags, pts = [], []
        defs = []
        for _, (kind, d) in sorted(self.items, key=lambda t: t[0]):
            if kind == 'flat':
                f, bb = d(lw)
                frags.append(f)
                pts += bb
                continue
            f, bb, df = self._ext(d, lw, len(defs))
            frags.append(f)
            defs += df
            pts += bb
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        w, h = x1 - x0, y1 - y0
        s = max(w, h) + 2 * pad * max(w, h) / 64.0
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        vb = '%.2f %.2f %.2f %.2f' % (cx - s / 2, cy - s / 2, s, s)
        scale = s / 64.0
        body = ''.join(frags).replace('LWB', '%.3f' % (lw * scale * 1.6)).replace('LW', '%.3f' % (lw * scale))
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="%s"><defs>%s</defs>%s</svg>'
                % (size, size, vb, ''.join(defs), body))

    def _ext(self, d, lw, nid):
        outer, holes, z0, z1 = d['outer'], d['holes'], d['z0'], d['z1']
        pal, wall = PAL[d['pal']], PAL[d['wall']]
        tw, mid = math.radians(d['twist']), d['mid']

        def at(p, z):
            if mid is not None:
                zm = (z0 + z1) / 2.0
                a = math.radians(mid) * (1 - abs(z - zm) / ((z1 - z0) / 2.0))
            else:
                a = tw * (z - z0) / (z1 - z0) if z1 != z0 else 0
            q = rot(p, a)
            return (q[0], q[1], z)

        levels = [z0, z1] if mid is None else [z0, (z0 + z1) / 2.0, z1]
        rmax = max(math.hypot(*q) for q in outer)
        quads = []
        for loop, is_hole in [(outer, False)] + [(h, True) for h in holes]:
            n = len(loop)
            for i in range(n):
                a, b = loop[i], loop[(i + 1) % n]
                for za, zb in zip(levels[:-1], levels[1:]):
                    P = [at(a, za), at(b, za), at(b, zb), at(a, zb)]
                    e = (P[1][0] - P[0][0], P[1][1] - P[0][1], 0)
                    nrm = (e[1], -e[0], 0)
                    L = math.hypot(nrm[0], nrm[1]) or 1
                    nrm = (nrm[0] / L, nrm[1] / L, 0)
                    if not facing(nrm):
                        continue
                    sp = [proj(q) for q in P]
                    dep = sum(q[2] for q in sp) / 4
                    extra = None
                    if not is_hole and za == z0:
                        chev = (d.get('chev') and math.hypot(*a) > rmax - 1e-6 and math.hypot(*b) > rmax - 1e-6
                                and facing_amt(nrm) >= 0.45)
                        extra = (sp[0], sp[1], self._chevron(a, b, z0, z1) if chev else '')
                    quads.append((dep, is_hole, sp, shade(nrm, wall if is_hole else pal), extra))
        top = [proj(at(p, z1)) for p in outer]
        hole_tops = [[proj(at(p, z1)) for p in h] for h in holes]

        def path(loops):
            return ''.join('M' + 'L'.join('%.2f,%.2f' % (q[0], q[1]) for q in lp) + 'Z' for lp in loops)
        out = []
        defs = []
        part = d.get('part', 'all')
        orig = list(quads)
        quads.sort(key=lambda t: t[0])
        bb = [(q[0], q[1]) for q in top] + [(q[0], q[1]) for _, _, sp, _, _ in quads for q in sp]
        if part != 'back':
            for dep, is_hole, sp, col, extra in quads:
                if is_hole:
                    continue
                out.append('<path d="%s" fill="%s" stroke="%s" stroke-width="LW" stroke-linejoin="round"/>' % (path([sp]), col, col))
            # Lower silhouette and chevrons in one pass after the walls, skipping any covered by a nearer wall.
            walls = [(dep, sp) for dep, is_hole, sp, _, _ in quads if not is_hole]
            edges, chevs = [], []
            for dep, is_hole, sp, col, extra in orig:
                if is_hole or not extra:
                    continue
                p0, p1, chev = extra
                top_mid = ((sp[2][0] + sp[3][0]) / 2, (sp[2][1] + sp[3][1]) / 2)
                ok = True
                for t in (0.2, 0.5, 0.8):
                    m = (p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t)
                    m = (m[0] + (top_mid[0] - m[0]) * 0.08, m[1] + (top_mid[1] - m[1]) * 0.08)
                    if any(d2 > dep + 1e-6 and _inside(m, q) for d2, q in walls):
                        ok = False
                        break
                if ok:
                    edges.append((p0, p1))
                    if chev:
                        chevs.append(chev)
            out.append('<path d="%s" fill="none" stroke="%s" stroke-width="LW" stroke-linecap="round" stroke-linejoin="round"/>'
                       % (_chain(edges), pal['line']))
            out += chevs
        if holes and part != 'front':
            cid = 'c%d_%d' % (id(d) % 99991, nid)
            defs.append('<clipPath id="%s"><path d="%s"/></clipPath>' % (cid, path(hole_tops)))
            out.append('<g clip-path="url(#%s)">' % cid)
            for dep, is_hole, sp, col, extra in quads:
                if is_hole:
                    out.append('<path d="%s" fill="%s" stroke="%s" stroke-width="LW"/>' % (path([sp]), col, col))
            out.append('</g>')
        if part == 'back':
            return ''.join(out), bb, defs
        out.append('<path d="%s" fill="%s" fill-rule="evenodd"/>' % (path([top] + hole_tops), pal['cap']))
        # silhouette and cap edges
        out.append('<path d="%s" fill="none" stroke="%s" stroke-width="LW" stroke-linejoin="round"/>' % (path([top] + hole_tops), pal['line']))
        return ''.join(out), bb, defs

    def _chevron(self, a, b, z0, z1):
        """A '>' on one tooth tip face: inset from the face edges so it never touches the outline."""
        zm = (z0 + z1) / 2.0
        h = (z1 - z0)
        u0, u1 = 0.26, 0.74                       # across the tip face
        pa = (a[0] + (b[0] - a[0]) * u0, a[1] + (b[1] - a[1]) * u0)
        pb = (a[0] + (b[0] - a[0]) * u1, a[1] + (b[1] - a[1]) * u1)
        P = [proj((pa[0], pa[1], z0 + 0.16 * h)), proj((pb[0], pb[1], zm)), proj((pa[0], pa[1], z1 - 0.16 * h))]
        return ('<path d="M%.2f,%.2fL%.2f,%.2fL%.2f,%.2f" fill="none" stroke="#ffffff" stroke-width="LWB" '
                'stroke-linecap="round" stroke-linejoin="round"/>' % (P[0][0], P[0][1], P[1][0], P[1][1], P[2][0], P[2][1]))


def _inside(pt, poly):
    x, y = pt
    n = len(poly)
    c = False
    for i in range(n):
        x0, y0 = poly[i][0], poly[i][1]
        x1, y1 = poly[i - 1][0], poly[i - 1][1]
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            c = not c
    return c


def _chain(edges):
    """Join touching segments into polylines so strokes have no beads at the joins."""
    out, last = [], None
    for p0, p1 in edges:
        if last and abs(last[0] - p0[0]) < 1e-3 and abs(last[1] - p0[1]) < 1e-3:
            out.append('L%.2f,%.2f' % (p1[0], p1[1]))
        else:
            out.append('M%.2f,%.2fL%.2f,%.2f' % (p0[0], p0[1], p1[0], p1[1]))
        last = p1
    return ''.join(out)


# ---------------------------------------------------------------- shapes

def toothed(r_tip, r_root, teeth, flat=0.45):
    pts = []
    for k in range(teeth):
        a = 2 * math.pi * k / teeth
        w = 2 * math.pi / teeth
        for f, r in ((0.0, r_root), (0.18, r_tip), (0.18 + flat * 0.6, r_tip), (0.18 + flat * 0.6 + 0.18, r_root)):
            pts.append((r * math.cos(a + f * w), r * math.sin(a + f * w)))
    return pts


def rounded_rect(w, h, r, n=6, c=(0, 0)):
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90.0 * k / n)
            pts.append((c[0] + cx + r * math.cos(a), c[1] + cy + r * math.sin(a)))
    return pts


def icon_pulley():
    """Flanged HTD pulley with a hub on top: grey flanges and hub, blue teeth."""
    I = Icon()
    bolts = [circle(1.7, 16, (14.2 * math.cos(math.radians(45 + 90 * k)), 14.2 * math.sin(math.radians(45 + 90 * k)))) for k in range(4)]
    I.extrude(circle(20, 64), 0, 2.2, 'grey', holes=[circle(4.2)], order=0)
    I.extrude(toothed(16.6, 14.0, 18), 2.2, 13.5, 'blue', holes=[circle(4.2)], wall_pal='grey', order=1)
    I.extrude(circle(20, 64), 13.5, 15.7, 'grey', holes=[circle(4.2)] + bolts, wall_pal='dark', order=2)
    I.extrude(circle(9.5, 48), 15.7, 22.5, 'grey', holes=[_hexagon(4.6)], wall_pal='dark', order=3)
    return I


def icon_pulley16():
    """16 px: no bolt holes, taller flanges so they still read."""
    I = Icon()
    I.extrude(circle(20, 40), 0, 3, 'grey', order=0)
    I.extrude(toothed(16.4, 13.2, 12), 3, 14, 'blue', wall_pal='grey', order=1)
    I.extrude(circle(20, 40), 14, 17, 'grey', order=2)
    I.extrude(circle(10, 32), 17, 23, 'grey', holes=[_hexagon(5)], wall_pal='dark', order=3)
    return I


def _pulley_parts(I, c, r, z0, z1, base_order):
    """Small flanged pulley for the belt icon: teeth inside the belt, flange and hub above it."""
    I.extrude([(c[0] + x, c[1] + y) for x, y in toothed(r - 0.1, r - 1.5, 12, 0.5)], z0, z1, 'grey',
              order=base_order + c[0] / 100.0)


def icon_belt():
    I = Icon()
    a, b = (-15, 0), (15, 0)
    r1 = 9.0

    def stadium(r):
        pts = [(b[0] + r * math.cos(t), r * math.sin(t)) for t in [math.radians(-90 + 180 * k / 20) for k in range(21)]]
        pts += [(a[0] + r * math.cos(t), r * math.sin(t)) for t in [math.radians(90 + 180 * k / 20) for k in range(21)]]
        return pts
    # Painter's order: far inside wall of the belt, pulley teeth, near side of the belt,
    # then the top flange and hub of each pulley, which sit above the belt.
    I.extrude(stadium(r1 + 2.0), 0.6, 6.4, 'blue', holes=[stadium(r1)], wall_pal='blue', order=0, part='back')
    for c in (a, b):
        _pulley_parts(I, c, r1, 0.6, 6.4, 1)
    I.extrude(stadium(r1 + 2.0), 0.6, 6.4, 'blue', holes=[stadium(r1)], wall_pal='blue', order=2, part='front')
    for c in (a, b):
        I.extrude(circle(r1 + 2.3, 40, c), 6.4, 8.0, 'grey', order=3 + c[0] / 100.0)
        I.extrude(circle(4.6, 28, c), 8.0, 11.5, 'grey', holes=[circle(2.2, 20, c)], wall_pal='dark', order=4 + c[0] / 100.0)
    return I


def gear_outline(r_tip, r_root, teeth, tip_frac=0.30, root_frac=0.30):
    """Trapezoid teeth: flat tip, flat root, straight flanks. Crisp at small sizes."""
    pts = []
    w = 2 * math.pi / teeth
    flank = (1.0 - tip_frac - root_frac) / 2.0
    for k in range(teeth):
        a = k * w
        for f, r in ((0.0, r_root), (flank, r_tip), (flank + tip_frac, r_tip), (2 * flank + tip_frac, r_root)):
            pts.append((r * math.cos(a + f * w), r * math.sin(a + f * w)))
    return pts


def icon_gear():
    I = Icon()
    I.extrude(gear_outline(21, 16.5, 10, 0.34, 0.26), 0, 14, 'blue', holes=[_hexagon(5.6)], wall_pal='blue', chevrons=True)
    return I


def icon_gear16():
    I = Icon()
    I.extrude(gear_outline(21, 15.5, 8, 0.36, 0.24), 0, 13, 'blue', holes=[_hexagon(6)], wall_pal='blue', chevrons=True)
    return I


def _hexagon(r):
    return [(r * math.cos(math.radians(60 * k + 30)), r * math.sin(math.radians(60 * k + 30))) for k in range(6)]


def _inset(poly, t):
    """Convex CCW polygon moved inward by t on every side."""
    n = len(poly)
    lines = []
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        ex, ey = q[0] - p[0], q[1] - p[1]
        L = math.hypot(ex, ey)
        nx, ny = -ey / L, ex / L                      # inward normal for CCW
        lines.append(((p[0] + nx * t, p[1] + ny * t), (ex, ey)))
    out = []
    for i in range(n):
        (p1, d1), (p2, d2) = lines[i - 1], lines[i]
        den = d1[0] * d2[1] - d1[1] * d2[0]
        u = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / den
        out.append((p1[0] + d1[0] * u, p1[1] + d1[1] * u))
    return out


def _arm(L, R, web, corner, z1, hole=4.4, ring=2.8):
    """Lightened arm: two bosses with bearing holes, Warren-truss pockets between them."""
    I = Icon()
    rr = R
    outline = []
    for k in range(25):                                # right end
        t = math.radians(-90 + 180 * k / 24)
        outline.append((L / 2 + rr * math.cos(t), rr * math.sin(t)))
    for k in range(25):                                # left end
        t = math.radians(90 + 180 * k / 24)
        outline.append((-L / 2 + rr * math.cos(t), rr * math.sin(t)))
    xl, xr = -L / 2 + hole + ring + web / 2, L / 2 - hole - ring - web / 2
    yt, yb = rr - web / 2 - web, -rr + web / 2 + web
    xm = 0.0
    tris = [[(xl, yb), (xm, yt), (xl, yt)],
            [(xl, yb), (xr, yb), (xm, yt)],
            [(xm, yt), (xr, yb), (xr, yt)]]
    pockets = [_round_poly(ccw(_inset(ccw(t), web / 2)), corner) for t in tris]
    holes = [circle(hole, 32, (-L / 2, 0)), circle(hole, 32, (L / 2, 0))]
    I.extrude(outline, 0, z1, 'grey', holes=holes + pockets, wall_pal='blue')
    return I


def icon_lighten():
    return _arm(36, 13, 2.0, 1.4, 5.5, hole=4.2, ring=2.4)


def icon_lighten16():
    return _arm(34, 14, 3.6, 2.0, 7, hole=5.2, ring=3.4)


def _round_poly(poly, r, n=5):
    out = []
    k = len(poly)
    for i in range(k):
        p0, p1, p2 = poly[i - 1], poly[i], poly[(i + 1) % k]
        v1 = (p0[0] - p1[0], p0[1] - p1[1])
        v2 = (p2[0] - p1[0], p2[1] - p1[1])
        l1, l2 = math.hypot(*v1), math.hypot(*v2)
        v1 = (v1[0] / l1, v1[1] / l1)
        v2 = (v2[0] / l2, v2[1] / l2)
        ang = math.acos(max(-1, min(1, v1[0] * v2[0] + v1[1] * v2[1])))
        t = r / math.tan(ang / 2)
        a = (p1[0] + v1[0] * t, p1[1] + v1[1] * t)
        b = (p1[0] + v2[0] * t, p1[1] + v2[1] * t)
        for j in range(n + 1):
            u = j / n
            # quadratic bezier approximation through the corner
            out.append(((1 - u) ** 2 * a[0] + 2 * (1 - u) * u * p1[0] + u * u * b[0],
                        (1 - u) ** 2 * a[1] + 2 * (1 - u) * u * p1[1] + u * u * b[1]))
    return out


def icon_hole():
    I = Icon()
    I.extrude(rounded_rect(40, 40, 4), 0, 10, 'grey', holes=[circle(6.5, 40)], wall_pal='blue', order=0)
    I.extrude(rounded_rect(40, 40, 4), 10, 16, 'grey', holes=[circle(11, 48)], wall_pal='blue', order=1)
    return I


def icon_review():
    """A plate with a magnifier over one of its holes."""
    I = Icon()
    I.extrude(rounded_rect(44, 40, 4), 0, 7, 'grey', holes=[circle(4.5, 32, (-12, 9)), circle(4.5, 32, (12, 9)), circle(4.5, 32, (-12, -9))], order=0)

    def glass(lw):
        x, y, _ = proj((8, -4, 7))
        r = 13.0
        a = r * 0.7071
        s = '<path d="M%.2f,%.2fL%.2f,%.2f" stroke="%s" stroke-width="7" stroke-linecap="round"/>' % (x + a + 2, y + a + 2, x + a + 11, y + a + 11, PAL['blue']['line'])
        s += '<circle cx="%.2f" cy="%.2f" r="%.2f" fill="#ffffff" fill-opacity=".82" stroke="%s" stroke-width="4"/>' % (x, y, r, BLUE)
        s += '<path d="M%.2f,%.2fl4,4.500l7.500,-9" fill="none" stroke="%s" stroke-width="3.600" stroke-linecap="round" stroke-linejoin="round"/>' % (x - 5.7, y + .5, PAL['blue']['line'])
        return s, [(x - r - 2, y - r - 2), (x + a + 14.500, y + a + 14.500)]
    I.flat(glass)
    return I


def _angle(R, t, r_out):
    """An L-shaped plate whose inside corner is filled with a blue fillet."""
    I = Icon()
    a, b = 20.0, 20.0 - t                                  # outer size, and where the inside walls stand
    outer = [(-a, -a), (-b, -a), (-b, b), (a, b), (a, a), (-a, a)]
    body = []
    for i, p in enumerate(outer):
        if i == 2:                                         # the inside corner stays square under the blue fillet
            body.append(p)
            continue
        q0, q1 = outer[i - 1], outer[(i + 1) % 6]
        body += _round_poly([q0, p, q1], r_out if i != 5 else r_out * 2.2, 7)[8:16]
    I.extrude(body, 0, 15, 'grey', order=0)
    c = (-b + R, b - R)
    arc = [(c[0] + R * math.cos(math.radians(90 + 90 * k / 16)), c[1] + R * math.sin(math.radians(90 + 90 * k / 16))) for k in range(17)]
    I.extrude([(-b, b)] + arc, 0, 15, 'blue', order=1)
    return I


def icon_smooth():
    return _angle(15, 17, 3.6)


def icon_smooth16():
    return _angle(17, 16, 3.4)


def _flat(draw):
    """Sketch icons are drawn flat (top view) in a 64 box centred on 0."""
    def f(lw):
        s, bb = draw(lw)
        return s, bb
    return f


def icon_ccdist():
    I = Icon()

    def draw(lw):
        r1, r2 = 10, 14
        c1, c2 = (-16, 6), (14, 4)
        s = ''
        for c, r in ((c1, r1), (c2, r2)):
            s += '<circle cx="%.2f" cy="%.2f" r="%.2f" fill="#eef2f5" stroke="%s" stroke-width="LW"/>' % (c[0], c[1], r, SKETCH)
            s += '<circle cx="%.2f" cy="%.2f" r="2.4" fill="%s"/>' % (c[0], c[1], SKETCH)
        y = -16
        s += '<path d="M%.2f,%.2fL%.2f,%.2fM%.2f,%.2fL%.2f,%.2f" stroke="%s" stroke-width="LW"/>' % (c1[0], c1[1] - 3, c1[0], y - 3, c2[0], c2[1] - 3, c2[0], y - 3, BLUE)
        s += '<path d="M%.2f,%.2fL%.2f,%.2f" stroke="%s" stroke-width="LWB"/>' % (c1[0] + 3, y, c2[0] - 3, y, BLUE)
        ah = 5
        s += '<path d="M%.2f,%.2fl%.2f,%.2fl0,%.2fZ" fill="%s"/>' % (c1[0], y, ah, -ah * .55, ah * 1.1, BLUE)
        s += '<path d="M%.2f,%.2fl%.2f,%.2fl0,%.2fZ" fill="%s"/>' % (c2[0], y, -ah, -ah * .55, ah * 1.1, BLUE)
        s += '<path d="M%.2f,%.2fL%.2f,%.2f" stroke="%s" stroke-width="LW" stroke-dasharray="3 2"/>' % (c1[0], c1[1], c2[0], c2[1], SKETCH)
        return s, [(c1[0] - r1, y - 6), (c2[0] + r2, c2[1] + r2)]
    I.flat(draw)
    return I


def _bolt(n, r_hole, r_pcd, ring):
    def draw(lw):
        s = '<circle cx="0" cy="0" r="25" fill="#eef2f5" stroke="%s" stroke-width="LW"/>' % SKETCH
        s += '<circle cx="0" cy="0" r="%.1f" fill="none" stroke="%s" stroke-width="LW" stroke-dasharray="2.6 2.2"/>' % (r_pcd, SKETCH)
        s += '<circle cx="0" cy="0" r="%.1f" fill="#ffffff" stroke="%s" stroke-width="LW"/>' % (ring, SKETCH)
        for k in range(n):
            a = math.radians(90 + 360.0 / n * k)
            x, y = r_pcd * math.cos(a), r_pcd * math.sin(a)
            s += '<circle cx="%.2f" cy="%.2f" r="%.2f" fill="%s" stroke="#1a62a0" stroke-width="LW"/>' % (x, y, r_hole, BLUE)
        return s, [(-25, -25), (25, 25)]
    I = Icon()
    I.flat(draw)
    return I


def icon_bolt():
    return _bolt(6, 2.9, 16.5, 7)


def icon_bolt16():
    return _bolt(4, 4.2, 15.5, 6.5)


ICONS = {
    'pulley': icon_pulley,
    'belt': icon_belt,
    'gear': icon_gear,
    'lighten': icon_lighten,
    'hole': icon_hole,
    'review': icon_review,
    'smooth': icon_smooth,
    'ccdist': icon_ccdist,
    'bolt': icon_bolt,
}


def svg_for(name, size):
    fn = globals().get('icon_%s16' % name) if size == 16 else None
    return (fn or ICONS[name])().svg(size)


# Pulley, Belt, Gear, Lighten and Centre Distance come from the approved art sheet; Standoff from its own
# approved card (resources/icons_src/art/standoff-card.png, see tools/icons_from_art.py)
# (tools/icons_from_art.py). This script draws only what is listed here; None = every size.
OUTPUT = {'hole': None, 'review': None, 'smooth': None, 'bolt': None, 'ccdist': ['16x16.png']}

SIZES = [(16, '16x16.png'), (32, '16x16@2x.png'), (32, '32x32.png'), (64, '32x32@2x.png'), (64, '64x64.png'), (128, '64x64@2x.png')]


def main():
    out_svg = os.path.join(ROOT, 'resources', 'icons_src')
    os.makedirs(out_svg, exist_ok=True)
    jobs = []
    for name, only in OUTPUT.items():
        d = os.path.join(ROOT, 'resources', name)
        os.makedirs(d, exist_ok=True)
        for px, fn in SIZES:
            if only and fn not in only:
                continue
            design = 16 if fn.startswith('16') else 32 if fn.startswith('32') else 64
            svg = svg_for(name, design)
            svg = svg.replace('width="%d" height="%d"' % (design, design), 'width="%d" height="%d"' % (px, px), 1)
            p = os.path.join(out_svg, '%s_%s.svg' % (name, fn[:-4]))
            with open(p, 'w') as f:
                f.write(svg)
            jobs.append((p, os.path.join(d, fn), px))
    _render(jobs)
    print('wrote', len(jobs), 'icon files')


def _render(jobs):
    import json
    import subprocess
    import tempfile
    js = r"""
const {chromium}=require('playwright');const fs=require('fs');
(async()=>{const jobs=JSON.parse(fs.readFileSync(process.argv[2]));const b=await chromium.launch();
const p=await b.newPage({deviceScaleFactor:1});
for(const [svg,png,px] of jobs){await p.setViewportSize({width:px,height:px});
await p.setContent('<html><body style="margin:0;background:transparent">'+fs.readFileSync(svg,'utf8')+'</body></html>');
await p.locator('svg').screenshot({path:png,omitBackground:true});}
await b.close();})();
"""
    with tempfile.TemporaryDirectory() as t:
        jf = os.path.join(t, 'jobs.json')
        with open(jf, 'w') as f:
            json.dump(jobs, f)
        sf = os.path.join(t, 'r.js')
        with open(sf, 'w') as f:
            f.write(js)
        env = dict(os.environ, NODE_PATH=subprocess.run(['npm', 'root', '-g'], capture_output=True, text=True).stdout.strip())
        subprocess.run(['node', sf, jf], check=True, env=env)


if __name__ == '__main__':
    main()
