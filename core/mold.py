"""Wheel mold planning: limits, shaft bores, centre hole checks, two-part layout, release check. No Fusion imports.

All sizes in mm. Spec: design/mold-spec.md.
"""
import math

MIN_WALL = 0.8          # printable minimum: base islands stop this far inside the tread
INSERT_WALL = 1.5       # insert material between the centre hole and the shaft bore
FLANGE = 3.0            # ring flange thickness
HOLE_AREA_TOL = 0.05    # the centre hole may change area this much through the wheel
FAIL_FRAC = 0.02        # release: share of sample points allowed to fail (slight squeeze)
MAX_RATE = 3.0          # deg/mm, fastest twist the release check tries
RATE_STEP = 0.25

TYPES = ('Two-part (reusable)', 'Peel-off (one use)')
INSERTS = ('From the centre hole', 'Pick a body', 'None')
SHAFTS = ('goBILDA 8 mm REX', 'REV 5 mm hex', '8 mm round')
LIMITS = dict(skin=(0.8, 5.0, 'Skin'), wall=(1.5, 20.0, 'Ring wall'), base=(1.5, 20.0, 'Base'),
              fit=(0.0, 1.0, 'Fit allowance'), screws=(3, 12, 'Screw count'))


class MoldError(ValueError):
    pass


def check(a):
    """Raise MoldError for the first setting out of range. a: dict with the LIMITS keys."""
    for k, (lo, hi, name) in LIMITS.items():
        if k in a and not lo - 1e-9 <= a[k] <= hi + 1e-9:
            raise MoldError('%s must be %g to %g%s' % (name, lo, hi, '' if k == 'screws' else ' mm'))
    return a


def _poly_circle(r, n=48):
    return [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def shaft_polygon(name, extra=0.0, n=48):
    """Shaft bore outline grown by extra (the fit allowance), as (x, y) points around the origin."""
    if name == '8 mm round':
        return _poly_circle(4.0 + extra, n)
    if name == 'REV 5 mm hex':
        R = (2.5 + extra) / math.cos(math.pi / 6)
        return [(R * math.cos(math.pi / 3 * k), R * math.sin(math.pi / 3 * k)) for k in range(6)]
    if name == 'goBILDA 8 mm REX':
        # ponytail: 8 mm round clipped by 7 mm flats is an assumption until checked on a real shaft
        r, f = 4.0 + extra, 3.5 + extra
        pts = []
        for x, y in _poly_circle(r, 120):
            a = math.atan2(y, x)
            k = round(a / (math.pi / 3))
            d = x * math.cos(k * math.pi / 3) + y * math.sin(k * math.pi / 3)
            if d > f:   # outside a flat: project onto it
                x, y = x - (d - f) * math.cos(k * math.pi / 3), y - (d - f) * math.sin(k * math.pi / 3)
            pts.append((x, y))
        return pts
    raise MoldError('unknown shaft %r' % name)


def shaft_radius(name, extra=0.0):
    """Largest radius of the bore."""
    return max(math.hypot(x, y) for x, y in shaft_polygon(name, extra))


def area(pts):
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))) / 2


def contains(pts, p):
    x, y = p
    inside = False
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


def inradius(pts, c=(0.0, 0.0)):
    """Distance from c to the nearest edge of the loop."""
    best = float('inf')
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        dx, dy = x1 - x0, y1 - y0
        t = max(0.0, min(1.0, ((c[0] - x0) * dx + (c[1] - y0) * dy) / (dx * dx + dy * dy or 1)))
        best = min(best, math.hypot(x0 + t * dx - c[0], y0 + t * dy - c[1]))
    return best


