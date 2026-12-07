# SPDX-License-Identifier: Apache-2.0
"""Command-line interface: frame files in and out of IQ recordings, and the secure demo."""

import argparse
import json
from pathlib import Path

from cryptography.exceptions import InvalidTag

from . import __version__, phy
from .phy import iqfile
from .phy.receiver import sync_floor_db


def _encode(args) -> None:
    source = Path(args.input)
    if source.stat().st_size > phy.MAX_PAYLOAD:
        raise ValueError("payload too large")
    iq = phy.encode(source.read_bytes(), args.profile)
    if args.raw:
        iqfile.save_raw(args.output, iq)
    else:
        iqfile.write_recording(args.output, iq, profile=args.profile)


def _decode(args) -> None:
    limit = phy.profile(args.profile).max_samples
    if args.raw:
        samples = iqfile.load_raw(args.input, limit)
    else:
        samples, metadata = iqfile.read_recording(args.input, limit)
        recorded = metadata["global"].get("georf:profile")
        if recorded is not None and recorded != args.profile:
            raise ValueError(f"recording is labelled {recorded}, not {args.profile}")
    Path(args.output).write_bytes(phy.decode(samples, args.profile))


def _profiles(_args) -> None:
    rows = []
    for name in phy.PROFILE_NAMES:
        p = phy.profile(name)
        rows.append(
            {
                "profile": name,
                "symbols_per_byte": p.width,
                "alphabet": f"{len(p.alphabet)}-PSK",
                "preamble_symbols": len(p.preamble),
                "framing": type(p.framing).__name__,
                "sync_floor_es_n0_db": round(sync_floor_db(len(p.preamble)), 2),
            }
        )
    print(json.dumps(rows, indent=2))


def _secure_demo(args) -> None:
    from .security.session import handshake, iq_link

    link = iq_link(args.profile)
    initiator, responder = handshake(link)
    record = initiator.seal(b"authenticated PQC payload")
    if responder.open(link(record)) != b"authenticated PQC payload":
        raise RuntimeError("payload mismatch")
    try:
        responder.open(record)
    except ValueError:
        pass
    else:
        raise AssertionError("replay accepted")
    fresh = initiator.seal(b"tamper test")
    try:
        responder.open(fresh[:-1] + bytes([fresh[-1] ^ 1]))
    except InvalidTag:
        pass
    else:
        raise AssertionError("tamper accepted")
    if responder.open(fresh) != b"tamper test" or initiator.open(link(responder.seal(b"ack"))) != b"ack":
        raise RuntimeError("payload mismatch")
    result = {
        "profile": args.profile,
        "handshake": "PASS",
        "transport": "simulated baseband IQ: RRC, AWGN, delay, phase rotation",
        "mutual_key_confirmation": "PASS",
        "payload": "PASS",
        "replay": "rejected",
        "tamper": "rejected",
        "bidirectional": "PASS",
        "scope": "laboratory reference only",
    }
    print(json.dumps(result, indent=2))


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="georf", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    profile_help = "wire profile; chosen explicitly, never negotiated"
    for name, action, source, target in (
        ("encode", _encode, "payload file", "recording name (or raw file with --raw)"),
        ("decode", _decode, "recording name (or raw file with --raw)", "payload file"),
    ):
        sub = commands.add_parser(name)
        sub.add_argument(
            "--profile", choices=phy.PROFILE_NAMES, default=phy.DEFAULT_PROFILE, help=profile_help
        )
        sub.add_argument("--raw", action="store_true", help="raw complex64 file instead of a SigMF recording")
        sub.add_argument("input", help=source)
        sub.add_argument("output", help=target)
        sub.set_defaults(run=action)
    commands.add_parser("profiles", help="list the wire profiles").set_defaults(run=_profiles)
    demo = commands.add_parser("secure-demo", help="laboratory PQC handshake over the simulated modem")
    demo.add_argument("--profile", choices=phy.PROFILE_NAMES, default=phy.DEFAULT_PROFILE, help=profile_help)
    demo.set_defaults(run=_secure_demo)
    args = parser.parse_args(argv)
    args.run(args)


if __name__ == "__main__":
    main()
