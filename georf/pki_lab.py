"""Ephemeral ML-DSA-87 CA, issuance and fail-closed CRL verification exercise.
Not an operational CA: no persistent key custody, enrollment or publishing service.
"""
import json, subprocess, tempfile, socket, time
from pathlib import Path
from .assurance import openssl


def validate():
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp); (p/'newcerts').mkdir(); (p/'index').touch()
        (p/'serial').write_text('1000\n'); (p/'crlnumber').write_text('1000\n')
        config=p/'ca.cnf'
        config.write_text(f'''[ca]
default_ca = CA
[CA]
dir = {p.as_posix()}
database = $dir/index
new_certs_dir = $dir/newcerts
certificate = $dir/ca.pem
private_key = $dir/ca.key
serial = $dir/serial
crlnumber = $dir/crlnumber
default_md = sha384
default_days = 2
default_crl_days = 1
policy = policy
unique_subject = no
copy_extensions = none
[policy]
commonName = supplied
[server]
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature
extendedKeyUsage = serverAuth
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always
subjectAltName = DNS:localhost
[client]
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature
extendedKeyUsage = clientAuth
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid:always
''')
        openssl('req','-x509','-newkey','ML-DSA-87','-noenc','-keyout',p/'ca.key','-out',p/'ca.pem','-days','3','-subj','/CN=GeoRF ephemeral lab CA','-addext','basicConstraints=critical,CA:TRUE,pathlen:0','-addext','keyUsage=critical,keyCertSign,cRLSign','-addext','subjectKeyIdentifier=hash')
        def issue(name,role):
            openssl('req','-new','-newkey','ML-DSA-87','-noenc','-keyout',p/(name+'.key'),'-out',p/(name+'.csr'),'-subj','/CN='+name)
            openssl('ca','-batch','-config',config,'-extensions',role,'-in',p/(name+'.csr'),'-out',p/(name+'.pem'),'-notext')
        issue('server','server');issue('client','client');issue('other','client')
        def crl(name):openssl('ca','-config',config,'-gencrl','-out',p/name)
        crl('fresh.crl')
        def check(name,role,crlfile='fresh.crl',host=None,extra=()):
            args=['verify','-trusted',p/'ca.pem','-x509_strict','-check_ss_sig','-crl_check_all','-purpose',role]
            if crlfile:args+=['-CRLfile',p/crlfile]
            if host:args+=['-verify_hostname',host]
            try:openssl(*args,*extra,p/(name+'.pem'));return True
            except subprocess.CalledProcessError:return False
        r={'server_chain':check('server','sslserver',host='localhost'), 'client_chain':check('client','sslclient'),
           'wrong_hostname_rejected':not check('server','sslserver',host='wrong.invalid'),
           'wrong_purpose_rejected':not check('client','sslserver'),
           'missing_crl_rejected':not check('client','sslclient',None)}
        # Force time past CRL expiry but before the 2-day certificate expiry.
        import time
        r['expired_crl_rejected']=not check('client','sslclient',extra=('-attime',str(int(time.time())+90000)))
        openssl('ca','-config',config,'-revoke',p/'client.pem','-crl_reason','keyCompromise')
        crl('revoked.crl')
        r['revoked_client_rejected']=not check('client','sslclient','revoked.crl')
        r['unrevoked_client_accepted']=check('other','sslclient','revoked.crl')
        r['previous_crl_still_accepts_client']=check('client','sslclient','fresh.crl')
        # Exercise the same CRL policy in a real localhost TLS handshake.
        common=['-tls1_3','-groups','MLKEM1024','-sigalgs','mldsa87','-ciphersuites','TLS_AES_256_GCM_SHA384','-CAfile',str(p/'ca.pem'),'-no-CApath','-no-CAstore','-crl_check_all','-CRL',str(p/'revoked.crl'),'-verify_return_error']
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        addr=f'127.0.0.1:{port}'
        with (p/'server.log').open('wb') as log:
            proc=subprocess.Popen(['openssl','s_server','-accept',addr,'-cert',str(p/'server.pem'),'-key',str(p/'server.key'),'-Verify','1','-www','-num_tickets','0',*common],stdout=log,stderr=log)
            try:
                for _ in range(100):
                    if proc.poll() is not None:raise RuntimeError('TLS server failed')
                    if 'ACCEPT' in (p/'server.log').read_text():break
                    time.sleep(.03)
                else:raise RuntimeError('TLS server not ready')
                def connect(name):
                    result=subprocess.run(['openssl','s_client','-connect',addr,'-verify_hostname','localhost','-cert',str(p/(name+'.pem')),'-key',str(p/(name+'.key')),'-brief','-ign_eof',*common],input=b'GET / HTTP/1.0\r\n\r\n',capture_output=True,timeout=10)
                    return b'HTTP/1.0 200 ok' in result.stdout
                r['tls_unrevoked_peer_accepted']=connect('other')
                r['tls_revoked_peer_rejected']=not connect('client')
            finally:
                proc.terminate()
                try:proc.wait(timeout=3)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
        # Old but valid CRL illustrates the need for trusted freshness/rollback control.
        if not all(r.values()):raise AssertionError(r)
        return {'checks':r,'scope':'ephemeral CA, offline path validation and localhost mutual TLS; no production enrollment, custody, CRL distribution or rollback protection'}

if __name__=='__main__':print(json.dumps(validate(),indent=2))
