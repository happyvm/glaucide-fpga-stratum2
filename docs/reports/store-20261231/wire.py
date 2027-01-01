#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Drive all three active Ethernet ports through the original generated instances."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import subprocess
import sys
import zlib
from full import DEBUG, HERE
from budget import BOUND_NS
from store import once


def assemble(top):
    rtl = top.read_text()
    parts, instances = [], []
    for name in ('tx_arb', 'eh_chan', 'ep_chan', 'eth_tx', 'ef_chan', 'word_tx_cross',
                 'fast_words_chan', 'tx_path', 'txf_chan', 'mii_tx'):
        instance, = re.findall(r'^  arty_top_[^\n]* '+name+r'\(\n.*?^  \);', rtl, re.M | re.S)
        instances.append(instance)
    for name, width in [('eh', 64), ('ep', 38), ('ef', 38), ('fast_words', 38), ('txf', 10)]:
        for end in ('rx', 'tx'):
            net = name+'_'+end
            parts.append(f'wire [{width-1}:0] {net}_data; wire {net}_valid, {net}_ready;')
    for i in range(4):
        for bus, width, signals in [('h', 64, ('head', 'request', 'grant')),
                                    ('p', 38, ('data', 'sending', 'take'))]:
            net = f'{bus}{i}_rx'
            parts.append(f'wire [{width-1}:0] {net}_data; wire {net}_valid, {net}_ready;')
            if i == 3:
                parts.append(f'assign {net}_data=0; assign {net}_valid=0;')
            else:
                parts.append(f'assign {net}_data={signals[0]}[{i}]; assign {net}_valid={signals[1]}[{i}];')
                parts.append(f'assign {signals[2]}[{i}]={net}_ready;')
    body = '\n'.join(parts+instances)
    for src, dst in [('tsfd','tx_sfd'), ('und','tx_underrun'), ('mute','tx_mute')]:
        body = once(body, f'({src})', f'({dst})')
    # Tie numbering depends on elaboration, including the RX hierarchy.
    # Require the production constant before binding the named bench switch.
    tie, = re.findall(r'\.real_time\((eth_tx_tie\d+)\)', body)
    if rtl.count(f"  assign {tie} = 1'b1;") != 1:
        raise ValueError(f"unexpected real_time driver: {tie}")
    body = once(body, f'.real_time({tie})', '.real_time(bench_real_time)')
    body = body.replace('(tx_frames_', '(txf_tx_')
    return once((HERE/'wire.sv').read_text(), '    // NETLIST', body)


def packet(i):
    n = 28 if i < 64 else 1500-i%8 if i%8 < 4 else 42+i%8
    frame = bytes.fromhex(f'0200000000{i:02x}020000aabbcc88b5')
    frame += bytes((13*i+29*j) & 255 for j in range(n))
    frame = frame.ljust(60, b'\0')
    return bytes.fromhex('55'*7+'d5')+frame+zlib.crc32(frame).to_bytes(4, 'little')


def simulate(job):
    exe, phase = job
    proc = subprocess.run(['vvp', exe, f'+phase={phase}'], capture_output=True,
                          text=True, timeout=90)
    if proc.returncode:
        raise ValueError(proc.stdout[-300:]+proc.stderr[-300:])
    grants, commits, bursts, resumes, blocks = [], [], [], [], []
    last = -1000
    for line in proc.stdout.splitlines():
        if line.startswith('$finish') or '$finish called' in line:
            continue
        tag, t, *data = line.split()
        t = int(t)
        if tag == 'G':
            port, ident = map(int, data)
            if (port, ident) != ((len(grants)+1)%3, len(grants)):
                raise ValueError(line)
            grants.append(t)
        elif tag == 'C':
            commits.append(t)
        elif tag == 'R':
            resumes.append(t)
        elif tag == 'B':
            blocks.append(t)
        elif tag == 'D':
            if t-last != 40:
                if t-last < 25*40:
                    raise ValueError('IFG')
                bursts.append((t, []))
            bursts[-1][1].append(int(data[0], 16))
            last = t
        else:
            raise ValueError(line)
    resume, = resumes
    blocked, = blocks
    if len(grants)!=96 or len(commits)!=91 or len(bursts)!=91 or sum(c<resume for c in commits)!=64:
        raise ValueError((len(grants), len(commits), len(bursts)))
    before, backlog, total, gaps, drain = [], [], [], [], []
    good = [i for i in range(96) if i not in (67, 69, 76, 83, 94)]
    for i, commit, (start, nibbles) in zip(good, commits, bursts):
        wire = bytes(lo+16*hi for lo, hi in zip(nibbles[::2], nibbles[1::2]))
        if len(nibbles)%2 or wire != packet(i) or not grants[i] < commit < start:
            raise ValueError((i, commit, start, wire[:22].hex(), wire[-4:].hex()))
        if total:
            gaps.append((start-end)//40-1)
        end = start+(len(nibbles)-1)*40
        before.append(commit-max(grants[i], resume) if commit>resume else 0)
        backlog.append(start+15*40-max(commit, resume))
        drain.append(end-max(commit, resume))
        total.append(end-max(grants[i], resume))
    if max(drain) > BOUND_NS:
        raise ValueError((phase, max(drain), BOUND_NS))
    return (phase, blocked, min(gaps), max(gaps), max(before), max(backlog), max(total), max(drain))


def main(top, work):
    work.mkdir(parents=True)
    tb = work/'wire.sv'
    tb.write_text(assemble(top))
    exe = work/'wire'
    subprocess.run(['iverilog', '-g2012', '-s', 'wire_service', '-o', exe, top, DEBUG, tb], check=True)
    print('phase_ns,full_cycles,min_ifg_tx,max_ifg_tx,max_grant_commit_ns,max_commit_sfd_ns,max_grant_fcs_ns,max_commit_fcs_ns')
    with ThreadPoolExecutor(4) as pool:
        for row in pool.map(simulate, [(exe, phase) for phase in range(40)]):
            print(*row, sep=',', flush=True)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
