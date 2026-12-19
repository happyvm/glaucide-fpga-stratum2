#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
#[path="support/native_tx_adapters.rs"]
mod tx_adapters;
use tx_adapters::Ip4 as Ipv4Tx;
#[path="support/native_rx_adapters.rs"]
mod adapters;
use adapters::V4 as Ipv4Rx;
include!("support/ipv4_cases.rs");

#[test]
fn rfc1071_ipv4_checksum_includes_every_option_word_under_stalls() {
    let mut frames = Vec::new();
    let mut expected = [Vec::new(), Vec::new()];
    let mut times = [Vec::new(), Vec::new()];
    for channel in 0..2 {
        let proto = [1, 17][channel];
        // Alternate short and long headers. The final 40-byte TLV forces
        // bit 20 of the unrolled sum, beyond the fixed prefix accumulator.
        for n in [0, 10, 1, 9, 2, 8, 3, 7, 4, 6, 5, 0] {
            let mut pkt = Pkt::new(proto, 7 + n);
            let payload = pkt.data.clone();
            if n != 0 {
                let mut options = vec![0xff; 4 * n];
                options[0] = 0x9e;
                options[1] = options.len() as u8;
                options.extend_from_slice(&payload);
                pkt.data = options;
            }
            pkt.vihl = 0x45 + n as u8;
            let mut good = pkt.frame();
            let header_len = 20 + 4 * n;
            good.bytes[10..12].fill(0);
            let words: Vec<_> = good.bytes[..header_len]
                .chunks_exact(2)
                .map(|w| u16::from_be_bytes([w[0], w[1]]))
                .collect();
            let checksum = ref_cksum(&words);
            if n == 10 {
                assert!(words.iter().map(|&w| u32::from(w)).sum::<u32>() >= 1 << 20);
            }
            good.bytes[10..12].copy_from_slice(&checksum.to_be_bytes());
            // Corrupt data only, leaving the TLV structure valid.
            for byte in std::iter::once(10).chain((23..header_len).step_by(4)) {
                let mut bad = good.clone();
                bad.bytes[byte] ^= 1;
                frames.push(bad);
            }
            times[channel].push(0x0123_4567_0000_0000u64 | frames.len() as u64);
            expected[channel].push(payload);
            frames.push(good);
        }
    }
    for gap in [0, 1] {
        let out = run_rx_split(&frames, gap, |t, c| (t + c) % 211 < 7, |t, c| (t + c) % 19 > 6);
        assert_eq!(out.timestamps, times);
        for c in 0..2 {
            assert_eq!(clean(&out, c), expected[c]);
        }
    }
}
