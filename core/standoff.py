"""Standoff and square beam choice between two plates. No Fusion imports.

Rules from the team: never longer than the gap, no screws and no shim, joined to the plates. KTools places the
goBILDA part, shaped like goBILDA's STEP file, and says how much gap is left when it is short by more than SHORT_WARN.
"""
import math
from itertools import combinations_with_replacement

EPS = 1e-6
MAX_SHORT = 10.0    # a gap this far past the longest part (or pair) is an error
SHORT_WARN = 0.5    # mm: say how much gap is left when the part is shorter than the gap by more than this
REACH = 400.0       # mm: a plate further away than this is not "facing"


class StandoffError(ValueError):
    pass


def choose(gap, lengths, stack=False):
    """Longest stock part (or pair, with stack) not longer than gap. Returns dict(parts, length, short)."""
    cands = [(l,) for l in lengths]
    if stack:
        cands += list(combinations_with_replacement(sorted(lengths), 2))
    fit = [c for c in cands if sum(c) <= gap + EPS]
    if not fit:
        raise StandoffError('gap %.2f mm is shorter than the shortest part (%g mm)' % (gap, min(lengths)))
    best = max(fit, key=lambda c: (sum(c), -len(c)))
    longest = max(sum(c) for c in cands)
    if gap > longest + MAX_SHORT:
        raise StandoffError('gap %.1f mm is longer than the longest %s (%g mm)%s' % (
            gap, 'pair' if stack else 'part', longest, '' if stack else '. Turn on Allow two parts'))
    return dict(parts=list(best), length=sum(best), short=max(gap - sum(best), 0.0))


def sku(part, length):
    """goBILDA part number for a stock length, from config/hardware.json."""
    try:
        return part['skus']['%g' % length]
    except KeyError:
        raise StandoffError('no goBILDA part number for %g mm' % length)


def name(part, length):
    """Component name: 'Standoff 32 mm' or 'Square Beam 4 Hole 32 mm'."""
    if part['shape'] == 'round':
        return 'Standoff %g mm' % length
    return 'Square Beam %d Hole %g mm' % (round(length / part['pitch']), length)


def shape(part, length):
    """The goBILDA part as plain data: (solids to join, cutters to subtract), standing on z = 0 along +Z, in mm.

    ('box', side, length) is centred on Z. ('cone', p0, r0, p1, r1) is a cylinder or cone between two points."""
    up = lambda z0, r0, z1, r1: ('cone', (0, 0, z0), r0, (0, 0, z1), r1)
    if part['shape'] == 'round':
        r, c = part['od'] / 2.0, part['edge_chamfer']
        add = [up(0, r - c, c, r), up(c, r, length - c, r), up(length - c, r, length, r - c)]
    else:
        add = [('box', part['size'], length)]
    b, ch, over = part['bore'] / 2.0, part['bore_chamfer'], 0.1      # over: cutters start just outside the part
    cut = [up(-over, b + ch + over, ch, b), up(length + over, b + ch + over, length - ch, b)]
    if length <= part['through_to'] + EPS:
        cut.append(up(-over, b, length + over, b))
    else:                                                            # drilled from each end, with a 118 degree tip
        deep = part['end_bore']
        tip = b / math.tan(math.radians(59))
        for z, d in ((0.0, 1), (length, -1)):
            cut += [up(z - d * over, b, z + d * deep, b), up(z + d * deep, b, z + d * (deep + tip), 0.001)]
    if part.get('cross_hole'):
        r, half, pitch = part['cross_hole'] / 2.0, part['size'] / 2.0 + over, part['pitch']
        for k in range(int(round(length / pitch))):
            z = (k + 0.5) * pitch
            cut += [('cone', (-half, 0, z), r, (half, 0, z), r), ('cone', (0, -half, z), r, (0, half, z), r)]
    return add, cut


def measure(rays, limit=REACH):
    """Gap from plate A (the body at t = 0) to the nearest other body ahead (+t).

    rays: one list per ray of (t, body) hits along the hole axis. Returns dict(gap, a, b, b_body) with a and b the
    (start, end) of each plate on the ray that gave the smallest gap, or None if nothing faces the hole."""
    best = None
    for hits in rays:
        spans = []
        for body in {b for _, b in hits}:
            ts = sorted(t for t, b in hits if b == body)
            spans += [(ts[i], ts[i + 1], body) for i in range(0, len(ts) - 1, 2)]   # in, out, in, out: one body can be two walls
        a = next((s for s in spans if s[0] - 1e-3 <= 0 <= s[1] + 1e-3), None)
        if a is None:
            continue
        ahead = [s for s in spans if s is not a and s[0] > a[1] - 1e-3 and s[0] - a[1] <= limit]
        if not ahead:
            continue
        b = min(ahead)
        gap = b[0] - a[1]
        if best is None or gap < best['gap']:
            best = dict(gap=gap, a=a[:2], b=b[:2], b_body=b[2])
    return best


def _mm(x):
    return ('%.1f' % x).rstrip('0').rstrip('.')


def summary(results, part=None):
    """One result line: counts per goBILDA part, gap range, then one line per problem or leftover gap."""
    good = [r for r in results if 'choice' in r]
    lines = []
    if good:
        counts = {}
        for r in good:
            for L in r['choice']['parts']:
                key = ('%s (%g mm)' % (sku(part, L), L)) if part else '%g mm' % L
                counts[key] = counts.get(key, 0) + 1
        bits = ['<b>%d hole%s</b>' % (len(good), '' if len(good) == 1 else 's')]
        bits += ['%d × %s' % (n, k) for k, n in counts.items()]
        gaps = [r['gap'] for r in good]
        bits.append('gap %s mm' % _mm(gaps[0]) if max(gaps) - min(gaps) < 0.05 else
                    'gaps %s–%s mm' % (_mm(min(gaps)), _mm(max(gaps))))
        lines.append(' · '.join(bits))
    lines += [r['error'] for r in results if 'error' in r]
    lines += ['Hole %d: %s mm short of the far plate.' % (r['hole'], _mm(r['choice']['short']))
              for r in good if r['choice']['short'] > SHORT_WARN + EPS]
    lines += [w for r in good for w in r.get('warnings', [])]
    return '<br>'.join(lines)
