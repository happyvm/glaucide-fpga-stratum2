// SPDX-License-Identifier: Apache-2.0
//! Tests of task T4.2, `ntp_client`: the Python vectors
//! (`tools/golden/ntpclient/vectors/client.txt`: every Sample field, every
//! reject, the request bytes), the T1 sampling cycle, the iburst and regular
//! schedule, next-hop and source selection (IPv4 and IPv6), lookup miss /
//! resolve / retry cap, deadline misses, spoofed / duplicate / `err` replies,
//! two slots in flight, a disabled slot, era wrap, and the Verilog lowering.
#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use crate::cosim::Running;
use ntp_fpga::arp::ArpEntry;
use ntp_fpga::icmpv6::NdEntry;
use ntp_fpga::config::{Board, BoardFrance, ConfigSet};
use ntp_fpga::ntp_client32::{NtpClient32 as NtpClient, DEADLINE_S, RES_TRIES};
use ntp_fpga::ntp_client32::NtpClient32Of;
use ntp_fpga::ntp_types::{PollMiss, Sample, PHI_Q32};
use ntp_fpga::stream::{FrameByte, Meta};
use ntp_fpga::stream32::{FrameWord32, Pack32, Unpack32};
use ntp_fpga::udp4_tx::UdpTxReq;
use ntp_fpga::udp6_tx::Udp6TxReq;
use std::collections::{HashMap, VecDeque};
use std::future::Future;
use txhdl::comp::{chan, join2, signal, DefaultClock, In, Out, Reg, Rx, Tx, Unit};
use txhdl::types::{Bit, U};

const SEC: u64 = 1 << 32;
const LOCAL4: u32 = 0xC000_0201; // 192.0.2.1
const MASK4: u32 = 0xFFFF_FF00;
const GW4: u32 = 0xC000_02FE;
const LL: u128 = 0xFE80_0000_0000_0000_0000_00FF_FE00_0001;
const GUA: u128 = 0x2001_0DB8_0000_0000_0000_0000_0000_0001;
const GW6: u128 = 0xFE80_0000_0000_0000_0000_0000_0000_0001;
const PEER4: u32 = 0xC000_0263; // 192.0.2.99, on link
const PEER4_OFF: u32 = 0xC633_6401; // 198.51.100.1, via the gateway
const PEER6: u128 = 0x2001_0DB8_0000_0000_0000_0000_0000_0099; // same /64
const PEER6_LL: u128 = 0xFE80_0000_0000_0000_0000_0000_0000_0063;
const PEER6_OFF: u128 = 0x2001_0DB8_0001_0000_0000_0000_0000_0001;
const T0: u64 = 0xEC00_0000_0000_0000; // 2025 or so
const PREC: u8 = 0xE8;

fn mac_of(ip: u128) -> u64 {
    0x0200_0000_0000 | (ip as u64 & 0xFFFF_FFFF)
}

// ------------------------------------------------------------ bench

#[derive(Clone, Debug)]
struct ReqOut {
    v6: bool,
    dst_mac: u64,
    dst_ip: u128,
    src_ip: u128,
    sport: u16,
    dport: u16,
    len: u16,
    bytes: Vec<u8>,
    /// Bench cycle at which the request (`req4`/`req6`) and byte 40 were read.
    t_req: usize,
    t40: usize,
    /// `time` (96-bit) as driven in every cycle up to t40, for T1 checks.
    sec: u32,
}

impl ReqOut {
    fn t1(&self) -> u64 {
        u64::from_be_bytes(self.bytes[40..48].try_into().unwrap())
    }
}

#[derive(Clone, Debug)]
struct Reply {
    v6: bool,
    src: u128,
    sport: u16,
    dport: u16,
    rx_ts: u64,
    pay: Vec<u8>,
    err: bool,
}

struct Bench<F: Future<Output = ()>> {
    sim: Running<F>,
    up: Vec<(Out<U<128>>, Out<Bit>, Out<Bit>)>,
    local_ip4: Out<U<32>>,
    netmask: Out<U<32>>,
    gateway: Out<U<32>>,
    gateway6: Out<U<128>>,
    local_ll: Out<U<128>>,
    local_gua: Out<U<128>>,
    gua_valid: Out<Bit>,
    poll: Out<U<8>>,
    prec: Out<U<8>>,
    lat4: Out<U<64>>,
    lat6: Out<U<64>>,
    time: Out<U<96>>,
    tx_stamp: Out<U<128>>,
    stamp_present: Out<Bit>,
    tx_period: Out<Bit>,
    nd_result: Out<U<2>>,
    nd_flight: Out<Bit>,
    nd_unreachable: Reg<U<4>>,
    nd_errors: Vec<u8>,
    stamp_wait: Option<Reg<U<5>>>,
    /// The entropy word (`rnd`); 0 unless a test sets it.
    rnd: Out<U<64>>,
    /// The client's `rx_stamp` output.
    rx_stamp: In<U<64>>,
    meta_t: Tx<Meta>,
    rep_t: Tx<FrameByte>,
    arp_rsp_t: Tx<ArpEntry>,
    nd_rsp_t: Tx<NdEntry>,
    arp_lookup: Rx<U<32>>,
    arp_resolve: Rx<U<32>>,
    nd_lookup: Rx<U<128>>,
    nd_resolve: Rx<U<128>>,
    req4: Rx<UdpTxReq>,
    pay4: Rx<FrameByte>,
    req6: Rx<Udp6TxReq>,
    pay6: Rx<FrameByte>,
    samples: Rx<Sample>,
    miss: Rx<PollMiss>,
    // ---- test side state
    t: usize,
    /// Driven `time` (96 bits); `tick` is added after every cycle.
    now: u128,
    tick: u128,
    /// Simulate a T4 captured before a clock correction, still in the RX queue.
    rx_epoch_override: Option<u16>,
    /// Neighbor tables (IPv4 keys zero extended).
    tab4: HashMap<u128, u64>,
    tab6: HashMap<u128, u64>,
    /// Every lookup is answered `found` (the table is ignored).
    all_found: bool,
    gateway_is_host: bool,
    /// A resolve teaches its address at once.
    learn: bool,
    /// Delay ARP / ND acknowledgements while a poll is in progress.
    hold_lookup: bool,
    rsp4: VecDeque<ArpEntry>,
    rsp6: VecDeque<NdEntry>,
    lookups: Vec<(bool, u128, usize)>,
    resolves: Vec<(bool, u128, usize)>,
    signed_slots: bool,
    open: [VecDeque<ReqOut>; 2],
    reqs: Vec<ReqOut>,
    samples_got: Vec<(Sample, usize)>,
    misses: Vec<(u8, usize)>,
    withdrawals: Vec<(u8, u16)>,
    /// Replies to feed: (meta sent?, reply, next byte).
    inq: VecDeque<(bool, Reply, usize)>,
    /// `pay4`/`pay6` are not read while set.
    hold_pay: bool,
    /// Keep miss notifications queued to exercise scheduler backpressure.
    hold_miss: bool,
    /// Keep the sample consumer stalled while the receive path is active.
    hold_samples: bool,
    /// When set, `rnd` is driven with `rnd_of(t)` in bench cycle `t`.
    rnd_seq: bool,
}

/// The entropy word the bench drives in cycle `t` when `rnd_seq` is set.
fn rnd_of(t: usize) -> u64 {
    (t as u64 + 1).wrapping_mul(0x9E37_79B9_7F4A_7C15) ^ 0x0123_4567_89AB_CDEF
}

fn bench() -> Bench<impl Future<Output = ()>> {
    bench_profile::<false>()
}

fn bench_profile<const TAGGED: bool>() -> Bench<impl Future<Output = ()>> {
    bench_config::<TAGGED, Board>()
}

fn bench_config<const TAGGED: bool, C: ConfigSet>() -> Bench<impl Future<Output = ()>> {
    let (tx_stamp, tx_stamp_i) = signal::<U<128>, DefaultClock>();
    let (nd_result, nd_result_i) = signal::<U<2>, DefaultClock>();
    let (nd_flight, nd_flight_i) = signal::<Bit, DefaultClock>();
    let (tx_period, tx_period_i) = signal::<Bit, DefaultClock>();
    let (stamp_present, stamp_present_i) = signal::<Bit, DefaultClock>();
    let mut up = vec![];
    let mut up_in = vec![];
    for _ in 0..4 {
        let (a, ai) = signal::<U<128>, DefaultClock>();
        let (v, vi) = signal::<Bit, DefaultClock>();
        let (e, ei) = signal::<Bit, DefaultClock>();
        up.push((a, v, e));
        up_in.push((ai, vi, ei));
    }
    let (local_ip4, lip_i) = signal::<U<32>, DefaultClock>();
    let (netmask, nm_i) = signal::<U<32>, DefaultClock>();
    let (gateway, gw_i) = signal::<U<32>, DefaultClock>();
    let (gateway6, gw6_i) = signal::<U<128>, DefaultClock>();
    let (local_ll, ll_i) = signal::<U<128>, DefaultClock>();
    let (local_gua, gua_i) = signal::<U<128>, DefaultClock>();
    let (gua_valid, gv_i) = signal::<Bit, DefaultClock>();
    let (local_mac, mac_i) = signal::<U<48>, DefaultClock>();
    let (poll, poll_i) = signal::<U<8>, DefaultClock>();
    let (prec, prec_i) = signal::<U<8>, DefaultClock>();
    let (lat4, lat4_i) = signal::<U<64>, DefaultClock>();
    let (lat6, lat6_i) = signal::<U<64>, DefaultClock>();
    let (time, time_i) = signal::<U<96>, DefaultClock>();
    let (rnd, rnd_i) = signal::<U<64>, DefaultClock>();
    let (rxst_o, rx_stamp) = signal::<U<64>, DefaultClock>();
    let (meta_t, meta_r) = chan::<Meta, DefaultClock>();
    let (rep_t, rep_r) = chan::<FrameByte, DefaultClock>();
    let (arp_rsp_t, arp_rsp_r) = chan::<ArpEntry, DefaultClock>();
    let (nd_rsp_t, nd_rsp_r) = chan::<NdEntry, DefaultClock>();
    let (al_t, arp_lookup) = chan::<U<32>, DefaultClock>();
    let (ar_t, arp_resolve) = chan::<U<32>, DefaultClock>();
    let (nl_t, nd_lookup) = chan::<U<128>, DefaultClock>();
    let (nr_t, nd_resolve) = chan::<U<128>, DefaultClock>();
    let (q4_t, req4) = chan::<UdpTxReq, DefaultClock>();
    let (p4_t, pay4) = chan::<FrameByte, DefaultClock>();
    let (q6_t, req6) = chan::<Udp6TxReq, DefaultClock>();
    let (p6_t, pay6) = chan::<FrameByte, DefaultClock>();
    let (s_t, samples) = chan::<Sample, DefaultClock>();
    let (m_t, miss) = chan::<PollMiss, DefaultClock>();
    let mut it = up_in.into_iter();
    let (a0, v0, e0) = it.next().unwrap();
    let (a1, v1, e1) = it.next().unwrap();
    let (a2, v2, e2) = it.next().unwrap();
    let (a3, v3, e3) = it.next().unwrap();
    let mut client = NtpClient32Of::<TAGGED, C>::default();
    let nd_unreachable = client.nd_unreachable.clone();
    let stamp_wait = Some(client.stamp_wait.clone());
    let sim = Running::new(async move {
        // Share the byte-level scoreboard while the DUT receives and
        // emits native words, including the final keep and err bits.
        let (rep_word_t, rep_word_r) = chan::<FrameWord32, DefaultClock>();
        let (p4_word_t, p4_word_r) = chan::<FrameWord32, DefaultClock>();
        let (p6_word_t, p6_word_r) = chan::<FrameWord32, DefaultClock>();
        let mut input = Pack32::<DefaultClock>::default();
        let mut output4 = Unpack32::<DefaultClock>::default();
        let mut output6 = Unpack32::<DefaultClock>::default();
        join2(
            crate::cosim::replay_run!(client,
                (
                    a0, v0, e0, a1, v1, e1, a2, v2, e2, a3, v3, e3, lip_i, nm_i, gw_i, gw6_i,
                    ll_i, gua_i, gv_i, mac_i, poll_i, prec_i, lat4_i, lat6_i, time_i, rnd_i,
                    meta_r, rep_word_r, arp_rsp_r, nd_rsp_r, nd_result_i, nd_flight_i,
                    tx_stamp_i, stamp_present_i, tx_period_i,
                ),
                (al_t, ar_t, nl_t, nr_t, q4_t, p4_word_t, q6_t, p6_word_t, s_t, m_t, rxst_o, signal::<Bit, DefaultClock>().0),
            ),
            join2(
                crate::cosim::replay_run!(input, rep_r, rep_word_t),
                join2(crate::cosim::replay_run!(output4, p4_word_r, p4_t), crate::cosim::replay_run!(output6, p6_word_r, p6_t)),
            ),
        )
        .await;

    });
    local_mac.set(U::<48>::from(0x0200_0000_0001u64));
    let b = Bench {
        sim,
        up,
        local_ip4,
        netmask,
        gateway,
        gateway6,
        local_ll,
        local_gua,
        gua_valid,
        poll,
        prec,
        lat4,
        lat6,
        time,
        tx_stamp,
        stamp_present,
        tx_period,
        nd_result, nd_flight, nd_unreachable, nd_errors: vec![],
        stamp_wait,
        rnd,
        rx_stamp,
        meta_t,
        rep_t,
        arp_rsp_t,
        nd_rsp_t,
        arp_lookup,
        arp_resolve,
        nd_lookup,
        nd_resolve,
        req4,
        pay4,
        req6,
        pay6,
        samples,
        miss,
        t: 0,
        now: (T0 as u128) << 32,
        tick: 0,
        rx_epoch_override: None,
        tab4: HashMap::new(),
        tab6: HashMap::new(),
        all_found: true,
        gateway_is_host: false,
        learn: false,
        hold_lookup: false,
        rsp4: VecDeque::new(),
        rsp6: VecDeque::new(),
        lookups: vec![],
        resolves: vec![],
        signed_slots: C::UPSTREAM_CMAC.iter().any(|&(id, _)| id != 0),
        open: Default::default(),
        reqs: vec![],
        samples_got: vec![],
        misses: vec![],
        withdrawals: vec![],
        inq: VecDeque::new(),
        hold_pay: false,
        hold_miss: false,
        hold_samples: false,
        rnd_seq: false,
    };
    b.local_ip4.set(U::<32>::from(LOCAL4));
    b.netmask.set(U::<32>::from(MASK4));
    b.gateway.set(U::<32>::from(GW4));
    b.gateway6.set(U::<128>::new(GW6));
    b.local_ll.set(U::<128>::new(LL));
    b.local_gua.set(U::<128>::new(GUA));
    b.gua_valid.set(Bit::One);
    b.poll.set(U::<8>::from(6u8));
    b.prec.set(U::<8>::from(PREC));
    b.lat4.set(U::<64>::from(0u64));
    b.lat6.set(U::<64>::from(0u64));
    b.rnd.set(U::<64>::from(0u64));
    for i in 0..4 {
        b.slot(i, 0, false, false);
    }
    b
}

impl<F: Future<Output = ()>> Bench<F> {
    fn slot(&self, i: usize, addr: u128, v6: bool, en: bool) {
        self.up[i].0.set(U::<128>::new(addr));
        self.up[i].1.set(Bit::from_bool(v6));
        self.up[i].2.set(Bit::from_bool(en));
    }

    /// NTP time (32.32) driven now.
    fn ntp(&self) -> u64 {
        (self.now >> 32) as u64
    }

    fn set_ntp(&mut self, ts: u64) {
        self.now = (ts as u128) << 32;
    }

    fn found(&self, v6: bool, ip: u128) -> ArpEntry {
        let hit = if self.all_found {
            Some(mac_of(ip))
        } else if v6 {
            self.tab6.get(&ip).copied()
        } else {
            self.tab4.get(&ip).copied()
        };
        ArpEntry {
            found: Bit::from_bool(hit.is_some()),
            mac: U::<48>::from(hit.unwrap_or(0)),
        }
    }

