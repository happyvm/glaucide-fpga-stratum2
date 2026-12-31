#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay 36 cases and limit the v8 to v9 changes to the expected 13 decisions."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1] / 'tx-deadline-20261230'
sys.path[:0] = [str(OLD/'repeated'), str(OLD/'interval')]
from window import CASES as WINDOW, bench, build_v8
from deadline import NTP, check
from limits import PATTERNS as EDGES

# Keep the 26 scenarios with their original clocks. The mask is extended
# for a pause on a previous frame after the server already emits T3.
bench.CLOCK = bench.replace_one(bench.CLOCK, "reg [63:0] steps;", "reg [255:0] steps;")
bench.CLOCK = bench.replace_one(bench.CLOCK, "pos < 64", "pos < 256")
bench.CASES.update(EDGES)
for name, (target, prior, positions, ns) in WINDOW.items():
    bench.CASES[name] = ([prior], positions, ns)

EXTRA = (*EDGES, *WINDOW)
ORDER = (*EXTRA, *(name for name in bench.CASES if name not in EXTRA))


TARGETS = """
  always @(posedge `TBX.clk) if (!`TBX.rst) begin
    if (`FX.commit)
      $display("X02 TAG %0d %h %h %h", $time, `FX.classic, `FX.timestamp, `FX.lower);
    if (`FX.sfd_e)
      $display("X02 TARGET %0d %h %h %h %h", $time, `FX.target_head, `FX.elapsed, `FX.outside, `FX.missed);
  end
"""


def build(top, folder, phase):
    original = bench.OBSERVER
    try:
        bench.OBSERVER += TARGETS
        build_v8(top, folder, phase)
    finally:
        bench.OBSERVER = original


def reference(folder, phase, case, run):
    """Use a v7 control on ten cases and a v8 oracle on all 36."""
    controls = None
    if case in EXTRA:
        if run:
            baseline = bench.simulate(folder / 'v7' / str(phase), case)
        else:
            baseline = (folder/'v8'/'compare'/f'base-{phase}'/f'{case}.log').read_text().splitlines()
        controls = list(bench.inspect(baseline, case, phase))
        assert all(r['status'] == 'ok' for r in controls)
    if run:
        previous = bench.simulate(folder/'v8'/str(phase), case)
    else:
        directory = folder/'v8'/'interval' if case in WINDOW else folder/'mix'/'candidate'
        previous = (directory/str(phase)/f'{case}.log').read_text().splitlines()
    rows = check(previous, case, phase, controls)
    return controls, bench.score._events(previous), rows


def expected(phase, case):
    if case in WINDOW:
        return [WINDOW[case][0]], []
    if case == 'edge80' and phase == 21:
        return [4, 11], []
    if case == 'edge90':
        return [], [1, 4, 8, 11] if phase == 8 else [1]
    return [], []


def targets(ev):
    """Check all commits and reads against T3 decoded from accepted bytes."""
    mask = (1 << 64)-1
    packets = list(bench.score._packets(ev['WORD'], True))
    assert len(ev['TAG']) == len(ev['TARGET']) == len(packets) == 23
    for j, (commit, raw, aborted) in enumerate(packets):
        at, classic, timestamp, lower = ev['TAG'][j]
        captured, head, elapsed, outside, missed = ev['TARGET'][j]
        cap, now, fast, stamp = ev['CAP'][j]
        decision, _, _, late, pending, reject = ev['DELTA'][j]
        assert not aborted and at == commit and cap == captured == decision
        assert lower == (timestamp-343) & mask
        assert head == (classic << 64) | lower
        assert elapsed == (fast-lower) & mask and outside == (elapsed > 858)
        assert missed == (outside if classic else late)
        assert classic == int(j in NTP)
        if classic:
            pkt = bench.score._ntp(raw)
            assert pkt.mode == 4 and timestamp == pkt.times[2]
            error = ((stamp-timestamp+(1 << 63)) & mask) - (1 << 63)
            assert outside == (abs(error) > 429)
            assert reject == bool(pending or outside)
        else:
            assert not reject


def invariants(ev, rows, phase, case, tagged):
    """Preserve exact event times and MAC data, except the expected decisions."""
    # The 32 data bits are followed by keep, last, error. Only data[0]
    # outside keep=1100 may change. After a classic reply the FCS unit can
    # also tag an NA, whose packet classifier must never arm the comparator.
    index = marked = 0
    words = []
    for t, value, flags in ev['WORD']:
        if flags == 2:
            if index in NTP:
                assert value & 0x7f == (0x72 if tagged else 0x32), ('keep or flag', index, value)
                marked += 1
                value &= ~64
            elif index and bench.PLAN[index-1] == 'ns':
                assert (value >> 2) & 15 == 12
                value &= ~64
            index += 1
        words.append((t, value, flags))
    assert index == 23 and marked == 10
    stages = ('EDGE RX HOLD RESUME META ROUTE READY GRANT FCS COMMIT START OPEN '
              'BYTE LAST TAKE CAP QUARANTINE FINAL')
    records = {name: ev[name] for name in stages.split()}
    records['WORD'] = words
    removed, restored = expected(phase, case)
    changed = set(removed + restored)
    # Only the expected disposition changes can alter the result events.
    for event, stream in [('RETIRE', ('RETIRE', 'OK', 'SEND', 'LAUNCH', 'ACCEPT', 'NET', 'ACK')),
                          ('DROP', ('BAD', 'EXPIRE', 'DROP'))]:
        for name in stream:
            records[name] = [ev[name][i] for i, record in enumerate(ev[event]) if record[1] not in changed]
    fields = 'index token t3_out_ns first_word_ns commit_ns internal_sfd_ns drift_cycles pending internal_error_ns'
    records['TIMES'] = [[r[k] for k in fields.split()] for r in rows]
    records['PINS'] = [[r['visible_nibbles'], r['expire_ns'], r['confirmed_ns']]
                       for r in rows if r['index'] not in changed]
    return records


