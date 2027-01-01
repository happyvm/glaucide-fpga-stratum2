// SPDX-License-Identifier: Apache-2.0
//! Static configuration (task T4.1), domain `DefaultClock` (`clk_sys`).
//!
//! There is no CPU and no bus in v1: the configuration is chosen at
//! synthesis time by a marker type implementing [`ConfigSet`], in the same
//! way as the timing sets of `phy_init` ([`Board`] is the real design,
//! [`Test`] the addresses of the Python model `tools/golden`, so that the
//! testbenches and the golden vectors agree). [`Config`] turns the chosen
//! set into output wires driven every cycle. It holds no state.
//!
//! Gateway resolution (ARP for the IPv4 gateway, NDP for an IPv6 upstream)
//! is NOT here: `gateway` is only an address, resolved by `arp.rs`.
//!
//! # Configuration sets
//!
//! | Constant | [`Board`] (default) | [`Test`] (golden model) |
//! |---|---|---|
//! | `LOCAL_MAC` | `02:4e:54:50:00:01` | `02:00:00:00:00:01` |
//! | `LOCAL_IP4` | `192.0.2.10` | `192.0.2.1` |
//! | `GATEWAY_IP4`, `NETMASK4` | `192.0.2.254`, `255.255.255.0` | same |
//! | `GATEWAY_IP6` | `fe80::1` | `fe80::1` (on a real network, the router's link-local address) |
//! | `LOCAL_GUA`, `GUA_ENABLED` | `2001:db8:0:1::50:1`, on | `2001:db8::1`, on |
//! | `UPSTREAM` | `192.0.2.1`, `2001:db8::1`, on; two slots off | `192.0.2.99`, `2001:db8::99`, on; two slots off |
//! | `POLL_LOG2` | 6 (64 s) | 6 |
//! | `PRECISION_LOG2` | -24 | -24 |
//! | `RATE_LIMIT_PER_S` | 8 | 8 |
//! | `RATE_SECRET` | `0x376C_73AA_4CFD_2DDD` (public development value: set your own) | `0x770C_9A0D_583E_3A62` |
//! | `ENTROPY_SEED` | `0x6E74_705F_7365_6564` (public development value: set your own) | `0x0123_4567_89AB_CDEF` |
//!
//! The upstream servers of `Board` are the documentation addresses given
//! in the roadmap; they are placeholders to replace before use on a
//! network. `Test` uses 192.0.2.99 and 2001:db8::99 because the golden
//! model's Reference ID is that of 192.0.2.99 (`ntp.refid_ipv4`), and our
//! own address cannot be our upstream.
//!
//! # Address rules (all fixed by the pure functions below)
//!
//! * MACs are `u64` (or `U<48>`) with byte 0, the first on the wire, in the
//!   most significant byte, as in `eth_rx`. `LOCAL_MAC` is unicast by
//!   construction: [`mac_is_unicast`] (group bit clear) is asserted at
//!   compile time for every set; this is the guarantee `local_mac` unicast
//!   that `eth_rx` (T1.5) assumes (`docs/formal.md`, registre des
//!   hypothèses). The orchestrator adds the `check!`; this unit only makes
//!   the value unicast and tests it.
//! * IPv4 addresses are `u32`/`U<32>`, the first byte most significant.
//! * IPv6 addresses are `u128`. Interface identifiers are the modified
//!   EUI-64 of `LOCAL_MAC` ([`eui64_link_local`], [`eui64_global`]):
//!   `ff:fe` inserted in the middle, universal/local bit flipped. The
//!   global address uses this interface identifier, not the `::1` of the
//!   golden model (see the note in `rtl/tests/config.rs`).
//! * `sn_low` is the low 24 bits of the link-local address
//!   ([`solicited_node_low24`]). Both addresses share the same interface
//!   identifier, so their low 24 bits are equal, and the solicited-node
//!   group `33:33:ff:<sn_low>` covers both (RFC 4291 2.7.1, RFC 2464 7).
//!
//! # Ports (no inputs; every output is a wire driven each cycle)
//!
//! | Port | Width | Value |
//! |---|---|---|
//! | `local_mac` | `U<48>` | `LOCAL_MAC` |
//! | `local_ip4` | `U<32>` | `LOCAL_IP4` |
//! | `local_ll` | `U<128>` | `eui64_link_local(LOCAL_MAC)` |
//! | `local_gua` | `U<128>` | `LOCAL_GUA`, valid or not |
//! | `gua_valid` | `Bit` | `GUA_ENABLED`; `local_gua` is only in use when high |
//! | `sn_low` | `U<24>` | `solicited_node_low24(local_ll)` |
//! | `gateway` | `U<32>` | `GATEWAY_IP4` |
//! | `gateway6` | `U<128>` | `GATEWAY_IP6` |
//! | `netmask` | `U<32>` | `NETMASK4` |
//! | `up<i>_addr` | `U<128>` | `UPSTREAM[i].1`, `i` in 0..4; IPv4 in the low 32 bits |
//! | `up<i>_v6` | `Bit` | `UPSTREAM[i].0` (high: IPv6) |
//! | `up<i>_en` | `Bit` | `UPSTREAM[i].2` (high: slot in use) |
//! | `poll_log2` | `U<8>` | `POLL_LOG2` |
//! | `precision` | `U<8>` | `PRECISION_LOG2`, two's complement |
//! | `rate_limit` | `U<16>` | `RATE_LIMIT_PER_S` |
//!
//! Timing: each wire is driven at every rising edge of `clk_sys` with a
//! constant, so from the first edge after reset on it shows that constant
//! for the whole run. A consumer needs no handshake and no synchroniser.
//! The hypothesis that `local_mac` is unicast is guaranteed by the
//! compile-time assertion below (for every set) and tested in
//! `rtl/tests/config.rs`; the `check!` of the proof is written by the
//! orchestrator from this header, not here.
//!
//! # Compile-time checks
//!
//! Every [`ConfigSet`] is checked, when a [`Config`] is built, for: a
//! unicast `LOCAL_MAC` that fits in 48 bits, `GATEWAY_IP6` neither multicast
//! nor unspecified ([`ip6_is_valid_gateway`]), and `POLL_LOG2` in 4..=10.
//! The check is `Config::<C>::CHECK`, forced by `Default`, and the sets
//! [`Board`] and [`Test`] also carry a module-level `const` assertion.
use std::marker::PhantomData;

