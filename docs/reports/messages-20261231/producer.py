#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove complete declared NTP lengths across arbitrary stalls and clock steps."""
from pathlib import Path
import sys
from induction import HERE, free_memories, module, once, prove


def model(top, role):
    text = free_memories(module(top, 'arty_top_core_'+role))
    if role == 'client':
        for i in range(4):
            text = once(text, f'  input up{i}_v6,', '')
        modes = '(* anyconst *) reg [3:0] families, auth_modes;\n'
        modes += ''.join(f'wire up{i}_v6 = families[{i}];\n' for i in range(4))
        text = once(text, '\n);\n', '\n);\n'+modes)
        text = once(text, "assign cmac = (key_id != 32'h0);", 'assign cmac = auth_modes[ix];')
        text = '`define CLIENT\n'+text
    return once(text, 'endmodule', (HERE/'producer.svh').read_text())


def main(top, work):
    rtl = top.read_text()
    for role, cuts in [
        ('server','go key_read wire_id aes_state wire_tag hash_ready'),
        ('client','scan_ready sc_act pri authenticated auth unusable next_denied dd_s found give_up'),
    ]:
        text = model(rtl, role)
        prove(work/role/'reference', text, cuts=cuts,
              probes=['m_clear_end','m_signed_end','m_pause','m_clock'])
        faults = [
            ('skip', "k <= (k + 7'b0000100);", "k <= (k + 7'b0001000);"),
            ('round', "assign round_last = (aes_round == 4'ha);", "assign round_last = (aes_round == 4'h9);"),
        ]
        if role == 'server':
            faults += [('abort', 'assign abort = (o_last &', 'assign abort = (1 &'),
                       ('stall','assign send_o = (is_out & reply_ready);','assign send_o = is_out;')]
        else:
            faults += [('switch','assign pay6_valid = send_p6;', 'assign pay6_valid = send_p4;'),
                       ('end', "assign p_last = (k == (length - 7'h4));",
                        "assign p_last = (k == (length - 7'h8));")]
        for label, old, new in faults:
            prove(work/role/label, once(text, old, new), True, cuts)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
