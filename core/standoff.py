"""Standoff and square beam choice between two plates. No Fusion imports.

Rule from the team: never longer than the gap. Short by up to shim_at: the screw pulls the plate in.
Short by more: a printed shim fills the rest.
"""
from itertools import combinations_with_replacement

EPS = 1e-6
MAX_SHIM = 10.0     # a gap this far past the longest part is an error, not a shim
REACH = 400.0       # mm: a plate further away than this is not "facing"


class StandoffError(ValueError):
    pass


def choose(gap, lengths, shim_at=0.5, stack=False):
    """Longest stock part (or pair, with stack) not longer than gap. Returns parts, length, short, shim."""
    cands = [(l,) for l in lengths]
    if stack:
        cands += list(combinations_with_replacement(sorted(lengths), 2))
    fit = [c for c in cands if sum(c) <= gap + EPS]
    if not fit:
        raise StandoffError('gap %.2f mm is shorter than any part (%g mm): use a shim only' % (gap, min(lengths)))
    best = max(fit, key=lambda c: (sum(c), -len(c)))
    length = sum(best)
    short = max(gap - length, 0.0)
    if short > MAX_SHIM:
        longest = max(sum(c) for c in cands)
        hint = '' if stack else '. Turn on Allow two parts'
        if gap > longest + MAX_SHIM:
            raise StandoffError('gap %.1f mm is longer than the longest %s (%g mm)%s' % (
                gap, 'pair' if stack else 'part', longest, hint))
        raise StandoffError('gap %.1f mm falls between stock lengths: the nearest shorter part is %g mm, %.1f mm short%s'
                            % (gap, length, short, hint))
    return dict(parts=list(best), length=length, short=short, shim=short if short > shim_at + EPS else 0.0)


def measure(rays, limit=REACH):
    """Gap from plate A (the body at t = 0) to the nearest other body ahead (+t).

    rays: one list per ray of (t, body) hits along the hole axis. Returns dict(gap, a, b) with a and b the
    (start, end) of each plate on the ray that gave the smallest gap, or None if nothing faces the hole."""
    best = None
    for hits in rays:
        spans = []
        for body in {b for _, b in hits}:
            ts = sorted(t for t, b in hits if b == body)
            spans += [(ts[i], ts[i + 1]) for i in range(0, len(ts) - 1, 2)]   # in, out, in, out: one body can be two walls
        a = next((s for s in spans if s[0] - 1e-3 <= 0 <= s[1] + 1e-3), None)
        if a is None:
            continue
        ahead = [s for s in spans if s is not a and s[0] > a[1] - 1e-3 and s[0] - a[1] <= limit]
        if not ahead:
            continue
        b = min(ahead)
        gap = b[0] - a[1]
        if best is None or gap < best['gap']:
            best = dict(gap=gap, a=a, b=b)
    return best


def screw(stock, plate, shim, engage, part_len):
    """(screw length, warning or None) for one end: through the plate and shim, engage mm into the part."""
    e = min(engage, part_len / 2.0 - 0.5)
    fits = [s for s in stock if s <= plate + shim + e + EPS]
    if e <= 0 or not fits:
        return None, '%g mm part is too short for a screw in each end: use one long screw and a nut' % part_len
    length = max(fits)
    bite = length - plate - shim
    if bite < 3.0 - EPS:
        return length, 'M4 x %g goes only %.1f mm into the part' % (length, bite)
    return length, None


def _mm(x):
    return ('%.1f' % x).rstrip('0').rstrip('.')


def summary(results):
    """One result line: counts per part and shim, screws, gap range, then one line per problem."""
    good = [r for r in results if 'choice' in r]
    lines = []
    if good:
        counts = {}
        for r in good:
            c = r['choice']
            key = (' + '.join('%g' % p for p in c['parts']) + ' mm') + (' + %s mm shim' % _mm(c['shim']) if c['shim'] else '')
            counts[key] = counts.get(key, 0) + 1
        bits = ['<b>%d hole%s</b>' % (len(good), '' if len(good) == 1 else 's')]
        bits += ['%d × %s' % (n, k) for k, n in counts.items()]
        sc = sorted({s for r in good for s in r['screws'] if s})
        if sc:
            bits.append('M4 × ' + ', '.join('%g' % s for s in sc))
        gaps = [r['gap'] for r in good]
        bits.append('gap %s mm' % _mm(gaps[0]) if max(gaps) - min(gaps) < 0.05 else
                    'gaps %s–%s mm' % (_mm(min(gaps)), _mm(max(gaps))))
        if any(len(r['choice']['parts']) > 1 for r in good):
            bits.append('stacked parts join with an M4 set screw')
        lines.append(' · '.join(bits))
    lines += [r['error'] for r in results if 'error' in r]
    lines += [w for r in good for w in r.get('warnings', [])]
    return '<br>'.join(lines)
