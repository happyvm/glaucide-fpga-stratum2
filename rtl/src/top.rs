// SPDX-License-Identifier: Apache-2.0
//! Arty board wrapper and standalone NTP server core.
//!
//! The standalone server uses the same native 32-bit Ethernet, IP, UDP,
//! ARP, ICMP and NTP units as the client/server cores. FrameByte appears at
//! the MII boundaries, with RxNative32 and TxNative32 providing width
//! conversion, clock-domain crossing and SFD timestamp transport.
//!
//! ArtyTopG wraps a core with the MII RX/TX units and PHY management.
//! ArtyBoard uses Standalone (unsynchronised) while simulation and the
//! Chrony/ntpperf bridges may supply an independent SyncSource.
//! ArtyBoardNative32 is the single-system-clock stratum-2 variant;
//! ArtyBoardSplit32Of is the production 100/50/25 MHz stratum-2 variant.
use crate::arp::ArpEntry;
use crate::clock::DisciplinedClock;
use crate::clocks::{ClkRx, ClkTx};
use crate::config::{Config, ConfigSet};
use crate::control32::{ArpControl32 as Arp, Icmp4Control32 as IcmpEcho, Icmp6Control32 as Icmpv6};
use crate::eth_rx::EthMeta;
use crate::eth_rx32::EthRx32 as EthRx;
use crate::eth_tx::EthHdr;
use crate::eth_tx32::EthTx32 as EthTx;
use crate::fcs32::FcsCheck32 as FcsCheck;
use crate::icmp6_unreachable32::Icmp6Unreachable32;
use crate::icmpv6::NdLearn;
use crate::ntp_icmp::NtpIcmp;
use crate::ip_arb32::{IpArb432 as IpArb4, IpArb632 as IpArb6};
use crate::ip_rx32::IpDesc32;
use crate::ipv4_rx::IpMeta;
use crate::ipv4_tx32::{IpTxReq, Ipv4Tx32 as Ipv4Tx};
use crate::ipv6_rx::Ip6Meta;
use crate::ipv6_tx32::{Ip6TxReq, Ipv6Tx32 as Ipv6Tx};
use crate::mii_rx::MiiRxG;
use crate::mii_tx::MiiTxG;
use crate::native_transport32::{RxNative32, TxNative32};
use crate::ntp_reply_route32::NtpReplyRoute32 as NtpReplyRoute;
use crate::ntp_server::{rl_mult, NtpReplyMeta, RL_LEAK_Q16};
use crate::ntp_server32::NtpServer32Of;
use crate::split_clock::EpochTime;
use crate::ntp_types::{PollMiss, Sample};
use crate::phy_init::{PhyInit, PhyTiming};
use crate::refid::{refid_ipv4, refid_ipv6};
use crate::rx_layers32::{Ipv4Rx32 as Ipv4Rx, Ipv6Datagrams32 as Ipv6Rx, Udp4Native32 as Udp4Rx};
use crate::stream::{FrameByte, Meta, RxStamp};
use crate::stream32::FrameWord32;
use crate::tx_words32::TxCompletion;
use crate::udp4_tx32::{Udp4Tx32 as Udp4Tx, UdpTxReq};
use crate::udp6_tx32::{Udp6Tx32 as Udp6Tx, Udp6TxReq};
use crate::udp_rx32::UdpRx32Of;
use txhdl::comp::trace::Traceable;
use txhdl::comp::{chan, join2, signal, tie, Clock, DefaultClock, In, Out, Rx, Tx, Unit};
use txhdl::netlist::{Lower, Port};
use txhdl::types::{Bit, U};
use txhdl::{lower, Trace};

/// Reference ID of the golden IPv4 replies (192.0.2.99).
pub const GOLDEN_REF_ID: u32 = 0xC000_0263;
/// Reference ID of the golden IPv6 replies (MD5 of 2001:db8::99).
pub const GOLDEN_REF_ID6: u32 = 0xB70A_6091;
/// Reference timestamp of the golden replies.
pub const GOLDEN_REF_TS: u64 = 0xECC5_8CC0_0000_0000;
/// Root delay / dispersion of the golden replies (16.16).
pub const GOLDEN_ROOT_DELAY: u32 = 0x0000_0333;
pub const GOLDEN_ROOT_DISP: u32 = 0x0000_0666;

// ---------------------------------------------------------------------
// Small helper units
// ---------------------------------------------------------------------

pub use crate::clocked_helpers::{Drain, Idle};

// ---------------------------------------------------------------------
// Synchronisation sources
// ---------------------------------------------------------------------

/// Inputs of a synchronisation source: `time` (clock accumulator),
/// `precision`, `poll_log2` (configuration), `samples`, `miss` (from the
/// NTP client, Phase B; idle in Phase A).
pub type SyncIns = (In<U<96>>, In<U<8>>, In<U<8>>, Rx<Sample>, Rx<PollMiss>);
/// Outputs: `synced`, `stratum`, `ref_id`, `ref_id6`, `ref_ts`,
/// `root_delay`, `root_disp` (to `ntp_server`), `trim`, `step`, `step_en`
/// (to `DisciplinedClock`).
pub type SyncOuts = (
    Out<Bit>,
    Out<U<8>>,
    Out<U<32>>,
    Out<U<32>>,
    Out<U<64>>,
    Out<U<32>>,
    Out<U<32>>,
    Out<U<32>>,
    Out<U<96>>,
    Out<Bit>,
);

/// A unit that drives the synchronisation wires of the server and the
/// discipline of the clock (see the module documentation).
pub trait SyncSource: Unit<SyncIns, SyncOuts> + Lower + Port + Traceable + Default {}

/// Phase A on the board: never synchronised (LI 3, stratum 16), free
/// running clock (trim 0, no step).
#[derive(Trace, Default)]
pub struct Standalone {}