    fn cycle(&mut self) {
        self.time.set(U::<96>::new(self.now & ((1u128 << 96) - 1)));
        let t = self.t;
        let mask = self.nd_unreachable.get().raw() as u8;
        if mask != 0 {
            self.nd_errors.push(mask);
        }
        if self.rnd_seq {
            self.rnd.set(U::<64>::from(rnd_of(t)));
        }
        // ---- outputs (always ready, except the payload when held)
        if let Some(ip) = self.arp_lookup.recv() {
            let ip = ip.raw();
            self.lookups.push((false, ip, t));
            let r = self.found(false, ip);
            self.rsp4.push_back(r);
        }
        if let Some(ip) = self.nd_lookup.recv() {
            let ip = ip.raw();
            self.lookups.push((true, ip, t));
            let r = self.found(true, ip);
            let router = r.found & Bit::from_bool(ip == GW6 && !self.gateway_is_host);
            self.rsp6.push_back(NdEntry { found: r.found, mac: r.mac, router });
        }
        if let Some(ip) = self.arp_resolve.recv() {
            self.resolves.push((false, ip.raw(), t));
            if self.learn {
                self.tab4.insert(ip.raw(), mac_of(ip.raw()));
            }
        }
        if let Some(ip) = self.nd_resolve.recv() {
            self.resolves.push((true, ip.raw(), t));
            if self.learn {
                self.tab6.insert(ip.raw(), mac_of(ip.raw()));
            }
        }
        if let Some(q) = self.req4.recv() {
            self.open[0].push_back(ReqOut {
                v6: false,
                dst_mac: q.dst_mac.raw() as u64,
                dst_ip: q.dst_ip.raw(),
                src_ip: 0,
                sport: q.sport.raw() as u16,
                dport: q.dport.raw() as u16,
                len: q.len.raw() as u16,
                bytes: vec![],
                t_req: t,
                t40: 0,
                sec: 0,
            });
        }
        if let Some(q) = self.req6.recv() {
            self.open[1].push_back(ReqOut {
                v6: true,
                dst_mac: q.dst_mac.raw() as u64,
                dst_ip: q.dst_ip.raw(),
                src_ip: q.src_ip.raw(),
                sport: q.sport.raw() as u16,
                dport: q.dport.raw() as u16,
                len: q.len.raw() as u16,
                bytes: vec![],
                t_req: t,
                t40: 0,
                sec: 0,
            });
        }
        if !self.hold_pay {
            for v6 in [false, true] {
                let ch = if v6 { &self.pay6 } else { &self.pay4 };
                if let Some(b) = ch.recv() {
                    let o = self.open[v6 as usize].front_mut().expect("payload byte before its request");
                    assert_eq!(o.v6, v6, "payload on the other family");
                    assert!(!b.err.to_bool(), "err in a request");
                    if o.bytes.len() == 40 {
                        o.t40 = t;
                        o.sec = (self.now >> 64) as u32;
                    }
                    o.bytes.push(b.data.raw() as u8);
                    let last = b.last.to_bool();
                    assert!(o.len == 48 || (self.signed_slots && o.len == 68));
                    assert_eq!(last, o.bytes.len() == usize::from(o.len), "last at declared length");
                    if last {
                        self.reqs.push(self.open[v6 as usize].pop_front().unwrap());
                    }
                }
            }
        }
        if !self.hold_samples {
            if let Some(s) = self.samples.recv() {
                self.samples_got.push((s, t));
            }
        }
        if !self.hold_miss {
            if let Some(m) = self.miss.recv() {
                self.misses.push((m.peer.raw() as u8, t));
                if m.demobilize.to_bool() {
                    self.withdrawals.push((m.peer.raw() as u8, m.epoch.raw() as u16));
                }
            }
        }
        // ---- inputs
        if let Some(r) = self.rsp4.front() {
            if !self.hold_lookup && self.arp_rsp_t.ready().to_bool() {
                self.arp_rsp_t.send(*r);
                self.rsp4.pop_front();
            }
        }
        if let Some(r) = self.rsp6.front() {
            if !self.hold_lookup && self.nd_rsp_t.ready().to_bool() {
                self.nd_rsp_t.send(*r);
                self.rsp6.pop_front();
            }
        }
        if let Some((sent, r, k)) = self.inq.front_mut() {
            if !*sent {
                if self.meta_t.ready().to_bool() {
                    self.meta_t.send(Meta {
                        rx_epoch: U::from(self.rx_epoch_override.unwrap_or(self.now as u16)),
                        family: Bit::from_bool(r.v6),
                        src: U::<128>::new(r.src),
                        dst: U::<128>::new(if r.v6 { GUA } else { LOCAL4 as u128 }),
                        sport: U::<16>::from(r.sport),
                        dport: U::<16>::from(r.dport),
                        len: U::<16>::from(r.pay.len() as u16),
                        eth_src: U::<48>::from(0x0200_0000_0099u64),
                        rx_ts: U::<64>::from(r.rx_ts),
                    });
                    *sent = true;
                }
            } else if self.rep_t.ready().to_bool() {
                let last = *k + 1 == r.pay.len();
                self.rep_t
                    .send(FrameByte::new(r.pay[*k], last, last && r.err));
                *k += 1;
                if last {
                    self.inq.pop_front();
                }
            }
        }
        self.sim.cycle();
        self.t += 1;
        self.now = (self.now + self.tick) & ((1u128 << 96) - 1);
    }

    // Drive the terminal response of the single ICMPv6 producer.
    // Its complete NS frames and timer are checked separately in control32.
    fn finish_nd(&mut self, learned: bool) {
        self.nd_result.set(U::from(if learned { 1u8 } else { 2u8 }));
        self.cycle();
        self.nd_result.set(U::from(0u8));
        self.run(100);
    }

    // Advance one period of the split TX clock observer independently
    // of NTP time. No pulse means TX has not yet made this progress.
    fn tx_window(&mut self) {
        self.tx_period.set(Bit::One);
        self.cycle();
        self.tx_period.set(Bit::Zero);
        self.run(100);
    }

    fn run(&mut self, n: usize) {
        for _ in 0..n {
            self.cycle();
        }
    }

    /// Runs until `n` requests in total were seen (panics after `max` cycles).
    fn until_reqs(&mut self, n: usize, max: usize) {
        for _ in 0..max {
            if self.reqs.len() >= n {
                return;
            }
            self.cycle();
        }
        panic!("{} requests expected, {} seen", n, self.reqs.len());
    }

    /// Like `until_reqs`, but the driven time also advances by 2^-4 s every
    /// 128 cycles, so that the staggered start of slot `i` (`i * 2^-2` s after
    /// its arming) comes: the first cycles run at the time set by the caller.
    /// A request (about 60 cycles) always completes within one period, so its
    /// T1 is the time of the period it started in.
    fn wait_reqs(&mut self, n: usize) {
        for c in 0..(20 * 128) {
            if self.reqs.len() >= n {
                return;
            }
            if c % 128 == 127 {
                self.now = (self.now + (((SEC / 16) as u128) << 32)) & ((1u128 << 96) - 1);
            }
            self.cycle();
        }
        panic!("{} requests expected, {} seen", n, self.reqs.len());
    }

    fn confirm(&mut self, nonce: u64, stamp: u64) {
        self.tx_stamp.set(U::new(((nonce as u128) << 64) | stamp as u128));
        self.stamp_present.set(Bit::One);
        self.cycle();
        self.stamp_present.set(Bit::Zero);
        self.cycle();
    }

    fn reply(&mut self, r: Reply) {
        self.inq.push_back((false, r, 0));
    }

    /// Feeds `r` and runs until it is consumed, plus 40 cycles.
    fn feed(&mut self, r: Reply) {
        self.reply(r);
        for _ in 0..2000 {
            if self.inq.is_empty() {
                break;
            }
            self.cycle();
        }
        assert!(self.inq.is_empty(), "reply not consumed");
        self.run(40);
    }

    /// Advances the driven time by `dt` (32.32) in `steps` steps of `cyc` cycles.
    fn advance(&mut self, dt: u64, steps: u64, cyc: usize) {
        for _ in 0..steps {
            self.now = (self.now + (((dt / steps) as u128) << 32)) & ((1u128 << 96) - 1);
            self.run(cyc);
        }
    }
}

// ------------------------------------------------------------ reply helpers

#[allow(clippy::too_many_arguments)]
fn reply_bytes(
    li: u8,
    vn: u8,
    mode: u8,
    stratum: u8,
    prec: u8,
    org: u64,
    t2: u64,
    t3: u64,
) -> Vec<u8> {
    let mut v = vec![(li << 6) | (vn << 3) | mode, stratum, 6, prec];
    v.extend_from_slice(&0x0000_0010u32.to_be_bytes());
    v.extend_from_slice(&0x0000_0020u32.to_be_bytes());
    v.extend_from_slice(&0x4750_5300u32.to_be_bytes());
    v.extend_from_slice(&0u64.to_be_bytes());
    v.extend_from_slice(&org.to_be_bytes());
    v.extend_from_slice(&t2.to_be_bytes());
    v.extend_from_slice(&t3.to_be_bytes());
    v
}

/// A good reply to `q` (server `off` ahead, 1 ms each way and of processing).
fn good_reply(q: &ReqOut, src: u128, off: u64) -> Reply {
    let t1 = q.t1();
    let ms = SEC / 1000;
    let t2 = t1.wrapping_add(ms).wrapping_add(off);
    let t3 = t2.wrapping_add(ms);
    Reply {
        v6: q.v6,
        src,
        sport: 123,
        dport: q.sport,
        rx_ts: t1.wrapping_add(3 * ms),
        pay: reply_bytes(0, 4, 4, 1, 0xE9, t1, t2, t3),
        err: false,
    }
}

/// Python `arith` (offset, delay, disp) for the checks of the local tests.
fn arith(t1: u64, t2: u64, t3: u64, t4: u64, pp: u8, po: u8) -> (u64, u64, u64) {
    let w = |x: u64| x as i64 as i128;
    let a = w(t2.wrapping_sub(t1));
    let b = w(t3.wrapping_sub(t4));
    let off = ((a + b) >> 1) as u64;
    let d1 = w(t4.wrapping_sub(t1));
    let d2 = w(t3.wrapping_sub(t2));
    let dly = (d1 - d2).max(0) as u64;
    let iv = d1.max(0) as u128;
    let phi = ((PHI_Q32 as u128 * iv + 0xFFFF_FFFF) >> 32) as u64;
    let pf = |p: u8| -> u64 {
        let p = p as i8 as i32;
        if p >= 0 {
            1 << 32
        } else if p < -32 {
            1
        } else {
            1 << (32 + p)
        }
    };
    (off, dly.max(pf(po)), pf(pp) + pf(po) + phi)
}

fn check_good(s: &Sample, q: &ReqOut, r: &Reply, peer: u8) {
    check_sample(s, q, r, peer, PREC);
}

fn check_sample(s: &Sample, q: &ReqOut, r: &Reply, peer: u8, local_precision: u8) {
    let p = &r.pay;
    let rd = |o: usize| u64::from_be_bytes(p[o..o + 8].try_into().unwrap());
    let word = |o: usize| u32::from_be_bytes(p[o..o + 4].try_into().unwrap()) as u128;
    let (off, dly, disp) = arith(q.t1(), rd(32), rd(40), r.rx_ts, p[3], local_precision);
    assert_eq!(s.peer.raw() as u8, peer);
    assert_eq!(s.offset.raw() as u64, off, "offset");
    assert_eq!(s.delay.raw() as u64, dly, "delay");
    assert_eq!(s.disp.raw() as u64, disp, "disp");
    assert_eq!(s.t4.raw() as u64, r.rx_ts);
    assert_eq!(s.stratum.raw(), p[1] as u128);
    assert_eq!(s.leap.raw(), (p[0] >> 6) as u128);
    assert_eq!(s.ref_id.raw(), word(12));
    assert_eq!(s.root_delay.raw(), word(4));
    assert_eq!(s.root_disp.raw(), word(8));
}

// ------------------------------------------------------------ vectors

/// `client.py::nonce`: T1's seconds, T1's fraction XOR the low 32 bits of
/// the entropy word.
fn nonce(t1: u64, rnd: u64) -> u64 {
    (t1 ^ (rnd & 0xFFFF_FFFF)).max(1)
}

fn hex(s: &str) -> Vec<u8> {
    (0..s.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&s[i..i + 2], 16).unwrap())
        .collect()
}

fn num(s: &str) -> u128 {
    match s.strip_prefix("0x") {
        Some(h) => u128::from_str_radix(h, 16).unwrap(),
        None => s.parse().unwrap(),
    }
}

fn vector_lines() -> Vec<String> {
    let p = format!(
        "{}/../tools/golden/ntpclient/vectors/client.txt",
        env!("CARGO_MANIFEST_DIR")
    );
    let text = std::fs::read_to_string(&p).unwrap_or_else(|e| panic!("{p}: {e}"));
    text.lines()
        .map(|l| l.trim().to_string())
        .filter(|l| !l.is_empty() && !l.starts_with('#'))
        .collect()
}

/// Replays every exchange of client.txt through the RTL, one fresh unit per
/// line: the slot's request is sent with T1 = the vector's t1 (latency 0,
/// `time` = t1 frozen), then the vector's reply; the outputs must be exactly
/// the expected Sample, the expected miss, or nothing.
#[test]
fn vectors_replay() {
    replay_client_vectors::<false>();
}

#[test]
fn native_vectors_replay() {
    replay_client_vectors::<false>();
}

#[test]
fn confirmed_tx_vectors_replay() {
    replay_client_vectors::<true>();
}

fn replay_client_vectors<const TAGGED: bool>() {
    let mut n_s = 0;
    let mut n_r = 0;
    for line in vector_lines() {
        if line.starts_with("request") {
            continue;
        }
        let (lhs, rhs) = line.split_once(" -> ").unwrap();
        let f: Vec<&str> = lhs.split(' ').collect();
        let slot = num(f[0]) as usize;
        let v6 = num(f[1]) == 1;
        let addr = num(f[2]);
        let t1 = num(f[3]) as u64;
        let rnd = num(f[4]) as u64;
        let our = num(f[5]) as u8;
        let src = num(f[6]);
        let fam = num(f[7]) == 1;
        let sport = num(f[8]) as u16;
        let err = num(f[9]) == 1;
        let t4 = num(f[10]) as u64;
        let pay = hex(f[11]);
        let mut b = bench_profile::<TAGGED>();
        b.slot(slot, addr, v6, true);
        b.prec.set(U::<8>::from(our));
        b.rnd.set(U::<64>::from(rnd));
        // slot i starts i * 2^-2 s after its arming: begin that much earlier
        b.set_ntp(t1.wrapping_sub(slot as u64 * (SEC / 4)));
        b.wait_reqs(1);
        assert_eq!(b.reqs[0].t1(), nonce(t1, rnd), "{line}");
        if TAGGED {
            // The request carries the randomized nonce. The actual SFD
            // timestamp supplied by the TX domain drives the arithmetic.
            b.confirm(b.reqs[0].t1(), t1);
        }
        b.feed(Reply {
            v6: fam,
            src,
            sport,
            dport: 123,
            rx_ts: t4,
            pay,
            err,
        });
        let e: Vec<&str> = rhs.split(' ').collect();
        if e[0] == "S" {
            n_s += 1;
            assert_eq!(b.samples_got.len(), 1, "{line}");
            assert!(b.misses.is_empty(), "{line}");
            let s = b.samples_got[0].0;
            let got = [
                s.peer.raw(),
                s.offset.raw(),
                s.delay.raw(),
                s.disp.raw(),
                s.t4.raw(),
                s.stratum.raw(),
                s.leap.raw(),
                s.ref_id.raw(),
                s.root_delay.raw(),
                s.root_disp.raw(),
            ];
            let want: Vec<u128> = e[1..].iter().map(|x| num(x)).collect();
            assert_eq!(got.to_vec(), want, "{line}");
        } else {
            n_r += 1;
            assert!(b.samples_got.is_empty(), "{line}");
            let want_miss = e[2] == "1";
            assert_eq!(
                b.misses.iter().map(|m| m.0).collect::<Vec<_>>(),
                if want_miss { vec![slot as u8] } else { vec![] },
                "{line}"
            );
        }
    }
    assert!(n_s > 150 && n_r > 100, "{n_s} samples, {n_r} rejects");
}

