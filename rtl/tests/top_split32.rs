#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
#[path = "support/word_io.rs"]
mod word_io;
use ntp_fpga::top::ArtyBoardSplit32 as BoardUnderTest;
type CoreW<R, T, C, K> = ntp_fpga::top_split32::ArtyCoreSplit32<R, T, C, K>;
include!("support/split_client_cases.rs");
include!("support/client_recovery_cases.rs");
include!("support/ntp_rfc_ports_and_modes.rs");
// This accelerated byte model has no 100 Mb/s MII calendar. The board
// specialization and the real-clock throughput regression keep admission on.
type GigaCoreW<C, K> = ntp_fpga::top_split32::ArtyCoreSplit32<GigaRx, GigaTx, C, K, false>;
const SERVER_XLEAVE: bool = true;
const ICMP4_ERRORS: bool = true;
include!("support/native_gigabit_cases.rs");

crate::cosim::replay_combination!(round_column, ntp_fpga::ntp_cmac::round_column, (state: U<128>, key: U<128>, i: U<2>, last: Bit) -> U<32>);
crate::cosim::replay_combination!(next_key, ntp_fpga::ntp_cmac::next_key, (key: U<128>, rcon: U<8>) -> U<128>);
crate::cosim::replay_combination!(xtime, ntp_fpga::ntp_cmac::xtime, (x: U<8>) -> U<8>);

const CMAC_KEY: u128 = 0x2b7e151628aed2a6abf7158809cf4f3c;
const CMAC_ID: u32 = 30;
type CmacPeer = CliCfg4<4, CMAC_KEY, CMAC_ID>;

fn cmac48(header: &[u8]) -> [u8; 16] {
    cmac48_with_key(header, CMAC_KEY)
}

fn cmac48_with_key(header: &[u8], key: u128) -> [u8; 16] {
    assert_eq!(header.len(), 48);
    cmac_full_blocks(header, key)
}

fn cmac_full_blocks(message: &[u8], key: u128) -> [u8; 16] {
    use ntp_fpga::ntp_cmac::{schedule, subkey};
    assert!(!message.is_empty() && message.len() % 16 == 0);
    let keys = schedule(key);
    let mut tag = 0;
    for (index, chunk) in message.chunks_exact(16).enumerate() {
        let data = u128::from_be_bytes(chunk.try_into().unwrap());
        let mask = if index + 1 == message.len() / 16 { subkey(keys) } else { 0 };
        let mut state = U::<128>::from(tag ^ data ^ mask ^ keys[0]);
        for (r, key) in keys.iter().enumerate().skip(1) {
            let mut next = 0;
            for col in 0..4 {
                let word = round_column(
                    state, U::<128>::from(*key), U::<2>::from(col),
                    Bit::from_bool(r == 10),
                );
                next = (next << 32) | word.raw();
            }
            state = U::from(next);
        }
        tag = state.raw();
    }
    tag.to_be_bytes()
}

#[test]
fn cmac_matches_nist_three_block_vector() {
    // NIST SP 800-38B AES-128, three complete blocks (no padding).
    let input = [
        0x6bc1bee22e409f96e93d7e117393172au128,
        0xae2d8a571e03ac9c9eb76fac45af8e51,
        0x30c81c46a35ce411e5fbc1191a0a52ef,
    ];
    let bytes: Vec<_> = input.into_iter().flat_map(u128::to_be_bytes).collect();
    assert_eq!(cmac48(&bytes), 0xc47c4d9d64588f67fb9de6fe745d7fbfu128.to_be_bytes());
}

