#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check manual findings against the pinned editions and index all term locations."""

import argparse
import csv
import hashlib
import io
import runpy
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
R01 = HERE.parent / "rfc-20261230"
index = runpy.run_path(str(HERE.parent / "r02-20261231/inventaire.py"))["index"]
VERDICTS = ["établi", "limité", "écart", "ouvert", "P2", "hors rôle"]


def spans(raw):
    for part in raw.split(","):
        ends = list(map(int, part.split("-")))
        assert 1 <= len(ends) <= 2 and 0 < ends[0] <= ends[-1], part
        yield from range(ends[0], ends[-1] + 1)


def assemble(sources):
    rows = defaultdict(list)
    review = defaultdict(list)
    refs = defaultdict(list)
    pins = (R01 / "sources.sha256").read_text().splitlines()
    texts = {}
    for pin in pins:
        sha, name = pin.split()
        data = (sources / name).read_bytes()
        assert hashlib.sha256(data).hexdigest() == sha, name
        texts[int(name[3:-4])] = data
    assert len(texts) == 33
    for name in ["ipv4", "ipv6", "ntp"]:
        for i, line in enumerate((HERE / (name + ".psv")).read_text().splitlines(), 1):
            raw = line.split("|")
            assert len(raw) == 8 and all(s.strip() == s and s for s in raw), (name, i)
            rfc, section, lines, level, role, status, path, reason = raw
            num = int(rfc)
            assert (
                status in VERDICTS
                and (ROOT / path).is_file()
                and not Path(path).is_absolute()
            ), (name, i)
            ref = f"{name}-{i}"
            if status in ("écart", "limité"):
                # Mixed clauses appear once at the strongest level.
                terms = set(level.upper().split())
                if terms & {"MUST", "REQUIRED"}:
                    group = "Obligation ou interdiction"
                elif terms & {"SHOULD", "RECOMMENDED"}:
                    group = "Recommandation"
                else:
                    assert level == "DESCRIPTION", ref
                    group = "Description"
                review[group, status, name].append(f"[{i}]({name}.psv#L{i})")
            for lf in set(spans(lines)):
                assert lf <= texts[num].count(b"\n") + 1, (name, i)
                refs[(num, lf)].append(ref)
            anchor = f"#rfc-{num}" if path.endswith("rfc-20261230/matrix.md") else ""
            rows[num].append(
                (
                    ref,
                    f"| [{ref}]({name}.psv#L{i}) | {section} | {lines} | {level} | {role} | **{status}** | [{Path(path).name}](../../../{path}{anchor}) · {reason} |",
                    status,
                )
            )
    assert set(rows) == set(texts)
    out = io.StringIO()
    table = csv.writer(out, lineterminator="\n")
    table.writerow(
        ["RFC", "section_indicative", "ligne_LF", "terme", "fiches_sur_cette_ligne"]
    )
    counts = Counter()
    for num, data in texts.items():
        terms = sorted(
            (int(n), section, word)
            for section, group in index(num, data).items()
            for word, lines in group.items()
            for n in lines
        )
        for n, section, word in terms:
            matches = refs[num, n]
            table.writerow([num, section, n, word, " ".join(matches)])
            counts["repères"] += 1
            if matches:
                counts["liés"] += 1
    links = sum(
        1
        for rules in (R01 / "rules").glob("*.psv")
        for line in rules.read_text().splitlines()
        if line.strip() and not line.startswith("#")
    )
    assert links > 0
    stats = Counter(row[2] for group in rows.values() for row in group)
    summary = ", ".join(f"{stats[x]} « {x} »" for x in VERDICTS)
    md = [
        "# R02 · Registre de qualification du 1er janvier 2027",
        "",
        f"**{sum(stats.values())} fiches sur {len(texts)} RFC** en complément des [{links} correspondances R01](../rfc-20261230/matrix.md). Décompte par verdict sur le périmètre indiqué dans chaque fiche, {summary}.",
        "",
        "La [relecture finale](finale/README.md) distingue les corrections nécessaires et les décisions de profil. Voir les avis [IPv4 et UDP](finale/ipv4.md), [IPv6 et voisinage](finale/ipv6.md) et [NTP](finale/ntp.md).",
        "",
        "Le verdict « établi » vise la condition et le banc cités. « Limité » précise une hypothèse ou une restriction de portée. « Écart » identifie une différence avec le texte. « Ouvert » demande un résultat supplémentaire. P2 suit les reports explicites R04 à R06. « Hors rôle » inclut aussi les conditions absentes. Une fiche peut regrouper des clauses indissociables ou isoler un cas particulier. Les obligations d’exploitation et celles de l’hôte IP complet ne deviennent pas toutes des critères du service NTP v1.",
        "",
        f"Le [relevé des termes](reperes.csv) retrouve {counts['repères']} occurrences, dont {counts['liés']} dans les intervalles annotés. Un recoupement de lignes indique un passage à lire, sans établir le respect de toutes ses clauses. Les occurrences restantes incluent notamment des définitions, des exemples et des rôles étrangers au profil. Les formulations sans mot clé exigent aussi une lecture du texte. Cette indexation ne certifie pas l’exhaustivité normative. Les lignes comptent les sauts LF des [éditions figées](../rfc-20261230/sources.sha256). Les titres de section du CSV sont indicatifs.",
        "",
        " · ".join(f"[{num}](#rfc-{num})" for num in sorted(rows)),
    ]
    md.extend(
        [
            "",
            "## Fiches à rapprocher du profil v1",
            "",
            "Les numéros renvoient à la ligne du fichier de chaque domaine. La catégorie reprend la force annotée la plus élevée de la fiche. Une restriction peut concerner un autre rôle ou une configuration absente. La [relecture](relecture.md) doit aussi examiner les formulations sans mot clé et vérifier les preuves des fiches établies.",
            "",
            "| Force | Verdict | Nombre | IPv4 | IPv6 | NTP |",
            "|---|---|---:|---|---|---|",
        ]
    )
    for group in ("Obligation ou interdiction", "Recommandation", "Description"):
        for verdict in ("écart", "limité"):
            cells = [review[group, verdict, name] for name in ("ipv4", "ipv6", "ntp")]
            count = sum(map(len, cells))
            links = " | ".join(" ".join(cell) or "—" for cell in cells)
            md.append(f"| {group} | {verdict} | {count} | {links} |")
    assert sum(map(len, review.values())) == stats["écart"] + stats["limité"]
    for num in sorted(rows):
        md.extend(
            [
                "",
                f"## RFC {num}",
                "",
                f"[Texte du RFC Editor](https://www.rfc-editor.org/rfc/rfc{num}.txt) · [Scénarios et limites R01](../rfc-20261230/matrix.md#rfc-{num})",
                "",
                "| Fiche | Section | Lignes LF | Force | Rôle et condition | Verdict | Preuve et portée |",
                "|---|---|---|---|---|---|---|",
            ]
        )
        md.extend(row[1] for row in rows[num])
    print(md[2], counts)
    return {"registre.md": "\n".join(md) + "\n", "reperes.csv": out.getvalue()}


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    for name, content in assemble(args.sources).items():
        if args.write:
            (HERE / name).write_text(content)
        else:
            assert (HERE / name).read_text() == content, name
