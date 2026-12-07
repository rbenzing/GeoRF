import unittest,copy,pickle
import numpy as np
from georf import polar_ref,block_channel,phy2
from georf.delay import channel,ml_channel
from georf.session import Session,pack,unpack,fragments,reassemble
from cryptography.exceptions import InvalidTag

class Validation21(unittest.TestCase):
    def test_polar_reference(self):
        w=polar_ref.polar_words();self.assertEqual(w.shape,(256,32));self.assertEqual(len(np.unique(w,axis=0)),256)
        self.assertEqual(np.count_nonzero(w[1:],axis=1).min(),8)
        for b in polar_ref.books().values():
            np.testing.assert_allclose(np.linalg.norm(b,axis=1)**2,16)
            np.testing.assert_array_equal(ml_channel(b,b),np.arange(256))
    def test_pilot_recovery(self):
        p=block_channel.pilot();grid=[(a,b) for a in range(3) for b in range(-1,2)]
        paths=[(0,0,.9),(2,-1,.3j)];y=channel(p,paths);est=block_channel.estimate(y,p,grid,2)
        np.testing.assert_allclose(channel(p,est),y,atol=1e-12)
        self.assertEqual({(a,b) for a,b,_ in est},{(a,b) for a,b,_ in paths})
    def test_bad_pilot(self):
        for y,p,g,k in [(np.zeros(15),np.zeros(15),[(0,0)],1),(np.zeros(14),np.ones(15),[(0,0)],1),(np.ones(15),np.ones(15),[(0,0),(0,0)],2)]:
            with self.assertRaises(ValueError):block_channel.estimate(y,p,g,k)
    def test_fragments_and_parser(self):
        data=b'Z'*1025;f=fragments(data);self.assertEqual(reassemble(f[::-1]),data)
        for parts in [f[:-1],f+[f[0]],[b''],[f[0],f[1][:-1],f[2]],[]]:
            with self.assertRaises(ValueError):reassemble(parts)
        rng=np.random.default_rng(121)
        for _ in range(500):
            garbage=rng.bytes(int(rng.integers(0,100)))
            with self.assertRaises(ValueError):unpack(garbage,3)
        self.assertEqual(unpack(pack(b'',b'abc',b'123'),3),[b'',b'abc',b'123'])
    def test_record_state_after_failure(self):
        a=Session(b'k'*32,b'transcript',True);b=Session(b'k'*32,b'transcript',False)
        one=a.seal(b'first');two=a.seal(b'second')
        with self.assertRaises(ValueError):b.open(two)
        with self.assertRaises(InvalidTag):b.open(one[:-1]+bytes([one[-1]^1]))
        self.assertEqual(b.recv_seq,0);self.assertEqual(b.open(one),b'first');self.assertEqual(b.open(two),b'second')
        for f in (copy.copy,copy.deepcopy,pickle.dumps):
            with self.assertRaises(TypeError):f(a)
    def test_recovery_rejects_noninteger(self):
        for invalid in (np.full(15,.5),np.full(15,np.nan),np.full(15,2**63,dtype=np.uint64)):
            with self.assertRaises(ValueError):phy2.code().recover(invalid)
    def test_noise_only_rejection(self):
        rng=np.random.default_rng(222)
        for _ in range(20):
            z=rng.normal(size=1400)+1j*rng.normal(size=1400)
            with self.assertRaises(ValueError):phy2.decode(z)
