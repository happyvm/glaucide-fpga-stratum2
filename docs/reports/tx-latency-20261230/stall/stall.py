#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Pause TX25 on a falling edge while SYS, NET, SYNC and RX keep advancing."""
import argparse
import csv
import io
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'mix'))
from mix import NONCE, PORT, Q, TB, X, ntp, replay, score, stimulus, udp, unicast

CLOCK = """
  integer pause_ns;
  reg armed = 0, fired = 0;
  reg [63:0] pin_time;
  time launch_edge;
  always @(posedge clk) if (!rst && dut.core.tx_path.store.commit && dut.core.tx_path.store.ntp)
    armed <= 1;
  always @(posedge tx) begin
    launch_edge = $time;
    pin_time = dut.core.clock.acc[95:32];
  end
  always @(negedge tx) if (!rst && dut.tsfd)
    $display("PIN %0d %h", launch_edge, pin_time);
  initial begin
    if (!$value$plusargs("hold=%d", pause_ns)) $fatal(1, "missing duration");
    #8;
    forever begin
      #20 tx = !tx;
      if (!tx && armed && !fired && (!$test$plusargs("capture") || dut.tsfd)) begin
        fired = 1;
        $display("HOLD %0d %0d %0d", $time, dut.tx_en, dut.tsfd);
        #(pause_ns);
        $display("RESUME %0d", $time);
      end
    end
  end
"""


def build(top, folder):
    folder.mkdir(parents=True, exist_ok=True)
    tb = TB.read_text()
    old = '  initial begin #8; forever #20 tx = !tx; end'
    assert tb.count(old) == 1
    (folder / 'tb.sv').write_text(tb.replace(old, CLOCK))
    subprocess.run(['iverilog', '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET', *replay.ordinary_flags(top),
                    '-DCHECK_METADATA', '-s', 'arty_channels_tb', '-s', 'observe', '-s', 'x02_watch',
                    '-o', 'sim', top, 'tb.sv', replay.LEAP, X / 'watch.sv'], cwd=folder, check=True, timeout=60)


CLIENT_RX = 0x1122334455000002


def simulate(folder, case, hold, t2):
    work = folder / f'{case}-{hold}'
    work.mkdir(exist_ok=True)
    plan = (['e4'] if case == 'queued' else []) + ['s6', 'n4']
    path = work / 'mii.hex'
    echoes = stimulus(path, plan, 1452, 0)
    # Insert 300 us of RX idle before the final probe. Leave the standard
    # bench's 1,800 RX cycles (72 us) for the final response.
    rows = path.read_text().splitlines()
    assert rows[-10000:] == ['00'] * 10000
    rows = rows[:-10000]
    starts = [i for i in range(1, len(rows)) if rows[i] != '00' and rows[i-1] == '00']
    assert len(starts) == len(plan)
    if case == 'history':
        # Reuse the control's deterministic T2. Require it to be identical
        # on this run and require the second request to hit that exact entry.
        assert t2
        plan[-1] = 's6'
        src, dst = replay.HOSTS[6]
        body = ntp.NtpPacket(poll=6, precision=-24, orig_ts=t2, recv_ts=CLIENT_RX,
                             xmit_ts=NONCE+2).build()
        segment = udp.UdpDatagram(PORT+2, 123, body+replay.signature(body, 1)).build(src, dst)
        buf = io.StringIO()
        replay.packet(buf, 6, src, dst, 17, segment)
        rows[starts[-1]:] = buf.getvalue().splitlines()
        case = 'capture'
    rows[starts[-1]:starts[-1]] = ['00'] * 7500
    path.write_text('\n'.join(rows)+'\n')
    log = work / 'run.log'
    with log.open('w') as stream:
        subprocess.run(['vvp', folder / 'sim', '+li=0', '+ticks=3000000', f'+hold={hold}', f'+{case}'],
                       cwd=work, stdout=stream, stderr=subprocess.STDOUT, check=True, timeout=100)
    return log.read_text().splitlines(), plan, echoes


