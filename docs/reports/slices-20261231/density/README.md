# Densité de placement du profil SFD · 31 décembre 2026

**Meilleur compromis de cette série, `region`.** La [campagne suivante](../packing/README.md) libère encore 113 slices avec `net_auto`. Il suffit de retirer la cible numérique de fanout du reset réseau et de garder le regroupement par région d’horloge. Les deux meilleurs routages occupent **12 997 slices sur 15 850 (82,00 %)**. À occupation égale, `region` garde 114 ps de plus en setup et 108 groupes de commande de moins que `force128`. Il cède 3 ps en hold à ce dernier. Les deux conservent l’avertissement ULMTCS-1.

Le gain de **15 slices** sur [area avec l’accumulateur partagé](../selection/README.md) représente 0,095 point d’occupation. Il reste 2 853 slices physiquement libres, dont 475 avant le plafond indicatif de 85 %. Atteindre 80 % demanderait de libérer encore 317 slices. Chaque réglage a été routé une fois sur ce checkpoint. Ce faible écart peut varier avec le RTL ou le placement. Le profil de production reste inchangé.

## Résultats après routage

| Profil | Slices | Écart à area | LUT | FF | Setup (ns) | Hold (ps) | Groupes | ULMTCS-1 |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| [area](../selection/metrics.csv) | 13 012 | 0 | 33 369 | 41 622 | +1,621 | +7 | 1 229 | Oui |
| [net256](net256/metrics.csv) | 13 012 | 0 | 33 369 | 41 622 | +1,621 | +7 | 1 229 | Oui |
| [net512](net512/metrics.csv) | 13 012 | 0 | 33 369 | 41 622 | +1,621 | +7 | 1 229 | Oui |
| [sys128](sys128/metrics.csv) | 13 010 | −2 | 33 372 | 41 620 | +1,427 | +7 | 1 225 | Oui |
| [merge](merge/metrics.csv) | 13 234 | +222 | 33 359 | 41 612 | +1,600 | +14 | 1 160 | Non |
| [region](region/metrics.csv) | **12 997** | **−15** | 33 375 | 41 622 | +1,578 | +16 | 1 234 | Oui |
| [force128](force128/metrics.csv) | **12 997** | **−15** | 33 373 | 41 629 | +1,464 | +19 | 1 342 | Oui |
| [force512](force512/metrics.csv) | 13 023 | +11 | 33 374 | 41 586 | +1,296 | +14 | 1 104 | Non |

Les [mesures comparées](comparison.csv) donnent 54 BRAM36 et cinq DSP partout. La ligne `reference` correspond à area. La colonne `saved_slices` compte les économies avec un signe positif.

## Méthode

Les essais partent tous du [checkpoint de synthèse](../selection/input.sha256) du sélecteur à accumulateur partagé, avec les ports complets, quatre amonts, clés de banc, compteurs et diagnostic SFD. Le [serveur de départ](../server/README.md) conserve ses deux copies de réponse. Vivado 2026.1 cible le `xc7a100tcsg324-1` avec `ExploreArea`, `AltSpreadLogic_high`, optimisation physique `Explore` et routage standard sur deux threads. Même synthèse, horloges à 100/50/25 MHz, incertitude de hold de 50 ps. Les expériences modifient la copie du checkpoint ouverte en mémoire. Les couples net256/net512 et force128/force512 comparent les cibles de fanout avec et sans regroupement par région. Le RTL, la bibliothèque TxHDL, les contraintes temporelles et la configuration habituelle de synthèse restent inchangés.

| Profil | Cible SYS | Cible NET | Réglage |
|---|---:|---:|---|
| area | 64 | 128 | [Distribution d’origine](../../../../tools/vivado/reset_distribution.tcl) |
| net256 | 64 | 256 | Cible réseau doublée |
| net512 | 64 | 512 | Cible réseau quadruplée |
| sys128 | 128 | 128 | Cible système doublée |
| merge | 64 | 128 | Passe `opt_design -control_set_merge` après `ExploreArea` |
| region | 64 | — | Retrait de `FORCE_MAX_FANOUT` sur NET seulement |
| force128 | 64 | 128 | Retrait de `MAX_FANOUT_MODE` sur NET |
| force512 | 64 | 512 | Même retrait, avec une cible de 512 |

Les [réglages des resets](reset.tcl) conservent le regroupement `CLOCK_REGION` sur SYS et le registre de maintien au démarrage. NET conserve ce regroupement sauf pour force128 et force512. La cible de fanout guide le placement. Le nombre maximal de charges observé peut la dépasser. La [mesure des resets](../../../../tools/vivado/report_resets.tcl) compte les pilotes et les broches de charge physiques, et mesure les marges de setup et de hold des chemins issus de chaque famille.

## Lecture des mesures

Dans le [rapport des commandes](controls.csv), un groupe correspond à une combinaison d’horloge, d’activation et de mise à zéro ou à un. Vivado décompose le total en un minimum, une contribution de la réplication en synthèse et une contribution de la réplication physique. La référence compte 447 + 102 + 680 = 1 229 groupes. La colonne `fanout_below_4` compte les groupes qui desservent moins de quatre emplacements. La colonne des emplacements de registres inutilisés reprend l’indicateur de Vivado dans les slices qui contiennent des registres.

