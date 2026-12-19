// SPDX-License-Identifier: Apache-2.0
//! Internet checksum arithmetic and result metadata shared by native word engines.
use super::comp::mux;
use txhdl::types::{Bit, U};
use txhdl::{lower, Transaction as TransactionDerive, Value as ValueDerive};

/// Adds one 16-bit word to a 32-bit running sum. No end-around carry: a
/// sum of up to 65536 words stays below 2^32 (see the module documentation).
#[lower]
pub fn csum_add(acc: U<32>, word: U<16>) -> U<32> {
    acc + word.zext::<32>()
}

/// Folds the carries of a 32-bit sum twice and returns the one's complement
/// sum (not complemented). The first fold leaves at most 0x1FFFE, the second
/// at most 0xFFFF; the second fold is what makes the result fit 16 bits.
#[lower]
pub fn csum_fold(acc: U<32>) -> U<16> {
    let x1 = (acc & U::<32>::from(0xFFFFu32)) + (acc >> 16u32);
    let x2 = (x1 & U::<32>::from(0xFFFFu32)) + (x1 >> 16u32);
    x2.slice::<0, 16>()
}

/// End-around-carry addition with a canonical 16-bit running sum. Unlike
/// truncating a plain sum, this preserves both 0x0000 and negative zero 0xFFFF.
#[lower]
pub fn csum16_add(acc: U<16>, word: U<16>) -> U<16> {
    let wide = acc.zext::<17>() + word.zext::<17>();
    wide.slice::<0, 16>() + wide.bit(16).zext::<16>()
}

/// Test the next sum without placing the carry fold before the comparator.
#[lower]
pub fn csum16_ok_after_add(acc: U<16>, word: U<16>) -> Bit {
    let wide = acc.zext::<17>() + word.zext::<17>();
    Bit::from(wide == 0xffffu32) | Bit::from(wide == 0x1fffeu32)
}

/// The double fold yields 0xffff exactly when the first sum is 0xffff
/// (complementary halves) or 0x1fffe (both halves are 0xffff).
/// Test these patterns without a carry chain in the RX path.
#[lower]
pub fn csum_ok(acc: U<32>) -> Bit {
    Bit::from(acc.slice::<0, 16>() == !acc.slice::<16, 16>())
        | Bit::from(acc == 0xffff_ffffu32)
}

/// Sum of the eight 16-bit words of a 128-bit address, as a balanced tree
/// of additions (depth 3, task T5.3): the same integer as a chain, since
/// no partial sum can wrap (at most `8 * 0xFFFF`).
#[lower]
pub fn sum8(x: U<128>) -> U<32> {
    let b0 = csum_add(x.slice::<0, 16>().zext::<32>(), x.slice::<16, 16>());
    let b1 = csum_add(x.slice::<32, 16>().zext::<32>(), x.slice::<48, 16>());
    let b2 = csum_add(x.slice::<64, 16>().zext::<32>(), x.slice::<80, 16>());
    let b3 = csum_add(x.slice::<96, 16>().zext::<32>(), x.slice::<112, 16>());
    (b0 + b1) + (b2 + b3)
}

/// Unfolded sum of the RFC 768 pseudo-header for IPv4: source, destination
/// (IPv4 in the low 32 bits of the arguments' words), zero and protocol as
/// one word, upper-layer length. Result in `0..=6 * 0xFFFF`. A balanced
/// tree of additions (depth 3, task T5.3): no partial sum wraps, so it is
/// the plain integer sum of the six words.
#[lower]
pub fn pseudo_v4(src: U<32>, dst: U<32>, proto: U<8>, len: U<16>) -> U<32> {
    let a = csum_add(src.slice::<0, 16>().zext::<32>(), src.slice::<16, 16>());
    let b = csum_add(dst.slice::<0, 16>().zext::<32>(), dst.slice::<16, 16>());
    let c = csum_add(proto.zext::<32>(), len);
    (a + b) + c
}

/// Unfolded sum of the RFC 8200 section 8.1 pseudo-header for IPv6: source,
/// destination, 32-bit upper-layer length, three zero bytes and the next
/// header (one word `0x00NN`). Result in `0..=19 * 0xFFFF`. A balanced tree
/// of additions (depth 5 instead of a chain of 19, task T5.3): no partial
/// sum wraps, so it is the plain integer sum of the nineteen words.
#[lower]
pub fn pseudo_v6(src: U<128>, dst: U<128>, next: U<8>, len: U<32>) -> U<32> {
    let t = csum_add(
        csum_add(next.zext::<32>(), len.slice::<16, 16>()),
        len.slice::<0, 16>(),
    );
    (sum8(src) + sum8(dst)) + t
}

/// UDP over IPv4 (RFC 768): a computed checksum of 0x0000 is sent as 0xFFFF.
/// The argument is the complemented sum, i.e. the value [`CsumOut::sum`].
#[lower]
pub fn udp_csum_final(sum: U<16>) -> U<16> {
    mux(sum == U::<16>::from(0u16), U::<16>::from(0xFFFFu16), sum)
}

/// The checksum of one stream, sent when its last byte is taken.
#[derive(TransactionDerive, ValueDerive, Clone, Copy, Default, Debug)]
pub struct CsumOut {
    /// One's complement of the folded sum: the value for a header field.
    pub sum: U<16>,
    /// 1 when the folded sum is 0xFFFF (receiver check, field included).
    pub ok: Bit,
}
