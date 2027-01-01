// SPDX-License-Identifier: Apache-2.0
//! Bind the board implementation only to the registered channel for which
//! we proved equivalence. A TxHDL upgrade must not silently change the contract.

const ORIGINAL: &str = include_str!("../../../hdl/tests/txhdl_channel_ref.v");
const ARTY: &str = include_str!("../../../hdl/arty_channel.v");
const SELECTED: &str = include_str!("../../../hdl/arty_selected_channel.v");
const EVENT: &str = include_str!("../../../hdl/arty_event_channel.v");
const MODULE: &str = "module arty_top_txhdl_chan #(";

pub fn use_arty_channel(netlist: &mut String) {
    // The Rust emitter uses LF even on a CRLF checkout.
    let reference = ORIGINAL.replace("\r\n", "\n");
    let expected = &reference[reference.find(MODULE).expect("reference channel")..];
    let mut matches = netlist.match_indices(MODULE);
    let (start, _) = matches.next().expect("missing registered TxHDL channel");
    assert!(
        matches.next().is_none(),
        "duplicate registered TxHDL channel"
    );
    assert!(
        netlist[start..].starts_with(expected),
        "TxHDL channel changed. Recheck equivalence before updating the reference or use --stock-channels"
    );
    netlist.replace_range(start..start + expected.len(), &ARTY.replace("\r\n", "\n"));
}

/// Only the three stages carrying Selected can propagate ready back through
/// the fork. Do not change the filter input, CDC paths or network queues.
pub fn use_selected_stages(netlist: &mut String) {
    use ntp_fpga::ntp_types::Selected;
    use txhdl::types::Value;
    let anchor = "module arty_top_core_sync_engine(\n";
    let mut engines = netlist.match_indices(anchor);
    let start = engines.next().expect("missing discipline engine").0;
    assert!(engines.next().is_none(), "ambiguous discipline engine");
    let body = netlist[start..].split_once("\nendmodule").unwrap().0;
    let end = start + body.len();
    let mut engine = body.to_owned();
    for name in ["sel", "sv", "ss"] {
        let expected = format!(
            "  arty_top_txhdl_chan #(.W({})) {name}_chan(
    .clk(clk_sync), .rst(rst_sync),
    .tx_data({name}_tx_data), .tx_valid({name}_tx_valid), .tx_ready({name}_tx_ready),
    .rx_data({name}_rx_data), .rx_valid({name}_rx_valid), .rx_ready({name}_rx_ready)
  );",
            Selected::WIDTH
        );
        assert_eq!(
            engine.matches(&expected).count(),
            1,
            "unexpected {name} channel"
        );
        let stage = expected.replacen("txhdl_chan", "txhdl_chan_selected", 1);
        engine = engine.replacen(&expected, &stage, 1);
    }
    netlist.replace_range(start..end, &engine);
    netlist.push('\n');
    netlist.push_str(&SELECTED.replace("\r\n", "\n"));
}

/// Shrink only registered event links with producers that honour ready.
/// The one-entry implementation never propagates ready combinationally.
pub fn use_event_stages(netlist: &mut String) {
    use ntp_fpga::ntp_types::{PollMiss, Sample};
    use ntp_fpga::split_clock::SyncStatus;
    use ntp_fpga::tx_words32::TxCompletion;
    use txhdl::types::Value;

    for (module, name, width, clock, reset) in [
        ("arty_top_core", "smp", Sample::WIDTH, "clk_net", "rst_net"),
        ("arty_top_core", "miss", PollMiss::WIDTH, "clk_net", "rst_net"),
        ("arty_top_core", "st", TxCompletion::WIDTH, "clk", "rst"),
        ("arty_top_core", "net_st", TxCompletion::WIDTH, "clk_net", "rst_net"),
        ("arty_top_core_sync", "a", Sample::WIDTH, "clk_sync", "rst_sync"),
        ("arty_top_core_sync", "c", PollMiss::WIDTH, "clk_sync", "rst_sync"),
        ("arty_top_core_sync", "e", SyncStatus::WIDTH, "clk_sync", "rst_sync"),
        ("arty_top_core_sync", "g", SyncStatus::WIDTH, "clk_net", "rst_net"),
    ] {
        let anchor = format!("module {module}(\n");
        let start = netlist.find(&anchor).expect("missing event channel module");
        let body = netlist[start..].split_once("\nendmodule").unwrap().0;
        let expected = format!(
            "  arty_top_txhdl_chan #(.W({width})) {name}_chan(\n    .clk({clock}), .rst({reset}),\n    .tx_data({name}_tx_data), .tx_valid({name}_tx_valid), .tx_ready({name}_tx_ready),\n    .rx_data({name}_rx_data), .rx_valid({name}_rx_valid), .rx_ready({name}_rx_ready)\n  );"
        );
        assert_eq!(body.matches(&expected).count(), 1, "unexpected {module}.{name} channel");
        let index = start + body.find(&expected).unwrap();
        netlist.replace_range(index..index + expected.len(), &expected.replacen("txhdl_chan", "txhdl_chan_event", 1));
    }
    netlist.push('\n');
    netlist.push_str(&EVENT.replace("\r\n", "\n"));
}

