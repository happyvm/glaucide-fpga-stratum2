#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Install an occupancy-only monitor into a temporary copy of the Arty top."""
from pathlib import Path
import sys

source, dest = map(Path, sys.argv[1:])
assert source.resolve() != dest.resolve()
text = source.read_text()
offset = text.index('endmodule', text.index('module arty_top_core('))
monitor = Path(__file__).with_name('watch.svh').read_text()
dest.write_text(text[:offset] + monitor + text[offset:])
