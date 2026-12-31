// SPDX-License-Identifier: Apache-2.0
// Pass the client's actual request to the native server and feed the
// resulting bytes and UDP metadata back to the client without rebuilding
// either NTP header. Only network transit and local clock times are modeled.
#[derive(Clone, Copy)]
enum Service {
    Locked,
    Unsynchronised,
    OverLimit,
}

fn rfc_exchange(q: &ReqOut, service: Service, t2: u64, t3: u64, t4: u64) -> Reply {
    use crate::cosim::Running;
use ntp_fpga::ntp_server::{rl_mult, NtpReplyMeta};
    use ntp_fpga::ntp_server32::NtpServer32;
    use txhdl::comp::tie;

    let (meta4, m4) = chan::<Meta, DefaultClock>();
    let (meta6, m6) = chan::<Meta, DefaultClock>();
    let (words4, p4) = chan::<FrameWord32, DefaultClock>();
    let (words6, p6) = chan::<FrameWord32, DefaultClock>();
    let (mt, mr) = chan::<NtpReplyMeta, DefaultClock>();
    let (pt, pr) = chan::<FrameWord32, DefaultClock>();
    let mut server = NtpServer32::default();
    let mut sim = Running::new(crate::cosim::replay_run!(server,
        (
            m4,
            p4,
            m6,
            p6,
            tie(U::new((t3 as u128) << 32)),
            tie(Bit::from_bool(!matches!(service, Service::Unsynchronised))),
            tie(U::from(2u8)),
            tie(U::from(0xc000_0280u32)),
            tie(U::from(0xb70a_6091u32)),
            tie(U::from(T0 - SEC)),
            tie(U::from(0x10u32)),
            tie(U::from(0x20u32)),
            tie(U::from(0xe9u8)),
            tie(U::from(0u64)),
            tie(U::from(1u16)),
            tie(Bit::One),
            tie(U::from(rl_mult(0x539d_21f4_87ab_361d))),
            tie(U::from(0u16)),
            tie(U::from(0u128)),
            tie(U::from(0u16)),
        ),
        (mt, pt, txhdl::comp::signal::<Bit, DefaultClock>().0),
    ));
    let (meta, data) = if q.v6 {
        (meta6, words6)
    } else {
        (meta4, words4)
    };
    let src = if q.v6 { q.src_ip } else { LOCAL4 as u128 };
    assert_eq!(q.len as usize, q.bytes.len());
    assert_eq!(q.bytes.len() % 4, 0);
    let mut transact = |bytes: &[u8]| {
        assert!(meta.ready().to_bool());
        meta.send(Meta {
            rx_epoch: U::from(0u8),
            family: Bit::from_bool(q.v6),
            src: U::from(src),
            dst: U::from(q.dst_ip),
            sport: U::from(q.sport),
            dport: U::from(q.dport),
            eth_src: U::from(mac_of(src)),
            rx_ts: U::from(t2),
            len: U::from(bytes.len() as u16),
        });
        let mut input = bytes.chunks_exact(4).peekable();
        let mut response = Vec::new();
        let mut header = None;
        for _ in 0..1000 {
            if data.ready().to_bool() {
                if let Some(chunk) = input.next() {
                    data.send(FrameWord32 {
                        data: U::from(u32::from_be_bytes(chunk.try_into().unwrap())),
                        keep: U::from(15u8),
                        last: Bit::from_bool(input.peek().is_none()),
                        err: Bit::Zero,
                    });
                }
            }
            if let Some(h) = mr.recv() {
                assert!(header.replace(h).is_none());
            }
            if let Some(word) = pr.recv() {
                assert!(!word.err.to_bool());
                assert_eq!(word.keep.raw(), 15);
                response.extend_from_slice(&(word.data.raw() as u32).to_be_bytes());
                if word.last.to_bool() {
                    let h = header.expect("reply missing UDP metadata");
                    assert_eq!(h.dst_ip.raw(), src);
                    assert_eq!(h.dport.raw(), q.sport as u128);
                    assert_eq!(h.len.raw(), 48);
                    assert_eq!(response.len(), 48);
                    assert_eq!(&response[24..32], &bytes[40..48]);
                    sim.cycle();
                    return Reply {
                        v6: h.family.to_bool(),
                        src: h.src_ip.raw(),
                        sport: h.sport.raw() as u16,
                        dport: h.dport.raw() as u16,
                        pay: response,
                        rx_ts: t4,
                        err: false,
                    };
                }
            }
            sim.cycle();
        }
        panic!("no native server response");
    };
    if matches!(service, Service::OverLimit) {
        let mut preceding = q.bytes.clone();
        preceding[47] ^= 1;
        assert_eq!(transact(&preceding).pay[1], 2);
    }
    transact(&q.bytes)
}

