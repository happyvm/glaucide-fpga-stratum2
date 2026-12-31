#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Instrument Glaucide targets only. TxHDL and compiler plugins stay uninstrumented.
case " $* " in
  *" rtl/"*) exec "$@" -C instrument-coverage -Zcoverage-options=branch ;;
  *) exec "$@" ;;
esac
