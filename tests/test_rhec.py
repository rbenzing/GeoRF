import unittest
from itertools import product
import numpy as np
from georf.rhec import RHEC, rank_mod, translate_message, weyl_phase_grid, compose

class RHECTests(unittest.TestCase):
    def test_exact_small_distance(self):
        for affine,expected in [(False,12),(True,8)]:
            c=RHEC(5,2,affine=affine); G=c.generator()
            words=np.array(list(product(range(5),repeat=c.k)))@G%5
            self.assertEqual(rank_mod(G,5),c.k)
            self.assertEqual(np.count_nonzero(words[1:],axis=1).min(),expected)
    def test_matrix_product(self):
        for affine in (False,True):
            c=RHEC(5,2,affine=affine); rng=np.random.default_rng(8)
            msg=rng.integers(0,5,c.k); points=c.points(); blocks=[]; off=0
            for exps in c.exponents:
                v=[sum(int(msg[off+i])*np.prod([int(a)**d for a,d in zip(pt,e)]) for i,e in enumerate(exps))%5 for pt in points]
                blocks.append(v); off+=len(exps)
            V=np.array([[t**j%5 for t in range(5)] for j in range(c.r+1)])
            np.testing.assert_array_equal(np.array(blocks).T@V%5,c.evaluate(msg))
    def test_disjoint_fiber_helpers(self):
        c=RHEC(7,3,affine=True); w=c.evaluate(np.arange(c.k)%7)
        for t in range(7):
            helpers=[x for x in range(7) if x!=t]
            for i in range(0,6,2):
                u,v=helpers[i:i+2]
                for row in w: self.assertEqual(c.recover_fiber(t,[(u,row[u]),(v,row[v])]),row[t])
    def test_weyl_unknown_channel_collision(self):
        c=RHEC(5,2,affine=True); zero=np.zeros(c.k,dtype=int)
        g=(np.array([0]),np.array([1]),0)
        other=translate_message(c,zero,*g)
        self.assertTrue(np.any(other))
        np.testing.assert_allclose(weyl_phase_grid(c.phase(zero).reshape(5,5),*g,5),c.phase(other).reshape(5,5))
    def test_covariance_and_composition(self):
        c=RHEC(7,3,affine=True); rng=np.random.default_rng(12)
        for _ in range(12):
            msg=rng.integers(0,7,c.k); s=c.phase(msg).reshape(7,7,7)
            g=(rng.integers(0,7,2),rng.integers(0,7,2),int(rng.integers(0,7)))
            h=(rng.integers(0,7,2),rng.integers(0,7,2),int(rng.integers(0,7)))
            np.testing.assert_allclose(weyl_phase_grid(s,*g,7),c.phase(translate_message(c,msg,*g)).reshape(s.shape))
            np.testing.assert_allclose(weyl_phase_grid(weyl_phase_grid(s,*h,7),*g,7),weyl_phase_grid(s,*compose(g,h,7),7))
    def test_projective_action_rejected(self):
        c=RHEC(5,2)
        with self.assertRaises(ValueError): translate_message(c,np.zeros(c.k,dtype=int),[0],[0],0)
