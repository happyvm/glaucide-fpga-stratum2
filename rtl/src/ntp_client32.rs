// SPDX-License-Identifier: Apache-2.0
//! Word-wide version; packet grants and control policy are unchanged.
use super::arp::ArpEntry;
use super::comp::{mux, Clock, DefaultClock, In, Mem, Out, Reg, Rx, Tx, Unit};
use super::ntp_types::{Sample, PEERS, PHI_Q32};
use super::stream::Meta;
use super::stream32::{word_bytes, FrameWord32};
use super::udp4_tx::UdpTxReq;
use super::udp6_tx::Udp6TxReq;
use txhdl::types::{Bit, U};
use txhdl::{check, cover, lower, with, Trace};

/// UDP port of NTP (our source port and the server's).
pub const NTP_PORT: u16 = 123;
/// Request length, bytes.
pub const REQ_LEN: u16 = 48;
/// Requests of the initial burst, and their spacing in seconds.
pub const IBURST_COUNT: u8 = 4;
pub const IBURST_GAP_S: u32 = 2;
/// A request expires when `now_s - tsent >= DEADLINE_S` (1 to 2 s after T1).
pub const DEADLINE_S: u32 = 2;
/// Clamp of `poll_log2`.
pub const POLL_MIN: u8 = 4;
pub const POLL_MAX: u8 = 17;
/// Failed lookups per poll before it is abandoned.
pub const RES_TRIES: u8 = 8;
/// Ticks (2^-6 s) between two lookups of one poll.
pub const RETRY_TICKS: u32 = 2;
/// Byte 0 of a request: LI 0, VN 4, mode 3.
pub const REQ_B0: u8 = 0x23;
/// Kiss codes (RFC 5905 §7.4) in the Reference ID of a stratum-0 reply.
pub const KOD_RATE: u32 = 0x5241_5445; // "RATE"
pub const KOD_DENY: u32 = 0x4445_4E59; // "DENY"
pub const KOD_RSTR: u32 = 0x5253_5452; // "RSTR"
/// Largest poll exponent a RATE back-off reaches (2^10 s).
pub const KOD_POLL_MAX: u8 = 10;

const _: () = assert!(PEERS == 4);
// The iburst tick mask (`ival_m`, all bits from 7 up) is 2 s = 2^7 ticks.
const _: () = assert!(IBURST_GAP_S == 2);

const S_SCAN: u8 = 0;
const S_RX: u8 = 1;
const S_CHK: u8 = 2;
const S_C2: u8 = 3;
const S_SMP: u8 = 4;
const S_MISS: u8 = 5;
const S_LKP: u8 = 6;
const S_LWT: u8 = 7;
const S_REQ: u8 = 8;
const S_PAY: u8 = 9;

/// `2^p` in 32.32 for the signed log2 `p` (8-bit two's complement):
/// `1 << (32 + p)` for `p` in -32..=-1, `1 << 32` for `p >= 0`, `1` below -32.
#[lower]
pub fn prec_pow(pr: U<8>) -> U<64> {
    let sh = pr.slice::<0, 5>();
    let x0 = U::<64>::from(1u32);
    let x1 = mux(sh.bit(0), x0 << 1u32, x0);
    let x2 = mux(sh.bit(1), x1 << 2u32, x1);
    let x3 = mux(sh.bit(2), x2 << 4u32, x2);
    let x4 = mux(sh.bit(3), x3 << 8u32, x3);
    let x5 = mux(sh.bit(4), x4 << 16u32, x4);
    let nonneg = !pr.bit(7);
    let tiny = pr.bit(7) & Bit::from(pr < U::<8>::from(0xE0u8));
    mux(
        nonneg,
        U::<64>::from(1u64 << 32),
        mux(tiny, U::<64>::from(1u32), x5),
    )
}

/// `clamp(p, 4, 17)`.
#[lower]
pub fn poll_clamp(p: U<8>) -> U<8> {
    let lo = Bit::from(p < U::<8>::from(POLL_MIN));
    let hi = Bit::from(p > U::<8>::from(POLL_MAX));
    mux(
        lo,
        U::<8>::from(POLL_MIN),
        mux(hi, U::<8>::from(POLL_MAX), p),
    )
}

/// `2^clamp(p, 4, 17)` seconds, as a 32-bit count.
#[lower]
pub fn poll_secs(p: U<8>) -> U<32> {
    let c = poll_clamp(p);
    let sh = c.slice::<0, 5>();
    let x0 = U::<32>::from(1u32);
    let x1 = mux(sh.bit(0), x0 << 1u32, x0);
    let x2 = mux(sh.bit(1), x1 << 2u32, x1);
    let x3 = mux(sh.bit(2), x2 << 4u32, x2);
    let x4 = mux(sh.bit(3), x3 << 8u32, x3);
    mux(sh.bit(4), x4 << 16u32, x4)
}

/// `a` is in `fe80::/10`.
#[lower]
pub fn is_ll6(a: U<128>) -> Bit {
    Bit::from(a.slice::<118, 10>() == U::<10>::from(0x3FAu32))
}

