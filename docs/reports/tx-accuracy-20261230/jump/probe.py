#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Step SYS near the first SFD. Inspect cancellation, the epoch and the next reply."""
import argparse
from collections import Counter
import csv
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
REPORTS = HERE.parents[1]
spec = spec_from_file_location('jump_v4', REPORTS/'tx-launch-20261230/jump/probe.py')
old = module_from_spec(spec)
spec.loader.exec_module(old)
sys.path.insert(0, str(REPORTS/'tx-expiry-20261230/stall'))
import positions
from launch import TB, PORT, NONCE, Q, replay, ntp, unicast, score, stall, udp, samples, inspect as idle_check

MONITOR = """
  `define W dut.core.tx_path.store
  always @(posedge clk) if (!rst && `W.sfd_e)
    $display("X02 HEAD %0d %h %h %h %h %h %h %h", $time, `W.target_head, `W.outside,
             `W.late, `W.pending, `W.reject_w, `W.elapsed, `W.reply);
"""


def prepare(top, folder, phase, injection=old.INJECT):
    # Reuse the expiry monitor which permits bad_e and observes MAC bytes.
    positions.build(top, folder, True)
    clock = stall.CLOCK.replace('#8;', f'#{phase};') + injection + MONITOR
    tb = positions.replace_one(TB.read_text(), '  initial begin #8; forever #20 tx = !tx; end', clock)
    (folder/'tb.sv').write_text(tb.replace('dut.tsfd', 'dut.mii_tx.o_sfd'))
    subprocess.run(['iverilog', '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET', *replay.ordinary_flags(top),
                    '-DCHECK_METADATA', '-s', 'arty_channels_tb', '-s', 'observe', '-s', 'x02_watch',
                    '-o', 'sim', top, 'tb.sv', 'leap.sv', 'watch.sv'], cwd=folder, check=True, timeout=60)
    lines, _, _ = stall.simulate(folder, 'idle', 0, None)
    t2 = score._events(lines)['COMMIT'][1][-1] & score.MASK
    lines, plan, echoes = stall.simulate(folder, 'history', 0, t2)
    control = list(idle_check(lines, plan, echoes, 'history', 0))
    assert len(control) == 2 and control[1][2] == 'xleave'
    return lines


def cases(top, folder, phase, recheck):
    if recheck:
        reference = (folder/'history-0/run.log').read_text().splitlines()
        control = list(idle_check(reference, ['s6', 's6'], {}, 'history', 0))
        assert len(control) == 2 and control[1][2] == 'xleave'
    else:
        reference = prepare(top, folder, phase)
    ref = score._events(reference)
    cap = ref['CAP'][1][0]
    yield reference, reference, None, 0
    for at in [ref['COMMIT'][1][0] + 10, *range(cap-30, cap+11, 10)]:
        for sign in (-1, 1):
            if recheck:
                lines = (folder/f'{at}-{sign}.log').read_text().splitlines()
            else:
                lines = old.shifted(folder, at, sign)
            yield lines, reference, at, sign


