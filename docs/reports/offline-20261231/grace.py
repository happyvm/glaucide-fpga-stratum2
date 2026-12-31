#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove age limits of the experimental poll timeout guard, including lost stamps."""
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
PORTS = """
module grace(input clk_net, rst_net, observed_tick, input [3:0] awaiting_tx, retire, armed,
             input [1:0] slot);
wire [3:0] slot_bit = 4'b0001 << slot;
wire tx_pending = awaiting_tx[slot];
"""
MONITOR = """
localparam W = 1 << WIDTH;
(* anyconst *) reg [1:0] i;
reg [WIDTH-1:0] start = 0;
reg [WIDTH+1:0] age = 0;
wire enabled = awaiting_tx[i] && !retire[i] && !armed[i];
always @(posedge clk_net) begin
    if (rst_net) begin
        start <= 0;
        age <= 0;
    end else if (!enabled) begin
        start <= progress + observed_tick;
        age <= 0;
    end else if (observed_tick && age < 2*W) age <= age + 1;
    assert (age <= 2*W);
    if (!mature[i]) begin
        assert (age < 2*W);
        assert (age + start == {sampled[i],progress});
    end else begin
        assert (age > W && sampled[i]);
    end
    if (slot == i && awaiting_tx[i]) begin
        assert (!can_expire || age > W);
        assert (age < 2*W || can_expire);
    end
    cover (enabled && slot == i && can_expire && age == W+1);
    cover (enabled && slot == i && !can_expire && age == 2*W-1);
    cover (enabled && slot == i && can_expire && age == 2*W);
end
endmodule
"""


def check(work, width, mode, label, old=None, new=None):
    text = (HERE/'grace.svh').read_text()
    if old is not None:
        if text.count(old) != 1:
            raise ValueError(old)
        text = text.replace(old, new)
    text = text.replace('[18:0]', f'[{width-1}:0]')
    work.mkdir(parents=True)
    (work/'grace.sv').write_text(PORTS + text + MONITOR.replace('WIDTH', str(width)))
    (work/'grace.sby').write_text(f"""[options]
mode {mode}
depth {3 if mode == 'prove' else 22}
[engines]
smtbmc z3
[script]
read_verilog -formal -sv -noautowire grace.sv
prep -top grace
[files]
grace.sv
""")
    with (work/'run.log').open('w') as stream:
        proc = subprocess.run(['sby', 'grace.sby'], cwd=work, stdout=stream, stderr=subprocess.STDOUT, timeout=100)
    verdict = 'FAIL' if old else 'PASS'
    result = work/'grace'/verdict
    if proc.returncode != (2 if old else 0) or not result.exists():
        raise ValueError((work/'run.log').read_text()[-800:])
    if mode == 'cover' and result.read_text().count('reached cover statement') != 3:
        raise ValueError('missing cover statement')
    print(width, label, 'rejected' if old else 'PASS', flush=True)


def main(work):
    check(work/'bound', 19, 'prove', 'bound')
    check(work/'reach', 3, 'cover', 'reach')
    for label, src, dst in [
        ('early', 'sampled & {4{wrap}}', '{4{wrap}}'),
        ('frozen', 'if (observed_tick)', "if (1'b0)"),
        ('stale', 'mature <= keep_pending &', 'mature <='),
    ]:
        check(work/label, 3, 'bmc', label, src, dst)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