/// The request bytes against `build_request` (the `request` lines), and the
/// request's addressing for both families.
fn check_request_bytes() {
    let mut n = 0;
    for line in vector_lines() {
        let Some(rest) = line.strip_prefix("request ") else {
            continue;
        };
        let (lhs, rhs) = rest.split_once(" -> ").unwrap();
        let f: Vec<&str> = lhs.split(' ').collect();
        let (poll, prec, t1, rnd) = (
            num(f[0]) as u8,
            num(f[1]) as u8,
            num(f[2]) as u64,
            num(f[3]) as u64,
        );
        for v6 in [false, true] {
            let mut b = bench();
            if v6 {
                b.slot(2, PEER6, true, true);
            } else {
                b.slot(2, PEER4 as u128, false, true);
            }
            b.poll.set(U::<8>::from(poll));
            b.prec.set(U::<8>::from(prec));
            b.rnd.set(U::<64>::from(rnd));
            b.set_ntp(t1.wrapping_sub(2 * (SEC / 4))); // slot 2
            b.wait_reqs(1);
            let q = &b.reqs[0];
            assert_eq!(q.bytes, hex(rhs), "{line}");
            assert_eq!((q.v6, q.sport, q.dport, q.len), (v6, 123, 123, 48));
            if v6 {
                assert_eq!((q.dst_ip, q.src_ip, q.dst_mac), (PEER6, GUA, mac_of(PEER6)));
            } else {
                assert_eq!(
                    (q.dst_ip, q.dst_mac),
                    (PEER4 as u128, mac_of(PEER4 as u128))
                );
            }
            assert!(q.t_req < q.t40);
            n += 1;
        }
    }
    assert!(n >= 40);
}

#[test]
fn request_bytes() {
    check_request_bytes();
}

#[test]
fn native_request_bytes() {
    check_request_bytes();
}

/// T1 = (time >> 32) + tx_latency of the cycle before byte 40 is sent:
/// with `time` advancing by one 2^-32 s per cycle, T1 - latency names the
/// cycle; it moves with a stall of the payload channel before byte 40.
#[test]
fn t1_sampling_cycle() {
    let mut deltas = vec![];
    for (v6, hold) in [(false, 0usize), (true, 0), (false, 7), (true, 13)] {
        let mut b = bench();
        b.slot(0, if v6 { PEER6 } else { PEER4 as u128 }, v6, true);
        b.lat4.set(U::<64>::from(8032u64));
        b.lat6.set(U::<64>::from(8891u64));
        b.tick = 1 << 32;
        let base = b.ntp();
        // hold the payload channel for `hold` cycles once the request is out
        for _ in 0..300 {
            if b.open.iter().any(|q| !q.is_empty()) {
                break;
            }
            b.cycle();
        }
        assert!(b.open.iter().any(|q| !q.is_empty()));
        b.hold_pay = true;
        b.run(hold);
        b.hold_pay = false;
        b.until_reqs(1, 300);
        let q = &b.reqs[0];
        let lat = if v6 { 8891 } else { 8032 };
        let cyc = q.t1() - lat - base;
        // T1's cycle relative to the cycle the bench read byte 40
        deltas.push(q.t40 as i64 - cyc as i64);
    }
    assert!(deltas.iter().all(|&d| d == deltas[0]), "{deltas:?}");
    // byte 40 is written into the channel in cycle S and read by the bench
    // in S + 1; t1p was loaded at the end of S - 1 from the time of S - 1.
    assert_eq!(deltas[0], 10, "native word-to-byte observation delay: {deltas:?}");
}

/// Era wrap of T1 itself: (time >> 32) + latency crosses 2^64.
#[test]
fn t1_era_wrap() {
    let mut b = bench();
    b.slot(0, PEER4 as u128, false, true);
    b.lat4.set(U::<64>::from(100u64));
    b.set_ntp(u64::MAX - 9);
    b.until_reqs(1, 300);
    assert_eq!(b.reqs[0].t1(), 90);
    let q = b.reqs[0].clone();
    b.feed(good_reply(&q, PEER4 as u128, 0));
    assert_eq!(b.samples_got.len(), 1);
    check_good(
        &b.samples_got[0].0,
        &q,
        &good_reply(&q, PEER4 as u128, 0),
        0,
    );
}

// ------------------------------------------------------------ schedule

/// Requests answered at once: 4 requests 2 s apart, then every 2^poll s
/// (poll 6: 64 s), measured in NTP seconds.
#[test]
fn iburst_then_regular() {
    let mut b = bench();
    b.slot(1, PEER4 as u128, false, true);
    let start = (b.ntp() >> 32) as u32;
    let mut answered = 0;
    // 0.25 s steps over 140 s
    for _ in 0..(140 * 4) {
        b.now += ((SEC / 4) as u128) << 32;
        b.run(130);
        while answered < b.reqs.len() {
            let q = b.reqs[answered].clone();
            b.feed(good_reply(&q, PEER4 as u128, 0));
            answered += 1;
        }
    }
    let secs: Vec<u32> = b.reqs.iter().map(|q| q.sec - start).collect();
    assert_eq!(secs, vec![0, 2, 4, 6, 70, 134], "{secs:?}");
    assert_eq!(b.samples_got.len(), 6);
    assert!(b.samples_got.iter().all(|s| s.0.peer.raw() == 1));
    assert!(b.misses.is_empty());
}

/// Staggered schedule (T4.2c): four slots enabled together start their
/// iburst at `t0 + i * 2^-2` s, then 2, 4, 6 s later, then every 2^poll s
/// from their own previous start (poll 4: 16 s): the per-slot phases
/// persist, and no two requests are ever less than 0.2 s apart. (The
/// bench's `open` assertion also shows requests are never interleaved.)
#[test]
fn staggered_schedule() {
    let peers: [(u128, bool); 4] = [
        (PEER4 as u128, false),
        (PEER4_OFF as u128, false),
        (PEER6, true),
        (PEER6_LL, true),
    ];
    let mut b = bench();
    b.poll.set(U::<8>::from(4u8));
    for (i, (a, v6)) in peers.iter().enumerate() {
        b.slot(i, *a, *v6, true);
    }
    let t0 = b.ntp();
    let mut answered = 0;
    // 1/16 s steps over 40 s
    for _ in 0..(40 * 16) {
        b.run(130);
        while answered < b.reqs.len() {
            let q = b.reqs[answered].clone();
            let src = q.dst_ip;
            b.feed(good_reply(&q, src, 0));
            answered += 1;
        }
        b.now += ((SEC / 16) as u128) << 32;
    }
    // iburst gap 2 s, then 16 s
    let rel = [0u64, 2, 4, 6, 22, 38];
    for (i, (a, _)) in peers.iter().enumerate() {
        let ts: Vec<u64> = b.reqs.iter().filter(|q| q.dst_ip == *a).map(|q| q.t1() - t0).collect();
        assert_eq!(ts.len(), rel.len(), "slot {i}: {ts:?}");
        for (t, r) in ts.iter().zip(rel) {
            let want = r * SEC + i as u64 * (SEC / 4);
            let d = (*t as i64 - want as i64).abs();
            assert!(d <= (SEC / 8) as i64, "slot {i}: start {t:#x}, want {want:#x}");
        }
    }
    let mut all: Vec<u64> = b.reqs.iter().map(|q| q.t1()).collect();
    all.sort();
    assert!(all.windows(2).all(|w| w[1] - w[0] >= SEC / 5), "requests too close: {all:?}");
    assert!(b.misses.is_empty());
}

/// The regular interval follows `poll_log2` (clamped to 4..=17).
#[test]
fn poll_interval_clamped() {
    for (poll, gap) in [(2u8, 16u32), (4, 16), (5, 32)] {
        let mut b = bench();
        b.poll.set(U::<8>::from(poll));
        b.slot(0, PEER4 as u128, false, true);
        let start = (b.ntp() >> 32) as u32;
        let mut answered = 0;
        for _ in 0..(6 + 2 * gap + 2) * 2 {
            b.now += ((SEC / 2) as u128) << 32;
            b.run(130);
            while answered < b.reqs.len() {
                let q = b.reqs[answered].clone();
                b.feed(good_reply(&q, PEER4 as u128, 0));
                answered += 1;
            }
        }
        let secs: Vec<u32> = b.reqs.iter().map(|q| q.sec - start).collect();
        assert_eq!(secs, vec![0, 2, 4, 6, 6 + gap, 6 + 2 * gap], "poll {poll}");
    }
}

#[test]
fn native_regular_poll_decodes_all_exponents_at_the_exact_tick() {
    let tick = SEC / 64;
    for poll in (3u8..=18).chain([0, 255]) {
        let mut b = bench_profile::<true>();
        let v6 = poll % 2 != 0;
        b.poll.set(U::from(poll));
        b.slot(0, if v6 { PEER6 } else { PEER4 as u128 }, v6, true);
        b.until_reqs(1, 300);
        for i in 0..4 {
            let q = b.reqs[i].clone();
            let actual = b.ntp();
            b.confirm(q.t1(), actual);
            b.feed(rfc_time_reply(&q, actual));
            if i < 3 {
                b.advance(2 * SEC, 1, 300);
            }
        }
        assert_eq!(b.samples_got.len(), 4);
        let interval = SEC << poll.clamp(4, 17);
        b.advance(interval - tick, 1, 300);
        assert_eq!(b.reqs.len(), 4, "early poll for {poll}");
        b.advance(tick, 1, 300);
        assert_eq!(b.reqs.len(), 5, "late poll for {poll}");
        assert!(b.misses.is_empty());
    }
}

// ------------------------------------------------------------ addressing

fn first_request(
    slot_addr: u128,
    v6: bool,
    gua_valid: bool,
) -> (Vec<(bool, u128, usize)>, ReqOut) {
    let mut b = bench();
    b.gua_valid.set(Bit::from_bool(gua_valid));
    b.slot(3, slot_addr, v6, true);
    b.wait_reqs(1);
    (b.lookups.clone(), b.reqs[0].clone())
}

#[test]
fn next_hop_ipv4() {
    let (l, q) = first_request(PEER4 as u128, false, true);
    assert_eq!(
        l.iter().map(|x| (x.0, x.1)).collect::<Vec<_>>(),
        vec![(false, PEER4 as u128)]
    );
    assert_eq!(
        (q.dst_ip, q.dst_mac),
        (PEER4 as u128, mac_of(PEER4 as u128))
    );
    let (l, q) = first_request(PEER4_OFF as u128, false, true);
    assert_eq!(
        l.iter().map(|x| (x.0, x.1)).collect::<Vec<_>>(),
        vec![(false, GW4 as u128)]
    );
    assert_eq!(
        (q.dst_ip, q.dst_mac),
        (PEER4_OFF as u128, mac_of(GW4 as u128))
    );
}

fn check_next_hop_ipv6() {
    let same64 = (GUA & (u128::MAX << 64)) | u64::MAX as u128;
    let adjacent64 = GUA ^ (1u128 << 64);
    let ll_last = 0xfebf_ffff_ffff_ffff_ffff_ffff_ffff_ffff;
    // (peer, gua_valid, expected next hop, expected source)
    let cases = [
        (PEER6_LL, true, PEER6_LL, LL),
        (PEER6_LL, false, PEER6_LL, LL),
        (ll_last, true, ll_last, LL),
        (0xfe7f_ffff_ffff_ffff_ffff_ffff_ffff_ffff, true, GW6, GUA),
        (0xfec0_0000_0000_0000_0000_0000_0000_0000, true, GW6, GUA),
        (PEER6, true, PEER6, GUA),
        (PEER6, false, GW6, LL),
        (same64, true, same64, GUA),
        (adjacent64, true, GW6, GUA),
        (PEER6_OFF, true, GW6, GUA),
    ];
    for (peer, gv, nh, src) in cases {
        let (l, q) = first_request(peer, true, gv);
        assert_eq!(
            l.iter().map(|x| (x.0, x.1)).collect::<Vec<_>>(),
            vec![(true, nh)]
        );
        assert_eq!(
            (q.v6, q.dst_ip, q.src_ip, q.dst_mac),
            (true, peer, src, mac_of(nh))
        );
    }
}

#[test]
fn next_hop_ipv6() {
    check_next_hop_ipv6();
}

#[test]
fn native_next_hop_ipv6() {
    check_next_hop_ipv6();
}

#[test]
fn native_ipv6_routed_poll_resolves_gateway_but_checks_remote_source() {
    let gateway_mac = 0x0200_0000_0042;
    let mut b = bench();
    b.all_found = false;
    b.tab6.insert(PEER6_OFF, mac_of(PEER6_OFF));
    b.slot(0, PEER6_OFF, true, true);
    b.run(200);
    assert!(b.reqs.is_empty());
    assert_eq!(
        b.resolves.iter().map(|r| (r.0, r.1)).collect::<Vec<_>>(),
        [(true, GW6)]
    );

    b.tab6.insert(GW6, gateway_mac);
    b.advance(SEC / 64, 1, 200);
    assert!(b.reqs.is_empty(), "retried before the neighbour retry timer");
    b.advance(SEC / 64, 1, 200);
    assert_eq!(b.reqs.len(), 1);
    assert_eq!(
        b.lookups.iter().map(|r| (r.0, r.1)).collect::<Vec<_>>(),
        [(true, GW6), (true, GW6)]
    );
    let poll = b.reqs[0].clone();
    assert_eq!(
        (poll.src_ip, poll.dst_ip, poll.dst_mac),
        (GUA, PEER6_OFF, gateway_mac)
    );
    b.feed(good_reply(&poll, GW6, 0));
    assert!(b.samples_got.is_empty() && b.misses.is_empty());
    let reply = good_reply(&poll, PEER6_OFF, SEC / 8);
    b.feed(reply.clone());
    assert_eq!(b.samples_got.len(), 1);
    check_good(&b.samples_got[0].0, &poll, &reply, 0);
    assert!(b.misses.is_empty());
}

// ------------------------------------------------------------ resolution

#[test]
fn resolution_guard_shares_a_gateway_but_keeps_distinct_targets_independent() {
    for (v6, off, local, gateway) in [
        (false, PEER4_OFF as u128, PEER4 as u128, GW4 as u128),
        (true, PEER6_OFF, PEER6, GW6),
    ] {
        for (peers, expected) in [
            ([off, off + 1, off + 2, gateway], vec![gateway]),
            ([local, local, off, off + 1], vec![local, gateway]),
            ([local, local + 1, local + 2, off], vec![local, local + 1, local + 2, gateway]),
        ] {
            let mut b = bench_profile::<true>();
            b.all_found = false;
            for (slot, addr) in peers.into_iter().enumerate() {
                b.slot(slot, addr, v6, true);
            }
            b.run(100);
            b.advance(SEC, 64, 80);
            assert_eq!(b.lookups.len(), 4 * usize::from(RES_TRIES));
            if v6 {
                // One active target, all four intentions retained. A later
                // target gets the turn as soon as the previous one finishes.
                assert_eq!(b.resolves.len(), 1);
                for (i, &target) in expected.iter().enumerate() {
                    assert_eq!(b.resolves[i].1, target);
                    b.finish_nd(false);
                    b.advance(SEC / 16, 2, 100);
                }
                let masks = match expected.len() {
                    1 => vec![15],
                    2 => vec![3, 12],
                    _ => vec![1, 2, 4, 8],
                };
                assert_eq!(b.nd_errors, masks);
            }
            let sent: Vec<_> = b.resolves.iter().map(|&(family, addr, _)| {
                assert_eq!(family, v6);
                addr
            }).collect();
            assert_eq!(sent, expected);
            assert!(b.reqs.is_empty() && b.misses.is_empty());
        }
    }
}

struct WarpNd;

impl ConfigSet for WarpNd {
    const RESOLUTION_SIM_SHIFT: u8 = 16;
    const LOCAL_MAC: u64 = Board::LOCAL_MAC;
    const LOCAL_IP4: u32 = Board::LOCAL_IP4;
    const GATEWAY_IP4: u32 = Board::GATEWAY_IP4;
    const NETMASK4: u32 = Board::NETMASK4;
    const GATEWAY_IP6: u128 = Board::GATEWAY_IP6;
    const LOCAL_GUA: u128 = Board::LOCAL_GUA;
    const GUA_ENABLED: bool = Board::GUA_ENABLED;
    const UPSTREAM: [(bool, u128, bool); 4] = Board::UPSTREAM;
    const POLL_LOG2: u8 = Board::POLL_LOG2;
    const PRECISION_LOG2: i8 = Board::PRECISION_LOG2;
    const RATE_LIMIT_PER_S: u16 = Board::RATE_LIMIT_PER_S;
    const KOD_ENABLE: bool = Board::KOD_ENABLE;
    const RATE_SECRET: u64 = Board::RATE_SECRET;
    const ENTROPY_SEED: u64 = Board::ENTROPY_SEED;
}

