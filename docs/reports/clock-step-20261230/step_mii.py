# SPDX-License-Identifier: Apache-2.0
"""Replay leap votes through the generated split core at simulated MII pins."""
import argparse
import csv
import io
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import tempfile

from tools.golden import eth, icmp, icmpv6, ipv4, ipv6, ntp, udp
from tools.mixed.check_arty_channels import servo_startup_flags, LINK_LOCAL, TB, send, unicast
from tools.mixed.check_server_cmac import KEYS, mac

HERE = Path(__file__).resolve().parent
LEAP = HERE.parent / "rust-review-20261222" / "leap.sv"
FIRST = 12345
CLIENT_RX = 0x1122334455667788
HOSTS = {4: (bytes([192, 168, 0, 180]), bytes([192, 168, 0, 250])), 6: LINK_LOCAL}


def stimulus(path, version, signed, prime=None, echo=""):
    """Optionally place a priming exchange exactly 1,000 MII cycles before the test."""
    src, dst = HOSTS[version]

    def packet(origin, cookie=0):
        body = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=origin, orig_ts=cookie,
                             recv_ts=CLIENT_RX if cookie else 0).build()
        if signed:
            body += (1).to_bytes(4, "big") + mac(body, 1)
        segment = udp.UdpDatagram(20000, 123, body).build(src, dst)
        buf = io.StringIO()
        if version == 4:
            send(buf, eth.ETHERTYPE_IPV4, ipv4.IPv4Packet(src, dst, 17, segment).build())
        else:
            send(buf, eth.ETHERTYPE_IPV6, ipv6.IPv6Packet(src, dst, 17, segment).build())
        return buf.getvalue()

    with path.open("w") as out:
        out.write("00\n" * 1230 + echo)
        if prime is not None:
            prefix = packet(FIRST - 1)
            out.write(prefix)
            out.write("00\n" * (1000 - prefix.count("\n")))
        out.write(packet(FIRST, prime or 0))
        out.write("00\n" * 600)
        out.write(packet(FIRST + 1))
        if echo:
            out.write("00\n" * 2700)


def decode_wire(log, version, signed, echo=None):
    trace = []
    events = defaultdict(list)
    for line in log.splitlines():
        if line.startswith("ERROR:"):
            raise ValueError(line)
        if line.startswith("STAMP "):
            _, cookie, stamp = line.split()
            events["confirmed"].append((int(cookie), int(stamp)))
        if line.startswith("TX "):
            _, cycle, nibble = line.split()
            trace.append((int(cycle), int(nibble, 16)))
        if line.startswith("EV "):
            _, time, name, *_ = line.split()
            if name == "rx_sfd" or events["rx_sfd"]:
                events[name.rstrip(",")].append(int(time))
    replies = []
    frames = unicast(trace)
    if echo is not None:
        family, packet = next(frames)
        assert family == echo[0] and (packet.dst, packet.src) == HOSTS[family]
        assert (packet.proto if family == 4 else packet.next_header) == (1 if family == 4 else 58)
        assert packet.payload == echo[1]
    for family, ip in frames:
        assert version == family and (ip.dst, ip.src) == HOSTS[version]
        assert (ip.proto if family == 4 else ip.next_header) == 17
        assert ip.payload[6:8] != bytes(2)
        pkt = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        assert (pkt.sport, pkt.dport) == (123, 20000)
        reply = ntp.NtpPacket.parse(pkt.payload)
        assert (reply.mode, reply.vn) == (4, 4)
        trailer = (1).to_bytes(4, "big") + mac(pkt.payload[:48], 1) if signed else b""
        assert reply.extensions == trailer
        replies.append(reply)
    return events, replies


def decode(log, version, signed, echo=None):
    events, replies = decode_wire(log, version, signed, echo)
    assert [cookie for cookie, _ in events["confirmed"]] == [r.recv_ts for r in replies]
    return events, replies


def delta(reply):
    return (reply.xmit_ts - reply.recv_ts) % (1 << 64)


