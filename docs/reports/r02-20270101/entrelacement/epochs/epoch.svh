// SPDX-License-Identifier: Apache-2.0
reg previous_step=0;
reg [15:0] previous=0;
always @(posedge clk)
  if (rst) begin previous_step<=0; previous<=0; end
  else begin
    assert(epoch==previous);
    assert(snapshot[15:0]==epoch_w);
    assert(!epoch[15] || epoch_w[15]);
    assert(epoch[15] || epoch_w==epoch+{{15{1'b0}}, stepped});
    previous_step<=stepped;
    previous<=snapshot[15:0];
    cover(previous_step && stepped && epoch_w==2);
  end
endmodule
