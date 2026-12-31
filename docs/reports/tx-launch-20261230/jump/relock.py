#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay the pre-step T2 after the real filter and servo accept new samples."""
from pathlib import Path
import csv
import io
import subprocess
import sys
import probe
from probe import launch, score, stall, pins, ns

FIXTURE = probe.HERE.parents[1] / 'tx-guard-20261230/recovery/recovery.svh'
RECOVERY = """
  reg [63:0] prior_t4;
  integer corrections=0, injections=0, steps=0;
  initial if ($test$plusargs("recover")) begin
    @(posedge dut.core.stepped);
    prior_t4=dut.core.time_rw[95:32];
    repeat (1300) @(negedge rx);
    if (dut.core.synced || dut.core.time_rw[15:0]!==2 || steps!=1)
      $fatal(1,"expected one step into alarm");
    if (dut.tx_en || dut.core.tx_path.store.pend || dut.core.tx_path.store.unres ||
        dut.core.stamp_tx_cross.pending || dut.core.net_st_rx_valid)
      $fatal(1,"overlap with traffic");
    if ($test$plusargs("advance")) begin
      // Compress two quiet seconds after a backwards step. Leave the new
      // generation unchanged. This tests old cookies with positive age.
      @(negedge clk);
      dut.core.clock.acc=dut.core.clock.acc + (96'd2 << 64);
      repeat (120) @(negedge rx);
    end
    majority(1);
    if (corrections || dut.core.synced) $fatal(1,"stale samples relocked");
    majority(2);
    if (injections!=32 || corrections!=1 || !dut.core.synced || dut.core.stratum!==2)
      $fatal(1,"failed to restore stratum 2");
    $display("LOCK %0d %0d %0d",$time,injections,corrections);
  end
  always @(posedge net) if (!rst && dut.core.server.done)
    $display("MATCH %0d %b %b %b %b %b %b %b %h", $time, dut.core.server.cache_ok,
             dut.core.server.matching, dut.core.server.monotonic, dut.core.server.clock_ok,
             dut.core.server.fresh,dut.core.server.xl_reply,dut.core.synced,dut.core.server.age);
"""


def prepare(top, folder, phase):
    source = FIXTURE.read_text()
    counters = source[source.index('  always @(posedge clk) if (!rst && dut.core.clock.step_en)'):
                      source.index('  initial begin\n      if ($test$plusargs("withdraw")')]
    samples = source[source.index('  reg [379:0] synthetic;'):source.index('  initial #1500000')]
    old = probe.INJECT
    try:
        probe.INJECT = old + RECOVERY + counters + samples
        return probe.prepare(top, folder, phase)
    finally:
        probe.INJECT = old


def simulate(folder, at, sign, advance, retry=0):
    args = ['vvp', folder / 'sim', '+li=0', '+ticks=3000000', '+hold=0',
            '+capture', '+recover', f'+step_at={at}']
    if sign == -1:
        args.append('+negative')
    if advance:
        args.append('+advance')
    work = folder / f'{at}-{sign}-{int(advance)}-{int(bool(retry))}'
    work.mkdir(exist_ok=True)
    data = (folder / 'history-0/mii.hex').read_text()
    # Ensure decision two follows both complete filter/servo campaigns.
    gap = '00\n' * 7500
    assert data.count(gap) == 1
    data = data.replace(gap, gap + '00\n' * 3000)
    if retry:
        src, dst = launch.replay.HOSTS[6]
        body = launch.ntp.NtpPacket(poll=6, precision=-24, orig_ts=retry,
            recv_ts=stall.CLIENT_RX+1, xmit_ts=launch.NONCE+3).build()
        segment = launch.udp.UdpDatagram(launch.PORT+3, 123,
            body+launch.replay.signature(body, 1)).build(src, dst)
        buf = io.StringIO()
        launch.replay.packet(buf, 6, src, dst, 17, segment)
        data += '00\n' * 1100 + buf.getvalue()
    (work / 'mii.hex').write_text(data)
    log = work / 'run.log'
    with log.open('w') as stream:
        subprocess.run(args, cwd=work, stdout=stream, stderr=subprocess.STDOUT,
                       check=True, timeout=120)
    return log.read_text().splitlines()


