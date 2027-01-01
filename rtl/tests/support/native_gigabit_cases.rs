// Logical 1Gb/s offered-load test. DefaultClock's simulator tick is 5 ns,
// so the PHY-facing byte models use 5 byte enables per 8 ticks (8 ns/byte).
// This validates buffering/service rate, not 125 MHz physical timing or SFD calibration.
mod wire_extension_tails {
    include!("ntp_extension_tails.rs");
}

clock!(GigaRx, 1, 0);
clock!(GigaTx, 1, 0);
#[derive(Default)]
struct GigaCfg<
    const LIMITED: bool,
    const POLLING: bool = false,
    const GLOBAL: bool = true,
    const MAC_ADDRESS: u64 = { Test::LOCAL_MAC },
>;
impl<const LIMITED: bool, const POLLING: bool, const GLOBAL: bool, const MAC_ADDRESS: u64>
    ConfigSet for GigaCfg<LIMITED, POLLING, GLOBAL, MAC_ADDRESS>
{
    const LOCAL_MAC: u64 = MAC_ADDRESS;
    const LOCAL_IP4: u32 = Test::LOCAL_IP4;
    const GATEWAY_IP4: u32 = Test::GATEWAY_IP4;
    const NETMASK4: u32 = Test::NETMASK4;
    const GATEWAY_IP6: u128 = Test::GATEWAY_IP6;
    const LOCAL_GUA: u128 = (Test::LOCAL_GUA & !0x00ff_ffff) | (MAC_ADDRESS as u128 & 0x00ff_ffff);
    const GUA_ENABLED: bool = GLOBAL && Test::GUA_ENABLED;
    const UPSTREAM: [(bool, u128, bool); 4] = if POLLING {
        CliCfg::UPSTREAM
    } else {
        [(false, 0, false); 4]
    };
    const POLL_LOG2: u8 = Test::POLL_LOG2;
    const PRECISION_LOG2: i8 = Test::PRECISION_LOG2;
    const RATE_LIMIT_PER_S: u16 = if LIMITED { Test::RATE_LIMIT_PER_S } else { 0 };
    const KOD_ENABLE: bool = LIMITED;
    const RATE_SECRET: u64 = Test::RATE_SECRET;
    const ENTROPY_SEED: u64 = Test::ENTROPY_SEED;
}
struct GigaSource {
    acts: VecDeque<Act>,
}
impl Unit<(), (Tx<FrameByte, GigaRx>, Out<Bit, GigaRx>)> for GigaSource {
    async fn run(&mut self, _: (), (raw, sfd): (Tx<FrameByte, GigaRx>, Out<Bit, GigaRx>)) {
        let (mut tick, mut previous) = (0u64, false);
        loop {
            GigaRx::rising().await;
            sfd.set(Bit::from_bool(previous));
            previous = false;
            let enable = (tick + 1) * 5 / 8 > tick * 5 / 8;
            tick += 1;
            if enable {
                let a = self.acts.pop_front().unwrap_or_default();
                previous = a.sfd;
                if let Some((b, last)) = a.byte {
                    assert!(
                        raw.ready().to_bool(),
                        "native RX stalled the PHY byte source"
                    );
                    raw.send(FrameByte::new(b, last, false));
                }
            }
        }
    }
}
struct GigaSink {
    log: Rc<RefCell<Vec<TxLog>>>,
    hold_ticks: u64,
}
impl Unit<Rx<FrameByte, GigaTx>, (Out<Bit, GigaTx>, Out<Bit, GigaTx>)> for GigaSink {
    async fn run(
        &mut self,
        inp: Rx<FrameByte, GigaTx>,
        (sfd, und): (Out<Bit, GigaTx>, Out<Bit, GigaTx>),
    ) {
        let (mut tick, mut state, mut left, mut previous, mut first, mut stamp) =
            (0u64, 0u8, 0usize, false, false, 0u64);
        let mut bytes = Vec::new();
        loop {
            GigaTx::rising().await;
            sfd.set(Bit::from_bool(previous));
            und.set(Bit::Zero);
            previous = false;
            let enable = (tick + 1) * 5 / 8 > tick * 5 / 8;
            tick += 1;
            if tick <= self.hold_ticks {
                continue;
            }
            if !enable {
                continue;
            }
            match state {
                0 => {
                    if let Some(b) = inp.recv() {
                        assert!(!b.last.to_bool() && !b.err.to_bool());
                        bytes = vec![b.data.raw() as u8];
                        state = 1;
                        left = 7;
                        first = true;
                    }
                }
                1 => {
                    left -= 1;
                    if left == 0 {
                        previous = true;
                        stamp = now();
                        state = 2;
                    }
                }
                2 => {
                    if first {
                        first = false;
                    } else {
                        let b = inp.recv().expect("native TX underrun at 1 Gb/s byte rate");
                        assert!(!b.err.to_bool());
                        bytes.push(b.data.raw() as u8);
                        if b.last.to_bool() {
                            self.log
                                .borrow_mut()
                                .push((std::mem::take(&mut bytes), stamp));
                            state = 3;
                            left = 12;
                        }
                    }
                }
                _ => {
                    left -= 1;
                    if left == 0 {
                        state = 0;
                    }
                }
            }
        }
    }
}

const GIGA_ORIGIN: u64 = 0x0102_0304_0000_0000;

fn giga_udp_offset(frame: &[u8]) -> usize {
    if frame[12..14] == [0x86, 0xdd] {
        54
    } else {
        34
    }
}

fn giga_udp_pseudo(frame: &[u8], udp: usize) -> u32 {
    let addresses = if udp == 54 {
        &frame[22..54]
    } else {
        &frame[26..34]
    };
    sum16(0, addresses) + 17 + (frame.len() - udp) as u32
}

fn giga_set_udp_checksum(frame: &mut [u8]) {
    let udp = giga_udp_offset(frame);
    let pseudo = giga_udp_pseudo(frame, udp);
    udp_csum(pseudo, &mut frame[udp..]);
}

fn giga_requests(families: &[bool], packets: usize) -> Vec<Vec<u8>> {
    let q4 = exchanges("ntp4_basic.hex").remove(0).0;
    let q6 = exchanges("ntp6_basic.hex").remove(0).0;
    let mut requests = Vec::with_capacity(packets);
    for id in 0..packets {
        let v6 = families[id % families.len()];
        let mut q = if v6 { q6.clone() } else { q4.clone() };
        let u = giga_udp_offset(&q);
        q[u + 8 + 40..u + 8 + 48].copy_from_slice(&(GIGA_ORIGIN + id as u64).to_be_bytes());
        giga_set_udp_checksum(&mut q);
        requests.push(q);
    }
    requests
}

// The caller supplies complete wire frames, including any deliberately bad FCS.
fn run_giga<C: ConfigSet, K: TestClock>(frames: impl IntoIterator<Item = Vec<u8>>) -> Vec<TxLog> {
    run_giga_with::<C, K>(frames, 0, &[], |_| {}).0
}

fn run_giga_with<C: ConfigSet, K: TestClock>(
    frames: impl IntoIterator<Item = Vec<u8>>,
    hold_tx: u64,
    idle_before: &[(usize, usize)],
    start: impl FnOnce(&mut K),
) -> (Vec<TxLog>, bool) {
    run_giga_observed::<C, K, _>(frames, hold_tx, idle_before, start, |_| |_| {})
}

fn run_giga_observed<C: ConfigSet, K: TestClock, Observe: FnMut(u64)>(
    frames: impl IntoIterator<Item = Vec<u8>>,
    hold_tx: u64,
    idle_before: &[(usize, usize)],
    start: impl FnOnce(&mut K),
    probe: impl FnOnce(&GigaCoreW<C, K>) -> Observe,
) -> (Vec<TxLog>, bool) {
    run_giga_with_drain(frames, hold_tx, idle_before, 20_000, start, probe)
}

fn run_giga_with_drain<C: ConfigSet, K: TestClock, Observe: FnMut(u64)>(
    frames: impl IntoIterator<Item = Vec<u8>>,
    hold_tx: u64,
    idle_before: &[(usize, usize)],
    drain_ticks: u64,
    start: impl FnOnce(&mut K),
    probe: impl FnOnce(&GigaCoreW<C, K>) -> Observe,
) -> (Vec<TxLog>, bool) {
    let mut acts = VecDeque::from(vec![Act::default(); 128]);
    for (id, raw) in frames.into_iter().enumerate() {
        for &(_, byte_times) in idle_before.iter().filter(|&&(before, _)| id == before) {
            acts.extend(std::iter::repeat_n(Act::default(), byte_times));
        }
        let mut pre = vec![Act::default(); 8];
        // Advance the surrogate SFD pulse enough for the existing MII-origin
        // ingress pipeline; this test deliberately does not measure timestamp error.
        pre[5].sfd = true;
        acts.extend(pre);
        for (i, &b) in raw.iter().enumerate() {
            acts.push_back(Act {
                sfd: false,
                byte: Some((b, i + 1 == raw.len())),
            });
        }
        acts.extend(vec![Act::default(); 12]);
    }
    // Drain even after the expected count so a late duplicate cannot escape.
    let budget = acts.len() as u64 * 8 / 5 + drain_ticks;
    let log = Rc::new(RefCell::new(Vec::new()));
    let mut source = GigaSource { acts };
    let mut sink = GigaSink {
        log: log.clone(),
        hold_ticks: hold_tx,
    };
    let (rt, rr) = chan::<FrameByte, GigaRx>();
    let (rs_o, rs) = signal::<Bit, GigaRx>();
    let (tt, tr) = chan::<FrameByte, GigaTx>();
    let (mute_out, mute) = signal::<Bit, GigaTx>();
    let (ts_o, ts) = signal::<Bit, GigaTx>();
    let (un_o, un) = signal::<Bit, GigaTx>();
    let mut core = GigaCoreW::<C, K>::default();
    core.clock.start();
    start(&mut core.clock);
    let mut observe = probe(&core);
    let skip = core.rx_path.ingress.skip.clone();
    let mut dropped_while_tx_held = false;
    let begin = now();
    {
        let mut sim = Running::new(join2(
            join2(source.run((), (rt, rs_o)), sink.run(tr, (ts_o, un_o))),
            crate::cosim::replay_run!(core, (rr, rs, ts, un, txhdl::comp::tie(Bit::One)), (tt, mute_out)),
        ));
        while now() - begin < budget {
            sim.step();
            assert!(!mute.get().to_bool(), "continuous accelerated TX clock");
            let tick = now() - begin;
            observe(tick);
            if tick < hold_tx {
                dropped_while_tx_held |= skip.get().to_bool();
            }
        }
    }
    (log.take(), dropped_while_tx_held)
}

fn check_rate_dates(payload: &[u8]) {
    let origin = be64(&payload[24..32]);
    let expected = if SERVER_XLEAVE {
        ((origin & !3) | 2, origin | 3)
    } else {
        (origin, origin)
    };
    assert_eq!((be64(&payload[32..40]), be64(&payload[40..48])), expected);
}

