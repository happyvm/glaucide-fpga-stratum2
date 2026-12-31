#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay signed NTP extension lengths directly against generated TxHDL modules."""
import argparse
from collections import Counter
import csv
from functools import lru_cache
import hashlib
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "tools/mixed"))
from check_client_cmac import T1, NONCE, signed, vectors
from check_server_cmac import KEYS, mac


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def check_known_answers():
    # RFC 4493 §4. Same four public fixtures as ntp_rfc_{auth,wire}.rs.
    msg = bytes.fromhex("6bc1bee22e409f96e93d7e117393172a ae2d8a571e03ac9c9eb76fac45af8e51 "
                        "30c81c46a35ce411e5fbc1191a0a52ef f69f2445df4f9b17ad2b417be66c3710")
    for size, tag in [
        (0, "bb1d6929e95937287fa37d129b756746"),
        (16, "070a16b46b4d4144f79bdd9dd04a287c"),
        (40, "dfa66747de9ae63030ca32611497c827"),
        (64, "51f0bebf7e3b9d92fc49741779363cfe"),
    ]:
        require(mac(msg[:size], 1).hex() == tag, f"RFC 4493, {size} bytes")
    fixture = (ROOT / "rtl/tests/support/ntp_rfc_auth.rs").read_text()
    table = fixture.split("const TAGS: [u128; 33] = [")[1].split("];")[0]
    tags = re.findall(r"0x([0-9a-f]{32})", table)
    require(len(tags) == 33, "missing Rust padding vectors")
    for n, tag in enumerate(tags):
        require(mac(bytes(range(n)), 1).hex() == tag, f"padding, {n} bytes")
    header = server_header()
    require(mac(header, 1).hex() == "09e2e22f61712de54ab2512892000c7f", "NTP fixture")
    print("PASS OpenSSL vs 4 RFC 4493, 33 padding fixtures and one NTP request", flush=True)


def server_header():
    # Exact signed input of rfc8573_s3_independent_tags_cover_the_header_but_exclude_the_key_id.
    return bytes.fromhex("230006ec") + bytes(36) + bytes.fromhex("fedcba9876543210")


def client_header():
    return (bytes.fromhex("240104e8") + bytes(20) + NONCE.to_bytes(8, "big")
            + (T1 + 0x10000).to_bytes(8, "big") + (T1 + 0x20000).to_bytes(8, "big"))


def field(size, declared=None):
    if not size:
        return b""
    return (bytes.fromhex("f501") + (size if declared is None else declared).to_bytes(2, "big")
            + bytes((31*i + size) & 255 for i in range(size-4)))


