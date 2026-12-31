#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the SFD servo's registered response to accepted clock estimates."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

OBSERVE = """
    wire [63:0] magnitude = sel_data[489] ? -sel_data[489:426] : sel_data[489:426];
    wire excessive = magnitude > (64'd1000 << 32);
    wire adjust = magnitude > 64'd549755814;
    reg alarm, recover, launch, reject;
    always @(posedge clk_sync) begin
        alarm <= !rst_sync && ev && state != 0 && excessive;
        recover <= !rst_sync && ev && state == 5 && !adjust;
        launch <= !rst_sync && ev && state == 0 && adjust;
        reject <= ev && state != 0 && excessive && proc;
    end
    (* keep *) wire checked = !reject && step_en == launch &&
        (!alarm || (state == 5 && !synced && !step_en)) &&
        (!recover || (state == 4 && !step_en));
endmodule
"""
SCRIPT = """
read_verilog -sv -noautowire servo.sv
hierarchy -top arty_top_core_sync_engine_servo
proc
delete -output w:*
setattr -unset init w:*
opt_clean -purge
opt -full
sat -timeout 50 -seq 2 -prove-skip 1 -prove checked 1
"""


def main(top):
    rtl, = re.findall(r'^module arty_top_core_sync_engine_servo\(.*?(?=^endmodule$)', top.read_text(), re.M | re.S)
    with tempfile.TemporaryDirectory() as work:
        for name, old, new in [
            ('reference', 'assign ev =', 'assign ev ='),
            ('state', "huge ? 3'b101", "huge ? 3'b100"),
            ('recover', "sp ? 3'b100", "sp ? 3'b101"),
            ('cold', 'ev & nset) & big', 'ev & nset) & huge'),
            ('alarm', 'assign synced = o_synced;', "assign synced = o_synced | (st == 5);"),
        ]:
            if rtl.count(old) != 1:
                raise ValueError(old)
            (Path(work)/'servo.sv').write_text(rtl.replace(old, new) + OBSERVE)
            result = subprocess.run(['yosys', '-p', SCRIPT], cwd=work, text=True, timeout=80,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            expected = 'no model found: SUCCESS' if name == 'reference' else 'model found: FAIL'
            if result.returncode or 'SAT proof finished - ' + expected not in result.stdout:
                raise ValueError(result.stdout[-1000:])
            print(name, 'PASS' if name == 'reference' else 'rejected', flush=True)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
