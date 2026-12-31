#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Sweep the falling TX edges after commit, including the last 5 and the D."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'tx-launch-20261230/stall'))
import launch
from launch import TB, X, replay, samples, score, stall, udp
from mix import NONCE, PORT, Q, ntp, stimulus, unicast

PLAN = ['s6', 'n4']
PHASE = 8
HOLD = 100000


def replace_one(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new)


def build(top, folder, expiry):
    folder.mkdir(parents=True, exist_ok=True)
    clock = replace_one(stall.CLOCK, 'integer pause_ns;', 'integer pause_ns, remaining;')
    clock = replace_one(clock, '#8;', """
    if (!$value$plusargs("position=%d", remaining) || remaining < 0)
      $fatal(1, "invalid position");
    #8;""")
    clock = replace_one(clock, 'if (!tx && armed && !fired && (!$test$plusargs("capture") || dut.tsfd)) begin',
                        '''if (!tx && armed && !fired && remaining > 0) remaining = remaining-1;
      else if (!tx && armed && !fired) begin
        $display("SYMBOL %h", dut.txd);''')
    tb = replace_one(TB.read_text(), '  initial begin #8; forever #20 tx = !tx; end', clock)
    watch = (X / 'watch.sv').read_text()
    if expiry:
        # Observe bytes consumed by the MAC independently of the pins.
        # The existing TX trace continues to record only enabled symbols.
        watch = replace_one(watch, " || `FX.bad !== 1'b0", "")
        watch = replace_one(watch, '''if (`FX.bad_e !== 1'b0) $fatal(1,"X02 bad resolution");''',
                            '''if (`FX.bad_e) $display("X02 DROP %0d %h %h", $time, `FX.cookie_rd, `FX.cookie_head);''')
        watch = replace_one(watch, '  final $display(', '''
  always @(posedge `TBX.tx) if (!`TBX.rst && `TBX.dut.mii_tx.got)
    $display("X02 BYTE %0d %h %h", $time, `TBX.dut.mii_tx.start, `TBX.dut.mii_tx.frames_data);
  always @(posedge `FX.expire) if (!`TBX.rst) $display("X02 EXPIRE %0d", $time);
  always @(`FX.t_bad) if (!`TBX.rst) $display("X02 BAD %0d", $time);
  final $display(''')
    for name, template in [('tb.sv', tb), ('watch.sv', watch),
                           ('leap.sv', replay.LEAP.read_text())]:
        (folder / name).write_text(template.replace('dut.tsfd', 'dut.mii_tx.o_sfd'))
    subprocess.run(['iverilog', '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET', *replay.ordinary_flags(top),
                    '-DCHECK_METADATA', '-s', 'arty_channels_tb', '-s', 'observe', '-s', 'x02_watch',
                    '-o', 'sim', top, 'tb.sv', 'leap.sv', 'watch.sv'], cwd=folder, check=True, timeout=60)
    # A single stimulus file for every case, with 160 us extra RX idle
    # before the recovery probe. The standard bench adds a 72 us tail.
    path = folder / 'mii.hex'
    stimulus(path, PLAN, 0, 0)
    rows = path.read_text().splitlines()
    assert rows[-10000:] == ['00'] * 10000
    rows = rows[:-10000]
    first, probe = [i for i in range(1, len(rows)) if rows[i] != '00' and rows[i-1] == '00']
    assert first == 1500
    rows[probe:probe] = ['00'] * 4000
    path.write_text('\n'.join(rows)+'\n')


def simulate(folder, position, hold):
    log = folder / f'{position:02d}-{hold}.log'
    with log.open('w') as stream:
        subprocess.run(['vvp', 'sim', '+li=0', '+ticks=3000000', f'+hold={hold}', f'+position={position}'],
                       cwd=folder, stdout=stream, stderr=subprocess.STDOUT, check=True, timeout=90)
    return log.read_text().splitlines()


def mac_frames(ev, stop, hold):
    """Frame bytes accepted internally, even when TX_EN is suppressed."""
    def wall(t):
        return t+hold if t > stop else t

    frames = []
    data = bytearray()
    for t, first, word in ev['BYTE']:
        assert t < stop or t > stop+hold, ('MAC edge while stopped', t)
        tick = t-hold if t > stop else t
        assert first == int(not data) and not word & 1
        if first:
            assert not frames or tick >= end + 24*40
            start = tick
        else:
            assert tick == start+(16+2*len(data))*40
        data.append(word >> 2)
        if word & 2:
            end = start+(16+2*len(data))*40
            frames.append((wall(start+15*40), wall(end), bytes(data)))
            data.clear()
    assert not data and frames
    return frames


