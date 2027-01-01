#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Local generated HDL only. Keep the two simulation builds in private scratch.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
compact=$(realpath "$1")
sfd=$(realpath "$2")
work=$(realpath -m "$3")
mkdir "$work"
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
{
  verilator --version
  yosys -V
  sby --version
  z3 --version
  sha256sum "$compact" "$sfd" | awk 'NR==1 {print "compact", $1} NR==2 {print "SFD", $1}'
  python3 -u "$here/prove.py" "$compact" "$sfd" "$work/proof"
  python3 -u "$here/backlog.py" "$compact" "$sfd" "$work/backlog"
} | tee "$work/results.txt"
replay_profile() {
    bash "$here/build.sh" "$1" "$2"
    python3 "$here/campaign.py" "$2/obj/Vroute_top_tb" "$2/suite" >"$2/jobs"
}
replay_profile "$compact" "$work/compact" &
compact_pid=$!
replay_profile "$sfd" "$work/sfd"
wait "$compact_pid"
python3 "$here/check.py" "$work/sfd/suite" "$work/compact/suite" "$work/table"
for file in "$work"/table/*; do
    cmp "$file" "$here/$(basename "$file")"
done
