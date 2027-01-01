// SPDX-License-Identifier: Apache-2.0
//! Clock discipline (servo) of the NTP client, task T4.5, domain
//! `DefaultClock` (`clk_sys`, 100 MHz).
//!
//! [`Servo`] turns the combined offset of the system peer ([`Selected`],
//! from the selection T4.4) into the two handles of the
//! [`DisciplinedClock`](super::clock::DisciplinedClock) (T2.1): a
//! frequency trim and a one-shot phase step. It is a PI loop inspired by
//! RFC 5905 §11.3 / A.5.5.6 `local_clock()` (states, STEPT, STEPOUT,
//! PANICT) and by Fakernet (half of the correction applied persistently,
//! half until the next update), simplified for hardware. The bit-exact
//! reference is `tools/golden/ntpclient/servo.py` (class `Servo`); the
//! closed-loop behaviour (settling, noise) is shown by the same file's
//! `simulate()` and its tests.
//!
//! # Ports (flat, in this order)
//!
//! | port | type | meaning |
//! |---|---|---|
//! | `sel` | `Rx<Selected>` | one event per selection run; fields used: `valid`, `offset` (signed 32.32), `jitter` (unsigned 32.32) |
//! | `poll_log2` | `In<U<8>>` | poll exponent from the configuration; clamped to 4..=10 when sampled |
//! | `time` | `In<U<96>>` | the clock accumulator (`DisciplinedClock.time`); the unit uses `now_s = time[95:48]` (32.32 time >> 16, units 2^-16 s, modulo 2^48) |
//! | `leaps` | `Rx<U<16>>` | issuing epoch one cycle after a leap command, drained even while busy |
//! | `trim` | `Out<U<32>>` | to `DisciplinedClock.trim`: two's complement, 2^-64 s per cycle (0.005421 ppb per LSB), **always in [-MAXTRIM, +MAXTRIM]** (±500 ppm) |
//! | `step` | `Out<U<96>>` | to `DisciplinedClock.step`: the last commanded step (two's complement, 2^-64 s), held; 0 after reset |
//! | `step_en` | `Out<Bit>` | to `DisciplinedClock.step_en`: high for exactly one cycle per step |
//! | `state` | `Out<U<3>>` | discipline state for diagnostics, with PANIC held during tagged recovery |
//! | `synced` | `Out<Bit>` | FREQ, SYNC or a rejected small spike while the last accepted update is less than 2^(pl+3) s old (8 poll intervals) |
//! | `corrected_at` | `Out<U<64>>` | Local 32.32 time of the last accepted correction, including the offset on a step |
//!
//! In a tagged profile `trim` and `synced` also use the current time tag
//! and the registered leap channel. After either kind of step, synchronization
//! requires a correction in the new generation. The step pulse stays registered.
//!
//! # Units and constants
//!
//! * `offset` θ: signed 32.32 (2^-32 s). Positive = the upstream is ahead
//!   of the local clock = the local clock must speed up (positive trim).
//!   `a = |θ|` is computed on 64 bits (`|−2^63|` = 2^63, unsigned).
//! * `STEPT_Q` = round(0.128 · 2^32) = 549 755 814 (128 ms);
//!   `PANICT_Q` = 1000 · 2^32 (1000 s); `STEPOUT_S` = 900 · 2^16 (900 s in
//!   `now_s` units); `SPKMIN_Q` = 4 294 967 (1 ms); `SGATE` = 3.
//! * `CQ` = round(2^56 / 1e8) = 720 575 940, `CS` = 24: the trim that removes
//!   an offset `a` in one second is `r = (a · CQ) >> 24` (2^32/1e8 = 42.95
//!   trim LSB per 2^-32 s per second).
//! * Gains, as shifts: `KP` = 1 (proportional 1/2), `KI_FREQ` = 1
//!   (integral 1/2 in FREQ, the Fakernet half/half), `KI_SYNC` = 3 (integral
//!   1/8 in SYNC); `FREQ_N` = 4; `DMAX` = 2·MAXTRIM; `MAXTRIM` = 92 233 720
//!   (clock.rs).
//!
//! # Registers that define the behaviour
//!
//! `st` (state), `freq` (integrator, signed trim LSB), `tr` (trim while the
//! slew is active), `tl` (`now_s` of the last accepted update), `pl`
//! (clamped poll of the last accepted update), `muv` (an accepted update
//! exists since the last step/reset: the integral may use the elapsed
//! time), `slw` (SPIK: slewing a persistent large offset), `fc` (FREQ
//! counter, 0..=4), `stp`/`se` (step word, step pulse).
//! Reset: everything 0 (st = NSET, pl = 0 until the first accepted update).
//!
//! # Event decision (cycle P, the cycle the event is popped)
//!
//! In IDLE an event is popped as soon as `sel` has one (one per IDLE cycle;
//! the unit does not pop while busy, so the channel back-pressures).
//! Let `el = (now_s − tl) mod 2^48` (units 2^-16 s), `pn` = clamped
//! `poll_log2`, `big = a > STEPT_Q`, `huge = a > PANICT_Q`,
//! `spk = a > max(3·jitter, SPKMIN_Q)` (the gate; `jitter ≥ 2^31` never
//! gates). An eligible empty selection keeps the current correction but
//! clears progress toward PANIC recovery. In NSET, if the board supplies
//! an acquisition floor, the proposed date `now + θ` must lie in the
//! half-open interval from that floor to half an NTP era later. For a
//! slew, `now` must already be in the interval too. Discarding a date
//! consumes neither the first correction nor the accepted T4.
//! For a valid event, by internal state:
//!
//! | state | condition | action | next state |
//! |---|---|---|---|
//! | NSET (0) | `big` (any size, no panic check) | **step** by θ | FREQ, `fc` = 0 |
//! | NSET | `!big` | process (no integral) | FREQ, `fc` = 0 |
//! | FREQ (3) / SYNC (4) | `huge` | ignore | PANIC |
//! | FREQ / SYNC | `big` | ignore | SPIK |
//! | SYNC | `!big & spk` | ignore (spike), hold synchronization | SPIK |
//! | SYNC | `!big & !spk` | process, `KI_SYNC` | SYNC |
//! | FREQ | `!big` | process, `KI_FREQ`; `fc` = `spk` ? 0 : min(`fc`+1, 4) | SYNC if `fc` reaches 4, else FREQ |
//! | SPIK (2) / PANIC (5) | `huge` | ignore | PANIC |
//! | SPIK | confirmed service step (see below) | **step** and require requalification | SPIK |
//! | SPIK / PANIC | `big & (el ≥ STEPOUT_S \| slw)` | process, **no integral**; `slw` = 1 | SPIK |
//! | SPIK / PANIC | `big` otherwise | ignore | SPIK |
//! | SPIK / PANIC | `!big` | process, `KI_SYNC`; `slw` = 0 | SYNC |
//!
//! FSET (1) is RFC 5905's "frequency from file" state: there is no stored
//! frequency here, the state is never entered (`state` is never 1 and never
//! above 5; it changes only in a cycle P).
//!
//! **Step** (acquisition or confirmed service step, at most once
//! per event): `stp = θ << 32` (θ sign-extended into the 32.64 accumulator
//! format, i.e. `{θ, 32'b0}`), `se` = 1 for the single cycle P+1; `tl =
//! ((now + θ) mod 2^64) >> 16` (the time after the step),
//! `pl = pn`, `tr = freq`, `muv` = 0. `freq` is untouched (it is 0 in NSET).
//! The tagged four-source profile allows a step in SPIK on a second disjoint,
//! agreeing quorum. In a large spike, new corroborating replies can
//! establish that quorum even while the filtered minimum stays unchanged.
//! Publication then requires a new generation and
//! an in-range majority. Without confirmation, an offset
//! above STEPT is first ignored (SPIK), then slewed at ≤ 500 ppm after
//! STEPOUT; above PANICT it is never followed (PANIC is reported through
//! `state` and `synced` = 0). RFC 5905 §11.2.3 recommends termination
//! with a diagnostic on PANIC.
//!
//! **Tagged recovery**: the loop can steer while the diagnostic stays at
//! PANIC and synchronization stays low. Release requires two fresh, valid
//! corrections in one generation, both within STEPT and the jitter gate.
//! A large offset, spike, empty selection in the current generation or
//! epoch invalidation clears progress. Stale estimates cannot advance it.
//!
//! **Ignore**: the discipline state and spike holdover flag may change;
//! the last correction and trim remain unchanged until the slew expires.
//!
//! **Process** (sequential, see « Arithmetic »): in cycle P `tl = now_s`,
//! `pl = pn`, `muv` = 1, `tr = freq` (the old slew stops at once), and the
//! state registers are written as in the table. FIN prepares the next
//! frequency. Tagged profiles publish the integrator and slew together
//! after FIN2. The untagged reference writes `freq` one cycle earlier.
//!
//! A change of generation aborts unfinished work, stops the old slew and
//! preserves the last completed frequency. A leap command closes admission
//! until a different epoch is observed, even before the time feed catches
//! up. If the command coincided with FIN2, the next cycle selects the saved
//! frequency before any consumer can sample the provisional result. The
//! next accepted correction reopens lock and starts without integration.
//!
//! # Arithmetic of « process » (bit exact with `Servo._process`)
//!
//! With `sg` = sign of θ, `a` = |θ| (here `a ≤ PANICT_Q < 2^42`), and
//! `m = min(el >> pn, 2^16)` if the integral is enabled (`muv` and not the
//! SPIK slew case) else 0 (`el` and `pn` of cycle P; `m/2^16` is the time
//! since the previous accepted update as a fraction of the poll interval
//! T = 2^pn s, clamped to 1):
//!
//! ```text
//! r   = (a * CQ) >> 24                     trim that removes θ in 1 s
//! c   = r >> pn                            trim that removes θ in T
//! sm  = min(c >> KP, MAXTRIM)              slew magnitude
//! dm  = min((c * m) >> (16 + ki), DMAX)    integral step magnitude, ki = KI_FREQ or KI_SYNC
//! s   = sg ? -sm : sm ;  d = sg ? -dm : dm
//! f1  = freq + d
//! lim = MAXTRIM - sm                       (>= 0: room left beside the slew)
//! freq' = sg == 0 ? (f1 >  lim ? max(freq,  lim) : f1)       (anti-windup,
//!                 : (f1 < -lim ? min(freq, -lim) : f1)        signed compares)
//! tr'   = clamp(freq' + s)                 clamp = to [-MAXTRIM, MAXTRIM]
//! ```
//!
//! So `|freq| ≤ MAXTRIM` and `|tr| ≤ MAXTRIM` always (32-bit two's
//! complement, no overflow: |f1| ≤ 3·MAXTRIM < 2^29). Anti-windup: the
//! integrator moves in the direction of `d` only, and at most until
//! `freq + s` reaches the clamp (back-calculation); it never moves
//! against `d`, so an integrator already beyond `lim` is held, and the
//! output saturates through the slew only. (A plain "hold while the output
//! would saturate" rule dead-locks: the slew then carries a frequency error
//! for ever with a constant offset; the closed-loop test at +400 ppm shows
//! it.) The phase part `s` removes half of θ over one poll interval:
//! since it runs for T, θ/2 is slewed out
//! without any step whatever |θ| ≤ STEPT (saturating at 500 ppm for large
//! θ / small T).
//!
//! # Outputs between events (slew expiry)
//!
//! Each cycle `sx` tests `el ≥ 2^(16+pl)`. The lock deadline `x8` tests
//! the full modular 32.32 age against eight polls. When already locked,
//! a correction committed on the expiry edge renews lock without a gap.
//! `trim = sx ? freq : tr`.
//! A rejected small spike retains synchronization during holdover. Large
//! offsets and panic still invalidate synchronization immediately. So the slew of an update
//! lasts one poll interval 2^pl s of local time (the trim falls back to
//! `freq` alone): if no update follows (holdover, `valid` = 0, spikes), the
//! clock keeps the learnt frequency and never steps. `sx`/`x8` lag `time`
//! by one cycle.
//!
//! # Timing (cycles from P, the pop cycle)
//!
//! * ignored / `valid = 0` event: `state` new in P+1; IDLE again in P+1.
//! * step: `step` and `state` new in P+1, `step_en` high in P+1 only, so the
//!   clock shows the step in P+2 (its own one-cycle latency); `trim` =
//!   `freq` from P+1. IDLE again in P+1.
//! * process: LOAD (P+1), MUL1 (30 cycles, P+2..P+31), SHR (`pn` cycles), MUL2
//!   (17 cycles), FIN and FIN2 (1 cycle each): `state` new in P+1, `trim` =
//!   old `freq` in P+1 .. P+50+pn, the new `trim` from cycle **P + 51 + pn**
//!   (55..61 cycles), when the unit is IDLE again and may pop the next
//!   event. (Only in the untagged reference, if the slew has expired in
//!   FIN2, `trim` = `freq` shows the new `freq` one cycle earlier, from
//!   P + 50 + pn.) The
//!   clock applies a trim one cycle after it is driven (clock.rs).
//!
//! An event sent on the channel in cycle n (TxHDL `chan`) is popped in cycle
//! n+1 at the earliest (tests `cycles_per_event`, `back_to_back_events_are_paced`).
//! Bound: at most 61 cycles per event (poll 10), 1 cycle for an ignored one.
//!
//! # Closed-loop behaviour
//!
//! Python `simulate()`, poll 64 s unless noted, 100 µs Gaussian measurement
//! noise, 8 seeds (`tools/golden/ntpclient/tests/test_servo.py`):
//!
//! * 50 ms initial offset: removed without a step, |offset| < 1 ms for good
//!   after ≤ 640 s;
//! * 500 ms initial offset: one step at the first update, then < 1 ms;
//! * 50 ppm frequency error: learnt (±0.3 ppm), |offset| < 1 ms for good
//!   after ≤ 448 s, residual RMS ≤ 113 µs (74 µs at poll 1024 s, 73 µs at
//!   ±200..400 ppm);
//! * a ±2 ms single spike: ignored (SPIK), no trace in the offset;
//! * 10 240 s without a valid update: frequency held, no step, drift
//!   ≈ 2 ms (the residual frequency error), `synced` drops after 8 polls.
//!
//! # Deviations from RFC 5905 `local_clock()` (design choices)
//!
//! * After start-up only the tagged four-source profile may step, on two
//!   agreeing observations 66..=192 selection seconds apart. A PANIC
//!   offset is reported (state PANIC, `synced` = 0) and never applied.
//! * No FLL and no initial frequency measurement (RFC FREQ state waits
//!   STEPOUT and divides): FREQ here is a PI with a larger integral gain for
//!   4 consecutive non-spike updates; a fixed, fast loop (time constant of
//!   a few polls) instead of the RFC's poll-adaptive `tc` and jitter-based
//!   poll control (the poll is a configuration input).
//! * Spike gate in SYNC on the system jitter (`3·jitter`, floor 1 ms, the
//!   popcorn-spike idea of the clock filter) in addition to STEPT; a
//!   single outlier is ignored, the next update is always accepted.
//! * The phase correction is a rate applied for one poll interval (half of
//!   θ), not an exponential amortisation per second.
//!
//! Area:one 80-bit shift-and-add multiplier (`ma`, `mp`, a 32-bit
//! multiplier register `mb`) used twice, no divider, no barrel shifter (the
//! poll shifts are sequential or 7:1 muxes on 17 bits).
use super::clock::MAXTRIM as MAXTRIM_U128;
use super::comp::{mux, Clock, DefaultClock, In, Out, Reg, Rx, Unit};
use super::ntp_types::Selected;
use crate::config::ConfigSet;
use std::marker::PhantomData;
use txhdl::types::{Bit, U};
use txhdl::{check, cover, lower, with, Trace};

