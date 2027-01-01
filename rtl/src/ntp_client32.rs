// SPDX-License-Identifier: Apache-2.0
//! Word-wide version; packet grants and control policy are unchanged.
use super::arp::ArpEntry;
use super::icmpv6::NdEntry;
use super::comp::{mux, Clock, DefaultClock, In, Mem, Out, Reg, Rx, Tx, Unit};
use super::ntp_types::{reply_expired, unsigned_extension_word, valid_server_times, wire_timestamp, PollMiss, Sample, PEERS, PHI_Q32};
use super::stream::Meta;
use super::stream32::{word_bytes, FrameWord32};
use super::udp4_tx::UdpTxReq;
use super::udp6_tx::Udp6TxReq;
use crate::config::{Board, ConfigSet};
use crate::ntp_cmac::{round_column, schedule, subkey, word};
use std::marker::PhantomData;
use txhdl::types::{Bit, U};
use txhdl::{check, cover, lower, with, Trace};

#[lower]
fn peer_key(slot: U<2>, k0: U<128>, k1: U<128>, k2: U<128>, k3: U<128>) -> U<128> {
    mux(slot.bit(1), mux(slot.bit(0), k3, k2), mux(slot.bit(0), k1, k0))
}

/// One rotation per server. Choose the first live slot above the last
/// one served, wrapping to the lowest member if needed.
#[lower]
fn rate_turn(group: U<4>, prior: U<4>, slot: U<4>) -> Bit {
    let last = group & prior;
    let above = group & !(last | (last - 1u8));
    let choices = mux(Bit::from(above != 0u8), above, group);
    Bit::from((choices & slot) != 0u8) & Bit::from((choices & (slot - 1u8)) == 0u8)
}

/// UDP port of NTP (our source port and the server's).
pub const NTP_PORT: u16 = 123;
/// Request length, bytes.
pub const REQ_LEN: u16 = 48;
/// Fixed NTP header, a 32-bit Key ID and a 128-bit AES-CMAC.
pub const CMAC_LEN: u8 = 68;
/// Requests of the initial burst, and their spacing in seconds.
pub const IBURST_COUNT: u8 = 4;
pub const IBURST_GAP_S: u32 = 2;
/// A request expires when `now_s - tsent >= DEADLINE_S` (1 to 2 s after T1).
pub const DEADLINE_S: u32 = 2;
/// Clamp of `poll_log2`.
pub const POLL_MIN: u8 = 4;
pub const POLL_MAX: u8 = 17;
/// IPv4 lookup limit. IPv6 parks after this burst until ND makes progress.
pub const RES_TRIES: u8 = 8;
/// Ticks (2^-6 s) between two lookups of one poll.
pub const RETRY_TICKS: u32 = 2;
// The first decrement may follow immediately. Keep at least 7 full
// periods of 2^23 NET clocks at 50 MHz, or 14 at 100 MHz (1.174 s).
const RES_STEPS: u8 = if super::CLOCK_PERIOD_PS == 20000 { 8 } else { 15 };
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
const S_SIGN: u8 = 10;
const S_VERIFY: u8 = 11;
const S_VERIFY_DONE: u8 = 12;

// 120 AES column cycles and five extra words in each store-and-forward
// stage (UDP and the physical TX frame store).
const CMAC_TX_CYCLES: u64 = 120 + 5 + 5;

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

// Route each configured upstream once. Distinct upstreams and even a
// directly addressed router can refer to the same link-layer neighbour.
#[lower]
fn next_hop(addr: U<128>, v6: Bit, net: U<32>, mask: U<32>, gw: U<32>,
            prefix: U<64>, gv: Bit, gw6: U<128>) -> U<128> {
    let ip = addr.slice::<0, 32>();
    let local4 = Bit::from((ip & mask) == net);
    let local6 = is_ll6(addr) | (gv & Bit::from(addr.slice::<64, 64>() == prefix));
    mux(v6, mux(local6, addr, gw6), mux(local4, ip, gw).zext::<128>())
}

#[lower]
fn resolution_delay(left: U<4>, tick: Bit, load: Bit) -> U<4> {
    mux(load, U::<4>::from(RES_STEPS), mux(tick & Bit::from(left != 0u8), left - 1u8, left))
}

#[derive(Trace)]
pub struct NtpClient32Of<const TAGGED: bool, C: ConfigSet = Board> {
    profile: PhantomData<C>,
    /// Monotonic resolution guard. NTP steps and cold retries cannot reset it.
    pub res_div: Reg<U<23>>,
    pub res0: Reg<U<4>>,
    pub res1: Reg<U<4>>,
    pub res2: Reg<U<4>>,
    pub res3: Reg<U<4>>,
    /// One ICMPv6 resolution at a time. Masks refer to the four static
    /// upstream slots. Waiting polls share a transaction by next hop.
    pub nd_active: Reg<U<4>>,
    /// Group that owns the NS awaiting its SFD. An early NA can free
    /// nd_active for a different group while this NS is still queued.
    pub nd_held: Reg<U<4>>,
    pub nd_waiters: Reg<U<4>>,
    /// The current intention already received a fresh ND answer. A host
    /// that still cannot forward ends this poll rather than resolving forever.
    pub nd_checked: Reg<U<4>>,
    pub nd_prior: Reg<U<4>>,
    pub nd_stale: Reg<Bit>,
    pub nd_settle: Reg<U<2>>,
    /// Local ICMPv6 Destination Unreachable (type 1, code 3), one pulse
    /// per pending slot. Retain the verdict until SCAN retires that poll.
    pub nd_unreachable: Reg<U<4>>,
    pub nd_failed: Reg<U<4>>,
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
    pub scan_action: Reg<U<6>>,
    /// First acquisition step already handled for each slot. Later clock
    /// corrections must not repeatedly trigger short polling intervals.
    pub rebased: Reg<U<4>>,
    /// Retire the timers and any interleaved history in every association,
    /// even if the scanner was busy throughout several clock adjustments.
    pub last_epoch: Reg<U<16>>,
    /// Capture on entry to S_MISS, including paths without a request.
    pub miss_epoch: Reg<U<16>>,
    pub rebase_pending: Reg<U<4>>,
    // Reply.
    pub hit: Reg<Bit>,
    pub rxts: Reg<U<64>>,
    pub rx_epoch: Reg<U<16>>,
    /// Per-peer T1 read while receiving the payload, before CHK arithmetic.
    pub rx_t1: Reg<U<64>>,
    pub rx_confirmed: Reg<Bit>,
    pub sample_t4: Reg<U<64>>,
    pub xleave_origin: Reg<U<64>>,
    pub xleave_receive: Reg<U<64>>,
    pub xleave_token: Mem<U<64>, 4, DefaultClock>,
    /// Confirmed T1, remote T2 and local T4 of the last accepted exchange.
    pub xleave_t1: Mem<U<64>, 4, DefaultClock>,
    pub xleave_t2: Mem<U<64>, 4, DefaultClock>,
    pub xleave_t4: Mem<U<64>, 4, DefaultClock>,
    pub xleave_attempts: Mem<U<2>, 4, DefaultClock>,
    pub stamp_wait: Reg<U<5>>,
    /// Bit i is set from emitting the nonce until TX confirmation or expiry.
    pub awaiting_tx: Reg<U<4>>,
    /// Each bit ages only through uninterrupted pending status. Two
    /// observations guarantee a full TX service period even if a nonce
    /// was sent immediately before the first observation.
    pub tx_sampled: Reg<U<4>>,
    pub tx_mature: Reg<U<4>>,
    /// The last poll of this slot has a confirmed SFD in m_t1. Keep it
    /// through both replies and timeouts, until the next poll starts.
    pub tx_anchor: Reg<U<4>>,
    /// Payload bytes taken, saturating at the configured length.
    pub pos: Reg<U<7>>,
    pub ext_left: Reg<U<14>>,
    pub ext_short: Reg<Bit>,
    pub ext_bad: Reg<Bit>,
    pub m_port: Mem<U<16>, 4, DefaultClock>,
    /// Bytes 0..15, byte 0 in bits 127..120 once complete.
    pub hdr: Reg<U<128>>,
    pub reference_time: Reg<U<64>>,
    /// Origin arrives high word first. Keep the two matching paths
    /// independent so a hybrid of a nonce and an xleave token cannot pass.
    pub nonce_hi: Reg<Bit>,
    pub token_hi: Reg<Bit>,
    pub oke: Reg<Bit>,
    pub token_ok: Reg<Bit>,
    /// Monitor (check!/cover! only): an authentic, usable reply is being turned into a Sample.
    pub m_path: Reg<Bit>,
    pub t2: Reg<U<64>>,
    pub t3: Reg<U<64>>,
    pub cmac_rx_pos: Reg<U<11>>,
    pub cmac_rx_len: Reg<U<11>>,
    pub cmac_data_len: Reg<U<11>>,
    pub cmac_rx_shift: Reg<U<96>>,
    pub cmac_rx_blocks: Mem<U<128>, 128, DefaultClock>,
    pub cmac_rx_block: Reg<U<128>>,
    pub cmac_wire_tag: Reg<U<128>>,
    pub cmac_wire_id: Reg<U<32>>,
    pub cmac_partial: Reg<Bit>,
    pub cmac_tx_first: Reg<U<32>>,
    pub aes_state: Reg<U<128>>,
    pub aes_cols: Reg<U<96>>,
    pub aes_block: Reg<U<7>>,
    pub aes_column: Reg<U<2>>,
    pub aes_round: Reg<U<4>>,
    // Arithmetic.
    pub ra: Reg<U<64>>,
    pub rb: Reg<U<64>>,
    pub rd1: Reg<U<64>>,
    pub rd2: Reg<U<64>>,
    pub plo: Reg<U<48>>,
    pub phi: Reg<U<48>>,
    // Request.
    pub mac: Reg<U<48>>,
    /// Payload byte offset.
    pub k: Reg<U<7>>,
    /// `(time >> 32) + latency` of the previous cycle.
    pub t1p: Reg<U<64>>,
    /// Starts at the metadata grant that fixes the xleave offer, before
    /// byte 40 and any subsequent signing, queuing and TX confirmation.
    #[distributed]
    pub request_epoch: Mem<U<16>, 4, DefaultClock>,
    // Per-slot KoD state (security finding F9), slot i.
    /// RATE back-off exponent (0: none, else 5..=KOD_POLL_MAX).
    pub kx0: Reg<U<4>>,
    pub kx1: Reg<U<4>>,
    pub kx2: Reg<U<4>>,
    pub kx3: Reg<U<4>>,
    /// A shared RATE interval is additional to the per-poll timers.
    /// Each member holds its server mask and last activity tick. Single
    /// associations continue to use their confirmed SFD directly.
    pub rate_set0: Reg<U<4>>,
    pub rate_set1: Reg<U<4>>,
    pub rate_set2: Reg<U<4>>,
    pub rate_set3: Reg<U<4>>,
    pub rate_at0: Reg<U<32>>,
    pub rate_at1: Reg<U<32>>,
    pub rate_at2: Reg<U<32>>,
    pub rate_at3: Reg<U<32>>,
    /// One bit per group marks the last association served.
    pub rate_prior: Reg<U<4>>,
    /// Register the four effective poll exponents, then decode only the
    /// scanned one. This preserves the one-cycle delay after a KoD.
    pub pt0: Reg<U<5>>,
    pub pt1: Reg<U<5>>,
    pub pt2: Reg<U<5>>,
    pub pt3: Reg<U<5>>,
    /// The authentic reply checked in `CHK` was a RATE / a DENY or RSTR KoD
    /// (registered; its effect is applied in `MISS`, which follows).
    pub kr: Reg<Bit>,
    pub kd: Reg<Bit>,
    /// Active slots with the source IP of this reply, independent of the
    /// local UDP port. Drained only on an accepted DENY or RSTR.
    pub server_slots: Reg<U<4>>,
    /// DENY / RSTR received: no more requests (`dead`).
    pub dd0: Reg<Bit>,
    pub dd1: Reg<Bit>,
    pub dd2: Reg<Bit>,
    pub dd3: Reg<Bit>,
    // Per-slot state.
    #[distributed]
    pub m_t1: Mem<U<64>, 4, DefaultClock>,
    /// Full nonce as sent. Its seconds can differ from the actual SFD
    /// if TX is queued over a second boundary. All four entries must be
    /// readable in parallel for single-cycle, out-of-order SFD matching.
    #[ram_style("registers")]
    pub m_org: Mem<U<64>, 4, DefaultClock>,
    /// Only a committed sample updates this slot's duplicate check.
    #[distributed]
    pub m_last_t3: Mem<U<64>, 4, DefaultClock>,
    /// `{last[95:64] (tick), tsent[63:32] (second), rt[31:0] (tick)}`.
    #[distributed]
    pub m_tm: Mem<U<96>, 4, DefaultClock>,
    /// `{arm[10], tries[9:6], burst[5:3], sent[2], pend[1], out[0]}`.
    #[distributed]
    pub m_fl: Mem<U<11>, 4, DefaultClock>,
}

