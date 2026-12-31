# SPDX-License-Identifier: Apache-2.0
"""Exercise top_gen with synthetic fixtures only. Exit nonzero on silent ambiguity."""
from pathlib import Path
import subprocess
import sys
import tempfile


def audit(generator, directory):
    def generate(case, *args):
        path = directory / case
        proc = subprocess.run([generator, path, "--with-client", "--native32",
                               "--split-clocks", "--fr-upstream", *args],
                              capture_output=True, timeout=60)
        if proc.returncode < 0:
            raise RuntimeError(f"{case}: generator stopped by signal")
        if proc.returncode:
            return None
        return (path / "arty_top.v").read_bytes()

    fixture = directory / "public.keys"
    fixture.write_text("1 AES128 HEX:00000000000000000000000000000001\n")
    option = f"--cmac-server-keys={fixture}"
    absent = f"--cmac-server-keys={directory / 'missing.keys'}"
    plain = generate("plain")
    mixed = generate("mixed", option)
    if not plain or not mixed or plain == mixed or b"cmac_keys[0] = 128'h1;" not in mixed:
        raise RuntimeError("invalid control builds")
    if generate("missing", absent) is not None:
        raise RuntimeError("missing file accepted")
    failures = 0
    for name, args in [("space", ["--cmac-server-keys", fixture]),
                       ("repeated", [option, absent])]:
        data = generate(name, *args)
        if data is None or (name == "space" and data == mixed):
            print(name, "OK")
        else:
            failures += 1
            print(name, "unexpected success", "plain" if data == plain else
                  "first option only" if data == mixed else "other output")
    return failures


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        sys.exit(audit(Path(sys.argv[1]).resolve(), Path(work)))
