// SPDX-License-Identifier: Apache-2.0
//! Optional Verilog replay for existing Rust benches using TxHDL public APIs.
use std::cell::{Cell, RefCell};
use std::collections::{BTreeMap, BTreeSet};
use std::future::Future;
use std::io::{BufWriter, Write};
use std::path::PathBuf;
use txhdl::comp::trace::{collect, Kind, Probe, Traceable};
use txhdl::comp::{self, Clock, DefaultClock, In, Out, Rx, Tx};
use txhdl::netlist::{Lower, Lowered};
use txhdl::types::{Transaction, Value};

pub struct Port<'a> {
    probe: &'a dyn Traceable,
    clock: &'static str,
    period: u64,
    phase: u64,
}

pub trait Ports {
    fn flatten<'a>(&'a self, out: &mut Vec<Port<'a>>);
}

macro_rules! leaf {
    ($port:ident, $($bound:ident),+) => {
        impl<T: $($bound +)+ 'static, C: Clock> Ports for $port<T, C> {
            fn flatten<'a>(&'a self, out: &mut Vec<Port<'a>>) {
                out.push(Port { probe: self, clock: C::NAME, period: C::PERIOD, phase: C::PHASE });
            }
        }
    };
}
leaf!(In, Value);
leaf!(Out, Value);
leaf!(Rx, Value, Transaction);
leaf!(Tx, Value, Transaction);
impl Ports for () {
    fn flatten<'a>(&'a self, _: &mut Vec<Port<'a>>) {}
}
macro_rules! tuple {
    ($($name:ident:$index:tt),+) => {
        impl<$($name: Ports),+> Ports for ($($name,)+) {
            fn flatten<'a>(&'a self, out: &mut Vec<Port<'a>>) {
                $(self.$index.flatten(out);)+
            }
        }
    };
}
macro_rules! tuples {
    ([$($done:tt)*] $name:ident:$index:tt $(,$rest:ident:$ri:tt)*) => {
        tuple!($($done)* $name:$index);
        tuples!([$($done)* $name:$index,] $($rest:$ri),*);
    };
    ([$($done:tt)*]) => {};
}
tuples!([] A:0,B:1,C:2,D:3,E:4,F:5,G:6,H:7,I:8,J:9,K:10,L:11,M:12,N:13,O:14,P:15,Q:16,R:17,S:18,T:19,U:20,V:21,W:22,X:23,Y:24,Z:25,AA:26,AB:27,AC:28,AD:29,AE:30,AF:31,AG:32,AH:33,AI:34,AJ:35,AK:36,AL:37,AM:38,AN:39);

struct DynProbe<'a>(&'a dyn Traceable);
impl Traceable for DynProbe<'_> {
    fn trace(&self, scope: &comp::trace::Scope) {
        self.0.trace(scope);
    }
}

struct Sample {
    name: String,
    width: usize,
    read: Box<dyn Fn(u64) -> String>,
    previous: String,
}
impl Sample {
    fn probe(p: Probe) -> Self {
        Self {
            name: p.path,
            width: p.width,
            read: Box::new(move |_| (p.sample)()),
            previous: String::new(),
        }
    }
}

struct Recorder {
    output: BufWriter<std::fs::File>,
    samples: Vec<Sample>,
    next_tick: u64,
    scale: u64,
}

impl Recorder {
    fn record(&mut self, now: u64) {
        for sub in 0..self.scale {
            writeln!(self.output, "#{}", self.next_tick).unwrap();
            // Preserve a sample at every tick even when all DUT signals hold.
            writeln!(self.output, "{}tick_marker", self.next_tick & 1).unwrap();
            self.next_tick += 1;
            for (i, sample) in self.samples.iter_mut().enumerate() {
                let bits = (sample.read)(now * self.scale + sub);
                if bits != sample.previous {
                    assert_eq!(bits.len(), sample.width, "{}", sample.name);
                    writeln!(self.output, "b{bits} s{i}").unwrap();
                    sample.previous = bits;
                }
            }
        }
    }
}

