// SPDX-License-Identifier: Apache-2.0
//! Exercise the native word port directly, without the MII width adapters.
#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use crate::cosim::Running;
use ntp_fpga::tx_words32::TxCompletion;
use ntp_fpga::stream32::FrameWord32;
use ntp_fpga::tx_words32::TxWords32G;
use txhdl::comp::{chan, signal, tie, DefaultClock, Unit};
use txhdl::types::{Bit,U};

#[test]
fn native_commit_store_sustains_one_word_per_cycle() {
    let (tx,rx)=chan::<FrameWord32,DefaultClock>();
    let (otx,orx)=chan::<FrameWord32,DefaultClock>();
    let (stx,_srx)=chan::<TxCompletion,DefaultClock>();
    let mut dut=TxWords32G::<10,1024,11,DefaultClock,DefaultClock>::default();
    let mut sim=Running::new(crate::cosim::replay_run!(dut, (rx,tie(U::<96>::from(0u8)),tie(Bit::Zero),tie(Bit::Zero)),(stx,otx,signal::<Bit,DefaultClock>().0,signal::<Bit,DefaultClock>().0)));
    let mut sent=0;let mut got=Vec::new();let mut input_cycles=Vec::new();
    for t in 0..500 {
        if sent<64 && tx.ready().to_bool() {
            tx.send(FrameWord32 {data:U::from(0x10203040u32+sent),keep:U::from(if sent==63 {14u8}else{15u8}),last:Bit::from_bool(sent==63),err:Bit::Zero});
            sent+=1;input_cycles.push(t);
        }
        if let Some(w)=orx.recv() {
            assert_eq!(sent,64,"no release before the final input beat");
            got.push((t,w));
        }
        sim.cycle();if got.len()==64 {break;}
    }
    assert_eq!(input_cycles.len(),64);assert_eq!(got.len(),64);
    assert!(got[0].0>*input_cycles.last().unwrap());
    for (i,(t,w)) in got.iter().enumerate() {
        assert_eq!(input_cycles[i],input_cycles[0]+i);
        assert_eq!(*t,got[0].0+i,"no read bubble at word {i}");
        assert_eq!(w.data.raw(),0x10203040+i as u128);
        assert_eq!(w.keep.raw(),if i==63 {14}else{15});
        assert_eq!(w.last.to_bool(),i==63);assert!(!w.err.to_bool());
    }
}

