"""Acceptance checks for the bracket and long arm. Run standalone or under pytest."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tools.compare_ribs import example
from core import lighten
from core.delaunay_styles import STYLES
from core.geom import segs_to_poly, poly_area, dist


class RibTests(unittest.TestCase):
    def test_bearing_routes(self):
        for span in (40, 42, 46):
            p = lighten.Params(web=3.75, margin=6, ring=6, r=2, span=span)
            r = lighten.run(*example(True), p, STYLES[1])
            self.assertFalse(r['warnings'])
            edges = [((w.ax, w.ay), (w.bx, w.by)) for w in r['webs']]
            self.assertTrue(any(a == (45,59) and dist(b,(0,59)) < 0.01 for a,b in edges))
            self.assertTrue(any(a == (155,29) and 65 < b[0] < 130 and 45 < b[1] < 75 for a,b in edges))

    def test_full_width_corner_connections(self):
        for span in (40, 42, 46):
            p = lighten.Params(web=3.75, margin=6, ring=6, r=2, span=span)
            result = lighten.run(*example(True), p, STYLES[1])
            spokes = [w for w in result['webs'] if (w.ax, w.ay) == (155, 29)]
            self.assertTrue(any(dist((w.bx, w.by), (180, 29)) < .01 for w in spokes))
            if span == 42:
                self.assertTrue(any(131 < w.bx < 133 and 22 < w.by < 25 for w in spokes))
            if span == 46:
                self.assertTrue(any((w.bx, w.by) == (90, 18) for w in spokes))
            # Check the geometry returned by tracing as well as the rib inputs.
            # Every sampled point on a pocket must stay outside the spoke capsule.
            from core.geom import seg_point_dist
            for w in spokes:
                self.assertGreaterEqual(w.w * 2, p.web)
                for pocket in result['pockets']:
                    for q in segs_to_poly(pocket, .15):
                        d, _ = seg_point_dist((w.ax,w.ay), (w.bx,w.by), q)
                        self.assertGreaterEqual(d, p.web/2 - .04)

    def test_examples(self):
        for mode in STYLES:
            for bracket in (True, False):
                p = lighten.Params(web=3.75 if mode==STYLES[1] else 5, margin=6, ring=6, r=2)
                r = lighten.run(*example(bracket), p, mode)
                self.assertFalse(r['warnings'])
                self.assertGreater(len(r['pockets']), 5)
                for pocket in r['pockets']:
                    self.assertTrue(all(s[0] in ('L','A') for s in pocket))
                    poly = segs_to_poly(pocket, 0.4)
                    self.assertGreaterEqual(abs(poly_area(poly)), 0.06*p.span**2)
                    for q in poly:
                        self.assertGreaterEqual(r['domain'].nearest_boundary(q)[0], 5.94)
                        for h in r['domain'].holes:
                            self.assertGreaterEqual(dist(q,(h.x,h.y))-h.r, 5.94)

    def test_size_control(self):
        p = lighten.Params(web=3.75, margin=6, ring=6, r=2)
        a = lighten.run(*example(True), p, STYLES[1])
        p.min_pocket = 350
        b = lighten.run(*example(True), p, STYLES[1])
        self.assertLess(len(b['pockets']),len(a['pockets']))
        self.assertTrue(b['pockets'])


if __name__=='__main__':
    unittest.main()
