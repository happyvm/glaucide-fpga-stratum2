#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use crate::cosim::Running;
use ntp_fpga::ntp_server::{rl_index, rl_mult, NtpReplyMeta};
use ntp_fpga::ntp_server32::NtpServer32Of;
use ntp_fpga::config::Board;
use ntp_fpga::stream::Meta;
use ntp_fpga::stream32::FrameWord32;
use std::collections::VecDeque;
use txhdl::comp::{chan, signal, tie, DefaultClock, Unit};
use txhdl::types::{Bit, U};
const SECRET: u64 = 0x539d_21f4_87ab_361d;
const NOW: u64 = 0x12345678_90000000;
const LAT: u64 = 1000;

#[test]
fn rfc5905_s7_3_native_server_publishes_qualified_leap_bits() {
    for warning in [1u8, 2u8] {
        let status = ReplyStatus { stratum: 2 | (warning << 6), ..ReplyStatus::default() };
        let requests = vec![req(0), req(1)];
        assert_eq!(exercise_status_profile::<true>(requests, 0, true, SECRET, true, status).len(), 2);
    }
}

#[test]
fn rfc7822_s3_plain_server_charges_only_valid_tails_to_the_normal_quota() {
    for family in 0..2 {
        let inputs: Vec<_> = ntp_extension_tails::cases()
            .into_iter()
            .enumerate()
            .flat_map(|(i, (_, tail))| {
                // req() cycles source addresses every eight indices.
                let mut packet = req(8 * i + family);
                packet.port = 40000 + i as u16;
                packet.bytes.extend(tail);
                let mut corrupt = packet.clone();
                corrupt.err = true;
                [corrupt, packet]
            })
            .collect();
        let limit = 2;
        // The helper verifies the KoD reference ID, request Origin and port.
        assert_eq!(
            exercise(inputs.clone(), limit, true, SECRET).len(),
            inputs.iter().filter(|r| !r.err && ntp_extension_tails::valid(&r.bytes[48..])).count()
        );
        assert_eq!(
            exercise_policy(inputs, limit, true, SECRET, false).len(),
            usize::from(limit)
        );
    }
}

#[path = "support/ntp_extension_tails.rs"]
mod ntp_extension_tails;

#[test]
fn rfc4330_s5_minimal_unicast_queries_work_with_versions_three_and_four() {
    let status = ReplyStatus {
        synced: true,
        stratum: 2,
        ..ReplyStatus::default()
    };
    for version in 1..=4 {
        let mut requests = Vec::new();
        for timestamp in [0u64, 0x1234_5678_89ab_cdef] {
            for port in [123, 54421] {
                for _ in 0..2 {
                    let mut request = req(requests.len());
                    request.port = port;
                    request.bytes.fill(0);
                    request.bytes[0] = (version << 3) | 3;
                    request.bytes[40..48].copy_from_slice(&timestamp.to_be_bytes());
                    requests.push(request);
                }
            }
        }
        let count = if version >= 3 { requests.len() } else { 0 };
        assert_eq!(
            exercise_with_status(requests, 0, true, SECRET, true, status).len(),
            count,
            "SNTP unicast version {version}"
        );
    }
}

#[test]
fn rfc9748_s4_3_private_extension_types_are_opaque_to_plain_time_service() {
    for family in 0..2 {
        for page in 0xf0..=0xffu16 {
            let requests: Vec<_> = (0..=0xffu16)
                .map(|code| {
                    let field_type = (page << 8) | code;
                    let mut request = req(2 * usize::from(field_type) + family);
                    request.bytes.extend_from_slice(&field_type.to_be_bytes());
                    request.bytes.extend_from_slice(&28u16.to_be_bytes());
                    request.bytes.extend_from_slice(&[0; 24]);
                    request
                })
                .collect();
            assert_eq!(exercise(requests, 0, true, SECRET).len(), 256);
        }
    }
}

#[test]
fn rfc7822_s3_mtu_requests_with_invalid_inner_fields_do_not_spend_quota() {
    for family in 0..2 {
        let ntp_len = if family == 0 { 1472 } else { 1452 };
        let lengths = [16, ntp_len - 48 - 16 - 28, 28];
        let mut tail = Vec::new();
        for length in lengths {
            tail.extend_from_slice(&0xf900u16.to_be_bytes());
            tail.extend_from_slice(&(length as u16).to_be_bytes());
            tail.resize(tail.len() + length - 4, 0xa5);
        }
        let mut requests = Vec::new();
        for (start, length) in [
            (16, 0u16),
            (16, 65_532),
            (16 + lengths[1], 24),
            (16 + lengths[1], 32),
        ] {
            let mut packet = req(8 * requests.len() + family);
            packet.bytes.extend_from_slice(&tail);
            let length_start = 48 + start + 2;
            packet.bytes[length_start..length_start + 2].copy_from_slice(&length.to_be_bytes());
            assert_eq!(packet.bytes.len(), ntp_len);
            requests.push(packet);
        }
        // Keep the address and second fixed. Distinct origins let the harness
        // detect a reply to the wrong datagram as well as a lost quota entry.
        for _ in 0..2 {
            let mut packet = req(8 * requests.len() + family);
            packet.bytes.extend_from_slice(&tail);
            requests.push(packet);
        }
        assert_eq!(exercise(requests, 1, true, SECRET).len(), 2);
    }
}

#[test]
fn rfc7822_s3_plain_server_rejects_malformed_and_ambiguous_tails() {
    for family in 0..2 {
        let inputs = ntp_extension_tails::cases()
            .into_iter()
            .enumerate()
            .flat_map(|(i, (_, tail))| {
                let mut valid = req(2 * i + family);
                valid.bytes.extend(tail);
                let mut bad = valid.clone();
                bad.err = true;
                [bad, valid]
            })
            .collect::<Vec<_>>();
        let expected = inputs.iter().filter(|r| !r.err && ntp_extension_tails::valid(&r.bytes[48..])).count();
        // The helper checks the full reply and the exact 48-byte size.
        assert_eq!(exercise(inputs, 0, true, SECRET).len(), expected);
    }
}
#[derive(Clone)]
struct Request {
    v6: bool,
    src: u128,
    bytes: Vec<u8>,
    err: bool,
    port: u16,
    ts: u64,
    now: u64,
}
fn req(id: usize) -> Request {
    let mut bytes = vec![0u8; 48];
    bytes[0] = 0x23;
    bytes[2] = 6;
    bytes[40..48].copy_from_slice(&(0x0192837465000000u64 + id as u64).to_be_bytes());
    Request {
        v6: id % 2 != 0,
        src: if id % 2 == 0 {
            0xc0000202 + (id % 8) as u128
        } else {
            0x20010db8000100020000000000000000 + (id % 8) as u128
        },
        bytes,
        err: false,
        port: 123,
        ts: NOW - 100 - id as u64,
        now: NOW,
    }
}
#[derive(Clone, Copy)]
struct ReplyStatus {
    synced: bool,
    stratum: u8,
    ref_ids: [u32; 2],
    ref_time: u64,
    root_delay: u32,
    root_disp: u32,
    precision: u8,
}

impl Default for ReplyStatus {
    fn default() -> Self {
        Self {
            synced: true,
            stratum: 2,
            ref_ids: [0x4750_5300, 0x1122_3344],
            ref_time: 0x1020_3040_5060_7080,
            root_delay: 0x0102_0304,
            root_disp: 0x0506_0708,
            precision: 0xe8,
        }
    }
}

