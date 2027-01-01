// SPDX-License-Identifier: Apache-2.0
//! Native NTP server with an optional five-word AES-CMAC trailer.
//! Hash = key_low32*m + ((key_high32*m mod2^32)<<32) + additive, mod2^64.
//! Two radix4 lanes take16 cycles; one registered merge precedes the BRAM read.
//! Positions remain byte offsets but advance by the number of valid lanes.
use super::comp::{mux, Clock, DefaultClock, In, Mem, Out, Reg, Rx, Tx, Unit};
use super::ntp_reply_route32::ps_to_ntp;
pub use super::ntp_server::NtpReplyMeta;
use super::ntp_server::{KOD_RATE, NTP_LEN, NTP_PORT, RNG_WEYL};
use super::ntp_types::wire_timestamp;
use super::stream::Meta;
use super::stream32::{word_bytes, FrameWord32};
use crate::config::{Board, ConfigSet};
use crate::tx_words32::{peer_slot, TxCompletion};
use crate::ntp_cmac::{next_key, round_column, word, xtime};
use core::marker::PhantomData;
use txhdl::types::{Bit, U};
use txhdl::{check, cover, lower, with, Trace};
const IDLE: u8 = 0;
const RECV: u8 = 1;
const META: u8 = 2;
const OUT: u8 = 3;
const WAIT: u8 = 4;
const VERIFY: u8 = 5;
const CHECK: u8 = 6;
const SIGN: u8 = 7;

pub const CMAC_CLIENTS: usize = 1024;
pub const XLEAVE_CACHE_SLOTS: usize = 2 * CMAC_CLIENTS;
const AUTH_LEN: u8 = crate::ntp_client32::CMAC_LEN;
// Additional time from generating T3 to TX SFD in the idle 100 Mb/s MII path.
// 120 AES cycles plus trailer transfer and the longer UDP/IP transmit path.
const AUTH_TX_DELAY: u64 = ps_to_ntp(131 * super::CLOCK_PERIOD_PS);

pub type NtpServer32 = NtpServer32Of<Board>;

/// Fast-to-network completion has already crossed through a registered channel.
#[derive(Trace, Default)]
pub struct TxStampInput {}

#[lower]
impl Unit<Rx<TxCompletion>, (Out<U<128>>, Out<U<12>>, Out<Bit>)> for TxStampInput {
    async fn run(&mut self, input: Rx<TxCompletion>, (output, server, client): (Out<U<128>>, Out<U<12>>, Out<Bit>)) {
        loop {
            DefaultClock::rising().await;
            let valid = Bit::from(input.peek().is_some());
            let event = input.head();
            output.set(event.cookie.concat::<64, 128>(event.stamp));
            server.set((valid & !event.client).zext::<1>().concat::<11,12>(event.slot));
            client.set(valid & event.client);
            let _ = input.recv();
        }
    }
}

#[lower]
fn newer(a: U<64>, b: U<64>) -> Bit {
    let d = a - b;
    !d.bit(63) & Bit::from(d != 0u64)
}