// Check the wire envelope and associate replies by Origin, allowing arbitration
// to reorder the families. Return the request index and the NTP payload.
fn giga_reply<'a>(frame: &'a [u8], requests: &[Vec<u8>]) -> (usize, &'a [u8]) {
    assert!(frame.len() >= 64);
    let body = &frame[..frame.len() - 4];
    assert_eq!(&frame[frame.len() - 4..], &crc32(body).to_le_bytes());
    let v6 = u16::from_be_bytes(body[12..14].try_into().unwrap()) == 0x86dd;
    let u = if v6 { 54 } else { 34 };
    let ntp = u + 8;
    assert_eq!(body.len(), ntp + 48);
    let id = be64(&body[ntp + 24..ntp + 32])
        .checked_sub(GIGA_ORIGIN)
        .expect("Origin below request range") as usize;
    assert!(id < requests.len(), "unexpected Origin index {id}");
    let request = &requests[id];
    assert_eq!(&body[12..14], &request[12..14]);
    assert_eq!(&body[..6], &request[6..12]);
    assert_eq!(&body[6..12], &request[..6]);
    assert_eq!(&body[u..u + 2], &request[u + 2..u + 4]);
    assert_eq!(&body[u + 2..u + 4], &request[u..u + 2]);
    let udp_len = (body.len() - u) as u16;
    assert_eq!(&body[u + 4..u + 6], &udp_len.to_be_bytes());
    // This bench starts unsynchronised. LI is the local alarm, VN is
    // echoed from the request and the server always sends mode 4.
    assert_eq!(body[ntp], 0xc4 | (request[ntp] & 0x38));
    assert_eq!(body[ntp + 2], request[ntp + 2], "Poll must be echoed");
    assert_eq!(body[ntp + 3], Test::PRECISION_LOG2 as u8);
    let ps = if v6 {
        assert_eq!(&body[18..20], &udp_len.to_be_bytes());
        assert_eq!(body[20], 17);
        assert_eq!(&body[22..38], &request[38..54]);
        assert_eq!(&body[38..54], &request[22..38]);
        sum16(0, &body[22..54])
    } else {
        assert_eq!(&body[16..18], &(20 + udp_len).to_be_bytes());
        assert_eq!(body[23], 17);
        assert_eq!(&body[26..30], &request[30..34]);
        assert_eq!(&body[30..34], &request[26..30]);
        assert_eq!(fold(sum16(0, &body[14..34])), 0xffff);
        sum16(0, &body[26..34])
    };
    assert_eq!(
        fold(sum16(ps + 17 + u32::from(udp_len), &body[u..])),
        0xffff,
        "UDP checksum"
    );
    (id, &body[ntp..])
}

fn giga_offered_load(families: &[bool], packets: usize) {
    let packets: usize = std::env::var("NATIVE32_STRESS_PACKETS")
        .ok()
        .map(|s| s.parse().unwrap())
        .unwrap_or(packets);
    let requests = giga_requests(families, packets);
    let wire_octets = requests.iter().map(|q| q.len() + 24).sum::<usize>();
    let got = run_giga::<GigaCfg<false>, DisciplinedClock>(requests.iter().map(|q| with_fcs(q)));
    assert_eq!(
        got.len(),
        packets,
        "every offered request must yield a reply without FIFO loss"
    );
    let mut ids = Vec::new();
    for (frame, _) in got.iter() {
        let (id, ntp) = giga_reply(frame, &requests);
        assert_eq!(ntp[1], 16);
        ids.push(id);
    }
    ids.sort_unstable();
    assert_eq!(
        ids,
        (0..packets).collect::<Vec<_>>(),
        "no duplicate or missing Origin nonce"
    );
    check_giga_rate(&got);
    println!(
        "Native complete path: {packets} replies, {wire_octets} wire octets offered at 1 Gb/s"
    );
}

fn check_giga_rate(got: &[TxLog]) {
    let elapsed = got.last().unwrap().1 - got.first().unwrap().1;
    let ideal_ns = got[..got.len() - 1]
        .iter()
        .map(|(f, _)| (f.len() + 20) as u64 * 8)
        .sum::<u64>();
    // At most two frames of startup/phase alignment slack, independent of
    // burst length. A per-packet deficit would exceed this bound or lose frames.
    assert!(
        elapsed * 5 <= ideal_ns + 2200,
        "output does not sustain the offered gigabit rate: {}ns vs ideal{ideal_ns}ns",
        elapsed * 5
    );
    println!(
        "Elapsed {} ns between output SFDs, ideal {ideal_ns} ns",
        elapsed * 5
    );
}
#[test]
fn gigabit_offered_load_ipv4_minimum_ntp() {
    giga_offered_load(&[false], 512);
}
#[test]
fn gigabit_offered_load_ipv6_ntp() {
    giga_offered_load(&[true], 256);
}
#[test]
fn gigabit_offered_load_mixed_families() {
    giga_offered_load(&[false, true], 512);
}

#[test]
fn gigabit_recovers_after_corrupt_frames() {
    // Each bad frame is followed immediately by a good one of the other family.
    let requests = giga_requests(&[false, true, true, false], 192);
    let frames = requests.iter().enumerate().map(|(id, q)| {
        let mut bad = q.clone();
        match id % 12 {
            0 | 2 => {
                let mut raw = with_fcs(q);
                *raw.last_mut().unwrap() ^= 1;
                return raw;
            }
            // Corrupt UDP payload but preserve the Origin and rebuild the FCS.
            4 | 6 => bad[q.len() - 48 + 12] ^= 1,
            8 => bad[14 + 10] ^= 1,            // IPv4 header checksum
            10 => bad[54 + 6..54 + 8].fill(0), // UDP checksum required on IPv6
            _ => {}
        }
        with_fcs(&bad)
    });
    let got = run_giga::<GigaCfg<false>, DisciplinedClock>(frames);
    let mut ids = Vec::new();
    for (frame, _) in &got {
        let (id, ntp) = giga_reply(frame, &requests);
        assert_eq!(ntp[1], 16);
        ids.push(id);
    }
    ids.sort_unstable();
    assert_eq!(ids, (1..requests.len()).step_by(2).collect::<Vec<_>>());
}

// Unlike Ethernet padding, NTP extension bytes are part of both IP and UDP.
fn giga_add_payload(frame: &mut Vec<u8>, extension: &[u8]) {
    frame.extend_from_slice(extension);
    giga_update_lengths(frame);
}

fn giga_update_lengths(frame: &mut [u8]) {
    let udp = giga_udp_offset(frame);
    let udp_len = (frame.len() - udp) as u16;
    frame[udp + 4..udp + 6].copy_from_slice(&udp_len.to_be_bytes());
    if udp == 54 {
        frame[18..20].copy_from_slice(&udp_len.to_be_bytes());
    } else {
        frame[16..18].copy_from_slice(&(udp_len + 20).to_be_bytes());
        frame[24..26].fill(0);
        let ip_check = !fold(sum16(0, &frame[14..34]));
        frame[24..26].copy_from_slice(&ip_check.to_be_bytes());
    }
    giga_set_udp_checksum(frame);
}

#[test]
fn gigabit_ntp_mode_and_version_matrix() {
    let mut requests = giga_requests(&[false, true], 4 * 8 * 8 * 2);
    let mut expected = Vec::new();
    for (id, request) in requests.iter_mut().enumerate() {
        let mode = (id / 2 % 8) as u8;
        let version = (id / 16 % 8) as u8;
        let leap = (id / 128) as u8;
        let ntp = giga_udp_offset(request) + 8;
        request[ntp] = (leap << 6) | (version << 3) | mode;
        // Include negative Poll exponents and the signed byte boundaries.
        request[ntp + 2] = [0x80, 0xff, 0, 0x7f][leap as usize];
        giga_set_udp_checksum(request);
        if mode == 3 && matches!(version, 3 | 4) {
            expected.push(id);
        }
    }
    let frames = requests.iter().map(|q| with_fcs(q)).collect();
    giga_expect_reply_ids(&requests, frames, expected);
}

#[test]
fn gigabit_short_ntp_payloads_do_not_consume_the_next_request() {
    const SHORT_LENGTHS: usize = 47;
    let mut requests = giga_requests(&[false, true, true, false], 4 * SHORT_LENGTHS);
    let mut frames = Vec::new();
    for (id, request) in requests.iter_mut().enumerate() {
        let ntp = giga_udp_offset(request) + 8;
        if id % 2 == 0 {
            request.truncate(ntp + 1 + id / 4);
            // Even short mode-4 packets must be drained by the client.
            request[ntp] = if id / 4 % 2 == 0 { 0x23 } else { 0x24 };
        } else {
            request[ntp] = if id % 4 == 1 { 0x1b } else { 0x23 };
        }
        giga_update_lengths(request);
        let mut wire = request.clone();
        wire.resize(wire.len().max(60), 0);
        frames.push(with_fcs(&wire));
    }
    giga_expect_reply_ids(&requests, frames, (1..requests.len()).step_by(2).collect());
}

#[test]
fn gigabit_rejected_ntp_requests_leave_the_full_rate_allowance() {
    const INVALID_PAIRS: usize = 32;
    const VALID_PAIRS: usize = 64;
    let mut requests = giga_requests(&[false, true], 2 * (INVALID_PAIRS + VALID_PAIRS));
    for (id, request) in requests.iter_mut().enumerate() {
        let udp = giga_udp_offset(request);
        let ntp = udp + 8;
        if id / 2 < INVALID_PAIRS {
            match id / 2 % 10 {
                0..=5 => {
                    let port = [0u16, 7, 13, 17, 19, 37][id / 2 % 10];
                    request[udp..udp + 2].copy_from_slice(&port.to_be_bytes());
                }
                6 => request[ntp] = 0x24, // Mode 4 is for the upstream client.
                7 => request[ntp] = 0x13, // Unsupported version 2.
                8 => request.truncate(ntp + 47),
                _ => request[ntp] = 0x26, // Control message.
            }
        } else {
            request[ntp] = if id / 2 % 2 == 0 { 0x1b } else { 0x23 };
        }
        giga_update_lengths(request);
    }
    let got = run_giga::<GigaCfg<true>, DisciplinedClock>(requests.iter().map(|q| with_fcs(q)));
    let mut seen = vec![false; requests.len()];
    let mut kod = [0; 2];
    for (frame, _) in &got {
        let (id, payload) = giga_reply(frame, &requests);
        assert!(id / 2 >= INVALID_PAIRS, "reply to invalid request {id}");
        assert!(
            !std::mem::replace(&mut seen[id], true),
            "duplicate reply {id}"
        );
        let index = id / 2 - INVALID_PAIRS;
        match payload[1] {
            16 => {}
            0 => {
                assert!(index >= Test::RATE_LIMIT_PER_S as usize, "early KoD {id}");
                assert_eq!(&payload[12..16], b"RATE");
                assert_eq!(&payload[16..24], &[0; 8]);
                check_rate_dates(payload);
                kod[id % 2] += 1;
            }
            other => panic!("unexpected stratum {other} for reply {id}"),
        }
    }
    assert!(seen[2 * INVALID_PAIRS..].iter().all(|&reply| reply));
    // The production configuration intentionally permits some replies
    // past the limit. Still require RATE in both IP families.
    assert!(kod.into_iter().all(|count| count >= 32), "KoDs: {kod:?}");
}