#[test]
fn cmac_client_signs_and_requires_an_authenticated_reply() {
    let mut bench = pins::<CmacPeer, WarpClock<A_PINS>>();
    let request = loop {
        let frame = bench.next(20_000).expect("upstream request");
        if !answer_resolution(&mut bench, &frame) {
            break frame;
        }
    };
    let Kind::Req(false, origin) = kind(&request.bytes) else {
        panic!("expected an IPv4 request");
    };
    assert_eq!(request.bytes.len(), 42 + 68 + 4);
    assert_eq!(&request.bytes[90..94], &CMAC_ID.to_be_bytes());
    assert_eq!(&request.bytes[94..110], &cmac48(&request.bytes[42..90]));
    let t2 = bench.up_time(request.sfd_tick, 0);
    let header = build_reply(1, 0x4c4f434c, origin, t2, t2);
    let mut signed = header.clone();
    signed.extend_from_slice(&CMAC_ID.to_be_bytes());
    signed.extend_from_slice(&cmac48(&header));
    let mut wrong_id = signed.clone();
    wrong_id[51] ^= 1;
    let mut wrong_tag = signed.clone();
    wrong_tag[67] ^= 1;
    let mut wrong_origin = header.clone();
    wrong_origin[31] ^= 1;
    let wrong_origin_tag = cmac48(&wrong_origin);
    wrong_origin.extend_from_slice(&CMAC_ID.to_be_bytes());
    wrong_origin.extend_from_slice(&wrong_origin_tag);
    let mut extra_byte = signed.clone();
    extra_byte.push(0);
    for invalid in [header, wrong_id, wrong_tag, wrong_origin, extra_byte] {
        let frame = udp4_frame(MAC, UP4_MAC, UP4, IP4, 123, 123, &invalid);
        bench.send(&frame, 12);
        bench.run(1600);
        assert!(bench.p.out(0), "invalid reply closed the request");
        assert_eq!(bench.p.str0.get().raw(), 0, "invalid sample reached selection");
    }
    let frame = udp4_frame(MAC, UP4_MAC, UP4, IP4, 123, 123, &signed);
    bench.send(&frame, 12);
    bench.run(4000);
    assert!(!bench.p.out(0));
    assert_eq!(bench.p.str0.get().raw(), 1);
}

#[test]
fn cmac_client_t1_tracks_the_wire() {
    for error in [
        cmac_t1_error::<Rx40a, Tx40a>(),
        cmac_t1_error::<Rx40b, Tx40b>(),
    ] {
        assert!(error.abs() <= 45.0, "authenticated T1 error {error:+.1} ns");
    }
}

fn cmac_t1_error<R: Clock, T: Clock>() -> f64 {
    let mut error = None;
    clocks::<R, T, CmacPeer, WarpClock<A_CLK>>(&[], 400_000, |frame, sfd, times, p| {
        match kind(frame) {
            Kind::ArpReq(UP4) => (vec![(arp_reply(UP4, UP4_MAC), 12)], false),
            Kind::Req(false, _) => {
                let t1 = p.m_t1.read(0usize).raw() as u64;
                let real_t1 = times.confirmed_t1(t1);
                error = Some(diff_ns(real_t1, ntp_at(sfd)));
                (vec![], true)
            }
            other => panic!("unexpected {other:?}"),
        }
    });
    error.expect("signed request")
}

fn t1_under_echo<C: ConfigSet, R: Clock, T: Clock>(load: usize) {
    let mut echo_count = 0;
    let mut got = false;
    let mut last_end = 0;
    let mut resolved = false;
    let signed = C::CMAC_KEY_ID != 0;
    clocks::<R, T, C, WarpClock<200>>(&[], 600_000, |frame, sfd, times, p| {
        let reply = match kind(frame) {
            Kind::ArpReq(UP4) => arp_reply(UP4, UP4_MAC),
            Kind::Ns(UP6) => na(UP6, UP6_MAC),
            Kind::Req(v6, _) => {
                let t1 = p.m_t1.read(if v6 { 1usize } else { 0usize }).raw() as u64;
                let error = diff_ns(times.confirmed_t1(t1), ntp_at(sfd));
                assert_eq!(echo_count, load);
                // Keep the poll next to the echo train. An idle-link
                // measurement would also pass the precision check.
                assert!((last_end..=last_end + 2500).contains(&sfd));
                assert!(error.abs() <= 45.0, "TX SFD error {error:+.2} ns");
                println!("T1 IPv{} cmac={signed} {} echoes={load} err={error:+.2}ns",
                    if v6 {6} else {4}, R::NAME);
                if signed {
                    let off = if v6 { 62 } else { 42 };
                    assert_eq!(&frame[off + 52..off + 68], &cmac48(&frame[off..off + 48]));
                }
                got = true;
                return (vec![], true);
            }
            Kind::Other => {
                assert!(frame.len() > 1500);
                body(frame, frame.len() - 4, "ICMP");
                last_end = sfd + 2 * frame.len() as u64 * T::PERIOD;
                echo_count += 1;
                return (vec![], false);
            }
            k => panic!("{k:?}"),
        };
        if resolved {
            return (vec![], false);
        }
        resolved = true;
        let v6 = matches!(kind(frame), Kind::Ns(_));
        let mut more: Vec<_> = (0..load)
            .map(|id| {
                (
                    giga_echo_pair(v6, if v6 { 1452 } else { 1472 }, id as u16).0,
                    24,
                )
            })
            .collect();
        more.push((reply, 24));
        (more, false)
    });
    assert!(got);
}

