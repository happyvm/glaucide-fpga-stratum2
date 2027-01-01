// Simulation compatibility around the production native IP engines.
// These gearboxes exist only in tests to reuse every existing byte oracle.
use ntp_fpga::eth_rx::EthMeta;
use ntp_fpga::arp::ArpTiming;
use ntp_fpga::ipv4_tx::IpTxReq;
use ntp_fpga::ipv6_tx::Ip6TxReq;
use ntp_fpga::icmpv6::NdLearn;
use ntp_fpga::ipv4_rx::IpMeta;
use ntp_fpga::ipv6_rx::Ip6Meta;
use ntp_fpga::rx_layers32::{Ipv4Rx32, Ipv6Rx32};
use ntp_fpga::stream::{FrameByte, Meta};
use ntp_fpga::stream32::{FrameWord32, Pack32, Unpack32};
use txhdl::comp::{chan, join2, signal, tie, DefaultClock, In, Rx, Tx, Unit};
use txhdl::types::{Bit, U};
use txhdl::{lower, Trace};
#[derive(Trace, Default)]
pub struct V4 {
    pub pack: Pack32<DefaultClock>,
    pub native: Ipv4Rx32,
    pub i: Unpack32<DefaultClock>,
    pub u: Unpack32<DefaultClock>,
}
#[lower]
impl
    Unit<
        (Rx<EthMeta>, Rx<FrameByte>, In<U<32>>, In<U<32>>),
        (Tx<IpMeta>, Tx<FrameByte>, Tx<IpMeta>, Tx<FrameByte>),
    > for V4
{
    async fn run(
        &mut self,
        (em, bytes, ip, netmask): (Rx<EthMeta>, Rx<FrameByte>, In<U<32>>, In<U<32>>),
        (im, iw, um, uw): (Tx<IpMeta>, Tx<FrameByte>, Tx<IpMeta>, Tx<FrameByte>),
    ) {
        let (pt, pr) = chan::<FrameWord32, DefaultClock>();
        let (it, ir) = chan::<FrameWord32, DefaultClock>();
        let (ut, ur) = chan::<FrameWord32, DefaultClock>();
        join2(
            self.pack.run(bytes, pt),
            join2(
                self.native.run((em, pr, ip, netmask), (im, it, um, ut)),
                join2(self.i.run(ir, iw), self.u.run(ur, uw)),
            ),
        )
        .await;
    }
}
#[derive(Trace, Default)]
pub struct V6 {
    pub pack: Pack32<DefaultClock>,
    pub native: Ipv6Rx32,
    pub i: Unpack32<DefaultClock>,
    pub u: Unpack32<DefaultClock>,
}
#[lower]
impl
    Unit<
        (
            Rx<EthMeta>,
            Rx<FrameByte>,
            In<U<128>>,
            In<U<128>>,
            In<Bit>,
            In<U<24>>,
        ),
        (Tx<Ip6Meta>, Tx<FrameByte>, Tx<Ip6Meta>, Tx<FrameByte>),
    > for V6
{
    async fn run(
        &mut self,
        (em, bytes, ll, gua, gv, sn): (
            Rx<EthMeta>,
            Rx<FrameByte>,
            In<U<128>>,
            In<U<128>>,
            In<Bit>,
            In<U<24>>,
        ),
        (im, iw, um, uw): (Tx<Ip6Meta>, Tx<FrameByte>, Tx<Ip6Meta>, Tx<FrameByte>),
    ) {
        let (pt, pr) = chan::<FrameWord32, DefaultClock>();
        let (it, ir) = chan::<FrameWord32, DefaultClock>();
        let (ut, ur) = chan::<FrameWord32, DefaultClock>();
        join2(
            self.pack.run(bytes, pt),
            join2(
                self.native.run((em, pr, ll, gua, gv, sn), (im, it, um, ut)),
                join2(self.i.run(ir, iw), self.u.run(ur, uw)),
            ),
        )
        .await;
    }
}
#[derive(Trace, Default)]
pub struct Eth {
    pub pack: Pack32<DefaultClock>,
    pub native: ntp_fpga::eth_rx32::EthRx32,
    pub a: Unpack32<DefaultClock>,
    pub v: Unpack32<DefaultClock>,
    pub s: Unpack32<DefaultClock>,
}
#[lower]
impl
    Unit<
        (
            Rx<FrameByte>,
            In<U<48>>,
            In<U<24>>,
            Rx<ntp_fpga::stream::RxStamp>,
        ),
        (
            Tx<EthMeta>,
            Tx<FrameByte>,
            Tx<EthMeta>,
            Tx<FrameByte>,
            Tx<EthMeta>,
            Tx<FrameByte>,
        ),
    > for Eth
{
    async fn run(
        &mut self,
        (frames, mac, sn, stamps): (
            Rx<FrameByte>,
            In<U<48>>,
            In<U<24>>,
            Rx<ntp_fpga::stream::RxStamp>,
        ),
        (am, ap, vm, vp, sm, sp): (
            Tx<EthMeta>,
            Tx<FrameByte>,
            Tx<EthMeta>,
            Tx<FrameByte>,
            Tx<EthMeta>,
            Tx<FrameByte>,
        ),
    ) {
        let (wt, wr) = chan::<FrameWord32, DefaultClock>();
        let (at, ar) = chan::<FrameWord32, DefaultClock>();
        let (vt, vr) = chan::<FrameWord32, DefaultClock>();
        let (st, sr) = chan::<FrameWord32, DefaultClock>();
        join2(
            self.pack.run(frames, wt),
            join2(
                self.native
                    .run((wr, mac, sn, stamps), (am, at, vm, vt, sm, st)),
                join2(
                    self.a.run(ar, ap),
                    join2(self.v.run(vr, vp), self.s.run(sr, sp)),
                ),
            ),
        )
        .await;
    }
}


