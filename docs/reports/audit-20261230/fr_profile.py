# SPDX-License-Identifier: Apache-2.0
"""Check simulated destinations against the reviewed BoardFrance profile at 73712ac."""
from collections import Counter
from ipaddress import ip_address
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.golden import arp, eth
from tools.mixed import check_arty_channels as mii

# Deliberately independent of the Verilog emitted by top_gen.
EXPECTED = Counter(["82.65.124.136", "176.137.36.37", "109.190.177.203", "82.64.171.216"])


def check(generator, directory):
    for name in ("mii.hex", "late.hex"):
        (directory / name).write_text("00\n")
    gateway = bytes([192, 168, 0, 1])
    local = bytes([192, 168, 0, 250])
    with (directory / "neighbors.hex").open("w") as out:
        reply = arp.ArpPacket(arp.OP_REPLY, mii.CLIENT, gateway, mii.BOARD, local)
        mii.send(out, eth.ETHERTYPE_ARP, reply.build())

    for options in [("--full-metadata",), ()]:
        trace = mii.simulate(generator, directory, "--fr-upstream", *options)
        seen = Counter(str(ip_address(ip.dst)) for _, ip in mii.unicast(trace))
        mode = "full" if options else "compact"
        if seen != EXPECTED:
            raise SystemExit(f"{mode}: missing {dict(EXPECTED - seen)}, "
                             f"unexpected {dict(seen - EXPECTED)}")
        print(f"PASS {mode}: four expected BoardFrance destinations")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: fr_profile.py PATH_TO_TOP_GEN")
    with tempfile.TemporaryDirectory() as work:
        check(Path(sys.argv[1]).resolve(), Path(work))