#[test]
fn client_t1_uses_confirmed_sfd_during_icmp_bursts() {
    for load in [1, 2] {
        t1_under_echo::<CliCfg4, Rx40a, Tx40a>(load);
        t1_under_echo::<CliCfg4, Rx40b, Tx40b>(load);
        t1_under_echo::<CmacPeer, Rx40a, Tx40a>(load);
        t1_under_echo::<CmacPeer, Rx40b, Tx40b>(load);
        t1_under_echo::<CliCfg6, Rx40a, Tx40a>(load);
        t1_under_echo::<CliCfg6, Rx40b, Tx40b>(load);
        t1_under_echo::<Signed6, Rx40a, Tx40a>(load);
        t1_under_echo::<Signed6, Rx40b, Tx40b>(load);
    }
}

#[derive(Default)]
struct Signed6<const RANDOM: bool = false, const XLEAVE: bool = false>;
impl<const RANDOM: bool, const XLEAVE: bool> ConfigSet for Signed6<RANDOM, XLEAVE> {
    const RANDOMIZE_UPSTREAM_PORT: bool = RANDOM;
    const UPSTREAM_XLEAVE: bool = XLEAVE;
    const LOCAL_MAC: u64 = CliCfg::LOCAL_MAC;
    const LOCAL_IP4: u32 = CliCfg::LOCAL_IP4;
    const GATEWAY_IP4: u32 = CliCfg::GATEWAY_IP4;
    const NETMASK4: u32 = CliCfg::NETMASK4;
    const GATEWAY_IP6: u128 = CliCfg::GATEWAY_IP6;
    const LOCAL_GUA: u128 = CliCfg::LOCAL_GUA;
    const GUA_ENABLED: bool = CliCfg::GUA_ENABLED;
    const UPSTREAM: [(bool, u128, bool); 4] = CliCfg6::<false>::UPSTREAM;
    const POLL_LOG2: u8 = CliCfg::POLL_LOG2;
    const PRECISION_LOG2: i8 = CliCfg::PRECISION_LOG2;
    const RATE_LIMIT_PER_S: u16 = CliCfg::RATE_LIMIT_PER_S;
    const KOD_ENABLE: bool = false;
    const RATE_SECRET: u64 = CliCfg::RATE_SECRET;
    const ENTROPY_SEED: u64 = 0x6E74_705F_7365_6564;
    const CMAC_KEY: u128 = CmacPeer::CMAC_KEY;
    const CMAC_KEY_ID: u32 = CMAC_ID;
}

const CMAC_KEY_LAST: u128 = 0x603deb1015ca71be2b73aef0857d7781;

fn signed_request(header: &[u8], id: u32, key: u128) -> Vec<u8> {
    let mut packet = header.to_vec();
    packet.extend_from_slice(&id.to_be_bytes());
    packet.extend_from_slice(&cmac48_with_key(header, key));
    packet
}

fn cmac_request_frame(v6: bool, packet: &[u8]) -> Vec<u8> {
    if v6 {
        udp6_frame(MAC, UP6_MAC, UP6, LL, 32123, 123, packet)
    } else {
        udp4_frame(MAC, UP4_MAC, UP4, IP4, 32123, 123, packet)
    }
}

#[test]
fn server_mixes_plain_and_authenticated_clients_and_drops_bad_macs() {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<true>>;
    let mut keys = vec![U::<128>::from(0u8); 1024];
    keys[0] = U::from(CMAC_KEY);
    keys[1023] = U::from(CMAC_KEY_LAST);

    let header = build_request(6, 0xec, 0x0102_0304_0506_0708);
    let valid = signed_request(&header, 1, CMAC_KEY);
    let last = signed_request(&header, 1024, CMAC_KEY_LAST);
    let mut bad_tag = valid.clone();
    bad_tag[67] ^= 1;
    let mut extra = valid.clone();
    extra.push(0);
    let mut inputs = vec![
        bad_tag,
        extra,
        valid[..67].to_vec(),
        signed_request(&header, 1, CMAC_KEY_LAST),
        signed_request(&header, 1024, CMAC_KEY),
        signed_request(&header, 2, CMAC_KEY),
        signed_request(&header, 0, CMAC_KEY_LAST),
        signed_request(&header, 1025, CMAC_KEY),
    ].into_iter().map(|p| (cmac_request_frame(false, &p), 260)).collect::<Vec<_>>();

    let limit = Test::RATE_LIMIT_PER_S;
    let mut expected = VecDeque::new();
    for i in 0..=limit {
        // Plain and authenticated requests from the same IP share its quota.
        let (p, key) = if i == 1 { (&header, None) } else { (&valid, Some((1u32, CMAC_KEY))) };
        inputs.push((cmac_request_frame(false, p), 260));
        expected.push_back((false, i == limit, key));
    }
    inputs.push((cmac_request_frame(true, &last), 260));
    expected.push_back((true, false, Some((1024u32, CMAC_KEY_LAST))));

    clocks_with_keys::<Rx40a, Tx40a, Mixed, DisciplinedClock>(
        &inputs, 500_000, &keys, |frame, _, _, _| {
            let (v6, kod, auth) = expected.pop_front().expect("unexpected reply");
            assert_eq!(kind(frame), Kind::Reply(v6, if kod { 0 } else { 16 }, 3,
                if kod { u32::from_be_bytes(*b"RATE") } else { 0 }));
            let offset = if v6 { 62 } else { 42 };
            let p = &frame[offset..frame.len() - 4];
            assert_eq!(&p[24..32], &header[40..48]);
            if let Some((id, key)) = auth {
                assert_eq!(p.len(), 68);
                assert_eq!(&p[48..52], &id.to_be_bytes());
                assert_eq!(&p[52..68], &cmac48_with_key(&p[..48], key));
            } else {
                assert_eq!(p.len(), 48);
            }
            (vec![], false)
        },
    );
    assert!(expected.is_empty());
}

