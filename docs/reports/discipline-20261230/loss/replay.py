#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check generation integrity at the interface between client and discipline."""
from pathlib import Path
import argparse
import csv
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def build(top, work):
    rtl = top.read_text()
    tb = (HERE / 'loss.sv').read_text()
    source, = re.findall(
        r"^  wire \[379:0\] smp_tx_data;.*?^  arty_top_txhdl_chan_event [^\n]+ miss_chan\(\n.*?^  \);",
        rtl, re.M | re.S,
    )
    sync, = re.findall(r"^  arty_top_core_sync sync\(.*?^  \);", rtl, re.M | re.S)
    width = 1 + int(re.search(r"wire \[(\d+):0\] miss_tx_data;", source)[1])
    assert width in (2, 18, 19)
    (work / "tb.sv").write_text(
        tb.replace("// INSERT_CHANNELS", source).replace("// INSERT_SYNC", sync)
        .replace("LOSS_WIDTH", str(width))
    )
    subprocess.run(["iverilog", "-g2012", "-s", "loss", "-o", "sim", top, "tb.sv"], check=True, cwd=work)
    return width


# mode 0/3: push a loss then a sample, both waiting in the destination
#           queues when the filter becomes idle, same/different peer
# mode 1: sample before a loss in its generation
# mode 2: old loss consumed before the new sample is sent
# mode 4: loss of the next generation precedes that generation's first sample
CASES = (
    ('one', 0, 0, 1),
    ('two', 0, 1, 3),
    ('four', 0, 0x7ffb, 0x7fff),
    ('high_bit', 0, 0, 0x4000),
    ('other', 3, 5, 7),
    ('future', 4, 1, 3),
    ('same', 0, 0, 0),
    ('after', 1, 3, 7),
    ('before', 2, 1, 3),
    ('exhausted', 1, 0x7fff, 0x8000),
)
# Only the first PollMiss in each of these 19-bit scenarios carries bit 18.
WITHDRAWALS = (
    ('withdraw', 1, 3, 7),
    ('stale_withdraw', 0, 1, 3),
)
HEADER = ('case', 'peer', 'phase_ns', 'width', 'prior', 'current', 'source_m',
          'source_s', 'sink_m', 'sink_s', 'priority', 'emitted', 'reach_after',
          'valid_after_7', 'valid_after_8')


class StatMismatch(Exception):
    """Distinguish mismatched results from infrastructure and queue errors."""

    def __init__(self, actual, expected, message):
        super().__init__(message)
        self.actual = actual
        self.expected = expected


def run(work, width, case, peer, phase):
    name, mode, old, new = case
    withdraw = case in WITHDRAWALS
    proc = subprocess.run(
        ['vvp', 'sim', f'+prior={old}', f'+current={new}', f'+peer={peer}',
         f'+mode={mode}', f'+phase={phase}', f'+withdraw={int(withdraw)}'],
        cwd=work, text=True, timeout=15,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    if proc.returncode:
        raise RuntimeError(f'{name} {peer} {phase}\n{proc.stdout}')
    tags = ('source_s', 'source_m', 'sink_s', 'sink_m', 'priority', 'stat', 'done', 'loss_word')
    data = {tag: [] for tag in tags}
    for line in proc.stdout.splitlines():
        tag, *items = line.split()
        if tag in data:
            data[tag].append(tuple(map(int, items)))
    mismatch = f'{name} {peer} {phase}\n{proc.stdout}'
    assert len(data['done']) == 1, mismatch
    sample_tags = [(old, peer ^ 1), (new, peer)]
    miss_peer = peer ^ 2 if mode == 3 else peer
    miss_epoch = new if mode in (1, 4) else old
    epoch_at_drain = old if mode in (2, 4) else new
    trailing = [(new, peer)] * 8
    for side in ['source_s', 'sink_s']:
        assert [x[1:] for x in data[side]] == sample_tags, mismatch
    for side, epoch in [('source_m', miss_epoch), ('sink_m', epoch_at_drain)]:
        assert [x[1:] for x in data[side]] == [(epoch, miss_peer)] + trailing, mismatch
    mask = (1 << width) - 1
    words = [((tag << 2) | slot) & mask for _, tag, slot in data['source_m']]
    if withdraw:
        words[0] |= 1 << 18
    assert data['loss_word'] == [(word,) for word in words], mismatch
    out_m = data['source_m'][0][0]
    out_s = data['source_s'][1][0]
    in_m = data['sink_m'][0][0]
    in_s = data['sink_s'][1][0]
    assert (out_m < out_s) == (mode != 1), mismatch
    assert (in_m < in_s) == (mode in (2, 4)), mismatch
    priority = int(mode in (0, 1, 3))
    assert data['priority'] == ([(in_s,)] if priority else []), mismatch
    expected = [(old, peer ^ 1, 1, 1, 100 << 32)]
    exhausted = new >= 0x8000
    reach = int(not exhausted)
    t4 = (200 << 32) if reach else 0
    deliver = width == 2 or (miss_epoch == epoch_at_drain and miss_epoch < 0x8000)
    if in_m < in_s and deliver:
        expected.append((old, peer, 0, 0, 0))
    expected.append((new, peer, int(bool(reach)), reach, t4))
    if in_m > in_s and deliver:
        if miss_peer == peer:
            if withdraw:
                reach = t4 = 0
            else:
                reach <<= 1
            expected.append((new, peer, int(bool(reach)), reach, t4))
        else:
            expected.append((new, miss_peer, 0, 0, 0))
    reach_after = reach
    if width == 2 or not exhausted:
        for _ in range(8):
            reach = (reach << 1) & 255
            expected.append((new, peer, int(bool(reach)), reach, t4))
    actual = [x[1:] for x in data['stat']]
    if actual != expected:
        raise StatMismatch(actual, expected, mismatch)
    last_valid = [x[3] for x in data['stat'][-2:]] if not exhausted else ['-', '-']
    return [name, peer, phase, width, old, new, out_m, out_s, in_m, in_s, priority,
            len(expected), reach_after, *last_valid]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('--before', action='store_true', help='require the original 2-bit loss interface')
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator='\n')
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        width = build(args.rtl.resolve(), work)
        assert width in ((2,) if args.before else (18, 19)), width
        writer.writerow(HEADER)
        for case in CASES + (WITHDRAWALS if width == 19 else ()):
            for phase in [0, 15]:
                for peer in range(4):
                    writer.writerow(run(work, width, case, peer, phase))


if __name__ == '__main__':
    main()
