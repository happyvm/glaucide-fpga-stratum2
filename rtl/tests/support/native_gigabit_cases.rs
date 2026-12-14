// Logical 1Gb/s offered-load test. DefaultClock's simulator tick is5ns,
// so the PHY-facing byte models use5 byte enables per8 ticks (8ns/byte).
// This validates buffering/service rate, not125MHz physical timing or SFD calibration.
clock!(GigaRx, 1, 0);
clock!(GigaTx, 1, 0);
#[derive(Default)]
struct GigaCfg;
impl ConfigSet for GigaCfg {
    const LOCAL_MAC: u64 = Test::LOCAL_MAC;
    const LOCAL_IP4: u32 = Test::LOCAL_IP4;
    const GATEWAY_IP4: u32 = Test::GATEWAY_IP4;
    const NETMASK4: u32 = Test::NETMASK4;
    const GATEWAY_IP6: u128 = Test::GATEWAY_IP6;
    const LOCAL_GUA: u128 = Test::LOCAL_GUA;
    const GUA_ENABLED: bool = Test::GUA_ENABLED;
    const UPSTREAM: [(bool, u128, bool); 4] = [(false, 0, false); 4];
    const POLL_LOG2: u8 = Test::POLL_LOG2;
    const PRECISION_LOG2: i8 = Test::PRECISION_LOG2;
    const RATE_LIMIT_PER_S: u16 = 0;
    const KOD_ENABLE: bool = false;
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
                        let b = inp.recv().expect("native TX underrun at1Gb/s byte rate");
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
fn giga_offered_load(families: &[bool], packets: usize) {
    let packets: usize = std::env::var("NATIVE32_STRESS_PACKETS")
        .ok()
        .map(|s| s.parse().unwrap())
        .unwrap_or(packets);
    let q4 = exchanges("ntp4_basic.hex").remove(0).0;
    let q6 = exchanges("ntp6_basic.hex").remove(0).0;
    let mut acts = VecDeque::from(vec![Act::default(); 128]);
    let mut requests = Vec::new();
    let mut wire_octets = 0usize;
    for id in 0..packets {
        let v6 = families[id % families.len()];
        let mut q = if v6 { q6.clone() } else { q4.clone() };
        let u = if v6 { 54 } else { 34 };
        q[u + 8 + 40..u + 8 + 48]
            .copy_from_slice(&(0x0102030400000000u64 + id as u64).to_be_bytes());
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
        let raw = with_fcs(&q);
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
        wire_octets += raw.len() + 20;
        requests.push(q);
    }
    let log = Rc::new(RefCell::new(Vec::new()));
    let mut source = GigaSource { acts };
    let mut sink = GigaSink { log: log.clone() };
    let (rt, rr) = chan::<FrameByte, GigaRx>();
    let (rs_o, rs) = signal::<Bit, GigaRx>();
    let (tt, tr) = chan::<FrameByte, GigaTx>();
    let (ts_o, ts) = signal::<Bit, GigaTx>();
    let (un_o, un) = signal::<Bit, GigaTx>();
    let mut core = CoreW::<GigaRx, GigaTx, GigaCfg, DisciplinedClock>::default();
    core.clock.start();
    let begin = now();
    let budget = (wire_octets as u64 + 128) * 8 / 5 + 20_000;
    {
        let mut sim = Running::new(join2(
            join2(source.run((), (rt, rs_o)), sink.run(tr, (ts_o, un_o))),
            core.run((rr, rs, ts, un), tt),
        ));
        while now() - begin < budget && log.borrow().len() < packets {
            sim.step();
        }
    }
    let got = log.borrow();
    assert_eq!(
        got.len(),
        packets,
        "every offered request must yield a reply without FIFO loss"
    );
    let mut ids = Vec::new();
    for (frame, _) in got.iter() {
        assert!(frame.len() >= 64);
        let body = &frame[..frame.len() - 4];
        assert_eq!(&frame[frame.len() - 4..], &crc32(body).to_le_bytes());
        let v6 = u16::from_be_bytes(body[12..14].try_into().unwrap()) == 0x86dd;
        let u = if v6 { 54 } else { 34 };
        let ntp = u + 8;
        let id = (be64(&body[ntp + 24..ntp + 32]) - 0x0102030400000000u64) as usize;
        assert!(id < packets);
        ids.push(id);
        assert_eq!(v6, families[id % families.len()]);
        let request = &requests[id];
        assert_eq!(&body[..6], &request[6..12]);
        assert_eq!(body[ntp], 0xe4);
        assert_eq!(body[ntp + 1], 16);
        assert_eq!(body.len(), ntp + 48);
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
        let mut check = sum16(ps + 17 + (body.len() - u) as u32, &body[u..]);
        while check >> 16 != 0 {
            check = (check & 0xffff) + (check >> 16);
        }
        assert_eq!(check, 0xffff, "UDP checksum");
    }
    ids.sort_unstable();
    assert_eq!(
        ids,
        (0..packets).collect::<Vec<_>>(),
        "no duplicate or missing Origin nonce"
    );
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
    println!("Native complete path: {packets} replies, {} wire octets offered at1Gb/s, elapsed{}ns between output SFDs",wire_octets,elapsed*5);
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