/// The configuration of one build: every constant the design reads.
pub trait ConfigSet {
    /// Earliest acceptable first correction, in whole NTP seconds. Implementations
    /// must return a constant for the duration of elaboration and simulation.
    fn acquisition_floor() -> Option<u32> {
        None
    }

    /// Use a distinct ephemeral port for each native upstream association.
    const RANDOMIZE_UPSTREAM_PORT: bool = false;
    /// Offer RFC 9769 interleaving in the native upstream client.
    const UPSTREAM_XLEAVE: bool = false;
    /// NTP symmetric authentication for the native client. Zero disables it.
    const CMAC_KEY_ID: u32 = 0;
    const CMAC_KEY: u128 = 0;
    /// Key ID and AES-128 key for each upstream slot. ID zero selects plain NTP.
    /// The legacy shared-key constants remain the default for existing profiles.
    const UPSTREAM_CMAC: [(u32, u128); 4] = [(Self::CMAC_KEY_ID, Self::CMAC_KEY); 4];
    /// Enable mixed plain and AES-CMAC requests on the native server.
    const SERVER_CMAC: bool = false;
    /// Station MAC address, 48 bits, byte 0 in the top byte. Unicast.
    const LOCAL_MAC: u64;
    /// Station IPv4 address.
    const LOCAL_IP4: u32;
    /// IPv4 default gateway (resolved by `arp.rs`, not here).
    const GATEWAY_IP4: u32;
    /// IPv4 netmask (1 bits up to the network part).
    const NETMASK4: u32;
    /// IPv6 default gateway (the router): link-local `fe80::/10` or global.
    /// Must be neither multicast (`ff00::/8`) nor unspecified (`::`).
    const GATEWAY_IP6: u128;
    /// Global IPv6 address, static (a server keeps a fixed, memorable address;
    /// no SLAAC in v1). Its low 24 bits MUST equal those of the link-local
    /// address (`eui64_link_local(LOCAL_MAC)`): `ipv6_rx` has a single
    /// `sn_low` for both solicited-node groups (checked at compile time).
    const LOCAL_GUA: u128;
    /// Whether the global address is in use.
    const GUA_ENABLED: bool;
    /// Split-clock interface. Zero disables local Duplicate Address Detection.
    /// The France profile checks each configured address once before use.
    /// IPv6 upstream polling is not supported with this server-only gate.
    const DAD_TRANSMITS: u8 = 0;
    /// Up to four upstream servers: (is IPv6, address, in use). An IPv4
    /// address is in the low 32 bits of the `u128`.
    const UPSTREAM: [(bool, u128, bool); 4];
    /// Poll interval as a power of two of seconds, 4..=10 (6 is 64 s).
    const POLL_LOG2: u8;
    /// Precision of the server, as a power of two of seconds (-24: 40 ns).
    const PRECISION_LOG2: i8;
    /// Responses allowed per second and per source before rate limiting.
    const RATE_LIMIT_PER_S: u16;
    /// Send a Kiss-o'-Death `RATE` (48 bytes, never larger than the request) to a
    /// rate-limited source instead of staying silent. With it chrony/ntpd back off
    /// (RFC 8633); without it a client polling faster than the limit sees bursts of
    /// replies then silence and keeps its poll interval (`docs/chrony-interop.md` C4).
    const KOD_ENABLE: bool;
    /// Secret key of the rate limiter's hash (`ntp_server.rs`, « Rate
    /// limiter »): it decides which bucket each source falls in, so that an
    /// attacker cannot choose sources that collide with a victim's bucket
    /// or with each other. A build-time constant, NOT a runtime secret:
    /// **every deployment must set its own random 64-bit value** (for
    /// example `python3 -c 'import secrets; print(hex(secrets.randbits(64)))'`)
    /// and keep it out of the public repository; the values of [`Board`]
    /// and [`Test`] are public and for development only. Any value works
    /// (the unit makes the multiplier odd), but avoid 0.
    const RATE_SECRET: u64;
    /// Per-device seed of the client's nonce generator (`entropy.rs`): a build-time
    /// constant, NOT secret from the bitstream but unknown to network attackers.
    /// Every deployment must set its own random value: with a shared public seed
    /// the first requests after reset have only the arrival-timing entropy.
    const ENTROPY_SEED: u64;
    /// Simulation only. Scale the free-running resolution clock by a
    /// power of two when the test clock advances faster than wall time.
    const RESOLUTION_SIM_SHIFT: u8 = 0;
}