// The 100 MHz guard counts 15 ticks. Phase can steal at most one period.
// Keep the NTP time source independent from this accelerated divider.
const ND_PERIOD: usize = 1 << (23 - WarpNd::RESOLUTION_SIM_SHIFT);
const ND_MIN: usize = 14 * ND_PERIOD;
const ND_MAX: usize = 15 * ND_PERIOD;

#[test]
fn neighbor_role_recheck_stops_on_a_host_and_retries_at_the_next_poll() {
    let mut b = bench_config::<true, WarpNd>();
    b.gateway_is_host = true;
    b.slot(0, PEER6_OFF, true, true);
    b.run(150);
    assert_eq!(b.resolves.len(), 1);
    assert_eq!(b.resolves[0].1, GW6);
    b.finish_nd(true);
    b.advance(SEC / 32, 1, 200);
    // Expire the per-neighbor guard independently of the NTP clock.
    b.run(ND_MAX + 1);
    b.advance(SEC, 16, 200);
    assert!(b.reqs.is_empty());
    assert_eq!(b.resolves.len(), 1, "an answered poll must not resolve indefinitely");
    assert!(b.nd_errors.is_empty(), "a host response is not a timeout");
    b.advance(SEC, 16, 200);
    assert_eq!(b.resolves.len(), 2);
    b.gateway_is_host = false;
    b.finish_nd(true);
    b.advance(SEC / 32, 1, 200);
    assert_eq!(b.reqs.len(), 1);
    assert_eq!(b.reqs[0].dst_ip, PEER6_OFF);
    assert_eq!(b.reqs[0].dst_mac, mac_of(GW6));
}

#[test]
fn neighbor_direct_and_routed_polls_share_a_host_mapping_without_sharing_its_role() {
    let mut b = bench_config::<true, WarpNd>();
    b.gateway_is_host = true;
    b.slot(0, PEER6_OFF, true, true);
    b.slot(1, GW6, true, true);
    b.run(120);
    assert_eq!(b.resolves.len(), 1);
    b.advance(SEC, 32, 120);
    assert_eq!(b.reqs.len(), 1);
    assert_eq!(b.reqs[0].dst_ip, GW6);
    assert_eq!(b.reqs[0].dst_mac, mac_of(GW6));
    b.finish_nd(true);
    b.advance(SEC / 2, 16, 120);
    assert_eq!(b.resolves.len(), 1);
    assert_eq!(b.reqs.len(), 1);
}

#[test]
fn resolution_guard_follows_sfd_for_all_gateway_aliases() {
    for (slot, alias, phase) in [(1, PEER6_OFF + 1, 0), (2, GW6, 1), (3, PEER6_OFF + 2, ND_PERIOD - 1)] {
        let mut b = bench_config::<true, WarpNd>();
        b.all_found = false;
        b.slot(0, PEER6_OFF, true, true);
        b.slot(slot, alias, true, true);
        b.run(100);
        assert_eq!(b.resolves.len(), 1);
        assert_eq!(b.resolves[0].1, GW6);

        // A provisional mapping is useful immediately, then disappears
        // before the next peer starts. The NS is still stuck in TX.
        b.nd_flight.set(Bit::One);
        b.run(2);
        b.tab6.insert(GW6, mac_of(GW6));
        b.finish_nd(true);
        b.advance(SEC / 32, 1, 120);
        assert_eq!(b.reqs.len(), 1);
        assert_eq!(b.reqs[0].dst_ip, PEER6_OFF);
        b.tab6.remove(&GW6);
        b.advance(SEC, 32, 80);
        b.run((ND_PERIOD + phase - b.t % ND_PERIOD) % ND_PERIOD);
        assert!(b.t - b.resolves[0].2 > ND_MAX);
        assert!(b.lookups.len() > 2);
        assert_eq!(b.resolves.len(), 1, "alias {slot} passed a blocked NS");

        // Drive regular lookup retries across the entire guard, including
        // a confirmation coincident with the divider's terminal count.
        b.nd_flight.set(Bit::Zero);
        b.tick = 1 << 54;
        b.run(ND_MIN);
        assert_eq!(b.resolves.len(), 1, "alias {slot} retried too early");
        b.run(ND_MAX - ND_MIN + 2 * ND_PERIOD);
        assert_eq!(b.resolves.len(), 2, "alias {slot} never resumed");
        assert_eq!(b.resolves[1].1, GW6);
        assert!(b.nd_errors.is_empty());
    }
}

#[test]
fn resolution_guard_skips_held_aliases_without_losing_their_owner() {
    let mut b = bench_config::<true, WarpNd>();
    b.all_found = false;
    b.slot(0, PEER6_OFF, true, true);
    b.slot(1, PEER6_OFF + 1, true, true);
    b.slot(2, PEER6, true, true);
    b.run(100);
    assert_eq!(b.resolves.len(), 1);
    assert_eq!(b.resolves[0].1, GW6);

    // Learn on the first flight edge, then lose the cache entry before
    // the next lookup. Slot 1 is next in round-robin order but guarded.
    b.nd_flight.set(Bit::One);
    b.finish_nd(true);
    b.advance(SEC, 32, 80);
    assert_eq!(b.resolves.len(), 2);
    assert_eq!(b.resolves[1].1, PEER6);
    b.run(ND_MAX);

    // The queued command cannot take ownership of the preceding SFD.
    // Once its own NS starts, only the on-link target stays held.
    b.nd_flight.set(Bit::Zero);
    let confirmed = b.t;
    b.run(2);
    b.nd_flight.set(Bit::One);
    b.run(2);
    b.finish_nd(true);
    b.tick = 1 << 54;
    b.run(ND_MIN - (b.t - confirmed));
    assert_eq!(b.resolves.len(), 2);
    b.run(ND_MAX - ND_MIN + 2 * ND_PERIOD);
    assert_eq!(b.resolves.len(), 3);
    assert_eq!(b.resolves[2].1, GW6);
    assert!(b.nd_errors.is_empty());
}

/// Lookup miss, resolve, retry after the retry delay, hit, request; no miss.
#[test]
fn lookup_miss_resolve_hit() {
    for v6 in [false, true] {
        let peer = if v6 { PEER6 } else { PEER4 as u128 };
        let mut b = bench();
        b.all_found = false;
        b.learn = true;
        b.slot(0, peer, v6, true);
        b.run(200);
        assert_eq!(b.lookups.len(), 1);
        assert_eq!(
            b.resolves.iter().map(|r| (r.0, r.1)).collect::<Vec<_>>(),
            vec![(v6, peer)]
        );
        assert!(b.reqs.is_empty());
        // one tick (2^-6 s) is not enough, two are
        b.advance(SEC / 64, 1, 200);
        assert_eq!(b.lookups.len(), 1, "retry before RETRY_TICKS");
        b.advance(SEC / 64, 1, 200);
        assert_eq!(b.lookups.len(), 2);
        assert_eq!(b.reqs.len(), 1);
        assert_eq!(b.reqs[0].dst_mac, mac_of(peer));
        assert!(b.misses.is_empty());
    }
}

#[test]
fn tagged_startup_bounds_resolution_and_counts_the_first_real_poll() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        let mut b = bench_profile::<true>();
        b.all_found = false;
        b.slot(0, peer, v6, true);
        b.run(300);
        if v6 {
            // NTP seconds alone cannot time out an in-flight resolution.
            b.advance(14 * SEC, 14 * 64, 50);
            assert_eq!(b.lookups.len(), RES_TRIES as usize);
            assert!(b.nd_errors.is_empty());
            b.finish_nd(false);
            assert_eq!(b.nd_errors, [1]);
            assert_eq!(b.resolves.len(), 1);
            assert!(b.reqs.is_empty() && b.misses.is_empty());
            b.all_found = true;
            b.advance(2 * SEC - SEC / 64, 1, 200);
            assert!(b.reqs.is_empty());
            b.advance(SEC / 64, 1, 300);
        } else {
            // Seven IPv4 windows at t = 0, 2, ..., 12 s before backoff.
            b.advance(14 * SEC, 14 * 64, 50);
            assert_eq!(b.lookups.len(), 7 * RES_TRIES as usize);
            assert_eq!(b.resolves.len(), 1);
            assert!(b.reqs.is_empty() && b.misses.is_empty());
            b.all_found = true;
            b.advance(61 * SEC, 1, 200);
            assert!(b.reqs.is_empty());
            b.advance(SEC, 1, 300);
        }
        for i in 0..4 {
            assert_eq!(b.reqs.len(), i + 1);
            let q = b.reqs[i].clone();
            b.confirm(q.t1(), q.t1());
            b.feed(good_reply(&q, peer, 0));
            b.advance(2 * SEC, 1, 300);
        }
        assert_eq!(b.reqs.len(), 4);
        assert_eq!(b.samples_got.len(), 4);
        assert!(b.misses.is_empty());
    }
}

/// A next hop that never resolves: RES_TRIES lookups, then the poll is
/// abandoned without a miss (no request was ever sent); once a request has
/// been sent, an abandoned poll is one miss.
#[test]
fn resolution_cap() {
    let mut b = bench();
    b.all_found = false;
    b.slot(0, PEER4 as u128, false, true);
    for _ in 0..40 {
        b.advance(SEC / 64, 1, 100);
    }
    assert_eq!(b.lookups.len(), RES_TRIES as usize);
    assert_eq!(b.resolves.len(), 1);
    assert!(b.reqs.is_empty() && b.misses.is_empty());
    // the next iburst poll (2 s after the first) retries; now it resolves
    b.tab4.insert(PEER4 as u128, mac_of(PEER4 as u128));
    b.advance(2 * SEC, 8, 100);
    assert_eq!(b.reqs.len(), 1);
    let q = b.reqs[0].clone();
    b.feed(good_reply(&q, PEER4 as u128, 0));
    assert_eq!(b.samples_got.len(), 1);
    // the neighbor disappears: the next poll is abandoned and counted
    b.tab4.clear();
    let l0 = b.lookups.len();
    b.advance(3 * SEC, 192, 30);
    assert_eq!(b.lookups.len() - l0, RES_TRIES as usize);
    assert_eq!(b.misses.iter().map(|m| m.0).collect::<Vec<_>>(), vec![0]);
    assert_eq!(b.reqs.len(), 1);
}

// ------------------------------------------------------------ deadline

#[test]
fn deadline_miss_once() {
    let mut b = bench();
    b.set_ntp(T0 + SEC / 2);
    b.slot(0, PEER6, true, true);
    b.until_reqs(1, 300);
    // 1.25 s later (second s + 1.75): still waiting
    b.advance(SEC + SEC / 4, 5, 50);
    assert!(b.misses.is_empty());
    assert_eq!(b.reqs.len(), 1);
    // DEADLINE_S whole seconds after T1's second: one miss; the next iburst
    // request is due 2 s after the first poll start (0.5 s later: tick
    // granularity, not whole seconds)
    b.advance(SEC / 4, 1, 300);
    assert_eq!(DEADLINE_S, 2);
    assert_eq!(b.misses.iter().map(|m| m.0).collect::<Vec<_>>(), vec![0]);
    assert_eq!(b.reqs.len(), 1);
    b.advance(SEC / 2, 2, 300);
    assert_eq!(b.reqs.len(), 2);
    // a late reply to the first request is dropped
    let q0 = b.reqs[0].clone();
    b.feed(good_reply(&q0, PEER6, 0));
    assert!(b.samples_got.is_empty());
    // no more misses for the first one
    b.run(500);
    assert_eq!(b.misses.len(), 1);
    // the second one expires too: exactly one more
    b.advance(2 * SEC, 4, 100);
    assert_eq!(b.misses.len(), 2);
}

// ------------------------------------------------------------ bad replies

fn one_request(v6: bool) -> (Bench<impl Future<Output = ()>>, ReqOut, u128) {
    let peer = if v6 { PEER6 } else { PEER4 as u128 };
    let mut b = bench();
    b.slot(0, peer, v6, true);
    b.until_reqs(1, 300);
    let q = b.reqs[0].clone();
    (b, q, peer)
}

fn check_invalid_replies() {
    for v6 in [false, true] {
        let (mut b, q, peer) = one_request(v6);
        let t1 = q.t1();
        let g = good_reply(&q, peer, 0);
        let mut bad = vec![];
        // wrong origin
        let mut r = g.clone();
        r.pay[31] ^= 1;
        bad.push(r);
        // wrong source address, wrong family, wrong port
        let mut r = g.clone();
        r.src ^= 1;
        bad.push(r);
        let mut r = g.clone();
        r.v6 = !v6;
        bad.push(r);
        let mut r = g.clone();
        r.sport = 1123;
        bad.push(r);
        // mode 3, VN 2, VN 5
        for (vn, mode) in [(4, 3), (2, 4), (5, 4)] {
            let mut r = g.clone();
            r.pay[0] = (vn << 3) | mode;
            bad.push(r);
        }
        // KoD with a wrong origin
        let mut r = g.clone();
        r.pay[1] = 0;
        r.pay[12..16].copy_from_slice(b"DENY");
        r.pay[24..32].copy_from_slice(&(t1 ^ 0x100).to_be_bytes());
        bad.push(r);
        // short (47 bytes)
        let mut r = g.clone();
        r.pay.truncate(47);
        bad.push(r);
        for r in bad {
            b.feed(r);
        }
        assert!(b.samples_got.is_empty() && b.misses.is_empty());
        // the request is still outstanding: the genuine reply is accepted
        b.feed(g.clone());
        assert_eq!(b.samples_got.len(), 1);
        check_good(&b.samples_got[0].0, &q, &g, 0);
    }
}

#[test]
fn spoofed_replies_dropped() {
    check_invalid_replies();
}

#[test]
fn native_spoofed_replies_dropped() {
    check_invalid_replies();
}

/// Authentic but unusable replies (RATE, stratum 16, leap 3): no sample, one
/// miss at once, the request is closed.
#[test]
fn unusable_replies_are_misses() {
    for (li, st) in [(0u8, 0u8), (3, 16), (3, 1), (0, 16)] {
        let (mut b, q, peer) = one_request(false);
        let mut r = good_reply(&q, peer, 0);
        r.pay[0] = (li << 6) | (4 << 3) | 4;
        r.pay[1] = st;
        if st == 0 {
            r.pay[12..16].copy_from_slice(b"RATE");
        }
        b.feed(r);
        assert!(b.samples_got.is_empty());
        assert_eq!(b.misses.iter().map(|m| m.0).collect::<Vec<_>>(), vec![0]);
        b.feed(good_reply(&q, peer, 0));
        assert!(b.samples_got.is_empty(), "request closed");
        b.advance(2 * SEC, 4, 100);
        assert_eq!(b.misses.len(), 1, "no deadline miss after it");
    }
}

fn classify_leap_and_stratum() {
    for v6 in [false, true] {
        for version in [3, 4] {
            for leap in 0..=3 {
                for stratum in [0, 1, 2, 14, 15, 16, 17, u8::MAX] {
                    let (mut b, poll, peer) = one_request(v6);
                    let mut reply = good_reply(&poll, peer, SEC / 3);
                    reply.pay[0] = (leap << 6) | (version << 3) | 4;
                    reply.pay[1] = stratum;
                    b.feed(reply.clone());
                    let usable = (1..=15).contains(&stratum) && leap != 3;
                    // The fixture uses GPS\0 as RefID. At stratum zero it
                    // carries no action, even with the alarm bits set.
                    let ignored = stratum == 0;
                    let missed = !usable && !ignored;
                    assert_eq!(b.samples_got.len(), usize::from(usable));
                    assert_eq!(b.misses.len(), usize::from(missed));
                    if usable {
                        check_good(&b.samples_got[0].0, &poll, &reply, 0);
                    }
                    let follow_up = good_reply(&poll, peer, 0);
                    b.feed(follow_up.clone());
                    assert_eq!(b.samples_got.len(), usize::from(usable || ignored));
                    assert_eq!(b.misses.len(), usize::from(missed));
                    if ignored {
                        check_good(&b.samples_got[0].0, &poll, &follow_up, 0);
                    }
                }
            }
        }
    }
}

