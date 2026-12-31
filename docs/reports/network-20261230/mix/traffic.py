#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check mixed traffic under sustained input on a simulated compact Arty MII top."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'tx-admission-20261230/ndp'))
import ndp
from ndp import BOARD, CLIENT, KEY, Q, bench, eth, icmpv6, ipv6, launch, replay, score, send
from tools.golden import icmp, ipv4

# e4-N/e6-N: number of data octets following the eight-byte echo header.
SHORT = 's6 ns e4-0 a n4 e6-1 s4 n6'
PROBE = 'a ns e4-7 e6-9 n4 s6 n6 s4'.split()
CASES = {
    'spaced': SHORT.split(),
    'short': (SHORT + ' ' + ' '.join(reversed(SHORT.split())) + ' '
              'e6-2 e4-17 ns a n6 n4 s6 s4 e4-18 e6-3 a ns s4 s6 n4 n6').split(),
    'mtu': ('e4-1472 ns n4 a s6 e6-1452 s4 a ns n6 '
            'e6-1451 e4-1471 a n4 ns s6 n6 s4').split(),
    'queue': ['e4-1472'] + ('a ns e4-1 a s6 ns e6-3 a n4 ns s4 e4-2 a n6 ns'.split() * 3),
    'burst': ('s6 s4 s6 s4 e6-513 ns a e4-511 n4 n6 '
              'ns a a ns e6-32 e4-33 s4 n6 s6 n4').split() * 2,
}
GAP = 500
REST = 5000
MONITOR = """
  always @(posedge rx) if (!rst) begin
    if (dut.mii_rx.stop) $display("X02 STOP %0d", $time);
    if (dut.raw_tx_valid && dut.raw_tx_ready && dut.raw_tx_data[1])
      $display("X02 RAW %0d %h", $time, dut.raw_tx_data[0]);
  end
  always @(posedge net) if (!rst) begin
    if (dut.core.fcf_tx_valid && dut.core.fcf_tx_ready && dut.core.fcf_tx_data[1])
      $display("X02 CRC %0d %h", $time, dut.core.fcf_tx_data[0]);
    if (dut.core.server.done)
      $display("X02 LIMIT %0d %h %h %h %h", $time, dut.core.server.cnt,
               dut.core.server.rate_limit, dut.core.server.leak, dut.core.server.rng_x[39:24]);
  end
  wire [23:0] work_left = {dut.mii_rx.pend, dut.mii_rx.body_rw,
    dut.raw_rx_valid, dut.core.rxf_rx_valid, dut.core.fcf_rx_valid, dut.core.fcs_rx_valid,
    dut.core.arpm_rx_valid, dut.core.v4m_rx_valid, dut.core.v6m_rx_valid,
    dut.core.i4m_rx_valid, dut.core.i6m_rx_valid, dut.core.u4m_rx_valid, dut.core.u6m_rx_valid,
    dut.core.rm_rx_valid, dut.core.rp_rx_valid, dut.core.reserve,
    dut.core.h0_rx_valid, dut.core.h1_rx_valid, dut.core.h2_rx_valid,
    dut.core.ef_rx_valid, dut.txf_rx_valid, dut.mii_tx.en, dut.mii_tx.und, dut.mute};
  integer quiet = 0;
  always @(posedge rx) if (!rst) begin
    quiet = symbol[4] ? 0 : quiet + 1;
    if (quiet == 4800) $display("X02 QUIET %0d %h", $time, work_left);
  end
  final $display("X02 DRAIN %0d %h", $time, work_left);
"""


def build(top, folder, phase):
    folder.mkdir(parents=True, exist_ok=True)
    tb = bench.TB.read_text()
    assert tb.count('initial begin #8;') == tb.count('endmodule') == 1
    tb = tb.replace('initial begin #8;', f'initial begin #{phase};')
    tb = tb.replace('endmodule', bench.MONITOR + MONITOR + 'endmodule')
    for name, template in [('tb.sv', tb), ('watch.sv', (bench.X/'watch.sv').read_text()),
                           ('leap.sv', replay.LEAP.read_text())]:
        (folder/name).write_text(template.replace('dut.tsfd', 'dut.mii_tx.o_sfd'))
    subprocess.run(['iverilog', '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET', *replay.ordinary_flags(top),
                    '-DCHECK_METADATA', '-s', 'arty_channels_tb', '-s', 'observe', '-s', 'x02_watch',
                    '-s', 'integrity_monitor', '-o', 'sim', top, 'tb.sv', 'leap.sv', 'watch.sv',
                    HERE.parent/'integrity/monitor.sv'], cwd=folder, check=True, timeout=60)


