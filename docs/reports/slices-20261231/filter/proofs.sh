#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1
here=$(dirname "$(realpath "$0")")
ref=$(realpath "${1:?expected shared selector run}")
work=$(realpath "${2:?expected candidate directory}")
out=$(realpath -m "${3:?expected fresh output directory}")
mkdir "$out"
diff -qr "$ref/verify/server" "$work/server"
echo "server unchanged"
for name in native plain rtl full sfd;do
    old="$ref/verify/$name"
    new="$work/$name"
    if [[ $name == sfd ]];then
        old="$ref/synth/rtl"
        new="$work/synth/rtl"
    fi
    python3 "$here/verify.py" "$old" "$new" "$out/$name" > "$out/$name.log" 2>&1 ||
        { tail -14 "$out/$name.log" >&2; exit 1; }
    echo "$name $(tail -1 "$out/$name.log")"
done
