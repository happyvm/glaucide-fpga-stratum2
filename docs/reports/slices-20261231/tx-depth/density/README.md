# Densité de placement des deux versions TX

**La référence à deux entrées atteint 11 618 slices sur 15 850 (73,30 %) avec `floor39`.** Elle libère 1 266 sites par rapport à `net_auto`, soit 1 062 de mieux que l’objectif de 12 680. Placement retenu avec les files existantes pour les prochains essais locaux de surface. Voir le [rejeu Rust, Rust/Verilog et formel](qualification/README.md). Conserver `net_auto` comme témoin sans réservation. Le lot 26 reste la référence de qualification.

## Résultats après routage

| [Mesures](comparison.csv) | Entrées par file TX | Slices | Puce | Zone autorisée | LUT | FF | Groupes | Setup (ns) | Hold (ps) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `net_auto` | 2 | 12 884 | 81,29 % | 81,29 % | 33 381 | 41 549 | 808 | +1,559 | +14 |
| `net_auto` | 1 | 13 168 | 83,08 % | 83,08 % | 32 485 | 40 262 | 789 | +1,059 | +9 |
| `floor25` | 2 | 12 399 | 78,23 % | 89,85 % | 33 353 | 41 552 | 802 | +1,104 | +17 |
| `floor25` | 1 | 12 261 | 77,36 % | 88,85 % | 32 467 | 40 264 | 780 | +1,400 | +8 |
| **`floor39`** | **2** | **11 618** | **73,30 %** | **91,83 %** | **33 357** | **41 547** | **799** | **+1,261** | **+15** |
| `floor39` | 1 | 11 801 | 74,45 % | 93,27 % | 32 464 | 40 266 | 817 | +1,899 | +19 |

Toutes les versions utilisent 54 BRAM36 et cinq DSP. La colonne « Puce » divise par les 15 850 sites physiques. Vivado rapporte le taux dans la zone autorisée tant que la contrainte est active.

![Occupation des trois placements avec les files à deux entrées](sites.svg)

La [carte](map_sites.py) utilise les coordonnées X et Y des sites SLICE du composant. Le blanc correspond aux coordonnées sans site SLICE. Un site compte comme occupé dès qu’il accueille au moins une primitive.

**Origine du gain.** À files identiques, `floor39` retire seulement 24 LUT et deux FF par rapport à `net_auto`. Le placement regroupe mieux les ressources existantes. Sur les sites comportant des registres, on passe de 3,751 à 4,076 FF par site. Les sites contenant des FF sans LUT passent de 2 711 à 1 983. Les sites contenant au moins une primitive des douze files passent de 660 à 617 (−43) et les sites sans ces files de 12 224 à 11 001 (−1 223). Le [chemin limitant](paths.csv) passe de l’accumulateur d’horloge vers l’expiration TX au trajet FCS Ethernet vers le registre T3. La marge de setup baisse de 298 ps.

**Intérêt de la simplification TX.** À placement comparable, une entrée gagne 138 slices sur `floor25`, mais coûte 183 slices sur `floor39` et 284 sur `net_auto`. Sur `floor39`, les 166 sites économisés sur les files sont dépassés par 349 sites supplémentaires ailleurs. Ce prototype donne la meilleure marge de setup. Il reste expérimental car la priorité est la surface. Sa validité dépend aussi de la longueur minimale des trames.

**Capacité pour une évolution.** Sur `floor39` avec les files actuelles, 4 232 sites sont physiquement vides. Parmi eux, seuls 1 034 sont accessibles au placement sous cette contrainte. Les 3 198 autres forment la bande réservée. Le [contrôle de libération](release.tcl) rouvre chaque circuit routé en mémoire et lève uniquement cette interdiction. Les quatre contrôles retrouvent zéro site interdit, les mêmes nombres de connexions routées, les mêmes marges temporelles et le même bilan DRC. Aucun fichier de conception ne change. La capacité réellement exploitable par une fonction supplémentaire dépendra de son routage et de ses horloges. Refaire le placement et les contrôles à chaque intégration, en ajustant la bande si nécessaire.

## Protocole du 31 décembre 2026

Les deux versions utilisent le diagnostic SFD et l’accumulateur partagé. La référence conserve les douze files TX à deux entrées. Le [prototype à une entrée](../README.md) reste une copie privée. Les [empreintes de référence](../../selection/input.sha256) et [du prototype](../input.sha256) identifient les deux synthèses réutilisées. Chaque placement repart du point de contrôle après synthèse, sans placement incrémental.

Vivado 2026.1, XC7A100T-CSG324-1, deux fils pour le placement et le routage, horloges 100/50/25 MHz, incertitude de hold de 50 ps. Les quatre nouveaux routages gardent les [réglages de reset de `net_auto`](../../density/reset.tcl), `ExploreArea`, `AltSpreadLogic_high` et `phys_opt_design -directive Explore`. Les contrôles fonctionnels des deux versions sont ceux des synthèses antérieures. Seul le placement change.

