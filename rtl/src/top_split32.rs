// SPDX-License-Identifier: Apache-2.0
//! Word-wide NTP client/server and control data paths. Frame byte ports occur
//! at the MII boundary.
use crate::clocks::{ClkNet50 as DefaultClock, ClkSync25 as Slow};
use crate::native_transport32::{RxNative32, TxNative32};
use crate::net50::arp::ArpEntry;
use crate::net50::clocked_helpers::Idle;
use crate::net50::tx_schedule::TxSchedule;
use crate::net50::config::{Config, ConfigSet};
use crate::net50::control32::{
    ArpControl32 as Arp, Icmp4Control32 as IcmpEcho, Icmp6Control32 as Icmpv6,
};
use crate::net50::entropy::{Entropy, EntropyEventReceive, EntropyEventSend};
use crate::net50::eth_rx::EthMeta;
use crate::net50::eth_rx32::EthRx32 as EthRx;
use crate::net50::eth_tx::EthHdr;
use crate::net50::eth_tx32::EthTx32 as EthTx;
use crate::net50::fcs32::FcsCheck32 as FcsCheck;
use crate::net50::icmp6_unreachable32::Icmp6Unreachable32;
use crate::net50::icmpv6::{NdEntry, NdLearn};
use crate::net50::ntp_icmp::NtpIcmp;
use crate::net50::ip_arb32::{IpArb432 as IpArb4, IpArb632 as IpArb6};
use crate::net50::ip_rx32::IpDesc32;
use crate::net50::ipv4_rx::IpMeta;
use crate::net50::icmp4_unreachable32::Icmp4Unreachable32;
use crate::net50::ipv4_tx32::{IpTxReq, Ipv4Tx32 as Ipv4Tx};
use crate::net50::ipv6_rx::Ip6Meta;
use crate::net50::ipv6_tx32::{Ip6TxReq, Ipv6Tx32 as Ipv6Tx};
use crate::net50::nbr_cache::{NbrCache, NudEvents, NudFeedback};
use crate::net50::ntp_client32::NtpClient32Of;
use crate::net50::ntp_demux32::NtpDemux32 as NtpDemux;
use crate::net50::ntp_reply_route32::{
    NtpReplyRoute32 as NtpReplyRoute, TX_LATENCY_V4, TX_LATENCY_V6,
};
use crate::net50::ntp_server::{rl_mult, NtpReplyMeta, RL_LEAK_Q16};
use crate::net50::ntp_server32::{NtpServer32Of, TxStampInput};
use crate::net50::rx_layers32::{
    Ipv4Datagrams32 as Ipv4Rx, Ipv6Datagrams32 as Ipv6Rx, UdpDatagrams32,
};
use crate::net50::tx_arb32::TxArb32 as TxArbOf;
use crate::net50::udp4_tx32::{Udp4Tx32 as Udp4Tx, UdpTxReq};
use crate::net50::udp6_tx32::{Udp6Tx32 as Udp6Tx, Udp6TxReq};
use crate::net50::udp_arb32::{MetaArb32 as MetaArb, UdpArb432 as UdpArb4, UdpArb632 as UdpArb6};
use crate::net50::udp_rx32::UdpRx32Of;
use crate::ntp_types::{PollMiss, Sample};
use crate::split_clock::{
    ClockCommand, ControlCross, Cross, EpochTime, EventCross, MaskedCommandReceive, SlowDiscipline, TimeFeed,
};
use crate::stream::{FrameByte, Meta, RxStamp};
use crate::stream32::FrameWord32;
use crate::top::TopCore;
use crate::top_client::ClockSource;
use crate::tx_words32::TxCompletion;
use txhdl::comp::DefaultClock as Fast;
use txhdl::comp::{chan, join2, signal, tie, Clock, In, Out, Rx, Tx, Unit};
use txhdl::types::{Bit, U};
use txhdl::{lower, Trace};

