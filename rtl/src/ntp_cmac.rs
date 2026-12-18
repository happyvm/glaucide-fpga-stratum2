// SPDX-License-Identifier: Apache-2.0
//! AES-128 column logic and offline key schedule for fixed-length NTP CMAC.
use txhdl::comp::mux;
use txhdl::types::{Bit, U};
use txhdl::lower;

// AES substitution table, packed in rows with the lowest column in the
// least significant byte. The same table is used for the offline keys.
const SBOX: [u128; 16] = [
    0x76abd7fe2b670130c56f6bf27b777c63,
    0xc072a49cafa2d4adf04759fa7dc982ca,
    0x1531d871f1e5a534ccf73f362693fdb7,
    0x75b227ebe28012079a059618c323c704,
    0x842fe329b3d63b52a05a6e1b1a2c8309,
    0xcf584c4a39becb6a5bb1fc20ed00d153,
    0xa89f3c507f02f94585334d43fbaaefd0,
    0xd2f3ff1021dab6bcf5389d928f40a351,
    0x73195d643d7ea7c41744975fec130ccd,
    0xdb0b5ede14b8ee4688902a22dc4f8160,
    0x79e4959162acd3c25c2406490a3a32e0,
    0x08ae7a65eaf4566ca94ed58d6d37c8e7,
    0x8a8bbd4b1f74dde8c6b4a61c2e2578ba,
    0x9e1dc186b95735610ef6034866b53e70,
    0xdf2855cee9871e9b948ed9691198f8e1,
    0x16bb54b00f2d99416842e6bf0d89a18c,
];

const fn sub(x: u8) -> u8 {
    (SBOX[(x >> 4) as usize] >> ((x & 15) * 8)) as u8
}

const fn mul2(x: u8) -> u8 {
    (x << 1) ^ if x & 0x80 != 0 { 0x1b } else { 0 }
}

pub const fn schedule(key: u128) -> [u128; 11] {
    let mut keys = [0; 11];
    keys[0] = key;
    let mut rc = 1u8;
    let mut r = 1;
    while r <= 10 {
        let last = keys[r - 1];
        let t = (last as u32).rotate_left(8).to_be_bytes();
        let g = u32::from_be_bytes([sub(t[0]) ^ rc, sub(t[1]), sub(t[2]), sub(t[3])]);
        let a = ((last >> 96) as u32) ^ g;
        let b = ((last >> 64) as u32) ^ a;
        let c = ((last >> 32) as u32) ^ b;
        let d = (last as u32) ^ c;
        keys[r] = ((a as u128) << 96) | ((b as u128) << 64) | ((c as u128) << 32) | d as u128;
        rc = mul2(rc);
        r += 1;
    }
    keys
}

/// Derive the CMAC subkey table during provisioning. Disabled slots
/// have neither a credential nor a derived subkey.
pub fn server_subkeys(keys: &[u128]) -> Vec<u128> {
    keys.iter().map(|&key| if key == 0 { 0 } else { subkey(schedule(key)) }).collect()
}

pub const fn subkey(keys: [u128; 11]) -> u128 {
    let mut state = keys[0];
    let mut r = 1;
    while r <= 10 {
        let bytes = state.to_be_bytes();
        let mut next = [0; 16];
        let mut col = 0;
        while col < 4 {
            let a = sub(bytes[4 * col]);
            let b = sub(bytes[4 * ((col + 1) % 4) + 1]);
            let c = sub(bytes[4 * ((col + 2) % 4) + 2]);
            let d = sub(bytes[4 * ((col + 3) % 4) + 3]);
            let t = a ^ b ^ c ^ d;
            let v = if r == 10 {
                [a, b, c, d]
            } else {
                [a ^ t ^ mul2(a ^ b), b ^ t ^ mul2(b ^ c),
                 c ^ t ^ mul2(c ^ d), d ^ t ^ mul2(d ^ a)]
            };
            next[4 * col] = v[0];
            next[4 * col + 1] = v[1];
            next[4 * col + 2] = v[2];
            next[4 * col + 3] = v[3];
            col += 1;
        }
        state = u128::from_be_bytes(next) ^ keys[r];
        r += 1;
    }
    (state << 1) ^ if (state >> 127) != 0 { 0x87 } else { 0 }
}

#[lower]
fn choose4(i: U<2>, a: U<32>, b: U<32>, c: U<32>, d: U<32>) -> U<32> {
    mux(i.bit(1), mux(i.bit(0), d, c), mux(i.bit(0), b, a))
}