pub type NtpClient32 = NtpClient32Of<false>;

impl<const TAGGED: bool, C: ConfigSet> Default for NtpClient32Of<TAGGED, C> {
    fn default() -> Self {
        Self {
            profile: Default::default(),
            res_div: Default::default(),
            res0: Default::default(),
            res1: Default::default(),
            res2: Default::default(),
            res3: Default::default(),
            nd_active: Default::default(),
            nd_held: Default::default(),
            nd_waiters: Default::default(),
            nd_checked: Default::default(),
            nd_prior: Default::default(),
            nd_stale: Default::default(),
            nd_settle: Default::default(),
            nd_unreachable: Default::default(),
            nd_failed: Default::default(),
            startup: Default::default(),
            st: Default::default(),
            cs: Default::default(),
            sp: Default::default(),
            pri: Default::default(),
            scan_ready: Default::default(),
            scan_action: Default::default(),
            rebased: Default::default(),
            last_epoch: Default::default(),
            miss_epoch: Default::default(),
            rebase_pending: Default::default(),
            hit: Default::default(),
            rxts: Default::default(),
            rx_epoch: Default::default(),
            rx_t1: Default::default(),
            rx_confirmed: Default::default(),
            sample_t4: Default::default(),
            xleave_origin: Default::default(),
            xleave_receive: Default::default(),
            xleave_token: Default::default(),
            xleave_t1: Default::default(),
            xleave_t2: Default::default(),
            xleave_t4: Default::default(),
            xleave_attempts: Default::default(),
            stamp_wait: Default::default(),
            awaiting_tx: Default::default(),
            tx_sampled: Default::default(),
            tx_mature: Default::default(),
            tx_anchor: Default::default(),
            pos: Default::default(),
            ext_left: Default::default(),
            ext_short: Default::default(),
            ext_bad: Default::default(),
            m_port: Default::default(),
            hdr: Default::default(),
            reference_time: Default::default(),
            nonce_hi: Default::default(),
            token_hi: Default::default(),
            oke: Default::default(),
            token_ok: Default::default(),
            m_path: Default::default(),
            t2: Default::default(),
            t3: Default::default(),
            cmac_rx_pos: Default::default(),
            cmac_rx_len: Default::default(),
            cmac_data_len: Default::default(),
            cmac_rx_shift: Default::default(),
            cmac_rx_blocks: Default::default(),
            cmac_rx_block: Default::default(),
            cmac_wire_tag: Default::default(),
            cmac_wire_id: Default::default(),
            cmac_partial: Default::default(),
            cmac_tx_first: Default::default(),
            aes_state: Default::default(),
            aes_cols: Default::default(),
            aes_block: Default::default(),
            aes_column: Default::default(),
            aes_round: Default::default(),
            ra: Default::default(),
            rb: Default::default(),
            rd1: Default::default(),
            rd2: Default::default(),
            plo: Default::default(),
            phi: Default::default(),
            mac: Default::default(),
            k: Default::default(),
            t1p: Default::default(),
            request_epoch: Default::default(),
            kx0: Default::default(),
            kx1: Default::default(),
            kx2: Default::default(),
            kx3: Default::default(),
            rate_set0: Default::default(),
            rate_set1: Default::default(),
            rate_set2: Default::default(),
            rate_set3: Default::default(),
            rate_at0: Default::default(),
            rate_at1: Default::default(),
            rate_at2: Default::default(),
            rate_at3: Default::default(),
            rate_prior: Default::default(),
            pt0: Default::default(),
            pt1: Default::default(),
            pt2: Default::default(),
            pt3: Default::default(),
            kr: Default::default(),
            kd: Default::default(),
            server_slots: Default::default(),
            dd0: Default::default(),
            dd1: Default::default(),
            dd2: Default::default(),
            dd3: Default::default(),
            m_t1: Default::default(),
            m_org: Default::default(),
            m_last_t3: Default::default(),
            m_tm: Default::default(),
            m_fl: Default::default(),
        }
    }
}

impl<const TAGGED: bool, C: ConfigSet> NtpClient32Of<TAGGED, C> {
    const RES_INC: u32 = {
        assert!(C::RESOLUTION_SIM_SHIFT < 23);
        1 << C::RESOLUTION_SIM_SHIFT
    };
    const RES_LAST: u32 = (1 << 23) - Self::RES_INC;
    const AUTH: bool = C::UPSTREAM_CMAC[0].0 != 0 || C::UPSTREAM_CMAC[1].0 != 0
        || C::UPSTREAM_CMAC[2].0 != 0 || C::UPSTREAM_CMAC[3].0 != 0;
    const KEYS: [[u128; 11]; 4] = [
        schedule(C::UPSTREAM_CMAC[0].1), schedule(C::UPSTREAM_CMAC[1].1),
        schedule(C::UPSTREAM_CMAC[2].1), schedule(C::UPSTREAM_CMAC[3].1),
    ];
    const SUBKEYS: [u128; 4] = [
        subkey(Self::KEYS[0]), subkey(Self::KEYS[1]),
        subkey(Self::KEYS[2]), subkey(Self::KEYS[3]),
    ];
    const TX_ADJ: u64 =
        (CMAC_TX_CYCLES * super::CLOCK_PERIOD_PS * (1u64 << 32) + 500_000_000_000)
            / 1_000_000_000_000;
}

