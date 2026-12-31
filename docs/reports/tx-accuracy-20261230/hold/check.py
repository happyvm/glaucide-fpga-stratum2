#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Conditional lifetime of the classic-mode tag while replies are outstanding."""
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tx-expiry-20261230/store"))
import proof


def source(top):
    rtl = top.read_text()

    def module(name):
        unit, = re.findall(r"^module " + name + r"\b.*?^endmodule", rtl, re.M | re.S)
        return unit

    chan = module('arty_top_txhdl_chan')
    route = module('arty_top_core_route')
    server = module('arty_top_core_server')
    for line in [
        'if ((send_o & at40)) begin\n        classic_t3 <= ((~kod) & (~xl_used));',
        "assign at40 = (k == 7'h28);", "assign o_last = (k == (length - 7'h4));",
        "assign send_o = (is_out & reply_ready);", "assign reply_valid = send_o;",
        "assign compare_t3 = classic_t3;",
        "assign length = (signed_w ? 7'b1000100 : 7'b0110000);",
        "assign reply_data = {{{data_o, 4'b1111}, o_last}, abort};",
        "if (send_m) begin\n        st <= 3'b011;\n        k <= 7'b0000000;",
        "if (send_o) begin\n        k <= (k + 7'b0000100);",
        "if ((send_o & o_last)) begin\n        st <= 3'b000;",
    ]:
        assert server.count(line) == 1, line
    assert len(re.findall(r"^ +k <= ", server, re.M)) == 3
    assert len(re.findall(r"^ +classic_t3 <= ", server, re.M)) == 2
    core = module('arty_top_core')
    assert core.count('arty_top_txhdl_chan #(.W(38)) rp_chan(') == 1
    for port, instance in [('track', 'route'), ('real_time', 'eth_tx')]:
        wire, = re.findall(rf"\.{port}\(({instance}_tie\d+)\)", core)
        assert core.count(f"assign {wire} = 1'b1;") == 1, wire
    for side in ['tx', 'rx']:
        for field in ['data', 'valid', 'ready']:
            wire = f'rp_{side}_{field}'
            assert core.count(f'.reply_{field}({wire})') == 1
            assert core.count(f'.{side}_{field}({wire})') == 1
    assert core.count('.compare_t3(compare)') == 2
    assert core.count('.finished(finished)') == 2
    eth = module('arty_top_core_eth_tx')
    for line in ['.compare_t3(compare_t3)', '.real_time(real_time)', '.finished(finished)']:
        assert eth.count(line) == 1, line
    return '`undef FORMAL\n' + chan + '\n' + route + '\n' + (HERE / 'lifetime.svh').read_text()


def main():
    if not __debug__:
        raise SystemExit('Python assertions required')
    top, full, plain, work = map(lambda arg: Path(arg).resolve(), sys.argv[1:])
    code = source(top)
    assert source(full) == source(plain) == code
    for mode, engine, old, new in [
        ('prove', 'abc pdr', '', ''),
        ('cover', 'smtbmc z3', '', ''),
        ('admit_early', 'smtbmc z3',
         'assign take = (want & ((~track) | (empty & (~other))));',
         'assign take = (want & ((~track) | (~other)));'),
        ('early_last', 'smtbmc z3', 'long_reply ? 16 : 11', 'long_reply ? 16 : 8'),
        ('overwrite', 'smtbmc z3', 'if (at40) mode', 'if (at40 || pos == 0) mode'),
    ]:
        target = work / mode
        target.mkdir(parents=True, exist_ok=True)
        assert not old or code.count(old) == 1
        (target / 'stage.sv').write_text(code.replace(old, new) if old else code)
        (target / 'job.sby').write_text(f"""[options]
mode {'bmc' if old else mode}
depth 30
expect {'fail' if old else 'pass'}
[engines]
{engine}
[script]
read_verilog -formal -sv -noautowire stage.sv
prep -top lifetime -flatten
[files]
stage.sv
""")
        proof.run(target, mode, ['sby','-f','-j','1','job.sby'], timeout=720 if mode == 'prove' else 220)
        status = (target / 'job/status').read_text().split()[0]
        assert status == ('FAIL' if old else 'PASS')
        if mode == 'cover':
            assert (target / 'job/PASS').read_text().count('reached cover statement') == 6
        if old:
            assert (target / 'job/engine_0/trace.vcd').stat().st_size


if __name__ == '__main__':
    main()