#[derive(Trace, Default)]
pub struct NtpClient32Of<const TAGGED: bool> {
    pub startup: Reg<U<4>>,
    pub st: Reg<U<4>>,
    /// Slot of the event in progress (reply or request path).
    pub cs: Reg<U<2>>,
    /// Scheduler pointer: the slot `SCAN` examines.
    pub sp: Reg<U<2>>,
    /// Alternates replies and scheduler actions in `SCAN`.
    pub pri: Reg<Bit>,
    /// SCAN alternates preparation and decision. The table/timer verdict
    /// reaches these registers before it can command metadata acceptance.
    pub scan_ready: Reg<Bit>,
    pub scan_action: Reg<U<5>>,
    // Reply.
    pub hit: Reg<Bit>,
    pub rxts: Reg<U<64>>,
    /// Per-peer T1 read while receiving the payload, before CHK arithmetic.
    pub rx_t1: Reg<U<64>>,
    /// Payload bytes taken, saturating at 48.
    pub pos: Reg<U<6>>,
    /// Bytes 0..15, byte 0 in bits 127..120 once complete.
    pub hdr: Reg<U<128>>,
    pub org: Reg<U<64>>,
    /// `org` == the nonce of slot `ix`, registered every cycle (task F3:
    /// the 64-bit compare ends at a register; in `CHK` it holds the
    /// comparison of the last `RX` cycle, whose operands are final).
    pub oke: Reg<Bit>,
    /// Monitor (check!/cover! only): an authentic, usable reply is being turned into a Sample.
    pub m_path: Reg<Bit>,
    pub t2: Reg<U<64>>,
    pub t3: Reg<U<64>>,
    // Arithmetic.
    pub ra: Reg<U<64>>,
    pub rb: Reg<U<64>>,
    pub rd1: Reg<U<64>>,
    pub rd2: Reg<U<64>>,
    pub plo: Reg<U<48>>,
    pub phi: Reg<U<48>>,
    // Request.
    pub mac: Reg<U<48>>,
    /// Payload bytes sent (0..=47).
    pub k: Reg<U<6>>,
    /// T1 bytes 41..47, shifted left after each.
    pub t1r: Reg<U<64>>,
    /// `(time >> 32) + latency` of the previous cycle.
    pub t1p: Reg<U<64>>,
    pub t1_epoch: Reg<Bit>,
    #[distributed]
    pub request_epoch: Mem<U<1>, 4, DefaultClock>,
    // Per-slot KoD state (security finding F9), slot i.
    /// RATE back-off exponent (0: none, else 5..=KOD_POLL_MAX).
    pub kx0: Reg<U<4>>,
    pub kx1: Reg<U<4>>,
    pub kx2: Reg<U<4>>,
    pub kx3: Reg<U<4>>,
    /// Regular poll interval of slot i as a tick mask: the ticks count `T`
    /// = `2^max(clamp(poll_log2), kx<i>) * 64` = 2^k with k in 10..=23 is
    /// kept as bits 7..23 of `-T` mod 2^32 (the bits at and above k), so
    /// that `since >= T` is `since[31:24] != 0 | (since[23:7] & pt) != 0`
    /// (no carry chain); registered every cycle (one cycle behind its
    /// inputs).
    pub pt0: Reg<U<17>>,
    pub pt1: Reg<U<17>>,
    pub pt2: Reg<U<17>>,
    pub pt3: Reg<U<17>>,
    /// The authentic reply checked in `CHK` was a RATE / a DENY or RSTR KoD
    /// (registered; its effect is applied in `MISS`, which follows).
    pub kr: Reg<Bit>,
    pub kd: Reg<Bit>,
    /// DENY / RSTR received: no more requests (`dead`).
    pub dd0: Reg<Bit>,
    pub dd1: Reg<Bit>,
    pub dd2: Reg<Bit>,
    pub dd3: Reg<Bit>,
    // Per-slot state.
    #[distributed]
    pub m_t1: Mem<U<64>, 4, DefaultClock>,
    /// Fraction (low 32 bits) of the Origin nonce sent: the Transmit
    /// Timestamp of the request is `{m_t1[63:32], m_org}` (F3).
    #[distributed]
    pub m_org: Mem<U<32>, 4, DefaultClock>,
    /// `{last[95:64] (tick), tsent[63:32] (second), rt[31:0] (tick)}`.
    #[distributed]
    pub m_tm: Mem<U<96>, 4, DefaultClock>,
    /// `{arm[10], tries[9:6], burst[5:3], sent[2], pend[1], out[0]}`.
    #[distributed]
    pub m_fl: Mem<U<11>, 4, DefaultClock>,
}

pub type NtpClient32 = NtpClient32Of<false>;

