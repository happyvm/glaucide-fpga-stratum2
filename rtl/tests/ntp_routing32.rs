// SPDX-License-Identifier: Apache-2.0
//! Direct checks of the native NTP channels, including stalls independent
//! of the MAC, UDP parser and the two consumers' protocol validation.
#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use crate::cosim::Running;
use ntp_fpga::ntp_demux32::NtpDemux32;
use ntp_fpga::ntp_reply_route32::{NtpReplyRoute32, TX_LATENCY_V4, TX_LATENCY_V6};
use ntp_fpga::ntp_server::NtpReplyMeta;
use ntp_fpga::stream::Meta;
use ntp_fpga::stream32::FrameWord32;
use std::collections::VecDeque;
use txhdl::comp::{chan, signal, tie, DefaultClock, Rx, Tx, Unit};
use txhdl::types::{Bit, U};

#[derive(Default)]
struct Payloads {
    input: VecDeque<FrameWord32>,
    expected: [VecDeque<FrameWord32>; 2],
}

impl Payloads {
    fn add(&mut self, side: usize, first: u8, id: u16, len: usize, late_err: bool) {
        for offset in (0..len).step_by(4) {
            // Later words deliberately suggest the opposite direction.
            let mode = if offset == 0 {
                first
            } else if first & 7 == 4 {
                3
            } else {
                4
            };
            let data = [mode, (id >> 8) as u8, id as u8, offset as u8];
            let n = (len - offset).min(4);
            let last = offset + n == len;
            let word = FrameWord32 {
                data: U::from(u32::from_be_bytes(data)),
                keep: U::from([0u8, 8, 12, 14, 15][n]),
                last: Bit::from_bool(last),
                err: Bit::from_bool(last && late_err),
            };
            self.input.push_back(word);
            self.expected[side].push_back(word);
        }
    }

    fn cycle(
        &mut self,
        t: usize,
        input: &Tx<FrameWord32>,
        outputs: [&Rx<FrameWord32>; 2],
    ) -> Option<FrameWord32> {
        let mut sent = None;
        if t % 7 != 0 && input.ready().to_bool() {
            if let Some(word) = self.input.pop_front() {
                input.send(word);
                sent = Some(word);
            }
        }
        let fields = |w: FrameWord32| (w.data, w.keep, w.last, w.err);
        for (side, rx) in outputs.iter().enumerate() {
            if [t % 13 < 4, t % 17 < 6][side] {
                continue;
            }
            if let Some(word) = rx.recv() {
                let expected = self.expected[side].pop_front().expect("extra word");
                assert_eq!(fields(word), fields(expected), "side {side}, cycle {t}");
            }
        }
        sent
    }

    fn check_drained(&self) {
        assert!(self.input.is_empty());
        assert!(self.expected.iter().all(VecDeque::is_empty));
    }
}

#[test]
fn only_the_first_octet_selects_the_consumer_even_on_partial_or_corrupt_frames() {
    let (meta, mr) = chan::<Meta, DefaultClock>();
    let (payload, pr) = chan::<FrameWord32, DefaultClock>();
    let (sm, server) = chan();
    let (cm, client) = chan();
    let (sp, srv_words) = chan();
    let (cp, cli_words) = chan();
    let mut dut = NtpDemux32::default();
    let mut sim = Running::new(crate::cosim::replay_run!(dut, (mr, pr), (sm, sp, cm, cp)));
    let mut words = Payloads::default();
    let mut headers = VecDeque::new();
    let mut expected = [VecDeque::new(), VecDeque::new()];
    for id in 0..512u16 {
        let first = (id / 2) as u8;
        let side = usize::from(first & 7 == 4);
        let v6 = id & 1 != 0;
        let len = [1, 2, 3, 4, 47, 48, 49, 68][usize::from(first >> 3) % 8];
        let prefix = if v6 {
            0x2001_0db8u128 << 96
        } else {
            0xc000_0000
        };
        let m = Meta {
            rx_epoch: U::from(0u8),
            family: Bit::from_bool(v6),
            src: U::from(prefix | u128::from(id)),
            dst: U::from(prefix | 0x8000 | u128::from(id)),
            sport: U::from(40000 + id),
            dport: U::from(123u16),
            len: U::from(len as u16),
            eth_src: U::from(0x0200_0000_0000u64 + u64::from(id)),
            rx_ts: U::from(u64::MAX.wrapping_sub(250).wrapping_add(id.into())),
        };
        headers.push_back(m);
        expected[side].push_back(m);
        words.add(side, first, id, len, first & 0x40 != 0);
    }
    let fields = |m: Meta| {
        (
            m.family, m.src, m.dst, m.sport, m.dport, m.len, m.eth_src, m.rx_ts,
        )
    };
    for t in 0..20_000 {
        if t % 5 != 0 && meta.ready().to_bool() {
            if let Some(m) = headers.pop_front() {
                meta.send(m);
            }
        }
        for (side, rx) in [&server, &client].iter().enumerate() {
            if [t % 23 < 10, t % 19 < 8][side] {
                continue;
            }
            if let Some(m) = rx.recv() {
                let want = expected[side].pop_front().expect("extra header");
                assert_eq!(fields(m), fields(want), "side {side}, cycle {t}");
            }
        }
        let _ = words.cycle(t, &payload, [&srv_words, &cli_words]);
        sim.cycle();
    }
    assert!(headers.is_empty() && expected.iter().all(VecDeque::is_empty));
    words.check_drained();
}