fn mixed_server_latency<R: Clock, T: Clock>(v6: bool) -> (i64, [f64; 2]) {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<false>>;
    let header = build_request(6, 0xec, 123);
    let signed = signed_request(&header, 1, CMAC_KEY);
    let pre = [(cmac_request_frame(v6, &header), 31), (cmac_request_frame(v6, &signed), 261)];
    let mut sent = Vec::new();
    let mut errors = Vec::new();
    let received = clocks_with_keys::<R, T, Mixed, DisciplinedClock>(
        &pre, 20_000, &[U::from(CMAC_KEY)], |frame, sfd, _, _| {
            let offset = if v6 { 62 } else { 42 };
            assert_eq!(frame.len() - offset - 4, if sent.is_empty() { 48 } else { 68 });
            sent.push(sfd);
            errors.push(diff_ns(be64(&frame[offset + 40..offset + 48]), ntp_at(sfd)));
            (vec![], sent.len() == 2)
        },
    );
    let extra_ticks = (sent[1] - received[1]) as i64 - (sent[0] - received[0]) as i64;
    (5 * extra_ticks, errors.try_into().unwrap())
}

#[test]
fn server_cmac_latency_at_mii_100mbit() {
    for v6 in [false, true] {
        for (extra_ns, errors) in [
            mixed_server_latency::<Rx40a, Tx40a>(v6),
            mixed_server_latency::<Rx40b, Tx40b>(v6),
        ] {
            eprintln!("IPv{} CMAC RX-to-TX SFD delta {extra_ns} ns, plain/signed T3 errors {errors:?} ns",
                if v6 { 6 } else { 4 });
            assert!((6500..=6750).contains(&extra_ns), "K1 must be precomputed");
            assert!(errors.iter().all(|err| err.abs() <= 100.0));
        }
    }
}