def inspect(lines, sign, advance, at):
    ev = score._events(lines)
    assert len(ev['EPOCH']) == 2 and len(ev['DEC']) == len(ev['T3']) == 3
    assert [int(t) for t, *data in launch.samples(lines, 'EV') if data == ['step']] == [at]
    lock, = launch.samples(lines, 'LOCK')
    assert lock[1:] == ['32', '1']
    assert [int(g) for _, g, _ in launch.samples(lines, 'SAMPLE')] == [1]*16 + [2]*16
    update, = launch.samples(lines, 'UPDATE')
    assert update[1] == '2' and int(update[2], 16) == 0
    rx = list(score._wire(ev['RX'], False))
    assert len(rx) == 3 and int(update[0]) < int(lock[0]) < rx[1][0]

    markers = pins(lines)
    first, acc = markers[1]
    assert first < at < ev['CAP'][1][0]
    corrected = list(markers)
    corrected[1] = (first, acc + sign*launch.Q)
    stop, = launch.samples(lines, 'HOLD')
    tx = launch.transport(ev, corrected, int(stop[0]), 0)
    candidate = ev['CAP'][1][-1]
    assert abs(candidate-acc-sign*launch.Q) <= 1
    assert ev['NET'][1][0] < int(lock[0]) and ev['NET'][1][-1] & 2
    cookie = ev['DEC'][0][5]
    assert cookie == ev['DEC'][1][6] == (ev['COMMIT'][1][-1] & score.MASK)
    assert ev['DEC'][1][5] == ev['DEC'][2][6]
    assert ev['T3'][1][2] == candidate and ev['T3'][1][1] != candidate
    assert launch.samples(lines, 'BAR')[1][1:] == ['1', f'{cookie:016x}', '0', '1']
    positive = sign > 0 or bool(advance)
    _, second, third = launch.samples(lines, 'MATCH')
    # cache_ok, matching, monotonic, clock_ok, fresh, xl_reply, synced
    assert second[1:8] == list('1111001' if positive else '1101001')
    assert third[1:8] == list('1111111' if positive else '1001001')
    assert [r[3] for r in ev['T3']] == [0, 0, 2 if positive else 0]
    ids = [i for i, (_, _, frame) in enumerate(tx)
           if (pkt := score._ntp(frame)) and pkt.mode == 4]
    assert len(ids) == 3 and ids[0] == 1
    assert ev['NET'][ids[1]][0] < rx[2][0]
    frames = list(launch.unicast((int(t), int(v, 16)) for t, v in launch.samples(lines, 'TX')))
    replies = [(family, ip) for family, ip in frames if family == 6 and ip.next_header == 17
               and ip.payload[:2] == bytes([0, 123])]
    assert len(replies) == 3
    errors = []
    for i, (_, ip) in enumerate(replies):
        assert (ip.dst, ip.src) == launch.replay.HOSTS[6]
        assert ip.payload[6:8] != bytes(2)
        segment = launch.udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        assert segment.dport == launch.PORT + i + 1
        pkt = launch.ntp.NtpPacket.parse(segment.payload)
        assert pkt.extensions == launch.replay.signature(segment.payload[:48], 1)
        assert (pkt.mode, pkt.vn, pkt.li, pkt.stratum) == (4, 4, 0, 2)
        assert pkt.recv_ts == ev['DEC'][i][5] and pkt.xmit_ts == ev['T3'][i][1]
        historic = positive and i == 2
        expected = stall.CLIENT_RX+1 if historic else launch.NONCE+i+1
        assert pkt.orig_ts == expected
        if historic:
            assert pkt.xmit_ts == ev['CAP'][ids[1]][-1]
        error = ns(pkt.xmit_ts - markers[ids[i-int(historic)]][1])
        assert abs(error) < 100
        errors.append(error)
    return (at-first, int(lock[0]), ns(candidate-acc), *second[2:4], second[6],
            third[6], errors[1], errors[2])


def main():
    if not __debug__:
        raise SystemExit('Python assertions required')
    top, work = map(lambda value: Path(value).resolve(), sys.argv[1:])
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow('phase_ns sign compressed_seconds step_after_sfd_ns relock_check_ns confirm_pin_ns '
                 'old_match monotonic hit2 hit3 t3_2_pin_ns t3_3_reference_ns'.split())
    for phase in (8, 21):
        folder = work / str(phase)
        control = prepare(top, folder, phase)
        at = score._events(control)['CAP'][1][0]-20
        for sign, advance in ((1, False), (-1, True), (-1, False)):
            prefix = simulate(folder, at, sign, advance)
            retry = score._events(prefix)['DEC'][1][5]
            lines = simulate(folder, at, sign, advance, retry)
            out.writerow([phase, sign, 2*int(advance), *inspect(lines, sign, advance, at)])
            sys.stdout.flush()


if __name__ == '__main__':
    main()