/// The route and the arbiters exchange direct wires in both directions.
/// In the circuit, reserve depends only on registered hold and drain. In
/// Rust we must publish that value before polling the arbiters, then run
/// the route with their current grants. Similarly, publish the service
/// pulse before evaluating the client. Check both outputs on every edge.
/// The structural lowering connects the route output directly as usual.
async fn schedule_tx<R: std::future::Future<Output = ()>, L: std::future::Future<Output = ()>>(
    hold: txhdl::comp::Reg<U<9>, DefaultClock>,
    drain: txhdl::comp::Reg<U<14>, DefaultClock>,
    reserve: Out<Bit, DefaultClock>,
    route: impl FnOnce(Out<Bit, DefaultClock>) -> R,
    phase: (txhdl::comp::Reg<Bit, DefaultClock>, txhdl::comp::Reg<Bit, DefaultClock>),
    progress: txhdl::comp::Reg<U<19>, DefaultClock>,
    tx_period: Out<Bit, DefaultClock>,
    latency: impl FnOnce(Out<Bit, DefaultClock>) -> L,
    grants: impl std::future::Future<Output = ()>,
) {
    let (observed_o, observed) = signal::<Bit, DefaultClock>();
    let (observed_period_o, observed_period) = signal::<Bit, DefaultClock>();
    let service = || Bit::from_bool(phase.0.get() != phase.1.get() && progress.get() == 0x7ffffu32);
    let reserved = || Bit::from_bool(hold.get() != 0u8 || drain.get() != 0u8);
    let publish = async {
        loop {
            DefaultClock::rising().await;
            reserve.set(reserved());
            tx_period.set(service());
        }
    };
    let check = async {
        loop {
            DefaultClock::rising().await;
            assert_eq!(observed_period.get(), service(), "TX service pulse changed during evaluation");
            assert_eq!(observed.get(), reserved(), "TX reservation changed during evaluation");
        }
    };
    join2(
        join2(publish, grants),
        join2(route(observed_o), join2(latency(observed_period_o), check)),
    )
    .await;
}
pub const CLIENT_TX_LATENCY_V4: u64 = TX_LATENCY_V4;
pub const CLIENT_TX_LATENCY_V6: u64 = TX_LATENCY_V6;
/// The board waits for the 100 Mb/s MII calendar before admission. A
/// byte-rate throughput model can run pipelined without this timing contract.
#[derive(Trace)]
pub struct ArtyCoreSplit32<R: Clock, T: Clock, C: ConfigSet, K: ClockSource, const MII_ADMISSION: bool = true> {
    pub word_rx_cross: Cross<FrameWord32, Fast, DefaultClock>,
    pub stamp_rx_cross: Cross<RxStamp, Fast, DefaultClock>,
    pub word_tx_cross: Cross<FrameWord32, DefaultClock, Fast>,
    pub command_cross: ControlCross<ClockCommand, Slow, Fast>,
    pub command_receive: MaskedCommandReceive,
    pub time_network: TimeFeed<DefaultClock, 2>,
    pub time_sync: TimeFeed<Slow, 4>,
    pub epoch_time: EpochTime,
    /// Buffer mixed MTU bursts and transmit-path backpressure.
    pub rx_path: RxNative32<R, Fast, 11, 2048, 12>,
    pub fcs: FcsCheck,
    pub eth_rx: EthRx,
    pub arp: Arp,
    pub ipv4_rx: Ipv4Rx,
    pub icmp4: IcmpEcho,
    pub unreachable4: Icmp4Unreachable32,
    pub errors4: NtpIcmp<false>,
    pub errors6: NtpIcmp<true>,
    pub udp4_rx: UdpDatagrams32<false, true>,
    pub ipv6_rx: Ipv6Rx,
    pub icmp6: Icmpv6,
    pub udp6_rx: UdpRx32Of<true>,
    pub unreachable6: Icmp6Unreachable32<true>,
    pub demux4: NtpDemux,
    pub demux6: NtpDemux,
    pub cmerge: MetaArb,
    pub client: NtpClient32Of<true, C>,
    pub entropy: Entropy,
    pub entropy_receive: EntropyEventReceive,
    pub entropy_send: EntropyEventSend,
    pub nbr: NbrCache,
    pub nud_events: NudEvents,
    pub nud_feedback: NudFeedback,
    pub server: NtpServer32Of<C, true>,
    pub route: NtpReplyRoute,
    pub lat: TxSchedule<T>,
    pub uarb4: UdpArb4,
    pub uarb6: UdpArb6,
    pub udp4_tx: Udp4Tx,
    pub udp6_tx: Udp6Tx,
    pub arb4: IpArb4,
    pub arb6: IpArb6,
    pub ipv4_tx: Ipv4Tx,
    pub ipv6_tx: Ipv6Tx,
    pub tx_arb: TxArbOf,
    pub eth_tx: EthTx,
    /// Tagged completions, with SFD sampled on the launch edge.
    pub tx_path: TxNative32<Fast, T, true, true>,
    pub cfg: Config<C>,
    pub clock: K,
    pub sync: SlowDiscipline<C>,
    pub idle_h3: Idle<EthHdr>,
    pub idle_p3: Idle<FrameWord32>,
    /// One completion per transmitted frame; the network consumer accepts
    /// one per cycle. Even the shortest Gigabit frame leaves enough time
    /// for the acknowledged event channel to finish its handshake.
    pub stamp_tx_cross: EventCross<TxCompletion, Fast, DefaultClock>,
    pub stamp_input: TxStampInput,
}

