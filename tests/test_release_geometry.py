"""Check every bracket style and level, and rotated selection geometry."""
import math,os,sys,unittest
sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core import lighten
from core.geom import segs_to_poly, seg_point_dist
from tools.compare_ribs import example
from tools.render import plate_b


class ReleaseGeometry(unittest.TestCase):
    def test_corner_corridors(self):
        cfg=lighten.load_config()
        for style in lighten.MODES:
            for level in lighten.LEVELS:
                with self.subTest(style=style,level=level):
                    params=lighten.make_params(cfg,'Aluminum',level,3.175)
                    result=lighten.run(*example(True),params,style)
                    self.assertFalse(result['warnings'])
                    ties=lighten.adaptive.corner_ties(result['domain'],params)
                    self.assertEqual({(w.ax,w.ay) for w in ties},{(17,16),(17,100)})
                    for pocket in result['pockets']:
                        pts=segs_to_poly(pocket,.2)
                        for w in ties:
                            gap=min(seg_point_dist((w.ax,w.ay),(w.bx,w.by),p)[0] for p in pts)
                            self.assertGreaterEqual(gap,w.w-.05)

    def test_rotated_l(self):
        outer,slots,_=plate_b()
        for angle in [0, .23, 1.57, 3.59]:
            c,s=math.cos(angle),math.sin(angle)
            def rotate(loop):
                return [(e[0],*((x*c-y*s,x*s+y*c) for x,y in e[1:])) for e in loop]
            for holes in ([],[rotate(slots[0])]):
                modes=lighten.ranked_modes(lighten.Domain(rotate(outer),holes))
                self.assertEqual(modes[0],'Voronoi')
                self.assertNotIn('Truss',modes)
        self.assertEqual(len(lighten.ranked_modes(lighten.Domain(*example(True)))),5)

if __name__=='__main__':
    unittest.main()