fn giga_check_reply_ids(requests: &[Vec<u8>], replies: &[TxLog], expected: Vec<usize>) {
    let mut ids = Vec::new();
    for (frame, _) in replies {
        let (id, ntp) = giga_reply(frame, requests);
        assert_eq!(ntp[1], 16, "stratum for request {id}");
        ids.push(id);
    }
    ids.sort_unstable();
    assert_eq!(ids, expected);
}

fn giga_expect_reply_ids(requests: &[Vec<u8>], frames: Vec<Vec<u8>>, expected: Vec<usize>) {
    let replies = run_giga::<GigaCfg<false>, DisciplinedClock>(frames);
    giga_check_reply_ids(requests, &replies, expected);
}

// Quote the original IPv4 header, including all options and its checksum,
// then exactly eight payload bytes. Exclude Ethernet padding and FCS.
fn giga_icmp4_error(request: &[u8], ty: u8, code: u8, pointer: u8) -> Vec<u8> {
    let ihl = usize::from(request[14] & 15) * 4;
    let mut msg = vec![ty, code, 0, 0, pointer, 0, 0, 0];
    msg.extend_from_slice(&request[14..14 + ihl + 8]);
    let checksum = !fold(sum16(0, &msg));
    msg[2..4].copy_from_slice(&checksum.to_be_bytes());
    let mut ip = ip4_hdr(be32(&request[30..34]), be32(&request[26..30]), 1, msg.len());
    ip.extend_from_slice(&msg);
    eth(be64(&request[6..12]), be64(&request[..6]), 0x0800, &ip)
}

fn giga_expect_reply_ids_and_ipv4_error(
    requests: &[Vec<u8>],
    frames: Vec<Vec<u8>>,
    expected: Vec<usize>,
    first_error: Vec<u8>,
) {
    let replies = run_giga::<GigaCfg<false>, DisciplinedClock>(frames);
    let (ntp, errors): (Vec<_>, Vec<_>) = replies.into_iter()
        .partition(|(frame, _)| matches!(kind(frame), Kind::Reply(..)));
    giga_check_reply_ids(requests, &ntp, expected);
    // Both bursts fit inside one error interval on the split top.
    assert_eq!(errors.len(), usize::from(ICMP4_ERRORS));
    if ICMP4_ERRORS {
        same(&errors[0].0, &first_error, "ICMPv4 error");
    }
}

#[test]
fn rfc7822_s3_gigabit_server_recovers_after_each_malformed_unsigned_tail() {
    let cases = wire_extension_tails::cases();
    let mut requests = giga_requests(&[false, false, true, true], cases.len() * 4);
    let mut expected = Vec::new();
    for (case, (_, tail)) in cases.iter().enumerate() {
        for family in 0..2 {
            let extended = 4 * case + 2 * family;
            giga_add_payload(&mut requests[extended], tail);
            if wire_extension_tails::valid(tail) {
                expected.push(extended);
            }
            // Follow every extended request with an ordinary one in the
            // same family, without resetting or draining the receive path.
            expected.push(extended + 1);
        }
    }
    let frames = requests.iter().map(|request| with_fcs(request)).collect();
    giga_expect_reply_ids(&requests, frames, expected);
}

#[test]
fn gigabit_ntp_payload_tails_and_ethernet_padding() {
    // Cover every byte lane in the final word, plus a full-size IP packet.
    // Ethernet padding is outside both declared lengths and the UDP checksum.
    let mut requests = giga_requests(&[false, true], 72);
    let mut frames = Vec::new();
    let mut expected = Vec::new();
    for (id, request) in requests.iter_mut().enumerate() {
        let length_case = id / 2 % 9;
        if length_case == 8 {
            let extra = if id % 2 == 0 { 1424 } else { 1404 };
            let mut field = vec![0xa7; extra];
            field[..2].copy_from_slice(&[0xf9, 0]);
            field[2..4].copy_from_slice(&(extra as u16).to_be_bytes());
            giga_add_payload(request, &field);
            assert_eq!(request.len(), 1514);
            frames.push(with_fcs(request));
            expected.push(id);
        } else {
            giga_add_payload(request, &vec![0xa7; length_case]);
            let mut padded = request.clone();
            padded.extend(std::iter::repeat_n(0xd3, id / 18));
            frames.push(with_fcs(&padded));
            if length_case == 0 { expected.push(id); }
        }
    }
    giga_expect_reply_ids(&requests, frames, expected);
}

#[test]
fn gigabit_rejects_truncated_payloads_and_inconsistent_udp_lengths() {
    // Every malformed frame is immediately followed by a valid one.
    let mut requests = giga_requests(&[false, true, true, false], 64);
    let mut frames = Vec::new();
    for (id, request) in requests.iter_mut().enumerate() {
        let mut field = [0xb3; 28];
        field[..4].copy_from_slice(&[0xf9, 0, 0, 28]);
        giga_add_payload(request, &field);
        let mut wire = request.clone();
        let udp = giga_udp_offset(request);
        match id % 8 {
            0 | 2 => wire.truncate(wire.len() - (1 + id / 8)),
            4 | 6 => {
                let len = (wire.len() - udp) as u16;
                let malformed_len = if id / 8 % 2 == 0 { len - 1 } else { len + 1 };
                wire[udp + 4..udp + 6].copy_from_slice(&malformed_len.to_be_bytes());
                let mut declared = wire[udp..].to_vec();
                declared.resize(malformed_len as usize, 0);
                let pseudo =
                    giga_udp_pseudo(&wire, udp) - u32::from(len) + u32::from(malformed_len);
                udp_csum(pseudo, &mut declared);
                wire[udp + 6..udp + 8].copy_from_slice(&declared[6..8]);
            }
            _ => {}
        }
        frames.push(with_fcs(&wire));
    }
    giga_expect_reply_ids(&requests, frames, (1..requests.len()).step_by(2).collect());
}

#[test]
fn gigabit_distinguishes_computed_zero_udp_checksum_from_absent_checksum() {
    let mut requests = giga_requests(&[false, true], 32);
    let mut frames = Vec::new();
    let mut expected = Vec::new();
    for (id, request) in requests.iter_mut().enumerate() {
        let udp = giga_udp_offset(request);
        let mut field = [0; 28];
        field[..4].copy_from_slice(&[0xf9, 0, 0, 28]);
        giga_add_payload(request, &field);
        request[udp + 6..udp + 8].fill(0);
        let correction = !fold(sum16(giga_udp_pseudo(request, udp), &request[udp..]));
        let tail = request.len() - 2;
        request[tail..].copy_from_slice(&correction.to_be_bytes());
        assert_eq!(
            fold(sum16(giga_udp_pseudo(request, udp), &request[udp..])),
            0xffff
        );
        giga_set_udp_checksum(request);
        assert_eq!(&request[udp + 6..udp + 8], &[0xff; 2]);

        let absent = id % 4 >= 2;
        if absent {
            request[udp + 6..udp + 8].fill(0);
        }
        if !absent || udp == 34 {
            expected.push(id);
        }
        frames.push(with_fcs(request));
    }
    giga_expect_reply_ids(&requests, frames, expected);
}

#[test]
fn gigabit_interleaves_arp_ndp_and_echo_with_ntp() {
    let mut control: Vec<_> = [
        "arp_request_reply.hex",
        "ndp_ns_na.hex",
        "ping4.hex",
        "ping6.hex",
    ]
    .into_iter()
    .flat_map(exchanges)
    .collect();
    let (mut invalid_ns, expected) = exchanges("neg_ndp_hoplimit.hex").pop().unwrap();
    assert!(expected.is_empty());
    // Give the invalid solicitation a distinct sender and a valid ICMP
    // checksum, so a response to it cannot match the valid NS vector.
    invalid_ns[11] ^= 0x40;
    invalid_ns[85] ^= 0x40;
    invalid_ns[56..58].fill(0);
    let pseudo = sum16(0, &invalid_ns[22..54]) + 58 + (invalid_ns.len() - 54) as u32;
    let checksum = !fold(sum16(pseudo, &invalid_ns[54..]));
    invalid_ns[56..58].copy_from_slice(&checksum.to_be_bytes());
    control.push((invalid_ns, expected));
    let requests = giga_requests(&[false, true], 4 * control.len());
    let mut frames = Vec::new();
    let mut expected_control = Vec::new();
    for (group, (request, replies)) in control.into_iter().enumerate() {
        let ntp = &requests[4 * group..4 * group + 4];
        frames.extend(ntp[..2].iter().map(|q| with_fcs(q)));
        frames.push(with_fcs(&request));
        frames.extend(ntp[2..].iter().map(|q| with_fcs(q)));
        expected_control.extend(replies);
    }

    let replies = run_giga::<GigaCfg<false>, DisciplinedClock>(frames);
    giga_check_mixed_replies(&requests, replies, expected_control);
}

fn giga_check_mixed_replies(
    requests: &[Vec<u8>],
    replies: Vec<TxLog>,
    mut expected_control: Vec<Vec<u8>>,
) {
    for frame in &mut expected_control {
        frame.resize(frame.len().max(60), 0);
    }
    let mut ntp_ids = Vec::new();
    let mut actual_control = Vec::new();
    for (frame, _) in replies {
        if matches!(kind(&frame), Kind::Reply(..)) {
            let (id, ntp) = giga_reply(&frame, requests);
            assert_eq!(ntp[1], 16);
            ntp_ids.push(id);
        } else {
            actual_control.push(body(&frame, frame.len() - 4, "control reply"));
        }
    }
    ntp_ids.sort_unstable();
    assert_eq!(ntp_ids, (0..requests.len()).collect::<Vec<_>>());
    actual_control.sort_unstable();
    expected_control.sort_unstable();
    assert_eq!(
        actual_control.len(),
        expected_control.len(),
        "control reply count"
    );
    for (index, (got, want)) in actual_control.iter().zip(&expected_control).enumerate() {
        assert_eq!(
            got.len(),
            want.len(),
            "length of sorted control reply {index}"
        );
        let diff = got.iter().zip(want).position(|(a, b)| a != b);
        assert_eq!(
            diff, None,
            "first differing byte of sorted control reply {index}"
        );
    }
}

fn giga_ns(target: u128, source: u128, dest: u128, dest_mac: u64, options: &[u8]) -> Vec<u8> {
    let mut payload = vec![135, 0, 0, 0, 0, 0, 0, 0];
    payload.extend_from_slice(&target.to_be_bytes());
    payload.extend_from_slice(options);
    icmp6_frame(dest_mac, UP6_MAC, source, dest, payload)
}

fn giga_solicited_mac(target: u128) -> u64 {
    0x3333_ff00_0000 | (target & 0x00ff_ffff) as u64
}

fn giga_na(target: u128, dest: u128, dest_mac: u64, solicited: bool) -> Vec<u8> {
    let flags = if solicited { 0x60 } else { 0x20 };
    let mut payload = vec![136, 0, 0, 0, flags, 0, 0, 0];
    payload.extend_from_slice(&target.to_be_bytes());
    payload.extend_from_slice(&[2, 1]);
    payload.extend_from_slice(&mac6(MAC));
    icmp6_frame(dest_mac, MAC, target, dest, payload)
}

