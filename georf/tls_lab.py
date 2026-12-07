"""Local-only OpenSSL mutual TLS interoperability check; optional simulated IQ bridge.
Ephemeral pinned self-signed identities for testing; not a deployment PKI.
"""
import subprocess, tempfile, socket, time, shutil, json
from pathlib import Path

def run(*args):
    return subprocess.run(['openssl',*map(str,args)],capture_output=True,check=True,timeout=20)

def certificate(p,name,purpose,signature="ML-DSA-65"):
    key=p/(name+'.key');cert=p/(name+'.pem')
    run('req','-x509','-newkey',signature,'-noenc','-keyout',key,'-out',cert,'-days','1','-subj',f'/CN={name}', '-addext','basicConstraints=critical,CA:FALSE','-addext','keyUsage=critical,digitalSignature','-addext',f'extendedKeyUsage={purpose}', '-addext',f'subjectAltName=DNS:{name}')
    return key,cert

def validate(over_iq=False,profile="v2",security="cnsa2"):
    profiles={"category3":("X25519MLKEM768","mldsa65","ML-DSA-65"),"category5":("SecP384r1MLKEM1024","mldsa87","ML-DSA-87"),"cnsa2":("MLKEM1024","mldsa87","ML-DSA-87")}
    if security not in profiles:raise ValueError("unknown security profile")
    group_name,sig_name,signature=profiles[security]
    if security == "cnsa2" and over_iq:raise ValueError("strict profile is a localhost-only policy test")
    if profile not in ("v2","v3","v4"):raise ValueError("unknown IQ profile")
    if not shutil.which('openssl'):raise RuntimeError('OpenSSL required')
    with tempfile.TemporaryDirectory() as d:
        p=Path(d);sk,sc=certificate(p,'localhost','serverAuth',signature);ck,cc=certificate(p,'georf-client','clientAuth',signature);uk,uc=certificate(p,'unknown-client','clientAuth',signature)
        with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        addr=f'127.0.0.1:{port}'
        common=['-tls1_3','-groups',group_name,'-sigalgs',sig_name,'-ciphersuites','TLS_AES_256_GCM_SHA384']
        server=['openssl','s_server','-accept',addr,'-cert',str(sc),'-key',str(sk),'-Verify','1','-verify_return_error','-CAfile',str(cc),'-no-CApath','-no-CAstore','-www',*common]
        if security == 'cnsa2':server+=['-num_tickets','0','-max_early_data','0','-recv_max_early_data','0']
        with (p/'server.log').open('wb') as log:
            proc=subprocess.Popen(server,stdout=log,stderr=log)
            try:
                for _ in range(60):
                    if proc.poll() is not None:raise RuntimeError('server failed: '+(p/'server.log').read_text())
                    if 'ACCEPT' in (p/'server.log').read_text():break
                    time.sleep(.05)
                else:raise RuntimeError('server startup timeout')
                def client(key=None,cert=None,host='localhost',group=None,endpoint=addr,override=None):
                    opts=common.copy()
                    if group:opts[opts.index('-groups')+1]=group
                    if override:
                        for flag,value in override.items():
                            if flag == '-tls1_3':opts=['-tls1_2','-groups','X25519','-sigalgs','ecdsa_secp256r1_sha256:rsa_pss_rsae_sha256']
                            else:opts[opts.index(flag)+1]=value
                    cmd=['openssl','s_client','-connect',endpoint,'-CAfile',str(sc),'-no-CApath','-no-CAstore','-verify_return_error','-verify_hostname',host,'-brief','-ign_eof',*opts]
                    if key:cmd+=['-key',str(key),'-cert',str(cert)]
                    r=subprocess.run(cmd,input=b'GET / HTTP/1.0\r\n\r\n',capture_output=True,timeout=15)
                    detail=r.stderr.decode(errors='replace');ok=b'HTTP/1.0 200 ok' in r.stdout
                    return ok,detail
                ok,detail=client(ck,cc)
                if not ok or 'TLSv1.3' not in detail or 'TLS_AES_256_GCM_SHA384' not in detail or group_name not in detail or ('Signature type: '+sig_name) not in detail or 'Verification: OK' not in detail:raise AssertionError('expected authenticated hybrid TLS: '+detail)
                results={'mutual_tls':ok,'no_client_certificate_rejected':not client()[0],'untrusted_client_rejected':not client(uk,uc)[0],'wrong_hostname_rejected':not client(ck,cc,host='wrong.invalid')[0],'classical_only_group_rejected':not client(ck,cc,group='X25519')[0]}
                if security == 'cnsa2':
                    results.update(hybrid_group_rejected=not client(ck,cc,group='SecP384r1MLKEM1024')[0], lower_pqc_group_rejected=not client(ck,cc,group='MLKEM768')[0], lower_signature_rejected=not client(ck,cc,override={'-sigalgs':'mldsa65'})[0], alternate_cipher_rejected=not client(ck,cc,override={'-ciphersuites':'TLS_AES_128_GCM_SHA256'})[0], tls12_rejected=not client(ck,cc,override={'-tls1_3':'-tls1_2'})[0])
                if not all(results.values()):raise AssertionError(results)
                bridge_metrics=None
                if over_iq:
                    from .tls_bridge import IQBridge
                    with IQBridge(port,profile=profile) as bridge:
                        iq_ok,iq_detail=client(ck,cc,endpoint=f'127.0.0.1:{bridge.port}')
                        if not iq_ok or group_name not in iq_detail or ('Signature type: '+sig_name) not in iq_detail or 'Verification: OK' not in iq_detail:raise AssertionError('TLS over IQ failed')
                    bridge_metrics=bridge.metrics
                    if not bridge_metrics['frames']:raise AssertionError('no IQ frames')
                    results['tls_over_simulated_iq']=True
                return dict(security_profile=security,results=results,negotiation=detail,openssl=run('version').stdout.decode().strip(),iq_bridge=bridge_metrics,iq_profile=profile if over_iq else None,scope='localhost TLS with optional simulated IQ byte bridge; ephemeral pinned leaf certificates; not production PKI or physical RF')
            finally:
                proc.terminate()
                try:proc.wait(timeout=3)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--iq',action='store_true');p.add_argument('--profile',choices=['v2','v3','v4'],default='v2');p.add_argument('--security',choices=['category3','category5','cnsa2'],default='cnsa2');a=p.parse_args();print(json.dumps(validate(a.iq,a.profile,a.security),indent=2))
