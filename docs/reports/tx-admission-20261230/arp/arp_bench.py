#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check ARP and NTP admission on the 1024-key split-clock Arty top."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'tx-launch-20261230/stall'))
import launch
from launch import TB, X, NONCE, PORT, Q, ntp, replay, score, udp
from tools.golden import arp, eth, ipv4, ipv6
from tools.mixed.check_arty_channels import send, BOARD, CLIENT

# Offset in NET periods, from first metadata or from first RX SFD for prior work.
PAIRS = ['s4', 'a', 's6', 'a']
TRAIN = ['a'] * 3 + ['s4', 'a', 'n6', 'a', 's6', 'a', 'n4', 'a'] * 4 + ['a'] * 3
CASES = {
    'first': (PAIRS, None),
    'inside': (PAIRS, None),
    'train': (TRAIN, None),
    'fcs_equal': (['s4', 'a'], 575),
    'fcs_late': (['s4', 'a'], 590),
    'poll_n4': (['n4', 'a'], 0),
    'poll_n6': (['n6', 'a'], 0),
    'poll_s4': (['s4', 'a'], 0),
    'poll_s6': (['s6', 'a'], 0),
    'late_s4': (['s4', 'a'], 125),
    'late_s6': (['s6', 'a'], 125),
    'burst': (['s4', 's6'] * 8 + ['a'], 0),
}
KEY = {'s4': 1, 's6': 1024, 'n4': 0, 'n6': 0}
MONITOR = """
  // Expire only the timer of the second upstream. Do not drive the clock,
  // scheduler actions, TX handshakes or arbitration.
  integer offset;
  initial if ($value$plusargs("poll=%d", offset)) begin
    @(negedge rst);
    if ($test$plusargs("prior")) @(posedge dut.rsfd);
    else wait (dut.core.rm_tx_valid && dut.core.rm_tx_ready);
    @(posedge net); @(negedge net);
    repeat (offset) @(negedge net);
    if (dut.core.client.m_tm[1][95:64] !== dut.core.client.now_t)
      $fatal(1, "unexpected upstream timer");
    dut.core.client.m_tm[1][95:64] = dut.core.client.now_t - 32'd16;
    $display("X02 POLL %0d", $time);
  end
  time edge_pin;
  reg [63:0] pin_time;
  always @(posedge tx) begin
    edge_pin = $time;
    pin_time = dut.core.clock.acc[95:32];
  end
  always @(negedge tx) if (!rst && dut.mii_tx.o_sfd)
    $display("PIN %0d %h", edge_pin, pin_time);
  `define FIRED(chan) (dut.core.chan``_valid && dut.core.chan``_ready)
  always @(posedge net) if (!rst) begin
    if (`FIRED(rm_rx)) $display("X02 ROUTE %0d", $time);
    if (`FIRED(rm_tx)) $display("X02 META %0d", $time);
    if (`FIRED(rp_tx) && dut.core.rp_tx_data[1]) $display("X02 READY %0d", $time);
    if (`FIRED(h0_tx)) $display("X02 HDR0 %0d %h", $time, dut.core.reserve);
    if (`FIRED(h1_tx)) $display("X02 HDR4 %0d %h", $time, dut.core.reserve);
    if (`FIRED(h2_tx)) $display("X02 HDR6 %0d %h", $time, dut.core.reserve);
    if (`FIRED(h0_rx)) $display("X02 GRANT %0d 0 %h", $time, dut.core.reserve);
    if (`FIRED(h1_rx)) $display("X02 GRANT %0d 4 %h", $time, dut.core.reserve);
    if (`FIRED(h2_rx)) $display("X02 GRANT %0d 6 %h", $time, dut.core.reserve);
    if (`FIRED(ef_tx) && dut.core.ef_tx_data[1]) $display("X02 FCS %0d", $time);
    if (dut.core.h0_rx_valid && (dut.core.h1_rx_valid || dut.core.h2_rx_valid))
      $display("X02 BOTH %0d", $time);
  end
  `undef FIRED
"""


