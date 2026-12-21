"""Timing belt geometry: pitch path solver, band loops and tooth profiles.

Ported from the Onshape "Belt Gen V2" handoff. One path solver serves every layout,
and every belt type has its own tooth, so the per-layout bugs of the original cannot occur.
"""
import math
from .geom import TAU, dist, norm, fillet_polygon, transform_segs

# pitch, pitch line -> land, land -> back, tip -> back, tooth dia, flank dia, flank offset
PROFILES = {
    'HTD 5mm': dict(kind='htd', pitch=5.0, po=0.57, bd=1.74, tbd=3.8, td=3.05),
    'HTD 3mm': dict(kind='htd', pitch=3.0, po=0.381, bd=1.18, tbd=2.4, td=1.78),
    'GT2 3mm': dict(kind='gt2', pitch=3.0, po=0.381, bd=1.26, tbd=2.4, td=1.7, td2=3.04, tdo=0.61),
    'GT2 2mm': dict(kind='gt2', pitch=2.0, po=0.254, bd=0.63, tbd=1.38, td=1.11, td2=2.0, tdo=0.4),
    'XL':      dict(kind='xl', pitch=5.08, po=0.254, bd=1.016, tbd=2.286),
}


class BeltError(ValueError):
    pass


def toothed(x, y, teeth, profile):
    return (x, y, teeth * PROFILES[profile]['pitch'] / TAU)


def idler(x, y, dia, profile):
    p = PROFILES[profile]
    return (x, y, -(dia / 2.0 + p['bd'] - p['po']))