#[lower]
fn row(i: U<4>, v: U<128>) -> U<8> {
    let q = choose4(i.slice::<2, 2>(), v.slice::<0, 32>(), v.slice::<32, 32>(),
                    v.slice::<64, 32>(), v.slice::<96, 32>());
    let p = mux(i.bit(1), q.slice::<16, 16>(), q.slice::<0, 16>());
    mux(i.bit(0), p.slice::<8, 8>(), p.slice::<0, 8>())
}

#[lower]
fn sbox(x: U<8>) -> U<8> {
    let hi = x.slice::<4, 4>();
    let lo = x.slice::<0, 4>();
    mux(hi == 0u8, row(lo, U::<128>::from(SBOX[0])), U::<8>::from(0u8))
        | mux(hi == 1u8, row(lo, U::<128>::from(SBOX[1])), U::<8>::from(0u8))
        | mux(hi == 2u8, row(lo, U::<128>::from(SBOX[2])), U::<8>::from(0u8))
        | mux(hi == 3u8, row(lo, U::<128>::from(SBOX[3])), U::<8>::from(0u8))
        | mux(hi == 4u8, row(lo, U::<128>::from(SBOX[4])), U::<8>::from(0u8))
        | mux(hi == 5u8, row(lo, U::<128>::from(SBOX[5])), U::<8>::from(0u8))
        | mux(hi == 6u8, row(lo, U::<128>::from(SBOX[6])), U::<8>::from(0u8))
        | mux(hi == 7u8, row(lo, U::<128>::from(SBOX[7])), U::<8>::from(0u8))
        | mux(hi == 8u8, row(lo, U::<128>::from(SBOX[8])), U::<8>::from(0u8))
        | mux(hi == 9u8, row(lo, U::<128>::from(SBOX[9])), U::<8>::from(0u8))
        | mux(hi == 10u8, row(lo, U::<128>::from(SBOX[10])), U::<8>::from(0u8))
        | mux(hi == 11u8, row(lo, U::<128>::from(SBOX[11])), U::<8>::from(0u8))
        | mux(hi == 12u8, row(lo, U::<128>::from(SBOX[12])), U::<8>::from(0u8))
        | mux(hi == 13u8, row(lo, U::<128>::from(SBOX[13])), U::<8>::from(0u8))
        | mux(hi == 14u8, row(lo, U::<128>::from(SBOX[14])), U::<8>::from(0u8))
        | mux(hi == 15u8, row(lo, U::<128>::from(SBOX[15])), U::<8>::from(0u8))
}

#[lower]
pub fn xtime(x: U<8>) -> U<8> {
    (x << 1u32) ^ mux(x.bit(7), U::<8>::from(0x1bu8), U::<8>::from(0u8))
}

#[lower]
pub fn next_key(key: U<128>, rcon: U<8>) -> U<128> {
    let tail = key.slice::<0, 32>();
    let g = ((sbox(tail.slice::<16, 8>()) ^ rcon).zext::<32>() << 24u32)
        | (sbox(tail.slice::<8, 8>()).zext::<32>() << 16u32)
        | (sbox(tail.slice::<0, 8>()).zext::<32>() << 8u32)
        | sbox(tail.slice::<24, 8>()).zext::<32>();
    let a = key.slice::<96, 32>() ^ g;
    let b = key.slice::<64, 32>() ^ a;
    let c = key.slice::<32, 32>() ^ b;
    let d = tail ^ c;
    a.concat::<32, 64>(b).concat::<64, 128>(c.concat::<32, 64>(d))
}

#[lower]
pub fn word(state: U<128>, i: U<2>) -> U<32> {
    choose4(i, state.slice::<96, 32>(), state.slice::<64, 32>(),
            state.slice::<32, 32>(), state.slice::<0, 32>())
}

#[lower]
pub fn round_column(state: U<128>, key: U<128>, i: U<2>, last: Bit) -> U<32> {
    let a = sbox(word(state, i).slice::<24, 8>());
    let b = sbox(word(state, i + 1u8).slice::<16, 8>());
    let c = sbox(word(state, i + 2u8).slice::<8, 8>());
    let d = sbox(word(state, i + 3u8).slice::<0, 8>());
    let t = a ^ b ^ c ^ d;
    let aa = mux(last, a, a ^ t ^ xtime(a ^ b));
    let bb = mux(last, b, b ^ t ^ xtime(b ^ c));
    let cc = mux(last, c, c ^ t ^ xtime(c ^ d));
    let dd = mux(last, d, d ^ t ^ xtime(d ^ a));
    let mixed = (aa.zext::<32>() << 24u32) | (bb.zext::<32>() << 16u32)
        | (cc.zext::<32>() << 8u32) | dd.zext::<32>();
    mixed ^ word(key, i)
}