def echo(i, token, reply):
    version, n = token.split('-')
    family = int(version[1])
    src, dst = replay.HOSTS[family]
    if reply:
        src, dst = dst, src
    content = bytes((47*i + k) % 251 for k in range(int(n)))
    if family == 4:
        msg = icmp.IcmpEcho(0 if reply else 8, 0x7ab1, i, content)
        return eth.ETHERTYPE_IPV4, ipv4.IPv4Packet(src, dst, 1, msg.build()).build()
    msg = icmpv6.Icmpv6Echo(129 if reply else 128, 0x7ab1, i, content)
    return eth.ETHERTYPE_IPV6, ipv6.IPv6Packet(src, dst, 58, msg.build(src, dst)).build()


def request(i, token):
    if token.startswith('e'):
        return (*echo(i, token, False), BOARD)
    return ndp.request(i, token)


def idle_after(case, i):
    if i == len(CASES[case]):
        return REST
    return GAP if i > len(CASES[case]) or case == 'spaced' else 0


def simulate(folder, case):
    with (folder/'mii.hex').open('w') as stream:
        stream.write('00\n' * 1500)
        for i, token in enumerate(CASES[case]+PROBE, 1):
            send(stream, *request(i, token))
            gap = idle_after(case, i)
            stream.write('00\n' * gap)
    log = folder / f'{case}.log'
    with log.open('w') as out:
        subprocess.run(['vvp', 'sim', '+li=0', '+ticks=3000000'], cwd=folder, stdout=out,
                       stderr=subprocess.STDOUT, check=True, timeout=180)
    return log.read_text().splitlines()


def ntp_reply(i, token, readings, prior, distinct_kod=False):
    """Build the expected packet with observed dynamic dates and independent policy checks."""
    family = int(token[1])
    dst, src = replay.HOSTS[family]
    dec, limit, output = readings
    t, count, threshold, leak, draw = limit
    assert (t, count, threshold, leak) == (dec[0], min(prior, 8), 8, 4096)
    normal = prior < 8 or draw < leak
    assert dec[-1] == (32 if normal else 16)
    nonce = ndp.NONCE + i
    t3_time, t3, _, usage = output
    assert t < t3_time and usage == 0
    # v9 copied the nonce into both KoD fields. Exercise each profile
    # explicitly, so an old bitstream cannot pass the updated oracle.
    kod_t2 = (nonce & ~3) | 2 if distinct_kod else nonce
    if not normal:
        assert t3 == (nonce | 3 if distinct_kod else nonce)
    # leap.sv + ordinary day, LI=0, nominal clock, recent synthetic reference.
    reply = ndp.ntp.NtpPacket(li=0 if normal else 3, mode=4, stratum=2 if normal else 0,
                              poll=6, precision=-24, root_dispersion=330,
                              ref_id=bytes([82, 65, 124, 136]) if normal else b'RATE',
                              ref_ts=(3644697600+86400-2)*Q if normal else 0,
                              orig_ts=nonce, recv_ts=dec[5] if normal else kod_t2, xmit_ts=t3)
    body = reply.build()
    msg = ndp.udp.UdpDatagram(123, ndp.PORT+i, body + replay.signature(body, KEY[token]))
    payload = msg.build(src, dst)
    if family == 4:
        ip = ipv4.IPv4Packet(src, dst, 17, payload)
    else:
        ip = ipv6.IPv6Packet(src, dst, 17, payload)
    return ip.build(), 'normal' if prior < 8 else 'leak' if normal else 'RATE'


