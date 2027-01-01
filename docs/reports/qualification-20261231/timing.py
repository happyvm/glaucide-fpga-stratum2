#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate the compact SFD report set. Refuse changes that need human review."""
from pathlib import Path
import csv
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 't3-path-20261231'))
from measure import report, require

PERIODS = dict(clkout0_sys=10, clkout2_net=20, clkout1_25=40,
               clk_100=10, eth_ref_clk_fwd=40, eth_rx_clk=40, eth_tx_clk=40, mmcm_fb=10)
EXPECTED = {'False Path': (3, 5, 5), 'Clock Groups': (2, 74, 74), 'Multicycle Path': (0, 0, 0),
            'Max Delay': (0, 0, 0), 'Max Delay DPO': (0, 0, 0), 'Min Delay': (0, 0, 0)}


def verify(timing, exceptions, ignored, checks, drc, methodology, *, extra_gray=False,
           control_sets=None, reviewed_pdrc=None, block_trial=False, ram_inventory=None, r02=False, d1=False):
    clocks = re.findall(r'^\s*(\w+)\s+\{[0-9. ]+\}\s+([0-9.]+)\s+([0-9.]+)\s*$', timing, re.M)
    require(len(clocks) == len(PERIODS), 'clock count')
    require({c: (float(p), float(f)) for c, p, f in clocks} ==
            {c: (p, 1000/p) for c, p in PERIODS.items()}, 'clock periods')
    for clock in ('clkout0_sys', 'clkout2_net', 'clkout1_25'):
        blocks = [b for b in re.split(r'^  Path Group:\s+', timing, flags=re.M)[1:]
                  if b.split()[0] == clock and re.search(r'^  Path Type:\s+Hold ', b, re.M)]
        require(len(blocks) == 3, 'hold paths ' + clock)
        for b in blocks:
            require(re.findall(r'User Uncertainty\s+\(UU\):\s+(\S+)', b) == ['0.050ns'],
                    'hold uncertainty ' + clock)
    items = re.findall(r'^([A-Za-z ]+?) +([0-9]+) +([0-9]+) +([0-9]+) *$', exceptions, re.M)
    require(len(items) == len(EXPECTED) and
            {name: tuple(map(int, vals)) for name, *vals in items} == EXPECTED, 'exceptions')
    pairs = re.findall(r'^\d+ .+$', ignored, re.M)
    require(len(pairs) == 6 and all(row.rstrip().endswith('Non-existent path') for row in pairs),
            'ignored constraints')
    groups = re.findall(r'^\d+\. checking (\w+) \((\d+)\)', checks, re.M)
    require(len(set(groups)) == 12 and {k: v for k, v in groups if v != '0'} ==
            {'no_input_delay': '1', 'no_output_delay': '5'}, 'timing checks')
    ports = re.findall(r'^[a-z]\w*$', checks, re.M)
    require(sorted(ports) == sorted('eth_mdio eth_mdio eth_rstn eth_mdc debug_uart_tx eth_ref_clk'.split()),
            'ports')
    alerts = {'PDRC-190': 7 if extra_gray else 3, 'SYNTH-6': 57, 'SYNTH-10': 4, 'TIMING-28': 3}
    if block_trial:
        # Only the reviewed four-FIFO BRAM placement has these additional warnings.
        banks = {'u6m': range(10), 'open6m': [4], 'n6m': range(9), 's6m': range(8)}
        expected_banks = {f'u_top/core/{k}_chan/mem_reg_{i}' for k, ids in banks.items() for i in ids}
        names = re.findall(r'^The timing for the instance (\S+), implemented as a RAM block,', methodology, re.M)
        require(len(names) == len(set(names)) == 57 + len(expected_banks) and
                {name for name in names if '_chan/' in name} == expected_banks, 'memory placement')
        alerts['SYNTH-6'] += len(expected_banks)
    if ram_inventory is not None:
        names = re.findall(r'^The timing for the instance (\S+), implemented as a RAM block,', methodology, re.M)
        require(not block_trial and sorted(names) == sorted(ram_inventory), 'RAM warning inventory')
        alerts['SYNTH-6'] = len(ram_inventory)
    # D1 colocates all seven monitored pairs. Prior R02 routes have one
    # separated pair. Both profiles must match their own TSV evidence.
    require(not d1 or r02, 'D1 requires the R02 diagnostic checks')
    expected_pdrc = 3 if d1 else 4
    if reviewed_pdrc is not None:
        # Three reset warnings remain in every reviewed placement.
        counts = (expected_pdrc,) if r02 else (3, 6, 7, 9)
        require(extra_gray and reviewed_pdrc in counts, 'unexpected placement inventory')
        alerts['PDRC-190'] = reviewed_pdrc
    if control_sets is not None:
        # Only for a separately reviewed placement. Default runs reject ULMTCS-1.
        alerts['ULMTCS-1'] = 1
        counts = re.findall(r'^This design uses (\d+) control sets ', methodology, re.M)
        require(counts == [str(control_sets)], 'control set count')
    inventory = {'CFGBVS-1': 1, 'DPIP-1': 3, 'DPOP-1': 3, 'DPOP-2': 5}
    if r02:
        import runpy
        require(reviewed_pdrc == expected_pdrc, 'R02 synchronizer review required')
        check = runpy.run_path(str(Path(__file__).resolve().parents[1]/'r02-20270101/diagnostics.py'))
        check['check_outputs'](drc)
        inventory['RTSTAT-10'] = 1
    for text, expected in [(drc, inventory), (methodology, alerts)]:
        rows = re.findall(r'^\| (\S+-\d+)\s*\| ([^|]+)\|[^|]*\|\s*(\d+)\s*\|', text, re.M)
        require(len(rows) == len(expected) and all(sev.strip() == 'Warning' for _, sev, _ in rows)
                and {k: int(n) for k, _, n in rows} == expected, 'DRC or methodology drift')
    for domain in ('lock', 'rx', 'tx'):
        line, = [line for line in methodology.splitlines() if f'u_reset/u_{domain}/pending_reg[1]' in line]
        require(f'u_reset/u_{domain}/local_reset_reg[0]' in line, 'reset pairing')


