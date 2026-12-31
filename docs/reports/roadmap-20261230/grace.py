# SPDX-License-Identifier: Apache-2.0
"""Exercise the same MII request while the grace period expires or the servo unlocks."""
from collections import Counter
import csv
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "rust-review-20261222"))
from leap import ORIGIN, stimulus
from tools.golden import ntp, udp
from tools.mixed.check_arty_channels import servo_startup_flags, TB, unicast


def measure(directory, case):
    phase, vote, unlock = case
    out = subprocess.check_output(
        ["vvp", "sim", f"+ticks={phase}", f"+unlock={unlock}", f"+vote={vote}"],
        text=True, cwd=directory, timeout=90)
    events = {}
    mixed = Counter()
    trace = []
    for line in out.splitlines():
        if line.startswith("MIXED "):
            mixed[line.split()[1]] += 1
        if line.startswith("ERROR:"):
            raise ValueError((case, line))
        if line.startswith(("EDGE ", "ALARM ", "DONE ")):
            name, when = line.split()
            assert name not in events
            events[name] = int(when)
        if line.startswith("TX "):
            _, cycle, nibble = line.split()
            trace.append((int(cycle), int(nibble, 16)))
    (version, ip), = unicast(trace)
    assert version == 4 and ip.payload[6:8] != bytes(2)
    packet = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
    reply = ntp.NtpPacket.parse(packet.payload)
    assert reply.mode == 4 and reply.orig_ts == ORIGIN and packet.dport == 20000
    fields = (reply.li, reply.stratum, reply.ref_id.hex())
    assert events["EDGE"] < events["ALARM"]
    return [phase, vote, "unlock" if unlock else "expiry", events["EDGE"],
            events["ALARM"], events["DONE"], *fields, mixed["slow"], mixed["net"]]


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("enable assertions")
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        stimulus(directory / "mii.hex")
        subprocess.run(["iverilog", "-g2012", *servo_startup_flags(Path(sys.argv[1])), "-s", "arty_channels_tb", "-s", "grace",
                        "-o", "sim", Path(sys.argv[1]).resolve(), TB, HERE / "grace.sv"],
                       check=True, cwd=directory)
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow("phase,vote,event,trigger_ns,net_alarm_ns,done_ns,li,stratum,refid,mixed_slow,mixed_net".split(","))
        failures = 0
        with ThreadPoolExecutor(4) as pool:
            for unlock, vote in product((0, 1), (1, 2)):
                cases = product(range(1487, 1496), [vote], [unlock])
                rows = list(pool.map(lambda c: measure(directory, c), cases))
                writer.writerows(rows)
                assert {vote, 3}.issubset({r[6] for r in rows}), (vote, unlock, rows)
                for row in rows:
                    li, level, refid, slow, net = row[6:]
                    valid = (li, level, refid) == (vote, 2, "52417c88") or (li, level) == (3, 16)
                    if slow or net or not valid:
                        failures += 1
        if failures:
            raise SystemExit(f"{failures} phases with a mixed status")
