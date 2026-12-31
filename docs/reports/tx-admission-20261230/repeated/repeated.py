#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Repeated TX pauses on mixed signed/plain NTP, IPv4 ARP and IPv6 NS bursts."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys
from zlib import crc32

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'ndp'), str(HERE.parents[1] / 'tx-expiry-20261230/stall')]
import ndp
from ndp import bench, launch, score
from positions import mac_frames, replace_one

# Keep eight requests per family or fewer, including recovery probes.
PLAN = ndp.PLAN[:20] + ['s6', 'n4']
CASES = {
    # (RX indices for pauses, MII nibbles already presented, extra time per pause)
    'control': ([], [], 0),
    'before': ([1, 4, 8, 11], [15], 10000),
    'after': ([1, 4, 8, 11], [16], 10000),
    'neighbors': ([2, 5, 10], [16], 20000),
    'short20': ([1, 8], [1, 5, 9, 13], 20),
    'short30': ([1, 8], [1, 5, 9, 13], 30),
    'short': ([1, 8], [1, 5, 9, 13], 40),
    'dense20': ([1, 8], list(range(1, 16, 2)), 20),
    'dense10': ([1, 8], list(range(1, 16)), 10),
}
CLOCK = """
  integer frame = -1, pos = 0, duration;
  reg [31:0] targets, steps;
  always @(posedge tx) if (!rst) begin
    if (dut.mii_tx.got && dut.mii_tx.start) begin
      frame <= frame+1;
      pos <= 1;
    end else if (pos > 0) pos <= pos+1;
  end
  initial begin
    if (!$value$plusargs("hold=%d", duration) || !$value$plusargs("targets=%h", targets)
        || !$value$plusargs("steps=%h", steps)) $fatal(1, "pause parameters missing");
    #PHASE;
    forever begin
      #20 tx = !tx;
      if (!tx && frame >= 1 && targets[frame] && pos < 32 && steps[pos]) begin
        $display("X02 HOLD %0d %h %h", $time, frame, pos);
        #(duration);
        $display("X02 RESUME %0d", $time);
      end
    end
  end
"""
OBSERVER = """
  always @(posedge `TBX.tx) if (!`TBX.rst && `TBX.dut.mii_tx.got)
    $display("X02 BYTE %0d %h %h", $time, `TBX.dut.mii_tx.start, `TBX.dut.mii_tx.frames_data);
  always @(posedge `FX.expire) if (!`TBX.rst) $display("X02 EXPIRE %0d", $time);
  always @(`FX.t_bad) if (!`TBX.rst) $display("X02 BAD %0d", $time);
  always @(posedge `TBX.clk) if (!`TBX.rst) begin
    if (`FX.gap && !`FX.recovering) $display("X02 GAP %0d", $time);
    if (`FX.commit) $display("X02 QUARANTINE %0d %h", $time, `FX.quarantine);
  end
"""


def build(top, folder, phase):
    folder.mkdir(parents=True, exist_ok=True)
    tb = replace_one(bench.TB.read_text(), '  initial begin #8; forever #20 tx = !tx; end',
                     CLOCK.replace('PHASE', str(phase)))
    tb = replace_one(tb, 'endmodule', bench.MONITOR + 'endmodule')
    watch = replace_one((bench.X/'watch.sv').read_text(), " || `FX.bad !== 1'b0", "")
    watch = replace_one(watch, '''if (`FX.bad_e !== 1'b0) $fatal(1,"X02 bad resolution");''',
                        '''if (`FX.bad_e) $display("X02 DROP %0d %h %h", $time, `FX.cookie_rd, `FX.cookie_head);''')
    watch = replace_one(watch, '  final $display(', OBSERVER + '  final $display(')
    for name, template in [('tb.sv', tb), ('watch.sv', watch), ('leap.sv', bench.replay.LEAP.read_text())]:
        (folder / name).write_text(template.replace('dut.tsfd', 'dut.mii_tx.o_sfd'))
    subprocess.run(['iverilog', '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET', *bench.replay.ordinary_flags(top),
                    '-DCHECK_METADATA', '-s', 'arty_channels_tb', '-s', 'observe', '-s', 'x02_watch',
                    '-o', 'sim', top, 'tb.sv', 'leap.sv', 'watch.sv'], cwd=folder, check=True, timeout=60)
    with (folder/'mii.hex').open('w') as stream:
        stream.write('00\n' * 1500)
        for i, token in enumerate(PLAN, 1):
            if i == 21:
                stream.write('00\n' * 3000)
            bench.send(stream, *ndp.request(i, token))


