#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../..")
cd "$root"
work=$(realpath "$1")
dest=$(realpath -m "$2")
mkdir "$dest"
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
compact=$work/rtl/arty_top.v
sfd=$work/synth/rtl/arty_top.v
{
  verilator --version
  yosys -V
  sby --version
  z3 --version
  (cd "$work" && sha256sum rtl/arty_top.v synth/rtl/arty_top.v synth/post_synth.dcp floor39/route/post_route.dcp)
  python3 "$here/formal.py" "$compact" "$sfd" "$dest/formal"
  python3 "$here/joins.py" "$compact" "$sfd" "$dest/joins"
  python3 "$here/../s01-source-20270101/prove.py" "$compact" "$sfd" "$dest/source"
  python3 "$here/../s01-access-20270101/prove.py" "$compact" "$dest/poll-compact"
  python3 "$here/../s01-access-20270101/prove.py" "$sfd" "$dest/poll-sfd"
} | tee "$dest/results.txt"
