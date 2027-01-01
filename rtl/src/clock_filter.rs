// SPDX-License-Identifier: Apache-2.0
//! RFC 5905 clock filter (task T4.3), domain `DefaultClock`: 4 peers x 8
//! stages, sequential (area over speed), bit-exact with the Python reference
//! `tools/golden/ntpclient/filter.py` (the executable form of this text) and
//! replayed against `tools/golden/ntpclient/vectors/filter.txt` by
//! `rtl/tests/clock_filter.rs`. Interface types: `ntp_types.rs` (`Sample` in,
//! `PeerStat` out; 32.32 times, offsets signed two's complement in `U<64>`).
//!
//! # Ports
//!
//! * `samples: Rx<Sample>`: one reply of a peer (`peer` = index 0..=3).
//! * `miss: Rx<PollMiss>`: an unanswered poll or an association withdrawal.
//! * `local_ids`, `peer_ids`: static 32-bit RefIDs, low word first
//!   (IPv4, link-local, global IPv6 and upstream slots 0..3 respectively).
//! * `stats: Tx<PeerStat>`: exactly one transaction per admitted event, for the
//!   peer of that event, in the order the events were taken.
//!
//! The ageing reference is the t4 of the samples.
//!
//! # Port timing
//!
//! The unit is a sequencer (`st`, 14 states). In `S_IDLE` it takes an event
//! (`recv_if`) in the first cycle the event is visible at the head of its
//! channel: `samples` first when both channels hold one (a miss waits), else
//! `miss`. The generation of the sample must be at least that of the last
//! admitted sample. Only a sample advances the generation. A miss belongs
//! to the current usable generation or is discarded. Discarded events
//! drain in IDLE without changing any peer or producing a statistic.
//! The unit stores an admitted event at the end of that cycle. The event is processed without interruption; events
//! arriving meanwhile wait on their channels (the unit never takes one outside
//! `S_IDLE`). At the end the unit stays in `S_OUT` until `stats.ready()`, sends
//! the `PeerStat` in that cycle and returns to `S_IDLE` (a stalled consumer
//! stalls the unit, nothing is lost or reordered). A new event can be taken
//! the cycle after the `PeerStat` is sent.
//!
//! # Cycles per event
//!
//! From the cycle an event is admitted to the cycle `stats`
//! carries the `PeerStat` (consumer always ready), at most
//! [`MAX_EVENT_CYCLES`] = 640 (the worst case measured through the channels is
//! 611). Counting in
//! states: 1 (intake) + ageing pass (1 per age without a sample, 18 per age
//! with one: 1 + 16 multiplier steps + 1; plus 1 to finish: at most 146) +
//! ranks (rank 0: 1 + at most 8 scan + 1; each further rank with a candidate:
//! 1 + at most 8 + 1 + at most 37 multiplier steps + 1; each rank without
//! candidate: 1; plus 1 to finish: at most 10 + 7 x 48 + 1) + finish 1 +
//! (when accepted or refreshed with m >= 2) division 75 + 1 + square root 38, + accept
//! 1 + send 1 = 610, plus 2 for the channels. A `miss` on a peer without
//! samples takes about 22 cycles. At 100 MHz: below 6.4 us for events at most
//! every 16 s.
//!
//! # State per peer (storage)
//!
//! Distributed RAM / LUT registers, nothing is ever read in a different cycle
//! than it is needed (asynchronous reads):
//!
//! * the 8 stages as a ring of 8 slots `{offset, delay, disp, t4}` (4 memories
//!   32 x 64 bits, index `{peer, slot}`) and a head pointer `head` (3 bits).
//!   Age `j` (0 = newest) is at slot `(head + j) mod 8`. An event does
//!   `head = head - 1 (mod 8)`, so the new sample goes to age 0 and the oldest
//!   falls out; no data is moved;
//! * `reach` (8 bits), bit j = the poll of age j was answered; it is also the
//!   validity mask of the stages (bit j of `reach` = stage j holds a real
//!   sample), because a sample and a miss both shift the ring and `reach`;
//! * `tnow`: t4 of the last sample inserted (ageing reference, see below);
//! * `tlast` (t4 of the best sample of the last accepted update) and `hv`
//!   (an update was accepted: a result exists);
//! * metadata of the last sample inserted: stratum, leap, ref_id, root_delay,
//!   root_disp (`p_meta`, 106 bits);
//! * the stored result `{offset, delay, disp, jitter}` of the last accepted
//!   update (4 x 64 bits).
//!
//! # Behaviour (what `PeerStat` is, bit exact)
//!
//! **Intake.** Each new sample generation invalidates all four histories.
//! A miss carries the generation of the poll decision and a peer index.
//! A withdrawal in this generation immediately invalidates all eight stages
//! and the stored estimate of that peer. The resulting invalid statistic
//! removes its vote from selection. Only a new sample can restore the peer.
//! A peer still silent in the current generation starts empty. Tags
//! with bit 15 set are exhausted and never insert a sample.
//! A secondary identifying this machine or itself as its
//! source invalidates that peer's estimate and eight stages immediately.
//! This prevents a short-delay loop sample from winning after recovery.
//! A transition to or from a different configured parent starts a
//! new window. At the output handshake the filter invalidates all
//! histories leading to a cycle or a missing configured parent. Selection
//! sees the same event in order and removes those votes in DIST. Both
//! blocks do this locally so neither needs a feedback path or a wider link.
//! Otherwise `sample`: `reach = (reach << 1 | 1) & 0xFF`, `head -= 1`, the
//! fields offset/delay/disp/t4 are stored at age 0, `tnow = sample.t4`, the
//! metadata replaces the old one. `miss`: `reach = (reach << 1) & 0xFF`,
//! `head -= 1` (an empty stage is shifted in; RFC 5905: the poll process calls
//! `clock_filter(p, 0, 0, MAXDISP)`), `tnow`, metadata and result unchanged.
//! `Sample.t4` is stored as given: no check that it is newer than anything.
//!
//! **The run** (after every event, for the peer of the event, `now = tnow`):
//!
//! 1. Ageing. For each age j with `reach[j] = 1`: `d = (tnow - t4_j) mod 2^64`,
//!    set to 0 if `d >= 2^63` (a stage after `tnow`), `aged_j = disp_j +
//!    floor(PHI_Q32 * d / 2^32)` (PHI_Q32 = 64425, i.e. 15 ppm; `d` is a
//!    32.32 duration, the product is formed exactly in 80 bits, the shift
//!    floors, the sum is formed in 80 bits). The stored `disp_j` is never
//!    modified: the ageing is recomputed from the stored sample each time, it
//!    does not compound. The stage is *usable* iff `aged_j < MAXDISP`
//!    (MAXDISP = 16 s = 2^36; RFC: a sample with dispersion >= MAXDISP is
//!    invalid). Stages with `reach[j] = 0` are not usable.
//! 2. Sorting. The usable stages are ranked by increasing `delay` (unsigned
//!    64 bits): rank r is found by scanning the ages 0, 1, .., 7 and keeping
//!    the first stage that has a strictly smaller delay than the best so far,
//!    so **ties go to the newest stage** (smallest age). `m` = number of
//!    usable stages.
//! 3. Dispersion: `disp = sum_{r=0}^{7} term_r` with `term_r = aged_{rank r}
//!    >> (r + 1)` (logical shift, floor, per term) for `r < m` and `term_r =
//!    MAXDISP >> (r + 1)` for `r >= m`. So one sample alone gives
//!    `aged_0/2 + MAXDISP * (1/4 + .. + 1/256)` (about 8 s) and the
//!    dispersion only falls under 1 s after about 5 usable samples (this is
//!    the RFC rule: empty and expired entries count as MAXDISP). The sum is
//!    below 2^36 + 2^35 < 2^37 (every `aged < 2^36`, no overflow of 64 bits).
//! 4. Jitter. `m <= 1`: 0. Else, for every rank r in 1..m: the true
//!    difference of the two signed offsets `|offset_r - offset_0|` (computed
//!    without wrap: both values are signed 64-bit, the difference is below
//!    2^64) saturated at MAXDISP, squared exactly (<= 2^72), summed
//!    (`jsum` <= 7 x 2^72 < 2^75), then `jitter = isqrt(jsum // (m - 1))`:
//!    unsigned floor division by m-1 (restoring divider, 75 steps) then the
//!    floor integer square root (digit by digit, 38 steps; equal to
//!    `math.isqrt`). RFC 5905 §10: RMS of the differences to the best sample
//!    over the n-1 others. So `jitter <= MAXDISP` (a saturated difference
//!    reads as 16 s), the precision floor is not applied (selection does it).
//! 5. Acceptance (RFC 5905 A.5.2 `if (f[0].t - p->t <= 0) return`): the
//!    result is accepted iff `m >= 1` and (`hv = 0` or `t4_0` of the best
//!    sample is strictly newer than `tlast`): `newer(a, b) = a != b and
//!    ((a - b) mod 2^64) < 2^63` (era-modular compare of 32.32 times). If
//!    accepted: stored result = `(offset_0, delay_0, disp, jitter)`, `tlast =
//!    t4_0`, `hv = 1`. If not (no usable stage, or the best stage is the one
//!    already used or an older one): the stored result, `tlast` and `hv` are
//!    unchanged, all four fields together. A stage is thus used by at most one
//!    update and the reported `t4` never goes back within a generation (in
//!    the era-modular sense); a sample with a worse delay does not replace an older
//!    better one until the older one leaves the 8 stages or its aged
//!    dispersion reaches MAXDISP.
//!
//! **Output** (`PeerStat`, one per admitted event, `peer` = peer of the event):
//! `offset, delay, disp, jitter, t4` = stored result and `tlast` (all 0 while
//! `hv = 0`). While the retained sample is still the best, report the
//! window's recomputed dispersion and jitter without advancing its timestamp.
//! A refresh requires identical t4, offset and delay. A different best with
//! a reused t4 cannot replace the accepted estimate or its uncertainty. A new
//! clock epoch clears every peer's reach history and estimate.
//! `reach` = the new `reach`; `stratum, leap, ref_id, root_delay,
//! root_disp` = metadata of the last admitted sample for this peer (all 0
//! before its first sample in this generation or after withdrawal).
//! `valid = hv and reach != 0 and
//! 1 <= stratum <= 15 and leap != 3`. A peer whose only samples were never
//! usable (e.g. `disp >= MAXDISP`) reports `valid = 0` and the zeros above,
//! with `reach` and the metadata set.
//!
//! # Ranges and assumptions
//!
//! * Registers: `rem`/`dnm` 5 bits, divider/radicand/root/product registers
//!   80 bits, everything else <= 64 bits (no register above 128 bits).
//! * The serial multiplier handles `a` (<= 2^64) x `b` (< 2^37) and the
//!   ageing `PHI_Q32` x `d`; it needs `bit_length(b)` cycles (b = PHI_Q32:
//!   exactly 16; b = a saturated difference: at most 37, at least 1).
//! * Offsets may be anywhere in the 64-bit two's complement range
//!   (about +-2^31 s); the comparison `offset_r >= offset_0` is signed (bias
//!   trick `x ^ 2^63`).
//! * `peer` is 2 bits: every index is a peer, there is no out-of-range case.
//! * On reset or a new generation a four-bit mask invalidates all histories. Distributed
//!   RAM may retain its data, but the first event starts with reach and
//!   result validity cleared, including when that event is a miss.
//!
//! # Invariants the formal properties can be written from
//!
//! * `st` is in 0..=13; `S_IDLE` iff no event is being processed; an event is
//!   taken only in `S_IDLE`, never `samples` and `miss` in the same cycle, a
//!   pending `samples` event is taken before a pending `miss` one;
//! * exactly one `stats` per admitted event, with `peer` = the peer taken, and
//!   `stats` only in `S_OUT`; no memory of a peer other than `cp` changes
//!   after the intake cycle;
//! * `reach` shifts by one bit from zero on a restart or withdrawal and from
//!   its previous value otherwise. The low bit records insertion of a sample.
//!   `valid = 1` implies nonzero reach, `hv`, stratum 1..=15 and leap != 3.
//! * counters stay in range: `jj <= 8`, `r <= 8`, `mcnt <= 8` and `mcnt` = the
//!   popcount of `pm` (ranked stages), `pm` is a subset of `um`; `it <= 74`;
//! * `jitter` of the stored result `<= MAXDISP`; `disp < 2^37`; `jitter = 0`
//!   when the update used `m = 1`;
//! * the accepted `offset`/`delay` are those of the minimum-delay usable stage
//!   (`delay_0 <= delay_r` for every usable stage r; equality only if the
//!   chosen one is the newer), and `t4` of an accepted result is strictly
//!   newer than the previous one (era-modular);
//! * an ordinary miss preserves the stored offset/delay/disp/jitter/t4 unless the run
//!   accepts a result, which needs a stage newer than `tlast` (a miss adds no
//!   stage: it can only expire stages, so after a miss the result is
//!   unchanged except when ageing made the previous best leave the usable set
//!   and a newer stage becomes best).
//!
//! # Deviations from RFC 5905 (decided here, to confirm)
//!
//! * Dispersion of stored samples is aged on the fly (PHI x (tnow - t4_j),
//!   recomputed, floor) instead of being incremented in the register at each
//!   update; same value up to rounding, without compounding. On a `miss`
//!   there is no clock, so `tnow` is the t4 of the last sample inserted: the
//!   ageing between that sample and the miss is accounted for by the consumers
//!   from `PeerStat.t4` (RFC: the root distance adds PHI x (clock - t)).
//! * The jitter is over the usable stages only (m of them), dividing by m - 1;
//!   no precision floor; the popcorn spike suppressor (RFC SGATE) is not
//!   implemented. The accepted tuple stays intact until a fresh best wins.
//!   The outgoing uncertainty follows the live window while that best remains.
//! * An ordinary loss shifts an empty stage into the window and preserves
//!   current metadata. An explicit withdrawal clears reach, metadata and
//!   result validity in one operation. Outstanding RAM contents are masked.
//!
//! # Formal
//!
//! The `check!`/`cover!` are written by the orchestrator (row "Filtre/sélection"
//! of `docs/formal.md`) from the invariants above.
use super::comp::{mux, Clock, DefaultClock, In, Mem, Reg, Rx, Tx, Unit};
use super::ntp_types::{blocked_refs, parents, peer_id, PeerStat, PollMiss, Sample, PHI_Q32};
use txhdl::types::{Bit, U};
use txhdl::{check, cover, lower, with, Trace};