def solve(wheels):
    """wheels: (x, y, signed pitch radius) in clockwise belt order. Radius < 0 marks a back-side idler.
    Returns (pieces, pitch_length). pieces alternate ('arc', (cx, cy), R, start, sweep) and ('line', p, q)."""
    n = len(wheels)
    if n < 2:
        raise BeltError('A belt needs at least two wheels.')
    th = []
    for i in range(n):
        (x1, y1, r1), (x2, y2, r2) = wheels[i], wheels[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1
        d = math.hypot(dx, dy)
        if d < 1e-9 or abs(r1 - r2) >= d:
            raise BeltError('Wheels %d and %d overlap, so no belt span fits between them.' % (i + 1, (i + 1) % n + 1))
        th.append(math.atan2(dy, dx) - math.asin((r1 - r2) / d))
    pt = lambda w, t: (w[0] - w[2] * math.sin(t), w[1] + w[2] * math.cos(t))
    pieces, length, total = [], 0.0, 0.0
    for i in range(n):
        w, tin, tout = wheels[i], th[i - 1], th[i]
        sweep = -((tin - tout) % TAU) if w[2] > 0 else (tout - tin) % TAU
        if abs(sweep) > math.radians(345):
            raise BeltError('The belt does not touch wheel %d in this layout. Move or remove it.' % (i + 1))
        start = tin + (math.pi / 2 if w[2] > 0 else -math.pi / 2)
        pieces.append(('arc', (w[0], w[1]), abs(w[2]), start, sweep))
        length += abs(w[2] * sweep)
        total += sweep
        p, q = pt(w, tout), pt(wheels[(i + 1) % n], tout)
        pieces.append(('line', p, q))
        length += dist(p, q)
    if abs(total + TAU) > 1e-6:
        raise BeltError('This wheel order does not make one clean loop. Check positions and order.')
    return pieces, length


def _offset_loop(pieces, off):
    """Offset the pitch loop by `off` toward the pulley side (right of travel). Returns closed segs."""
    arcs = []
    for p in pieces:
        if p[0] != 'arc':
            continue
        _, c, R, start, sweep = p
        # travelling clockwise (sweep < 0) the centre is on the right, so the radius shrinks
        Ro = R - off if sweep < 0 else R + off
        if Ro <= 1e-6:
            raise BeltError('A wheel is too small for this belt.')
        f = lambda a: (c[0] + Ro * math.cos(a), c[1] + Ro * math.sin(a))
        arcs.append((f(start), f(start + sweep / 2.0), f(start + sweep), abs(Ro * sweep)))
    segs = []
    for i, (a, m, b, ln) in enumerate(arcs):
        if ln > 1e-6:
            segs.append(('A', a, m, b))
        nxt = arcs[(i + 1) % len(arcs)][0]
        segs.append(('L', b if ln > 1e-6 else a, nxt))
    return segs


def _point_at(pieces, s):
    """Point and unit travel direction at arc length s along the pitch loop."""
    for p in pieces:
        if p[0] == 'arc':
            _, c, R, start, sweep = p
            ln = abs(R * sweep)
            if s <= ln:
                a = start + sweep * (s / ln if ln > 0 else 0)
                sg = 1.0 if sweep > 0 else -1.0
                return (c[0] + R * math.cos(a), c[1] + R * math.sin(a)), (-sg * math.sin(a), sg * math.cos(a))
        else:
            _, a, b = p
            ln = dist(a, b)
            if s <= ln:
                t = norm(b[0] - a[0], b[1] - a[1])
                return (a[0] + t[0] * s, a[1] + t[1] * s), t
        s -= ln
    return _point_at(pieces, 0.0)


def tooth_profile(profile):
    """Closed tooth outline in the belt frame: u along the belt, v from the back face toward the pulleys.
    The base is buried in the band so the join is always solid. Root fillets are part of the outline."""
    P = PROFILES[profile]
    bd, tbd, kind = P['bd'], P['tbd'], P['kind']
    rf = 0.06 * P['pitch']
    mir = lambda p: (-p[0], p[1])
    if kind == 'htd':
        hw = P['td'] / 2.0
        v0, vc = tbd - P['td'], tbd - hw
        c = (hw + rf, bd + rf)
        s = math.sqrt(0.5)
        right = [('L', (hw + rf, v0), (hw + rf, bd)),
                 ('A', (hw + rf, bd), (c[0] - rf * s, c[1] - rf * s), (hw, bd + rf)),
                 ('L', (hw, bd + rf), (hw, vc))]
        tip = ('A', (hw, vc), (0.0, tbd), (-hw, vc))
    elif kind == 'gt2':
        r, R, o = P['td'] / 2.0, P['td2'] / 2.0, P['tdo']
        v0, vc = tbd - P['td'], tbd - r
        cf = (-o, vc - math.sqrt(max((R - r) ** 2 - o * o, 0.0)))        # flank centre, exactly tangent to the tip
        ct = (0.0, vc)
        d = norm(ct[0] - cf[0], ct[1] - cf[1])
        pt = (ct[0] + r * d[0], ct[1] + r * d[1])                        # flank meets tip
        uf = cf[0] + math.sqrt((R + rf) ** 2 - (bd + rf - cf[1]) ** 2)   # root fillet centre
        cfil = (uf, bd + rf)
        d2 = norm(cfil[0] - cf[0], cfil[1] - cf[1])
        pf = (cf[0] + R * d2[0], cf[1] + R * d2[1])                      # fillet meets flank
        m1 = norm((uf - cfil[0]) + (pf[0] - cfil[0]), (bd - cfil[1]) + (pf[1] - cfil[1]))
        m2 = norm((pf[0] - cf[0]) + (pt[0] - cf[0]), (pf[1] - cf[1]) + (pt[1] - cf[1]))
        right = [('L', (uf, v0), (uf, bd)),
                 ('A', (uf, bd), (cfil[0] + rf * m1[0], cfil[1] + rf * m1[1]), pf),
                 ('A', pf, (cf[0] + R * m2[0], cf[1] + R * m2[1]), pt)]
        tip = ('A', pt, (0.0, tbd), mir(pt))
    else:                                                                # XL trapezoid
        h = tbd - bd
        tw = 1.27 / 2.0
        bw = tw + h * math.tan(math.radians(25.0))
        ext, v0 = bw + 1.0, bd - 0.5
        verts = [(-ext, v0), (ext, v0), (ext, bd), (bw, bd), (tw, tbd), (-tw, tbd), (-bw, bd), (-ext, bd)]
        return fillet_polygon(verts, [0, 0, 0, 0.25, 0.381, 0.381, 0.25, 0])
    left = []
    for s_ in reversed(right):
        if s_[0] == 'L':
            left.append(('L', mir(s_[2]), mir(s_[1])))
        else:
            left.append(('A', mir(s_[3]), mir(s_[2]), mir(s_[1])))
    base = ('L', left[-1][2], right[0][1])
    return right + [tip] + left + [base]


def validate_wheels(profile, wheels):
    if profile not in PROFILES:
        raise BeltError('Choose a belt profile from the list.')
    pitch = PROFILES[profile]['pitch']
    seen = []
    for kind, x, y, size in wheels:
        if not all(math.isfinite(v) for v in (x,y,size)) or size <= 0:
            raise BeltError('Use a positive tooth count or idler diameter and check the wheel positions.')
        r = size*pitch/TAU - PROFILES[profile]['po'] if kind == 'P' else size/2
        # A third pulley can be visited twice when both belt runs wrap it.
        if kind == 'P' and (x,y,r) in seen and len(wheels)>=4 and (kind,x,y,size)==wheels[-1] and (kind,x,y,size) in wheels[1:-1]:
            continue
        for a,b,other in seen:
            if math.hypot(x-a,y-b) < r+other-1e-7:
                raise BeltError('Two wheels overlap. Move their centers at least %.2f mm apart or use smaller wheels.' % (math.ceil((r+other)*100)/100))
        seen.append((x,y,r))


def build(profile, wheels, teeth=None, with_teeth=True, groove=math.pi / 2):
    """wheels: list of ('P', x, y, teeth) or ('I', x, y, diameter), clockwise.
    groove: direction (radians) of any tooth groove on wheel 1; a belt tooth is put there. KTools pulleys have one at +Y.
    Returns a dict with the band loops, the tooth outlines and a length report."""
    P = PROFILES[profile]
    validate_wheels(profile, wheels)
    ws = [toothed(w[1], w[2], w[3], profile) if w[0] == 'P' else idler(w[1], w[2], w[3], profile) for w in wheels]
    pieces, length = solve(ws)
    exact = length / P['pitch']
    n = int(teeth) if teeth else int(round(exact))
    if with_teeth and n > 5000:
        raise BeltError('This would draw more than 5,000 teeth. Turn off Model the teeth or check the distance units.')
    if n < 3:
        raise BeltError('The belt is too short.')
    spacing = length / n
    land = _offset_loop(pieces, P['po'])
    back = _offset_loop(pieces, P['po'] - P['bd'])
    _, _, R0, start, sweep = pieces[0]
    # arc length from the path start to the groove nearest the middle of the wrap, so a spacing error splits evenly
    first, mid = (groove - start) * R0 * (1.0 if sweep > 0 else -1.0), abs(R0 * sweep) / 2.0
    first = mid + (first - mid + P['pitch'] / 2.0) % P['pitch'] - P['pitch'] / 2.0
    tooth_list = []
    if with_teeth:
        base = tooth_profile(profile)
        shift = P['bd'] - P['po']
        for k in range(n):
            (px, py), (tx, ty) = _point_at(pieces, (first + k * spacing) % length)
            nx, ny = ty, -tx                                             # pulley side is right of travel
            fn = lambda q, px=px, py=py, tx=tx, ty=ty, nx=nx, ny=ny: (
                px + q[0] * tx + (q[1] - shift) * nx, py + q[0] * ty + (q[1] - shift) * ny)
            tooth_list.append(transform_segs(base, fn))
    warnings = []
    err = spacing - P['pitch']
    if abs(err) > 0.01:
        warnings.append('Tooth spacing is %.3f mm, not the %.2f mm pitch: this path is %.2f teeth long. '
                        'Change the centre distance or use "Fit centre distance".' % (spacing, P['pitch'], exact))
    return dict(back=back, land=land, teeth=tooth_list, pieces=pieces, length=length,
                exact_teeth=exact, teeth_count=n, spacing=spacing, first=first, warnings=warnings)


def mesh_turn(result, wheel, teeth, groove):
    """Smallest turn (radians, anticlockwise positive) that brings a groove of a toothed wheel under the belt teeth.
    wheel: its position in the wheel list. groove: direction of any of its grooves."""
    s = sum(abs(p[2] * p[4]) if p[0] == 'arc' else dist(p[1], p[2]) for p in result['pieces'][:2 * wheel])
    _, _, R, start, sweep = result['pieces'][2 * wheel]
    k = round((s + abs(R * sweep) / 2.0 - result['first']) / result['spacing'])   # belt tooth nearest mid-wrap
    tooth = start + (result['first'] + k * result['spacing'] - s) / R * (1.0 if sweep > 0 else -1.0)
    step = TAU / teeth
    return (tooth - groove + step / 2.0) % step - step / 2.0


def fit_c2c(profile, make_wheels, teeth, lo, hi):
    """Find the centre distance that makes the path exactly `teeth` pitches long.
    make_wheels(c2c) returns the wheel list. Returns the centre distance, or raises BeltError."""
    P = PROFILES[profile]
    target = teeth * P['pitch']

    def f(c):
        try:
            ws = [toothed(w[1], w[2], w[3], profile) if w[0] == 'P' else idler(w[1], w[2], w[3], profile)
                  for w in make_wheels(c)]
            return solve(ws)[1] - target
        except BeltError:
            return None
    pts = [(lo + (hi - lo) * i / 200.0) for i in range(201)]
    prev = None
    for c in pts:
        v = f(c)
        if v is None:
            prev = None
            continue
        if prev is not None and prev[1] <= 0.0 <= v:
            a, b = prev[0], c
            for _ in range(60):
                m = 0.5 * (a + b)
                fm = f(m)
                if fm is None:
                    break
                if fm > 0:
                    b = m
                else:
                    a = m
            return 0.5 * (a + b)
        prev = (c, v)
    raise BeltError('No centre distance between %.0f and %.0f mm fits a %d tooth belt.' % (lo, hi, teeth))


def layout(config, both_sides, c2c, p1, p2, p3=None, i1=None, i2=None):
    """Wheel list for the handoff layouts. X and Y of extra wheels are measured from pulley 1.
    p3 = (teeth, x, y); i1, i2 = (dia, x, y). Result is origin-centred like the Onshape sketch."""
    if not math.isfinite(c2c) or c2c <= 0:
        raise BeltError('Enter a center distance greater than zero.')
    if config.startswith('3') and p3 and (p3[1],p3[2]) in ((0,0),(c2c,0)):
        raise BeltError('Pulley 3 is on top of another pulley. Change its X or Y position.')
    h = c2c / 2.0
    P1, P2 = ('P', -h, 0.0, p1), ('P', h, 0.0, p2)
    I1 = ('I', i1[1] - h, i1[2], i1[0]) if i1 else None
    I2 = ('I', i2[1] - h, i2[2], i2[0]) if i2 else None
    P3 = ('P', p3[1] - h, p3[2], p3[0]) if p3 else None
    order = {
        '2 Pulleys': [P1, P2],
        '2 Pulleys 1 Idler': [P1, I1, P2],
        '2 Pulleys 2 Idlers': [P1, I1, I2, P2],
        '3 Pulleys': [P1, P3, P2],
        '3 Pulleys 1 Idler': [P1, I1, P3, P2],
        '3 Pulleys 2 Idlers': [P1, I1, P3, I2, P2],
    }[config]
    if both_sides and config.startswith('3'):
        order = order + [P3]
    if any(w is None for w in order):
        raise BeltError('This layout needs values for every wheel it uses.')
    return order

LAYOUTS = ['2 Pulleys', '2 Pulleys 1 Idler', '2 Pulleys 2 Idlers', '3 Pulleys', '3 Pulleys 1 Idler', '3 Pulleys 2 Idlers']
