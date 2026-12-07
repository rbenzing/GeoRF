# SPDX-License-Identifier: Apache-2.0
"""Telemetry context, canonical record parsing and bounded stream framing."""

import importlib.util
import socket
import struct
import unittest

from georf.telemetry import geopnt, stream


class ContextTests(unittest.TestCase):
    def test_no_consent_retains_nothing(self):
        context = geopnt.Context.from_fix(20, 30, 10, 1234)
        self.assertEqual(context, geopnt.Context())
        self.assertEqual(geopnt.unpack(geopnt.pack(b"hello", context)), (context, b"hello"))
        self.assertFalse(context.fresh(10))

    def test_malformed_records(self):
        raw = geopnt.pack(b"")
        self.assertEqual(len(raw), 26)
        bad = [
            raw[:5],
            b"wrong" + raw[5:],
            raw[:4] + b"\x02" + raw[5:],
            raw[:5] + b"\x01" + raw[6:],
            raw + b"x" * 16001,
        ]
        for record in bad:
            with self.assertRaises(ValueError):
                geopnt.unpack(record)
        with self.assertRaises(ValueError):
            geopnt.pack(b"", geopnt.Context(minute=1))
        with self.assertRaises(ValueError):
            geopnt.pack(bytearray())

    @unittest.skipUnless(importlib.util.find_spec("h3"), "optional H3 package is not installed")
    def test_with_the_real_h3_library(self):
        import h3

        context = geopnt.Context.from_fix(0, 179.999, 12, 1200, consent=True)
        self.assertEqual(context.cell, h3.latlng_to_cell(0, 179.999, 4))
        self.assertEqual(context.uncertainty_m, 100)
        self.assertTrue(context.fresh(21))
        self.assertFalse(context.fresh(30))
        self.assertEqual(geopnt.unpack(geopnt.pack(b"a", context)), (context, b"a"))
        self.assertEqual(h3.get_resolution(context.coarsen(2).cell), 2)
        with self.assertRaises(ValueError):
            context.coarsen(5)
        with self.assertRaises(ValueError):
            geopnt.Context.from_fix(91, 0, 1, 1200, consent=True)
        with self.assertRaises(ValueError):
            geopnt.Context.from_fix(0, 0, 1, 1200, resolution=6, consent=True)


class StreamTests(unittest.TestCase):
    def test_framing_and_length_bound(self):
        a, b = socket.socketpair()
        with a, b:
            a.settimeout(1)
            b.settimeout(1)
            stream.send(a, b"hello")
            self.assertEqual(stream.receive(b), (geopnt.Context(), b"hello"))
            a.sendall(struct.pack(">I", 0xFFFFFFFF))
            with self.assertRaises(ValueError):
                stream.receive(b)

    def test_incomplete_record(self):
        a, b = socket.socketpair()
        with a, b:
            b.settimeout(1)
            a.sendall(struct.pack(">I", 40) + b"short")
            a.close()
            with self.assertRaises(EOFError):
                stream.receive(b)


if __name__ == "__main__":
    unittest.main()
