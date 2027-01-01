// SPDX-License-Identifier: Apache-2.0
reg [31:0] previous_sec=0;
reg [31:0] last_boundary=0;
reg seen=0;
always @(posedge clk_sync)
  if (rst_sync) begin previous_sec<=0; last_boundary<=0; seen<=0; end
  else begin
    previous_sec<=seconds;
    if (due) begin last_boundary<=boundary; seen<=1; end
    assert(!armed || ((armed==1 || armed==2) && target!=previous_sec));
    assert(!armed || !seen || armed_boundary!=last_boundary);
    assert(seen==consumed && last_boundary==consumed_boundary);
    assert(!due || (!servo_pulse && (clock_li==1 || clock_li==2)
                   && seconds!=previous_sec && (!seen || boundary!=last_boundary)));
    assert(pulse==(due || servo_pulse));
    assert(leaps_valid==due && leaps_data==time_rw[15:0]);
    cover(due && clock_li==1);
    cover(due && clock_li==2);
    cover(due && seen && boundary!=last_boundary);
  end
endmodule