def build(top, folder, phase):
    folder.mkdir(parents=True, exist_ok=True)
    tb = TB.read_text()
    assert tb.count('initial begin #8;') == tb.count('endmodule') == 1
    tb = tb.replace('initial begin #8;', f'initial begin #{phase};')
    tb = tb.replace('endmodule', MONITOR + 'endmodule')
    for name, template in [('tb.sv', tb), ('watch.sv', (X / 'watch.sv').read_text()),
                           ('leap.sv', replay.LEAP.read_text())]:
        (folder / name).write_text(template.replace('dut.tsfd', 'dut.mii_tx.o_sfd'))
    subprocess.run(['iverilog', '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET', *replay.ordinary_flags(top),
                    '-DCHECK_METADATA', '-s', 'arty_channels_tb', '-s', 'observe', '-s', 'x02_watch',
                    '-o', 'sim', top, 'tb.sv', 'leap.sv', 'watch.sv'], cwd=folder, check=True, timeout=60)


def address(i):
    return bytes([192, 168, 0, 40+i])


def stimulate(path, plan, delayed):
    with path.open('w') as stream:
        stream.write('00\n' * 1500)
        for i, token in enumerate(plan, 1):
            if token == 'a':
                req = arp.ArpPacket(arp.OP_REQUEST, CLIENT, address(i), bytes(6), replay.HOSTS[4][1])
                send(stream, eth.ETHERTYPE_ARP, req.build(), b'\xff' * 6)
            else:
                family = int(token[1])
                src, dst = replay.HOSTS[family]
                body = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=NONCE+i).build()
                body += replay.signature(body, KEY[token])
                segment = udp.UdpDatagram(PORT+i, 123, body).build(src, dst)
                replay.packet(stream, family, src, dst, 17, segment)
                if delayed:
                    stream.write('00\n' * 50)


def simulate(folder, case, plan, offset):
    stimulate(folder/'mii.hex', plan, case == 'inside')
    args = [] if offset is None else [f'+poll={offset}']
    if case.startswith('fcs_'):
        args.append('+prior')
    with (folder/f'{case}.log').open('w') as out:
        subprocess.run(['vvp', 'sim', '+li=0', '+ticks=3000000', *args], cwd=folder, stdout=out,
                       check=True, timeout=120)
    return (folder/f'{case}.log').read_text().splitlines()


def identify(raw, cookie, plan):
    frame = eth.EthFrame.parse(raw[:-4])
    assert frame.src == BOARD
    if frame.ethertype == eth.ETHERTYPE_ARP:
        msg = arp.ArpPacket.parse(frame.payload)
        assert not cookie and frame.payload == msg.build() + bytes(18)
        server = replay.HOSTS[4][1]
        if msg.oper == arp.OP_REQUEST:
            assert frame.dst == b'\xff' * 6
            assert msg == arp.ArpPacket(arp.OP_REQUEST, BOARD, server, bytes(6), bytes([192, 168, 0, 1]))
            return 0, 0, None
        i = msg.tpa[-1] - 40
        assert frame.dst == CLIENT and 1 <= i <= len(plan) and plan[i-1] == 'a'
        assert msg == arp.ArpPacket(arp.OP_REPLY, BOARD, server, CLIENT, address(i))
        return 0, i, None
    assert frame.dst == CLIENT
    family, decoder = {eth.ETHERTYPE_IPV4: (4, ipv4.IPv4Packet),
                       eth.ETHERTYPE_IPV6: (6, ipv6.IPv6Packet)}[frame.ethertype]
    ip = decoder.parse(frame.payload)
    assert (ip.dst, ip.src) == replay.HOSTS[family]
    assert (ip.proto if family == 4 else ip.next_header) == 17 and ip.payload[6:8] != bytes(2)
    seg = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
    i = seg.dport - PORT
    assert seg.sport == 123 and 1 <= i <= len(plan) and plan[i-1].endswith(str(family))
    pkt = ntp.NtpPacket.parse(seg.payload)
    assert (pkt.mode, pkt.vn, pkt.li, pkt.stratum) == (4, 4, 0, 2)
    assert pkt.extensions == replay.signature(seg.payload[:48], KEY[plan[i-1]])
    assert pkt.orig_ts == NONCE+i and pkt.recv_ts
    assert score._ntp(raw).identity() == (0, cookie >> 64, cookie & score.MASK)
    return family, i, pkt


