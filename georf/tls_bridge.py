"""Loopback-only test bridge: TLS bytes traverse simulated IQ frames unchanged.
Not a networking service or production transport. Bound to localhost, one connection
per context, bounded chunks/timeouts. No radio devices are opened.
"""
import socket,threading
from . import phy,phy2,phy3,phy4

class IQBridge:
    def __init__(self,server_port,profile="v2"):
        if profile not in ("v2","v3","v4"):raise ValueError("unknown IQ profile")
        self.codec={"v2":phy2,"v3":phy3,"v4":phy4}[profile]
        self.server_port=server_port;self.metrics={'frames':0,'wire_bytes':0,'iq_samples':0};self.errors=[];self.lock=threading.Lock();self.sockets=[]
    def __enter__(self):
        self.listener=socket.socket();self.listener.bind(('127.0.0.1',0));self.listener.listen(1);self.listener.settimeout(15);self.port=self.listener.getsockname()[1]
        self.thread=threading.Thread(target=self._run,daemon=True);self.thread.start();return self
    def _run(self):
        try:
            incoming,_=self.listener.accept();self.sockets.append(incoming)
            outgoing=socket.create_connection(('127.0.0.1',self.server_port),timeout=15);self.sockets.append(outgoing)
            incoming.settimeout(15);outgoing.settimeout(15)
            def pump(src,dst):
                try:
                    while True:
                        data=src.recv(512)
                        if not data:break
                        iq=self.codec.encode(data)
                        recovered=self.codec.decode(phy.channel(iq,db=23,seed=155,delay=13))
                        if recovered!=data:raise ValueError('IQ bridge data mismatch')
                        with self.lock:
                            self.metrics['frames']+=1;self.metrics['wire_bytes']+=len(data);self.metrics['iq_samples']+=len(iq)
                        dst.sendall(recovered)
                    try:dst.shutdown(socket.SHUT_WR)
                    except OSError:pass
                except Exception as e:
                    with self.lock:self.errors.append(repr(e))
                    for s in (src,dst):
                        try:s.shutdown(socket.SHUT_RDWR)
                        except OSError:pass
            a=threading.Thread(target=pump,args=(incoming,outgoing),daemon=True);b=threading.Thread(target=pump,args=(outgoing,incoming),daemon=True)
            a.start();b.start();a.join();b.join()
        except Exception as e:self.errors.append(repr(e))
        finally:
            for s in self.sockets:s.close()
    def __exit__(self,kind,value,tb):
        self.thread.join(20)
        if self.thread.is_alive():
            for s in self.sockets:
                try:s.shutdown(socket.SHUT_RDWR)
                except OSError:pass
            self.listener.close();self.thread.join(2);raise RuntimeError('bridge did not terminate')
        self.listener.close()
        if self.errors and kind is None:raise RuntimeError(f'IQ bridge failed: {self.errors}')
