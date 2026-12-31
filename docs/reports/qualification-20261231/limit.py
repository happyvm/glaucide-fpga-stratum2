#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check admission, timestamp gating and quota accounting on the actual split RTL."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

PROPERTY = """
    wire forbidden = m_sport == 0 || m_sport == 7 || m_sport == 13 ||
                     m_sport == 17 || m_sport == 19 || m_sport == 37;
    wire fresh_request = valid && !forbidden && !rx_stale && !tx_guard &&
                         !time_rw[15] && time_rw[15:0] == last_epoch;
    wire [15:0] used = rlq[47:16] != time_rw[95:64] ? 0 : rlq[15:0];
    wire debit = rate_limit != 0 && rate_limit > used;
    wire over = rate_limit != 0 && !debit;
    wire pass = rng_x[39:24] < leak;
    wire normal = fresh_request && (!over || pass);
    wire rate = fresh_request && over && !pass && kod_enable;
    wire [16:0] updated = {1'b0,used} + debit;
    (* keep *) wire checked =
        valid_w == (valid && !forbidden) &&
        cnt == used && !updated[16] && word_n == {time_rw[95:64],updated[15:0]} &&
        leaked == (over && pass) &&
        go_n == normal && go_k == rate && go == (normal || rate) &&
        !(go_n && go_k) &&
        (!go_k || (n_ra[127:126] == 3 && n_ra[119:112] == 0 &&
          n_ra[31:0] == 32'h52415445 && n_rb == {64'd0,org} && !xl_reply)) &&
        (!fresh_request || !kod_enable || go) &&
        (!over || !fresh_request || !kod_enable || go_k != go_n);
"""
CONTROLS = [
    ('threshold', 'cnt < rate_limit', 'cnt <= rate_limit'),
    ('debit', 'cnt + 16\'b0000000000000001', 'cnt'),
    ('window', 'rlq[47:16] == sec', 'rlq[47:16] != sec'),
    ('draw', 'rng_x[39:24] < leak', 'rng_x[39:24] <= leak'),
    ('guard', 'exhausted) | tx_guard', "exhausted) | 1'b0"),
    ('rate', 'assign go = (go_n | go_k);', 'assign go = go_n;'),
    ('alarm', 'assign alarm = (go_k | (~sync));', 'assign alarm = ~sync;'),
]
SCRIPT = """
read_verilog -noautowire server.v
hierarchy -top arty_top_core_server
proc
delete -output o:*
cutpoint t:$dff
opt_clean -purge
opt -full
memory_map
opt_clean -purge
sat -timeout 60 -prove checked 1
"""


def check(work, module, label):
    (work / 'server.v').write_text(module + PROPERTY + 'endmodule\n')
    proc = subprocess.run(['yosys', '-p', SCRIPT], cwd=work, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=100)
    expected = 'model found: FAIL' if label else 'no model found: SUCCESS'
    if proc.returncode or 'SAT proof finished - ' + expected not in proc.stdout:
        raise RuntimeError(proc.stdout[-1600:])
    print(label + ' rejected' if label else 'PASS decision and quota update', flush=True)


def main(path):
    top = path.read_text()
    module, = re.findall(r'^module arty_top_core_server\(.*?(?=^endmodule$)', top, re.S | re.M)
    for line in ['if ((done & valid_w)) begin\n        rl[bix] <= word_n;',
                 'rlq <= word_rd;', 'assign word_rd = rl[bix];',
                 'assign done = (is_wait & hash_ready);',
                 "st <= (go ? 3'b010 : 3'b000);"]:
        if module.count(line) != 1:
            raise ValueError(line)
    core, = re.findall(r'^module arty_top_core\(.*?^endmodule$', top, re.S | re.M)
    for port, expected in [('kod_enable', "1'b1"), ('leak', "16'b0001000000000000")]:
        wire, = re.findall(rf"\.{port}\((server_tie\d+)\)", core)
        if core.count(f"assign {wire} = {expected};") != 1:
            raise ValueError(port)
    if top.count("assign rate_limit = 16'b0000000000001000;") != 1:
        raise ValueError('rate_limit')
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp), module, '')
        for name, old, new in CONTROLS:
            if module.count(old) != 1:
                raise ValueError(old)
            check(Path(tmp), module.replace(old, new), name)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
