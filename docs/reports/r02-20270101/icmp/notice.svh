// SPDX-License-Identifier: Apache-2.0
// Check the endpoint registers only change on a single accepted end.
// The ICMP checksum is validated in the producer, before the tap.
reg past = 0;
always @(posedge clk_net) begin
    past <= !rst_net;
    if (past && !rst_net) begin
        assert (notice == $past(deliver));
        assert (error_count == $past(error_count) + {15'd0,notice});
        if (!notice) begin
            assert ($stable(last_ports) && $stable(last_local) && $stable(last_remote));
            assert ($stable(last_kind) && $stable(last_info));
        end else begin
            assert ($past(beat[2] && beat[1] && beat[0]));
            assert ($past(index >= @PORT@));
            assert (last_kind==$past(kind) && last_info==$past(info));
            assert (last_local==$past(local_rw) && last_remote==$past(remote));
            assert (last_ports==$past(index==@PORT@ ? beat[38:7] : ports));
            assert (last_ports[31:16]==123 ||
                (last_ports[31:16]>=49152 && last_ports[15:0]==123));
            assert (index==0);
        end
        if (!$past(take)) begin
            assert ($stable(index) && $stable(candidate) && $stable(ports));
            assert ($stable(local_rw) && $stable(remote) && $stable(kind) && $stable(info));
        end
    end
    if (!rst_net && candidate && index>@PORT@)
        assert (ports[31:16]==123 || (ports[31:16]>=49152 && ports[15:0]==123));
    cover (notice && last_ports[31:16]==123);
    cover (notice && last_ports[31:16]>=49152);
end
endmodule