#[lower]
impl
    Unit<
        (In<U<96>>, In<U<8>>, In<U<8>>, Rx<Sample>, Rx<PollMiss>),
        (
            Out<Bit>,
            Out<U<8>>,
            Out<U<32>>,
            Out<U<32>>,
            Out<U<64>>,
            Out<U<32>>,
            Out<U<32>>,
            Out<U<32>>,
            Out<U<96>>,
            Out<Bit>,
        ),
    > for Standalone
{
    async fn run(
        &mut self,
        (_time, _precision, _poll_log2, samples, miss): (
            In<U<96>>,
            In<U<8>>,
            In<U<8>>,
            Rx<Sample>,
            Rx<PollMiss>,
        ),
        (synced, stratum, ref_id, ref_id6, ref_ts, root_delay, root_disp, trim, step, step_en): (
            Out<Bit>,
            Out<U<8>>,
            Out<U<32>>,
            Out<U<32>>,
            Out<U<64>>,
            Out<U<32>>,
            Out<U<32>>,
            Out<U<32>>,
            Out<U<96>>,
            Out<Bit>,
        ),
    ) {
        loop {
            DefaultClock::rising().await;
            // Nothing feeds these in Phase A; take whatever comes.
            let _ = samples.recv();
            let _ = miss.recv();
            synced.set(Bit::Zero);
            stratum.set(U::<8>::from(16u8));
            ref_id.set(U::<32>::from(0u32));
            ref_id6.set(U::<32>::from(0u32));
            ref_ts.set(U::<64>::from(0u64));
            root_delay.set(U::<32>::from(0u32));
            root_disp.set(U::<32>::from(0u32));
            trim.set(U::<32>::from(0u32));
            step.set(U::<96>::from(0u32));
            step_en.set(Bit::Zero);
        }
    }
}
impl SyncSource for Standalone {}

/// Simulation: the golden model's server configuration
/// (`tools/golden/vectors/README.md`: reference ids, reference timestamp,
/// root delay and dispersion), free running clock; synchronised at stratum
/// 2 when `SYNCED` ([`FixedSync`]), else `synced = 0`, stratum 16 with the
/// same reference fields ([`FixedUnsync`], the `ntp_unsynchronised` vector).
#[derive(Trace, Default)]
pub struct Fixed<const SYNCED: bool> {}

/// Synchronised at stratum 2 with the golden configuration.
pub type FixedSync = Fixed<true>;
/// Not synchronised, golden reference fields.
pub type FixedUnsync = Fixed<false>;

#[lower]
impl<const SYNCED: bool>
    Unit<
        (In<U<96>>, In<U<8>>, In<U<8>>, Rx<Sample>, Rx<PollMiss>),
        (
            Out<Bit>,
            Out<U<8>>,
            Out<U<32>>,
            Out<U<32>>,
            Out<U<64>>,
            Out<U<32>>,
            Out<U<32>>,
            Out<U<32>>,
            Out<U<96>>,
            Out<Bit>,
        ),
    > for Fixed<SYNCED>
{
    async fn run(
        &mut self,
        (_time, _precision, _poll_log2, samples, miss): (
            In<U<96>>,
            In<U<8>>,
            In<U<8>>,
            Rx<Sample>,
            Rx<PollMiss>,
        ),
        (synced, stratum, ref_id, ref_id6, ref_ts, root_delay, root_disp, trim, step, step_en): (
            Out<Bit>,
            Out<U<8>>,
            Out<U<32>>,
            Out<U<32>>,
            Out<U<64>>,
            Out<U<32>>,
            Out<U<32>>,
            Out<U<32>>,
            Out<U<96>>,
            Out<Bit>,
        ),
    ) {
        loop {
            DefaultClock::rising().await;
            // Nothing feeds these in Phase A; take whatever comes.
            let _ = samples.recv();
            let _ = miss.recv();
            synced.set(Bit::from_bool(SYNCED));
            stratum.set(U::<8>::from(if SYNCED { 2u8 } else { 16u8 }));
            ref_id.set(U::<32>::from(GOLDEN_REF_ID));
            ref_id6.set(U::<32>::from(GOLDEN_REF_ID6));
            ref_ts.set(U::<64>::from(GOLDEN_REF_TS));
            root_delay.set(U::<32>::from(GOLDEN_ROOT_DELAY));
            root_disp.set(U::<32>::from(GOLDEN_ROOT_DISP));
            trim.set(U::<32>::from(0u32));
            step.set(U::<96>::from(0u32));
            step_en.set(Bit::Zero);
        }
    }
}
impl<const SYNCED: bool> SyncSource for Fixed<SYNCED> {}

// ---------------------------------------------------------------------
// Phase B: the client-side discipline (`WithClient`)
// ---------------------------------------------------------------------

pub const fn n_enabled<C: ConfigSet>() -> u8 {
    let mut n = 0;
    let mut i = 0;
    while i < 4 {
        if C::UPSTREAM[i].2 {
            n += 1;
        }
        i += 1;
    }
    n
}

/// Our Reference ID if upstream slot `i` of `C` is the system peer.
pub const fn peer_ref<C: ConfigSet>(i: usize) -> u32 {
    let (v6, addr, _) = C::UPSTREAM[i];
    if v6 {
        refid_ipv6(addr)
    } else {
        refid_ipv4(addr as u32)
    }
}

pub use crate::client_sync::{ClientGlue, ClientSync, ForkSelected};
impl<C: ConfigSet> SyncSource for ClientSync<C> {}