def digest(records):
    canonical = json.dumps(records, sort_keys=True, separators=(',', ':')).encode('ascii')
    return hashlib.sha256(canonical).hexdigest()


def freeze(phase, case, source):
    controls, old, baseline = source
    signature = digest(invariants(old, baseline, phase, case, False))
    dropped = ' '.join(str(r['index']) for r in baseline if r['v8'] == 'drop')
    manifest = dict(phase_ns=phase, case=case, dropped=dropped, sha256=signature)
    witnesses = []
    fields = 'token source_ns admit_ns t3_out_ns grant_ns fcs_ns commit_ns internal_sfd_ns status t3_pin_ns'
    for i, r in enumerate(controls or [], 1):
        witnesses.append(dict(phase_ns=phase, case=case, index=i, **{k: r[k] for k in fields.split()}))
    return manifest, witnesses


def frozen():
    cases = {}
    with (HERE/'v8.csv').open() as stream:
        for record in csv.DictReader(stream):
            phase, case = int(record['phase_ns']), record['case']
            assert (phase, case) not in cases
            cases[phase, case] = ([], record)
    with (HERE/'v7.csv').open() as stream:
        for record in csv.DictReader(stream):
            phase, case = int(record['phase_ns']), record['case']
            controls, _ = cases[phase, case]
            assert case in EXTRA and int(record['index']) == len(controls)+1
            controls.append(record)
    assert len(cases) == 36
    for (_, case), (controls, _) in cases.items():
        assert len(controls) == (22 if case in EXTRA else 0)
    return cases


def compare(lines, phase, case, controls, manifest):
    prior_drops = set(map(int, manifest['dropped'].split()))
    current = bench.score._events(lines)
    rows = check(lines, case, phase, controls, absolute=True)
    targets(current)
    assert digest(invariants(current, rows, phase, case, True)) == manifest['sha256'], (phase, case)
    removed, restored, changes = [], [], []
    errors = []
    for row in rows:
        i = row['index']
        was_sent = i not in prior_drops
        sent = row['v8'] == 'ok'  # historical checker calls the current design v8
        delta = row['internal_error_ns']
        assert sent == (abs(delta) <= 100), ('accuracy', phase, case, i, delta, sent)
        if sent:
            errors.append(abs(delta))
        if sent == was_sent:
            continue
        if sent:
            restored.append(i)
        else:
            removed.append(i)
        changes.append(dict(phase_ns=phase, case=case, index=i, token=row['token'],
                            drift_cycles=row['drift_cycles'], internal_error_ns=delta,
                            v8='ok' if was_sent else 'drop', v9=row['v8'], visible_nibbles=row['visible_nibbles'],
                            sfd_ns=row['internal_sfd_ns'], confirmed_ns=row['confirmed_ns']))
    assert len(rows) == 10
    assert (removed, restored) == expected(phase, case), (phase, case, removed, restored)
    assert len(current['RETIRE']) == 13 + len(errors)  # 12 neighbours and the boot ARP
    if case in WINDOW:
        target = WINDOW[case][0]
        row, = [r for r in rows if r['index'] == target]
        assert row['t3_out_ns'] < current['HOLD'][0][0] < current['RESUME'][-1][0] < row['first_word_ns']
    assert all(r['confirmed_ns'] is not None and abs(r['t3_pin_ns']) <= 50 for r in rows[-2:])
    summary = dict(phase_ns=phase, case=case, v8_sent=10-len(prior_drops),
                   v9_sent=len(errors), removed=len(removed), restored=len(restored),
                   max_kept_ns=max(errors), recovery_ns=max(abs(r['t3_pin_ns']) for r in rows[-2:]))
    return summary, changes


def write_csv(stream, rows):
    writer = csv.DictWriter(stream, list(rows[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--logs', type=Path, help='previous out/tx-deadline-20261230 directory')
    source.add_argument('--reference', type=Path, nargs=2, metavar=('V7', 'V8'), help='regenerate controls')
    args = parser.parse_args()
    work = args.work.resolve()
    folder = args.logs.resolve() if args.logs else work
    known = None if args.logs or args.reference else frozen()
    summaries, witnesses, results, changes = [], [], [], []
    for phase in (8, 21):
        if args.reference:
            v7, v8 = args.reference
            bench.build(v7.resolve(), folder/'v7'/str(phase), phase)
            build_v8(v8.resolve(), folder/'v8'/str(phase), phase)
        run = work/'v9'/str(phase)
        build(args.rtl.resolve(), run, phase)
        for case in ORDER:
            if known is None:
                old = reference(folder, phase, case, args.reference is not None)
                manifest, entries = freeze(phase, case, old)
                summaries.append(manifest)
                witnesses.extend(entries)
                controls = old[0]
            else:
                controls, manifest = known[phase, case]
            summary, modified = compare(bench.simulate(run, case), phase, case, controls or None, manifest)
            results.append(summary)
            changes.extend(modified)
    assert len(results) == 36 and len(changes) == 13
    assert sum(r['removed'] for r in results) == 8 and sum(r['restored'] for r in results) == 5
    if known is None:
        for name, rows in [('v7.csv', witnesses), ('v8.csv', summaries)]:
            with (work/name).open('w') as stream:
                write_csv(stream, rows)
    with (work/'changes.csv').open('w') as stream:
        write_csv(stream, changes)
    write_csv(sys.stdout, results)


if __name__ == '__main__':
    main()
