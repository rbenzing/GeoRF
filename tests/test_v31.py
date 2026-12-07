import unittest,tempfile,importlib.util
from pathlib import Path
import numpy as np
from georf import geopnt,structured,shaping,offline_hal,rate_study,sample_lab
from georf.delay import ml_channel

class V31(unittest.TestCase):
    def test_decoder(self):
        rng=np.random.default_rng(31);b=shaping.book();ids=rng.integers(256,size=1024);h=rng.normal(size=(1024,15))+1j*rng.normal(size=(1024,15));y=h*b[ids]+rng.normal(size=h.shape)+1j*rng.normal(size=h.shape)
        np.testing.assert_array_equal(structured.decode(y,h),ml_channel(y*h.conj(),b))
        np.testing.assert_array_equal(structured.decode(b),np.arange(256))
    def test_decoder_invalid(self):
        for v in [np.zeros(15),np.zeros((1,14)),np.full((1,15),np.nan)]:
            with self.assertRaises(ValueError):structured.decode(v)
        with self.assertRaises(ValueError):structured.decode(np.zeros((1,15)),batch=0)
    def test_no_consent(self):
        c=geopnt.Context.from_fix(20,30,10,1234)
        self.assertEqual(c,geopnt.Context());self.assertEqual(geopnt.unpack(geopnt.pack(b'hello',c)),(c,b'hello'));self.assertFalse(c.fresh(10))
    def test_malformed(self):
        raw=geopnt.pack(b'')
        for bad in [raw[:5],b'wrong'+raw[5:],raw[:4]+b'\x02'+raw[5:],raw[:5]+b'\x01'+raw[6:],raw+b'x'*16001]:
            with self.assertRaises(ValueError):geopnt.unpack(bad)
        with self.assertRaises(ValueError):geopnt.pack(b'',geopnt.Context(minute=1))
        with self.assertRaises(ValueError):geopnt.pack(bytearray())
    @unittest.skipUnless(importlib.util.find_spec('h3'),'optional H3 unavailable')
    def test_h3_real(self):
        import h3
        c=geopnt.Context.from_fix(0,179.999,12,1200,consent=True)
        self.assertEqual(c.cell,h3.latlng_to_cell(0,179.999,4));self.assertEqual(c.uncertainty_m,100);self.assertTrue(c.fresh(21));self.assertFalse(c.fresh(30));self.assertEqual(geopnt.unpack(geopnt.pack(b'a',c)),(c,b'a'))
        self.assertEqual(h3.get_resolution(c.coarsen(2).cell),2)
        with self.assertRaises(ValueError):c.coarsen(5)
        with self.assertRaises(ValueError):geopnt.Context.from_fix(91,0,1,1200,consent=True)
        with self.assertRaises(ValueError):geopnt.Context.from_fix(0,0,1,1200,resolution=6,consent=True)
    def test_hal(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'iq';offline_hal.write_frame(p,b'hello');self.assertEqual(offline_hal.read_frame(p),b'hello')
            with self.assertRaises(FileExistsError):offline_hal.write_frame(p,b'other')
            p.write_bytes(b'x');self.assertRaises(ValueError,offline_hal.read_frame,p)
    def test_rate(self):
        rows=rate_study.study();self.assertTrue(any(r['n']==12 and r['k']==5 for r in rows));self.assertTrue(all(r['d']>0 for r in rows))
    def test_fir(self):
        self.assertLess(sample_lab.experiment()['noiseless_max_error'],1e-12)
        with self.assertRaises(ValueError):sample_lab.fit(np.zeros(10),np.zeros(12),3)

    def test_stream_framing(self):
        from georf import telemetry_stream as stream
        import socket,struct
        a,b=socket.socketpair()
        with a,b:
            a.settimeout(1);b.settimeout(1)
            stream.send(a,b'hello');self.assertEqual(stream.receive(b),(geopnt.Context(),b'hello'))
            a.sendall(struct.pack('>I',0xffffffff));self.assertRaises(ValueError,stream.receive,b)
    def test_structured_phy(self):
        from georf import phy,phy4
        data=bytes(range(256));iq=phy.channel(phy4.encode(data),db=22,seed=31)
        self.assertEqual(phy4.decode(iq,structured=True),data)