#[test]
fn v3_and_v4_classify_authentic_leap_and_stratum_boundaries() {
    classify_leap_and_stratum();
}

#[test]
fn native_v3_and_v4_classify_authentic_leap_and_stratum_boundaries() {
    classify_leap_and_stratum();
}

#[test]
fn confirmed_client_classifies_every_first_octet_before_applying_a_kiss() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        for first in 0..=u8::MAX {
            let mut b = bench_profile::<true>();
            b.slot(0, peer, v6, true);
            b.until_reqs(1, 300);
            let q = b.reqs[0].clone();
            b.confirm(q.t1(), q.t1());
            let mut deny = kod_reply(&q, peer, b"DENY");
            deny.pay[0] = first;
            b.feed(deny);
            // VN=3 or 4 and mode=4. LI cannot turn any other packet
            // into a valid kiss, even with the right address and nonce.
            let accepted = matches!(first & 0x3f, 0x1c | 0x24);
            assert_eq!(b.misses.len(), usize::from(accepted), "octet {first:#04x}");
            assert!(b.samples_got.is_empty());
            b.feed(good_reply(&q, peer, 0));
            assert_eq!(b.samples_got.len(), usize::from(!accepted));
            b.advance(2 * SEC, 1, 300);
            assert_eq!(b.reqs.len(), if accepted { 1 } else { 2 }, "octet {first:#04x}");
        }
    }
}

#[test]
fn nonzero_stratum_never_applies_a_kiss_code_to_the_scheduler() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        for code in [b"RATE", b"DENY", b"RSTR"] {
            for (stratum, leap) in [(1, 0), (15, 2), (1, 3), (16, 3), (255, 0)] {
                let mut b = bench_profile::<true>();
                b.slot(0, peer, v6, true);
                b.until_reqs(1, 300);
                let q = b.reqs[0].clone();
                b.confirm(q.t1(), q.t1());
                let mut reply = good_reply(&q, peer, 0);
                reply.pay[0] = (leap << 6) | 0x24;
                reply.pay[1] = stratum;
                reply.pay[12..16].copy_from_slice(code);
                b.feed(reply.clone());
                let usable = stratum < 16 && leap != 3;
                assert_eq!(b.misses.len(), usize::from(!usable));
                assert_eq!(b.samples_got.len(), usize::from(usable));
                if usable {
                    check_good(&b.samples_got[0].0, &q, &reply, 0);
                }
                b.advance(2 * SEC, 1, 300);
                assert_eq!(b.reqs.len(), 2, "{code:?} at stratum {stratum}, LI={leap}");
            }
        }
    }
}

fn check_precision_and_root_fields() {
    for peer_precision in 0..=u8::MAX {
        let (mut b, poll, peer) = one_request(peer_precision % 2 != 0);
        let local_precision = peer_precision.wrapping_mul(73).wrapping_add(29);
        b.prec.set(U::from(local_precision));
        let mut reply = good_reply(&poll, peer, 0);
        reply.pay[2] = 0xff; // Poll from the peer does not enter sample arithmetic.
        reply.pay[3] = peer_precision;
        reply.pay[4..8].copy_from_slice(&0x8000_0001u32.to_be_bytes());
        reply.pay[8..12].copy_from_slice(&0xffff_fffeu32.to_be_bytes());
        let reference = 0xa531_8000 | u32::from(peer_precision);
        reply.pay[12..16].copy_from_slice(&reference.to_be_bytes());
        b.feed(reply.clone());
        assert!(b.misses.is_empty());
        assert_eq!(b.samples_got.len(), 1);
        check_sample(&b.samples_got[0].0, &poll, &reply, 0, local_precision);
    }
}

#[test]
fn precision_and_root_fields_keep_their_full_wire_ranges() {
    check_precision_and_root_fields();
}

#[test]
fn native_precision_and_root_fields_keep_their_full_wire_ranges() {
    check_precision_and_root_fields();
}

fn check_extension_tails() {
    for v6 in [false, true] {
        for extra in [0, 1, 2, 3, 4, 5, 6, 7, 127, 1404] {
            let (mut b, poll, peer) = one_request(v6);
            let mut good = good_reply(&poll, peer, SEC / 8);
            good.pay[0] = 0x5c; // LI=1, VN=3, mode=4
            good.pay.extend(std::iter::repeat_n(0xbc, extra));
            let mut corrupt = good.clone();
            corrupt.err = true;
            b.feed(corrupt);
            assert!(b.misses.is_empty() && b.samples_got.is_empty());
            b.feed(good.clone());
            if extra != 0 {
                assert!(b.misses.is_empty() && b.samples_got.is_empty());
                good.pay.truncate(48);
                b.feed(good.clone());
            }
            assert_eq!(b.samples_got.len(), 1);
            check_good(&b.samples_got[0].0, &poll, &good, 0);
            assert!(b.misses.is_empty());
        }
    }
}

#[test]
fn extension_tails_are_drained_and_late_errors_leave_the_poll_open() {
    check_extension_tails();
}

#[test]
fn native_extension_tails_are_drained_and_late_errors_leave_the_poll_open() {
    check_extension_tails();
}

fn check_fractional_offset_and_delay() {
    // a = T2-T1, b = T3-T4. Expected offset=floor((a+b)/2),
    // At precision -32, delay=max(1,a-b) in units of 2^-32 seconds.
    let cases: [(i64, i64, i64, u64); 6] = [
        (-4, 1, -2, 1),
        (4, -1, 1, 5),
        (-4, -1, -3, 1),
        (-1, -4, -3, 3),
        (3, 3, 3, 1),
        (0, 0, 0, 1),
    ];
    for start in [T0, u64::MAX - 4] {
        for (a, b, offset, delay) in cases {
            let mut bench = bench();
            bench.prec.set(U::from(0xe0u8));
            bench.set_ntp(start);
            bench.slot(0, PEER6, true, true);
            bench.until_reqs(1, 300);
            let poll = bench.reqs[0].clone();
            let t1 = poll.t1();
            let t4 = t1.wrapping_add(16);
            let mut reply = good_reply(&poll, PEER6, 0);
            reply.rx_ts = t4;
            reply.pay[32..40].copy_from_slice(&t1.wrapping_add_signed(a).to_be_bytes());
            reply.pay[40..48].copy_from_slice(&t4.wrapping_add_signed(b).to_be_bytes());
            bench.feed(reply);
            assert_eq!(bench.samples_got.len(), 1);
            let sample = &bench.samples_got[0].0;
            assert_eq!(sample.offset.raw() as u64 as i64, offset);
            assert_eq!(sample.delay.raw() as u64, delay);
            assert_eq!(sample.t4.raw() as u64, t4);
        }
    }
}

#[test]
fn fractional_offset_rounds_down_and_delay_clamps_to_precision() {
    check_fractional_offset_and_delay();
}

#[test]
fn native_fractional_offset_rounds_down_and_delay_clamps_to_precision() {
    check_fractional_offset_and_delay();
}

#[test]
fn duplicate_reply_ignored() {
    let (mut b, q, peer) = one_request(true);
    let g = good_reply(&q, peer, 3 * SEC);
    b.feed(g.clone());
    b.feed(g.clone());
    assert_eq!(b.samples_got.len(), 1);
    check_good(&b.samples_got[0].0, &q, &g, 0);
    b.advance(3 * SEC / 2, 3, 50);
    assert!(b.misses.is_empty());
}

#[test]
fn err_reply_ignored() {
    let (mut b, q, peer) = one_request(false);
    let mut r = good_reply(&q, peer, 0);
    r.err = true;
    b.feed(r);
    assert!(b.samples_got.is_empty() && b.misses.is_empty());
    // A valid final extension (RFC 7822) is accepted after the failed reply.
    let mut g = good_reply(&q, peer, 0);
    let mut ext = [0xAB; 28];
    ext[..2].copy_from_slice(&0xf900u16.to_be_bytes());
    ext[2..4].copy_from_slice(&28u16.to_be_bytes());
    g.pay.extend_from_slice(&ext);
    b.feed(g.clone());
    assert_eq!(b.samples_got.len(), 1);
    check_good(&b.samples_got[0].0, &q, &g, 0);
}

/// Replies flooding the input do not starve the scheduler.
#[test]
fn reply_flood_does_not_starve() {
    let mut b = bench();
    b.slot(0, PEER4 as u128, false, true);
    let junk = Reply {
        v6: false,
        src: 0xC000_0277,
        sport: 123,
        dport: 123,
        rx_ts: 0,
        pay: vec![0x24; 48],
        err: false,
    };
    for _ in 0..30 {
        b.reply(junk.clone());
    }
    b.until_reqs(1, 3000);
    assert!(!b.inq.is_empty(), "the request went out during the flood");
}

// ------------------------------------------------------------ several slots

#[test]
fn two_slots_in_flight() {
    let mut b = bench();
    b.slot(0, PEER4 as u128, false, true);
    b.slot(1, PEER6_LL, true, true);
    b.slot(3, PEER4_OFF as u128, false, true);
    b.wait_reqs(3);
    let by_ip = |ip: u128| b.reqs.iter().find(|q| q.dst_ip == ip).unwrap().clone();
    let q0 = by_ip(PEER4 as u128);
    let q1 = by_ip(PEER6_LL);
    let q3 = by_ip(PEER4_OFF as u128);
    // answers in another order, each to its own request; slot 3 answered
    // with slot 0's origin is dropped
    let mut cross = good_reply(&q3, PEER4_OFF as u128, 0);
    cross.pay[24..32].copy_from_slice(&q0.t1().to_be_bytes());
    if q0.t1() != q3.t1() {
        b.feed(cross);
        assert!(b.samples_got.is_empty());
    }
    let r1 = good_reply(&q1, PEER6_LL, SEC);
    let r3 = good_reply(&q3, PEER4_OFF as u128, 2 * SEC);
    let r0 = good_reply(&q0, PEER4 as u128, 7);
    b.feed(r1.clone());
    b.feed(r3.clone());
    b.feed(r0.clone());
    assert_eq!(b.samples_got.len(), 3);
    check_good(&b.samples_got[0].0, &q1, &r1, 1);
    check_good(&b.samples_got[1].0, &q3, &r3, 3);
    check_good(&b.samples_got[2].0, &q0, &r0, 0);
    assert!(b.misses.is_empty());
}

/// A disabled slot sends nothing, forgets its request (no miss, its reply
/// is dropped) and restarts its iburst when enabled again.
#[test]
fn slot_disabled() {
    let mut b = bench();
    b.slot(0, PEER4 as u128, false, true);
    b.slot(2, PEER6, true, false);
    b.until_reqs(1, 300);
    b.run(500);
    assert_eq!(b.reqs.len(), 1, "no request for a disabled slot");
    let q = b.reqs[0].clone();
    // disabled with a request outstanding: no miss, the reply is dropped
    b.slot(0, PEER4 as u128, false, false);
    b.run(10);
    b.feed(good_reply(&q, PEER4 as u128, 0));
    b.advance(5 * SEC, 10, 50);
    assert!(b.samples_got.is_empty() && b.misses.is_empty());
    assert_eq!(b.reqs.len(), 1);
    // re-enabled: the iburst restarts at once
    b.slot(0, PEER4 as u128, false, true);
    b.until_reqs(2, 300);
    let q2 = b.reqs[1].clone();
    b.feed(good_reply(&q2, PEER4 as u128, 0));
    assert_eq!(b.samples_got.len(), 1);
}

/// Same address in two slots: the lowest index gets the replies; the other
/// one's request expires as a miss.
#[test]
fn same_address_two_slots() {
    let mut b = bench();
    b.slot(1, PEER4 as u128, false, true);
    b.slot(2, PEER4 as u128, false, true);
    b.wait_reqs(2);
    let q = b.reqs[0].clone();
    b.feed(good_reply(&q, PEER4 as u128, 0));
    assert_eq!(b.samples_got.len(), 1);
    assert_eq!(b.samples_got[0].0.peer.raw(), 1);
    b.advance(2 * SEC, 4, 100);
    assert_eq!(b.misses.iter().map(|m| m.0).collect::<Vec<_>>(), vec![2]);
}

// ------------------------------------------------------------ extremes

/// Offsets near ±2^31 s and an era change between T1 and T4.
#[test]
fn extreme_timestamps() {
    let half = (1u64 << 63) - 2 * SEC;
    for off in [half, half.wrapping_neg(), 0u64.wrapping_sub(SEC / 3)] {
        for start in [T0, u64::MAX - SEC / 1000] {
            let mut b = bench();
            b.set_ntp(start);
            b.slot(0, PEER6, true, true);
            b.until_reqs(1, 300);
            let q = b.reqs[0].clone();
            let r = good_reply(&q, PEER6, off);
            b.feed(r.clone());
            assert_eq!(b.samples_got.len(), 1);
            check_good(&b.samples_got[0].0, &q, &r, 0);
            // symmetric 1 ms paths: the offset is exactly the server's
            assert_eq!(b.samples_got[0].0.offset.raw() as u64, off);
        }
    }
}

// ------------------------------------------------------------ F3: Origin nonce

/// `q` with bytes 40..47 replaced by the clock reading `t1` (for the
/// arithmetic checks, which use the real T1).
fn with_t1(q: &ReqOut, t1: u64) -> ReqOut {
    let mut r = q.clone();
    r.bytes[40..48].copy_from_slice(&t1.to_be_bytes());
    r
}

/// Security finding F3: the Transmit Timestamp of a request is T1's
/// seconds and T1's fraction XOR the entropy word's low 32 bits, sampled in
/// the cycle S byte 40 is sent (the cycle before the bench reads it); the
/// reply must carry that nonce as its Origin, the clock reading T1 itself
/// is rejected, and the sample's arithmetic uses the real T1 (`m_t1`).
#[test]
fn origin_is_the_nonce() {
    for v6 in [false, true] {
        let peer = if v6 { PEER6 } else { PEER4 as u128 };
        let mut b = bench();
        b.rnd_seq = true;
        b.lat4.set(U::<64>::from(8032u64));
        b.lat6.set(U::<64>::from(8891u64));
        b.slot(0, peer, v6, true);
        b.until_reqs(1, 300);
        let q = b.reqs[0].clone();
        let t1 = b.ntp().wrapping_add(if v6 { 8891 } else { 8032 });
        let sent = q.t1();
        assert_eq!(sent >> 32, t1 >> 32, "seconds of T1");
        assert_eq!(sent, nonce(t1, rnd_of(q.t40 - 9)), "fraction: T1 ^ rnd of cycle S");
        assert_ne!(sent, t1);
        b.rnd_seq = false;
        let qr = with_t1(&q, t1);
        // Origin = the clock reading: rejected (no sample, no miss).
        b.feed(good_reply(&qr, peer, 0));
        assert!(b.samples_got.is_empty() && b.misses.is_empty());
        // Origin = the nonce, any single bit flipped: rejected.
        let mut g = good_reply(&qr, peer, 5 * SEC);
        g.pay[24..32].copy_from_slice(&sent.to_be_bytes());
        for bit in [0, 13, 31, 32, 63] {
            let mut r = g.clone();
            r.pay[24..32].copy_from_slice(&(sent ^ (1u64 << bit)).to_be_bytes());
            b.feed(r);
        }
        assert!(b.samples_got.is_empty() && b.misses.is_empty());
        // Origin = the nonce: accepted, arithmetic from the real T1.
        b.feed(g.clone());
        assert_eq!(b.samples_got.len(), 1);
        check_good(&b.samples_got[0].0, &qr, &g, 0);
        assert_eq!(b.samples_got[0].0.offset.raw() as u64, 5 * SEC);
    }
}

#[test]
fn native_reply_uses_wire_nonce_but_measures_from_hardware_t1() {
    let entropy = 0x1357_9bdf_2468_ace0;
    for (peer, v6, latency) in [(PEER4 as u128, false, 8032u64), (PEER6, true, 8891)] {
        let mut b = bench();
        b.set_ntp(T0 + SEC / 3);
        b.rnd.set(U::from(entropy));
        if v6 {
            b.lat6.set(U::from(latency));
        } else {
            b.lat4.set(U::from(latency));
        }
        b.slot(0, peer, v6, true);
        b.until_reqs(1, 300);
        let q = b.reqs[0].clone();
        let t1 = T0 + SEC / 3 + latency;
        let sent = nonce(t1, entropy);
        assert_eq!(q.t1(), sent);
        assert_ne!(t1, sent);

        let local = with_t1(&q, t1);
        let mut reply = good_reply(&local, peer, 5 * SEC);
        b.feed(reply.clone());
        for bit in [0, 13, 31, 32, 63] {
            reply.pay[24..32].copy_from_slice(&(sent ^ (1u64 << bit)).to_be_bytes());
            b.feed(reply.clone());
        }
        assert!(b.samples_got.is_empty() && b.misses.is_empty());

        reply.pay[24..32].copy_from_slice(&sent.to_be_bytes());
        b.feed(reply.clone());
        assert_eq!(b.samples_got.len(), 1);
        check_good(&b.samples_got[0].0, &local, &reply, 0);
    }
}