/// Keep the board and upstream configuration, with authenticated serving enabled.
pub struct ServerCmac<C>(PhantomData<C>);
impl<C: ConfigSet> ConfigSet for ServerCmac<C> {
    fn acquisition_floor() -> Option<u32> {
        C::acquisition_floor()
    }

    const RANDOMIZE_UPSTREAM_PORT: bool = C::RANDOMIZE_UPSTREAM_PORT;
    const UPSTREAM_XLEAVE: bool = C::UPSTREAM_XLEAVE;
    const SERVER_CMAC: bool = true;
    const CMAC_KEY_ID: u32 = C::CMAC_KEY_ID;
    const CMAC_KEY: u128 = C::CMAC_KEY;
    const UPSTREAM_CMAC: [(u32, u128); 4] = C::UPSTREAM_CMAC;
    const LOCAL_MAC: u64 = C::LOCAL_MAC;
    const LOCAL_IP4: u32 = C::LOCAL_IP4;
    const GATEWAY_IP4: u32 = C::GATEWAY_IP4;
    const NETMASK4: u32 = C::NETMASK4;
    const GATEWAY_IP6: u128 = C::GATEWAY_IP6;
    const LOCAL_GUA: u128 = C::LOCAL_GUA;
    const GUA_ENABLED: bool = C::GUA_ENABLED;
    const DAD_TRANSMITS: u8 = C::DAD_TRANSMITS;
    const UPSTREAM: [(bool, u128, bool); 4] = C::UPSTREAM;
    const POLL_LOG2: u8 = C::POLL_LOG2;
    const PRECISION_LOG2: i8 = C::PRECISION_LOG2;
    const RATE_LIMIT_PER_S: u16 = C::RATE_LIMIT_PER_S;
    const KOD_ENABLE: bool = C::KOD_ENABLE;
    const RATE_SECRET: u64 = C::RATE_SECRET;
    const ENTROPY_SEED: u64 = C::ENTROPY_SEED;
}