def run(folder, vote, ticks, version, signed, reference, control=None):
    log = subprocess.check_output(["vvp", "../sim", f"+li={vote}", f"+ticks={ticks}"],
                                  cwd=folder, text=True, timeout=120)
    events, replies = decode(log, version, signed)
    assert len(events["rx_sfd"]) == len(events["capture"]) == len(events["done"]) == 2
    assert len(events["step"]) == len(events["epoch"]) == int(bool(vote))
    boundary = events["rx_sfd"][1]

    def first(name):
        hits = [t for t in events[name] if t < boundary]
        assert len(hits) <= 1, (name, hits)
        return hits[0] if hits else None

    epoch = first("epoch")
    t3 = first("t3")
    nominal = control["t3"] if vote else t3
    assert first("capture") < first("take") < first("done") < nominal
    if vote:
        assert first("capture") < first("step") < epoch < boundary
    # Compare against a no-step run of this family and authentication mode.
    # After a cancellation the actual T3 handshake may never occur.
    crossing = bool(vote) and epoch <= nominal
    suppressed = crossing and not reference
    assert [r.orig_ts for r in replies] == ([FIRST + 1] if suppressed else [FIRST, FIRST + 1]), (
        version, signed, vote, ticks, dict(events))
    assert len(events["commit_ntp"]) == len(replies)
    assert (replies[-1].li, replies[-1].stratum) == ((3, 16) if vote else (0, 2))
    if vote:
        assert all(t < boundary for t in events["save"])
    else:
        assert len(events["save"]) == 2
    if suppressed:
        assert not first("save") and not first("ready") and not first("commit_ntp")
        if first("meta"):
            assert first("meta") < epoch <= t3 == nominal
            assert t3 < first("abort") < first("rewind")
            outcome = "rewind"
        else:
            assert epoch <= first("done") + 20
            assert not t3 and not first("abort") and not first("rewind")
            outcome = "silent"
    else:
        assert first("meta") < t3 == nominal < first("ready") < first("commit_ntp")
        assert not first("abort") and not first("rewind")
        assert crossing or replies[0].stratum == 2
        outcome = "sent"
    for r in replies:
        if not (reference and crossing and r.orig_ts == FIRST):
            assert 9 < delta(r) * 1e6 / 2**32 < 19
    if not reference and vote:
        assert first("unsync") <= epoch
        if not suppressed:
            assert bool(first("save")) == (epoch > first("ready"))
    row = dict(ip=version, cmac=int(signed), vote=vote, ticks=ticks, action=outcome)
    row.update((k, first(k)) for k in ("capture", "take", "done", "meta", "step", "epoch",
                                      "unsync", "t3", "ready", "abort", "rewind", "commit_ntp", "save"))
    return dict(row, nominal_t3=nominal, delta_ticks=None if suppressed else delta(replies[0]),
                next_li=replies[-1].li, next_stratum=replies[-1].stratum, next_delta=delta(replies[-1]))


def interleaved(root, version, signed, vote, phase, nominal):
    """Use a real confirmed cookie. A first pass measures it for this clock preload."""
    ticks = 4000 + (5970 if phase == "before" else 6030)
    ticks += 160 * (version == 6) + 400 * signed
    with tempfile.TemporaryDirectory(dir=root) as work:
        directory = Path(work)

        def simulate(prime):
            stimulus(directory / "mii.hex", version, signed, prime)
            log = subprocess.check_output(["vvp", "../sim", f"+li={vote}", f"+ticks={ticks}"],
                                          cwd=directory, text=True, timeout=120)
            return decode(log, version, signed)

        _, preliminary = simulate(0)
        cookie = preliminary[0].recv_ts
        events, replies = simulate(cookie)
    assert len(events["capture"]) == len(events["done"]) == 3
    assert len(events["epoch"]) == len(events["step"]) == int(bool(vote))
    assert len(events["consume"]) == 1 and events["consume"][0] == events["done"][1]
    assert len(events["commit_ntp"]) == len(replies)
    assert events["t3"][1] == nominal + 40000
    assert events["confirmed"][0][0] == cookie != 0
    assert (replies[-1].li, replies[-1].stratum) == ((3, 16) if vote else (0, 2))
    assert 9 < delta(replies[-1]) * 1e6 / 2**32 < 19
    epoch = events["epoch"][0] if vote else None
    if phase == "before":
        assert events["meta"][1] < epoch <= events["t3"][1]
        assert [r.orig_ts for r in replies] == [FIRST - 1, FIRST + 1]
        assert len(events["abort"]) == len(events["rewind"]) == 1
        assert len(events["save"]) == 1 and events["save"][0] < events["capture"][1]
    else:
        assert not vote or epoch > events["t3"][1]
        assert [r.orig_ts for r in replies] == [FIRST - 1, CLIENT_RX, FIRST + 1]
        assert replies[1].xmit_ts == events["confirmed"][0][1]
        assert not events["abort"] and not events["rewind"]
        assert len(events["save"]) == (3 if not vote else 1 if signed else 2)
    return dict(ip=version, cmac=int(signed), vote=vote, ticks=ticks,
                action="rewind" if phase == "before" else "sent", consume=events["consume"][0],
                epoch=epoch, t3=events["t3"][1], saves=len(events["save"]),
                commits=len(replies), next_stratum=replies[-1].stratum)