/// Stages of the filter (RFC 5905 NSTAGE).
pub const NSTAGE: usize = 8;
/// RFC 5905 MAXDISP, 16 s in 32.32.
pub const MAXDISP: u64 = 16 << 32;
/// Upper bound of the cycles from an event being visible at the head of its
/// channel to the cycle `stats` is accepted (consumer always ready).
pub const MAX_EVENT_CYCLES: u64 = 640;

const S_IDLE: u8 = 0;
const S_AGE: u8 = 1;
const S_MUL: u8 = 2;
const S_AGEF: u8 = 3;
const S_RANK: u8 = 4;
const S_SCAN: u8 = 5;
const S_PICK: u8 = 6;
const S_JACC: u8 = 7;
const S_FIN: u8 = 8;
const S_DIV: u8 = 9;
const S_SQ0: u8 = 10;
const S_SQ: u8 = 11;
const S_ACC: u8 = 12;
const S_OUT: u8 = 13;

/// Memory index of the stage of age `j` of peer `p`: `{p, (head + j) mod 8}`.
#[lower]
fn sidx(p: U<2>, h: U<3>, j: U<3>) -> U<5> {
    (p.zext::<5>() << 3u32) | (h + j).zext::<5>()
}

/// `x >> (r + 1)` for `r` in 0..=7 (0 beyond).
#[lower]
fn shr_rank(x: U<37>, r: U<4>) -> U<36> {
    // The rank is 0..7. The mandatory first shift removes the 37th bit;
    // three binary shift stages replace the eight-way wide multiplexer.
    let x = (x >> 1u32).slice::<0, 36>();
    let x = mux(r.bit(0), x >> 1u32, x);
    let x = mux(r.bit(1), x >> 2u32, x);
    let x = mux(r.bit(2), x >> 4u32, x);
    mux(r.bit(3), U::<36>::from(0u8), x)
}

/// `x >> n` for `n` in 0..=7 (0 beyond). Formal only.
#[lower]
fn shr8v(x: U<8>, n: U<4>) -> U<8> {
    mux(
        n == 0,
        x,
        mux(
            n == 1,
            x >> 1u32,
            mux(
                n == 2,
                x >> 2u32,
                mux(
                    n == 3,
                    x >> 3u32,
                    mux(
                        n == 4,
                        x >> 4u32,
                        mux(
                            n == 5,
                            x >> 5u32,
                            mux(n == 6, x >> 6u32, mux(n == 7, x >> 7u32, U::<8>::from(0u8))),
                        ),
                    ),
                ),
            ),
        ),
    )
}

