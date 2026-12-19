// SPDX-License-Identifier: Apache-2.0
//! `gen_all <module>`: print the Verilog of a design module.
use ntp_fpga::{
    clock::{DisciplinedClock, NtpClock},
    crc32::FrameCrc,
    eth_rx32::EthRx32 as EthRx,
    eth_tx32::EthTx32 as EthTx,
    fcs32::FcsCheck32 as FcsCheck,
    mii_rx::MiiRx,
    mii_tx::MiiTx,
    stream::FrameCounter,
    tx_arb32::TxArb32 as TxArb,
    tx_words32::TxWords32 as TxPath,
};

fn main() {
    match std::env::args().nth(1).as_deref() {
        Some("arp") => print!("{}", ntp_fpga::arp32::ArpWord32::verilog("arp")),
        Some("ipv4_rx") => print!("{}", ntp_fpga::rx_layers32::Ipv4Rx32::verilog("ipv4_rx")),
        Some("ipv4_tx") => print!("{}", ntp_fpga::ipv4_tx32::Ipv4Tx32::verilog("ipv4_tx")),
        Some("icmp_echo") => print!("{}", ntp_fpga::icmp_echo32::IcmpEcho32::verilog("icmp_echo")),
        Some("config_board") => print!(
            "{}",
            ntp_fpga::config::Config::<ntp_fpga::config::Board>::verilog("config_board")
        ),
        Some("udp4_rx") => print!("{}", ntp_fpga::rx_layers32::Udp4Native32::verilog("udp4_rx")),
        Some("udp4_tx") => print!("{}", ntp_fpga::udp4_tx32::Udp4Tx32::verilog("udp4_tx")),
        Some("ipv6_rx") => print!("{}", ntp_fpga::rx_layers32::Ipv6Rx32::verilog("ipv6_rx")),
        Some("ipv6_tx") => print!("{}", ntp_fpga::ipv6_tx32::Ipv6Tx32::verilog("ipv6_tx")),
        Some("icmpv6") => print!("{}", ntp_fpga::icmpv6_32::Icmpv6Word32::verilog("icmpv6")),
        Some("ntp_server") => print!("{}", ntp_fpga::ntp_server32::NtpServer32::verilog("ntp_server")),
        Some("udp6_rx") => print!("{}", ntp_fpga::udp_rx32::UdpRx32::verilog("udp6_rx")),
        Some("udp6_tx") => print!("{}", ntp_fpga::udp6_tx32::Udp6Tx32::verilog("udp6_tx")),
        Some("clock_filter") => print!("{}", ntp_fpga::clock_filter::ClockFilter::verilog("clock_filter")),
        Some("sync_state") => print!("{}", ntp_fpga::sync_state::SyncState::verilog("sync_state")),
        Some("selection") => print!("{}", ntp_fpga::selection::Selection::verilog("selection")),
        Some("servo") => print!("{}", ntp_fpga::servo::Servo::verilog("servo")),
        Some("ntp_demux") => print!("{}", ntp_fpga::ntp_demux32::NtpDemux32::verilog("ntp_demux")),
        Some("ntp_client") => print!("{}", ntp_fpga::ntp_client32::NtpClient32::verilog("ntp_client")),
        Some("nbr_cache") => print!("{}", ntp_fpga::nbr_cache::NbrCache::verilog("nbr_cache")),
        Some("ntp_clock") => print!("{}", NtpClock::verilog("ntp_clock")),
        Some("disciplined_clock") => print!("{}", DisciplinedClock::verilog("disciplined_clock")),
        Some("frame_counter") => print!("{}", FrameCounter::verilog("frame_counter")),
        Some("frame_crc") => print!("{}", FrameCrc::verilog("frame_crc")),
        Some("csum") => print!("{}", ntp_fpga::csum32::Csum32::verilog("csum")),
        Some("mii_rx") => print!("{}", MiiRx::verilog("mii_rx")),
        Some("mii_tx") => print!("{}", MiiTx::verilog("mii_tx")),
        Some("eth_rx") => print!("{}", EthRx::verilog("eth_rx")),
        Some("eth_tx") => print!("{}", EthTx::verilog("eth_tx")),
        Some("fcs_check") => print!("{}", FcsCheck::verilog("fcs_check")),
        Some("tx_arb") => print!("{}", TxArb::verilog("tx_arb")),
        Some("tx_path") => print!("{}", TxPath::verilog("tx_path")),
        Some("rx_path") => print!("{}", ntp_fpga::native_transport32::RxNative32::<ntp_fpga::clocks::ClkRx, txhdl::comp::DefaultClock>::verilog("rx_path")),
        Some("phy_init") => print!(
            "{}",
            ntp_fpga::phy_init::PhyInit::<ntp_fpga::phy_init::Board>::verilog("phy_init")
        ),
        other => {
            eprintln!("unknown module {other:?}");
            std::process::exit(1);
        }
    }
}
