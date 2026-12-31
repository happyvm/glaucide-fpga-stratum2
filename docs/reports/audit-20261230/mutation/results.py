# SPDX-License-Identifier: Apache-2.0
"""Export a complete campaign. Reject missing controls or incomplete logs."""
import csv
from collections import Counter
from pathlib import Path
import sys
from campaign import mutations

work = Path(sys.argv[1]).resolve()
with (work / "rust.csv").open() as stream:
    rows = list(csv.DictReader(stream))
expected = {key: (module, old, new) for key, module, old, new in mutations()}
if len(rows) != len(expected) or {r["id"] for r in rows} != set(expected):
    raise ValueError("incomplete campaign")
traces = []
for r in rows:
    key = r["id"]
    if (r["module"], r["before"], r["after"]) != expected[key]:
        raise ValueError(key)
    dest = work / key
    r["failed"] = " ".join(sorted(r["failed"].split()))
    rust = "FAIL" if r["failed"] else "PASS"
    r.update(rust=rust, property="", matrix="", french_polls="", profile="", close="", jitter="")
    if key.startswith("M") or key in ("B", "S01", "S02", "S03", "S11"):
        log = (dest / "calendar.log").read_text().splitlines()
        if not log[0].startswith("PROPERTY ") or not log[-1].endswith(" of 400"):
            raise ValueError(key)
        r["property"] = log[0].split()[1]
        r["matrix"] = log[-1].split()[1]
        traces += [key + " " + line for line in log]
    if key in ("B", "G1", "G2"):
        log = (dest / "profile.log").read_text().splitlines()
        lines = [line for line in log if line.startswith(key + " ")]
        if [line.split()[1] for line in lines] != ["french_polls", "full", "compact"]:
            raise ValueError(key)
        r["french_polls"] = lines[0].split()[2]
        r["profile"] = "PASS" if all(l.split()[2] == "PASS" for l in lines[1:]) else "FAIL"
        traces += lines
    if key in ("B", "S10", "S11"):
        log = (dest / "edges.log").read_text().splitlines()
        if key != "S10":
            closes = [line.split()[3] for line in log if line.startswith("CLOSE ")]
            if len(closes) != 6 or any(len(li) != 24 for li in closes):
                raise ValueError(key)
            r["close"] = "PASS" if all(li == "0"*24 for li in closes) else "FAIL"
        if key != "S11":
            if log[-1] != "JITTER PASS 1280":
                raise ValueError(key)
            r["jitter"] = "PASS"
        traces += [key + " " + line for line in log]
    tests = ["rust", "french_polls", "property", "profile", "matrix", "close", "jitter"]
    if not all(r[t] in ("", "FAIL", "PASS") for t in tests):
        raise ValueError(key)
    r["first_detection"] = next((t for t in tests if r[t] == "FAIL"), "")
    if key == "B" and r["first_detection"]:
        raise ValueError("baseline rejected")
rtl = [l for l in (work / "midnight.log").read_text().splitlines()
       if l.startswith(("OPEN ", "CLOSE "))]
if len(rtl) != 12:
    raise ValueError("incomplete RTL observation")
traces += ["RTL " + line for line in rtl]
with (work / "results.csv").open("w") as stream:
    writer = csv.DictWriter(stream, fieldnames=rows[0].keys(), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
(work / "traces.txt").write_text("\n".join(traces) + "\n")
print(Counter(r["first_detection"] or "survived" for r in rows if r["id"] != "B"))
