#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Drive both signed associations at the MII pins of the complete public test top."""
import argparse
from collections import defaultdict
import csv
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
from threading import Timer

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[2]))
from tools.golden import arp, eth, icmp, icmpv6, ipv4, ipv6, ntp, udp
from tools.mixed.check_arty_channels import BOARD, CLIENT, LINK_LOCAL, send, unicast
from tools.mixed.check_server_cmac import mac

PEER = {4: bytes([192, 168, 0, 32]), 6: ipv6.addr("2001:db8::99")}
LOCAL = {4: bytes([192, 168, 0, 250]), 6: ipv6.addr("2001:db8:0:1::50:1")}
HOST = {4: bytes([192, 168, 0, 3]), 6: ipv6.addr("2001:db8:0:1::2")}
KEY = {4: 1, 6: 1024}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def echo(out, seq):
    data = bytes([seq]) * 1452
    request = icmp.IcmpEcho(8, 123, seq, data)
    send(out, eth.ETHERTYPE_IPV4, ipv4.IPv4Packet(HOST[4], LOCAL[4], 1, request.build()).build())


def prepare(work, mixed):
    with (work / "neighbors.hex").open("w") as out:
        reply = arp.ArpPacket(arp.OP_REPLY, CLIENT, PEER[4], BOARD, LOCAL[4])
        send(out, eth.ETHERTYPE_ARP, reply.build())
        router = ipv6.addr("fe80::1")
        dst = LINK_LOCAL[1]
        na = icmpv6.NeighborAdvertisement(router, router=True, options=[(icmpv6.OPT_TLLA, CLIENT)])
        ip = ipv6.IPv6Packet(router, dst, 58, na.build(router, dst), hop_limit=255)
        send(out, eth.ETHERTYPE_IPV6, ip.build())
    with (work / "echo.hex").open("w") as out:
        echo(out, 1)
        if mixed:
            # Let the initial poll stagger expire before this request's SFD.
            out.write("00\n" * 300)
            service(out, 4, 3, signed=True)


def datagram(out, version, src, port, payload):
    dest = LOCAL[version]
    body = udp.UdpDatagram(port, 123, payload).build(src, dest)
    if version == 4:
        send(out, eth.ETHERTYPE_IPV4, ipv4.IPv4Packet(src, dest, 17, body).build())
    else:
        send(out, eth.ETHERTYPE_IPV6, ipv6.IPv6Packet(src, dest, 17, body).build())


def service(out, v, index, signed):
    p = ntp.NtpPacket(xmit_ts=0x100000+index, precision=-24, poll=6).build()
    if signed:
        p += KEY[v].to_bytes(4, "big") + mac(p, KEY[v])
    datagram(out, v, HOST[v], 40000+index, p)


def stream(work, polls, first, turn, mixed):
    expected = [(3, 4, "signed")] if mixed and not turn else []
    other = 10-first
    with (work / "stream.hex").open("w") as out:
        def inject(v, kind):
            index = len(expected) + (0 if turn else 3)
            expected.append((index, v, kind))
            if kind in ("service", "signed"):
                service(out, v, index, signed=kind=="signed")
            elif kind == "echo":
                echo(out, 2)
            else:
                nonce, t1, _ = polls[v]
                refid = index-1 if kind == "duplicate" else index
                h = ntp.NtpPacket(mode=4, stratum=1, poll=4, precision=-24,
                                  orig_ts=nonce, recv_ts=t1+0x10000, xmit_ts=t1+0x20000,
                                  ref_id=refid.to_bytes(4, "big")).build()
                if kind != "plain":
                    size = (1404 if v == 4 else 1384) if kind=="bad" else 20
                    h += bytes.fromhex("f501") + size.to_bytes(2, "big") + bytes(size-4)
                    h += KEY[v].to_bytes(4, "big") + mac(h, KEY[v])
                    if kind.startswith("bad"):
                        h = h[:-1] + bytes([h[-1] ^ 1])
                datagram(out, v, PEER[v], 123, h)

        if turn:
            for v in (first, other):
                inject(v, "plain")
            for v in (first, other):
                inject(v, "good")
            return expected
        inject(4, "echo")
        inject(first, "plain")
        inject(other, "plain")
        inject(first, "bad-short")
        inject(other, "bad-short")
        inject(first, "service")
        for v in (first, other):
            inject(v, "bad")
            if mixed:
                inject(v, "signed")
            inject(v, "plain")
            inject(v, "good")
            inject(v, "duplicate")
            inject(v, "service")
    return expected