#[test]
fn rfc5905_s6_client_accepts_server_captures_at_the_exact_era_boundary() {
    let path = SEC / 128;
    for v6 in [false, true] {
        for (t2, t3, wire2, wire3) in [
            (0, path, 1, path),
            (0u64.wrapping_sub(path), 0, 0u64.wrapping_sub(path), 1),
            (0, 0, 1, 1),
        ] {
            let mut b = bench_profile::<true>();
            let t1 = t2.wrapping_sub(path);
            b.set_ntp(t1);
            b.slot(0, if v6 { PEER6 } else { PEER4 as u128 }, v6, true);
            b.until_reqs(1, 300);
            let q = b.reqs[0].clone();
            b.confirm(q.t1(), t1);
            let r = rfc_exchange(&q, Service::Locked, t2, t3, t3 + path);
            assert_eq!(&r.pay[32..40], &wire2.to_be_bytes());
            assert_eq!(&r.pay[40..48], &wire3.to_be_bytes());
            b.feed(r);
            assert!(b.misses.is_empty());
            assert_eq!(b.samples_got.len(), 1);
            let sample = b.samples_got[0].0;
            assert!(sample.offset.raw() <= 1);
            assert!(sample.delay.raw().abs_diff((2 * path) as u128) <= 1);
        }
    }
}

// RFC 5905 §§7.3,8,9.2. Symmetric paths of 1/128 s, server ahead by
// 1/16 s, processing 1/256 s. Extensions are skipped per RFC 7822 §3.
#[test]
fn rfc5905_s9_2_native_client_and_server_round_trip_with_and_without_extensions() {
    let path = SEC / 128;
    let theta = SEC / 16;
    let residence = SEC / 256;
    for v6 in [false, true] {
        for fields in [&[][..], &[28usize], &[16, 28], &[64, 16, 32]] {
            let (mut client, mut request, _) = rfc_poll(v6);
            add_unknown_extensions(&mut request.bytes, fields);
            request.len = request.bytes.len() as u16;
            let t2 = T0 + path + theta;
            let t3 = t2 + residence;
            let t4 = T0 + 2 * path + residence;
            let response = rfc_exchange(&request, Service::Locked, t2, t3, t4);
            assert_eq!(response.pay[0], 0x24);
            assert_eq!(&response.pay[32..40], &t2.to_be_bytes());
            assert_eq!(&response.pay[40..48], &t3.to_be_bytes());
            client.feed(response.clone());
            client.feed(response); // replay cannot create a second sample
            assert_eq!(client.samples_got.len(), 1);
            assert!(client.misses.is_empty());
            let s = &client.samples_got[0].0;
            assert_eq!(
                (s.offset.raw() as u64, s.delay.raw() as u64),
                (theta, 2 * path)
            );
            assert_eq!((s.stratum.raw(), s.leap.raw()), (2, 0));
            assert_eq!(s.ref_id.raw(), if v6 { 0xb70a_6091 } else { 0xc000_0280 });
            assert_eq!((s.root_delay.raw(), s.root_disp.raw()), (0x10, 0x20));
        }
    }
}

// A stratum-16 alarm and a RATE KoD both cost one poll. Only the
// latter may back the client off. The retry must accept a fresh sample.
#[test]
fn rfc5905_s7_4_native_rate_and_unsynchronised_replies_have_distinct_recovery() {
    for v6 in [false, true] {
        for (service, seconds) in [(Service::Unsynchronised, 2), (Service::OverLimit, 32)] {
            let (mut client, request, _) = rfc_poll(v6);
            let reply = rfc_exchange(&request, service, T0 + 1000, T0 + 1200, T0 + 2200);
            assert_eq!(reply.pay[0], 0xe4);
            if matches!(service, Service::OverLimit) {
                assert_eq!(reply.pay[1], 0);
                assert_eq!(&reply.pay[12..16], b"RATE");
            } else {
                assert_eq!(reply.pay[1], 16);
            }
            client.feed(reply.clone());
            client.feed(reply);
            assert_eq!(client.misses.len(), 1);
            assert!(client.samples_got.is_empty());
            client.advance((seconds - 1) * SEC, 1, 300);
            assert_eq!(client.reqs.len(), 1);
            client.advance(SEC, 1, 300);
            assert_eq!(client.reqs.len(), 2);
            let retry = client.reqs[1].clone();
            let t1 = T0 + seconds * SEC;
            client.confirm(retry.t1(), t1);
            client.feed(rfc_exchange(
                &retry,
                Service::Locked,
                t1 + 1000,
                t1 + 1200,
                t1 + 2200,
            ));
            assert_eq!(client.misses.len(), 1);
            assert_eq!(client.samples_got.len(), 1);
            assert_eq!(client.samples_got[0].0.offset.raw(), 0);
        }
    }
}
