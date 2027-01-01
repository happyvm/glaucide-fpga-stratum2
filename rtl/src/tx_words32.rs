// SPDX-License-Identifier: Apache-2.0
//! Committed 32-bit transmit frame store. Data is 32 bits plus keep[3:0]
//! and last, with the original Gray-pointer/commit and timestamp handshakes.
//! Pointers and occupancy count beats, not bytes. No frame is released before
//! its last beat has been committed; an err terminator rewinds the writer.
//! The 15-cycle resolution guard includes the last beat's four bytes in the
//! MII unpacker and its registered output channels. SFD capture is independent
//! of payload packing. The physical MII remains a byte interface.
use crate::clocks::ClkTx;
use crate::stream32::{word_bytes, word_keep, word_keep_valid, FrameWord32};
use txhdl::comp::{join2, mux, Clock, DefaultClock, In, Mem, Out, Reg, Rx, Tx, Unit};
use txhdl::types::{Bit, U};
use txhdl::{assume, check, cover, lower, with, Trace, Transaction, Value};

/// One transaction per successful frame. The type bit travels through the
/// same FIFO as the stamp so client nonces never alias server T2 cookies.
#[derive(Transaction, Value, Clone, Copy, Default, Debug)]
pub struct TxCompletion {
    pub client: Bit,
    /// High bit selects the authenticated partition. The low ten bits
    /// identify the key slot or the folded destination IP of a reply.
    pub slot: U<11>,
    pub cookie: U<64>,
    pub stamp: U<64>,
}

/// Hash the XOR of all 16-bit words in the destination address. Keep
/// consecutive IPv4 hosts separate. The full IP is checked on lookup.
#[lower]
pub fn plain_slot(fold: U<16>, ipv6: Bit) -> U<11> {
    let salt = mux(ipv6, U::<10>::from(0x2d5u16), U::<10>::from(0u8));
    (fold.slice::<0, 10>() ^ fold.slice::<10, 6>().zext::<10>() ^ salt).zext::<11>()
}

#[lower]
pub fn peer_slot(ip: U<128>, ipv6: Bit) -> U<11> {
    let v4 = ip.slice::<0, 16>() ^ ip.slice::<16, 16>();
    let high = ip.slice::<32, 16>() ^ ip.slice::<48, 16>() ^ ip.slice::<64, 16>()
        ^ ip.slice::<80, 16>() ^ ip.slice::<96, 16>() ^ ip.slice::<112, 16>();
    plain_slot(v4 ^ mux(ipv6, high, U::<16>::from(0u8)), ipv6)
}

/// The registered strobe is taken a 40 ns TX period after launch.
/// Two 100 MHz synchronizer stages add another 20 ns before capture.
pub const TX_STAMP_BIAS_NS: u64 = 60;
/// [`TX_STAMP_BIAS_NS`] in NTP units (2^-32 s), rounded.
pub const TX_STAMP_BIAS: u64 = ((TX_STAMP_BIAS_NS << 32) + 500_000_000) / 1_000_000_000;
/// With the launch strobe the synchronizer delay is the only fixed term.
pub const TX_LAUNCH_BIAS_NS: u64 = 20;
pub const TX_LAUNCH_BIAS: u64 = ((TX_LAUNCH_BIAS_NS << 32) + 500_000_000) / 1_000_000_000;
/// `ClkTx` cycles after the SFD and the release of `last` before a frame
/// is declared sent (an `underrun` pulse of the frame comes earlier).
pub const RESOLVE_WAIT: u8 = 15;
/// Split profile only. Include delayed commits for 4 us after TX resumes.
/// The longest unstalled path observed from T3 through CMAC to commit is
/// 3.54 us. Backpressure before commit can still exceed this budget.
pub const TX_RECOVERY_CYCLES: u16 = 400;
/// At 100 MHz allow up to 80 ns of cumulative MII delay. This is a
/// cadence threshold, not an absolute error bound on the predicted T3.
pub const TX_LAG_LIMIT: u8 = 9;
/// Whole NTP units within 100 ns of the captured SFD.
pub const TX_ERROR_LIMIT: u64 = (100u64 << 32) / 1_000_000_000;

/// The transmit path, generic over the memory size (`ADDR`, `DEPTH =
/// 1 << ADDR`, `PTRS = ADDR + 1`, all stated because const expressions
/// need nightly) and the two clocks, `S` (`clk_sys`) and `C` (`ClkTx`),
/// so that the tests can choose their periods and phases. The design uses
/// [`TxPath`].
#[derive(Trace)]
pub struct TxWords32G<
    const ADDR: usize, const DEPTH: usize, const PTRS: usize, S: Clock, C: Clock,
    const TAGGED: bool = false, const LAUNCH_SFD: bool = false,