/// `1 << n` for `n` in 0..=7 (0 beyond).
#[lower]
fn onehot8(n: U<4>) -> U<8> {
    mux(
        n == 0,
        U::<8>::from(1u8),
        mux(
            n == 1,
            U::<8>::from(2u8),
            mux(
                n == 2,
                U::<8>::from(4u8),
                mux(
                    n == 3,
                    U::<8>::from(8u8),
                    mux(
                        n == 4,
                        U::<8>::from(16u8),
                        mux(
                            n == 5,
                            U::<8>::from(32u8),
                            mux(
                                n == 6,
                                U::<8>::from(64u8),
                                mux(n == 7, U::<8>::from(128u8), U::<8>::from(0u8)),
                            ),
                        ),
                    ),
                ),
            ),
        ),
    )
}

/// Number of bits set. Formal only.
#[lower]
fn pc8(x: U<8>) -> U<4> {
    x.bit(0).zext::<4>()
        + x.bit(1).zext::<4>()
        + x.bit(2).zext::<4>()
        + x.bit(3).zext::<4>()
        + x.bit(4).zext::<4>()
        + x.bit(5).zext::<4>()
        + x.bit(6).zext::<4>()
        + x.bit(7).zext::<4>()
}

/// Largest dispersion sum after `n` ranks: `MAXDISP * (1 - 2^-n)`, `n` in
/// 0..=8 (the value of 8 beyond). Formal only.
#[lower]
fn dbound(n: U<4>) -> U<64> {
    mux(
        n == 0,
        U::<64>::from(0u64),
        mux(
            n == 1,
            U::<64>::from(34359738368u64),
            mux(
                n == 2,
                U::<64>::from(51539607552u64),
                mux(
                    n == 3,
                    U::<64>::from(60129542144u64),
                    mux(
                        n == 4,
                        U::<64>::from(64424509440u64),
                        mux(
                            n == 5,
                            U::<64>::from(66571993088u64),
                            mux(
                                n == 6,
                                U::<64>::from(67645734912u64),
                                mux(
                                    n == 7,
                                    U::<64>::from(68182605824u64),
                                    U::<64>::from(68451041280u64),
                                ),
                            ),
                        ),
                    ),
                ),
            ),
        ),
    )
}

/// Sorting relation of the minimum-delay stage (`best`, age `bj`) against the
/// stage of age `k` (delay `dk`): the same stage, a strictly smaller delay, or
/// the same delay and newer (smaller age). Formal only.
#[lower]
fn minrel(best: U<64>, bj: U<3>, dk: U<64>, k: U<3>) -> Bit {
    Bit::from(bj == k) | Bit::from(best < dk) | (Bit::from(best == dk) & Bit::from(bj < k))
}

#[derive(Trace, Default)]
pub struct ClockFilter {
    /// State of the sequencer (`S_*`).
    pub st: Reg<U<4>>,
    /// Peer being processed.
    pub cp: Reg<U<2>>,
    /// Head pointer of peer `cp` (copy of `p_head[cp]`, written at the intake).
    pub hd: Reg<U<3>>,
    /// Age counter (0..=8) of the ageing pass and of the scan.
    pub jj: Reg<U<4>>,
    /// Remaining reach bits (shifted right) during the ageing pass.
    pub rm: Reg<U<8>>,
    /// Usable stages, bit j = age j (built by shifting in at the top).
    pub um: Reg<U<8>>,
    /// Stages already ranked.
    pub pm: Reg<U<8>>,
    /// Rank being filled (0..=8).
    pub r: Reg<U<4>>,
    /// Candidates still to scan (shifted right), one-hot position, best one-hot.
    pub cm: Reg<U<8>>,
    pub oh: Reg<U<8>>,
    pub bm: Reg<U<8>>,
    /// Age of the best candidate found so far, its delay, found flag.
    pub bj: Reg<U<3>>,
    pub bdly: Reg<U<64>>,
    pub found: Reg<Bit>,
    /// Serial multiplier: multiplicand (shifted left), multiplier (shifted
    /// right), accumulator, and where to go on (0 = ageing, 1 = jitter).
    pub ma: Reg<U<80>>,
    pub mb: Reg<U<64>>,
    pub macc: Reg<U<80>>,
    pub mk: Reg<Bit>,
    /// Dispersion sum, strictly below MAXDISP (2^36), in full 32.32 precision.
    pub dsum: Reg<U<36>>,
    /// Sum of squared offset differences, and number of filled ranks.
    pub jsum: Reg<U<80>>,
    pub mcnt: Reg<U<4>>,
    /// Best sample (rank 0): offset, delay, t4.
    pub off0: Reg<U<64>>,
    pub dly0: Reg<U<64>>,
    pub t40: Reg<U<64>>,
    /// Report the current window without writing a new accepted estimate.
    pub refresh: Reg<Bit>,
    pub latest_ok: Reg<Bit>,
    /// Divider (dividend in `dv`, quotient in `q`, remainder, divisor) and
    /// square root (radicand in `dv`, root in `q`, remainder) state.
    pub dv: Reg<U<80>>,
    pub q: Reg<U<80>>,
    pub rem: Reg<U<5>>,
    pub dnm: Reg<U<5>>,
    pub sq_rem: Reg<U<40>>,
    pub it: Reg<U<7>>,
    // Monitors (only read by check!/cover!; pruned in synthesis). Captured at
    // the intake of an event: the event, and the state of its peer before it.
    pub m_busy: Reg<Bit>,
    pub m_s: Reg<Bit>,
    pub m_peer: Reg<U<2>>,
    pub m_pr: Reg<U<8>>,
    pub m_ph: Reg<U<3>>,
    pub m_soff: Reg<U<64>>,
    pub m_sdly: Reg<U<64>>,
    pub m_sdsp: Reg<U<64>>,
    pub m_st4: Reg<U<64>>,
    pub m_sstr: Reg<U<8>>,
    pub m_slp: Reg<U<2>>,
    pub m_srid: Reg<U<32>>,
    pub m_srdl: Reg<U<32>>,
    pub m_srds: Reg<U<32>>,
    pub m_hv: Reg<Bit>,
    pub m_tl: Reg<U<64>>,
    pub m_ro: Reg<U<64>>,
    pub m_rd: Reg<U<64>>,
    pub m_rs: Reg<U<64>>,
    pub m_rj: Reg<U<64>>,
    /// The run accepted a result (set in `S_ACC`); age of the rank 0 stage.
    pub m_acc: Reg<Bit>,
    pub m_b0: Reg<U<3>>,
    /// Witness age of the sorting properties: they are stated for the stage of
    /// age `m_w` only, and `m_w` counts the idle cycles (mod 8) and is frozen
    /// during a run. An idle unit changes nothing else and the environment may
    /// wait any number of cycles before an event, so every reachable state of
    /// the unit is reached with each of the eight values: the properties hold
    /// for every age (one symbolic age instead of eight copies: the solver
    /// does not finish on the eight copies together).
    pub m_w: Reg<U<3>>,
    /// Witness memory address `{peer, slot}` of the frame properties (same
    /// idle counter argument, 32 values), and what the memories held at the
    /// witness address of the next cycle, with the only writes allowed.
    pub m_wa: Reg<U<5>>,
    pub q_off: Reg<U<64>>,
    pub q_dly: Reg<U<64>>,
    pub q_dsp: Reg<U<37>>,
    pub q_t4: Reg<U<64>>,
    pub q_head: Reg<U<3>>,
    pub q_reach: Reg<U<8>>,
    pub q_tnow: Reg<U<64>>,
    pub q_meta: Reg<U<106>>,
    pub q_hv: Reg<Bit>,
    pub q_tlast: Reg<U<64>>,
    pub q_roff: Reg<U<64>>,
    pub q_rdly: Reg<U<64>>,
    pub q_rdsp: Reg<U<64>>,
    pub q_rjit: Reg<U<64>>,
    pub q_ws: Reg<Bit>,
    pub q_tk: Reg<Bit>,
    pub q_tks: Reg<Bit>,
    pub q_acc: Reg<Bit>,
    /// The `q_*` monitors hold a snapshot (0 in the cycle after a reset: the memories are not reset).
    pub q_v: Reg<Bit>,
    // Per stage storage, index {peer, slot}.
    #[distributed]
    pub m_off: Mem<U<64>, 32, DefaultClock>,
    #[distributed]
    pub m_dly: Mem<U<64>, 32, DefaultClock>,
    /// Low 36 bits plus an overflow flag. Ageing only increases dispersion,
    /// so all values at or above MAXDISP stay ineligible.
    #[distributed]
    pub m_dsp: Mem<U<37>, 32, DefaultClock>,
    #[distributed]
    pub m_t4: Mem<U<64>, 32, DefaultClock>,
    /// Aged dispersion of the stage of age j (scratch of the current run).
    #[distributed]
    pub m_eff: Mem<U<37>, 8, DefaultClock>,
    // Per peer state.
    /// One bit per peer for this generation, invalidated independently of RAM.
    pub initialized: Reg<U<4>>,
    /// Declared parents. Only rows in present participate in the graph.
    pub refs0: Reg<U<4>>,
    pub refs1: Reg<U<4>>,
    pub refs2: Reg<U<4>>,
    pub refs3: Reg<U<4>>,
    pub present: Reg<U<4>>,
    pub pending_refs: Reg<U<4>>,
    #[distributed]
    pub p_head: Mem<U<3>, 4, DefaultClock>,
    #[distributed]
    pub p_reach: Mem<U<8>, 4, DefaultClock>,
    #[distributed]
    pub p_tnow: Mem<U<64>, 4, DefaultClock>,
    #[distributed]
    pub p_tlast: Mem<U<64>, 4, DefaultClock>,
    #[distributed]
    pub p_hv: Mem<U<1>, 4, DefaultClock>,
    /// Latest generation admitted from the ordered sample channel.
    pub epoch: Reg<U<16>>,
    /// `{stratum[105:98], leap[97:96], ref_id[95:64], root_delay[63:32], root_disp[31:0]}`.
    #[distributed]
    pub p_meta: Mem<U<106>, 4, DefaultClock>,
    #[distributed]
    pub p_roff: Mem<U<64>, 4, DefaultClock>,
    #[distributed]
    pub p_rdly: Mem<U<64>, 4, DefaultClock>,
    #[distributed]
    pub p_rdsp: Mem<U<36>, 4, DefaultClock>,
    #[distributed]
    pub p_rjit: Mem<U<64>, 4, DefaultClock>,
}