Le [script de comptage](measure_density.py) distingue les signaux de reset apparaissant explicitement dans la colonne Set/Reset de Vivado des pilotes recensés par famille dans le checkpoint routé. Un pilote peut desservir d’autres entrées. Les quatre dernières classes de sites, avec LUT et FF, LUT sans FF, FF sans LUT, ou autres primitives seules, sont exclusives. La somme doit correspondre au rapport d’utilisation.

## Pourquoi la réduction des groupes ne suffit pas

- Les cibles NET de 256 et 512 conservent les 72 pilotes de la [référence](area-resets.csv). L’inventaire des sites occupés est identique. En passant la cible SYS à 128, on passe de 17 à [15 pilotes SYS](sys128/resets.csv) et on libère deux slices.
- Avec [region](region/resets.csv), les 72 pilotes NET desservent toujours 10 701 charges. Le maximum par pilote passe de 798 à 757. La différence de surface se répartit entre les sites mixtes (+4), les sites avec LUT seules (−17), ceux avec FF seuls (−7) et les autres (+5). Les cinq groupes supplémentaires apparaissent sur le reset NET.
- Sans regroupement par région, [force128](force128/resets.csv) emploie 79 pilotes NET, contre 36 pour [force512](force512/resets.csv). Le second supprime l’alerte ULMTCS-1 et économise 36 FF face à area, mais consomme 11 slices de plus.
- La [fusion des commandes](merge/resets.csv) réduit le nombre de pilotes du reset à 25 MHz de 20 à 3. La charge maximale passe de 241 à 4 330 broches. Les marges de ces chemins restent positives (+15,405 ns et +297 ps). Malgré 69 groupes de moins au total, les sites avec FF seuls augmentent de 111 et les sites mixtes de 93. Les 18 sites supplémentaires sans LUT ni FF portent le surcoût à 222 slices.

## Contrôles sur chaque image

Le [contrôle local](../check.py) confronte le DCP routé et le bitstream à leurs empreintes, vérifie les huit horloges, les neuf chemins de hold, les exceptions temporelles, les avertissements attendus, les traversées d’horloge et l’utilisation. Chaque contrôle de synchroniseur s’appuie sur les sites des deux étages et les mesures de timing du placement concerné. Les contrôles finaux couvrent les coins lent et rapide ainsi que les délais MII resserrés de 1 ns.

Sur [region](region/signoff.txt), les marges MII après resserrement restent de +5,299 ns en RX et +1,857 ns en TX. Les sept alertes PDRC-190 concernent trois synchroniseurs de reset et les quatre [liaisons Gray](region/gray.tsv). Le contrôle retrouve 12 avertissements DRC et 72 avertissements de méthodologie. Sur net256, net512, sys128 et merge, les rapports après routage ont été relancés à partir des checkpoints déjà routés après correction du script de rejeu.

La même synthèse sert à toutes les mesures. Les tests fonctionnels du RTL et ses preuves antérieures n’ont pas été relancés. Ces vérifications physiques n’établissent pas l’équivalence formelle entre netlists routées. Aucun chargement sur carte, aucune mesure réseau. Le lot 26 demeure la référence de qualification.

## Rejeu local

Depuis la racine du dépôt, renseigner `base` avec le répertoire de la [mesure à 13 012 slices](../selection/README.md) contenant `synth/` et `area/`. Le rejeu complet écrit uniquement dans un répertoire local neuf.

```bash
set -eu
root=$PWD
study="$root/docs/reports/slices-20261231"
base="$root/out/select-area.VT0xpFB5"
input="$base/synth/post_synth.dcp"
work=$(mktemp -d "$root/out/density.XXXXXXXX")
profiles=(net256 net512 sys128 merge region force128 force512)
(cd "$base" && sha256sum -c "$study/selection/input.sha256")
cd "$work"
vivado -mode batch -nojournal -nolog -source "$root/tools/vivado/report_resets.tcl" \
    -tclargs "$base/area/route/post_route.dcp" "$work/resets-area"
for name in "${profiles[@]}"; do
    bash "$study/replay.sh" "$input" "$work/$name" "$name"
    dcp="$work/$name/route/post_route.dcp"
    vivado -mode batch -nojournal -nolog -source "$root/tools/vivado/report_resets.tcl" \
        -tclargs "$dcp" "$work/resets-$name"
    vivado -mode batch -nojournal -nolog -source "$study/selection/pair/sync.tcl" \
        -tclargs "$dcp" "$work/$name/sync.tsv"
done
python3 "$study/compare.py" "$base/area" "${profiles[@]}"
python3 "$study/density/measure_density.py" "$base/area" "${profiles[@]}"
python3 "$study/density/test_density.py"
```

Le [contrôle des images archivées](../check.py) confronte les rapports et les empreintes des fichiers locaux à ceux de cette campagne. Une nouvelle exécution peut produire d’autres empreintes. Les rapports bruts, les checkpoints et les bitstreams restent hors du dépôt.
