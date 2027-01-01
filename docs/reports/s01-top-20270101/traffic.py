# SPDX-License-Identifier: Apache-2.0
"""Generate frames exclusively for the five simulated pins of the Arty top."""

import io
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from tools.golden import arp, eth, icmp, icmpv6, ipv4, ipv6, ntp, udp
from tools.mixed.check_arty_channels import BOARD, CLIENT, LINK_LOCAL, send

GATEWAY = bytes([192, 168, 0, 1])
LOCAL = bytes([192, 168, 0, 250])
REMOTE = bytes([192, 168, 0, 42])


def packet(out, token, i):
    if token == "learn":
        data = arp.ArpPacket(arp.OP_REPLY, CLIENT, GATEWAY, BOARD, LOCAL)
        send(out, eth.ETHERTYPE_ARP, data.build())
        return
    if token == "arp":
        data = arp.ArpPacket(arp.OP_REQUEST, CLIENT, REMOTE, bytes(6), LOCAL)
        send(out, eth.ETHERTYPE_ARP, data.build(), b"\xff" * 6)
        return
    v6 = token.endswith("6")
    src, dst = LINK_LOCAL if v6 else (REMOTE, LOCAL)
    if token.startswith("ntp"):
        body = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=10000 + i).build()
        data = udp.UdpDatagram(45000 + i, 123, body).build(src, dst)
        proto = 17
    elif token == "error6":
        data = udp.UdpDatagram(45000 + i, 124, bytes(1452)).build(src, dst)
        proto = 17
    elif token == "ns6":
        target = dst
        dst = ipv6.solicited_node(target)
        data = icmpv6.NeighborSolicitation(target, [(icmpv6.OPT_SLLA, CLIENT)]).build(
            src, dst
        )
        send(
            out,
            eth.ETHERTYPE_IPV6,
            ipv6.IPv6Packet(src, dst, 58, data, hop_limit=255).build(),
            ipv6.multicast_mac(dst),
        )
        return
    else:
        size = {"short": 0, "half": 716, "long": 1452 if v6 else 1472}[token[:-1]]
        body = bytes([i % 256]) * size
        if v6:
            data = icmpv6.Icmpv6Echo(128, 0x1234, i, body).build(src, dst)
            proto = 58
        else:
            data = icmp.IcmpEcho(8, 0x1234, i, body).build()
            proto = 1
    if v6:
        send(out, eth.ETHERTYPE_IPV6, ipv6.IPv6Packet(src, dst, proto, data).build())
    else:
        send(out, eth.ETHERTYPE_IPV4, ipv4.IPv4Packet(src, dst, proto, data).build())


def stream(plan):
    data = io.StringIO()
    data.write("00\n" * 1500)
    for i, token in enumerate(plan):
        if isinstance(token, int):
            data.write("00\n" * token)
        elif token == "silent":
            data.write("00\n" * 168)
        elif token == "gap":
            data.write("00\n" * (8192 - 168))
        else:
            packet(data, token, i)
    return data.getvalue()


def run(exe, folder, plan, delay=0, due=-1, phase=8, periods=0):
    folder.mkdir(parents=True)
    data = stream(plan)
    (folder / "mii.hex").write_text(data)
    args = [
        exe,
        f"+phase={phase}",
        f"+delay={delay}",
        f"+due={due}",
        f"+words={data.count(chr(10))}",
        f"+periods={periods}",
        f"+tail={40000 + max(0, (delay + 327680 * periods) // 40 - data.count(chr(10)))}",
    ]
    with (folder / "events").open("w") as log:
        subprocess.run(
            args,
            cwd=folder,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=60,
        )
    return (folder / "events").read_text()