>
{
    /// `{data[31:0], byte_count_minus_one[1:0], last}` fits a 1024x36 BRAM.
    /// One write port (`clk_sys`), one synchronous read port (`ClkTx`);
    /// the other reads only feed the formal checks and are pruned.
    #[ram_style("block")]
    pub mem: Mem<U<35>, DEPTH, S>,
    /// Proof-only last-bit witness. All its reads feed checks and synthesis
    /// removes it. Keeping these reads off mem preserves its two BRAM ports.
    #[distributed]
    pub last_shadow: Mem<U<1>, DEPTH, S>,
    // ---- clk_sys ----
    pub wptr: Reg<U<PTRS>, S>,
    pub cptr: Reg<U<PTRS>, S>,
    /// Copy of `cptr` offered to the ClkTx side, stable during a handshake.
    pub cx: Reg<U<PTRS>, S>,
    pub hreq: Reg<Bit, S>,
    #[async_reg]
    pub ha1: Reg<Bit, S>,
    #[async_reg]
    pub ha2: Reg<Bit, S>,
    #[async_reg]
    pub rg1: Reg<U<PTRS>, S>,
    #[async_reg]
    pub rg2: Reg<U<PTRS>, S>,
    /// `rg2` back to binary, registered.
    pub rb: Reg<U<PTRS>, S>,
    #[async_reg]
    pub sf1: Reg<Bit, S>,
    #[async_reg]
    pub sf2: Reg<Bit, S>,
    pub sf3: Reg<Bit, S>,
    #[async_reg]
    pub ok1: Reg<Bit, S>,
    #[async_reg]
    pub ok2: Reg<Bit, S>,
    pub ok3: Reg<Bit, S>,
    #[async_reg]
    pub bd1: Reg<Bit, S>,
    #[async_reg]
    pub bd2: Reg<Bit, S>,
    pub bd3: Reg<Bit, S>,
    pub cap: Reg<U<64>, S>,
    pub stamp: Reg<U<64>, S>,
    pub pend: Reg<Bit, S>,
    pub ack: Reg<Bit, S>,
    /// Optional FIFO of {client flag, cache slot, request nonce or reply T2}, one per committed frame.
    #[distributed]
    pub cookies: Mem<U<76>, 64, S>,
    pub cookie_wr: Reg<U<7>, S>,
    pub cookie_rd: Reg<U<7>, S>,
    pub cookie_head: Reg<U<76>, S>,
    /// NTP server reply (excluding RATE). T2 and slot may both be zero.
    #[distributed]
    pub replies: Mem<U<1>, 64, S>,
    // One extra bit per committed frame. Keep the NS marker separate
    // from the NTP timestamp and from the stale-reply mute policy.
    pub nd_header: Reg<Bit, S>,
    pub nd_short: Reg<Bit, S>,
    pub nd_type: Reg<Bit, S>,
    #[distributed]
    pub solicitations: Mem<U<1>, 64, S>,
    pub nd_toggle: Reg<Bit, S>,
    /// Observe the TX clock even when no frames are being sent.
    #[async_reg]
    pub phase1: Reg<U<2>, S>,
    #[async_reg]
    pub phase2: Reg<U<2>, S>,
    pub phase3: Reg<U<2>, S>,
    pub quiet: Reg<U<3>, S>,
    /// Signed drift modulo 2^18. Compare two values at the same point
    /// in a TX period, before accounting for that period's final edge.
    pub lag: Reg<U<18>, S>,
    pub last_tick_lag: Reg<U<18>, S>,
    pub start_lag: Reg<U<18>, S>,
    #[distributed]
    pub baseline: Mem<U<18>, 64, S>,
    pub lag_head: Reg<U<18>, S>,
    /// The transmitted T3 is independent of the T2 used for the cache.
    pub t3_hi: Reg<U<16>, S>,
    pub t3_mid: Reg<U<32>, S>,
    pub t3_lo: Reg<U<16>, S>,
    #[distributed]
    pub targets: Mem<U<65>, 64, S>,
    pub target_head: Reg<U<65>, S>,
    pub recovery: Reg<U<9>, S>,
    /// Entries committed through the last TX stoppage and recovery.
    /// Includes non-NTP entries which must still be sent normally.
    pub stale: Reg<U<7>, S>,
    pub launched: Reg<Bit, S>,
    pub expire: Reg<Bit, S>,
    // The unaligned timestamp occupies the low half, a whole word and
    // the high half of three consecutive beats, respectively.
    pub cookie_hi: Reg<U<16>, S>,
    pub cookie_mid: Reg<U<32>, S>,
    pub cookie_lo: Reg<U<16>, S>,
    pub word_pos: Reg<U<5>, S>,
    pub ip4: Reg<Bit, S>,
    pub ip6: Reg<Bit, S>,
    pub udp: Reg<Bit, S>,
    pub ntp_source: Reg<Bit, S>,
    pub ntp_destination: Reg<Bit, S>,
    pub dst_fold: Reg<U<16>, S>,
    pub signed_reply: Reg<Bit, S>,
    pub reply_slot: Reg<U<11>, S>,
    pub ntp_request: Reg<Bit, S>,
    pub ntp_reply: Reg<Bit, S>,
    pub completed_cookie: Reg<U<76>, S>,
    // ---- ClkTx ----
    /// A single bit changes per edge. A single-bit toggle would alias
    /// two TX edges per system cycle in the accelerated load fixtures.
    pub phase: Reg<U<2>, C>,
    #[async_reg]
    pub cancel1: Reg<Bit, C>,
    #[async_reg]
    pub cancel2: Reg<Bit, C>,
    pub rptr: Reg<U<PTRS>, C>,
    pub readq: Reg<U<35>, C>,
    pub read_valid: Reg<Bit, C>,
    pub rgray: Reg<U<PTRS>, C>,
    pub cpt: Reg<U<PTRS>, C>,
    #[async_reg]
    pub hq1: Reg<Bit, C>,
    #[async_reg]
    pub hq2: Reg<Bit, C>,
    pub hq3: Reg<Bit, C>,
    #[async_reg]
    pub ak1: Reg<Bit, C>,
    #[async_reg]
    pub ak2: Reg<Bit, C>,
    /// Inside a frame: its first byte released, its last not yet.
    pub busy: Reg<Bit, C>,
    /// A released frame not yet resolved (ok or bad).
    pub unres: Reg<Bit, C>,
    pub sfd_seen: Reg<Bit, C>,
    pub sent_last: Reg<Bit, C>,
    pub win: Reg<U<4>, C>,
    pub t_sfd: Reg<Bit, C>,
    pub t_ok: Reg<Bit, C>,
    pub t_bad: Reg<Bit, C>,
    // ---- ghosts (checks only) ----
    /// Frames released (first byte sent), ok, bad: ClkTx.
    pub g_rel: Reg<U<8>, C>,
    pub g_ok: Reg<U<8>, C>,
    pub g_bad: Reg<U<8>, C>,
    /// Stamps sent: clk_sys.
    pub g_st: Reg<U<8>, S>,
    /// Bytes accepted in the current (uncommitted) frame: clk_sys.
    pub g_open: Reg<U<PTRS>, S>,
}

