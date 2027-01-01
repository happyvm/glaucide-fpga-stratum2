// SPDX-License-Identifier: Apache-2.0
// Isolated scheduler only. Completions are concentrated at the end of the window.
  localparam integer NEW = @MAX@;
  localparam [4:0] ALL = NEW == 4 ? 5'b11101 : 5'b11111;
  integer round_no, offset;
  initial begin
    clear();
    request=0;
    repeat (NEW==4 ? 5 : 4) tick(ALL,0,0,0);
    if (NEW==4) tick(5'b01101,0,0,0);
    else tick(5'b00101,0,0,0);
    request=1;
    for (round_no=0; round_no<27-NEW; round_no=round_no+1) begin
      tick(ALL,0,0,0);
      if (debt != 27-round_no) $fatal(1,"initial credits");
      for (offset=1; offset<16383; offset=offset+1)
        tick(0,offset>=16382-NEW,1,0);
      tick(0,0,1,round_no==26-NEW);
    end
    if (taken!=1 || debt!=1) $fatal(1,"wrong final grant");
    $display("new=%0d accepted_after=%0d",NEW,edge_no-(NEW==4 ? 7 : 6));
    clear();
    // With only NEW finishes the state can repeat without serving the reply.
    request=0;
    tick(1,0,0,0);
    request=1;
    for (round_no=0; round_no<3; round_no=round_no+1) begin
      tick(ALL,0,0,0);
      for (offset=1; offset<=16383; offset=offset+1)
        tick(0,offset>=16383-NEW && offset<16383,1,0);
      if (taken || debt!=1 || mask || dut.poll_wait) $fatal(1,"no recurrence");
    end
    $display("new=%0d recurrent_debt=%0d accepted=%0d",NEW,debt,taken);
  end
endmodule
