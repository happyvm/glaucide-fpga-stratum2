// SPDX-License-Identifier: Apache-2.0
// Track distinct peer indices that have supplied a usable statistic since
// the last epoch change. Never rely on distinct IP addresses in this block.
reg [3:0] supplied=0;
wire [3:0] eligible={el3,el2,el1,el0};
wire [3:0] processed=s_dist ? ((4'b1<<ia)-4'b1) : 4'hf;
wire [2:0] total={2'b0,supplied[0]}+{2'b0,supplied[1]}
                +{2'b0,supplied[2]}+{2'b0,supplied[3]};
always @(posedge clk_sync) begin
  assume(n_en==4);
  if (rst_sync) supplied<=0;
  else begin
    if (take) supplied<=(advance ? 4'b0 : supplied) | (ps_ok ? (4'b1<<pk) : 0);
    assert((present & ~supplied)==0);
    assert(!(eligible & processed & ~supplied));
    assert(!s_fin1 || !(g0 || g1) || total>=3);
    assert(!ever || total>=3);
    assert(!ok || ever);
    assert(!selected_valid || !selected_data[492] || total>=3);
    assert(!selected_valid || selected_data[508:493]==epoch);
  end
end
endmodule