/// Native32 Ethernet/IP/UDP/NTP data path, with MII boundary conversion.
pub type ArtyBoardNative32 = ArtyTopOf<
    crate::phy_init::Board,
    crate::top_native32::ArtyCoreClientNative32<
        ClkRx,
        ClkTx,
        crate::config::Board,
        crate::clock::DisciplinedClock,
    >,
>;

/// Stratum-2 board with the native 32-bit network path.
pub type ArtyBoardWithClient = ArtyBoardNative32;

// ---------------------------------------------------------------------
// The core: everything between the MII byte streams
// ---------------------------------------------------------------------

/// Word-wide transmit path, `clk_sys` to the MII transmit clock.
pub type TxPathOf<T> = TxNative32<DefaultClock, T>;

/// The server path between the MII byte streams, generic in the two MII
/// clocks (`R` receive, `T` transmit), the configuration `C` and the
/// synchronisation source `S`.
///
/// Ports: `raw` (`Rx<FrameByte, R>`, `mii_rx.frames`), `rx_sfd`
/// (`In<Bit, R>`, `mii_rx.sfd`), `tx_sfd`, `tx_underrun` (`In<Bit, T>`,
/// `mii_tx.sfd`, `.underrun`) in; `tx_frames` (`Tx<FrameByte, T>`, to
/// `mii_tx.frames`) and `tx_mute` (suppress a stale reply on MII) out.
#[derive(Trace)]
pub struct ArtyCore<R: Clock, T: Clock, C: ConfigSet, S: SyncSource> {
    pub rx_path: RxNative32<R, DefaultClock>,
    pub fcs: FcsCheck,
    pub eth_rx: EthRx,
    pub arp: Arp,
    pub ipv4_rx: Ipv4Rx,
    pub icmp4: IcmpEcho,
    pub errors4: NtpIcmp<false>,
    pub errors6: NtpIcmp<true>,
    pub udp4_rx: Udp4Rx,
    pub ipv6_rx: Ipv6Rx,
    pub icmp6: Icmpv6,
    pub udp6_rx: UdpRx32Of<false>,
    pub unreachable6: Icmp6Unreachable32<false>,
    pub server: NtpServer32Of<crate::config::Board, false, true>,
    pub epoch_time: EpochTime,
    pub route: NtpReplyRoute,
    pub lat: crate::clocked_helpers::LatAdj,
    pub udp4_tx: Udp4Tx,
    pub udp6_tx: Udp6Tx,
    pub arb4: IpArb4,
    pub arb6: IpArb6,
    pub ipv4_tx: Ipv4Tx,
    pub ipv6_tx: Ipv6Tx,
    pub tx_arb: TxArbOf,
    pub eth_tx: EthTx,
    pub tx_path: TxPathOf<T>,
    pub cfg: Config<C>,
    pub clock: DisciplinedClock,
    pub sync: S,
    pub idle_resolve: Idle<U<32>>,
    pub idle_lookup: Idle<U<32>>,
    pub idle_h3: Idle<EthHdr>,
    pub idle_p3: Idle<FrameWord32>,
    pub idle_nd_resolve: Idle<U<128>>,
    pub drain_nd_learn: Drain<NdLearn>,
    pub idle_samples: Idle<Sample>,
    pub idle_miss: Idle<PollMiss>,
    pub drain_lookup: Drain<ArpEntry>,
    pub drain_stamps: Drain<TxCompletion>,
}

/// The output arbiter (four sources).
pub type TxArbOf = crate::tx_arb32::TxArb32;

impl<R: Clock, T: Clock, C: ConfigSet, S: SyncSource> Default for ArtyCore<R, T, C, S> {
    fn default() -> Self {
        ArtyCore {
            rx_path: Default::default(),
            fcs: Default::default(),
            eth_rx: Default::default(),
            arp: Default::default(),
            ipv4_rx: Default::default(),
            icmp4: Default::default(),
            errors4: Default::default(),
            errors6: Default::default(),
            udp4_rx: Default::default(),
            ipv6_rx: Default::default(),
            icmp6: Default::default(),
            udp6_rx: Default::default(),
            unreachable6: Default::default(),
            server: Default::default(),
            epoch_time: Default::default(),
            route: Default::default(),
            lat: Default::default(),
            udp4_tx: Default::default(),
            udp6_tx: Default::default(),
            arb4: Default::default(),
            arb6: Default::default(),
            ipv4_tx: Default::default(),
            ipv6_tx: Default::default(),
            tx_arb: Default::default(),
            eth_tx: Default::default(),
            tx_path: Default::default(),
            cfg: Default::default(),
            clock: Default::default(),
            sync: Default::default(),
            idle_resolve: Default::default(),
            idle_lookup: Default::default(),
            idle_h3: Default::default(),
            idle_p3: Default::default(),
            idle_nd_resolve: Default::default(),
            drain_nd_learn: Default::default(),
            idle_samples: Default::default(),
            idle_miss: Default::default(),
            drain_lookup: Default::default(),
            drain_stamps: Default::default(),
        }
    }
}

