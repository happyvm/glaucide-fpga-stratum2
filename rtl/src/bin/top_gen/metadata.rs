// SPDX-License-Identifier: Apache-2.0
//! Store packet invariants once in the split board configuration. Only
//! the registered channel changes width. Both endpoints retain their
//! TxHDL types, clocks and handshake. Unlisted fields travel verbatim.
use ntp_fpga::config::{eui64_link_local, solicited_node_low24, ConfigSet};
use ntp_fpga::eth_rx::EthMeta;
use ntp_fpga::eth_tx::EthHdr;
use ntp_fpga::ipv4_rx::IpMeta;
use ntp_fpga::ipv4_tx::IpTxReq;
use ntp_fpga::ipv6_rx::Ip6Meta;
use ntp_fpga::ipv6_tx::Ip6TxReq;
use ntp_fpga::net50::ip_rx32::IpDesc32;
use ntp_fpga::ntp_client32::{CMAC_LEN, REQ_LEN};
use ntp_fpga::ntp_server::NtpReplyMeta;
use ntp_fpga::stream::Meta;
use ntp_fpga::udp4_tx::UdpTxReq;
use ntp_fpga::udp6_tx::Udp6TxReq;
use std::fmt::Write;
use txhdl::types::Value;

#[derive(Clone, Copy)]
enum Encoding {
    Raw,
    Low(usize),
    Fixed(u128),
    // Use one differing bit, not a wide comparator. A separate raw field
    // (family or multicast) may override the two unicast alternatives.
    Pair(u128, u128, Option<(&'static str, bool, u128)>),
}
use Encoding::*;

fn bits(wire: &str, lo: usize, width: usize) -> String {
    if width == 1 {
        format!("{wire}[{lo}]")
    } else {
        format!("{wire}[{}:{lo}]", lo + width - 1)
    }
}

fn instance(name: &str, width: usize, data: &str) -> String {
    format!(
        "  arty_top_txhdl_chan #(.W({width})) {name}_chan(
    .clk(clk_net), .rst(rst_net),
    .tx_data({name}_{data}tx_data), .tx_valid({name}_tx_valid), .tx_ready({name}_tx_ready),
    .rx_data({name}_{data}rx_data), .rx_valid({name}_rx_valid), .rx_ready({name}_rx_ready)
  );"
    )
}

fn specialize<T: Value>(rtl: &mut String, module: &str, name: &str, rules: &[(&str, Encoding)]) {
    let layout = T::layout();
    let mut fields = Vec::new();
    let mut width = 0;
    for &(field, size) in layout.iter().rev() {
        let enc = rules.iter().find(|r| r.0 == field).map_or(Raw, |r| r.1);
        let n = match enc {
            Raw => size,
            Low(n) => {
                assert!(n > 0 && n < size);
                n
            }
            Fixed(_) => 0,
            Pair(..) => 1,
        };
        fields.push((field, enc, width));
        width += n;
    }
    assert_eq!(
        rules.len(),
        fields.iter().filter(|f| !matches!(f.1, Raw)).count(),
        "unknown or duplicate metadata field on {name}"
    );
    let mut pack = Vec::new();
    let mut unpack = Vec::new();
    let tx = format!("{name}_tx_data");
    for &(field, enc, offset) in fields.iter().rev() {
        let (lo, size) = T::field_bits(&[field]).unwrap();
        let constant = |v: u128| {
            assert!(size == 128 || v < 1u128 << size);
            format!("{size}'h{v:x}")
        };
        let decoded = match enc {
            Raw => {
                pack.push(bits(&tx, lo, size));
                bits("stored", offset, size)
            }
            Low(n) => {
                pack.push(bits(&tx, lo, n));
                format!("{{{}'b0, {}}}", size - n, bits("stored", offset, n))
            }
            Fixed(v) => format!("valid ? {} : {size}'b0", constant(v)),
            Pair(a, b, extra) => {
                assert_ne!(a, b);
                let bit = (a ^ b).trailing_zeros() as usize;
                pack.push(bits(&tx, lo + bit, 1));
                let (zero, one) = if (a >> bit) & 1 == 0 { (a, b) } else { (b, a) };
                let mut value =
                    format!("stored[{offset}] ? {} : {}", constant(one), constant(zero));
                if let Some((flag, when, c)) = extra {
                    let &(_, Raw, index) = fields.iter().find(|f| f.0 == flag).unwrap() else {
                        panic!("missing raw flag {flag}")
                    };
                    assert_eq!(T::field_bits(&[flag]).unwrap().1, 1);
                    value = format!(
                        "{}stored[{index}] ? {} : ({value})",
                        if when { "" } else { "!" },
                        constant(c)
                    );
                }
                format!("valid ? ({value}) : {size}'b0")
            }
        };
        unpack.push(format!("({decoded})"));
    }
    let full = T::WIDTH;
    let mut block = format!("  // {name}: {full} -> {width} bits per slot\n");
    writeln!(
        block,
        "  wire [{}:0] {name}_compact_tx_data, {name}_compact_rx_data;",
        width - 1
    )
    .unwrap();
    writeln!(
        block,
        "  assign {name}_compact_tx_data = {{{}}};",
        pack.join(", ")
    )
    .unwrap();
    writeln!(block, "  function [{}:0] {name}_unpack;", full - 1).unwrap();
    writeln!(
        block,
        "    input [{}:0] stored;\n    input valid;",
        width - 1
    )
    .unwrap();
    writeln!(
        block,
        "    {name}_unpack = {{{}}};\n  endfunction",
        unpack.join(", ")
    )
    .unwrap();
    writeln!(
        block,
        "  assign {name}_rx_data = {name}_unpack({name}_compact_rx_data, {name}_rx_valid);"
    )
    .unwrap();
    writeln!(
        block,
        "`ifdef CHECK_METADATA
  always @(posedge clk_net)
    if (!rst_net && {name}_tx_valid && {name}_tx_ready)
      assert ({name}_unpack({name}_compact_tx_data, 1'b1) === {name}_tx_data)
        else $fatal(1, \"{module}.{name}: metadata is not representable\");
`endif"
    )
    .unwrap();
    block.push_str(&instance(name, width, "compact_"));

    // Match the complete connection, including clock and reset. In particular
    // both IP receivers have an i_chan. Never rewrite its IPv4 namesake.
    let anchor = format!("module {module}(\n");
    let start = rtl
        .find(&anchor)
        .unwrap_or_else(|| panic!("missing {module}"));
    let body = rtl[start..].split_once("\nendmodule").unwrap().0;
    let original = instance(name, full, "");
    let mut found = body.match_indices(&original);
    let offset = found
        .next()
        .unwrap_or_else(|| panic!("expected {module}.{name} channel"))
        .0;
    assert!(found.next().is_none(), "ambiguous {module}.{name} channel");
    rtl.replace_range(start + offset..start + offset + original.len(), &block);
}

pub fn compact<C: ConfigSet>(rtl: &mut String) {
    let core = "arty_top_core";
    let ll = eui64_link_local(C::LOCAL_MAC);
    let gua = C::LOCAL_GUA;
    let v4 = C::LOCAL_IP4 as u128;
    let sn = 0xff02_0000_0000_0000_0000_0001_ff00_0000u128 | solicited_node_low24(ll) as u128;
    let local6 = Pair(ll, gua, None);
    let local_ip = Pair(ll, gua, Some(("family", false, v4)));
    let icmp_dst = Pair(ll, gua, Some(("multicast", true, sn)));

    // The Ethernet classifier admits only our MAC, broadcast and the
    // two explicit IPv6 multicast MACs. Retain the source and timestamp.
    let mac = C::LOCAL_MAC as u128;
    let broadcast = 0xffff_ffff_ffffu128;
    let solicited_mac = 0x3333_ff00_0000u128 | solicited_node_low24(ll) as u128;
    let ipv6_mac = Pair(0x3333_0000_0001, solicited_mac, Some(("multicast", false, mac)));
    for (name, et, dst) in [
        ("arpm", 0x0806, Pair(mac, broadcast, None)),
        ("v4m", 0x0800, Pair(mac, broadcast, None)),
        ("v6m", 0x86dd, ipv6_mac),
    ] {
        specialize::<EthMeta>(rtl, core, name, &[("dst", dst), ("ethertype", Fixed(et))]);
    }
    for (name, et) in [("h0", 0x0806), ("h1", 0x0800), ("h2", 0x86dd)] {
        specialize::<EthHdr>(rtl, core, name, &[("ethertype", Fixed(et))]);
    }

    // IPv4 admits only the configured destination. Keep the full declared
    // IP length until the receiving protocol has checked its actual bytes.
    specialize::<IpMeta>(rtl, core, "i4m", &[("dst", Fixed(v4)), ("proto", Fixed(1))]);
    specialize::<IpDesc32>(rtl, core, "u4m", &[
        ("src", Low(32)), ("dst", Fixed(v4)), ("proto", Fixed(17)),
        ("multicast", Fixed(0)), ("ipv6_flow", Fixed(0)), ("ipv6_atomic", Fixed(0)), ("ipv6_fragment", Fixed(0)),
    ]);

    // IpClass32 admits only our own destinations. Do not truncate IP lengths
    // before UDP validation or discard the original IPv6 quote/fragment.
    specialize::<IpDesc32>(
        rtl,
        "arty_top_core_ipv6_rx",
        "i",
        &[
            ("dst", icmp_dst),
            ("proto", Fixed(58)),
            ("ipv6_atomic", Fixed(0)), ("ipv6_fragment", Fixed(0)),
        ],
    );
    specialize::<Ip6Meta>(rtl, core, "i6m", &[("dst", icmp_dst), ("next", Fixed(58))]);
    specialize::<IpDesc32>(
        rtl,
        core,
        "u6m",
        &[
            ("dst", local6),
            ("proto", Fixed(17)),
            ("multicast", Fixed(0)),
        ],
    );
    specialize::<Meta>(
        rtl,
        core,
        "open6m",
        &[
            ("family", Fixed(1)),
            ("dst", local6),
            ("sport", Fixed(0)),
            ("dport", Fixed(0)),
        ],
    );

    // UDP publishes only validated lengths (9..1518, minus the UDP header).
    // Both ports remain intact until the client/server routing decision.
    for (name, v6) in [
        ("n4m", false),
        ("n6m", true),
        ("s4m", false),
        ("s6m", true),
        ("c4m", false),
        ("c6m", true),
    ] {
        let mut rules = vec![
            ("family", Fixed(v6 as u128)),
            ("dst", if v6 { local6 } else { Fixed(v4) }),
            ("len", Low(11)),
        ];
        if !v6 {
            rules.push(("src", Low(32)));
        }
        if name.starts_with('s') {
            rules.push(("dport", Fixed(123)));
        }
        specialize::<Meta>(rtl, core, name, &rules);
    }
    specialize::<Meta>(rtl, core, "cm", &[("dst", local_ip), ("len", Low(11))]);

    // The local client and server emit 48-byte packets or 68 with CMAC.
    // The full remote address and ephemeral port are never inferred.
    let length = Pair(REQ_LEN.into(), CMAC_LEN.into(), None);
    specialize::<IpTxReq>(rtl, core, "ie4r", &[("proto", Fixed(1))]);
    specialize::<IpTxReq>(rtl, core, "ut4r", &[
        ("proto", Fixed(17)), ("len", Pair((REQ_LEN + 8).into(), (CMAC_LEN + 8).into(), None)),
    ]);
    specialize::<IpTxReq>(rtl, core, "a4r", &[("proto", Pair(1, 17, None))]);
    specialize::<NtpReplyMeta>(
        rtl,
        core,
        "rm",
        &[("src_ip", local_ip), ("sport", Fixed(123)), ("len", length)],
    );
    for (v4name, v6name, port) in [("q4", "q6", "sport"), ("cq4", "cq6", "dport")] {
        specialize::<UdpTxReq>(rtl, core, v4name, &[(port, Fixed(123)), ("len", length)]);
        specialize::<Udp6TxReq>(
            rtl,
            core,
            v6name,
            &[("src_ip", local6), (port, Fixed(123)), ("len", length)],
        );
    }
    specialize::<UdpTxReq>(rtl, core, "uq4", &[("len", length)]);
    specialize::<Udp6TxReq>(rtl, core, "uq6", &[("src_ip", local6), ("len", length)]);

    for name in ["ie6r", "ic6r", "ut6r", "a6r"] {
        let next = match name {
            "ut6r" => Fixed(17),
            "a6r" => Pair(17, 58, None),
            _ => Fixed(58),
        };
        let mut rules = vec![
                ("src_ip", local6),
                ("next", next),
                ("hop", Pair(64, 255, None)),
            ];
        if name == "ut6r" {
            rules.push(("len", Pair((REQ_LEN + 8).into(), (CMAC_LEN + 8).into(), None)));
        }
        specialize::<Ip6TxReq>(rtl, core, name, &rules);
    }
}

#[cfg(test)]
mod tests {
    use super::super::{split_board, Board, BoardFrance, Channels};
    use super::*;

    #[test]
    fn keeps_channel_count_and_ipv4_namesake() {
        let full = split_board::<BoardFrance>(None, Channels::Full);
        let rtl = split_board::<BoardFrance>(None, Channels::Compact);
        let count = |s: &str| s.matches("  arty_top_txhdl_chan").count();
        assert_eq!(count(&rtl), count(&full));
        assert_eq!(full.matches(&instance("i", IpDesc32::WIDTH, "")).count(), 2);
        assert_eq!(rtl.matches(&instance("i", IpDesc32::WIDTH, "")).count(), 1);
        assert!(rtl.contains(&instance("i", 294, "compact_")));
        assert_eq!(rtl.matches("bits per slot").count(), 33);
        assert!(!full.contains("compact_tx_data"));
        assert!(rtl.contains(&instance("s6m", 268, "compact_")));
        assert!(rtl.contains(&instance("n4m", 187, "compact_")));
        assert!(rtl.contains(&instance("open6m", 257, "compact_")));
    }

    #[test]
    fn rebuilds_address_from_selected_profile() {
        fn check<C: ConfigSet>() {
            let rtl = split_board::<C>(None, Channels::Compact);
            let unpack = rtl
                .lines()
                .find(|line| line.contains("cm_unpack = "))
                .unwrap();
            for value in [
                C::LOCAL_IP4 as u128,
                C::LOCAL_GUA,
                eui64_link_local(C::LOCAL_MAC),
            ] {
                assert!(unpack.contains(&format!("128'h{value:x}")));
            }
        }
        check::<Board>();
        check::<BoardFrance>();
    }

    #[test]
    #[should_panic(expected = "expected core.s6m channel")]
    fn refuses_changed_clock() {
        let chan = instance("s6m", Meta::WIDTH, "").replace("clk_net", "clk");
        let mut rtl = format!("module core(\n);\n{chan}\nendmodule");
        specialize::<Meta>(&mut rtl, "core", "s6m", &[("family", Fixed(1))]);
    }

    #[test]
    #[should_panic(expected = "unknown or duplicate")]
    fn rejects_stale_field_name() {
        specialize::<Meta>(&mut String::new(), "core", "s6m", &[("port", Fixed(123))]);
    }

    #[test]
    #[should_panic(expected = "unknown or duplicate")]
    fn rejects_duplicate_rule() {
        specialize::<Meta>(
            &mut String::new(),
            "core",
            "s6m",
            &[("len", Low(11)), ("len", Low(12))],
        );
    }
}
