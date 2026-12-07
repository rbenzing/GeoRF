# ADR-0006: In-process session, OpenSSL tool for labs, consistent test policy

Status: Accepted
Date: 2026-12-07

## Context

The demonstration handshake called the OpenSSL command-line tool for every key generation, signature and encapsulation. To do so it wrote the identity private keys and both ML-KEM shared secrets to files in a temporary directory (audit finding D3). Three modules each had their own way of running `openssl`. With the tool missing, seven tests raised errors and only one file guarded for it (D4). The record limit under one AES-GCM key was 2³² (D2).

## Decision

- **Session.** `security/session.py` uses the `cryptography` package in process for ML-KEM-1024, ML-DSA-87, HKDF-SHA-384 and AES-256-GCM. No key or secret reaches the filesystem and no subprocess is started. This needs `cryptography` 47 or later.
- **Protocol context.** Public keys now travel as raw encodings, so transcripts changed. The context string moved to `GeoRF-PQ/3/…`; earlier transcripts are intentionally incompatible.
- **Record limit.** 2²⁴ records per direction per key, inside the 2^24.5 full-size records that RFC 8446 section 5.5 allows for AES-GCM. There is no rekey; at the limit the session refuses.
- **Labs.** TLS, PKI and release signing keep using the OpenSSL tool, because they exercise that tool's negotiation and certificate handling. Every invocation goes through `security/openssl.py`.
- **Tests.** Tests that need OpenSSL 3.5 or later with ML-KEM and ML-DSA are skipped with a stated reason when it is absent. With `GEORF_REQUIRE_OPENSSL=1`, which CI sets, they run and fail instead.

## Consequences

- There are two cryptographic module boundaries: the `cryptography` wheel with its bundled library, and the OpenSSL tool on `PATH`. Version strings that happen to match prove nothing about either. Neither is claimed to be validated.
- The handshake still plays both parties in one process. It demonstrates the message flow, not a deployment.
- A skipped lab is reported as skipped. It is never counted as a pass.

## Alternatives considered

- **Move release signing in process as well.** Not done: no finding required it, and changing the provider of a signing tool deserves its own review.
- **Fail hard when OpenSSL is missing.** Rejected for local development: the algebra and modem tests are useful on a machine without it. CI enforces it.