#[lower]
impl<const TAGGED: bool, C: ConfigSet>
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
            Rx<NdEntry>,
            In<U<2>>,
            In<Bit>,
            In<U<128>>,
            In<Bit>,
            In<Bit>,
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
            Tx<PollMiss>,
            Out<U<64>>,
            Out<Bit>,
        ),
    > for NtpClient32Of<TAGGED, C>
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
            nd_result,
            nd_flight,
            tx_stamp,
            stamp_present,
            tx_period,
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
            Rx<NdEntry>,
            In<U<2>>,
            In<Bit>,
            In<U<128>>,
            In<Bit>,
            In<Bit>,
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
            nd_used,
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
            Tx<PollMiss>,
            Out<U<64>>,
            Out<Bit>,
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
            let tagged = Bit::from(TAGGED);
            let epoch = mux(tagged, now.slice::<0, 16>(), U::<16>::from(0u8));
            let changed = Bit::from(epoch != self.last_epoch.get());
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
            let is_sign = Bit::from(st == S_SIGN);
            let is_verify = Bit::from(st == S_VERIFY);
            let is_verify_done = Bit::from(st == S_VERIFY_DONE);
            let xleave = Bit::from_bool(C::UPSTREAM_XLEAVE);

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
            // SCAN chooses the association before RX or TX begins. The slot
            // remains fixed until the packet (including its MAC) completes.
            let key_id = mux(c1, mux(c0, U::<32>::from(C::UPSTREAM_CMAC[3].0), U::<32>::from(C::UPSTREAM_CMAC[2].0)), mux(c0, U::<32>::from(C::UPSTREAM_CMAC[1].0), U::<32>::from(C::UPSTREAM_CMAC[0].0)));
            let cmac = Bit::from(key_id != 0u8);
            let length = mux(cmac, U::<7>::from(CMAC_LEN), U::<7>::from(REQ_LEN));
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
            let request_epoch = self.request_epoch.read(ix);
            let request_current = !epoch.bit(15) & Bit::from(request_epoch == epoch);
            let reply_current = request_current & (!tagged | Bit::from(self.rx_epoch.get() == epoch));
            let orgs = self.m_org.read(ix);
            // The two IP arbiters can reorder polls. Correlate by the full
            // nonce of an outstanding transmission, never FIFO position.
            let pending = self.awaiting_tx.get();
            let completion = tx_stamp.get();
            let sent_nonce = completion.slice::<64, 64>();
            let hit0 = pending.bit(0) & Bit::from(sent_nonce == self.m_org.read(U::<2>::from(0u8)));
            let hit1 = pending.bit(1) & Bit::from(sent_nonce == self.m_org.read(U::<2>::from(1u8)));
            let hit2 = pending.bit(2) & Bit::from(sent_nonce == self.m_org.read(U::<2>::from(2u8)));
            let hit3 = pending.bit(3) & Bit::from(sent_nonce == self.m_org.read(U::<2>::from(3u8)));
            let hits = hit0.zext::<4>() | (hit1.zext::<4>() << 1u32)
                | (hit2.zext::<4>() << 2u32) | (hit3.zext::<4>() << 3u32);
            // Ignore ambiguous, stale and duplicate completions.
            let confirmed = tagged & stamp_present.get() & Bit::from(hits != 0u8)
                & Bit::from((hits & (hits - 1u8)) == 0u8);
            let stamp_slot = (hit2 | hit3).zext::<1>().concat::<1, 2>((hit1 | hit3).zext::<1>());
            let slot_bit = ix0.zext::<4>() | (ix1.zext::<4>() << 1u32)
                | (ix2.zext::<4>() << 2u32) | (ix3.zext::<4>() << 3u32);
            let tx_pending = Bit::from((pending & slot_bit) != 0u8);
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
            let net = local_ip4.get() & msk;
            let gua = local_gua.get();
            let gv = gua_valid.get();
            let ll = is_ll6(s_addr);
            let prefix = gua.slice::<64, 64>();
            let h0 = next_hop(a0, v0, net, msk, gateway.get(), prefix, gv, gateway6.get());
            let h1 = next_hop(a1, v1, net, msk, gateway.get(), prefix, gv, gateway6.get());
            let h2 = next_hop(a2, v2, net, msk, gateway.get(), prefix, gv, gateway6.get());
            let h3 = next_hop(a3, v3, net, msk, gateway.get(), prefix, gv, gateway6.get());
            let nh6 = mux(c1, mux(c0, h3, h2), mux(c0, h1, h0));
            let nh4 = nh6.slice::<0, 32>();
            let src6 = mux(ll | !gv, local_ll.get(), gua);

            // ------------------------------------------- scheduler (SCAN)
            // RFC 5905 §13.1. Reuse the per-slot T1 RAM so that an SFD for
            // a different peer never needs a second write port on m_tm.
            let anchored = tagged & Bit::from((self.tx_anchor.get() & slot_bit) != 0u8);
            let last = mux(anchored, t1s.slice::<26, 32>(), m_last);
            let sent_s = mux(anchored, t1s.slice::<32, 32>(), m_tsent);
            let dl_due = Bit::from((now_s - sent_s) >= U::<32>::from(DEADLINE_S));
            // A confirmation can update the time base in either SCAN stage.
            // Re-evaluate the pending slot before committing a stale timeout.
            let updating = tagged & tx_pending & stamp_present.get();
            // A cold PHY may miss all four resolution attempts. Allow up to
            // seven bounded polls at 2 s spacing before regular backoff.
            // Start the actual four-packet burst on the first transmission.
            let resolving = tagged & !f_sent & Bit::from(f_burst < 7u8);
            let in_burst = resolving | Bit::from(f_burst < U::<3>::from(IBURST_COUNT));
            // T = 2^exponent seconds, 64 ticks/s. Bits 7..23 of -T (ticks)
            // are the mask for the threshold comparison with since.
            let exponent = mux(
                c1,
                mux(c0, self.pt3.get(), self.pt2.get()),
                mux(c0, self.pt1.get(), self.pt0.get()),
            );
            let ticks = poll_secs(exponent.zext::<8>()) << 6u32;
            let pt_s = (U::<32>::from(0u8) - ticks).slice::<7, 17>();
            // Iburst: 2 s = 2^7 ticks, every bit from 7 up.
            let ival_m = mux(in_burst, U::<17>::from(0x1_FFFFu32), pt_s);
            let pcl = poll_clamp(poll_log2.get());
            let kxw = kx_s.zext::<8>();
            let backed_off = kxw > pcl;
            let ecur = mux(backed_off, kxw, pcl);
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
            let since = now_t - last;
            // First poll: `ix * 16` ticks (ix * 2^-2 s) after the arming.
            // After a step start a new window with a full 2 s guard.
            // At power-on the ordinary slot stagger is unchanged.
            let stagger = (ix.zext::<32>() << 4u32) | (f_sent.zext::<32>() << 7u32);
            let due = mux(
                Bit::from(f_burst == U::<3>::from(0u8)),
                f_arm & Bit::from(since >= stagger),
                Bit::from(since.slice::<24, 8>() != U::<8>::from(0u8))
                    | Bit::from((since.slice::<7, 17>() & ival_m) != U::<17>::from(0u8)),
            );
            let rt_ok = Bit::from(f_tries == U::<4>::from(0u8))
                | Bit::from((now_t - m_rt) >= U::<32>::from(RETRY_TICKS));
            // RATE does not close other outstanding polls. Keep timeouts
            // and RX independent. Gate both a new poll and a pending retry
            // (including the first resolution after arming). A pending TX
            // confirmation blocks the group until it arrives or expires.
            let group = mux(c1, mux(c0, self.rate_set3.get(), self.rate_set2.get()),
                mux(c0, self.rate_set1.get(), self.rate_set0.get()));
            let group_at = mux(c1, mux(c0, self.rate_at3.get(), self.rate_at2.get()),
                mux(c0, self.rate_at1.get(), self.rate_at0.get()));
            let group_elapsed = now_t - group_at;
            let group_ready = Bit::from(group_elapsed >= ticks)
                & Bit::from((pending & group) == 0u8)
                & rate_turn(group, self.rate_prior.get(), slot_bit);
            // ptN follows kxN by one cycle. After a stalled PollMiss even a
            // single peer may already be due under its old exponent.
            let rate_open = Bit::from(exponent.zext::<8>() >= ecur)
                & (Bit::from(group == 0u8) | group_ready);
            // An unarmed alias can already have inherited a RATE.
            let sc_dis_n = !s_en & (Bit::from(fl != 0u8) | Bit::from(kx_s != 0u8)
                | Bit::from(group != 0u8));
            let sc_arm_n =
                s_en & !f_out & !f_pend & Bit::from(f_burst == U::<3>::from(0u8)) & !f_arm;
            // A wall-clock timeout alone cannot release a nonce which
            // could still be queued behind a stopped MII transmitter.
            let can_expire = !tx_pending | Bit::from((self.tx_mature.get() & slot_bit) != 0u8);
            let sc_dl_n = s_en & f_out & dl_due & !updating & can_expire;
            let sc_fire_n = s_en & !f_out & !f_pend & due & rate_open;
            // Park a pending IPv6 poll after the short lookup burst. The
            // independent ND timer, not the age of this poll, owns failure.
            let nd_active = self.nd_active.get();
            let nd_held = self.nd_held.get();
            let nd_owner = mux(Bit::from(nd_held != 0u8), nd_held, nd_active);
            let nd_busy = Bit::from(nd_active != 0u8);
            let nd_verdict = self.nd_unreachable.get() | self.nd_failed.get();
            let nd_expired = s_v6 & Bit::from((nd_verdict & slot_bit) != 0u8);
            let at_cap = Bit::from(f_tries >= RES_TRIES);
            // A successful group must be able to read its cache entry even
            // if another next hop immediately starts a long resolution.
            let nd_waiters = self.nd_waiters.get();
            let parked = s_v6 & at_cap & nd_busy & Bit::from((nd_waiters & slot_bit) != 0u8);
            let sc_lkp_n = s_en & !f_out & f_pend & rate_open
                & (nd_expired | (rt_ok & !parked));
            // A rebase is due in all four slots on any observed change.
            // Also override a verdict already in the second SCAN stage.
            let rebases = mux(changed, U::<4>::from(15u8), self.rebase_pending.get());
            let rebase_n = s_en & Bit::from((rebases & slot_bit) != 0u8);
            let action_n = sc_dis_n.zext::<6>()
                | (sc_arm_n.zext::<6>() << 1u32)
                | (sc_dl_n.zext::<6>() << 2u32)
                | (sc_fire_n.zext::<6>() << 3u32)
                | (sc_lkp_n.zext::<6>() << 4u32)
                | (rebase_n.zext::<6>() << 5u32);
            let action = self.scan_action.get();
            let sc_dis = action.bit(0);
            // An epoch change invalidates the response immediately but
            // cannot retract a poll already queued in Ethernet. Defer
            // only this slot's rearm, leaving SCAN free for the others.
            let rebasing = !sc_dis & (action.bit(5) | (changed & s_en));
            let sc_rebase = rebasing & can_expire;
            let sc_arm = mux(rebasing, sc_rebase, action.bit(1));
            let sc_dl = action.bit(2) & !rebasing & !updating;
            let sc_fire = action.bit(3) & !rebasing;
            let sc_lkp = action.bit(4) & !rebasing;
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
            let use_port = Bit::from_bool(C::RANDOMIZE_UPSTREAM_PORT);
            let p_ok = Bit::from(mh.sport == U::<16>::from(NTP_PORT))
                & (use_port | Bit::from(mh.dport == U::<16>::from(NTP_PORT)));
            let port0 = self.m_port.read(U::<2>::from(0u8));
            let port1 = self.m_port.read(U::<2>::from(1u8));
            let port2 = self.m_port.read(U::<2>::from(2u8));
            let port3 = self.m_port.read(U::<2>::from(3u8));
            let same0 = e0 & !self.dd0.get() & Bit::from(v0 == fam)
                & mux(
                    v0,
                    Bit::from(a0 == src),
                    Bit::from(a0.slice::<0, 32>() == src.slice::<0, 32>()),
                );
            let same1 = e1 & !self.dd1.get() & Bit::from(v1 == fam)
                & mux(
                    v1,
                    Bit::from(a1 == src),
                    Bit::from(a1.slice::<0, 32>() == src.slice::<0, 32>()),
                );
            let same2 = e2 & !self.dd2.get() & Bit::from(v2 == fam)
                & mux(
                    v2,
                    Bit::from(a2 == src),
                    Bit::from(a2.slice::<0, 32>() == src.slice::<0, 32>()),
                );
            let same3 = e3 & !self.dd3.get() & Bit::from(v3 == fam)
                & mux(
                    v3,
                    Bit::from(a3 == src),
                    Bit::from(a3.slice::<0, 32>() == src.slice::<0, 32>()),
                );
            let server_slots = same0.zext::<4>() | (same1.zext::<4>() << 1u32)
                | (same2.zext::<4>() << 2u32) | (same3.zext::<4>() << 3u32);
            // A shared fixed port matches the first outstanding poll.
            // A lower idle alias must not shadow the one serving its turn.
            // The port, nonce and MAC still belong to one association only.
            let mt0 = same0 & mux(use_port,
                Bit::from(port0 != 0u8) & Bit::from(mh.dport == port0),
                self.m_fl.read(U::<2>::from(0u8)).bit(0));
            let mt1 = same1 & mux(use_port,
                Bit::from(port1 != 0u8) & Bit::from(mh.dport == port1),
                self.m_fl.read(U::<2>::from(1u8)).bit(0));
            let mt2 = same2 & mux(use_port,
                Bit::from(port2 != 0u8) & Bit::from(mh.dport == port2),
                self.m_fl.read(U::<2>::from(2u8)).bit(0));
            let mt3 = same3 & mux(use_port,
                Bit::from(port3 != 0u8) & Bit::from(mh.dport == port3),
                self.m_fl.read(U::<2>::from(3u8)).bit(0));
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
            let count = word_bytes(b.keep).zext::<7>();
            let rx_length = pos + count;
            let extension = Bit::from(pos >= 48u8);
            let ext = unsigned_extension_word(
                self.ext_left.get(), self.ext_short.get(), self.ext_bad.get(), data, b.keep,
            );
            let ext_left = ext.slice::<0, 14>();
            let ext_short = ext.bit(14);
            let ext_bad = ext.bit(15);
            let plain_length = mux(extension,
                Bit::from(ext_left == 0u8) & !ext_short & !ext_bad,
                Bit::from(rx_length == 48u8));
            // The last 20 UDP payload bytes contain the key ID and tag.
            let auth_meta_ok = Bit::from(mh.len >= CMAC_LEN as u16)
                & Bit::from(mh.len <= 1518u16) & Bit::from(mh.len.slice::<0, 2>() == 0u8);
            let auth_pos = self.cmac_rx_pos.get();
            let auth_next = auth_pos + 4u8;
            let auth_len = self.cmac_rx_len.get();
            let covered_len = self.cmac_data_len.get();
            let within_auth = Bit::from(auth_pos < auth_len);
            let covered = Bit::from(auth_pos < covered_len);
            let auth_take = cmac & take_b & within_auth;
            let covered_take = auth_take & covered;
            let complement = Bit::from(self.ext_left.get() == 0u8)
                & Bit::from(data.slice::<16, 16>() == 0x2005u16);
            let block_word = auth_pos.slice::<2, 2>();
            let complete_block = Bit::from(block_word == 3u8);
            let final_data_word = Bit::from(auth_next == covered_len);
            let packed = self.cmac_rx_shift.get().concat::<32, 128>(data);
            // RFC 4493 pads the last partial block with 0x80 then zeros.
            let single_word = data.concat::<8, 40>(U::<8>::from(0x80u8)).zext::<128>();
            let padded = mux(block_word == 0u8, single_word << 88u32,
                mux(block_word == 1u8, (packed << 64u32) | (U::<128>::from(0x80u8) << 56u32),
                    (packed << 32u32) | (U::<128>::from(0x80u8) << 24u32)));
            let auth_block_data = mux(complete_block, packed, padded);
            let auth_length = within_auth & Bit::from(auth_next == auth_len)
                & Bit::from(b.keep == 15u8) & !self.cmac_partial.get()
                & Bit::from(self.ext_left.get() == 0u8) & !self.ext_bad.get()
                & Bit::from(self.cmac_wire_id.get() == key_id);
            let org_eq = self.oke.get();
            let xleave_eq = self.token_ok.get();
            let rx_ok = !b.err & self.hit.get()
                & mux(cmac, auth_length & f_out & (org_eq | xleave_eq), plain_length);
            let d64 = data.zext::<64>();

            // ------------------------------------------- CHK
            let r_b0 = hdr.slice::<120, 8>();
            let r_mode = r_b0.slice::<0, 3>();
            let r_vn = r_b0.slice::<3, 3>();
            let r_li = r_b0.slice::<6, 2>();
            let r_st = hdr.slice::<112, 8>();
            let r_prec = hdr.slice::<96, 8>();
            // Match Origin independently of T1, including across second/era boundaries.
            let reply_t1 = self.rx_t1.get();
            let token = self.xleave_token.read(ix);
            let origin_hi = take_b & Bit::from(pos == 24u8) & Bit::from(b.keep == 15u8);
            let origin_lo = take_b & Bit::from(pos == 28u8) & Bit::from(b.keep == 15u8);
            let previous_t1 = self.xleave_t1.read(ix);
            let previous_t2 = self.xleave_t2.read(ix);
            let previous_t4 = self.xleave_t4.read(ix);
            let attempts = self.xleave_attempts.read(ix);
            let t2 = self.t2.get();
            let t3 = self.t3.get();
            let kod = Bit::from(r_st == U::<8>::from(0u8));
            let r_rid = hdr.slice::<0, 32>();
            let k_rate = kod & Bit::from(r_rid == U::<32>::from(KOD_RATE));
            let k_deny = kod
                & (Bit::from(r_rid == U::<32>::from(KOD_DENY))
                    | Bit::from(r_rid == U::<32>::from(KOD_RSTR)));
            // RFC 5905 §7.4(c,d). No private kiss codes are implemented.
            // Other than RATE/DENY/RSTR, discard a KoD without changing
            // the outstanding request, its deadline or the filter reach.
            let ignored_kod = kod & !(k_rate | k_deny);
            let unusable = kod
                | Bit::from(r_st >= U::<8>::from(16u8))
                | Bit::from(r_li == 3);
            let interleaved = xleave_eq & !org_eq & Bit::from(r_vn == 4u8) & !unusable;
            let response_mode_ok = org_eq | interleaved;
            let last_t3 = self.m_last_t3.read(ix);
            let duplicate = Bit::from(t3 == last_t3) & (!xleave | Bit::from(t2 == previous_t2));
            // A reference timestamp from the current reply can be newer than the
            // previous transmission returned by an interleaved server.
            let reference = mux(interleaved, U::<64>::from(0u8), self.reference_time.get());
            let times_ok = valid_server_times(t2, t3, reference, U::<64>::from(0u8))
                & !duplicate & (!interleaved | !(t3 - previous_t2).bit(63));
            let late = reply_expired(self.rxts.get(), sent_s, U::<32>::from(DEADLINE_S));
            let candidate = f_out & !ignored_kod
                & reply_current
                & Bit::from(r_mode == 4)
                & (Bit::from(r_vn == 3) | Bit::from(r_vn == 4))
                & response_mode_ok
                & (unusable | times_ok);
            // The confirmation may still be crossing the clock boundary.
            // Bound the wait so a failed TX cannot block the other peers.
            // On exhaustion leave the poll open for its normal deadline.
            let ready_t1 = !tagged | (self.rx_confirmed.get() & anchored);
            let wait_tx = is_chk & candidate & !ready_t1 & Bit::from(self.stamp_wait.get() != 31u8);
            let auth = candidate & ready_t1 & !late;
            // Commit the KoD with the miss so backpressure cannot repeat it.
            let send_x = is_miss & miss.ready();
            let w_rate = send_x & self.kr.get();
            let w_deny = send_x & self.kd.get();
            let w_kod = w_rate | w_deny;
            // RFC 5905 §7.4(a). Retire the targeted association first, then
            // all other associations to the same server. Stay in MISS so
            // neither new polls nor replies can race the single RAM port.
            let remaining = self.server_slots.get() & !slot_bit;
            let more_deny = w_deny & Bit::from(remaining != 0u8);
            let next_denied = mux(remaining.bit(0), U::<2>::from(0u8),
                mux(remaining.bit(1), U::<2>::from(1u8),
                    mux(remaining.bit(2), U::<2>::from(2u8), U::<2>::from(3u8))));
            // A second legitimate RATE on an older alias increments the
            // shared exponent once more, up to the local cap. A larger
            // configured Poll always wins at the point of use.
            let rate_targets = self.server_slots.get();
            let shared_set = mux(Bit::from(remaining != 0u8), rate_targets, U::<4>::from(0u8));
            let enew = mux(Bit::from(ecur < U::<8>::from(KOD_POLL_MAX)),
                (ecur + U::<8>::from(1u8)).slice::<0, 4>(), U::<4>::from(KOD_POLL_MAX));
            let rxts = self.rxts.get();
            let measure_t1 = mux(interleaved, previous_t1, reply_t1);
            let measure_t2 = mux(interleaved, previous_t2, t2);
            let measure_t4 = mux(interleaved, previous_t4, rxts);
            let c_a = measure_t2 - measure_t1;
            let c_b = t3 - measure_t4;
            let c_d1 = measure_t4 - measure_t1;
            let c_d2 = t3 - measure_t2;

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
            // RFC 5905 §8: the local precision bounds the apparent delay.
            let rho = prec_pow(precision.get());
            let disp = (prec_pow(r_prec) + rho) + phi;
            // The producer only asserts valid with ready. A step while
            // waiting can discard a private result but cannot retract an
            // accepted transfer. Queued samples keep their original epoch.
            let stale_s = is_smp & !reply_current;
            let send_s = is_smp & reply_current & samples.ready();
            if send_s.to_bool() {
                samples.send(Sample {
                    epoch: request_epoch,
                    peer: cs,
                    offset: ra,
                    delay: mux(rb < rho, rho, rb),
                    disp,
                    t4: mux(xleave, self.sample_t4.get(), rxts),
                    stratum: r_st,
                    leap: r_li,
                    ref_id: hdr.slice::<0, 32>(),
                    root_delay: hdr.slice::<64, 32>(),
                    root_disp: hdr.slice::<32, 32>(),
                });
            }

            // ------------------------------------------- MISS
            if send_x.to_bool() {
                miss.send(PollMiss { demobilize: self.kd.get(), epoch: self.miss_epoch.get(), peer: cs });
            }

            // ------------------------------------------- LKP / LWT
            let send_l4 = is_lkp & !rebase_n & !dd_s & !s_v6 & arp_lookup.ready();
            let send_l6 = is_lkp & !rebase_n & !dd_s & s_v6 & nd_lookup.ready();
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
            // Drain the single outstanding lookup even if a step cancelled
            // its poll. A late negative result cannot consume the last try.
            let lookup_done = take_r4 | take_r6;
            let got = lookup_done & !rebase_n;
            let cancel_poll = rebase_n & (is_lkp | lookup_done | is_req);
            // Direct destinations and remote peers may share a cache key.
            // Re-evaluate the selected route on every lookup, not just on
            // the first intent that sees a router become a host.
            let needs_router = s_v6 & Bit::from(nh6 != s_addr);
            let host_only = needs_router & r6.found & !r6.router;
            let checked = Bit::from((self.nd_checked.get() & slot_bit) != 0u8);
            let no_route = host_only & checked & Bit::from(self.nd_settle.get() == 0u8);
            let found = mux(s_v6, r6.found & !host_only & !nd_expired, r4.found);
            let rmac = mux(s_v6, r6.mac, r4.mac);
            let fail = got & !found;
            let tries_n = mux(at_cap, f_tries, f_tries + U::<4>::from(1u8));
            let give_up = mux(s_v6, nd_expired | no_route, Bit::from(tries_n >= RES_TRIES));
            // Never delay cache hits. Guard every slot sharing this static
            // next hop, including after a provisional mapping expires.
            let res_left = mux(c1, mux(c0, self.res3.get(), self.res2.get()),
                mux(c0, self.res1.get(), self.res0.get()));
            let retry = fail & Bit::from(res_left == 0u8);
            let send_v4 = retry & !s_v6 & arp_resolve.ready();
            // Rotate the pending slots after each grant. Even if the last
            // owner left the queue, search strictly above it before wrapping.
            let nd_prior = self.nd_prior.get();
            // A guarded waiter must not block a different next hop.
            let eligible = nd_waiters & (Bit::from(self.res0.get() == 0u8).zext::<4>()
                | (Bit::from(self.res1.get() == 0u8).zext::<4>() << 1u32)
                | (Bit::from(self.res2.get() == 0u8).zext::<4>() << 2u32)
                | (Bit::from(self.res3.get() == 0u8).zext::<4>() << 3u32));
            let above = eligible & !(nd_prior | (nd_prior - 1u8));
            let choices = mux(Bit::from(above != 0u8), above, eligible);
            let nd_turn = Bit::from(choices == 0u8)
                | (Bit::from((choices & slot_bit) != 0u8)
                    & Bit::from((choices & (slot_bit - 1u8)) == 0u8));
            let send_v6 = retry & s_v6 & !give_up & !nd_busy & nd_turn
                & Bit::from(self.nd_settle.get() == 0u8) & nd_resolve.ready();
            let issued = send_v4 | send_v6;
            let res_tick = Bit::from(self.res_div.get() == Self::RES_LAST);
            let arm0 = issued & Bit::from(s_v6 == v0) & Bit::from(nh6 == h0);
            let arm1 = issued & Bit::from(s_v6 == v1) & Bit::from(nh6 == h1);
            let arm2 = issued & Bit::from(s_v6 == v2) & Bit::from(nh6 == h2);
            let arm3 = issued & Bit::from(s_v6 == v3) & Bit::from(nh6 == h3);
            let nd_group = arm0.zext::<4>() | (arm1.zext::<4>() << 1u32)
                | (arm2.zext::<4>() << 2u32) | (arm3.zext::<4>() << 3u32);
            if send_v4.to_bool() {
                arp_resolve.send(nh4);
            }
            if send_v6.to_bool() {
                nd_resolve.send(nh6);
            }

            // ------------------------------------------- REQ / PAY
            let mac = self.mac.get();
            // A lookup can finish after the timer's generation has changed.
            // Return to SCAN before starting a new packet in that case.
            let send_q4 = is_req & !rebase_n & !s_v6 & req4.ready();
            let send_q6 = is_req & !rebase_n & s_v6 & req6.ready();
            let saved_port = self.m_port.read(ix);
            let allocate_port = Bit::from(saved_port == 0u8);
            // Assign disjoint quarters of the dynamic range to the four
            // slots. Use separate RNG bits from the transmit nonce.
            let new_port = U::<16>::from(0xc000u16)
                | (rnd.get().slice::<32, 12>().zext::<16>() << 2u32)
                | ix.zext::<16>();
            let source_port = mux(use_port, mux(allocate_port, new_port, saved_port), U::<16>::from(NTP_PORT));
            if send_q4.to_bool() {
                req4.send(UdpTxReq {
                    dst_mac: mac,
                    dst_ip: ip4,
                    sport: source_port,
                    dport: U::<16>::from(NTP_PORT),
                    len: length.zext::<16>(),
                });
            }
            nd_used.set(send_q6);
            if send_q6.to_bool() {
                req6.send(Udp6TxReq {
                    dst_mac: mac,
                    dst_ip: s_addr,
                    src_ip: src6,
                    sport: source_port,
                    dport: U::<16>::from(NTP_PORT),
                    len: length.zext::<16>(),
                });
            }
            let t1p = self.t1p.get();
            // The Transmit Timestamp sent (Origin nonce, F3): T1's seconds,
            // T1's fraction XOR 32 random bits sampled in cycle S.
            let nonce_lo = t1p.slice::<0, 32>() ^ rnd.get().slice::<0, 32>();
            let classic_nonce = wire_timestamp(t1p.slice::<32, 32>().concat::<32, 64>(nonce_lo));
            let random_nonce = wire_timestamp(t1p ^ rnd.get());
            let x_origin = self.xleave_origin.get();
            let x_receive = self.xleave_receive.get();
            let distinct_nonce = mux(random_nonce == x_receive,
                mux(random_nonce == U::<64>::from(u64::MAX), U::<64>::from(1u8), random_nonce + 1u8),
                random_nonce);
            let nonce = mux(xleave, distinct_nonce, classic_nonce);
            let history_age = now.slice::<64, 32>() - previous_t4.slice::<32, 32>();
            let offer_xleave = xleave & f_sent & Bit::from(previous_t2 != 0u8)
                & request_current & Bit::from(attempts < 2u8)
                & Bit::from(history_age < 2048u16);
            let random_receive = wire_timestamp(rnd.get());
            let receive_token = mux(random_receive == token,
                mux(random_receive == U::<64>::from(u64::MAX), U::<64>::from(1u8), random_receive + 1u8),
                random_receive);
            let at40 = Bit::from(k == 40);
            // The slot stays fixed through PAY and SIGN. The accepted word
            // at byte 40 has already committed the entire nonce to m_org.
            let ts_b = mux(at40, nonce.slice::<32, 32>(), orgs.slice::<0, 32>());
            let extension_word = mux(k == 24u8, x_origin.slice::<32, 32>(),
                mux(k == 28u8, x_origin.slice::<0, 32>(),
                    mux(k == 32u8, x_receive.slice::<32, 32>(),
                        mux(k == 36u8, x_receive.slice::<0, 32>(), U::<32>::from(0u8)))));
            let first_word = (U::<32>::from(REQ_B0) << 24u32)
                | (mux(backed_off, kxw, poll_log2.get()).zext::<32>() << 8u32)
                | precision.get().zext::<32>();
            let ntp_word = mux(
                Bit::from(k >= 40u8),
                ts_b,
                mux(Bit::from(k == 0u8), first_word, extension_word),
            );
            let tag_word = word(self.aes_state.get(), (k - U::<7>::from(52u8)).slice::<2, 2>());
            let pb = mux(
                cmac & Bit::from(k >= 48u8),
                mux(Bit::from(k == 48u8), key_id, tag_word),
                ntp_word,
            );
            let p_last = Bit::from(k == length - 4u8);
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

            // CMAC signs three header blocks and verifies a variable number of blocks.
            // One AES column per cycle; the same engine signs and verifies.
            let sign = cmac & send_p & Bit::from(k == 44u8);
            let verify = cmac & rx_done & rx_ok;
            let aes_run = is_sign | is_verify;
            let round = self.aes_round.get();
            let column = self.aes_column.get();
            let block = self.aes_block.get();
            let round_last = Bit::from(round == 10u8);
            let column_last = Bit::from(column == 3u8);
            let last_rx_block = (covered_len - 1u8).slice::<4, 7>();
            let block_last = Bit::from(block == mux(is_sign, U::<7>::from(2u8), last_rx_block));
            let block_end = round_last & column_last;
            let aes_done = aes_run & block_end & block_last;
            let rk0 = peer_key(ix, U::<128>::from(Self::KEYS[0][0]), U::<128>::from(Self::KEYS[1][0]), U::<128>::from(Self::KEYS[2][0]), U::<128>::from(Self::KEYS[3][0]));
            let zero = U::<128>::from(0u8);
            let rk =
                mux(round == 1u8, peer_key(ix, U::<128>::from(Self::KEYS[0][1]), U::<128>::from(Self::KEYS[1][1]), U::<128>::from(Self::KEYS[2][1]), U::<128>::from(Self::KEYS[3][1])), zero)
                | mux(round == 2u8, peer_key(ix, U::<128>::from(Self::KEYS[0][2]), U::<128>::from(Self::KEYS[1][2]), U::<128>::from(Self::KEYS[2][2]), U::<128>::from(Self::KEYS[3][2])), zero)
                | mux(round == 3u8, peer_key(ix, U::<128>::from(Self::KEYS[0][3]), U::<128>::from(Self::KEYS[1][3]), U::<128>::from(Self::KEYS[2][3]), U::<128>::from(Self::KEYS[3][3])), zero)
                | mux(round == 4u8, peer_key(ix, U::<128>::from(Self::KEYS[0][4]), U::<128>::from(Self::KEYS[1][4]), U::<128>::from(Self::KEYS[2][4]), U::<128>::from(Self::KEYS[3][4])), zero)
                | mux(round == 5u8, peer_key(ix, U::<128>::from(Self::KEYS[0][5]), U::<128>::from(Self::KEYS[1][5]), U::<128>::from(Self::KEYS[2][5]), U::<128>::from(Self::KEYS[3][5])), zero)
                | mux(round == 6u8, peer_key(ix, U::<128>::from(Self::KEYS[0][6]), U::<128>::from(Self::KEYS[1][6]), U::<128>::from(Self::KEYS[2][6]), U::<128>::from(Self::KEYS[3][6])), zero)
                | mux(round == 7u8, peer_key(ix, U::<128>::from(Self::KEYS[0][7]), U::<128>::from(Self::KEYS[1][7]), U::<128>::from(Self::KEYS[2][7]), U::<128>::from(Self::KEYS[3][7])), zero)
                | mux(round == 8u8, peer_key(ix, U::<128>::from(Self::KEYS[0][8]), U::<128>::from(Self::KEYS[1][8]), U::<128>::from(Self::KEYS[2][8]), U::<128>::from(Self::KEYS[3][8])), zero)
                | mux(round == 9u8, peer_key(ix, U::<128>::from(Self::KEYS[0][9]), U::<128>::from(Self::KEYS[1][9]), U::<128>::from(Self::KEYS[2][9]), U::<128>::from(Self::KEYS[3][9])), zero)
                | mux(round == 10u8, peer_key(ix, U::<128>::from(Self::KEYS[0][10]), U::<128>::from(Self::KEYS[1][10]), U::<128>::from(Self::KEYS[2][10]), U::<128>::from(Self::KEYS[3][10])), zero);
            let subkey = peer_key(ix, U::<128>::from(Self::SUBKEYS[0]), U::<128>::from(Self::SUBKEYS[1]), U::<128>::from(Self::SUBKEYS[2]), U::<128>::from(Self::SUBKEYS[3]));
            let partial_subkey = (subkey << 1u32) ^ mux(subkey.bit(127), U::<128>::from(0x87u8), zero);
            let aes_word = if Self::AUTH {
                round_column(self.aes_state.get(), rk, column, round_last)
            } else {
                U::<32>::from(0u8)
            };
            let result = self.aes_cols.get().concat::<32, 128>(aes_word);
            let cmac_tx0 = self.cmac_tx_first.get().zext::<128>() << 96u32;
            let cmac_tx1 = x_origin.zext::<128>();
            let cmac_tx2 = x_receive.concat::<64, 128>(orgs);
            let next_index = block + 1u8;
            let rx_read_index = mux(is_verify, next_index, U::<7>::from(0u8));
            let rx_subkey = mux(covered_len.slice::<0, 4>() == 0u8,
                subkey, partial_subkey);
            let next_rx = self.cmac_rx_block.get() ^ mux(next_index == last_rx_block, rx_subkey, zero);
            let next_tx = mux(block == 0u8, cmac_tx1, cmac_tx2 ^ subkey);
            let next_block = mux(is_sign, next_tx, next_rx);
            let authenticated = Bit::from(self.aes_state.get() == self.cmac_wire_tag.get());

            // ------------------------------------------- per-slot writes
            let burst_n = mux(in_burst, f_burst + U::<3>::from(1u8), f_burst);
            // Count a poll when it finishes (packet sent or resolution
            // exhausted). While pending, the fourth iburst poll retains 3
            // and the first regular poll retains 4, even across a step.
            let fl_fire = (fl & U::<11>::from(0b00000111101u16)) | U::<11>::from(0b10u8);
            // dead slot in LKP: the poll is abandoned at once (pend 0) and
            // counted as a miss, no lookup (off the SCAN path)
            let w_dead = is_lkp & !rebase_n & dd_s;
            let fl_dead = fl & U::<11>::from(0b11111111101u16);
            // deadline / authentic reply: out 0
            let fl_noout = fl & U::<11>::from(0b11111111110u16);
            // Once sent, burst=7 marks a KoD even for RATE at the poll cap.
            // Preserve regular backoff (or a dead peer) across acquisition.
            // An alias may still be resolving, armed, or awaiting a reply.
            // Retain only the regular cadence for local loss notifications.
            let fl_kod = mux(w_deny, U::<11>::from(0b111100u8),
                fl_noout | U::<11>::from(7u8 << 3));
            let suppressed = f_sent & Bit::from(f_burst == 7u8);
            // Only acquisition reopens iburst. A later correction preserves
            // its remaining count or the regular (possibly backed-off) poll.
            let acquired = Bit::from((self.rebased.get() & slot_bit) != 0u8);
            let burst_after_step = mux(acquired | suppressed, f_burst, U::<3>::from(0u8));
            let fl_rebase = (Bit::from(burst_after_step == 0u8).zext::<11>() << 10u32)
                | (burst_after_step.zext::<11>() << 3u32) | (f_sent.zext::<11>() << 2u32);
            // lookup failed: tries + 1, or abandon (pend 0, tries 0)
            let fl_fail = mux(
                give_up,
                (burst_n.zext::<11>() << 3u32) | (fl & U::<11>::from(0b101u8)),
                (fl & U::<11>::from(0b00000111111u16)) | (tries_n.zext::<11>() << 6u32),
            );
            // request sent: out 1, pend 0, sent 1, tries 0
            let sent_count = mux(tagged & !f_sent, U::<3>::from(1u8), burst_n);
            let fl_sent = (sent_count.zext::<11>() << 3u32) | U::<11>::from(0b101u8);
            let w_rebase = do_sc & sc_rebase;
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
                        mux(sc_rebase, fl_rebase, fl | U::<11>::from(0b10000000000u16)),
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
            // A lost completion has no known SFD. Start the next interval
            // at retirement, including the shared interval of RATE aliases.
            let lost = (w_dl | w_rebase) & tx_pending;
            let tm_we = w_arm | w_fire | fail | w_t40 | w_deny | lost;
            // A new provisional timing record supersedes the prior SFD.
            // This also invalidates it when the new nonce is armed.
            let anchors = mux(confirmed, hits, U::<4>::from(0u8));
            let reset_anchor = mux(tm_we | w_dis, slot_bit, U::<4>::from(0u8));
            let retire = anchors
                | mux(w_dis | w_dl | w_rebase | w_deny, slot_bit, U::<4>::from(0u8));
            let armed = mux(w_t40, slot_bit, U::<4>::from(0u8));
            let keep_pending = pending & !retire & !armed;
            let sample_mask = mux(tx_period.get(), U::<4>::from(15u8), U::<4>::from(0u8));
            let sampled = keep_pending & (self.tx_sampled.get() | sample_mask);
            let mature = keep_pending & (self.tx_mature.get() | (self.tx_sampled.get() & sample_mask));
            let write_t1 = mux(tagged, confirmed, w_t40);
            let t1_slot = mux(tagged, stamp_slot, ix);
            let t1_value = mux(tagged, completion.slice::<0, 64>(), t1p);
            let tm_fire = (now_t.zext::<96>() << 64u32) | tm.slice::<0, 64>().zext::<96>();
            let tm_fail = (tm.slice::<32, 64>().zext::<96>() << 32u32) | now_t.zext::<96>();
            let tm_t40 =
                (now_t.zext::<96>() << 64u32) | (now_s.zext::<96>() << 32u32) | m_rt.zext::<96>();
            // A complete ND transaction is longer than the 2 s cold poll.
            // Start the next interval at retirement, not at the first lookup.
            let nd_retire = fail & s_v6 & give_up;
            let tm_wd = mux(w_arm | w_fire | w_deny | lost | nd_retire, tm_fire,
                mux(fail, tm_fail, tm_t40));

            // The first shared interval starts at acceptance. Refresh the
            // interval on a provisional TX and again when the confirmed
            // SFD reaches this clock domain. Use the local receipt tick so
            // an older in-flight confirmation cannot move the guard back.
            // A failed resolution also yields the turn to the next alias.
            let rotate = w_t40 | (fail & give_up);
            let serving = mux(w_rate, rate_targets, group);
            let advance_group = (rotate | w_rate) & Bit::from(serving != 0u8);
            let forget = mux(w_dis | w_deny, slot_bit, U::<4>::from(0u8));
            // The producer has a single owner and reports 01 on learn, 10
            // on terminal failure. A registered cache write and its concurrent
            // miss must drain before the next request can start.
            let nd_done = nd_busy & Bit::from(nd_result.get() != 0u8);
            let nd_enabled = e0.zext::<4>() | (e1.zext::<4>() << 1u32)
                | (e2.zext::<4>() << 2u32) | (e3.zext::<4>() << 3u32);
            let nd_cancel = mux(changed, U::<4>::from(15u8), forget | !nd_enabled);
            let nd_leave = nd_cancel | mux(w_rate, rate_targets, U::<4>::from(0u8))
                | mux((got & found) | nd_retire, slot_bit, U::<4>::from(0u8));
            let nd_join = mux(fail & s_v6 & !give_up, slot_bit, U::<4>::from(0u8));
            let nd_live = (nd_waiters | nd_join) & !nd_leave;
            // STEP cancels the consumers, not a frame already on its way.
            // A new-generation intention cannot inherit the old failure.
            let nd_finish = mux(nd_done, nd_active, U::<4>::from(0u8));
            let nd_error = mux(nd_result.get().bit(1) & !self.nd_stale.get(),
                nd_finish & nd_live, U::<4>::from(0u8));
            let answered = mux(nd_result.get().bit(0) & !self.nd_stale.get(),
                nd_finish & nd_live, U::<4>::from(0u8));
            let recheck = mux(send_v6, nd_group, U::<4>::from(0u8));
            let prior = self.rate_prior.get();
            let next_prior = mux(advance_group, (prior & !serving) | slot_bit, prior);
            let refresh = anchors | mux(rotate | lost, slot_bit, U::<4>::from(0u8));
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
            // outstanding request using its transmit nonce or interleaved receive token.
            check!(!to_c2 | (f_out & Bit::from(r_mode == 4u8) & (Bit::from(r_vn == 3u8) | Bit::from(r_vn == 4u8)) & response_mode_ok), "a sample requires a matching origin for the outstanding request");
            check!(
                !to_c2
                    | (Bit::from(r_st >= 1u8) & Bit::from(r_st <= 15u8) & !Bit::from(r_li == 3u8)),
                "a reply is used only with stratum 1..15 and no alarm"
            );
            check!(
                !(anchored & tx_pending),
                "a pending request cannot use an old TX timestamp"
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
                !send_s | !tagged | (!now.bit(15) & Bit::from(request_epoch == now.slice::<0, 16>())
                    & Bit::from(self.rx_epoch.get() == now.slice::<0, 16>())),
                "T1 and T4 must belong to the current usable clock generation"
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
            check!(!(is_chk & ignored_kod) | !(w_auth | wait_tx),
                "a kiss without a protocol action leaves the poll open");
            check!(!w_deny | Bit::from((self.server_slots.get() & slot_bit) != 0u8),
                "retire only slots matching the rejecting server");
            check!(!more_deny | Bit::from(next_denied != cs),
                "each accepted retirement advances to a distinct slot");
            check!(!((send_l4 | send_l6 | send_q4 | send_q6) & Bit::from(group != 0u8))
                | (Bit::from(group_elapsed >= ticks) & Bit::from((pending & group) == 0u8)),
                "a group under RATE cannot resolve or send before its shared interval");
            check!(!(got & host_only) | !found, "off-link polls require a router");
            check!(!(got & no_route) | (nd_retire & !send_v6), "a host cannot be retried forever");
            check!(!w_rate | Bit::from((rate_targets & slot_bit) != 0u8),
                "a RATE targets the matching server");
            cover!(w_rate & Bit::from(remaining != 0u8), "one RATE paces multiple associations");
            cover!(more_deny, "one server denies multiple associations");
            cover!(to_c2, "a reply is accepted");
            cover!(is_chk & !auth, "a reply is dropped as not authentic");
            cover!(send_s, "a Sample is sent");
            cover!(
                is_chk & auth & unusable,
                "an authentic but unusable reply is counted as a miss"
            );
            cover!(is_miss & self.kr.get(), "a RATE KoD is applied");

            with!(self <= {
                nd_waiters: nd_live & !nd_finish,
                nd_checked: (self.nd_checked.get() | answered) & !nd_leave & !recheck,
                nd_failed: nd_verdict & !nd_leave,
                nd_unreachable: nd_error,
                nd_stale: nd_busy & !nd_done & (self.nd_stale.get() | changed),
                nd_settle: mux(nd_done, U::<2>::from(3u8), self.nd_settle.get() >> 1u32),
                nd_done ? nd_active: U::<4>::from(0u8),
                send_v6 ? { nd_active: nd_group, nd_prior: slot_bit },
                // Capture once per NS. Reload through the first edge after
                // the SFD returns, even if learning already ended the command.
                // A coincident divider tick cannot shorten the guard.
                nd_held: mux(nd_flight.get(), nd_owner, U::<4>::from(0u8)),
                res_div: self.res_div.get() + Self::RES_INC,
                res0: resolution_delay(self.res0.get(), res_tick, arm0 | nd_held.bit(0)),
                res1: resolution_delay(self.res1.get(), res_tick, arm1 | nd_held.bit(1)),
                res2: resolution_delay(self.res2.get(), res_tick, arm2 | nd_held.bit(2)),
                res3: resolution_delay(self.res3.get(), res_tick, arm3 | nd_held.bit(3)),
                take_m ? { nonce_hi: Bit::Zero, token_hi: Bit::Zero, oke: Bit::Zero, token_ok: Bit::Zero },
                origin_hi ? {
                    nonce_hi: Bit::from(data == orgs.slice::<32, 32>()),
                    token_hi: xleave & Bit::from(token != 0u8) & Bit::from(data == token.slice::<32, 32>()),
                },
                origin_lo ? {
                    oke: self.nonce_hi.get() & Bit::from(data == orgs.slice::<0, 32>()),
                    token_ok: self.token_hi.get() & Bit::from(data == token.slice::<0, 32>()),
                },
                to_c2 ? m_path: Bit::One,
                send_s | stale_s | send_x | take_m ? m_path: Bit::Zero,
                pt0: pe0.slice::<0, 5>(),
                pt1: pe1.slice::<0, 5>(),
                pt2: pe2.slice::<0, 5>(),
                pt3: pe3.slice::<0, 5>(),
                t1p: now.slice::<32, 64>() + (mux(s_v6, tx_latency6.get(), tx_latency4.get()) + mux(cmac, U::<64>::from(Self::TX_ADJ), U::<64>::from(0u8))),
                last_epoch: epoch,
                !is_miss ? miss_epoch: epoch,
                rebase_pending: rebases & !mux(w_rebase, slot_bit, U::<4>::from(0u8)),
                scan_action: action_n,
                w_rebase ? rebased: self.rebased.get() | slot_bit,
                scan_ready: is_scan & !self.scan_ready.get(),
                scan_decide ? pri: !self.pri.get(),
                take_m ? {
                    st: U::<4>::from(S_RX),
                    cs: m_idx,
                    server_slots: server_slots,
                    hit: m_hit,
                    rxts: mh.rx_ts,
                    rx_epoch: mh.rx_epoch,
                    pos: U::<7>::from(0u8),
                    ext_left: U::<14>::from(0u8), ext_short: Bit::Zero, ext_bad: Bit::Zero,
                    cmac_partial: Bit::Zero,
                    cmac_rx_pos: U::<11>::from(0u8),
                    cmac_rx_len: mux(auth_meta_ok, mh.len.slice::<0, 11>(), U::<11>::from(0u8)),
                    cmac_data_len: mh.len.slice::<0, 11>() - 20u8,
                },
                do_sc ? {
                    st: sc_next,
                    cs: ix,
                    kr: Bit::Zero,
                    kd: Bit::Zero,
                },
                scan_decide & !sc_act ? sp: ix + U::<2>::from(1u8),
                take_b & Bit::from(pos < length) ? pos: mux(Bit::from(rx_length > length), length, rx_length),
                take_b & extension & !cmac ? { ext_left: ext_left, ext_short: ext_short, ext_bad: ext_bad },
                auth_take & extension & covered ? {
                    ext_left: ext_left, ext_bad: ext_bad | complement,
                },
                use_port & (send_q4 | send_q6) & allocate_port ? m_port.at(ix): new_port,
                use_port & (w_dis | w_deny) ? m_port.at(ix): U::<16>::from(0u8),
                auth_take ? cmac_rx_pos: auth_next,
                auth_take & (Bit::from(b.keep != 15u8) | b.err) ? cmac_partial: Bit::One,
                covered_take ? cmac_rx_shift: packed.slice::<0, 96>(),
                covered_take & (complete_block | final_data_word) ?
                    cmac_rx_blocks.at(auth_pos.slice::<4, 7>()): auth_block_data,
                cmac ? cmac_rx_block: self.cmac_rx_blocks.read(rx_read_index),
                auth_take & Bit::from(auth_pos == covered_len) ? cmac_wire_id: data,
                auth_take & Bit::from(auth_pos > covered_len) ?
                    cmac_wire_tag: (self.cmac_wire_tag.get() << 32u32) | data.zext::<128>(),
                tagged ? awaiting_tx: (pending & !retire) | armed,
                tagged ? tx_sampled: sampled,
                tagged ? tx_mature: mature,
                tagged ? tx_anchor: (self.tx_anchor.get() | anchors) & !reset_anchor,
                take_m ? stamp_wait: U::<5>::from(0u8),
                wait_tx ? stamp_wait: self.stamp_wait.get() + 1u8,
                is_rx | wait_tx | is_verify_done ? { rx_t1: t1s, rx_confirmed: !tx_pending },
                take_b & Bit::from(pos < 16) ? hdr: (hdr << 32u32) | data.zext::<128>(),
                take_b & Bit::from(pos >= 16) & Bit::from(pos < 24) ?
                    reference_time: (self.reference_time.get() << 32u32) | d64,
                take_b & Bit::from(pos >= 32) & Bit::from(pos < 40) ? t2: (t2 << 32u32) | d64,
                take_b & Bit::from(pos >= 40) & Bit::from(pos < 48) ? t3: (t3 << 32u32) | d64,
                rx_done ? st: mux(rx_ok, mux(cmac, U::<4>::from(S_VERIFY), U::<4>::from(S_CHK)), U::<4>::from(S_SCAN)),
                is_verify_done ? st: mux(authenticated, U::<4>::from(S_CHK), U::<4>::from(S_SCAN)),
                is_chk & !wait_tx ? {
                    kr: auth & k_rate,
                    kd: auth & k_deny,
                    st: mux(auth, mux(unusable, U::<4>::from(S_MISS), U::<4>::from(S_C2)), U::<4>::from(S_SCAN)),
                    sample_t4: measure_t4,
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
                w_deny ? server_slots: remaining,
                more_deny ? cs: next_denied,
                send_s | stale_s | (send_x & !more_deny) | cancel_poll ? st: U::<4>::from(S_SCAN),
                send_l4 | send_l6 ? st: U::<4>::from(S_LWT),
                w_dead ? st: U::<4>::from(S_MISS),
                got ? {
                    st: lwt_next,
                    mac: rmac,
                },
                send_q4 | send_q6 ? {
                    st: U::<4>::from(S_PAY),
                    k: U::<7>::from(0u8),
                    xleave_origin: mux(offer_xleave, previous_t2, U::<64>::from(0u8)),
                    xleave_receive: mux(offer_xleave, receive_token, U::<64>::from(0u8)),
                },
                send_p ? k: k + U::<7>::from(4u8),
                cmac & send_p & Bit::from(k == 0u8) ? cmac_tx_first: first_word,
                sign ? st: U::<4>::from(S_SIGN),
                aes_done ? st: mux(is_sign, U::<4>::from(S_PAY), U::<4>::from(S_VERIFY_DONE)),
                (sign | verify) ? {
                    aes_block: U::<7>::from(0u8),
                    aes_round: U::<4>::from(1u8),
                    aes_column: U::<2>::from(0u8),
                    aes_state: mux(sign, cmac_tx0, self.cmac_rx_block.get()) ^ rk0,
                },
                aes_run ? {
                    aes_column: column + U::<2>::from(1u8),
                    aes_cols: (self.aes_cols.get() << 32u32) | aes_word.zext::<96>(),
                },
                aes_run & column_last ? {
                    aes_round: mux(round_last, U::<4>::from(1u8), round + U::<4>::from(1u8)),
                    aes_state: mux(round_last & !block_last, result ^ next_block ^ rk0, result),
                },
                aes_run & block_end ? aes_block: next_index,
                w_sent ? st: U::<4>::from(S_SCAN),
                fl_we ? m_fl.at(ix): fl_wd,
                tm_we ? m_tm.at(ix): tm_wd,
                write_t1 ? m_t1.at(t1_slot): t1_value,
                send_q4 | send_q6 ? request_epoch.at(ix): epoch,
                w_t40 ? m_org.at(ix): nonce,
                xleave & w_t40 ? xleave_token.at(ix): x_receive,
                xleave & w_t40 & Bit::from(x_receive != 0u8) ?
                    xleave_attempts.at(ix): attempts + 1u8,
                xleave & (send_s | w_dis | w_rebase | w_kod) ? {
                    xleave_attempts.at(ix): U::<2>::from(0u8),
                    xleave_t2.at(ix): mux(send_s, t2, U::<64>::from(0u8)),
                },
                xleave & send_s ? {
                    xleave_t1.at(ix): reply_t1,
                    xleave_t4.at(ix): rxts,
                },
                send_s | w_dis | w_rebase | w_deny ? m_last_t3.at(ix): mux(send_s, t3, U::<64>::from(0u8)),
                // Per-slot KoD state: cleared when the slot is disabled.
                w_dis & ix0 ? { kx0: U::<4>::from(0u8), dd0: Bit::Zero },
                w_dis & ix1 ? { kx1: U::<4>::from(0u8), dd1: Bit::Zero },
                w_dis & ix2 ? { kx2: U::<4>::from(0u8), dd2: Bit::Zero },
                w_dis & ix3 ? { kx3: U::<4>::from(0u8), dd3: Bit::Zero },
                rate_prior: next_prior & !forget,
                rate_set0: mux(w_rate & rate_targets.bit(0), shared_set,
                    mux(forget.bit(0), U::<4>::from(0u8), self.rate_set0.get() & !forget)),
                rate_set1: mux(w_rate & rate_targets.bit(1), shared_set,
                    mux(forget.bit(1), U::<4>::from(0u8), self.rate_set1.get() & !forget)),
                rate_set2: mux(w_rate & rate_targets.bit(2), shared_set,
                    mux(forget.bit(2), U::<4>::from(0u8), self.rate_set2.get() & !forget)),
                rate_set3: mux(w_rate & rate_targets.bit(3), shared_set,
                    mux(forget.bit(3), U::<4>::from(0u8), self.rate_set3.get() & !forget)),
                w_rate & rate_targets.bit(0) ? kx0: enew,
                w_rate & rate_targets.bit(1) ? kx1: enew,
                w_rate & rate_targets.bit(2) ? kx2: enew,
                w_rate & rate_targets.bit(3) ? kx3: enew,
                changed | (w_rate & rate_targets.bit(0)) | Bit::from((self.rate_set0.get() & refresh) != 0u8)
                    ? rate_at0: now_t,
                changed | (w_rate & rate_targets.bit(1)) | Bit::from((self.rate_set1.get() & refresh) != 0u8)
                    ? rate_at1: now_t,
                changed | (w_rate & rate_targets.bit(2)) | Bit::from((self.rate_set2.get() & refresh) != 0u8)
                    ? rate_at2: now_t,
                changed | (w_rate & rate_targets.bit(3)) | Bit::from((self.rate_set3.get() & refresh) != 0u8)
                    ? rate_at3: now_t,
                w_deny & ix0 ? dd0: Bit::One,
                w_deny & ix1 ? dd1: Bit::One,
                w_deny & ix2 ? dd2: Bit::One,
                w_deny & ix3 ? dd3: Bit::One,
            });
        }
    }
}
