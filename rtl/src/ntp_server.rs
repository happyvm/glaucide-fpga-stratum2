// SPDX-License-Identifier: Apache-2.0
//! Common NTP server metadata, policy constants and rate-limiter hashing.
use txhdl::types::{Bit, U};
use txhdl::{Transaction as TransactionDerive, Value as ValueDerive};

/// UDP port of NTP.
pub const NTP_PORT: u16 = 123;
/// Length of every reply (and minimum length of a request), bytes.
pub const NTP_LEN: u16 = 48;
/// Default precision field: −24 (≈ 60 ns, `docs/references.md`), T2.7.
pub const DEFAULT_PRECISION: u8 = 0xE8;
/// Reference ID of a Kiss-o'-Death `RATE` packet: ASCII "RATE".
pub const KOD_RATE: u32 = 0x5241_5445;
/// Address bits of the rate-limiter table.
pub const RL_IDX_BITS: u32 = 12;
/// Words of the rate-limiter table.
pub const RL_ENTRIES: usize = 1 << RL_IDX_BITS;
/// Leak probability exponent: a request over its limit is still answered
/// with probability 2^-`RL_LEAK_LOG2` (F2). The integration feeds the
/// `leak` wire with [`RL_LEAK_Q16`].
pub const RL_LEAK_LOG2: u32 = 4;
/// The `leak` wire value for [`RL_LEAK_LOG2`]: probability in units of 2^-16.
pub const RL_LEAK_Q16: u16 = 1 << (16 - RL_LEAK_LOG2);

/// Where and how a reply goes; one per reply, before its 48 bytes.
#[derive(TransactionDerive, ValueDerive, Clone, Copy, Default, Debug)]
pub struct NtpReplyMeta {
    /// 0 = IPv4, 1 = IPv6 (the channel the request came on).
    pub family: Bit,
    /// The client's address (the request's source); IPv4 in the low 32 bits.
    pub dst_ip: U<128>,
    /// The address the request was sent to: answer from it.
    pub src_ip: U<128>,
    /// The client's MAC (the request frame's source MAC).
    pub dst_mac: U<48>,
    /// 123.
    pub sport: U<16>,
    /// The client's source port.
    pub dport: U<16>,
    /// UDP payload length: 48.
    pub len: U<16>,
}

/// Multiplicative constant of the Weyl counter of the leak generator
/// (2^64 / golden ratio, odd).
pub const RNG_WEYL: u64 = 0x9E37_79B9_7F4A_7C15;

/// SplitMix64 finaliser (Steele, Lea, Flood): a bijective, well mixing
/// function of 64 bits, used at elaboration time only.
pub const fn splitmix64(x: u64) -> u64 {
    let mut z = x.wrapping_add(RNG_WEYL);
    z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    z ^ (z >> 31)
}

/// The multiplier of the rate-limiter hash for a secret: SplitMix64 of the
/// secret, made odd. It is what the integration puts on the `hash_key`
/// wire (a constant: the mixing costs no hardware). Mixing it at build time
/// makes the quality of the hash independent of the structure of the
/// secret (a multiply-shift hash is poor for a multiplier such as
/// 0x1111...).
pub const fn rl_mult(secret: u64) -> u64 {
    splitmix64(secret) | 1
}

/// The additive constant of the rate-limiter hash for a multiplier: the
/// multiplier rotated by 32 bits, xor [`RNG_WEYL`] (computed in hardware
/// from the `hash_key` wire).
pub const fn rl_add(mult: u64) -> u64 {
    mult.rotate_left(32) ^ RNG_WEYL
}

/// Rate-limiter bucket of a 64-bit source key under a 64-bit secret: the
/// top [`RL_IDX_BITS`] bits of `(m * key + rl_add(m)) mod 2^64` with
/// `m = rl_mult(secret)` (multiply-shift hashing, Dietzfelbinger et al.).
/// This is the exact function the unit computes serially (see « Rate
/// limiter »); the key is the IPv4 address zero extended, or the /64
/// prefix of an IPv6 address.
pub const fn rl_index(key: u64, secret: u64) -> usize {
    let m = rl_mult(secret);
    (m.wrapping_mul(key).wrapping_add(rl_add(m)) >> (64 - RL_IDX_BITS)) as usize
}

/// Quality test of a rate-limiter secret (ntpperf finding N1, `docs/security.md`): a
/// multiply-shift hash is universal only on average over its multiplier, and for some
/// secrets CONSECUTIVE client addresses fall into very few buckets and share limits.
/// This counts the distinct buckets used by arithmetic progressions of addresses (a /24
/// of hosts: stride 1 and 2; consecutive /24 and /16 networks: strides 256 and 65536,
/// starting at 192.0.2.0) and requires at least ~90 % of what a random function would
/// use (random expectation: 2589 of 4096 for 4096 keys, 1612 for 2048). It is a const
/// fn: `config::Checks` runs it at compile time, `tools/gen_rate_secret.py` is the same
/// test in Python to pick a value. About 4 secrets in 10 pass.
pub const fn rl_secret_ok(secret: u64) -> bool {
    const CASES: [(u64, usize, usize); 4] = [
        (1, 4096, 2330),
        (2, 4096, 2330),
        (256, 2048, 1450),
        (65536, 2048, 1450),
    ];
    let mut c = 0;
    while c < CASES.len() {
        let (stride, n, min) = CASES[c];
        let mut seen = [false; 4096];
        let mut distinct = 0usize;
        let mut i = 0u64;
        while i < n as u64 {
            let b = rl_index(0xC000_0200u64 + i * stride, secret);
            if !seen[b] {
                seen[b] = true;
                distinct += 1;
            }
            i += 1;
        }
        if distinct < min {
            return false;
        }
        c += 1;
    }
    true
}

/// UDP source ports a request is never answered from (rule N1 extended,
/// F8): 0 (reserved, no valid sender) and the classic "small services"
/// echo (7), daytime (13), qotd (17), chargen (19), time (37), the ones
/// that answer or reflect text/binary back to the sender.
pub const fn src_port_denied(p: u16) -> bool {
    matches!(p, 0 | 7 | 13 | 17 | 19 | 37)
}