def review_gray(route, directory, methodology, *, reference=None, sync_reference=None):
    """Match every extra PDRC-190 to measured links on this exact placement."""
    evidence = directory/'gray.tsv'
    if reference is None:
        reference = Path(__file__).resolve().parents[1]/'retry-20261231'/'gray.tsv'
    require(evidence.read_bytes() == reference.read_bytes(), 'review Gray path data')
    with evidence.open() as stream:
        rows = list(csv.DictReader(stream, delimiter='\t'))
    with (route/'reports/gray_registers.tsv').open() as stream:
        cells = {r['name']: r for r in csv.DictReader(stream, delimiter='\t')}

    def check_pair(row, first, second):
        require(row['clock'] == 'clkout1_25' and float(row['slack_ns']) >= 0, row)
        for name, site in ((first, row['first']), (second, row['second'])):
            require(cells[name]['location'] == site and cells[name]['clock'] == row['clock'], name)
        alerts = [line for line in methodology.splitlines() if first in line]
        if sync_reference is not None and row['first'] == row['second']:
            require(not alerts, 'unexpected same-site alert')
            return False
        require(len(alerts) == 1 and second in alerts[0] and row['first'] in alerts[0],
                'unreviewed synchronizer pair')
        return True

    separated = set()
    if sync_reference is not None:
        sync = directory.parent/'sync.tsv'
        require(sync.read_bytes() == sync_reference.read_bytes(), 'review synchronizer data')
        with sync.open() as stream:
            links = list(csv.DictReader(stream, delimiter='\t'))
        pairs = ('misses/req', 'samples/req', 'status_cross/ack')
        require(len(links) == 6 and {(r['pair'], r['analysis']) for r in links} ==
                {(p, a) for p in pairs for a in ('min', 'max')}, 'synchronizer inventory')
        for row in links:
            first, second = [f"u_top/core/sync/{row['pair']}{i}_reg" for i in (1, 2)]
            if check_pair(row, first, second):
                separated.add(first)
    require(len(rows) == 8 and {(r['bit'], r['analysis']) for r in rows} ==
            {(str(i), a) for i in range(4) for a in ('min', 'max')}, 'Gray path inventory')
    for row in rows:
        bit, mode = row['bit'], row['analysis']
        first, second = [f'u_top/core/command_cross/rgray_w{s}_reg[{bit}]' for s in (1, 2)]
        if check_pair(row, first, second):
            separated.add(first)
        text = (directory/f'bit{bit}_{mode}.rpt').read_text()
        for label, value in (('Source', first+'/C'), ('Destination', second+'/D'), ('Logic Levels', '0')):
            require(re.search(r'^  '+label+r':\s+'+re.escape(value)+r'\s*$', text, re.M), label)
        require(re.search(r'^Slack \(MET\) :\s+'+re.escape(row['slack_ns'])+r'ns ', text, re.M), row)
        kind = 'Hold' if mode == 'min' else 'Setup'
        require(re.search(r'^  Path Type:\s+'+kind+r' ', text, re.M), 'Gray timing corner')
        require(re.search(r'^  Data Path Delay:\s+'+re.escape(row['data_ns'])+r'ns ', text, re.M), row)
        if mode == 'min':
            require(re.search(r'Clock Uncertainty:\s+0\.050ns', text), 'Gray hold uncertainty')
    if sync_reference is not None:
        return 3 + len(separated)  # Three reset pairs are checked separately in verify().


