// SPDX-License-Identifier: Apache-2.0
/// Read a live row of the selection RAM while the simulator owns the core.
struct PeerWord<T: Copy, C: Clock = txhdl::comp::DefaultClock>(txhdl::comp::Mem<T, 4, C>, usize);

impl<T: Copy, C: Clock> Clone for PeerWord<T, C> {
    fn clone(&self) -> Self {
        Self(self.0.clone(), self.1)
    }
}

impl<T: Copy + 'static, C: Clock> PeerWord<T, C> {
    fn get(&self) -> T {
        self.0.read(self.1)
    }
}