#[test]
fn gigabit_duplicate_address_detection_uses_unsolicited_multicast_reply() {
    const ALL_NODES: u128 = 0xff02_0000_0000_0000_0000_0000_0000_0001;
    let targets = [LL, Test::LOCAL_GUA];
    let requests = giga_requests(&[false, true], 8);
    let mut frames = Vec::new();
    let mut expected = Vec::new();
    for (index, target) in targets.into_iter().enumerate() {
        let dest = sn_addr(target);
        let dest_mac = giga_solicited_mac(target);
        let option = [1, 1, 0x02, 0, 0, 0, 0x06, 0x99];
        let probes = [
            giga_ns(target, 0, dest, dest_mac, &[]),
            giga_ns(target, 0, dest, dest_mac, &option), // DAD cannot carry SLLA
            giga_ns(target, 0, target, MAC, &[]),        // DAD requires multicast
            giga_ns(target, 0, dest, dest_mac ^ 0x20, &[]),
        ];
        for (probe, ntp) in probes.iter().zip(&requests[index * 4..index * 4 + 4]) {
            frames.push(with_fcs(probe));
            frames.push(with_fcs(ntp));
        }
        expected.push(giga_na(target, ALL_NODES, 0x3333_0000_0001, false));
    }
    let replies = run_giga::<GigaCfg<false>, DisciplinedClock>(frames);
    giga_check_mixed_replies(&requests, replies, expected);
}

fn check_ethernet_link_local_service<const MAC_ADDRESS: u64>(address: u128) {
    // The alternate address keeps the same solicited-node group but uses
    // the opposite U/L bit. The IPv6 destination must still match in full.
    let alternate = address ^ (1u128 << 57);
    let requests: Vec<_> = [alternate, address, alternate, address]
        .into_iter()
        .enumerate()
        .map(|(index, dst)| {
            let payload = build_request(6, PREC, GIGA_ORIGIN + index as u64);
            udp6_frame(MAC_ADDRESS, UP6_MAC, UP6, dst, 40000, 123, &payload)
        })
        .collect();
    let frames = requests.iter().map(|request| with_fcs(request));
    let replies = run_giga::<GigaCfg<false, false, false, MAC_ADDRESS>, DisciplinedClock>(frames);
    giga_check_reply_ids(&requests, &replies, vec![1, 3]);
}

#[test]
fn rfc2464_s5_modified_eui64_is_the_link_local_ntp_destination() {
    check_ethernet_link_local_service::<0x00_11_22_33_44_55>(
        0xfe80_0000_0000_0000_0211_22ff_fe33_4455,
    );
    check_ethernet_link_local_service::<0x02_11_22_33_44_55>(
        0xfe80_0000_0000_0000_0011_22ff_fe33_4455,
    );
}

#[test]
fn rfc4862_s5_4_3_duplicate_address_probe_matches_the_full_configured_address() {
    const ALL_NODES: u128 = 0xff02_0000_0000_0000_0000_0000_0000_0001;
    const ALL_NODES_MAC: u64 = 0x3333_0000_0001;
    let global = Test::LOCAL_GUA;
    let foreign = global ^ (1u128 << 40);
    assert_eq!(sn_addr(foreign), sn_addr(LL));
    assert_eq!(giga_solicited_mac(foreign), giga_solicited_mac(LL));
    let targets = [foreign, global, LL, foreign, LL, global];
    let requests: Vec<_> = (0..targets.len())
        .map(|index| {
            let payload = build_request(6, PREC, GIGA_ORIGIN + index as u64);
            udp6_frame(MAC, UP6_MAC, UP6, LL, 40000, 123, &payload)
        })
        .collect();
    let mut frames = Vec::new();
    for (target, ordinary) in targets.into_iter().zip(&requests) {
        let probe = giga_ns(target, 0, sn_addr(target), giga_solicited_mac(target), &[]);
        frames.extend([with_fcs(&probe), with_fcs(ordinary)]);
    }

    let link_reply = giga_na(LL, ALL_NODES, ALL_NODES_MAC, false);
    let global_reply = giga_na(global, ALL_NODES, ALL_NODES_MAC, false);
    let enabled = run_giga::<GigaCfg<false>, DisciplinedClock>(frames.clone());
    giga_check_mixed_replies(
        &requests,
        enabled,
        vec![link_reply.clone(), global_reply.clone(), link_reply.clone(), global_reply],
    );
    let disabled = run_giga::<GigaCfg<false, false, false>, DisciplinedClock>(frames);
    giga_check_mixed_replies(&requests, disabled, vec![link_reply.clone(), link_reply]);
}

#[test]
fn gigabit_ndp_option_rejections_recover_before_the_next_solicitation() {
    let mut slla = vec![1, 1];
    slla.extend_from_slice(&mac6(UP6_MAC));
    let mut duplicate = slla.clone();
    duplicate.extend_from_slice(&slla);
    let options = [
        vec![1, 0, 0, 0, 0, 0, 0, 0],
        duplicate,
        slla[..7].to_vec(),
        vec![99, 2, 0, 0, 0, 0, 0, 0],
    ];
    let mut frames = Vec::new();
    let mut expected = Vec::new();
    for (index, invalid) in options.iter().enumerate() {
        let src = UP6 + index as u128 + 1;
        let dest = sn_addr(LL);
        let dest_mac = giga_solicited_mac(LL);
        frames.push(with_fcs(&giga_ns(LL, src, dest, dest_mac, invalid)));
        // A well-formed unknown option is skipped, including when it comes
        // before SLLA. Give this solicitation a distinct IPv6 source.
        let mut valid = vec![99, 1, 1, 2, 3, 4, 5, 6];
        valid.extend_from_slice(&slla);
        let src = src + 0x10;
        frames.push(with_fcs(&giga_ns(LL, src, dest, dest_mac, &valid)));
        expected.push(giga_na(LL, src, UP6_MAC, true));
    }
    let replies = run_giga::<GigaCfg<false>, DisciplinedClock>(frames);
    giga_check_mixed_replies(&[], replies, expected);
}

fn giga_echo_pair(v6: bool, len: usize, seq: u16) -> (Vec<u8>, Vec<u8>) {
    let make = |reply: bool| {
        let mut message = vec![
            if v6 {
                128 + u8::from(reply)
            } else if reply {
                0
            } else {
                8
            },
            0,
            0,
            0,
            0x12,
            0x34,
        ];
        message.extend_from_slice(&seq.to_be_bytes());
        message.extend((0..len).map(|i| (i * 73 + usize::from(seq)) as u8));
        let peer_mac = if v6 { UP6_MAC } else { UP4_MAC };
        let (dst_mac, src_mac) = if reply {
            (peer_mac, MAC)
        } else {
            (MAC, peer_mac)
        };
        if v6 {
            let (src, dst) = if reply { (LL, UP6) } else { (UP6, LL) };
            let mut frame = icmp6_frame(dst_mac, src_mac, src, dst, message);
            frame[21] = 64;
            frame
        } else {
            let (src, dst) = if reply { (IP4, UP4) } else { (UP4, IP4) };
            let checksum = !fold(sum16(0, &message));
            message[2..4].copy_from_slice(&checksum.to_be_bytes());
            let mut ip = ip4_hdr(src, dst, 1, message.len());
            ip.extend_from_slice(&message);
            eth(dst_mac, src_mac, 0x0800, &ip)
        }
    };
    (make(false), make(true))
}

#[test]
fn rfc4443_s3_1_closed_ipv6_udp_port_returns_port_unreachable() {
    const IPV6_MIN_MTU: usize = 1280;
    const MAX_QUOTE: usize = IPV6_MIN_MTU - 40 - 8;
    const GLOBAL_PEER: u128 = 0x2001_0db8_0001_0000_0000_0000_0000_0035;
    let observed = [
        (UP6, LL, 0, false),                  // UDP header with no application data
        (UP6, LL, 1, false),
        (UP6, LL, 2, false),
        (UP6, LL, 3, false),
        (UP6, LL, 48, false),                  // Complete invocation fits in the quote
        (GLOBAL_PEER, Test::LOCAL_GUA, 1400, false), // Truncated at the IPv6 minimum MTU
        (UP6, LL, 3, true),                    // Preserve the atomic fragment header
        (GLOBAL_PEER, Test::LOCAL_GUA, 1400, true),
    ].map(|(remote, local, payload_len, atomic)| {
        let requests = giga_requests(&[true], 1);
        let payload: Vec<_> = (0..payload_len).map(|i| (37 * i + i / 256) as u8).collect();
        let mut closed_port = udp6_frame(MAC, UP6_MAC, remote, local, 53535, 124, &payload);
        // Preserve the actual invoking header, including these mutable fields.
        closed_port[14..18].copy_from_slice(&0x6ab1_2345u32.to_be_bytes());
        closed_port[21] = 17;
        if atomic {
            let end = closed_port.len() - 54;
            closed_port = giga_ipv6_fragment(&closed_port, 0, end, false);
            closed_port.truncate(closed_port.len() - 4);
            // Reserved fields are ignored for admission but must survive the
            // exact quote, including the two bits alongside the M flag.
            closed_port[55] = 0xa5;
            closed_port[57] |= 0x06;
        }

        let frames = [with_fcs(&closed_port), with_fcs(&requests[0])];
        let replies = run_giga::<GigaCfg<false>, DisciplinedClock>(frames);
        let (ntp, errors): (Vec<_>, Vec<_>) = replies
            .into_iter()
            .partition(|(frame, _)| matches!(kind(frame), Kind::Reply(..)));
        giga_check_reply_ids(&requests, &ntp, vec![0]);

        if let [(frame, _)] = errors.as_slice() {
            let quote = &closed_port[14..closed_port.len().min(14 + MAX_QUOTE)];
            let reply = body(frame, 54 + 8 + quote.len(), "ICMPv6 Port Unreachable");
            assert_eq!(&reply[..6], &mac6(UP6_MAC));
            assert_eq!(&reply[12..14], &0x86ddu16.to_be_bytes());
            assert_eq!(&reply[18..20], &((8 + quote.len()) as u16).to_be_bytes());
            assert_eq!(reply[20], 58);
            assert_eq!(&reply[22..38], &local.to_be_bytes());
            assert_eq!(&reply[38..54], &remote.to_be_bytes());
            assert_eq!(&reply[54..56], &[1, 4]);
            assert_eq!(&reply[58..62], &[0; 4]);
            assert_eq!(&reply[62..], quote);
            assert_eq!(fold(sum16(pseudo6(local, remote, 58, 8 + quote.len()), &reply[54..])), 0xffff);
        }
        errors.len()
    });
    assert_eq!(observed, [1; 8], "ICMPv6 Port Unreachable reply count by UDP payload size");
}