fn t3_during_icmp_burst<R: Clock, T: Clock>() -> [Vec<(f64, bool)>; 4] {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<false>>;
    const MODES: [(bool, bool); 4] = [(false, false), (false, true), (true, false), (true, true)];
    const ROUNDS: usize = 4;
    const PAIRS: usize = ROUNDS * MODES.len();
    const FIRST_ORIGIN: u64 = 0x0102_0304_0506_0700;
    const IFG: usize = 24; // Ninety-six bit times on the four-bit MII.
    let mut inputs = Vec::new();
    let mut expected_echoes = Vec::new();
    for id in 0..PAIRS {
        let (v6, signed) = MODES[id % MODES.len()];
        let (echo, expected) = giga_echo_pair(v6, if v6 { 1452 } else { 1472 }, id as u16);
        expected_echoes.push(expected);
        let header = build_request(6, 0xec, FIRST_ORIGIN + id as u64);
        let packet = if signed { signed_request(&header, 1, CMAC_KEY) } else { header };
        inputs.push((echo, IFG));
        inputs.push((cmac_request_frame(v6, &packet), IFG));
    }

    let mut echoes = [None; PAIRS];
    let mut replies = [None; PAIRS];
    let received = clocks_with_keys::<R, T, Mixed, DisciplinedClock>(
        &inputs,
        500_000,
        &[U::from(CMAC_KEY)],
        |frame, sfd, _, _| {
            let payload = body(frame, frame.len() - 4, "ICMP burst reply");
            if let Kind::Reply(v6, stratum, _, _) = kind(frame) {
                let offset = if v6 { 62 } else { 42 };
                let ntp = &payload[offset..];
                let id = be64(&ntp[24..32])
                    .checked_sub(FIRST_ORIGIN)
                    .filter(|&id| id < PAIRS as u64)
                    .expect("NTP Origin must match a probe") as usize;
                let (expected_v6, signed) = MODES[id % MODES.len()];
                assert_eq!(v6, expected_v6);
                assert_eq!(stratum, 16);
                assert_eq!(ntp.len(), if signed { 68 } else { 48 });
                if signed {
                    assert_eq!(&ntp[48..52], &1u32.to_be_bytes());
                    assert_eq!(&ntp[52..], &cmac48(&ntp[..48]));
                }
                assert!(replies[id].replace((sfd, be64(&ntp[40..48]))).is_none());
            } else {
                let id = expected_echoes.iter().position(|echo| echo == &payload)
                    .expect("unexpected control frame during ICMP burst");
                assert!(echoes[id].replace(sfd).is_none(), "duplicate echo {id}");
            }
            (vec![], false)
        },
    );
    assert_eq!(received.len(), inputs.len());

    let echo_intervals: Vec<_> = echoes.into_iter().zip(&expected_echoes)
        .map(|(sfd, frame)| {
            let start = sfd.expect("missing echo response");
            let end = start + 2 * (frame.len() as u64 + 4) * T::PERIOD;
            start..end
        }).collect();
    let mut samples = std::array::from_fn(|_| Vec::new());
    for (id, reply) in replies.into_iter().enumerate() {
        let (reply_sfd, t3) = reply.expect("missing NTP response");
        let rx_sfd = received[2 * id + 1];
        let rx_end = rx_sfd + (2 * (inputs[2 * id + 1].0.len() as u64 + 4) + 1) * R::PERIOD;
        // Check wire occupancy independently of T3 so future timestamp
        // improvements can reduce the measured error without breaking the bench.
        // Arbitration can delay an echo past the next request, so match the
        // interval actually occupied on TX instead of assuming paired order.
        let active_echo = echo_intervals.iter().find(|echo| echo.contains(&rx_end));
        if let Some(echo) = active_echo {
            assert!(echo.end < reply_sfd, "probe {id} replied before the echo left TX");
        }
        samples[id % MODES.len()].push((diff_ns(t3, ntp_at(reply_sfd)), active_echo.is_some()));
    }
    samples
}

#[test]
fn server_t3_error_during_mixed_icmp_burst_at_mii_100mbit() {
    let phase_a = t3_during_icmp_burst::<Rx40a, Tx40a>();
    let phase_b = t3_during_icmp_burst::<Rx40b, Tx40b>();
    for ((label, a), b) in ["IPv4 plain", "IPv4 CMAC", "IPv6 plain", "IPv6 CMAC"]
        .into_iter().zip(phase_a).zip(phase_b)
    {
        assert!(a.iter().any(|&(_, overlap)| overlap) && b.iter().any(|&(_, overlap)| overlap),
            "{label} never overlapped an echo on both MII phases");
        let samples: Vec<_> = a.into_iter().chain(b).collect();
        let summarize = |errors: Vec<f64>| {
            let min = errors.iter().copied().reduce(f64::min).unwrap();
            let max = errors.iter().copied().reduce(f64::max).unwrap();
            format!("[{min:+.1}, {max:+.1}] ns ({} samples)", errors.len())
        };
        for &(error, _) in &samples {
            assert!(error.abs() <= 100.0, "{label} T3 error {error:+.1} ns during burst");
        }
        let burst = summarize(samples.iter().map(|&(error, _)| error).collect());
        let overlap = summarize(samples.iter().filter_map(|&(error, overlap)| overlap.then_some(error)).collect());
        println!("{label}: T3 - TX SFD for whole burst {burst}; echo active at RX end {overlap}");
    }
}