def dropped(ev, pins, stop, hold):
    """Three MAC frames, the middle cookie retired without publication."""
    def tick(t):
        assert t < stop or t > stop+hold, ('TX edge while stopped', t)
        return t-hold if t > stop else t

    boot, = ev['BOOT'][0]

    def third_sys(t):
        return t + 30 - ((t-boot) % 10)

    wire = mac_frames(ev, stop, hold)
    assert len(wire) == len(pins) == 3 and wire[0][2][0] & 1
    assert ev['FINAL'][0][1:] == (3, 3, 0)
    for stage in 'COMMIT START LAST TAKE CAP'.split():
        assert len(ev[stage]) == 3, stage
    for stage in 'OK RETIRE SEND LAUNCH ACCEPT NET ACK'.split():
        assert len(ev[stage]) == 2, stage
    (bad,), = ev['BAD']
    (expire,), = ev['EXPIRE']
    assert stop < expire < bad
    words = list(score._packets(ev['WORD'], True))
    assert len(words) == 3
    for j, (sfd, end, raw) in enumerate(wire):
        commit, slot, cookie = ev['COMMIT'][j]
        assert words[j] == (commit, raw, False)
        assert slot == j and commit < ev['START'][j][0] < sfd
        take, = ev['TAKE'][j]
        cap, now, fast, stamp = ev['CAP'][j]
        assert take == pins[j][0] == sfd and cap == third_sys(sfd)
        assert now == fast and stamp == now-86 and abs(stamp-pins[j][1]) <= 1
        if j == 1:
            assert ev['DROP'] == [(third_sys(bad), j, cookie)]
            assert sfd < bad < end and tick(bad) == tick(ev['LAST'][j][0])+16*40
        else:
            k = j//2
            ok, win = ev['OK'][k]
            assert tick(ok) == tick(ev['LAST'][j][0])+16*40 and win == 15
            assert ev['RETIRE'][k] == (third_sys(ok), j, cookie, stamp)
            for stage in ('SEND', 'LAUNCH', 'ACCEPT', 'NET', 'ACK'):
                assert ev[stage][k][1] == (cookie << 64) | stamp
    return wire


def visible(lines, mac, stop, hold, discard):
    """The pins may emit only a contiguous initial prefix of a discarded frame."""
    bursts = []
    for sfd, _, raw in mac:
        tick = sfd-hold if sfd > stop else sfd
        index, remainder = divmod(tick-PHASE-20, 40)
        assert remainder == 0
        octets = score.PREAMBLE + raw
        nibbles = [v for byte in octets for v in (byte & 15, byte >> 4)]
        bursts.append(list(enumerate(nibbles, index+1-15)))
    boot, target, probe = bursts
    pins = [(int(t), int(v, 16)) for t, v in samples(lines, 'TX')]
    count = len(pins)-len(boot)-len(probe)
    assert 0 <= count <= len(target)
    assert pins == boot+target[:count]+probe, 'pin trace differs from MAC or has a gap'
    if discard:
        assert count <= 18, ('more than two data nibbles', count)
    else:
        assert count == len(target), ('partial frame', count, len(target))
    return list(unicast(boot+target+probe)), count