def inspect(lines, case, plan, offset, guarded):
    ev = score._events(lines)
    assert not any(line.endswith((' step', ' unsync')) for line in lines if line.startswith('EV '))
    pins = [(int(t), int(acc, 16)) for t, acc in launch.samples(lines, 'PIN')]
    tx = launch.transport(ev, pins, -1, 0)
    rx = list(score._wire(ev['RX'], False))
    expected = len(plan) + 1 + (offset is not None)
    ntp_indices = [i for i, t in enumerate(plan, 1) if t != 'a']
    assert len(rx) == len(plan) and len(tx) == len(ev['GRANT']) == len(ev['FCS']) == expected
    assert len(ev['POLL']) == (offset is not None) and not ev['CANCEL']
    for name in ('META', 'ROUTE', 'T3', 'READY', 'DEC'):
        assert len(ev[name]) == len(ntp_indices), name
    assert sum(len(ev[f'HDR{f}']) for f in [0, 4, 6]) == expected
    headers = {f: iter(ev[f'HDR{f}']) for f in [0, 4, 6]}
    rows = []
    for j, (sfd, _, raw) in enumerate(tx):
        commit, _, cookie = ev['COMMIT'][j]
        family, i, pkt = identify(raw, cookie, plan)
        grant, winner, reserved = ev['GRANT'][j]
        hdr, held = next(headers[family])
        fcs, = ev['FCS'][j]
        assert winner == family and hdr < grant < fcs < commit < sfd
        if not j:
            assert not family and not i  # boot ARP
            continue
        if guarded and family == 0:
            assert not reserved, ('ARP grant during reservation', case, grant)
        token = plan[i-1] if i else 'gw'
        source = rx[i-1][0] if i else ev['POLL'][0][0]
        assert source < hdr
        meta = route = t3_out = ready = error = None
        if pkt:
            k = ntp_indices.index(i)
            meta, = ev['META'][k]
            route, = ev['ROUTE'][k]
            ready, = ev['READY'][k]
            t3_out, t3, _, usage = ev['T3'][k]
            assert source < meta < route < t3_out < ready < hdr
            assert pkt.xmit_ts == t3 and usage == 0
            acc = pins[j][1]
            assert abs((acc-pkt.recv_ts)*1e9/Q - (sfd-source)) < 40
            error = round((t3-acc)*1e9/Q, 3)
            if guarded:
                assert abs(error) < 50, (case, token, error)
            if case == 'inside':
                assert t3_out < rx[i][0] < ready
        rows.append(dict(case=case, tx=j, token=token, rx=i or None, source_ns=source, meta_ns=meta,
                         route_ns=route, t3_out_ns=t3_out, ready_ns=ready, header_ns=hdr, held=held,
                         grant_ns=grant, reserved=reserved, wait_ns=grant-hdr, fcs_ns=fcs,
                         commit_ns=commit, sfd_ns=sfd, latency_ns=sfd-source, t3_pin_ns=error))
    # Every remote request has exactly one answer in order. Only the local
    # gateway resolution can be interposed, and it must itself reach the pins.
    assert [r['rx'] for r in rows if r['rx']] == list(range(1, len(plan)+1))
    if offset is not None:
        gateway, = [r for r in rows if not r['rx']]
        first = next(r for r in rows if r['rx'] == 1)
        if case.startswith('fcs_'):
            assert gateway['tx'] == 1
            if case == 'fcs_equal':
                assert gateway['fcs_ns'] == first['meta_ns'] + 20
            if guarded:
                assert first['route_ns'] == gateway['fcs_ns'] + 20
        elif guarded:
            assert gateway['tx'] == 2 and gateway['held'] and first['tx'] == 1
            assert (first['grant_ns'],) in ev['BOTH'], 'no simultaneous ARP and NTP headers'
            assert gateway['grant_ns'] == first['fcs_ns'] + 20
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--baseline', action='store_true', help='allow old unguarded ordering and errors')
    parser.add_argument('--phases', type=int, nargs='+', choices=(8, 21), default=(8, 21))
    args = parser.parse_args()
    writer = None
    for phase in args.phases:
        folder = args.work.resolve()/str(phase)
        build(args.rtl.resolve(), folder, phase)
        for case, (plan, offset) in CASES.items():
            lines = simulate(folder, case, plan, offset)
            for row in inspect(lines, case, plan, offset, not args.baseline):
                if writer is None:
                    writer = csv.DictWriter(sys.stdout, ['phase_ns', *row], lineterminator='\n')
                    writer.writeheader()
                writer.writerow(dict(phase_ns=phase, **row))
            sys.stdout.flush()


if __name__ == '__main__':
    main()
