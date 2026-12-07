import argparse,json
from pathlib import Path
from . import phy,phy2,phy3,phy4
from .session import handshake,loopback
from cryptography.exceptions import InvalidTag

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True)
    s=sub.add_parser('encode');s.add_argument('input');s.add_argument('output');s=sub.add_parser('decode');s.add_argument('input');s.add_argument('output');s=sub.add_parser('encode-v2');s.add_argument('input');s.add_argument('output');s=sub.add_parser('decode-v2');s.add_argument('input');s.add_argument('output');s=sub.add_parser('encode-v3');s.add_argument('input');s.add_argument('output');s=sub.add_parser('decode-v3');s.add_argument('input');s.add_argument('output');s=sub.add_parser('encode-v4');s.add_argument('input');s.add_argument('output');s=sub.add_parser('decode-v4');s.add_argument('input');s.add_argument('output');s=sub.add_parser('secure-demo');s.add_argument('--profile',choices=['v1','v2'],default='v2');a=p.parse_args()
    if a.cmd=='encode':phy.save_iq(a.output,phy.encode(Path(a.input).read_bytes()))
    elif a.cmd=='decode':Path(a.output).write_bytes(phy.decode(phy.load_iq(a.input)))
    elif a.cmd=='encode-v2':
        path=Path(a.input)
        if path.stat().st_size>phy2.MAX_PAYLOAD:raise ValueError('payload too large')
        phy.save_iq(a.output,phy2.encode(path.read_bytes()))
    elif a.cmd=='decode-v2':Path(a.output).write_bytes(phy2.decode(phy.load_iq(a.input)))
    elif a.cmd=='encode-v3':
        path=Path(a.input)
        if path.stat().st_size>phy2.MAX_PAYLOAD:raise ValueError('payload too large')
        phy.save_iq(a.output,phy3.encode(path.read_bytes()))
    elif a.cmd=='decode-v3':Path(a.output).write_bytes(phy3.decode(phy.load_iq(a.input)))
    elif a.cmd=='encode-v4':
        path=Path(a.input)
        if path.stat().st_size>phy2.MAX_PAYLOAD:raise ValueError('payload too large')
        phy.save_iq(a.output,phy4.encode(path.read_bytes()))
    elif a.cmd=='decode-v4':Path(a.output).write_bytes(phy4.decode(phy.load_iq(a.input)))
    else:
        loop=loopback if a.profile=='v1' else phy2.loopback
        i,r=handshake(loop);record=i.seal(b'authenticated PQC radio payload');
        if r.open(loop(record))!=b'authenticated PQC radio payload':raise RuntimeError('payload mismatch')
        try:r.open(record)
        except ValueError:pass
        else:raise AssertionError('replay accepted')
        new=i.seal(b'tamper test');bad=new[:-1]+bytes([new[-1]^1])
        try:r.open(bad)
        except InvalidTag:pass
        else:raise AssertionError('tamper accepted')
        if r.open(new)!=b'tamper test' or i.open(loop(r.seal(b'ack')))!=b'ack':raise RuntimeError('payload mismatch')
        result={'profile':a.profile,'handshake':'PASS','transport':'offline IQ, RRC, AWGN, delay, phase rotation','mutual_key_confirmation':'PASS','payload':'PASS','replay':'rejected','tamper':'rejected','bidirectional':'PASS','scope':'laboratory reference only'};print(json.dumps(result,indent=2))
if __name__=='__main__':main()