/// The wide transmit store: 1024 beats, up to 4096 payload bytes.
pub type TxWords32 = TxWords32G<10, 1024, 11, DefaultClock, ClkTx>;
/// The same logic with a 16-byte memory, for the formal proof.
pub type TxWords32Formal = TxWords32G<4, 16, 5, DefaultClock, ClkTx>;

impl<
        const A: usize, const D: usize, const P: usize, S: Clock, C: Clock,
        const TAGGED: bool, const LAUNCH_SFD: bool,
    > Default
    for TxWords32G<A, D, P, S, C, TAGGED, LAUNCH_SFD>
{
    fn default() -> Self {
        TxWords32G {
            mem: Mem::default(),
            last_shadow: Mem::default(),
            wptr: Reg::default(),
            cptr: Reg::default(),
            cx: Reg::default(),
            hreq: Reg::default(),
            ha1: Reg::default(),
            ha2: Reg::default(),
            rg1: Reg::default(),
            rg2: Reg::default(),
            rb: Reg::default(),
            sf1: Reg::default(),
            sf2: Reg::default(),
            sf3: Reg::default(),
            ok1: Reg::default(),
            ok2: Reg::default(),
            ok3: Reg::default(),
            bd1: Reg::default(),
            bd2: Reg::default(),
            bd3: Reg::default(),
            cap: Reg::default(),
            stamp: Reg::default(),
            pend: Reg::default(),
            ack: Reg::default(),
            cookies: Mem::default(),
            cookie_wr: Reg::default(),
            cookie_rd: Reg::default(),
            cookie_head: Reg::default(),
            replies: Mem::default(),
            nd_header: Reg::default(),
            nd_short: Reg::default(),
            nd_type: Reg::default(),
            solicitations: Mem::default(),
            nd_toggle: Reg::default(),
            phase1: Reg::default(),
            phase2: Reg::default(),
            phase3: Reg::default(),
            quiet: Reg::default(),
            lag: Reg::default(),
            last_tick_lag: Reg::default(),
            start_lag: Reg::default(),
            baseline: Mem::default(),
            lag_head: Reg::default(),
            t3_hi: Reg::default(),
            t3_mid: Reg::default(),
            t3_lo: Reg::default(),
            targets: Mem::default(),
            target_head: Reg::default(),
            recovery: Reg::default(),
            stale: Reg::default(),
            launched: Reg::default(),
            expire: Reg::default(),
            phase: Reg::default(),
            cancel1: Reg::default(),
            cancel2: Reg::default(),
            cookie_hi: Reg::default(),
            cookie_mid: Reg::default(),
            cookie_lo: Reg::default(),
            word_pos: Reg::default(),
            ip4: Reg::default(),
            ip6: Reg::default(),
            udp: Reg::default(),
            ntp_source: Reg::default(),
            ntp_destination: Reg::default(),
            dst_fold: Reg::default(),
            signed_reply: Reg::default(),
            reply_slot: Reg::default(),
            ntp_request: Reg::default(),
            ntp_reply: Reg::default(),
            completed_cookie: Reg::default(),
            rptr: Reg::default(),
            readq: Reg::default(),
            read_valid: Reg::default(),
            rgray: Reg::default(),
            cpt: Reg::default(),
            hq1: Reg::default(),
            hq2: Reg::default(),
            hq3: Reg::default(),
            ak1: Reg::default(),
            ak2: Reg::default(),
            busy: Reg::default(),
            unres: Reg::default(),
            sfd_seen: Reg::default(),
            sent_last: Reg::default(),
            win: Reg::default(),
            t_sfd: Reg::default(),
            t_ok: Reg::default(),
            t_bad: Reg::default(),
            g_rel: Reg::default(),
            g_ok: Reg::default(),
            g_bad: Reg::default(),
            g_st: Reg::default(),
            g_open: Reg::default(),
        }
    }
}

