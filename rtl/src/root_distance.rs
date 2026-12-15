// SPDX-License-Identifier: Apache-2.0
//! Exact early saturation for the selection root-distance arithmetic.
//! All terms are unsigned/nonnegative. Since the final result is capped at
//! 2^33-1, clipping each positive contribution at that cap cannot change it.
//! High operand bits signal saturation directly; only low-bit additions are
//! needed. The half-delay term keeps one extra bit before its division by2.
use txhdl::comp::{mux, Clock, DefaultClock, In, Unit};
use txhdl::types::{Bit, U};
use txhdl::{check, lower, Trace};
pub const MAX: u64 = 0x1_ffff_ffff;

#[lower]
pub fn clip(x: U<67>) -> U<33> {
    mux(
        Bit::from((x >> 33u32) != 0u8),
        U::<33>::from(MAX),
        x.slice::<0, 33>(),
    )
}
#[lower]
pub fn add_sat(a: U<33>, b: U<33>) -> U<33> {
    let wide = a.zext::<34>() + b.zext::<34>();
    mux(wide.bit(33), U::<33>::from(MAX), wide.slice::<0, 33>())
}
#[lower]
pub fn half_sat(root_delay: U<32>, delay: U<64>, min_disp: U<34>) -> U<33> {
    let high = Bit::from((root_delay >> 18u32) != 0u8) | Bit::from((delay >> 34u32) != 0u8);
    let sum =
        (root_delay.slice::<0, 18>().zext::<35>() << 16u32) + delay.slice::<0, 34>().zext::<35>();
    let wide = mux(sum < min_disp.zext::<35>(), min_disp.zext::<35>(), sum) >> 1u32;
    mux(
        high | wide.bit(33),
        U::<33>::from(MAX),
        wide.slice::<0, 33>(),
    )
}
#[lower]
pub fn disp_sat(root_disp: U<32>, disp: U<64>) -> U<33> {
    let high = Bit::from((root_disp >> 17u32) != 0u8) | Bit::from((disp >> 33u32) != 0u8);
    let wide =
        (root_disp.slice::<0, 17>().zext::<34>() << 16u32) + disp.slice::<0, 33>().zext::<34>();
    mux(
        high | wide.bit(33),
        U::<33>::from(MAX),
        wide.slice::<0, 33>(),
    )
}
#[lower]
pub fn jitter_sat(jitter: U<64>, rho: U<33>) -> U<33> {
    let high = Bit::from((jitter >> 33u32) != 0u8);
    let wide = jitter.slice::<0, 33>().zext::<34>() + rho.zext::<34>();
    mux(
        high | wide.bit(33),
        U::<33>::from(MAX),
        wide.slice::<0, 33>(),
    )
}
#[lower]
pub fn add_phi_sat(base: U<33>, phi: U<52>) -> U<33> {
    let high = Bit::from((phi >> 33u32) != 0u8);
    let wide = base.zext::<34>() + phi.slice::<0, 33>().zext::<34>();
    mux(
        high | wide.bit(33),
        U::<33>::from(MAX),
        wide.slice::<0, 33>(),
    )
}

/// Combinational equivalence against the original full 67-bit expression.
/// All operand bits are unconstrained, including the 34/33-bit configuration.
#[derive(Trace, Default)]
pub struct RootDistanceEquiv {}
#[lower]
impl
    Unit<
        (
            In<U<32>>,
            In<U<64>>,
            In<U<32>>,
            In<U<64>>,
            In<U<64>>,
            In<U<34>>,
            In<U<33>>,
            In<U<52>>,
            In<U<33>>,
        ),
        (),
    > for RootDistanceEquiv
{
    async fn run(
        &mut self,
        (rdl, dly, rds, dsp, jit, min_disp, rho, phi, limit): (
            In<U<32>>,
            In<U<64>>,
            In<U<32>>,
            In<U<64>>,
            In<U<64>>,
            In<U<34>>,
            In<U<33>>,
            In<U<52>>,
            In<U<33>>,
        ),
        _: (),
    ) {
        loop {
            DefaultClock::rising().await;
            let a = rdl.get();
            let b = dly.get();
            let c = rds.get();
            let d = dsp.get();
            let e = jit.get();
            let f = min_disp.get();
            let g = rho.get();
            let p = phi.get();
            let sum = (a.zext::<67>() << 16u32) + b.zext::<67>();
            let half = mux(sum < f.zext::<67>(), f.zext::<67>(), sum) >> 1u32;
            let plain = half
                + (((c.zext::<67>() << 16u32) + d.zext::<67>())
                    + (e.zext::<67>() + g.zext::<67>()));
            let compact = add_sat(half_sat(a, b, f), add_sat(disp_sat(c, d), jitter_sat(e, g)));
            check!(
                compact == clip(plain),
                "early saturation preserves the full root-distance base"
            );
            check!(
                add_phi_sat(compact, p) == clip(plain + p.zext::<67>()),
                "early saturation preserves the final distance including phi"
            );
            let full = plain + p.zext::<67>();
            let threshold = limit.get();
            check!(
                Bit::from(clip(full) < threshold) == Bit::from(full < threshold.zext::<67>()),
                "root-distance clipping preserves eligibility for every 33-bit threshold"
            );
        }
    }
}
