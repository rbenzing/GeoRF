import hashlib
import unittest
import numpy as np
from georf import phy,phy2,phy3,phy4,shaping
from georf.glued import GluedCode
from georf.shape_profile import MULTIPLIERS,IDS
from georf.delay import ml_channel

class Validation23(unittest.TestCase):
    def test_frozen_public_profile(self):
        self.assertEqual(len(set(IDS)),256)
        self.assertEqual(len(MULTIPLIERS),15)
        self.assertTrue(all(m in (1,2) for m in MULTIPLIERS))
        digest=hashlib.sha256(np.array((*MULTIPLIERS,*IDS),dtype='<u2').tobytes()).hexdigest()
        self.assertEqual(digest,EXPECTED)
        b=shaping.book();self.assertFalse(b.flags.writeable)
        np.testing.assert_allclose(abs(b),1)
        np.testing.assert_array_equal(ml_channel(b,b),np.arange(256))
    def test_distance_and_bound(self):
        old=shaping.previous_book();new=shaping.book()
        self.assertAlmostEqual(shaping.distances(new)['min_squared_distance'],16.909830056250527)
        self.assertEqual(shaping.distances(new)['nearest_pairs'],6)
        self.assertLess(shaping.pair_bound(new,2),shaping.pair_bound(old,2))
    def test_local_recovery_after_inverse_labeling(self):
        code=GluedCode(affine=True)
        mapped=(code.words[list(IDS)]*np.array(MULTIPLIERS))%5
        inv=np.array([pow(m,-1,5) for m in MULTIPLIERS]);w=(mapped*inv%5).reshape(-1,5,3)
        for j in range(3):
            coeff=np.array([1,-2,1]);others=[k for k in range(3) if k!=j]
            recovered=-(w[:,:,others]@coeff[others])*pow(int(coeff[j])%5,-1,5)%5
            np.testing.assert_array_equal(recovered,w[:,:,j])
    def test_profile_roundtrip(self):
        for data in (b'',bytes(range(256)),b'v4 regression'*17):
            self.assertEqual(phy4.decode(phy.channel(phy4.encode(data),db=22,seed=23)),data)
    def test_profile_mismatch(self):
        for other in (phy2,phy3):
            for tx,rx in ((phy4,other),(other,phy4)):
                with self.assertRaises(ValueError):rx.decode(tx.encode(b'version check'))
    def test_malformed(self):
        for x in (np.array([]),np.zeros((2,3)),np.array([np.nan+0j]),np.zeros(100)):
            with self.assertRaises(ValueError):phy4.decode(x)
        with self.assertRaises(ValueError):phy4.encode(b'a'*(phy2.MAX_PAYLOAD+1))
    def test_benchmark_smoke(self):
        r=shaping.benchmark(8,23);self.assertEqual(len(r['results']),10)
        self.assertTrue(all(0<=x<=8 for row in r['results'] for x in row['errors'].values()))
    def test_refinement_objective(self):
        w=GluedCode(affine=True).words*np.array(MULTIPLIERS)%5
        ids=np.array(IDS);new,h=shaping.refine(w,ids,steps=1)
        self.assertEqual(len(set(new.tolist())),256)
        d=shaping.metric(w[new,None,:],w[None,new,:])[np.triu_indices(256,1)]
        self.assertGreaterEqual(int(d.min()),shaping.FLOOR)
        self.assertTrue(all(x<0 for x in h))

EXPECTED='6b16604e404f3dc496f7871d5b31d4b31b5ddb28b05cbf3fb658813d8ff2a45f'
