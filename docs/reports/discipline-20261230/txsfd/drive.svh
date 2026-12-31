    // Synthetic acquisition in observe, network stimuli only during the step.
    repeat (1230) @(negedge rx);
    if ($test$plusargs("warm")) begin
        feed("warm.hex");
        repeat (1000) @(negedge rx);
        next_request(1);
    end
    feed("batch.hex");
    repeat ($test$plusargs("load") ? 3500 : 680) @(negedge rx);
    if ($test$plusargs("recover")) begin
        next_request(2);
        // Keep the cookie recent even after an insertion. Only accelerate
        // the time between requests, then re-arm the synthetic discipline.
        @(negedge clk);
        dut.core.clock.acc = dut.core.clock.acc + (96'd5 << 64);
        @(negedge sync);
        dut.core.sync.engine.servo.need_correction = 0;
        dut.core.sync.engine.servo.st = 4;
        dut.core.sync.engine.servo.update_time = dut.core.clock.acc[95:32] - 64'h100000000;
        dut.core.sync.engine.state.stored_epoch = dut.core.epoch_time.epoch;
        dut.core.sync.engine.state.t4 = dut.core.clock.acc[95:32] - 64'h100000000;
        dut.core.sync.engine.state.v = 1;
        dut.core.sync.engine.state.s_st = 1;
        dut.core.sync.engine.state.leap_vote = 0;
        repeat (600) @(negedge rx);
        feed("batch.hex");
        repeat (690) @(negedge rx);
        next_request(3);
        feed("batch.hex");
        repeat (690) @(negedge rx);
    end
    repeat (200) @(negedge rx);
    $finish;
  end
  task automatic next_request(input integer i);
    $display("NEXT %0d", i);
    $fflush();
    if ($fscanf(32'h80000000, "%d", n) != 1 || n != i)
        $fatal(1, "invalid response selector");
  endtask
  initial #1000000 $fatal(1, "TX-SFD timeout");
endmodule
