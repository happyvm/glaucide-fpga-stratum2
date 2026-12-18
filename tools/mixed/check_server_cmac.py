#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the generated server against OpenSSL using only public test keys."""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
KEYS = {1: "2b7e151628aed2a6abf7158809cf4f3c", 1024: "000102030405060708090a0b0c0d0e0f"}
FIRST_T2 = 0x1000000100000000
CLIENT_RX = 0x2311223344556677
# Packet 2 changes key, 4 changes family with identical address bits and
# 7 reuses the last set immediately after reset. Only 3, 5, 6 and 8 may hit.
ORIGINS = {2: 1, 3: 1, 4: 2, 5: 2, 6: 4, 7: 6, 8: 7}
HITS = {3, 5, 6, 8}


def receive_time(i):
    return FIRST_T2 + ((i - 1) << 32)


def mac(header, key_id):
    return subprocess.check_output(
        ["openssl", "mac", "-cipher", "AES-128-CBC", "-macopt",
         "hexkey:" + KEYS[key_id], "-binary", "CMAC"], input=header
    )


def request(i, key_id):
    header = bytearray(48)
    header[:4] = bytes.fromhex("230006e8")
    header[40:48] = (0x123456789ABC0000 + i).to_bytes(8, "big")
    if i in ORIGINS:
        header[24:32] = receive_time(ORIGINS[i]).to_bytes(8, "big")
        header[32:40] = CLIENT_RX.to_bytes(8, "big")
    packet = header + key_id.to_bytes(4, "big") + mac(header, key_id)
    if i == 0:
        packet[-1] ^= 1
    return packet


def run(generator):
    ids = (1, 1, 1024, 1, 1024, 1024, 1024, 1024, 1024)
    packets = [request(i, key) for i, key in enumerate(ids)]
    with tempfile.TemporaryDirectory() as work:
        path = Path(work)
        keys = path / "public.keys"
        keys.write_text("".join(f"{i} AES128 HEX:{k}\n" for i, k in KEYS.items()))
        (path / "requests.hex").write_text("".join(p.hex() + "\n" for p in packets))
        subprocess.run([generator, path, "--with-client", "--native32", "--split-clocks",
                        f"--cmac-server-keys={keys}"], check=True)
        subprocess.run(["iverilog", "-g2012", "-s", "ntp_server_cmac_tb", "-o", "test.vvp",
                        "arty_top.v", ROOT / "rtl/hdl/tests/ntp_server_cmac_tb.sv"],
                       check=True, cwd=path)
        for cold in (True, False):
            cmd = ["vvp", "test.vvp"] + (["+cold"] if cold else [])
            out = subprocess.check_output(cmd, cwd=path, text=True, timeout=30)
            check_replies(out, ids, packets, cold)
    print("PASS: OpenSSL CMAC, bad tag, keys 1 and 1024, IPv4/IPv6 xleave, "
          "cold fallback, last set across reset, 120 + 120 AES cycles")


def check_replies(out, ids, packets, cold):
    if "ERROR:" in out:
        raise ValueError(f"RTL assertion failed\n{out}")
    replies = [bytes.fromhex(line[6:]) for line in out.splitlines() if line.startswith("REPLY ")]
    expected = 3 if cold else len(ids) - 1
    if len(replies) != expected:
        raise ValueError(f"expected {expected} valid replies, received {len(replies)}")
    for i, p in enumerate(replies, 1):
        xleave = i in HITS and not cold
        expected_origin = CLIENT_RX.to_bytes(8, "big") if xleave else packets[i][40:48]
        if len(p) != 68 or p[24:32] != expected_origin or p[48:52] != packets[i][48:52]:
            raise ValueError(f"unexpected reply header at step {i}")
        expected_ref_id = 0 if i == 4 or i >= 6 else 0xc0000203
        if int.from_bytes(p[12:16], "big") != expected_ref_id:
            raise ValueError(f"wrong IP family at step {i}")
        if p[52:] != mac(p[:48], ids[i]):
            raise ValueError(f"wrong CMAC at step {i}")
        t2 = receive_time(i)
        if int.from_bytes(p[32:40], "big") != t2:
            raise ValueError(f"wrong receive timestamp at step {i}")
        t3 = int.from_bytes(p[40:48], "big")
        if xleave and t3 != receive_time(ORIGINS[i]) + 321:
            raise ValueError(f"wrong confirmed SFD at step {i}")
        if not xleave and t3 <= t2:
            raise ValueError(f"basic reply did not use the current transmit time at step {i}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("top_gen", type=Path, help="path to the compiled top_gen binary")
    run(parser.parse_args().top_gen.resolve())
