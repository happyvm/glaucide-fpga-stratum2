// SPDX-License-Identifier: Apache-2.0
// Guided cover only. A second ARP offer arrives while the first retires.
// One reply overtakes it, occupies the path past +352, then ARP transfers.
reg [8:0] cycle = 0;
always @(posedge clk_net) begin
  cycle <= cycle+1;
  assume (rst_net == (cycle==0));
  assume (!rst && track && !poll4 && !poll6 && !control4 && !control6);
  assume (meta_valid && meta_data==48 && req4_ready && req6_ready);
  assume (pay4_ready && pay6_ready);
  assume (reply_valid == (cycle>=4 && cycle<=15));
  assume (reply_data=={32'd0,4'hf,cycle==15,1'b0});
  assume (finished == (cycle==2));
  assume (arp == (cycle==1 || cycle==357));
  assume (offered == (cycle==0 ? 0 : 4));
  cover (cycle==357 && waiting && |(overtaken & controls));
end
