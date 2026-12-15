// SPDX-License-Identifier: Apache-2.0
//! Native NTP server: twelve request/reply words, explicit hash/BRAM wait.
//! Hash = key_low32*m + ((key_high32*m mod2^32)<<32) + additive, mod2^64.
//! Two radix4 lanes take16 cycles; one registered merge precedes the BRAM read.
//! Positions remain byte offsets but advance by the number of valid lanes.
use super::comp::{mux, Clock, DefaultClock, In, Mem, Reg, Rx, Tx, Unit};
pub use super::ntp_server::NtpReplyMeta;
use super::ntp_server::{KOD_RATE, NTP_LEN, NTP_PORT, RNG_WEYL};
use super::stream::Meta;
use super::stream32::{word_bytes, FrameWord32};
use txhdl::types::{Bit, U};
use txhdl::{check, lower, with, Trace};
const IDLE: u8 = 0;
const RECV: u8 = 1;
const META: u8 = 2;
const OUT: u8 = 3;
const WAIT: u8 = 4;

#[derive(Trace, Default)]
pub struct NtpServer32 {
    /// IDLE, RECV, META, OUT.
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
    /// Payload bytes taken, saturating at 48.
    pub pos: Reg<U<6>>,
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
    /// Reply bytes sent (0..=47).
    pub k: Reg<U<6>>,
    /// `(time >> 32) + tx_latency` of the previous cycle.
    pub t3p: Reg<U<64>>,
    /// Registered read of the rate-limiter table: `rl[bix]` of the previous
    /// cycle. `bix` is final 33 cycles after a request is taken and the
    /// WAIT adds the read latency explicitly; it never relies on byte reception
    /// hiding32 hash cycles. It cuts the path
    /// `bix` -> table read -> compare -> table write into two.
    pub rlq: Reg<U<32>>,
    /// Rate limiter: `{sec[15:0], cnt[15:0]}` per bucket. The registered
    /// read through `rlq` permits block RAM; keep bitstream zero initialization.
    #[ram_style("block")]
    pub rl: Mem<U<32>, 4096, DefaultClock>,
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

#[lower]
impl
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
        ),
        (Tx<NtpReplyMeta>, Tx<FrameWord32>),
    > for NtpServer32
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
        ),
        (reply_meta, reply): (Tx<NtpReplyMeta>, Tx<FrameWord32>),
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
            let count = word_bytes(mux(sel6, b6.keep, b4.keep)).zext::<6>();
            let rx_valid = self.ok0.get() & Bit::from(pos + count >= 48u8) & !err;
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
            let sec = now.slice::<64, 16>();
            let word_rd = self.rl.read(bucket);
            let word = self.rlq.get();
            let same = Bit::from(word.slice::<16, 16>() == sec);
            let cnt = mux(same, word.slice::<0, 16>(), U::<16>::from(0u16));
            let lim = rate_limit.get();
            let unl = Bit::from(lim == U::<16>::from(0u16));
            let allowed = unl | Bit::from(cnt < lim);
            let cnt_n = mux(allowed & !unl, cnt + U::<16>::from(1u16), cnt);
            let word_n = (sec.zext::<32>() << 16u32) | cnt_n.zext::<32>();
            // Over the limit: a leaked request is answered like an allowed
            // one but not counted (F2).
            let leaked = !allowed & leak_hit;
            let go_n = valid & (allowed | leaked);
            let go_k = valid & !allowed & !leaked & kod_enable.get();
            let go = go_n | go_k;

            // Reply image (cycle L).
            let s_in = stratum.get();
            let sync = synced.get()
                & Bit::from(s_in != U::<8>::from(0u8))
                & Bit::from(s_in < U::<8>::from(16u8));
            let alarm = go_k | !sync;
            let li = mux(alarm, U::<2>::from(3u8), U::<2>::from(0u8));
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
            let n_rb = (n_rts.zext::<128>() << 64u32) | org_now.zext::<128>();
            let n_rc = mux(go_k, org_now, self.m_rxts.get());

            // ---------------------------------------------------- META
            let send_m = is_meta & reply_meta.ready();
            if send_m.to_bool() {
                reply_meta.send(NtpReplyMeta {
                    family: sel6,
                    dst_ip: self.m_src.get(),
                    src_ip: self.m_dst.get(),
                    dst_mac: self.m_esrc.get(),
                    sport: U::<16>::from(NTP_PORT),
                    dport: self.m_sport.get(),
                    len: U::<16>::from(NTP_LEN),
                });
            }

            // ---------------------------------------------------- OUT
            let rx = self.m_rxts.get();
            let t3p = self.t3p.get();
            let t3c = mux(Bit::from(t3p < rx), rx, t3p);
            let t3 = mux(kod, org, t3c);
            let at40 = Bit::from(k == 40);
            let o_last = Bit::from(k == 44);
            let send_o = is_out & reply.ready();
            let data_o = mux(at40, t3.slice::<32, 32>(), ra.slice::<96, 32>());
            if send_o.to_bool() {
                reply.send(FrameWord32 {
                    data: data_o,
                    keep: U::<4>::from(15u8),
                    last: o_last,
                    err: Bit::Zero,
                });
            }
            let ra_sh = (ra << 32u32) | rb.slice::<96, 32>().zext::<128>();
            let ra_n = mux(at40, t3.zext::<128>() << 96u32, ra_sh);
            let rb_sh = (rb << 32u32) | rc.slice::<32, 32>().zext::<128>();

            check!(
                !done | Bit::from(self.hs.get() == 16u8) & self.bucket_ready.get(),
                "native32 limiter decision waits for both hash lanes and their merge"
            );
            check!(
                !done | Bit::from(self.rlq.get() == word_rd),
                "native32 limiter decision uses the completed synchronous BRAM read"
            );
            check!(
                Bit::from(pos <= 48u8),
                "native32 request position saturates at48 bytes"
            );
            check!(
                !send_o | Bit::from(k <= 44u8),
                "native32 reply has exactly twelve words"
            );
            check!(
                !send_o | Bit::from((k & 3u8) == 0u8),
                "native32 reply word offsets are aligned"
            );
            with!(self <= {
                t3p: now.slice::<32, 64>() + tx_latency.get(),
                hash_ready:self.bucket_ready.get(),
                combine ? {bix:combined_hi.slice::<20,12>(),bucket_ready:Bit::One},
                rx_end ? {st:U::<3>::from(WAIT),valid:rx_valid},
                rlq: word_rd,
                m_t: mux(take_m, U::<6>::from(0u8), mux(Bit::from(self.m_t.get() == U::<6>::from(63u8)), U::<6>::from(63u8), self.m_t.get() + U::<6>::from(1u8))),
                take_m ? {
                    st: U::<3>::from(RECV),
                    sel6: pick6,
                    rr: pick6,
                    pos: U::<6>::from(0u8),
                    ok0: Bit::Zero,
                    m_src: n_src,
                    m_dst: n_dst,
                    m_sport: n_sport,
                    m_esrc: n_esrc,
                    m_rxts: n_rxts,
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
                take & Bit::from(pos < 48) ? pos: mux(Bit::from(pos+count>48u8),U::<6>::from(48u8),pos+count),
                take & Bit::from(pos == 0) ? m_b0: data.slice::<24,8>(),
                done ? m_go: go,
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
                    k: U::<6>::from(0u8),
                },
                send_o ? {
                    k: k + U::<6>::from(4u8),
                    ra: ra_n,
                    rb: rb_sh,
                    rc: rc << 32u32,
                },
                send_o & o_last ? st: U::<3>::from(IDLE),
            });
        }
    }
}