def identify(raw, cookie, plan):
    frame = eth.EthFrame.parse(raw[:-4])
    if frame.ethertype == eth.ETHERTYPE_ARP:
        return bench.identify(raw, cookie, plan)[:2]
    assert (frame.src, frame.dst) == (BOARD, CLIENT)
    family, decoder = {eth.ETHERTYPE_IPV4: (4, ipv4.IPv4Packet),
                       eth.ETHERTYPE_IPV6: (6, ipv6.IPv6Packet)}[frame.ethertype]
    ip = decoder.parse(frame.payload)
    proto = ip.proto if family == 4 else ip.next_header
    if proto == 17:
        seg = ndp.udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        i = seg.dport - ndp.PORT
        assert 1 <= i <= len(plan) and plan[i-1] in KEY and int(plan[i-1][1]) == family
        assert score._ntp(raw).identity() == (0, cookie >> 64, cookie & score.MASK)
    else:
        assert not cookie and proto == (1 if family == 4 else 58)
        if family == 6 and ip.payload[0] == 136:
            i = ip.dst[-1] - replay.HOSTS[6][0][-1]
            assert 1 <= i <= len(plan) and plan[i-1] == 'ns'
            peer, target = ndp.neighbor(i)
            na = icmpv6.NeighborAdvertisement(target, options=[(icmpv6.OPT_TLLA, BOARD)])
            expected = ipv6.IPv6Packet(target, peer, 58, na.build(target, peer), hop_limit=255)
            assert frame.payload == expected.build()
        else:
            i = int.from_bytes(ip.payload[6:8], 'big')
            assert 1 <= i <= len(plan) and plan[i-1].startswith('e'+str(family))
            expected = eth.EthFrame(CLIENT, BOARD, *echo(i, plan[i-1], True))
            assert raw[:-4] == expected.build(pad=True), ('echo', i)
    return family, i


def inspect(lines, case, phase, distinct_kod=False):
    plan = CASES[case]+PROBE
    size = len(CASES[case])
    ev = score._events(lines)
    assert not any(line.endswith((' step', ' unsync')) for line in lines if line.startswith('EV '))
    assert not ev['STOP'] and not ev['CANCEL'] and all(t < ev['RX'][0][0] for t, in ev['EPOCH'])
    assert len(ev['RAW']) == len(ev['CRC']) == len(plan)
    assert not any(err for _, err in ev['RAW'] + ev['CRC'])
    pins = [(int(t), int(acc, 16)) for t, acc in launch.samples(lines, 'PIN')]
    tx = launch.transport(ev, pins, -1, 0)
    rx = list(score._wire(ev['RX'], False))
    assert len(rx) == len(plan)
    assert len(tx) == len(ev['GRANT']) == len(ev['FCS']) == len(plan)+1
    # ic6r also carries ICMPv6 echoes in addition to NA.
    assert len(ev['NA_QUEUE']) == len(ev['NA_GRANT']) == sum(t.startswith(('ns', 'e6-')) for t in plan)
    (quiet, flags), = ev['QUIET']
    assert not flags and ev['DRAIN'] == [(ev['FINAL'][0][0], 0)]
    assert rx[size-1][1] < quiet < rx[size][0]-600 and tx[-1][1] < ev['DRAIN'][0][0]
    for i, token in enumerate(plan, 1):
        kind, payload, dst = request(i, token)
        assert rx[i-1][2][:-4] == eth.EthFrame(dst, CLIENT, kind, payload).build(pad=True)
        if i > 1:
            gap = idle_after(case, i-1)
            assert rx[i-1][0] - 600 - rx[i-2][1] == (gap+24)*40

    count = sum(token in KEY for token in plan)
    assert all(len(ev[tag]) == count for tag in ('META', 'ROUTE', 'T3', 'READY', 'DEC', 'LIMIT'))
    readings = iter(zip(ev['DEC'], ev['LIMIT'], ev['T3'], strict=True))
    prior = {4: 0, 6: 0}
    history, rows = [], {}
    for j, (sfd, end, raw) in enumerate(tx):
        commit, _, cookie = ev['COMMIT'][j]
        family, i = identify(raw, cookie, plan)
        grant, winner, _ = ev['GRANT'][j]
        net, event, stamp, tag, status = ev['NET'][j]
        assert tag == (0x800 | (cookie >> 64)) and stamp == event & ((1 << 128)-1)
        assert status >> 1 == 12 | int(bool(cookie))
        assert not j or not status & 1
        assert winner == family and grant < ev['FCS'][j][0] < commit < sfd < net < ev['ACK'][j][0]
        if not j:
            assert not family and not i and end < rx[0][0]
            continue
        assert i and i not in rows
        token = plan[i-1]
        source, rx_end, request_bytes = rx[i-1]
        assert source < grant and ((end < quiet) == (i <= size))
        if i <= size:
            assert ev['ACK'][j][0] < quiet
        error, outcome = None, 'reply'
        if token in KEY:
            reading = next(readings)
            expected, outcome = ntp_reply(i, token, reading, prior[family], distinct_kod)
            prior[family] += 1
            assert raw[14:-4] == expected, ('NTP', case, i)
            dec, _, output = reading
            assert rx_end < dec[0] < output[0] < commit
            pin = pins[j][1]
            assert abs((pin-dec[5])*1e9/Q - (sfd-source)) < 40
            recorded = outcome != 'RATE'
            if recorded:
                error = round((output[1]-pin)*1e9/Q, 3)
                assert abs(error) <= 100
            assert bool(status & 2) == recorded
            history.append(score.Reply(score._ntp(raw), commit, sfd, end, net, ev['CAP'][j][-1], recorded))
        rows[i] = dict(case=case, phase_ns=phase, stage='load' if i <= size else 'probe',
                       rx=i, tx=j, kind=token, result=outcome, rx_bytes=len(request_bytes),
                       tx_bytes=len(raw), rx_sfd_ns=source, rx_end_ns=rx_end, grant_ns=grant,
                       commit_ns=commit, tx_sfd_ns=sfd, tx_end_ns=end, net_ns=net,
                       latency_ns=sfd-source, t3_pin_ns=error)
    stats = dict.fromkeys(('hits', 'main_hits', 'old_hits', 'promotions', 'saves', 'rewinds'), 0)
    score._history(ev, history, stats, distinct_kod=distinct_kod)
    assert stats['saves'] == sum(r.recorded for r in history) and not stats['hits']
    return [rows[i] for i in range(1, len(plan)+1)]