#[derive(Trace)]
pub struct NtpServer32Of<C: ConfigSet, const XL: bool = false, const TAGGED: bool = XL> {
    pub profile: PhantomData<C>,
    pub st: Reg<U<3>>,
    pub valid: Reg<Bit>,
    pub hash_ready: Reg<Bit>,
    pub hi_x: Reg<U<32>>,
    pub hi_acc: Reg<U<32>>,
    pub bucket_ready: Reg<Bit>,
    /// The request in progress came on `meta6`/`req6`.
    pub sel6: Reg<Bit>,
    /// The last request taken was IPv6 (round robin).
    pub rr: Reg<Bit>,
    /// Payload bytes taken, saturating at the maximum length.
    pub pos: Reg<U<7>>,
    pub ext_left: Reg<U<14>>,
    pub ext_short: Reg<Bit>,
    pub ext_bad: Reg<Bit>,
    /// Byte 0 says Mode 3 and VN 3 or 4.
    pub ok0: Reg<Bit>,
    pub vn: Reg<U<3>>,
    pub poll: Reg<U<8>>,
    /// Request bytes 40-47 (client Transmit), shifted in; the reply's Origin.
    pub org: Reg<U<64>>,
    pub m_src: Reg<U<128>>,
    pub m_dst: Reg<U<128>>,
    pub m_sport: Reg<U<16>>,
    pub m_esrc: Reg<U<48>>,
    pub m_rxts: Reg<U<64>>,
    /// Low32 key lane, shifted by two bits per step.
    pub hx: Reg<U<64>>,
    /// Multiplicand `rl_mult(secret)`, shifted left 2 bits per step.
    pub hm: Reg<U<64>>,
    /// Low-key contribution plus the additive constant; merged with hi_acc.
    pub hacc: Reg<U<64>>,
    /// Hash lane steps done, saturates at16.
    pub hs: Reg<U<6>>,
    /// Bucket index, loaded when the product is complete; the only user of
    /// it is the table's address (read and write).
    pub bix: Reg<U<12>>,
    /// Leak generator: xorshift state and Weyl counter.
    pub rng_x: Reg<U<64>>,
    pub rng_w: Reg<U<64>>,
    /// The reply in progress is a KoD.
    pub kod: Reg<Bit>,
    /// Reply image: `ra` bytes 0-15, `rb` 16-31, `rc` 32-39; byte k is the
    /// top byte of `ra` when it is sent, the three shift left by32 together.
    pub ra: Reg<U<128>>,
    pub rb: Reg<U<128>>,
    pub rc: Reg<U<64>>,
    /// Reply bytes sent, in steps of four.
    pub k: Reg<U<7>>,
    /// `(time >> 32) + tx_latency` of the previous cycle.
    pub t3p: Reg<U<64>>,
    /// Registered read of the rate-limiter table: `rl[bix]` of the previous
    /// cycle. `bix` is final 33 cycles after a request is taken and the
    /// WAIT adds the read latency explicitly; it never relies on byte reception
    /// hiding32 hash cycles. It cuts the path
    /// `bix` -> table read -> compare -> table write into two.
    pub rlq: Reg<U<48>>,
    /// Rate limiter: `{sec[31:0], cnt[15:0]}` per bucket. The registered
    /// read through `rlq` permits block RAM; keep bitstream zero initialization.
    #[ram_style("block")]
    pub rl: Mem<U<48>, 4096, DefaultClock>,
    /// Key ID 1 maps to slot 0. A zero word marks an unprovisioned slot.
    #[ram_style("block")]
    pub cmac_keys: Mem<U<128>, CMAC_CLIENTS, DefaultClock>,
    /// K1 is derived offline for each key, with the same synchronous address.
    #[ram_style("block")]
    pub cmac_subkeys: Mem<U<128>, CMAC_CLIENTS, DefaultClock>,
    pub key_slot: Reg<U<10>>,
    pub key_read: Reg<U<128>>,
    pub key: Reg<U<128>>,
    pub wire_id: Reg<U<32>>,
    pub wire_tag: Reg<U<128>>,
    pub bad_word: Reg<Bit>,
    pub signed: Reg<Bit>,
    /// First, second and third 16-byte blocks of the NTP header.
    pub cmac_a: Reg<U<128>>,
    pub cmac_b: Reg<U<128>>,
    pub cmac_c: Reg<U<128>>,
    pub cmac_k1: Reg<U<128>>,
    pub aes_state: Reg<U<128>>,
    pub aes_cols: Reg<U<128>>,
    pub aes_key: Reg<U<128>>,
    pub aes_first_key: Reg<U<128>>,
    pub aes_rcon: Reg<U<8>>,
    pub aes_round: Reg<U<4>>,
    pub aes_column: Reg<U<2>>,
    /// One-based AES block number. Replies always use three blocks.
    pub aes_block: Reg<U<7>>,
    /// Signed UDP payload bounds, including the final key ID and tag.
    pub auth_pos: Reg<U<11>>,
    pub auth_len: Reg<U<11>>,
    pub covered_len: Reg<U<11>>,
    /// Assemble and pad the authenticated input in 16-byte blocks.
    pub auth_shift: Reg<U<96>>,
    #[ram_style("block")]
    pub auth_blocks: Mem<U<128>, 128, DefaultClock>,
    pub auth_block: Reg<U<128>>,
    /// Two ways per set. Slots 0..1023 are indexed by the peer IP,
    /// 1024..2047 by authenticated key ID. The newest entry waits for
    /// its own TX confirmation. Only confirmed entries can move to way 2.
    /// The set address already encodes the authentication mode and key.
    /// Each way retains {valid, family, receive cookie} and the full IP.
    #[ram_style("block")]
    pub xl_ctx: Mem<U<66>, XLEAVE_CACHE_SLOTS, DefaultClock>,
    #[ram_style("block")]
    pub xl_peer: Mem<U<128>, XLEAVE_CACHE_SLOTS, DefaultClock>,
    /// Confirmed {receive cookie, transmit SFD} from the wire.
    #[ram_style("block")]
    pub xl_stamps: Mem<U<128>, XLEAVE_CACHE_SLOTS, DefaultClock>,
    pub xl_ctx_q: Reg<U<66>>,
    pub xl_peer_q: Reg<U<128>>,
    pub xl_stamps_q: Reg<U<128>>,
    /// Matching receipt written during the last synchronous RAM read.
    pub xl_stamp_overlap: Reg<Bit>,
    #[ram_style("block")]
    pub xl_old_ctx: Mem<U<66>, XLEAVE_CACHE_SLOTS, DefaultClock>,
    #[ram_style("block")]
    pub xl_old_peer: Mem<U<128>, XLEAVE_CACHE_SLOTS, DefaultClock>,
    #[ram_style("block")]
    pub xl_old_tx: Mem<U<64>, XLEAVE_CACHE_SLOTS, DefaultClock>,
    pub xl_old_ctx_q: Reg<U<66>>,
    pub xl_old_peer_q: Reg<U<128>>,
    pub xl_old_tx_q: Reg<U<64>>,
    pub xl_main_match: Reg<Bit>,
    pub xl_old_match: Reg<Bit>,
    /// Invalidate both ways and completions through the existing BRAM write ports.
    pub xl_init: Reg<U<12>>,
    pub xl_rows_ready: Reg<Bit>,
    pub xl_lookup_slot: Reg<U<11>>,
    pub xl_from_old: Reg<Bit>,
    /// Debug pulses, MSB first: hit, fallback, eviction, age expiry.
    pub xl_events: Reg<U<4>>,
    pub xl_lookup: Reg<U<64>>,
    pub xl_client_rx: Reg<U<64>>,
    pub xl_t3: Reg<U<64>>,
    pub xl_used: Reg<Bit>,
    /// Stable from the T3 word to the terminal FCS under MII admission.
    pub classic_t3: Reg<Bit>,
    /// Cache only requests accepted with a usable clock. A request that
    /// spans a step must not seed the next epoch's monotonicity floor.
    pub xl_clock_ok: Reg<Bit>,
    pub xl_floor: Reg<U<64>>,
    pub xl_have_floor: Reg<Bit>,
    /// After a backwards step, old cookies must remain unusable even if
    /// the clock eventually recovers. No new cookie is saved below floor.
    pub xl_barrier: Reg<U<64>>,
    pub xl_barred: Reg<Bit>,
    /// Previous network time generation, independent of xleave support.
    pub last_epoch: Reg<U<16>>,
    /// Sticky from the RX stamp comparison until the next request.
    pub rx_stale: Reg<Bit>,
    /// Frozen with both halves of T3, held through signature and stalls.
    pub abort_reply: Reg<Bit>,
    // Monitors (only read by check!/cover!; pruned in synthesis): the raw first byte of the
    // request, and whether the request in progress was accepted (reply or KoD).
    pub m_b0: Reg<U<8>>,
    pub m_go: Reg<Bit>,
    /// Image of bytes 0-39 as built in cycle L (never shifted).
    pub m_ra: Reg<U<128>>,
    pub m_rb: Reg<U<128>>,
    pub m_rc: Reg<U<64>>,
    /// T3 as sent in byte 40 (check!/cover! only).
    pub m_t3: Reg<U<64>>,
    /// Cycles since the last request was taken, saturating at 63.
    pub m_t: Reg<U<6>>,
}

impl<C: ConfigSet, const XL: bool, const TAGGED: bool> Default for NtpServer32Of<C, XL, TAGGED> {
    fn default() -> Self {
        Self {
            profile: Default::default(),
            st: Default::default(),
            valid: Default::default(),
            hash_ready: Default::default(),
            hi_x: Default::default(),
            hi_acc: Default::default(),
            bucket_ready: Default::default(),
            sel6: Default::default(),
            rr: Default::default(),
            pos: Default::default(),
            ext_left: Default::default(),
            ext_short: Default::default(),
            ext_bad: Default::default(),
            ok0: Default::default(),
            vn: Default::default(),
            poll: Default::default(),
            org: Default::default(),
            m_src: Default::default(),
            m_dst: Default::default(),
            m_sport: Default::default(),
            m_esrc: Default::default(),
            m_rxts: Default::default(),
            hx: Default::default(),
            hm: Default::default(),
            hacc: Default::default(),
            hs: Default::default(),
            bix: Default::default(),
            rng_x: Default::default(),
            rng_w: Default::default(),
            kod: Default::default(),
            ra: Default::default(),
            rb: Default::default(),
            rc: Default::default(),
            k: Default::default(),
            t3p: Default::default(),
            rlq: Default::default(),
            rl: Default::default(),
            cmac_keys: Default::default(),
            cmac_subkeys: Default::default(),
            key_slot: Default::default(),
            key_read: Default::default(),
            key: Default::default(),
            wire_id: Default::default(),
            wire_tag: Default::default(),
            bad_word: Default::default(),
            signed: Default::default(),
            cmac_a: Default::default(),
            cmac_b: Default::default(),
            cmac_c: Default::default(),
            cmac_k1: Default::default(),
            aes_state: Default::default(),
            aes_cols: Default::default(),
            aes_key: Default::default(),
            aes_first_key: Default::default(),
            aes_rcon: Default::default(),
            aes_round: Default::default(),
            aes_column: Default::default(),
            aes_block: Default::default(),
            auth_pos: Default::default(),
            auth_len: Default::default(),
            covered_len: Default::default(),
            auth_shift: Default::default(),
            auth_blocks: Default::default(),
            auth_block: Default::default(),
            xl_ctx: Default::default(),
            xl_peer: Default::default(),
            xl_stamps: Default::default(),
            xl_ctx_q: Default::default(),
            xl_peer_q: Default::default(),
            xl_stamps_q: Default::default(),
            xl_stamp_overlap: Default::default(),
            xl_old_ctx: Default::default(),
            xl_old_peer: Default::default(),
            xl_old_tx: Default::default(),
            xl_old_ctx_q: Default::default(),
            xl_old_peer_q: Default::default(),
            xl_old_tx_q: Default::default(),
            xl_main_match: Default::default(),
            xl_old_match: Default::default(),
            xl_rows_ready: Default::default(),
            xl_from_old: Default::default(),
            xl_events: Default::default(),
            xl_init: Default::default(),
            xl_lookup_slot: Default::default(),
            xl_lookup: Default::default(),
            xl_client_rx: Default::default(),
            xl_t3: Default::default(),
            xl_used: Default::default(),
            classic_t3: Default::default(),
            xl_clock_ok: Default::default(),
            xl_floor: Default::default(),
            xl_have_floor: Default::default(),
            xl_barrier: Default::default(),
            xl_barred: Default::default(),
            last_epoch: Default::default(),
            rx_stale: Default::default(),
            abort_reply: Default::default(),
            m_b0: Default::default(),
            m_go: Default::default(),
            m_ra: Default::default(),
            m_rb: Default::default(),
            m_rc: Default::default(),
            m_t3: Default::default(),
            m_t: Default::default(),
        }
    }
}