/// Compare a signed offset's magnitude with the fixed step threshold,
/// without placing a 64-bit negation before the comparator.
#[lower]
pub fn above_step(th: U<64>) -> Bit {
    Bit::from(th > U::<64>::from(STEPT_Q)) & Bit::from(th < U::<64>::from(STEPT_Q.wrapping_neg()))
}

#[lower]
pub fn above_panic(th: U<64>) -> Bit {
    Bit::from(th > U::<64>::from(PANICT_Q)) & Bit::from(th < U::<64>::from(PANICT_Q.wrapping_neg()))
}

/// Combinational equivalence harness with unconstrained 64-bit offsets.
#[derive(Trace, Default)]
pub struct ServoThresholdEquiv {}
#[lower]
impl Unit<In<U<64>>, ()> for ServoThresholdEquiv {
    async fn run(&mut self, offset: In<U<64>>, _: ()) {
        loop {
            DefaultClock::rising().await;
            let th = offset.get();
            let abs = mux(th.bit(63), -th, th);
            check!(
                above_step(th) == Bit::from(abs > STEPT_Q),
                "STEPT equivalence for every offset"
            );
            check!(
                above_panic(th) == Bit::from(abs > PANICT_Q),
                "PANICT equivalence for every offset"
            );
        }
    }
}