impl<R: Clock, T: Clock, C: ConfigSet, K: ClockSource, const MII_ADMISSION: bool> Default
    for ArtyCoreSplit32<R, T, C, K, MII_ADMISSION>
{
    fn default() -> Self {
        ArtyCoreSplit32 {
            word_rx_cross: Default::default(),
            stamp_rx_cross: Default::default(),
            word_tx_cross: Default::default(),
            command_cross: Default::default(),
            command_receive: Default::default(),
            time_network: Default::default(),
            time_sync: Default::default(),
            epoch_time: Default::default(),
            rx_path: Default::default(),
            fcs: Default::default(),
            eth_rx: Default::default(),
            arp: Default::default(),
            ipv4_rx: Default::default(),
            icmp4: Default::default(),
            unreachable4: Default::default(),
            errors4: Default::default(),
            errors6: Default::default(),
            udp4_rx: Default::default(),
            ipv6_rx: Default::default(),
            icmp6: Default::default(),
            udp6_rx: Default::default(),
            unreachable6: Default::default(),
            demux4: Default::default(),
            demux6: Default::default(),
            cmerge: Default::default(),
            client: Default::default(),
            entropy: Default::default(),
            entropy_receive: Default::default(),
            entropy_send: Default::default(),
            nbr: Default::default(),
            nud_events: Default::default(),
            nud_feedback: Default::default(),
            server: Default::default(),
            route: Default::default(),
            lat: Default::default(),
            uarb4: Default::default(),
            uarb6: Default::default(),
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
            idle_h3: Default::default(),
            idle_p3: Default::default(),
            stamp_tx_cross: Default::default(),
            stamp_input: Default::default(),
        }
    }
}

impl<R: Clock, T: Clock, C: ConfigSet, K: ClockSource> TopCore<R, T, true>
    for ArtyCoreSplit32<R, T, C, K>
{
}