#[test]
fn reply_route_keeps_the_address_ports_and_latency_of_each_family_during_stalls() {
    let (meta, mr) = chan::<NtpReplyMeta, DefaultClock>();
    let (payload, pr) = chan::<FrameWord32, DefaultClock>();
    let (m4, r4) = chan();
    let (m6, r6) = chan();
    let (p4, words4) = chan();
    let (p6, words6) = chan();
    let (lat, latency) = signal::<U<64>, DefaultClock>();
    let (signed, _s) = signal::<Bit, DefaultClock>();
    let (reserve, _r) = signal::<Bit, DefaultClock>();
    let mut dut = NtpReplyRoute32::default();
    let mut sim = Running::new(crate::cosim::replay_run!(dut, (mr, pr, txhdl::comp::tie(U::from(0u8)), txhdl::comp::tie(U::from(0u8)),
            tie(Bit::Zero), tie(Bit::Zero), tie(Bit::Zero), tie(Bit::Zero), tie(Bit::Zero)), (m4, p4, m6, p6, lat, signed, reserve)));
    let mut headers = VecDeque::new();
    let mut expected = [VecDeque::new(), VecDeque::new()];
    let mut words = Payloads::default();
    for id in 0..64u16 {
        let v6 = id & 1 != 0;
        let side = usize::from(v6);
        let len = if id & 2 == 0 { 48 } else { 68 };
        let m = NtpReplyMeta {
            family: Bit::from_bool(v6),
            dst_ip: U::from(
                (if v6 {
                    0x2001_0db8u128 << 96
                } else {
                    0xc000_0200
                }) | u128::from(id),
            ),
            src_ip: U::from((if v6 { 0xfe80u128 << 112 } else { 0xc633_6400 }) | u128::from(id)),
            dst_mac: U::from(0x0200_0000_0000u64 + u64::from(id)),
            sport: U::from(123u16),
            dport: U::from(if id & 4 == 0 { 123 } else { u16::MAX - id }),
            len: U::from(len as u16),
        };
        headers.push_back(m);
        expected[side].push_back(m);
        words.add(side, if id & 8 == 0 { 0x24 } else { 0xdc }, id, len, false);
    }
    let mut previous_latency = 0;
    let mut checks = [0; 2];
    for t in 0..6_000 {
        if meta.ready().to_bool() {
            if let Some(m) = headers.pop_front() {
                meta.send(m);
            }
        }
        if t % 47 >= 24 {
            if let Some(r) = r4.recv() {
                let m = expected[0].pop_front().expect("extra IPv4 header");
                assert_eq!(r.dst_ip.raw(), m.dst_ip.raw());
                assert_eq!(
                    (r.dst_mac, r.sport, r.dport, r.len),
                    (m.dst_mac, m.sport, m.dport, m.len)
                );
            }
        }
        if t % 53 >= 21 {
            if let Some(r) = r6.recv() {
                let m = expected[1].pop_front().expect("extra IPv6 header");
                assert_eq!((r.dst_ip, r.src_ip), (m.dst_ip, m.src_ip));
                assert_eq!(
                    (r.dst_mac, r.sport, r.dport, r.len),
                    (m.dst_mac, m.sport, m.dport, m.len)
                );
            }
        }
        // NtpServer32 computes T3 from the latency one cycle before
        // sending byte 40. An earlier reply can still be queued downstream.
        if let Some(word) = words.cycle(t, &payload, [&words4, &words6]) {
            let [_, _, id, offset] = (word.data.raw() as u32).to_be_bytes();
            if offset == 40 {
                let side = usize::from(id & 1);
                let delay = [TX_LATENCY_V4, TX_LATENCY_V6][side];
                assert_eq!(previous_latency, u128::from(delay), "reply {id}, cycle {t}");
                checks[side] += 1;
            }
        }
        previous_latency = latency.get().raw();
        sim.cycle();
    }
    assert_eq!(checks, [32, 32]);
    assert!(headers.is_empty() && expected.iter().all(VecDeque::is_empty));
    words.check_drained();
}

