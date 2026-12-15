// SPDX-License-Identifier: Apache-2.0
//! Static configuration driver, clock selected by its containing domain.
use super::comp::{Clock, DefaultClock, Out, Unit};
use crate::config::*;
use std::marker::PhantomData;
use txhdl::types::{Bit, U};
use txhdl::{check, lower, Trace};
/// The configuration unit. Drives the wires of the set `C`.
#[derive(Trace)]
pub struct Config<C: ConfigSet> {
    _c: PhantomData<C>,
}

impl<C: ConfigSet> Config<C> {
    /// The derived constants, computed once here so that the lowered body
    /// only names constants.
    const LL: u128 = eui64_link_local(C::LOCAL_MAC);
    const GUA: u128 = C::LOCAL_GUA;
    const SN: u32 = solicited_node_low24(Self::LL);
}

impl<C: ConfigSet> Default for Config<C> {
    fn default() -> Self {
        // Forces the compile-time checks of the set when a unit is built.
        let () = Checks::<C>::OK;
        Config { _c: PhantomData }
    }
}

#[lower]
impl<C: ConfigSet>
    Unit<
        (),
        (
            Out<U<48>>,
            Out<U<32>>,
            Out<U<128>>,
            Out<U<128>>,
            Out<Bit>,
            Out<U<24>>,
            Out<U<32>>,
            Out<U<128>>,
            Out<U<32>>,
            Out<U<128>>,
            Out<Bit>,
            Out<Bit>,
            Out<U<128>>,
            Out<Bit>,
            Out<Bit>,
            Out<U<128>>,
            Out<Bit>,
            Out<Bit>,
            Out<U<128>>,
            Out<Bit>,
            Out<Bit>,
            Out<U<8>>,
            Out<U<8>>,
            Out<U<16>>,
        ),
    > for Config<C>
{
    async fn run(
        &mut self,
        _inputs: (),
        (
            local_mac,
            local_ip4,
            local_ll,
            local_gua,
            gua_valid,
            sn_low,
            gateway,
            gateway6,
            netmask,
            up0_addr,
            up0_v6,
            up0_en,
            up1_addr,
            up1_v6,
            up1_en,
            up2_addr,
            up2_v6,
            up2_en,
            up3_addr,
            up3_v6,
            up3_en,
            poll_log2,
            precision,
            rate_limit,
        ): (
            Out<U<48>>,
            Out<U<32>>,
            Out<U<128>>,
            Out<U<128>>,
            Out<Bit>,
            Out<U<24>>,
            Out<U<32>>,
            Out<U<128>>,
            Out<U<32>>,
            Out<U<128>>,
            Out<Bit>,
            Out<Bit>,
            Out<U<128>>,
            Out<Bit>,
            Out<Bit>,
            Out<U<128>>,
            Out<Bit>,
            Out<Bit>,
            Out<U<128>>,
            Out<Bit>,
            Out<Bit>,
            Out<U<8>>,
            Out<U<8>>,
            Out<U<16>>,
        ),
    ) {
        loop {
            DefaultClock::rising().await;
            // Guarantees (formal, written by the orchestrator): the texts are
            // exactly those of the `assume!`s of the consumers, so that
            // tools/formal/contracts.py pairs them.
            check!(
                !U::<48>::new(C::LOCAL_MAC as u128).bit(40),
                "local_mac is a unicast address (group bit clear)"
            );
            check!(
                U::<24>::new(Self::SN as u128) == U::<24>::new((Self::GUA & 0xFF_FFFF) as u128),
                "sn_low is the low 24 bits of both of our IPv6 addresses"
            );
            check!(
                U::<8>::new((C::GATEWAY_IP6 >> 120) as u128) != U::<8>::new(0xFF),
                "the IPv6 gateway is not a multicast address (ff00::/8)"
            );
            check!(
                U::<128>::new(C::GATEWAY_IP6) != U::<128>::new(0),
                "the IPv6 gateway is not the unspecified address ::"
            );
            local_mac.set(U::<48>::new(C::LOCAL_MAC as u128));
            local_ip4.set(U::<32>::new(C::LOCAL_IP4 as u128));
            local_ll.set(U::<128>::new(Self::LL));
            local_gua.set(U::<128>::new(Self::GUA));
            gua_valid.set(Bit::from_bool(C::GUA_ENABLED));
            sn_low.set(U::<24>::new(Self::SN as u128));
            gateway.set(U::<32>::new(C::GATEWAY_IP4 as u128));
            gateway6.set(U::<128>::new(C::GATEWAY_IP6));
            netmask.set(U::<32>::new(C::NETMASK4 as u128));
            up0_addr.set(U::<128>::new(C::UPSTREAM[0].1));
            up0_v6.set(Bit::from_bool(C::UPSTREAM[0].0));
            up0_en.set(Bit::from_bool(C::UPSTREAM[0].2));
            up1_addr.set(U::<128>::new(C::UPSTREAM[1].1));
            up1_v6.set(Bit::from_bool(C::UPSTREAM[1].0));
            up1_en.set(Bit::from_bool(C::UPSTREAM[1].2));
            up2_addr.set(U::<128>::new(C::UPSTREAM[2].1));
            up2_v6.set(Bit::from_bool(C::UPSTREAM[2].0));
            up2_en.set(Bit::from_bool(C::UPSTREAM[2].2));
            up3_addr.set(U::<128>::new(C::UPSTREAM[3].1));
            up3_v6.set(Bit::from_bool(C::UPSTREAM[3].0));
            up3_en.set(Bit::from_bool(C::UPSTREAM[3].2));
            poll_log2.set(U::<8>::new(C::POLL_LOG2 as u128));
            precision.set(U::<8>::new(C::PRECISION_LOG2 as u8 as u128));
            rate_limit.set(U::<16>::new(C::RATE_LIMIT_PER_S as u128));
        }
    }
}