#[lower]
impl<R: Clock, T: Clock, C: ConfigSet, K: ClockSource, const MII_ADMISSION: bool>
    Unit<(Rx<FrameByte, R>, In<Bit, R>, In<Bit, T>, In<Bit, T>, In<Bit, Fast>), (Tx<FrameByte, T>, Out<Bit, T>)>
    for ArtyCoreSplit32<R, T, C, K, MII_ADMISSION>
{
    async fn run(
        &mut self,
        (raw, rx_sfd, tx_sfd, tx_underrun, phy_online): (Rx<FrameByte, R>, In<Bit, R>, In<Bit, T>, In<Bit, T>, In<Bit, Fast>),
        (tx_frames, tx_mute): (Tx<FrameByte, T>, Out<Bit, T>),
    ) {
        // Configuration wires.
        let (local_mac_o, local_mac) = signal::<U<48>, DefaultClock>();
        let (local_ip4_o, local_ip4) = signal::<U<32>, DefaultClock>();
        let (local_ll_o, local_ll) = signal::<U<128>, DefaultClock>();
        let (local_gua_o, local_gua) = signal::<U<128>, DefaultClock>();
        let (gua_valid_o, gua_valid) = signal::<Bit, DefaultClock>();
        let (sn_low_o, sn_low) = signal::<U<24>, DefaultClock>();
        let (gateway_o, gateway) = signal::<U<32>, DefaultClock>();
        let (gateway6_o, gateway6) = signal::<U<128>, DefaultClock>();
        let (netmask_o, netmask) = signal::<U<32>, DefaultClock>();
        let (up0_addr_o, up0_addr) = signal::<U<128>, DefaultClock>();
        let (up0_v6_o, up0_v6) = signal::<Bit, DefaultClock>();
        let (up0_en_o, up0_en) = signal::<Bit, DefaultClock>();
        let (up1_addr_o, up1_addr) = signal::<U<128>, DefaultClock>();
        let (up1_v6_o, up1_v6) = signal::<Bit, DefaultClock>();
        let (up1_en_o, up1_en) = signal::<Bit, DefaultClock>();
        let (up2_addr_o, up2_addr) = signal::<U<128>, DefaultClock>();
        let (up2_v6_o, up2_v6) = signal::<Bit, DefaultClock>();
        let (up2_en_o, up2_en) = signal::<Bit, DefaultClock>();
        let (up3_addr_o, up3_addr) = signal::<U<128>, DefaultClock>();
        let (up3_v6_o, up3_v6) = signal::<Bit, DefaultClock>();
        let (up3_en_o, up3_en) = signal::<Bit, DefaultClock>();
        let (poll_log2_o, poll_log2) = signal::<U<8>, DefaultClock>();
        let (precision_o, precision) = signal::<U<8>, DefaultClock>();
        let (rate_limit_o, rate_limit) = signal::<U<16>, DefaultClock>();
        let local_mac_b = local_mac.clone();
        let local_mac_c = local_mac.clone();
        let local_mac_d = local_mac.clone();
        let local_mac_e = local_mac.clone();
        let netmask_rx = netmask.clone();
        let local_ip4_b = local_ip4.clone();
        let local_ip4_c = local_ip4.clone();
        let local_ip4_d = local_ip4.clone();
        let local_ip4_e = local_ip4.clone();
        let local_ip4_f = local_ip4.clone();
        let (quote4_o, quote4) = signal::<U<128>, DefaultClock>();
        let (mac4_o, mac4) = signal::<U<48>, DefaultClock>();
        let (observe4_o, observe4) = signal::<U<52>, DefaultClock>();
        let local_ll_b = local_ll.clone();
        let local_ll_c = local_ll.clone();
        let local_gua_b = local_gua.clone();
        let local_gua_c = local_gua.clone();
        let gua_valid_b = gua_valid.clone();
        let gua_valid_c = gua_valid.clone();
        let sn_low_b = sn_low.clone();
        let precision_b = precision.clone();
        let precision_c = precision.clone();
        let poll_log2_b = poll_log2.clone();

        // Clock and synchronisation wires.
        let (time_o, time) = signal::<U<96>, DefaultClock>();
        let (fast_time_o, fast_time) = signal::<U<96>, Fast>();
        let (slow_time_o, slow_time) = signal::<U<96>, Slow>();
        let fast_tx_time = fast_time.clone();
        let (epoch_snapshot_o, epoch_snapshot) = signal::<U<96>, Fast>();
        let fast_rx_time = epoch_snapshot.clone();
        let epoch_net_time = epoch_snapshot.clone();
        let (commands_tx, commands_rx) = chan::<ClockCommand, Slow>();
        let (fast_commands_tx, fast_commands_rx) = chan::<ClockCommand, Fast>();
        let (raw_words_tx, raw_words_rx) = chan::<FrameWord32, Fast>();
        let (raw_stamps_tx, raw_stamps_rx) = chan::<RxStamp, Fast>();
        let (fast_words_tx, fast_words_rx) = chan::<FrameWord32, Fast>();
        let (stepped_o, stepped) = signal::<Bit, Fast>();
        let time_c = time.clone();
        let status_time = time.clone();
        let time_e = time.clone();
        let (synced_o, synced) = signal::<Bit, DefaultClock>();
        let (stratum_o, stratum) = signal::<U<8>, DefaultClock>();
        let (ref_id_o, ref_id) = signal::<U<32>, DefaultClock>();
        let (ref_id6_o, ref_id6) = signal::<U<32>, DefaultClock>();
        let (ref_ts_o, ref_ts) = signal::<U<64>, DefaultClock>();
        let (root_delay_o, root_delay) = signal::<U<32>, DefaultClock>();
        let (root_disp_o, root_disp) = signal::<U<32>, DefaultClock>();
        let (trim_o, trim) = signal::<U<32>, Fast>();
        let (step_o, step) = signal::<U<96>, Fast>();
        let (step_en_o, step_en) = signal::<Bit, Fast>();
        let (signed_o, signed) = signal::<Bit, DefaultClock>();
        let (reserve_o, reserve4) = signal::<Bit, DefaultClock>();
        let reserve6 = reserve4.clone();
        let pause4 = reserve4.clone();
        let pause6 = reserve4.clone();
        let (poll4_o, poll4) = signal::<U<8>, DefaultClock>();
        let (poll6_o, poll6) = signal::<U<8>, DefaultClock>();
        let (control4_o, control4) = signal::<Bit, DefaultClock>();
        let (control6_o, control6) = signal::<Bit, DefaultClock>();
        let (arp_grant_o, arp_grant) = signal::<Bit, DefaultClock>();
        let (finished_o, finished) = signal::<Bit, DefaultClock>();
        let pause_arp = reserve4.clone();
        let (body_len_o, body_len) = signal::<U<16>, DefaultClock>();
        let (route_lat_o, route_lat) = signal::<U<64>, DefaultClock>();
        let (compare_o, compare_i) = signal::<Bit, DefaultClock>();
        let (tx_latency_o, tx_latency) = signal::<U<64>, DefaultClock>();
        // Entropy wires (F3).
        let (rnd_o, rnd) = signal::<U<64>, DefaultClock>();
        let (rx_stamp_o, rx_stamp) = signal::<U<64>, DefaultClock>();
        let (entropy_event_tx, entropy_event_rx) = chan::<U<64>, DefaultClock>();
        let (entropy_stamp_o, entropy_stamp) = signal::<U<64>, DefaultClock>();
        let time_f = time.clone();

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
        let (u4m_tx, u4m_rx) = chan::<IpDesc32, DefaultClock>();
        let (u4p_tx, u4p_rx) = chan::<FrameWord32, DefaultClock>();
        let (i6m_tx, i6m_rx) = chan::<Ip6Meta, DefaultClock>();
        let (i6p_tx, i6p_rx) = chan::<FrameWord32, DefaultClock>();
        let (u6m_tx, u6m_rx) = chan::<IpDesc32, DefaultClock>();
        let (u6p_tx, u6p_rx) = chan::<FrameWord32, DefaultClock>();
        let (open6m_tx, open6m_rx) = chan::<Meta, DefaultClock>();
        let (open6p_tx, open6p_rx) = chan::<FrameWord32, DefaultClock>();
        let (n4m_tx, n4m_rx) = chan::<Meta, DefaultClock>();
        let (n4p_tx, n4p_rx) = chan::<FrameWord32, DefaultClock>();
        let (n6m_tx, n6m_rx) = chan::<Meta, DefaultClock>();
        let (n6p_tx, n6p_rx) = chan::<FrameWord32, DefaultClock>();
        // Mode demultiplexers: server and client pairs, client merge.
        let (s4m_tx, s4m_rx) = chan::<Meta, DefaultClock>();
        let (s4p_tx, s4p_rx) = chan::<FrameWord32, DefaultClock>();
        let (s6m_tx, s6m_rx) = chan::<Meta, DefaultClock>();
        let (s6p_tx, s6p_rx) = chan::<FrameWord32, DefaultClock>();
        let (c4m_tx, c4m_rx) = chan::<Meta, DefaultClock>();
        let (c4p_tx, c4p_rx) = chan::<FrameWord32, DefaultClock>();
        let (c6m_tx, c6m_rx) = chan::<Meta, DefaultClock>();
        let (c6p_tx, c6p_rx) = chan::<FrameWord32, DefaultClock>();
        let (cm_tx, cm_rx) = chan::<Meta, DefaultClock>();
        let (cp_tx, cp_rx) = chan::<FrameWord32, DefaultClock>();

        // Transmit path.
        let (rm_tx, rm_rx) = chan::<NtpReplyMeta, DefaultClock>();
        let (rp_tx, rp_rx) = chan::<FrameWord32, DefaultClock>();
        let (q4_tx, q4_rx) = chan::<UdpTxReq, DefaultClock>();
        let (y4_tx, y4_rx) = chan::<FrameWord32, DefaultClock>();
        let (q6_tx, q6_rx) = chan::<Udp6TxReq, DefaultClock>();
        let (y6_tx, y6_rx) = chan::<FrameWord32, DefaultClock>();
        let (cq4_tx, cq4_rx) = chan::<UdpTxReq, DefaultClock>();
        let (cy4_tx, cy4_rx) = chan::<FrameWord32, DefaultClock>();
        let (cq6_tx, cq6_rx) = chan::<Udp6TxReq, DefaultClock>();
        let (cy6_tx, cy6_rx) = chan::<FrameWord32, DefaultClock>();
        let (uq4_tx, uq4_rx) = chan::<UdpTxReq, DefaultClock>();
        let (uy4_tx, uy4_rx) = chan::<FrameWord32, DefaultClock>();
        let (uq6_tx, uq6_rx) = chan::<Udp6TxReq, DefaultClock>();
        let (uy6_tx, uy6_rx) = chan::<FrameWord32, DefaultClock>();
        let (ie4r_tx, ie4r_rx) = chan::<IpTxReq, DefaultClock>();
        let (ie4p_tx, ie4p_rx) = chan::<FrameWord32, DefaultClock>();
        let (ic4r_tx, ic4r_rx) = chan::<IpTxReq, DefaultClock>();
        let (ic4p_tx, ic4p_rx) = chan::<FrameWord32, DefaultClock>();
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
        let (st_tx, st_rx) = chan::<TxCompletion, Fast>();
        let (net_st_tx, net_st_rx) = chan::<TxCompletion, DefaultClock>();
        let (tx_stamp_o, tx_stamp) = signal::<U<128>, DefaultClock>();
        let client_stamp = tx_stamp.clone();
        let (tx_period_o, tx_period) = signal::<Bit, DefaultClock>();
        let (client_present_o, client_present) = signal::<Bit, DefaultClock>();
        let (stamp_present_o, stamp_present) = signal::<U<12>, DefaultClock>();

        // Address resolution and client outputs.
        let (res_tx, res_rx) = chan::<U<32>, DefaultClock>();
        let (lk_tx, lk_rx) = chan::<U<32>, DefaultClock>();
        let (lr_tx, lr_rx) = chan::<ArpEntry, DefaultClock>();
        let (dad_status_o, dad_status) = signal::<U<2>, DefaultClock>();
        let (nd_sfd_o, nd_sfd) = signal::<Bit, Fast>();
        let (nd_flight_o, nd_flight) = signal::<Bit, DefaultClock>();
        let (nd_result_o, nd_result) = signal::<U<2>, DefaultClock>();
        let (ndres_tx, ndres_rx) = chan::<U<128>, DefaultClock>();
        let (nud_event_tx, nud_event_rx) = chan::<U<4>, DefaultClock>();
        let (used_o, used) = signal::<Bit, DefaultClock>();
        let (status_o, status) = signal::<U<3>, DefaultClock>();
        let (nd_used_o, nd_used) = signal::<Bit, DefaultClock>();
        let (nud_status_o, nud_status) = signal::<U<3>, DefaultClock>();
        let (nud_valid_o, nud_valid) = signal::<Bit, DefaultClock>();
        let (nud_ip_o, nud_ip) = signal::<U<128>, DefaultClock>();
        let (nud_mac_o, nud_mac) = signal::<U<48>, DefaultClock>();
        let (ndlk_tx, ndlk_rx) = chan::<U<128>, DefaultClock>();
        let (ndr_tx, ndr_rx) = chan::<NdEntry, DefaultClock>();
        let (err4beat_o, err4beat) = signal::<U<39>, DefaultClock>();
        let (err4dst_o, err4dst) = signal::<U<128>, DefaultClock>();
        let (err6beat_o, err6beat) = signal::<U<39>, DefaultClock>();
        let (err6dst_o, err6dst) = signal::<U<128>, DefaultClock>();
        let (ndl_tx, ndl_rx) = chan::<NdLearn, DefaultClock>();
        let (smp_tx, smp_rx) = chan::<Sample, DefaultClock>();
        let (miss_tx, miss_rx) = chan::<PollMiss, DefaultClock>();

        join2(
            join2(
                join2(
                    join2(
                        join2(
                            self.command_receive
                                .run(fast_commands_rx, (trim_o, step_o, step_en_o)),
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
                        ),
                        join2(
                            self.clock
                                .run((trim, step, step_en), (fast_time_o, stepped_o)),
                            join2(
                                self.epoch_time.run((fast_time, stepped), epoch_snapshot_o),
                                join2(
                                    self.time_network.run(epoch_net_time, time_o),
                                    self.time_sync.run(epoch_snapshot, slow_time_o),
                                ),
                            ),
                        ),
                    ),
                    join2(
                        join2(
                            self.command_cross.run(commands_rx, fast_commands_tx),
                            self.word_rx_cross.run(raw_words_rx, rxf_tx),
                        ),
                        join2(
                            self.stamp_rx_cross.run(raw_stamps_rx, rxs_tx),
                            join2(
                                self.word_tx_cross.run(ef_rx, fast_words_tx),
                                self.sync.run(
                                    (slow_time, smp_rx, miss_rx, status_time),
                                    (
                                        synced_o,
                                        stratum_o,
                                        ref_id_o,
                                        ref_id6_o,
                                        ref_ts_o,
                                        root_delay_o,
                                        root_disp_o,
                                        commands_tx,
                                    ),
                                ),
                            ),
                        ),
                    ),
                ),
                join2(
                    join2(
                        join2(
                            self.rx_path
                                .run((raw, rx_sfd, fast_rx_time), (raw_words_tx, raw_stamps_tx)),
                            self.fcs.run((rxf_rx, rxs_rx), (fcf_tx, fcs_tx)),
                        ),
                        join2(
                            self.eth_rx.run(
                                (fcf_rx, local_mac, sn_low, fcs_rx),
                                (arpm_tx, arpp_tx, v4m_tx, v4p_tx, v6m_tx, v6p_tx),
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
                                self.ipv4_rx.run(
                                    (v4m_rx, v4p_rx, local_ip4_b, netmask_rx),
                                    (i4m_tx, i4p_tx, u4m_tx, u4p_tx, quote4_o, mac4_o, observe4_o),
                                ),
                            ),
                        ),
                    ),
                    join2(
                        join2(
                            self.ipv6_rx.run(
                                (v6m_rx, v6p_rx, local_ll, local_gua, gua_valid, sn_low_b, dad_status),
                                (i6m_tx, i6p_tx, u6m_tx, u6p_tx),
                            ),
                            join2(
                                join2(
                                    self.icmp4.run((i4m_rx, i4p_rx), (ie4r_tx, ie4p_tx, err4beat_o, err4dst_o)),
                                    self.errors4.run((err4beat, err4dst), ()),
                                ),
                                join2(
                                    self.unreachable4.run(
                                        (quote4, mac4, observe4, local_ip4_f, ie4r_rx, ie4p_rx),
                                        (ic4r_tx, ic4p_tx),
                                    ),
                                    self.udp4_rx.run((u4m_rx, u4p_rx), (n4m_tx, n4p_tx)),
                                ),
                            ),
                        ),
                        join2(
                            join2(
                                join2(
                                    self.nud_events.run(nud_event_rx, (used_o, status_o)),
                                    self.nbr.run(
                                        (ndl_rx, ndlk_rx, tie(Bit::Zero), used, status),
                                        (ndr_tx, nud_valid_o, nud_ip_o, nud_mac_o),
                                    ),
                                ),
                                self.icmp6.run(
                                    (
                                        i6m_rx,
                                        i6p_rx,
                                        local_ll_b,
                                        local_gua_b,
                                        gua_valid_b,
                                        local_mac_c,
                                        ndres_rx, nd_sfd, phy_online, tie(U::<8>::from(C::DAD_TRANSMITS)),
                                        nud_valid, nud_ip, nud_mac,
                                    ),
                                    (ie6r_tx, ie6p_tx, ndl_tx, err6beat_o, err6dst_o, nd_result_o, nd_flight_o, dad_status_o, nud_status_o),
                                ),
                            ),
                            join2(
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
                                self.demux4
                                    .run((n4m_rx, n4p_rx), (s4m_tx, s4p_tx, c4m_tx, c4p_tx)),
                            ),
                        ),
                    ),
                ),
            ),
            join2(
                join2(
                    join2(
                        self.demux6
                            .run((n6m_rx, n6p_rx), (s6m_tx, s6p_tx, c6m_tx, c6p_tx)),
                        self.cmerge
                            .run((c4m_rx, c4p_rx, c6m_rx, c6p_rx), (cm_tx, cp_tx)),
                    ),
                    join2(
                        self.errors6.run((err6beat, err6dst), ()),
                        self.eth_tx.run(
                            (eh_rx, ep_rx, local_mac_d, compare_i,
                             tie(Bit::from_bool(MII_ADMISSION && K::REAL_TIME))),
                            (ef_tx, body_len_o, finished_o),
                        ),
                    ),
                ),
                join2(
                    schedule_tx(
                        self.route.hold,
                        self.route.drain,
                        reserve_o,
                        |reserve_o| self.route
                            .run((rm_rx, rp_rx, poll4, poll6,
                                control4, control6, arp_grant, finished, tie(Bit::from_bool(MII_ADMISSION))),
                                (q4_tx, y4_tx, q6_tx, y6_tx, route_lat_o, signed_o, reserve_o)),
                        (self.lat.stable, self.lat.prior),
                        self.lat.progress,
                        tx_period_o,
                        |tx_period_o| self.lat
                            .run((route_lat, signed, body_len), (tx_latency_o, tx_period_o)),
                        join2(
                            join2(
                                join2(
                                    join2(
                                        self.entropy_receive.run(entropy_event_rx, entropy_stamp_o),
                                        self.entropy.run(
                                            (
                                                tie(U::<64>::new(C::ENTROPY_SEED as u128)),
                                                time_f,
                                                entropy_stamp,
                                            ),
                                            rnd_o,
                                        ),
                                    ),
                                    join2(
                                        self.client.run(
                                            (
                                                up0_addr,
                                                up0_v6,
                                                up0_en,
                                                up1_addr,
                                                up1_v6,
                                                up1_en,
                                                up2_addr,
                                                up2_v6,
                                                up2_en,
                                                up3_addr,
                                                up3_v6,
                                                up3_en,
                                                local_ip4_e,
                                                netmask,
                                                gateway,
                                                gateway6,
                                                local_ll_c,
                                                local_gua_c,
                                                gua_valid_c,
                                                local_mac_e,
                                                poll_log2_b,
                                                precision_c,
                                                tie(U::<64>::new(
                                                    (CLIENT_TX_LATENCY_V4 + 0u64) as u128,
                                                )),
                                                tie(U::<64>::new(
                                                    (CLIENT_TX_LATENCY_V6 + 0u64) as u128,
                                                )),
                                                time_e,
                                                rnd,
                                                cm_rx,
                                                cp_rx,
                                                lr_rx,
                                                ndr_rx, nd_result, nd_flight,
                                                client_stamp,
                                                client_present,
                                                tx_period,
                                            ),
                                            (
                                                lk_tx, res_tx, ndlk_tx, ndres_tx, cq4_tx, cy4_tx,
                                                cq6_tx, cy6_tx, smp_tx, miss_tx, rx_stamp_o, nd_used_o,
                                            ),
                                        ),
                                        join2(
                                            self.entropy_send.run(rx_stamp, entropy_event_tx),
                                            self.nud_feedback.run((nd_used, nud_status), nud_event_tx),
                                        ),
                                    ),
                                ),
                                join2(
                                    self.uarb4
                                        .run((q4_rx, y4_rx, cq4_rx, cy4_rx, pause4), (uq4_tx, uy4_tx, poll4_o)),
                                    join2(
                                        self.uarb6
                                            .run((q6_rx, y6_rx, cq6_rx, cy6_rx, pause6), (uq6_tx, uy6_tx, poll6_o)),
                                        self.udp4_tx
                                            .run((uq4_rx, uy4_rx, local_ip4_c), (ut4r_tx, ut4p_tx)),
                                    ),
                                ),
                            ),
                            join2(
                                join2(
                                    join2(
                                        self.udp6_tx.run((uq6_rx, uy6_rx), (ut6r_tx, ut6p_tx)),
                                        self.arb4
                                            .run((ic4r_rx, ic4p_rx, ut4r_rx, ut4p_rx, reserve4), (a4r_tx, a4p_tx, control4_o)),
                                    ),
                                    join2(
                                        self.arb6
                                            .run((ic6r_rx, ic6p_rx, ut6r_rx, ut6p_rx, reserve6), (a6r_tx, a6p_tx, control6_o)),
                                        join2(
                                            self.ipv4_tx
                                                .run((a4r_rx, a4p_rx, local_ip4_d), (h1_tx, p1_tx)),
                                            self.ipv6_tx.run((a6r_rx, a6p_rx), (h2_tx, p2_tx)),
                                        ),
                                    ),
                                ),
                                self.tx_arb.run(
                                    (h0_rx, p0_rx, h1_rx, p1_rx, h2_rx, p2_rx, h3_rx, p3_rx, pause_arp),
                                    (eh_tx, ep_tx, arp_grant_o),
                                ),
                            ),
                        ),
                    ),
                    join2(
                        join2(
                            self.server.run(
                                (
                                    s4m_rx,
                                    s4p_rx,
                                    s6m_rx,
                                    s6p_rx,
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
                                    tx_stamp,
                                    stamp_present,
                                ),
                                (rm_tx, rp_tx, compare_o),
                            ),
                            self.tx_path.run(
                                (fast_words_rx, fast_tx_time, tx_sfd, tx_underrun),
                                (st_tx, tx_frames, tx_mute, nd_sfd_o),
                            ),
                        ),
                        join2(
                            self.idle_h3.run((), h3_tx),
                            join2(
                                self.idle_p3.run((), p3_tx),
                                join2(
                                    self.stamp_tx_cross.run(st_rx, net_st_tx),
                                    self.stamp_input.run(
                                        net_st_rx,
                                        (tx_stamp_o, stamp_present_o, client_present_o),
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
