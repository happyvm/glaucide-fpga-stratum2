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
use ntp_fpga::net50::prefix32::PrefixHead32;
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
    // Both configured unicast sources, plus :: for a DAD solicitation.
    PairOrZero(u128, u128),
    // A raw flag selects which of two pairs shares the discriminator bit.
    ByFlag(&'static str, [u128; 2], [u128; 2]),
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
            Pair(..) | ByFlag(..) => 1,
            PairOrZero(..) => 2,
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
            PairOrZero(a, b) => {
                assert_ne!(a, b);
                assert!(a != 0 && b != 0);
                // The first wire identifies one address unambiguously.
                // With that bit clear, any set bit of the other address
                // distinguishes it from ::. No 128-bit comparison in RTL.
                let bit = (a ^ b).trailing_zeros() as usize;
                let (first, other) = if (a >> bit) & 1 == 1 { (a, b) } else { (b, a) };
                pack.push(bits(&tx, lo + bit, 1));
                pack.push(bits(&tx, lo + other.trailing_zeros() as usize, 1));
                format!(
                    "valid ? (stored[{}] ? {} : stored[{offset}] ? {} : {size}'b0) : {size}'b0",
                    offset + 1,
                    constant(first),
                    constant(other)
                )
            }
            ByFlag(flag, first, second) => {
                let &(_, Raw, index) = fields.iter().find(|f| f.0 == flag).unwrap() else {
                    panic!("missing raw selector {flag}")
                };
                let (select, width) = T::field_bits(&[flag]).unwrap();
                assert_eq!(width, 1);
                let pair = |[a, b]: [u128; 2]| {
                    assert_ne!(a, b);
                    let bit = (a ^ b).trailing_zeros() as usize;
                    let (zero, one) = if (a >> bit) & 1 == 0 { (a, b) } else { (b, a) };
                    (bits(&tx, lo + bit, 1),
                     format!("stored[{offset}] ? {} : {}", constant(one), constant(zero)))
                };
                let (low, a) = pair(first);
                let (high, b) = pair(second);
                pack.push(format!("({tx}[{select}] ? {high} : {low})"));
                format!("valid ? (stored[{index}] ? ({b}) : ({a})) : {size}'b0")
            }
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

const ALL_NODES: u128 = 0xff02_0000_0000_0000_0000_0000_0000_0001;

// Four local destinations and a miss require five comparison classes.
// This includes the all-nodes group for provisional ND learning. A foreign destination never reaches a packet
// consumer. Encode its comparison class before the queue and reconstruct
// admitted addresses exactly. Every foreign address decodes to a miss.
fn compact_ipv6_prefix(rtl: &mut String, ll: u128, gua: u128, sn: u128) {
    let (lo, size) = PrefixHead32::field_bits(&["data"]).unwrap();
    assert_eq!(size, 384);
    let full = PrefixHead32::WIDTH;
    let width = full - 125;
    let miss = (0..=4).find(|v| ![ll, gua, sn, ALL_NODES].contains(v)).unwrap();
    let dst = bits("h_tx_data", lo, 128);
    let upper = bits("h_tx_data", lo + 128, full - lo - 128);
    let lower = bits("h_tx_data", 0, lo);
    let store_upper = bits("stored", lo + 3, full - lo - 128);
    let store_lower = bits("stored", 0, lo);
    let tag = bits("stored", lo, 3);
    let mut replacement = format!(r#"  // IPv6 prefix: {full} -> {width} bits, preserving the destination class.
  wire [{last}:0] h_compact_tx_data, h_compact_rx_data;
  function [2:0] h_destination_class;
    input [127:0] address;
    h_destination_class = address == 128'h{ll:x} ? 3'd1 :
                          address == 128'h{gua:x} ? 3'd2 :
                          address == 128'h{sn:x} ? 3'd3 :
                          address == 128'h{ALL_NODES:x} ? 3'd4 : 3'd0;
  endfunction
  function [{full_last}:0] h_unpack;
    input [{last}:0] stored;
    input valid;
    reg [127:0] destination;
    begin
      case ({tag})
        3'd1: destination = 128'h{ll:x};
        3'd2: destination = 128'h{gua:x};
        3'd3: destination = 128'h{sn:x};
        3'd4: destination = 128'h{ALL_NODES:x};
        default: destination = 128'h{miss:x};
      endcase
      h_unpack = valid ? {{{store_upper}, destination, {store_lower}}} : {full}'b0;
    end
  endfunction
  assign h_compact_tx_data = {{{upper}, h_destination_class({dst}), {lower}}};
  assign h_rx_data = h_unpack(h_compact_rx_data, h_rx_valid);
`ifdef CHECK_METADATA
  wire [{full_last}:0] h_checked = h_unpack(h_compact_tx_data, 1'b1);
  always @(posedge clk_net)
    if (!rst_net && h_tx_valid && h_tx_ready) begin
      assert ({{h_checked[{full_last}:{dst_end}], h_checked[{low_last}:0]}} === {{{upper}, {lower}}});
      assert (h_destination_class(h_checked[{dst_last}:{lo}]) == h_destination_class({dst}));
      if (h_destination_class({dst}) != 0)
        assert (h_checked[{dst_last}:{lo}] === {dst});
    end
`endif
"#, last=width-1, full_last=full-1, dst_end=lo+128, dst_last=lo+127, low_last=lo-1);
    replacement.push_str(&instance("h", width, "compact_"));
    replace_in_module(rtl, "arty_top_core_ipv6_rx", &instance("h", full, ""), &replacement);
}

// Restrict edits to one named module and an exact instance/connection.
fn replace_in_module(rtl: &mut String, module: &str, old: &str, new: &str) {
    let anchor = format!("module {module}(\n");
    let start = rtl.find(&anchor).unwrap_or_else(|| panic!("missing {module}"));
    let body = rtl[start..].split_once("\nendmodule").unwrap().0;
    let mut matches = body.match_indices(old);
    let offset = matches.next().unwrap_or_else(|| panic!("missing {module} connection: {old}")).0;
    assert!(matches.next().is_none(), "ambiguous {module} connection");
    rtl.replace_range(start + offset..start + offset + old.len(), new);
}

// Move the stateless descriptor conversion to the input of a single
// four-entry RAM-backed queue. Both original two-entry ready boundaries
// are represented by the two logical occupancies inside the chain.
fn fuse_metadata_channels(rtl: &mut String) {
    for (module, channel, width) in [("arty_top_core_ipv4_rx", "i4m", 184),
                                        ("arty_top_core_ipv6_rx", "i6m", 282)] {
        let old = instance("i", IpDesc32::WIDTH, "");
        replace_in_module(rtl, module, &old, "  assign i_tx_ready = im_ready;");
        for (old, new) in [(".inp_data(i_rx_data)", ".inp_data(i_tx_data)"),
                           (".inp_valid(i_rx_valid)", ".inp_valid(i_tx_valid)"),
                           (".inp_ready(i_rx_ready)", ".inp_ready()")] {
            replace_in_module(rtl, module, old, new);
        }
        for declaration in [format!("  wire [{}:0] i_rx_data;\n", IpDesc32::WIDTH - 1),
                            "  wire i_rx_valid;\n".to_owned(), "  wire i_rx_ready;\n".to_owned()] {
            replace_in_module(rtl, module, &declaration, "");
        }
        let old = instance(channel, width, "compact_");
        replace_in_module(rtl, "arty_top_core", &old, &old.replacen("txhdl_chan", "txhdl_chan_chain", 1));
    }

    // IPv4 UDP's metadata adapter runs between u4m and m_chan. Feed its
    // data mapping to the UDP parser from the chain output. The parser sees
    // valid directly and its ready acknowledges the chain, avoiding a
    // combinational dependency between generated sender and receiver.
    let module = "arty_top_core_udp4_rx";
    replace_in_module(rtl, module, &instance("m", Meta::WIDTH, ""),
        "  assign m_rx_data = m_tx_data;\n  assign m_rx_valid = meta_valid;\n  assign meta_ready = m_rx_ready;\n  assign m_tx_ready = m_rx_ready;");
    replace_in_module(rtl, module, ".inp_ready(meta_ready)", ".inp_ready()");
    replace_in_module(rtl, module, ".out_valid(m_tx_valid)", ".out_valid()");
    replace_in_module(rtl, module, "  wire m_tx_valid;\n", "");
    let old = instance("u4m", 184, "compact_");
    replace_in_module(rtl, "arty_top_core", &old, &old.replacen("txhdl_chan", "txhdl_chan_chain", 1));
    rtl.push('\n');
    rtl.push_str(&include_str!("../../../hdl/arty_metadata_chain.v").replace("\r\n", "\n"));
}

pub fn compact<C: ConfigSet>(rtl: &mut String) {
    let core = "arty_top_core";
    let ll = eui64_link_local(C::LOCAL_MAC);
    let gua = C::LOCAL_GUA;
    let v4 = C::LOCAL_IP4 as u128;
    let sn = 0xff02_0000_0000_0000_0000_0001_ff00_0000u128 | solicited_node_low24(ll) as u128;
    let local6 = Pair(ll, gua, None);
    let local_ip = Pair(ll, gua, Some(("family", false, v4)));
    let icmp_dst = ByFlag("multicast", [ll, gua], [sn, ALL_NODES]);
    compact_ipv6_prefix(rtl, ll, gua, sn);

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

    // Carry :: from ICMPv6 through the error mux and the IP arbiter.
    // If the second constant is zero, the ordinary pair already covers ::.
    let control6 = if C::DAD_TRANSMITS != 0 && gua != 0 {
        PairOrZero(ll, gua)
    } else {
        local6
    };
    for name in ["ie6r", "ic6r", "ut6r", "a6r"] {
        let next = match name {
            "ut6r" => Fixed(17),
            "a6r" => Pair(17, 58, None),
            _ => Fixed(58),
        };
        let mut rules = vec![
                ("src_ip", if name == "ut6r" { local6 } else { control6 }),
                ("next", next),
                ("hop", Pair(64, 255, None)),
            ];
        if name == "ut6r" {
            rules.push(("len", Pair((REQ_LEN + 8).into(), (CMAC_LEN + 8).into(), None)));
        }
        specialize::<Ip6TxReq>(rtl, core, name, &rules);
    }
    fuse_metadata_channels(rtl);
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
        assert_eq!(count(&rtl) + 3, count(&full));
        assert_eq!(full.matches(&instance("i", IpDesc32::WIDTH, "")).count(), 2);
        assert_eq!(rtl.matches(&instance("i", IpDesc32::WIDTH, "")).count(), 0);
        assert!(rtl.contains(&instance("h", PrefixHead32::WIDTH - 125, "compact_")));
        assert_eq!(rtl.matches("arty_top_txhdl_chan_chain #(.W(").count(), 3);
        assert_eq!(rtl.matches("bits per slot").count(), 32);
        assert!(!full.contains("compact_tx_data"));
        assert!(rtl.contains(&instance("s6m", 284, "compact_")));
        assert!(rtl.contains(&instance("n4m", 203, "compact_")));
        assert!(rtl.contains(&instance("open6m", 273, "compact_")));
        assert!(rtl.contains(&instance("ie6r", 195, "compact_")));
        assert!(rtl.contains(&instance("ic6r", 195, "compact_")));
        assert!(rtl.contains(&instance("a6r", 196, "compact_")));
        assert!(rtl.contains(&instance("ut6r", 179, "compact_")));
    }

    #[test]
    fn rebuilds_address_from_selected_profile() {
        fn check<C: ConfigSet>() {
            let rtl = split_board::<C>(None, Channels::Compact);
            let extra = usize::from(C::DAD_TRANSMITS != 0 && C::LOCAL_GUA != 0);
            for (name, width) in [("ie6r", 194), ("ic6r", 194), ("a6r", 195)] {
                assert!(rtl.contains(&instance(name, width + extra, "compact_")));
            }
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