def decode(events, trace, cookies):
    polls = {}
    echoes = []
    services = []
    confirms = {cookie: stamp for _, cookie, stamp in events["CONFIRM"]}
    starts = [t for t, in events["SFD"]]
    require(len(starts)==len(events["DONE"])==len(events["COMMIT"]), "incomplete TX events")
    for v, ip in unicast(trace):
        if v==4 and ip.proto==1:
            msg = icmp.IcmpEcho.parse(ip.payload)
            require(msg.type==0 and msg.data==bytes([msg.seq])*1452, "wrong echo")
            echoes.append(msg.seq)
            continue
        segment = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        p = segment.payload
        require(ip.src==LOCAL[v] and segment.sport==123, "TX addressing")
        if segment.dport == 123:
            require(ip.dst==PEER[v] and len(p)==68 and p[0]==0x23 and v not in polls,
                    "poll format")
            require(p[48:]==KEY[v].to_bytes(4,"big") + mac(p[:48], KEY[v]), "poll tag")
            require(int.from_bytes(p[24:32], "big")==cookies.get(v,0)
                    and bool(int.from_bytes(p[32:40],"big"))==(v in cookies), "xleave offer")
            cookie = int.from_bytes(p[40:48], "big")
            (sfd, t1), = [(starts[i], stamp) for i, (_, client, token, stamp)
                          in enumerate(events["DONE"]) if client and token==cookie]
            require(confirms[cookie] == t1, "wrong TX stamp after CDC")
            polls[v] = cookie, t1, sfd
        else:
            require(ip.dst==HOST[v] and len(p) in (48,68) and p[0]&7==4, "wrong server reply")
            index = segment.dport-40000
            require(int.from_bytes(p[24:32], "big")==0x100000+index, "wrong service origin")
            if len(p)==68:
                require(p[48:]==KEY[v].to_bytes(4,"big") + mac(p[:48], KEY[v]), "service tag")
            services.append((index, v, "signed" if len(p)==68 else "service", p[0]>>6,p[1]))
    require(set(polls)=={4,6} and len(events["CONFIRM"])==2 and len(events["POLL"])==2,
            "missing signed polls")
    return polls, echoes, services