/// Reuse exactly the same 64-bit value as a server T2 and a client nonce.
/// Abort an input, fail an output and wrap the tag FIFO under backpressure.
#[test]
fn completion_type_and_cookie_follow_only_successful_frames() {
    let (tx, rx) = chan::<FrameWord32, DefaultClock>();
    let (otx, orx) = chan::<FrameWord32, DefaultClock>();
    let (stx, srx) = chan::<TxCompletion, DefaultClock>();
    let (sfd, sfd_i) = signal::<Bit, DefaultClock>();
    let (bad, bad_i) = signal::<Bit, DefaultClock>();
    let mut dut = TxWords32G::<10, 1024, 11, DefaultClock, DefaultClock, true>::default();
    let mut sim = Running::new(crate::cosim::replay_run!(dut,
        (rx, tie(U::<96>::new(1u128 << 64)), sfd_i, bad_i), (stx, otx, signal::<Bit, DefaultClock>().0, signal::<Bit, DefaultClock>().0),
    ));
    let mut input = std::collections::VecDeque::new();
    let mut underruns = std::collections::VecDeque::new();
    let mut expected = Vec::new();
    for i in 0..96u64 {
        let v6 = (i / 2) % 2 != 0;
        let client = i % 2 == 0;
        let cookie = 0xfe01_2345_6789_0000u64 + i / 2;
        let abort = i == 8 || i == 71;
        let underrun = i == 9 || i == 76;
        let control = i % 11 == 3;
        let kod = !client && i % 7 == 1;
        let wrong_destination = client && i % 13 == 4;
        let base = if v6 { 62 } else { 42 };
        let signed = i % 8 >= 4;
        let len = if signed { 68 } else { 48 };
        let mut frame = vec![0u8; base + len + 4];
        let key_id = [1u32, 2, 513, 1024][(i / 8 % 4) as usize];
        let ip = if v6 { 0x2001_0db8_01aa_11bb_22cc_33dd_44ee_5500u128 }
            else { 0x0a01_0200 } + i as u128;
        let width = if v6 { 16 } else { 4 };
        frame[base - 8 - width..base - 8].copy_from_slice(&ip.to_be_bytes()[16 - width..]);
        let destination_port: u16 = if client && !wrong_destination { 123 } else { 76 };
        frame[base - 6..base - 4].copy_from_slice(&destination_port.to_be_bytes());
        frame[base - 4..base - 2].copy_from_slice(&((len + 8) as u16).to_be_bytes());
        if signed {
            frame[base + 48..base + 52].copy_from_slice(&key_id.to_be_bytes());
        }
        frame[12..14].copy_from_slice(if v6 { &[0x86, 0xdd] } else { &[8, 0] });
        frame[if v6 { 20 } else { 23 }] = if control { 1 } else { 17 };
        let source_port = if client && i % 8 >= 2 { 49152 + i as u16 } else { 123 };
        frame[base - 8..base - 6].copy_from_slice(&source_port.to_be_bytes());
        frame[base] = if client { 0x23 } else { 0x24 };
        frame[base + 1] = if client || kod { 0 } else { 2 };
        let offset = base + if client { 40 } else { 32 };
        frame[offset..offset + 8].copy_from_slice(&cookie.to_be_bytes());
        for (j, bytes) in frame.chunks(4).enumerate() {
            let last = (j + 1) * 4 >= frame.len();
            let mut word = [0; 4];
            word[..bytes.len()].copy_from_slice(bytes);
            input.push_back(FrameWord32 {
                data: U::from(u32::from_be_bytes(word)),
                keep: U::from(if last { 12u8 } else { 15u8 }),
                last: Bit::from_bool(last),
                err: Bit::from_bool(abort && last),
            });
        }
        if !abort {
            underruns.push_back(underrun);
            if !underrun {
                let slot = if signed && !client {
                    1024 + key_id as u128 - 1
                } else {
                    ntp_fpga::tx_words32::peer_slot(U::new(ip), Bit::from_bool(v6)).raw()
                };
                expected.push(if control || kod || wrong_destination { (false, 0, 0) } else { (client, cookie, slot) });
            }
        }
    }

    let mut first = true;
    let mut got = Vec::new();
    for t in 0..12_000 {
        if tx.ready().to_bool() && !input.is_empty() {
            tx.send(input.pop_front().unwrap());
        }
        sfd.set(Bit::Zero);
        bad.set(Bit::Zero);
        if t % 5 != 0 {
            if let Some(word) = orx.recv() {
                sfd.set(Bit::from_bool(first));
                first = word.last.to_bool();
                if first {
                    bad.set(Bit::from_bool(underruns.pop_front().unwrap()));
                }
            }
        }
        if t % 103 == 0 {
            if let Some(st) = srx.recv() {
                got.push((st.client.to_bool(), st.cookie.raw() as u64, st.slot.raw()));
            }
        }
        sim.cycle();
    }
    assert!(input.is_empty() && underruns.is_empty());
    assert_eq!(got, expected);
}

// Use non-repeating bytes across both half-word boundaries, with a different
// timestamp in the adjacent NTP field to catch an off-by-two-word selection.
fn tagged_frame(v6: bool, client: bool, cookie: u64) -> Vec<FrameWord32> {
    let base = if v6 { 62 } else { 42 };
    let mut frame = vec![0u8; base + 48 + 4];
    frame[12..14].copy_from_slice(if v6 { &[0x86, 0xdd] } else { &[8, 0] });
    frame[if v6 { 20 } else { 23 }] = 17;
    frame[base - 8..base - 4].copy_from_slice(&[0, 123, 0, 123]);
    frame[base - 4..base - 2].copy_from_slice(&56u16.to_be_bytes());
    frame[base] = if client { 0x23 } else { 0x24 };
    frame[base + 1] = if client { 0 } else { 2 };
    let offset = base + if client { 40 } else { 32 };
    frame[base + 32..base + 48].fill(0xa5);
    frame[offset..offset + 8].copy_from_slice(&cookie.to_be_bytes());
    frame.chunks(4).enumerate().map(|(i, part)| {
        let mut bytes = [0; 4];
        bytes[..part.len()].copy_from_slice(part);
        FrameWord32 {
            data: U::from(u32::from_be_bytes(bytes)),
            keep: U::from(if part.len() == 4 { 15u8 } else { 12u8 }),
            last: Bit::from_bool(4 * (i + 1) >= frame.len()),
            err: Bit::Zero,
        }
    }).collect()
}

