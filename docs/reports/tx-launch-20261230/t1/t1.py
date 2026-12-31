#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check an IPv4 client's RAM T1 when TX25 stops just after the D nibble."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys

ROOT = next(parent for parent in Path(__file__).resolve().parents
            if (parent / 'tools/mixed/check_arty_channels.py').is_file())
sys.path.insert(0, str(ROOT / 'docs/reports/tx-latency-20261230/up'))
import collision
from collision import BOARD, CLIENT, ROUTER, TB, UP, X, arp, eth, ntp, replay, score, send, udp, unicast

# Detect the SFD by counting enabled symbols and checking the D nibble.
# The ARP request goes out first, followed by the IPv4 poll.
CLOCK = """
  initial begin #250000; $fatal(1,"incomplete poll"); end
  integer pause_ns, index=0, frame_no=0;
  reg resumed=0;
  reg [63:0] pin_time;
  time launch_edge;
  initial begin
    if (!$value$plusargs("hold=%d",pause_ns)) $fatal(1,"no hold");
    #8;
    forever begin
      #20 tx = !tx;
      if (tx) begin
        launch_edge = $time;
        pin_time = dut.core.clock.acc[95:32];
        // Sample again after all nonblocking updates at the same time.
        if (index==15) $strobe("POST %0d %h", $time, dut.core.clock.acc[95:32]);
      end else if (!tx_en) index=0;
      else begin
        if (index==15) begin
          if (txd!==4'hd) $fatal(1,"bad SFD");
          frame_no=frame_no+1;
          $display("PIN %0d %h", launch_edge, pin_time);
          if (frame_no==2) begin
            $display("HOLD %0d %h %h", $time,dut.core.client.awaiting_tx,dut.core.client.m_t1[0]);
            #(pause_ns);
            $display("RESUME %0d %h %h", $time,dut.core.client.awaiting_tx,dut.core.client.m_t1[0]);
            resumed=1;
          end
        end
        index=index+1;
      end
    end
  end
"""


def build(top, folder, phase):
    folder.mkdir(parents=True, exist_ok=True)
    tb, _ = TB.read_text().split('  initial begin\n    repeat (12)')
    clock = '  initial begin #8; forever #20 tx = !tx; end'
    assert tb.count(clock) == 1
    tb = tb.replace(clock, '') + CLOCK.replace('#8;', f'#{phase};')
    # Resolve the gateway as in the collision bench, without any server request.
    stimulus = (collision.HERE / 'collision.svh').read_text()
    start, _ = stimulus.split('    repeat ($test$plusargs("edge")')
    _, rest = stimulus.split('    $display("COL END')
    tb += start + '''    wait(resumed);
    repeat(500) @(negedge rx);
    $display("COL END''' + rest
    for name, template in [('tb.sv', tb), ('watch.sv', (X / 'watch.sv').read_text()),
                           ('leap.sv', replay.LEAP.read_text())]:
        (folder / name).write_text(template.replace('dut.tsfd', 'dut.mii_tx.o_sfd'))
    subprocess.run(['iverilog', '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET', *replay.ordinary_flags(top),
                    '-DCHECK_METADATA', '-s', 'arty_channels_tb', '-s', 'observe', '-s', 'x02_watch',
                    '-o', 'sim', top, 'tb.sv', 'leap.sv', 'watch.sv'], cwd=folder, check=True, timeout=60)
    with (folder / 'gateway.hex').open('w') as stream:
        reply = arp.ArpPacket(arp.OP_REPLY, CLIENT, ROUTER, BOARD, replay.HOSTS[4][1])
        send(stream, eth.ETHERTYPE_ARP, reply.build())


def simulate(folder, hold):
    log = folder / f'{hold}.log'
    with log.open('w') as stream:
        subprocess.run(['vvp', '-n', 'sim', '+li=0', '+ticks=4000000', '+countdown=860', f'+hold={hold}'],
                       cwd=folder, check=True, timeout=60, stdout=stream, stderr=subprocess.STDOUT)
    return log.read_text().splitlines()


