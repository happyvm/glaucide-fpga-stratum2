// SPDX-License-Identifier: Apache-2.0
//! Shared types of the NTP client side (clock filter, selection, servo, sync
//! state). Written once by the orchestrator so the units developed in parallel
//! agree on their interfaces. Do not change a field without telling the
//! orchestrator (add a note in docs/questions.md).
//!
//! # Fixed-point conventions
//! * Times and durations are 64-bit **32.32** fixed point seconds (`Ts` of
//!   stream.rs: 32 integer bits of seconds, 32 fraction bits).
//! * **Offsets are signed**: two's complement in a `U<64>` (range about
//!   ±2^31 s, resolution 2^-32 s = 0.23 ns).
//! * Delays, dispersions, jitters and root distances are unsigned `U<64>`
//!   (32.32), except `root_delay` / `root_disp`, which are the NTP short
//!   format **16.16** (`U<32>`), as on the wire (RFC 5905 §6).
//! * Up to [`PEERS`] upstream servers, indexed `0..PEERS` (`U<2>`).
use txhdl::types::{Bit, U};
use txhdl::comp::mux;
use txhdl::{Transaction as TransactionDerive, Value as ValueDerive};

/// Number of upstream peers (matches `ConfigSet::UPSTREAM` in config.rs).
pub const PEERS: usize = 4;
/// Maximum clock frequency tolerance PHI, 15 ppm (RFC 5905 §7.3), in
/// 2^-32 s per second: 15e-6 * 2^32 = 64424.5, rounded to 64425.
pub const PHI_Q32: u64 = 64_425;
/// Stratum above which a source is unusable (RFC 5905 MAXSTRAT).
pub const MAXSTRAT: u8 = 16;
/// Internal split status only. Bits 7:6 carry LI and bits 4:0 the stratum.
pub(crate) const TX_GUARD: u8 = 0x20;

/// RFC 5905 §6 reserves zero for unknown time. Encode a locally generated
/// timestamp at the exact era boundary one 32.32 tick later. Never apply
/// this to an echoed Origin, an incoming packet or a historical TX stamp.
#[txhdl::lower]
pub(crate) fn wire_timestamp(ts: U<64>) -> U<64> {
    mux(Bit::from(ts == 0u64), U::<64>::from(1u8), ts)
}

/// A short interval in NTP 32.32 format. Differences smaller than half an
/// era survive rollover. A genuine backward step has zero elapsed time.
#[txhdl::lower]
pub fn elapsed(now: U<64>, since: U<64>) -> U<64> {
    let delta = now - since;
    mux(delta.bit(63), U::<64>::from(0u8), delta)
}

/// RFC 5905 §§6,8. Apply only to time samples, never KoD. Zero means
/// unknown, so it can also mark an empty per-association T3 history.
/// Compare previous T3 for equality only. The reference time may be
/// unknown, or precede T3 across the era boundary (Appendix A.5.1.1).
#[txhdl::lower]
pub(crate) fn valid_server_times(t2: U<64>, t3: U<64>, reference: U<64>, last_t3: U<64>) -> Bit {
    let reference_ok = Bit::from(reference == 0u64) | !(t3 - reference).bit(63);
    Bit::from(t2 != 0u64) & Bit::from(t3 != 0u64) & Bit::from(t3 != last_t3) & reference_ok
}

/// Parse one word of an extension chain (RFC 7822 §3). Remaining counts
/// body words after the header. Each field needs 16 bytes. The short flag
/// marks a field below 28 bytes for callers checking an unsigned trailer.
#[txhdl::lower]
pub(crate) fn unsigned_extension_word(
    remaining: U<14>, short: Bit, bad: Bit, data: U<32>, keep: U<4>,
) -> U<16> {
    let header = Bit::from(remaining == 0u8);
    let words = data.slice::<2, 14>();
    let invalid_header = Bit::from(data.slice::<0, 2>() != 0u8) | Bit::from(words < 4u8);
    let left = mux(header, words - 1u8, remaining - 1u8);
    let next_short = mux(header, Bit::from(words < 7u8), short);
    let next_bad = bad | Bit::from(keep != 15u8) | (header & invalid_header);
    left.zext::<16>() | (next_short.zext::<16>() << 14u32) | (next_bad.zext::<16>() << 15u32)
}

/// Check arrival time even when RX wins arbitration over the timeout scan.
/// Use T4, never the end of parsing/CMAC verification. A small negative
/// measurement is not a delay of nearly one era.
#[txhdl::lower]
pub(crate) fn reply_expired(t4: U<64>, sent_s: U<32>, deadline: U<32>) -> Bit {
    let age = t4.slice::<32, 32>() - sent_s;
    !age.bit(31) & Bit::from(age >= deadline)
}

/// Static Reference IDs, least significant word first (slot 0).
#[txhdl::lower]
pub(crate) fn peer_id(ids: U<128>, peer: U<2>) -> U<32> {
    let pair = mux(peer.bit(1), ids.slice::<64, 64>(), ids.slice::<0, 64>());
    mux(peer.bit(0), pair.slice::<32, 32>(), pair.slice::<0, 32>())
}

/// A secondary can name several slots if two RefIDs collide. A primary
/// carries a clock code even if the bytes spell a configured identity.
#[txhdl::lower]
pub(crate) fn parents(ids: U<128>, rid: U<32>, stratum: U<8>) -> U<4> {
    let found = Bit::from(rid == ids.slice::<0, 32>()).zext::<4>()
        | (Bit::from(rid == ids.slice::<32, 32>()).zext::<4>() << 1u32)
        | (Bit::from(rid == ids.slice::<64, 32>()).zext::<4>() << 2u32)
        | (Bit::from(rid == ids.slice::<96, 32>()).zext::<4>() << 3u32);
    mux(Bit::from(stratum >= 2u8) & Bit::from(stratum < 16u8), found, U::<4>::from(0u8))
}

