# SPDX-License-Identifier: Apache-2.0
"""Replay isolated MII neighbourhoods with the generated split-clock RTL."""
import csv
import subprocess
import sys
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tools.mixed.check_arty_channels import ADDRESSES, TB, send, unicast
from tools.mixed.check_server_cmac import KEYS, mac
from tools.golden import eth, icmp, icmpv6, ipv4, ipv6, ntp, udp

MONITOR = Path(__file__).with_name("watch.sv").resolve()
ORIGIN = 12345


def echo(out, version, seq, size):
    src, dst = ADDRESSES[version]
    data = bytes(size)
    if version == 4:
        req = icmp.IcmpEcho(8, 123, seq, data)
        ip = ipv4.IPv4Packet(src, dst, 1, req.build())
        send(out, eth.ETHERTYPE_IPV4, ip.build())
    else:
        req = icmpv6.Icmpv6Echo(128, 123, seq, data)
        ip = ipv6.IPv6Packet(src, dst, 58, req.build(src, dst))
        send(out, eth.ETHERTYPE_IPV6, ip.build())


def stimulus(out, version, signed, before, after, gap, size):
    out.write("00\n" * 1500)  # Drain the boot ARP before measuring.
    if before:
        echo(out, before, 1, 1452)
    src, dst = ADDRESSES[version]
    packet = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=ORIGIN).build()
    if signed:
        packet += (1).to_bytes(4, "big") + mac(packet, 1)
    segment = udp.UdpDatagram(20000, 123, packet).build(src, dst)
    if version == 4:
        send(out, eth.ETHERTYPE_IPV4, ipv4.IPv4Packet(src, dst, 17, segment).build())
    else:
        send(out, eth.ETHERTYPE_IPV6, ipv6.IPv6Packet(src, dst, 17, segment).build())
    if after:
        out.write("00\n" * gap)  # send() already includes the 24-cycle IFG.
        echo(out, after, 2, size)
    out.write("00\n" * 2700)  # Drain the longest echo and NTP reply.


def cases():
    for version in (4, 6):
        for signed in (0, 1):
            for before, after in [(0, 0), (4, 0), (6, 0), (4, 6), (6, 4), (0, 4)]:
                yield version, signed, before, after, 0, 1452
        for gap in range(1, 11):
            yield version, 1, 6, 4, gap, 1452
        for size in (32, 512, 1024):
            yield version, 1, 6, 4, 0, size


def decode(log, case):
    version, signed, before, after, gap, size = case
    events = defaultdict(list)
    trace = []
    for line in log.splitlines():
        if line.startswith("EV "):
            _, time, name, *data = line.split()
            events[name].append((int(time), *map(int, data)))
        elif line.startswith("TX "):
            _, cycle, nibble = line.split()
            trace.append((int(cycle), int(nibble, 16)))
        elif "ERROR:" in line:
            raise ValueError(line)

    # unicast checks preambles and FCS and filters the initial ARP.
    frames = list(unicast(trace))
    assert len(frames) == len(events["rx"]) == 1 + bool(before) + bool(after)
    for name in ("commit", "publish", "start", "sfd", "done", "fcs", "eth_end"):
        assert len(events[name]) == len(frames) + 1, (name, case)
    for name in ("meta", "ready", "udp", "ip"):
        assert len(events[name]) == 1, (name, case)
    index, = [i for i, (_, is_ntp) in enumerate(events["commit"]) if is_ntp]
    assert index > 0
    family, ip = frames[index - 1]
    assert family == version
    packet = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
    reply = packet.payload
    assert (packet.sport, packet.dport, reply[0] & 7) == (123, 20000, 4)
    assert int.from_bytes(reply[24:32], "big") == ORIGIN
    tag = (1).to_bytes(4, "big") + mac(reply[:48], 1) if signed else b""
    assert len(reply) == 48 + len(tag) and reply[48:] == tag
    echoes = [(v, int.from_bytes(p.payload[6:8], "big"))
              for i, (v, p) in enumerate(frames, 1) if i != index]
    assert sorted(echoes) == sorted((v, seq) for v, seq in [(before, 1), (after, 2)] if v)

    # Each IP family keeps FIFO order from IP header to Ethernet grant.
    def family_time(name, position):
        family = frames[position - 1][0]
        ordinal = sum(v == family for v, _ in frames[:position - 1])
        return events[f"{name}{family}"][ordinal][0] - rx

    rx = events["rx"][1 if before else 0][0]
    row = dict(version=version, cmac=signed, prev=before, following=after,
               extra_gap_ns=40 * gap, following_bytes=size if after else 0)
    stages = {name: events[name][0][0] - rx for name in ("meta", "ready", "udp", "ip")}
    for name in ("hdr", "eth"):
        stages[name] = family_time(name, index)
    for name in ("eth_end", "fcs", "commit", "publish", "start", "sfd"):
        stages[name] = events[name][index][0] - rx
    times = list(stages.values())
    assert times == sorted(times) and times[0] > 0, (case, stages)
    row.update(stages)
    _, cookie, stamp = events["done"][index]
    assert cookie == int.from_bytes(reply[32:40], "big") != 0
    t3 = int.from_bytes(reply[40:48], "big")
    row["stamp_delta"] = round((stamp - cookie) * 1e9 / 2**32, 1)
    row["t3_error"] = round((t3 - stamp) * 1e9 / 2**32, 1)
    assert abs(row["stamp_delta"] - row["sfd"]) < 40
    row["prev_sfd"] = events["sfd"][1][0] - rx if before else None
    row["next_echo_ip"] = events["echo"][-1][0] - rx if after else None
    if after:
        # A single following echo, always last among echoes of this family.
        echo_index = next(i for i, (_, p) in enumerate(frames, 1)
                          if i != index and p.payload[6:8] == b"\x00\x02")
        row["next_echo_eth"] = family_time("eth", echo_index)
        row["next_echo_end"] = events["eth_end"][echo_index][0] - rx
        row["next_echo_sfd"] = events["sfd"][echo_index][0] - rx
    else:
        row.update(next_echo_eth=None, next_echo_end=None, next_echo_sfd=None)
    return row


def run(case):
    with tempfile.TemporaryDirectory() as work:
        with (Path(work) / "mii.hex").open("w") as out:
            stimulus(out, *case)
        result = subprocess.run(["vvp", simulator], cwd=work, text=True,
                                stdout=subprocess.PIPE, timeout=120, check=True)
        return decode(result.stdout, case)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        keys = root / "public.keys"
        keys.write_text(f"1 AES128 HEX:{KEYS[1]}\n")
        subprocess.run(["target/release/top_gen", root, "--with-client", "--native32",
                        "--split-clocks", f"--cmac-server-keys={keys}"],
                       stdout=sys.stderr, check=True)
        simulator = root / "sim"
        subprocess.run(["iverilog", "-g2012", "-s", "arty_channels_tb", "-s", "watch",
                        "-o", simulator, root / "arty_top.v", TB, MONITOR], check=True)
        with ThreadPoolExecutor(8) as pool:
            rows = list(pool.map(run, cases()))
        writer = csv.DictWriter(sys.stdout, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
