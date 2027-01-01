    // SFD only. Track a fixed but arbitrary event, including wrap at 2^32.
    (* anyconst *) reg [4:0] lane;
    reg initialized = 0;
    reg [31:0] gold, frozen;
    reg valid;
    reg [6:0] age;
    wire [4:0] distance_to_scan = lane - scan;
    wire [31:0] last_total = (primed || lane < scan) ? totals[lane] : 0;
    wire [31:0] phase = {25'b0,age} + {27'b0,distance_to_scan};
    always @(posedge clk) begin
        if (!initialized) assume(rst);
        initialized <= 1;
        if (rst) begin
            gold <= 0;
            age <= 64;
            valid <= 0;
        end else begin
            gold <= gold + events_q[31-lane];
            if (start_report) begin
                age <= 1;
                frozen <= gold;
                valid <= 1;
            end else if (age < 64) age <= age + 1;
        end
        if (initialized) begin
            assert(age >= 1 && age <= 64);
            assert(age == 64 || (valid && timer + 1 == age));
            assert(frozen_left == (age < 32 ? 32-age : 0));
            assert(live[lane] == gold[5:0]);
            if (age < 64) begin
                assert(gold - frozen <= age);
                if (phase < 32) begin
                    assert(saved[lane] == frozen[5:0]);
                    assert(frozen - last_total <= 32-phase);
                end
            end
            if (phase >= 32 && valid) assert(snapshot[lane] == frozen);
            if (phase >= 32 && phase < 64) assert(last_total == frozen);
            if (phase >= 64) assert(gold - last_total <= 32-distance_to_scan);
            if (scan == lane) assert(updated == (phase < 32 ? frozen : gold));
        end
    end

    // Track the transmitted word independently of the snapshot read address.
    // The four prefix characters leave enough time to finish every write.
    reg [6:0] word_no;
    always @(posedge clk) begin
        if (start_report) word_no <= 0;
        else if (active && bits_left == 0 && index >= 4 && column == 8)
            word_no <= word_no + 1;
        if (initialized) begin
            if (age <= 32) begin
                assert(active);
                if (age == 1) assert(index == 0 && bits_left == 0);
                else assert(index == 1 && bits_left == 10 && baud_timer == BIT_CYCLES+1-age);
            end
            if (active) begin
                assert(valid && word_no < 77 && column <= 8);
                if (index < 4) assert(word_no == 0 && column == 0);
                else assert(index == 4 + 9*word_no + column);
                if (word_no < 32)
                    assert(field == word_no + (column == 8 && word_no < 31));
                if (shift_digit) begin
                    assert(age > 32);
                    assert(counting == (word_no < 32));
                    if (word_no == lane)
                        assert(digit == frozen[31 - 4*column -: 4]);
                end
            end
        end
    end

    // Status comes from the previous clock. Prove alignment to the old
    // shifter using the independent word index, including the final digit.
    reg [1439:0] previous_status, expected_status;
    always @(posedge clk) begin
        previous_status <= status;
        if (start_report) expected_status <= previous_status;
        else if (active && bits_left == 0 && word_no >= 32 && column < 8)
            expected_status <= expected_status << 4;
        if (initialized) begin
            if (start_report) assert(remaining == previous_status);
            if (active) begin
                assert(remaining == expected_status);
                if (shift_digit && word_no >= 32) assert(digit == expected_status[1439:1436]);
            end
        end
    end