def centre_hole(loops_by_level, c=(0.0, 0.0)):
    """The inner loop around the axis that runs straight through. loops_by_level: one list of loops per cut.

    Returns the loop from the middle cut. Raises MoldError if any cut has no loop around the axis or the
    hole changes shape through the wheel."""
    picked = []
    for loops in loops_by_level:
        around = [l for l in loops if len(l) >= 3 and contains(l, c)]
        if len(around) % 2:     # odd: the axis is in material (the outer outline also surrounds it)
            around = []
        if not around:
            raise MoldError('No hole runs through the wheel centre. Pick an insert body, or choose None')
        picked.append(min(around, key=area))
    areas = [area(l) for l in picked]
    if max(areas) > min(areas) * (1 + HOLE_AREA_TOL):
        raise MoldError('The centre hole changes shape through the wheel. Pick an insert body, or choose None')
    return picked[len(picked) // 2]


def hole_fits(hole, shaft, fit):
    """Raise MoldError if the centre hole leaves less than INSERT_WALL around the shaft bore."""
    need = shaft_radius(shaft, fit) + INSERT_WALL
    if inradius(hole) < need - 1e-9:
        raise MoldError('Centre hole is too small for %s: it needs to clear %.1f mm across' % (shaft, 2 * need))


def axis(faces):
    """Mold axis from the body's flat faces [(area, normal), ...]: the largest one's normal, pointing out."""
    flat = [f for f in faces if f[0] > 0]
    if not flat:
        raise MoldError('The wheel has no flat face, so its axis is unclear')
    return max(flat, key=lambda f: f[0])[1]


def screw(stock, base, dia):
    """Longest stock length through the flange that threads at least one diameter into the base plate."""
    fits = [L for L in stock if L <= FLANGE + base - 0.5 + 1e-9 and L - FLANGE >= dia - 1e-9]
    if not fits:
        need = min(L for L in stock if L - FLANGE >= dia) - FLANGE + 0.5
        raise MoldError('Base %g mm is too thin for M%g screws: needs at least %g mm' % (base, dia, need))
    return max(fits)


def layout(R, H, a, hw):
    """Two-part mold dimensions. a: wall, base, screws, size (e.g. 'M4'). hw: config/hardware.json dict."""
    check(a)
    if R <= MIN_WALL + INSERT_WALL:
        raise MoldError('The wheel is too small to mold (radius %.1f mm)' % R)
    size = a['size']
    if size not in hw.get('screws', {}):
        raise MoldError('No %s screw lengths in config/hardware.json' % size)
    dia = float(size[1:])
    f = hw['fasteners'][size]
    ring_out = R + a['wall']
    pitch_r = ring_out + f['head']['dia'] / 2 + 1.0
    n = int(a['screws'])
    angles = [45.0 + 360.0 / n * k for k in range(n)]
    return dict(base_r=R - MIN_WALL, ring_in=R, ring_out=ring_out, height=H, flange=FLANGE, base=a['base'],
                pitch_r=pitch_r, tab_w=f['head']['dia'] + 4.0, angles=angles,
                screws=[(pitch_r * math.cos(math.radians(t)), pitch_r * math.sin(math.radians(t))) for t in angles],
                clear=f['clearance']['print'], tap=f['tap']['print'], length=screw(hw['screws'][size], a['base'], dia))


def release(samples, inside, levels):
    """How the wheel leaves a rigid mold upward.

    samples: (x, y, z) points just inside the wheel. inside(x, y, z): True when the point is in the wheel.
    levels: cut heights. Returns dict(kind='straight'|'twist'|'locked', rate deg/mm, fail share)."""
    cap = FAIL_FRAC * len(samples)

    def fail(rate):
        bad = 0
        for x, y, z in samples:
            if bad > cap:       # already failed: stop early (each test is a Fusion call)
                break
            for z2 in levels:
                if z2 <= z + 1e-6:
                    continue
                t = math.radians(rate * (z2 - z))
                if not inside(x * math.cos(t) - y * math.sin(t), x * math.sin(t) + y * math.cos(t), z2):
                    bad += 1
                    break
        return bad / float(len(samples) or 1)

    f0 = fail(0.0)
    if f0 <= FAIL_FRAC:
        return dict(kind='straight', rate=0.0, fail=f0)
    # ponytail: brute-force rate scan, 24 rates x samples x levels; cached per wheel pick in the dialog
    steps = int(round(MAX_RATE / RATE_STEP))
    rates = [s * RATE_STEP * k for k in range(1, steps + 1) for s in (1, -1)]
    best = min(((fail(r), r) for r in rates), key=lambda fr: (fr[0], abs(fr[1])))
    if best[0] <= FAIL_FRAC:
        return dict(kind='twist', rate=best[1], fail=best[0])
    return dict(kind='locked', rate=0.0, fail=f0)


def summary(R, H, rel, mold_type, lay=None, size='M4', open_tips=False):
    """Info line for the dialog."""
    parts = ['<b>\u00d8%.1f \u00d7 %.1f mm wheel</b>' % (2 * R, H)]
    if rel['kind'] == 'straight':
        parts.append('lifts straight out')
    elif rel['kind'] == 'twist':
        parts.append('twists out at %.2g\u00b0/mm, round centre post' % abs(rel['rate']))
    else:
        parts.append('locks in a rigid base')
    if mold_type == TYPES[0]:
        if rel['kind'] == 'locked':
            raise MoldError('This wheel locks in a rigid base: use Peel-off')
        parts.append('base + ring, %d \u00d7 %s \u00d7 %g' % (len(lay['angles']), size, lay['length']))
        if open_tips:
            parts.append('trim the 0.8 mm skin at the spoke tips')
    else:
        parts.append('peel-off skin')
    return ' \u00b7 '.join(parts)
