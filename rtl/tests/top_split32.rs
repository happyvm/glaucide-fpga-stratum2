use ntp_fpga::top::ArtyBoardSplit32 as BoardUnderTest;
type CoreW<R, T, C, K> = ntp_fpga::top_split32::ArtyCoreSplit32<R, T, C, K>;
const CLIENT_TX_LATENCY_V4: u64 = ntp_fpga::top_split32::CLIENT_TX_LATENCY_V4;
const CLIENT_TX_LATENCY_V6: u64 = ntp_fpga::top_split32::CLIENT_TX_LATENCY_V6;
include!("support/split_client_cases.rs");
include!("support/native_gigabit_cases.rs");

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
