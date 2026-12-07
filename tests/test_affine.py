import unittest
import numpy as np
from georf.affine import weyl, compose, experiment

class AffineTests(unittest.TestCase):
    def test_composition(self):
        x=np.arange(5)+1j*np.arange(5)[::-1]
        g,h=(2,3,1),(4,2,2)
        np.testing.assert_allclose(weyl(weyl(x,*h),*g),weyl(x,*compose(g,h,5)),atol=1e-12)
        self.assertNotEqual(compose(g,h,5),compose(h,g,5))
    def test_unitary_control(self):
        r=experiment(frames=128)
        self.assertEqual(r['decision_agreement'],128)
        self.assertLess(r['energy_max_error'],1e-10)