fn expected(r: &Request, kod: bool, status: ReplyStatus) -> Vec<u8> {
    let mut b = vec![0u8; 48];
    let vn = (r.bytes[0] >> 3) & 7;
    let advertised = status.synced && (1..=15).contains(&status.stratum);
    b[0] = (if advertised && !kod { 0 } else { 0xc0 }) | (vn << 3) | 4;
    b[1] = if kod {
        0
    } else if advertised {
        status.stratum
    } else {
        16
    };
    b[2] = r.bytes[2];
    b[3] = status.precision;
    b[4..8].copy_from_slice(&status.root_delay.to_be_bytes());
    b[8..12].copy_from_slice(&status.root_disp.to_be_bytes());
    b[12..16].copy_from_slice(
        &(if kod {
            0x52415445u32
        } else {
            status.ref_ids[usize::from(r.v6)]
        })
        .to_be_bytes(),
    );
    b[16..24].copy_from_slice(&(if kod { 0 } else { status.ref_time }).to_be_bytes());
    b[24..32].copy_from_slice(&r.bytes[40..48]);
    if kod {
        b[32..40].copy_from_slice(&r.bytes[40..48]);
        b[40..48].copy_from_slice(&r.bytes[40..48]);
    } else {
        let t2 = r.ts.max(1);
        b[32..40].copy_from_slice(&t2.to_be_bytes());
        let predicted = r.now.wrapping_add(LAT).max(1);
        let t3 = if (predicted.wrapping_sub(t2) as i64) < 0 { t2 } else { predicted };
        b[40..48].copy_from_slice(&t3.to_be_bytes());
    }
    b
}
fn exercise(requests: Vec<Request>, limit: u16, stalls: bool, secret: u64) -> Vec<usize> {
    exercise_policy(requests, limit, stalls, secret, true)
}

fn exercise_policy(
    requests: Vec<Request>,
    limit: u16,
    stalls: bool,
    secret: u64,
    kod_enabled: bool,
) -> Vec<usize> {
    exercise_with_status(
        requests,
        limit,
        stalls,
        secret,
        kod_enabled,
        ReplyStatus::default(),
    )
}

fn exercise_with_status(
    requests: Vec<Request>,
    limit: u16,
    stalls: bool,
    secret: u64,
    kod_enabled: bool,
    status: ReplyStatus,
) -> Vec<usize> {
    exercise_status_profile::<false>(requests, limit, stalls, secret, kod_enabled, status)
}

fn exercise_status_profile<const XL: bool>(
    requests: Vec<Request>,
    limit: u16,
    stalls: bool,
    secret: u64,
    kod_enabled: bool,
    status: ReplyStatus,
) -> Vec<usize> {
    let (m4t, m4) = chan::<Meta, DefaultClock>();
    let (p4t, p4) = chan::<FrameWord32, DefaultClock>();
    let (m6t, m6) = chan::<Meta, DefaultClock>();
    let (p6t, p6) = chan::<FrameWord32, DefaultClock>();
    let (mt, mr) = chan::<NtpReplyMeta, DefaultClock>();
    let (pt, pr) = chan::<FrameWord32, DefaultClock>();
    let (time, time_in) = signal::<U<96>, DefaultClock>();
    let mut dut = NtpServer32Of::<Board, XL>::default();
    let mut want = Vec::new();
    let mut buckets = [(0u32, 0u16); 4096];
    for r in &requests {
        let b0 = r.bytes[0];
        let valid = r.bytes.len() >= 48
            && ntp_extension_tails::valid(&r.bytes[48..])
            && !r.err
            && (b0 & 7) == 3
            && [3, 4].contains(&((b0 >> 3) & 7))
            && ![0, 7, 13, 17, 19, 37].contains(&r.port);
        if valid {
            let key = if r.v6 {
                (r.src >> 64) as u64
            } else {
                r.src as u64
            };
            let (second, count) = &mut buckets[rl_index(key, secret)];
            let now_second = (r.now >> 32) as u32;
            if *second != now_second {
                (*second, *count) = (now_second, 0);
            }
            let kod = limit != 0 && *count >= limit;
            if !kod && limit != 0 {
                *count += 1;
            }
            if !kod || kod_enabled {
                let mut wire_status = status;
                if XL {
                    wire_status.stratum &= 0x3f;
                }
                let mut reply = expected(r, kod, wire_status);
                if XL && !kod && wire_status.synced && (1..=15).contains(&wire_status.stratum) {
                    reply[0] |= status.stratum & 0xc0;
                }
                want.push((r.clone(), reply));
            }
        }
    }
    let state = dut.st.clone();
    let mut sim = Running::new(crate::cosim::replay_run!(dut,
        (
            m4,
            p4,
            m6,
            p6,
            time_in,
            tie(Bit::from_bool(status.synced)),
            tie(U::<8>::from(status.stratum)),
            tie(U::<32>::from(status.ref_ids[0])),
            tie(U::<32>::from(status.ref_ids[1])),
            tie(U::<64>::from(status.ref_time)),
            tie(U::<32>::from(status.root_delay)),
            tie(U::<32>::from(status.root_disp)),
            tie(U::<8>::from(status.precision)),
            tie(U::<64>::from(LAT)),
            tie(U::<16>::from(limit)),
            tie(Bit::from_bool(kod_enabled)),
            tie(U::<64>::from(rl_mult(secret))),
            tie(U::<16>::from(0u8)),
            tie(U::<128>::from(0u8)), tie(U::<12>::from(0u8)),
        ),
        (mt, pt, txhdl::comp::signal::<Bit, DefaultClock>().0),
    ));
    let (mut at, mut offset, mut meta_sent) = (0, 0, false);
    let mut metas = VecDeque::new();
    let mut actual = Vec::new();
    let mut open = Vec::new();
    let mut ends = Vec::new();
    let mut drained = 0;
    for t in 0..200_000 {
        if at < requests.len() {
            let r = &requests[at];
            let mtx = if r.v6 { &m6t } else { &m4t };
            let ptx = if r.v6 { &p6t } else { &p4t };
            if !meta_sent && state.get().raw() == 0 && mtx.ready().to_bool() {
                time.set(U::from((r.now as u128) << 32));
                mtx.send(Meta {
                    family: Bit::from_bool(r.v6),
                    src: U::from(r.src),
                    dst: U::from(if r.v6 {
                        0x20010db8000100020000000000000001u128
                    } else {
                        0xc0000201
                    }),
                    sport: U::from(r.port),
                    dport: U::from(123u16),
                    len: U::from(r.bytes.len() as u16),
                    eth_src: U::from(0x020000000002u64),
                    rx_ts: U::from(r.ts),
                    rx_epoch: U::from(0u8),
                });
                meta_sent = true;
            }
            if meta_sent && ptx.ready().to_bool() && (!stalls || t % 7 != 2) {
                let n = (r.bytes.len() - offset).min(4);
                let mut data = 0;
                for j in 0..n {
                    data |= (r.bytes[offset + j] as u32) << (24 - 8 * j);
                }
                let last = offset + n == r.bytes.len();
                ptx.send(FrameWord32 {
                    data: U::from(data),
                    keep: U::from((0xf0u8 >> n) & 15),
                    last: Bit::from_bool(last),
                    err: Bit::from_bool(last && r.err),
                });
                offset += n;
                if last {
                    at += 1;
                    offset = 0;
                    meta_sent = false;
                }
            }
        }
        if !stalls || t % 11 > 3 {
            if let Some(m) = mr.recv() {
                metas.push_back(m);
            }
        }
        if !stalls || t % 13 > 4 {
            if let Some(w) = pr.recv() {
                assert_eq!(w.keep.raw(), 15);
                assert!(!w.err.to_bool());
                open.extend_from_slice(&(w.data.raw() as u32).to_be_bytes());
                if w.last.to_bool() {
                    actual.push(std::mem::take(&mut open));
                    ends.push(t);
                }
            }
        }
        sim.cycle();
        // A final denied packet may still be in the hash/BRAM pipeline.
        // Observe the outputs after its last input beat even in silent mode.
        if at == requests.len() {
            drained += 1;
            if drained == 256 {
                break;
            }
        }
    }
    assert_eq!(at, requests.len());
    assert_eq!(drained, 256);
    assert!(open.is_empty(), "partial reply left in the output");
    assert_eq!(actual.len(), want.len());
    assert_eq!(metas.len(), want.len());
    for (got, (r, b)) in actual.iter().zip(want.iter()) {
        assert_eq!(
            got,
            b,
            "IPv{} reply at NTP time {:#018x}",
            if r.v6 { 6 } else { 4 },
            r.now,
        );
        let m = metas.pop_front().unwrap();
        assert_eq!(m.family.to_bool(), r.v6);
        assert_eq!(m.dst_ip.raw(), r.src);
        assert_eq!(
            m.src_ip.raw(),
            if r.v6 {
                0x20010db8000100020000000000000001
            } else {
                0xc0000201
            }
        );
        assert_eq!(m.dst_mac.raw(), 0x020000000002);
        assert_eq!(m.sport.raw(), 123);
        assert_eq!(m.dport.raw(), r.port as u128);
        assert_eq!(m.len.raw(), 48);
    }
    ends
}