#[lower]
impl<
        const A: usize, const D: usize, const P: usize, S: Clock, C: Clock,
        const TAGGED: bool, const LAUNCH_SFD: bool,
    >
    Unit<
        (Rx<FrameWord32, S>, In<U<96>, S>, In<Bit, C>, In<Bit, C>),
        (Tx<TxCompletion, S>, Tx<FrameWord32, C>, Out<Bit, C>, Out<Bit, S>),
    > for TxWords32G<A, D, P, S, C, TAGGED, LAUNCH_SFD>
{
    async fn run(
        &mut self,
        (frames, time, sfd, underrun): (Rx<FrameWord32, S>, In<U<96>, S>, In<Bit, C>, In<Bit, C>),
        (stamps, tx_frames, mute, nd_sfd): (Tx<TxCompletion, S>, Tx<FrameWord32, C>, Out<Bit, C>, Out<Bit, S>),
    ) {
        join2(
            // ---------------- clk_sys ----------------
            async {
                loop {
                    S::rising().await;
                    let wptr = self.wptr.get();
                    let cptr = self.cptr.get();
                    let cx = self.cx.get();
                    let hreq = self.hreq.get();
                    let g = self.rg2.get();
                    // The read pointer as seen here, back to binary (`rb`
                    // registers it; `rs` is the registered value).
                    let rs_n = g
                        ^ (g >> 1u32)
                        ^ (g >> 2u32)
                        ^ (g >> 3u32)
                        ^ (g >> 4u32)
                        ^ (g >> 5u32)
                        ^ (g >> 6u32)
                        ^ (g >> 7u32)
                        ^ (g >> 8u32)
                        ^ (g >> 9u32)
                        ^ (g >> 10u32)
                        ^ (g >> 11u32)
                        ^ (g >> 12u32)
                        ^ (g >> 13u32)
                        ^ (g >> 14u32)
                        ^ (g >> 15u32);
                    let rs = self.rb.get();
                    let used = wptr - rs;
                    // Power-of-two rings with one wrap bit are full at
                    // equal addresses and opposite wrap bits.
                    let full = Bit::from((wptr ^ rs) == D);

                    // Input: an aborted last is taken even when full (it
                    // writes nothing).
                    let b = frames.head();
                    let bv = Bit::from(frames.peek().is_some());
                    let abort_in = b.last & b.err;
                    let tagged = Bit::from(TAGGED);
                    let cookie_wr = self.cookie_wr.get();
                    let cookie_rd = self.cookie_rd.get();
                    let cookie_full = Bit::from((cookie_wr ^ cookie_rd) == 64u8);
                    let cookie_room = !tagged | !b.last | !cookie_full;
                    let take = bv & ((!full & cookie_room) | abort_in);
                    assume!(!take | word_keep_valid(b.keep), "FrameWord32: keep is contiguous and nonempty");
                    assume!(!take | b.last | Bit::from(b.keep == 15u8), "FrameWord32: partial only with last");
                    assume!(!take | !b.err | b.last, "FrameWord32: err only with last");
                    check!(!take | Bit::from(b.keep == 8u8) | Bit::from(b.keep == 12u8)
                        | Bit::from(b.keep == 14u8) | Bit::from(b.keep == 15u8),
                        "accepted beat has contiguous nonempty keep");
                    check!(!take | b.last | Bit::from(b.keep == 15u8),
                        "only the final beat can be partial");
                    check!(!take | !b.err | b.last, "err only accompanies last");
                    let _ = frames.recv_if((!full & cookie_room) | abort_in);
                    let wr = take & !abort_in;
                    let commit = wr & b.last;
                    let rewind = take & abort_in;
                    let wptr1 = wptr + 1;

                    // Only the locally generated fixed IPv4/IPv6 UDP header
                    // layouts can supply a cookie. All other frames enqueue
                    // zero so completions stay in exactly the commit order.
                    let pos = self.word_pos.get();
                    let ip4 = self.ip4.get();
                    let ip6 = self.ip6.get();
                    let cookie = self.cookie_hi.get().concat::<32,48>(self.cookie_mid.get())
                        .concat::<16,64>(self.cookie_lo.get());
                    // Mode 4 returns T2 (bytes 32..39). For mode 3 the
                    // identity is the full transmit nonce (bytes 40..47).
                    // Both start two bytes into an Ethernet word.
                    let client = self.ntp_request.get();
                    let first = mux(ip6, U::<5>::from(23u8), U::<5>::from(18u8))
                        + mux(client, U::<5>::from(2u8), U::<5>::from(0u8));
                    let cookie_hi = Bit::from(pos == first);
                    let cookie_mid = Bit::from(pos == first + 1u8);
                    let cookie_lo = Bit::from(pos == first + 2u8);
                    let ntp = self.udp.get()
                        & ((client & self.ntp_destination.get())
                            | (self.ntp_reply.get() & self.ntp_source.get()))
                        & Bit::from(pos > first + 2u8);
                    // IP destination starts at byte 30 (v4) or 38 (v6).
                    let addr_first = (ip4 & Bit::from(pos == 7u8)) | (ip6 & Bit::from(pos == 9u8));
                    let addr_mid = ip6 & Bit::from(pos >= 10u8) & Bit::from(pos <= 12u8);
                    let addr_end = (ip4 & Bit::from(pos == 8u8)) | (ip6 & Bit::from(pos == 13u8));
                    let length_word = (ip4 & Bit::from(pos == 9u8)) | (ip6 & Bit::from(pos == 14u8));
                    // A fixed 68-byte NTP reply carries the key ID at
                    // bytes 48..51. Its low half starts on a word boundary.
                    let id_word = (ip4 & Bit::from(pos == 23u8)) | (ip6 & Bit::from(pos == 28u8));
                    let lo = b.data.slice::<0, 16>();
                    let hi = b.data.slice::<16, 16>();
                    let fold = self.dst_fold.get();
                    let key_slot = hi.slice::<0,10>() - 1u8;
                    let prefix = client.zext::<1>().concat::<11,12>(self.reply_slot.get());
                    let cookie_data = mux(ntp, prefix.concat::<64,76>(cookie), U::<76>::from(0u8));
                    let queued_cookie = if TAGGED {
                        self.cookies.read(cookie_rd.slice::<0, 6>())
                    } else {
                        U::<76>::from(0u8)
                    };

                    // Handshake of the committed pointer.
                    let hs_idle = Bit::from(self.ha2.get() == hreq);
                    let offer = hs_idle & Bit::from(cx != cptr);

                    // Timestamp events.
                    let sfd_e = self.sf2.get() ^ self.sf3.get();
                    // The cookie head is held through SFD until retirement.
                    // A fixed-layout NS is 14 + 40 + 32 + 4 bytes including FCS.
                    // A DAD solicitation has no link-layer option. Match both
                    // the IPv6 payload length and the actual final word.
                    let nd_last = mux(self.nd_short.get(), U::<5>::from(20u8), U::<5>::from(22u8));
                    let nd_frame = self.nd_type.get() & Bit::from(pos == nd_last) & Bit::from(b.keep == 12u8);
                    let nd_head = self.solicitations.read(cookie_rd.slice::<0, 6>()).bit(0);
                    let nd_start = tagged & sfd_e & nd_head & Bit::from(cookie_wr != cookie_rd);
                    nd_sfd.set(self.nd_toggle.get());
                    let ok_e = self.ok2.get() ^ self.ok3.get();
                    let bad_e = self.bd2.get() ^ self.bd3.get();
                    // At 100/25 MHz a transition normally arrives every four
                    // system edges. Eight consecutive missing samples mark
                    // the committed prefix, including commits during a stop.
                    // The launched head remains valid if TX stops after SFD.
                    let watch = if TAGGED && LAUNCH_SFD { Bit::One } else { Bit::Zero };
                    let tick = Bit::from(self.phase2.get() != self.phase3.get());
                    let quiet = self.quiet.get();
                    let gap = watch & !tick & Bit::from(quiet == 7u8);
                    let recovery = self.recovery.get();
                    let recovering = Bit::from(recovery != 0u8);
                    let quarantine = gap | recovering;
                    let retire = ok_e | bad_e;
                    let depth = cookie_wr - cookie_rd;
                    let stale = self.stale.get();
                    let pending = Bit::from(stale != 0u8);
                    let reply = self.replies.read(cookie_rd.slice::<0, 6>()).bit(0);
                    // Integrate SYS cycles minus four per TX edge. A short
                    // and a long interval cancel, even across counter wrap.
                    // A long stop has its own quarantine, so freeze at gap.
                    let lag = self.lag.get();
                    let anchor = mux(tick, lag, self.last_tick_lag.get());
                    let drift = lag - self.lag_head.get();
                    let late = !drift.bit(17) & Bit::from(drift >= TX_LAG_LIMIT);
                    // SFD and phase traverse matching synchronizers. Decide
                    // once at that edge, never during the payload.
                    let timestamp = self.t3_hi.get().concat::<32,48>(self.t3_mid.get())
                        .concat::<16,64>(self.t3_lo.get());
                    let classic = ntp & !client & Bit::from(b.keep == 12u8) & lo.bit(0);
                    // Prepare the lower edge including synchronizer bias.
                    // Subtraction modulo 2^64 also covers an era boundary.
                    let lower = timestamp - U::<64>::from(TX_ERROR_LIMIT - TX_LAUNCH_BIAS);
                    let target = self.target_head.get();
                    let elapsed = time.get().slice::<32,64>() - target.slice::<0,64>();
                    let outside = Bit::from(elapsed > 2 * TX_ERROR_LIMIT);
                    let missed = mux(target.bit(64), outside, late);
                    let reject = watch & (pending | (sfd_e & missed)) & reply & !self.launched.get();
                    check!(!watch | Bit::from(stale <= depth), "expiry stays within committed cookies");
                    check!(!watch | !self.expire.get() | ((pending | self.launched.get()) & reply),
                        "only a quarantined or launched NTP response can be cancelled");
                    check!(full == Bit::from(used == D), "TX wrap comparison matches occupancy");
                    check!(!tagged | Bit::from(cookie_full == Bit::from(cookie_wr - cookie_rd == 64u8)),
                        "cookie wrap comparison matches occupancy");
                    check!(!tagged | Bit::from(cookie_wr - cookie_rd <= 64u8),
                        "one cookie entry per committed tagged-store frame");
                    check!(!tagged | !(ok_e | bad_e) | Bit::from(cookie_wr != cookie_rd),
                        "completion retires a committed cookie");
                    let bias = if LAUNCH_SFD {
                        U::<64>::from(TX_LAUNCH_BIAS)
                    } else {
                        U::<64>::from(TX_STAMP_BIAS)
                    };
                    let now = time.get().slice::<32, 64>() - bias;
                    let capv = mux(sfd_e, now, self.cap.get());
                    let pend = self.pend.get();
                    let send = pend & stamps.ready();
                    if send.to_bool() {
                        let tag = self.completed_cookie.get();
                        stamps.send(TxCompletion {
                            client: tag.bit(75),
                            slot: tag.slice::<64,11>(),
                            cookie: tag.slice::<0, 64>(),
                            stamp: self.stamp.get(),
                        });
                    }

                    // ---- properties (clk_sys) ----
                    let rp = self.rptr.get();
                    let open = self.g_open.get();
                    let m_cp = self.last_shadow.read((cptr - 1).slice::<0, A>());
                    let m_cx = self.last_shadow.read((cx - 1).slice::<0, A>());
                    check!(used <= D, "occupancy seen by the writer never exceeds the memory");
                    check!(rp - rs <= used, "the synchronised read pointer lags the real one");
                    check!(wptr - rp <= D, "never more unread bytes than the memory holds");
                    check!(wptr - cptr == open, "bytes past the commit point are exactly the open frame");
                    check!(cptr - rp <= wptr - rp, "the commit point is between read and write pointers");
                    if wr.to_bool() {
                        check!(wptr - rp < D, "a write never lands on an unread byte");
                    }
                    if Bit::from(cptr != rp).to_bool() {
                        check!(
                            m_cp.bit(0).to_bool(),
                            "the byte before the commit point is a frame's last"
                        );
                    }
                    if Bit::from(cx != rp).to_bool() {
                        check!(
                            m_cx.bit(0).to_bool(),
                            "the offered commit point ends a frame"
                        );
                    }
                    check!(cx - rp <= cptr - rp, "the offered commit point is at or behind the commit point");
                    // Event chains: one transition at most in flight.
                    let par = self.t_ok.get() ^ self.t_bad.get();
                    let ok_fl = self.t_ok.get() ^ self.ok3.get();
                    let bad_fl = self.t_bad.get() ^ self.bd3.get();
                    check!(
                        (self.t_ok.get() ^ self.ok1.get()).zext::<2>()
                            + (self.ok1.get() ^ self.ok2.get()).zext::<2>()
                            + (self.ok2.get() ^ self.ok3.get()).zext::<2>()
                            <= 1,
                        "ok toggle: one change at most in the synchroniser"
                    );
                    check!(
                        (self.t_bad.get() ^ self.bd1.get()).zext::<2>()
                            + (self.bd1.get() ^ self.bd2.get()).zext::<2>()
                            + (self.bd2.get() ^ self.bd3.get()).zext::<2>()
                            <= 1,
                        "bad toggle: one change at most in the synchroniser"
                    );
                    check!(
                        (self.t_sfd.get() ^ self.sf1.get()).zext::<2>()
                            + (self.sf1.get() ^ self.sf2.get()).zext::<2>()
                            + (self.sf2.get() ^ self.sf3.get()).zext::<2>()
                            <= 1,
                        "sfd toggle: one change at most in the synchroniser"
                    );
                    check!(
                        (self.ack.get() ^ self.ak1.get()).zext::<2>()
                            + (self.ak1.get() ^ self.ak2.get()).zext::<2>()
                            <= 1,
                        "ack toggle: one change at most in the synchroniser"
                    );
                    check!(
                        ok_fl.zext::<2>() + bad_fl.zext::<2>() + pend.zext::<2>() <= 1,
                        "one resolved frame at most awaits its acknowledgement"
                    );
                    check!(
                        (par ^ self.ack.get()) == (ok_fl | bad_fl | pend),
                        "every resolution is acknowledged once"
                    );
                    check!(
                        self.g_st.get() + pend.zext::<8>() + ok_fl.zext::<8>() == self.g_ok.get(),
                        "one stamp per frame that went out complete, none for the others"
                    );
                    cover!(full & bv, "back-pressure: the buffer is full");
                    cover!(rewind & Bit::from(open != 0), "an aborted frame is dropped");
                    cover!(send, "a stamp is delivered");
                    cover!(send & Bit::from(self.g_st.get() == 1), "two stamps are delivered");

                    with!(self <= {
                        wr ? mem.at(wptr.slice::<0, A>()): (b.data.zext::<35>() << 3u32) | ((word_bytes(b.keep)-U::<3>::from(1u8)).slice::<0,2>().zext::<35>() << 1u32) | b.last.zext::<35>(),
                        wr ? last_shadow.at(wptr.slice::<0,A>()): b.last.zext::<1>(),
                        wr ? { wptr: wptr1, g_open: open + 1 },
                        commit ? { cptr: wptr1, g_open: 0 },
                        rewind ? { wptr: cptr, g_open: 0 },
                        offer ? { cx: cptr, hreq: !hreq },
                        Bit::One ? {
                            ha1: self.hq3.get(),
                            ha2: self.ha1.get(),
                            rg1: self.rgray.get(),
                            rg2: self.rg1.get(),
                            rb: rs_n,
                            sf1: self.t_sfd.get(),
                            sf2: self.sf1.get(),
                            sf3: self.sf2.get(),
                            ok1: self.t_ok.get(),
                            ok2: self.ok1.get(),
                            ok3: self.ok2.get(),
                            bd1: self.t_bad.get(),
                            bd2: self.bd1.get(),
                            bd3: self.bd2.get(),
                        },
                        sfd_e ? cap: now,
                        nd_start ? nd_toggle: !self.nd_toggle.get(),
                        watch ? {
                            phase1: self.phase.get(),
                            phase2: self.phase1.get(),
                            phase3: self.phase2.get(),
                        },
                        watch & tick ? quiet: 0,
                        watch & !tick & !gap ? quiet: quiet + 1u8,
                        watch & tick ? { lag: lag - 3u8, last_tick_lag: lag },
                        watch & !tick & !gap ? lag: lag + 1u8,
                        // Anchor at the first accepted word. Aborted frames
                        // consume no slot and the next first word replaces it.
                        watch & wr & Bit::from(pos == 0u8) ? start_lag: anchor,
                        watch & commit ? baseline.at(cookie_wr.slice::<0,6>()):
                            mux(Bit::from(pos == 0u8), anchor, self.start_lag.get()),
                        watch ? lag_head: self.baseline.read(cookie_rd.slice::<0,6>()),
                        watch & wr & Bit::from(pos == first + 2u8) ? t3_hi: lo,
                        watch & wr & Bit::from(pos == first + 3u8) ? t3_mid: b.data,
                        watch & wr & Bit::from(pos == first + 4u8) ? t3_lo: hi,
                        watch & commit ? targets.at(cookie_wr.slice::<0,6>()):
                            classic.zext::<1>().concat::<64,65>(lower),
                        watch ? target_head: self.targets.read(cookie_rd.slice::<0,6>()),
                        // T3 may already be frozen while the CMAC and FCS
                        // are still pending. Include such delayed commits.
                        gap ? recovery: TX_RECOVERY_CYCLES,
                        !gap & recovering ? recovery: recovery - 1u8,
                        // Snapshot and retirement can share an edge.
                        quarantine ? stale: depth + commit.zext::<7>() - retire.zext::<7>(),
                        !quarantine & pending & retire ? stale: stale - 1u8,
                        watch & commit ? replies.at(cookie_wr.slice::<0,6>()): (ntp & !client).zext::<1>(),
                        watch & sfd_e ? launched: Bit::One,
                        reject ? expire: Bit::One,
                        retire ? { launched: Bit::Zero, expire: Bit::Zero },
                        tagged ? cookie_head: queued_cookie,
                        tagged & wr & !b.last & Bit::from(pos < 29u8) ? word_pos: pos + 1u8,
                        tagged & wr & Bit::from(pos == 3u8) ? {
                            ip4: Bit::from(b.data.slice::<16,16>() == 0x0800u16),
                            ip6: Bit::from(b.data.slice::<16,16>() == 0x86ddu16),
                        },
                        // IPv6, 24-byte DAD or 32-byte NS, ICMPv6, hop limit 255, code 0.
                        tagged & wr & Bit::from(pos == 4u8) ? {
                            nd_header: ip6 & (Bit::from(lo == 32u8) | Bit::from(lo == 24u8)),
                            nd_short: Bit::from(lo == 24u8),
                        },
                        tagged & wr & Bit::from(pos == 5u8) ? nd_header:
                            self.nd_header.get() & Bit::from(hi == 0x3affu16),
                        tagged & wr & Bit::from(pos == 13u8) ? nd_type:
                            self.nd_header.get() & Bit::from(lo == 0x8700u16),
                        tagged & wr & Bit::from(pos == 5u8) ? udp:
                            (ip4 & Bit::from(b.data.slice::<0,8>() == 17u8))
                            | (ip6 & Bit::from(b.data.slice::<24,8>() == 17u8)),
                        tagged & wr & addr_first ? dst_fold: lo,
                        tagged & wr & addr_mid ? dst_fold: fold ^ hi ^ lo,
                        tagged & wr & addr_end ? {
                            ntp_source: Bit::from(lo == 123u16),
                            reply_slot: plain_slot(fold ^ hi, ip6),
                        },
                        tagged & wr & length_word ? {
                            ntp_destination: Bit::from(hi == 123u16),
                            signed_reply: Bit::from(lo == 76u16),
                        },
                        tagged & wr & id_word & self.signed_reply.get() & self.ntp_reply.get() ?
                            reply_slot: key_slot.zext::<11>() | U::<11>::from(1024u16),
                        tagged & wr & ((ip4 & Bit::from(pos == 10u8)) | (ip6 & Bit::from(pos == 15u8))) ?
                            {
                                ntp_request: Bit::from(b.data.slice::<8,3>() == 3u8),
                                ntp_reply: Bit::from(b.data.slice::<8,3>() == 4u8) & Bit::from(b.data.slice::<0,8>() != 0u8),
                            },
                        // A stalled beat rewrites the same slice. Only wr
                        // advances pos, and ntp requires all three beats
                        // before a later commit can publish this cookie.
                        tagged & bv & cookie_hi ? cookie_hi: lo,
                        tagged & bv & cookie_mid ? cookie_mid: b.data,
                        tagged & bv & cookie_lo ? cookie_lo: hi,
                        tagged & commit ? {
                            solicitations.at(cookie_wr.slice::<0,6>()): nd_frame.zext::<1>(),
                            cookies.at(cookie_wr.slice::<0,6>()): cookie_data,
                            cookie_wr: cookie_wr + 1u8,
                        },
                        tagged & (commit | rewind) ? {
                            nd_header: Bit::Zero, nd_short: Bit::Zero, nd_type: Bit::Zero,
                            word_pos: 0, ip4: Bit::Zero, ip6: Bit::Zero,
                            udp: Bit::Zero, ntp_source: Bit::Zero, ntp_destination: Bit::Zero,
                            ntp_request: Bit::Zero, ntp_reply: Bit::Zero,
                        },
                        tagged & (ok_e | bad_e) ? cookie_rd: cookie_rd + 1u8,
                        ok_e ? { pend: Bit::One, stamp: capv, completed_cookie: self.cookie_head.get() },
                        send ? { pend: Bit::Zero, ack: !self.ack.get(), g_st: self.g_st.get() + 1 },
                        bad_e ? ack: !self.ack.get(),
                    });
                }
            },
            // ---------------- ClkTx ----------------
            async {
                loop {
                    C::rising().await;
                    let rp = self.rptr.get();
                    let cpt = self.cpt.get();
                    let busy = self.busy.get();
                    let unres = self.unres.get();
                    let seen = self.sfd_seen.get();
                    let slast = self.sent_last.get();
                    let win = self.win.get();
                    let par = self.t_ok.get() ^ self.t_bad.get();

                    // Committed pointer handshake.
                    let hq_e = self.hq2.get() ^ self.hq3.get();

                    // Release.
                    let word = self.readq.get();
                    let hdata = word.slice::<3, 32>();
                    let hlast = word.bit(0);
                    let have = Bit::from(rp != cpt);
                    let free = !busy & !unres & Bit::from(self.ak2.get() == par);
                    let can = have & self.read_valid.get() & (busy | free);
                    let snd = can & tx_frames.ready();
                    if snd.to_bool() {
                        tx_frames.send(FrameWord32 { data: hdata, keep: word_keep(word.slice::<1,2>().zext::<3>()+U::<3>::from(1u8)), last: hlast, err: Bit::Zero });
                    }
                    let start = snd & !busy;
                    let rp1 = rp + 1;
                    // Look ahead only when the current beat is consumed.
                    // Otherwise refresh the held address, including while a
                    // not-yet-committed location is being filled by clk_sys.
                    let read_at = mux(snd, rp1, rp);

                    // Resolution.
                    let s = sfd.get();
                    let u = underrun.get();
                    let take_sfd = s & unres & !seen;
                    // Preserve the predicted MII slot even when the MAC
                    // suppresses the pins. Retire once by the existing
                    // failure handshake without publishing a timestamp.
                    let invalid = self.cancel2.get() & unres;
                    mute.set(invalid);
                    let armed = unres & seen & slast;
                    let resolved = armed & Bit::from(win == RESOLVE_WAIT);
                    let bad = (u & unres) | (resolved & invalid);
                    let ok = resolved & !bad;
                    check!(!invalid | !ok, "cancelled frames cannot produce successes");
                    if TAGGED && LAUNCH_SFD {
                        cover!(invalid & resolved, "a stale reply consumes its slot without success");
                    }

                    // ---- properties (ClkTx) ----
                    let cptr = self.cptr.get();
                    let cx = self.cx.get();
                    let wptr = self.wptr.get();
                    let m_cpt = self.last_shadow.read((cpt - 1).slice::<0, A>());
                    check!(!snd | (word.bit(0) == self.last_shadow.read(rp.slice::<0,A>()).bit(0)),
                        "prefetched last bit belongs to the current read pointer");
                    check!(!busy | have, "no gap inside a released frame: its next byte is there");
                    check!(cpt - rp <= cx - rp, "the released region ends at or behind the offered commit point");
                    check!(cpt - rp <= cptr - rp, "only committed bytes are released");
                    check!(cptr - rp <= wptr - rp, "the commit point is behind the write pointer");
                    check!(wptr - rp <= D, "the read pointer never passes the writer");
                    if Bit::from(cpt != rp).to_bool() {
                        check!(
                            m_cpt.bit(0).to_bool(),
                            "the released region ends with a frame's last"
                        );
                    }
                    if snd.to_bool() {
                        check!(rp != cptr, "a byte is released only after its frame's last was received");
                        check!(!start | !unres, "one frame in flight at a time");
                    }
                    check!(
                        self.rgray.get() == (rp ^ (rp >> 1u32)),
                        "the crossing read pointer is the Gray code of the read pointer"
                    );
                    check!(
                        (self.hreq.get() ^ self.hq1.get()).zext::<2>()
                            + (self.hq1.get() ^ self.hq2.get()).zext::<2>()
                            + (self.hq2.get() ^ self.hq3.get()).zext::<2>()
                            + (self.hq3.get() ^ self.ha1.get()).zext::<2>()
                            + (self.ha1.get() ^ self.ha2.get()).zext::<2>()
                            <= 1,
                        "commit handshake: one change at most around the loop"
                    );
                    if Bit::from(self.hq3.get() == self.hreq.get()).to_bool() {
                        check!(cpt == cx, "a completed handshake leaves the offered pointer loaded");
                    }
                    check!(
                        self.g_rel.get() == self.g_ok.get() + self.g_bad.get() + unres.zext::<8>(),
                        "every released frame is resolved once, ok or bad"
                    );
                    check!(!unres | (par == self.ack.get()), "a frame in flight waits on no earlier acknowledgement");
                    check!(win <= RESOLVE_WAIT, "resolution wait counter range");
                    check!(!slast | !busy, "the last byte ends the frame");
                    if unres.to_bool() {
                        check!(
                            (self.t_ok.get() == self.ok3.get()) && (self.t_bad.get() == self.bd3.get()),
                            "nothing of an earlier frame is in flight while one is unresolved"
                        );
                    }
                    cover!(start, "a frame is released");
                    cover!(snd & hlast & Bit::from(self.g_rel.get() == 2), "two frames go out");
                    cover!(ok, "a frame is resolved as sent");
                    cover!(u & bad, "a frame is resolved as truncated (underrun)");
                    cover!(snd & busy & hlast, "a frame of two bytes or more is released complete");

                    with!(self <= {
                        Bit::from(TAGGED) & Bit::from(LAUNCH_SFD) ? {
                            phase: (!self.phase.get().bit(0)).zext::<1>()
                                .concat::<1,2>(self.phase.get().slice::<1,1>()),
                            cancel1: self.expire.get(),
                            cancel2: self.cancel1.get(),
                        },
                        readq: self.mem.read(read_at.slice::<0,A>()),
                        read_valid: Bit::One,
                        hq_e ? cpt: self.cx.get(),
                        Bit::One ? {
                            hq1: self.hreq.get(),
                            hq2: self.hq1.get(),
                            hq3: self.hq2.get(),
                            ak1: self.ack.get(),
                            ak2: self.ak1.get(),
                        },
                        snd ? { rptr: rp1, rgray: rp1 ^ (rp1 >> 1u32) },
                        snd & hlast ? { busy: Bit::Zero, sent_last: Bit::One },
                        start ? {
                            busy: !hlast,
                            unres: Bit::One,
                            sfd_seen: Bit::Zero,
                            sent_last: hlast,
                            win: 0,
                            g_rel: self.g_rel.get() + 1,
                        },
                        take_sfd ? { sfd_seen: Bit::One, t_sfd: !self.t_sfd.get() },
                        armed & Bit::from(win < RESOLVE_WAIT) ? win: win + 1,
                        ok ? { unres: Bit::Zero, t_ok: !self.t_ok.get(), g_ok: self.g_ok.get() + 1 },
                        bad ? { unres: Bit::Zero, t_bad: !self.t_bad.get(), g_bad: self.g_bad.get() + 1 },
                    });
                }
            },
        )
        .await;
    }
}
