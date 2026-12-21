"""Render Lighten results to SVG so patterns can be checked without Fusion.  python3 tools/render.py out_dir"""
import sys, os, math, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from core import lighten
from core.geom import segs_to_poly, fillet_polygon


def plate_a():
    """150 x 90 plate, rounded corners, bearing bore, motor pattern and edge holes."""
    outer = fillet_polygon([(0, 0), (150, 0), (150, 90), (0, 90)], [8, 8, 8, 8])
    holes = [(40, 45, 11), (110, 45, 6)]
    holes += [(40 + 16 * math.cos(a), 45 + 16 * math.sin(a), 2.15) for a in (math.pi / 4, 3 * math.pi / 4, 5 * math.pi / 4, 7 * math.pi / 4)]
    holes += [(x, y, 2.15) for x in (10, 34, 58, 82, 106, 140) for y in (8, 82)]
    holes += [(8, 30, 2.15), (8, 60, 2.15), (142, 30, 2.15), (142, 60, 2.15), (78, 45, 2.15), (110, 68, 2.15), (110, 22, 2.15)]
    return outer, [[('C', (x, y), r)] for x, y, r in holes], [(40, 45), (110, 45)]


def plate_b():
    """L-shaped arm with a slot."""
    outer = fillet_polygon([(0, 0), (160, 0), (160, 40), (60, 40), (60, 120), (0, 120)], [6, 6, 6, 10, 6, 6])
    slot = fillet_polygon([(90, 14), (140, 14), (140, 26), (90, 26)], [5.9, 5.9, 5.9, 5.9])
    holes = [(12, 12, 3), (30, 108, 4), (148, 20, 3), (30, 60, 7), (12, 108, 2.15), (48, 108, 2.15), (12, 40, 2.15), (48, 80, 2.15), (70, 12, 2.15), (70, 28, 2.15), (48, 12, 2.15)]
    return outer, [slot] + [[('C', (x, y), r)] for x, y, r in holes], [(30, 60), (148, 20)]


def svg_part(res, outer, inner, scale=4.0, title=''):
    dom = res['domain']
    x0, y0, x1, y1 = dom.bbox
    W, H = (x1 - x0 + 10) * scale, (y1 - y0 + 16) * scale
    tr = lambda p: ((p[0] - x0 + 5) * scale, (y1 - p[1] + 11) * scale)
    path = lambda pts: 'M' + ' L'.join('%.2f %.2f' % tr(p) for p in pts) + ' Z'
    d = path(dom.outer)
    for c in dom.cutouts:
        d += ' ' + path(c)
    for h in dom.holes:
        d += ' ' + path([(h.x + h.r * math.cos(a * math.pi / 18), h.y + h.r * math.sin(a * math.pi / 18)) for a in range(36)])
    for p in res['pockets']:
        d += ' ' + path(segs_to_poly(p, 0.15))
    out = ['<g><rect width="%.0f" height="%.0f" fill="#fff"/>' % (W, H)]
    out.append('<path d="%s" fill="#4a5a6a" fill-rule="evenodd" stroke="#1c242c" stroke-width="1"/>' % d)
    for h in dom.holes:
        if h.key:
            cx, cy = tr((h.x, h.y))
            out.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="#e0a000" stroke-width="2"/>' % (cx, cy, (h.r + 1) * scale))
    out.append('<text x="6" y="%d" font-family="sans-serif" font-size="%d" fill="#222">%s</text>' % (9 * scale / 4 * 3, int(3.2 * scale), title))
    out.append('</g>')
    return W, H, '\n'.join(out)


def gear_plate(module=1.5, teeth=60, bore='hex', bolts=4):
    """Top face of a KTools herringbone gear: toothed outline, 8 mm hex bore, M4 bolts on the 16 mm square."""
    from core import gear
    outer = [('P', s[1]) if s[0] == 'S' else s for s in gear.outline(gear.params(module, teeth))]
    inner = []
    if bore == 'hex':
        a = 8 / math.sqrt(3)
        pts = [(a * math.cos(math.pi / 6 + k * math.pi / 3), a * math.sin(math.pi / 6 + k * math.pi / 3)) for k in range(6)]
        inner.append([('L', pts[k], pts[(k + 1) % 6]) for k in range(6)])
    elif bore:
        inner.append([('C', (0.0, 0.0), bore / 2.0)])
    bc = 8 * math.sqrt(2)
    for k in range(bolts):
        a = math.tau * k / bolts + math.pi / 4
        inner.append([('C', (bc * math.cos(a), bc * math.sin(a)), 2.15)])
    return outer, inner, []


def main(out_dir):
    cfg = lighten.load_config()
    os.makedirs(out_dir, exist_ok=True)
    for pname, maker, mat in (('plate', plate_a, 'Aluminum'), ('arm', plate_b, 'Delrin'), ('gear', gear_plate, 'PLA (3D print)')):
        outer, inner, keys = maker()
        rows, tw, th = [], 0, 0
        for mode in (os.environ['ONLY'].split(',') if os.environ.get('ONLY') and pname != 'gear' else lighten.ranked_modes(lighten.Domain(outer,inner))):
            cells = []
            for lvl in lighten.LEVELS:
                P = lighten.make_params(cfg, mat, lvl, 3.175)
                t = time.time()
                try:
                    res = lighten.run(outer, inner, P, mode, keys, beams=[('L', (20, 20), (130, 70)), ('A', (20, 70), (75, 40), (130, 20))])
                except Exception as e:
                    print(pname, mode, lvl, 'FAILED', repr(e))
                    continue
                s = res['stats']
                title = '%s / %s / %s: %d pockets, %.0f%% removed' % (mat, mode, lvl, s['pockets'], s['removed_pct'])
                print('%-6s %-10s %-12s %5.1fs  %s  %s' % (pname, mode, lvl, time.time() - t, title.split(': ')[1], res['warnings']))
                cells.append(svg_part(res, outer, inner, 4.0, title))
            rows.append(cells)
        cw = max(c[0] for r in rows for c in r)
        ch = max(c[1] for r in rows for c in r)
        body = []
        for j, r in enumerate(rows):
            for i, c in enumerate(r):
                body.append('<g transform="translate(%.0f,%.0f)">%s</g>' % (i * cw, j * ch, c[2]))
        with open(os.path.join(out_dir, pname + '.svg'), 'w') as f:
            f.write('<svg xmlns="http://www.w3.org/2000/svg" width="%.0f" height="%.0f">%s</svg>' % (cw * 3, ch * len(rows), '\n'.join(body)))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'preview')