def contention(root, version, signed, vote, echo_family):
    """Place one full echo just before NTP. Check its reply byte for byte."""
    src, dst = HOSTS[echo_family]
    data = bytes(i % 251 for i in range(1452))
    buf = io.StringIO()
    if echo_family == 4:
        req = icmp.IcmpEcho(8, 123, 1, data).build()
        expected = icmp.IcmpEcho(0, 123, 1, data).build()
        send(buf, eth.ETHERTYPE_IPV4, ipv4.IPv4Packet(src, dst, 1, req).build())
    else:
        req = icmpv6.Icmpv6Echo(128, 123, 1, data).build(src, dst)
        expected = icmpv6.Icmpv6Echo(129, 123, 1, data).build(dst, src)
        send(buf, eth.ETHERTYPE_IPV6, ipv6.IPv6Packet(src, dst, 58, req).build())
    echo = buf.getvalue()
    cycles = echo.count("\n")
    ticks = 5970 + 4 * cycles + 160 * (version == 6) + 400 * signed
    with tempfile.TemporaryDirectory(dir=root) as work:
        path = Path(work) / "mii.hex"
        stimulus(path, version, signed, echo=echo)
        log = subprocess.check_output(["vvp", "../sim", f"+li={vote}", f"+ticks={ticks}"],
                                      cwd=work, text=True, timeout=120)
    events, replies = decode(log, version, signed, (echo_family, expected))
    assert len(events["capture"]) == 3 and len(events["done"]) == 2
    assert len(events["commit_ntp"]) == len(replies)
    assert [r.orig_ts for r in replies] == ([FIRST + 1] if vote else [FIRST, FIRST + 1])
    assert (replies[-1].li, replies[-1].stratum) == ((3, 16) if vote else (0, 2))
    tx = events["tx_sfd"][0]
    # Conservative window strictly inside the echo data on MII.
    inside = tx + len(data) * 80
    assert tx < events["t3"][0] < inside
    if vote:
        assert len(events["step"]) == len(events["epoch"]) == len(events["rewind"]) == 1
        assert events["meta"][0] < events["epoch"][0] <= events["t3"][0]
        assert events["t3"][0] < events["abort"][0] < events["rewind"][0] < inside
        assert not events["save"]
    else:
        assert not events["step"] and not events["abort"] and not events["rewind"]
        assert len(events["save"]) == 2
    return dict(ip=version, cmac=int(signed), echo=echo_family, vote=vote, ticks=ticks,
                echo_tx_sfd=tx, t3=events["t3"][0], rewind=events["rewind"][0] if vote else None,
                commits=len(replies), next_stratum=replies[-1].stratum)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generator", type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--contention", action="store_true", help="overlap with a long echo reply")
    modes.add_argument("--xleave", action="store_true", help="prime and consume a confirmed pair")
    modes.add_argument("--reference", action="store_true", help="expect the old generator to send stale replies")
    parser.add_argument("--full", action="store_true", help="use uncompressed metadata channels")
    args = parser.parse_args()
    if not __debug__:
        parser.error("enable Python assertions")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        keys = root / "public.keys"
        keys.write_text(f"1 AES128 HEX:{KEYS[1]}\n")
        cmd = [args.generator.resolve(), root, "--with-client", "--native32", "--split-clocks",
               "--fr-upstream", f"--cmac-server-keys={keys}"]
        if args.full:
            cmd.append("--full-metadata")
        subprocess.run(cmd, check=True, stdout=sys.stderr)
        subprocess.run(["iverilog", "-g2012", *servo_startup_flags(root / "arty_top.v"), "-DCHECK_METADATA", "-s", "arty_channels_tb",
                        "-s", "observe", "-s", "path_events", "-o", "sim", "arty_top.v",
                        TB, LEAP, HERE / "step_mii.sv"], cwd=root, check=True)
        jobs = []
        rows = []
        with ThreadPoolExecutor(max_workers=5) as pool:
            for version in (4, 6):
                for signed in (False, True):
                    if args.contention:
                        for echo_family in (4, 6):
                            for vote in (0, 1, 2):
                                jobs.append(pool.submit(contention, root, version, signed, vote, echo_family))
                        continue
                    path = root / f"{version}-{int(signed)}"
                    path.mkdir()
                    stimulus(path / "mii.hex", version, signed)
                    control = run(path, 0, 5970, version, signed, args.reference)
                    if args.xleave:
                        for vote, phase in [(0, "none"), (1, "before"), (1, "after"),
                                            (2, "before"), (2, "after")]:
                            jobs.append(pool.submit(interleaved, root, version, signed, vote, phase,
                                                    control["t3"]))
                        continue
                    rows.append(control)
                    shift = 160 * (version == 6) + 400 * signed
                    for vote in (1, 2):
                        for n in (5580, 5750, 5950, 5954, 5970, 5974, 5978, 6030):
                            ticks = n + (shift if n >= 5950 else 0)
                            jobs.append(pool.submit(run, path, vote, ticks, version, signed,
                                                    args.reference, control))
            rows.extend(job.result() for job in jobs)
        writer = csv.DictWriter(sys.stdout, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
