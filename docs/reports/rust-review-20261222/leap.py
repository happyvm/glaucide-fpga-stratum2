# SPDX-License-Identifier: Apache-2.0
"""Offline MII replay around a UTC adjustment using the French split-clock core."""
import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import tempfile

from tools.golden import eth, ipv4, ntp, udp
from tools.mixed.check_arty_channels import servo_startup_flags, TB, send, unicast

ORIGIN = 12345
MONITOR = Path(__file__).with_suffix(".sv").resolve()


def stimulus(path):
    src = bytes([192, 168, 0, 180])
    dst = bytes([192, 168, 0, 250])
    body = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=ORIGIN).build()
    segment = udp.UdpDatagram(20000, 123, body).build(src, dst)
    with path.open("w") as stream:
        stream.write("00\n" * 1230)
        send(stream, eth.ETHERTYPE_IPV4, ipv4.IPv4Packet(src, dst, 17, segment).build())


def measure(directory, case):
    li, ticks = case
    result = subprocess.run(
        ["vvp", "sim", f"+li={li}", f"+ticks={ticks}"],
        cwd=directory, check=True, text=True, stdout=subprocess.PIPE, timeout=90,
    )
    trace = []
    events = {}
    for line in result.stdout.splitlines():
        if line.startswith("ERROR:"):
            raise ValueError(line)
        if line.startswith("EV "):
            _, ts, name, *_ = line.split()
            if name == "rx_sfd" or "rx_sfd" in events:
                events[name.rstrip(",")] = int(ts)
        if line.startswith("TX "):
            _, cycle, nibble = line.split()
            trace.append((int(cycle), int(nibble, 16)))
    (version, ip), = unicast(trace)  # checks the FCS and IP header
    assert version == 4 and ip.payload[6:8] != bytes(2)
    packet = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
    reply = ntp.NtpPacket.parse(packet.payload)
    assert reply.mode == 4 and reply.orig_ts == ORIGIN and packet.dport == 20000
    assert bool(li) == ("step" in events)
    ticks_ntp = (reply.xmit_ts - reply.recv_ts) % (1 << 64)
    phases = ("rx_sfd", "step", "epoch", "take", "done", "save", "t3", "unsync")
    return [li, ticks, reply.li, reply.stratum, ticks_ntp, f"{ticks_ntp * 1e6 / 2**32:.9f}",
            *(events.get(k, "") for k in phases)]


def main():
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
             "-o", "sim", "arty_top.v", TB, MONITOR],
            cwd=directory, check=True,
        )
        cases = [(0, 5970)] + [(li, n) for li in (1, 2) for n in (5580, 5750, 5950, 5970, 6030)]
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow("vote,ticks,li,stratum,delta_ticks,delta_us,rx_sfd_ns,step_ns,epoch_ns,"
                        "take_ns,done_ns,save_ns,t3_ns,unsync_ns".split(","))
        with ThreadPoolExecutor(max_workers=4) as pool:
            writer.writerows(pool.map(lambda case: measure(directory, case), cases))


if __name__ == "__main__":
    main()