impl<C: ConfigSet, const XL: bool, const TAGGED: bool> NtpServer32Of<C, XL, TAGGED> {
    // Standalone cores without upstreams have no acquisition step.
    const FREE_RUNNING: bool = crate::top::n_enabled::<C>() == 0;
}

#[lower]
impl<C: ConfigSet, const XL: bool, const TAGGED: bool>
    Unit<
        (
            Rx<Meta>,
            Rx<FrameWord32>,
            Rx<Meta>,
            Rx<FrameWord32>,
            In<U<96>>,
            In<Bit>,
            In<U<8>>,
            In<U<32>>,
            In<U<32>>,
            In<U<64>>,
            In<U<32>>,
            In<U<32>>,
            In<U<8>>,
            In<U<64>>,
            In<U<16>>,
            In<Bit>,
            In<U<64>>,
            In<U<16>>,
            In<U<128>>,
            In<U<12>>,
        ),
        (Tx<NtpReplyMeta>, Tx<FrameWord32>, Out<Bit>),
    > for NtpServer32Of<C, XL, TAGGED>
{
    async fn run(
        &mut self,
        (
            meta4,
            req4,
            meta6,
            req6,
            time,
            synced,
            stratum,
            ref_id,
            ref_id6,
            ref_ts,
            root_delay,
            root_disp,
            precision,
            tx_latency,
            rate_limit,
            kod_enable,
            hash_key,
            leak,
            tx_stamp,
            stamp_tag,
        ): (
            Rx<Meta>,
            Rx<FrameWord32>,
            Rx<Meta>,
            Rx<FrameWord32>,
            In<U<96>>,
            In<Bit>,
            In<U<8>>,
            In<U<32>>,
            In<U<32>>,
            In<U<64>>,
            In<U<32>>,
            In<U<32>>,
            In<U<8>>,
            In<U<64>>,
            In<U<16>>,
            In<Bit>,
            In<U<64>>,
            In<U<16>>,
            In<U<128>>,
            In<U<12>>,
        ),
        (reply_meta, reply, compare_t3): (Tx<NtpReplyMeta>, Tx<FrameWord32>, Out<Bit>),
    ) {
        loop {
            DefaultClock::rising().await;
            let st = self.st.get();
            let sel6 = self.sel6.get();
            let pos = self.pos.get();
            let org = self.org.get();
            let k = self.k.get();
            let ra = self.ra.get();
            let rb = self.rb.get();
            let rc = self.rc.get();
            let kod = self.kod.get();
            let is_idle = Bit::from(st == IDLE);
            let is_recv = Bit::from(st == RECV);
            let is_meta = Bit::from(st == META);
            let is_out = Bit::from(st == OUT);
            let is_wait = Bit::from(st == WAIT);
            let auth = Bit::from(C::SERVER_CMAC);
            let signed = auth & self.signed.get();
            let max_length = mux(auth, U::<7>::from(AUTH_LEN), U::<7>::from(NTP_LEN));
            let length = mux(signed, U::<7>::from(AUTH_LEN), U::<7>::from(NTP_LEN));
            let now = time.get();

            // ---------------------------------------------------- IDLE
            let v4 = Bit::from(meta4.peek().is_some());
            let v6 = Bit::from(meta6.peek().is_some());
            let pick6 = v6 & (!v4 | !self.rr.get());
            let take_m = is_idle & (v4 | v6);
            let _ = meta4.recv_if(take_m & !pick6);
            let _ = meta6.recv_if(take_m & pick6);
            let m4 = meta4.head();
            let m6 = meta6.head();
            let n_src = mux(pick6, m6.src, m4.src);
            let n_dst = mux(pick6, m6.dst, m4.dst);
            let n_sport = mux(pick6, m6.sport, m4.sport);
            let n_esrc = mux(pick6, m6.eth_src, m4.eth_src);
            let n_rxts = mux(pick6, m6.rx_ts, m4.rx_ts);
            // The tag belongs to the SFD, not to the later metadata handshake.
            // A second transition after take_m cannot clear a previous mismatch.
            let tagged_time = Bit::from(TAGGED);
            let epoch = now.slice::<0, 16>();
            let clock_step = tagged_time & Bit::from(epoch != self.last_epoch.get());
            // A wrapped generation is never eligible for a new reply, even
            // with identical RX and network tags. Keep draining requests.
            let exhausted = tagged_time & epoch.bit(15);
            let wrong_epoch = exhausted
                | (tagged_time & Bit::from(epoch != mux(pick6, m6.rx_epoch, m4.rx_epoch)));
            // Bit 5 is reserved in the tagged status snapshot. Stop admitting
            // replies before either possible UTC step, including KoD and hits.
            let tx_guard = tagged_time & Bit::from((stratum.get() & U::<8>::from(crate::ntp_types::TX_GUARD)) != 0u8);
            let stale = self.rx_stale.get() | clock_step | exhausted | tx_guard;
            let n_len = mux(pick6, m6.len, m4.len);
            let auth_meta_ok = Bit::from(n_len >= AUTH_LEN as u16)
                & Bit::from(n_len <= 1518u16) & Bit::from(n_len.slice::<0, 2>() == 0u8);
            let key = mux(
                pick6,
                n_src.slice::<64, 64>(),
                n_src.slice::<0, 32>().zext::<64>(),
            );
            // Rate-limiter hash: loaded here, computed serially, with WAIT until its BRAM read is ready.
            let sec_k = hash_key.get(); // the multiplier `rl_mult(secret)`
            let h_a = sec_k | U::<64>::from(1u64);
            let h_b = ((sec_k << 32u32) | (sec_k >> 32u32)) ^ U::<64>::from(RNG_WEYL);

            // ---------------------------------------------------- RECV
            let p4 = Bit::from(req4.peek().is_some());
            let p6 = Bit::from(req6.peek().is_some());
            let b4 = req4.head();
            let b6 = req6.head();
            let have = mux(sel6, p6, p4);
            let data = mux(sel6, b6.data, b4.data);
            let last = mux(sel6, b6.last, b4.last);
            let err = mux(sel6, b6.err, b4.err);
            let take = is_recv & have;
            let _ = req4.recv_if(take & !sel6);
            let _ = req6.recv_if(take & sel6);

            let mode = data.slice::<24, 3>();
            let vn = data.slice::<27, 3>();
            let hdr_ok = Bit::from(mode == 3) & (Bit::from(vn == 3) | Bit::from(vn == 4));
            let in_ts = Bit::from(pos >= 40) & Bit::from(pos < 48);
            let org_sh = (org << 32u32) | data.zext::<64>();
            // Origin complete in cycle L even when byte 47 is the last one.
            let org_now = org;
            let rx_end = take & last;
            let keep = mux(sel6, b6.keep, b4.keep);
            let count = word_bytes(keep).zext::<7>();
            let full_word = Bit::from(keep == 15u8) & !err;
            let extension = Bit::from(pos >= 48u8);
            let ext = super::ntp_types::unsigned_extension_word(
                self.ext_left.get(), self.ext_short.get(), self.ext_bad.get(), data, keep,
            );
            let ext_left = ext.slice::<0, 14>();
            let ext_short = ext.bit(14);
            let ext_bad = ext.bit(15);
            let ext_ok = Bit::from(ext_left == 0u8) & !ext_short & !ext_bad;
            let rx_valid = self.ok0.get() & Bit::from(pos + count >= 48u8) & !err
                & (auth | !extension | ext_ok);
            // UDP metadata identifies the final twenty bytes before parsing
            // extension lengths. Only covered words enter the CMAC buffer.
            let auth_pos = self.auth_pos.get();
            let auth_next = auth_pos + 4u8;
            let auth_len = self.auth_len.get();
            let covered_len = self.covered_len.get();
            let auth_take = auth & take & Bit::from(auth_pos < auth_len);
            let covered_take = auth_take & Bit::from(auth_pos < covered_len);
            let block_word = auth_pos.slice::<2, 2>();
            let complete_block = Bit::from(block_word == 3u8);
            let final_word = Bit::from(auth_next == covered_len);
            let packed = self.auth_shift.get().concat::<32, 128>(data);
            let padded = mux(block_word == 0u8,
                (data.zext::<128>() << 96u32) | (U::<128>::from(0x80u8) << 88u32),
                mux(block_word == 1u8, (packed << 64u32) | (U::<128>::from(0x80u8) << 56u32),
                    (packed << 32u32) | (U::<128>::from(0x80u8) << 24u32)));
            let auth_block_data = mux(complete_block, packed, padded);
            let complement = Bit::from(self.ext_left.get() == 0u8)
                & Bit::from(data.slice::<16, 16>() == 0x2005u16);
            let wire_id = self.wire_id.get();
            let raw_key = self.key_read.get();
            let plain = !auth | (full_word & !self.bad_word.get() & Bit::from(pos == 44u8));
            let start_verify = rx_end & auth_take & rx_valid & full_word & !self.bad_word.get()
                & Bit::from(auth_next == auth_len)
                & Bit::from(self.ext_left.get() == 0u8) & !self.ext_bad.get()
                & Bit::from(wire_id != 0u32) & Bit::from(wire_id <= CMAC_CLIENTS as u32)
                & Bit::from(raw_key != 0u128);
            let done = is_wait & self.hash_ready.get();
            // N1 extended (F8): never answer from a UDP source port of 0 or
            // of an echo-style service.
            let sp = self.m_sport.get();
            let sp_ok = !(Bit::from(sp == 0u16)
                | Bit::from(sp == 7u16)
                | Bit::from(sp == 13u16)
                | Bit::from(sp == 17u16)
                | Bit::from(sp == 19u16)
                | Bit::from(sp == 37u16));
            let valid = self.valid.get() & sp_ok;

            // Parallel radix4 multiply-add, two bits in each lane,16 steps
            // (`hs` =0..15); merge and BRAM read are explicit later stages.
            let hs = self.hs.get();
            let hx = self.hx.get();
            let hm = self.hm.get();
            let hacc = self.hacc.get();
            let h_run = Bit::from(hs < U::<6>::from(16u8)) & !take_m;
            let zero64 = U::<64>::from(0u64);
            let hp0 = mux(hx.bit(0), hm, zero64);
            let hp1 = mux(hx.bit(1), hm << 1u32, zero64);
            let hacc_n = hacc + hp0 + hp1;
            let bucket = self.bix.get();
            let hp_hi0 = mux(
                self.hi_x.get().bit(0),
                hm.slice::<0, 32>(),
                U::<32>::from(0u8),
            );
            let hp_hi1 = mux(
                self.hi_x.get().bit(1),
                hm.slice::<0, 32>() << 1u32,
                U::<32>::from(0u8),
            );
            let hi_acc_n = self.hi_acc.get() + hp_hi0 + hp_hi1;
            let combined_hi = hacc.slice::<32, 32>() + self.hi_acc.get();
            let combine = Bit::from(hs == 16u8) & !self.bucket_ready.get() & !take_m;

            // Leak generator: xorshift64 step xor a Weyl counter (so the
            // state never sticks at 0), the receive timestamp of each
            // request folded in when it is taken.
            let rx_ = self.rng_x.get();
            let rw_ = self.rng_w.get();
            let xs1 = rx_ ^ (rx_ << 13u32);
            let xs2 = xs1 ^ (xs1 >> 7u32);
            let xs3 = xs2 ^ (xs2 << 17u32);
            let rng_n = xs3 ^ rw_ ^ mux(take_m, n_rxts, zero64);
            let leak_w = leak.get();
            let leak_hit = Bit::from(rx_.slice::<24, 16>() < leak_w);

            // Rate limiter (cycle L).
            let sec = now.slice::<64, 32>();
            let word_rd = self.rl.read(bucket);
            let bucket_word = self.rlq.get();
            let same = Bit::from(bucket_word.slice::<16, 32>() == sec);
            let cnt = mux(same, bucket_word.slice::<0, 16>(), U::<16>::from(0u16));
            let lim = rate_limit.get();
            let unl = Bit::from(lim == U::<16>::from(0u16));
            let allowed = unl | Bit::from(cnt < lim);
            let cnt_n = mux(allowed & !unl, cnt + U::<16>::from(1u16), cnt);
            let word_n = sec.concat::<16, 48>(cnt_n);
            // Over the limit: a leaked request is answered like an allowed
            // one but not counted (F2).
            let leaked = !allowed & leak_hit;
            let go_n = valid & !stale & (allowed | leaked);
            let go_k = valid & !stale & !allowed & !leaked & kod_enable.get();
            let go = go_n | go_k;

            // Reply image (cycle L).
            let s_in = mux(Bit::from_bool(XL), stratum.get().slice::<0, 6>().zext::<8>(), stratum.get());
            let sync = synced.get()
                & Bit::from(s_in != U::<8>::from(0u8))
                & Bit::from(s_in < U::<8>::from(16u8));
            let alarm = go_k | !sync;
            let li = mux(alarm, U::<2>::from(3u8), mux(Bit::from_bool(XL), stratum.get().slice::<6, 2>(), U::<2>::from(0u8)));
            let b0 =
                (li.zext::<8>() << 6u32) | (self.vn.get().zext::<8>() << 3u32) | U::<8>::from(4u8);
            let s_out = mux(go_k, U::<8>::from(0u8), mux(sync, s_in, U::<8>::from(16u8)));
            let rid = mux(
                go_k,
                U::<32>::from(KOD_RATE),
                mux(sel6, ref_id6.get(), ref_id.get()),
            );
            let n_ra = (b0.zext::<128>() << 120u32)
                | (s_out.zext::<128>() << 112u32)
                | (self.poll.get().zext::<128>() << 104u32)
                | (precision.get().zext::<128>() << 96u32)
                | (root_delay.get().zext::<128>() << 64u32)
                | (root_disp.get().zext::<128>() << 32u32)
                | rid.zext::<128>();
            let n_rts = mux(go_k, U::<64>::from(0u64), ref_ts.get());
            let xl_on = Bit::from(XL);
            let rx = self.m_rxts.get();
            let cookie = self.xl_lookup.get();
            let client_rx = self.xl_client_rx.get();
            let ctx = self.xl_ctx_q.get();
            let stamps = self.xl_stamps_q.get();
            let old = self.xl_old_ctx_q.get();
            let peer = self.m_src.get();
            // The cookie ends at byte 31. Compare both ways while receiving
            // the rest of the header (or verifying CMAC after the set change).
            // Keep validity and the asynchronous TX completion live until WAIT.
            let wanted = sel6.zext::<1>().concat::<64,65>(cookie);
            let main_match = Bit::from(ctx.slice::<0,65>() == wanted)
                & Bit::from(self.xl_peer_q.get() == peer);
            let old_match = Bit::from(old.slice::<0,65>() == wanted)
                & Bit::from(self.xl_old_peer_q.get() == peer);
            // Ignore the synchronous read overlapping the last clear on reset.
            let rows_ready = self.xl_rows_ready.get();
            // A zero SFD cannot supply historical time. Exclude it from
            // both the primary lookup and promotion to the second way.
            let confirmed = rows_ready & ctx.bit(65)
                & Bit::from(stamps.slice::<0,64>() != 0u64)
                & Bit::from(stamps.slice::<64,64>() == ctx.slice::<0,64>());
            let main_hit = confirmed & self.xl_main_match.get();
            let old_hit = rows_ready & old.bit(65) & self.xl_old_match.get();
            let matching = Bit::from(cookie != 0u64) & (main_hit | old_hit);
            let previous_tx = mux(main_hit, stamps.slice::<0,64>(), self.xl_old_tx_q.get());
            let distinct_tx = mux(main_hit, Bit::from(stamps.slice::<0,64>() != rx),
                Bit::from(self.xl_old_tx_q.get() != rx));
            let floor = self.xl_floor.get();
            let monotonic = !self.xl_have_floor.get() | newer(rx, floor);
            let age = rx - cookie;
            // Allow one full poll=10 interval plus scheduling jitter.
            let expired = Bit::from(age >= (2048u64 << 32)) & !age.bit(63);
            let fresh = Bit::from(age != 0u64) & Bit::from(age < (2048u64 << 32))
                & (!self.xl_barred.get() | newer(cookie, self.xl_barrier.get()));
            let xl_version = Bit::from(self.vn.get() == 4u8);
            // Before initial discipline the counter starts at zero. Today's
            // NTP seconds are more than half an era away: storing a cold
            // cookie would make every later T2 look like a backwards step.
            let clock_ok = sync | Bit::from(Self::FREE_RUNNING);
            let init = self.xl_init.get();
            let xl_initializing = xl_on & Bit::from(init < XLEAVE_CACHE_SLOTS as u16);
            let init_slot = init.slice::<0, 11>();
            let cache_ok = xl_on & !xl_initializing & self.xl_clock_ok.get() & clock_ok & !stale;
            let xl_reply = cache_ok & xl_version & go_n & monotonic & matching & fresh
                & Bit::from(client_rx != org_now) & Bit::from(client_rx != 0u64)
                & distinct_tx;
            let origin = mux(xl_reply, client_rx, org_now);
            let n_rb = (n_rts.zext::<128>() << 64u32) | origin.zext::<128>();
            // KoD timestamps carry no time (RFC 5905 §7.4). For an interleaved
            // server keep the nonce in Origin, but end T2/T3 in 10/11 so they
            // are nonzero and distinct (RFC 9769 §2), even at the era boundary.
            let kod_base = org_now.slice::<2,62>();
            let kod_rx = mux(xl_on, kod_base.concat::<2,64>(U::<2>::from(2u8)), org_now);
            let n_rc = mux(go_k, kod_rx, rx);
            let completion = tx_stamp.get();
            let tx_cookie = completion.slice::<64,64>();
            let tag = stamp_tag.get();
            let record_stamp = xl_on & !xl_initializing & tag.bit(11) & Bit::from(tx_cookie != 0u64);
            let lookup_slot = self.xl_lookup_slot.get();
            let old_ctx_read = if XL {self.xl_old_ctx.read(lookup_slot)} else {U::<66>::from(0u8)};
            let old_peer_read = if XL {self.xl_old_peer.read(lookup_slot)} else {U::<128>::from(0u8)};
            let old_tx_read = if XL {self.xl_old_tx.read(lookup_slot)} else {U::<64>::from(0u8)};
            let ctx_read = if XL {self.xl_ctx.read(lookup_slot)} else {U::<66>::from(0u8)};
            let peer_read = if XL {self.xl_peer.read(lookup_slot)} else {U::<128>::from(0u8)};
            let stamps_read = if XL {self.xl_stamps.read(lookup_slot)} else {U::<128>::from(0u8)};

            // ---------------------------------------------------- META
            // Before metadata transfer there is no downstream packet to drain.
            let cancel_m = is_meta & stale;
            let send_m = is_meta & !stale & reply_meta.ready();
            if send_m.to_bool() {
                reply_meta.send(NtpReplyMeta {
                    family: sel6,
                    dst_ip: self.m_src.get(),
                    src_ip: self.m_dst.get(),
                    dst_mac: self.m_esrc.get(),
                    sport: U::<16>::from(NTP_PORT),
                    dport: self.m_sport.get(),
                    len: length.zext::<16>(),
                });
            }

            // ---------------------------------------------------- OUT
            let t3p = wire_timestamp(self.t3p.get());
            // The sign of a wrapping subtraction is the XOR of the sign
            // bits and the borrow from the lower 63 bits. Determine the two
            // replacement cases in parallel, before selecting the timestamp.
            let before_rx = t3p.bit(63) ^ rx.bit(63)
                ^ Bit::from(t3p.slice::<0, 63>() < rx.slice::<0, 63>());
            let at_or_before_rx = before_rx | Bit::from(t3p == rx);
            // RFC 9769 §2. At the final tick of an era the next usable
            // timestamp is 1, since 0 denotes an unknown time.
            let replacement = mux(xl_on, wire_timestamp(rx + 1u8), rx);
            let distinct_t3 = mux(at_or_before_rx, replacement, t3p);
            let kod_tx = mux(xl_on, kod_base.concat::<2,64>(U::<2>::from(3u8)), org);
            let t3 = mux(kod, kod_tx, mux(self.xl_used.get(), self.xl_t3.get(), distinct_t3));
            let at40 = Bit::from(k == 40);
            compare_t3.set(self.classic_t3.get());
            let o_last = Bit::from(k == length - 4u8);
            let send_o = is_out & reply.ready();
            // After metadata transfer all words must drain, including the CMAC
            // trailer. A stale T3 poisons only the last word so TX rolls back.
            // Later clock changes affect cache eligibility, not the frozen T3.
            // A guard reaching the server during the trailer still rolls the
            // packet back. Never leave a partial datagram in the transport.
            let abort = o_last & (self.abort_reply.get() | tx_guard);
            // A pre-step alarm or v3 reply has an SFD but no saved context.
            // If its T2 repeats, the latest stamp in this set can predate
            // the new reply. Never pair that stamp with the new context.
            // Include the RAM read/write overlap and the save edge itself.
            let stamp_overlap = record_stamp & Bit::from(tag.slice::<0,11>() == lookup_slot)
                & Bit::from(tx_cookie == rx);
            let stamp_alias = (Bit::from(stamps.slice::<64,64>() == rx)
                & Bit::from(stamps.slice::<0,64>() != 0u64))
                | self.xl_stamp_overlap.get() | stamp_overlap;
            let save_ctx = cache_ok & xl_version & send_o & o_last & !abort & !kod
                & monotonic & Bit::from(rx != 0u64) & !stamp_alias;
            let reply_tag = self.aes_state.get();
            let auth_word = mux(k == 48u8, wire_id, word(reply_tag, k.slice::<2, 2>() - 1u8));
            let header_word = mux(at40, t3.slice::<32, 32>(), ra.slice::<96, 32>());
            let data_o = mux(signed & Bit::from(k >= 48u8), auth_word, header_word);
            if send_o.to_bool() {
                reply.send(FrameWord32 {
                    data: data_o,
                    keep: U::<4>::from(15u8),
                    last: o_last,
                    err: abort,
                });
            }
            let ra_sh = (ra << 32u32) | rb.slice::<96, 32>().zext::<128>();
            let ra_n = mux(at40, t3.zext::<128>() << 96u32, ra_sh);
            let rb_sh = (rb << 32u32) | rc.slice::<32, 32>().zext::<128>();

            // The request and reply share one AES column datapath.
            let start_sign = signed & send_o & Bit::from(k == 44u8);
            let aes_run = auth & (Bit::from(st == VERIFY) | Bit::from(st == SIGN));
            let round = self.aes_round.get();
            let column = self.aes_column.get();
            let block = self.aes_block.get();
            let round_last = Bit::from(round == 10u8);
            let column_last = Bit::from(column == 3u8);
            let block_end = aes_run & round_last & column_last;
            let verifying = Bit::from(st == VERIFY);
            let last_rx_block = ((covered_len - 1u8).slice::<4, 7>()) + 1u8;
            let block_last = Bit::from(block == mux(verifying, last_rx_block, U::<7>::from(3u8)));
            let result_word = if C::SERVER_CMAC {
                round_column(self.aes_state.get(), self.aes_key.get(), column, round_last)
            } else {
                U::<32>::from(0u8)
            };
            let result = self.aes_cols.get().concat::<32, 128>(result_word);
            let aes_secret = self.key.get();
            let rcon = xtime(self.aes_rcon.get());
            let next_round_key = if C::SERVER_CMAC {
                next_key(self.aes_key.get(), rcon)
            } else {
                U::<128>::from(0u8)
            };
            let first_round_key = if C::SERVER_CMAC {
                next_key(raw_key, U::<8>::from(1u8))
            } else {
                U::<128>::from(0u8)
            };
            let a = self.cmac_a.get();
            let b = self.cmac_b.get();
            let c = self.cmac_c.get();
            let k1 = self.cmac_k1.get();
            let zero = U::<128>::from(0u8);
            let k2 = (k1 << 1u32) ^ mux(k1.bit(127), U::<128>::from(0x87u8), zero);
            let rx_subkey = mux(covered_len.slice::<0, 4>() == 0u8, k1, k2);
            let rx_final = Bit::from(block + 1u8 == last_rx_block);
            // The BRAM read is prefetched during the current AES block.
            let rx_next = self.auth_block.get() ^ mux(rx_final, rx_subkey, zero);
            let tx_next = mux(block == 1u8, b, c ^ k1);
            let next_block = result ^ mux(verifying, rx_next, tx_next);
            let subkey = if C::SERVER_CMAC {
                self.cmac_subkeys.read(self.key_slot.get())
            } else {
                U::<128>::from(0u8)
            };
            let credentials = if C::SERVER_CMAC {
                self.cmac_keys.read(self.key_slot.get())
            } else {
                U::<128>::from(0u8)
            };
            let take_auth = auth & take;

            check!(
                !done | Bit::from(self.hs.get() == 16u8) & self.bucket_ready.get(),
                "native32 limiter decision waits for both hash lanes and their merge"
            );
            check!(
                !done | Bit::from(self.rlq.get() == word_rd),
                "native32 limiter decision uses the completed synchronous BRAM read"
            );
            check!(
                !(xl_on & done & valid) | (Bit::from(lookup_slot.bit(10) == signed)
                    & (!signed | Bit::from(lookup_slot.slice::<0,10>() == self.key_slot.get()))),
                "xleave set address encodes authentication mode and key"
            );
            check!(
                !(xl_on & done & valid & rows_ready)
                    | ((!ctx.bit(65) | Bit::from(self.xl_main_match.get() == main_match))
                    & (!old.bit(65) | Bit::from(self.xl_old_match.get() == old_match))),
                "xleave registered comparisons match both live ways at decision"
            );
            check!(
                Bit::from(pos <= max_length),
                "native32 request position saturates at the profile limit"
            );
            check!(
                !send_o | Bit::from(k <= length - 4u8),
                "native32 reply stays within the profile length"
            );
            check!(
                !send_o | Bit::from((k & 3u8) == 0u8),
                "native32 reply word offsets are aligned"
            );
            let expected_header = mux(k == 0u8, self.m_ra.get().slice::<96, 32>(), mux(k == 4u8, self.m_ra.get().slice::<64, 32>(), mux(k == 8u8, self.m_ra.get().slice::<32, 32>(), mux(k == 12u8, self.m_ra.get().slice::<0, 32>(), mux(k == 16u8, self.m_rb.get().slice::<96, 32>(), mux(k == 20u8, self.m_rb.get().slice::<64, 32>(), mux(k == 24u8, self.m_rb.get().slice::<32, 32>(), mux(k == 28u8, self.m_rb.get().slice::<0, 32>(), mux(k == 32u8, self.m_rc.get().slice::<32,32>(), mux(k == 36u8, self.m_rc.get().slice::<0,32>(), mux(k == 40u8, t3.slice::<32,32>(), self.m_t3.get().slice::<0,32>())))))))))));
            check!(!(send_o & Bit::from(k < 48u8)) | Bit::from(data_o == expected_header), "NTP reply header words match the captured reply image and transmit timestamp");
            check!(!(send_m | send_o) | self.m_go.get(), "only an accepted NTP request emits a reply");
            check!(!done | !go | (valid & sp_ok), "invalid requests and denied source ports are never answered");
            check!(!done | !go | (Bit::from(self.m_b0.get().slice::<0,3>() == 3u8) & (Bit::from(self.vn.get() == 3u8) | Bit::from(self.vn.get() == 4u8))), "NTP replies require client mode and version 3 or 4");
            check!(!done | !go_k | (kod_enable.get() & !allowed & !leaked & Bit::from(s_out == 0u8) & Bit::from(rid == KOD_RATE)), "KoD RATE is emitted only for an enabled rate-limited request");
            check!(!done | !go_n | allowed | leaked, "normal NTP reply requires rate admission or a leak event");
            check!(!send_m | (Bit::from(length == 48u8) | (signed & Bit::from(length == 68u8))), "NTP reply has classical or authenticated length");
            check!(!done | !go | Bit::from(b0.slice::<0,3>() == 4u8), "NTP response has server mode");
            check!(!done | !go_k | Bit::from(origin == org_now), "KoD origin echoes the request transmit timestamp");
            check!(!(xl_on & send_o & at40) | (Bit::from(self.m_rc.get() != t3)
                & Bit::from(self.m_rc.get() != 0u64) & Bit::from(t3 != 0u64)),
                "interleaved-capable server emits distinct nonzero receive and transmit timestamps");
            cover!(done & go_n, "a valid normal NTP request is answered");
            cover!(done & go_k, "a rate-limited request receives KoD RATE");
            cover!(done & !go, "an invalid or disallowed request is silent");
            let lookup_next = self.xl_lookup.get().concat::<32,64>(data);
            let client_rx_next = self.xl_client_rx.get().concat::<32,64>(data);
            let consume = done & xl_reply;
            check!(!send_m | !stale, "stale RX timestamps cannot open an output packet");
            check!(!tx_guard | (!go & !send_m & (!send_o | !o_last | abort)),
                "the month-end guard inhibits admission and completion");
            check!(!consume | (clock_ok & !stale & !alarm) | Bit::from(Self::FREE_RUNNING),
                "disciplined xleave hits require a live synchronized decision");
            check!(!save_ctx | (clock_ok & !stale & !abort & !kod & send_o & o_last),
                "only a complete coherent reply may seed the xleave cache");
            cover!(cancel_m, "a step cancels pending metadata");
            cover!(send_o & abort, "a mid-reply step rolls back the frame");
            // Consume on decision. Never promote the entry just consumed.
            // A confirmation arriving during transmission can still be retained.
            let promote = save_ctx & confirmed & (!self.xl_used.get() | self.xl_from_old.get());
            let discard_old = consume & old_hit;
            // Only the valid bit needs to change on a clear or consume.
            let ctx_data = save_ctx.zext::<1>().concat::<1,2>(sel6.zext::<1>()).concat::<64,66>(rx);
            let old_data = promote.zext::<1>().concat::<65,66>(ctx.slice::<0,65>());
            let attempt = xl_on & done & xl_version & go_n & Bit::from(cookie != 0u64)
                & Bit::from(client_rx != 0u64) & Bit::from(client_rx != org_now);
            let eviction = promote & !self.xl_from_old.get() & rows_ready & old.bit(65);
            let events = consume.zext::<4>() << 3u32
                | (attempt & !xl_reply).zext::<4>() << 2u32
                | eviction.zext::<4>() << 1u32
                | (attempt & matching & expired).zext::<4>();
            with!(self <= {
                tagged_time ? last_epoch: epoch,
                take_m | clock_step | tx_guard ? rx_stale: mux(take_m, wrong_epoch | tx_guard, Bit::One),
                // Remember even a short guard during backpressure or CMAC.
                (send_o & at40) | tx_guard ? abort_reply: stale,
                cancel_m ? st: U::<3>::from(IDLE),
                xl_on & (take_m | clock_step | !clock_ok | (done & xl_initializing)) ?
                    xl_clock_ok: take_m & clock_ok & !clock_step & !wrong_epoch,
                xl_on ? { xl_ctx_q: ctx_read, xl_peer_q: peer_read, xl_stamps_q: stamps_read },
                xl_on & take & (Bit::from(pos == 24u8) | Bit::from(pos == 28u8)) ?
                    xl_lookup: lookup_next,
                xl_on ? {
                    xl_old_ctx_q: old_ctx_read, xl_old_peer_q: old_peer_read, xl_old_tx_q: old_tx_read,
                    xl_main_match: main_match, xl_old_match: old_match, xl_rows_ready: !xl_initializing,
                    xl_stamp_overlap: stamp_overlap,
                    xl_events: events,
                },
                xl_on & take_m ? xl_lookup_slot: peer_slot(n_src, pick6),
                xl_on & start_verify ? xl_lookup_slot: self.key_slot.get().zext::<11>() | U::<11>::from(1024u16),
                xl_on & take & (Bit::from(pos == 32u8) | Bit::from(pos == 36u8)) ?
                    xl_client_rx: client_rx_next,
                done ? { xl_used: xl_reply, xl_t3: previous_tx, xl_from_old: xl_reply & old_hit },
                xl_initializing ? xl_init: init + 1u8,
                xl_initializing | save_ctx | (consume & main_hit) ?
                    xl_ctx.at(mux(xl_initializing, init_slot, lookup_slot)): ctx_data,
                save_ctx ? xl_peer.at(lookup_slot): peer,
                xl_initializing | promote | discard_old ?
                    xl_old_ctx.at(mux(xl_initializing, init_slot, lookup_slot)): old_data,
                promote ? xl_old_peer.at(lookup_slot): self.xl_peer_q.get(),
                promote ? xl_old_tx.at(lookup_slot): stamps.slice::<0,64>(),
                save_ctx ? { xl_floor: rx, xl_have_floor: Bit::One },
                xl_on & self.xl_have_floor.get() & (clock_step | done & go_n & !monotonic) ?
                    { xl_barrier: floor, xl_barred: Bit::One },
                xl_initializing | record_stamp ?
                    xl_stamps.at(mux(xl_initializing, init_slot, tag.slice::<0,11>())):
                        tx_cookie.concat::<64,128>(mux(xl_initializing, U::<64>::from(0u8), completion.slice::<0,64>())),
                t3p: now.slice::<32, 64>() + tx_latency.get() + mux(signed, U::<64>::from(AUTH_TX_DELAY), zero64),
                hash_ready:self.bucket_ready.get(),
                combine ? {bix:combined_hi.slice::<20,12>(),bucket_ready:Bit::One},
                rx_end ? {
                    st: mux(plain, U::<3>::from(WAIT), U::<3>::from(IDLE)),
                    valid: rx_valid,
                },
                auth ? { key_read: credentials, cmac_k1: subkey },
                rlq: word_rd,
                m_t: mux(take_m, U::<6>::from(0u8), mux(Bit::from(self.m_t.get() == U::<6>::from(63u8)), U::<6>::from(63u8), self.m_t.get() + U::<6>::from(1u8))),
                take_m ? {
                    st: U::<3>::from(RECV),
                    sel6: pick6,
                    rr: pick6,
                    pos: U::<7>::from(0u8),
                    ext_left: U::<14>::from(0u8), ext_short: Bit::Zero, ext_bad: Bit::Zero,
                    bad_word: Bit::Zero,
                    signed: Bit::Zero,
                    auth_pos: U::<11>::from(0u8),
                    auth_len: mux(auth_meta_ok, n_len.slice::<0, 11>(), U::<11>::from(0u8)),
                    covered_len: n_len.slice::<0, 11>() - 20u8,
                    ok0: Bit::Zero,
                    m_src: n_src,
                    m_dst: n_dst,
                    m_sport: n_sport,
                    m_esrc: n_esrc,
                    m_rxts: wire_timestamp(n_rxts),
                    hx: key.slice::<0,32>().zext::<64>(),
                    hi_x:key.slice::<32,32>(),hi_acc:U::<32>::from(0u8),bucket_ready:Bit::Zero,hash_ready:Bit::Zero,
                    hm: h_a,
                    hacc: h_b,
                    hs: U::<6>::from(0u8),
                },
                h_run ? {
                    hx: hx >> 2u32,
                    hm: hm << 2u32,
                    hacc: hacc_n,
                    hs: hs + U::<6>::from(1u8),
                    hi_x:self.hi_x.get()>>2u32,hi_acc:hi_acc_n,
                },
                Bit::One ? {
                    rng_x: rng_n,
                    rng_w: rw_ + U::<64>::from(RNG_WEYL),
                },
                take & Bit::from(pos < max_length) ?
                    pos: mux(Bit::from(pos + count > max_length), max_length, pos + count),
                take & extension & !auth ? { ext_left: ext_left, ext_short: ext_short, ext_bad: ext_bad },
                take_auth & !full_word ? bad_word: Bit::One,
                take_auth & Bit::from(pos < 16u8) ? cmac_a: a.concat::<32, 128>(data),
                take_auth & Bit::from(pos >= 16u8) & Bit::from(pos < 32u8) ?
                    cmac_b: b.concat::<32, 128>(data),
                take_auth & Bit::from(pos >= 32u8) & Bit::from(pos < 48u8) ?
                    cmac_c: c.concat::<32, 128>(data),
                covered_take & extension ? { ext_left: ext_left, ext_bad: ext_bad | complement },
                auth_take ? auth_pos: auth_next,
                covered_take ? auth_shift: packed.slice::<0, 96>(),
                covered_take & (complete_block | final_word) ?
                    auth_blocks.at(auth_pos.slice::<4, 7>()): auth_block_data,
                auth ? auth_block: self.auth_blocks.read(block),
                auth_take & Bit::from(auth_pos == covered_len) ? {
                    wire_id: data,
                    key_slot: (data - 1u8).slice::<0, 10>(),
                },
                auth_take & Bit::from(auth_pos > covered_len) ?
                    wire_tag: self.wire_tag.get().concat::<32, 128>(data),
                start_verify ? {
                    st: U::<3>::from(VERIFY),
                    signed: Bit::One,
                    key: raw_key,
                    aes_state: a ^ raw_key,
                    aes_key: first_round_key,
                    aes_first_key: first_round_key,
                    aes_column: U::<2>::from(0u8),
                    aes_round: U::<4>::from(1u8),
                    aes_rcon: U::<8>::from(1u8),
                    aes_block: U::<7>::from(1u8),
                },
                aes_run ? { aes_cols: result, aes_column: column + 1u8 },
                aes_run & column_last ? {
                    aes_state: result,
                    aes_key: next_round_key,
                    aes_round: round + 1u8,
                    aes_rcon: rcon,
                },
                block_end & !block_last ? {
                    aes_state: next_block ^ aes_secret,
                    aes_key: self.aes_first_key.get(),
                    aes_round: U::<4>::from(1u8),
                    aes_rcon: U::<8>::from(1u8),
                    aes_block: block + 1u8,
                },
                block_end & block_last ? st: mux(
                    Bit::from(st == VERIFY), U::<3>::from(CHECK), U::<3>::from(OUT)),
                auth & Bit::from(st == CHECK) ? st: mux(
                    Bit::from(reply_tag == self.wire_tag.get()), U::<3>::from(WAIT), U::<3>::from(IDLE)),
                signed & done & go ? {
                    cmac_a: n_ra, cmac_b: n_rb, cmac_c: n_rc.zext::<128>(),
                },
                signed & send_o & at40 ? cmac_c: c.slice::<0, 64>().concat::<64, 128>(t3),
                start_sign ? {
                    st: U::<3>::from(SIGN),
                    aes_state: a ^ aes_secret,
                    aes_key: self.aes_first_key.get(),
                    aes_column: U::<2>::from(0u8),
                    aes_round: U::<4>::from(1u8),
                    aes_rcon: U::<8>::from(1u8),
                    aes_block: U::<7>::from(1u8),
                },
                take & Bit::from(pos == 0) ? m_b0: data.slice::<24,8>(),
                done ? m_go: go,
                send_o & at40 ? classic_t3: !kod & !self.xl_used.get(),
                send_o & at40 ? m_t3: t3,
                done ? { m_ra: n_ra, m_rb: n_rb, m_rc: n_rc },
                take & Bit::from(pos == 0) ? {
                    ok0: hdr_ok,
                    vn: vn,
                },
                take & Bit::from(pos == 0) ? poll: data.slice::<8,8>(),
                take & in_ts ? org: org_sh,
                done & valid ? rl.at(bucket): word_n,
                done ? {
                    st: mux(go, U::<3>::from(META), U::<3>::from(IDLE)),
                    kod: go_k,
                    ra: n_ra,
                    rb: n_rb,
                    rc: n_rc,
                },
                send_m ? {
                    st: U::<3>::from(OUT),
                    k: U::<7>::from(0u8),
                },
                send_o ? {
                    k: k + U::<7>::from(4u8),
                    ra: ra_n,
                    rb: rb_sh,
                    rc: rc << 32u32,
                },
                send_o & o_last ? st: U::<3>::from(IDLE),
            });
        }
    }
}