#[test]
fn reservation_expires_even_if_no_payload_follows() {
    // Repeated indications model a blocked upstream. Only the budget at
    // metadata acceptance may determine the end of this reservation.
    for (len, v4, v6) in [(48u16, 0u8, 0u8), (68, 0, 0), (48, 64, 0), (68, 64, 192), (68, 192, 64)] {
        let (meta, mr) = chan::<NtpReplyMeta, DefaultClock>();
        let (_payload, pr) = chan::<FrameWord32, DefaultClock>();
        let (m4, r4) = chan();
        let (m6, _r6) = chan();
        let (p4, _words4) = chan();
        let (p6, _words6) = chan();
        let (lat, _latency) = signal::<U<64>, DefaultClock>();
        let (signed, auth) = signal::<Bit, DefaultClock>();
        let (reserve, held) = signal::<Bit, DefaultClock>();
        let mut dut = NtpReplyRoute32::default();
        let mut sim = Running::new(crate::cosim::replay_run!(
            dut,
            (mr, pr, txhdl::comp::tie(U::from(v4)), txhdl::comp::tie(U::from(v6)),
            tie(Bit::Zero), tie(Bit::Zero), tie(Bit::Zero), tie(Bit::Zero), tie(Bit::Zero)),
            (m4, p4, m6, p6, lat, signed, reserve)
        ));
        meta.send(NtpReplyMeta { len: U::from(len), ..Default::default() });
        let mut grants = 0;
        let mut window = Vec::new();
        for t in 0..400 {
            sim.cycle();
            if r4.recv().is_some() {
                grants += 1;
            }
            if held.get().to_bool() {
                window.push(t);
            }
            if t > 5 {
                assert_eq!(auth.get().to_bool(), len == 68);
            }
        }
        assert_eq!(grants, 1);
        assert_eq!(window.len(), usize::from(v4.max(v6)) + if len == 68 { 160 } else { 24 });
        assert!(window.windows(2).all(|pair| pair[0] + 1 == pair[1]));
    }
}

#[test]
fn split_admission_counts_all_grants_and_reopens_after_the_terminal_word() {
    let (meta, mr) = chan::<NtpReplyMeta, DefaultClock>();
    let (_payload, pr) = chan::<FrameWord32, DefaultClock>();
    let (m4, r4) = chan();
    let (m6, _r6) = chan();
    let (p4, _words4) = chan();
    let (p6, _words6) = chan();
    let (lat, _latency) = signal::<U<64>, DefaultClock>();
    let (signed, _auth) = signal::<Bit, DefaultClock>();
    let (reserve, mask) = signal::<Bit, DefaultClock>();
    let (poll4, v4) = signal::<U<8>, DefaultClock>();
    let (poll6, v6) = signal::<U<8>, DefaultClock>();
    let (ctrl4, c4) = signal::<Bit, DefaultClock>();
    let (ctrl6, c6) = signal::<Bit, DefaultClock>();
    let (arp, ar) = signal::<Bit, DefaultClock>();
    let (done, end) = signal::<Bit, DefaultClock>();
    let mut dut = NtpReplyRoute32::default();
    let pending = dut.pending;
    let mut sim = Running::new(crate::cosim::replay_run!(
        dut,
        (mr, pr, v4, v6, c4, c6, ar, end, tie(Bit::One)),
        (m4, p4, m6, p6, lat, signed, reserve)
    ));
    meta.send(NtpReplyMeta { len: U::from(48u16), ..Default::default() });
    let mut grants = Vec::new();
    let mut masks = Vec::new();
    for t in 0..400 {
        // Poll, control and ARP admissions can coincide on the first offer.
        poll4.set(U::from(if t == 1 { 192u8 } else { 0 }));
        poll6.set(U::from(if t == 1 { 64u8 } else { 0 }));
        ctrl4.set(Bit::from_bool(t == 1));
        ctrl6.set(Bit::from_bool(t == 1));
        arp.set(Bit::from_bool(t == 1));
        done.set(Bit::from_bool(matches!(t, 3 | 9 | 11 | 14 | 28 | 287)));
        sim.cycle();
        if mask.get().to_bool() {
            masks.push(t);
        }
        if r4.recv().is_some() {
            grants.push(t);
        }
        if t == 2 {
            assert_eq!(pending.get().raw(), 5);
        }
        if t == 27 {
            assert_eq!(pending.get().raw(), 1);
        }
    }
    assert_eq!(pending.get().raw(), 0);
    assert_eq!(grants, vec![29]);
    assert_eq!(masks, (2..=287).collect::<Vec<_>>());
}