#[derive(Trace, Default)]
pub struct Udp4 {
    pub metadata: ntp_fpga::udp_meta32::Meta4,
    pub pack: Pack32<DefaultClock>,
    pub native: ntp_fpga::udp_rx32::UdpRx32,
    pub unpack: Unpack32<DefaultClock>,
}
#[lower]
impl Unit<(Rx<IpMeta>, Rx<FrameByte>), (Tx<Meta>, Tx<FrameByte>)> for Udp4 {
    async fn run(&mut self, (meta, data): (Rx<IpMeta>, Rx<FrameByte>), (out_meta, out): (Tx<Meta>, Tx<FrameByte>)) {
        let (mt, mr) = chan::<Meta, DefaultClock>();
        let (wt, wr) = chan::<FrameWord32, DefaultClock>();
        let (pt, pr) = chan::<FrameWord32, DefaultClock>();
        join2(self.metadata.run(meta, mt), join2(self.pack.run(data, wt),
            join2(self.native.run((mr, wr, tie(U::<16>::from(123u16))), (out_meta, pt)), self.unpack.run(pr, out)))).await;
    }
}


#[derive(Trace, Default)]
pub struct Udp6 {
    pub metadata: ntp_fpga::udp_meta32::Meta6,
    pub pack: Pack32<DefaultClock>,
    pub native: ntp_fpga::udp_rx32::UdpRx32,
    pub unpack: Unpack32<DefaultClock>,
}
#[lower]
impl Unit<(Rx<Ip6Meta>, Rx<FrameByte>), (Tx<Meta>, Tx<FrameByte>)> for Udp6 {
    async fn run(&mut self, (meta, data): (Rx<Ip6Meta>, Rx<FrameByte>), (out_meta, out): (Tx<Meta>, Tx<FrameByte>)) {
        let (mt, mr) = chan::<Meta, DefaultClock>();
        let (wt, wr) = chan::<FrameWord32, DefaultClock>();
        let (pt, pr) = chan::<FrameWord32, DefaultClock>();
        join2(self.metadata.run(meta, mt), join2(self.pack.run(data, wt),
            join2(self.native.run((mr, wr, tie(U::<16>::from(123u16))), (out_meta, pt)), self.unpack.run(pr, out)))).await;
    }
}