// RFC 9109 §4 clients can change UDP source ports on every request.
// exercise() checks the full response, including the port in its metadata.
#[test]
fn rfc9109_s4_server_handles_all_ports_below_the_dynamic_range() {
    const DENIED: [u16; 6] = [0, 7, 13, 17, 19, 37];
    for family in 0..2 {
        for batch in 0..96 {
            let first = batch * 512;
            let ports = first..first + 512;
            let expected = ports.clone().filter(|port| !DENIED.contains(port)).count();
            let requests = ports
                .map(|port| {
                    let mut r = req(2 * usize::from(port) + family);
                    r.port = port;
                    r
                })
                .collect();
            assert_eq!(exercise(requests, 0, true, SECRET).len(), expected);
        }
    }
}

#[test]
fn rfc9109_s4_denied_ports_preserve_quota_for_allowed_ports_of_the_same_peer() {
    for family in 0..2 {
        for blocked in [0, 7, 13, 17, 19, 37] {
            let requests: Vec<_> = [blocked, 49151, blocked, 49152, blocked, 65535]
                .into_iter()
                .enumerate()
                .map(|(i, port)| {
                    let mut r = req(8 * i + family);
                    r.port = port;
                    r
                })
                .collect();
            assert_eq!(exercise(requests.clone(), 2, true, SECRET).len(), 3);
            assert_eq!(exercise_policy(requests, 2, true, SECRET, false).len(), 2);
        }
    }
}

#[test]
fn rfc9109_s4_server_returns_to_every_dynamic_port_under_backpressure() {
    for family in 0..2 {
        // Odd stride permutes the 14 low bits without repeating a port.
        for batch in 0..32 {
            let requests = (0..512)
                .map(|i| {
                    let index = 512 * batch + i;
                    let mut r = req(2 * index + family);
                    r.port = 0xc000 | ((index * 7919) & 0x3fff) as u16;
                    r
                })
                .collect();
            assert_eq!(exercise(requests, 0, true, SECRET).len(), 512);
        }
    }
}

#[test]
fn rfc9109_s4_changing_ports_preserves_the_per_source_quota_and_rate_destination() {
    for family in 0..2 {
        let requests: Vec<_> = [65535, 49152, 123, 52119, 65535]
            .into_iter()
            .enumerate()
            .map(|(i, port)| {
                let mut r = req(8 * i + family);
                r.port = port;
                r
            })
            .collect();
        assert_eq!(exercise(requests.clone(), 2, true, SECRET).len(), 5);
        assert_eq!(exercise_policy(requests, 2, true, SECRET, false).len(), 2);
    }
}

#[test]
fn rfc5905_s7_3_only_client_modes_of_supported_versions_can_spend_quota() {
    // Enumerate the complete LI/VN/mode octet twice per address family.
    // Exactly eight distinct encodings are supported by this endpoint.
    // All eight must receive time on the first pass, even when invalid
    // packets from the same address are interspersed. Reverse on retry.
    for v6 in [false, true] {
        let mut packets = Vec::new();
        for first in (0..=u8::MAX).chain((0..=u8::MAX).rev()) {
            let mut r = req(usize::from(v6));
            r.bytes[0] = first;
            r.bytes[2] = !first;
            r.port = 49_152 + packets.len() as u16;
            let nonce = (u64::from(first) << 56) | packets.len() as u64;
            r.bytes[40..48].copy_from_slice(&nonce.to_be_bytes());
            packets.push(r);
        }
        // exercise_policy compares each 48-byte reply and its UDP metadata,
        // including version, LI, port, nonce, stratum and the RATE code.
        assert_eq!(
            exercise_policy(packets.clone(), 8, true, SECRET, false).len(),
            8
        );
        assert_eq!(exercise_policy(packets, 8, true, SECRET, true).len(), 16);
    }
}

#[test]
fn advertised_leap_and_stratum_follow_synchronisation_state() {
    for synced in [false, true] {
        for stratum in [0, 1, 2, 14, 15, 16, 17, u8::MAX] {
            let status = ReplyStatus {
                synced,
                stratum,
                ref_ids: [u32::MAX, 1],
                ref_time: 0xffff_ffff_0123_4567,
                root_delay: 0x8000_0001,
                root_disp: u32::MAX,
                precision: if synced { 0x80 } else { 0x7f },
            };
            let packets = (0..8)
                .map(|id| {
                    let mut r = req(id);
                    r.bytes[0] = if id % 4 < 2 { 0x1b } else { 0x23 };
                    r
                })
                .collect();
            assert_eq!(
                exercise_with_status(packets, 0, true, SECRET, true, status).len(),
                8
            );
        }
    }
}

#[test]
fn origin_and_poll_bytes_survive_normal_and_rate_replies() {
    let origins: [u64; 6] = [
        0,
        1,
        0x0000_0000_ffff_ffff,
        0x8000_0000_0000_0000,
        0xffff_ffff_0000_0000,
        0xffff_ffff_ffff_ffff,
    ];
    for limit in [0, 1] {
        let packets = (0..512)
            .map(|id| {
                // One source per family so limit 1 exercises RATE.
                let mut r = req(id % 2);
                r.bytes[0] = if id % 4 < 2 { 0x1b } else { 0x23 };
                r.bytes[2] = (id / 2) as u8;
                let client_tx = origins[(id / 2) % origins.len()];
                r.bytes[40..48].copy_from_slice(&client_tx.to_be_bytes());
                r.bytes[8..40].fill(0xa6); // Request roots and other stamps are not echoed.
                r
            })
            .collect();
        assert_eq!(exercise(packets, limit, true, SECRET).len(), 512);
    }
}

#[test]
fn silent_limiter_shares_ipv6_prefix_but_not_other_sources() {
    let mut packets = Vec::new();
    for id in 0..64 {
        let mut r = req(id);
        r.port = 40000 + id as u16;
        if r.v6 {
            // Changing the interface identifier must not buy another quota.
            r.src = (r.src & (u128::MAX << 64)) | id as u128;
        } else {
            r.src = if id < 32 { 0xc0000202 } else { 0xc0000203 };
        }
        packets.push(r);
    }
    // Two IPv4 sources and one IPv6 /64, each allowed two replies.
    let ends = exercise_policy(packets, 2, true, SECRET, false);
    assert_eq!(ends.len(), 6);
}