#[lower]
impl<R: Clock, T: Clock, C: ConfigSet, S: SyncSource>
    Unit<(Rx<FrameByte, R>, In<Bit, R>, In<Bit, T>, In<Bit, T>, In<Bit, DefaultClock>), (Tx<FrameByte, T>, Out<Bit, T>)>
    for ArtyCore<R, T, C, S>
{
    async fn run(
        &mut self,
        (raw, rx_sfd, tx_sfd, tx_underrun, _phy_online): (Rx<FrameByte, R>, In<Bit, R>, In<Bit, T>, In<Bit, T>, In<Bit, DefaultClock>),
        (tx_frames, tx_mute): (Tx<FrameByte, T>, Out<Bit, T>),
    ) {
        // Configuration wires.
        let (local_mac_o, local_mac) = signal::<U<48>, DefaultClock>();
        let (local_ip4_o, local_ip4) = signal::<U<32>, DefaultClock>();
        let (local_ll_o, local_ll) = signal::<U<128>, DefaultClock>();
        let (local_gua_o, local_gua) = signal::<U<128>, DefaultClock>();
        let (gua_valid_o, gua_valid) = signal::<Bit, DefaultClock>();
        let (sn_low_o, sn_low) = signal::<U<24>, DefaultClock>();
        let (gateway_o, _gateway) = signal::<U<32>, DefaultClock>();
        let (gateway6_o, _gateway6) = signal::<U<128>, DefaultClock>();
        let (netmask_o, netmask) = signal::<U<32>, DefaultClock>();
        let (up0_addr_o, _up0_addr) = signal::<U<128>, DefaultClock>();
        let (up0_v6_o, _up0_v6) = signal::<Bit, DefaultClock>();
        let (up0_en_o, _up0_en) = signal::<Bit, DefaultClock>();
        let (up1_addr_o, _up1_addr) = signal::<U<128>, DefaultClock>();
        let (up1_v6_o, _up1_v6) = signal::<Bit, DefaultClock>();
        let (up1_en_o, _up1_en) = signal::<Bit, DefaultClock>();
        let (up2_addr_o, _up2_addr) = signal::<U<128>, DefaultClock>();
        let (up2_v6_o, _up2_v6) = signal::<Bit, DefaultClock>();
        let (up2_en_o, _up2_en) = signal::<Bit, DefaultClock>();
        let (up3_addr_o, _up3_addr) = signal::<U<128>, DefaultClock>();
        let (up3_v6_o, _up3_v6) = signal::<Bit, DefaultClock>();
        let (up3_en_o, _up3_en) = signal::<Bit, DefaultClock>();
        let (poll_log2_o, poll_log2) = signal::<U<8>, DefaultClock>();
        let (precision_o, precision) = signal::<U<8>, DefaultClock>();
        let (rate_limit_o, rate_limit) = signal::<U<16>, DefaultClock>();
        let local_mac_b = local_mac.clone();
        let local_mac_c = local_mac.clone();
        let local_mac_d = local_mac.clone();
        let local_ip4_b = local_ip4.clone();
        let local_ip4_c = local_ip4.clone();
        let local_ip4_d = local_ip4.clone();
        let local_ll_b = local_ll.clone();
        let local_gua_b = local_gua.clone();
        let gua_valid_b = gua_valid.clone();
        let sn_low_b = sn_low.clone();
        let precision_b = precision.clone();

        // Clock and synchronisation wires.
        let (time_o, time) = signal::<U<96>, DefaultClock>();
        let (stepped_o, stepped) = signal::<Bit, DefaultClock>();
        let raw_time = time.clone();
        let (tagged_o, time_b) = signal::<U<96>, DefaultClock>();
        let time_c = time_b.clone();
        let time_d = time.clone();
        let (synced_o, synced) = signal::<Bit, DefaultClock>();
        let (stratum_o, stratum) = signal::<U<8>, DefaultClock>();
        let (ref_id_o, ref_id) = signal::<U<32>, DefaultClock>();
        let (ref_id6_o, ref_id6) = signal::<U<32>, DefaultClock>();
        let (ref_ts_o, ref_ts) = signal::<U<64>, DefaultClock>();
        let (root_delay_o, root_delay) = signal::<U<32>, DefaultClock>();
        let (root_disp_o, root_disp) = signal::<U<32>, DefaultClock>();
        let (trim_o, trim) = signal::<U<32>, DefaultClock>();
        let (step_o, step) = signal::<U<96>, DefaultClock>();
        let (step_en_o, step_en) = signal::<Bit, DefaultClock>();
        let (compare_o, _compare_i) = signal::<Bit, DefaultClock>();
        let (tx_latency_o, tx_latency) = signal::<U<64>, DefaultClock>();
        let (signed_o, _signed) = signal::<Bit, DefaultClock>();
        let (reserve_o, _reserve) = signal::<Bit, DefaultClock>();
        let (control4_o, _control4) = signal::<Bit, DefaultClock>();
        let (control6_o, _control6) = signal::<Bit, DefaultClock>();
        let (arp_grant_o, _arp_grant) = signal::<Bit, DefaultClock>();
        let (finished_o, _finished) = signal::<Bit, DefaultClock>();
        let (body_len_o, _body_len) = signal::<U<16>, DefaultClock>();
        let (route_lat_o, route_lat) = signal::<U<64>, DefaultClock>();

        // Receive path.
        let (rxf_tx, rxf_rx) = chan::<FrameWord32, DefaultClock>();
        let (rxs_tx, rxs_rx) = chan::<RxStamp, DefaultClock>();
        let (fcf_tx, fcf_rx) = chan::<FrameWord32, DefaultClock>();
        let (fcs_tx, fcs_rx) = chan::<RxStamp, DefaultClock>();
        let (arpm_tx, arpm_rx) = chan::<EthMeta, DefaultClock>();
        let (arpp_tx, arpp_rx) = chan::<FrameWord32, DefaultClock>();
        let (v4m_tx, v4m_rx) = chan::<EthMeta, DefaultClock>();
        let (v4p_tx, v4p_rx) = chan::<FrameWord32, DefaultClock>();
        let (v6m_tx, v6m_rx) = chan::<EthMeta, DefaultClock>();
        let (v6p_tx, v6p_rx) = chan::<FrameWord32, DefaultClock>();
        let (i4m_tx, i4m_rx) = chan::<IpMeta, DefaultClock>();
        let (i4p_tx, i4p_rx) = chan::<FrameWord32, DefaultClock>();
        let (u4m_tx, u4m_rx) = chan::<IpMeta, DefaultClock>();
        let (u4p_tx, u4p_rx) = chan::<FrameWord32, DefaultClock>();
        let (i6m_tx, i6m_rx) = chan::<Ip6Meta, DefaultClock>();
        let (i6p_tx, i6p_rx) = chan::<FrameWord32, DefaultClock>();
        let (u6m_tx, u6m_rx) = chan::<IpDesc32, DefaultClock>();
        let (open6m_tx, open6m_rx) = chan::<Meta, DefaultClock>();
        let (open6p_tx, open6p_rx) = chan::<FrameWord32, DefaultClock>();
        let (u6p_tx, u6p_rx) = chan::<FrameWord32, DefaultClock>();
        let (n4m_tx, n4m_rx) = chan::<Meta, DefaultClock>();
        let (n4p_tx, n4p_rx) = chan::<FrameWord32, DefaultClock>();
        let (n6m_tx, n6m_rx) = chan::<Meta, DefaultClock>();
        let (n6p_tx, n6p_rx) = chan::<FrameWord32, DefaultClock>();

        // Transmit path.
        let (rm_tx, rm_rx) = chan::<NtpReplyMeta, DefaultClock>();
        let (rp_tx, rp_rx) = chan::<FrameWord32, DefaultClock>();
        let (q4_tx, q4_rx) = chan::<UdpTxReq, DefaultClock>();
        let (y4_tx, y4_rx) = chan::<FrameWord32, DefaultClock>();
        let (q6_tx, q6_rx) = chan::<Udp6TxReq, DefaultClock>();
        let (y6_tx, y6_rx) = chan::<FrameWord32, DefaultClock>();
        let (ie4r_tx, ie4r_rx) = chan::<IpTxReq, DefaultClock>();
        let (ie4p_tx, ie4p_rx) = chan::<FrameWord32, DefaultClock>();
        let (ut4r_tx, ut4r_rx) = chan::<IpTxReq, DefaultClock>();
        let (ut4p_tx, ut4p_rx) = chan::<FrameWord32, DefaultClock>();
        let (ie6r_tx, ie6r_rx) = chan::<Ip6TxReq, DefaultClock>();
        let (ie6p_tx, ie6p_rx) = chan::<FrameWord32, DefaultClock>();
        let (ic6r_tx, ic6r_rx) = chan::<Ip6TxReq, DefaultClock>();
        let (ic6p_tx, ic6p_rx) = chan::<FrameWord32, DefaultClock>();
        let (ut6r_tx, ut6r_rx) = chan::<Ip6TxReq, DefaultClock>();
        let (ut6p_tx, ut6p_rx) = chan::<FrameWord32, DefaultClock>();
        let (a4r_tx, a4r_rx) = chan::<IpTxReq, DefaultClock>();
        let (a4p_tx, a4p_rx) = chan::<FrameWord32, DefaultClock>();
        let (a6r_tx, a6r_rx) = chan::<Ip6TxReq, DefaultClock>();
        let (a6p_tx, a6p_rx) = chan::<FrameWord32, DefaultClock>();
        let (h0_tx, h0_rx) = chan::<EthHdr, DefaultClock>();
        let (p0_tx, p0_rx) = chan::<FrameWord32, DefaultClock>();
        let (h1_tx, h1_rx) = chan::<EthHdr, DefaultClock>();
        let (p1_tx, p1_rx) = chan::<FrameWord32, DefaultClock>();
        let (h2_tx, h2_rx) = chan::<EthHdr, DefaultClock>();
        let (p2_tx, p2_rx) = chan::<FrameWord32, DefaultClock>();
        let (h3_tx, h3_rx) = chan::<EthHdr, DefaultClock>();
        let (p3_tx, p3_rx) = chan::<FrameWord32, DefaultClock>();
        let (eh_tx, eh_rx) = chan::<EthHdr, DefaultClock>();
        let (ep_tx, ep_rx) = chan::<FrameWord32, DefaultClock>();
        let (ef_tx, ef_rx) = chan::<FrameWord32, DefaultClock>();
        let (st_tx, st_rx) = chan::<TxCompletion, DefaultClock>();

        // Unused ends and client hooks.
        let (res_tx, res_rx) = chan::<U<32>, DefaultClock>();
        // IPv6 neighbor discovery hooks of `icmpv6` (T3.6): no resolver in the
        // server-only top (Phase A), the learned neighbors are drained.
        let (dad_status_o, dad_status) = signal::<U<2>, DefaultClock>();
        let (nd_sfd_o, nd_sfd) = signal::<Bit, DefaultClock>();
        let (nd_flight_o, _nd_flight) = signal::<Bit, DefaultClock>();
        let (nd_result_o, _nd_result) = signal::<U<2>, DefaultClock>();
        let (nud_status_o, _nud_status) = signal::<U<3>, DefaultClock>();
        let (ndres_tx, ndres_rx) = chan::<U<128>, DefaultClock>();
        let (err4beat_o, err4beat) = signal::<U<39>, DefaultClock>();
        let (err4dst_o, err4dst) = signal::<U<128>, DefaultClock>();
        let (err6beat_o, err6beat) = signal::<U<39>, DefaultClock>();
        let (err6dst_o, err6dst) = signal::<U<128>, DefaultClock>();
        let (ndl_tx, ndl_rx) = chan::<NdLearn, DefaultClock>();
        let (lk_tx, lk_rx) = chan::<U<32>, DefaultClock>();
        let (lr_tx, lr_rx) = chan::<ArpEntry, DefaultClock>();
        let (smp_tx, smp_rx) = chan::<Sample, DefaultClock>();
        let (miss_tx, miss_rx) = chan::<PollMiss, DefaultClock>();

        join2(
            join2(
                join2(
                    join2(
                        self.cfg.run(
                            (),
                            (
                                local_mac_o,
                                local_ip4_o,
                                local_ll_o,
                                local_gua_o,
                                gua_valid_o,
                                sn_low_o,
                                gateway_o,
                                gateway6_o,
                                netmask_o,
                                up0_addr_o,
                                up0_v6_o,
                                up0_en_o,
                                up1_addr_o,
                                up1_v6_o,
                                up1_en_o,
                                up2_addr_o,
                                up2_v6_o,
                                up2_en_o,
                                up3_addr_o,
                                up3_v6_o,
                                up3_en_o,
                                poll_log2_o,
                                precision_o,
                                rate_limit_o,
                            ),
                        ),
                        self.clock.run((trim, step, step_en), (time_o, stepped_o)),
                    ),
                    join2(
                        self.sync.run(
                            (time, precision, poll_log2, smp_rx, miss_rx),
                            (
                                synced_o,
                                stratum_o,
                                ref_id_o,
                                ref_id6_o,
                                ref_ts_o,
                                root_delay_o,
                                root_disp_o,
                                trim_o,
                                step_o,
                                step_en_o,
                            ),
                        ),
                        join2(
                            self.epoch_time.run((raw_time, stepped), tagged_o),
                            self.rx_path.run((raw, rx_sfd, time_b), (rxf_tx, rxs_tx)),
                        ),
                    ),
                ),
                join2(
                    join2(
                        self.fcs
                            .run((rxf_rx, rxs_rx), (fcf_tx, fcs_tx)),
                        self.eth_rx.run(
                            (fcf_rx, local_mac, sn_low, fcs_rx),
                            (arpm_tx, arpp_tx, v4m_tx, v4p_tx, v6m_tx, v6p_tx),
                        ),
                    ),
                    join2(
                        self.arp.run(
                            (
                                arpm_rx,
                                arpp_rx,
                                local_mac_b,
                                local_ip4,
                                res_rx,
                                lk_rx,
                                tie(Bit::Zero),
                            ),
                            (h0_tx, p0_tx, lr_tx),
                        ),
                        join2(
                            self.ipv4_rx.run(
                                (v4m_rx, v4p_rx, local_ip4_b, netmask),
                                (i4m_tx, i4p_tx, u4m_tx, u4p_tx),
                            ),
                            self.ipv6_rx.run(
                                (v6m_rx, v6p_rx, local_ll, local_gua, gua_valid, sn_low_b, dad_status),
                                (i6m_tx, i6p_tx, u6m_tx, u6p_tx),
                            ),
                        ),
                    ),
                ),
            ),
            join2(
                join2(
                    join2(
                        join2(
                            join2(
                                self.icmp4.run((i4m_rx, i4p_rx), (ie4r_tx, ie4p_tx, err4beat_o, err4dst_o)),
                                self.errors4.run((err4beat, err4dst), ()),
                            ),
                            self.udp4_rx.run((u4m_rx, u4p_rx), (n4m_tx, n4p_tx)),
                        ),
                        join2(
                            join2(
                                self.icmp6.run(
                                    (
                                        i6m_rx,
                                        i6p_rx,
                                        local_ll_b,
                                        local_gua_b,
                                        gua_valid_b,
                                        local_mac_c,
                                        ndres_rx, nd_sfd, tie(Bit::Zero), tie(U::<8>::from(0u8)),
                                        tie(Bit::Zero), tie(U::<128>::from(0u8)), tie(U::<48>::from(0u8)),
                                    ),
                                    (ie6r_tx, ie6p_tx, ndl_tx, err6beat_o, err6dst_o, nd_result_o, nd_flight_o, dad_status_o, nud_status_o),
                                ),
                                self.errors6.run((err6beat, err6dst), ()),
                            ),
                            join2(
                                self.unreachable6.run(
                                    (u6m_rx, u6p_rx, ie6r_rx, ie6p_rx),
                                    (open6m_tx, open6p_tx, ic6r_tx, ic6p_tx),
                                ),
                                self.udp6_rx.run(
                                    (open6m_rx, open6p_rx, tie(U::<16>::from(123u16))),
                                    (n6m_tx, n6p_tx),
                                ),
                            ),
                        ),
                    ),
                    join2(
                        self.server.run(
                            (
                                n4m_rx,
                                n4p_rx,
                                n6m_rx,
                                n6p_rx,
                                time_c,
                                synced,
                                stratum,
                                ref_id,
                                ref_id6,
                                ref_ts,
                                root_delay,
                                root_disp,
                                precision_b,
                                tx_latency,
                                rate_limit,
                                tie(Bit::from_bool(C::KOD_ENABLE)),
                                tie(U::<64>::new(rl_mult(C::RATE_SECRET) as u128)),
                                tie(U::<16>::from(RL_LEAK_Q16)),
                                tie(U::<128>::from(0u8)),
                                tie(U::<12>::from(0u8)),
                            ),
                            (rm_tx, rp_tx, compare_o),
                        ),
                        join2(
                            join2(
                                self.route.run((rm_rx, rp_rx, tie(U::<8>::from(0u8)), tie(U::<8>::from(0u8)),
                                        tie(Bit::Zero), tie(Bit::Zero), tie(Bit::Zero), tie(Bit::Zero), tie(Bit::Zero)),
                                        (q4_tx, y4_tx, q6_tx, y6_tx, route_lat_o, signed_o, reserve_o)),
                                self.lat.run((route_lat, tie(U::<64>::from(0u64))), tx_latency_o),
                            ),
                            join2(
                                self.udp4_tx
                                    .run((q4_rx, y4_rx, local_ip4_c), (ut4r_tx, ut4p_tx)),
                                self.udp6_tx.run((q6_rx, y6_rx), (ut6r_tx, ut6p_tx)),
                            ),
                        ),
                    ),
                ),
                join2(
                    join2(
                        join2(
                            self.arb4
                                .run((ie4r_rx, ie4p_rx, ut4r_rx, ut4p_rx, tie(Bit::Zero)), (a4r_tx, a4p_tx, control4_o)),
                            self.arb6
                                .run((ic6r_rx, ic6p_rx, ut6r_rx, ut6p_rx, tie(Bit::Zero)), (a6r_tx, a6p_tx, control6_o)),
                        ),
                        join2(
                            self.ipv4_tx
                                .run((a4r_rx, a4p_rx, local_ip4_d), (h1_tx, p1_tx)),
                            self.ipv6_tx.run((a6r_rx, a6p_rx), (h2_tx, p2_tx)),
                        ),
                    ),
                    join2(
                        join2(
                            self.tx_arb.run(
                                (h0_rx, p0_rx, h1_rx, p1_rx, h2_rx, p2_rx, h3_rx, p3_rx, tie(Bit::Zero)),
                                (eh_tx, ep_tx, arp_grant_o),
                            ),
                            join2(
                                self.eth_tx.run((eh_rx, ep_rx, local_mac_d, tie(Bit::Zero), tie(Bit::Zero)), (ef_tx, body_len_o, finished_o)),
                                self.tx_path
                                    .run((ef_rx, time_d, tx_sfd, tx_underrun), (st_tx, tx_frames, tx_mute, nd_sfd_o)),
                            ),
                        ),
                        join2(
                            join2(
                                join2(
                                    self.idle_resolve.run((), res_tx),
                                    self.idle_lookup.run((), lk_tx),
                                ),
                                join2(self.idle_h3.run((), h3_tx), self.idle_p3.run((), p3_tx)),
                            ),
                            join2(
                                join2(
                                    self.idle_samples.run((), smp_tx),
                                    self.idle_miss.run((), miss_tx),
                                ),
                                join2(
                                    join2(
                                        self.drain_lookup.run(lr_rx, ()),
                                        self.drain_stamps.run(st_rx, ()),
                                    ),
                                    join2(
                                        self.idle_nd_resolve.run((), ndres_tx),
                                        self.drain_nd_learn.run(ndl_rx, ()),
                                    ),
                                ),
                            ),
                        ),
                    ),
                ),
            ),
        )
        .await;
    }
}

