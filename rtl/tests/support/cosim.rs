// SPDX-License-Identifier: Apache-2.0
//! Optional capture of one existing Rust simulation for Verilog replay.
use std::path::PathBuf;
use txhdl::comp::trace::{stop, Traceable, Fst};
use txhdl::comp::DefaultClock;
use txhdl::netlist::Lowered;

pub struct Capture;

impl Capture {
    pub fn start(
        lower: impl FnOnce() -> Lowered,
        probes: &[(&str, &dyn Traceable)],
    ) -> Option<Self> {
        let dir = PathBuf::from(std::env::var_os("GLAUCIDE_COSIM_DIR")?);
        std::fs::create_dir_all(&dir).expect("cosimulation directory");
        let trace = dir.join("trace.fst");
        // One independent simulation per process in the first version. Refuse
        // to overwrite a trace or silently claim coverage of a second bench.
        assert!(!trace.exists(), "multiple benches in one cosimulation test");
        let lowered = lower();
        std::fs::write(dir.join("dut.v"), lowered.verilog()).expect("generated Verilog");
        std::fs::write(dir.join("dut.ports"), lowered.ports_file()).expect("port metadata");
        let mut wave = Fst::new(trace.to_str().expect("UTF-8 waveform path"));
        wave.clock::<DefaultClock>();
        for (name, probe) in probes {
            // Fst::add accepts a sized Traceable; the adapter borrows the trait object.
            struct Probe<'a>(&'a dyn Traceable);
            impl Traceable for Probe<'_> {
                fn trace(&self, scope: &txhdl::comp::trace::Scope) {
                    self.0.trace(scope);
                }
            }
            wave.add(name, &Probe(*probe));
        }
        wave.start();
        Some(Self)
    }
}

impl Drop for Capture {
    fn drop(&mut self) {
        stop();
    }
}
