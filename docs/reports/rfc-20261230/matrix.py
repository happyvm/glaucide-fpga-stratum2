# SPDX-License-Identifier: Apache-2.0
"""Relier les tests nommés, les assertions décrites et le relevé de libtest."""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "inventory-20261230"))
from inventory import RESULT, TARGET, check, compare, inventory, rfc_subset

NAME = re.compile(r"^rfc(\d+)_")
LEVELS = {"MUST", "MUST NOT", "SHOULD", "SHOULD NOT", "MAY", "RECOMMENDED",
          "REQUIRED", "OPTIONAL", "DESCRIPTION", "EXEMPLE", "LOCAL"}
# Le RFC Editor ne donne pas d'ancre de section à ces cinq rubriques.
PAGES = {(768, "Fields"): "page-2", (826, "Packet Reception"): "",
         (894, "Frame Format"): "", (1071, "2"): "page-2", (1122, "3.2.1.8"): "page-35"}
BASE = "https://www.rfc-editor.org/rfc/rfc"
PROGRESS = re.compile(r"test ([\w:]+) has been running for over [1-9]\d* seconds")
SUMMARY = re.compile(r"test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; (\d+) filtered out;")
SYMBOL = re.compile(r"^\s*(?:pub(?:\(crate\))? )?(?:(?:const|async) )?(?:fn|const|struct|enum) (\w+)")


def snapshot(files):
    paths = sorted([*files, Path("Cargo.toml"), Path("Cargo.lock"), Path("rtl/Cargo.toml"),
                    Path("tools/setup.sh"), *(p.relative_to(ROOT) for p in (ROOT / "tools/cargo").glob("*/Cargo.toml"))])
    h = sha256()
    for path in paths:
        h.update(f"{sha256((ROOT / path).read_bytes()).hexdigest()}  {path}\n".encode())
    return f"{h.hexdigest()}  {len(paths)} fichiers\n"


def extract(log, ids):
    """Conserver les identifiants exacts et les bilans, sans chemins de compilation."""
    totals = Counter(suite for suite, _ in ids)
    expected = {key for key in ids if "rfc" in key[1]}
    results, summaries = {}, {}
    suite = None
    for line in log.splitlines():
        if line.strip().startswith("Running "):
            m = TARGET.match(line)
            check(suite is None and m and m[1] not in summaries, line)
            suite = m[1]
            count = 0
        elif line.startswith("test result:"):
            m = SUMMARY.match(line)
            check(suite and m and int(m[1]) == count and count + int(m[2]) == totals[suite], line)
            summaries[suite] = m[0]
            suite = None
        elif line.startswith("test "):
            progress = PROGRESS.fullmatch(line)
            if progress:
                key = (suite, progress[1])
                check(key in expected and key not in results, line)
                continue
            m = RESULT.fullmatch(line)
            check(suite and m and m[2] == "ok" and (suite, m[1]) not in results, line)
            count += 1
            results[suite, m[1]] = line
    check(suite is None, "bilan final manquant")
    compare(set(results), expected, "rejeu Cargo")
    compare(set(summaries), {s for s, _ in expected}, "bancs")
    # Les threads Rust peuvent terminer dans un ordre différent à chaque rejeu.
    lines, evidence = [], {}
    for suite in sorted(summaries):
        lines.append(f"Running tests/{suite}.rs (libtest)")
        for ident in sorted(k for k in results if k[0] == suite):
            lines.append(results[ident])
            evidence[ident] = len(lines)
        lines.append(summaries[suite])
    return "\n".join(lines) + "\n", evidence


def read_rules(folder=HERE / "rules"):
    rows = []
    for path in sorted(folder.glob("*.psv")):
        for i, line in enumerate(path.read_text().splitlines(), 1):
            row = tuple(line.split("|"))
            check(len(row) == 8 and all(x and x.strip() == x for x in row)
                  and NAME.match(row[0]) and row[2] in LEVELS, f"{path}:{i}")
            rows.append(row)
    check(len(set(rows)) == len(rows), "correspondance dupliquée")
    return rows


def source(num, sec, html):
    kind = "section" if sec[0].isdigit() else "appendix"
    anchor = PAGES.get((num, sec), f"{kind}-{sec}")
    if html:
        text = (html / f"rfc{num}.html").read_text(errors="replace")
        check(not anchor or f'id="{anchor}"' in text, f"RFC {num} §{sec} sans ancre")
        check((num, sec) not in PAGES or sec in text, f"RFC {num} rubrique {sec}")
    return f"{BASE}{num}.html" + (f"#{anchor}" if anchor else "")


