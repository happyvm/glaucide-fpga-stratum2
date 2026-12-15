// Logical 1Gb/s offered-load test. DefaultClock's simulator tick is 5 ns,
// so the PHY-facing byte models use 5 byte enables per 8 ticks (8 ns/byte).
// This validates buffering/service rate, not 125 MHz physical timing or SFD calibration.
clock!(GigaRx, 1, 0);
clock!(GigaTx, 1, 0);
#[derive(Default)]
struct GigaCfg<const LIVE: bool>;
impl<const LIVE: bool> ConfigSet for GigaCfg<LIVE> {
    const LOCAL_MAC: u64 = Test::LOCAL_MAC;
    const LOCAL_IP4: u32 = Test::LOCAL_IP4;
    const GATEWAY_IP4: u32 = Test::GATEWAY_IP4;
    const NETMASK4: u32 = Test::NETMASK4;
    const GATEWAY_IP6: u128 = Test::GATEWAY_IP6;
    const LOCAL_GUA: u128 = Test::LOCAL_GUA;
    const GUA_ENABLED: bool = Test::GUA_ENABLED;
    const UPSTREAM: [(bool, u128, bool); 4] = if LIVE {
        CliCfg::UPSTREAM
    } else {
        [(false, 0, false); 4]
    };
    const POLL_LOG2: u8 = Test::POLL_LOG2;
    const PRECISION_LOG2: i8 = Test::PRECISION_LOG2;
    const RATE_LIMIT_PER_S: u16 = if LIVE { Test::RATE_LIMIT_PER_S } else { 0 };
    const KOD_ENABLE: bool = LIVE;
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

fn giga_requests(families: &[bool], packets: usize) -> Vec<Vec<u8>> {
    let q4 = exchanges("ntp4_basic.hex").remove(0).0;
    let q6 = exchanges("ntp6_basic.hex").remove(0).0;
    let mut requests = Vec::with_capacity(packets);
    for id in 0..packets {
        let v6 = families[id % families.len()];
        let mut q = if v6 { q6.clone() } else { q4.clone() };
        let u = if v6 { 54 } else { 34 };
        q[u + 8 + 40..u + 8 + 48].copy_from_slice(&(GIGA_ORIGIN + id as u64).to_be_bytes());
        let mut segment = q[u..].to_vec();
        segment[6..8].fill(0);
        let ps = if v6 {
            sum16(0, &q[22..54])
        } else {
            sum16(0, &q[26..34])
        } + 17
            + segment.len() as u32;
        udp_csum(ps, &mut segment);
        q[u..].copy_from_slice(&segment);
        requests.push(q);
    }
    requests
}

// The caller supplies complete wire frames, including any deliberately bad FCS.
fn run_giga<C: ConfigSet, K: TestClock>(frames: impl IntoIterator<Item = Vec<u8>>) -> Vec<TxLog> {
    let mut acts = VecDeque::from(vec![Act::default(); 128]);
    for raw in frames {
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
    let budget = acts.len() as u64 * 8 / 5 + 20_000;
    let log = Rc::new(RefCell::new(Vec::new()));
    let mut source = GigaSource { acts };
    let mut sink = GigaSink { log: log.clone() };
    let (rt, rr) = chan::<FrameByte, GigaRx>();
    let (rs_o, rs) = signal::<Bit, GigaRx>();
    let (tt, tr) = chan::<FrameByte, GigaTx>();
    let (ts_o, ts) = signal::<Bit, GigaTx>();
    let (un_o, un) = signal::<Bit, GigaTx>();
    let mut core = CoreW::<GigaRx, GigaTx, C, K>::default();
    core.clock.start();
    let begin = now();
    {
        let mut sim = Running::new(join2(
            join2(source.run((), (rt, rs_o)), sink.run(tr, (ts_o, un_o))),
            core.run((rr, rs, ts, un), tt),
        ));
        while now() - begin < budget {
            sim.step();
        }
    }
    log.take()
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
    assert_eq!(body[ntp], 0xe4);
    let ps = if v6 {
        assert_eq!(&body[22..38], &request[38..54]);
        assert_eq!(&body[38..54], &request[22..38]);
        sum16(0, &body[22..54])
    } else {
        assert_eq!(&body[26..30], &request[30..34]);
        assert_eq!(&body[30..34], &request[26..30]);
        assert_eq!(fold(sum16(0, &body[14..34])), 0xffff);
        sum16(0, &body[26..34])
    };
    assert_eq!(
        fold(sum16(ps + 17 + (body.len() - u) as u32, &body[u..])),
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

#[test]
fn gigabit_limiter_and_kod_while_polling_both_upstreams() {
    // At 1000x the burst spans ~0.51 NTP seconds, within one rate-limit
    // second starting at CLOCK_START (~.25). Slot 1 starts 250 ms after
    // slot 0, so send the NA ~260 ms in, after its first solicitation.
    let requests = giga_requests(&[false, true], 512);
    let mut frames: Vec<_> = requests.iter().map(|q| with_fcs(q)).collect();
    frames.insert(8, with_fcs(&arp_reply(UP4, UP4_MAC)));
    frames.insert(264, with_fcs(&na(UP6, UP6_MAC)));
    let got = run_giga::<GigaCfg<true>, WarpClock<A_CLK>>(frames);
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
                    assert_eq!(&ntp[32..40], &ntp[24..32]);
                    assert_eq!(&ntp[40..48], &ntp[24..32]);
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
