# SPDX-License-Identifier: Apache-2.0
"""Loopback-only test bridge: TLS bytes cross simulated IQ frames unchanged.

Not a network service. It binds to localhost, serves one connection, uses
bounded chunks and timeouts, and opens no radio device. Every chunk reuses one
noise seed, so this is a deterministic integration test, not a channel study.
"""

import contextlib
import socket
import threading

from .. import phy
from ..phy.channel import simulate

BRIDGE_PROFILES = ("v2", "v3", "v4", "v5", "v6")
ES_N0_DB = 23.0


class IQBridge:
    def __init__(self, server_port: int, profile: str = phy.DEFAULT_PROFILE):
        if profile not in BRIDGE_PROFILES:
            raise ValueError("unknown IQ profile")
        self.profile = profile
        self.server_port = server_port
        self.metrics = {"frames": 0, "wire_bytes": 0, "iq_samples": 0}
        self.errors: list[str] = []
        self.lock = threading.Lock()
        self.sockets: list[socket.socket] = []

    def __enter__(self):
        self.listener = socket.socket()
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(1)
        self.listener.settimeout(15)
        self.port = self.listener.getsockname()[1]
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        return self

    def _pump(self, source: socket.socket, destination: socket.socket) -> None:
        try:
            while True:
                data = source.recv(512)
                if not data:
                    break
                iq = phy.encode(data, self.profile)
                recovered = phy.decode(simulate(iq, ES_N0_DB, seed=155, delay=13), self.profile)
                if recovered != data:
                    raise ValueError("IQ bridge data mismatch")
                with self.lock:
                    self.metrics["frames"] += 1
                    self.metrics["wire_bytes"] += len(data)
                    self.metrics["iq_samples"] += len(iq)
                destination.sendall(recovered)
            with contextlib.suppress(OSError):
                destination.shutdown(socket.SHUT_WR)
        except Exception as error:
            with self.lock:
                self.errors.append(repr(error))
            for s in (source, destination):
                with contextlib.suppress(OSError):
                    s.shutdown(socket.SHUT_RDWR)

    def _run(self) -> None:
        try:
            incoming, _ = self.listener.accept()
            self.sockets.append(incoming)
            outgoing = socket.create_connection(("127.0.0.1", self.server_port), timeout=15)
            self.sockets.append(outgoing)
            incoming.settimeout(15)
            outgoing.settimeout(15)
            forward = threading.Thread(target=self._pump, args=(incoming, outgoing), daemon=True)
            backward = threading.Thread(target=self._pump, args=(outgoing, incoming), daemon=True)
            forward.start()
            backward.start()
            forward.join()
            backward.join()
        except Exception as error:
            self.errors.append(repr(error))
        finally:
            for s in self.sockets:
                s.close()

    def __exit__(self, kind, value, traceback):
        self.thread.join(30)
        if self.thread.is_alive():
            for s in self.sockets:
                with contextlib.suppress(OSError):
                    s.shutdown(socket.SHUT_RDWR)
            self.listener.close()
            self.thread.join(2)
            raise RuntimeError("bridge did not terminate")
        self.listener.close()
        if self.errors and kind is None:
            raise RuntimeError(f"IQ bridge failed: {self.errors}")