/// Successive requests draw fresh entropy: the nonces of four slots differ
/// and their seconds stay T1's.
#[test]
fn nonces_differ_between_polls() {
    let mut b = bench();
    b.rnd_seq = true;
    b.slot(0, PEER4 as u128, false, true);
    b.slot(1, PEER6, true, true);
    b.slot(2, PEER6_LL, true, true);
    b.slot(3, PEER4_OFF as u128, false, true);
    b.wait_reqs(4);
    let mut n: Vec<u64> = b.reqs.iter().map(|q| q.t1()).collect();
    for q in &b.reqs {
        assert_eq!((q.t1() >> 32) as u32, q.sec, "seconds of T1 (latency 0)");
    }
    n.sort();
    n.dedup();
    assert_eq!(n.len(), 4);
}

/// `rx_stamp` is the receive timestamp of the last reply `Meta` taken,
/// matched or not (the entropy unit's stirring input).
#[test]
fn rx_stamp_follows_the_replies() {
    let (mut b, q, peer) = one_request(false);
    assert_eq!(b.rx_stamp.get().raw(), 0);
    let mut junk = good_reply(&q, 0xC000_0277, 0);
    junk.rx_ts = 0x1234_5678_9ABC_DEF0;
    b.feed(junk);
    assert_eq!(b.rx_stamp.get().raw() as u64, 0x1234_5678_9ABC_DEF0);
    let g = good_reply(&q, peer, 0);
    b.feed(g.clone());
    assert_eq!(b.rx_stamp.get().raw() as u64, g.rx_ts);
}

include!("support/ntp_rfc_client.rs");
include!("support/ntp_rfc_exchange.rs");
include!("support/ntp_rfc_poll.rs");
include!("support/ntp_rfc_fields.rs");
include!("support/ntp_rfc_poll_matrix.rs");
include!("support/ntp_kod.rs");
include!("support/ntp_kod_policy.rs");

// ------------------------------------------------------------ F9: KoD

/// An authentic KoD for request `q` with kiss code `code`.
fn kod_reply(q: &ReqOut, src: u128, code: &[u8; 4]) -> Reply {
    let mut r = good_reply(q, src, 0);
    r.pay[0] = (3 << 6) | (4 << 3) | 4;
    r.pay[1] = 0;
    r.pay[12..16].copy_from_slice(code);
    r
}

/// Runs a slot-0 IPv4 client in `step`-second steps for `secs` seconds,
/// answering request k with `answer(k, q)`; returns the request seconds
/// relative to the start, and the misses' seconds.
fn kod_run(
    poll: u8,
    secs: u64,
    step_q: u64,
    answer: impl Fn(usize, &ReqOut) -> Option<Reply>,
) -> (Vec<u32>, Vec<u32>) {
    let mut b = bench();
    b.poll.set(U::<8>::from(poll));
    b.slot(0, PEER4 as u128, false, true);
    let start = (b.ntp() >> 32) as u32;
    let mut answered = 0;
    let mut miss_at = vec![];
    for _ in 0..(secs * 4 / step_q) {
        b.now += (((step_q * SEC) / 4) as u128) << 32;
        b.run(130);
        while answered < b.reqs.len() {
            let q = b.reqs[answered].clone();
            if let Some(r) = answer(answered, &q) {
                b.feed(r);
            }
            answered += 1;
        }
        while miss_at.len() < b.misses.len() {
            assert_eq!(b.misses[miss_at.len()].0, 0);
            miss_at.push(((b.ntp() >> 32) as u32).wrapping_sub(start));
        }
    }
    // Relative to the first request.
    let s0 = b.reqs[0].sec - start;
    (
        b.reqs.iter().map(|q| q.sec - start - s0).collect(),
        miss_at.iter().map(|m| m - s0).collect(),
    )
}

/// RATE (F9): one miss, the iburst ends, and the slot's interval doubles
/// from the one in use (poll 6: 2^7, then 2^8 s), never beyond 2^10 s;
/// later normal replies keep the backed-off interval.
#[test]
fn kod_rate_backs_off() {
    let (secs, misses) = kod_run(6, 800, 1, |k, q| {
        Some(if k == 1 || k == 2 {
            kod_reply(q, PEER4 as u128, b"RATE")
        } else {
            good_reply(q, PEER4 as u128, 0)
        })
    });
    assert_eq!(secs, vec![0, 2, 130, 386, 642], "{secs:?}");
    assert_eq!(misses.len(), 2, "{misses:?}");
    // At the cap: poll 9, two RATEs give 2^10 s each time.
    let (secs, misses) = kod_run(9, 2600, 4, |k, q| {
        Some(if k <= 1 {
            kod_reply(q, PEER4 as u128, b"RATE")
        } else {
            good_reply(q, PEER4 as u128, 0)
        })
    });
    assert_eq!(secs, vec![0, 1024, 2048], "{secs:?}");
    assert_eq!(misses.len(), 2);
    // Poll 10 or more: no back-off beyond the configured interval.
    let (secs, _) = kod_run(10, 2600, 4, |k, q| {
        Some(if k == 0 {
            kod_reply(q, PEER4 as u128, b"RATE")
        } else {
            good_reply(q, PEER4 as u128, 0)
        })
    });
    assert_eq!(secs, vec![0, 1024, 2048], "{secs:?}");
}

/// DENY / RSTR (F9): one miss, then the slot sends no more requests; each
/// later poll start (every 2^poll s) is a miss at once, so the clock filter
/// sees the withdrawal first and silence thereafter. With only INIT, the
/// outstanding poll expires at its ordinary deadline and iburst continues.
#[test]
fn kod_deny_and_rstr_kill_the_slot() {
    for code in [b"DENY", b"RSTR"] {
        let (secs, misses) =
            kod_run(4, 70, 1, |_, q| Some(kod_reply(q, PEER4 as u128, code)));
        assert_eq!(secs, vec![0], "{secs:?}");
        assert_eq!(misses.len(), 5, "{misses:?}");
        let gaps: Vec<u32> = misses.windows(2).map(|w| w[1] - w[0]).collect();
        assert!(gaps.iter().all(|&g| g == 16), "{misses:?}");
    }
    let (secs, misses) = kod_run(4, 30, 1, |k, q| {
        Some(if k == 0 {
            kod_reply(q, PEER4 as u128, b"INIT")
        } else {
            good_reply(q, PEER4 as u128, 0)
        })
    });
    assert_eq!(secs, vec![0, 2, 4, 6, 22], "{secs:?}");
    assert_eq!(misses, [DEADLINE_S]);
}

/// A KoD with a wrong Origin is nothing (no back-off, no kill); disabling
/// and re-enabling a dead slot revives it (the KoD state is per slot and
/// cleared with its flags).
#[test]
fn kod_needs_the_origin_and_is_cleared_by_disable() {
    let (mut b, q, peer) = one_request(false);
    let mut bad = kod_reply(&q, peer, b"DENY");
    bad.pay[24..32].copy_from_slice(&(q.t1() ^ 0x10).to_be_bytes());
    b.feed(bad);
    assert!(b.misses.is_empty());
    b.feed(kod_reply(&q, peer, b"DENY"));
    assert_eq!(b.misses.len(), 1);
    b.advance(40 * SEC, 160, 30);
    assert_eq!(b.reqs.len(), 1, "dead");
    b.slot(0, peer, false, false);
    b.run(20);
    b.slot(0, peer, false, true);
    b.until_reqs(2, 600);
}

fn check_expired_kod_across_era_rollover() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        let mut b = bench();
        b.set_ntp(u64::MAX - SEC / 2);
        b.slot(0, peer, v6, true);
        b.until_reqs(1, 300);
        let expired = b.reqs[0].clone();
        assert_eq!(expired.t1() >> 32, u32::MAX as u64);

        b.advance(2 * SEC, 8, 100);
        b.until_reqs(2, 300);
        let current = b.reqs[1].clone();
        assert_eq!(current.t1() >> 32, 1);
        assert_eq!(b.misses.iter().map(|m| m.0).collect::<Vec<_>>(), [0]);

        for code in [b"RATE", b"DENY", b"RSTR"] {
            b.feed(kod_reply(&expired, peer, code));
        }
        b.feed(good_reply(&expired, peer, 0));
        assert!(b.samples_got.is_empty());
        assert_eq!(b.misses.len(), 1);

        let reply = good_reply(&current, peer, 7);
        b.feed(reply.clone());
        assert_eq!(b.samples_got.len(), 1);
        check_good(&b.samples_got[0].0, &current, &reply, 0);
        b.advance(2 * SEC, 8, 100);
        b.until_reqs(3, 300);
        assert_eq!(b.misses.len(), 1, "retired KoD changed the new poll");
    }
}

#[test]
fn expired_kod_cannot_close_a_new_request_even_across_era_rollover() {
    check_expired_kod_across_era_rollover();
}

#[test]
fn native_expired_kod_cannot_close_a_new_request_even_across_era_rollover() {
    check_expired_kod_across_era_rollover();
}

fn check_reply_at_deadline() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        for expired in [false, true] {
            let mut b = bench();
            b.set_ntp(T0 + SEC / 2);
            b.slot(0, peer, v6, true);
            b.until_reqs(1, 300);
            let first = b.reqs[0].clone();
            let deadline = (u64::from(first.sec) + u64::from(DEADLINE_S)) << 32;
            b.set_ntp(deadline - u64::from(!expired));
            b.run(80); // Let the scheduler check the deadline before the reply.
            let mut reply = good_reply(&first, peer, 0);
            reply.rx_ts = b.ntp();
            b.feed(reply.clone());
            if expired {
                assert!(b.samples_got.is_empty());
                assert_eq!(b.misses.iter().map(|m| m.0).collect::<Vec<_>>(), [0]);
                b.feed(kod_reply(&first, peer, b"DENY"));
                assert_eq!(b.misses.len(), 1);
                b.set_ntp(T0 + 2 * SEC + SEC / 2);
                b.until_reqs(2, 300);
                let retry = b.reqs[1].clone();
                let good = good_reply(&retry, peer, 0);
                b.feed(good.clone());
                assert_eq!(b.samples_got.len(), 1);
                check_good(&b.samples_got[0].0, &retry, &good, 0);
            } else {
                assert!(b.misses.is_empty());
                assert_eq!(b.samples_got.len(), 1);
                check_good(&b.samples_got[0].0, &first, &reply, 0);
            }
        }
    }
}

#[test]
fn last_fraction_before_deadline_is_accepted_but_expired_poll_is_closed() {
    check_reply_at_deadline();
}

#[test]
fn native_last_fraction_before_deadline_is_accepted_but_expired_poll_is_closed() {
    check_reply_at_deadline();
}

#[test]
fn duplicate_ipv6_rate_only_backs_off_its_own_slot_once() {
    let mut b = bench();
    b.poll.set(U::from(4u8));
    b.slot(0, PEER4 as u128, false, true);
    b.slot(1, PEER6, true, true);
    b.wait_reqs(2);
    let start = b.reqs[0].sec;
    let mut polls = [Vec::new(), Vec::new()];
    let mut processed = 0;
    for _ in 0..(68 * 4) {
        while processed < b.reqs.len() {
            let request = b.reqs[processed].clone();
            processed += 1;
            let family = usize::from(request.v6);
            polls[family].push(request.sec - start);
            if request.v6 && polls[1].len() == 1 {
                let rate = kod_reply(&request, PEER6, b"RATE");
                b.feed(rate.clone());
                b.feed(rate);
                assert_eq!(b.misses.len(), 1);
            } else {
                let peer = if request.v6 { PEER6 } else { PEER4 as u128 };
                let reply = good_reply(&request, peer, 0);
                let samples = b.samples_got.len();
                b.feed(reply.clone());
                assert_eq!(b.samples_got.len(), samples + 1);
                check_good(&b.samples_got[samples].0, &request, &reply, family as u8);
            }
        }
        b.advance(SEC / 4, 1, 130);
    }
    assert_eq!(polls[0], [0, 2, 4, 6, 22, 38, 54], "IPv4 keeps its schedule");
    assert_eq!(polls[1], [0, 32, 64], "IPv6 doubles its interval once");
    assert_eq!(b.misses.iter().map(|m| m.0).collect::<Vec<_>>(), [1]);
}

#[test]
fn native_replies_check_all_tail_masks_across_the_ntp_era() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        for extra in [0, 1, 2, 3, 127, 1404] {
            let mut b = bench();
            b.set_ntp(u64::MAX - SEC / 1000);
            b.slot(0, peer, v6, true);
            b.until_reqs(1, 300);
            let q = b.reqs[0].clone();
            let mut reply = good_reply(&q, peer, 0);
            assert!(reply.rx_ts < q.t1(), "T4 must cross the era boundary");
            for len in 44..48 {
                let mut short = reply.clone();
                short.pay.truncate(len);
                b.feed(short);
            }
            reply.pay.extend(std::iter::repeat_n(0xa6, extra));
            let mut corrupt = reply.clone();
            corrupt.err = true;
            b.feed(corrupt);
            assert!(b.samples_got.is_empty() && b.misses.is_empty());
            b.feed(reply.clone());
            if extra != 0 {
                assert!(b.misses.is_empty() && b.samples_got.is_empty());
                reply.pay.truncate(48);
                b.feed(reply.clone());
            }
            assert_eq!(b.samples_got.len(), 1);
            check_good(&b.samples_got[0].0, &q, &reply, 0);
        }
    }
}

#[test]
fn native_samples_resume_in_reply_order_after_output_backpressure() {
    let peers = [
        (PEER4 as u128, false),
        (PEER6, true),
        (PEER4_OFF as u128, false),
        (PEER6_LL, true),
    ];
    let mut b = bench();
    for (slot, (peer, v6)) in peers.into_iter().enumerate() {
        b.slot(slot, peer, v6, true);
    }
    b.wait_reqs(peers.len());
    let expected: Vec<_> = [2usize, 1, 3, 0]
        .into_iter()
        .map(|slot| {
            let request = b.reqs.iter().find(|q| q.dst_ip == peers[slot].0).unwrap().clone();
            let reply = good_reply(&request, peers[slot].0, (slot as u64 + 1) * SEC / 8);
            (slot as u8, request, reply)
        })
        .collect();
    b.hold_samples = true;
    for (_, _, reply) in &expected {
        b.reply(reply.clone());
    }
    b.run(500);
    assert!(b.samples_got.is_empty());
    // The sample channel has two slots. With four replies offered, the
    // fourth packet must still be queued at the bench while the third waits.
    assert!(!b.inq.is_empty(), "stimulus did not reach sample backpressure");

    b.hold_samples = false;
    b.run(1000);
    assert!(b.inq.is_empty() && b.misses.is_empty());
    assert_eq!(b.samples_got.len(), expected.len());
    for ((sample, _), (slot, request, reply)) in b.samples_got.iter().zip(&expected) {
        check_good(sample, request, reply, *slot);
    }
    for (_, _, reply) in &expected {
        b.feed(reply.clone());
    }
    assert_eq!(b.samples_got.len(), expected.len());
    assert!(b.misses.is_empty());
}

#[test]
fn native_duplicate_rate_without_backpressure_recovers_after_one_interval() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        let mut b = bench();
        b.poll.set(U::from(4u8));
        b.slot(0, peer, v6, true);
        b.until_reqs(1, 300);
        let first = b.reqs[0].clone();
        let rate = kod_reply(&first, peer, b"RATE");
        b.feed(rate.clone());
        b.feed(rate);
        assert_eq!(b.misses.len(), 1);
        assert!(b.samples_got.is_empty());
        b.advance(31 * SEC, 31, 100);
        assert_eq!(b.reqs.len(), 1);
        b.advance(SEC, 4, 100);
        b.until_reqs(2, 300);
        let retry = b.reqs[1].clone();
        assert_eq!(retry.sec - first.sec, 32);
        let good = good_reply(&retry, peer, 0);
        b.feed(good.clone());
        assert_eq!(b.samples_got.len(), 1);
        check_good(&b.samples_got[0].0, &retry, &good, 0);
        assert_eq!(b.misses.len(), 1);
    }
}