def peak(rows, start, stop):
    events = sorted((r[field], delta) for r in rows for field, delta in [(start, 1), (stop, -1)])
    maximum = n = 0
    for _, delta in events:
        n += delta
        maximum = max(maximum, n)
    assert n == 0
    return maximum


def summary(rows):
    load = [r for r in rows if r['stage'] == 'load']
    tx = sorted(load, key=lambda r: r['tx'])
    def freq(kind):
        return sum(r['kind'].startswith(kind) for r in load)

    span = load[-1]['rx_end_ns'] - load[0]['rx_sfd_ns'] + 600 + 960
    full = sum(r['rx_bytes'] for r in load)
    t3 = [abs(r['t3_pin_ns']) for r in load if r['t3_pin_ns'] is not None]
    return dict(case=load[0]['case'], phase_ns=load[0]['phase_ns'], frames=len(load),
                arp=freq('a'), ndp=freq('ns'), icmp4=freq('e4'), icmp6=freq('e6'),
                plain4=freq('n4'), signed4=freq('s4'), plain6=freq('n6'), signed6=freq('s6'),
                rate=sum(r['result'] == 'RATE' for r in load), span_ns=span,
                offered_mbps=round(8000*(full+20*len(load))/span, 3),
                frames_mbps=round(8000*full/span, 3),
                min_ifg_tx=sum(b['tx_sfd_ns']-600-a['tx_end_ns'] == 960 for a, b in zip(tx, tx[1:])),
                rx_to_tx_peak=peak(load, 'rx_end_ns', 'tx_end_ns'),
                committed_peak=peak(load, 'commit_ns', 'net_ns'),
                drain_ns=tx[-1]['tx_end_ns']-load[-1]['rx_end_ns'],
                max_latency_ns=max(r['latency_ns'] for r in load),
                max_ntp_ns=max(r['latency_ns'] for r in load if r['kind'] in KEY and r['result'] != 'RATE'),
                max_error_ns=max(t3), probes=len(rows)-len(load),
                probe_rate=sum(r['result'] == 'RATE' for r in rows[len(load):]))


def write_csv(stream, rows):
    writer = csv.DictWriter(stream, list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--logs', action='store_true', help='check existing simulation logs in work')
    parser.add_argument('--distinct-kod', action='store_true',
                        help='require distinct KoD receive and transmit timestamps (R02)')
    args = parser.parse_args()
    traces, stats = [], []
    for phase in (8, 21):
        folder = args.work.resolve()/str(phase)
        if not args.logs:
            build(args.rtl.resolve(), folder, phase)
        for case in CASES:
            if args.logs:
                lines = (folder/f'{case}.log').read_text().splitlines()
            else:
                lines = simulate(folder, case)
            rows = inspect(lines, case, phase, args.distinct_kod)
            traces.extend(rows)
            stats.append(summary(rows))
    with (args.work/'frames.csv').open('w', newline='') as stream:
        write_csv(stream, traces)
    write_csv(sys.stdout, stats)


if __name__ == '__main__':
    main()