/// The real design (roadmap addresses, see the module header).
#[derive(Default)]
pub struct Board;
impl ConfigSet for Board {
    const LOCAL_MAC: u64 = 0x02_4E_54_50_00_01;
    const LOCAL_IP4: u32 = 0xC000_020A; // 192.0.2.10
    const GATEWAY_IP4: u32 = 0xC000_02FE; // 192.0.2.254
    const NETMASK4: u32 = 0xFFFF_FF00; // /24
    const GATEWAY_IP6: u128 = 0xFE80_0000_0000_0000_0000_0000_0000_0001; // fe80::1
                                                                         // 2001:db8:0:1::50:1 (low 24 bits 0x500001 = those of the link-local address)
    const LOCAL_GUA: u128 = 0x2001_0DB8_0000_0001_0000_0000_0050_0001;
    const GUA_ENABLED: bool = true;
    const UPSTREAM: [(bool, u128, bool); 4] = [
        (false, 0xC000_0201, true),                              // 192.0.2.1
        (true, 0x2001_0DB8_0000_0000_0000_0000_0000_0001, true), // 2001:db8::1
        (false, 0, false),
        (false, 0, false),
    ];
    const POLL_LOG2: u8 = 6;
    const PRECISION_LOG2: i8 = -24;
    const RATE_LIMIT_PER_S: u16 = 8;
    const KOD_ENABLE: bool = true;
    // Development value: replace it with a random one for each deployment.
    const RATE_SECRET: u64 = 0x376C_73AA_4CFD_2DDD;
    // Public development value: set your own per deployment.
    const ENTROPY_SEED: u64 = 0x6E74_705F_7365_6564;
}

/// Bring-up image on the 192.168.0.0/24 LAN, using ACOnet via 192.168.0.1.
#[derive(Default)]
pub struct BoardAconet;
impl ConfigSet for BoardAconet {
    const LOCAL_MAC: u64 = Board::LOCAL_MAC;
    const LOCAL_IP4: u32 = u32::from_be_bytes([192, 168, 0, 250]);
    const GATEWAY_IP4: u32 = u32::from_be_bytes([192, 168, 0, 1]);
    const NETMASK4: u32 = Board::NETMASK4;
    const GATEWAY_IP6: u128 = Board::GATEWAY_IP6;
    const LOCAL_GUA: u128 = Board::LOCAL_GUA;
    const GUA_ENABLED: bool = Board::GUA_ENABLED;
    const UPSTREAM: [(bool, u128, bool); 4] = [
        (false, u32::from_be_bytes([193, 171, 23, 163]) as u128, true),
        (false, 0, false),
        (false, 0, false),
        (false, 0, false),
    ];
    const POLL_LOG2: u8 = Board::POLL_LOG2;
    const PRECISION_LOG2: i8 = Board::PRECISION_LOG2;
    const RATE_LIMIT_PER_S: u16 = Board::RATE_LIMIT_PER_S;
    const KOD_ENABLE: bool = Board::KOD_ENABLE;
    const RATE_SECRET: u64 = Board::RATE_SECRET;
    const ENTROPY_SEED: u64 = Board::ENTROPY_SEED;
}

/// Generation date of a French-profile image. A type parameter keeps the
/// simulator independent of the host clock and environment.
pub trait ImageDate {
    fn ntp_seconds() -> u32;
}

#[derive(Default)]
pub struct BenchDate;
impl ImageDate for BenchDate {
    fn ntp_seconds() -> u32 {
        3_944_678_400 // 2025-01-01 00:00:00 UTC, before the D1 traces
    }
}

/// Reproducible profile for Rust benches. The board generator supplies its
/// own image date when elaborating `--fr-upstream`.
pub type BoardFrance = BoardFranceOf<BenchDate>;