#[test]
fn split_stamps_remove_only_the_synchronizer_delay_across_wrap() {
    // Use a known accumulator value so the check does not depend on
    // constants exported by the RTL. 20 ns round to 86 NTP units.
    for (v6, client, now) in [(true, false, 42u64), (false, true, 1u64 << 32)] {
        let (tx, rx) = chan::<FrameWord32, DefaultClock>();
        let (otx, orx) = chan::<FrameWord32, DefaultClock>();
        let (stx, srx) = chan::<TxCompletion, DefaultClock>();
        let (sfd, sfd_i) = signal::<Bit, DefaultClock>();
        let mut dut = TxWords32G::<5, 32, 6, DefaultClock, DefaultClock, true, true>::default();
        let time = tie(U::<96>::new((now as u128) << 32));
        let mut sim = Running::new(crate::cosim::replay_run!(
            dut, (rx, time, sfd_i, tie(Bit::Zero)), (stx, otx, signal::<Bit, DefaultClock>().0, signal::<Bit, DefaultClock>().0),
        ));
        let cookie = 0xfe01_2345_6789_abcd;
        let input = tagged_frame(v6, client, cookie);
        let mut sent = 0;
        let mut output = 0;
        let mut got = Vec::new();
        for _ in 0..180 {
            if sent < input.len() && tx.ready().to_bool() {
                tx.send(input[sent]);
                sent += 1;
            }
            let beat = orx.recv().is_some();
            sfd.set(Bit::from_bool(beat && output == 0));
            output += usize::from(beat);
            if let Some(st) = srx.recv() {
                got.push((st.client.to_bool(), st.cookie.raw() as u64, st.stamp.raw() as u64));
            }
            sim.cycle();
        }
        assert_eq!((sent, output), (input.len(), input.len()));
        assert_eq!(got, [(client, cookie, now.wrapping_sub(86))]);
    }
}

#[test]
fn cookie_slices_survive_a_full_tx_store_on_each_beat() {
    for (v6, client, first_word) in [(false, false, 18), (false, true, 20),
                                     (true, false, 23), (true, true, 25)] {
        for stop in first_word..first_word + 3 {
            let (tx, rx) = chan::<FrameWord32, DefaultClock>();
            let (otx, orx) = chan::<FrameWord32, DefaultClock>();
            let (stx, srx) = chan::<TxCompletion, DefaultClock>();
            let (sfd, sfd_i) = signal::<Bit, DefaultClock>();
            let mut dut = TxWords32G::<5, 32, 6, DefaultClock, DefaultClock, true>::default();
            let (wp, rp, pos) = (dut.wptr.clone(), dut.rb.clone(), dut.word_pos.clone());
            let mut sim = Running::new(crate::cosim::replay_run!(dut,
                (rx, tie(U::<96>::new(1u128 << 64)), sfd_i, tie(Bit::Zero)), (stx, otx, signal::<Bit, DefaultClock>().0, signal::<Bit, DefaultClock>().0),
            ));

            // Two words can drain into the output channel before it stalls.
            let filler_len = 32 + 2 - stop;
            let mut input = vec![FrameWord32 {
                data: U::from(0u32), keep: U::from(15u8), last: Bit::Zero, err: Bit::Zero,
            }; filler_len];
            input[filler_len - 1].last = Bit::One;
            let cookie = 0xfe01_2345_6789_abcd;
            input.extend(tagged_frame(v6, client, cookie));
            let mut sent = 0;
            let mut blocked = 0;
            let mut first = true;
            let mut got = Vec::new();
            for cycle in 0..400 {
                if tx.ready().to_bool() && sent < input.len() {
                    tx.send(input[sent]);
                    sent += 1;
                }
                sfd.set(Bit::Zero);
                if cycle < 80 {
                    if (wp.get() - rp.get()).raw() == 32 && pos.get().raw() == stop as u128
                        && sent > filler_len + stop {
                        blocked += 1;
                    }
                } else if let Some(word) = orx.recv() {
                    sfd.set(Bit::from_bool(first));
                    first = word.last.to_bool();
                }
                if let Some(st) = srx.recv() {
                    got.push((st.client.to_bool(), st.cookie.raw() as u64));
                }
                sim.cycle();
            }
            assert!(blocked >= 20, "beat {stop} never stalled in a full store");
            assert_eq!(sent, input.len());
            assert_eq!(got, [(false, 0), (client, cookie)], "v6={v6}, beat={stop}");
        }
    }
}

