"""Render a pulley outline and a belt layout to SVG for a visual check.  python3 tools/render_drive.py out_dir"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from core import belt, pulley
from core.geom import segs_to_poly


def path(pts, tr):
    return 'M' + ' L'.join('%.2f %.2f' % tr(p) for p in pts) + ' Z'


def main(out):
    os.makedirs(out, exist_ok=True)
    s = 14.0
    parts = []
    for k, (prof, n) in enumerate((('HTD 5mm', 22), ('HTD 3mm', 30), ('HTD 5mm', 12))):
        segs, info = pulley.outline(prof, n)
        tr = lambda p, k=k: (300 + k * 520 + p[0] * s, 300 - p[1] * s)
        parts.append('<path d="%s" fill="#4a5a6a" stroke="#1c242c" stroke-width="1"/>' % path(segs_to_poly(segs, 0.02), tr))
        parts.append('<text x="%d" y="590" font-family="sans-serif" font-size="20" text-anchor="middle">%s, %d teeth, OD %.2f mm</text>' % (300 + k * 520, prof, n, info['od']))
    open(os.path.join(out, 'pulleys.svg'), 'w').write('<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="620"><rect width="1600" height="620" fill="#fff"/>%s</svg>' % ''.join(parts))
    rows = []
    s = 6.0
    cases = [('HTD 5mm', '3 Pulleys 2 Idlers', False), ('GT2 3mm', '2 Pulleys 1 Idler', False), ('XL', '3 Pulleys', True)]
    for k, (prof, cfg, both) in enumerate(cases):
        ws = belt.layout(cfg, both, 216, 16, 24, (30, 108, 0 if both else 26), (10, 40, 6), (10, 176, 6))
        r = belt.build(prof, ws)
        tr = lambda p, k=k: (800 + p[0] * s, 170 + k * 330 - p[1] * s)
        d = path(segs_to_poly(r['back'], 0.05), tr) + ' ' + path(segs_to_poly(r['land'], 0.05), tr)
        rows.append('<path d="%s" fill="#30363c" fill-rule="evenodd"/>' % d)
        for t in r['teeth']:
            rows.append('<path d="%s" fill="#30363c"/>' % path(segs_to_poly(t, 0.03), tr))
        for w in ws:
            x, y = tr((w[1], w[2]))
            rad = (w[3] * belt.PROFILES[prof]['pitch'] / 6.2832 - 1.2) if w[0] == 'P' else w[3] / 2.0
            rows.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="%s" opacity="0.55"/>' % (x, y, rad * s, '#e0a000' if w[0] == 'P' else '#7aa0c0'))
        rows.append('<text x="20" y="%d" font-family="sans-serif" font-size="20">%s, %s%s: %.2f mm = %.2f teeth</text>' % (
            40 + k * 330, prof, cfg, ' (both runs)' if both else '', r['length'], r['exact_teeth']))
    open(os.path.join(out, 'belts.svg'), 'w').write('<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="1000"><rect width="1600" height="1000" fill="#fff"/>%s</svg>' % ''.join(rows))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'preview')