// ---------------------------------------------------------------------
// The top: MII units, PHY management, core
// ---------------------------------------------------------------------

/// The core of a top (what sits between the MII units): [`ArtyCore`] (the
/// server path, Phase A) or [`ArtyCoreClientNative32`](crate::top_native32::ArtyCoreClientNative32)
/// (server and NTP client, the stratum-2 board), at the board's MII clocks.
/// The SFD convention is part of the core interface. Pairing a launch
/// strobe with the bias for a registered strobe costs one full MII cycle.
pub trait TopCore<R: Clock = ClkRx, T: Clock = ClkTx, const LAUNCH_SFD: bool = false>:
    Unit<(Rx<FrameByte, R>, In<Bit, R>, In<Bit, T>, In<Bit, T>, In<Bit, DefaultClock>), (Tx<FrameByte, T>, Out<Bit, T>)>
    + Lower
    + Port
    + Traceable
    + Default
{
}
impl<R: Clock, T: Clock, C: ConfigSet, S: SyncSource> TopCore<R, T> for ArtyCore<R, T, C, S> {}

/// The design as the board wrapper instantiates it (module `arty_top`),
/// generic in its core `K` ([`TopCore`]); [`ArtyTop`] is the server-only
/// form (core [`ArtyCore`]), [`ArtyBoardWithClient`] the stratum-2 board.
///
/// Ports: `rxd` (`In<U<4>, ClkRx>`), `rx_dv`, `rx_er` (`In<Bit, ClkRx>`),
/// `mdio_i` (`In<Bit>`) in; `txd` (`Out<U<4>, ClkTx>`), `tx_en`
/// (`Out<Bit, ClkTx>`), `phy_rstn`, `mdc`, `mdio_o`, `mdio_oe`, `link_up`,
/// `id_ok`, `phy_ready` (`Out<Bit>`, `clk_sys`) out. `txd`/`tx_en` come
/// straight from `mii_tx`'s registers (IOB-packable); `rxd`/`rx_dv`/`rx_er`
/// use dedicated input capture in the board build. The netlist adds `clk`
/// (`clk_sys`), `clk_rx`, `clk_tx` and `rst`.
#[derive(Trace)]
pub struct ArtyTopG<
    R: Clock,
    T: Clock,
    P: PhyTiming,
    K: TopCore<R, T, LAUNCH_SFD>,
    const CAPTURE_PINS: bool = false,
    const LAUNCH_SFD: bool = false,
