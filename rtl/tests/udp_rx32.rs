// SPDX-License-Identifier: Apache-2.0
#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use crate::cosim::Running;
use ntp_fpga::stream::Meta;
use ntp_fpga::stream32::FrameWord32;
use ntp_fpga::udp_rx32::UdpRx32;
use txhdl::comp::{chan, tie, DefaultClock, Unit};
use txhdl::types::{Bit, U};

fn checksum(data: &[u8], mut sum: u32) -> u16 {
    for w in data.chunks(2) {
        sum += ((w[0] as u32) << 8) | w.get(1).copied().unwrap_or(0) as u32;
    }
    while sum >> 16 != 0 {
        sum = (sum & 65535) + (sum >> 16);
    }
    !(sum as u16)
}
fn addr_sum(x: u128) -> u32 {
    (0..8).map(|i| ((x >> (16 * i)) & 65535) as u32).sum()
}
#[derive(Clone)]
struct Case {
    m: Meta,
    raw: Vec<u8>,
    input_err: bool,
    want: Option<(Vec<u8>, bool)>,
}
fn case(n: usize, v6: bool, id: u16) -> Case {
    let src = if v6 {
        0x20010db8000000000102030405060708u128
    } else {
        0xc0000263
    };
    let dst = if v6 {
        0x20010db8000000001112131415161718u128
    } else {
        0xc0000201
    };
    let m = Meta {
        family: Bit::from_bool(v6),
        src: U::from(src),
        dst: U::from(dst),
        len: U::from((n + 8) as u16),
        eth_src: U::from(0x020304050607u64),
        rx_ts: U::from(0x1234567800000000u64 + id as u64),
        ..Default::default()
    };
    let payload: Vec<_> = (0..n).map(|i| (i * 73 + id as usize) as u8).collect();
    let mut raw = Vec::new();
    raw.extend_from_slice(&(4000 + id).to_be_bytes());
    raw.extend_from_slice(&123u16.to_be_bytes());
    raw.extend_from_slice(&((n + 8) as u16).to_be_bytes());
    raw.extend_from_slice(&[0, 0]);
    raw.extend_from_slice(&payload);
    let ck = checksum(&raw, addr_sum(src) + addr_sum(dst) + 17 + (n + 8) as u32);
    raw[6..8].copy_from_slice(&if ck == 0 { 65535 } else { ck }.to_be_bytes());
    Case {
        m,
        raw,
        input_err: false,
        want: Some((payload, false)),
    }
}
fn words(c: &Case) -> Vec<FrameWord32> {
    c.raw
        .chunks(4)
        .enumerate()
        .map(|(i, w)| {
            let mut d = 0xdeddbbadu32;
            for (j, b) in w.iter().enumerate() {
                let sh = 24 - 8 * j;
                d = (d & !(255u32 << sh)) | ((*b as u32) << sh);
            }
            let last = i * 4 + w.len() == c.raw.len();
            FrameWord32 {
                data: U::from(d),
                keep: U::from((0xf0u8 >> w.len()) & 15),
                last: Bit::from_bool(last),
                err: Bit::from_bool(last && c.input_err),
            }
        })
        .collect()
}
fn exercise(cases: Vec<Case>, stalls: bool, rate: bool) -> Vec<usize> {
    let input: Vec<_> = cases.iter().flat_map(words).collect();
    let (mtx, mrx) = chan::<Meta, DefaultClock>();
    let (tx, rx) = chan::<FrameWord32, DefaultClock>();
    let (omtx, omrx) = chan::<Meta, DefaultClock>();
    let (otx, orx) = chan::<FrameWord32, DefaultClock>();
    let mut dut = UdpRx32::default();
    let mut sim = Running::new(crate::cosim::replay_run!(dut, (mrx, rx, tie(U::from(123u16))), (omtx, otx)));
    let want: Vec<_> = cases.iter().filter(|c| c.want.is_some()).collect();
    let (mut mi, mut wi) = (0, 0);
    let mut metas = Vec::new();
    let mut packets = Vec::new();
    let mut cur = Vec::new();
    let mut ticks = Vec::new();
    for t in 0..input.len() * 9 + 2000 {
        if mi < cases.len() && mtx.ready().to_bool() && (!stalls || t % 13 > 2) {
            mtx.send(cases[mi].m);
            mi += 1;
        }
        if wi < input.len() && tx.ready().to_bool() && (!stalls || t % 11 != 3) {
            tx.send(input[wi]);
            wi += 1;
        }
        if !stalls || t % 17 > 4 {
            if let Some(m) = omrx.recv() {
                metas.push(m);
            }
        }
        if !stalls || t % 19 > 5 {
            if let Some(w) = orx.recv() {
                let n = (w.keep.raw() as u32).count_ones();
                for j in 0..n {
                    cur.push((w.data.raw() >> (24 - 8 * j)) as u8);
                }
                ticks.push(t);
                assert!(!w.err.to_bool() || w.last.to_bool());
                if w.last.to_bool() {
                    packets.push((
                        std::mem::take(&mut cur),
                        w.err.to_bool(),
                        std::mem::take(&mut ticks),
                    ));
                }
            }
        }
        sim.cycle();
        if wi == input.len()
            && mi == cases.len()
            && metas.len() == want.len()
            && packets.len() == want.len()
            && t > input.len() + 100
        {
            break;
        }
    }
    assert_eq!(wi, input.len());
    assert_eq!(mi, cases.len());
    assert!(cur.is_empty());
    assert_eq!(metas.len(), want.len());
    assert_eq!(packets.len(), want.len());
    for ((m, (body, err, times)), c) in metas.iter().zip(packets.iter()).zip(want.iter()) {
        let (expected, expected_err) = c.want.as_ref().unwrap();
        assert_eq!(body, expected);
        assert_eq!(err, expected_err);
        assert_eq!(
            (m.family, m.src, m.dst, m.eth_src, m.rx_ts),
            (c.m.family, c.m.src, c.m.dst, c.m.eth_src, c.m.rx_ts)
        );
        assert_eq!(m.len.raw(), c.m.len.raw() - 8);
        assert_eq!(
            m.sport.raw(),
            u16::from_be_bytes([c.raw[0], c.raw[1]]) as u128
        );
        assert_eq!(m.dport.raw(), 123);
        if rate {
            for w in times[..times.len() - 1].windows(2) {
                assert_eq!(w[1], w[0] + 1, "body word bubble");
            }
        }
    }
    packets.iter().map(|(_,_,ticks)|*ticks.last().unwrap()).collect()
}