def validate(lines, position, hold, expiry):
    ev = score._events(lines)
    assert not any(line.endswith((' step', ' unsync')) for line in lines if line.startswith('EV '))
    (marker,) = samples(lines, 'HOLD')
    stop, enabled, strobe = map(int, marker)
    ((symbol,),) = samples(lines, 'SYMBOL')
    assert samples(lines, 'RESUME') == [[str(stop+hold)]]
    commit = ev['COMMIT'][1][0]
    assert 0 < stop - 40*position - commit <= 40 and stop % 40 == PHASE
    pins = [(int(t), int(acc, 16)) for t, acc in samples(lines, 'PIN')]
    rx = list(score._wire(ev['RX'], False))
    # At phase 8, the last SYS sample before the eighth missing
    # transition catches pauses up to 46 ns. Exclude exact edge ties.
    discard = expiry and hold > 46 and position < 22
    if discard:
        tx = dropped(ev, pins, stop, hold)
    else:
        assert not ev['BAD'] and not ev['DROP'] and not ev['EXPIRE']
        tx = launch.transport(ev, pins, stop, hold)
        if expiry:
            assert tx == mac_frames(ev, stop, hold)
    frames, count = visible(lines, tx, stop, hold, discard)
    assert len(rx) == len(frames) == len(ev['T3']) == len(ev['DEC']) == 2
    assert len(tx) == 3 and not ev['CANCEL']
    assert commit < stop <= stop+hold < tx[1][1] < rx[1][0]
    nominal = tx[1][0] - (hold if stop < tx[1][0] else 0)
    offset = stop-nominal
    assert nominal == 81548 and offset == -860+40*position
    assert enabled == int(offset >= -580) and strobe == int(offset == 20)
    if -580 <= offset < 20:
        assert symbol == '5'
    elif offset == 20:
        assert symbol == 'd'
    elif offset == 60:
        assert symbol == '2'
    errors = []
    for j, (family, ip) in enumerate(frames, 1):
        assert family == int(PLAN[j-1][1]) and (ip.dst, ip.src) == replay.HOSTS[family]
        assert (ip.proto if family == 4 else ip.next_header) == 17 and ip.payload[6:8] != bytes(2)
        segment = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        assert (segment.sport, segment.dport) == (123, PORT+j)
        pkt = ntp.NtpPacket.parse(segment.payload)
        assert (pkt.mode, pkt.vn, pkt.li, pkt.stratum) == (4, 4, 0, 2)
        assert pkt.extensions == replay.signature(segment.payload[:48], int(j == 1))
        assert pkt.orig_ts == NONCE+j and pkt.recv_ts
        t3_time, t3, _, usage = ev['T3'][j-1]
        assert t3_time < ev['COMMIT'][j][0] and pkt.xmit_ts == t3 and usage == 0
        cookie = ev['COMMIT'][j][-1]
        assert score._ntp(tx[j][2]).identity() == (0, cookie >> 64, cookie & score.MASK)
        sfd, acc = pins[j]
        assert abs((acc-pkt.recv_ts)*1e9/Q - (sfd-rx[j-1][0])) < 40
        errors.append(round((t3-acc)*1e9/Q, 3))
    assert abs(errors[1]) <= 100
    if expiry and not discard:
        assert abs(errors[0]) <= 100
    if discard:
        assert count >= max(0, position-6)
        if position == 0:
            assert count == 0
    return [position, hold, stop, offset, enabled, symbol if enabled else '-', commit,
            tx[1][0], errors[0], count, tx[1][0] if count >= 16 else '', int(not discard),
            int(bool(ev['DROP'])), ev['EXPIRE'][0][0] if discard else '', tx[1][0]-rx[0][0] if not discard else '',
            errors[0] if not discard else '', tx[2][0]-rx[1][0], errors[1]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--version', choices=('v4', 'v5'), required=True)
    parser.add_argument('--boundary', action='store_true', help='short pauses 20 ns before D')
    parser.add_argument('--recheck', action='store_true', help='read existing logs')
    args = parser.parse_args()
    expiry = args.version == 'v5'
    folder = args.work.resolve()
    if not args.recheck:
        build(args.rtl.resolve(), folder, expiry)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('position hold_ns stop_ns stop_vs_nominal_sfd_ns tx_en nibble commit_ns '
                    'mac_sfd_ns mac_error_ns pin_nibbles pin_sfd_ns delivered bad_retirement expiry_ns '
                    'target_latency_ns target_error_ns probe_latency_ns probe_error_ns'.split())
    trials = [(0, 0)] + [(n, HOLD) for n in range(24)]
    if args.boundary:
        trials = [(21, n) for n in (40, 46, 48, 50, 60, 80, 100, 120)]
    for position, hold in trials:
        if args.recheck:
            lines = (folder / f'{position:02d}-{hold}.log').read_text().splitlines()
        else:
            lines = simulate(folder, position, hold)
        writer.writerow(validate(lines, position, hold, expiry))
        sys.stdout.flush()


if __name__ == '__main__':
    main()
