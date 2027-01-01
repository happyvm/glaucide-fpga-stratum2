// SPDX-License-Identifier: Apache-2.0
  wire has_echo=dut.core.icmp6.first && dut.core.icmp6.echo_ok &&
                dut.core.i6m_rx_valid && dut.core.i6p_rx_valid;
  wire has_ie=dut.core.ie6r_rx_valid;
  wire has_ic=dut.core.ic6r_rx_valid;
  reg hold_echo=0,hold_ie=0,hold_ic=0;
  always @(posedge net) if (!rst) begin
    if (dut.core.ndres_rx_valid) $fatal(1,"unexpected resolution");
    if (has_echo && !hold_echo) $display("SOURCE %0d echo",$time);
    if (dut.core.icmp6.ns_reply) $display("SOURCE %0d nd",$time);
    if (dut.core.unreachable6.verified) $display("ERROR %0d",$time);
    if (dut.core.ie6r_tx_valid) $display("PUBLISH %0d",$time);
    if (has_ie && !hold_ie) $display("IE %0d",$time);
    if (dut.core.ic6r_tx_valid) $display("MUX %0d %0d",$time,dut.core.unreachable6.send_m);
    if (has_ic && !hold_ic) $display("IC %0d",$time);
    if (dut.core.control6) $display("GRANT %0d",$time);
    if (dut.core.unreachable6.pending && has_ie &&
        dut.core.unreachable6.grant) $display("BOTH %0d",$time);
    hold_echo<=has_echo && !dut.core.ie6r_tx_valid;
    hold_ie<=has_ie && !dut.core.ie6r_rx_ready;
    hold_ic<=has_ic && !dut.core.ic6r_rx_ready;
  end
