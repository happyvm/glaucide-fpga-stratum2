//! Direct word-stream coverage of the native ARP and echo engines.
#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use cosim::Running;
use ntp_fpga::arp32::ArpWord32;
use ntp_fpga::eth_rx::EthMeta;
use ntp_fpga::icmp_echo32::IcmpEcho32;
use ntp_fpga::icmpv6_32::Icmpv6Word32;
use ntp_fpga::ipv4_rx::IpMeta;
use ntp_fpga::ipv6_rx::Ip6Meta;
use ntp_fpga::stream32::FrameWord32;
use txhdl::comp::{chan, tie, DefaultClock, Unit};
use txhdl::types::{Bit, U};

fn words(bytes: &[u8], error: bool) -> Vec<FrameWord32> {
    bytes
        .chunks(4)
        .enumerate()
        .map(|(i, part)| {
            let mut data = [0; 4];
            data[..part.len()].copy_from_slice(part);
            let last = (i + 1) * 4 >= bytes.len();
            FrameWord32 {
                data: U::from(u32::from_be_bytes(data)),
                keep: U::from((15u8 << (4 - part.len())) & 15),
                last: Bit::from_bool(last),
                err: Bit::from_bool(last && error),
            }
        })
        .collect()
}

fn append(bytes: &mut Vec<u8>, word: FrameWord32) {
    let data = (word.data.raw() as u32).to_be_bytes();
    let valid = word.keep.raw().count_ones() as usize;
    bytes.extend_from_slice(&data[..valid]);
}

fn checksum(bytes: &[u8]) -> u16 {
    let mut total = 0u32;
    for pair in bytes.chunks(2) {
        total += u16::from_be_bytes([pair[0], pair.get(1).copied().unwrap_or(0)]) as u32;
        total = (total & 0xffff) + (total >> 16);
    }
    !(total as u16)
}

const LOCAL_MAC: u64 = 0x0200_0000_0001;
const PEER_MAC: u64 = 0x0200_0000_0002;
const LOCAL_IP: u32 = 0xc0000201;
const PEER_IP: u32 = 0xc0000202;

#[test]
fn arp_replies_with_seven_full_words_and_rejects_truncated_headers() {
    let mut request = vec![0, 1, 8, 0, 6, 4, 0, 1];
    request.extend_from_slice(&PEER_MAC.to_be_bytes()[2..]);
    request.extend_from_slice(&PEER_IP.to_be_bytes());
    request.extend_from_slice(&[0; 6]);
    request.extend_from_slice(&LOCAL_IP.to_be_bytes());
    let mut expected = vec![0, 1, 8, 0, 6, 4, 0, 2];
    expected.extend_from_slice(&LOCAL_MAC.to_be_bytes()[2..]);
    expected.extend_from_slice(&LOCAL_IP.to_be_bytes());
    expected.extend_from_slice(&PEER_MAC.to_be_bytes()[2..]);
    expected.extend_from_slice(&PEER_IP.to_be_bytes());
    for length in 24..=28 {
        let (mt, mr) = chan::<EthMeta, DefaultClock>();
        let (pt, pr) = chan::<FrameWord32, DefaultClock>();
        let (_rt, rr) = chan::<U<32>, DefaultClock>();
        let (_lt, lr) = chan::<U<32>, DefaultClock>();
        let (ht, hr) = chan();
        let (ot, or) = chan::<FrameWord32, DefaultClock>();
        let (st, _sr) = chan();
        let mut dut = ArpWord32::default();
        let mut sim = Running::new(cosim::replay_run!(
            dut,
            (
                mr,
                pr,
                tie(U::from(LOCAL_MAC)),
                tie(U::from(LOCAL_IP)),
                rr,
                lr,
                tie(Bit::Zero)
            ),
            (ht, ot, st)
        ));
        mt.send(EthMeta {
            rx_epoch: U::from(0u8),
            dst: U::from(0xffffffffffffu64),
            src: U::from(PEER_MAC),
            ethertype: U::from(0x0806u16),
            multicast: Bit::One,
            ts: U::from(0u8),
        });
        let input = words(&request[..length], false);
        let mut i = 0;
        let mut bytes = vec![];
        let mut headers = 0;
        for cycle in 0..80 {
            if i < input.len() && pt.ready().to_bool() {
                pt.send(input[i]);
                i += 1;
            }
            if hr.recv().is_some() {
                headers += 1;
            }
            if cycle % 3 != 1 {
                if let Some(word) = or.recv() {
                    assert_eq!(word.keep.raw(), 15);
                    assert!(!word.err.to_bool());
                    append(&mut bytes, word);
                    assert_eq!(word.last.to_bool(), bytes.len() == 28);
                }
            }
            sim.cycle();
        }
        assert_eq!(headers, usize::from(length == 28));
        assert_eq!(
            bytes,
            if length == 28 {
                expected.clone()
            } else {
                vec![]
            }
        );
    }
}