def main(route, paths, gray=None, *, reference=None, control_sets=None, sync_reference=None,
         block_trial=False, ram_inventory=None, r02=False, d1=False):
    metrics = {row[0]: row[1] for row in report(route, paths)}
    folder = route / 'reports'
    texts = [f.read_text() for f in (folder/'timing_hold50.rpt', paths/'exceptions.rpt',
             paths/'ignored.rpt', paths/'check.rpt', folder/'bitstream_checks.rpt', paths/'methodology.rpt')]
    pdrc = None
    if gray is not None:
        pdrc = review_gray(route, gray, texts[-1], reference=reference, sync_reference=sync_reference)
    options = dict(extra_gray=gray is not None, control_sets=control_sets, reviewed_pdrc=pdrc,
                   block_trial=block_trial, ram_inventory=ram_inventory, r02=r02, d1=d1)
    verify(*texts, **options)
    controls = [
        (0, '0.050ns', '0.000ns'), (0, '100.000', '90.000'), (1, 'False Path', 'New Path'),
        (2, 'Non-existent path', 'Unknown'), (3, 'eth_rstn', 'unexpected'),
        (4, 'DPIP-1', 'NEW-9'), (5, 'PDRC-190', 'NEW-1')]
    if ram_inventory is not None:
        controls.append((5, ram_inventory[-1] + ',', 'unexpected_bank,'))
    for i, original, changed in controls:
        variant = texts.copy()
        variant[i] = texts[i].replace(original, changed)
        try:
            verify(*variant, **options)
        except ValueError:
            continue
        raise RuntimeError(f'unnoticed drift in {original}')
    warnings = 64 + (pdrc or (7 if gray else 3)) + int(control_sets is not None) + (28 if block_trial else 0)
    if ram_inventory is not None:
        warnings += len(ram_inventory) - 57
    print(f'PASS 8 clocks, 9 hold paths, exceptions, {12+int(r02)} DRC and {warnings} methodology warnings, {len(controls)} controls')
    print(*(f'{key}={metrics[key]}' for key in ('nets', 'setup', 'hold', 'cdc_safe')))


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