/// One round of pruning. Start with all present nodes pending. A path
/// surviving four rounds on four nodes reaches a cycle or an unobserved
/// configured parent. At least one present alias suffices for presence,
/// but every matching path through a present parent must be safe.
#[txhdl::lower]
fn unresolved(refs: U<4>, present: U<4>, pending: U<4>, multiple: Bit) -> Bit {
    Bit::from((refs & pending) != 0u8)
        | (multiple & Bit::from(refs != 0u8) & Bit::from((refs & present) == 0u8))
}

#[txhdl::lower]
pub(crate) fn blocked_refs(
    a: U<4>, b: U<4>, c: U<4>, d: U<4>, present: U<4>, pending: U<4>, multiple: Bit,
) -> U<4> {
    let live = pending & present;
    let blocked = unresolved(a, present, live, multiple).zext::<4>()
        | (unresolved(b, present, live, multiple).zext::<4>() << 1u32)
        | (unresolved(c, present, live, multiple).zext::<4>() << 2u32)
        | (unresolved(d, present, live, multiple).zext::<4>() << 3u32);
    blocked & present
}

/// The client can finish a poll without a reply, including when address
/// resolution fails. Carry the generation of that decision across both
/// queues even if the transfer is delayed by backpressure.
#[derive(TransactionDerive, ValueDerive, Clone, Copy, Default, Debug)]
pub struct PollMiss {
    /// DENY or RSTR withdraws this association and its entire filter window.
    /// Keep the flag above the existing epoch and peer bits on the wire.
    pub demobilize: Bit,
    pub epoch: U<16>,
    pub peer: U<2>,
}

/// One measurement against one peer: the result of one request/reply
/// exchange (RFC 5905 §8: T1 origin, T2 receive, T3 transmit, T4 arrival).
#[derive(TransactionDerive, ValueDerive, Clone, Copy, Default, Debug)]
pub struct Sample {
    /// Clock generation of the request used for the measurement.
    pub epoch: U<16>,
    pub peer: U<2>,
    /// theta = ((T2 - T1) + (T3 - T4)) / 2, signed 32.32.
    pub offset: U<64>,
    /// delta = max(local precision, (T4 - T1) - (T3 - T2)), unsigned 32.32.
    pub delay: U<64>,
    /// Dispersion of the sample: the peer's precision plus our own precision
    /// plus PHI times the measurement interval (computed by the client).
    pub disp: U<64>,
    /// Our clock when the reply arrived (T4), used to age the sample.
    pub t4: U<64>,
    /// Peer's stratum, leap indicator (0..=3, 3 = unsynchronised), reference
    /// id, root delay and root dispersion (16.16), poll exponent, copied from
    /// the reply.
    pub stratum: U<8>,
    pub leap: U<2>,
    pub ref_id: U<32>,
    pub root_delay: U<32>,
    pub root_disp: U<32>,
}

/// The filtered state of one peer, after the clock filter (RFC 5905 §10).
#[derive(TransactionDerive, ValueDerive, Clone, Copy, Default, Debug)]
pub struct PeerStat {
    /// Latest usable reply agrees with the published minimum-delay sample.
    pub witness_valid: Bit,
    pub witness_second: U<32>,
    pub epoch: U<16>,
    pub peer: U<2>,
    /// At least one sample is in the filter and the peer is usable
    /// (reach != 0, stratum 1..15, not leap 3).
    pub valid: Bit,
    /// Offset and delay of the minimum-delay sample of the filter.
    pub offset: U<64>,
    pub delay: U<64>,
    /// Filter dispersion and jitter (RMS of offset differences, RFC 5905 §10).
    pub disp: U<64>,
    pub jitter: U<64>,
    /// Reachability register: last 8 polls, 1 = answered.
    pub reach: U<8>,
    /// Copied from the peer's last reply.
    pub stratum: U<8>,
    pub leap: U<2>,
    pub ref_id: U<32>,
    pub root_delay: U<32>,
    pub root_disp: U<32>,
    /// Time of the last accepted sample (our clock), 32.32.
    pub t4: U<64>,
}

/// The system peer chosen by selection and clustering (RFC 5905 §11.2),
/// with the combined offset the servo must remove.
#[derive(TransactionDerive, ValueDerive, Clone, Copy, Default, Debug)]
pub struct Selected {
    /// At least one survivor corroborated the step in this or the preceding second.
    pub step_refresh: Bit,
    /// Fresh, tightly grouped majority on the four-source France profile.
    pub renewal_quorum: Bit,
    pub step_quorum: Bit,
    pub step_second: U<32>,
    pub epoch: U<16>,
    /// A system peer exists (at least one survivor, majority intersection).
    pub valid: Bit,
    pub peer: U<2>,
    /// Combined offset (signed 32.32) and jitter (system jitter).
    pub offset: U<64>,
    pub jitter: U<64>,
    /// Root distance of the system peer (32.32).
    pub root_dist: U<64>,
    /// System peer stratum and reference data, plus the surviving peers' leap vote.
    /// (16.16), delay (32.32) and filter dispersion (32.32), and the time
    /// (our clock) of its last sample.
    pub stratum: U<8>,
    pub leap: U<2>,
    pub ref_id: U<32>,
    pub root_delay: U<32>,
    pub root_disp: U<32>,
    pub delay: U<64>,
    pub disp: U<64>,
    pub t4: U<64>,
}