def simulate(work, first, mixed):
    # The only feedback is via signed MII frames. Never drive DUT internals
    # to manufacture a successful verification or a TX timestamp.
    turns = [(defaultdict(list), [])]
    streams = []
    with (work / "witness.hex").open("w") as out:
        service(out, 4, 4, signed=False)
        if mixed:
            service(out, 6, 5, signed=True)
    args = ["vvp", "mii.vvp"] + (["+mixed"] if mixed else [])
    with subprocess.Popen(args, cwd=work, text=True, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as proc:
        watchdog = Timer(180, proc.kill)
        watchdog.start()
        try:
            for line in proc.stdout:
                events, trace = turns[-1]
                if line.startswith("TX "):
                    _, cycle, nibble = line.split()
                    trace.append((int(cycle), int(nibble, 16)))
                elif line.startswith("NEXT "):
                    turns.append((defaultdict(list), []))
                elif line.startswith("ASK "):
                    turn, n4, t4, n6, t6 = map(int,line.split()[1:])
                    require(turn==len(streams), "stimulus round")
                    polls = {4:(n4,t4,None), 6:(n6,t6,None)}
                    streams.append(stream(work, polls, first, turn, mixed))
                    print(turn, file=proc.stdin, flush=True)
                elif line.split() and line.split()[0] in (
                    "RX","SFD","COMMIT","DONE","POLL","CONFIRM","META","END","AUTH",
                    "SAMPLE","FILTER","STAT","TOTAL","ADVANCE","STATUS","CMAC"
                ):
                    name, *values = line.split()
                    events[name].append(tuple(map(int, values)))
                    if name=="STATUS":
                        print(line.strip(),flush=True)
                elif "FATAL:" in line or "ERROR:" in line:
                    raise ValueError(line)
            require(proc.wait()==0 and len(turns)==len(streams)==4, "incomplete simulation")
        finally:
            watchdog.cancel()
            if proc.poll() is None:
                proc.kill()
    return turns, streams


MASK = (1 << 64)-1


def verify_sample(sample, stat, slot, ref, t1, t4, turn, history):
    # Offsets and delays from the two actual local stamps and the injected
    # T2 = T1 + 65536, T3 = T1 + 131072, all expressed in NTP 32.32.
    offset = ((0x30000 + t1 - t4)//2) & MASK
    delay = max(256, t4-t1-0x10000)
    require(sample >> 362 == slot and (sample >> 64) & 0xffffffff == ref, "sample provenance")
    require((sample >> 298) & MASK == offset and (sample >> 234) & MASK == delay
            and (sample >> 106) & MASK == t4, "wrong T1/T4 or sample arithmetic")
    require(stat >> 434 == (slot << 1) + 1 and (stat >> 170) & 255 == (2<<turn)-1,
            "invalid filter result")
    history[slot].add((offset,delay,t4))
    retained = ((stat >> 370) & MASK, (stat >> 306) & MASK, stat & MASK)
    require(retained in history[slot] and (stat >> 128) & 0xffffffff == ref, "filter mismatch")


def verify(events, trace, expected, first, turn, cookies, history, mixed):
    polls, echoes, services = decode(events, trace, cookies)
    cookies.update({v: p[1]+0x10000 for v,p in polls.items()})
    require(echoes == ([] if turn else [1, 2]), "echo mismatch")
    witnesses = [(4,4,"service",0,2)] if turn==3 else []
    if mixed and turn==3:
        witnesses.append((5,6,"signed",0,2))
    require(services == [(*r,3,16) for r in expected if r[2] in ("service","signed")] + witnesses,
            f"unexpected service replies {services}")
    require(len(events["RX"]) == (0 if turn else 3)+len(expected)+len(witnesses), "RX SFD count")
    if turn==0:
        require(len(events["ADVANCE"]) == 2, "unexpected clock preparation")
        require(all(busy and events["ADVANCE"][-1][0]<t for t, _, busy in events["POLL"]),
                "poll outside active echo")
        if mixed:
            require(max(t for t, _, _ in events["POLL"]) < events["RX"][3][0]
                    < min(p[2] for p in polls.values()), "service outside queued polls")
    headers, samples, sign, verify_cycles, full, full_verify, queued, overlap, p4, p6 = events["TOTAL"][0]
    require([headers, samples, sign, verify_cycles] == [12+turn*4,2+turn*2,240*(turn+1),8040+turn*400],
            events["TOTAL"])
    require(full >= full_verify >= p4+p6 and min(p4,p6,queued,overlap)>0, "missing contention")
    _, synced, stratum, generation = events["STATUS"][0]
    require((synced,stratum,generation)==((1,2,0) if turn==3 else (0,16,0)), events["STATUS"])
    require(all(len(events[k])==2 for k in ("AUTH","SAMPLE","FILTER","STAT")), "extra result")
    rows = []
    accepted = 0
    items = [r for r in expected if r[2] not in ("echo", "service", "signed")]
    for (index, v, kind), meta, end in zip(items, events["META"], events["END"], strict=True):
        desc = (first, index, v, kind)
        nonce, t1, tx_sfd = polls[v]
        slot = int(v==6)
        poll, = [t for t, peer, _ in events["POLL"] if peer==slot]
        confirm, = [t for t, cookie, _ in events["CONFIRM"] if cookie==nonce]
        rx_sfd, = events["RX"][index]
        meta_ns, peer, length, t4, _ = meta
        end_ns, sender, ref_id, origin, start_verify, tx_en, hit, pending, current = end
        expected_len = {"plain":48, "bad":1472 if v==4 else 1452}.get(kind, 88)
        require(peer==sender==slot and length==expected_len and hit==origin==current==1, desc)
        require(ref_id == index-int(kind=="duplicate") and pending == int(kind!="duplicate"), desc)
        require(start_verify == int(kind in ("good","bad","bad-short")), desc)
        require(poll < tx_sfd < confirm < rx_sfd < meta_ns < end_ns, desc)
        if not turn and (kind=="bad-short" or index <= items[1][0]):
            require(tx_en, ("missing wire contention", desc))
        delta = (t4-t1)*1e9/(1<<32)
        error = delta - (rx_sfd-tx_sfd)
        require(abs(error)<40, ("SFD discrepancy", desc, error))
        row = dict(first_ip=first, turn=turn+1, rx_index=index, ip=v, kind=kind, poll_ns=poll,
                   tx_sfd_ns=tx_sfd, confirm_ns=confirm, rx_sfd_ns=rx_sfd,
                   meta_ns=meta_ns, end_ns=end_ns, tx_busy=tx_en,
                   stamp_delta_ns=round(delta, 2), sfd_error_ns=round(error, 2),
                   auth_ns="", sample_ns="", filter_ns="", stat_ns="")
        if kind=="good":
            auth, selected, ref = events["AUTH"][accepted]
            sent, sample = events["SAMPLE"][accepted]
            taken, forwarded = events["FILTER"][accepted]
            done, stat = events["STAT"][accepted]
            require((selected,ref)==(slot,index) and sample==forwarded, "wrong accepted frame")
            require(end_ns < auth < sent < taken < done, desc)
            verify_sample(sample, stat, slot, index, t1, t4, turn, history)
            row.update(auth_ns=auth, sample_ns=sent, filter_ns=taken, stat_ns=done)
            accepted += 1
        rows.append(row)
    require(accepted == 2, "missing recovery")
    load = dict(first_ip=first, turn=turn+1, synced=synced, stratum=stratum, sign_cycles=sign,
                verify_cycles=verify_cycles, payload_full=full, full_verify=full_verify,
                meta_wait=queued, tx_and_verify=overlap, full_plain4=p4, full_plain6=p6)
    if mixed:
        verify_srv, sign_srv, polling, concurrent = events["CMAC"][0]
        count = 3 + int(turn==3)
        require(verify_srv==sign_srv==120*count and polling==240 and concurrent==480, events["CMAC"])
        load.update(server_verify=verify_srv, server_sign=sign_srv, server_pending_polls=polling,
                    server_and_verify=concurrent, signed_services=sum(r[2]=="signed" for r in services),
                    plain_services=sum(r[2]=="service" for r in services))
    return rows, load


def write(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def run(path, mixed, output):
    """Run the compiled mii.vvp in its isolated working directory."""
    prepare(path, mixed)
    rows = []
    loads = []
    for first in (4,6):
        turns, streams = simulate(path, first, mixed)
        cookies, history = {}, defaultdict(set)
        for turn, ((events, trace), expected) in enumerate(zip(turns,streams,strict=True)):
            measured, load = verify(events, trace, expected, first, turn, cookies, history, mixed)
            rows.extend(measured)
            loads.append(load)
            print("PASS", load, flush=True)
    if output:
        write(output, rows)
        write(output.with_stem(output.stem+"-load"), loads)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rtl", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--mixed", action="store_true", help="also exercise both public server keys")
    args = parser.parse_args()
    rtl = args.rtl.resolve()
    print("arty_top.v", hashlib.sha256(rtl.read_bytes()).hexdigest(), flush=True)
    with tempfile.TemporaryDirectory() as work:
        path = Path(work)
        subprocess.run(["iverilog", "-g2012", "-DCHECK_METADATA", "-DCHECK_SELECTION",
                        "-s", "cmac_mii", "-o", "mii.vvp", rtl, HERE/"mii.sv"], cwd=path, check=True)
        run(path, args.mixed, args.output)


if __name__ == "__main__":
    main()
