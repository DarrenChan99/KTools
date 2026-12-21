import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from commands import support
from core import belt, pulley, lighten


class ReleaseChecks(unittest.TestCase):
    def test_overlap(self):
        with self.assertRaisesRegex(belt.BeltError,'overlap'):
            belt.build('HTD 5mm',belt.layout('2 Pulleys',False,10,16,16))

    def test_reversed_centers(self):
        with self.assertRaisesRegex(belt.BeltError,'greater than zero'):
            belt.layout('2 Pulleys',False,-10,16,16)

    def test_pulley_countersink(self):
        with self.assertRaisesRegex(pulley.PulleyError,'mounting cut'):
            pulley.validate(dict(profile='HTD 5mm',teeth=22,bore=12,bore_type='Round',tol=.2,
                                 mount='Countersink',length=10,flanges=False,recess=False,pilot=False))

    def test_blank_outline(self):
        with self.assertRaisesRegex(lighten.LightenError,'flat face'):
            lighten.run([],[],lighten.Params())

    def test_diagnostics(self):
        with TemporaryDirectory() as folder:
            target=Path(folder)/'KTools.log'
            with patch.object(support,'LOG',target):
                msg=support.explain('Lighten','making a sketch',RuntimeError('technical detail'))
                self.assertNotIn('technical detail',msg)
                self.assertIn('technical detail',target.read_text())
                self.assertIn(msg.split('Help code ')[1][:8],target.read_text())
                self.assertIn('Sketch only',msg)

    def test_unwritable_log(self):
        with TemporaryDirectory() as folder:
            with patch.object(support,'LOG',Path(folder)):
                self.assertIn('could not be saved',support.explain('Belt','creating',RuntimeError('failed')))


if __name__=='__main__':
    unittest.main()
