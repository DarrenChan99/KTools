"""Tooth counts for a wanted centre distance and ratio.

Gears hit the distance exactly: the helix angle takes up what whole teeth leave over. Belts have whole teeth, so each
choice has its own exact distance `c`, close to the one asked for.
"""
import functools
import math
from . import ccdist

MODULES = (0.8, 1.0, 1.25, 1.5, 2.0)
HELIX = (15.0, 35.0)          # degrees: a herringbone runs well in this range
NEAR = 0.1                    # mm: a belt this close to the wanted distance needs no warning
SHOWN = 5


class DriveError(ValueError):
    pass


def _wanted(c, ratio):
    if not (math.isfinite(c) and c > 0):
        raise DriveError('Enter a centre distance greater than zero.')
    if not (math.isfinite(ratio) and 0.05 <= ratio <= 20):
        raise DriveError('Use a ratio between 0.05 and 20.')


def gears(c, ratio, module=None, ok=None):
    """Best few dict(module, t1, t2, helix, c, ratio). ok(option) can refuse one, such as a gear too small for its bore."""
    _wanted(c, ratio)
    out = []
    for m in (module,) if module else MODULES:
        for t1 in range(10, 241):
            t2 = int(round(t1 * ratio))
            x = m * (t1 + t2) / (2.0 * c)
            if t2 < 10 or x >= 1:
                continue
            helix = math.degrees(math.acos(x))
            if HELIX[0] <= helix <= HELIX[1]:
                off = abs(t2 / t1 / ratio - 1)
                taste = abs(m - 1) + abs(helix - 25) / 20 + (min(t1, t2) < 17)
                out.append(((round(off * 200), off > 1e-9, taste, t1), dict(module=m, t1=t1, t2=t2, helix=helix, c=c, ratio=t2 / t1)))
    return _best(out, ok, 'No gears fit %.2f mm at 1 : %g. Try a larger distance or a ratio closer to 1.' % (c, ratio))


@functools.lru_cache(32)
def _belts(kind, c, ratio):
    out = []
    for t1 in range(10, 121):
        t2 = int(round(t1 * ratio))
        if not 10 <= t2 <= 240 or (ccdist.pitch_dia(kind, t1) + ccdist.pitch_dia(kind, t2)) / 2 >= c:
            continue
        for teeth, fits in ccdist.nearest_lengths(kind, t1, t2, c):
            off = abs(t2 / t1 / ratio - 1)
            out.append(((abs(fits - c) / NEAR + off / 0.01 + (t1 + t2) * 0.005 + max(0, 16 - min(t1, t2)) * 0.5, t1), dict(t1=t1, t2=t2, teeth=teeth, c=fits, ratio=t2 / t1)))
    return out


def belts(kind, c, ratio, ok=None):
    """Best few dict(t1, t2, teeth, c, ratio); c is the distance that belt really fits."""
    _wanted(c, ratio)
    return _best(_belts(kind, round(c, 6), ratio), ok, 'No belt fits %.2f mm at 1 : %g. Try a larger distance or a ratio closer to 1.' % (c, ratio))


def _best(out, ok, none):
    found = []
    for _, o in sorted(out, key=lambda q: q[0]):
        if ok is None or ok(o):
            found.append(dict(o))
            if len(found) == SHOWN:
                break
    if not found:
        raise DriveError(none if not out else 'The parts that fit this distance are too small for the bore or holes. '
                         'Try a smaller bore, no mounting holes, or a larger distance.')
    return found


def closeness(wanted, option, fixed=False):
    """(text, close enough) for a belt choice. fixed: the parts stay on picked holes at the wanted distance."""
    d = option['c'] - wanted
    within = math.ceil(abs(d) * 100 - 1e-6) / 100
    if within <= 0.01:
        return 'Exactly %.2f mm apart' % wanted, True
    if fixed:
        return 'The holes are %.2f mm apart. The belt fits %.2f mm, so it is %.2f mm %s' % (
            wanted, option['c'], within, 'loose' if d > 0 else 'tight'), within <= NEAR
    return '%.2f mm apart: within %.2f mm of the %.2f mm you asked for' % (option['c'], within, wanted), within <= NEAR


def ratio_text(wanted, got):
    """The real ratio, and how far off it is when whole teeth cannot give the wanted one."""
    off = abs(got / wanted - 1) * 100
    return 'Ratio 1 : %.3f' % got + (' (%.1f%% from 1 : %g)' % (off, round(wanted, 4)) if off >= 0.05 else '')