/// French stratum-1 sources for this individual LAN prototype. DNS and
/// NTP replies checked on 2026-12-15. Revalidate before rebuilding for a
/// different site. No DNS resolution is performed by the FPGA.
#[derive(Default)]
pub struct BoardFranceOf<D: ImageDate>(PhantomData<D>);
impl<D: ImageDate> ConfigSet for BoardFranceOf<D> {
    fn acquisition_floor() -> Option<u32> {
        Some(D::ntp_seconds())
    }

    const DAD_TRANSMITS: u8 = 1;
    const RANDOMIZE_UPSTREAM_PORT: bool = true;
    const LOCAL_MAC: u64 = BoardAconet::LOCAL_MAC;
    const LOCAL_IP4: u32 = BoardAconet::LOCAL_IP4;
    const GATEWAY_IP4: u32 = BoardAconet::GATEWAY_IP4;
    const NETMASK4: u32 = BoardAconet::NETMASK4;
    const GATEWAY_IP6: u128 = BoardAconet::GATEWAY_IP6;
    const LOCAL_GUA: u128 = BoardAconet::LOCAL_GUA;
    const GUA_ENABLED: bool = BoardAconet::GUA_ENABLED;
    const UPSTREAM: [(bool, u128, bool); 4] = [
        (false, u32::from_be_bytes([82, 65, 124, 136]) as u128, true), // ntp-0-hq.rdem-systems.com
        (false, u32::from_be_bytes([176, 137, 36, 37]) as u128, true), // ntp.maison.bitschine.fr
        (false, u32::from_be_bytes([109, 190, 177, 203]) as u128, true), // time1.fwwhub.fr
        (false, u32::from_be_bytes([82, 64, 171, 216]) as u128, true), // time.kuro-home.net
    ];
    const POLL_LOG2: u8 = BoardAconet::POLL_LOG2;
    const PRECISION_LOG2: i8 = BoardAconet::PRECISION_LOG2;
    const RATE_LIMIT_PER_S: u16 = BoardAconet::RATE_LIMIT_PER_S;
    const KOD_ENABLE: bool = BoardAconet::KOD_ENABLE;
    const RATE_SECRET: u64 = BoardAconet::RATE_SECRET;
    const ENTROPY_SEED: u64 = BoardAconet::ENTROPY_SEED;
}

/// Isolated clock source for the AES-CMAC bench on the existing board LAN.
#[derive(Default)]
pub struct BoardChrony;

const fn read_hex(input: Option<&str>, width: usize, fallback: u128) -> u128 {
    let Some(input) = input else { return fallback };
    let bytes = input.as_bytes();
    assert!(bytes.len() == width, "invalid CMAC build variable length");
    let mut value = 0;
    let mut i = 0;
    while i < bytes.len() {
        let b = bytes[i];
        let digit = match b {
            b'0'..=b'9' => b - b'0',
            b'a'..=b'f' => b - b'a' + 10,
            b'A'..=b'F' => b - b'A' + 10,
            _ => panic!("invalid hexadecimal CMAC build variable"),
        };
        value = (value << 4) | digit as u128;
        i += 1;
    }
    value
}

const fn upstream_auth(id: Option<&str>, key: Option<&str>, fallback_id: u32, fallback_key: u128) -> (u32, u128) {
    let id = read_hex(id, 8, fallback_id as u128) as u32;
    let key = read_hex(key, 32, if id == 0 { 0 } else { fallback_key });
    (id, key)
}

const fn extra_upstream(address: Option<&str>) -> (bool, u128, bool) {
    let Some(address) = address else { return (false, 0, false) };
    let width = address.len();
    assert!(width == 8 || width == 32, "upstream address must have 8 or 32 hexadecimal digits");
    let value = read_hex(Some(address), width, 0);
    assert!(value != 0, "upstream address must be non-zero");
    (width == 32, value, true)
}

