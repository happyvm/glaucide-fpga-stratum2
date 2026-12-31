#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""RFC 9769 section 2. Split the decision and the later timestamp mux."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'qualification-20261231'))
from limit import SCRIPT

CHECK = """
    wire [63:0] saved_tx = main_hit ? xl_stamps_q[63:0] : xl_old_tx_q;
    wire [63:0] delta = m_rxts - xl_floor;
    wire [63:0] since_barrier = xl_lookup - xl_barrier;
    wire repeated = xl_have_floor && (!delta || delta[63]);
    wire [63:0] span = m_rxts - xl_lookup;
    wire [63:0] response_t2 = kod ? kod_rx : m_rxts;
    (* keep *) wire checked =
        (!xl_reply || (xl_client_rx != org && xl_client_rx != 0 &&
          origin == xl_client_rx && xl_lookup != 0 && (main_hit || old_hit) &&
          previous_tx == saved_tx && saved_tx != m_rxts && vn == 4 &&
          span != 0 && span < (64'd2048 << 32) &&
          (!xl_barred || (since_barrier != 0 && !since_barrier[63])))) &&
        (!main_hit || (xl_rows_ready && xl_ctx_q[65] && xl_main_match &&
          xl_stamps_q[127:64] == xl_ctx_q[63:0] && xl_stamps_q[63:0] != 0)) &&
        (!old_hit || (xl_old_ctx_q[65] && xl_rows_ready && xl_old_match)) &&
        (!repeated || (!xl_reply && !save_ctx)) &&
        (!clock_step || (!xl_reply && !save_ctx)) &&
        (!consume || ((!main_hit || !ctx_data[65]) &&
                      (!old_hit || (discard_old && !old_data[65])))) &&
        (!xl_used || xl_from_old || !promote) &&
        (xl_used && !kod || (t3 != 0 && t3 != response_t2)) &&
        (!xl_used || kod || t3 == xl_t3);
"""

FAULTS = [
    ('main', 'assign previous_tx = (main_hit ?', 'assign previous_tx = (old_hit ?'),
    ('old', 'assign old_hit = ((xl_rows_ready & xl_old_ctx_q[65]) & xl_old_match);',
            'assign old_hit = xl_old_match;'),
    ('repeat', '(newer_d_1 != 64\'h0)', "1'b1"),
    ('expired', 'age < 64\'h80000000000', 'age <= 64\'h80000000000'),
    ('reuse', 'assign discard_old = (consume & old_hit);', "assign discard_old = 1'b0;"),
    ('equal', 'assign distinct_t3 = (at_or_before_rx ? replacement : t3p_w);',
              'assign distinct_t3 = t3p_w;'),
    ('alias', "assign kod_tx = (1 ? {kod_base, 2'b11}", "assign kod_tx = (1 ? {kod_base, 2'b10}"),
]


def main(top):
    rtl, = re.findall(r'^module arty_top_core_server\(.*?(?=^endmodule$)', top.read_text(), re.S | re.M)
    for line in ['if (((xl_initializing | save_ctx) | (consume & main_hit))) begin',
                 'if (((xl_initializing | promote) | discard_old)) begin',
                 'xl_used <= xl_reply;', 'xl_t3 <= previous_tx;', 'xl_barrier <= xl_floor;']:
        if rtl.count(line) != 1:
            raise ValueError(line)
    with tempfile.TemporaryDirectory() as work:
        for name, old, new in [('reference', 'module arty_top_core_server(', 'module arty_top_core_server(')] + FAULTS:
            if rtl.count(old) != 1:
                raise ValueError(old)
            model = rtl.replace(old, new) + CHECK + 'endmodule\n'
            (Path(work)/'server.v').write_text(model)
            proc = subprocess.run(['yosys', '-p', SCRIPT], cwd=work, text=True, timeout=100,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            expected = 'no model found: SUCCESS' if name == 'reference' else 'model found: FAIL'
            if proc.returncode or 'SAT proof finished - ' + expected not in proc.stdout:
                raise RuntimeError(proc.stdout[-1200:])
            print(name, 'PASS' if name == 'reference' else 'rejected', flush=True)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
