
# SPDX-License-Identifier: Apache-2.0
# Suite de la preuve de fin de trame, dans la copie du pilote X02.
with (work / "expiry.csv").open("w") as stream:
    print("expire_input,internal_sfd,enabled_nibbles,body_nibbles,last,bad,internal_end", file=stream)
    for i in [1, 36, 37, 38, 39, 40]:
        row = trace(f"expiry{i}", 94, expire_at=i)
        assert not any(row[k] for k in ("ok", "und", "abort", "err"))
        assert row["bad"] == [220] and row["end"] == [228]
        assert row["en"] == list(range(25, i + 3))
        print(i, row["sfd"][0], len(row["en"]), max(0, len(row["en"]) - 16),
              row["last"][0], row["bad"][0], row["end"][0], sep=",", file=stream)

# Le premier succès a eu lieu, la trame suivante est libérée avant la
# fin physique de la précédente. Le signal doit protéger le FCS précédent.
before = "".join(f" -set-at {i} expire 0" for i in range(1,219))
ack = "".join(f" -set-at {i} ak2 1" for i in range(221,281))
result = solve(
    "chformal -remove\nopt_clean -purge\ntechmap\nopt -full\nopt_clean -purge\n"
    f"sat -seq 280 -set have 1 -set ak2 0 -set readq 6 -set expire 1"
    f"{before}{ack} -set-at 204 readq 3 -show signals", "overlap",
)
assert "SAT solving finished - model found:" in result
samples = re.findall(r"^\s*(\d+)\s+\\signals\s+\d+\s+\w+\s+([01]+)$", result, re.M)
assert len(samples) == 280
fields = "launch take sfd word last ok en end abort err und bad".split()
events = {name:[int(t) for t, bits in samples if bits[j]=="1"] for j,name in enumerate(fields)}
assert events["ok"] == [220] and events["end"] == [228] and 221 in events["word"]
assert events["en"] == list(range(25,229)) and events["sfd"] == [40,268]
assert not any(events[k] for k in ("abort", "und", "bad", "err"))
print("ok=220 next_word=221 end=228 next_internal_sfd=268")