fn xleave_icmp<R: Clock, T: Clock>(v6: bool, signed: bool) -> (f64, [f64; 2]) {
    type Mixed = ntp_fpga::config::ServerCmac<GigaCfg<false>>;
    const ORIGIN: u64 = 0x0182_7364_5500_0000;
    const CLIENT_RX: u64 = 0xc653_2410_2435_4678;
    const IFG: usize = 24;
    let request = |attempt: u16, cookie: u64| {
        let mut header = build_request(6, 0xec, ORIGIN + u64::from(attempt));
        if cookie != 0 {
            header[24..32].copy_from_slice(&cookie.to_be_bytes());
            header[32..40].copy_from_slice(&(CLIENT_RX + u64::from(attempt)).to_be_bytes());
        }
        let payload = if signed { signed_request(&header, 1, CMAC_KEY) } else { header };
        // The association is keyed by peer address and authentication, not port.
        let port = 32123 + attempt;
        if v6 {
            udp6_frame(MAC, UP6_MAC, UP6, LL, port, 123, &payload)
        } else {
            udp4_frame(MAC, UP4_MAC, UP4, IP4, port, 123, &payload)
        }
    };
    let echo_pairs: Vec<_> = (0..8)
        .map(|id| giga_echo_pair(v6, if v6 { 1452 } else { 1472 }, id))
        .collect();
    let burst = |attempt: u16, cookie| {
        let first = 2 * usize::from(attempt);
        vec![
            (echo_pairs[first].0.clone(), IFG),
            (echo_pairs[first + 1].0.clone(), IFG),
            (request(attempt, cookie), IFG),
        ]
    };
    let mut echo_seen = [None; 8];
    let mut attempt = 0u16;
    let mut previous_sfd = 0;
    let mut used_cookie = 0;
    let mut baseline = 0.0;
    let mut interleaved = Vec::new();
    let received = clocks_with_keys::<R, T, Mixed, DisciplinedClock>(
        &burst(0, 0),
        500_000,
        &[U::from(CMAC_KEY)],
        |frame, sfd, _, _| {
            let payload = body(frame, frame.len() - 4, "xleave burst reply");
            let Kind::Reply(family, _, _, _) = kind(frame) else {
                let id = echo_pairs.iter().position(|(_, echo)| echo == &payload)
                    .expect("unexpected control frame");
                assert!(echo_seen[id].replace(sfd).is_none());
                return (vec![], false);
            };
            assert_eq!(family, v6);
            let offset = if v6 { 62 } else { 42 };
            let ntp = &payload[offset..];
            assert_eq!(ntp.len(), if signed { 68 } else { 48 });
            assert_eq!(&payload[offset - 6..offset - 4], &(32123 + attempt).to_be_bytes());
            if signed {
                assert_eq!(&ntp[48..52], &1u32.to_be_bytes());
                assert_eq!(&ntp[52..], &cmac48(&ntp[..48]));
            }
            let origin = be64(&ntp[24..32]);
            let t2 = be64(&ntp[32..40]);
            let t3 = be64(&ntp[40..48]);
            assert_ne!(t2, t3);
            let seq = u64::from(attempt);
            if attempt == 0 {
                assert_eq!(origin, ORIGIN);
                baseline = diff_ns(t3, ntp_at(sfd));
            } else if attempt <= 2 {
                assert_eq!(origin, CLIENT_RX + seq, "xleave attempt {attempt} fell back to basic");
                let error = diff_ns(t3, ntp_at(previous_sfd));
                assert!(error.abs() <= 45.0, "xleave T3 error {error:+.1} ns");
                interleaved.push(error);
            } else {
                assert_eq!(origin, ORIGIN + seq, "a consumed cookie was used twice");
                return (vec![], true);
            }
            previous_sfd = sfd;
            attempt += 1;
            if attempt < 3 {
                used_cookie = t2;
            }
            (burst(attempt, used_cookie), false)
        },
    );
    assert_eq!(received.len(), 12, "one of four bursts was not received");
    assert!(echo_seen.iter().all(Option::is_some));
    assert_eq!(attempt, 3);
    // At least the opening probe arrived while an echo already occupied TX.
    let end = received[2] + (2 * (request(0, 0).len() as u64 + 4) + 1) * R::PERIOD;
    assert!(echo_seen.iter().zip(&echo_pairs).any(|(sfd, (_, echo))| {
        let start = sfd.unwrap();
        (start..start + 2 * (echo.len() as u64 + 4) * T::PERIOD).contains(&end)
    }));
    (baseline, interleaved.try_into().unwrap())
}

#[test]
fn server_xleave_uses_confirmed_tx_sfd_under_icmp_load() {
    for (v6, signed) in [(false, false), (false, true), (true, false), (true, true)] {
        for (basic, interleaved) in [
            xleave_icmp::<Rx40a, Tx40a>(v6, signed),
            xleave_icmp::<Rx40b, Tx40b>(v6, signed),
        ] {
            assert!(basic.abs() <= 100.0, "initial classic T3 error {basic:+.1} ns");
            println!(
                "IPv{} {}: basic T3 error {basic:+.1} ns, xleave T3 errors {interleaved:?} ns",
                if v6 { 6 } else { 4 },
                if signed { "CMAC" } else { "plain" },
            );
        }
    }
}

