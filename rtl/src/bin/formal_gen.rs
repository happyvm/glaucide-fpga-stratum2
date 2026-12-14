// SPDX-License-Identifier: Apache-2.0
//! `formal_gen <unit>`: print the Verilog of a unit that carries
//! `check!`/`assume!`/`cover!` statements (under `ifdef FORMAL`).
use ntp_fpga::{
    clock::DisciplinedClock, crc32::FrameCrc, eth_rx::EthRx, eth_tx::EthTx, fcs_check::FcsCheck,
    formal_smoke::Digit, mii_rx::MiiRx, mii_tx::MiiTx, tx_arb::TxArb, tx_path::TxPathFormal,
};

fn main() {
    match std::env::args().nth(1).as_deref() {
        Some("arp") => print!("{}", ntp_fpga::arp::Arp::verilog("arp")),
        Some("ipv4_rx") => print!("{}", ntp_fpga::ipv4_rx::Ipv4Rx::verilog("ipv4_rx")),
        Some("ipv4_tx") => print!("{}", ntp_fpga::ipv4_tx::Ipv4Tx::verilog("ipv4_tx")),
        Some("icmp_echo") => print!("{}", ntp_fpga::icmp_echo::IcmpEcho::verilog("icmp_echo")),
        Some("cfg") => print!(
            "{}",
            ntp_fpga::config::Config::<ntp_fpga::config::Board>::verilog("cfg")
        ),
        Some("udp4_rx") => print!("{}", ntp_fpga::udp4_rx::Udp4Rx::verilog("udp4_rx")),
        Some("udp4_tx") => print!("{}", ntp_fpga::udp4_tx::Udp4Tx::verilog("udp4_tx")),
        Some("ipv6_rx") => print!("{}", ntp_fpga::ipv6_rx::Ipv6Rx::verilog("ipv6_rx")),
        Some("ipv6_tx") => print!("{}", ntp_fpga::ipv6_tx::Ipv6Tx::verilog("ipv6_tx")),
        Some("icmpv6") => print!("{}", ntp_fpga::icmpv6::Icmpv6::verilog("icmpv6")),
        Some("ntp_server") => print!("{}", ntp_fpga::ntp_server::NtpServer::verilog("ntp_server")),
        Some("udp6_rx") => print!("{}", ntp_fpga::udp6_rx::Udp6Rx::verilog("udp6_rx")),
        Some("udp6_tx") => print!("{}", ntp_fpga::udp6_tx::Udp6Tx::verilog("udp6_tx")),
        Some("clock_filter") => print!("{}", ntp_fpga::clock_filter::ClockFilter::verilog("clock_filter")),
        Some("sync_state") => print!("{}", ntp_fpga::sync_state::SyncState::verilog("sync_state")),
        Some("entropy") => print!("{}", ntp_fpga::entropy::Entropy::verilog("entropy")),
        Some("selection") => print!("{}", ntp_fpga::selection::Selection::verilog("selection")),
        Some("root_distance_equiv") => print!("{}", ntp_fpga::root_distance::RootDistanceEquiv::verilog("root_distance_equiv")),
        Some("crc_word32") => print!("{}",ntp_fpga::crc_word_equiv32::CrcWordEquiv32::verilog("crc_word32")),
        Some("servo") => print!("{}", ntp_fpga::servo::Servo::verilog("servo")),
        Some("servo_thresholds") => print!("{}", ntp_fpga::servo::ServoThresholdEquiv::verilog("servo_thresholds")),
        Some("ntp_demux") => print!("{}", ntp_fpga::ntp_demux::NtpDemux::verilog("ntp_demux")),
        Some("ipv4_hdr_equiv") => print!(
            "{}",
            ntp_fpga::ipv4_hdr_equiv::Ipv4HdrEquiv::verilog("ipv4_hdr_equiv")
        ),
        Some("ntp_client") => print!("{}", ntp_fpga::ntp_client::NtpClient::verilog("ntp_client")),
        Some("ip_arb4") => print!("{}", ntp_fpga::ip_arb::IpArb4::verilog("ip_arb4")),
        Some("ip_arb6") => print!("{}", ntp_fpga::ip_arb::IpArb6::verilog("ip_arb6")),
        Some("udp_arb4") => print!("{}", ntp_fpga::udp_arb::UdpArb4::verilog("udp_arb4")),
        Some("udp_arb6") => print!("{}", ntp_fpga::udp_arb::UdpArb6::verilog("udp_arb6")),
        Some("meta_arb") => print!("{}", ntp_fpga::udp_arb::MetaArb::verilog("meta_arb")),
        Some("ntp_reply_route") => print!("{}", ntp_fpga::ntp_reply_route::NtpReplyRoute::verilog("ntp_reply_route")),
        Some("nbr_cache") => print!("{}", ntp_fpga::nbr_cache::NbrCache::verilog("nbr_cache")),
        Some("formal_smoke") => print!("{}", Digit::verilog("formal_smoke")),
        Some("crc_equiv") => print!("{}", ntp_fpga::crc_equiv::CrcEquiv::verilog("crc_equiv")),
        Some("frame_crc") => print!("{}", FrameCrc::verilog("frame_crc")),
        Some("csum") => print!("{}", ntp_fpga::csum::Csum::verilog("csum")),
        Some("csum32") => print!("{}", ntp_fpga::csum32::Csum32::verilog("csum32")),
        Some("csum16_equiv") => print!("{}", ntp_fpga::csum32::FoldedSumEquiv::verilog("csum16_equiv")),
        Some("udp_rx32") => print!("{}", ntp_fpga::udp_rx32::UdpRx32::verilog("udp_rx32")),
        Some("pack32") => print!("{}", ntp_fpga::stream32::Pack32::<txhdl::comp::DefaultClock>::verilog("pack32")),
        Some("mii_rx") => print!("{}", MiiRx::verilog("mii_rx")),
        Some("mii_tx") => print!("{}", MiiTx::verilog("mii_tx")),
        Some("eth_rx") => print!("{}", EthRx::verilog("eth_rx")),
        Some("eth_tx") => print!("{}", EthTx::verilog("eth_tx")),
        Some("fcs_check") => print!("{}", FcsCheck::verilog("fcs_check")),
        Some("tx_arb") => print!("{}", TxArb::verilog("tx_arb")),
        // 16-byte buffer instance: the proof does not need the real depth.
        Some("tx_path") => print!("{}", TxPathFormal::verilog("tx_path")),
        Some(u @ ("rx_ingress" | "rx_egress")) => {
            print!("{}", ntp_fpga::rx_path::formal_verilog(u))
        }
        // Shrunken timing instance: same logic, short delays.
        Some("phy_init") => print!(
            "{}",
            ntp_fpga::phy_init::PhyInit::<ntp_fpga::phy_init::Formal>::verilog("phy_init")
        ),
        Some("disciplined_clock") => print!("{}", DisciplinedClock::verilog("disciplined_clock")),
        other => {
            eprintln!("unknown unit {other:?}");
            std::process::exit(1);
        }
    }
}