def cases(header, smoke, both):
    """Emit family, key, label, extension length, flipped bit, bad, good, AES ran for bad."""
    sizes = [0, *range(16, 1449, 4)]
    limits = [0, 16, 20, 24, 28, 1384, 1404, 1448]
    if smoke:
        sizes = limits
    for v6, key in enumerate(KEYS):
        for i, size in enumerate(sizes):
            # Alternate groups of four lengths so each family sees all four
            # final-block shapes. Duplicate both IP MTUs and the parser limits.
            if not both and size not in limits and (i//4)%2 != v6:
                continue
            good = signed(header + field(size), key)
            bad = bytearray(good)
            bit = (4*(i//8) + i%4) % 128
            bad[-16 + bit//8] ^= 1 << (bit%8)
            yield v6, key, "tag", size, bit, bytes(bad), good, True
        mtu = 1384 if v6 else 1404
        for size, chain in [(mtu, field(16) + field(mtu-16)), (1448, field(16)*89 + field(24))]:
            good = signed(header + chain, key)
            bad = bytearray(good)
            bad[-21] ^= 1
            yield v6, key, "chain", size, "", bytes(bad), good, True
        plain = signed(header, key)
        for label, ext in [
            ("short4", field(4)), ("short8", field(8)), ("short12", field(12)),
            ("unaligned", field(16, 17)), ("unfinished", field(16, 20)),
            ("over-limit", field(1452)),
        ]:
            yield v6, key, label, len(ext), "", signed(header + ext, key), plain, False
        for label, tag in [("key-id-included", mac(plain[:-16], key)),
                           ("missing-extension", plain[-16:])]:
            good = plain if label == "key-id-included" else signed(header + field(28), key)
            yield v6, key, label, len(good)-68, "", good[:-16] + tag, good, True


def verification_cycles(packet):
    return ((len(packet)-20+15)//16)*40


def check_coverage(pairs):
    tagged = [p for p in pairs if p[2] == "tag"]
    require({p[3] for p in tagged} == {0, *range(16, 1449, 4)}, "missing extension size")
    for family in (0, 1):
        require({p[4] for p in tagged if p[0] == family} == set(range(128)),
                "incomplete tag bit coverage")


def write_stimuli(path, pairs):
    with path.open("w") as stream:
        print(2*len(pairs), file=stream)
        for v6, key, label, size, bit, bad, good, verify in pairs:
            for ok, packet in enumerate((bad, good)):
                cycles = verification_cycles(packet) if ok or verify else 0
                print(v6, ok, cycles, len(packet), file=stream)
                print(" ".join(packet[i:i+4].hex() for i in range(0, len(packet), 4)), file=stream)


@lru_cache(maxsize=2)
def expected_request(key):
    return next(vectors(key))


@lru_cache(maxsize=128)
def response_mac(header, key):
    return mac(header, key)


def validate(out, pairs, client):
    require("ERROR:" not in out, "RTL assertion failed")
    tx = {}
    for line in out.splitlines():
        if line.startswith("TX "):
            _, index, packet = line.split()
            index = int(index)
            require(index not in tx, f"duplicate TX in case {index}")
            tx[index] = bytes.fromhex(packet)
    require(f"PASS {2*len(pairs)}" in out.splitlines() and len(tx) == len(pairs), "incomplete run")
    for i, (v6, key, label, size, bit, bad, good, verify) in enumerate(pairs):
        p = tx[2*i + int(not client)]
        desc = f"pair {i} {label} {size} bytes IPv{6 if v6 else 4}"
        if client:
            require(p == expected_request(key), f"wrong signed poll, {desc}")
        else:
            require(len(p) == 68 and p[0] & 7 == 4 and p[24:32] == good[40:48]
                    and p[32:40] == T1.to_bytes(8, "big") and p[48:52] == good[-20:-16],
                    f"wrong reply fields, {desc}")
            require(p[52:] == response_mac(p[:48], key), f"wrong reply tag, {desc}")


def run(rtl, client, work, args):
    role = "client" if client else "server"
    module = re.search(rb"^module arty_top_core_" + role.encode() + rb"\(.*?^endmodule\n",
                       rtl.read_bytes(), re.M | re.S)
    require(module, f"missing {role} module")
    print(f"arty_top_core_{role} SHA256 {hashlib.sha256(module[0]).hexdigest()}", flush=True)
    if args.hash_only:
        return
    pairs = list(cases(client_header() if client else server_header(), args.smoke, args.both))
    if not args.smoke:
        check_coverage(pairs)
    write_stimuli(work/"packets.hex", pairs)
    flags = []
    if client:
        width = re.search(rb"output \[(\d+):0\] samples_data", module[0])
        bits = int(width[1])+1
        require(bits in (365, 380), "unknown Sample format")
        flags = ["-DCLIENT", f"-DSAMPLE_BITS={bits}"]
    print(f"{role}: {len(pairs)} pairs, {hashlib.sha256(rtl.read_bytes()).hexdigest()}", flush=True)
    subprocess.run(["iverilog", "-g2012", "-s", "matrix", *flags, "-o", "matrix.vvp", rtl,
                    HERE / "matrix.sv"], cwd=work, check=True)
    sim = subprocess.run(["vvp", "matrix.vvp"], cwd=work, text=True, stdout=subprocess.PIPE,
                         timeout=1800)
    if sim.returncode or "ERROR:" in sim.stdout:
        raise ValueError("\n".join(sim.stdout.splitlines()[-8:]))
    validate(sim.stdout, pairs, client)
    print(f"PASS {role} {dict(Counter(p[2] for p in pairs))}", flush=True)
    if args.output:
        suffix = "-smoke" if args.smoke else "-both" if args.both else ""
        with (args.output / (role + suffix + ".csv")).open("w", newline="") as stream:
            writer = csv.writer(stream, lineterminator="\n")
            writer.writerow(("ip", "id", "case", "extension_bytes", "tag_bit", "bad_verify_cycles",
                             "good_verify_cycles", "rejected", "recovered", "tx_openssl"))
            for v6, key, label, size, bit, bad, good, verify in pairs:
                writer.writerow((6 if v6 else 4, key, label, size, bit,
                                 verification_cycles(bad) if verify else 0,
                                 verification_cycles(good), 1, 1, 1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", type=Path, help="compiled top_gen")
    parser.add_argument("--client", type=Path, help="public two-key xleave upstream arty_top.v")
    parser.add_argument("--smoke", action="store_true", help="eight representative sizes")
    parser.add_argument("--both", action="store_true", help="duplicate every length on both families")
    parser.add_argument("--hash-only", action="store_true", help="identify generated modules without simulation")
    parser.add_argument("--output", type=Path, help="existing directory for one CSV per module")
    args = parser.parse_args()
    require(args.server or args.client, "specify --server or --client")
    if not args.hash_only:
        check_known_answers()
    with tempfile.TemporaryDirectory() as work:
        path = Path(work)
        if args.server:
            keys = path / "public.keys"
            keys.write_text("".join(f"{i} AES128 HEX:{k}\n" for i, k in KEYS.items()))
            subprocess.run([args.server.resolve(), path, "--with-client", "--native32",
                            "--split-clocks", f"--cmac-server-keys={keys}"], check=True)
            run(path / "arty_top.v", False, path, args)
        if args.client:
            run(args.client.resolve(), True, path, args)


if __name__ == "__main__":
    main()