> {
    pub mii_rx: MiiRxG<R, CAPTURE_PINS>,
    pub mii_tx: MiiTxG<T, LAUNCH_SFD>,
    pub phy: PhyInit<P>,
    pub core: K,
}

impl<
        R: Clock, T: Clock, P: PhyTiming, K: TopCore<R, T, LAUNCH_SFD>,
        const CAPTURE_PINS: bool, const LAUNCH_SFD: bool,
    > Default
    for ArtyTopG<R, T, P, K, CAPTURE_PINS, LAUNCH_SFD>
{
    fn default() -> Self {
        ArtyTopG {
            mii_rx: Default::default(),
            mii_tx: Default::default(),
            phy: Default::default(),
            core: Default::default(),
        }
    }
}

/// The top at the board's MII clocks `ClkRx`/`ClkTx`; [`ArtyTopG`] takes
/// them as parameters (the pin-level tests simulate the real 25 MHz ratio).
pub type ArtyTopOf<P, K, const LAUNCH_SFD: bool = false> =
    ArtyTopG<ClkRx, ClkTx, P, K, true, LAUNCH_SFD>;

/// The server-only top: core [`ArtyCore`] with configuration `C` and
/// synchronisation source `S` (Phase A; the system tests of `top.rs`).
pub type ArtyTop<C, S, P> = ArtyTopOf<P, ArtyCore<ClkRx, ClkTx, C, S>>;