#[test]
fn full_cookie_fifo_allows_abort_then_stalls_only_the_next_commit() {
    let (tx, rx) = chan::<FrameWord32, DefaultClock>();
    let (otx, orx) = chan::<FrameWord32, DefaultClock>();
    let (stx, srx) = chan::<TxCompletion, DefaultClock>();
    let (sfd, sfd_i) = signal::<Bit, DefaultClock>();
    let mut dut = TxWords32G::<10, 1024, 11, DefaultClock, DefaultClock, true>::default();
    let (wp, rp) = (dut.cookie_wr.clone(), dut.cookie_rd.clone());
    let (commit, pos) = (dut.cptr.clone(), dut.word_pos.clone());
    let mut sim = Running::new(crate::cosim::replay_run!(dut,
        (rx, tie(U::<96>::new(1u128 << 64)), sfd_i, tie(Bit::Zero)), (stx, otx, signal::<Bit, DefaultClock>().0, signal::<Bit, DefaultClock>().0),
    ));

    // Keep the first SFD pending until all 64 tag slots are occupied.
    // One-word non-NTP frames isolate tag capacity from data capacity.
    let mut input = vec![FrameWord32 {
        data: U::from(0u32), keep: U::from(15u8), last: Bit::One, err: Bit::Zero,
    }; 64];
    let mut aborted = tagged_frame(true, true, 0x9876_5432_10fe_dcba);
    aborted.last_mut().unwrap().err = Bit::One;
    input.extend(aborted);
    let cookie = 0x0123_4567_89ab_cdef;
    let reply = tagged_frame(false, false, cookie);
    let last_index = reply.len() - 1;
    input.extend(reply);

    let mut sent = 0;
    let mut first = true;
    let mut got = Vec::new();
    let mut held = 0;
    for cycle in 0..4000 {
        if sent < input.len() && tx.ready().to_bool() {
            tx.send(input[sent]);
            sent += 1;
        }
        sfd.set(Bit::Zero);
        if cycle < 200 {
            if sent == input.len() && pos.get().raw() == last_index as u128 {
                assert_eq!((wp.get() - rp.get()).raw(), 64);
                assert_eq!(commit.get().raw(), 64);
                held += 1;
            }
        } else if let Some(word) = orx.recv() {
            sfd.set(Bit::from_bool(first));
            first = word.last.to_bool();
        }
        if let Some(st) = srx.recv() {
            got.push((st.client.to_bool(), st.cookie.raw() as u64));
        }
        sim.cycle();
    }
    assert!(held >= 40, "the abort or the final word failed to reach the full queue");
    let mut expected = vec![(false, 0); 64];
    expected.push((false, cookie));
    assert_eq!(got, expected);
    assert_eq!(wp.get(), rp.get());
}

