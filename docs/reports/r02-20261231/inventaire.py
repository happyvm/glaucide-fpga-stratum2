"""Index documentaire des termes prescriptifs dans les sources de R01."""
import hashlib
import re
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
R01 = HERE.parent / "rfc-20261230"
TERM = re.compile(
    r"\b(?:(?:must|shall|should)(?:\s+not)?|required|(?:not\s+)?recommended)\b",
    re.I,
)
TITLE = re.compile(r"^(?:Appendix +)?((?:[A-Z]|\d+)(?:\.\d+)*)(?:\.|(?<=\d)  ) *[A-Z]")
UNNUMBERED = {768: ("Fields", "IP Interface", "User Interface"),
              826: ("Packet Reception",), 894: ("Frame Format",)}


def headings(number, lines):
    section = "?"
    for i, line in enumerate(lines, 1):
        title = line.strip() if number == 1122 else line.rstrip()
        match = TITLE.match(title)
        if match and not re.search(r"\. *\.", title) and number not in UNNUMBERED:
            section = match[1]
        if title.strip() in UNNUMBERED.get(number, ()):
            section = title.strip()
        yield i, section, line


def index(number, data):
    groups = defaultdict(lambda: defaultdict(list))
    text = data.decode("utf-8-sig", errors="replace")
    # Rattacher la négation à la première ligne sans décaler les suivantes.
    text = re.sub(r"\b(must|shall|should)[ \t]*\r?\n[ \t]*(not)\b",
                  r"\1 \2\n", text, flags=re.I)
    lines = text.split("\n")
    for line_no, section, line in headings(number, lines):
        for match in TERM.finditer(line):
            word = match[0]
            key = word.upper() if word.isupper() else word.lower()
            groups[section][key].append(str(line_no))
    return groups


def generate(sources):
    rules = defaultdict(set)
    for path in sorted((R01 / "rules").glob("*.psv")):
        for record in path.read_text().splitlines():
            name, section, *_ = record.split("|")
            rules[int(name.split("_")[0][3:]), section].add(name)

    rows = ["# Repères de lecture des 33 RFC", "",
            "Voir la [méthode et les limites](README.md#inventaire). "
            "Les numéros de ligne désignent les fichiers texte de R01. "
            "Le nombre de scénarios indique une correspondance de section uniquement.", ""]
    for entry in (R01 / "sources.sha256").read_text().splitlines():
        digest, filename = entry.split()
        data = (sources / filename).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Source différente de R01 — {filename}")
        number = int(filename[3:-4])
        rows.extend([f"## RFC {number}", "",
                     f"[Texte](https://www.rfc-editor.org/rfc/rfc{number}.txt) · "
                     f"[Scénarios R01](../rfc-20261230/matrix.md#rfc-{number})", ""])
        groups = index(number, data)
        if not groups:
            rows.extend(["Aucun terme repéré. Lecture manuelle nécessaire.", ""])
            continue
        rows.extend(["| Section présumée | Scénarios R01 | Termes et lignes |", "|---|---:|---|"])
        for section, words in groups.items():
            terms = " · ".join(f"{word} {', '.join(vals)}" for word, vals in words.items())
            rows.append(f"| {section} | {len(rules[number, section])} | {terms} |")
        rows.append("")
    return "\n".join(rows)


if __name__ == "__main__":
    (HERE / "inventaire.md").write_text(generate(Path(sys.argv[1])), encoding="utf-8")
