// SPDX-License-Identifier: Apache-2.0
// Model phase accumulation while the scheduler runs on local time.
#[derive(Default)]
struct Early {
    mark: i64,
    rate: i32,
    sum: i128,
    armed: Option<i64>,
    confirm: Option<i64>,
    command: Option<i64>,
    first: Option<i64>,
    first_rate: i32,
}
impl Early {
    fn integral(&self, t: i64) -> i128 {
        let v = i128::from(self.rate);
        self.sum + (t - self.mark) as i128 * v * SEC as i128 / (ntp_fpga::clock::INCR as i128 + v)
    }
    fn drift(&self, t: i64) -> i64 {
        (self.integral(t) / NS as i128) as i64
    }
    fn advance(&mut self, plan: Plan, t: i64, trim: i32) {
        if trim != 0 && self.first.is_none() {
            self.first = Some(t);
            self.first_rate = trim;
        }
        if plan == Plan::Before(true) && trim != self.rate {
            self.sum = self.integral(t);
            self.mark = t;
            self.rate = trim;
        }
    }
    fn report(
        &self,
        report: &mut String,
        pre: bool,
        plan: Plan,
        sign: i64,
        fault: i64,
        shifted: [usize; 4],
        states: Vec<(i64, bool)>,
    ) {
        assert_eq!(
            self.first_rate as i64,
            sign * ntp_fpga::clock::MAXTRIM as i64
        );
        assert!(self
            .first
            .is_some_and(|t| t > states[0].0 && t < fault + 20 * 64 * NS));
        assert!(!states[0].1);
        if plan == Plan::Before(true) {
            assert!(self.armed.is_none() && self.command.is_none());
            assert_eq!(shifted, [56; 4]);
            assert_eq!(states.len(), 2);
            assert!(states[1].1);
        } else {
            assert_eq!(states.len(), 1);
            let arm = self.armed.unwrap();
            assert!(arm > fault + 20 * 64 * NS && self.command.unwrap() > arm);
        }
        let show = |time: Option<i64>| time.map(|t| (t - fault).to_string()).unwrap_or_default();
        let count = shifted.map(|n| n.to_string()).join("/");
        writeln!(
            report,
            "{pre},{},{sign},{},{},{},{},{},{},{count}",
            plan == Plan::Before(true),
            states[0].0 - fault,
            show(self.first),
            self.first_rate,
            show(self.armed),
            show(self.command),
            show(states.get(1).map(|p| p.0))
        )
        .unwrap();
    }
}

#[test]
fn variable_before() {
    let mut report=String::from("acquisition,apply_trim,sign,withdrawal_ns,first_trim_ns,first_trim,armed_ns,command_ns,recovery_ns,sent\n");
    for apply in [true, false] {
        for pre in [true, false] {
            for sign in [1, -1] {
                exercise(
                    &mut report,
                    &mut String::new(),
                    pre,
                    Plan::Before(apply),
                    sign,
                );
            }
        }
    }
    std::fs::write("variable.csv", report).unwrap();
}