def simulate(folder, case):
    ids, steps, duration = CASES[case]
    args = [f'+hold={duration}', f'+targets={sum(1 << i for i in ids):x}',
            f'+steps={sum(1 << i for i in steps):x}']
    log = folder / f'{case}.log'
    with log.open('w') as stream:
        subprocess.run(['vvp', 'sim', '+li=0', '+ticks=3000000', *args], cwd=folder, stdout=stream,
                       stderr=subprocess.STDOUT, check=True, timeout=100)
    return log.read_text().splitlines()


def inspect(lines, case, phase):
    ids, steps, duration = CASES[case]
    ev = score._events(lines)
    assert not any(line.endswith((' step', ' unsync')) for line in lines if line.startswith('EV '))
    pauses = ev['HOLD']
    assert [(i, s) for _, i, s in pauses] == [(i, s) for i in ids for s in steps]
    assert ev['RESUME'] == [(t+duration,) for t, _, _ in pauses]

    # Validate MII cadence only after deleting the elapsed wall time of
    # every pause. SYS/NET events, latency and all timestamps stay absolute.
    def tick(t):
        assert all(t < stop or t > stop+duration for stop, _, _ in pauses)
        return t - duration * sum(stop < t for stop, _, _ in pauses)

    def wall(t):
        return t + duration * sum(stop-k*duration < t for k, (stop, _, _) in enumerate(pauses))

    frames = mac_frames({'BYTE': [(tick(t), first, val) for t, first, val in ev['BYTE']]}, -1, 0)
    for k, (stop, j, position) in enumerate(pauses):
        assert stop-k*duration == frames[j][0]-15*40 + position*40 - 20
    transmitted = [(tick(t), val & 15) for t, val in ev['TX'] if val & 16]
    pins = [(int(t), int(acc, 16)) for t, acc in launch.samples(lines, 'PIN')]
    words = list(score._packets(ev['WORD'], True))
    rx = list(score._wire(ev['RX'], False))
    n = len(PLAN)+1
    assert len(rx) == n-1 and len(pins) == len(words) == len(frames) == n
    assert ev['FINAL'][0][1:] == (n, n, 0) and not ev['CANCEL']
    dropped = {slot for _, slot, _ in ev['DROP']}
    assert len(dropped) == len(ev['DROP']) == len(ev['BAD']) == len(ev['EXPIRE'])
    for stage in 'COMMIT START LAST TAKE CAP GRANT FCS QUARANTINE'.split():
        assert len(ev[stage]) == n, stage
    for stage in 'OK RETIRE SEND LAUNCH ACCEPT NET ACK'.split():
        assert len(ev[stage]) == n-len(dropped), stage
    ntp = [i for i, t in enumerate(PLAN, 1) if t in bench.KEY]
    assert dropped.issubset(ntp) and not dropped.intersection((21, 22))
    assert len(ev['META']) == len(ev['ROUTE']) == len(ev['T3']) == len(ntp)
    assert len(ev['NA_QUEUE']) == len(ev['NA_GRANT']) == PLAN.count('ns')
    if duration >= 10000:
        assert len(ev['GAP']) == len(pauses)
        for (t,), (stop, _, _) in zip(ev['GAP'], pauses):
            assert stop < t < stop+duration
    if case == 'control':
        assert not ev['GAP'] and not dropped
    boot, = ev['BOOT'][0]

    def third_sys(t):
        return t + 30 - ((t-boot) % 10)

    expected = []
    passed = failed = 0
    for j, (start_d, end, raw) in enumerate(frames):
        sfd = wall(start_d)
        commit, slot, cookie = ev['COMMIT'][j]
        assert words[j] == (commit, raw, False)
        assert slot == j and commit < ev['START'][j][0] < sfd
        assert crc32(raw[:-4]) == int.from_bytes(raw[-4:], 'little')
        if j and PLAN[j-1] == "ns":
            family, i, pkt = ndp.identify(raw, cookie)
        else:
            family, i, pkt = bench.identify(raw, cookie, PLAN)
        assert i == j
        token = PLAN[i-1] if i else 'boot'
        grant, winner, reserved = ev['GRANT'][j]
        fcs, = ev['FCS'][j]
        assert family == winner and grant < fcs < commit
        if family == 0:
            assert not reserved
        take, = ev['TAKE'][j]
        cap, now, fast, stamp = ev['CAP'][j]
        assert take == pins[j][0] == sfd and cap == third_sys(sfd)
        assert now == fast and stamp == now-86 and abs(stamp-pins[j][1]) <= 1

        # Compare actual enabled nibbles with the entire MAC frame. For
        # expired replies only an uninterrupted initial prefix is permitted.
        first = start_d - 15*40
        symbols = [x for octet in score.PREAMBLE + raw for x in (octet & 15, octet >> 4)]
        visible = [(t, x) for t, x in transmitted if first <= t < end]
        assert visible == [(first+40*k, x) for k, x in enumerate(symbols[:len(visible)])]
        expected.extend(visible)
        c, quarantine = ev['QUARANTINE'][j]
        assert c == commit
        expired = pkt is not None and (quarantine or any(commit < t < sfd for t, in ev['GAP']))
        assert bool(expired) == (j in dropped), (case, token, j, expired, dropped)
        expire = confirmed = None
        if expired:
            (expire,) = ev['EXPIRE'][failed]
            (result,) = ev['BAD'][failed]
            assert commit < expire < result and len(visible) <= 18
            assert ev['DROP'][failed] == (third_sys(result), j, cookie)
            failed += 1
        else:
            assert len(visible) == len(symbols)
            result, win = ev['OK'][passed]
            assert win == 15
            assert ev['RETIRE'][passed] == (third_sys(result), j, cookie, stamp)
            for stage in ('SEND', 'LAUNCH', 'ACCEPT', 'NET', 'ACK'):
                assert ev[stage][passed][1] == (cookie << 64) | stamp
            confirmed = ev['NET'][passed][0]
            assert confirmed > result
            passed += 1
        assert tick(result) == tick(ev['LAST'][j][0])+16*40
        if not i:
            continue
        source = rx[i-1][0]
        if i > 1:
            assert source - 15*40 - rx[i-2][1] == (24+(3000 if i == 21 else 0))*40
        assert source < grant
        admission = t3_out = error = None
        if pkt:
            k = ntp.index(i)
            admission, = ev['ROUTE'][k]
            t3_out, t3, _, usage = ev['T3'][k]
            assert source < ev['META'][k][0] < admission < t3_out < grant
            assert pkt.xmit_ts == t3 and usage == 0
            acc = pins[j][1]
            assert abs((acc-pkt.recv_ts)*1e9/bench.Q - (sfd-source)) < 40
            if not expired:
                error = round((t3-acc)*1e9/bench.Q, 3)
                if i > 20 or case == 'control':
                    assert abs(error) < 50
        elif token == 'ns':
            k = PLAN[:i-1].count('ns')
            admission, held = ev['NA_GRANT'][k]
            assert source < ev['NA_QUEUE'][k][0] < admission < grant and not held
        stops = [t for t, f, _ in pauses if f == j]
        yield dict(phase_ns=phase, case=case, index=i, token=token, source_ns=source,
                   admit_ns=admission, t3_out_ns=t3_out, grant_ns=grant, fcs_ns=fcs, commit_ns=commit,
                   stops=len(stops), first_stop_ns=stops[0] if stops else None, pause_ns=duration if stops else None,
                   quarantine=quarantine, expire_ns=expire, internal_sfd_ns=sfd,
                   visible_nibbles=len(visible), status='drop' if expired else 'ok',
                   confirm_ns=confirmed, latency_ns=None if expired else sfd-source, t3_pin_ns=error)
    assert transmitted == expected, 'spurious enabled MII symbols'
    assert passed + failed == n and failed == len(dropped)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--phases', type=int, nargs='+', choices=(8, 21), default=(8, 21))
    parser.add_argument('--cases', choices=list(CASES), nargs='+', default=list(CASES))
    args = parser.parse_args()
    writer = None
    for phase in args.phases:
        folder = args.work.resolve()/str(phase)
        build(args.rtl.resolve(), folder, phase)
        for case in args.cases:
            rows = list(inspect(simulate(folder, case), case, phase))
            if writer is None:
                writer = csv.DictWriter(sys.stdout, list(rows[0]), lineterminator='\n')
                writer.writeheader()
            writer.writerows(rows)
            sys.stdout.flush()


if __name__ == '__main__':
    main()
