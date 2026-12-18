#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify split-clock upstream CMAC with the public two-key test profile."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from check_server_cmac import ROOT, mac

T1 = 0xEC00000000000000
RANDOM = 0x13579BDF8246AACE
# 120 AES cycles plus ten pipeline cycles at 50 MHz, rounded to Q32.
PREDICTED = T1 + (130 * (1 << 32) + 25_000_000) // 50_000_000
NONCE = PREDICTED ^ RANDOM


def signed(header, key):
    return header + key.to_bytes(4, "big") + mac(header, key)


def vectors(key):
    origin = NONCE.to_bytes(8, "big")
    request = bytes.fromhex("230004e8") + bytes(36) + origin
    header = bytes.fromhex("240104e8") + bytes(20) + origin
    header += (T1 + 0x10000).to_bytes(8, "big") + (T1 + 0x20000).to_bytes(8, "big")
    header += bytes.fromhex("f5010010") + bytes(range(12))
    yield signed(request, key)
    # A valid MAC alone cannot bind a reply to the pending exchange.
    for pos in (24, 31):
        wrong = bytearray(header)
        wrong[pos] ^= 1
        yield signed(bytes(wrong), key)
    yield signed(header, key)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("verilog", type=Path, help="arty_top.v built with the public keys and xleave")
    rtl = parser.parse_args().verilog.resolve()
    with tempfile.TemporaryDirectory() as work:
        with (Path(work) / "packets.hex").open("w") as stream:
            for key in (1, 1024):
                for packet in vectors(key):
                    print(packet.hex(), file=stream)
        subprocess.run(["iverilog", "-g2012", "-s", "ntp_client_cmac_tb", "-o", "test.vvp",
                        rtl, ROOT / "rtl/hdl/tests/ntp_client_cmac_tb.sv"], cwd=work, check=True)
        subprocess.run(["vvp", "test.vvp"], cwd=work, check=True, timeout=30)
