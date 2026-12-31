#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Step the actual split clock once near TX SFD and inspect the next request."""
import csv
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'stall'))
import launch
from launch import stall, score

INJECT = """
  integer step_at;
  initial if ($value$plusargs("step_at=%d",step_at)) begin
    // Drive the existing command input for one fast clock. The servo and
    // epoch channels see the clock's normal stepped indication.
    #(step_at-4);
    if (clk || rst || dut.core.step_en) $fatal(1, "bad step phase");
    if ($test$plusargs("negative"))
      force dut.core.step = 96'hffffffff0000000000000000;
    else
      force dut.core.step = 96'h000000010000000000000000;
    force dut.core.step_en = 1'b1;
    #10;
    release dut.core.step_en;
    release dut.core.step;
  end
  always @(posedge net) if (!rst && dut.core.server.done)
    $display("BAR %0d %b %h %b %b", $time, dut.core.server.xl_barred,
             dut.core.server.xl_barrier, dut.core.server.fresh, dut.core.synced);
"""


def prepare(top, folder, phase):
    old = stall.CLOCK
    try:
        stall.CLOCK = old + INJECT
        launch.build(top, folder, phase)
    finally:
        stall.CLOCK = old
    lines, _, _ = stall.simulate(folder, 'idle', 0, None)
    t2 = score._events(lines)['COMMIT'][1][-1] & score.MASK
    lines, plan, echoes = stall.simulate(folder, 'history', 0, t2)
    control = list(launch.inspect(lines, plan, echoes, 'history', 0))
    assert len(control) == 2 and control[1][2] == 'xleave'
    return lines


def shifted(folder, at, sign, extra_args=()):
    args = ['vvp', folder / 'sim', '+li=0', '+ticks=3000000', '+hold=0',
            '+capture', f'+step_at={at}']
    if sign == -1:
        args.append('+negative')
    args.extend(extra_args)
    log = folder / f'{at}-{sign}.log'
    with log.open('w') as stream:
        subprocess.run(args, cwd=folder / 'history-0', stdout=stream, stderr=subprocess.STDOUT,
                       check=True, timeout=120)
    return log.read_text().splitlines()


def pins(lines):
    return [(int(t), int(acc, 16)) for t, acc in launch.samples(lines, 'PIN')]


def ns(diff):
    return round(diff * 1e9 / launch.Q, 3)


def inspect(lines, reference, at, sign):
    ref = score._events(reference)
    ev = score._events(lines)
    assert [int(t) for t, *data in launch.samples(lines, 'EV') if data == ['step']] == [at]
    assert len(ev['EPOCH']) == 2 and ev['EPOCH'][1][0] > at
    assert len(ev['T3']) == len(ev['DEC']) == 2 and not ev['CANCEL']
    sfd, acc = pins(lines)[1]
    normal_sfd, normal_acc = pins(reference)[1]
    commit, _, identity = ev['COMMIT'][1]
    cap, _, _, stamp = ev['CAP'][1]
    assert commit < at and ev['COMMIT'][1] == ref['COMMIT'][1]
    assert sfd == normal_sfd and cap == ref['CAP'][1][0]
    assert ev['T3'][0] == ref['T3'][0]
    delta = sign * launch.Q
    assert acc == normal_acc + (delta if at < sfd else 0)
    # The system capture reads the pre-edge accumulator. At the capture
    # edge itself the step has not yet been applied to that sample.
    assert stamp == ref['CAP'][1][-1] + (delta if at < cap else 0)
    skew = delta if sfd < at < cap else 0
    assert abs(stamp - acc - skew) <= 1

    # Correct only the expected clock domain for the shared full-transport
    # oracle, keeping the raw pin sample in the output below.
    aligned = pins(lines)
    aligned[1] = (sfd, acc + skew)
    stop, = launch.samples(lines, 'HOLD')
    tx = launch.transport(ev, aligned, int(stop[0]), 0)
    rx = list(score._wire(ev['RX'], False))
    assert rx == list(score._wire(ref['RX'], False)) and len(rx) == 2
    frames = list(launch.unicast((int(t), int(v, 16)) for t, v in launch.samples(lines, 'TX')))
    assert len(frames) == 2
    packets = []
    for i, (family, ip) in enumerate(frames):
        assert family == 6 and (ip.dst, ip.src) == launch.replay.HOSTS[6]
        assert ip.next_header == 17 and ip.payload[6:8] != bytes(2)
        segment = launch.udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        assert (segment.sport, segment.dport) == (123, launch.PORT + i + 1)
        pkt = launch.ntp.NtpPacket.parse(segment.payload)
        assert pkt.extensions == launch.replay.signature(segment.payload[:48], 1)
        assert (pkt.mode, pkt.vn) == (4, 4)
        assert pkt.orig_ts == launch.NONCE + i + 1 and pkt.recv_ts != 0
        assert ev['T3'][i][1] == pkt.xmit_ts and ev['T3'][i][-1] == 0
        packets.append(pkt)
    a, b = packets
    assert (a.li, a.stratum, b.li, b.stratum) == (0, 2, 3, 16)
    assert a.recv_ts == identity & score.MASK
    assert score._ntp(tx[1][2]).times[2] == a.xmit_ts
    assert ev['NET'][1][0] < rx[1][0] and ev['NET'][1][1] == (identity << 64) | stamp
    assert ev['NET'][1][-1] & 2  # A completion is recorded, then excluded by its cookie.
    assert ev['DEC'][1][6] == a.recv_ts
    first, second = launch.samples(lines, 'BAR')
    assert first[1:] == ['0', '0000000000000000', '0', '1']
    assert second[1:] == ['1', f'{a.recv_ts:016x}', '0', '0']
    assert b.xmit_ts != stamp and abs(ns(b.xmit_ts-pins(lines)[-1][1])) < 100
    return (at-sfd, cap-sfd, ev['EPOCH'][1][0]-sfd, ns(a.xmit_ts-acc),
            ns(stamp-acc), ns(b.xmit_ts-pins(lines)[-1][1]), b.li, b.stratum)


def main():
    if not __debug__:
        raise SystemExit('Python assertions required')
    top = Path(sys.argv[1]).resolve()
    work = Path(sys.argv[2]).resolve()
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow('phase_ns sign step_after_sfd_ns cap_after_sfd_ns epoch_after_sfd_ns '
                 't3_pin_ns confirm_pin_ns following_t3_pin_ns li stratum'.split())
    for phase in (8, 21):
        folder = work / str(phase)
        control = prepare(top, folder, phase)
        ref = score._events(control)
        cap = ref['CAP'][1][0]
        for at in [ref['COMMIT'][1][0] + 10, *range(cap-30, cap+11, 10)]:
            for sign in (-1, 1):
                lines = shifted(folder, at, sign)
                out.writerow([phase, sign, *inspect(lines, control, at, sign)])
                sys.stdout.flush()


if __name__ == '__main__':
    main()