Le [relevé de la grille](grid.tcl) donne 82 slices par rangée en bas du circuit. La [contrainte temporaire](envelope.tcl) interdit des sites SLICE après optimisation, avant placement. Elle ne réserve ni chemin de routage, ni BRAM, ni DSP. Le [décompte par coordonnées](packing.csv) utilise les sites distincts des primitives placées.

| Placement | Rangées réservées | SLICEL | SLICEM | Capacité restante | Sites occupés avant réservation, référence / prototype |
|---|---|---:|---:|---:|---:|
| `floor25` | Y0 à Y24 | 1 475 | 575 | 13 800 | 337 / 752 |
| `floor39` | Y0 à Y38 | 2 301 | 897 | 12 652 | 984 / 1 492 |

La dernière colonne compte les sites occupés dans la bande avant de la réserver. Les changements de regroupement peuvent affecter tout le circuit. Avec 39 rangées réservées, tout placement légal se situe mécaniquement sous 12 680 slices. L’intérêt de cet essai est donc de vérifier si le circuit tient, si le routage aboutit et si le timing reste positif. Avec 25 rangées, dépasser 80 % reste possible.

## Vérifications physiques

Les quatre circuits sont entièrement routés. La vérification des coins lent et rapide, des entrées et sorties MII, des DSP et des traversées d’horloge ainsi que l’essai de sensibilité aux délais Ethernet passent sur les quatre images générées localement. Les rapports de chaque circuit sont accessibles ci-dessous.

| Placement | Files actuelles | Prototype |
|---|---|---|
| `floor25` | [Contrôles](floor25/reference/signoff.txt) · [Libération](floor25/reference/release.csv) | [Contrôles](floor25/reduced/signoff.txt) · [Libération](floor25/reduced/release.csv) |
| `floor39` | [Contrôles](floor39/reference/signoff.txt) · [Libération](floor39/reference/release.csv) | [Contrôles](floor39/reduced/signoff.txt) · [Libération](floor39/reduced/release.csv) |

Comme sur les placements de départ, le bilan méthodologique contient sept alertes PDRC-190 sur la référence et trois sur le prototype. Les trois alertes communes concernent les resets. Les quatre supplémentaires sur la référence concernent les paires de registres Gray de la traversée de commandes. Sur [`floor39` avec deux entrées](floor39/reference/gray.tsv), leur marge de hold minimale vaut +191 ps. Le [bilan CDC](floor39/reference/cdc.txt) est identique à celui de `net_auto`. Sur la version à deux entrées, le pilote unique du reset NET conserve ses 10 701 charges. Sur `floor39`, ses marges sont de +3,113 ns en setup et +246 ps en hold. La carte et l’exporteur UART restent inchangés.

## Reproduction locale

Définir `REF` et `TX` avec les chemins absolus des deux fichiers privés `post_synth.dcp`. `NET_AUTO` et `TX_AUTO` désignent les dossiers des deux routages de départ avec leurs rapports. Depuis la racine du dépôt, avec Vivado dans le PATH et un répertoire `out` existant, lancer les quatre essais.

```bash
set -euo pipefail
umask 077
sl="$PWD/docs/reports/slices-20261231"
den="$sl/tx-depth/density"
work=$(mktemp -d "$PWD/out/tx-density.XXXXXXXX")
(cd "$work" && vivado -mode batch -nojournal -nolog -source "$den/grid.tcl" -tclargs "$REF" > grid.log 2>&1)
for rows in 25 39; do
    profile=floor$rows
    mkdir "$work/$profile"
    for name in reference reduced; do
        input="$REF"
        if [[ $name == reduced ]]; then input="$TX"; fi
        bash "$den/place.sh" "$input" "$work/$profile" "$name" "$profile"
        dir="$work/$profile/$name"
        (cd "$dir" && vivado -mode batch -nojournal -nolog -source "$den/release.tcl" \
            -tclargs "$dir/route/post_route.dcp" "$rows" "$dir/released" > release.log 2>&1)
    done
done
python3 "$den/compare.py" "$NET_AUTO" "$TX_AUTO" "$work" "$work"
python3 "$den/map_sites.py" "$work/grid.tsv" "$NET_AUTO" "$work" "$work/comparison.csv" > "$work/sites.svg"
```

Le [comparateur](compare.py) recoupe les sites avec l’utilisation Vivado, les marges, le nombre de connexions routées, les groupes de commandes et les [quatre familles de reset](resets.csv). Les fichiers bruts, les images et les clés de test restent privés.

Pour contrôler les artefacts d’origine, exécuter `python3 "$sl/check.py" "tx-depth/density/$profile/$name" "$dir"` pour chaque couple du tableau. Ce contrôle compare les empreintes des fichiers, les alertes et les synchroniseurs à ceux des quatre routages examinés. Une nouvelle génération peut produire de nouvelles empreintes.
