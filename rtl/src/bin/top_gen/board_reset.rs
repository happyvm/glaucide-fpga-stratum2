// SPDX-License-Identifier: Apache-2.0
//! TxHDL emits one synchronous reset for every clock in a module. In the
//! board netlist, thread the domain resets alongside their named clocks.
//! Each generated clocked process and shared channel then takes its local
//! reset. The default `clk` keeps the `rst` port except for PHY management,
//! which must be able to bring up the missing MII clocks during core reset.

pub fn split_clock_resets(verilog: &str) -> String {
    let mut output = String::with_capacity(verilog.len());
    let mut process_reset = "rst";
    for line in verilog.lines() {
        match line {
            "  input clk_rx," => output.push_str("  input rst_rx,\n"),
            "  input clk_tx," => output.push_str("  input rst_tx,\n"),
            "  input clk_net," => output.push_str("  input rst_net,\n"),
            "  input clk_sync," => output.push_str("  input rst_sync,\n"),
            "    .clk_rx(clk_rx)," => output.push_str("    .rst_rx(rst_rx),\n"),
            "    .clk_tx(clk_tx)," => output.push_str("    .rst_tx(rst_tx),\n"),
            "    .clk_net(clk_net)," => output.push_str("    .rst_net(rst_net),\n"),
            "    .clk_sync(clk_sync)," => output.push_str("    .rst_sync(rst_sync),\n"),
            "  always @(posedge clk_rx) begin" => process_reset = "rst_rx",
            "  always @(posedge clk_tx) begin" => process_reset = "rst_tx",
            "  always @(posedge clk_net) begin" => process_reset = "rst_net",
            "  always @(posedge clk_sync) begin" => process_reset = "rst_sync",
            "  end" => process_reset = "rst",
            _ => {}
        }
        let line = match line {
            "    .clk(clk_rx), .rst(rst)," => "    .clk(clk_rx), .rst(rst_rx),",
            "    .clk(clk_tx), .rst(rst)," => "    .clk(clk_tx), .rst(rst_tx),",
            "    .clk(clk_net), .rst(rst)," => "    .clk(clk_net), .rst(rst_net),",
            "    .clk(clk_sync), .rst(rst)," => "    .clk(clk_sync), .rst(rst_sync),",
            _ => line,
        };
        if process_reset == "rst" {
            output.push_str(line);
        } else {
            output.push_str(
                &line
                    .replace("(rst)", &format!("({process_reset})"))
                    .replace("(!rst)", &format!("(!{process_reset})")),
            );
        }
        output.push('\n');
    }
    route_phy_reset(&mut output);
    output
}

// Match only the board's PHY instance. Fail closed if its binding changes.
fn route_phy_reset(netlist: &mut String) {
    const TOP: &str = "module arty_top(\n";
    const PHY: &str = "  arty_top_phy phy(\n    .clk(clk),\n    .rst(rst),";
    let mut tops = netlist.match_indices(TOP);
    let start = tops.next().expect("missing board top").0;
    assert!(tops.next().is_none(), "ambiguous board top");
    let body = netlist[start..].split_once("\nendmodule").expect("board top end").0;
    assert_eq!(body.matches("  arty_top_phy ").count(), 1, "expected one board PHY");
    assert!(!body.contains("rst_phy"), "duplicate board PHY reset");
    let offset = start + body.find(PHY).expect("unexpected board PHY binding");
    netlist.replace_range(offset..offset + PHY.len(), &PHY.replace(".rst(rst)", ".rst(rst_phy)"));
    netlist.insert_str(start + TOP.len(), "  input rst_phy,\n");
    // Shared MII benches are also replayed against archived top_gen binaries.
    netlist.push_str("\n`define GLAUCIDE_SEPARATE_PHY_RESET\n");
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    #[should_panic(expected = "unexpected board PHY binding")]
    fn refuses_renamed_phy_even_if_a_child_contains_the_old_binding() {
        split_clock_resets(
            "module arty_top(\n  arty_top_phy other(\n    .clk(clk),\n    .rst(rst),\n  );\nendmodule\n\
             module child(\n  arty_top_phy phy(\n    .clk(clk),\n    .rst(rst),\n  );\nendmodule\n",
        );
    }

    #[test]
    fn split_processes_and_channels_keep_the_reset_of_their_clock() {
        let input = "\
module arty_top(
  input clk_rx,
  input clk_tx,
  input clk_net,
  input clk_sync,
  input clk,
  input rst,
  output q
);
  always @(posedge clk_rx) begin
    if (rst) begin
    end
      if (!rst) assert (1'b1);
  end
  always @(posedge clk) begin
    if (rst) begin
    end
  end
  always @(posedge clk_tx) begin
    if (rst) begin
    end
  end
  always @(posedge clk_net) begin
    if (rst) begin
    end
  end
  always @(posedge clk_sync) begin
    if (rst) begin
    end
  end
  arty_top_phy phy(
    .clk(clk),
    .rst(rst),
    .mdio_i(mdio_i)
  );
  child u_child(
    .clk_rx(clk_rx),
    .clk_tx(clk_tx),
    .clk_net(clk_net),
    .clk_sync(clk_sync),
    .rst(rst)
  );
  channel u_rx(
    .clk(clk_rx), .rst(rst),
    .tx_data(rx_data)
  );
  channel u_tx(
    .clk(clk_tx), .rst(rst),
    .tx_data(tx_data)
  );
  channel u_net(
    .clk(clk_net), .rst(rst),
    .tx_data(net_data)
  );
  channel u_sync(
    .clk(clk_sync), .rst(rst),
    .tx_data(sync_data)
  );
endmodule
";
        let actual = split_clock_resets(input);
        assert!(actual.contains("module arty_top(\n  input rst_phy,"));
        assert!(actual.contains("  arty_top_phy phy(\n    .clk(clk),\n    .rst(rst_phy),"));
        assert_eq!(actual.matches(".rst(rst_phy)").count(), 1);
        assert!(actual.contains("  input rst_rx,\n  input clk_rx,"));
        assert!(actual.contains("  input rst_tx,\n  input clk_tx,"));
        assert!(actual.contains("  input rst_net,\n  input clk_net,"));
        assert!(actual.contains("  input rst_sync,\n  input clk_sync,"));
        assert!(actual.contains("posedge clk_rx) begin\n    if (rst_rx)"));
        assert!(actual.contains("if (!rst_rx) assert"));
        assert!(actual.contains("posedge clk) begin\n    if (rst)"));
        assert!(actual.contains("posedge clk_tx) begin\n    if (rst_tx)"));
        assert!(actual.contains("posedge clk_net) begin\n    if (rst_net)"));
        assert!(actual.contains("posedge clk_sync) begin\n    if (rst_sync)"));
        assert!(actual.contains(".rst_rx(rst_rx),\n    .clk_rx(clk_rx),"));
        assert!(actual.contains(".rst_tx(rst_tx),\n    .clk_tx(clk_tx),"));
        assert!(actual.contains(".rst_net(rst_net),\n    .clk_net(clk_net),"));
        assert!(actual.contains(".rst_sync(rst_sync),\n    .clk_sync(clk_sync),"));
        assert!(actual.contains(".clk(clk_rx), .rst(rst_rx),"));
        assert!(actual.contains(".clk(clk_tx), .rst(rst_tx),"));
        assert!(actual.contains(".clk(clk_net), .rst(rst_net),"));
        assert!(actual.contains(".clk(clk_sync), .rst(rst_sync),"));
    }
}
