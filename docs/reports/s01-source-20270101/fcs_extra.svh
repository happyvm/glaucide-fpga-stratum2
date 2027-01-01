// The RX checker withholds one word. An open output implies at least
// two preceding non-terminal words were consumed from this same frame.
reg [1:0] received=0;
always @(posedge clk_net) begin
    if (rst_net) received<=0;
    else begin
        if (inp_ready) received<={received[0] && !inp_data[1],!inp_data[1]};
        assert (held==received[0]);
        assert (!emitting || received==3);
    end
end
