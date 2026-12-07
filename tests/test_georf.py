import unittest,itertools,subprocess
import numpy as np
from cryptography.exceptions import InvalidTag
from georf.codes import *
from georf import phy
from georf.session import Session,fragments,reassemble,pack,unpack,handshake,loopback
from georf.modern import polar,sparse_check
class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.gs=generators()
    def test_blowup(self):
        for m in (2,3,4):
            a,t,x=blowup(3,m); self.assertEqual(len(t),3*(3**m-1)//2);self.assertEqual(len(np.unique(x,axis=0)),3**m);self.assertEqual(sum(t==0),(3**m-1)//2);self.assertEqual(len(np.unique(x[t!=0],axis=0)),sum(t!=0))
    def test_distance(self):
        self.assertEqual(distance(self.gs['nested_geometry'])[0],18);self.assertEqual(distance(self.gs['random_search'])[0],19)
    def test_all_single_erasures(self):
        _,w=codebook(self.gs['nested_geometry']);self.assertTrue(np.all(w.reshape(-1,13,3).sum(axis=2)%3==0))
        for j in range(39):
            x=w.copy();x[:,j]=-1; a=j//3*3; helpers=[k for k in range(a,a+3) if k!=j];x[:,j]=-x[:,helpers].sum(axis=1)%3;np.testing.assert_array_equal(x,w)
        for row in w[::73]:
            for j in range(39):
                x=row.copy();x[j]=-1;np.testing.assert_array_equal(recover_local(x),row)
    def test_global(self):
        g=self.gs['nested_geometry'];w=codebook(g)[1][42];x=w.copy();x[:17]=-1;np.testing.assert_array_equal(recover_global(g,x),w);self.assertIsNone(recover_global(g,np.full(39,-1)))
        x=w.copy();x[0]=(x[0]+1)%3
        with self.assertRaises(ValueError):recover_global(g,x)
    def test_phy(self):
        for data in (b'',bytes(range(256)),b'radio link'):
            iq=phy.encode(data);self.assertEqual(phy.decode(phy.channel(iq,db=20,delay=13,phase=1.7)),data)
        with self.assertRaises(ValueError):phy.decode(np.zeros(400,dtype=complex))
        with self.assertRaises(ValueError):phy.encode(bytes(phy.MAX_PAYLOAD+1))
    def test_fragment(self):
        data=bytes(range(256))*13;f=fragments(data);self.assertEqual(reassemble(f[::-1]),data)
        for bad in (f[:-1],f+[f[0]],f[:-1]+[f[-1][:-1]]):
            with self.assertRaises(ValueError):reassemble(bad)
        self.assertEqual(unpack(pack(b'a',b'b'),2),[b'a',b'b'])
        with self.assertRaises(ValueError):unpack(pack(b'a')+b'x',1)
    def test_session(self):
        a=Session(b'x'*32,b'transcript',True);b=Session(b'x'*32,b'transcript',False);rec=a.seal(b'hello');self.assertEqual(b.open(rec),b'hello')
        with self.assertRaises(ValueError):b.open(rec)
        rec=a.seal(b'new');bad=rec[:-1]+bytes([rec[-1]^1])
        with self.assertRaises(InvalidTag):b.open(bad)
        self.assertEqual(b.open(rec),b'new');self.assertEqual(a.open(b.seal(b'ack')),b'ack')
        with self.assertRaises(ValueError):a.seal(bytes(8193))
    def test_controls(self):
        self.assertEqual(rank(polar(),2),9);self.assertEqual(rank(sparse_check(),2),9)
    def test_pqc_iq(self):
        i,r=handshake();self.assertEqual(r.open(loopback(i.seal(b'hello'))),b'hello')
if __name__=='__main__':unittest.main()