thread_local! {
    static PENDING: RefCell<Vec<Recorder>> = const { RefCell::new(Vec::new()) };
    static SERIAL: Cell<usize> = const { Cell::new(0) };
    static ACTIVE: RefCell<Vec<Recorder>> = const { RefCell::new(Vec::new()) };
    static INSTALLED: Cell<bool> = const { Cell::new(false) };
    static LOWERED: RefCell<BTreeMap<&'static str, Lowered>> = const { RefCell::new(BTreeMap::new()) };
    static ARTIFACTS: RefCell<BTreeMap<(&'static str, Vec<(String, String)>), PathBuf>> = const { RefCell::new(BTreeMap::new()) };
    static MEMORIES: RefCell<Vec<(String, Vec<u128>)>> = const { RefCell::new(Vec::new()) };
}

/// Build a fixture ROM and record its words for the next registered DUT.
/// TxHDL memory contents are intentionally absent from waveform probes.
pub fn seeded_memory<const N: usize, C: Clock>(
    path: &str,
    words: &[txhdl::types::U<128>],
) -> comp::Mem<txhdl::types::U<128>, N, C> {
    if std::env::var_os("GLAUCIDE_COSIM_DIR").is_some() {
        MEMORIES.with(|pending| {
            pending
                .borrow_mut()
                .push((path.to_owned(), words.iter().map(|w| w.raw()).collect()));
        });
    }
    comp::Mem::with(words)
}

fn initialize_memory(unit: &mut Lowered, path: &str, words: &[u128]) {
    if let Some((child, rest)) = path.split_once('.') {
        let nested = unit
            .instances
            .iter_mut()
            .find(|i| i.name == child)
            .unwrap_or_else(|| panic!("unknown fixture memory child {child}"));
        initialize_memory(&mut nested.unit, rest, words);
    } else {
        unit.init.retain(|(name, _)| name != path);
        unit.init(path, words);
    }
}

fn next_dir(root: PathBuf) -> PathBuf {
    let index = SERIAL.with(|n| {
        let old = n.get();
        n.set(old + 1);
        old
    });
    let dir = root.join(format!("bench-{index:04}"));
    std::fs::create_dir(&dir).expect("new replay directory");
    dir
}

fn initialize(unit: &mut Lowered, prefix: &str, probes: &[Probe]) {
    for (name, kind, _, _) in &unit.fields {
        if *kind != Some(Kind::Reg) {
            continue;
        }
        if let Some(p) = probes.iter().find(|p| p.path == format!("{prefix}.{name}")) {
            let bits = (p.sample)();
            if let Some((_, value)) = unit.init_regs.iter_mut().find(|(n, _)| n == name) {
                *value = bits;
            } else if bits.bytes().any(|b| b != b'0') {
                unit.init_regs.push((name.to_string(), bits));
            }
        }
    }
    for child in &mut unit.instances {
        initialize(&mut child.unit, &format!("{prefix}.{}", child.name), probes);
    }
}

/// Record the DUT and its exact port values; `run` is still the original future.
pub fn register<U: Lower + Traceable, I: Ports, O: Ports>(unit: &U, input: &I, output: &O) {
    let Some(root) = std::env::var_os("GLAUCIDE_COSIM_DIR") else {
        return;
    };
    let dir = next_dir(PathBuf::from(root));
    let type_name = std::any::type_name::<U>();
    let mut lowered = LOWERED.with(|cache| {
        cache
            .borrow_mut()
            .entry(type_name)
            .or_insert_with(|| U::lowered_as("dut"))
            .clone()
    });
    let internal = collect("dut", unit);
    // Some original tests seed registers/clock state before running the DUT.
    // Reproduce that initial state in the replay instance, including children.
    initialize(&mut lowered, "dut", &internal);
    MEMORIES.with(|pending| {
        for (path, words) in pending.take() {
            initialize_memory(&mut lowered, &path, &words);
        }
    });
    let metadata = lowered.ports_file();
    let escaped = lowered.escaped();
    let mut endpoints = Vec::new();
    input.flatten(&mut endpoints);
    output.flatten(&mut endpoints);
    assert_eq!(
        endpoints.len(),
        lowered.ports.len(),
        "{} port bindings for {:?}",
        std::any::type_name::<U>(),
        lowered.ports
    );
    let mut clocks = BTreeMap::<&str, (u64, u64)>::new();
    clocks.insert(
        DefaultClock::NAME,
        (DefaultClock::PERIOD, DefaultClock::PHASE),
    );
    let mut probes = Vec::new();
    for (port, (name, _, _, _)) in endpoints.iter().zip(&escaped.ports) {
        clocks.insert(port.clock, (port.period, port.phase));
        let alias = escaped
            .aliases
            .iter()
            .find(|(n, _)| n == name)
            .map_or(name.as_str(), |(_, s)| s.as_str());
        probes.extend(collect(alias, &DynProbe(port.probe)));
    }
    // A one-tick clock is used by the accelerated gigabit fixtures. Two
    // trace samples per simulation tick give its rising and falling edge
    // distinct positions without changing the Rust simulation itself.
    let scale = if clocks.values().any(|(period, _)| *period == 1) {
        2
    } else {
        1
    };
    let mut wanted = BTreeSet::new();
    let mut samples = Vec::new();
    for line in metadata.lines() {
        let f: Vec<_> = line.split_whitespace().collect();
        let [name, direction, width, rest @ ..] = f.as_slice() else {
            continue;
        };
        if *direction == "clock" {
            let (period, phase) = clocks.get(name).copied().unwrap_or_else(|| match *name {
                "clk_net" => (
                    ntp_fpga::clocks::ClkNet50::PERIOD,
                    ntp_fpga::clocks::ClkNet50::PHASE,
                ),
                "clk_sync" => (
                    ntp_fpga::clocks::ClkSync25::PERIOD,
                    ntp_fpga::clocks::ClkSync25::PHASE,
                ),
                _ => panic!("unknown clock {name} in {}", std::any::type_name::<U>()),
            });
            let phase = phase * scale;
            let period = period * scale;
            samples.push(Sample {
                name: format!("clocks.{name}"),
                width: 1,
                read: Box::new(move |t| {
                    if t >= phase && (t - phase) % period < period / 2 {
                        "1"
                    } else {
                        "0"
                    }
                    .into()
                }),
                previous: String::new(),
            });
            continue;
        }
        if *direction == "mem" {
            continue;
        }
        if *direction == "in" && *name == "rst" {
            samples.push(Sample {
                name: "rst".into(),
                width: 1,
                read: Box::new(|_| if comp::reset() { "1" } else { "0" }.into()),
                previous: String::new(),
            });
            continue;
        }
        let alias = rest.iter().find(|s| !s.starts_with('@')).copied();
        let path = match *direction {
            "reg" | "regf" | "wire" => format!("dut.{name}"),
            "rxin" | "rxout" | "txin" | "txout" => {
                let (channel, field) = name.rsplit_once('_').unwrap();
                format!("{}.{}_{field}", alias.unwrap_or(channel), &direction[..2])
            }
            _ => alias.unwrap_or(name).to_string(),
        };
        // Missing/duplicated required probes are fatal, not silently skipped.
        assert!(
            wanted.insert(path.clone()),
            "duplicate expected trace path {path}"
        );
        let list = if matches!(*direction, "reg" | "regf" | "wire") {
            &internal
        } else {
            &probes
        };
        let matches: Vec<_> = list.iter().filter(|p| p.path == path).collect();
        assert_eq!(
            matches.len(),
            1,
            "{} expected one probe {path}, got {}",
            std::any::type_name::<U>(),
            matches.len()
        );
        assert_eq!(matches[0].width, width.parse::<usize>().unwrap(), "{path}");
    }
    for p in probes.into_iter().chain(internal) {
        if wanted.remove(&p.path) {
            samples.push(Sample::probe(p));
        }
    }
    assert!(wanted.is_empty());
    fn initial_values(unit: &Lowered, path: &str, values: &mut Vec<(String, String)>) {
        values.extend(
            unit.init_regs
                .iter()
                .map(|(name, bits)| (format!("{path}.{name}"), bits.clone())),
        );
        values.extend(
            unit.init
                .iter()
                .map(|(name, words)| (format!("{path}.{name}"), format!("{words:?}"))),
        );
        for child in &unit.instances {
            initial_values(&child.unit, &format!("{path}.{}", child.name), values);
        }
    }
    let mut key = Vec::new();
    initial_values(&lowered, "dut", &mut key);
    ARTIFACTS.with(|cache| {
        let mut cache = cache.borrow_mut();
        let target = dir.join("dut.v");
        if let Some(previous) = cache.get(&(type_name, key.clone())) {
            if std::fs::hard_link(previous, &target).is_err() {
                std::fs::copy(previous, &target).unwrap();
            }
        } else {
            std::fs::write(&target, lowered.verilog()).unwrap();
            cache.insert((type_name, key), target);
        }
    });
    std::fs::write(dir.join("dut.ports"), metadata).unwrap();
    std::fs::write(dir.join("type.txt"), std::any::type_name::<U>()).unwrap();
    let mut output = BufWriter::new(std::fs::File::create(dir.join("trace.vcd")).unwrap());
    writeln!(output, "$timescale 1 ns $end").unwrap();
    // Declare all scopes as a tree; VCD identifiers are unique per probe.
    let mut declarations: Vec<_> = samples.iter().enumerate().collect();
    declarations.sort_by_key(|(_, s)| s.name.as_str());
    let mut scopes: Vec<&str> = Vec::new();
    for (i, s) in declarations {
        let mut path: Vec<_> = s.name.split('.').collect();
        let leaf = path.pop().unwrap();
        let same = scopes.iter().zip(&path).take_while(|(a, b)| a == b).count();
        for _ in same..scopes.len() {
            writeln!(output, "$upscope $end").unwrap();
        }
        for name in &path[same..] {
            writeln!(output, "$scope module {name} $end").unwrap();
        }
        scopes = path;
        writeln!(output, "$var wire {} s{i} {leaf} $end", s.width).unwrap();
    }
    for _ in scopes {
        writeln!(output, "$upscope $end").unwrap();
    }
    writeln!(output, "$var wire 1 tick_marker __glaucide_tick $end").unwrap();
    writeln!(output, "$enddefinitions $end").unwrap();
    PENDING.with(|p| {
        p.borrow_mut().push(Recorder {
            output,
            samples,
            next_tick: 0,
            scale,
        })
    });
}

// A public TxHDL VCD probe is called after drives commit but before the
// simulator increments its clock. This matters for pulse-valued handshakes.
fn install_tick_callback() {
    if INSTALLED.with(|v| v.replace(true)) {
        return;
    }
    struct Tick;
    impl Traceable for Tick {
        fn trace(&self, scope: &comp::trace::Scope) {
            let first = Cell::new(true);
            comp::trace::probe(
                scope,
                1,
                Kind::Wire,
                0,
                Box::new(move || {
                    if !first.replace(false) {
                        ACTIVE.with(|active| {
                            let mut active = active.borrow_mut();
                            active.extend(PENDING.with(|p| std::mem::take(&mut *p.borrow_mut())));
                            for recorder in active.iter_mut() {
                                recorder.record(comp::now());
                            }
                        });
                    }
                    "0".into()
                }),
            );
        }
    }
    let mut trace = comp::trace::Vcd::new(std::io::sink());
    trace.add("cosim_tick", &Tick);
    trace.start();
}

/// Drop-in simulation driver. Captures each bench independently, including
/// DUTs constructed inside an async join. No capture is done by default.
pub struct Running<F: Future<Output = ()>> {
    inner: comp::Running<F>,
    recordings: Vec<Recorder>,
    enabled: bool,
}
impl<F: Future<Output = ()>> Running<F> {
    pub fn new(future: F) -> Self {
        let enabled = std::env::var_os("GLAUCIDE_COSIM_DIR").is_some();
        let recordings = PENDING.with(|p| std::mem::take(&mut *p.borrow_mut()));
        Self {
            inner: comp::Running::new(future),
            recordings,
            enabled,
        }
    }
    pub fn step(&mut self) -> bool {
        if !self.enabled {
            return self.inner.step();
        }
        install_tick_callback();
        ACTIVE.with(|active| {
            assert!(active.borrow().is_empty(), "nested simulation driver");
            *active.borrow_mut() = std::mem::take(&mut self.recordings);
        });
        let done = self.inner.step();
        self.recordings = ACTIVE.with(|active| std::mem::take(&mut *active.borrow_mut()));
        done
    }
    pub fn cycle(&mut self) -> bool {
        if !self.enabled {
            return self.inner.cycle();
        }
        for _ in 0..DefaultClock::PERIOD {
            if self.step() {
                return true;
            }
        }
        false
    }
}

pub trait ReplayUnit: Lower + Traceable {
    fn register_ports<I: Ports, O: Ports>(&self, input: &I, output: &O)
    where
        Self: Sized,
    {
        register(self, input, output);
    }
}
impl<U: Lower + Traceable> ReplayUnit for U {}

macro_rules! replay_run {
    ($dut:expr, $input:expr, $output:expr $(,)?) => {{
        let input = $input;
        let output = $output;
        use crate::cosim::ReplayUnit as _;
        $dut.register_ports(&input, &output);
        $dut.run(input, output)
    }};
}
pub(crate) use replay_run;

thread_local! {
    static COMBINATIONAL: RefCell<BTreeMap<&'static str, BufWriter<std::fs::File>>> = const { RefCell::new(BTreeMap::new()) };
}

/// Record the original function call and its result without adding a Rust
/// simulation cycle. The testbench exposes the same lowered expression.
pub fn combinational(name: &'static str, lower: impl FnOnce() -> Lowered, values: &[String]) {
    let Some(root) = std::env::var_os("GLAUCIDE_COSIM_DIR") else {
        return;
    };
    COMBINATIONAL.with(|runs| {
        let mut runs = runs.borrow_mut();
        let file = runs.entry(name).or_insert_with(|| {
            let dir = PathBuf::from(root).join(format!("comb-{name}"));
            std::fs::create_dir(&dir).unwrap();
            let lowered = lower();
            std::fs::write(dir.join("dut.v"), lowered.verilog()).unwrap();
            std::fs::write(dir.join("dut.ports"), lowered.ports_file()).unwrap();
            BufWriter::new(std::fs::File::create(dir.join("vectors.bin")).unwrap())
        });
        for value in values {
            write!(file, "{value}").unwrap();
        }
        writeln!(file).unwrap();
    });
}

macro_rules! replay_combination {
    ($name:ident, $($function:ident)::+, ($($arg:ident: $type:ty),+) -> $result:ty) => {
        fn $name($($arg: $type),+) -> $result {
            let answer = $($function)::+($($arg),+);
            if std::env::var_os("GLAUCIDE_COSIM_DIR").is_some() {
                #[derive(Default, txhdl::Trace)]
                struct Wrapper {}
                #[txhdl::lower]
                impl txhdl::comp::Unit<($(txhdl::comp::In<$type>,)+), txhdl::comp::Out<$result>> for Wrapper {
                    async fn run(&mut self, ($($arg,)+): ($(txhdl::comp::In<$type>,)+), output: txhdl::comp::Out<$result>) {
                        loop {
                            txhdl::comp::DefaultClock::rising().await;
                            output.set($($function)::+($($arg.get()),+));
                        }
                    }
                }
                use txhdl::types::Value as _;
                crate::cosim::combinational(stringify!($name), || Wrapper::lowered("dut"), &[$($arg.vcd(),)+ answer.vcd()]);
            }
            answer
        }
    };
}
pub(crate) use replay_combination;

pub fn generated(module: &str, verilog: String) -> String {
    if let Some(root) = std::env::var_os("GLAUCIDE_COSIM_DIR") {
        let index = SERIAL.with(|n| {
            let old = n.get();
            n.set(old + 1);
            old
        });
        let dir = PathBuf::from(root).join(format!("compile-{index:04}"));
        std::fs::create_dir(&dir).unwrap();
        std::fs::write(dir.join("dut.v"), &verilog).unwrap();
        std::fs::write(dir.join("module.txt"), module).unwrap();
    }
    verilog
}