fn check_kod_state_after_reenabling_slot() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        for code in [b"RATE", b"DENY", b"RSTR"] {
            let mut b = bench();
            b.poll.set(U::from(4u8));
            b.slot(0, peer, v6, true);
            b.until_reqs(1, 300);
            let old = b.reqs[0].clone();
            b.feed(kod_reply(&old, peer, code));
            assert_eq!(b.misses.len(), 1);
            b.advance(4 * SEC, 16, 80);
            assert_eq!(b.reqs.len(), 1, "KoD did not end iburst");

            b.slot(0, peer, v6, false);
            b.run(80);
            b.slot(0, peer, v6, true);
            b.until_reqs(2, 300);
            let fresh = b.reqs[1].clone();
            assert_ne!(fresh.t1(), old.t1());
            b.feed(kod_reply(&old, peer, code));
            assert_eq!(b.misses.len(), 1, "replayed KoD changed the new slot");
            let reply = good_reply(&fresh, peer, SEC / 8);
            b.feed(reply.clone());
            assert_eq!(b.samples_got.len(), 1);
            check_good(&b.samples_got[0].0, &fresh, &reply, 0);

            b.advance(2 * SEC, 8, 80);
            b.until_reqs(3, 300);
            assert_eq!(b.reqs[2].sec - fresh.sec, 2, "iburst did not restart");
            assert_eq!(b.misses.len(), 1);
        }
    }
}

#[test]
fn kod_state_clears_and_sampling_resumes_when_a_slot_is_reenabled() {
    check_kod_state_after_reenabling_slot();
}

#[test]
fn native_kod_state_clears_and_sampling_resumes_when_a_slot_is_reenabled() {
    check_kod_state_after_reenabling_slot();
}

fn check_corrupt_and_short_kisses() {
    for v6 in [false, true] {
        let (mut b, request, peer) = one_request(v6);
        for code in [b"RATE", b"DENY", b"RSTR"] {
            let mut corrupt = kod_reply(&request, peer, code);
            corrupt.pay.extend_from_slice(&[0x5a; 9]);
            corrupt.err = true;
            b.feed(corrupt);

            let mut short = kod_reply(&request, peer, code);
            short.pay.truncate(47);
            b.feed(short);
        }
        assert!(b.misses.is_empty() && b.samples_got.is_empty());
        let good = good_reply(&request, peer, 0);
        b.feed(good.clone());
        assert_eq!(b.samples_got.len(), 1);
        check_good(&b.samples_got[0].0, &request, &good, 0);
        b.advance(2 * SEC, 8, 80);
        b.until_reqs(2, 300);
        assert_eq!(b.reqs[1].sec - request.sec, 2);
        assert!(b.misses.is_empty());
    }
}

#[test]
fn corrupt_and_short_kisses_do_not_close_a_poll() {
    check_corrupt_and_short_kisses();
}

#[test]
fn native_corrupt_and_short_kisses_do_not_close_a_poll() {
    check_corrupt_and_short_kisses();
}

fn next_poll_after_stalled_miss<const TAGGED: bool>(code: &[u8; 4]) -> u32 {
    let mut b = bench_profile::<TAGGED>();
    b.poll.set(U::from(4u8));
    for (slot, (peer, v6)) in [(PEER4 as u128, false), (PEER6, true), (PEER6_LL, true)]
        .into_iter()
        .enumerate()
    {
        b.slot(slot, peer, v6, true);
    }
    b.wait_reqs(3);
    b.hold_miss = true;
    for (slot, q) in b.reqs.clone().into_iter().enumerate() {
        if TAGGED {
            b.confirm(q.t1(), q.t1());
        }
        // Fill both entries with an alarm and an unsynchronised response.
        // The third real miss must wait until the consumer resumes.
        if slot == 2 {
            assert!(b.miss.peek().is_some());
            b.feed(kod_reply(&q, q.dst_ip, code));
            if code == b"RATE" {
                continue;
            }
            // An informational kiss cannot block RX even with the miss
            // queue full. The following stratum-16 response closes the poll.
        }
        let mut alarm = good_reply(&q, q.dst_ip, 0);
        if slot == 0 {
            alarm.pay[0] |= 3 << 6;
        } else {
            alarm.pay[1] = 16;
        }
        b.feed(alarm);
    }
    b.run(250);
    assert!(b.misses.is_empty() && b.samples_got.is_empty());
    b.hold_miss = false;
    b.run(100);
    assert_eq!(b.misses.iter().map(|m| m.0).collect::<Vec<_>>(), [0, 1, 2]);
    b.slot(0, PEER4 as u128, false, false);
    b.slot(1, PEER6, true, false);
    b.run(80);
    for _ in 0..=1024 {
        b.advance(SEC, 1, 100);
        if let Some(retry) = b.reqs.get(3) {
            assert_eq!(retry.dst_ip, PEER6_LL);
            assert_eq!(b.misses.len(), 3);
            return retry.sec - b.reqs[2].sec;
        }
    }
    panic!("third peer never resumed polling");
}

#[test]
fn unknown_kiss_preserves_iburst_after_a_stalled_miss() {
    assert_eq!(next_poll_after_stalled_miss::<false>(b"INIT"), 2);
}

#[test]
fn native_unknown_kiss_preserves_iburst_after_a_stalled_miss() {
    for code in [b"INIT", b"STEP", b"NOPE"] {
        assert_eq!(next_poll_after_stalled_miss::<true>(code), 2);
    }
}

#[test]
fn rate_backs_off_once_when_miss_output_is_blocked() {
    assert_eq!(next_poll_after_stalled_miss::<false>(b"RATE"), 32);
}

#[test]
fn native_rate_backs_off_once_when_miss_output_is_blocked() {
    assert_eq!(next_poll_after_stalled_miss::<true>(b"RATE"), 32);
}

#[test]
fn reconfigured_slot_rejects_replies_from_its_previous_upstream() {
    let (mut b, old, peer) = one_request(false);
    b.slot(0, peer, false, false);
    b.run(20);
    b.slot(0, PEER6, true, true);
    b.until_reqs(2, 300);
    let current = b.reqs[1].clone();
    assert!(current.v6);
    assert_eq!(current.dst_ip, PEER6);

    // Even an old IPv4 peer echoing the current Origin cannot affect the
    // replacement IPv6 peer. Both families share the client state machine.
    let mut stale = kod_reply(&old, peer, b"DENY");
    stale.pay[24..32].copy_from_slice(&current.t1().to_be_bytes());
    b.feed(stale);
    b.feed(good_reply(&old, peer, 0));
    assert!(b.samples_got.is_empty() && b.misses.is_empty());

    let reply = good_reply(&current, PEER6, 9);
    b.feed(reply.clone());
    assert_eq!(b.samples_got.len(), 1);
    check_good(&b.samples_got[0].0, &current, &reply, 0);
}

/// Keep the wire nonce for Origin, but use the measured T1 for all
/// arithmetic, even if a queue crosses a seconds or era boundary.
#[test]
fn confirmed_t1_survives_rollover_and_out_of_order_completions() {
    let peers = [
        (PEER4 as u128, false),
        (PEER6, true),
        (PEER4_OFF as u128, false),
        (PEER6_LL, true),
    ];
    for base in [T0, u64::MAX - SEC + 1] {
        let mut b = bench_profile::<true>();
        b.set_ntp(base);
        b.rnd_seq = true;
        for (i, (peer, v6)) in peers.into_iter().enumerate() {
            b.slot(i, peer, v6, true);
        }
        b.wait_reqs(4);
        let mut polls = vec![];
        for (slot, (peer, _)) in peers.into_iter().enumerate() {
            let q = b.reqs.iter().find(|q| q.dst_ip == peer).unwrap();
            let stamp = base.wrapping_add(SEC + (slot as u64 + 1) * 1234);
            assert_ne!(stamp >> 32, q.t1() >> 32);
            let real = with_t1(q, stamp);
            let mut r = good_reply(&real, peer, SEC / 64);
            r.pay[24..32].copy_from_slice(&q.t1().to_be_bytes());
            polls.push((q.t1(), real, r));
        }
        b.set_ntp(base.wrapping_add(SEC + SEC / 8));
        for i in [3, 0, 2, 1] {
            let (nonce, real, _) = &polls[i];
            b.confirm(*nonce ^ (1 << 63), real.t1() + 1);
            b.confirm(*nonce, real.t1());
            b.confirm(*nonce, real.t1() + 2);
        }
        for (n, i) in [2, 1, 3, 0].into_iter().enumerate() {
            let (_, real, r) = &polls[i];
            b.feed(good_reply(real, r.src, 0)); // actual T1 is not the nonce
            assert_eq!(b.samples_got.len(), n);
            b.feed(r.clone());
            assert_eq!(b.samples_got.len(), n + 1);
            check_good(&b.samples_got[n].0, real, r, i as u8);
        }
        assert!(b.misses.is_empty());
    }
}

#[test]
fn client_waits_briefly_for_completion_and_never_uses_an_unconfirmed_t1() {
    for late in [false, true] {
        let mut b = bench_profile::<true>();
        b.slot(0, PEER4 as u128, false, true);
        b.until_reqs(1, 300);
        let nonce = b.reqs[0].t1();
        let actual = with_t1(&b.reqs[0], nonce + 98765);
        let mut r = good_reply(&actual, PEER4 as u128, SEC / 16);
        r.pay[24..32].copy_from_slice(&nonce.to_be_bytes());
        b.reply(r.clone());
        b.run(65);
        assert!(b.samples_got.is_empty());
        if late {
            b.run(100);
            b.tx_window();
            b.tx_window();
            b.set_ntp(T0 + DEADLINE_S as u64 * SEC);
            b.run(300);
            assert_eq!(b.misses.len(), 1);
            assert_eq!(b.reqs.len(), 1);
            b.advance(2 * SEC, 1, 300);
            assert_eq!(b.reqs.len(), 2);
            let next = b.reqs[1].clone();
            b.confirm(nonce, actual.t1());
            b.feed(good_reply(&next, PEER4 as u128, 0));
            b.run(100);
            assert!(b.samples_got.is_empty());
            b.confirm(next.t1(), next.t1() + 1);
            b.feed(good_reply(&next, PEER4 as u128, 0));
            assert_eq!(b.samples_got.len(), 1);
        } else {
            b.confirm(nonce, actual.t1());
            b.run(100);
            assert_eq!(b.samples_got.len(), 1);
            check_good(&b.samples_got[0].0, &actual, &r, 0);
        }
    }
}

#[test]
fn client_discards_a_pre_step_poll_even_if_the_stamp_arrives_late() {
    let mut b = bench_profile::<true>();
    b.slot(0, PEER4 as u128, false, true);
    b.until_reqs(1, 300);
    let q = b.reqs[0].clone();
    b.now += 1;
    b.confirm(q.t1(), q.t1() + 91);
    b.feed(good_reply(&q, PEER4 as u128, 0));
    assert!(b.samples_got.is_empty());
}

#[test]
fn acquisition_step_retires_old_requests_and_restarts_the_burst_only_once() {
    let peer = PEER4 as u128;
    let mut b = bench_profile::<true>();
    b.slot(0, peer, false, true);
    b.until_reqs(1, 300);
    let stale = b.reqs[0].clone();
    b.set_ntp(4_006_358_000 * SEC);
    b.now |= 1;
    b.run(100);
    b.confirm(stale.t1(), stale.t1() + 1);
    b.feed(good_reply(&stale, peer, 0));
    assert!(b.samples_got.is_empty() && b.misses.is_empty());
    for i in 1..=4 {
        b.advance(2 * SEC - SEC / 64, 1, 100);
        assert_eq!(b.reqs.len(), i, "poll before the two-second guard");
        b.advance(SEC / 64, 1, 300);
        assert_eq!(b.reqs.len(), i + 1);
        let q = b.reqs[i].clone();
        b.confirm(q.t1(), q.t1());
        b.feed(good_reply(&q, peer, 0));
        assert_eq!(b.samples_got.len(), i);
    }
    // Further changes of epoch cannot reopen the burst.
    for steps in [2, 4] {
        b.now += steps;
        b.run(100);
    }
    b.advance(63 * SEC, 1, 300);
    assert_eq!(b.reqs.len(), 5);
    b.advance(SEC, 1, 300);
    assert_eq!(b.reqs.len(), 6);
    assert!(b.misses.is_empty());
}

#[test]
fn acquisition_step_preserves_rate_at_the_cap_and_disabled_peers() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        for (code, poll, wait_s) in [
            (b"RATE", 6u8, 128), (b"RATE", 10, 1024),
            (b"DENY", 6, 2048), (b"RSTR", 6, 2048),
        ] {
            let mut b = bench_profile::<true>();
            b.poll.set(U::from(poll));
            b.slot(0, peer, v6, true);
            b.until_reqs(1, 300);
            let q = b.reqs[0].clone();
            b.confirm(q.t1(), q.t1());
            b.feed(kod_reply(&q, peer, code));
            assert_eq!(b.misses.len(), 1);
            b.set_ntp(4_006_358_000 * SEC);
            b.now |= 1;
            b.run(300);
            b.now += 4;
            b.run(100);
            b.advance((wait_s - 1) * SEC, 1, 300);
            assert_eq!(b.reqs.len(), 1);
            b.advance(SEC, 1, 300);
            assert_eq!(b.reqs.len(), if code == b"RATE" { 2 } else { 1 });
        }
    }
}

#[test]
fn client_generation_retries_an_interrupted_last_burst_lookup_after_two_seconds() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        for poll in [6u8, 10] {
            let mut b = bench_profile::<true>();
            b.now |= 1; // Acquisition has already rebased this association.
            b.poll.set(U::from(poll));
            b.slot(0, peer, v6, true);
            for i in 0..3 {
                if i != 0 {
                    b.advance(2 * SEC, 1, 200);
                }
                b.until_reqs(i + 1, 300);
                let q = b.reqs[i].clone();
                b.confirm(q.t1(), q.t1());
                b.feed(good_reply(&q, peer, 0));
            }
            let regular = SEC << poll;
            let backoff = (2 * regular).min(1024 * SEC);
            // Interrupt the final iburst poll, the first regular poll and
            // the next poll under RATE backoff.
            for (i, interval) in [2 * SEC, regular, backoff].into_iter().enumerate() {
                let sent = 3 + i;
                // Also cancel a final negative acknowledgement that would
                // otherwise exhaust resolution and report a spurious miss.
                let last_try = poll == 10 && i == 0;
                if last_try {
                    b.all_found = false;
                    b.advance(interval, 1, 200);
                    for _ in 1..RES_TRIES - 1 {
                        b.advance(SEC / 32, 1, 100);
                    }
                    assert_eq!(b.lookups.len(), sent + usize::from(RES_TRIES - 1));
                    assert_eq!(b.resolves.len(), 1);
                }
                let lookups = b.lookups.len();
                b.hold_lookup = true;
                b.advance(if last_try { SEC / 32 } else { interval }, 1, 200);
                assert_eq!(b.lookups.len(), lookups + 1);
                assert_eq!(b.rsp4.len() + b.rsp6.len(), 1);
                assert_eq!(b.reqs.len(), sent);
                b.now += 4;
                b.run(20);
                b.all_found = true;
                b.hold_lookup = false;
                b.run(100);
                assert!(b.rsp4.is_empty() && b.rsp6.is_empty());
                assert_eq!(b.misses.len(), usize::from(i == 2));
                b.advance(interval - SEC / 64, 1, 200);
                assert_eq!(b.lookups.len(), lookups + 1, "early retry of poll {sent}");
                assert_eq!(b.reqs.len(), sent);
                b.advance(SEC / 64, 1, 200);
                assert_eq!(b.reqs.len(), sent + 1, "missing poll {} after rebase", sent + 1);
                let q = b.reqs[sent].clone();
                b.confirm(q.t1(), q.t1());
                if i == 1 {
                    b.feed(kod_reply(&q, peer, b"RATE"));
                } else {
                    b.feed(good_reply(&q, peer, 0));
                }
            }
            assert_eq!(b.samples_got.len(), 5);
            assert_eq!(b.misses.len(), 1);
        }
    }
}