#[test]
fn all_payload_lengths_ipv4_ipv6_with_independent_stalls() {
    exercise(
        (1..=1510).map(|n| case(n, n % 2 == 0, n as u16)).collect(),
        true,
        false,
    );
}
#[test]
fn checksum_policy_length_errors_and_next_packet_recovery() {
    let mut cases = Vec::new();
    for v6 in [false, true] {
        let base = case(49, v6, 7);
        cases.push(base.clone());
        let mut bad = base.clone();
        bad.raw[13] ^= 1;
        bad.want.as_mut().unwrap().0[5] ^= 1;
        bad.want.as_mut().unwrap().1 = true;
        cases.push(bad);
        let mut bad = base.clone();
        bad.input_err = true;
        bad.want.as_mut().unwrap().1 = true;
        cases.push(bad);
        let mut zero = base.clone();
        zero.raw[6..8].fill(0);
        if v6 {
            zero.want = None;
        }
        cases.push(zero);
        let mut wrong_port = base.clone();
        wrong_port.raw[3] = 124;
        wrong_port.want = None;
        cases.push(wrong_port);
        let mut wrong_len = base.clone();
        wrong_len.raw[5] = 56;
        wrong_len.want = None;
        cases.push(wrong_len);
        let mut short = base.clone();
        short.raw.truncate(6);
        short.want = None;
        cases.push(short);
        let mut short = base.clone();
        short.raw.truncate(11);
        short.want = Some((base.raw[8..11].to_vec(), true));
        cases.push(short);
        let mut long = case(2, v6, 9);
        long.raw.extend_from_slice(&[11, 22, 33, 44, 55]);
        long.want.as_mut().unwrap().1 = true;
        cases.push(long);
        cases.push(case(48, v6, 11));
    }
    exercise(cases, true, false);
}
#[test]
fn payload_forwards_one_word_per_cycle_before_the_final_verdict() {
    exercise(vec![case(1510, false, 1), case(1509, true, 2)], false, true);
}
#[test]
fn lowers_with_native_checksum_branch() {
    let v = crate::cosim::generated("udp32", UdpRx32::verilog("udp32"));
    assert!(v.contains("module udp32_checksum("));
    assert!(v.contains("[37:0]"));
}

#[test]
fn ntp_sized_datagrams_fit_the_udp_stage_gigabit_cycle_budget() {
    let ends=exercise((0..256).map(|id|case(48,id%2!=0,id)).collect(),false,false);
    let gaps:Vec<_>=ends.windows(2).map(|w|w[1]-w[0]).collect();
    let lo=*gaps.iter().min().unwrap();let hi=*gaps.iter().max().unwrap();
    // An IPv4 NTP request occupies 94 Ethernet bytes including FCS, plus
    // 8 preamble/SFD and 12 IFG: 912ns at 1Gb/s, or 45.6 cycles at 50MHz.
    // This verifies the UDP stage's logical service rate only. Frequency
    // closure and the full Ethernet/IP/NTP chain remain separate checks.
    assert!(hi<=45,"UDP stage exceeds the 50MHz gigabit packet budget: {hi}");
    println!("UDP32 native, NTP-sized alternating IPv4/IPv6: {lo}..{hi} cycles/packet, always ready");
}