impl ConfigSet for BoardChrony {
    const UPSTREAM_XLEAVE: bool = option_env!("GLAUCIDE_UPSTREAM_XLEAVE").is_some();
    const CMAC_KEY_ID: u32 = read_hex(option_env!("GLAUCIDE_CMAC_ID"), 8, 30) as u32;
    const CMAC_KEY: u128 = read_hex(option_env!("GLAUCIDE_CMAC_KEY"), 32, 0);
    const UPSTREAM_CMAC: [(u32, u128); 4] = [
        upstream_auth(option_env!("GLAUCIDE_CMAC_ID_0"), option_env!("GLAUCIDE_CMAC_KEY_0"), Self::CMAC_KEY_ID, Self::CMAC_KEY),
        upstream_auth(option_env!("GLAUCIDE_CMAC_ID_1"), option_env!("GLAUCIDE_CMAC_KEY_1"), Self::CMAC_KEY_ID, Self::CMAC_KEY),
        upstream_auth(option_env!("GLAUCIDE_CMAC_ID_2"), option_env!("GLAUCIDE_CMAC_KEY_2"), 0, 0),
        upstream_auth(option_env!("GLAUCIDE_CMAC_ID_3"), option_env!("GLAUCIDE_CMAC_KEY_3"), 0, 0),
    ];
    const LOCAL_MAC: u64 = BoardAconet::LOCAL_MAC;
    const LOCAL_IP4: u32 = BoardAconet::LOCAL_IP4;
    const GATEWAY_IP4: u32 = BoardAconet::GATEWAY_IP4;
    const NETMASK4: u32 = BoardAconet::NETMASK4;
    const GATEWAY_IP6: u128 = BoardAconet::GATEWAY_IP6;
    const LOCAL_GUA: u128 = BoardAconet::LOCAL_GUA;
    const GUA_ENABLED: bool = BoardAconet::GUA_ENABLED;
    const UPSTREAM: [(bool, u128, bool); 4] = [
        (false, read_hex(option_env!("GLAUCIDE_CMAC_PEER4"), 8, 0xc0a80020), true),
        (true, read_hex(option_env!("GLAUCIDE_CMAC_PEER6"), 32, 0),
            option_env!("GLAUCIDE_CMAC_PEER6").is_some()),
        extra_upstream(option_env!("GLAUCIDE_UPSTREAM_ADDR2")),
        extra_upstream(option_env!("GLAUCIDE_UPSTREAM_ADDR3")),
    ];
    const POLL_LOG2: u8 = 4;
    const PRECISION_LOG2: i8 = BoardAconet::PRECISION_LOG2;
    const RATE_LIMIT_PER_S: u16 = BoardAconet::RATE_LIMIT_PER_S;
    const KOD_ENABLE: bool = BoardAconet::KOD_ENABLE;
    const RATE_SECRET: u64 = BoardAconet::RATE_SECRET;
    const ENTROPY_SEED: u64 = BoardAconet::ENTROPY_SEED;
}

/// The Python model (`tools/golden/vectors.py`): the addresses of the
/// golden vectors. The server is 02:00:00:00:00:01, 192.0.2.1, the upstream
/// is 192.0.2.99 / 2001:db8::99 (the golden Reference ID).
#[derive(Default)]
pub struct Test;
impl ConfigSet for Test {
    const LOCAL_MAC: u64 = 0x02_00_00_00_00_01;
    const LOCAL_IP4: u32 = 0xC000_0201; // 192.0.2.1
    const GATEWAY_IP4: u32 = 0xC000_02FE; // 192.0.2.254
    const NETMASK4: u32 = 0xFFFF_FF00; // /24
                                       // fe80::1: on a real network this is the router's link-local address.
    const GATEWAY_IP6: u128 = 0xFE80_0000_0000_0000_0000_0000_0000_0001; // fe80::1
                                                                         // 2001:db8::1, the golden model's SRV_GUA (low 24 bits 0x000001)
    const LOCAL_GUA: u128 = 0x2001_0DB8_0000_0000_0000_0000_0000_0001;
    const GUA_ENABLED: bool = true;
    const UPSTREAM: [(bool, u128, bool); 4] = [
        (false, 0xC000_0263, true),                              // 192.0.2.99
        (true, 0x2001_0DB8_0000_0000_0000_0000_0000_0099, true), // 2001:db8::99
        (false, 0, false),
        (false, 0, false),
    ];
    const POLL_LOG2: u8 = 6;
    const PRECISION_LOG2: i8 = -24;
    const RATE_LIMIT_PER_S: u16 = 8;
    const KOD_ENABLE: bool = false;
    // Test value, different from [`Board`]'s.
    const RATE_SECRET: u64 = 0x770C_9A0D_583E_3A62;
    const ENTROPY_SEED: u64 = 0x0123_4567_89AB_CDEF;
}