#[lower]
impl Unit<(Rx<Sample>, Rx<PollMiss>, In<U<96>>, In<U<128>>), Tx<PeerStat>> for ClockFilter {
    async fn run(
        &mut self,
        (samples, miss, local_ids, peer_ids): (Rx<Sample>, Rx<PollMiss>, In<U<96>>, In<U<128>>),
        stats: Tx<PeerStat>,
    ) {
        loop {
            DefaultClock::rising().await;
            let st = self.st.get();
            let cp = self.cp.get();
            let jj = self.jj.get();
            let rm = self.rm.get();
            let um = self.um.get();
            let pm = self.pm.get();
            let r = self.r.get();
            let cm = self.cm.get();
            let oh = self.oh.get();
            let bm = self.bm.get();
            let bj = self.bj.get();
            let bdly = self.bdly.get();
            let found = self.found.get();
            let ma = self.ma.get();
            let mb = self.mb.get();
            let macc = self.macc.get();
            let mk = self.mk.get();
            let dsum = self.dsum.get().zext::<64>();
            let jsum = self.jsum.get();
            let mcnt = self.mcnt.get();
            let off0 = self.off0.get();
            let dly0 = self.dly0.get();
            let t40 = self.t40.get();
            let dv = self.dv.get();
            let q = self.q.get();
            let rem = self.rem.get();
            let dnm = self.dnm.get();
            let sq_rem = self.sq_rem.get();
            let it = self.it.get();

            let s_idle = Bit::from(st == S_IDLE);
            let s_age = Bit::from(st == S_AGE);
            let s_mul = Bit::from(st == S_MUL);
            let s_agef = Bit::from(st == S_AGEF);
            let s_rank = Bit::from(st == S_RANK);
            let s_scan = Bit::from(st == S_SCAN);
            let s_pick = Bit::from(st == S_PICK);
            let s_jacc = Bit::from(st == S_JACC);
            let s_fin = Bit::from(st == S_FIN);
            let s_div = Bit::from(st == S_DIV);
            let s_sq0 = Bit::from(st == S_SQ0);
            let s_sq = Bit::from(st == S_SQ);
            let finish = Bit::from(st == S_ACC);
            let refresh = self.refresh.get();
            let s_acc = finish & !refresh;
            let s_out = Bit::from(st == S_OUT);

            let sign64 = U::<64>::from(1u64 << 63);

            // ------------------------------------------------ event intake
            let hs = Bit::from(samples.peek().is_some());
            let hm = Bit::from(miss.peek().is_some());
            let sh = samples.head();
            let epoch = self.epoch.get();
            let take_s = s_idle & hs & Bit::from(sh.epoch >= epoch);
            // The two event channels can arrive out of order. An older
            // miss must not age a fresh sample. A newer miss has no
            // history yet and must not advance the filter on its own.
            let drain_m = s_idle & !hs & hm;
            let loss = miss.head();
            let take_m = drain_m & !epoch.bit(15) & Bit::from(loss.epoch == epoch);
            let take = take_s | take_m;
            let _ = samples.recv_if(s_idle & hs);
            let _ = miss.recv_if(drain_m);
            let mh = loss.peer;
            let ep = mux(take_s, sh.peer, mh);
            // Stratum 1 carries a clock code, never an address. The
            // upstream can reach us through a different address family.
            let local = local_ids.get();
            let circular = Bit::from(sh.stratum >= 2u8) & Bit::from(sh.stratum < 16u8)
                & (Bit::from(sh.ref_id == local.slice::<0, 32>())
                    | Bit::from(sh.ref_id == local.slice::<32, 32>())
                    | Bit::from(sh.ref_id == local.slice::<64, 32>())
                    | Bit::from(sh.ref_id == peer_id(peer_ids.get(), sh.peer)));
            let insert = take_s & !circular & !sh.epoch.bit(15);
            // Invalidate all four rows at once without clearing distributed
            // RAM. A first miss after a step cannot reintroduce a silent
            // peer's old generation, reach or retained winner.
            let peer_bit = onehot8(ep.zext::<4>()).slice::<0, 4>();
            let advance = take_s & Bit::from(sh.epoch != epoch);
            let initialized = mux(advance, U::<4>::from(0u8), self.initialized.get());
            let first = take & Bit::from((initialized & peer_bit) == 0u8);
            // Only a miss admitted for the current generation can withdraw
            // a peer. Ignore the miss channel while a sample has priority.
            let demobilize = take_m & loss.demobilize;
            let refs = parents(peer_ids.get(), sh.ref_id, sh.stratum);
            let old_refs = mux(ep.bit(1),
                mux(ep.bit(0), self.refs3.get(), self.refs2.get()),
                mux(ep.bit(0), self.refs1.get(), self.refs0.get()),
            );
            let reset_peer = first | demobilize | (take_s & (circular | Bit::from(refs != old_refs)));
            let hd_n = self.p_head.read(ep) - U::<3>::from(1u8);
            let previous_reach = mux(reset_peer, U::<8>::from(0u8), self.p_reach.read(ep));
            let rc_n = (previous_reach << 1u32) | insert.zext::<8>();
            let widx = (ep.zext::<5>() << 3u32) | hd_n.zext::<5>();
            let over = Bit::from(sh.disp >= U::<64>::from(MAXDISP));
            let packed_disp = over.zext::<1>().concat::<36, 37>(sh.disp.slice::<0, 36>());
            let meta_n = (sh.stratum.zext::<106>() << 98u32)
                | (sh.leap.zext::<106>() << 96u32)
                | (sh.ref_id.zext::<106>() << 64u32)
                | (sh.root_delay.zext::<106>() << 32u32)
                | sh.root_disp.zext::<106>();

            // ------------------------------------------------ per-peer reads (peer cp)
            // `hd` = `p_head[cp]` during the run (both written at the intake):
            // a register instead of the memory read (task T5.3).
            let head = self.hd.get();
            let tnow = self.p_tnow.read(cp);
            let tlast = self.p_tlast.read(cp);
            let hv = self.p_hv.read(cp).bit(0);
            let jj3 = jj.slice::<0, 3>();
            let sx_j = sidx(cp, head, jj3);
            let sx_b = sidx(cp, head, bj);
            let t4_stage = self.m_t4.read(mux(s_pick, sx_b, sx_j));

            // ------------------------------------------------ S_AGE
            let age_done = Bit::from(jj == 8);
            let has_bit = rm.bit(0);
            let d0 = tnow - t4_stage;
            let d = mux(d0.bit(63), U::<64>::from(0u8), d0);
            let age_load = s_age & !age_done & has_bit;
            let age_skip = s_age & !age_done & !has_bit;

            // ------------------------------------------------ S_MUL
            let mbit = mb.bit(0);
            let macc_n = macc + mux(mbit, ma, U::<80>::from(0u8));
            let mb_n = mb >> 1u32;
            let mul_last = Bit::from(mb_n == 0);

            // ------------------------------------------------ S_AGEF
            let dsp_j = self.m_dsp.read(sx_j);
            let eff = dsp_j.slice::<0, 36>().zext::<37>()
                + macc.slice::<32, 36>().zext::<37>();
            let eff_ok = !dsp_j.bit(36)
                & Bit::from(macc.slice::<68, 12>() == 0)
                & !eff.bit(36);
            let eff_stored = mux(eff_ok, eff, U::<37>::from(MAXDISP));

            // ------------------------------------------------ S_RANK
            let cand = um & !pm;
            let r8 = Bit::from(r == 8);
            let rank_end = s_rank & r8;
            let rank_empty = s_rank & !r8 & Bit::from(cand == 0);
            let rank_scan = s_rank & !r8 & !Bit::from(cand == 0);

            // ------------------------------------------------ S_SCAN
            let dly_j = self.m_dly.read(sx_j);
            let better = cm.bit(0) & (!found | Bit::from(dly_j < bdly));
            let scan_last = Bit::from((cm >> 1u32) == 0);

            // ------------------------------------------------ S_PICK
            let off_b = self.m_off.read(sx_b);
            let eff_b = self.m_eff.read(bj);
            let rank_disp = mux(s_pick, eff_b, U::<37>::from(MAXDISP));
            let dsum_wide = self.dsum.get().zext::<37>() + shr_rank(rank_disp, r).zext::<37>();
            let dsum_n = dsum_wide.slice::<0, 36>();
            check!(!(s_pick | rank_empty) | !dsum_wide.bit(36),
                "the dispersion rank sum fits in 36 bits");
            // Widen the signed difference before checking saturation. Within
            // [-MAXDISP, MAXDISP) the high bits are all sign bits.
            let delta = off_b.sext::<65>() - off0.sext::<65>();
            let neg = delta.bit(64);
            let upper = delta.slice::<36, 29>();
            let in_range = Bit::from(
                upper == mux(neg, U::<29>::from((1u32 << 29) - 1), U::<29>::from(0u8)),
            );
            let low = delta.slice::<0, 37>();
            let dd = mux(
                in_range,
                mux(neg, U::<37>::from(0u8) - low, low),
                U::<37>::from(MAXDISP),
            );
            let pick0 = s_pick & Bit::from(r == 0);
            let pick_j = s_pick & !Bit::from(r == 0);

            // ------------------------------------------------ S_FIN
            let e_new = t40 - tlast;
            let newer = !Bit::from(e_new == 0) & !e_new.bit(63);
            let accept = !Bit::from(mcnt == 0) & (!hv | newer);
            // Compute both uncertainty fields against the same minimum.
            // A repeated T4 alone does not identify a retained observation.
            let retained = hv & Bit::from(mcnt != 0) & Bit::from(t40 == tlast)
                & Bit::from(off0 == self.p_roff.read(cp))
                & Bit::from(dly0 == self.p_rdly.read(cp));
            let evaluate = s_fin & (accept | retained);
            let fin_jit = evaluate & Bit::from(mcnt != 1);
            let fin_one = evaluate & Bit::from(mcnt == 1);

            // ------------------------------------------------ S_DIV
            let rem_s = (rem << 1u32) | dv.bit(74).zext::<5>();
            let div_ge = Bit::from(rem_s >= dnm);
            let div_last = Bit::from(it == 74);

            // ------------------------------------------------ S_SQ
            // The divider leaves a 75-bit quotient. Consume it as 38 pairs
            // with a leading zero, growing the root and a bounded remainder.
            let sq_pair = dv.slice::<78, 2>();
            let sq_trial = (q.slice::<0, 38>().zext::<40>() << 2u32) | U::<40>::from(1u8);
            let sq_shifted = (sq_rem << 2u32) | sq_pair.zext::<40>();
            let sq_diff = sq_shifted.zext::<41>() - sq_trial.zext::<41>();
            let sq_ge = !sq_diff.bit(40);
            let sq_last = Bit::from(it == 37);

            // ------------------------------------------------ S_OUT
            let meta = self.p_meta.read(cp);
            let stratum = meta.slice::<98, 8>();
            let leap = meta.slice::<96, 2>();
            let reach = self.p_reach.read(cp);
            let usable_peer = !Bit::from(reach == 0)
                & Bit::from(stratum >= 1)
                & Bit::from(stratum <= 15)
                & !Bit::from(leap == 3);
            let valid = hv & usable_peer;

            // At the end of ageing, any usable stage guarantees a result:
            // the first minimum is accepted unconditionally if !hv. The
            // eight ranks leave at least four clocks for the graph. Single
            // source profiles have no internal parent other than self,
            // already rejected at intake (disabled slots alias that ID).
            let cp_bit = onehot8(cp.zext::<4>()).slice::<0, 4>();
            let will_have = usable_peer & (hv | Bit::from(um != 0u8));
            let present = self.present.get();
            let pending = self.pending_refs.get();
            let next_pending = blocked_refs(
                self.refs0.get(), self.refs1.get(), self.refs2.get(), self.refs3.get(),
                present, pending, Bit::One,
            );
            check!(
                !s_out | !(Bit::from((present & cp_bit) != 0u8) ^ valid),
                "presence predicted after ageing agrees with the emitted statistic"
            );
            check!(
                !s_out | Bit::from(pending == next_pending),
                "the dependency mask is stable before the statistic leaves the filter"
            );
            let send_o = s_out & stats.ready();
            if send_o.to_bool() {
                // Refresh the distance of the retained best sample while
                // the window fills, without advancing its timestamp.
                stats.send(PeerStat {
                    witness_valid: valid & self.latest_ok.get(),
                    witness_second: tnow.slice::<32, 32>(),
                    epoch,
                    peer: cp,
                    valid,
                    offset: mux(hv, self.p_roff.read(cp), U::<64>::from(0u8)),
                    delay: mux(hv, self.p_rdly.read(cp), U::<64>::from(0u8)),
                    disp: mux(refresh, dsum, mux(hv, self.p_rdsp.read(cp).zext::<64>(), U::<64>::from(0u8))),
                    jitter: mux(refresh, q.slice::<0, 64>(),
                                mux(hv, self.p_rjit.read(cp), U::<64>::from(0u8))),
                    reach,
                    stratum,
                    leap,
                    ref_id: meta.slice::<64, 32>(),
                    root_delay: meta.slice::<32, 32>(),
                    root_disp: meta.slice::<0, 32>(),
                    t4: mux(hv, tlast, U::<64>::from(0u8)),
                });
            }

            // ---- formal properties (orchestrator; docs/formal.md, row "Filtre/sélection") ----
            // Everything below is restated from the monitors (the event as it was
            // taken) and from the stage memories read directly at the eight ages.
            let run = !s_idle;
            let ageing = s_age | s_agef | (s_mul & !mk);
            let post = run & !ageing;
            let m_busy = self.m_busy.get();
            let m_s = self.m_s.get();
            let m_acc = self.m_acc.get();
            let b0 = self.m_b0.get();
            let maxd = U::<64>::from(MAXDISP);
            let ph_cp = self.p_head.read(cp);
            let s0 = (cp.zext::<5>() << 3u32) | ph_cp.zext::<5>();
            let ua = mux(
                Bit::from(jj == 0),
                U::<8>::from(0u8),
                shr8v(um, U::<4>::from(8u8) - jj),
            );
            let jb = shr8v(cand, bj.zext::<4>()).bit(0);
            let ub0 = shr8v(um, b0.zext::<4>()).bit(0);
            let pb0 = shr8v(pm, b0.zext::<4>()).bit(0);
            let sx_0 = sidx(cp, head, b0);
            // Witness age `w`: any of the eight ages, constant during a run (see `m_w`).
            let w = self.m_w.get();
            let w4 = w.zext::<4>();
            let dw = self.m_dly.read(sidx(cp, head, w));
            let cand_w = shr8v(cand, w4).bit(0);
            let um_w = shr8v(um, w4).bit(0);
            check!(
                Bit::from(st <= S_OUT),
                "the sequencer is in one of its 14 states"
            );
            check!(
                !(m_busy ^ run),
                "an event is being processed exactly from its intake to its PeerStat"
            );
            check!(
                !take | !m_busy,
                "an event is taken only when none is in progress"
            );
            check!(
                !(take_s & take_m),
                "never a sample and a miss in the same cycle"
            );
            check!(
                !send_o | m_busy,
                "a PeerStat is sent only for an event in progress (one per event)"
            );
            check!(
                !send_o | !epoch.bit(15) | (!valid & Bit::from(reach == 0)),
                "an exhausted generation cannot yield a usable history"
            );
            check!(
                !run | Bit::from(cp == self.m_peer.get()),
                "the peer processed is the peer of the event"
            );
            check!(
                !run | (Bit::from(head == ph_cp)
                    & Bit::from(head + U::<3>::from(1u8) == self.m_ph.get())),
                "an event moves the head of its peer by one stage"
            );
            check!(
                !run | (Bit::from((reach >> 1u32) == (self.m_pr.get() & 0x7Fu8))
                    & !(reach.bit(0) ^ m_s)),
                "reach shifts in an accepted sample or an empty stage after a miss or loop"
            );
            check!(
                !(run & m_s)
                    | (Bit::from(self.m_off.read(s0) == self.m_soff.get())
                        & Bit::from(self.m_dly.read(s0) == self.m_sdly.get())
                        & Bit::from(self.m_dsp.read(s0).slice::<0, 36>() == self.m_sdsp.get().slice::<0, 36>())
                        & Bit::from(self.m_dsp.read(s0).bit(36) == Bit::from(self.m_sdsp.get().slice::<36, 28>() != 0u8))
                        & Bit::from(self.m_t4.read(s0) == self.m_st4.get())),
                "the sample taken is the stage of age 0"
            );
            check!(
                !(run & m_s)
                    | (Bit::from(tnow == self.m_st4.get())
                        & Bit::from(stratum == self.m_sstr.get())
                        & Bit::from(leap == self.m_slp.get())
                        & Bit::from(meta.slice::<64, 32>() == self.m_srid.get())
                        & Bit::from(meta.slice::<32, 32>() == self.m_srdl.get())
                        & Bit::from(meta.slice::<0, 32>() == self.m_srds.get())),
                "the metadata and tnow are those of the sample taken"
            );
            check!(
                !(run & !m_acc)
                    | (!(hv ^ self.m_hv.get())
                        & Bit::from(tlast == self.m_tl.get())
                        & Bit::from(self.p_roff.read(cp) == self.m_ro.get())
                        & Bit::from(self.p_rdly.read(cp) == self.m_rd.get())
                        & Bit::from(self.p_rdsp.read(cp).zext::<64>() == self.m_rs.get())
                        & Bit::from(self.p_rjit.read(cp) == self.m_rj.get())),
                "without an accepted update the stored result is unchanged, all fields together"
            );
            check!(!m_acc | (s_out & hv & !Bit::from(mcnt == 0)), "an accepted update is followed by the PeerStat, with a result and at least one usable stage");
            check!(
                !m_acc
                    | (Bit::from(self.p_roff.read(cp) == off0)
                        & Bit::from(self.p_rdly.read(cp) == dly0)
                        & Bit::from(tlast == t40)
                        & Bit::from(self.p_rdsp.read(cp).zext::<64>() == dsum)
                        & Bit::from(self.p_rjit.read(cp) == q.slice::<0, 64>())),
                "an accepted update stores the rank 0 stage, the dispersion sum and the jitter"
            );
            check!(
                !(m_acc & Bit::from(mcnt == 1)) | Bit::from(q == 0),
                "one usable stage: jitter 0"
            );
            // Ageing pass.
            check!(
                !run | (Bit::from(r <= 8) & Bit::from(dsum <= dbound(r))),
                "at most 8 ranks; the dispersion sum after r ranks is at most MAXDISP (1 - 2^-r)"
            );
            check!(
                !ageing
                    | (Bit::from(pm == 0)
                        & Bit::from(mcnt == 0)
                        & Bit::from(r == 0)
                        & Bit::from(jj <= 8)
                        & Bit::from(rm == shr8v(reach, jj))),
                "ageing pass: nothing ranked yet, at most 8 ages, rm is reach from age jj on"
            );
            check!(
                !(s_agef | (s_mul & !mk)) | (Bit::from(jj <= 7) & rm.bit(0)),
                "a dispersion is aged only for a stage of age 0..=7 whose reach bit is set"
            );
            check!(!(ageing & ua.bit(0)) | (reach.bit(0) & !self.m_eff.read(U::<3>::from(0u8)).bit(36)), "ageing pass: a usable stage has its reach bit and an aged dispersion below MAXDISP (0)");
            check!(!(ageing & ua.bit(1)) | (reach.bit(1) & !self.m_eff.read(U::<3>::from(1u8)).bit(36)), "ageing pass: a usable stage has its reach bit and an aged dispersion below MAXDISP (1)");
            check!(!(ageing & ua.bit(2)) | (reach.bit(2) & !self.m_eff.read(U::<3>::from(2u8)).bit(36)), "ageing pass: a usable stage has its reach bit and an aged dispersion below MAXDISP (2)");
            check!(!(ageing & ua.bit(3)) | (reach.bit(3) & !self.m_eff.read(U::<3>::from(3u8)).bit(36)), "ageing pass: a usable stage has its reach bit and an aged dispersion below MAXDISP (3)");
            check!(!(ageing & ua.bit(4)) | (reach.bit(4) & !self.m_eff.read(U::<3>::from(4u8)).bit(36)), "ageing pass: a usable stage has its reach bit and an aged dispersion below MAXDISP (4)");
            check!(!(ageing & ua.bit(5)) | (reach.bit(5) & !self.m_eff.read(U::<3>::from(5u8)).bit(36)), "ageing pass: a usable stage has its reach bit and an aged dispersion below MAXDISP (5)");
            check!(!(ageing & ua.bit(6)) | (reach.bit(6) & !self.m_eff.read(U::<3>::from(6u8)).bit(36)), "ageing pass: a usable stage has its reach bit and an aged dispersion below MAXDISP (6)");
            check!(!(ageing & ua.bit(7)) | (reach.bit(7) & !self.m_eff.read(U::<3>::from(7u8)).bit(36)), "ageing pass: a usable stage has its reach bit and an aged dispersion below MAXDISP (7)");
            // Constant addresses must stay inside the assertions. Standalone
            // wires would add eight read ports to the synthesized scratch RAM.
            check!(
                !(post & um.bit(0)) | (reach.bit(0) & !self.m_eff.read(U::<3>::from(0u8)).bit(36)),
                "a usable stage has its reach bit and an aged dispersion below MAXDISP (0)"
            );
            check!(
                !(post & um.bit(1)) | (reach.bit(1) & !self.m_eff.read(U::<3>::from(1u8)).bit(36)),
                "a usable stage has its reach bit and an aged dispersion below MAXDISP (1)"
            );
            check!(
                !(post & um.bit(2)) | (reach.bit(2) & !self.m_eff.read(U::<3>::from(2u8)).bit(36)),
                "a usable stage has its reach bit and an aged dispersion below MAXDISP (2)"
            );
            check!(
                !(post & um.bit(3)) | (reach.bit(3) & !self.m_eff.read(U::<3>::from(3u8)).bit(36)),
                "a usable stage has its reach bit and an aged dispersion below MAXDISP (3)"
            );
            check!(
                !(post & um.bit(4)) | (reach.bit(4) & !self.m_eff.read(U::<3>::from(4u8)).bit(36)),
                "a usable stage has its reach bit and an aged dispersion below MAXDISP (4)"
            );
            check!(
                !(post & um.bit(5)) | (reach.bit(5) & !self.m_eff.read(U::<3>::from(5u8)).bit(36)),
                "a usable stage has its reach bit and an aged dispersion below MAXDISP (5)"
            );
            check!(
                !(post & um.bit(6)) | (reach.bit(6) & !self.m_eff.read(U::<3>::from(6u8)).bit(36)),
                "a usable stage has its reach bit and an aged dispersion below MAXDISP (6)"
            );
            check!(
                !(post & um.bit(7)) | (reach.bit(7) & !self.m_eff.read(U::<3>::from(7u8)).bit(36)),
                "a usable stage has its reach bit and an aged dispersion below MAXDISP (7)"
            );
            // Ranks: a selection sort over the usable stages.
            check!(!post | (Bit::from((pm & !um) == 0) & Bit::from(mcnt == pc8(pm)) & Bit::from(mcnt <= r)), "the ranked stages are usable stages, mcnt counts them, never more than the ranks filled (at most 8)");
            check!(!post | Bit::from(mcnt == r) | Bit::from(pm == um), "ranks are filled in order: a rank is left empty only when every usable stage is ranked");
            check!(
                !s_scan
                    | (Bit::from(r < 8)
                        & !Bit::from(cm == 0)
                        & Bit::from(jj <= 7)
                        & Bit::from(cm == shr8v(cand, jj))
                        & Bit::from(oh == onehot8(jj))),
                "scan: candidates left from age jj on, at least one"
            );
            check!(
                !(s_scan & found)
                    | (Bit::from(bm == onehot8(bj.zext::<4>()))
                        & Bit::from(bj.zext::<4>() < jj)
                        & jb
                        & Bit::from(bdly == self.m_dly.read(sx_b))),
                "scan: the best so far is a candidate already scanned, bdly is its delay"
            );
            check!(!(s_scan & Bit::from(jj > w4) & cand_w) | (found & minrel(bdly, bj, dw, w)), "scan: the best so far has the minimum delay of the candidates scanned, the newest of equals (any age w)");
            check!(
                !s_pick
                    | (Bit::from(r < 8)
                        & found
                        & Bit::from(bm == onehot8(bj.zext::<4>()))
                        & jb
                        & Bit::from(bdly == self.m_dly.read(sx_b))),
                "pick: the stage picked is a candidate, bdly is its delay"
            );
            check!(!(s_pick & cand_w) | minrel(bdly, bj, dw, w), "pick: the stage picked has the minimum delay of the candidates, the newest of equals (any age w)");
            // Rank 0: the result (RFC 5905 §10: the minimum-delay sample of the usable stages).
            let have0 = post & !Bit::from(mcnt == 0);
            check!(
                !have0
                    | (ub0
                        & pb0
                        & Bit::from(dly0 == self.m_dly.read(sx_0))
                        & Bit::from(off0 == self.m_off.read(sx_0))
                        & Bit::from(t40 == self.m_t4.read(sx_0))),
                "rank 0: offset, delay and t4 are those of one usable stage"
            );
            check!(!(have0 & um_w) | minrel(dly0, b0, dw, w), "rank 0 has the minimum delay of the usable stages, the newest of equals (any age w)");
            // Acceptance.
            let jit = s_div | s_sq0 | s_sq;
            check!(
                !(jit | finish) | (!Bit::from(mcnt == 0) & !m_acc),
                "a result is computed only with a usable stage, once per event"
            );
            check!(
                !((jit | finish | s_out) & refresh) | (retained & !m_acc),
                "a refresh keeps the accepted timestamp, offset and delay"
            );
            check!(!s_acc | !self.m_hv.get() | (!Bit::from(t40 == self.m_tl.get()) & Bit::from((t40 - self.m_tl.get()) < sign64)), "an accepted t4 is strictly newer than the previous one (era-modular, RFC 5905 A.5.2)");
            check!(
                !jit | Bit::from(mcnt >= 2),
                "the jitter is computed only with two usable stages or more"
            );
            check!(
                !(finish & Bit::from(mcnt == 1)) | Bit::from(q == 0),
                "one usable stage: the jitter stored is 0"
            );
            check!(!s_div | Bit::from(it <= 74), "division: at most 75 steps");
            check!(!s_sq | Bit::from(it <= 37), "square root: at most 38 steps");
            check!(
                !finish | Bit::from(dsum < maxd),
                "the filter dispersion stored is below MAXDISP"
            );
            check!(
                !(send_o & m_acc) | Bit::from(self.p_rdsp.read(cp).zext::<64>() < maxd),
                "PeerStat after an accepted update: dispersion below MAXDISP"
            );
            // The PeerStat sent.
            let o_dly = self.p_rdly.read(cp);
            check!(
                !(send_o & valid)
                    | (hv
                        & !Bit::from(reach == 0)
                        & !Bit::from(stratum == 0)
                        & Bit::from(stratum < 16)
                        & !Bit::from(leap == 3)),
                "valid: a result exists, reach != 0, stratum 1..=15, leap != 3"
            );
            check!(
                !(send_o
                    & m_s
                    & (Bit::from(self.m_sstr.get() == 0)
                        | Bit::from(self.m_sstr.get() > 15)
                        | Bit::from(self.m_slp.get() == 3)))
                    | !valid,
                "a sample of an unusable peer (stratum 0 or above 15, leap 3) gives valid = 0"
            );
            check!(
                !(send_o & !m_s & Bit::from((self.m_pr.get() & 0x7Fu8) == 0)) | !valid,
                "a miss that empties reach gives valid = 0"
            );
            check!(
                !(send_o & m_acc)
                    | (ub0
                        & Bit::from(o_dly == self.m_dly.read(sx_0))
                        & Bit::from(self.p_roff.read(cp) == self.m_off.read(sx_0))
                        & Bit::from(tlast == self.m_t4.read(sx_0))),
                "PeerStat after an accepted update: offset, delay and t4 of one usable stage"
            );
            check!(!(send_o & m_acc & um_w) | Bit::from(o_dly <= dw), "PeerStat after an accepted update: its delay is the minimum of the usable stages (any age w)");
            // Frame: what an event may write, for any memory address (witness `m_wa`).
            let wa = self.m_wa.get();
            let q_v = self.q_v.get();
            let wp = wa.slice::<3, 2>();
            let wa_n = mux(s_idle, wa + U::<5>::from(1u8), wa);
            let wp_n = wa_n.slice::<3, 2>();
            // The event of this cycle, from the raw channel heads.
            let e_s = Bit::from(st == 0) & hs & Bit::from(sh.epoch >= epoch);
            let e_m = Bit::from(st == 0) & !hs & hm
                & !loss.epoch.bit(15) & Bit::from(loss.epoch == epoch);
            let e_p = mux(hs, sh.peer, mh);
            let e_slot =
                (e_p.zext::<5>() << 3u32) | (self.p_head.read(e_p) - U::<3>::from(1u8)).zext::<5>();
            check!(!q_v | self.q_ws.get() | (Bit::from(self.m_off.read(wa) == self.q_off.get()) & Bit::from(self.m_dly.read(wa) == self.q_dly.get()) & Bit::from(self.m_dsp.read(wa) == self.q_dsp.get()) & Bit::from(self.m_t4.read(wa) == self.q_t4.get())), "a stage changes only when a sample is taken, and only the slot before the head of its peer");
            check!(
                !q_v | self.q_tk.get()
                    | (Bit::from(self.p_head.read(wp) == self.q_head.get())
                        & Bit::from(self.p_reach.read(wp) == self.q_reach.get())),
                "head and reach of a peer change only when an event of that peer is taken"
            );
            check!(!q_v | self.q_tks.get() | (Bit::from(self.p_tnow.read(wp) == self.q_tnow.get()) & Bit::from(self.p_meta.read(wp) == self.q_meta.get())), "peer metadata changes only on a sample, first event or withdrawal");
            check!(
                !(e_m & loss.demobilize) | (Bit::from(rc_n == 0u8) & reset_peer),
                "withdrawal clears all stages and invalidates the stored result at intake"
            );
            check!(
                !q_v | self.q_acc.get()
                    | ((!(self.p_hv.read(wp).bit(0) ^ self.q_hv.get())
                        | (self.q_tks.get() & !self.p_hv.read(wp).bit(0)))
                        & Bit::from(self.p_tlast.read(wp) == self.q_tlast.get())
                        & Bit::from(self.p_roff.read(wp) == self.q_roff.get())
                        & Bit::from(self.p_rdly.read(wp) == self.q_rdly.get())
                        & Bit::from(self.p_rdsp.read(wp).zext::<64>() == self.q_rdsp.get())
                        & Bit::from(self.p_rjit.read(wp) == self.q_rjit.get())),
                "the result of a peer changes only when an update of that peer is accepted"
            );
            check!(
                !self.q_acc.get() | (m_acc & Bit::from(cp == wp)),
                "a result is accepted only for the peer of the event"
            );
            // Within the reach of the solver (the four below need 22 to 300 cycles: simulation only).
            cover!(take_s, "a sample is taken");
            cover!(take_m, "a miss is taken");
            cover!(demobilize & self.p_hv.read(ep).bit(0), "an association with a retained estimate is withdrawn");
            cover!(s_agef, "the dispersion of a stage is aged");
            cover!(s_rank, "the ageing pass ends");
            cover!(
                send_o & m_s & valid & m_acc,
                "a sample is accepted and reported valid"
            );
            cover!(send_o & refresh & Bit::from(q != 0), "retained sample with nonzero window jitter");
            cover!(send_o & !m_s & !valid, "a miss is reported with valid = 0");
            cover!(
                send_o & m_s & !m_acc,
                "a sample that is not usable leaves the result unchanged"
            );
            cover!(
                s_pick & !Bit::from(r == 0),
                "a second usable stage is ranked"
            );

            with!(self <= {
                // Intake: shift the stage ring, reach, store the sample.
                take ? initialized: initialized | peer_bit,
                take_s & peer_bit.bit(0) ? refs0: refs,
                take_s & peer_bit.bit(1) ? refs1: refs,
                take_s & peer_bit.bit(2) ? refs2: refs,
                take_s & peer_bit.bit(3) ? refs3: refs,
                advance ? present: U::<4>::from(0u8),
                s_age & age_done ? {
                    present: mux(will_have, present | cp_bit, present & !cp_bit),
                    pending_refs: U::<4>::from(15u8),
                },
                post & !s_out ? pending_refs: next_pending,
                send_o ? {
                    initialized: self.initialized.get() & !pending,
                    present: present & !pending,
                },
                take ? p_head.at(ep): hd_n,
                take ? p_reach.at(ep): rc_n,
                insert ? m_off.at(widx): sh.offset,
                insert ? m_dly.at(widx): sh.delay,
                insert ? m_dsp.at(widx): packed_disp,
                insert ? m_t4.at(widx): sh.t4,
                take_s ? p_tnow.at(ep): sh.t4,
                (take_s | first | demobilize) ? p_meta.at(ep): mux(take_s, meta_n, U::<106>::from(0u8)),
                take_s ? epoch: sh.epoch,
                take ? {
                    st: U::<4>::from(S_AGE),
                    cp: ep,
                    hd: hd_n,
                    jj: U::<4>::from(0u8),
                    rm: rc_n,
                    um: U::<8>::from(0u8),
                    pm: U::<8>::from(0u8),
                    r: U::<4>::from(0u8),
                    dsum: U::<36>::from(0u8),
                    jsum: U::<80>::from(0u8),
                    mcnt: U::<4>::from(0u8),
                },
                // Ageing pass.
                s_age & age_done ? st: U::<4>::from(S_RANK),
                age_load ? {
                    st: U::<4>::from(S_MUL),
                    mk: Bit::Zero,
                    ma: d.zext::<80>(),
                    mb: U::<64>::from(PHI_Q32),
                    macc: U::<80>::from(0u8),
                },
                age_skip ? {
                    um: um >> 1u32,
                    rm: rm >> 1u32,
                    jj: jj + U::<4>::from(1u8),
                },
                // Serial multiplier.
                s_mul ? {
                    macc: macc_n,
                    ma: ma << 1u32,
                    mb: mb_n,
                },
                s_mul & mul_last ? st: mux(mk, U::<4>::from(S_JACC), U::<4>::from(S_AGEF)),
                s_agef ? {
                    um: (um >> 1u32) | (eff_ok.zext::<8>() << 7u32),
                    rm: rm >> 1u32,
                    jj: jj + U::<4>::from(1u8),
                    st: U::<4>::from(S_AGE),
                },
                s_agef ? m_eff.at(jj3): eff_stored,
                // Ranks.
                rank_end ? st: U::<4>::from(S_FIN),
                rank_empty ? {
                    dsum: dsum_n,
                    r: r + U::<4>::from(1u8),
                },
                rank_scan ? {
                    cm: cand,
                    oh: U::<8>::from(1u8),
                    jj: U::<4>::from(0u8),
                    found: Bit::Zero,
                    st: U::<4>::from(S_SCAN),
                },
                s_scan ? {
                    cm: cm >> 1u32,
                    oh: oh << 1u32,
                    jj: jj + U::<4>::from(1u8),
                },
                s_scan & better ? {
                    found: Bit::One,
                    bdly: dly_j,
                    bm: oh,
                    bj: jj3,
                },
                s_scan & scan_last ? st: U::<4>::from(S_PICK),
                s_pick ? {
                    pm: pm | bm,
                    dsum: dsum_n,
                    mcnt: mcnt + U::<4>::from(1u8),
                    r: r + U::<4>::from(1u8),
                },
                pick0 ? {
                    off0: off_b,
                    dly0: bdly,
                    t40: t4_stage,
                    st: U::<4>::from(S_RANK),
                },
                pick_j ? {
                    ma: dd.zext::<80>(),
                    mb: dd.zext::<64>(),
                    macc: U::<80>::from(0u8),
                    mk: Bit::One,
                    st: U::<4>::from(S_MUL),
                },
                s_jacc ? {
                    jsum: jsum + macc,
                    st: U::<4>::from(S_RANK),
                },
                // Keep the decision stable through the divider and output stalls.
                // Each usable slot is ranked once. At rank zero the new
                // reply is the minimum itself. Otherwise reuse the jitter
                // distance to that minimum. Misses have no slot at age 0.
                take ? latest_ok: Bit::Zero,
                s_pick & Bit::from(bj == 0u8) ? latest_ok: pick0 | Bit::from(dd <= 34_359_738u64),
                s_fin & !evaluate ? latest_ok: Bit::Zero,
                s_fin ? { refresh: retained, st: U::<4>::from(S_OUT) },
                fin_one ? {
                    q: U::<80>::from(0u8),
                    st: U::<4>::from(S_ACC),
                },
                fin_jit ? {
                    dv: jsum,
                    dnm: (mcnt - U::<4>::from(1u8)).zext::<5>(),
                    rem: U::<5>::from(0u8),
                    q: U::<80>::from(0u8),
                    it: U::<7>::from(0u8),
                    st: U::<4>::from(S_DIV),
                },
                // Restoring division.
                s_div ? {
                    rem: mux(div_ge, rem_s - dnm, rem_s),
                    q: (q << 1u32) | div_ge.zext::<80>(),
                    dv: dv << 1u32,
                    it: it + U::<7>::from(1u8),
                },
                s_div & div_last ? st: U::<4>::from(S_SQ0),
                // Square root, digit by digit.
                s_sq0 ? {
                    dv: q << 4u32,
                    q: U::<80>::from(0u8),
                    sq_rem: U::<40>::from(0u8),
                    it: U::<7>::from(0u8),
                    st: U::<4>::from(S_SQ),
                },
                s_sq ? {
                    dv: dv << 2u32,
                    q: (q << 1u32) | sq_ge.zext::<80>(),
                    sq_rem: mux(sq_ge, sq_diff.slice::<0, 40>(), sq_shifted),
                    it: it + U::<7>::from(1u8),
                },
                s_sq & sq_last ? st: U::<4>::from(S_ACC),
                // A refresh shares the arithmetic but skips all result writes.
                finish ? {
                    st: U::<4>::from(S_OUT),
                },
                s_acc ? p_roff.at(cp): off0,
                s_acc ? p_rdly.at(cp): dly0,
                s_acc ? p_rdsp.at(cp): self.dsum.get(),
                s_acc ? p_rjit.at(cp): q.slice::<0, 64>(),
                s_acc ? p_tlast.at(cp): t40,
                (s_acc | reset_peer) ? p_hv.at(mux(s_acc, cp, ep)): s_acc.zext::<1>(),
                send_o ? st: U::<4>::from(S_IDLE),
                // Monitors.
                take ? {
                    m_busy: Bit::One,
                    m_s: insert,
                    m_peer: ep,
                    m_pr: previous_reach,
                    m_ph: self.p_head.read(ep),
                    m_hv: self.p_hv.read(ep).bit(0) & !reset_peer,
                    m_tl: self.p_tlast.read(ep),
                    m_ro: self.p_roff.read(ep),
                    m_rd: self.p_rdly.read(ep),
                    m_rs: self.p_rdsp.read(ep).zext::<64>(),
                    m_rj: self.p_rjit.read(ep),
                    m_acc: Bit::Zero,
                },
                take_s ? {
                    m_soff: sh.offset,
                    m_sdly: sh.delay,
                    m_sdsp: sh.disp,
                    m_st4: sh.t4,
                    m_sstr: sh.stratum,
                    m_slp: sh.leap,
                    m_srid: sh.ref_id,
                    m_srdl: sh.root_delay,
                    m_srds: sh.root_disp,
                },
                pick0 ? m_b0: bj,
                s_idle ? m_w: w + U::<3>::from(1u8),
                m_wa: wa_n,
                q_v: Bit::One,
                q_off: self.m_off.read(wa_n),
                q_dly: self.m_dly.read(wa_n),
                q_dsp: self.m_dsp.read(wa_n),
                q_t4: self.m_t4.read(wa_n),
                q_head: self.p_head.read(wp_n),
                q_reach: self.p_reach.read(wp_n),
                q_tnow: self.p_tnow.read(wp_n),
                q_meta: self.p_meta.read(wp_n),
                q_hv: self.p_hv.read(wp_n).bit(0),
                q_tlast: self.p_tlast.read(wp_n),
                q_roff: self.p_roff.read(wp_n),
                q_rdly: self.p_rdly.read(wp_n),
                q_rdsp: self.p_rdsp.read(wp_n).zext::<64>(),
                q_rjit: self.p_rjit.read(wp_n),
                q_ws: e_s & Bit::from(e_slot == wa_n),
                q_tk: (e_s | e_m) & Bit::from(e_p == wp_n),
                q_tks: (e_s | first | (e_m & loss.demobilize)) & Bit::from(e_p == wp_n),
                q_acc: s_acc & Bit::from(cp == wp_n),
                s_acc ? m_acc: Bit::One,
                send_o ? {
                    m_busy: Bit::Zero,
                    m_acc: Bit::Zero,
                },
            });
        }
    }
}
