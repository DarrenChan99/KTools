"""Herringbone (double helical) gear geometry.

The transverse tooth outline is computed here in closed form; the Fusion layer sweeps
one half with a twist and mirrors it, so the two halves always have opposite hands.

All lengths in mm, angles in degrees at the interface.
"""
import math
from .geom import TAU


class GearError(ValueError):
    pass


def _rot(p, a):
    c, s = math.cos(a), math.sin(a)
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)


def _inv(a):
    return math.tan(a) - a


def params(module, teeth, helix=30.0, pressure=20.0, shift=0.0, backlash=0.1, clearance=0.25):
    """Basic dimensions of one gear. module is the normal module, helix the helix angle."""
    if teeth < 6:
        raise GearError('Use at least 6 teeth.')
    if module <= 0:
        raise GearError('Enter a module greater than zero.')
    if not 0 <= helix < 45:
        raise GearError('Keep the helix angle between 0 and 45 degrees.')
    b = math.radians(helix)
    an = math.radians(pressure)
    mt = module / math.cos(b)
    at = math.atan(math.tan(an) / math.cos(b))
    r = teeth * mt / 2.0
    rb = r * math.cos(at)
    ra = r + module * (1.0 + shift)
    rf = r - module * (1.0 + clearance - shift)
    return dict(module=module, teeth=teeth, helix=helix, pressure=pressure, mt=mt, at=at, r=r, rb=rb,
                ra=ra, rf=rf, shift=shift, backlash=backlash, clearance=clearance,
                od=2 * ra, root_d=2 * rf, pitch_d=2 * r)


def centre_distance(module, z1, z2, helix=30.0):
    return module * (z1 + z2) / (2.0 * math.cos(math.radians(helix)))


def twist(p, half_width):
    """Rotation in degrees of the transverse section over half the face width."""
    return math.degrees(half_width * math.tan(math.radians(p['helix'])) / p['r'])


def _flank_point(p, base_ang, rr):
    alpha = math.acos(min(1.0, p['rb'] / rr))
    psi = base_ang - _inv(alpha)
    return (rr * math.cos(psi), rr * math.sin(psi))


def _base_angle(p):
    """Polar angle of the upper flank (tooth centred on +X) where it leaves the base circle."""
    s = math.pi * p['mt'] / 2.0
    s += 2 * p['shift'] * p['module'] * math.tan(math.radians(p['pressure'])) / math.cos(math.radians(p['helix']))
    s -= p['backlash'] / 2.0
    return s / (2.0 * p['r']) + _inv(p['at'])


def _fillet(p, base_ang, rf_r):
    """Root fillet joining the upper flank to the root circle.

    Returns (r_start, segs) where r_start is the radius at which the involute begins and
    segs run from that point down to the root circle (radial line and/or arc).
    """
    rb, rf, ra = p['rb'], p['rf'], p['ra']
    rc = rf + rf_r
    # Case 1: the involute leaves the base circle above the fillet: a radial line (the involute's
    # own tangent at the base circle) carries the flank down to a fillet tangent to it.
    if rf_r > 0 and math.sqrt(max(rc * rc - rf_r * rf_r, 0.0)) <= rb:
        a0 = base_ang
        dang = math.asin(rf_r / rc)
        c = (rc * math.cos(a0 + dang), rc * math.sin(a0 + dang))
        tl = math.sqrt(rc * rc - rf_r * rf_r)
        p_line = (tl * math.cos(a0), tl * math.sin(a0))
        p_root = (rf * math.cos(a0 + dang), rf * math.sin(a0 + dang))
        segs = []
        if rb - tl > 1e-4:
            segs.append(('L', (rb * math.cos(a0), rb * math.sin(a0)), p_line))
        return rb, segs + [_arc(c, rf_r, p_line, p_root)]
    if rf_r <= 0:
        r0 = max(rb, rf)
        q = _flank_point(p, base_ang, r0)
        a = math.atan2(q[1], q[0])
        segs = [] if r0 - rf < 1e-4 else [('L', q, (rf * math.cos(a), rf * math.sin(a)))]
        return r0, segs
    # Case 2: fillet tangent to the involute itself.
    def centre(rr):
        q = _flank_point(p, base_ang, rr)
        q2 = _flank_point(p, base_ang, rr + 1e-5)
        t = (q2[0] - q[0], q2[1] - q[1])
        L = math.hypot(*t)
        n = (-t[1] / L, t[0] / L)
        if n[0] * -q[1] + n[1] * q[0] < 0:
            n = (-n[0], -n[1])
        return q, (q[0] + rf_r * n[0], q[1] + rf_r * n[1])
    lo, hi = max(rb, rf) + 1e-6, ra
    g = lambda rr: math.hypot(*centre(rr)[1]) - rc
    if g(lo) > 0 or g(hi) < 0:
        r0 = max(rb, rf)
        q = _flank_point(p, base_ang, r0)
        a = math.atan2(q[1], q[0])
        return r0, ([] if r0 - rf < 1e-4 else [('L', q, (rf * math.cos(a), rf * math.sin(a)))])
    for _ in range(60):
        mid = (lo + hi) / 2
        if g(mid) < 0:
            lo = mid
        else:
            hi = mid
    q, c = centre(hi)
    pr = (c[0] * rf / rc, c[1] * rf / rc)
    return hi, [_arc(c, rf_r, q, pr)]