#[test]
fn gigabit_icmp6_error_echo_and_nd_keep_their_own_headers_during_tx_stalls() {
    let remote = 0x2001_0db8_1200_3456_7800_90ab_cdef_5432;
    let peer_mac = 0x0200_0000_0042;
    let requests = giga_requests(&[true, false], 4);
    let (echo, reply) = giga_echo_pair(true, 255, 0xabcd);
    let mut option = vec![1, 1];
    option.extend_from_slice(&mac6(UP6_MAC));
    let ns = giga_ns(LL, UP6, sn_addr(LL), giga_solicited_mac(LL), &option);
    let na = giga_na(LL, UP6, UP6_MAC, true);
    for (first, size) in [(true, 119), (false, 1201)] {
        let payload: Vec<_> = (0..size).map(|i| (i * 43) as u8).collect();
        let closed = udp6_frame(MAC, peer_mac, remote, Test::LOCAL_GUA, 12345, 99, &payload);
        let mut msg = vec![1, 4, 0, 0, 0, 0, 0, 0];
        msg.extend_from_slice(&closed[14..closed.len().min(14 + 1232)]);
        let mut error = icmp6_frame(peer_mac, MAC, Test::LOCAL_GUA, remote, msg);
        error[21] = 64;

        let (a, b) = if first { (&closed, &echo) } else { (&echo, &closed) };
        let frames = [a, &requests[0], b, &requests[1], &ns, &requests[2], &requests[3]];
        let (replies, dropped) = run_giga_with::<GigaCfg<false>, DisciplinedClock>(
            frames.map(|q| with_fcs(q)), 5000, &[], |_| {},
        );
        assert!(!dropped);
        giga_check_mixed_replies(&requests, replies, vec![reply.clone(), error, na.clone()]);
    }
}

#[test]
fn rfc4443_s2_4_closed_udp_errors_require_valid_input_and_are_rate_limited() {
    let requests = giga_requests(&[true], 2);
    let valid = udp6_frame(MAC, UP6_MAC, UP6, LL, 53535, 124, &[1, 2, 3, 4, 5]);
    let mut bad_checksum = valid.clone();
    *bad_checksum.last_mut().unwrap() ^= 1;
    let mut zero_checksum = valid.clone();
    zero_checksum[60..62].fill(0);
    let mut wrong_length = valid.clone();
    wrong_length[58..60].copy_from_slice(&12u16.to_be_bytes());
    giga_set_udp_checksum(&mut wrong_length);
    let unspecified = udp6_frame(MAC, UP6_MAC, 0, LL, 53535, 124, &[1,2,3,4]);
    let multicast = udp6_frame(0x333300000001, UP6_MAC, UP6, 0xff020000000000000000000000000001u128, 53535, 124, &[1,2,3,4]);
    let partial = giga_ipv6_fragment(&valid, 0, 8, true);
    let mut bad_fcs = with_fcs(&valid);
    *bad_fcs.last_mut().unwrap() ^= 1;
    let second = udp6_frame(MAC, UP6_MAC, UP6, LL, 53535, 125, &[9, 8, 7, 6]);
    let frames = [
        with_fcs(&bad_checksum), with_fcs(&zero_checksum), with_fcs(&wrong_length),
        with_fcs(&unspecified), with_fcs(&multicast), partial, bad_fcs, with_fcs(&valid),
        with_fcs(&requests[0]), with_fcs(&second), with_fcs(&requests[1]),
    ];
    let replies = run_giga::<GigaCfg<false>, DisciplinedClock>(frames);
    let (ntp, errors): (Vec<_>, Vec<_>) = replies.into_iter()
        .partition(|(frame, _)| matches!(kind(frame), Kind::Reply(..)));
    giga_check_reply_ids(&requests, &ntp, vec![0, 1]);
    assert_eq!(errors.len(), 1);
    let packet = body(&errors[0].0, 62 + valid.len() - 14, "rate-limited ICMPv6");
    assert_eq!(&packet[54..56], &[1, 4]);
    assert_eq!(&packet[62..], &valid[14..]);
}

#[test]
fn rfc4443_s4_2_echo_reply_matches_the_address_and_data_while_serving_ntp() {
    const GLOBAL_PEER: u128 = 0x2001_0db8_0001_0000_0000_0000_0000_0035;
    const ROUTER_MAC: u64 = 0x0200_0000_0042;
    let lengths = [0, 1, 2, 3, 7, 31, 64, 127];
    let requests = giga_requests(&[false, true], lengths.len());
    let mut frames = Vec::new();
    let mut expected = Vec::new();
    for (id, (length, ntp)) in lengths.into_iter().zip(&requests).enumerate() {
        let (local, remote, sender_mac) = if id % 2 == 0 {
            (LL, UP6, UP6_MAC)
        } else {
            (Test::LOCAL_GUA, GLOBAL_PEER, ROUTER_MAC)
        };
        let mut message = vec![128, 0, 0, 0, 0x52, 0x12, 0, id as u8];
        message.extend((0..length).map(|byte| (byte * 73 + id) as u8));
        let mut invalid_code = message.clone();
        invalid_code[1] = 1;
        let invalid = icmp6_frame(MAC, sender_mac, remote, local, invalid_code);
        let query = icmp6_frame(MAC, sender_mac, remote, local, message.clone());
        frames.extend([with_fcs(&invalid), with_fcs(ntp), with_fcs(&query)]);

        message[0] = 129;
        let mut reply = icmp6_frame(sender_mac, MAC, local, remote, message);
        reply[21] = 64;
        expected.push(reply);
    }
    let replies = run_giga::<GigaCfg<false>, DisciplinedClock>(frames);
    giga_check_mixed_replies(&requests, replies, expected);
}

fn giga_echo_cases() -> [(bool, usize); 12] {
    std::array::from_fn(|id| {
        let v6 = id % 2 != 0;
        let max = if v6 { 1452 } else { 1472 };
        let len = match id / 2 {
            0..=3 => 31 + id / 2, // every final byte lane
            4 => max - 1,
            _ => max,
        };
        (v6, len)
    })
}

fn giga_echo_burst(cases: &[(bool, usize)]) {
    let (requests, frames, expected) = giga_echo_traffic(cases);
    let replies = run_giga::<GigaCfg<false>, DisciplinedClock>(frames);
    giga_check_mixed_replies(&requests, replies, expected);
}

fn giga_echo_traffic(cases: &[(bool, usize)]) -> (Vec<Vec<u8>>, Vec<Vec<u8>>, Vec<Vec<u8>>) {
    let families: Vec<_> = cases.iter().map(|&(v6, _)| v6).collect();
    let requests = giga_requests(&families, cases.len());
    let mut frames = Vec::new();
    let mut expected = Vec::new();
    for (id, ((v6, len), ntp)) in cases.iter().copied().zip(&requests).enumerate() {
        let (mut corrupt, _) = giga_echo_pair(v6, len, (2 * id) as u16);
        *corrupt.last_mut().unwrap() ^= 1; // bad ICMP checksum, good Ethernet FCS
        let (valid, reply) = giga_echo_pair(v6, len, (2 * id + 1) as u16);
        frames.push(with_fcs(&corrupt));
        frames.push(with_fcs(ntp));
        frames.push(with_fcs(&valid));
        expected.push(reply);
    }
    (requests, frames, expected)
}

#[test]
fn gigabit_discards_corrupt_echo_at_end_of_frame_then_replies_to_next_packet() {
    let cases = giga_echo_cases();
    giga_echo_burst(&cases[..8]);
    // Keep each large pair back-to-back with the intervening NTP request.
    // Let the queues drain between pairs to isolate checksum recovery.
    for case in &cases[8..] {
        giga_echo_burst(std::slice::from_ref(case));
    }
}

#[test]
fn gigabit_ip_header_rejections_preserve_the_next_request() {
    let requests = giga_requests(&[false, true, true, false], 96);
    let mut frames = Vec::new();
    for (id, request) in requests.iter().enumerate() {
        let mut wire = request.clone();
        match id % 12 {
            0 | 4 => {
                // First fragment with MF=1, or final fragment at offset one.
                let fragment = if id % 12 == 0 { 0x2000u16 } else { 1 };
                wire[20..22].copy_from_slice(&fragment.to_be_bytes());
                wire[24..26].fill(0);
                let check = !fold(sum16(0, &wire[14..34]));
                wire[24..26].copy_from_slice(&check.to_be_bytes());
            }
            2 | 6 => {
                // Complete IPv6 Fragment or Hop-by-Hop header before UDP.
                // The native receiver implements neither extension.
                let udp_len = (wire.len() - 54) as u16;
                let fragment = id % 12 == 2;
                wire[20] = if fragment { 44 } else { 0 };
                wire[18..20].copy_from_slice(&(udp_len + 8).to_be_bytes());
                let ext = if fragment {
                    [17, 0, 0, 1, 0, 0, 0, 42] // offset 0, more fragments
                } else {
                    [17, 0, 1, 4, 0, 0, 0, 0] // one PadN option
                };
                wire.splice(54..54, ext);
            }
            8 | 10 => {
                // A valid 802.1Q tag reaches the Ethernet protocol classifier.
                wire.splice(12..12, [0x81, 0, 0, 42]);
            }
            _ => {}
        }
        frames.push(with_fcs(&wire));
    }
    giga_expect_reply_ids(&requests, frames, (1..requests.len()).step_by(2).collect());
}

#[test]
fn rfc791_s3_1_only_ipv4_udp_protocol_dispatches_ntp() {
    const UDP: u8 = 17;
    let requests = giga_requests(&[false], 256);
    let mut frames = Vec::new();
    for (request, protocol) in requests.iter().zip(0..=u8::MAX) {
        let mut wire = request.clone();
        assert_eq!(wire[23], UDP);
        wire[23] = protocol;
        wire[24..26].fill(0);
        let checksum = !fold(sum16(0, &wire[14..34]));
        wire[24..26].copy_from_slice(&checksum.to_be_bytes());
        frames.push(with_fcs(&wire));
    }
    let error = giga_icmp4_error(&frames[0], 3, 2, 0);
    giga_expect_reply_ids_and_ipv4_error(&requests, frames, vec![usize::from(UDP)], error);
}

#[test]
fn rfc791_s3_1_ipv4_ihl_below_five_or_wrong_version_cannot_dispatch_ntp() {
    let invalid_first_bytes = [0x05, 0x35, 0x55, 0x65, 0xf5, 0x40, 0x41, 0x42, 0x43, 0x44];
    let requests = giga_requests(&[false], invalid_first_bytes.len() * 2);
    let mut frames = Vec::new();
    for (&first_byte, pair) in invalid_first_bytes.iter().zip(requests.chunks_exact(2)) {
        let mut wire = pair[0].clone();
        assert_eq!(wire[14], 0x45);
        wire[14] = first_byte;
        wire[24..26].fill(0);
        let checksum = !fold(sum16(0, &wire[14..34]));
        wire[24..26].copy_from_slice(&checksum.to_be_bytes());
        frames.push(with_fcs(&wire));
        frames.push(with_fcs(&pair[1]));
    }
    giga_expect_reply_ids(&requests, frames, (1..requests.len()).step_by(2).collect());
}