#[test]
fn split_expiry_skips_only_server_replies_across_cookie_wrap() {
    use txhdl::comp::{join2, Clock};
    // Repeated TX gaps longer than the watchdog threshold, including
    // while commits and retirements race at the head of the queue.
    struct SlowTx;
    impl Clock for SlowTx {
        const NAME: &'static str = "clk_tx";
        const PERIOD: u64 = 23;
        const PHASE: u64 = 1;
    }

    let mut input = Vec::new();
    let mut expected = Vec::new();
    for i in 0..132u64 {
        let v6 = i & 1 != 0;
        let client = i % 8 < 2;
        let rate = i % 8 == 2 || i % 8 == 3;
        let cookie = if i < 8 { 0 } else { i };
        let mut words = tagged_frame(v6, client, cookie);
        if rate {
            let hdr = &mut words[if v6 { 15 } else { 10 }];
            hdr.data = hdr.data & U::<32>::from(0xffff_ff00u32);
        }
        if client || rate {
            expected.push((client, if client { cookie } else { 0 }));
        }
        input.extend(words);
    }
    let (tx, rx) = chan::<FrameWord32, DefaultClock>();
    let (otx, orx) = chan::<FrameWord32, SlowTx>();
    let (stx, srx) = chan::<TxCompletion, DefaultClock>();
    let (sfd, sfd_i) = signal::<Bit, SlowTx>();
    let (mute, mute_i) = signal::<Bit, SlowTx>();
    let mut dut = TxWords32G::<10, 1024, 11, DefaultClock, SlowTx, true, true>::default();
    let (wp, rp) = (dut.cookie_wr, dut.cookie_rd);
    let (ok, bad) = (dut.g_ok, dut.g_bad);
    let mut sim = Running::new(join2(
        // Drive SFD before the store samples it at this TX edge.
        async {
            let mut first = true;
            let mut index = 0;
            loop {
                SlowTx::rising().await;
                sfd.set(Bit::Zero);
                if let Some(word) = orx.recv() {
                    sfd.set(Bit::from_bool(first));
                    if word.last.to_bool() {
                        assert_eq!(mute_i.get().to_bool(), index % 8 >= 4, "frame {index}");
                        index += 1;
                    }
                    first = word.last.to_bool();
                }
            }
        },
        crate::cosim::replay_run!(dut,
            (rx, tie(U::<96>::new(1u128 << 64)), sfd_i, tie(Bit::Zero)), (stx, otx, mute, signal::<Bit, DefaultClock>().0),
        ),
    ));
    let mut sent = 0;
    let mut got = Vec::new();
    for cycle in 0..100_000 {
        if sent < input.len() && tx.ready().to_bool() {
            tx.send(input[sent]);
            sent += 1;
        }
        if cycle % 23 == 0 {
            if let Some(st) = srx.recv() {
                got.push((st.client.to_bool(), st.cookie.raw() as u64));
            }
        }
        sim.cycle();
        if sent == input.len() && got.len() == expected.len() && wp.get() == rp.get() {
            break;
        }
    }
    assert_eq!(sent, input.len());
    assert_eq!((ok.get().raw(), bad.get().raw()), (68, 64));
    assert_eq!((wp.get().raw(), rp.get().raw()), (4, 4));
    assert_eq!(got, expected);
}