def _arc(c, r, a, b):
    t0 = math.atan2(a[1] - c[1], a[0] - c[0])
    t1 = math.atan2(b[1] - c[1], b[0] - c[0])
    d = (t1 - t0 + math.pi) % TAU - math.pi
    tm = t0 + d / 2
    return ('A', a, (c[0] + r * math.cos(tm), c[1] + r * math.sin(tm)), b)


def outline(p, fillet=None, n_inv=10):
    """Closed outline of the whole gear as KTools segs, counter-clockwise.

    Each tooth: involute flanks as fitted splines, a tip arc, root fillets and a root arc.
    """
    z = p['teeth']
    pitch_ang = TAU / z
    base_ang = _base_angle(p)
    rf_r = p['module'] * 0.38 if fillet is None else fillet
    # keep the fillet small enough to fit in the space between teeth
    q0 = _flank_point(p, base_ang, max(p['rb'], p['rf']))
    half_space = pitch_ang / 2.0 - math.atan2(q0[1], q0[0])
    if half_space <= 0:
        raise GearError('The teeth overlap at the root. Use more teeth or reduce the shift.')
    rf_r = max(0.0, min(rf_r, p['rf'] * math.sin(half_space) / (1 + math.sin(half_space)) * 0.95))
    r0, down = _fillet(p, base_ang, rf_r)
    ra = p['ra']
    flank = [_flank_point(p, base_ang, r0 + (ra - r0) * (k / n_inv) ** 1.3) for k in range(n_inv + 1)]
    if flank[-1][1] <= 1e-3:
        raise GearError('The tooth comes to a point before the tip. Reduce the shift or the backlash.')

    def mirror(q):
        return (q[0], -q[1])

    up = [('S', list(reversed(flank)), False)] + down     # tip -> root, +Y side
    dn = []
    for s in reversed(up):                                  # root -> tip, -Y side
        if s[0] == 'S':
            dn.append(('S', [mirror(q) for q in reversed(s[1])], False))
        elif s[0] == 'L':
            dn.append(('L', mirror(s[2]), mirror(s[1])))
        else:
            dn.append(('A', mirror(s[3]), mirror(s[2]), mirror(s[1])))
    tip = ('A', mirror(flank[-1]), (ra, 0.0), flank[-1])
    end_up = up[-1][-1] if up[-1][0] != 'S' else up[-1][1][-1]
    rf = math.hypot(*end_up)
    a1 = math.atan2(end_up[1], end_up[0])
    a2 = pitch_ang - a1
    period = dn + [tip] + up
    if a2 - a1 > 1e-5:
        am = (a1 + a2) / 2
        period.append(('A', end_up, (rf * math.cos(am), rf * math.sin(am)), (rf * math.cos(a2), rf * math.sin(a2))))
    segs = []
    for k in range(z):
        a = k * pitch_ang
        for s in period:
            if s[0] == 'S':
                segs.append(('S', [_rot(q, a) for q in s[1]], False))
            else:
                segs.append((s[0],) + tuple(_rot(q, a) for q in s[1:]))
    return segs


def check(a):
    """Validate a herringbone request. a: dict with module, teeth, helix, width, bore, bore_type, tol,
    mate (bool), mate_teeth. Returns (warnings, info)."""
    p = params(a['module'], a['teeth'], a['helix'], a.get('pressure', 20.0), a.get('shift', 0.0), a.get('backlash', 0.1))
    if a['width'] <= 0:
        raise GearError('Enter a face width greater than zero.')
    warn = []
    info = dict(od=p['od'], pitch_d=p['pitch_d'], root_d=p['root_d'], twist=twist(p, a['width'] / 2.0))
    bore = a.get('bore', 0) + a.get('tol', 0)
    span = bore if a.get('bore_type') != 'Hex' else bore * 2 / math.sqrt(3)
    if bore > 0 and span / 2 > p['rf'] - 1.5 * a['module']:
        raise GearError('The bore is too large for this gear. Keep at least %.1f mm of material under the teeth.' % (1.5 * a['module']))
    if a.get('mount') and a['mount'] != 'None':
        if 8 * math.sqrt(2) + 2.2 > p['rf'] - a['module']:
            warn.append('The 16 mm mounting holes break into the tooth roots. Use more teeth or turn the holes off.')
    if a['teeth'] < 17 and a.get('shift', 0.0) <= 0:
        warn.append('Fewer than 17 teeth may undercut. A positive shift of about 0.3 helps.')
    if info['twist'] > 0.6 * 360.0 / a['teeth'] * 2:
        warn.append('Large twist for this width. Reduce the helix angle if the print sags.')
    if a.get('mate'):
        q = params(a['module'], a['mate_teeth'], a['helix'], a.get('pressure', 20.0), 0.0, a.get('backlash', 0.1))
        info['mate_od'] = q['od']
        info['centre'] = centre_distance(a['module'], a['teeth'], a['mate_teeth'], a['helix'])
        info['ratio'] = a['mate_teeth'] / float(a['teeth'])
    return warn, info


def mate_phase(z2):
    """Rotation in degrees for a mating gear placed on +X so a tooth space faces the first gear."""
    return 180.0 - 180.0 / z2