#[test]
fn rfc2474_s3_ipv4_dscp_preserves_ntp_delivery() {
    let requests = giga_requests(&[false], 64);
    let frames = requests.iter().zip(0u8..64).map(|(request, dscp)| {
        let mut wire = request.clone();
        wire[15] = dscp << 2;
        wire[24..26].fill(0);
        let checksum = !fold(sum16(0, &wire[14..34]));
        wire[24..26].copy_from_slice(&checksum.to_be_bytes());
        with_fcs(&wire)
    }).collect();
    giga_expect_reply_ids(&requests, frames, (0..requests.len()).collect());
}

#[test]
fn rfc3168_s17_ipv4_congestion_mark_requires_an_updated_header_checksum() {
    let requests = giga_requests(&[false], 6);
    let mut frames = Vec::new();
    for (group, ect) in requests.chunks_exact(3).zip([1u8, 2]) {
        for (index, request) in group.iter().enumerate() {
            let mut wire = request.clone();
            wire[15] = (46 << 2) | ect;
            wire[24..26].fill(0);
            let checksum = !fold(sum16(0, &wire[14..34]));
            wire[24..26].copy_from_slice(&checksum.to_be_bytes());

            if index != 0 {
                wire[15] |= 3;
                if index == 2 {
                    wire[24..26].fill(0);
                    let marked_checksum = !fold(sum16(0, &wire[14..34]));
                    wire[24..26].copy_from_slice(&marked_checksum.to_be_bytes());
                }
            }
            frames.push(with_fcs(&wire));
        }
    }
    giga_expect_reply_ids(&requests, frames, vec![0, 2, 3, 5]);
}

#[test]
fn rfc6864_s4_1_atomic_ipv4_identification_does_not_deduplicate_ntp_requests() {
    let ids = [0u16, 0x1234, u16::MAX];
    let requests = giga_requests(&[false], ids.len() * 4);
    let mut frames = Vec::new();
    for (&ip_id, group) in ids.iter().zip(requests.chunks_exact(4)) {
        for (index, request) in group.iter().enumerate() {
            let mut wire = request.clone();
            let fragment_field = if index == 1 { 0x2000u16 } else { 0x4000 };
            if index == 1 {
                // Leave an incomplete, non-atomic datagram with the same IPv4 ID.
                let fragment_payload_len = 16;
                wire.truncate(34 + fragment_payload_len);
                let ip_len = (wire.len() - 14) as u16;
                wire[16..18].copy_from_slice(&ip_len.to_be_bytes());
            }
            wire[18..20].copy_from_slice(&ip_id.to_be_bytes());
            wire[20..22].copy_from_slice(&fragment_field.to_be_bytes());
            wire[24..26].fill(0);
            let checksum = !fold(sum16(0, &wire[14..34]));
            wire[24..26].copy_from_slice(&checksum.to_be_bytes());
            wire.resize(wire.len().max(60), 0);
            frames.push(with_fcs(&wire));
        }
    }
    let expected = (0..requests.len()).filter(|id| id % 4 != 1).collect();
    giga_expect_reply_ids(&requests, frames, expected);
}

#[test]
fn rfc894_frame_format_ipv4_ntp_requires_the_ipv4_ethertype() {
    let ether_types = [0x0000u16, 76, 0x0806, 0x86dd, 0x88b5];
    let requests = giga_requests(&[false], ether_types.len() * 2);
    let mut frames = Vec::new();
    for (&ether_type, pair) in ether_types.iter().zip(requests.chunks_exact(2)) {
        let mut wrong_type = pair[0].clone();
        assert_eq!(&wrong_type[12..14], &0x0800u16.to_be_bytes());
        assert_eq!(wrong_type.len() - 14, 76);
        wrong_type[12..14].copy_from_slice(&ether_type.to_be_bytes());
        frames.push(with_fcs(&wrong_type));
        frames.push(with_fcs(&pair[1]));
    }
    giga_expect_reply_ids(&requests, frames, (1..requests.len()).step_by(2).collect());
}

#[test]
fn rfc1624_s5_ipv4_zero_header_checksum_after_ttl_update_preserves_ntp_delivery() {
    // At each starting TTL, interleave a datagram carrying the stale
    // checksum with both zero representations at the correct TTL.
    let requests = giga_requests(&[false], 9);
    let mut frames = Vec::new();
    let mut expected = Vec::new();
    for (group, ttl) in [2u8, 64, 255].into_iter().enumerate() {
        for case in 0..3 {
            let index = group * 3 + case;
            let mut frame = requests[index].clone();
            frame[22] = ttl - 1;
            frame[18..20].fill(0);
            frame[24..26].fill(0);
            // Choose Identification so the reference recomputation after
            // the decrement ends at one's-complement negative zero.
            let identification = !fold(sum16(0, &frame[14..34]));
            frame[18..20].copy_from_slice(&identification.to_be_bytes());
            assert_eq!(fold(sum16(0, &frame[14..34])), u16::MAX);

            let new_word = u16::from_be_bytes([frame[22], frame[23]]);
            frame[22] = ttl;
            let old_word = u16::from_be_bytes([frame[22], frame[23]]);
            let old = !fold(sum16(0, &frame[14..34]));
            assert_ne!(old, 0);
            let updated = !fold(u32::from(!old) + u32::from(!old_word) + u32::from(new_word));
            assert_eq!(updated, 0);
            frame[22] = ttl - 1;
            let wire = [old, updated, u16::MAX][case];
            frame[24..26].copy_from_slice(&wire.to_be_bytes());
            assert_eq!(fold(sum16(0, &frame[14..34])) == u16::MAX, case != 0);
            frames.push(with_fcs(&frame));
            if case != 0 { expected.push(index); }
        }
    }
    giga_expect_reply_ids(&requests, frames, expected);
}

#[test]
fn rfc2464_s3_ipv6_ntp_requires_the_ipv6_ethertype() {
    let ether_types = [0x0000u16, 96, 0x0800, 0x0806, 0x88b5];
    let requests = giga_requests(&[true], ether_types.len() * 2);
    let mut frames = Vec::new();
    for (&ether_type, pair) in ether_types.iter().zip(requests.chunks_exact(2)) {
        let mut wrong_type = pair[0].clone();
        assert_eq!(&wrong_type[12..14], &0x86ddu16.to_be_bytes());
        assert_eq!(wrong_type.len() - 14, 96);
        wrong_type[12..14].copy_from_slice(&ether_type.to_be_bytes());
        frames.push(with_fcs(&wrong_type));
        frames.push(with_fcs(&pair[1]));
    }
    giga_expect_reply_ids(&requests, frames, (1..requests.len()).step_by(2).collect());
}

#[test]
fn rfc8200_s3_ipv6_payload_length_must_cover_the_complete_udp_datagram() {
    let invalid_lengths = [0u16, 7, 8, 55, 57, 1500, u16::MAX];
    let requests = giga_requests(&[true], invalid_lengths.len() * 2);
    let mut frames = Vec::new();
    for (&length, pair) in invalid_lengths.iter().zip(requests.chunks_exact(2)) {
        let mut wrong_length = pair[0].clone();
        assert_eq!(&wrong_length[18..20], &56u16.to_be_bytes());
        wrong_length[18..20].copy_from_slice(&length.to_be_bytes());
        frames.push(with_fcs(&wrong_length));
        frames.push(with_fcs(&pair[1]));
    }
    giga_expect_reply_ids(&requests, frames, (1..requests.len()).step_by(2).collect());
}

#[test]
fn rfc8200_s4_7_no_next_header_does_not_dispatch_bytes_as_ntp() {
    let requests = giga_requests(&[true], 6);
    let mut frames = Vec::new();
    for (id, request) in requests.iter().enumerate() {
        let mut frame = request.clone();
        if id % 2 == 0 {
            // The bytes after the IPv6 header look like a complete valid
            // UDP packet, but Next Header declares no upper-layer protocol.
            frame[20] = 59;
        }
        frames.push(with_fcs(&frame));
    }
    giga_expect_reply_ids(&requests, frames, vec![1, 3, 5]);
}

fn giga_ipv4_with_options(request: &[u8], options: &[u8]) -> Vec<u8> {
    const IPV4: usize = 14;
    const UDP: usize = 34;
    assert!(!options.is_empty() && options.len() <= 40 && options.len() % 4 == 0);
    let mut frame = request.to_vec();
    let ihl = 5 + options.len() / 4;
    frame.splice(UDP..UDP, options.iter().copied());
    frame[IPV4] = 0x40 | ihl as u8;
    let total_length = (frame.len() - IPV4) as u16;
    frame[16..18].copy_from_slice(&total_length.to_be_bytes());
    frame[24..26].fill(0);
    let checksum = !fold(sum16(0, &frame[IPV4..IPV4 + ihl * 4]));
    frame[24..26].copy_from_slice(&checksum.to_be_bytes());
    frame
}

#[test]
fn rfc1122_s3_2_1_8_ipv4_nop_options_preserve_ntp_udp_delivery() {
    let requests = giga_requests(&[false], 20);
    let frames = requests
        .iter()
        .enumerate()
        .map(|(id, request)| {
            if id % 2 == 0 {
                let mut options = vec![1; (1 + id / 2) * 4];
                *options.last_mut().unwrap() = 0;
                with_fcs(&giga_ipv4_with_options(request, &options))
            } else {
                with_fcs(request)
            }
        })
        .collect();
    giga_expect_reply_ids(&requests, frames, (0..requests.len()).collect());
}

#[test]
fn rfc1122_s3_2_1_8_ipv4_option_chain_checks_length_padding_and_checksum() {
    let good = [1, 1, 1, 30, 3, 0xab, 0, 0];
    let cases: [(&[u8], bool, bool); 8] = [
        (&good, false, true),
        (&[30, 2, 1, 1], false, true),
        (&[30, 0, 0, 0], false, false),
        (&[30, 1, 0, 0], false, false),
        (&[1, 1, 1, 30, 6, 0xbb, 0, 0], false, false),
        (&[0, 1, 0, 0], false, false),
        (&[131, 3, 4, 0], false, false),
        (&good, true, false),
    ];
    let requests = giga_requests(&[false], cases.len() * 2);
    let mut frames = Vec::new();
    let mut expected = Vec::new();
    for (index, ((options, bad_checksum, accepted), pair)) in
        cases.into_iter().zip(requests.chunks_exact(2)).enumerate()
    {
        let mut frame = giga_ipv4_with_options(&pair[0], options);
        if bad_checksum {
            frame[24] ^= 1;
        }
        frames.push(with_fcs(&frame));
        frames.push(with_fcs(&pair[1]));
        if accepted {
            expected.push(2 * index);
        }
        expected.push(2 * index + 1);
    }
    // Third pair, first datagram. The first option has a zero length.
    let error = giga_icmp4_error(&frames[4], 12, 0, 21);
    giga_expect_reply_ids_and_ipv4_error(&requests, frames, expected, error);
}

