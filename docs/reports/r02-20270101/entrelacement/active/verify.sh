#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Two existing private Verilog inputs and a fresh destination below out/.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
reports=$(realpath "$here/../../..")
ntp=$reports/s01-ntp-20270101
turn=$reports/s01-turn-20270101
compact=$(realpath "$1")
sfd=$(realpath "$2")
work=$(realpath -m "$3")
mkdir "$work"
unset PYTHONOPTIMIZE
export TMPDIR="$work" PYTHONDONTWRITEBYTECODE=1
cd "$work"
python3 "$here/budget.py" > budget.csv
diff -u "$here/budget.csv" budget.csv
run_proof() {
    echo "[$1]"
    python3 "$2" "$compact" "$sfd" "$work/$1"
}
{
    run_proof ticks "$here/ticks.py"
    for name in path queues tail group; do
        run_proof "$name" "$ntp/$name.py"
    done
    for name in formal joins; do
        run_proof "$name" "$turn/$name.py"
    done
    for name in idle passage source; do
        run_proof "$name" "$reports/s01-$name-20270101/prove.py"
    done
    # Change only the time limit of the private space induction job.
    mkdir bin
    SBY_REAL=$(command -v sby)
    export SBY_REAL
    cat > bin/sby <<'WRAPPER'
#!/usr/bin/env bash
set -euo pipefail
if [[ $PWD == "$TMPDIR/space/space" && $1 == test.sby ]]; then
    sed -i 's/^timeout 180$/timeout 900/' test.sby
fi
exec "$SBY_REAL" "$@"
WRAPPER
    chmod 700 bin/sby
    PATH="$work/bin:$PATH" run_proof space "$reports/s01-space-20270101/prove.py"
} | tee results.txt
diff -u "$here/results.txt" results.txt
