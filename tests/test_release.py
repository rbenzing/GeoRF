import tempfile,unittest,subprocess
from pathlib import Path
import numpy as np
from georf import phy
from georf.codes import generators,codebook,scale_four
from georf.chartdecode import ChartDecoder
from georf.benchmark import ml,constellation
from georf.certificate import verify
from georf.session import handshake,Session

class ReleaseTests(unittest.TestCase):
    def test_chart_exact(self):
        rng=np.random.default_rng(19)
        for g in (generators()['nested_geometry'],scale_four()['nested_geometry_4d']):
            book=constellation()[codebook(g)[1]]; n=g.shape[1]
            h=(rng.normal(size=(32,n))+1j*rng.normal(size=(32,n))) / np.sqrt(2)
            rx=h*book[rng.integers(len(book),size=32)]+rng.normal(size=(32,n))+1j*rng.normal(size=(32,n))
            np.testing.assert_array_equal(ChartDecoder(g).decode(rx,h),ml(rx,book,h))
    def test_certificate(self):
        out=verify();self.assertEqual(out['3d']['single_erasure_cases'],729*39);self.assertEqual(out['4d']['single_erasure_cases'],6561*120)
    def test_file_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'frame.iq'; phy.save_iq(p,phy.encode(b'file exchange'));self.assertEqual(phy.decode(phy.load_iq(p)),b'file exchange');p.write_bytes(b'bad')
            with self.assertRaises(ValueError):phy.load_iq(p)
    def test_handshake_rejects_tampering(self):
        count=0
        def link(msg):
            nonlocal count
            count+=1
            if count==2:return msg[:-1]+bytes([msg[-1]^1])
            return msg
        with self.assertRaises(subprocess.CalledProcessError):handshake(link)
    def test_session_limits(self):
        a=Session(b'x'*32,b'transcript',True);a.send_seq=2**32
        with self.assertRaises(ValueError):a.seal(b'a')
    def test_invalid_iq(self):
        for x in (np.ones((2,3)),np.array([np.nan+0j]),np.zeros(20)):
            with self.assertRaises(ValueError):phy.decode(x)