#[test]
fn rfc6437_s2_ipv6_flow_labels_and_traffic_classes_preserve_ntp_udp_delivery() {
    let labels: Vec<u32> = [0, 0x000f_ffff]
        .into_iter()
        .chain((0..20).map(|bit| 1 << bit))
        .collect();
    let requests = giga_requests(&[true], 256);
    let frames = requests
        .iter()
        .enumerate()
        .map(|(class, request)| {
            let flow_label = labels[class % labels.len()];
            let mut frame = request.clone();
            let header = (6 << 28) | ((class as u32) << 20) | flow_label;
            frame[14..18].copy_from_slice(&header.to_be_bytes());
            // Neither field contributes to the IPv6 UDP pseudo-header.
            with_fcs(&frame)
        })
        .collect();
    giga_expect_reply_ids(&requests, frames, (0..256).collect());
}

#[test]
fn rfc8200_s3_local_ipv6_destination_processes_zero_hop_limit() {
    let mut requests = giga_requests(&[true], 5);
    for (request, (dst, hop_limit)) in requests.iter_mut().zip([
        (LL, 1),
        (LL, 0),
        (Test::LOCAL_GUA, 0),
        (LL ^ 0x40, 0),
        (LL, u8::MAX),
    ]) {
        request[21] = hop_limit;
        request[38..54].copy_from_slice(&dst.to_be_bytes());
        giga_set_udp_checksum(request);
    }
    let frames = requests.iter().map(|request| with_fcs(request)).collect();
    giga_expect_reply_ids(&requests, frames, vec![0, 1, 2, 4]);
}

fn giga_ipv6_fragment(request: &[u8], offset: usize, end: usize, more: bool) -> Vec<u8> {
    const UDP: usize = 54;
    const IDENTIFICATION: u32 = 0x1234_5678;
    assert_eq!(offset % 8, 0);
    let data = &request[UDP + offset..UDP + end];
    assert!(!more || data.len() % 8 == 0);
    let length = u16::try_from(8 + data.len()).unwrap();
    let fragment = u16::try_from(offset).unwrap() | u16::from(more);
    let mut frame = request[..UDP].to_vec();
    frame[18..20].copy_from_slice(&length.to_be_bytes());
    frame[20] = 44;
    frame.extend_from_slice(&[17, 0]);
    frame.extend_from_slice(&fragment.to_be_bytes());
    frame.extend_from_slice(&IDENTIFICATION.to_be_bytes());
    frame.extend_from_slice(data);
    with_fcs(&frame)
}

fn giga_ipv6_fragment_replies() -> Vec<usize> {
    // All fragments share the same source, destination and identification.
    // The first and last fragments leave an unreassembled interval.
    let requests = giga_requests(&[true], 3);
    let frames = [
        giga_ipv6_fragment(&requests[0], 0, 16, true),
        giga_ipv6_fragment(&requests[1], 0, requests[1].len() - 54, false),
        giga_ipv6_fragment(&requests[0], 32, requests[0].len() - 54, false),
        with_fcs(&requests[2]),
    ];
    let replies = run_giga::<GigaCfg<false>, DisciplinedClock>(frames);
    replies.iter().map(|(frame, _)| giga_reply(frame, &requests).0).collect()
}

#[test]
fn rfc8200_s4_5_incomplete_ipv6_packet_leaves_next_udp_request_intact() {
    // Permit a future implementation to deliver the independent atomic
    // fragment while requiring the plain packet and excluding the partial one.
    let mut ids = giga_ipv6_fragment_replies();
    ids.retain(|&id| id != 1);
    assert_eq!(ids, [2]);
}

#[test]
fn rfc6946_s4_ipv6_atomic_fragment_is_delivered_independently() {
    assert_eq!(giga_ipv6_fragment_replies(), [1, 2]);
}

#[test]
fn rfc8200_s4_5_atomic_udp_requires_a_complete_fragment_header_and_udp_payload() {
    let requests = giga_requests(&[true], 8);
    let mut frames = Vec::new();
    for (id, request) in requests.iter().enumerate() {
        let atomic = giga_ipv6_fragment(request, 0, request.len() - 54, false);
        let mut wire = atomic[..atomic.len() - 4].to_vec();
        match id {
            0 => wire.truncate(62), // no UDP payload after the Fragment header
            2 => wire.truncate(61), // partial Identification word
            4 => wire[54] = 59,     // no next header
            6 => wire[19] = 8,      // declared IPv6 payload ends at the Fragment header
            _ => {}
        }
        frames.push(with_fcs(&wire));
    }
    giga_expect_reply_ids(&requests, frames, vec![1, 3, 5, 7]);
}

#[test]
fn gigabit_matches_ntp_replies_to_each_link_local_global_and_routed_request() {
    let mut requests = Vec::new();
    for id in 0..96u64 {
        let payload = build_request(6, PREC, GIGA_ORIGIN + id);
        let source_mac = 0x0200_0000_0100 + id % 7;
        let port = 40_000 + id as u16;
        let request = match id % 3 {
            0 => udp6_frame(
                MAC,
                source_mac,
                0xfe80u128 << 112 | (id + 2) as u128,
                LL,
                port,
                123,
                &payload,
            ),
            1 => udp6_frame(
                MAC,
                source_mac,
                (0x2001_0db8_0001u128 << 80) | (id + 2) as u128,
                Test::LOCAL_GUA,
                port,
                123,
                &payload,
            ),
            _ => udp4_frame(
                MAC,
                source_mac,
                0xc633_6400 | (id as u32 + 2),
                IP4,
                port,
                123,
                &payload,
            ),
        };
        requests.push(request);
    }
    // The receive MAC, including when it belongs to a router, identifies
    // the return Ethernet hop. No extra neighbor discovery is expected.
    let frames = requests.iter().map(|q| with_fcs(q)).collect();
    giga_expect_reply_ids(&requests, frames, (0..requests.len()).collect());
}

#[test]
fn gigabit_rejects_non_unicast_and_local_ip_sources() {
    // Both headers and UDP checksums are generated for the actual source.
    // Pair each rejected address with a unicast request in the same family.
    let invalid4 = [0x0000_0000, 0x7f00_0001, 0xe000_0001, u32::MAX, IP4];
    let invalid6 = [
        0,
        1,
        0x0000_0000_0000_0000_0000_ffff_c000_0202,
        0xff02_0000_0000_0000_0000_0000_0000_0001,
        LL,
        Test::LOCAL_GUA,
    ];
    let mut requests = Vec::new();
    for source in invalid4 {
        for src in [source, 0xc000_0202] {
            let id = requests.len() as u64;
            let payload = build_request(6, PREC, GIGA_ORIGIN + id);
            requests.push(udp4_frame(MAC, UP4_MAC, src, IP4, 40000, 123, &payload));
        }
    }
    for source in invalid6 {
        for src in [source, UP6] {
            let id = requests.len() as u64;
            let payload = build_request(6, PREC, GIGA_ORIGIN + id);
            requests.push(udp6_frame(MAC, UP6_MAC, src, LL, 40000, 123, &payload));
        }
    }
    let frames = requests.iter().map(|q| with_fcs(q)).collect();
    giga_expect_reply_ids(&requests, frames, (1..requests.len()).step_by(2).collect());
}

#[test]
fn rfc4291_s2_7_no_ipv6_multicast_scope_or_flags_are_valid_as_a_udp_source() {
    // The full flags/scope byte must be irrelevant to the source prohibition.
    // Interleave valid unicast requests to both addresses configured on the FPGA.
    let mut requests = Vec::new();
    for flags_scope in 0..=u8::MAX {
        let dst = if flags_scope % 2 == 0 { LL } else { Test::LOCAL_GUA };
        let multicast = (u128::from(0xff00 | u16::from(flags_scope)) << 112) | 1;
        for src in [multicast, UP6] {
            let payload = build_request(6, PREC, GIGA_ORIGIN + requests.len() as u64);
            requests.push(udp6_frame(MAC, UP6_MAC, src, dst, 40000, 123, &payload));
        }
    }
    let frames = requests.iter().map(|q| with_fcs(q)).collect();
    giga_expect_reply_ids(&requests, frames, (1..requests.len()).step_by(2).collect());
}

#[test]
fn rfc4291_s2_5_special_ipv6_addresses_are_not_local_ntp_destinations() {
    let foreign = [
        0,
        1,
        0x0000_0000_0000_0000_0000_ffff_c000_0202,
        sn_addr(LL),
    ];
    let mut requests = Vec::new();
    for address in foreign {
        for dst in [address, LL, Test::LOCAL_GUA] {
            let payload = build_request(6, PREC, GIGA_ORIGIN + requests.len() as u64);
            requests.push(udp6_frame(MAC, UP6_MAC, UP6, dst, 40001, 123, &payload));
        }
    }
    let frames = requests.iter().map(|q| with_fcs(q)).collect();
    giga_expect_reply_ids(&requests, frames, (0..requests.len()).filter(|id| id % 3 != 0).collect());
}

#[test]
fn gigabit_requires_both_ethernet_and_ip_destination_to_match() {
    let mut requests = Vec::new();
    let mut expected = Vec::new();
    for (dst_mac, src_mac, dst_ip, allowed) in [
        (MAC ^ 0x100, UP4_MAC, IP4, false),
        (MAC, UP4_MAC, IP4, true),
        (MAC, UP4_MAC, IP4 ^ 0x40, false),
        (MAC, UP4_MAC, IP4, true),
        (0xffff_ffff_ffff, UP4_MAC, IP4, false),
        (MAC, UP4_MAC, IP4, true),
        (MAC, UP4_MAC | (1 << 40), IP4, false),
        (MAC, UP4_MAC, IP4, true),
    ] {
        let id = requests.len();
        let payload = build_request(6, PREC, GIGA_ORIGIN + id as u64);
        requests.push(udp4_frame(
            dst_mac, src_mac, UP4, dst_ip, 40000, 123, &payload,
        ));
        if allowed {
            expected.push(id);
        }
    }
    let solicited_mac = giga_solicited_mac(LL);
    for (dst_mac, src_mac, dst_ip, allowed) in [
        (MAC ^ 0x100, UP6_MAC, LL, false),
        (MAC, UP6_MAC, LL, true),
        (MAC, UP6_MAC, LL ^ 0x40, false),
        (MAC, UP6_MAC, LL, true),
        (solicited_mac, UP6_MAC, LL, false),
        (MAC, UP6_MAC, LL, true),
        (MAC, UP6_MAC, sn_addr(LL), false),
        (MAC, UP6_MAC, LL, true),
        (MAC, UP6_MAC | (1 << 40), LL, false),
        (MAC, UP6_MAC, LL, true),
    ] {
        let id = requests.len();
        let payload = build_request(6, PREC, GIGA_ORIGIN + id as u64);
        requests.push(udp6_frame(
            dst_mac, src_mac, UP6, dst_ip, 40000, 123, &payload,
        ));
        if allowed {
            expected.push(id);
        }
    }
    let frames = requests.iter().map(|q| with_fcs(q)).collect();
    giga_expect_reply_ids(&requests, frames, expected);
}