#[test]
fn client_generation_rebases_all_slots_after_unobserved_steps() {
    let peers = [(PEER4 as u128, false), (PEER6, true), (PEER4_OFF as u128, false), (PEER6_LL, true)];
    for steps in [2u16, 4, 0x4000] {
        let mut b = bench_profile::<true>();
        b.rnd_seq = true;
        for (slot, (ip, v6)) in peers.into_iter().enumerate() {
            b.slot(slot, ip, v6, true);
        }
        b.wait_reqs(4);
        // The network sees only the final snapshot of the corrected clock.
        b.set_ntp(T0 - 10 * SEC);
        b.now |= u128::from(steps);
        for q in b.reqs.clone() {
            b.confirm(q.t1(), T0);
            b.feed(rfc_time_reply(&q, T0));
        }
        assert!(b.samples_got.is_empty() && b.misses.is_empty());
        b.advance(2 * SEC - SEC / 64, 1, 100);
        assert_eq!(b.reqs.len(), 4);
        for slot in 0..4 {
            b.advance(if slot == 0 { SEC / 64 } else { SEC / 4 }, 1, 200);
            assert_eq!(b.reqs.len(), 5 + slot);
            let fresh = b.reqs[4 + slot].clone();
            let stamp = b.ntp();
            b.confirm(fresh.t1(), stamp);
            b.feed(rfc_time_reply(&fresh, stamp));
            assert_eq!(b.samples_got.len(), slot + 1);
            assert_eq!(b.samples_got[slot].0.peer.raw(), slot as u128);
            assert_eq!(b.samples_got[slot].0.epoch, U::from(steps));
        }
        assert!(b.misses.is_empty());
    }
}

#[test]
fn client_generation_checks_the_rx_stamp_and_exhausted_tags() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        for generation in [0x4005u16, 0x8000, 0xffff] {
            let mut b = bench_profile::<true>();
            b.now |= u128::from(generation);
            b.slot(0, peer, v6, true);
            b.until_reqs(1, 300);
            let q = b.reqs[0].clone();
            b.confirm(q.t1(), T0);
            let reply = rfc_time_reply(&q, T0);
            for change in [2, 4, 0x4000, 0x8000] {
                b.rx_epoch_override = Some(generation ^ change);
                b.feed(reply.clone());
                assert!(b.samples_got.is_empty());
            }
            b.rx_epoch_override = None;
            b.feed(reply);
            assert_eq!(b.samples_got.len(), usize::from(generation < 0x8000));
            assert!(b.misses.is_empty());
        }
    }
}

#[test]
fn client_generation_preserves_queued_samples_but_discards_stalled_work() {
    let mut b = bench_profile::<true>();
    b.slot(0, PEER4 as u128, false, true);
    b.slot(1, PEER6, true, true);
    b.slot(2, PEER4_OFF as u128, false, true);
    b.wait_reqs(3);
    b.hold_samples = true;
    for q in b.reqs.clone() {
        b.confirm(q.t1(), q.t1());
        b.feed(rfc_time_reply(&q, q.t1()));
    }
    // Two accepted samples are in the channel. The third is still private.
    assert!(b.samples.peek().is_some());
    b.now += 4;
    b.run(100);
    b.hold_samples = false;
    b.run(100);
    assert_eq!(b.samples_got.len(), 2);
    for (i, (s, _)) in b.samples_got.iter().enumerate() {
        assert_eq!(s.peer.raw(), i as u128);
        assert_eq!(s.epoch.raw(), 0);
    }
    b.advance(2 * SEC, 1, 200);
    let fresh = b.reqs[3].clone();
    b.confirm(fresh.t1(), fresh.t1());
    b.feed(rfc_time_reply(&fresh, fresh.t1()));
    assert_eq!(b.samples_got.len(), 3);
    assert_eq!(b.samples_got[2].0.epoch.raw(), 4);
}

#[test]
fn client_generation_invalidates_xleave_history_before_and_during_retry() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        for mid_packet in [false, true] {
            let mut b = bench_config::<true, InterleavedPeer>();
            b.now |= 1; // acquisition already handled
            b.slot(0, peer, v6, true);
            b.until_reqs(1, 300);
            let first = b.reqs[0].clone();
            b.confirm(first.t1(), T0);
            b.feed(rfc_time_reply(&first, T0));
            assert_eq!(b.samples_got.len(), 1);
            if mid_packet {
                b.hold_pay = true;
                b.advance(2 * SEC, 1, 150);
                assert!(!b.open[usize::from(v6)].is_empty());
            }
            b.now += 4;
            b.hold_pay = false;
            b.run(150);
            if mid_packet {
                let crossing = b.reqs[1].clone();
                assert_ne!(&crossing.bytes[24..40], &[0; 16]);
                b.confirm(crossing.t1(), b.ntp());
                b.feed(rfc_time_reply(&crossing, b.ntp()));
                assert_eq!(b.samples_got.len(), 1);
            }
            // The first classic request after the step is lost. Replacing
            // its nonce must never revive the previous generation's cookie.
            let before = 1 + usize::from(mid_packet);
            b.advance(2 * SEC, 1, 200);
            assert_eq!(b.reqs.len(), before + 1);
            let lost = b.reqs[before].clone();
            assert_eq!(&lost.bytes[24..40], &[0; 16]);
            b.confirm(lost.t1(), b.ntp());
            b.advance(2 * SEC, 1, 200);
            assert_eq!(b.misses.len(), 1);
            let retry = b.reqs[before + 1].clone();
            assert_eq!(&retry.bytes[24..40], &[0; 16]);
            b.confirm(retry.t1(), b.ntp());
            b.feed(rfc_time_reply(&retry, b.ntp()));
            assert_eq!(b.samples_got.len(), 2);
            assert_eq!(b.samples_got[1].0.epoch.raw(), 5);
        }
    }
}

#[test]
fn ambiguous_tx_nonce_cannot_supply_a_stamp_to_either_peer() {
    let mut b = bench_profile::<true>();
    b.slot(0, PEER4 as u128, false, true);
    b.slot(1, PEER6, true, true);
    b.until_reqs(1, 300);
    b.run(80);
    // Cancel the stagger of slot 1 in the fractional part of its nonce.
    b.set_ntp(T0 + SEC / 4);
    b.rnd.set(U::from(SEC / 4));
    b.until_reqs(2, 300);
    let nonce = b.reqs[0].t1();
    assert_eq!(nonce, b.reqs[1].t1());
    b.confirm(nonce, T0 + 1);
    b.confirm(nonce, T0 + SEC / 4 + 1);
    for i in 0..2 {
        let q = b.reqs[i].clone();
        b.feed(good_reply(&q, q.dst_ip, 0));
    }
    b.run(100);
    assert!(b.samples_got.is_empty() && b.misses.is_empty());
    b.set_ntp(T0 + DEADLINE_S as u64 * SEC);
    b.tx_window();
    assert!(b.misses.is_empty());
    b.tx_window();
    assert_eq!(b.misses.len(), 2);
}

// ------------------------------------------------------------ Verilog

#[test]
fn lowers_to_verilog() {
    let v = crate::cosim::generated("ntp_client", NtpClient::verilog("ntp_client"));
    assert!(v.contains("module ntp_client"));
}

#[test]
fn stalled_miss_retains_the_generation_of_the_decision() {
    let mut b = bench_profile::<true>();
    b.slot(0, PEER4 as u128, false, true);
    b.slot(1, PEER6, true, true);
    b.slot(2, PEER4_OFF as u128, false, true);
    b.wait_reqs(3);
    b.hold_miss = true;
    for q in b.reqs.clone() {
        b.confirm(q.t1(), q.t1());
        b.feed(kod_reply(&q, q.dst_ip, b"RATE"));
    }
    b.run(250);
    // Two losses have been sent. The third is still inside S_MISS.
    assert!(b.miss.peek().is_some());
    b.now += 4;
    b.run(100);
    let mut received = Vec::new();
    for _ in 0..100 {
        if let Some(m) = b.miss.recv() {
            received.push((m.peer.raw(), m.epoch.raw()));
        }
        b.run(1);
    }
    assert_eq!(received, [(0, 0), (1, 0), (2, 0)]);
    assert!(b.samples_got.is_empty());
}

fn check_tx_pause<C: ConfigSet>(v6: bool, stepped: bool, lost: bool) {
    let mut b = bench_config::<true, C>();
    b.rnd_seq = true;
    b.slot(0, if v6 { PEER6 } else { PEER4 as u128 }, v6, true);
    b.until_reqs(1, 1000);
    let first = b.reqs[0].clone();
    assert_eq!(first.bytes.len(), if C::UPSTREAM_CMAC[0].0 == 0 { 48 } else { 68 });
    if stepped {
        b.now |= 4;
        b.run(150);
    }
    // A wall-clock jump alone is not evidence that TX drained the queue.
    b.advance(17 * SEC, 1, 400);
    b.tx_window();
    assert_eq!((b.reqs.len(), b.misses.len()), (1, 0));
    if lost {
        b.tx_window();
    } else {
        b.confirm(first.t1(), b.ntp());
        b.run(100);
    }
    assert_eq!(b.misses.len(), usize::from(lost && !stepped));
    b.advance(2 * SEC - SEC / 64, 1, 400);
    assert_eq!(b.reqs.len(), 1);
    b.advance(SEC / 64, 1, 1000);
    assert_eq!(b.reqs.len(), 2);
    assert_ne!(b.reqs[1].t1(), first.t1());
    assert_eq!(b.misses.len(), usize::from(!stepped));
    // A new nonce cannot inherit the previous poll's service credit.
    b.advance(17 * SEC, 1, 400);
    b.tx_window();
    assert_eq!((b.reqs.len(), b.misses.len()), (2, usize::from(!stepped)));
}

#[test]
fn tx_pause_keeps_one_poll_across_deadline_and_epoch_change() {
    for v6 in [false, true] {
        for stepped in [false, true] {
            for lost in [false, true] {
                check_tx_pause::<Board>(v6, stepped, lost);
                check_tx_pause::<SignedKodPeer<false>>(v6, stepped, lost);
            }
        }
    }
}

#[test]
fn waiting_for_tx_does_not_block_a_different_peer_after_a_step() {
    let mut b = bench_profile::<true>();
    b.slot(0, PEER4 as u128, false, true);
    b.slot(1, PEER6, true, true);
    b.wait_reqs(2);
    b.confirm(b.reqs[1].t1(), b.ntp());
    b.now |= 1;
    b.run(300);
    b.advance(3 * SEC, 1, 400);
    assert_eq!(b.reqs.len(), 3);
    assert_eq!(b.reqs[2].dst_ip, PEER6);
    assert!(b.misses.is_empty());
}

#[test]
fn nd_failure_is_not_replayed_across_a_clock_step_or_disable() {
    for cancel in [0, 1, 2, 3] {
        let mut b = bench_profile::<true>();
        b.all_found = false;
        b.slot(0, PEER6_OFF, true, true);
        b.slot(1, PEER6_OFF + 1, true, true);
        b.run(120);
        b.advance(SEC, 64, 80);
        assert_eq!(b.resolves.len(), 1);
        assert!(b.nd_errors.is_empty());
        if cancel == 0 {
            b.now += 1;
        } else if cancel == 1 {
            b.now += 1;
            b.run(150);
            b.advance(SEC, 64, 80);
        } else {
            b.slot(0, PEER6_OFF, true, false);
            if cancel == 2 {
                b.run(150);
            }
        }
        b.finish_nd(false);
        let expected = if cancel >= 2 { vec![2] } else { vec![] };
        assert_eq!(b.nd_errors, expected);
        assert!(b.misses.is_empty() && b.reqs.is_empty());
        b.all_found = true;
        b.advance(3 * SEC, 96, 90);
        assert!(b.reqs.iter().any(|q| q.v6));
        assert_eq!(b.nd_errors, expected);
    }
}

#[test]
fn nd_failure_after_a_real_poll_is_delivered_once_under_backpressure() {
    let (mut b, q, _) = rfc_poll(true);
    b.feed(rfc_time_reply(&q, T0));
    b.all_found = false;
    b.advance(2 * SEC, 1, 300);
    b.advance(5 * SEC, 320, 80);
    assert_eq!(b.resolves.len(), 1);
    assert!(b.misses.is_empty());
    b.hold_miss = true;
    b.finish_nd(false);
    b.run(500);
    assert_eq!(b.nd_errors, [1]);
    assert!(b.misses.is_empty());
    b.hold_miss = false;
    b.run(100);
    assert_eq!(b.misses.len(), 1);
    assert_eq!(b.misses[0].0, 0);
    assert!(b.withdrawals.is_empty());
    b.all_found = true;
    expect_next_poll(&mut b, 2 * SEC);
    assert_eq!(b.misses.len(), 1);
    assert_eq!(b.nd_errors, [1]);
}

#[test]
fn nd_success_after_parking_wakes_all_waiters_without_a_loss() {
    let mut b = bench_profile::<true>();
    b.all_found = false;
    for slot in 0..4 {
        b.slot(slot, PEER6_OFF + slot as u128, true, true);
    }
    b.run(100);
    b.advance(3 * SEC, 192, 90);
    assert_eq!(b.lookups.len(), 4 * usize::from(RES_TRIES));
    assert_eq!(b.resolves.len(), 1);
    b.tab6.insert(GW6, mac_of(GW6));
    b.finish_nd(true);
    b.run(600);
    assert_eq!(b.reqs.len(), 4);
    assert!(b.reqs.iter().all(|q| q.v6 && q.dst_mac == mac_of(GW6)));
    assert!(b.misses.is_empty() && b.nd_errors.is_empty());
}

#[test]
fn nd_success_releases_its_group_while_another_target_is_resolving() {
    // Whichever slot SCAN visits first, do not park the successful aliases
    // behind the following target. No new ND result arrives during the check.
    for phase in 0..12 {
        let mut b = bench_profile::<true>();
        b.all_found = false;
        for (i, peer) in [PEER6_OFF, PEER6, PEER6_OFF + 1, PEER6_OFF + 2].into_iter().enumerate() {
            b.slot(i, peer, true, true);
        }
        b.run(100);
        b.advance(SEC, 64, 80);
        b.run(phase);
        assert_eq!(b.resolves.len(), 1);
        assert_eq!(b.resolves[0].1, GW6);
        b.tab6.insert(GW6, mac_of(GW6));
        b.finish_nd(true);
        b.run(400);
        assert_eq!(b.resolves.len(), 2);
        assert_eq!(b.resolves[1].1, PEER6);
        assert_eq!(b.reqs.len(), 3, "phase {phase}");
        assert!(b.reqs.iter().all(|q| q.v6 && q.dst_mac == mac_of(GW6)));
        b.finish_nd(false);
        assert_eq!(b.nd_errors, [2]);
        assert!(b.misses.is_empty());
    }
}

#[test]
fn nd_failure_skips_denied_aliases_but_reaches_the_other_server_on_that_gateway() {
    for code in [b"DENY", b"RSTR"] {
        let mut b = bench_config::<true, BoardFrance>();
        b.slot(0, PEER6_OFF, true, true);
        b.until_reqs(1, 300);
        let q = b.reqs[0].clone();
        b.confirm(q.t1(), T0);
        b.all_found = false;
        b.slot(1, PEER6_OFF, true, true);
        b.slot(2, PEER6_OFF + 1, true, true);
        // Arm both slots before advancing time. Slot 2 starts half a second
        // after arming and needs another seven retry intervals to park.
        b.run(100);
        b.advance(3 * SEC / 4, 48, 90);
        assert_eq!(b.lookups.len(), 1 + 2 * usize::from(RES_TRIES));
        assert_eq!(b.resolves.len(), 1);
        assert_eq!(b.resolves[0].1, GW6);
        b.feed(kod_reply(&q, PEER6_OFF, code));
        assert_eq!(b.withdrawals, [(0, 0), (1, 0)]);
        b.finish_nd(false);
        assert_eq!(b.nd_errors, [4]);
        assert_eq!(b.misses.len(), 2);
        b.all_found = true;
        b.advance(2 * SEC, 1, 300);
        assert_eq!(b.reqs.len(), 2);
        assert_eq!(b.reqs[1].dst_ip, PEER6_OFF + 1);
        assert_eq!(b.nd_errors, [4]);
    }
}