#[derive(Trace, Default)]
pub struct Icmp4 {
    pub errors: ntp_fpga::ntp_icmp::NtpIcmp<false>,
    pub pack: Pack32<DefaultClock>,
    pub native: ntp_fpga::icmp_echo32::IcmpEcho32,
    pub unpack: Unpack32<DefaultClock>,
}
#[lower]
impl Unit<(Rx<IpMeta>, Rx<FrameByte>), (Tx<IpTxReq>, Tx<FrameByte>)> for Icmp4 {
    async fn run(&mut self, (meta, data): (Rx<IpMeta>, Rx<FrameByte>), (req, out): (Tx<IpTxReq>, Tx<FrameByte>)) {
        let (wt, wr) = chan::<FrameWord32, DefaultClock>();
        let (pt, pr) = chan::<FrameWord32, DefaultClock>();
        let (beat_o, beat) = signal::<U<39>, DefaultClock>();
        let (dst_o, dst) = signal::<U<128>, DefaultClock>();
        join2(self.pack.run(data, wt), join2(join2(self.native.run((meta, wr), (req, pt, beat_o, dst_o)), self.errors.run((beat, dst), ())), self.unpack.run(pr, out))).await;
    }
}

#[derive(Trace, Default)]
pub struct Icmp6<T: ArpTiming> {
    pub errors: ntp_fpga::ntp_icmp::NtpIcmp<true>,
    pub pack: Pack32<DefaultClock>,
    pub native: ntp_fpga::icmpv6_32::Icmpv6Word32With<T>,
    pub unpack: Unpack32<DefaultClock>,
}
#[lower]
impl<T: ArpTiming> Unit<
    (Rx<Ip6Meta>, Rx<FrameByte>, In<U<128>>, In<U<128>>, In<Bit>, In<U<48>>, Rx<U<128>>, In<Bit>),
    (Tx<Ip6TxReq>, Tx<FrameByte>, Tx<NdLearn>)
> for Icmp6<T> {
    async fn run(&mut self, (meta, data, ll, gua, gv, mac, resolve, nd_sfd):
        (Rx<Ip6Meta>, Rx<FrameByte>, In<U<128>>, In<U<128>>, In<Bit>, In<U<48>>, Rx<U<128>>, In<Bit>),
        (req, out, learn): (Tx<Ip6TxReq>, Tx<FrameByte>, Tx<NdLearn>)) {
        let (wt, wr) = chan::<FrameWord32, DefaultClock>();
        let (pt, pr) = chan::<FrameWord32, DefaultClock>();
        let (beat_o, beat) = signal::<U<39>, DefaultClock>();
        let (dst_o, dst) = signal::<U<128>, DefaultClock>();
        let (result_o, _result) = signal::<U<2>, DefaultClock>();
        let (flight_o, _flight) = signal::<Bit, DefaultClock>();
        let (nud_o, _nud) = signal::<U<3>, DefaultClock>();
        let (dad_o, _dad) = signal::<U<2>, DefaultClock>();
        join2(self.pack.run(data, wt), join2(join2(self.native.run((meta, wr, ll, gua, gv, mac, resolve, nd_sfd, tie(Bit::Zero), tie(U::<8>::from(0u8)), tie(Bit::Zero), tie(U::<128>::from(0u8)), tie(U::<48>::from(0u8))), (req, pt, learn, beat_o, dst_o, result_o, flight_o, dad_o, nud_o)), self.errors.run((beat, dst), ())), self.unpack.run(pr, out))).await;
    }
}