def inspect(lines, plan, echoes, case, hold):
    assert not any(line.endswith((' step', ' unsync')) for line in lines if line.startswith('EV '))
    ev = score._events(lines)
    ((stop, enabled, strobe),) = [tuple(map(int, x.split()[1:])) for x in lines if x.startswith('HOLD ')]
    assert [int(x.split()[1]) for x in lines if x.startswith('RESUME ')] == [stop+hold]
    assert (enabled, strobe) == {'idle': (0, 0), 'queued': (1, 0), 'capture': (1, 1), 'history': (1, 1)}[case]
    pin = [(int(t), int(acc, 16)) for _, t, acc in
           (x.split() for x in lines if x.startswith('PIN '))]

    def ticks(t):
        assert t < stop or t > stop+hold, ('TX edge while stopped', t)
        return t-hold if t > stop else t

    def wall(t):
        return t+hold if t > stop else t

    # Only TX symbol spacing is checked in active clock cycles. Preserve the
    # true launch and capture times in every timestamp and latency check.
    symbols = [(ticks(t), symbol) for t, symbol in ev['TX']]
    tx = [(wall(sfd), wall(end), frame) for sfd, end, frame in score._wire(symbols, True)]
    rx = list(score._wire(ev['RX'], False))
    trace = [(int(c), int(n, 16)) for _, c, n in
             (x.split() for x in lines if x.startswith('TX '))]
    frames = iter(unicast(trace))
    assert len(rx) == len(plan) and len(tx) == len(pin) == len(plan)+1 and tx[0][2][0] & 1
    assert ev['FINAL'][0][1:] == (len(tx), len(tx), 0)
    for stage in 'COMMIT START LAST TAKE CAP OK RETIRE SEND LAUNCH ACCEPT NET ACK'.split():
        assert len(ev[stage]) == len(tx), stage
    assert len(ev['T3']) == len(ev['DEC']) == 2
    assert not ev['CANCEL']
    words = list(score._packets(ev['WORD'], True))
    assert len(words) == len(tx)
    boot, = ev['BOOT'][0]

    def third_sys(t):
        return t + 30 - ((t-boot) % 10)

    primary = len(plan)-1
    assert ev['COMMIT'][primary][0] < stop
    if case in ('capture', 'history'):
        assert stop == tx[primary][0]+20
    else:
        assert stop+hold < ev['START'][primary][0]
    if case == 'queued':
        assert tx[1][0] < stop <= stop+hold < tx[1][1]
    assert stop+hold < tx[primary][1] < rx[-1][0]
    for j, (sfd, end, raw) in enumerate(tx):
        commit, slot, cookie = ev['COMMIT'][j]
        assert words[j] == (commit, raw, False)
        assert slot == j and commit < ev['START'][j][0] < sfd
        take, = ev['TAKE'][j]
        cap, now, fast, stamp = ev['CAP'][j]
        assert ticks(take) == ticks(sfd)+40 and cap == third_sys(take)
        assert now == fast and stamp == now-258
        ok, win = ev['OK'][j]
        assert ticks(ok) == ticks(ev['LAST'][j][0])+16*40 and win == 15
        assert ev['RETIRE'][j] == (third_sys(ok), j, cookie, stamp)
        for stage in ('SEND', 'LAUNCH', 'ACCEPT', 'NET', 'ACK'):
            assert ev[stage][j][1] == (cookie << 64) | stamp
        launch, acc = pin[j]
        assert launch == sfd
        assert abs((stamp-acc)*1e9/Q - (take-sfd-40)) < 0.5
        if not j:
            continue
        token = plan[j-1]
        family, ip = next(frames)
        assert int(token[1]) == family and (ip.dst, ip.src) == replay.HOSTS[family]
        proto = ip.proto if family == 4 else ip.next_header
        if token[0] == 'e':
            assert proto == 1 and ip.payload == echoes[j] and cookie == 0
            continue
        assert proto == 17 and ip.payload[6:8] != bytes(2)
        segment = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        assert (segment.sport, segment.dport) == (123, PORT+j)
        pkt = ntp.NtpPacket.parse(segment.payload)
        assert (pkt.mode, pkt.vn, pkt.li, pkt.stratum) == (4, 4, 0, 2)
        key = int(token[0] == 's')
        assert pkt.extensions == replay.signature(segment.payload[:48], key)
        historical = case == 'history' and j > primary
        assert pkt.orig_ts == (CLIENT_RX if historical else NONCE+j) and pkt.recv_ts != 0
        assert cookie == (score._slot(int(family == 6), int.from_bytes(ip.dst, 'big'), key) << 64) | pkt.recv_ts
        assert abs((acc-pkt.recv_ts)*1e9/Q - (sfd-rx[j-1][0])) < 40
        t3_time, t3, _, usage = ev['T3'][j-primary]
        assert t3_time < commit and pkt.xmit_ts == t3 and usage == (2 if historical else 0)
        role = 'target' if j == primary else 'recovery'
        if historical:
            role = 'xleave'
            assert ev['DEC'][1][6] == (ev['COMMIT'][1][-1] & score.MASK) != 0
            assert ev['NET'][1][0] < rx[1][0]
            launch, acc = pin[1]
            stamp = ev['CAP'][1][-1]
            assert t3 == stamp
        yield [case, hold, role, token, stop, commit, sfd, sfd-rx[j-1][0], take-sfd, launch,
               round((t3-acc)*1e9/Q, 3), round((t3-stamp)*1e9/Q, 3), round((stamp-acc)*1e9/Q, 3)]
    assert next(frames, None) is None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    args = parser.parse_args()
    folder = args.work.resolve()
    build(args.rtl.resolve(), folder)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('case hold_ns role token stop_ns commit_ns sfd_ns latency_ns take_after_sfd_ns reference_sfd_ns '
                    't3_pin_ns t3_confirm_ns confirm_pin_ns'.split())
    t2 = None
    for case in ('idle', 'queued', 'capture', 'history'):
        for hold in (0, 10000, 100000):
            lines, plan, echoes = simulate(folder, case, hold, t2)
            result = list(inspect(lines, plan, echoes, case, hold))
            if case == 'idle' and hold == 0:
                t2 = score._events(lines)['COMMIT'][1][-1] & score.MASK
            assert len(result) == 2
            writer.writerows(result)
            sys.stdout.flush()


if __name__ == '__main__':
    main()