/// [`ArtyTop`] with the MII clocks as parameters (pin-level tests).
pub type ArtyTopClk<R, T, C, S, P> = ArtyTopG<R, T, P, ArtyCore<R, T, C, S>>;

/// The board build: `Board` addresses, never synchronised (Phase A), real
/// PHY timings.
pub type ArtyBoard = ArtyTop<crate::config::Board, Standalone, crate::phy_init::Board>;

#[lower]
impl<
        R: Clock, T: Clock, P: PhyTiming, K: TopCore<R, T, LAUNCH_SFD>,
        const CAPTURE_PINS: bool, const LAUNCH_SFD: bool,
    >
    Unit<
        (In<U<4>, R>, In<Bit, R>, In<Bit, R>, In<Bit>),
        (
            Out<U<4>, T>,
            Out<Bit, T>,
            Out<Bit>,
            Out<Bit>,
            Out<Bit>,
            Out<Bit>,
            Out<Bit>,
            Out<Bit>,
            Out<Bit>,
        ),
    > for ArtyTopG<R, T, P, K, CAPTURE_PINS, LAUNCH_SFD>
{
    async fn run(
        &mut self,
        (rxd, rx_dv, rx_er, mdio_i): (In<U<4>, R>, In<Bit, R>, In<Bit, R>, In<Bit>),
        (txd, tx_en, phy_rstn, mdc, mdio_o, mdio_oe, link_up, id_ok, phy_ready): (
            Out<U<4>, T>,
            Out<Bit, T>,
            Out<Bit>,
            Out<Bit>,
            Out<Bit>,
            Out<Bit>,
            Out<Bit>,
            Out<Bit>,
            Out<Bit>,
        ),
    ) {
        let (raw_tx, raw_rx) = chan::<FrameByte, R>();
        let (rsfd_o, rsfd) = signal::<Bit, R>();
        let (txf_tx, txf_rx) = chan::<FrameByte, T>();
        let (tsfd_o, tsfd) = signal::<Bit, T>();
        let (mute_o, mute) = signal::<Bit, T>();
        let (und_o, und) = signal::<Bit, T>();
        let (online_o, online) = signal::<Bit, DefaultClock>();
        join2(
            join2(
                self.mii_rx.run((rxd, rx_dv, rx_er), (raw_tx, rsfd_o)),
                self.mii_tx.run((txf_rx, mute), (txd, tx_en, tsfd_o, und_o)),
            ),
            join2(
                self.phy.run(
                    (tie(U::<5>::new(1)), mdio_i),
                    (phy_rstn, mdc, mdio_o, mdio_oe, link_up, id_ok, phy_ready, online_o),
                ),
                self.core.run((raw_rx, rsfd, tsfd, und, online), (txf_tx, mute_o)),
            ),
        )
        .await;
    }
}

