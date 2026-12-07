import unittest,hashlib
import numpy as np
from georf import selection,pilot_budget,phy,phy2,phy3
from georf.glued import GluedCode
from georf.delay import ml_channel

class Validation22(unittest.TestCase):
    def test_byte_book(self):
        ids=selection.selected_ids();self.assertEqual(len(set(ids)),256)
        self.assertEqual(hashlib.sha256(np.array(ids,dtype='<u2').tobytes()).hexdigest(),EXPECTED)
        c=GluedCode(affine=True);w=c.words[list(ids)].reshape(-1,5,3)
        np.testing.assert_array_equal((w[:,:,0]+w[:,:,2]-2*w[:,:,1])%5,0)
        b=selection.book();self.assertFalse(b.flags.writeable)
        np.testing.assert_array_equal(ml_channel(b,b),np.arange(256))
        d=selection.distances(b);self.assertAlmostEqual(d['min_squared_distance'],15);self.assertEqual(d['nearest_pairs'],22)
    def test_profile_roundtrip(self):
        for data in (b'',bytes(range(256)),b'hello world'*33):
            for codec in (phy2,phy3):
                self.assertEqual(codec.decode(phy.channel(codec.encode(data),db=22,seed=113)),data)
    def test_profile_mismatch(self):
        for tx,rx in ((phy2,phy3),(phy3,phy2)):
            with self.assertRaises(ValueError):rx.decode(tx.encode(b'profile check'))
    def test_bad_input(self):
        for iq in (np.array([complex(float('nan'),0)]),np.zeros(100),np.zeros((2,3)),np.array([])):
            with self.assertRaises(ValueError):phy3.decode(iq)
        with self.assertRaises(ValueError):phy3.encode(b'X'*(phy2.MAX_PAYLOAD+1))
    def test_small_benchmark(self):
        r=selection.benchmark(8,seed=1);self.assertEqual(len(r['results']),8)
        for row in r['results']:
            self.assertTrue(all(0<=n<=8 for n in row['errors'].values()))
        p=pilot_budget.benchmark(2,4);self.assertEqual(p['pilot_fraction'],{'1':.2,'2':1/3,'4':.5})
        self.assertTrue(all(x['data_blocks']==8 for x in p['results']))

EXPECTED='e4b545b83ddd20e71376d4db0e020b1c023642941ef30a01bd9eff4c47897c49'