/// States (RFC 5905 A.5.5.6 numbering, plus PANIC).
pub const NSET: u8 = 0;
pub const FSET: u8 = 1;
pub const SPIK: u8 = 2;
pub const FREQ: u8 = 3;
pub const SYNC: u8 = 4;
pub const PANIC: u8 = 5;

/// STEPT = 128 ms in 2^-32 s, rounded.
pub const STEPT_Q: u64 = 549_755_814;
/// PANICT = 1000 s in 2^-32 s.
pub const PANICT_Q: u64 = 1000 << 32;
/// STEPOUT = 900 s in `now_s` units (2^-16 s).
pub const STEPOUT_S: u64 = 900 << 16;
/// Spike gate floor, 1 ms in 2^-32 s.
pub const SPKMIN_Q: u64 = 4_294_967;
/// round(2^56 / 1e8): `(a * CQ) >> CS` is the trim removing `a` in 1 s.
pub const CQ: u32 = 720_575_940;
pub const CS: u32 = 24;
/// Proportional and integral gains, as right shifts.
pub const KP: u32 = 1;
pub const KI_FREQ: u32 = 1;
pub const KI_SYNC: u32 = 3;
/// Consecutive non-spike updates in FREQ before SYNC.
pub const FREQ_N: u8 = 4;
/// Trim clamp (clock.rs `MAXTRIM`), and the clamp of one integral step.
pub const MAXTRIM: u32 = MAXTRIM_U128 as u32;
pub const DMAX: u32 = 2 * MAXTRIM;
/// Cycles of the two multiplications.
pub const MUL1_CYCLES: u8 = 30;
pub const MUL2_CYCLES: u8 = 17;
/// Clamp of `poll_log2`.
pub const POLL_MIN: u8 = 4;
pub const POLL_MAX: u8 = 10;

/// Cycles from the pop of a processed event to the first cycle showing the
/// new trim (and the first cycle the unit can pop again).
pub const fn process_cycles(poll: u8) -> u64 {
    2 + MUL1_CYCLES as u64 + poll as u64 + MUL2_CYCLES as u64 + 2
}

// Phases of the sequencer.
const IDLE: u8 = 0;
const MUL1: u8 = 1;
const SHR: u8 = 2;
const MUL2: u8 = 3;
const FIN: u8 = 4;
const FIN2: u8 = 5;
const LOAD: u8 = 6;

const SIGN32: u32 = 1 << 31;
const BIAS_HI: u32 = SIGN32 + MAXTRIM;
const BIAS_LO: u32 = SIGN32 - MAXTRIM;
const TRIM_LO: u32 = MAXTRIM.wrapping_neg();

/// `min(x >> p, 2^16)` for `p` in 4..=10 (other values read as 10).
#[lower]
pub fn shr_poll(x: U<48>, p: U<4>) -> U<17> {
    let s = mux(
        Bit::from(p == 4u8),
        x >> 4u32,
        mux(
            Bit::from(p == 5u8),
            x >> 5u32,
            mux(
                Bit::from(p == 6u8),
                x >> 6u32,
                mux(
                    Bit::from(p == 7u8),
                    x >> 7u32,
                    mux(
                        Bit::from(p == 8u8),
                        x >> 8u32,
                        mux(Bit::from(p == 9u8), x >> 9u32, x >> 10u32),
                    ),
                ),
            ),
        ),
    );
    let sat = Bit::from(s >= 65536u32);
    mux(sat, U::<17>::from(65536u32), s.slice::<0, 17>())
}

/// `x >= 2^(16 + p)`: a poll interval has elapsed (`p` in 4..=10, other
/// values read as 10; `p` = 0 after reset reads as 2^16, never used then).
#[lower]
pub fn past_poll(x: U<48>, p: U<4>) -> Bit {
    mux(
        Bit::from(p == 0u8),
        Bit::from(x >= 65536u32),
        mux(
            Bit::from(p == 4u8),
            Bit::from(x >= 1_048_576u32),
            mux(
                Bit::from(p == 5u8),
                Bit::from(x >= 2_097_152u32),
                mux(
                    Bit::from(p == 6u8),
                    Bit::from(x >= 4_194_304u32),
                    mux(
                        Bit::from(p == 7u8),
                        Bit::from(x >= 8_388_608u32),
                        mux(
                            Bit::from(p == 8u8),
                            Bit::from(x >= 16_777_216u32),
                            mux(
                                Bit::from(p == 9u8),
                                Bit::from(x >= 33_554_432u32),
                                Bit::from(x >= 67_108_864u32),
                            ),
                        ),
                    ),
                ),
            ),
        ),
    )
}

