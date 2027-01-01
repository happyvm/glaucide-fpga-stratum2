#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1 CARGO_NET_OFFLINE=true
unset PYTHONOPTIMIZE
work=$(realpath -m "$1")
mkdir "$work"
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden:${PYTHONPATH:-}" TMPDIR="$work"
cargo test --release --offline --locked -p ntp_fpga --no-run --message-format=json \
    --test servo --test client_sync >"$work/tests.jsonl"
python3 -u - "$work" <<'PY'
from tools.cosim import replay
import sys
from pathlib import Path
root = Path(sys.argv[1])
replay.CACHE_DIR = root / 'cache'
names = {
    'rfc_discipline::tagged_panic_requires_two_clean_corrections_in_one_generation',
    'rfc_discipline::rfc5905_a5_5_6_panic_cannot_refresh_the_watch_timer_or_replay_a_correction',
    'rfc5905_s11_3_panic_threshold_after_lock_is_strict_for_both_signs',
    'rfc_discipline::rfc5905_a5_5_6_first_large_correction_is_the_only_step_even_past_panic',
    'epoch_change_aborts_the_servo_at_every_busy_cycle',
    'upstream_generations_reject_delayed_majorities_and_recover_with_a_silent_peer',
}
cases = [x for x in replay.inventory(root / 'tests.jsonl') if x[1] in names]
assert len(cases) == len(names)
for case in sorted(cases, reverse=True):
    row = replay.run_case(case, root / 'cosim', 'fst2tb', 600, False)
    print(*row[:4])
    assert row[2] == 'PASS' and row[3] > 0
PY
