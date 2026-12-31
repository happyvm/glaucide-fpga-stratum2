# SPDX-License-Identifier: Apache-2.0
"""Offline selection transition near an NTP reply in the split-clock RTL."""
import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import tempfile

from leap import ORIGIN, stimulus
from tools.golden import ntp, udp
from tools.mixed.check_arty_channels import servo_startup_flags, TB, unicast


def measure(directory, ticks):
    result = subprocess.run(
        ["vvp", "sim", f"+ticks={ticks}"], cwd=directory, check=True,
        text=True, stdout=subprocess.PIPE, timeout=90,
    )
    trace = []
    events = {}
    for line in result.stdout.splitlines():
        if line.startswith("ERROR:"):
            raise ValueError(line)
        if line.startswith("EV "):
            _, ts, name, *values = line.split()
            if name in ("slow", "net"):
                name += "_" + values[0]
            events[name] = int(ts)
        if line.startswith("TX "):
            _, cycle, nibble = line.split()
            trace.append((int(cycle), int(nibble, 16)))
    (version, ip), = unicast(trace)
    assert version == 4 and ip.payload[6:8] != bytes(2)
    packet = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
    reply = ntp.NtpPacket.parse(packet.payload)
    assert reply.mode == 4 and reply.orig_ts == ORIGIN and packet.dport == 20000
    fields = (reply.li, reply.stratum, reply.ref_id.hex())
    state = {(0, 2, "52417c88"): "old", (1, 3, "b0892425"): "new"}.get(fields, "mixed")
    phases = ("sel", "slow_42", "slow_43", "net_42", "net_43", "done")
    assert events["net_02"] < events["sel"] < events["net_43"]
    return [ticks, *(events.get(k, "") for k in phases), *fields, state]


def main():
    monitor = Path(__file__).with_suffix(".sv").resolve()
    generator = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        stimulus(directory / "mii.hex")
        subprocess.run(
            [generator, directory, "--native32", "--with-client", "--split-clocks", "--fr-upstream"],
            check=True, stdout=sys.stderr,
        )
        subprocess.run(
            ["iverilog", "-g2012", *servo_startup_flags(directory / "arty_top.v"), "-s", "arty_channels_tb", "-s", "observe",
             "-o", "sim", "arty_top.v", TB, monitor],
            cwd=directory, check=True,
        )
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow("ticks,selection_ns,slow_mixed_ns,slow_new_ns,net_mixed_ns,net_new_ns,"
                        "server_done_ns,reply_li,reply_stratum,reply_refid,state".split(","))
        with ThreadPoolExecutor(max_workers=4) as pool:
            writer.writerows(pool.map(lambda n: measure(directory, n), range(1487, 1496)))


if __name__ == "__main__":
    main()