#[test]
fn gigabit_global_ipv6_disable_preserves_link_local_and_ipv4() {
    let mut requests = Vec::new();
    let mut without_global = Vec::new();
    for id in 0..48 {
        let payload = build_request(6, PREC, GIGA_ORIGIN + id as u64);
        let request = match id % 3 {
            0 => udp6_frame(MAC, UP6_MAC, UP6, Test::LOCAL_GUA, 40000, 123, &payload),
            1 => udp6_frame(MAC, UP6_MAC, UP6, LL, 40000, 123, &payload),
            _ => udp4_frame(MAC, UP4_MAC, UP4, IP4, 40000, 123, &payload),
        };
        if id % 3 != 0 {
            without_global.push(id);
        }
        requests.push(request);
    }
    // Exercise both configurations with the same wire traffic.
    let frames = || requests.iter().map(|q| with_fcs(q));
    let enabled = run_giga::<GigaCfg<false>, DisciplinedClock>(frames());
    giga_check_reply_ids(&requests, &enabled, (0..requests.len()).collect());
    let disabled = run_giga::<GigaCfg<false, false, false>, DisciplinedClock>(frames());
    giga_check_reply_ids(&requests, &disabled, without_global);
}

#[test]
fn gigabit_limiter_and_kod_while_polling_both_upstreams() {
    // At 1000x the burst spans ~0.51 NTP seconds, within one rate-limit
    // second starting at CLOCK_START (~.25). Slot 1 starts 250 ms after
    // slot 0, so send the NA ~260 ms in, after its first solicitation.
    let requests = giga_requests(&[false, true], 512);
    let mut frames: Vec<_> = requests.iter().map(|q| with_fcs(q)).collect();
    frames.insert(8, with_fcs(&arp_reply(UP4, UP4_MAC)));
    frames.insert(264, with_fcs(&na(UP6, UP6_MAC)));
    let got = run_giga::<GigaCfg<true, true>, WarpClock<A_CLK>>(frames);
    let mut resolved = [false; 2];
    let mut polled = [false; 2];
    let mut kod = [0; 2];
    let mut seen = vec![false; requests.len()];
    let mut replies = 0;
    for (frame, _) in &got {
        match kind(frame) {
            Kind::ArpReq(UP4) => {
                same(frame, &want_arp_request(UP4), "ARP request");
                resolved[0] = true;
            }
            Kind::Ns(UP6) => {
                same(frame, &want_ns(UP6), "neighbor solicitation");
                resolved[1] = true;
            }
            Kind::Req(v6, nonce) => {
                let family = v6 as usize;
                assert!(resolved[family] && !polled[family]);
                assert!(
                    replies > 0 && replies < requests.len(),
                    "poll outside burst"
                );
                let want = if v6 {
                    want_req6(nonce)
                } else {
                    want_req4(nonce)
                };
                same(frame, &want, "upstream poll");
                polled[family] = true;
            }
            Kind::Reply(v6, stratum, _, _) => {
                let (id, ntp) = giga_reply(frame, &requests);
                assert!(!seen[id], "duplicate reply {id}");
                seen[id] = true;
                replies += 1;
                if stratum == 0 {
                    assert!(id / 2 >= Test::RATE_LIMIT_PER_S as usize, "early KoD {id}");
                    assert_eq!(&ntp[12..16], b"RATE");
                    assert_eq!(&ntp[16..24], &[0; 8]);
                    check_rate_dates(ntp);
                    kod[v6 as usize] += 1;
                } else {
                    assert_eq!(stratum, 16);
                    assert!(be64(&ntp[40..48]) >= be64(&ntp[32..40]));
                }
            }
            other => panic!("unexpected frame {other:?}"),
        }
    }
    assert_eq!(polled, [true; 2]);
    assert_eq!(replies, requests.len());
    // Measure from the first server reply, like the server-only cases. The
    // initial ARP request can leave before the first RX frame has arrived.
    // Keep all interleaved polls and resolution traffic in the wire budget.
    let first = got
        .iter()
        .position(|(f, _)| matches!(kind(f), Kind::Reply(..)))
        .unwrap();
    check_giga_rate(&got[first..]);
    println!(
        "KoD RATE responses out of 256 per family: IPv4 {}, IPv6 {}",
        kod[0], kod[1]
    );
    // The production limiter deliberately leaks ~1/16 of over-limit requests.
    for count in kod {
        assert!(count >= 210, "only {count} RATE responses out of 256");
    }
}

#[test]
fn gigabit_timestamps_track_wire_spacing_across_drops() {
    // Relative T2 intervals cancel the fixed PHY bias. Include dropped frames
    // in the elapsed wire time to catch a shifted timestamp queue.
    let requests = giga_requests(&[false, false, true, true, true, false], 300);
    let mut expected = Vec::new();
    let mut ns = 0u64;
    let frames = requests.iter().enumerate().map(|(id, q)| {
        let mut raw = with_fcs(q);
        if matches!(id % 17, 7..=9) {
            *raw.last_mut().unwrap() ^= 1;
        } else {
            expected.push((id, ns));
        }
        ns += (raw.len() as u64 + 20) * 8;
        raw
    });
    let got = run_giga::<GigaCfg<false>, DisciplinedClock>(frames);
    let mut stamps = vec![None; requests.len()];
    for (frame, _) in &got {
        let (id, ntp) = giga_reply(frame, &requests);
        let t2 = be64(&ntp[32..40]);
        let t3 = be64(&ntp[40..48]);
        assert!(t3 > t2, "non-positive processing time for {id}");
        assert!(stamps[id].replace((t2, t3)).is_none(), "duplicate {id}");
    }
    assert_eq!(got.len(), expected.len());
    let first = stamps[0].unwrap().0;
    let mut previous = [0; 2];
    for (id, offset) in expected {
        let (t2, t3) = stamps[id].expect("missing valid request");
        let error = diff_ns(t2, first) - offset as f64;
        // Allow two 100 MHz sampling periods plus fixed-point rounding.
        assert!(error.abs() <= 20.5, "T2 spacing error for {id}: {error} ns");
        let family = (requests[id][12] == 0x86) as usize;
        assert!(t3 > previous[family], "T3 went backwards at {id}");
        previous[family] = t3;
    }
}

#[test]
fn gigabit_rate_allowance_renews_on_second_boundary() {
    // At 10000x, 64 mixed requests take ~0.635 NTP seconds. Starting
    // at .25, put 24 invalid frames across the boundary so neither
    // pipeline latency nor the phase of a clock decides the expected epoch.
    let requests = giga_requests(&[false, true], 152);
    let frames = requests.iter().enumerate().map(|(id, q)| {
        let mut raw = with_fcs(q);
        if (64..88).contains(&id) {
            *raw.last_mut().unwrap() ^= 1;
        }
        raw
    });
    let got = run_giga::<GigaCfg<true>, WarpClock<10_000>>(frames);
    let mut seen = [false; 152];
    let mut limited = [[0; 2]; 2];
    for (frame, _) in &got {
        let (id, ntp) = giga_reply(frame, &requests);
        assert!(
            !(64..88).contains(&id) && !seen[id],
            "unexpected reply {id}"
        );
        seen[id] = true;
        let epoch = usize::from(id >= 88);
        let index = (id - epoch * 88) / 2;
        if ntp[1] == 0 {
            assert!(index >= Test::RATE_LIMIT_PER_S as usize, "early KoD {id}");
            assert_eq!(&ntp[12..16], b"RATE");
            limited[epoch][id % 2] += 1;
        } else {
            assert_eq!(ntp[1], 16);
            assert_eq!(
                be32(&ntp[32..36]),
                (CLOCK_START >> 64) as u32 + epoch as u32
            );
        }
    }
    assert_eq!(got.len(), 128);
    // Allow normal replies deliberately leaked above the configured limit.
    for count in limited.into_iter().flatten() {
        assert!(
            count >= 15,
            "limiter inactive: {count} KoDs per 32 requests"
        );
    }
}

#[test]
fn gigabit_recovers_from_rx_drops_while_tx_is_blocked() {
    const BURST: usize = 512;
    let requests = giga_requests(&[false, true], BURST + 32);
    let (replies, dropped) = run_giga_with::<GigaCfg<false>, DisciplinedClock>(
        requests.iter().map(|q| with_fcs(q)),
        70_000,
        &[(BURST, 24_000)],
        |_| {},
    );
    assert!(dropped, "RX never dropped a frame during TX backpressure");
    let mut seen = vec![false; requests.len()];
    for (frame, _) in replies {
        let (id, payload) = giga_reply(&frame, &requests);
        assert_eq!(payload[1], 16);
        assert!(!std::mem::replace(&mut seen[id], true), "duplicate {id}");
    }
    let delivered = seen[..BURST].iter().filter(|&&reply| reply).count();
    assert!(
        (1..BURST).contains(&delivered),
        "unexpected burst delivery: {delivered}"
    );
    assert!(
        seen[BURST..].iter().all(|&reply| reply),
        "loss after recovery"
    );
}

const ERA_ROLLOVER_CYCLES: u64 = 160;

fn era_replies() -> (Vec<Vec<u8>>, Vec<TxLog>) {
    let requests = giga_requests(&[false, true], 12);
    let start_tick = now();
    let (mut replies, _) = run_giga_with::<GigaCfg<false>, DisciplinedClock>(
        requests.iter().map(|q| with_fcs(q)),
        0,
        &[],
        |clock| {
            // The first request arrives before rollover, and later requests
            // arrive after it. Use the real clock increment throughout.
            let initial = (1u128 << 96) - ERA_ROLLOVER_CYCLES as u128 * INCR;
            clock.acc = Reg::new(U::from(initial));
            clock.g_prev = Reg::new(U::from(initial - INCR));
        },
    );
    for (_, sfd) in &mut replies {
        *sfd -= start_tick;
    }
    (requests, replies)
}

#[test]
fn gigabit_receive_timestamp_crosses_ntp_era() {
    let (requests, replies) = era_replies();
    assert_eq!(replies.len(), requests.len());
    let mut stamps = vec![None; requests.len()];
    for (frame, _) in &replies {
        let (id, payload) = giga_reply(frame, &requests);
        assert!(stamps[id].replace(be64(&payload[32..40])).is_none());
    }
    let first = stamps[0].unwrap();
    assert_eq!(first >> 32, u32::MAX as u64);
    assert_eq!(stamps.last().unwrap().unwrap() >> 32, 0);
    let mut expected_ns = 0;
    for (id, (stamp, request)) in stamps.into_iter().zip(&requests).enumerate() {
        let error = diff_ns(stamp.unwrap(), first) - expected_ns as f64;
        assert!(error.abs() <= 20.5, "T2 spacing error for {id}: {error} ns");
        expected_ns += (request.len() + 24) * 8;
    }
}

#[test]
fn gigabit_reply_straddling_ntp_era_transmits_in_the_new_era() {
    let (requests, replies) = era_replies();
    let mut first_reply = None;
    for (frame, sfd) in &replies {
        let (id, payload) = giga_reply(frame, &requests);
        if id == 0 {
            assert!(*sfd > 2 * ERA_ROLLOVER_CYCLES, "TX SFD is after rollover");
            first_reply = Some((be64(&payload[32..40]), be64(&payload[40..48])));
        }
    }
    let (t2, t3) = first_reply.expect("reply to first request");
    assert_eq!(t2 >> 32, u32::MAX as u64);
    assert_eq!(t3 >> 32, 0, "reply crosses the era boundary on TX");
}
