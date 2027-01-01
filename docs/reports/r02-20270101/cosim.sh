#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../.."
work=$(realpath "$1")
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
cargo test --release --offline --locked -p ntp_fpga --no-run --message-format=json \
    --test ntp_server_native32 --test ntp_client --test servo --test control32 --test nd_client --test icmpv6 --test top_split32 >"$work/tests.jsonl"
python3 -u - "$work" <<'PY'
from tools.cosim import replay
import csv
import sys
from pathlib import Path
root=Path(sys.argv[1])
replay.CACHE_DIR=root/'cache'
selected={'rfc9769_s2_repeated_alarm_time_cannot_confirm_a_later_unconfirmed_reply',
          'single_rate_waits_for_updated_poll_after_miss_backpressure',
          'tagged_panic_requires_two_clean_corrections_in_one_generation',
          'na_during_resolution_sets_stale_and_router_once',
          'stale_neighbor_delay_starts_at_first_use_and_is_not_renewed',
          'na_without_matching_resolution_is_not_learned',
          'resolution_guard_shares_a_gateway_but_keeps_distinct_targets_independent',
          'cold_france_recovers_quickly_when_the_phy_needs_seven_seconds',
          'rfc4861_s7_1_2_invalid_neighbor_advertisements_do_not_release_the_ntp_poll',
          'rfc4861_s7_1_2_solicited_advertisement_cannot_have_a_multicast_destination',
          'rfc4861_s7_2_5_incomplete_neighbor_requires_target_link_layer_option',
          'rfc826_reception_invalid_arp_reply_fields_do_not_release_the_ntp_poll',
          'echo_ignored_cases'}
tests=[x for x in replay.inventory(root/'tests.jsonl')
       if (x[0]=='control32' and not x[1].startswith('dad_')) or x[1].split('::')[-1] in selected]
assert len(tests)==20, tests
writer=csv.writer(sys.stdout,lineterminator='\n')
writer.writerow(('suite','test','result','benches'))
failed=[]
for case in sorted(tests):
    row=replay.run_case(case,root/'cosim','fst2tb',600,False)
    writer.writerow(row[:4])
    if row[2]!='PASS' or row[3]<1: failed.append(row)
assert not failed,failed
PY