/// Netlist guard for the board build (used by `top_gen`).
///
/// A lowered unit that names a local value `rst` gets a `wire rst` in a module whose
/// reset input is also `rst`: a redeclaration Vivado rejects. `icmp_echo` and
/// `icmpv6` used to do so; they now call it `end_all`, so this finds NOTHING to fix.
/// It is kept as a guard: if a unit reintroduces the clash, it renames the local wire
/// to `rst_l` (its declaration, its `assign`, and the guarded `if (rst)` reads TxHDL
/// writes at indent 6) and the build FAILS LOUDLY (assert) so the unit gets fixed at
/// the source; any other use of `rst` in such a module panics rather than guesses.
pub fn fix_rst_clash(v: &str) -> String {
    let mut out = String::with_capacity(v.len() + 64);
    let mut fixed = 0;
    for chunk in v.split_inclusive("endmodule\n") {
        if !chunk.contains("\n  wire rst;\n") {
            out.push_str(chunk);
            continue;
        }
        let mut m = String::with_capacity(chunk.len());
        for line in chunk.split_inclusive('\n') {
            let l = match line.trim_end_matches('\n') {
                "  wire rst;" => "  wire rst_l;\n".to_string(),
                "      if (rst) begin" => "      if (rst_l) begin\n".to_string(),
                t if t.starts_with("  assign rst = ") => {
                    line.replacen("assign rst =", "assign rst_l =", 1)
                }
                "  input rst," | "    if (rst) begin" => line.to_string(),
                t => {
                    let has = t
                        .split(|c: char| !(c.is_ascii_alphanumeric() || c == '_'))
                        .any(|w| w == "rst");
                    assert!(
                        !has,
                        "unexpected use of rst in a module with a local rst: {t}"
                    );
                    line.to_string()
                }
            };
            m.push_str(&l);
        }
        fixed += 1;
        out.push_str(&m);
    }
    assert_eq!(
        fixed, 0,
        "a unit names a local value `rst`: rename it at the source (see fix_rst_clash)"
    );
    out
}

/// Three clock islands: time100, native network50, discipline25MHz.
pub type ArtyBoardSplit32Of<C> = ArtyTopOf<
    crate::phy_init::Board,
    crate::top_split32::ArtyCoreSplit32<
        ClkRx,
        ClkTx,
        C,
        crate::clock::MaskedPipelinedClock,
    >,
    true,
>;

pub type ArtyBoardSplit32 = ArtyBoardSplit32Of<crate::config::Board>;