#[test]
fn ipv4_echo_all_final_lanes_survive_output_stalls() {
    for len in 8..12 {
        for corrupt in [false, true] {
            let mut input = vec![8, 0, 0, 0, 1, 2, 3, 4];
            input.extend((8..len).map(|i| i as u8));
            let ck = checksum(&input);
            input[2..4].copy_from_slice(&ck.to_be_bytes());
            if corrupt {
                input[len - 1] ^= 1;
            }
            let mut expected = input.clone();
            expected[0] = 0;
            expected[2..4].fill(0);
            let ck = checksum(&expected);
            expected[2..4].copy_from_slice(&ck.to_be_bytes());
            let (mt, mr) = chan::<IpMeta, DefaultClock>();
            let (pt, pr) = chan::<FrameWord32, DefaultClock>();
            let (ht, hr) = chan();
            let (ot, or) = chan::<FrameWord32, DefaultClock>();
            let mut dut = IcmpEcho32::default();
            let mut sim = Running::new(cosim::replay_run!(dut, (mr, pr), (ht, ot)));
            mt.send(IpMeta {
                rx_epoch: U::from(0u8),
                src: U::from(PEER_IP),
                dst: U::from(LOCAL_IP),
                proto: U::from(1u8),
                len: U::from(len),
                eth_src: U::from(PEER_MAC),
                ttl: U::from(64u8),
                rx_ts: U::from(0u8),
            });
            let input = words(&input, false);
            let mut i = 0;
            let mut output = vec![];
            let mut err = false;
            let mut headers = 0;
            for cycle in 0..40 {
                if i < input.len() && pt.ready().to_bool() {
                    pt.send(input[i]);
                    i += 1;
                }
                if hr.recv().is_some() {
                    headers += 1;
                }
                if cycle > 6 && cycle % 2 == 0 {
                    if let Some(word) = or.recv() {
                        err |= word.err.to_bool();
                        append(&mut output, word);
                    }
                }
                sim.cycle();
            }
            assert_eq!(headers, 1);
            assert_eq!(err, corrupt);
            assert_eq!(output.len(), len);
            if !corrupt {
                assert_eq!(output, expected);
            }
        }
    }
}

#[test]
fn ipv6_echo_preserves_an_odd_final_word() {
    const SRC: u128 = 0xfe80_0000_0000_0000_0000_0000_0000_0002;
    const DST: u128 = 0xfe80_0000_0000_0000_0000_0000_0000_0001;
    let mut input = vec![128, 0, 0, 0, 1, 2, 3, 4, 5];
    let mut pseudo = SRC.to_be_bytes().to_vec();
    pseudo.extend_from_slice(&DST.to_be_bytes());
    pseudo.extend_from_slice(&(input.len() as u32).to_be_bytes());
    pseudo.extend_from_slice(&[0, 0, 0, 58]);
    let mut request = pseudo.clone();
    request.extend_from_slice(&input);
    input[2..4].copy_from_slice(&checksum(&request).to_be_bytes());
    let mut expected = input.clone();
    expected[0] = 129;
    expected[2..4].fill(0);
    pseudo.extend_from_slice(&expected);
    expected[2..4].copy_from_slice(&checksum(&pseudo).to_be_bytes());
    let (mt, mr) = chan::<Ip6Meta, DefaultClock>();
    let (pt, pr) = chan::<FrameWord32, DefaultClock>();
    let (_rt, rr) = chan::<U<128>, DefaultClock>();
    let (ht, hr) = chan();
    let (ot, or) = chan::<FrameWord32, DefaultClock>();
    let (lt, _lr) = chan();
    let mut dut = Icmpv6Word32::default();
    let mut sim = Running::new(cosim::replay_run!(
        dut,
        (
            mr,
            pr,
            tie(U::from(DST)),
            tie(U::from(0u8)),
            tie(Bit::Zero),
            tie(U::from(LOCAL_MAC)),
            rr
        ),
        (ht, ot, lt)
    ));
    mt.send(Ip6Meta {
        rx_epoch: U::from(0u8),
        src: U::from(SRC),
        dst: U::from(DST),
        next: U::from(58u8),
        len: U::from(input.len()),
        hop: U::from(64u8),
        eth_src: U::from(PEER_MAC),
        multicast: Bit::Zero,
        rx_ts: U::from(0u8),
    });
    let input = words(&input, false);
    let mut i = 0;
    let mut output = vec![];
    let mut headers = 0;
    for cycle in 0..40 {
        if i < input.len() && pt.ready().to_bool() {
            pt.send(input[i]);
            i += 1;
        }
        if hr.recv().is_some() {
            headers += 1;
        }
        if cycle > 5 {
            if let Some(word) = or.recv() {
                assert!(!word.err.to_bool());
                append(&mut output, word);
            }
        }
        sim.cycle();
    }
    assert_eq!(headers, 1);
    assert_eq!(output, expected);
}
