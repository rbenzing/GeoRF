import unittest
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from georf.glued import GluedCode,independent_parent_generator,rs_control
from georf.rhec import RHEC
from georf.delay import weyl,channel,ml_channel,acquire,unitary
from georf.session import Session,handshake
from georf import phy,phy2
class V2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.c=GluedCode(affine=True)
    def test_independent_generator(self):np.testing.assert_array_equal(independent_parent_generator(),RHEC(5,2).generator())
    def test_constraint_and_invariants(self):
        c=self.c;self.assertTrue(np.all(c.H@c.basis.T%5==0));self.assertEqual((c.n,c.k,c.invariants()['d']),(15,5,6));self.assertEqual(GluedCode(tuple(range(5))).invariants()['d'],12)
    def test_all_local_erasures(self):
        c=self.c;w=c.words.reshape(-1,5,3);np.testing.assert_array_equal((2*w[:,:,1]-w[:,:,0])%5,w[:,:,2]);np.testing.assert_array_equal((2*w[:,:,1]-w[:,:,2])%5,w[:,:,0]);np.testing.assert_array_equal((3*(w[:,:,0]+w[:,:,2]))%5,w[:,:,1]);
        for row in c.words[::101]:
            for j in range(c.n):
                z=row.copy();z[j]=-1;np.testing.assert_array_equal(c.recover(z),row)
        self.assertIsNone(c.recover(np.full(c.n,-1)))
    def test_exact_soft_decoder(self):
        c=self.c;rng=np.random.default_rng(33);h=rng.normal(size=(128,c.n))+1j*rng.normal(size=(128,c.n));y=h*c.book[rng.integers(len(c.book),size=128)]+rng.normal(size=h.shape)+1j*rng.normal(size=h.shape)
        ref=(y*h.conj()@c.book.conj().T).real.argmax(axis=1);np.testing.assert_array_equal(c.decode(y,h),ref)
    def test_weyl_and_unitary(self):
        rng=np.random.default_rng(66);x=rng.normal(size=15)+1j*rng.normal(size=15);np.testing.assert_allclose(np.linalg.norm(x),np.linalg.norm(unitary(x)));y=weyl(x,3,7)*(.5+.2j);a,b,g,_=acquire(y,x);self.assertEqual((a,b),(3,7));self.assertAlmostEqual(g,.5+.2j)
    def test_nonunitary_metric(self):
        b=channel(self.c.book,[(0,0,.7),(1,3,.4j)]);ids=np.arange(0,len(b),31);np.testing.assert_array_equal(ml_channel(b[ids],b),ids)
    def test_phy2(self):
        for data in (b'',bytes(range(256)),b'geometric link'):
            self.assertEqual(phy2.decode(phy.channel(phy2.encode(data),db=23,delay=23,phase=.9)),data)
        for data in (np.zeros(300),np.array([np.nan]),phy2.encode(b'payload')[:500],phy.encode(b'other profile')):
            with self.assertRaises(ValueError):phy2.decode(data)
    def test_session_concurrency(self):
        a=Session(b'x'*32,b't',True);b=Session(b'x'*32,b't',False)
        with ThreadPoolExecutor(max_workers=8) as pool:records=list(pool.map(a.seal,[b'm']*128))
        self.assertEqual(len({r[:8] for r in records}),128)
        for r in sorted(records):self.assertEqual(b.open(r),b'm')
    def test_pqc_new_phy(self):
        a,b=handshake(phy2.loopback);self.assertEqual(b.open(phy2.loopback(a.seal(b'v2'))),b'v2');self.assertEqual(a.open(phy2.loopback(b.seal(b'ack'))),b'ack')
