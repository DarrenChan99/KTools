"""HTD pulley geometry in closed form, following the Onshape "HTD Pulley" handoff.

The Onshape tooth sketch is a constraint system. Here the same construction is solved
directly, so there is no sketch solver that could pick a wrong tangent branch.
"""
import math
from .geom import TAU, norm, dist

PROFILES = {
    # b is twice the pitch line offset. The handoff used the 5 mm value for both profiles,
    # which makes 3 mm pulleys about 0.38 mm undersized, so 3 mm uses 2 x 0.381 here.
    'HTD 5mm': dict(pitch=5.0, b=1.14353, tooth_dia=3.05, tooth_h=2.06, valley=0.86),
    'HTD 3mm': dict(pitch=3.0, b=0.762, tooth_dia=1.78, tooth_h=1.22, valley=0.54),
}
EXPANSION = 1.1
COMPRESSION = 0.03


class PulleyError(ValueError):
    pass


def _rot(p, a):
    c, s = math.cos(a), math.sin(a)
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)


def groove(profile, teeth, expansion=EXPANSION, compression=COMPRESSION):
    """Solve one tooth groove centred on +Y. Returns a dict of the key points (right-hand side)."""
    P = PROFILES[profile]
    D, H = P['tooth_dia'], P['tooth_h']
    Ro = (P['pitch'] * teeth / math.pi - P['b']) / 2.0
    Rr = Ro - H * (1.0 - compression)
    rho = D * expansion / 2.0
    cy = Rr + D / 2.0 * (expansion - compression)        # tooth circle centre (0, cy)
    G = (0.0, D)                                         # the flank line passes through this point

    def chase(phi):
        """Given the angle of the flank end on the outside circle, rebuild the flank and return its new end angle."""
        Em = (-Ro * math.sin(phi), Ro * math.cos(phi))   # mirrored flank end
        td = (Em[1] / Ro, -Em[0] / Ro)                   # tangent to the outside circle, pointing +x
        ex, ey = Em[0], Em[1] - cy
        b = ex * td[0] + ey * td[1]
        disc = b * b - (ex * ex + ey * ey - rho * rho)
        if disc < 0:
            return None
        t1 = -b - math.sqrt(disc)                        # first crossing of the tooth circle
        end = (Em[0] + (t1 + rho) * td[0], Em[1] + (t1 + rho) * td[1])
        S = (end[0] - (H - rho) * Em[0] / Ro, end[1] - (H - rho) * Em[1] / Ro)   # shifted circle centre
        gx, gy = S[0] - G[0], S[1] - G[1]
        L = math.hypot(gx, gy)
        if L <= rho:
            return None
        al = math.asin(rho / L)
        ux, uy = gx / L, gy / L
        u = (ux * math.cos(al) + uy * math.sin(al), -ux * math.sin(al) + uy * math.cos(al))   # right-hand tangent
        T = (G[0] + math.sqrt(L * L - rho * rho) * u[0], G[1] + math.sqrt(L * L - rho * rho) * u[1])
        bb = G[0] * u[0] + G[1] * u[1]
        dd = bb * bb - (G[0] ** 2 + G[1] ** 2 - Ro * Ro)
        if dd < 0:
            return None
        t = -bb + math.sqrt(dd)
        E = (G[0] + t * u[0], G[1] + t * u[1])
        return math.atan2(E[0], E[1]), E, T, S, u

    nominal = D / (2.0 * Ro)
    prev = None
    root = None
    for i in range(1, 241):
        phi = nominal * (0.25 + 2.75 * i / 240.0)
        r = chase(phi)
        if r is None:
            prev = None
            continue
        g = r[0] - phi
        if prev is not None and (prev[1] > 0) != (g > 0):
            a, b = prev[0], phi
            ga = prev[1]
            for _ in range(80):
                m = 0.5 * (a + b)
                rm = chase(m)
                gm = rm[0] - m
                if (gm > 0) == (ga > 0):
                    a, ga = m, gm
                else:
                    b = m
            root = chase(0.5 * (a + b))
            break
        prev = (phi, g)
    if root is None:
        raise PulleyError('The tooth shape cannot be built for %d teeth. Use more teeth.' % teeth)
    _, E, T, S, u = root
    # valley arc: through T (tangent to the flank there) and through A, where the tooth circle meets the root circle
    ya = (Rr * Rr + cy * cy - rho * rho) / (2.0 * cy)
    xa2 = Rr * Rr - ya * ya
    if xa2 <= 0:
        raise PulleyError('The tooth shape cannot be built for %d teeth. Use more teeth.' % teeth)
    A = (math.sqrt(xa2), ya)
    nx, ny = norm(S[0] - T[0], S[1] - T[1])              # centre lies along this normal from T
    ax, ay = A[0] - T[0], A[1] - T[1]
    den = 2.0 * (ax * nx + ay * ny)
    if abs(den) < 1e-12:
        raise PulleyError('Degenerate tooth shape.')
    rv = (ax * ax + ay * ay) / den
    Cv = (T[0] + rv * nx, T[1] + rv * ny)
    return dict(Ro=Ro, Rr=Rr, E=E, T=T, A=A, S=S, u=u, Cv=Cv, rv=abs(rv), tooth_c=(0.0, cy), rho=rho)


