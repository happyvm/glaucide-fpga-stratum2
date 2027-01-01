// SPDX-License-Identifier: Apache-2.0
// A sample is the value of the registered outputs before a rising edge.
// Positions 1..16 are the preamble/SFD, then 17 and 18 alternate.
reg [4:0] phase = 0, gap = 23;
reg [10:0] number = 0;
reg [7:0] octet = 0;
reg terminal = 0, suppressed = 0;
wire idle_ref = phase == 0;
wire pre = phase >= 1 && phase <= 16;
wire begin_frame = idle_ref && gap == 0 && frames_valid;
wire more = phase == 18 && !terminal;
wire fetch_byte = begin_frame || more;
wire [3:0] symbol = phase < 16 ? 5 : phase == 16 ? 13 :
                    phase == 17 ? octet[3:0] : octet[7:4];
wire gate = mute && (begin_frame || pre || (!idle_ref && number <= 2));
always @(posedge clk_tx) begin
    assert (phase <= 18 && gap <= 23);
    assert (state == (idle_ref ? 0 : pre ? 1 : phase-15));
    assert (!idle_ref || cnt == gap);
    assert (!pre || cnt == phase);
    assert (idle_ref || (len == number && last == terminal && byte_rw == octet));
    assert (muted == suppressed);
    assert (frames_ready == fetch_byte);
    assert (!more || frames_valid);
    assert (sfd == (phase == 15));
    assert (tx_en == (!idle_ref && !suppressed));
    assert (txd == (idle_ref || suppressed ? 0 : symbol));
    if (rst_tx) begin
        phase <= 0;
        gap <= 23;
        suppressed <= 0;
    end else begin
        suppressed <= gate || (suppressed && !begin_frame);
        if (fetch_byte) begin
            number <= begin_frame ? 1 : number + 1;
            octet <= frames_data[9:2];
            terminal <= frames_data[1];
        end
        if (idle_ref) begin
            if (gap != 0) gap <= gap-1;
            if (begin_frame) phase <= 1;
        end else if (phase != 18) phase <= phase+1;
        else if (terminal) begin
            phase <= 0;
            gap <= 23;
        end else phase <= 17;
    end
end