#[cfg(test)]
mod tests {
    use super::super::{board_reset, split_board, split_top, Board, Channels};
    use super::*;

    #[test]
    fn only_selected_and_event_links_change() {
        let full = split_board::<Board>(None, Channels::FullSelection);
        let compact = split_board::<Board>(None, Channels::Compact);
        let selected = SELECTED.replace("\r\n", "\n");
        let event = EVENT.replace("\r\n", "\n");
        let stages = compact
            .strip_suffix(&event)
            .unwrap()
            .strip_suffix('\n')
            .unwrap()
            .strip_suffix(&selected)
            .unwrap()
            .strip_suffix('\n')
            .unwrap();
        assert_eq!(stages.matches("arty_top_txhdl_chan_selected #(").count(), 3);
        assert_eq!(stages.matches("arty_top_txhdl_chan_event #(").count(), 8);
        for name in ["sel", "sv", "ss"] {
            assert!(stages.contains(&format!(
                "arty_top_txhdl_chan_selected #(.W(544)) {name}_chan("
            )));
        }
        assert_eq!(
            stages.replace("arty_top_txhdl_chan_selected", "arty_top_txhdl_chan")
                .replace("arty_top_txhdl_chan_event", "arty_top_txhdl_chan"),
            full
        );
    }

    #[test]
    #[should_panic(expected = "unexpected sv channel")]
    fn refuses_changed_servo_clock_or_handshake() {
        let mut rtl = split_board::<Board>(None, Channels::FullSelection)
            .replace(".rx_ready(sv_rx_ready)", ".rx_ready(1'b1)");
        use_selected_stages(&mut rtl);
    }

    #[test]
    #[should_panic(expected = "ambiguous discipline engine")]
    fn refuses_multiple_engines() {
        use_selected_stages(&mut "module arty_top_core_sync_engine(\n".repeat(2));
    }

    #[test]
    fn split_clock_board_matches_the_proven_reference() {
        let stock = split_top::<Board>(None);
        let mut board = board_reset::split_clock_resets(&stock);
        use_arty_channel(&mut board);
        assert_eq!(board.matches(MODULE).count(), 1);
        assert!(board.contains(&ARTY.replace("\r\n", "\n")));
    }

    #[test]
    fn only_the_registered_definition_changes() {
        let prefix = "module arty_top_txhdl_chan_u #(parameter W = 1)();\nendmodule\n";
        let suffix = "module after_channel();\nendmodule\n";
        let reference = ORIGINAL.replace("\r\n", "\n");
        let body = &reference[reference.find(MODULE).unwrap()..];
        let mut rtl = format!("{prefix}{body}{suffix}");
        use_arty_channel(&mut rtl);
        assert_eq!(
            rtl,
            format!("{prefix}{}{suffix}", ARTY.replace("\r\n", "\n"))
        );
    }

    #[test]
    #[should_panic(expected = "TxHDL channel changed")]
    fn rejects_changed_handshake() {
        let mut rtl = ORIGINAL.replace("\r\n", "\n").replace("~tail_v", "1'b1");
        use_arty_channel(&mut rtl);
    }

    #[test]
    #[should_panic(expected = "duplicate registered")]
    fn refuses_ambiguous_definition() {
        use_arty_channel(&mut ORIGINAL.repeat(2));
    }

    #[test]
    #[should_panic(expected = "missing registered")]
    fn refuses_missing_definition() {
        use_arty_channel(&mut String::new());
    }
}