def outline(profile, teeth, fillet=None):
    """Closed outline of the toothed section as lines and arcs, plus the solved dimensions."""
    if teeth < 9:
        raise PulleyError('Use at least 9 teeth.')
    P = PROFILES[profile]
    g = groove(profile, teeth)
    Ro, Rr, T, A, u, Cv, rv = g['Ro'], g['Rr'], g['T'], g['A'], g['u'], g['Cv'], g['rv']
    rf = P['valley'] / 2.0 if fillet is None else fillet
    step = TAU / teeth
    n = (u[1], -u[0])                                    # points into the pulley tooth, away from the groove
    G = (0.0, P['tooth_dia'])
    F1 = F2 = Cf = None
    while rf > 0.02:
        ox, oy = G[0] + n[0] * rf, G[1] + n[1] * rf
        b = ox * u[0] + oy * u[1]
        dd = b * b - (ox * ox + oy * oy - (Ro - rf) ** 2)
        if dd > 0:
            t = -b + math.sqrt(dd)
            Cf = (ox + t * u[0], oy + t * u[1])
            F2 = (Cf[0] - n[0] * rf, Cf[1] - n[1] * rf)
            F1 = (Cf[0] * Ro / (Ro - rf), Cf[1] * Ro / (Ro - rf))
            ok_land = math.atan2(F1[0], F1[1]) < step / 2.0 - 1e-4          # leave some land at the outside diameter
            ok_flank = (F2[0] - T[0]) * u[0] + (F2[1] - T[1]) * u[1] > 1e-4  # fillet starts above the valley arc
            if ok_land and ok_flank:
                break
        rf *= 0.8
        F1 = None
    if F1 is None:
        raise PulleyError('The teeth are too close together to round. Use more teeth.')
    mir = lambda p: (-p[0], p[1])
    mid = lambda c, r, a, b: (lambda d: (c[0] + r * d[0], c[1] + r * d[1]))(norm(a[0] + b[0] - 2 * c[0], a[1] + b[1] - 2 * c[1]))
    base = [
        ('A', mir(F1), mir(mid(Cf, rf, F1, F2)), mir(F2)),
        ('L', mir(F2), mir(T)),
        ('A', mir(T), mir(mid(Cv, rv, T, A)), mir(A)),
        ('A', mir(A), (0.0, Rr), A),
        ('A', A, mid(Cv, rv, T, A), T),
        ('L', T, F2),
        ('A', F2, mid(Cf, rf, F1, F2), F1),
    ]
    a1 = math.atan2(F1[0], F1[1])                        # angle of F1 from +Y, clockwise positive
    segs = []
    for k in range(teeth):
        ang = -k * step
        for s in base:
            segs.append((s[0],) + tuple(_rot(p, ang) for p in s[1:]))
        am = -(a1 + (step - 2 * a1) / 2.0)               # middle of the land, clockwise of this groove
        m = _rot((Ro * math.sin(-am), Ro * math.cos(-am)), ang)
        segs.append(('A', _rot(F1, ang), m, _rot(mir(F1), ang - step)))
    # close exactly
    last = segs[-1]
    segs[-1] = ('A', last[1], last[2], segs[0][1])
    return segs, dict(od=2 * Ro, root_d=2 * Rr, pitch_d=P['pitch'] * teeth / math.pi, fillet=rf, groove=g)