def transport(ev, pins, skew, dropped):
    """Match every commit with the internal MAC, MII pins and terminal event."""
    mac = positions.mac_frames(ev, 0, 0)
    words = list(score._packets(ev['WORD'], True))
    n = len(mac)
    assert n == len(words) == len(pins) and ev['FINAL'][0][1:] == (n, n, 0)
    for name in 'COMMIT START LAST TAKE CAP HEAD'.split():
        assert len(ev[name]) == n, name
    for name in 'OK RETIRE SEND LAUNCH ACCEPT NET ACK'.split():
        assert len(ev[name]) == n-dropped, name
    for name in 'DROP EXPIRE BAD'.split():
        assert len(ev[name]) == dropped, name
    boot, = ev['BOOT'][0]

    def third_sys(t):
        return t + 30 - ((t-boot) % 10)

    delivered, symbols, complete = {}, [], []
    for j, (sfd, end, raw) in enumerate(mac):
        commit, wp, cookie = ev['COMMIT'][j]
        assert words[j] == (commit, raw, False)
        assert wp == j and commit < ev['START'][j][0] < sfd
        assert ev['TAKE'][j] == (sfd,) and pins[j][0] == sfd
        cap, now, fast, stamp = ev['CAP'][j]
        assert cap == third_sys(sfd) and now == fast and stamp == now-86
        assert abs(stamp-pins[j][1]-(skew if j == 1 else 0)) <= 1
        data = [v for byte in score.PREAMBLE+raw for v in (byte & 15, byte >> 4)]
        complete.extend(enumerate(data, sfd//40-15))
        reject = dropped and j == 1
        if reject:
            data = data[:18]
        symbols.extend((sfd+40*(k-15), nibble | 16 | (32 if k == 15 else 0))
                       for k, nibble in enumerate(data))
        symbols.append((sfd+40*(len(data)-15), 0))
        resolved = ev['LAST'][j][0] + 16*40
        assert cap < resolved < end
        if reject:
            assert ev['EXPIRE'] == [(cap,)] and ev['BAD'] == [(resolved,)]
            assert ev['DROP'] == [(third_sys(resolved), j, cookie)]
            continue
        k = len(delivered)
        assert ev['OK'][k] == (resolved, 15)
        assert ev['RETIRE'][k] == (third_sys(resolved), j, cookie, stamp)
        for stage in 'SEND LAUNCH ACCEPT NET ACK'.split():
            assert ev[stage][k][1] == (cookie << 64) | stamp
        net, _, pair, tag, status = ev['NET'][k]
        assert net == ev['ACCEPT'][k][0]+20
        if cookie:
            assert tag == (1 << 11) | (cookie >> 64) and status == 0x1a
            assert pair == ((cookie & score.MASK) << 64) | stamp
        else:
            assert raw == mac[0][2] and raw[12:14] == b'\x08\x06' and not ev['HEAD'][j][-1]
        delivered[j] = net
    assert ev['TX'] == symbols, 'pin trace'
    frames = list(unicast(complete))
    assert len(frames) == 2
    return mac, frames, delivered


def inspect(lines, reference, at, sign, magnitude=Q, idle_limit_ns=5.13):
    ref = score._events(reference)
    ev = score._events(lines)
    pins = old.pins(lines)
    normal_sfd, normal_acc = old.pins(reference)[1]
    sfd, acc = pins[1]
    commit, _, identity = ev['COMMIT'][1]
    cap, _, _, stamp = ev['CAP'][1]
    assert ev['COMMIT'][1] == ref['COMMIT'][1] and ev['T3'][0] == ref['T3'][0]
    assert sfd == normal_sfd and cap == ref['CAP'][1][0]
    assert len(ev['T3']) == len(ev['DEC']) == 2 and not ev['CANCEL']
    assert [int(t) for t, *data in samples(lines, 'EV') if data == ['step']] == ([at] if sign else [])
    assert len(ev['EPOCH']) == 1+bool(sign) and ev['EPOCH'][0][0] < commit
    if sign:
        assert commit < at < ev['EPOCH'][1][0] < ev['DEC'][1][0]
        window = ('before_sfd' if at < sfd else 'before_capture' if at < cap
                  else 'at_capture' if at == cap else 'after_capture')
    else:
        window = 'control'
    delta = sign*magnitude
    dropped = int(bool(sign) and at < cap)
    skew = delta if window == 'before_capture' else 0
    assert acc == normal_acc + (delta if window == 'before_sfd' else 0)
    assert stamp == ref['CAP'][1][-1] + (delta if dropped else 0)
    mac, frames, delivered = transport(ev, pins, skew, dropped)
    rx = list(score._wire(ev['RX'], False))
    assert rx == list(score._wire(ref['RX'], False)) and len(rx) == 2
    assert len(mac) == 3+bool(sign) and mac[1][1] < rx[1][0]
    packets, replies = [], []
    for i, (family, ip) in enumerate(frames):
        j = 1 if not i else len(mac)-1
        assert family == 6 and (ip.dst, ip.src) == replay.HOSTS[6]
        assert ip.next_header == 17 and ip.payload[6:8] != bytes(2)
        segment = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        assert (segment.sport, segment.dport) == (123, PORT+i+1)
        pkt = ntp.NtpPacket.parse(segment.payload)
        assert pkt.extensions == replay.signature(segment.payload[:48], 1)
        assert (pkt.mode, pkt.vn) == (4, 4)
        hit = int(i == 1 and not sign)
        assert pkt.orig_ts == (stall.CLIENT_RX if hit else NONCE+i+1)
        assert pkt.recv_ts == ev['DEC'][i][5] != 0
        assert ev['T3'][i][1] == pkt.xmit_ts and ev['T3'][i][-1] == 2*hit
        t, end, raw = mac[j]
        packet = score._ntp(raw)
        cookie = ev['COMMIT'][j][-1]
        assert packet.identity() == (0, cookie >> 64, cookie & score.MASK)
        edge, now, _, captured = ev['CAP'][j]
        lower = (pkt.xmit_ts-343) & score.MASK
        elapsed = (now-lower) & score.MASK
        reject = dropped if i == 0 else 0
        assert (elapsed > 858) == bool(reject or hit)
        assert ev['HEAD'][j] == (edge, ((1-hit) << 64) | lower, int(elapsed > 858),
                                 0, 0, reject, elapsed, 1)
        replies.append(score.Reply(packet, ev['COMMIT'][j][0], t, end, delivered.get(j),
                                   captured, not reject))
        packets.append(pkt)
    a, b = packets
    first, second = samples(lines, 'BAR')
    assert first[1:] == ['0', '0000000000000000', '0', '1']
    assert (a.li, a.stratum) == (0, 2)
    assert abs(old.ns(a.xmit_ts-normal_acc)) < idle_limit_ns
    assert a.recv_ts == ev['DEC'][1][6] == identity & score.MASK
    pair = 0 if dropped else (a.recv_ts << 64) | stamp
    assert ev['ROW'][1][3] == pair
    assert ev['ROW'][1][1] & score.MASK == a.recv_ts
    if not dropped:
        assert delivered[1] < rx[1][0] and ev['NET'][1][1] == (identity << 64) | stamp
    if sign:
        assert (b.li, b.stratum) == (3, 16)
        assert second[1:] == ['1', f'{a.recv_ts:016x}', '0', '0']
        assert b.xmit_ts != stamp and abs(old.ns(b.xmit_ts-pins[-1][1])) < idle_limit_ns
    else:
        assert (b.li, b.stratum) == (0, 2)
        assert second[1:] == ['0', '0000000000000000', '1', '1']
        assert b.xmit_ts == stamp
    stats = Counter()
    score._history(ev, replies, stats)
    assert stats['hits'] == int(not sign)
    return (window, at-sfd if sign else '', cap-sfd, ev['EPOCH'][1][0]-sfd if sign else '',
            old.ns(a.xmit_ts-acc), old.ns(stamp-acc), dropped, int(pair != 0),
            int(not sign), old.ns(b.xmit_ts-(pins[-1][1] if sign else acc)), b.li, b.stratum)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--recheck', action='store_true', help='inspect existing logs only')
    args = parser.parse_args()
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(('phase_ns sign window step_after_sfd_ns cap_after_sfd_ns epoch_after_sfd_ns '
                  't3_pin_ns capture_pin_ns reject recorded next_xleave next_t3_reference_ns '
                  'li stratum').split())
    for phase in (8, 21):
        folder = args.work.resolve()/str(phase)
        for lines, ref, at, sign in cases(args.rtl.resolve(), folder, phase, args.recheck):
            out.writerow([phase, sign, *inspect(lines, ref, at, sign)])
            sys.stdout.flush()


if __name__ == '__main__':
    main()
