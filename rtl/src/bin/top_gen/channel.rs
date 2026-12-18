// SPDX-License-Identifier: Apache-2.0
//! Bind the board implementation only to the registered channel for which
//! we proved equivalence. A TxHDL upgrade must not silently change the contract.

const ORIGINAL: &str = include_str!("../../../hdl/tests/txhdl_channel_ref.v");
const ARTY: &str = include_str!("../../../hdl/arty_channel.v");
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

#[cfg(test)]
mod tests {
    use super::super::{board_reset, split_top, Board};
    use super::*;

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