/// `x >= 2^(19 + p)`: eight poll intervals have elapsed (same encoding).
#[lower]
pub fn past_8polls(x: U<48>, p: U<4>) -> Bit {
    mux(
        Bit::from(p == 0u8),
        Bit::from(x >= 524_288u32),
        mux(
            Bit::from(p == 4u8),
            Bit::from(x >= 8_388_608u32),
            mux(
                Bit::from(p == 5u8),
                Bit::from(x >= 16_777_216u32),
                mux(
                    Bit::from(p == 6u8),
                    Bit::from(x >= 33_554_432u32),
                    mux(
                        Bit::from(p == 7u8),
                        Bit::from(x >= 67_108_864u32),
                        mux(
                            Bit::from(p == 8u8),
                            Bit::from(x >= 134_217_728u32),
                            mux(
                                Bit::from(p == 9u8),
                                Bit::from(x >= 268_435_456u32),
                                Bit::from(x >= 536_870_912u32),
                            ),
                        ),
                    ),
                ),
            ),
        ),
    )
}

/// Clamp of a two's complement word to [-MAXTRIM, MAXTRIM].
#[lower]
pub fn clamp_trim(x: U<32>) -> U<32> {
    let b = x ^ SIGN32;
    mux(
        Bit::from(b > BIAS_HI),
        U::<32>::from(MAXTRIM),
        mux(Bit::from(b < BIAS_LO), U::<32>::from(TRIM_LO), x),
    )
}

/// Signed `a <= b` of two's complement words, from the sign bits (formal only).
#[lower]
fn sle32(a: U<32>, b: U<32>) -> Bit {
    (a.bit(31) & !b.bit(31)) | (!(a.bit(31) ^ b.bit(31)) & Bit::from(a <= b))
}

/// `|x| <= MAXTRIM` for a two's complement word (formal only).
#[lower]
fn in_trim(x: U<32>) -> Bit {
    mux(
        x.bit(31),
        Bit::from(x >= U::<32>::from(0u32.wrapping_sub(MAXTRIM))),
        Bit::from(x <= U::<32>::from(MAXTRIM)),
    )
}

/// Static configuration of the cold-start guard. The standalone servo has
/// no date constraint. ClientSync elaborates it with the board profile.
pub trait StartFloor: Default {
    fn seconds() -> Option<u32>;
}
impl StartFloor for () {
    fn seconds() -> Option<u32> {
        None
    }
}
impl<C: ConfigSet> StartFloor for PhantomData<C> {
    fn seconds() -> Option<u32> {
        C::acquisition_floor()
    }
}

fn encoded_floor<F: StartFloor>() -> u128 {
    // Keep an explicit enable bit: NTP second zero is a valid image date.
    F::seconds().map_or(0, |secs| (1u128 << 32) | u128::from(secs))
}

#[derive(Default, Trace)]
pub struct ServoOf<const TAGGED: bool, const DEDUP: bool = true, F: StartFloor = ()> {
    _profile: PhantomData<F>,
    pub observed_epoch: Reg<U<16>>,
    pub need_correction: Reg<Bit>,
    /// Keep publication inhibited while steering out of PANIC.
    pub panic_hold: Reg<Bit>,
    pub panic_first: Reg<Bit>,
    // A second quorum of independent measurements can command a step
    // only during a sustained loss of lock. Re-qualify before publication.
    pub armed_step: Reg<Bit>,
    pub witness_second: Reg<U<32>>,
    pub witness_offset: Reg<U<64>>,
    pub requalify: Reg<Bit>,
    pub m_confirmed: Reg<Bit>,
    pub m_evidence: Reg<Bit>,
    /// Candidate in FIN2, previous frequency for one cycle after FIN2.
    pub staged_freq: Reg<U<32>>,
    pub just_finished: Reg<Bit>,
    pub step_wait: Reg<Bit>,
    pub step_epoch: Reg<U<16>>,
    pub last_valid: Reg<Bit>,
    pub last_epoch: Reg<U<16>>,
    pub last_t4: Reg<U<64>>,
    /// Discipline state (NSET, SPIK, FREQ, SYNC, PANIC).
    pub st: Reg<U<3>>,
    /// Sequencer phase (IDLE, MUL1, SHR, MUL2, FIN, FIN2) and its counter.
    pub ph: Reg<U<3>>,
    pub cnt: Reg<U<5>>,
    /// Integrator (signed trim LSB) and the trim with the slew.
    pub freq: Reg<U<32>>,
    pub tr: Reg<U<32>>,
    /// Full time of the last correction. The loop uses the upper 48 bits.
    pub update_time: Reg<U<64>>,
    pub pl: Reg<U<4>>,
    /// An accepted update since the last step / reset.
    pub muv: Reg<Bit>,
    /// SPIK: slewing a persistent large offset.
    pub slw: Reg<Bit>,
    /// SPIK entered only by the small-offset jitter gate from SYNC.
    /// The last correction remains valid until its normal holdover expires.
    pub small_spike: Reg<Bit>,
    /// Consecutive non-spike updates in FREQ.
    pub fc: Reg<U<3>>,
    /// Last step word and the step pulse.
    pub stp: Reg<U<96>>,
    pub se: Reg<Bit>,
    /// The update being processed: sign, integral gain (KI_SYNC), enable.
    pub sg: Reg<Bit>,
    pub ki3: Reg<Bit>,
    /// Multiplier: multiplicand (shifts left), multiplier (shifts right),
    /// accumulator; `mq` the integral time factor, `sm` the slew magnitude.
    pub ma: Reg<U<80>>,
    /// Two 32-bit halves of the incoming magnitude. Sample without an
    /// event enable; LOAD consumes them after the decision has been registered.
    pub mag_lo: Reg<U<32>>,
    pub mag_hi: Reg<U<32>>,
    pub mag_carry: Reg<Bit>,
    pub mb: Reg<U<32>>,
    pub mp: Reg<U<80>>,
    pub mq: Reg<U<17>>,
    pub sm: Reg<U<32>>,
    /// The slew has expired / the last update is stale (one cycle lag).
    pub sx: Reg<Bit>,
    pub x8: Reg<Bit>,
    // Monitors (only read by check!/cover!; pruned in synthesis): the previous
    // cycle (event popped, its raw offset and its size classes, the registers
    // before it), cycles since the last valid event, a step was commanded.
    pub m_ev: Reg<Bit>,
    pub m_th: Reg<U<64>>,
    pub m_big: Reg<Bit>,
    pub m_huge: Reg<Bit>,
    pub m_quiet: Reg<Bit>,
    pub m_st: Reg<U<3>>,
    pub m_ph: Reg<U<3>>,
    pub m_freq: Reg<U<32>>,
    pub m_tr: Reg<U<32>>,
    pub m_tl: Reg<U<48>>,
    pub m_pl: Reg<U<4>>,
    pub m_muv: Reg<Bit>,
    pub m_slw: Reg<Bit>,
    pub m_fc: Reg<U<3>>,
    pub m_stp: Reg<U<96>>,
    pub m_sm: Reg<U<32>>,
    pub m_sg: Reg<Bit>,
    pub m_cyc: Reg<U<7>>,
    pub m_done: Reg<Bit>,
}

