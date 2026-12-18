#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Prove the three cookie slices equivalent to a shift register updated
# only on accepted words. Input validity, data, aborts and FIFO pointers
# are arbitrary. This checks cookie capture at commit, not the CDC FIFO.
# Usage: bash tools/formal/tx_cookie.sh out/top/arty_top.v
set -euo pipefail
rtl=${1:?expected a generated split-clock arty_top.v}
work=$(mktemp -d)
trap 'rm -f "$work"/cookie.{v,ys,vcd}; rmdir "$work"' EXIT
sed -n '/^module arty_top_core_tx_path_store(/,/^endmodule$/p' "$rtl" |
    sed '/^endmodule$/d' > "$work/cookie.v"
cd "$work"
cat >> cookie.v <<'EOF'
  reg [63:0] reference = 0;
  wire [4:0] start_word = ip6 ? (ntp_request ? 25 : 23) : (ntp_request ? 20 : 18);
  always @(posedge clk) begin
    if (rst) reference <= 0;
    else if (wr) begin
      if (word_pos == start_word)     reference <= {48'b0, frames_data[21:6]};
      if (word_pos == start_word + 1) reference <= {reference[31:0], frames_data[37:6]};
      if (word_pos == start_word + 2) reference <= {reference[47:0], frames_data[37:22]};
    end
  end
  // Induction tracks only the slices already accepted in this frame.
  wire captured = word_pos <= start_word ? 1'b1 :
      word_pos == start_word + 1 ? cookie_hi == reference[15:0] :
      word_pos == start_word + 2 ? {cookie_hi, cookie_mid} == reference[47:0] :
      cookie == reference;
  wire [10:0] occupancy = wptr - rb;
  wire [6:0] tag_occupancy = cookie_wr - cookie_rd;
  (* keep *) wire cookie_ok = captured && word_pos <= 29
      && (full == (occupancy == 1024)) && (cookie_full == (tag_occupancy == 64))
      && (!commit || !ntp || (word_pos > start_word + 2 && cookie_data[63:0] == reference));
endmodule
EOF
cat > cookie.ys <<'EOF'
read_verilog -noautowire cookie.v
hierarchy -top arty_top_core_tx_path_store
proc
delete -output w:*
setattr -unset init w:wptr w:rb w:cookie_wr w:cookie_rd
cutpoint w:wptr w:rb w:cookie_wr w:cookie_rd
opt_clean -purge
opt -full
sat -verify -tempinduct -maxsteps 3 -prove cookie_ok 1 -timeout 60 -show cookie_ok,word_pos,frames_valid,frames_data,rst -dump_vcd cookie.vcd
EOF
yosys -s cookie.ys
