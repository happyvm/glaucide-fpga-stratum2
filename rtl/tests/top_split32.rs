use ntp_fpga::top::ArtyBoardSplit32 as BoardUnderTest;
type CoreW<R, T, C, K> = ntp_fpga::top_split32::ArtyCoreSplit32<R, T, C, K>;
const CLIENT_TX_LATENCY_V4: u64 = ntp_fpga::top_split32::CLIENT_TX_LATENCY_V4;
const CLIENT_TX_LATENCY_V6: u64 = ntp_fpga::top_split32::CLIENT_TX_LATENCY_V6;
include!("support/split_client_cases.rs");
include!("support/client_recovery_cases.rs");
include!("support/native_gigabit_cases.rs");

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

#[derive(Debug)]
struct RxCut {
    frame: usize,
    bytes_received: u128,
    fifo_full: bool,
    terminator_pending: bool,
    stamp_credits: u128,
}

#[test]
fn gigabit_split_clock_large_echo_burst_fills_receive_fifo() {
    let (requests, frames, expected) = giga_echo_traffic(&giga_echo_cases());
    // Convert each wire frame's preamble, data and IFG to the byte-enable
    // index used by GigaSource. The leading 128 byte enables are idle.
    let mut end = 128;
    let ends: Vec<_> = frames
        .iter()
        .map(|frame| {
            end += frame.len() as u64 + 20;
            end
        })
        .collect();
    let cuts = RefCell::new(Vec::new());
    let peak = std::cell::Cell::new(0);
    let (replies, _) = run_giga_observed::<GigaCfg<false>, DisciplinedClock, _>(
        frames,
        0,
        &[],
        |_| {},
        |core| {
            let ingress = &core.rx_path.ingress;
            let fifo = &core.rx_path.data;
            let (skip, pend, bytes, credits) =
                (ingress.skip, ingress.pend, ingress.m_in, ingress.cred);
            let (write, read, gray, read_sync) = (fifo.wbin, fifo.rbin, fifo.wgray, fifo.rgray_w2);
            let mut was_skipping = false;
            let ends = &ends;
            let cuts = &cuts;
            let peak = &peak;
            move |tick| {
                let depth = write.get().raw().wrapping_sub(read.get().raw()) & 0x3ff;
                peak.set(peak.get().max(depth));
                let skipping = skip.get().to_bool();
                if skipping && !was_skipping {
                    let frame = ends.partition_point(|&end| end <= tick * 5 / 8);
                    cuts.borrow_mut().push(RxCut {
                        frame,
                        bytes_received: bytes.get().raw(),
                        fifo_full: gray.get().raw() ^ read_sync.get().raw() == 0x300,
                        terminator_pending: pend.get().to_bool(),
                        stamp_credits: credits.get().raw(),
                    });
                }
                was_skipping = skipping;
            }
        },
    );
    // At 50 MHz, the byte-wide ICMP branches drain at most 50 MB/s,
    // while the PHY model sends at 125 MB/s. The word-wide NTP branch
    // does not incur this limit. No TX hold or timestamp shortage is needed.
    let cuts = cuts.into_inner();
    assert_eq!(peak.get(), 512);
    for cut in &cuts {
        assert!(cut.fifo_full && cut.terminator_pending, "{cut:?}");
        assert!(cut.bytes_received > 1 && cut.stamp_credits != 0, "{cut:?}");
    }
    let cut_frames: Vec<_> = cuts.iter().map(|cut| cut.frame).collect();
    // Each trio is corrupt echo, NTP, valid echo. Saturation cuts both
    // echoes in the final three trios. The NTP packets still get through.
    assert_eq!(cut_frames, [27, 29, 30, 32, 33, 35]);
    println!("RX FIFO peak: {} words. Ingress cuts: {cuts:?}", peak.get());
    let delivered_echoes = expected
        .into_iter()
        .enumerate()
        .filter_map(|(id, reply)| (!cut_frames.contains(&(3 * id + 2))).then_some(reply))
        .collect();
    giga_check_mixed_replies(&requests, replies, delivered_echoes);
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
fn gigabit_split_clock_ntp_t2_keeps_its_wire_spacing_during_icmp_overflow() {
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

    let replies = run_giga::<GigaCfg<false>, DisciplinedClock>(frames);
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
        let error =
            diff_ns(stamp.expect("missing NTP reply during overflow"), first_t2) - expected as f64;
        // Relative spacing cancels the fixed bias of the simulated PHY.
        assert!(error.abs() <= 20.5, "T2 spacing error for {id}: {error} ns");
        worst = worst.max(error.abs());
    }
    assert_eq!(ingress_offsets.len(), requests.len());
    println!("Worst relative NTP T2 spacing error under ICMP overflow: {worst:.2} ns");
}

#[test]
fn gigabit_split_clock_returns_rx_stamp_credits_after_icmp_overflow() {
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
    // Sample 100 us into a 120 us idle interval after the original burst.
    // This leaves enough time to consume a full FIFO through the byte path.
    let sample_tick = (burst_bytes + 12_500) * 8 / 5;
    let quiescent = std::cell::Cell::new(None);
    let (replies, _) = run_giga_observed::<GigaCfg<false>, DisciplinedClock, _>(
        frames,
        0,
        &[(first_followup_frame, 15_000)],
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
    // The original overload costs three echoes. Both fresh echoes and
    // their NTP packets must pass once the receive path has recovered.
    let delivered = expected
        .into_iter()
        .enumerate()
        .filter_map(|(id, reply)| (!matches!(id, 9..=11)).then_some(reply))
        .collect();
    giga_check_mixed_replies(&requests, replies, delivered);
}