#[test]
fn split_cumulative_delay_is_checked_only_at_launch() {
    use txhdl::comp::{join2, Clock};
    // Alternating four and five SYS samples per edge. No single interval
    // trips the eight-sample watchdog. Move the SFD later (one
    // additional sample of accumulated drift), leaving the input unchanged.
    struct SlowMii;
    impl Clock for SlowMii {
        const NAME: &'static str = "clk_tx";
        const PERIOD: u64 = 9;
        const PHASE: u64 = 1;
    }
    for (at, expected_lag, cancelled) in [(5, 8, false), (8, 9, true)] {
        let (tx, rx) = chan::<FrameWord32, DefaultClock>();
        let (otx, orx) = chan::<FrameWord32, SlowMii>();
        let (stx, srx) = chan::<TxCompletion, DefaultClock>();
        let (sfd, sfd_i) = signal::<Bit, SlowMii>();
        let (mute, mute_i) = signal::<Bit, SlowMii>();
        let mut dut = TxWords32G::<5, 32, 6, DefaultClock, SlowMii, true, true>::default();
        let (lag, baseline, sf2, sf3) = (dut.lag, dut.lag_head, dut.sf2, dut.sf3);
        let (recovery, ok, bad) = (dut.recovery, dut.g_ok, dut.g_bad);
        let mut sim = Running::new(join2(
            async {
                let mut n = 0;
                loop {
                    SlowMii::rising().await;
                    sfd.set(Bit::Zero);
                    if let Some(word) = orx.recv() {
                        n += 1;
                        sfd.set(Bit::from_bool(n == at));
                        if word.last.to_bool() {
                            assert_eq!(mute_i.get().to_bool(), cancelled);
                        }
                    }
                }
            },
            crate::cosim::replay_run!(dut,
                (rx, tie(U::<96>::new(1u128 << 64)), sfd_i, tie(Bit::Zero)), (stx, otx, mute, signal::<Bit, DefaultClock>().0),
            ),
        ));
        let input = tagged_frame(false, false, 77);
        let mut sent = 0;
        let mut samples = Vec::new();
        for _ in 0..60 {
            sim.cycle();
        }
        let mut stamps = Vec::new();
        for _ in 0..600 {
            if sent < input.len() && tx.ready().to_bool() {
                tx.send(input[sent]);
                sent += 1;
            }
            if sf2.get() != sf3.get() {
                samples.push((lag.get() - baseline.get()).raw());
            }
            assert_eq!(recovery.get().raw(), 0);
            if let Some(st) = srx.recv() {
                stamps.push(st.cookie.raw());
            }
            sim.cycle();
        }
        assert_eq!(samples, [expected_lag]);
        assert_eq!(ok.get().raw(), u128::from(!cancelled));
        assert_eq!(bad.get().raw(), u128::from(cancelled));
        assert_eq!(stamps, if cancelled { vec![] } else { vec![77] });
    }
}

#[test]
fn split_classic_deadline_uses_wire_t3_and_keeps_interleaved_history() {
    // At capture, 93 minus the two SYS synchronizers gives 7 NTP units.
    // Test both sides of the 100 ns window, an era wrap, large whole
    // second differences, and an interleaved reply using an older stamp.
    let mut input = Vec::new();
    let mut expected = Vec::new();
    let mut results = Vec::new();
    for v6 in [false, true] {
        for (error, classic, keep) in [
            (-430i64, true, false), (-429, true, true), (429, true, true),
            (430, true, false), (1 << 32, true, false), (-(1 << 32), true, false),
            (-(1 << 32), false, true), (0, true, true),
        ] {
            let cookie = results.len() as u64 + 0xface_0102_0304_0506;
            let mut words = tagged_frame(v6, false, cookie);
            let start = if v6 { 25 } else { 20 };
            let t3 = 7u64.wrapping_add_signed(error);
            words[start].data = (words[start].data & U::from(0xffff_0000u32))
                | U::from((t3 >> 48) as u16);
            words[start + 1].data = U::from((t3 >> 16) as u32);
            words[start + 2].data = (words[start + 2].data & U::from(0xffffu32))
                | U::from((t3 as u32) << 16);
            let last = words.last_mut().unwrap();
            assert_eq!(last.keep.raw(), 12);
            last.data = last.data | U::from(u8::from(classic));
            if keep {
                expected.push((cookie, 7u64));
            }
            results.push(keep);
            input.extend(words);
        }
    }
    let (tx, rx) = chan::<FrameWord32, DefaultClock>();
    let (otx, orx) = chan::<FrameWord32, DefaultClock>();
    let (stx, srx) = chan::<TxCompletion, DefaultClock>();
    let (sfd, sfd_i) = signal::<Bit, DefaultClock>();
    let (mute, mute_i) = signal::<Bit, DefaultClock>();
    let mut dut = TxWords32G::<10, 1024, 11, DefaultClock, DefaultClock, true, true>::default();
    let (ok, bad) = (dut.g_ok, dut.g_bad);
    let mut sim = Running::new(crate::cosim::replay_run!(dut,
        (rx, tie(U::<96>::new(93u128 << 32)), sfd_i, tie(Bit::Zero)), (stx, otx, mute, signal::<Bit, DefaultClock>().0),
    ));
    let mut sent = 0;
    let mut done = 0;
    let mut first = true;
    let mut got = Vec::new();
    for _ in 0..1800 {
        if sent < input.len() && tx.ready().to_bool() {
            tx.send(input[sent]);
            sent += 1;
        }
        sfd.set(Bit::Zero);
        if let Some(word) = orx.recv() {
            sfd.set(Bit::from_bool(first));
            if word.last.to_bool() {
                assert_eq!(mute_i.get().to_bool(), !results[done], "frame {done}");
                done += 1;
            }
            first = word.last.to_bool();
        }
        if let Some(st) = srx.recv() {
            got.push((st.cookie.raw() as u64, st.stamp.raw() as u64));
        }
        sim.cycle();
    }
    assert_eq!((sent, done), (input.len(), results.len()));
    assert_eq!((ok.get().raw(), bad.get().raw()), (8, 8));
    assert_eq!(got, expected);
}