def flange_radii(od, flange_offset, slant_length, slant_slope_deg):
    r0 = od / 2.0 + flange_offset
    return r0, r0 + slant_length * math.tan(math.radians(slant_slope_deg))


def check(profile, teeth, bore, bore_type, mount, hub_recess, hub_pilot, tol=0.2):
    """Warnings for combinations that break into the tooth grooves."""
    _, info = outline(profile, teeth)
    rr = info['root_d'] / 2.0
    w = []
    bore_r = (bore + tol) / 2.0 * (1.1547 if bore_type == 'Hex' else 1.0)
    if bore_r > rr - 1.5:
        w.append('The bore leaves less than 1.5 mm of wall under the teeth.')
    head = {'Counterbore': 4.125, 'Countersink': 4.48}.get(mount, 2.15)
    if mount != 'None' and math.hypot(8,8) + head > rr - 1.0:
        w.append('The mounting holes or screw heads reach too close to the teeth. Use more teeth or choose None for mounting holes.')
    if hub_recess and (32 + tol) / 2.0 > rr - 1.0:
        w.append('The 32 mm hub recess breaks into the tooth grooves at this tooth count.')
    if hub_pilot and (14 + tol) / 2.0 > rr - 1.0:
        w.append('The 14 mm hub pilot breaks into the tooth grooves at this tooth count.')
    return w, info


def validate(a):
    if any(not math.isfinite(v) for v in a.values() if isinstance(v,float)):
        raise PulleyError('Check the dimensions. All values must be finite.')
    if a['length'] <= 0 or a['bore'] <= 0 or a['bore']+a['tol'] <= 0:
        raise PulleyError('Enter a positive pulley width and bore. Check the print tolerance too.')
    if a['flanges'] and (min(a['fl'],a['sl']) <= 0 or a['fo'] < 0 or not 0 <= a['slope'] < 90):
        raise PulleyError('Give each flange section a positive length, a nonnegative offset and a slope from 0 to under 90 degrees.')
    thickness = a['length'] + (2*(a['fl']+a['sl']) if a['flanges'] else 0)
    if (a['recess'] and thickness <= 8) or (a['pilot'] and thickness <= 2.5):
        raise PulleyError('The hub cut would go all the way through. Increase pulley width or turn off that hub cut.')
    if thickness <= {'Counterbore':4, 'Countersink':2.33}.get(a['mount'],0):
        raise PulleyError('The screw head is deeper than this pulley. Increase the width or use simple holes.')
    notes,info=check(a['profile'],a['teeth'],a['bore'],a['bore_type'],a['mount'],a['recess'],a['pilot'],a['tol'])
    bore=(a['bore']+a['tol'])/(math.sqrt(3) if a['bore_type']=='Hex' else 2)
    root=info['root_d']/2
    if bore >= root or (a['pilot'] and (14+a['tol'])/2>=root) or (a['recess'] and (32+a['tol'])/2>=root):
        raise PulleyError('The center cut reaches the teeth. Reduce the bore, disable hub cuts or increase the tooth count.')
    if a['mount']!='None':
        head={'Counterbore':4.125,'Countersink':4.48}.get(a['mount'],2.15)
        if math.hypot(8,8)+head >= root:
            raise PulleyError('The mounting cut reaches the teeth. Choose simple holes, turn mounting holes off or increase the tooth count.')
        if bore+head >= math.hypot(8,8):
            raise PulleyError('There is too little space between the bore and mounting cuts. Reduce the bore or use smaller mounting holes.')
    return notes, info
