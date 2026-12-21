"""Regression cases from the six-part review."""
import os
import sys
import unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import lighten
from core.geom import fillet_polygon, segs_to_poly
from tools.compare_ribs import example
from tools.render import plate_a


class AdaptiveTests(unittest.TestCase):
    def setUp(self):
        self.p = lighten.make_params(lighten.load_config(), 'Aluminum', 'Default', 3.175)

    def test_presets(self):
        self.assertEqual(self.p.web, 3.75)
        self.assertEqual(len(lighten.MODES), 7)
        self.assertEqual(lighten.LEVELS, ['Default', 'Reinforced', 'Competition'])

    def test_middle_braces(self):
        result = lighten.run(*example(False), self.p, 'Truss')
        spans = [w for w in result['webs'] if abs(w.ay-w.by)>70 and 85<(w.ax+w.bx)/2<215]
        self.assertGreaterEqual(len(spans), 2)
        self.assertTrue(all(w.w*2 >= self.p.web for w in spans))

    def test_strip_symmetry(self):
        for x,y in [(150,25),(25,150)]:
            outline = fillet_polygon([(0,0),(x,0),(x,y),(0,y)], [4]*4)
            result = lighten.run(outline, [], self.p, 'Voronoi')
            coords = sorted(w.ax if x>y else w.ay for w in result['webs'])
            self.assertGreaterEqual(len(coords), 3)
            for a,b in zip(coords, reversed(coords)):
                self.assertAlmostEqual(a+b, 150)

    def test_motor_clearance(self):
        outer, holes, key = plate_a()
        for style in lighten.MODES[:4]:
            result = lighten.run(outer, holes, self.p, style, key)
            polys = [segs_to_poly(loop, .2) for loop in result['pockets']]
            def cut(x,y):
                return any(sum((a[1]>y)!=(b[1]>y) and
                               x<a[0]+(y-a[1])*(b[0]-a[0])/(b[1]-a[1])
                               for a,b in zip(poly,poly[1:]+poly[:1]))%2 for poly in polys)
            self.assertFalse(any(cut(x,45) for x in range(58,97)),style)
            for sign in (-1,1):
                self.assertTrue(any(cut(x,45+sign*8) for x in range(60,72)),style)


if __name__ == '__main__':
    unittest.main()