#[lower]
impl<const TAGGED: bool>
    Unit<
        (
            In<U<128>>,
            In<Bit>,
            In<Bit>,
            In<U<128>>,
            In<Bit>,
            In<Bit>,
            In<U<128>>,
            In<Bit>,
            In<Bit>,
            In<U<128>>,
            In<Bit>,
            In<Bit>,
            In<U<32>>,
            In<U<32>>,
            In<U<32>>,
            In<U<128>>,
            In<U<128>>,
            In<U<128>>,
            In<Bit>,
            In<U<48>>,
            In<U<8>>,
            In<U<8>>,
            In<U<64>>,
            In<U<64>>,
            In<U<96>>,
            In<U<64>>,
            Rx<Meta>,
            Rx<FrameWord32>,
            Rx<ArpEntry>,
            Rx<ArpEntry>,
        ),
        (
            Tx<U<32>>,
            Tx<U<32>>,
            Tx<U<128>>,
            Tx<U<128>>,
            Tx<UdpTxReq>,
            Tx<FrameWord32>,
            Tx<Udp6TxReq>,
            Tx<FrameWord32>,
            Tx<Sample>,
            Tx<U<2>>,
            Out<U<64>>,
        ),
    > for NtpClient32Of<TAGGED>
{
    async fn run(
        &mut self,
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
            local_ip4,
            netmask,
            gateway,
            gateway6,
            local_ll,
            local_gua,
            gua_valid,
            local_mac,
            poll_log2,
            precision,
            tx_latency4,
            tx_latency6,
            time,
            rnd,
            meta,
            rep,
            arp_rsp,
            nd_rsp,
        ): (
            In<U<128>>,
            In<Bit>,
            In<Bit>,
            In<U<128>>,
            In<Bit>,
            In<Bit>,
            In<U<128>>,
            In<Bit>,
            In<Bit>,
            In<U<128>>,
            In<Bit>,
            In<Bit>,
            In<U<32>>,
            In<U<32>>,
            In<U<32>>,
            In<U<128>>,
            In<U<128>>,
            In<U<128>>,
            In<Bit>,
            In<U<48>>,
            In<U<8>>,
            In<U<8>>,
            In<U<64>>,
            In<U<64>>,
            In<U<96>>,
            In<U<64>>,
            Rx<Meta>,
            Rx<FrameWord32>,
            Rx<ArpEntry>,
            Rx<ArpEntry>,
        ),
        (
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
            rx_stamp,
        ): (
            Tx<U<32>>,
            Tx<U<32>>,
            Tx<U<128>>,
            Tx<U<128>>,
            Tx<UdpTxReq>,
            Tx<FrameWord32>,
            Tx<Udp6TxReq>,
            Tx<FrameWord32>,
            Tx<Sample>,
            Tx<U<2>>,
            Out<U<64>>,
        ),
    ) {
        loop {
            DefaultClock::rising().await;
            let active = Bit::from_bool(super::CLOCK_PERIOD_PS != 20000)
                | Bit::from(self.startup.get() == 15u8);
            self.startup.set(mux(
                self.startup.get() == 15u8,
                self.startup.get(),
                self.startup.get() + 1u8,
            ));
            let _ = local_mac.get();
            rx_stamp.set(self.rxts.get());
            let st = self.st.get();
            let cs = self.cs.get();
            let pos = self.pos.get();
            let hdr = self.hdr.get();
            let k = self.k.get();
            let now = time.get();
            let epoch = Bit::from(TAGGED) & now.bit(0);
            let now_s = now.slice::<64, 32>();
            let now_t = now.slice::<58, 32>();
            let is_scan = Bit::from(st == S_SCAN);
            let is_rx = Bit::from(st == S_RX);
            let is_chk = Bit::from(st == S_CHK);
            let is_c2 = Bit::from(st == S_C2);
            let is_smp = Bit::from(st == S_SMP);
            let is_miss = Bit::from(st == S_MISS);
            let is_lkp = Bit::from(st == S_LKP);
            let is_lwt = Bit::from(st == S_LWT);
            let is_req = Bit::from(st == S_REQ);
            let is_pay = Bit::from(st == S_PAY);

            // ------------------------------------------- slot cs wires
            let a0 = up0_addr.get();
            let a1 = up1_addr.get();
            let a2 = up2_addr.get();
            let a3 = up3_addr.get();
            let v0 = up0_v6.get();
            let v1 = up1_v6.get();
            let v2 = up2_v6.get();
            let v3 = up3_v6.get();
            let e0 = up0_en.get() & active;
            let e1 = up1_en.get() & active;
            let e2 = up2_en.get() & active;
            let e3 = up3_en.get() & active;
            // Slot whose wires and state are read / written this cycle.
            let ix = mux(is_scan, self.sp.get(), cs);
            let c0 = ix.bit(0);
            let c1 = ix.bit(1);
            let s_addr = mux(c1, mux(c0, a3, a2), mux(c0, a1, a0));
            let s_v6 = mux(c1, mux(c0, v3, v2), mux(c0, v1, v0));
            let s_en = mux(c1, mux(c0, e3, e2), mux(c0, e1, e0));
            // Per-slot KoD state of slot ix.
            let kx_s = mux(
                c1,
                mux(c0, self.kx3.get(), self.kx2.get()),
                mux(c0, self.kx1.get(), self.kx0.get()),
            );
            let dd_s = mux(
                c1,
                mux(c0, self.dd3.get(), self.dd2.get()),
                mux(c0, self.dd1.get(), self.dd0.get()),
            );
            let ix0 = Bit::from(ix == 0);
            let ix1 = Bit::from(ix == 1);
            let ix2 = Bit::from(ix == 2);
            let ix3 = Bit::from(ix == 3);

            let fl = self.m_fl.read(ix);
            let tm = self.m_tm.read(ix);
            let t1s = self.m_t1.read(ix);
            let request_epoch = self.request_epoch.read(ix).bit(0);
            let orgs = self.m_org.read(ix);
            let f_out = fl.bit(0);
            let f_pend = fl.bit(1);
            let f_sent = fl.bit(2);
            let f_burst = fl.slice::<3, 3>();
            let f_tries = fl.slice::<6, 4>();
            let m_last = tm.slice::<64, 32>();
            let f_arm = fl.bit(10);
            let m_tsent = tm.slice::<32, 32>();
            let m_rt = tm.slice::<0, 32>();

            // ------------------------------------------- next hop
            let ip4 = s_addr.slice::<0, 32>();
            let msk = netmask.get();
            let on4 = Bit::from((ip4 & msk) == (local_ip4.get() & msk));
            let nh4 = mux(on4, ip4, gateway.get());
            let gua = local_gua.get();
            let gv = gua_valid.get();
            let ll = is_ll6(s_addr);
            let same64 = Bit::from(s_addr.slice::<64, 64>() == gua.slice::<64, 64>());
            let on6 = ll | (gv & same64);
            let nh6 = mux(on6, s_addr, gateway6.get());
            let src6 = mux(ll | !gv, local_ll.get(), gua);

            // ------------------------------------------- scheduler (SCAN)
            let dl_due = Bit::from((now_s - m_tsent) >= U::<32>::from(DEADLINE_S));
            let in_burst = Bit::from(f_burst < U::<3>::from(IBURST_COUNT));
            // Interval in ticks: 2 s in the iburst, else the slot's registered
            // regular interval `pt` (2^max(clamp(poll_log2), kx) s, the RATE
            // back-off of F9; a 4:1 register multiplexer in parallel with the
            // RAM read and `since`).
            let pt_s = mux(
                c1,
                mux(c0, self.pt3.get(), self.pt2.get()),
                mux(c0, self.pt1.get(), self.pt0.get()),
            );
            // Iburst: 2 s = 2^7 ticks, every bit from 7 up.
            let ival_m = mux(in_burst, U::<17>::from(0x1_FFFFu32), pt_s);
            let pcl = poll_clamp(poll_log2.get());
            let kxw = kx_s.zext::<8>();
            let ecur = mux(kxw > pcl, kxw, pcl);
            // `pt` of slot i from its own `kx`.
            let pe0 = mux(
                self.kx0.get().zext::<8>() > pcl,
                self.kx0.get().zext::<8>(),
                pcl,
            );
            let pe1 = mux(
                self.kx1.get().zext::<8>() > pcl,
                self.kx1.get().zext::<8>(),
                pcl,
            );
            let pe2 = mux(
                self.kx2.get().zext::<8>() > pcl,
                self.kx2.get().zext::<8>(),
                pcl,
            );
            let pe3 = mux(
                self.kx3.get().zext::<8>() > pcl,
                self.kx3.get().zext::<8>(),
                pcl,
            );
            // Ticks since `last` (the arming or the previous poll start).
            let since = now_t - m_last;
            // First poll: `ix * 16` ticks (ix * 2^-2 s) after the arming.
            let stagger = ix.zext::<32>() << 4u32;
            let due = mux(
                Bit::from(f_burst == U::<3>::from(0u8)),
                f_arm & Bit::from(since >= stagger),
                Bit::from(since.slice::<24, 8>() != U::<8>::from(0u8))
                    | Bit::from((since.slice::<7, 17>() & ival_m) != U::<17>::from(0u8)),
            );
            let rt_ok = Bit::from(f_tries == U::<4>::from(0u8))
                | Bit::from((now_t - m_rt) >= U::<32>::from(RETRY_TICKS));
            let sc_dis_n = !s_en & Bit::from(fl != U::<11>::from(0u8));
            let sc_arm_n =
                s_en & !f_out & !f_pend & Bit::from(f_burst == U::<3>::from(0u8)) & !f_arm;
            let sc_dl_n = s_en & f_out & dl_due;
            let sc_fire_n = s_en & !f_out & !f_pend & due;
            let sc_lkp_n = s_en & !f_out & f_pend & rt_ok;
            let action_n = sc_dis_n.zext::<5>()
                | (sc_arm_n.zext::<5>() << 1u32)
                | (sc_dl_n.zext::<5>() << 2u32)
                | (sc_fire_n.zext::<5>() << 3u32)
                | (sc_lkp_n.zext::<5>() << 4u32);
            let action = self.scan_action.get();
            let sc_dis = action.bit(0);
            let sc_arm = action.bit(1);
            let sc_dl = action.bit(2);
            let sc_fire = action.bit(3);
            let sc_lkp = action.bit(4);
            let sc_act = sc_dis | sc_dl | sc_arm | sc_fire | sc_lkp;
            let scan_decide = is_scan & self.scan_ready.get();

            let have_m = Bit::from(meta.peek().is_some());
            let take_m = scan_decide & have_m & (!sc_act | self.pri.get());
            let _ = meta.recv_if(take_m);
            let mh = meta.head();
            let do_sc = scan_decide & !take_m;

            // Slot match of the Meta (lowest index).
            let fam = mh.family;
            let src = mh.src;
            let p_ok = Bit::from(mh.sport == U::<16>::from(NTP_PORT));
            let mt0 = e0
                & Bit::from(v0 == fam)
                & mux(
                    v0,
                    Bit::from(a0 == src),
                    Bit::from(a0.slice::<0, 32>() == src.slice::<0, 32>()),
                );
            let mt1 = e1
                & Bit::from(v1 == fam)
                & mux(
                    v1,
                    Bit::from(a1 == src),
                    Bit::from(a1.slice::<0, 32>() == src.slice::<0, 32>()),
                );
            let mt2 = e2
                & Bit::from(v2 == fam)
                & mux(
                    v2,
                    Bit::from(a2 == src),
                    Bit::from(a2.slice::<0, 32>() == src.slice::<0, 32>()),
                );
            let mt3 = e3
                & Bit::from(v3 == fam)
                & mux(
                    v3,
                    Bit::from(a3 == src),
                    Bit::from(a3.slice::<0, 32>() == src.slice::<0, 32>()),
                );
            let m_hit = p_ok & (mt0 | mt1 | mt2 | mt3);
            let m_idx = mux(
                mt0,
                U::<2>::from(0u8),
                mux(
                    mt1,
                    U::<2>::from(1u8),
                    mux(mt2, U::<2>::from(2u8), U::<2>::from(3u8)),
                ),
            );

            // ------------------------------------------- RX
            let have_b = Bit::from(rep.peek().is_some());
            let take_b = is_rx & have_b;
            let _ = rep.recv_if(take_b);
            let b = rep.head();
            let data = b.data;
            let rx_done = take_b & b.last;
            let count = word_bytes(b.keep).zext::<6>();
            let rx_ok = !b.err & Bit::from(pos + count >= 48u8) & self.hit.get();
            let d64 = data.zext::<64>();

            // ------------------------------------------- CHK
            let r_b0 = hdr.slice::<120, 8>();
            let r_mode = r_b0.slice::<0, 3>();
            let r_vn = r_b0.slice::<3, 3>();
            let r_li = r_b0.slice::<6, 2>();
            let r_st = hdr.slice::<112, 8>();
            let r_prec = hdr.slice::<96, 8>();
            // Origin must be the nonce sent: T1's seconds, `m_org` fraction (F3).
            let reply_t1 = self.rx_t1.get();
            let r_org = self.org.get();
            let org_eq = Bit::from(r_org.slice::<32, 32>() == reply_t1.slice::<32, 32>())
                & Bit::from(r_org.slice::<0, 32>() == orgs);
            let auth = f_out
                & Bit::from(request_epoch == epoch)
                & Bit::from(r_mode == 4)
                & (Bit::from(r_vn == 3) | Bit::from(r_vn == 4))
                & self.oke.get();
            let unusable = Bit::from(r_st == U::<8>::from(0u8))
                | Bit::from(r_st >= U::<8>::from(16u8))
                | Bit::from(r_li == 3);
            // Kiss-o'-Death (F9): RATE backs off, DENY / RSTR kill the slot.
            let r_rid = hdr.slice::<0, 32>();
            let kod = Bit::from(r_st == U::<8>::from(0u8));
            let k_rate = kod & Bit::from(r_rid == U::<32>::from(KOD_RATE));
            let k_deny = kod
                & (Bit::from(r_rid == U::<32>::from(KOD_DENY))
                    | Bit::from(r_rid == U::<32>::from(KOD_RSTR)));
            // Applied in MISS (registered in CHK: off the Origin compare path).
            let w_rate = is_miss & self.kr.get();
            let w_deny = is_miss & self.kd.get();
            let w_kod = w_rate | w_deny;
            let bo = w_rate & Bit::from(ecur < U::<8>::from(KOD_POLL_MAX));
            let enew = (ecur + U::<8>::from(1u8)).slice::<0, 4>();
            let rxts = self.rxts.get();
            let t2 = self.t2.get();
            let t3 = self.t3.get();
            let c_a = t2 - reply_t1;
            let c_b = t3 - rxts;
            let c_d1 = rxts - reply_t1;
            let c_d2 = t3 - t2;

            // ------------------------------------------- C2
            let ra = self.ra.get();
            let rb = self.rb.get();
            let rd1 = self.rd1.get();
            let rd2 = self.rd2.get();
            let sum = ra.sext::<66>() + rb.sext::<66>();
            let off = sum.slice::<1, 64>();
            let dd = rd1.sext::<66>() - rd2.sext::<66>();
            let dly = mux(dd.bit(65), U::<64>::from(0u8), dd.slice::<0, 64>());
            let iv = mux(rd1.bit(63), U::<64>::from(0u8), rd1);
            let p_lo = iv.slice::<0, 32>().zext::<48>() * U::<48>::from(PHI_Q32);
            let p_hi = iv.slice::<32, 32>().zext::<48>() * U::<48>::from(PHI_Q32);

            // ------------------------------------------- SMP
            // (prod + 2^32 - 1) >> 32 from the two partial products (exact:
            // the high one has 32 zero low bits once shifted).
            let lo_up = ((self.plo.get().zext::<49>() + U::<49>::from(0xFFFF_FFFFu32)) >> 32u32)
                .zext::<64>();
            let phi = self.phi.get().zext::<64>() + lo_up;
            let disp = (prec_pow(r_prec) + prec_pow(precision.get())) + phi;
            let send_s = is_smp & samples.ready();
            if send_s.to_bool() {
                samples.send(Sample {
                    epoch: request_epoch,
                    peer: cs,
                    offset: ra,
                    delay: rb,
                    disp,
                    t4: rxts,
                    stratum: r_st,
                    leap: r_li,
                    ref_id: hdr.slice::<0, 32>(),
                    root_delay: hdr.slice::<64, 32>(),
                    root_disp: hdr.slice::<32, 32>(),
                });
            }

            // ------------------------------------------- MISS
            let send_x = is_miss & miss.ready();
            if send_x.to_bool() {
                miss.send(cs);
            }

            // ------------------------------------------- LKP / LWT
            let send_l4 = is_lkp & !dd_s & !s_v6 & arp_lookup.ready();
            let send_l6 = is_lkp & !dd_s & s_v6 & nd_lookup.ready();
            if send_l4.to_bool() {
                arp_lookup.send(nh4);
            }
            if send_l6.to_bool() {
                nd_lookup.send(nh6);
            }
            let have_r4 = Bit::from(arp_rsp.peek().is_some());
            let have_r6 = Bit::from(nd_rsp.peek().is_some());
            let take_r4 = is_lwt & !s_v6 & have_r4;
            let take_r6 = is_lwt & s_v6 & have_r6;
            let _ = arp_rsp.recv_if(take_r4);
            let _ = nd_rsp.recv_if(take_r6);
            let r4 = arp_rsp.head();
            let r6 = nd_rsp.head();
            let got = take_r4 | take_r6;
            let found = mux(s_v6, r6.found, r4.found);
            let rmac = mux(s_v6, r6.mac, r4.mac);
            let fail = got & !found;
            let tries_n = f_tries + U::<4>::from(1u8);
            let give_up = Bit::from(tries_n >= U::<4>::from(RES_TRIES));
            let send_v4 = fail & !s_v6 & arp_resolve.ready();
            let send_v6 = fail & s_v6 & nd_resolve.ready();
            if send_v4.to_bool() {
                arp_resolve.send(nh4);
            }
            if send_v6.to_bool() {
                nd_resolve.send(nh6);
            }

            // ------------------------------------------- REQ / PAY
            let mac = self.mac.get();
            let send_q4 = is_req & !s_v6 & req4.ready();
            let send_q6 = is_req & s_v6 & req6.ready();
            if send_q4.to_bool() {
                req4.send(UdpTxReq {
                    dst_mac: mac,
                    dst_ip: ip4,
                    sport: U::<16>::from(NTP_PORT),
                    dport: U::<16>::from(NTP_PORT),
                    len: U::<16>::from(REQ_LEN),
                });
            }
            if send_q6.to_bool() {
                req6.send(Udp6TxReq {
                    dst_mac: mac,
                    dst_ip: s_addr,
                    src_ip: src6,
                    sport: U::<16>::from(NTP_PORT),
                    dport: U::<16>::from(NTP_PORT),
                    len: U::<16>::from(REQ_LEN),
                });
            }
            let t1p = self.t1p.get();
            let t1r = self.t1r.get();
            // The Transmit Timestamp sent (Origin nonce, F3): T1's seconds,
            // T1's fraction XOR 32 random bits sampled in cycle S.
            let nonce_lo = t1p.slice::<0, 32>() ^ rnd.get().slice::<0, 32>();
            let nonce = t1p.slice::<32, 32>().concat::<32, 64>(nonce_lo);
            let at40 = Bit::from(k == 40);
            let ts_b = mux(at40, t1p.slice::<32, 32>(), t1r.slice::<32, 32>());
            let first_word = (U::<32>::from(REQ_B0) << 24u32)
                | (poll_log2.get().zext::<32>() << 8u32)
                | precision.get().zext::<32>();
            let pb = mux(
                Bit::from(k >= 40u8),
                ts_b,
                mux(Bit::from(k == 0u8), first_word, U::<32>::from(0u8)),
            );
            let p_last = Bit::from(k == 44u8);
            let send_p4 = is_pay & !s_v6 & pay4.ready();
            let send_p6 = is_pay & s_v6 & pay6.ready();
            let fb = FrameWord32 {
                data: pb,
                keep: U::<4>::from(15u8),
                last: p_last,
                err: Bit::Zero,
            };
            if send_p4.to_bool() {
                pay4.send(fb);
            }
            if send_p6.to_bool() {
                pay6.send(fb);
            }
            let send_p = send_p4 | send_p6;

            // ------------------------------------------- per-slot writes
            let burst_n = mux(in_burst, f_burst + U::<3>::from(1u8), f_burst);
            // fire: pend 1, tries 0, burst + 1, arm 0
            let fl_fire = (burst_n.zext::<11>() << 3u32)
                | (fl & U::<11>::from(0b00000000101u16))
                | U::<11>::from(0b10u8);
            // dead slot in LKP: the poll is abandoned at once (pend 0) and
            // counted as a miss, no lookup (off the SCAN path)
            let w_dead = is_lkp & dd_s;
            let fl_dead = fl & U::<11>::from(0b11111111101u16);
            // deadline / authentic reply: out 0
            let fl_noout = fl & U::<11>::from(0b11111111110u16);
            // authentic RATE / DENY / RSTR: out 0 and the iburst ends (burst 4)
            let fl_kod = (fl_noout & U::<11>::from(0b11111000111u16)) | U::<11>::from(0b100000u8);
            // lookup failed: tries + 1, or abandon (pend 0, tries 0)
            let fl_fail = mux(
                give_up,
                fl & U::<11>::from(0b00000111101u16),
                (fl & U::<11>::from(0b00000111111u16)) | (tries_n.zext::<11>() << 6u32),
            );
            // request sent: out 1, pend 0, sent 1, tries 0
            let fl_sent = (fl & U::<11>::from(0b00000111000u16)) | U::<11>::from(0b101u8);
            let w_dis = do_sc & sc_dis;
            let w_arm = do_sc & sc_arm;
            let w_dl = do_sc & !sc_dis & sc_dl;
            let w_fire = do_sc & !sc_dis & !sc_dl & !sc_arm & sc_fire;
            let w_auth = is_chk & auth;
            let w_sent = send_p & p_last;
            let fl_we = w_dis | w_dl | w_arm | w_fire | w_auth | w_kod | w_dead | fail | w_sent;
            let fl_wd = mux(
                w_dis,
                U::<11>::from(0u8),
                mux(
                    w_fire,
                    fl_fire,
                    mux(
                        w_arm,
                        fl | U::<11>::from(0b10000000000u16),
                        mux(
                            fail,
                            fl_fail,
                            mux(
                                w_sent,
                                fl_sent,
                                mux(w_kod, fl_kod, mux(w_dead, fl_dead, fl_noout)),
                            ),
                        ),
                    ),
                ),
            );
            let w_t40 = send_p & at40;
            let tm_we = w_arm | w_fire | fail | w_t40;
            let tm_fire = (now_t.zext::<96>() << 64u32) | tm.slice::<0, 64>().zext::<96>();
            let tm_fail = (tm.slice::<32, 64>().zext::<96>() << 32u32) | now_t.zext::<96>();
            let tm_t40 =
                (m_last.zext::<96>() << 64u32) | (now_s.zext::<96>() << 32u32) | m_rt.zext::<96>();
            let tm_wd = mux(w_arm | w_fire, tm_fire, mux(fail, tm_fail, tm_t40));

            // ------------------------------------------- next state
            let sc_next = mux(
                sc_dis | sc_fire,
                U::<4>::from(S_SCAN),
                mux(
                    sc_dl,
                    U::<4>::from(S_MISS),
                    mux(sc_lkp, U::<4>::from(S_LKP), U::<4>::from(S_SCAN)),
                ),
            );
            let lwt_next = mux(
                found,
                U::<4>::from(S_REQ),
                mux(give_up & f_sent, U::<4>::from(S_MISS), U::<4>::from(S_SCAN)),
            );

            // ---- formal properties (orchestrator; docs/formal.md, row "Client NTP") ----
            let to_c2 = is_chk & auth & !unusable;
            let is_lkp_c = Bit::from(st == S_LKP);
            let is_lwt_c = Bit::from(st == S_LWT);
            let is_req_c = Bit::from(st == S_REQ);
            let is_pay_c = Bit::from(st == S_PAY);
            let m_path = self.m_path.get();
            // Anti-spoofing (F3): a reply is used only if it is mode 4, version 3 or 4, answers the
            // outstanding request (Origin = the nonce sent, recomputed in CHK: the registered
            // comparison `oke` is still valid) and is not a KoD, an alarm or stratum 16+.
            check!(!to_c2 | (f_out & Bit::from(r_mode == 4u8) & (Bit::from(r_vn == 3u8) | Bit::from(r_vn == 4u8)) & org_eq), "a reply is used only if it is mode 4, version 3 or 4, and its Origin is the nonce sent for the outstanding request (F3)");
            check!(
                !to_c2
                    | (Bit::from(r_st >= 1u8) & Bit::from(r_st <= 15u8) & !Bit::from(r_li == 3u8)),
                "a reply is used only with stratum 1..15 and no alarm"
            );
            check!(
                !(is_chk & !f_out & auth),
                "no reply is authentic without an outstanding request (a second reply is dropped)"
            );
            check!(
                !(is_c2 | is_smp) | m_path,
                "a Sample is only built from an authentic reply"
            );
            check!(
                !send_s | (is_smp & m_path),
                "a Sample is sent only in SMP, for an authentic reply"
            );
            check!(
                !(send_s & send_x),
                "a Sample and a miss never share a cycle"
            );
            // Kiss-o'-Death (F9): applied only for an authentic KoD with the matching code.
            check!(
                !(is_miss & self.kr.get())
                    | (Bit::from(r_st == 0u8) & Bit::from(r_rid == KOD_RATE)),
                "RATE back-off only for a stratum 0 reply carrying RATE"
            );
            check!(
                !(is_miss & self.kd.get())
                    | (Bit::from(r_st == 0u8)
                        & (Bit::from(r_rid == KOD_DENY) | Bit::from(r_rid == KOD_RSTR))),
                "a slot dies only for a stratum 0 reply carrying DENY or RSTR"
            );
            check!(
                !(is_lkp_c | is_lwt_c | is_req_c | is_pay_c | is_c2 | is_smp)
                    | (!self.kr.get() & !self.kd.get()),
                "no KoD pending outside the reply and MISS states"
            );
            check!(
                !(self.kr.get() & self.kd.get()),
                "a reply is at most one kind of KoD"
            );
            cover!(to_c2, "a reply is accepted");
            cover!(is_chk & !auth, "a reply is dropped as not authentic");
            cover!(send_s, "a Sample is sent");
            cover!(
                is_chk & auth & unusable,
                "an authentic but unusable reply is counted as a miss"
            );
            cover!(is_miss & self.kr.get(), "a RATE KoD is applied");

            with!(self <= {
                oke: org_eq,
                to_c2 ? m_path: Bit::One,
                send_s | send_x | take_m ? m_path: Bit::Zero,
                pt0: (U::<32>::from(0u8) - (poll_secs(pe0) << 6u32)).slice::<7, 17>(),
                pt1: (U::<32>::from(0u8) - (poll_secs(pe1) << 6u32)).slice::<7, 17>(),
                pt2: (U::<32>::from(0u8) - (poll_secs(pe2) << 6u32)).slice::<7, 17>(),
                pt3: (U::<32>::from(0u8) - (poll_secs(pe3) << 6u32)).slice::<7, 17>(),
                t1p: now.slice::<32, 64>() + mux(s_v6, tx_latency6.get(), tx_latency4.get()),
                t1_epoch: epoch,
                scan_action: action_n,
                scan_ready: is_scan & !self.scan_ready.get(),
                scan_decide ? pri: !self.pri.get(),
                take_m ? {
                    st: U::<4>::from(S_RX),
                    cs: m_idx,
                    hit: m_hit,
                    rxts: mh.rx_ts,
                    pos: U::<6>::from(0u8),
                },
                do_sc ? {
                    st: sc_next,
                    cs: ix,
                    kr: Bit::Zero,
                    kd: Bit::Zero,
                },
                scan_decide & !sc_act ? sp: ix + U::<2>::from(1u8),
                take_b & Bit::from(pos < 48) ? pos: mux(Bit::from(pos+count>48u8),U::<6>::from(48u8),pos+count),
                take_b & Bit::from(pos == 0) ? rx_t1: t1s,
                take_b & Bit::from(pos < 16) ? hdr: (hdr << 32u32) | data.zext::<128>(),
                take_b & Bit::from(pos >= 24) & Bit::from(pos < 32) ? org: (self.org.get() << 32u32) | d64,
                take_b & Bit::from(pos >= 32) & Bit::from(pos < 40) ? t2: (t2 << 32u32) | d64,
                take_b & Bit::from(pos >= 40) & Bit::from(pos < 48) ? t3: (t3 << 32u32) | d64,
                rx_done ? st: mux(rx_ok, U::<4>::from(S_CHK), U::<4>::from(S_SCAN)),
                is_chk ? {
                    kr: auth & k_rate,
                    kd: auth & k_deny,
                    st: mux(auth, mux(unusable, U::<4>::from(S_MISS), U::<4>::from(S_C2)), U::<4>::from(S_SCAN)),
                    ra: c_a,
                    rb: c_b,
                    rd1: c_d1,
                    rd2: c_d2,
                },
                is_c2 ? {
                    st: U::<4>::from(S_SMP),
                    ra: off,
                    rb: dly,
                    plo: p_lo,
                    phi: p_hi,
                },
                send_s | send_x ? st: U::<4>::from(S_SCAN),
                send_l4 | send_l6 ? st: U::<4>::from(S_LWT),
                w_dead ? st: U::<4>::from(S_MISS),
                got ? {
                    st: lwt_next,
                    mac: rmac,
                },
                send_q4 | send_q6 ? {
                    st: U::<4>::from(S_PAY),
                    k: U::<6>::from(0u8),
                },
                send_p ? k: k + U::<6>::from(4u8),
                w_t40 ? t1r: nonce << 32u32,
                send_p & Bit::from(k > 40) ? t1r: t1r << 32u32,
                w_sent ? st: U::<4>::from(S_SCAN),
                fl_we ? m_fl.at(ix): fl_wd,
                tm_we ? m_tm.at(ix): tm_wd,
                w_t40 ? m_t1.at(ix): t1p,
                w_t40 ? request_epoch.at(ix): self.t1_epoch.get().zext::<1>(),
                w_t40 ? m_org.at(ix): nonce_lo,
                // Per-slot KoD state: cleared when the slot is disabled.
                w_dis & ix0 ? { kx0: U::<4>::from(0u8), dd0: Bit::Zero },
                w_dis & ix1 ? { kx1: U::<4>::from(0u8), dd1: Bit::Zero },
                w_dis & ix2 ? { kx2: U::<4>::from(0u8), dd2: Bit::Zero },
                w_dis & ix3 ? { kx3: U::<4>::from(0u8), dd3: Bit::Zero },
                bo & ix0 ? kx0: enew,
                bo & ix1 ? kx1: enew,
                bo & ix2 ? kx2: enew,
                bo & ix3 ? kx3: enew,
                w_deny & ix0 ? dd0: Bit::One,
                w_deny & ix1 ? dd1: Bit::One,
                w_deny & ix2 ? dd2: Bit::One,
                w_deny & ix3 ? dd3: Bit::One,
            });
        }
    }
}