/// A committed NS owns precisely one SFD, even across a tag FIFO wrap.
/// Other IPv6 frames and aborted writes must not advance the toggle.
#[test]
fn nd_confirmation_follows_only_the_matching_sfd() {
    let (tx, rx) = chan::<FrameWord32, DefaultClock>();
    let (otx, orx) = chan::<FrameWord32, DefaultClock>();
    let (stx, srx) = chan::<TxCompletion, DefaultClock>();
    let (sfd, sfd_i) = signal::<Bit, DefaultClock>();
    let (nd_o, nd) = signal::<Bit, DefaultClock>();
    let mut dut = TxWords32G::<10, 1024, 11, DefaultClock, DefaultClock, true, true>::default();
    let mut sim = Running::new(crate::cosim::replay_run!(dut,
        (rx, tie(U::<96>::new(1u128 << 64)), sfd_i, tie(Bit::Zero)),
        (stx, otx, signal::<Bit, DefaultClock>().0, nd_o),
    ));
    let mut input = std::collections::VecDeque::new();
    let mut expected = std::collections::VecDeque::new();
    for i in 0..144 {
        let kind = i % 9;
        let mut frame = [0u8; 90];
        frame[12..14].copy_from_slice(&[0x86, 0xdd]);
        frame[18..22].copy_from_slice(&[0, 32, 58, 255]);
        frame[54] = 135;
        match kind {
            1 => frame[54] = 136, // NA
            2 => frame[54] = 129, // echo reply
            3 => frame[20] = 17,  // UDP
            4 => frame[12] = 8,
            5 => frame[19] = 31,
            6 => frame[55] = 1,
            _ => {}
        }
        let abort = kind == 7;
        for (j, bytes) in frame.chunks(4).enumerate() {
            let last = j == 22;
            let mut word = [0; 4];
            word[..bytes.len()].copy_from_slice(bytes);
            input.push_back(FrameWord32 {
                data: U::from(u32::from_be_bytes(word)),
                keep: U::from(if last { 12u8 } else { 15u8 }),
                last: Bit::from_bool(last),
                err: Bit::from_bool(abort && last),
            });
        }
        if !abort {
            expected.push_back(kind == 0 || kind == 8);
        }
    }

    let mut first = true;
    let mut level = false;
    let mut due = None;
    let mut completed = 0;
    for t in 0..12_000 {
        if tx.ready().to_bool() && !input.is_empty() {
            tx.send(input.pop_front().unwrap());
        }
        sfd.set(Bit::Zero);
        if t > 600 && t % 4 != 0 {
            if let Some(word) = orx.recv() {
                if first {
                    assert!(due.is_none());
                    sfd.set(Bit::One);
                    if expected.pop_front().unwrap() {
                        due = Some(t + 10);
                    }
                }
                first = word.last.to_bool();
            }
        }
        if nd.get().to_bool() != level {
            assert!(t <= due.take().expect("unexpected NS confirmation"));
            level = !level;
        }
        assert!(due.is_none_or(|deadline| t < deadline), "missing NS confirmation");
        if srx.recv().is_some() {
            completed += 1;
        }
        sim.cycle();
    }
    assert!(input.is_empty() && expected.is_empty() && due.is_none());
    assert_eq!(completed, 128);
}
