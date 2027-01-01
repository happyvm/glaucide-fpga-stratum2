#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise the local servo-to-status timing contract and synthetic UART decode."""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]/'tools'/'ntpperf'))
from test_uart_load import Telemetry, line

SCRIPT = """
read_verilog -sv -noautowire test.sv
hierarchy -top response
proc
flatten
setattr -unset init w:*
opt_clean -purge
opt -full
sat -timeout 60 -seq 5 -prove-skip 4 -prove checked 1
"""


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(old)
    return text.replace(old, new)


def main(source, work):
    text = source.read_text()
    units = []
    for name in ('servo', 'state'):
        module, = re.findall(r'^module arty_top_core_sync_engine_'+name+r'\(.*?^endmodule$', text, re.DOTALL | re.MULTILINE)
        if name == 'servo':
            # The diagnostic can remain PANIC after the internal state
            # has changed. Classify the event at its actual point of
            # admission, even when SAT starts from arbitrary registers.
            condition = 'assign update = ev && st != 0;'
            indicator = 'panic_hold' if 'reg panic_hold ' in module else 'huge'
            module = once(module, 'input rst_sync,', 'output update, input rst_sync,')
            module = once(module, 'endmodule', condition + '\nendmodule')
        else:
            module = once(module, "input rst_sync,", "output good, input rst_sync,")
            module = once(module, "endmodule", "assign good = ok1;\nendmodule")
        units.append(module)
    for connection in ('.synced(ssync)', '.servo_synced(ssync)', '.corrected_at(corrected)',
                       'debug_servo_loss, debug_sync_loss, state_o, synced, ssync, debug_seen'):
        if connection not in text:
            raise ValueError(connection)
    widths = {re.search(r'input \[(\d+):0\] sel_data,', unit)[1] for unit in units}
    if widths not in ({"508"}, {"542"}, {"543"}):
        raise ValueError(widths)
    harness = (HERE/'panic.svh').read_text().replace('[508:0]', f'[{widths.pop()}:0]')
    model = '\n'.join(['`undef FORMAL', *units, harness])
    for name, old, new in [
        ('response', condition, condition),
        ('panic', indicator + " ? 3'b101", indicator + " ? 3'b100"),
        ('latency', 'o_ok <= p2_ok;', 'o_ok <= p1_ok;'),
        ('stale', 'servo_synced & fresh', "1'b1 & fresh"),
        ('leap', "o_vote : 2'b00) : 2'b11);", "o_vote : 2'b00) : 2'b00);"),
        ('level', "o_st : 8'b00010000", "o_st : 8'b00000010"),
    ]:
        stage = work/name
        stage.mkdir(parents=True)
        (stage/'test.sv').write_text(once(model, old, new))
        with (stage/'log').open('w') as stream:
            result = subprocess.run(['yosys', '-p', SCRIPT], cwd=stage, stdout=stream, stderr=subprocess.STDOUT, check=False)
        verdict = 'no model found: SUCCESS' if name == 'response' else 'model found: FAIL'
        log = (stage/'log').read_text()
        if result.returncode or 'SAT proof finished - '+verdict not in log:
            raise ValueError(log[-550:])
        print(name, 'PASS' if name == 'response' else 'rejected', flush=True)
    t = Telemetry()
    for seq, (state, servo, sync, count) in enumerate([(4, 1, 1, 0), (5, 0, 1, 1),
                                                       (5, 0, 0, 1), (4, 1, 1, 1), (5, 0, 0, 3)]):
        flags = (count << 26) | (state << 21) | (sync << 20) | (servo << 19)
        if not t.ingest(line(seq, flags=flags)):
            raise ValueError(seq)
        fields = t.metrics().splitlines()
        for key, value in [('servo_state', state), ('servo_synced', servo), ('synced', sync),
                           ('servo_loss_count_saturated', count)]:
            if f'glaucide_{key} {value}' not in fields:
                raise ValueError(key)
    print('5 synthetic snapshots PASS')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