/// A MAC address (48 bits, byte 0 in the top byte) is unicast when the
/// group bit (bit 0 of byte 0, bit 40 of the value) is clear.
pub const fn mac_is_unicast(mac: u64) -> bool {
    mac >> 48 == 0 && (mac >> 40) & 1 == 0
}

/// The modified EUI-64 interface identifier of a MAC (RFC 4291 A): the
/// universal/local bit (bit 1 of byte 0, bit 41 of the value) is flipped,
/// and `ff:fe` is inserted between the third and fourth bytes.
pub const fn eui64_iid(mac: u64) -> u64 {
    let m = mac ^ (1 << 41);
    ((m >> 24) << 40) | (0xFFFE << 24) | (m & 0xFF_FFFF)
}

/// The link-local address `fe80::/64` plus the modified EUI-64 of `mac`.
pub const fn eui64_link_local(mac: u64) -> u128 {
    (0xFE80u128 << 112) | eui64_iid(mac) as u128
}

/// The global address `prefix::/64` plus the modified EUI-64 of `mac`.
pub const fn eui64_global(prefix: u64, mac: u64) -> u128 {
    ((prefix as u128) << 64) | eui64_iid(mac) as u128
}

/// The low 24 bits of an IPv6 address: the solicited-node group is
/// `ff02::1:ff00:0/104` plus these bits.
pub const fn solicited_node_low24(addr: u128) -> u32 {
    (addr & 0xFF_FFFF) as u32
}

/// An IPv6 default gateway is a usable unicast address: not multicast
/// (`ff00::/8`) and not the unspecified address `::`.
pub const fn ip6_is_valid_gateway(addr: u128) -> bool {
    addr != 0 && addr >> 120 != 0xFF
}

/// The compile-time checks of a configuration set (see the module header).
pub struct Checks<C: ConfigSet>(PhantomData<C>);
impl<C: ConfigSet> Checks<C> {
    pub const OK: () = {
        assert!(
            ip6_is_valid_gateway(C::GATEWAY_IP6),
            "GATEWAY_IP6 must not be multicast (ff00::/8) nor unspecified (::)"
        );
        assert!(
            mac_is_unicast(C::LOCAL_MAC),
            "LOCAL_MAC must be a 48-bit unicast address"
        );
        assert!(
            solicited_node_low24(C::LOCAL_GUA)
                == solicited_node_low24(eui64_link_local(C::LOCAL_MAC)),
            "LOCAL_GUA and the link-local address must share their low 24 bits (one sn_low)"
        );
        assert!(
            crate::ntp_server::rl_secret_ok(C::RATE_SECRET),
            "RATE_SECRET spreads consecutive addresses badly (rate-limiter hash): pick another value with tools/gen_rate_secret.py"
        );
        let mut peer = 0;
        while peer < 4 {
            let (ipv6, _, enabled) = C::UPSTREAM[peer];
            assert!(
                C::DAD_TRANSMITS == 0 || !ipv6 || !enabled,
                "local DAD currently requires IPv4-only upstream associations"
            );
            peer += 1;
        }
        assert!(
            C::POLL_LOG2 >= 4 && C::POLL_LOG2 <= 10,
            "POLL_LOG2 must be in 4..=10"
        );
    };
}

// Check the fixed configurations at compile time.
const _: () = Checks::<BoardFrance>::OK;
const _: () = Checks::<Board>::OK;
// The board set only (test sets may use low limits on purpose): chrony's `iburst` polls 4 times a
// second, so a limit under 4 drops part of the initial burst (docs/chrony-interop.md, C3).
const _: () = assert!(
    Board::RATE_LIMIT_PER_S == 0 || Board::RATE_LIMIT_PER_S >= 4,
    "Board::RATE_LIMIT_PER_S must be 0 (unlimited) or at least 4"
);
const _: () = Checks::<Test>::OK;

pub use crate::config_clocked::Config;