include!("support/xleave_cases.rs");
include!("support/ntp_cmac_cases.rs");
include!("support/ntp_rfc_auth.rs");
include!("support/ntp_rfc_wire.rs");

#[test]
fn split_mii_admission_keeps_wire_rate_and_t3_for_alternating_families() {
    // At 100 Mb/s, use the board's admission path, real MII clock ratios,
    // a 12-byte IFG and no upstream traffic. frame_acts adds two idle
    // nibbles itself. Check actual spacing instead of trusting the driver.
    const COUNT: usize = 128;
    let requests = giga_requests(&[false, true], COUNT);
    let inputs: Vec<_> = requests.iter().cloned().map(|q| (q, 22)).collect();
    let mut replies = Vec::new();
    let mut worst = 0.0_f64;
    let rx = clocks::<Rx40a, Tx40a, GigaCfg<false>, DisciplinedClock>(
        &inputs, 280_000, |frame, sfd, _, _| {
            let (id, ntp) = giga_reply(frame, &requests);
            assert_eq!(id, replies.len(), "missing, reordered or duplicate reply");
            assert_eq!(ntp[1], 16);
            worst = worst.max(diff_ns(be64(&ntp[40..48]), ntp_at(sfd)).abs());
            replies.push(sfd);
            (vec![], false)
        },
    );
    assert_eq!(rx.len(), COUNT);
    assert_eq!(replies.len(), COUNT);
    for (i, request) in requests.iter().take(COUNT - 1).enumerate() {
        let wire_ticks = (request.len() as u64 + 24) * 16;
        assert_eq!(rx[i + 1] - rx[i], wire_ticks);
        assert!(replies[i + 1] - replies[i] >= wire_ticks, "short TX IFG");
    }
    let excess = (replies[COUNT - 1] - replies[0]) - (rx[COUNT - 1] - rx[0]);
    println!("{COUNT} replies at MII line rate, extra span {} ns, peak T3 error {worst:.3} ns", excess * 5);
    // Allow one change from the shorter to the longer frame and phase alignment.
    assert!(excess * 5 <= 2_000);
    assert!(worst <= 100.0);
}

#[test]
fn split_clock_preserves_distinct_off_subnet_ipv4_load_clients() {
    let clients: usize = std::env::var("NTP_LOAD_CLIENTS")
        .map_or(512, |value| value.parse().expect("invalid NTP_LOAD_CLIENTS"));
    assert!((1..=16_384).contains(&clients));
    let mut requests = giga_requests(&[false], clients);
    for (id, request) in requests.iter_mut().enumerate() {
        let source = u32::from_be_bytes([10, 77, 0, 0]) + id as u32;
        request[26..30].copy_from_slice(&source.to_be_bytes());
        request[24..26].fill(0);
        let checksum = !fold(sum16(0, &request[14..34]));
        request[24..26].copy_from_slice(&checksum.to_be_bytes());
        giga_set_udp_checksum(request);
    }

    let replies = run_giga::<GigaCfg<true>, DisciplinedClock>(
        requests.iter().map(|request| with_fcs(request)),
    );
    let mut answered = vec![false; clients];
    for (frame, _) in replies {
        // Also checks that the reply goes directly to the request's source MAC.
        let (id, ntp) = giga_reply(&frame, &requests);
        assert!(!std::mem::replace(&mut answered[id], true), "duplicate {id}");
        match ntp[1] {
            0 => assert_eq!(&ntp[12..16], b"RATE"),
            16 => {} // This bench has no upstream time source.
            stratum => panic!("unexpected stratum {stratum}"),
        }
    }
    assert!(answered.into_iter().all(|seen| seen), "one response per source");
}

#[test]
fn gigabit_split_clock_large_echo_burst_keeps_all_valid_replies() {
    let (requests, frames, expected) = giga_echo_traffic(&giga_echo_cases());
    let peak = std::cell::Cell::new(0);
    let (replies, _) = run_giga_with_drain::<GigaCfg<false>, DisciplinedClock, _>(
        frames,
        0,
        &[],
        44_000,
        |_| {},
        |core| {
            let fifo = &core.rx_path.data;
            let skip = core.rx_path.ingress.skip;
            let (write, read) = (fifo.wbin, fifo.rbin);
            let peak = &peak;
            move |tick| {
                let depth = (write.get() - read.get()).raw();
                peak.set(peak.get().max(depth));
                assert!(!skip.get().to_bool(), "unexpected RX cut at tick {tick}");
            }
        },
    );
    println!("RX FIFO peak: {} words", peak.get());
    // The byte-wide control engines previously exceeded 512 words here.
    assert!(peak.get() <= 512, "unexpected FIFO peak {}", peak.get());
    giga_check_mixed_replies(&requests, replies, expected);
}

