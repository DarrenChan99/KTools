"""Centre distance for belts, chain and gears.

Belts use the exact open-belt length (straight spans plus wrapped arcs) on the pitch line.
Chain uses the standard link-count formula. Gears use the reference pitch circles.
"""
import math
from . import belt, gear

BELTS = ['HTD 5mm', 'HTD 3mm', 'GT2 3mm', 'GT2 2mm']
CHAINS = {'#25 chain': 6.35}
KINDS = BELTS + list(CHAINS) + ['Gear']


class CCError(ValueError):
    pass


def pitch_dia(kind, teeth, module=1.0, helix=0.0):
    if kind in belt.PROFILES:
        return teeth * belt.PROFILES[kind]['pitch'] / math.pi
    if kind in CHAINS:
        return CHAINS[kind] / math.sin(math.pi / teeth)
    return teeth * module / math.cos(math.radians(helix))


def outside_dia(kind, teeth, module=1.0, helix=0.0):
    pd = pitch_dia(kind, teeth, module, helix)
    if kind in belt.PROFILES:
        return pd - 2 * (0.5715 if kind == 'HTD 5mm' else 0.381 if kind in ('HTD 3mm', 'GT2 3mm') else 0.254)
    if kind in CHAINS:
        p = CHAINS[kind]
        return p * (0.6 + 1 / math.tan(math.pi / teeth))
    return pd + 2 * module


def belt_length(d1, d2, c):
    r1, r2 = d1 / 2.0, d2 / 2.0
    if c <= abs(r2 - r1):
        raise CCError('The pulleys overlap at this distance.')
    s = math.asin((r2 - r1) / c)
    return 2 * c * math.cos(s) + math.pi * (r1 + r2) + 2 * s * (r2 - r1)


def solve(kind, t1, t2, length_teeth=None, module=1.0, helix=0.0, extra=0.0):
    """Centre distance in mm. For belts and chain length_teeth is the belt teeth or chain links.
    extra is added for clearance or tension (belts usually 0 to +0.2 mm)."""
    if t1 < 6 or t2 < 6:
        raise CCError('Use at least 6 teeth on each side.')
    d1, d2 = pitch_dia(kind, t1, module, helix), pitch_dia(kind, t2, module, helix)
    if kind == 'Gear':
        return (d1 + d2) / 2.0 + extra
    if not length_teeth:
        raise CCError('Enter the belt teeth or chain links.')
    if kind in CHAINS:
        p = CHAINS[kind]
        a = length_teeth - (t1 + t2) / 2.0
        b = ((t2 - t1) / (2 * math.pi)) ** 2
        disc = a * a - 8 * b
        if a <= 0 or disc < 0:
            raise CCError('The chain is too short for these sprockets.')
        return p / 4.0 * (a + math.sqrt(disc)) + extra
    L = length_teeth * belt.PROFILES[kind]['pitch']
    lo = abs(d2 - d1) / 2.0 + 1e-6
    hi = L / 2.0
    if belt_length(d1, d2, lo + 1e-3) > L or L <= math.pi * (d1 + d2) / 2.0:
        raise CCError('The belt is too short for these pulleys.')
    for _ in range(100):
        mid = (lo + hi) / 2
        if belt_length(d1, d2, mid) < L:
            lo = mid
        else:
            hi = mid
    c = (lo + hi) / 2
    if c - (outside_dia(kind, t1) + outside_dia(kind, t2)) / 2.0 < 1.0:
        raise CCError('The pulleys would touch. Use a longer belt.')
    return c + extra


def nearest_lengths(kind, t1, t2, c, module=1.0, helix=0.0):
    """Belt teeth (or links) just below and above a wanted centre distance, with their distances."""
    if kind == 'Gear':
        return []
    d1, d2 = pitch_dia(kind, t1), pitch_dia(kind, t2)
    pitch = CHAINS.get(kind) or belt.PROFILES[kind]['pitch']
    if kind in CHAINS:
        n = 2 * c / pitch + (t1 + t2) / 2.0 + ((t2 - t1) / (2 * math.pi)) ** 2 * pitch / c
    else:
        n = belt_length(d1, d2, c) / pitch
    out = []
    for k in (math.floor(n), math.ceil(n)):
        if kind in CHAINS and k % 2:
            k += 1 if k == math.ceil(n) else -1
        try:
            out.append((int(k), solve(kind, t1, t2, int(k))))
        except CCError:
            pass
    return sorted(set(out))


def label(kind, t1, t2, c, length_teeth=None, module=1.0, helix=0.0):
    if kind == 'Gear':
        g = 'M%g %dT : %dT' % (module, t1, t2)
        if helix:
            g += ' %g°' % helix
        return '%s  C %.2f' % (g, c)
    unit = 'links' if kind in CHAINS else 'T belt'
    return '%s %dT : %dT  %d %s  C %.2f' % (kind, t1, t2, length_teeth, unit, c)