def inspect(lines, hold, legacy, phase=None):
    ev = score._events(lines)
    assert not any(line.endswith((' step', ' unsync')) for line in lines if line.startswith('EV '))

    def fields(prefix):
        return [line[len(prefix)+1:].split() for line in lines if line.startswith(prefix+' ')]

    (stop, pending, prev), = fields('HOLD')
    stop = int(stop)
    assert int(pending, 16) == 1 and int(prev, 16) == 0
    assert fields('RESUME') == [[str(stop+hold), pending, prev]]
    pins = [(int(t), int(value, 16)) for t, value in fields('PIN')]
    # Collapse only the missing TX clocks for checking symbol cadence and FCS.
    # Both SFD edges predate the pause, so their times are unchanged.
    assert not any(stop <= t <= stop+hold for t, _ in ev['TX'])
    symbols = [(t-hold if t > stop else t, symbol) for t, symbol in ev['TX']]
    wire = list(score._wire(symbols, True))
    assert len(pins) == len(wire) == 2 and ev['FINAL'][0][1:] == (2, 2, 0)
    assert wire[1][0] == stop-20 and stop+20+hold in dict(ev['TX'])
    assert not ev['DEC'] and not ev['T3']
    assert [row[1] for row in fields('COL LOOK')] == ['0', '1']
    (anchor, initial), = fields('COL TIME')
    anchor, initial = int(anchor), int(initial, 16)
    (gateway,) = score._wire(ev['RX'], False)
    gw_req = arp.ArpPacket(arp.OP_REQUEST, BOARD, replay.HOSTS[4][1], bytes(6), ROUTER)
    gw_ans = arp.ArpPacket(arp.OP_REPLY, CLIENT, ROUTER, BOARD, replay.HOSTS[4][1])
    assert wire[0][2][:-4] == eth.EthFrame(b'\xff'*6, BOARD, eth.ETHERTYPE_ARP, gw_req.build()).build(pad=True)
    assert gateway[2][:-4] == eth.EthFrame(BOARD, CLIENT, eth.ETHERTYPE_ARP, gw_ans.build()).build(pad=True)
    assert wire[0][1] < gateway[0] < gateway[1] < anchor < wire[1][0]
    (version, ip), = unicast((int(t), int(v, 16)) for t, v in fields('TX'))
    assert (version, ip.src, ip.dst, ip.proto) == (4, replay.HOSTS[4][1], UP, 17)
    assert ip.payload[6:8] != bytes(2)
    datagram = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
    assert datagram.sport >= 49152 and datagram.dport == 123
    nonce = ntp.NtpPacket.parse(datagram.payload).xmit_ts
    assert datagram.payload == ntp.NtpPacket(poll=6, precision=-24, xmit_ts=nonce).build()

    (boot,), = ev['BOOT']

    def third_sys(t):
        return t + 30 - ((t-boot) % 10)

    for name in 'COMMIT START LAST TAKE CAP OK RETIRE SEND LAUNCH ACCEPT NET ACK'.split():
        assert len(ev[name]) == 2, name
    words = list(score._packets(ev['WORD'], True))
    assert len(words) == 2
    for j, (sfd, _, raw) in enumerate(wire):
        poll = score._ntp(raw)
        client, slot, cookie = poll.identity() if poll else (0, 0, 0)
        prefix = (client << 75) | (slot << 64) | cookie
        commit, wp, queued = ev['COMMIT'][j]
        assert words[j] == (commit, raw, False)
        assert (wp, queued, client) == (j, prefix, j) and commit < ev['START'][j][0] < sfd
        assert pins[j][0] == sfd
        take, = ev['TAKE'][j]
        cap, now, fast, stamp = ev['CAP'][j]
        assert take == sfd+(40+j*hold if legacy else 0)
        assert cap == third_sys(take) and now == fast
        assert stamp == now-(258 if legacy else 86)
        ok, win = ev['OK'][j]
        assert ok == ev['LAST'][j][0]+16*40 and win == 15
        assert ev['RETIRE'][j] == (third_sys(ok), j, prefix, stamp)
        for stage in ('SEND', 'LAUNCH', 'ACCEPT', 'NET', 'ACK'):
            assert ev[stage][j][1] == (prefix << 64) | stamp
        assert ev['NET'][j][0] == ev['ACCEPT'][j][0]+20
        retire, send_time, launch, accept, ack = (ev[k][j][0] for k in ('RETIRE', 'SEND', 'LAUNCH', 'ACCEPT', 'ACK'))
        assert retire < send_time < launch < accept < ack

    (confirm, bundle), = fields('COL CONFIRM')
    (_, ram_t1, ram_nonce, pending), = fields('COL END')
    assert int(pending, 16) == 0
    assert int(ram_nonce, 16) == nonce != 0 and int(ram_t1, 16) == stamp != 0
    assert int(bundle, 16) == (nonce << 64) | stamp
    assert int(confirm) == ev['NET'][1][0] > stop+hold
    # Compare RAM directly to the pin-edge time relative to the single clock
    # preload, independently of TAKE, CAP and any internal SFD indication.
    error = ((int(ram_t1, 16) << 32)-initial) * 1e9 / (1<<64) - (sfd-anchor)
    pin_error = (int(ram_t1, 16)-pins[1][1]) * 1e9 / (1<<32)
    expected = hold if legacy else 0
    assert abs(error-expected) < 10
    extra = ()
    if phase is None:
        assert abs(pin_error-expected) < 0.5
    else:
        assert not legacy and sfd % 40 == (phase+20) % 40
        # The preload occurs at a SYS falling edge. Count rising edges
        # strictly before the TX edge, then include a coincident SYS tick.
        assert (anchor-boot) % 10 == 5
        simultaneous = int((sfd-boot) % 10 == 0)
        ticks_before = (sfd-anchor+4)//10
        ticks_after = (sfd-anchor+5)//10
        assert ticks_after == ticks_before+simultaneous

        def accumulator(ticks):
            return (initial+ticks*0x2AF31DC461) >> 32

        post = [(int(t), int(value, 16)) for t, value in fields('POST')]
        assert [p[0] for p in post] == [p[0] for p in pins]
        assert pins[1][1] == accumulator(ticks_before)
        assert post[1][1] == accumulator(ticks_after)
        assert now == accumulator(ticks_after+2)
        assert stamp == accumulator(ticks_after+2)-86
        residual = stamp-post[1][1]
        assert abs(error) < 5 and abs(residual) <= 1
        if not simultaneous:
            assert abs(pin_error) < 0.5
        extra = (simultaneous, ticks_after, round(residual*1e9/(1<<32), 3))
    return ram_t1, (sfd, stop, take-sfd, cap-sfd, int(confirm)-sfd, round(error, 3), round(pin_error, 3), *extra)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--legacy', action='store_true', help='expect v3 delayed capture')
    parser.add_argument('--sweep', action='store_true', help='check all integer TX phases on v4')
    args = parser.parse_args()
    if args.legacy and args.sweep:
        parser.error('the full phase sweep targets v4')
    writer = csv.writer(sys.stdout, lineterminator='\n')
    extra = ['simultaneous', 'sys_ticks', 't1_post_acc_ns'] if args.sweep else []
    writer.writerow(('version phase_ns hold_ns sfd_ns stop_ns take_after_sfd_ns cap_after_sfd_ns '
                     'confirm_after_sfd_ns t1_wall_ns t1_pin_acc_ns').split() + extra)
    phases = range(40) if args.sweep else (8, 21)
    for phase in phases:
        folder = args.work.resolve()/str(phase)
        build(args.rtl.resolve(), folder, phase)
        durations = (0, 100000) if args.sweep else (0, 40, 10000, 100000)
        for hold in durations:
            ram_t1, result = inspect(simulate(folder, hold), hold, args.legacy, phase if args.sweep else None)
            if not hold:
                reference_t1, reference = ram_t1, result
            assert result[:2] == reference[:2] and result[4] == reference[4]+hold
            if not args.legacy:
                assert ram_t1 == reference_t1
                assert result[:4] == reference[:4] and result[5:] == reference[5:]
            writer.writerow(['v3' if args.legacy else 'v4', phase, hold, *result])
            sys.stdout.flush()


if __name__ == '__main__':
    main()
