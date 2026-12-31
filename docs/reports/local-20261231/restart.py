#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Combine the board reset and the generated commit crossing in one SBY job."""
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(old)
    return text.replace(old, new)


def build(top):
    source = top.read_text()
    i = source.index('module arty_top_core_tx_path_store(')
    store = source[i:source.index('endmodule', i)]
    store = once(store, '  input rst_tx,', '  input rx,')
    store = once(store, '  input rst,', '  input locked,')
    store = once(store, '  output mute\n);', '  output mute\n);\n  wire rst, rst_tx;')
    board = (HERE.parents[2]/'rtl/hdl/arty_reset.v').read_text()
    board = once(board, 'module arty_reset (', 'module arty_reset (\n  output wire observe_hold,')
    board = once(board, '  reg startup_hold = 1\'b1;', "  reg startup_hold = 1'b1;\n  assign observe_hold = startup_hold;")
    model = '`undef FORMAL\n' + board + store + (HERE/'restart.svh').read_text()
    config = (HERE.parent/'cdc-20261230/commit/commit.sby').read_text()
    config = once(config, 'cover: depth 42', 'cover: depth 780')
    config = once(config, 'read_verilog -formal -sv -noautowire stage.sv',
                  'cover: read_verilog -DREACH -formal -sv -noautowire stage.sv\n'
                  '~cover: read_verilog -formal -sv -noautowire stage.sv')
    config = once(config, 'proc\n', 'proc\nflatten\n')
    config = once(config, 'bmc: depth 25', 'bmc: depth 780')
    config = once(config, '~cover: read_verilog -formal -sv -noautowire stage.sv',
                  'prove: read_verilog -formal -sv -noautowire stage.sv\n'
                  'bmc: read_verilog -DREACH -formal -sv -noautowire stage.sv')
    return model, config


def verify(work, model, config, witnesses, faults):
    work.mkdir(parents=True)
    (work/'test.sby').write_text(config)
    (work/'stage.sv').write_text(model)
    for task in ('prove', 'cover'):
        with (work/f'{task}.log').open('w') as log:
            subprocess.run(['sby', '-f', 'test.sby', task], cwd=work, stdout=log,
                           stderr=subprocess.STDOUT, timeout=360, check=True)
        result = (work/('test_'+task)/'PASS').read_text()
        if task == 'cover' and result.count('reached cover statement') != witnesses:
            raise ValueError('lost witness')
        print(task, 'PASS', flush=True)
    for label, src, dst in faults:
        fault = once(model, src, dst)
        if label == 'wrong_pointer':
            fault = once(fault, "11'h123 :", "(f_tick < 346 ? 11'h123 : 11'h124) :")
        (work/'stage.sv').write_text(fault)
        with (work/f'{label}.log').open('w') as log:
            proc = subprocess.run(['sby', '-f', '-d', label, 'test.sby', 'bmc'], cwd=work,
                                  stdout=log, stderr=subprocess.STDOUT, timeout=160)
        if proc.returncode != 2 or not (work/label/'FAIL').exists():
            raise ValueError(label)
        print(label, 'rejected', flush=True)
    (work/'stage.sv').write_text(model)


def main(top, work):
    verify(work, *build(top), 3, [
        ('uncleared', '      cx <= 0;', '      cx <= cx;'),
        ('early', ' || !rx_ready || !tx_ready;', ' || !rx_ready;'),
        ('wrong_pointer', 'cpt <= cx;', 'cpt <= cptr;'),
    ])


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
