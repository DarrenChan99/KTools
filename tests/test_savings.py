import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import savings


class SavingsTests(unittest.TestCase):
    stats=dict(removed_area=1000.,removed_pct=40.,pockets=4,key_holes=1)

    def test_through(self):
        self.assertEqual(savings.estimate(self.stats,4,None,2.7),(10.8,40.))
        self.assertIn('If cut through',savings.summary(self.stats,4,None,2.7,True))

    def test_depth(self):
        self.assertEqual(savings.estimate(self.stats,4,1,2.7),(2.7,10.))
        self.assertIn('40.0% of face area',savings.summary(self.stats,4,1,2.7,False))

    def test_missing_thickness(self):
        self.assertEqual(savings.estimate(self.stats,None,None,2.7),(None,None))
        self.assertEqual(savings.estimate(self.stats,None,1,2.7),(2.7,None))

    def test_density(self):
        for v in ('nan','inf','0','-2','',None):
            self.assertIsNone(savings.density(v))
        self.assertEqual(savings.density('1,24'),1.24)
        self.assertEqual(savings.estimate(self.stats,4,1,None),(None,10.))


if __name__=='__main__':
    unittest.main()