#[test]
fn invalid_requests_neither_spend_quota_nor_trigger_kod() {
    for v6 in [false, true] {
        let mut packets = Vec::new();
        for id in 0..24 {
            let mut r = req(id);
            r.v6 = v6;
            r.src = req(v6 as usize).src;
            match id % 12 {
                0..=5 => r.port = [0, 7, 13, 17, 19, 37][id % 12],
                6 => r.bytes.truncate(47),
                7 => r.err = true,
                8 => r.bytes[0] = 0x24,  // server mode
                9 => r.bytes[0] = 0x13,  // unsupported version
                10 => r.bytes[0] = 0x1b, // valid NTPv3
                _ => {}
            }
            packets.push(r);
        }
        // The byte comparison checks one normal reply followed by three RATEs.
        assert_eq!(exercise(packets, 1, true, SECRET).len(), 4);
    }
}

#[test]
fn limiter_reopens_at_the_first_fraction_of_a_new_second() {
    for boundary in [0x1234_5679_0000_0000u64, 0x1235_0000_0000_0000, 0] {
        for v6 in [false, true] {
            for kod_enabled in [false, true] {
                let packets = [
                    (boundary.wrapping_sub(1), false),
                    (boundary.wrapping_sub(1), false),
                    (boundary, true),
                    (boundary, false),
                    (boundary + 1, false),
                ]
                .into_iter()
                .enumerate()
                .map(|(id, (now, err))| {
                    let mut r = req(id * 8 + usize::from(v6));
                    r.now = now;
                    r.ts = now;
                    r.err = err;
                    r
                })
                .collect();
                let ends = exercise_policy(packets, 1, true, SECRET, kod_enabled);
                assert_eq!(ends.len(), if kod_enabled { 4 } else { 2 });
            }
        }
    }
}

#[test]
fn inactive_source_recovers_quota_when_the_same_low_seconds_recur() {
    for v6 in [false, true] {
        let first = req(usize::from(v6));
        let mut later = req(8 + usize::from(v6));
        later.now = first.now + (65_536u64 << 32);
        later.ts = later.now;
        assert_eq!(exercise(vec![first, later], 1, true, SECRET).len(), 2);
    }
}

#[test]
fn extended_payload_keeps_original_nonce_and_checks_final_error() {
    let mut packets = Vec::new();
    for extra in [1, 2, 3, 4, 16, 28, 255, 1400] {
        for err in [false, true] {
            for _ in 0..2 {
                let mut r = req(packets.len());
                r.bytes.resize(48 + extra, 0xa5);
                if matches!(extra, 28 | 1400) {
                    r.bytes[48..50].copy_from_slice(&[0xf9, 0]);
                    r.bytes[50..52].copy_from_slice(&(extra as u16).to_be_bytes());
                }
                r.err = err;
                packets.push(r);
            }
        }
    }
    // Both families, all four final keep masks. Even a late error after
    // the 48-byte header suppresses the entire reply, including metadata.
    assert_eq!(exercise(packets, 0, true, SECRET).len(), 4);
}

#[test]
fn transmit_timestamp_clamps_at_receive_time_under_stalls() {
    let mut packets = Vec::new();
    for ts in [NOW + LAT - 1, NOW + LAT, NOW + LAT + 1, NOW + (1 << 32)] {
        for _ in 0..2 {
            let mut r = req(packets.len());
            r.ts = ts;
            packets.push(r);
        }
    }
    assert_eq!(exercise(packets, 0, true, SECRET).len(), 8);
}

#[test]
fn receive_and_transmit_straddle_the_ntp_era_boundary() {
    let mut packets = Vec::new();
    // Prediction just before, exactly at, and just after the wrap. Also
    // exercise a prediction one tick behind T2 across the same boundary.
    for (t2, predicted) in [(u64::MAX - 10, u64::MAX), (u64::MAX, 0), (u64::MAX, 1), (0, u64::MAX)] {
        for vn in [3, 4] {
            for origin in [0u64, 1, u64::MAX] {
                for port in [123, u16::MAX] {
                    for _ in 0..2 {
                        let mut r = req(packets.len());
                        r.ts = t2;
                        r.now = predicted.wrapping_sub(LAT);
                        r.port = port;
                        r.bytes[0] = (vn << 3) | 3;
                        r.bytes[40..48].copy_from_slice(&origin.to_be_bytes());
                        packets.push(r);
                    }
                }
            }
        }
    }
    let count = packets.len();
    assert_eq!(exercise(packets, 0, true, SECRET).len(), count);
}

#[test]
fn policy_hash_wait_bram_read_and_kod_with_both_families() {
    for secret in [SECRET, 0, 1, u64::MAX] {
        let mut r: Vec<_> = (0..1024).map(req).collect();
        let mut random = 0xfedcba9876543210u64;
        for (id, packet) in r.iter_mut().enumerate() {
            random ^= random << 13;
            random ^= random >> 7;
            random ^= random << 17;
            packet.src = if packet.v6 {
                ((random as u128) << 64) | id as u128
            } else {
                (random as u32) as u128
            };
            if id % 11 == 0 {
                packet.bytes[0] = 0x24;
            }
            if id % 13 == 0 {
                packet.bytes.truncate(47);
            }
            if id % 17 == 0 {
                packet.err = true;
            }
            if id % 19 == 0 {
                packet.port = 7;
            }
        }
        exercise(r, 1, true, secret);
    }
}
#[test]
fn native_server_service_budget_with_early_packet_end() {
    let ends = exercise((0..256).map(req).collect(), 0, false, SECRET);
    let gaps: Vec<_> = ends.windows(2).map(|w| w[1] - w[0]).collect();
    let worst = *gaps.iter().max().unwrap();
    // 114 wire bytes including preamble/IFG =912ns,45.6cycles at50MHz.
    // The full-chain offered-load bench separately runs at100MHz SYS.
    assert!(
        worst <= 45,
        "server alone exceeds the50MHz gigabit request service budget: {worst}"
    );
    println!(
        "Native NTP server: {}..{} cycles/reply",
        gaps.iter().min().unwrap(),
        worst
    );
}

// Drive real NTP words but advance the clock between transactions so the
// age boundary and epoch checks do not require hours of simulation.
#[test]
fn xleave_collision_history_expiry_and_step() {
    check_xleave_history(false);
}

#[test]
fn cold_queries_cannot_poison_xleave_after_the_initial_clock_step() {
    check_xleave_history(true);
}

const IP: u128 = 0xc000_0202;
const SECOND: u64 = 1 << 32;

include!("support/ntp_rfc_xleave.rs");

// Source, local RX time, Origin, clock epoch and optional measured TX SFD.
// Return the actual T2, T3 and events. Feed the wire T2 back with the SFD,
// just like the TX path, even if the raw RX capture was at an era boundary.
type XlPoll<'a> = dyn FnMut(u128, u64, u64, bool, Option<u64>) -> (u64, u64, u128) + 'a;

