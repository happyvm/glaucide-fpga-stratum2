// SPDX-License-Identifier: Apache-2.0
// From the first accepted word of a continuously available run of 64 B frames.
// The source may wait up to 20 TX edges after a last word for feedback.
    reg started = 0;
    reg [4:0] gap = 0;
    reg [9:0] tighter = 0;
    always @(posedge clk) begin
        if (rst) begin
            started <= 0;
            gap <= 0;
        end else begin
            if (enter) begin
                assume (word[5:2] == 15 && word[1] == (prefix == 60));
                gap <= word[1] ? 20 : 0;
                started <= 1;
            end else if (gap != 0) gap <= gap-1;
            assume (!started || gap!=0 || open || offer);
            assert (prefix<=60 && prefix[1:0]==0);
            assert (gap<=20 && (!open || !gap));
            assert (started || (idle && debt==count && !gap && !open && !octets));
            assert (!started || debt>=gap+3);
            assert (!(enter && word[1]) || (pending_sfd==0 && !sfd));
            assert (!follow || debt<=tighter);
            assert (!started || enter || debt>0);
            cover (started && !open && enter);
        end
        tighter <= started ? debt - 1 + (enter ? (8 + 16*(!open) + 24*word[1]) : 0)
                           : ((debt>0 ? debt-1 : 0)+(enter ? 26 : 0));
    end
endmodule
