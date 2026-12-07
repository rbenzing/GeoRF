"""Provider inventory and RNG liveness, never an accreditation decision.
Production authorization is deliberately unavailable in this research release.
"""
import hashlib, json, shutil, subprocess
from pathlib import Path


def openssl(*args, data=None):
    exe = shutil.which('openssl')
    if not exe:
        raise RuntimeError('OpenSSL unavailable')
    return subprocess.run([exe, *map(str,args)], input=data, capture_output=True,
                          timeout=20, check=True).stdout


def rng_probe():
    # Only a provider API liveness check; not an entropy or DRBG validation test.
    samples = [openssl('rand', '48') for _ in range(4)]
    if any(len(s) != 48 or not any(s) for s in samples) or len(set(samples)) != 4:
        raise RuntimeError('random service liveness failed')
    return {'requests': 4, 'bytes_per_request': 48, 'liveness': True,
            'approved_rng': False, 'scope': 'local OpenSSL CLI only; no entropy assessment'}


def inventory():
    exe = Path(shutil.which('openssl') or 'missing').resolve(strict=True)
    providers = openssl('list','-providers','-verbose').decode()
    from cryptography.hazmat.backends.openssl.backend import backend
    result = {'python_crypto_backend': backend.openssl_version_text(), 'openssl': openssl('version','-a').decode(),
              'executable_sha384': hashlib.sha384(exe.read_bytes()).hexdigest(),
              'providers': providers,
              'advertised_rngs': openssl('list','-random-generators').decode(),
              'rng': rng_probe(), 'module_validated': False,
              'production_authorized': False,
              'blockers': ['CMVP certificate and exact operational environment review',
                           'approved-mode operation and per-service indicators',
                           'entropy-source/RBG validation evidence',
                           'independent authorization and production key custody']}
    try:
        result['fips_fetch_probe'] = openssl('list','-random-generators','-provider','fips','-propquery','fips=yes').decode()
    except subprocess.CalledProcessError:
        result['fips_fetch_probe'] = 'unavailable'
    return result


def require_production():
    raise RuntimeError('Production mode blocked: externally reviewed module, RNG, PKI and signing authorization not established')


if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--require-production',action='store_true');args=parser.parse_args()
    if args.require_production: require_production()
    print(json.dumps(inventory(), indent=2))