def implementation(loc, files):
    path, number = loc.split(":")
    p, ln = Path(path), int(number)
    check(p in files and p.is_relative_to("rtl/src"), loc)
    lines = files[p].splitlines()
    check(0 < ln <= len(lines) and lines[ln - 1].strip()
          and not lines[ln - 1].strip().startswith("//"), loc)
    sym = next((m[1] for s in reversed(lines[:ln]) if (m := SYMBOL.match(s))), None)
    check(sym, loc)
    return f"[`{p.stem}::{sym} L{ln}`](../../../{path}#L{ln})"


def assemble(files, ids, evidence, rules, html):
    tests = defaultdict(list)
    for (suite, qual), path in sorted(ids.items()):
        name = qual.split("::")[-1]
        if NAME.match(name):
            tests[name].append((suite, qual, path, evidence[suite, qual]))
    compare({r[0] for r in rules}, set(tests), "règles")
    records, entries = [], defaultdict(list)
    for name, sec, force, rule, role, locs, observation, limit in rules:
        num = int(NAME.match(name)[1])
        url = source(num, sec, html)
        run = tests[name]
        path, = {p for _, _, p, _ in run}
        fn, = re.finditer(rf"(?m)^\s*fn {name}\(", files[path])
        ln = files[path].count("\n", 0, fn.end()) + 1
        impl = ", ".join(implementation(loc, files) for loc in locs.split(","))
        links = ", ".join(f"[{s} ✓](replay.txt#L{n})" for s, _, _, n in run)
        results = ", ".join(f"{s}::{q} ok L{n}" for s, q, _, n in run)
        records.append([num, sec, url, force, rule, role, locs, observation, limit, name,
                        f"{path}:{ln}", results])
        entry = (f"- **{force}** · {rule}\n  - {role} · {impl}\n"
                 f"  - [`{name}`](../../../{path}#L{ln}) · {links}\n"
                 f"  - {observation}\n")
        if limit != "—":
            entry += f"  - *Limite* · {limit}\n"
        entries[num, sec, url].append(entry)
    numbers = sorted({n for n, _, _ in entries})
    out = ["# Matrice des régressions RFC", "", "<!-- Générée par matrix.py à partir de rules/*.psv et replay.txt. -->",
           "", f"[Méthode et limites](README.md) · {len(rules)} correspondances pour {len(tests)} scénarios. "
           "Le signe ✓ indique une exécution réussie du test. La conformité reste à examiner par exigence.", "",
           " · ".join(f"[{n}](#rfc-{n})" for n in numbers), ""]
    for n in numbers:
        out.extend([f"## RFC {n}", ""])
        for num, sec, url in sorted(entries, key=lambda k: [x.zfill(3) for x in k[1].split(".")]):
            if num == n:
                out.extend([f"### [RFC {n} · {sec}]({url})", "", *sorted(entries[num, sec, url])])
    return "\n".join(out), sorted(records), numbers, len(entries)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", type=Path, help="journal Cargo du rejeu ciblé")
    parser.add_argument("--sources", type=Path, help="répertoire des rfcNNNN.txt")
    parser.add_argument("--html", type=Path, help="répertoire des rfcNNNN.html du RFC Editor")
    parser.add_argument("--csv", type=Path, help="export pour tableur")
    parser.add_argument("--write", action="store_true", help="renouveler les résultats et la matrice")
    args = parser.parse_args()
    if args.write and not (args.log and args.sources and args.html):
        parser.error("--write exige --log, --sources et --html")
    files = {p.relative_to(ROOT): p.read_text() for base in ("rtl/tests", "rtl/src")
             for p in (ROOT / base).rglob("*.rs")}
    ids = inventory(files)
    rfc_subset(ids, (303, 278, 33, 274))
    log = args.log or HERE / "replay.txt"
    replay, evidence = extract(log.read_text(), ids)
    rules = read_rules()
    md, rows, numbers, sections = assemble(files, ids, evidence, rules, args.html)
    pins = (HERE / "sources.sha256").read_text() if not args.sources else "".join(
        f"{sha256((args.sources / f'rfc{n}.txt').read_bytes()).hexdigest()}  rfc{n}.txt\n" for n in numbers)
    check(re.findall(r"(?m)^[0-9a-f]{64}  (rfc\d+\.txt)$", pins) == [f"rfc{n}.txt" for n in numbers],
          "sources RFC")
    for filename, value in [("snapshot.txt", snapshot(files)), ("sources.sha256", pins),
                            ("replay.txt", replay), ("matrix.md", md)]:
        path = HERE / filename
        if args.write:
            path.write_text(value)
        else:
            check(path.read_text() == value, f"écart avec {filename}")
    if args.csv:
        with args.csv.open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["RFC", "section", "URL", "force", "exigence", "applicabilité", "code",
                             "observation", "limite", "test", "définition", "résultats dans replay.txt"])
            writer.writerows(rows)
    print(f"{len(evidence)} résultats contrôlés, {len(rows)} correspondances, {sections} rubriques")
    print(dict(sorted(Counter(r[3] for r in rows).items())))


if __name__ == "__main__":
    main()
