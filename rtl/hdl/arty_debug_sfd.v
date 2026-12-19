// SPDX-License-Identifier: Apache-2.0
// Observation only: the existing transmit-cookie queue already pairs every
// committed frame with its real SFD. Keep the profile alongside that queue.
// A probe uses destination UDP ports 20000..20255, which are reserved by
// the diagnostic load generator. KoD and upstream requests are excluded.
module arty_debug_sfd_source (
    input wire clk, rst,
    input wire commit, input wire [5:0] write_slot, read_slot,
    input wire header_port, input wire [15:0] destination_port,
    input wire reply, ipv6, signed_reply,
    input wire tx_done,
    input wire [63:0] rx_stamp, tx_stamp,
    output reg toggle = 0,
    output reg [32:0] sample = 0
);
    reg probe = 0;
    (* ram_style = "distributed" *) reg [2:0] profiles [0:63];
    reg [2:0] profile_head = 0, pending_profile = 0;
    reg [63:0] rx_q = 0, tx_q = 0, delta = 0;
    reg pending = 0, calculated = 0;
    reg [1:0] classification = 0;
    reg known_rx = 0, known_delta = 0;

    always @(posedge clk) begin
        if (rst) begin
            probe <= 0;
            profile_head <= 0;
            pending <= 0;
            calculated <= 0;
            toggle <= 0;
            sample <= 0;
        end else begin
            if (header_port) probe <= destination_port >= 16'd20000 && destination_port <= 16'd20255;
            if (commit) begin
                profiles[write_slot] <= {reply && probe, ipv6, signed_reply};
                probe <= 0;
            end
            // Match the existing registered cookie_head read, including
            // the wrap of its 64 entries and retirement of failed frames.
            profile_head <= profiles[read_slot];
            pending <= tx_done && profile_head[2];
            if (tx_done && profile_head[2]) begin
                rx_q <= rx_stamp;
                tx_q <= tx_stamp;
                pending_profile <= profile_head;
                known_rx <= rx_stamp != 0;
            end
            calculated <= pending;
            if (pending) begin
                delta <= tx_q - rx_q;
                classification <= pending_profile[1:0];
                known_delta <= known_rx;
            end
            if (calculated) begin
                // Delta is in NTP 32.32 ticks; 30 bits cover 250 ms.
                // Reject clock steps, unknown timestamps and overflow.
                sample <= {known_delta && delta[63:30] == 0, classification, delta[29:0]};
                toggle <= ~toggle;
            end
        end
    end
endmodule

// The held 33-bit word is captured after two toggle synchronizer stages.
// The two MMCM clocks are related, and physical minimum-frame spacing is
// far longer than the three-cycle observation handshake. The ring stores
// every probe at up to 16 per UART reporting interval, never stalls TX.
module arty_debug_sfd_ring (
    input wire clk, rst,
    input wire toggle, input wire [32:0] sample,
    output wire [575:0] snapshot
);
    (* ASYNC_REG = "TRUE" *) reg toggle_q1 = 0, toggle_q2 = 0;
    reg seen = 0;
    reg [31:0] seq = 0, invalid = 0;
    reg [31:0] samples [0:15];
    integer i;
    always @(posedge clk) begin
        if (rst) begin
            toggle_q1 <= 0;
            toggle_q2 <= 0;
            seen <= 0;
            seq <= 0;
            invalid <= 0;
            for (i = 0; i < 16; i = i + 1) samples[i] <= 0;
        end else begin
            toggle_q1 <= toggle;
            toggle_q2 <= toggle_q1;
            if (toggle_q2 != seen) begin
                seen <= toggle_q2;
                if (sample[32]) begin
                    samples[seq[3:0]] <= sample[31:0];
                    seq <= seq + 1'b1;
                end else invalid <= invalid + 1'b1;
            end
        end
    end
    assign snapshot[575:544] = seq;
    assign snapshot[543:512] = invalid;
    genvar slot;
    generate for (slot = 0; slot < 16; slot = slot + 1) begin : snapshot_words
        assign snapshot[511 - 32*slot -: 32] = samples[slot];
    end endgenerate
endmodule