#[test]
fn gigabit_split_clock_large_echo_burst_recovers_with_extra_spacing() {
    let (requests, frames, expected) = giga_echo_traffic(&giga_echo_cases());
    let skipped = std::cell::Cell::new(false);
    // Same frames and byte rate. Insert 40 us of idle time before each
    // of the last three large trios to let the RX backlog drain.
    let (replies, _) = run_giga_observed::<GigaCfg<false>, DisciplinedClock, _>(
        frames,
        0,
        &[(27, 5000), (30, 5000), (33, 5000)],
        |_| {},
        |core| {
            let skip = core.rx_path.ingress.skip;
            let skipped = &skipped;
            move |_| skipped.set(skipped.get() || skip.get().to_bool())
        },
    );
    assert!(!skipped.get(), "paced traffic still overran RX");
    giga_check_mixed_replies(&requests, replies, expected);
}

#[test]
fn gigabit_split_clock_ntp_t2_keeps_its_wire_spacing_during_dense_icmp() {
    let (requests, frames, _) = giga_echo_traffic(&giga_echo_cases());
    let mut wire_ns = 0;
    let mut ingress_offsets = Vec::new();
    for (index, frame) in frames.iter().enumerate() {
        if index % 3 == 1 {
            ingress_offsets.push(wire_ns);
        }
        // All frames consume wire time, including those cut at ingress.
        wire_ns += (frame.len() + 20) * 8;
    }

    // The network and TX must drain the RX buffer.
    let (replies, _) = run_giga_with_drain::<GigaCfg<false>, DisciplinedClock, _>(
        frames,
        0,
        &[],
        44_000,
        |_| {},
        |_| |_| {},
    );
    let mut stamps = vec![None; requests.len()];
    for (frame, _) in &replies {
        if matches!(kind(frame), Kind::Reply(..)) {
            let (id, payload) = giga_reply(frame, &requests);
            assert!(stamps[id].replace(be64(&payload[32..40])).is_none());
        }
    }
    let first_t2 = stamps[0].expect("missing first NTP reply");
    let mut worst = 0.0f64;
    for (id, (stamp, offset)) in stamps.into_iter().zip(&ingress_offsets).enumerate() {
        let expected = *offset - ingress_offsets[0];
        let error = diff_ns(
            stamp.expect("missing NTP reply during dense ICMP"),
            first_t2,
        ) - expected as f64;
        // Relative spacing cancels the fixed bias of the simulated PHY.
        assert!(error.abs() <= 20.5, "T2 spacing error for {id}: {error} ns");
        worst = worst.max(error.abs());
    }
    assert_eq!(ingress_offsets.len(), requests.len());
    println!("Worst relative NTP T2 spacing error under dense ICMP: {worst:.2} ns");
}

#[test]
fn gigabit_split_clock_returns_rx_stamp_credits_after_dense_icmp() {
    let mut cases = giga_echo_cases().to_vec();
    let first_followup = cases.len();
    cases.extend([(false, 47), (true, 48)]);
    let (requests, frames, expected) = giga_echo_traffic(&cases);
    let first_followup_frame = first_followup * 3;
    let burst_bytes = 128
        + frames[..first_followup_frame]
            .iter()
            .map(|frame| frame.len() as u64 + 20)
            .sum::<u64>();
    // Sample 250 us into a 280 us pause to let the full word FIFO and
    // the echo engine drain before the follow-up requests.
    let sample_tick = (burst_bytes + 31_250) * 8 / 5;
    let quiescent = std::cell::Cell::new(None);
    let (replies, _) = run_giga_observed::<GigaCfg<false>, DisciplinedClock, _>(
        frames,
        0,
        &[(first_followup_frame, 35_000)],
        |_| {},
        |core| {
            let fifo = &core.rx_path.data;
            let ingress = &core.rx_path.ingress;
            let write = fifo.wbin;
            let read = fifo.rbin;
            let pending = ingress.pend;
            let credits = ingress.cred;
            let quiescent = &quiescent;
            move |tick| {
                if tick == sample_tick {
                    quiescent.set(Some((
                        write.get() == read.get(),
                        !pending.get().to_bool(),
                        credits.get().raw(),
                    )));
                }
            }
        },
    );
    assert_eq!(
        quiescent.get(),
        Some((true, true, ntp_fpga::rx_path::STAMP_DEPTH as u128))
    );
    giga_check_mixed_replies(&requests, replies, expected);
}

include!("support/ipv4_client_delivery.rs");
include!("support/icmp4_errors.rs");
