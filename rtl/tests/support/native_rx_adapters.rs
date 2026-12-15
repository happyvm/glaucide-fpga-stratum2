// Simulation compatibility around the production native IP engines.
// These gearboxes exist only in tests to reuse every existing byte oracle.
use ntp_fpga::eth_rx::EthMeta;
use ntp_fpga::ipv4_rx::IpMeta;
use ntp_fpga::ipv6_rx::Ip6Meta;
use ntp_fpga::rx_layers32::{Ipv4Rx32, Ipv6Rx32};
use ntp_fpga::stream::FrameByte;
use ntp_fpga::stream32::{FrameWord32, Pack32, Unpack32};
use txhdl::comp::{chan, join2, DefaultClock, In, Rx, Tx, Unit};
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
        (Rx<EthMeta>, Rx<FrameByte>, In<U<32>>),
        (Tx<IpMeta>, Tx<FrameByte>, Tx<IpMeta>, Tx<FrameByte>),
    > for V4
{
    async fn run(
        &mut self,
        (em, bytes, ip): (Rx<EthMeta>, Rx<FrameByte>, In<U<32>>),
        (im, iw, um, uw): (Tx<IpMeta>, Tx<FrameByte>, Tx<IpMeta>, Tx<FrameByte>),
    ) {
        let (pt, pr) = chan::<FrameWord32, DefaultClock>();
        let (it, ir) = chan::<FrameWord32, DefaultClock>();
        let (ut, ur) = chan::<FrameWord32, DefaultClock>();
        join2(
            self.pack.run(bytes, pt),
            join2(
                self.native.run((em, pr, ip), (im, it, um, ut)),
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
            Rx<ntp_fpga::stream::Ts>,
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
            Rx<ntp_fpga::stream::Ts>,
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
