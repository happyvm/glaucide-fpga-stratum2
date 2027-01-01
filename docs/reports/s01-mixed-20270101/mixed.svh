// SPDX-License-Identifier: Apache-2.0
// Track a train of any valid Ethernet lengths. An idle input after the
// feedback allowance ends a train. No minimum rate between trains.
    reg train = 0;
    reg [4:0] gap = 0;
    reg [9:0] limit_next = 0;
    wire kept = open || offer || gap!=0;
    wire [9:0] charge = 2*size(word) + (word[1] ? 24 : 0) +
                        (open ? 0 : train ? 16 : 18);
    always @(posedge clk) begin
        if (rst) begin
            train <= 0;
            gap <= 0;
        end else begin
            train <= enter || (train && kept);
            if (enter) gap <= word[1] ? 20 : 0;
            else if (gap != 0) gap <= gap-1;
            assert (prefix[1:0]==0);
            assert (gap<=20 && (!open || !gap));
            assert (train || (!open && !gap));
            assert (!train || debt>=gap+3);
            assert (!(enter && word[1]) || (pending_sfd==0 && !sfd));
            assert (!follow || debt<=limit_next);
            assert (push_ready || debt!=0);
            assert (!enter || !word[1] || !open || prefix>=60);
            cover (enter && !open && train);
            cover (word[1] && enter && size(word)==1);
            cover (word[1] && enter && size(word)==2);
            cover (word[1] && enter && size(word)==3);
            cover (word[1] && enter && size(word)==4);
        end
        limit_next <= debt - (debt != 0) + (enter ? charge : 0);
    end
    // MAC occupation from the first accepted octet, including the 24 TX
    // edges between the end event and the next possible start.
    reg [11:0] age = 0;
    always @(posedge clk) begin
        if (rst) age<=0;
        else begin
            if (idle) begin
                age <= take ? 1 : 0;
                assert (!take || count==0);
            end else age<=age+1'b1;
            if (stage==1) assert (length==1 && age==count);
            if (stage==2) assert (age==15+2*length);
            if (stage==3) assert (age==16+2*length);
            if (stage==3 && final_b) assert (age+24==40+2*length);
        end
    end
endmodule
