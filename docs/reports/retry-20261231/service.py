#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove the SFD timeout guard on the generated split client and TX observer."""
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(old)
    return text.replace(old, new)


def model(top, width):
    rtl = top.read_text()
    if rtl.count('.tx_period(tx_period)') != 2:
        raise ValueError('observer to client')
    def module(name):
        unit, = re.findall(r'^module arty_top_core_' + name + r'\(.*?(?=^endmodule)', rtl, re.M | re.S)
        return unit
    lat = module('lat')
    lat = once(lat, '  input rst_tx,', '  output tick,\n  output [18:0] progress,\n  input rst_tx,')
    lat = once(lat, '  wire tick;','')
    lat = once(lat, "  reg [18:0] progress = 19'h0;", '')
    lat = once(lat, 'output [18:0] progress,', 'output reg [18:0] progress = 0,')
    lat = once(lat, 'assign tick = (stable ^ prior);', 'assign tick = $anyseq;')
    if width != 19:
        lat = once(lat, "progress == 19'h7ffff", f"progress[{width-1}:0] == {width}'d{2**width-1}")
    client = once(module('client'), '  input tx_period,', '')
    return ('`undef FORMAL\n' + lat + 'endmodule\n' + client + 'wire tx_period;\n' +
            (HERE/'service.svh').read_text().replace('WIDTH', str(width)))


def run(work, text, mode, verdict='PASS'):
    # Guide only the two fault witnesses through a lost transmission.
    # No restriction on traffic, clock progress or reset in the proof.
    if mode == 'bmc' and work.name in ('retry', 'alias'):
        text = once(text, 'reg check_slot = 0;', """
reg [4:0] step = 0;
always @(posedge clk_net) begin
    step <= step + 1;
    assume (!rst_net && tick_ref && !stamp_present && !meta_valid);
    if (step > 0) begin
        assume (i == 0 && cs == 0 && k == 40 && pay4_ready && pay6_ready);
        assume (!changed && !rebase_n && !w_deny && !fail && !rotate);
        assume (!sc_dis_n && !sc_arm_n && !sc_fire_n && !sc_lkp_n);
        assume (s_en && f_out && dl_due);
        assume (st == (step == 1 ? 9 : step < 8 ? 1 : 0));
    end
end
reg check_slot = 0;""")
    work.mkdir(parents=True)
    (work/'test.sv').write_text(text)
    (work/'service.sby').write_text(f"""[options]
mode {mode}
depth {4 if mode == 'prove' else 26}
timeout 150
[engines]
smtbmc z3
[script]
read_verilog -formal -sv -noautowire test.sv
hierarchy -top arty_top_core_client
proc
delete -output arty_top_core_client/w:*
cutpoint arty_top_core_client/w:s_en arty_top_core_client/w:st arty_top_core_client/w:cs arty_top_core_client/w:k
cutpoint arty_top_core_client/w:sc_dis_n arty_top_core_client/w:sc_arm_n arty_top_core_client/w:sc_fire_n arty_top_core_client/w:sc_lkp_n
cutpoint arty_top_core_client/w:dl_due arty_top_core_client/w:f_out arty_top_core_client/w:changed arty_top_core_client/w:rebase_n
cutpoint arty_top_core_client/w:rotate arty_top_core_client/w:w_deny arty_top_core_client/w:hits arty_top_core_client/w:fail
opt_clean -purge
prep -top arty_top_core_client
[files]
test.sv
""")
    with (work/'run.log').open('w') as stream:
        result = subprocess.run(['sby', 'service.sby'], cwd=work, stdout=stream, stderr=subprocess.STDOUT)
    success = work/'service'/verdict
    if result.returncode != (0 if verdict == 'PASS' else 2) or not success.is_file():
        raise ValueError((work/'run.log').read_text()[-500:])
    if mode == 'cover' and success.read_text().count('reached cover statement') != 4:
        raise ValueError('lost witness')
    print(work.name, 'PASS' if verdict == 'PASS' else 'rejected', flush=True)


def main(top, work):
    run(work/'prove', model(top, 19), 'prove')
    small = model(top, 3)
    run(work/'cover', small, 'cover')
    small = model(top, 2)
    for name, old, new in [
        ('pause', 'if (tick) begin', "if (1'b1) begin"),
        ('early', 'tx_sampled & sample_mask', 'awaiting_tx & sample_mask'),
        ('step', 'rebasing & can_expire', 'rebasing'),
        ('retry', 'w_deny) | lost);', 'w_deny) | 0);'),
        ('alias', 'rotate | lost', 'rotate'),
    ]:
        run(work/name, once(small, old, new), 'bmc', 'FAIL')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