fn with_xleave(latency: u64, test: impl FnOnce(&mut XlPoll<'_>, &txhdl::comp::Out<Bit>)) {
    with_xleave_completion_cookie(latency, false, |cookie| cookie, test);
}

fn with_xleave_completion_cookie(
    latency: u64,
    v6: bool,
    completion_cookie: impl FnMut(u64) -> u64,
    test: impl FnOnce(&mut XlPoll<'_>, &txhdl::comp::Out<Bit>),
) {
    with_xleave_control(latency, v6, completion_cookie, |poll, sync, _| test(poll, sync));
}

#[derive(Clone, Copy)]
enum XlAction {
    Reset {
        late_completion: Option<(u64, u64)>,
        wait_for_cache: bool,
    },
    ConfirmBeforeDecision(u64),
    ConfirmDuringStall(u64),
    QueueMeta,
    Stall,
    Clock(ClockEvent),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
enum ClockEvent {
    StaleT2,
    StepsBeforeMeta(u16),
    StepAtDecision,
    StepDuringMeta,
    StepAtWord(u8),
    GuardAtDecision,
    GuardAtWord(u8),
    TwoStepsWhileStalledAt40,
    UnlockAtDecision,
    UnlockAtWord(u8),
}

fn with_xleave_control(
    latency: u64,
    v6: bool,
    mut completion_cookie: impl FnMut(u64) -> u64,
    test: impl FnOnce(&mut XlPoll<'_>, &txhdl::comp::Out<Bit>, &std::cell::Cell<Option<XlAction>>),
) {
    use ntp_fpga::config::Board;
    use ntp_fpga::ntp_server32::{NtpServer32Of, XLEAVE_CACHE_SLOTS};
    use ntp_fpga::tx_words32::peer_slot;
    let (meta4, m4) = chan::<Meta, DefaultClock>();
    let (words4, p4) = chan::<FrameWord32, DefaultClock>();
    let (meta6, m6) = chan::<Meta, DefaultClock>();
    let (words6, p6) = chan::<FrameWord32, DefaultClock>();
    let (meta, words) = if v6 { (&meta6, &words6) } else { (&meta4, &words4) };
    let (mt, mr) = chan::<NtpReplyMeta, DefaultClock>();
    let (pt, pr) = chan::<FrameWord32, DefaultClock>();
    let (time, t) = signal::<U<96>, DefaultClock>();
    let (synced, sync_wire) = signal::<Bit, DefaultClock>();
    let (status, status_wire) = signal::<U<8>, DefaultClock>();
    status.set(U::from(2u8));
    let (stamp, s) = signal::<U<128>, DefaultClock>();
    let (tag, g) = signal::<U<12>, DefaultClock>();
    let mut dut = NtpServer32Of::<Board, true>::default();
    let events = dut.xl_events.clone();
    let hash_step = dut.hs.clone();
    let bucket_ready = dut.bucket_ready.clone();
    let hash_ready = dut.hash_ready;
    let state = dut.st;
    let offset = dut.k;
    let floor = dut.xl_floor;
    let mut sim = Running::new(crate::cosim::replay_run!(dut,
        (
            m4, p4, m6, p6, t, sync_wire, status_wire,
            tie(U::from(1u8)), tie(U::from(1u8)), tie(U::from(1u8)),
            tie(U::from(0u8)), tie(U::from(0u8)), tie(U::from(0xe8u8)),
            tie(U::from(latency)), tie(U::from(0u8)), tie(Bit::Zero),
            tie(U::from(rl_mult(SECRET))), tie(U::from(0u8)), s, g,
        ),
        (mt, pt, txhdl::comp::signal::<Bit, DefaultClock>().0),
    ));
    for _ in 0..XLEAVE_CACHE_SLOTS {
        sim.cycle();
    }
    const ORIGIN: u64 = 0x8765_4321_9876_5432;
    const CLIENT: u64 = 0x0123_4567_1011_1213;
    let slot = |ip| peer_slot(U::new(ip), Bit::from_bool(v6)).raw();
    let next_action = std::cell::Cell::<Option<XlAction>>::new(None);
    let mut high_epoch = 0u16;
    let mut poll_at = |src: u128, ts: u64, cookie: u64, epoch: bool, sfd: Option<u64>| {
        let mut drain_after_reply = false;
        let action = next_action.take();
        if let Some(XlAction::Reset { late_completion, wait_for_cache }) = action {
            high_epoch = 0;
            txhdl::comp::set_reset(true);
            sim.cycle();
            txhdl::comp::set_reset(false);
            if let Some((cookie, sfd)) = late_completion {
                stamp.set(U::new((u128::from(cookie) << 64) | u128::from(sfd)));
                tag.set(U::new(slot(src) | (1 << 11)));
                sim.cycle();
                tag.set(U::new(0));
            }
            if wait_for_cache {
                for _ in 0..XLEAVE_CACHE_SLOTS {
                    sim.cycle();
                }
            } else {
                drain_after_reply = true;
            }
        }
        let mut h = req(0).bytes;
        h[24..32].copy_from_slice(&cookie.to_be_bytes());
        h[32..40].copy_from_slice(&CLIENT.to_be_bytes());
        h[40..48].copy_from_slice(&ORIGIN.to_be_bytes());
        let clock = match action {
            Some(XlAction::Clock(event)) => Some(event),
            _ => None,
        };
        let single = clock == Some(ClockEvent::StaleT2);
        let rx_epoch = high_epoch | u16::from(epoch ^ single);
        // An even number of cancelling corrections leaves both parity and
        // time unchanged. The network samples only the final generation.
        let stale = single || matches!(clock, Some(ClockEvent::StepsBeforeMeta(_)));
        if let Some(ClockEvent::StepsBeforeMeta(count)) = clock {
            assert_eq!(count & 1, 0);
            high_epoch = high_epoch.wrapping_add(count) | (high_epoch & 0x8000);
        }
        let step_in_meta = clock == Some(ClockEvent::StepDuringMeta);
        let stall_t3 = clock == Some(ClockEvent::TwoStepsWhileStalledAt40);
        let abort = stall_t3 || matches!(clock, Some(ClockEvent::StepAtWord(k)) if k <= 40)
            || matches!(clock, Some(ClockEvent::GuardAtWord(_)));
        let mut held_t3 = 0;
        let prior_floor = floor.get();
        let mut changed = stale;
        // A step before metadata must remain detectable once the network
        // clock is stable again. Only the epoch attached to T2 is stale.
        let drive = |now: u64, generation: bool| {
            let tag = high_epoch | u16::from(generation);
            time.set(U::new(((now as u128) << 32) | u128::from(tag)));
        };
        drive(if single { ts + SECOND } else { ts }, epoch);
        if stale {
            for _ in 0..5 {
                sim.cycle();
            }
        }
        let mut sent = false;
        let mut pos = 0;
        let mut response = Vec::new();
        let mut flags = 0;
        let stall = step_in_meta || matches!(action, Some(XlAction::Stall | XlAction::ConfirmDuringStall(_)));
        let mut metas = 0;
        let mut injected = false;
        for cycle in 0..200 {
            if !sent && meta.ready().to_bool() {
                meta.send(Meta {
                    family: Bit::from_bool(v6),
                    src: U::new(src), sport: U::from(32123u16), dport: U::from(123u16),
                    rx_ts: U::from(ts), rx_epoch: U::from(rx_epoch),
                    len: U::from(48u16), ..Default::default()
                });
                sent = true;
            }
            if sent && pos < h.len() && words.ready().to_bool() {
                words.send(FrameWord32 {
                    data: U::from(u32::from_be_bytes(h[pos..pos + 4].try_into().unwrap())),
                    keep: U::from(15u8), last: Bit::from_bool(pos == 44), err: Bit::Zero,
                });
                pos += 4;
            }
            let blocked = stall && cycle < 64;
            if !blocked && !matches!(action, Some(XlAction::QueueMeta)) {
                metas += usize::from(mr.recv().is_some());
            }
            // Stop draining at k=36. The words at 32 and 36 then occupy
            // both output slots, holding the server at the T3 transfer.
            let hold = stall_t3 && state.get().raw() == 3 && offset.get().raw() >= 36 && cycle < 64;
            if hold && offset.get().raw() == 40 {
                held_t3 += 1;
            }
            if let Some(w) = pr.recv_if(Bit::from_bool(!hold)) {
                assert!(!blocked, "metadata channel did not backpressure the server");
                assert_eq!(w.keep.raw(), 15);
                assert_eq!(w.last.to_bool(), response.len() == 44);
                assert_eq!(w.err.to_bool(), abort && w.last.to_bool(), "{clock:?}");
                response.extend_from_slice(&(w.data.raw() as u32).to_be_bytes());
            }
            let pulse = events.get().raw();
            assert_eq!(flags & pulse, 0, "repeated xleave event during one request");
            flags |= pulse;
            // Write the completion one cycle before the last synchronous
            // BRAM read, or after the decision while META cannot advance.
            let before_read =
                pos == 48 && hash_step.get().raw() == 16 && !bucket_ready.get().to_bool();
            let inject = match action {
                Some(XlAction::ConfirmBeforeDecision(tx)) if before_read => Some(tx),
                Some(XlAction::ConfirmDuringStall(tx)) if pulse & 4 != 0 => Some(tx),
                _ => None,
            };
            if let Some(tx) = inject {
                assert!(!injected);
                injected = true;
                stamp.set(U::new((u128::from(cookie) << 64) | u128::from(tx)));
                tag.set(U::new(slot(src) | (1 << 11)));
            }
            // Drive the DUT's actual decision or output cycle. The registered
            // channel presents that word to the test one cycle later.
            let mut unlock = false;
            if let Some(event) = clock.filter(|_| !changed) {
                let fire = match event {
                    ClockEvent::StaleT2 | ClockEvent::StepsBeforeMeta(_) => false,
                    ClockEvent::StepAtDecision | ClockEvent::UnlockAtDecision | ClockEvent::GuardAtDecision => {
                        state.get().raw() == 4 && hash_ready.get().to_bool()
                    }
                    ClockEvent::StepDuringMeta => state.get().raw() == 2 && cycle == 48,
                    ClockEvent::TwoStepsWhileStalledAt40 => held_t3 == 1,
                    ClockEvent::StepAtWord(k) | ClockEvent::UnlockAtWord(k) | ClockEvent::GuardAtWord(k) => {
                        state.get().raw() == 3 && offset.get().raw() == u128::from(k)
                    }
                };
                if fire {
                    changed = true;
                    unlock = matches!(event, ClockEvent::UnlockAtDecision | ClockEvent::UnlockAtWord(_));
                    if matches!(event, ClockEvent::GuardAtDecision | ClockEvent::GuardAtWord(_)) {
                        status.set(U::from(0x22u8));
                    } else if unlock {
                        synced.set(Bit::Zero);
                    } else {
                        drive(ts + SECOND, !epoch);
                    }
                }
            }
            sim.cycle();
            status.set(U::from(2u8));
            if held_t3 == 1 {
                // Return to the original generation while T3 is still blocked.
                drive(ts, epoch);
            }
            if unlock {
                synced.set(Bit::One);
            }
            if inject.is_some() {
                tag.set(U::new(0));
            }
            if response.len() == 48 { break; }
        }
        assert_eq!(
            injected,
            matches!(action, Some(XlAction::ConfirmBeforeDecision(_) | XlAction::ConfirmDuringStall(_)))
        );
        if let Some(event) = clock {
            assert!(changed, "did not reach {event:?}");
            if stall_t3 {
                assert!(held_t3 >= 3, "T3 must stall across both steps and their recovery");
            }
            assert_eq!(pos, h.len());
            assert_eq!(floor.get(), prior_floor, "T2 saved during {event:?}");
            if stale || step_in_meta || matches!(event, ClockEvent::StepAtDecision | ClockEvent::GuardAtDecision) {
                // A stalled META test drains exactly the two prefilled entries.
                assert_eq!(metas, if step_in_meta { 2 } else { 0 });
                assert!(response.is_empty() && sfd.is_none());
                return (0, 0, flags);
            }
            assert_eq!(metas, 1);
        }
        assert_eq!(response.len(), 48);
        if clock == Some(ClockEvent::UnlockAtDecision) {
            assert_eq!((response[0] >> 6, response[1]), (3, 16));
        }
        if abort {
            assert!(sfd.is_none());
            return (0, 0, flags);
        }
        let org = u64::from_be_bytes(response[24..32].try_into().unwrap());
        let t2 = u64::from_be_bytes(response[32..40].try_into().unwrap());
        let t3 = u64::from_be_bytes(response[40..48].try_into().unwrap());
        assert_eq!(org, if flags & 8 != 0 { CLIENT } else { ORIGIN });
        stamp.set(U::new(
            (u128::from(completion_cookie(t2)) << 64) | u128::from(sfd.unwrap_or(0)),
        ));
        tag.set(U::new(slot(src) | ((sfd.is_some() as u128) << 11)));
        sim.cycle();
        tag.set(U::new(0));
        sim.cycle();
        if drain_after_reply {
            for _ in 0..XLEAVE_CACHE_SLOTS {
                sim.cycle();
            }
        }
        (t2, t3, flags)
    };
    synced.set(Bit::One);
    test(&mut poll_at, &synced, &next_action);
}

fn check_xleave_history(cold: bool) {
    with_xleave(LAT, |poll_at, synced| check_history(cold, poll_at, synced));
}

const CLOCK_PEERS: [(bool, u128); 2] = [
    (false, IP),
    (true, 0x2001_0db8_0000_0000_0000_0000_0000_0202),
];

#[test]
fn xleave_clock_unlock_at_decision_cannot_consume_the_confirmed_pair() {
    for (v6, peer) in CLOCK_PEERS {
        with_xleave_control(LAT, v6, |cookie| cookie, |poll, _, next| {
            let first_tx = SECOND + 53;
            poll(peer, SECOND, 0, false, Some(first_tx));
            next.set(Some(XlAction::Clock(ClockEvent::UnlockAtDecision)));
            // No completion for this alarm response. The original pair
            // must still be usable once, even after the failed lookup.
            let now = 2 * SECOND;
            let (rx, tx, flags) = poll(peer, now, SECOND, false, None);
            assert_eq!((rx, tx, flags & 8), (now, now + LAT, 0));
            assert_eq!(poll(peer, 3 * SECOND, SECOND, false, None), (3 * SECOND, first_tx, 8));
            assert_eq!(poll(peer, 4 * SECOND, SECOND, false, None).2 & 12, 4);
        });
    }
}

#[test]
fn xleave_clock_transient_unlock_prevents_saving_until_the_next_request() {
    for (v6, peer) in CLOCK_PEERS {
        for event in [
            ClockEvent::UnlockAtDecision,
            ClockEvent::UnlockAtWord(0),
            ClockEvent::UnlockAtWord(44),
        ] {
            with_xleave_control(LAT, v6, |cookie| cookie, |poll, _, next| {
                next.set(Some(XlAction::Clock(event)));
                // Even a successful TX completion cannot create a usable
                // pair when lock failed for just one cycle.
                let first = poll(peer, SECOND, 0, false, Some(SECOND + 57));
                assert_eq!(first, (SECOND, SECOND + LAT, 0));
                let now = 2 * SECOND;
                let tx = now + 83;
                assert_eq!(poll(peer, now, SECOND, false, Some(tx)), (now, now + LAT, 4));
                assert_eq!(poll(peer, 3 * SECOND, now, false, None), (3 * SECOND, tx, 8));
            });
        }
    }
}

#[test]
fn xleave_clock_step_before_metadata_transfer_is_silent_and_invalidates_old_pairs() {
    for (v6, peer) in CLOCK_PEERS {
        for event in [ClockEvent::StaleT2, ClockEvent::StepAtDecision, ClockEvent::StepDuringMeta] {
            with_xleave_control(LAT, v6, |cookie| cookie, |poll, _, next| {
                if event == ClockEvent::StepDuringMeta {
                    // Occupy both metadata slots so META cannot advance.
                    next.set(Some(XlAction::QueueMeta));
                    poll(peer ^ 1, SECOND / 2, 0, false, None);
                    next.set(Some(XlAction::QueueMeta));
                }
                poll(peer, SECOND, 0, false, Some(SECOND + 57));
                let cookie = if event == ClockEvent::StepDuringMeta { 0 } else { SECOND };
                next.set(Some(XlAction::Clock(event)));
                let (rx, tx, flags) = poll(peer, 2 * SECOND, cookie, event == ClockEvent::StaleT2, None);
                assert_eq!((rx, tx, flags & 8), (0, 0, 0));
                let now = 4 * SECOND;
                let fresh = now + 81;
                let (rx, tx, flags) = poll(peer, now, SECOND, true, Some(fresh));
                assert_eq!((rx, tx, flags & 12), (now, now + LAT, 4));
                assert_eq!(poll(peer, 5 * SECOND, now, true, None), (5 * SECOND, fresh, 8));
            });
        }
    }
}

#[test]
fn xleave_clock_two_steps_before_take_reject_stale_t2_even_across_wrap() {
    for (v6, peer) in CLOCK_PEERS {
        for parity in [false, true] {
            with_xleave_control(LAT, v6, |cookie| cookie, |poll, _, next| {
                // Two successive pairs cross the previous modulo-four boundary.
                // Each invalidates a confirmed cookie and the pending request.
                let mut cookie = SECOND;
                poll(peer, cookie, 0, parity, Some(cookie + 57));
                for _ in 0..2 {
                    next.set(Some(XlAction::Clock(ClockEvent::StepsBeforeMeta(2))));
                    let (rx, tx, flags) = poll(peer, cookie + SECOND, cookie, parity, None);
                    assert_eq!((rx, tx, flags & 8), (0, 0, 0));
                    let now = cookie + 2 * SECOND;
                    let (rx, tx, flags) = poll(peer, now, cookie, parity, Some(now + 83));
                    assert_eq!((rx, tx, flags & 12), (now, now + LAT, 4));
                    cookie = now;
                }
                assert_eq!(
                    poll(peer, cookie + SECOND, cookie, parity, None),
                    (cookie + SECOND, cookie + 83, 8)
                );
            });
        }
    }
}

#[test]
fn xleave_clock_four_steps_before_take_cannot_revive_a_confirmed_pair() {
    for (v6, peer) in CLOCK_PEERS {
        with_xleave_control(LAT, v6, |cookie| cookie, |poll, _, next| {
            let mut cookie = SECOND;
            poll(peer, cookie, 0, false, Some(cookie + 57));
            // No intermediate network snapshot, including a change only
            // in bit 14. A fresh request in the new generation still works.
            for steps in [4, 8, 256, 16384] {
                next.set(Some(XlAction::Clock(ClockEvent::StepsBeforeMeta(steps))));
                let (rx, tx, flags) = poll(peer, cookie + SECOND, cookie, false, None);
                assert_eq!((rx, tx, flags & 8), (0, 0, 0));
                let now = cookie + 2 * SECOND;
                let (rx, tx, flags) = poll(peer, now, cookie, false, Some(now + 83));
                assert_eq!((rx, tx, flags & 12), (now, now + LAT, 4));
                cookie = now;
            }
            assert_eq!(
                poll(peer, cookie + SECOND, cookie, false, None),
                (cookie + SECOND, cookie + 83, 8)
            );
        });
    }
}

#[test]
fn xleave_clock_exhaustion_stays_silent_until_common_reset() {
    for (v6, peer) in CLOCK_PEERS {
        with_xleave_control(LAT, v6, |cookie| cookie, |poll, _, next| {
            poll(peer, SECOND, 0, false, Some(SECOND + 57));
            // Reach 0x8000, present equal exhausted tags, then cross the
            // low counter boundary again. The test drives synced throughout.
            for steps in [32768, 0, 32768, 0] {
                next.set(Some(XlAction::Clock(ClockEvent::StepsBeforeMeta(steps))));
                let (rx, tx, flags) = poll(peer, 2 * SECOND, SECOND, false, None);
                assert_eq!((rx, tx, flags & 8), (0, 0, 0));
            }
            next.set(Some(XlAction::Reset { late_completion: None, wait_for_cache: true }));
            let (rx, tx, flags) = poll(peer, 3 * SECOND, SECOND, false, None);
            assert_eq!((rx, tx, flags & 12), (3 * SECOND, 3 * SECOND + LAT, 4));
        });
    }
}

#[test]
fn xleave_clock_step_through_word_40_aborts_only_the_last_beat() {
    for (v6, peer) in CLOCK_PEERS {
        for interleaved in [false, true] {
            for k in [0, 36, 40, 44] {
                with_xleave_control(LAT, v6, |cookie| cookie, |poll, _, next| {
                    let previous = SECOND + 57;
                    poll(peer, SECOND, 0, false, Some(previous));
                    let cookie = if interleaved { SECOND } else { 0 };
                    let now = 2 * SECOND;
                    next.set(Some(XlAction::Clock(ClockEvent::StepAtWord(k))));
                    let completion = (k == 44).then_some(now + SECOND + 79);
                    let (rx, tx, flags) = poll(peer, now, cookie, false, completion);
                    assert_eq!(flags & 8 != 0, interleaved);
                    if k == 44 {
                        // Both halves of T3 were frozen on the word-40 transfer.
                        assert_eq!((rx, tx), (now, if interleaved { previous } else { now + LAT }));
                    } else {
                        assert_eq!((rx, tx), (0, 0));
                    }
                    let later = 4 * SECOND;
                    let fresh = later + 93;
                    let (rx, tx, flags) = poll(peer, later, now, true, Some(fresh));
                    assert_eq!((rx, tx, flags & 12), (later, later + LAT, 4));
                    assert_eq!(poll(peer, 5 * SECOND, later, true, None), (5 * SECOND, fresh, 8));
                });
            }
        }
    }
}

#[test]
fn one_cycle_month_end_guard_never_seeds_a_reply_even_after_t3() {
    for (v6, peer) in CLOCK_PEERS {
        for event in [ClockEvent::GuardAtDecision, ClockEvent::GuardAtWord(0),
                      ClockEvent::GuardAtWord(40), ClockEvent::GuardAtWord(44)] {
            with_xleave_control(LAT, v6, |cookie| cookie, |poll, _, next| {
                poll(peer, SECOND, 0, false, Some(SECOND + 57));
                next.set(Some(XlAction::Clock(event)));
                let (rx, tx, flags) = poll(peer, 2 * SECOND, SECOND, false, None);
                assert_eq!((rx, tx), (0, 0));
                assert_eq!(flags & 8 != 0, event != ClockEvent::GuardAtDecision);
                let now = 3 * SECOND;
                let fresh = now + 93;
                assert_eq!(poll(peer, now, 2 * SECOND, false, Some(fresh)), (now, now + LAT, 4));
                assert_eq!(poll(peer, 4 * SECOND, now, false, None), (4 * SECOND, fresh, 8));
            });
        }
    }
}

#[test]
fn xleave_clock_two_steps_while_t3_stalls_cannot_revive_the_reply() {
    for (v6, peer) in CLOCK_PEERS {
        with_xleave_control(LAT, v6, |cookie| cookie, |poll, _, next| {
            poll(peer, SECOND, 0, false, Some(SECOND + 57));
            next.set(Some(XlAction::Clock(ClockEvent::TwoStepsWhileStalledAt40)));
            assert_eq!(poll(peer, 2 * SECOND, 0, false, None), (0, 0, 0));
            // Same epoch bit again, but the old pair remains invalid.
            let now = 3 * SECOND;
            let tx = now + 83;
            assert_eq!(poll(peer, now, SECOND, false, Some(tx)), (now, now + LAT, 4));
            assert_eq!(poll(peer, 4 * SECOND, now, false, None), (4 * SECOND, tx, 8));
        });
    }
}

fn check_history(cold: bool, raw: &mut XlPoll<'_>, synced: &txhdl::comp::Out<Bit>) {
    use ntp_fpga::tx_words32::peer_slot;
    const FIRST: u64 = 0xffff_fffe_0000_0000;
    let slot = |ip| peer_slot(U::new(ip), Bit::Zero).raw();
    let other = IP ^ 0x0001_0001;
    assert_eq!(slot(IP), slot(other));
    let mut poll_at = |src, ts: u64, cookie: u64, epoch, confirm: bool| {
        let (t2, t3, flags) = raw(src, ts, cookie, epoch, confirm.then(|| ts.wrapping_add(321)));
        assert_eq!(t2, ts);
        if flags & 8 != 0 {
            assert_eq!(t3, cookie.wrapping_add(321));
        }
        flags
    };
    let at = |secs: u64| FIRST.wrapping_add(secs * SECOND);
    let mut poll = |src, secs, cookie: Option<u64>, epoch, confirm| {
        poll_at(src, at(secs), cookie.map_or(0, at), epoch, confirm)
    };
    if cold {
        // FIRST is two seconds before the era wrap. Start at 100 seconds
        // since reset, then step to a date more than half an era away.
        synced.set(Bit::Zero);
        assert_eq!(poll(IP, 102, None, false, true), 0);
        assert_eq!(poll(IP, 103, Some(102), false, true), 4);
        synced.set(Bit::One);
        let now = 4_006_358_002;
        let independent = IP + 1;
        assert_ne!(slot(IP), slot(independent));
        assert_eq!(poll(independent, now, None, true, true), 0);
        assert_eq!(poll(independent, now + 1, Some(now), true, true), 8);
        assert_eq!(poll(IP, now + 2, None, true, true) & 12, 0);
        assert_eq!(poll(IP, now + 3, Some(now + 2), true, true), 8);
        return;
    }
    synced.set(Bit::One);
    assert_eq!(poll(IP, 0, None, false, true), 0);
    // A colliding IP cannot use the cookie. The legitimate client can
    // still recover it from the second way after an era transition.
    assert_eq!(poll(other, 1, Some(0), false, true), 4);
    assert_eq!(poll(IP, 1026, Some(0), false, true), 8);
    assert_eq!(poll(other, 1027, Some(1), false, true), 8);
    assert_eq!(poll(IP, 1028, Some(0), false, true), 4 | 2);
    assert_eq!(poll(IP, 1028 + 2048, Some(1028), false, true), 4 | 2 | 1);
    assert_eq!(poll(IP, 3077, Some(3076), true, true) & 12, 4);
    assert_eq!(poll(IP, 3078, Some(3076), true, false) & 12, 4);
    assert_eq!(poll(IP, 3079, Some(3078), true, true) & 12, 4);
    assert_eq!(poll(IP, 3080, Some(3079), true, true), 8);

    // A real backwards step after acquisition must retain the barrier.
    // Use a different slot while time catches up, leaving the old SFD intact.
    assert_eq!(poll(IP + 1, 3070, None, false, true) & 12, 0);
    assert_eq!(poll(IP, 3081, Some(3080), false, true) & 12, 4);
    assert_eq!(poll(IP, 3082, Some(3081), false, true) & 12, 8);

    // At NTP tick resolution, a confirmed cookie is usable right up to
    // the expiry threshold. Equality with the previous TX stamp is
    // ambiguous even for a fresh, confirmed cookie.
    let base = at(3082);
    let last = base + 2048 * SECOND - 1;
    assert_eq!(poll_at(IP, last, base, false, true) & 12, 8);
    assert_eq!(poll_at(IP, last + 321, last, false, true) & 12, 4);
    let next = last + 321 + 2048 * SECOND;
    assert_eq!(poll_at(IP, next, last + 321, false, true) & 13, 5);
    assert_eq!(poll_at(IP, next + SECOND, next, false, true) & 12, 8);
}

#[test]
fn rfc9769_s2_equal_local_times_skip_the_unknown_timestamp_at_wrap() {
    for (ts, wire2, wire3) in [
        (u64::MAX, u64::MAX, 1),
        (0, 1, 2),
        (SECOND, SECOND, SECOND + 1),
    ] {
        with_xleave(0, |poll, _| {
            let sfd = ts.wrapping_add(55);
            assert_eq!(poll(IP, ts, 0, false, Some(sfd)), (wire2, wire3, 0));
            let later = ts.wrapping_add(SECOND);
            assert_eq!(poll(IP, later, wire2, false, None), (later, sfd, 8));
        });
    }
}

#[test]
fn rfc9769_s2_zero_sfd_falls_back_to_basic_then_recovers() {
    with_xleave(LAT, |poll, _| {
        let start = u64::MAX - 321;
        assert_eq!(poll(IP, start, 0, false, Some(0)), (start, 678, 0));
        assert_eq!(
            poll(IP, SECOND, start, false, Some(SECOND + 99)),
            (SECOND, SECOND + LAT, 4)
        );
        assert_eq!(
            poll(IP, 2 * SECOND, SECOND, false, None),
            (2 * SECOND, SECOND + 99, 8)
        );
    });
}

#[test]
fn rfc9769_s2_zero_sfd_cannot_displace_valid_history_in_the_second_way() {
    with_xleave(LAT, |poll, _| {
        // A confirmed entry moves to the second way. The next entry has
        // no usable SFD and must never be promoted over that good pair.
        let first = u64::MAX - SECOND;
        let second = u64::MAX - 300;
        assert_eq!(poll(IP, first, 0, false, Some(first + 57)).2, 0);
        assert_eq!(poll(IP, second, 0, false, Some(0)).2, 0);
        assert_eq!(poll(IP, SECOND, 0, false, Some(SECOND + 57)).2, 0);
        assert_eq!(
            poll(IP, 2 * SECOND, first, false, None),
            (2 * SECOND, first + 57, 8)
        );
    });
}

#[test]
fn rfc9769_s6_evicted_client_recovers_without_using_another_peers_sfd() {
    use ntp_fpga::tx_words32::peer_slot;
    const IPV6: u128 = 0x2001_0db8_0001_0002_0003_0004_0005_0006;
    for (v6, source, mask) in [
        (false, IP, 0x0001_0001),
        (true, IPV6, (1 << 96) | (1 << 32)),
    ] {
        let slot = |ip| peer_slot(U::new(ip), Bit::from_bool(v6)).raw();
        let peers = [source, source ^ mask, source ^ (mask << 1)];
        assert!(peers.iter().all(|&ip| slot(ip) == slot(source)));
        for order in [[0, 1, 2], [0, 2, 1], [1, 0, 2], [1, 2, 0], [2, 0, 1], [2, 1, 0]] {
            with_xleave_completion_cookie(LAT, v6, |cookie| cookie, |poll, _| {
                for (i, index) in order.into_iter().enumerate() {
                    let rx = SECOND * (i as u64 + 1);
                    let (_, tx, flags) = poll(peers[index], rx, 0, false, Some(rx + 321));
                    assert_eq!(tx, rx + LAT);
                    assert_eq!(flags, if i == 2 { 2 } else { 0 });
                }
                let first = peers[order[0]];
                let now = 4 * SECOND;
                let (_, tx, flags) = poll(first, now, SECOND, false, Some(now + 49));
                assert_eq!((tx, flags), (now + LAT, 4 | 2));
                assert_eq!(
                    poll(first, now + SECOND, now, false, None),
                    (now + SECOND, now + 49, 8)
                );
            });
        }
    }
}
