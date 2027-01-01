// SPDX-License-Identifier: Apache-2.0
//! Asynchronous UDP errors for the single NTP application. One independent
//! receiver per IP family. No feedback into time, KoD, reach or retry state.
//! A notice describes an endpoint, not proof that a particular poll failed.
use super::comp::{mux, Clock, DefaultClock, In, Reg, Unit};
use super::csum::csum_ok;
use super::csum32::word_sum;
use txhdl::types::{Bit, U};
use txhdl::{check, cover, lower, with, Trace};

/// A passive tap of each accepted ICMP beat. Only the terminal beat carries
/// the frame/checksum verdict. Neither a bubble nor a stalled word advances it.
#[lower]
pub fn tap(data: U<32>, take: Bit, last: Bit, keep: U<4>, valid: Bit) -> U<39> {
    let beat = data
        .concat::<4, 36>(keep)
        .concat::<1, 37>(take.zext::<1>())
        .concat::<1, 38>(last.zext::<1>())
        .concat::<1, 39>((last & valid).zext::<1>());
    mux(take, beat, U::<39>::from(0u8))
}

/// Receive only quotes of headers this application emits (IHL=5, UDP
/// directly after the base IPv6 header). A router can be the ICMP sender.
/// The source of the quoted packet must equal our outer destination.
#[derive(Trace, Default)]
pub struct NtpIcmp<const V6: bool> {
    pub index: Reg<U<4>>,
    pub candidate: Reg<Bit>,
    pub local: Reg<U<128>>,
    pub remote: Reg<U<128>>,
    pub ports: Reg<U<32>>,
    pub kind: Reg<U<16>>,
    pub info: Reg<U<32>>,
    pub len: Reg<U<16>>,
    pub sum: Reg<U<32>>,
    // Application diagnostics. The tuple is deliberately not used to change
    // an association. It may have been recycled before the error arrived.
    pub notice: Reg<Bit>,
    pub error_count: Reg<U<16>>,
    pub last_local: Reg<U<128>>,
    pub last_remote: Reg<U<128>>,
    pub last_ports: Reg<U<32>>,
    pub last_kind: Reg<U<16>>,
    pub last_info: Reg<U<32>>,
}

#[lower]
impl<const V6: bool> Unit<(In<U<39>>, In<U<128>>), ()> for NtpIcmp<V6> {
    async fn run(&mut self, (beat, destination): (In<U<39>>, In<U<128>>), _out: ()) {
        loop {
            DefaultClock::rising().await;
            let bus = beat.get();
            let take = bus.bit(2);
            let last = bus.bit(1);
            let keep = bus.slice::<3, 4>();
            let full = Bit::from(keep == 15u8);
            let data = bus.slice::<7, 32>();
            let i = self.index.get();
            let first = Bit::from(i == 0u8);
            let v6 = Bit::from_bool(V6);
            let typ = data.slice::<24, 8>();
            let error4 = Bit::from(typ == 3u8)
                | Bit::from(typ == 5u8)
                | Bit::from(typ == 11u8)
                | Bit::from(typ == 12u8);
            // RFC 4443 section 2.4 includes unknown error types.
            let error6 = !typ.bit(7) & Bit::from(destination.get().slice::<120, 8>() != 255u8);
            let at_ports = mux(v6, Bit::from(i == 12u8), Bit::from(i == 7u8));
            let at_length = mux(v6, Bit::from(i == 13u8), Bit::from(i == 8u8));
            let beyond = mux(v6, Bit::from(i > 12u8), Bit::from(i > 7u8));
            let local = self.local.get();
            let src_high = mux(i == 4u8, local.slice::<96, 32>(), local.slice::<64, 32>());
            let src_low = mux(i == 6u8, local.slice::<32, 32>(), local.slice::<0, 32>());
            let src = mux(i < 6u8, src_high, src_low);
            let valid6 = (Bit::from(i != 2u8) | Bit::from(data.slice::<28, 4>() == 6u8))
                & (Bit::from(i != 3u8)
                    | (Bit::from(data.slice::<8, 8>() == 17u8)
                        & Bit::from(data.slice::<16, 16>() >= 8u8)))
                & (Bit::from(i < 4u8) | Bit::from(i > 7u8) | Bit::from(data == src));
            let valid4 = (Bit::from(i != 2u8)
                | (Bit::from(typ == 0x45u8) & Bit::from(data.slice::<0, 16>() >= 28u8)))
                & (Bit::from(i != 3u8) | Bit::from((data & 0x3fffu32) == 0u8))
                & (Bit::from(i != 4u8) | Bit::from(data.slice::<16, 8>() == 17u8))
                & (Bit::from(i != 5u8) | Bit::from(data == local.slice::<0, 32>()))
                & (!at_ports | csum_ok(self.sum.get()));
            let length = mux(v6, data.slice::<16, 16>(), data.slice::<0, 16>() - 20u8);
            // Match the native UDP listen policy in the original TX direction.
            let sport = data.slice::<16, 16>();
            let dport = data.slice::<0, 16>();
            let ntp = Bit::from(sport == 123u16)
                | (Bit::from(sport >= 49152u16) & Bit::from(dport == 123u16));
            let valid = mux(first, mux(v6, error6, error4), self.candidate.get())
                & mux(v6, valid6, valid4)
                & (beyond | full)
                & (!at_ports | ntp)
                & (!at_length | !keep.bit(2) | Bit::from(sport == self.len.get()));
            // The first four UDP bytes suffice to identify a socket even
            // when the original datagram was truncated inside the quote.
            let deliver = take & last & bus.bit(0) & valid & (at_ports | beyond);
            let tail = mux(
                v6,
                Bit::from(i >= 8u8) & Bit::from(i <= 11u8),
                Bit::from(i == 6u8),
            );
            let sum = mux(i == 2u8, U::<32>::from(0u8), self.sum.get())
                + word_sum(data, U::<4>::from(15u8));
            check!(
                !deliver | (take & last & bus.bit(0)),
                "only checked ICMP ends notify NTP"
            );
            cover!(deliver, "an ICMP quote reaches the NTP application");
            with!(self <= {
                notice: deliver,
                take ? {
                    index: mux(last, U::<4>::from(0u8), mux(i == 15u8, i, i + 1u8)),
                    candidate: valid,
                },
                take & first ? {local:destination.get(), kind:data.slice::<16,16>(), remote:U::<128>::from(0u8)},
                take & Bit::from(i == 1u8) ? info:data,
                take & mux(v6, Bit::from(i == 3u8), Bit::from(i == 2u8)) ? len:length,
                take & !v6 & Bit::from(i >= 2u8) & Bit::from(i <= 6u8) ? sum:sum,
                take & tail ? remote:(self.remote.get() << 32u32) | data.zext::<128>(),
                take & at_ports ? ports:data,
                deliver ? {
                    error_count:self.error_count.get() + 1u8,
                    last_local:local, last_remote:self.remote.get(),
                    last_ports:mux(at_ports, data, self.ports.get()),
                    last_kind:self.kind.get(), last_info:self.info.get(),
                },
            });
        }
    }
}
