//! Clock-selected instantiations of the shared implementations.
pub const CLOCK_PERIOD_PS: u64 = 40000;
pub mod comp {
    pub use txhdl::comp::*;
    pub type DefaultClock = crate::clocks::ClkSync25;
    pub type Reg<T, C = DefaultClock> = txhdl::comp::Reg<T, C>;
    pub type Regs<T, const N: usize, C = DefaultClock> = txhdl::comp::Regs<T, N, C>;
    pub type Mem<T, const N: usize, C = DefaultClock> = txhdl::comp::Mem<T, N, C>;
    pub type In<T, C = DefaultClock> = txhdl::comp::In<T, C>;
    pub type Out<T, C = DefaultClock> = txhdl::comp::Out<T, C>;
    pub type Rx<T, C = DefaultClock> = txhdl::comp::Rx<T, C>;
    pub type Tx<T, C = DefaultClock> = txhdl::comp::Tx<T, C>;
}
pub use crate::clock;
pub use crate::crc32;
pub use crate::crc32_parallel;
pub use crate::eth_rx;
pub use crate::eth_tx;
pub use crate::ipv4_rx;
pub use crate::ipv4_tx;
pub use crate::ipv6_rx;
pub use crate::ipv6_tx;
pub use crate::ntp_client;
pub use crate::ntp_server;
pub use crate::ntp_types;
pub use crate::refid;
pub use crate::root_distance;
pub use crate::stream;
pub use crate::stream32;
pub use crate::top_client;
pub use crate::udp4_tx;
pub use crate::udp6_rx;
pub use crate::udp6_tx;
#[path = "client_sync.rs"]
pub mod client_sync;
#[path = "clock_filter.rs"]
pub mod clock_filter;
#[path = "selection.rs"]
pub mod selection;
#[path = "servo.rs"]
pub mod servo;
#[path = "sync_state.rs"]
pub mod sync_state;
