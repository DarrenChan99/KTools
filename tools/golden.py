"""Check that core/ still gives exactly the same geometry as a released version, and time both.

    python3 tools/golden.py [git ref, default v1.4.3]

Both versions run on this computer, side by side, so floating point is compared like for like, down to the last bit.
"""
import concurrent.futures as cf
import io
import itertools
import os
import subprocess
import sys
import tarfile
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cases():
    out = [('gear', m, z, hel, sh) for m in (0.8, 1.0, 1.5) for z in (8, 12, 17, 24, 48, 60, 120) for hel in (15, 30) for sh in (0.0, 0.3)]
    out += [('pulley', p, z) for p in ('HTD 5mm', 'HTD 3mm') for z in (14, 16, 20, 40, 72)]
    out += [('belt', p, a, b, c) for p in ('HTD 5mm', 'HTD 3mm', 'GT2 3mm', 'GT2 2mm', 'XL') for a, b in ((20, 20), (18, 40)) for c in (110, 163.7)]
    out += [('fit', p, t) for p in ('HTD 5mm', 'HTD 3mm') for t in (90, 121)]
    modes = ('Truss', 'Bearing anchors', 'Staggered', 'Voronoi', 'Honeycomb')
    levels = ('Default', 'Reinforced', 'Competition')
    for part in ('bracket', 'arm', 'plate_a', 'plate_b', 'slots', 'disc'):
        out += [('lighten', part, mat, lv, m, {}) for mat in ('Aluminum', 'PLA (3D print)') for lv in levels for m in modes]
    for part, kw in itertools.product(('plate_a', 'plate_b', 'bracket'), (dict(seed=3), dict(min_width=4.0), dict(min_pocket=5.0), dict(r=0.6), dict(span=22.0),
                                                                          dict(angle=17.0), dict(web=9.0), dict(r=3.1, ring=7.0))):
        out += [('lighten', part, 'Aluminum', 'Default', m, kw) for m in modes]
    out += [('lighten', g, 'PLA (3D print)', lv, 'Gear spokes', {}) for g in ('gear', 'gear_round') for lv in levels]
    out += [('lighten', 'large', 'Aluminum', 'Default', m, {}) for m in modes]
    return out


def solve(case):
    """(exact result as text, seconds)"""
    from core import belt, gear, lighten, pulley
    from core.geom import fillet_polygon
    kind, a = case[0], case[1:]
    start = time.perf_counter()
    said = []
    try:
        if kind == 'gear':
            res = gear.outline(gear.params(a[0], a[1], a[2], shift=a[3]))
        elif kind == 'pulley':
            res = pulley.outline(*a)
        elif kind in ('belt', 'fit'):
            t = (20, 0, 0)
            make = lambda c, z1=20, z2=36: belt.layout('2 Pulleys', False, c, z1, z2, t, t, t)
            res = belt.build(a[0], make(a[3], a[1], a[2])) if kind == 'belt' else belt.fit_c2c(a[0], make, a[1], 60, 600)
        else:
            part, mat, lv, mode, kw = a
            outer, inner, keys = shape(part, fillet_polygon)
            P = lighten.make_params(lighten.load_config(), mat, lv, 3.175)
            P.__dict__.update(kw)
            start = time.perf_counter()
            r = lighten.run(outer, inner, P, mode, keys, said.append)
            res = (r['pockets'], sorted(r['stats'].items()), r['warnings'], [w for w in map(prim, r['webs'])])
    except ValueError as err:
        res = '%s: %s' % (type(err).__name__, err)
    return repr((res, said)), time.perf_counter() - start


def prim(w):
    return [getattr(w, k, None) for k in ('kind', 'ax', 'ay', 'bx', 'by', 'w')]


def shape(name, fillet_polygon):
    import compare_ribs
    import render
    if name in ('bracket', 'arm'):
        return compare_ribs.example(name == 'bracket') + ((),)
    if name in ('plate_a', 'plate_b'):
        return getattr(render, name)()
    if name == 'gear':
        return render.gear_plate()
    if name == 'gear_round':
        return render.gear_plate(module=1, teeth=72, bore=8.0, bolts=0)
    circles = lambda pts, r: [[('C', p, r)] for p in pts]
    if name == 'disc':
        return [('C', (0.0, 0.0), 40.0)], circles([(0.0, 0.0)], 6.0), ()
    if name == 'slots':
        slot = lambda x: fillet_polygon([(x, 30), (x + 45, 30), (x + 45, 42), (x, 42)], [5.9] * 4)
        return fillet_polygon([(0, 0), (220, 0), (220, 80), (0, 80)], [6] * 4), [slot(35), slot(130)] + circles([(10, 10), (210, 70), (110, 40)], 3), ()
    return fillet_polygon([(0, 0), (420, 0), (420, 300), (0, 300)], [10] * 4), circles([(x, y) for x in (20, 210, 400) for y in (20, 150, 280)], 4), ()


def worker(src):
    sys.path[:0] = [src, os.path.join(src, 'tools')]


def main(ref):
    with tempfile.TemporaryDirectory() as old:
        data = subprocess.run(['git', '-C', ROOT, 'archive', ref, 'core', 'config', 'tools'], check=True, stdout=subprocess.PIPE).stdout
        tarfile.open(fileobj=io.BytesIO(data)).extractall(old, filter='data')
        todo = cases()
        n = max(1, min(4, (os.cpu_count() or 2) // 4))
        with cf.ProcessPoolExecutor(n, initializer=worker, initargs=(old,)) as p, cf.ProcessPoolExecutor(n, initializer=worker, initargs=(ROOT,)) as q:
            before, after = p.map(solve, todo), q.map(solve, todo)
            rows = list(zip(todo, before, after))
    bad = [c for c, b, a in rows if b[0] != a[0]]
    for kind in dict.fromkeys(c[0] for c in todo):
        r = [(b[1], a[1]) for c, b, a in rows if c[0] == kind]
        print('%-8s %3d cases   %7.2f ms -> %7.2f ms on average' % (kind, len(r), 1000 * sum(x for x, _ in r) / len(r), 1000 * sum(y for _, y in r) / len(r)))
    for c in bad:
        print('DIFFERENT', c)
    print('%d of %d identical to %s' % (len(rows) - len(bad), len(rows), ref))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else 'v1.4.3'))