pub type Servo = ServoOf<false, false>;

#[lower]
impl<const TAGGED: bool, const DEDUP: bool, F: StartFloor>
    Unit<
        (Rx<Selected>, In<U<8>>, In<U<96>>, Rx<U<16>>),
        (Out<U<32>>, Out<U<96>>, Out<Bit>, Out<U<3>>, Out<Bit>, Out<U<64>>),
    > for ServoOf<TAGGED, DEDUP, F>
{
    async fn run(
        &mut self,
        (sel, poll_log2, time, leaps): (Rx<Selected>, In<U<8>>, In<U<96>>, Rx<U<16>>),
        (trim, step, step_en, state, synced, corrected_at): (
            Out<U<32>>,
            Out<U<96>>,
            Out<Bit>,
            Out<U<3>>,
            Out<Bit>,
            Out<U<64>>,
        ),
    ) {
        loop {
            DefaultClock::rising().await;
            let st = self.st.get();
            let ph = self.ph.get();
            let cnt = self.cnt.get();
            let freq = self.freq.get();
            let tr = self.tr.get();
            let last_correction = self.update_time.get();
            let tl = last_correction.slice::<16, 48>();
            let pl = self.pl.get();
            let muv = self.muv.get();
            let slw = self.slw.get();
            let fc = self.fc.get();
            let ma = self.ma.get();
            let mb = self.mb.get();
            let mp = self.mp.get();
            let sg_r = self.sg.get();

            let now = time.get().slice::<32, 64>();
            let now_s = now.slice::<16, 48>();
            let el = now_s - tl;
            // Keep the low-bit borrow across rollover. Truncating both dates
            // separately could withdraw lock up to 15.26 us before eight polls.
            let holdover_age = (now - last_correction).slice::<16, 48>();

            // ------------------------------------------------ IDLE: decision
            let is_idle = Bit::from(ph == IDLE);
            let pop = is_idle & Bit::from(sel.peek().is_some());
            let _ = sel.recv_if(pop);
            let h = sel.head();
            let tagged = Bit::from(TAGGED);
            let epoch = mux(tagged, time.get().slice::<0, 16>(), U::<16>::from(0u16));
            let notice = tagged & Bit::from(leaps.peek().is_some());
            let issued = leaps.head();
            let _ = leaps.recv();
            let pending_leap = notice & Bit::from(issued == epoch);
            let changed = tagged & Bit::from(epoch != self.observed_epoch.get());
            let invalidate = changed | epoch.bit(15) | notice;
            let rollback = notice & self.just_finished.get();
            let learned = mux(rollback, self.staged_freq.get(), freq);
            let hold = invalidate | self.need_correction.get();
            // The time feed may skip intermediate snapshots. Wait until
            // the issuing generation has ended, even across several steps.
            let step_arrived = Bit::from(epoch != self.step_epoch.get());
            // RFC 5905 §11.2.3: T4 must advance even when selection switches
            // peers. A clock step starts a new epoch. An era wrap does not.
            let since_last = h.t4 - self.last_t4.get();
            let stale = self.last_valid.get()
                & Bit::from(epoch == self.last_epoch.get())
                & (since_last.bit(63) | Bit::from(since_last == 0u64));
            let eligible = !Bit::from(TAGGED)
                | (!epoch.bit(15) & !pending_leap & Bit::from(h.epoch == epoch)
                    & (!self.step_wait.get() | step_arrived));
            let th = h.offset;
            let step_time = now + th;
            // Compare the corrected 32.32 date, including the fractional
            // carry, with the whole-second image date. Signed modular age
            // admits the 2036 wrap and excludes the ambiguous half era.
            let nset = Bit::from(st == NSET);
            let floor = U::<33>::new(encoded_floor::<F>());
            let target_age = step_time.slice::<32, 32>() - floor.slice::<0, 32>();
            // A small correction changes the rate only. Do not publish the
            // unstepped clock while it is still just below the floor.
            let live_age = now.slice::<32, 32>() - floor.slice::<0, 32>();
            let big = above_step(th);
            let too_early = nset & floor.bit(32) & (target_age.bit(31) | (!big & live_age.bit(31)));
            let fresh = eligible & (!Bit::from(DEDUP) | !stale) & !too_early;
            let ev = pop & h.valid & fresh;
            let sg = th.bit(63);
            let th_lo = th.slice::<0, 32>();
            let th_hi = th.slice::<32, 32>();
            let mag_lo = mux(sg, -th_lo, th_lo);
            let mag_hi = mux(sg, !th_hi, th_hi);
            let mag_carry = sg & Bit::from(th_lo == 0u8);
            let in_load = Bit::from(ph == LOAD);
            let prepared_mag = (self.mag_hi.get() + self.mag_carry.get().zext::<32>())
                .concat::<32, 64>(self.mag_lo.get());
            // |signed(th)| > K is the open unsigned interval (K, -K).
            // Constant comparisons avoid a 64-bit negation before the event
            // decision; in particular this handles i64::MIN without overflow.
            let huge = above_panic(th);
            let jt = h.jitter;
            let jbig = Bit::from(jt >= 2_147_483_648u64);
            let j1 = jt.slice::<0, 34>();
            let j3 = (j1 << 1u32) + j1;
            // The spike gate is consulted only for an offset <= STEPT, whose
            // magnitude fits in 32 bits. Larger offsets use big/huge above.
            let spk = !big
                & !jbig
                & Bit::from(mag_lo.zext::<34>() > j3)
                & Bit::from(mag_lo > U::<32>::from(SPKMIN_Q as u32));
            let pin = poll_log2.get();
            let pn = mux(
                Bit::from(pin < POLL_MIN),
                U::<4>::from(POLL_MIN),
                mux(
                    Bit::from(pin > POLL_MAX),
                    U::<4>::from(POLL_MAX),
                    pin.slice::<0, 4>(),
                ),
            );
            let mq = shr_poll(el, pn);
            let el_so = Bit::from(el >= STEPOUT_S) & (!tagged | !el.bit(47));

            let s_freq = Bit::from(st == FREQ);
            let s_sync = Bit::from(st == SYNC);
            let fs = s_freq | s_sync;
            let sp = !nset & !fs;
            let alarm = self.panic_hold.get();
            let armed = self.armed_step.get();
            let requalify = self.requalify.get();
            let seconds = now.slice::<32, 32>();
            let age = seconds - h.step_second;
            let witness = self.witness_second.get();
            let elapsed = h.step_second - witness;
            let difference = th - self.witness_offset.get();
            // Agreement within 8 ms in 32.32, including either sign.
            let agrees = Bit::from(difference <= 34_359_738u64)
                | Bit::from(difference >= -U::<64>::from(34_359_738u64));
            let majority = tagged & !invalidate & h.renewal_quorum
                & Bit::from(age <= 1u8) & Bit::from(h.leap == 0u8);
            let renewed = ev & majority;
            // In a large spike we may have fresh corroboration while the
            // minimum-delay T4 stays put. Count only for the service step.
            // Never feed that T4 to the PI loop or use it for revalidation.
            let evidence = pop & eligible & h.valid & h.step_refresh
                & Bit::from(st == SPIK) & !self.small_spike.get();
            let candidate_step = (ev | evidence) & majority & h.step_quorum & !nset & big & !huge & !alarm
                & !hold & !requalify & Bit::from(epoch < 32767u16);
            let paired = armed & agrees & Bit::from(elapsed <= 192u32);
            let confirmed = candidate_step & paired & Bit::from(elapsed >= 66u8)
                & Bit::from(st == SPIK) & !self.small_spike.get();
            let do_step = (ev & nset & big) | confirmed;
            let cancel = invalidate | (pop & eligible & (!h.valid | !h.step_quorum
                | !h.renewal_quorum | Bit::from(h.leap != 0u8))) | ((ev | evidence) & !candidate_step);
            // After a backward step, also wait beyond the previous second.
            let since_step = seconds - witness;
            let on_target = Bit::from(th <= SPKMIN_Q)
                | Bit::from(th >= -U::<64>::from(SPKMIN_Q));
            let p_nset = ev & nset & !big;
            let p_sync = ev & s_sync & !big & !spk;
            let p_freq = ev & s_freq & !big;
            let p_spkbig = ev & sp & big & !huge & !confirmed & (el_so | (slw & !hold));
            let p_spksmall = ev & sp & !big;
            let proc = p_nset | p_sync | p_freq | p_spkbig | p_spksmall;
            // Count only accepted, quiet updates. A duplicate T4 is not an
            // update, and cannot release an alarm. Preserve the PI dynamics.
            let first = self.panic_first.get();
            let panic_start = tagged & ev & !nset & huge;
            let restart = invalidate | (pop & eligible & !h.valid) | (ev & (big | spk));
            let clean = alarm & proc & !big & !spk & !invalidate;
            let release = requalify & renewed & proc & on_target & (!alarm | (first & clean))
                & !since_step.bit(31) & Bit::from(since_step != 0u8);
            let ki_freq = p_nset | p_freq;
            let ien = muv & !hold & !p_spkbig;
            let fc_inc = mux(
                Bit::from(fc >= FREQ_N),
                U::<3>::from(FREQ_N),
                fc + U::<3>::from(1u8),
            );
            let fc_n = mux(spk, U::<3>::from(0u8), mux(hold, U::<3>::from(1u8), fc_inc));
            let freq_done = Bit::from(fc_n >= FREQ_N);
            // Next state of a valid event (unused otherwise).
            let st_n = mux(
                nset,
                U::<3>::from(FREQ),
                mux(
                    huge,
                    U::<3>::from(PANIC),
                    mux(
                        big,
                        U::<3>::from(SPIK),
                        mux(
                            sp,
                            U::<3>::from(SYNC),
                            mux(
                                s_sync,
                                mux(spk, U::<3>::from(SPIK), U::<3>::from(SYNC)),
                                mux(freq_done, U::<3>::from(SYNC), U::<3>::from(FREQ)),
                            ),
                        ),
                    ),
                ),
            );
            let step_word = th.concat::<32, 96>(U::<32>::from(0u32));

            // ------------------------------------------------ MUL1 / MUL2
            let add = mux(mb.bit(0), ma, U::<80>::from(0u32));
            let mp_add = mp + add;
            let in_mul1 = Bit::from(ph == MUL1);
            let in_mul2 = Bit::from(ph == MUL2);
            let in_mul = in_mul1 | in_mul2;
            let end_mul1 = in_mul1 & Bit::from(cnt == MUL1_CYCLES - 1);
            let end_mul2 = in_mul2 & Bit::from(cnt == MUL2_CYCLES - 1);

            // ------------------------------------------------ SHR
            let in_shr = Bit::from(ph == SHR);
            let mp_sh = mp >> 1u32;
            let end_shr = in_shr & Bit::from((cnt + U::<5>::from(1u8)) == pl.zext::<5>());
            let sm_n = mux(
                Bit::from((mp_sh >> KP) > MAXTRIM),
                U::<32>::from(MAXTRIM),
                (mp_sh >> KP).slice::<0, 32>(),
            );

            // ------------------------------------------------ FIN
            let in_fin = Bit::from(ph == FIN);
            let dm_w = mux(self.ki3.get(), mp >> (16 + KI_SYNC), mp >> (16 + KI_FREQ));
            let dm = mux(
                Bit::from(dm_w > DMAX),
                U::<32>::from(DMAX),
                dm_w.slice::<0, 32>(),
            );
            let smv = self.sm.get();
            let s = mux(sg_r, -smv, smv);
            let d = mux(sg_r, -dm, dm);
            let f1 = freq + d;
            // Anti-windup: freq moves towards d at most up to lim = MAXTRIM -
            // sm (where freq + slew reaches the clamp), never backwards.
            // Signed compares through the biased form x ^ 2^31.
            let lim = U::<32>::from(MAXTRIM) - smv;
            let nlim = -lim;
            let f1b = f1 ^ SIGN32;
            let fb = freq ^ SIGN32;
            let limb = lim ^ SIGN32;
            let nlimb = nlim ^ SIGN32;
            let f_pos = mux(
                Bit::from(f1b > limb),
                mux(Bit::from(fb > limb), freq, lim),
                f1,
            );
            let f_neg = mux(
                Bit::from(f1b < nlimb),
                mux(Bit::from(fb < nlimb), freq, nlim),
                f1,
            );
            let fnew = mux(sg_r, f_neg, f_pos);
            // The leap channel has one registered cycle of latency.
            // Keep the previous frequency until the first observable
            // cycle of the new trim. A colliding leap wins that cycle.
            let in_fin2 = Bit::from(ph == FIN2);
            let commit = in_fin2 & !invalidate;
            let candidate = mux(tagged, self.staged_freq.get(), freq);
            let trn = clamp_trim(candidate + s);

            // ---- formal properties (orchestrator; docs/formal.md, row "Servo") ----
            // The event of this cycle restated from the raw head of `sel`.
            let r_ev = Bit::from(ph == 0) & Bit::from(sel.peek().is_some()) & h.valid & fresh;
            let r_abs = mux(th.bit(63), U::<64>::from(0u8) - th, th);
            let r_big = Bit::from(r_abs >= U::<64>::from(STEPT_Q + 1));
            let r_huge = Bit::from(r_abs >= U::<64>::from(PANICT_Q + 1));
            check!(
                big == r_big,
                "constant interval agrees with absolute STEPT comparison"
            );
            check!(
                huge == r_huge,
                "constant interval agrees with absolute PANICT comparison"
            );
            check!(
                big | (spk
                    == (!jbig & Bit::from(r_abs > j3.zext::<64>()) & Bit::from(r_abs > SPKMIN_Q))),
                "small-offset spike gate agrees with the full-width reference"
            );
            let m_ev = self.m_ev.get();
            let m_big = self.m_big.get();
            let m_huge = self.m_huge.get();
            let m_st = self.m_st.get();
            let m_ph = self.m_ph.get();
            let m_cyc = self.m_cyc.get();
            let m_done = self.m_done.get();
            let se = self.se.get();
            let stp = self.stp.get();
            let o_trim = mux(hold | self.sx.get(), learned, tr);
            let o_synced = (fs | self.small_spike.get()) & !self.x8.get() & !hold & !alarm & !requalify;
            let wrote_freq = mux(tagged, Bit::from(m_ph == FIN2), Bit::from(m_ph == FIN));
            let cyc = m_cyc.zext::<8>();
            let cnt8 = cnt.zext::<8>();
            let pl8 = pl.zext::<8>();
            let busy = !is_idle;
            let m_after = m_ev & !Bit::from(m_st == NSET);
            // Bounds (trim within +-500 ppm, anti-windup).
            check!(
                in_trim(o_trim),
                "trim is within [-MAXTRIM, MAXTRIM] (+-500 ppm)"
            );
            check!(
                in_trim(freq) & in_trim(tr),
                "the integrator and the slewed trim are within [-MAXTRIM, MAXTRIM]"
            );
            check!(
                Bit::from(self.sm.get() <= U::<32>::from(MAXTRIM)),
                "the slew magnitude is at most MAXTRIM"
            );
            check!(
                !wrote_freq
                    | mux(
                        self.m_sg.get(),
                        sle32(freq, self.m_freq.get()),
                        sle32(self.m_freq.get(), freq)
                    ),
                "anti-windup: the integrator never moves against the offset"
            );
            check!(
                !wrote_freq
                    | Bit::from(freq == self.m_freq.get())
                    | mux(
                        self.m_sg.get(),
                        sle32(self.m_sm.get() - U::<32>::from(MAXTRIM), freq),
                        sle32(freq, U::<32>::from(MAXTRIM) - self.m_sm.get())
                    ),
                "anti-windup: the integrator moves at most to MAXTRIM - slew"
            );
            check!(
                wrote_freq | Bit::from(freq == self.m_freq.get()),
                "outside completion the integrator holds or restores the saved frequency"
            );
            // States.
            check!(
                Bit::from(st <= PANIC) & !Bit::from(st == FSET) & Bit::from(ph <= LOAD),
                "state is NSET, SPIK, FREQ, SYNC or PANIC; the sequencer is in one of its 7 phases"
            );
            check!(
                m_ev | Bit::from(st == m_st),
                "the state changes only on a valid event"
            );
            check!(
                !(m_ev & Bit::from(m_st == NSET)) | Bit::from(st == FREQ),
                "NSET: the first valid event leads to FREQ"
            );
            check!(
                !(m_after & m_huge) | Bit::from(st == PANIC),
                "after start-up an offset above PANICT leads to PANIC"
            );
            check!(
                !(m_after & m_big & !m_huge) | Bit::from(st == SPIK),
                "after start-up an offset above STEPT leads to SPIK"
            );
            check!(
                !(m_after & !m_big)
                    | Bit::from(st == SYNC)
                    | Bit::from(st == FREQ)
                    | (Bit::from(st == SPIK) & Bit::from(m_st == SYNC)),
                "a small offset leads to FREQ or SYNC, or to SPIK from SYNC (spike gate)"
            );
            check!(
                !Bit::from(st == PANIC) | Bit::from(m_st == PANIC) | (m_after & m_huge),
                "PANIC is entered only on an offset above PANICT"
            );
            check!(
                !o_synced | Bit::from(st == FREQ) | Bit::from(st == SYNC)
                    | (Bit::from(st == SPIK) & self.small_spike.get()),
                "synced only in FREQ, SYNC or small-spike holdover"
            );
            // One acquisition step, or a separately authorized service step.
            check!(
                !(se ^ ((m_ev & Bit::from(m_st == NSET) & m_big) | self.m_confirmed.get())),
                "registered pulse after acquisition or confirmation"
            );
            check!(
                !se | (Bit::from(stp.slice::<32, 64>() == self.m_th.get())
                    & Bit::from(stp.slice::<0, 32>() == 0)),
                "the step word is the offset of the event, in the accumulator format"
            );
            check!(
                se | Bit::from(stp == self.m_stp.get()),
                "the step word changes only with step_en"
            );
            check!(!(se & m_done) | self.m_confirmed.get(), "no second acquisition step");
            check!(!self.m_confirmed.get() | (requalify & !o_synced & !alarm
                & (m_ev | self.m_evidence.get()) & m_big & !m_huge & Bit::from(m_st == SPIK) & self.step_wait.get()),
                "service step requires a bounded observation and starts an interlock");
            check!(!requalify | (!o_synced & !armed), "revalidation prevents reuse");
            check!(!confirmed | (!proc & !o_synced & !alarm), "mutually exclusive corrections");
            check!(
                !(se | m_done) | !nset,
                "after a step the state is never NSET again"
            );
            check!(
                !se | (is_idle & Bit::from(freq == self.m_freq.get())),
                "a step starts no computation and leaves the integrator"
            );
            check!(
                !(nset & !se)
                    | (Bit::from(stp == 0)
                        & Bit::from(freq == 0)
                        & Bit::from(tr == 0)
                        & is_idle
                        & !m_done),
                "NSET: no step yet, trim 0"
            );
            // The PI loop holds its correction even when PANIC recovery restarts.
            check!(
                !self.m_quiet.get()
                    | (Bit::from(st == m_st)
                        & Bit::from(freq == self.m_freq.get())
                        & Bit::from(tr == self.m_tr.get())
                        & Bit::from(tl == self.m_tl.get())
                        & Bit::from(pl == self.m_pl.get())
                        & !(muv ^ self.m_muv.get())
                        & !(slw ^ self.m_slw.get())
                        & Bit::from(fc == self.m_fc.get())
                        & Bit::from(stp == self.m_stp.get())
                        & !se
                        & is_idle),
                "idle without an event or confirmed service step holds the correction"
            );
            check!(
                !(busy & Bit::from(m_ph == IDLE)) | (m_ev & Bit::from(ph == LOAD)),
                "a computation starts only on a valid event"
            );
            check!(
                !(m_after & m_huge)
                    | (is_idle
                        & Bit::from(freq == self.m_freq.get())
                        & Bit::from(tr == self.m_tr.get())),
                "an offset above PANICT is never followed after start-up"
            );
            check!(
                !(m_after & m_big & (Bit::from(m_st == FREQ) | Bit::from(m_st == SYNC)))
                    | (is_idle
                        & Bit::from(freq == self.m_freq.get())
                        & Bit::from(tr == self.m_tr.get())),
                "FREQ/SYNC: an offset above STEPT is ignored"
            );
            // Timing of a processed update (header "Timing"): P + 51 + poll cycles.
            check!(
                Bit::from(pl <= POLL_MAX) & (!busy | Bit::from(pl >= POLL_MIN)),
                "the poll of an update is clamped to 4..=10"
            );
            check!(
                !busy | (muv & !nset & !Bit::from(st == PANIC)),
                "a computation runs in SPIK, FREQ or SYNC only"
            );
            check!(
                !in_load
                    | Bit::from(
                        prepared_mag
                            == mux(self.m_th.get().bit(63), -self.m_th.get(), self.m_th.get())
                    ),
                "LOAD uses the magnitude of the accepted event"
            );
            check!(
                !in_mul1
                    | (Bit::from(cnt < MUL1_CYCLES) & Bit::from(cyc == cnt8 + U::<8>::from(2u8))),
                "MUL1 is cycles P+2..P+31"
            );
            check!(
                !in_shr | (Bit::from(cnt8 < pl8) & Bit::from(cyc == cnt8 + U::<8>::from(32u8))),
                "SHR is cycles P+32..P+31+poll"
            );
            check!(
                !in_mul2
                    | (Bit::from(cnt < MUL2_CYCLES)
                        & Bit::from(cyc == cnt8 + pl8 + U::<8>::from(32u8))),
                "MUL2 is cycles P+32+poll..P+48+poll"
            );
            check!(
                !in_fin | Bit::from(cyc == pl8 + U::<8>::from(49u8)),
                "FIN is cycle P+49+poll"
            );
            check!(
                !in_fin2 | Bit::from(cyc == pl8 + U::<8>::from(50u8)),
                "FIN2 is cycle P+50+poll"
            );
            check!(
                !busy | Bit::from(cyc <= 60),
                "an update is processed in at most 61 cycles"
            );
            cover!(se, "a step is commanded");
            cover!(in_fin2, "an update is processed to its end");
            cover!(Bit::from(st == PANIC), "PANIC is reached");
            cover!(Bit::from(st == SPIK), "SPIK is reached");
            cover!(
                m_ev & !m_big & Bit::from(m_st == NSET),
                "a first small offset is processed without a step"
            );

            with!(self <= {
                observed_epoch: epoch,
                m_confirmed: confirmed,
                m_evidence: evidence,
                cancel ? armed_step: Bit::Zero,
                candidate_step & !paired ? {
                    armed_step: Bit::One, witness_second: h.step_second, witness_offset: th,
                },
                confirmed ? {
                    armed_step: Bit::Zero, requalify: Bit::One,
                    witness_second: seconds, slw: Bit::Zero,
                },
                release ? requalify: Bit::Zero,
                panic_hold: panic_start | (alarm & !(first & clean)),
                panic_first: alarm & !restart & (first ^ clean),
                just_finished: tagged & commit,
                self.step_wait.get() & step_arrived ? step_wait: Bit::Zero,
                pending_leap ? { step_wait: Bit::One, step_epoch: issued },
                invalidate ? {
                    need_correction: Bit::One, muv: Bit::Zero, slw: Bit::Zero,
                    fc: U::<3>::from(0u8),
                },
                proc ? need_correction: Bit::Zero,
                do_step & tagged ? {
                    step_wait: Bit::One, step_epoch: epoch, need_correction: Bit::One,
                },
                ev & Bit::from(DEDUP) ? { last_valid: Bit::One, last_epoch: epoch, last_t4: h.t4 },
                se: Bit::Zero,
                mag_lo: mag_lo,
                mag_hi: mag_hi,
                mag_carry: mag_carry,
                sx: past_poll(el, pl),
                // proc writes update_time on this edge. Do not expire the
                // previous reference over its replacement. Once unlocked,
                // preserve the normal acquisition and recovery pipeline.
                x8: past_8polls(holdover_age, pl) & !(proc & o_synced),
                ev ? st: st_n,
                ev ? small_spike: s_sync & spk,
                p_freq ? fc: fc_n,
                (p_nset | do_step) ? fc: U::<3>::from(0u8),
                p_spkbig ? slw: Bit::One,
                p_spksmall ? slw: Bit::Zero,
                do_step ? {
                    stp: step_word,
                    se: Bit::One,
                    update_time: step_time,
                    pl: pn,
                    tr: learned,
                    muv: Bit::Zero,
                },
                proc ? {
                    update_time: now,
                    pl: pn,
                    muv: Bit::One,
                    tr: learned,
                    ph: U::<3>::from(LOAD),
                    mq: mux(ien, mq, U::<17>::from(0u32)),
                    sg: sg,
                    ki3: !ki_freq,
                },
                in_load ? {
                    ma: prepared_mag.zext::<80>(),
                    mb: U::<32>::from(CQ),
                    mp: U::<80>::from(0u32),
                    cnt: U::<5>::from(0u8),
                    ph: U::<3>::from(MUL1),
                },
                in_mul ? {
                    mp: mp_add,
                    ma: ma << 1u32,
                    mb: mb >> 1u32,
                    cnt: cnt + U::<5>::from(1u8),
                },
                end_mul1 ? {
                    ph: U::<3>::from(SHR),
                    cnt: U::<5>::from(0u8),
                    mp: mp_add >> CS,
                },
                in_shr ? {
                    mp: mp_sh,
                    cnt: cnt + U::<5>::from(1u8),
                },
                end_shr ? {
                    ph: U::<3>::from(MUL2),
                    cnt: U::<5>::from(0u8),
                    ma: mp_sh,
                    mb: self.mq.get().zext::<32>(),
                    mp: U::<80>::from(0u32),
                    sm: sm_n,
                },
                end_mul2 ? ph: U::<3>::from(FIN),
                in_fin ? ph: U::<3>::from(FIN2),
                in_fin & !tagged ? freq: fnew,
                in_fin & tagged ? staged_freq: fnew,
                commit ? tr: trn,
                commit & tagged ? { freq: candidate, staged_freq: freq },
                rollback ? { freq: learned, tr: learned },
                in_fin2 | (invalidate & busy) ? ph: U::<3>::from(IDLE),
                // Monitors.
                m_ev: r_ev,
                m_th: th,
                m_big: r_big,
                m_huge: r_huge,
                m_quiet: is_idle & !r_ev & !confirmed & !invalidate,
                m_st: st,
                m_ph: ph,
                // A notification can coincide with a new selection.
                // Compare ignored events with the committed values at
                // admission, including a rollback on this very edge.
                m_freq: learned,
                m_tr: mux(rollback, learned, tr),
                m_tl: tl,
                m_pl: pl,
                m_muv: muv,
                m_slw: slw,
                m_fc: fc,
                m_stp: stp,
                m_sm: smv,
                m_sg: sg_r,
                m_cyc: mux(r_ev, U::<7>::from(1u8), mux(Bit::from(m_cyc == 127), m_cyc, m_cyc + U::<7>::from(1u8))),
                se ? m_done: Bit::One,
            });
            trim.set(o_trim);
            step.set(stp);
            step_en.set(se);
            state.set(mux(alarm, U::<3>::from(PANIC), st));
            synced.set(o_synced);
            corrected_at.set(last_correction);
        }
    }
}
