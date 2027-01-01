# Compteurs UART en LUTRAM · Comparaison de force128 et region

**Conserver l’UART d’origine avec `region`.** Sur les compteurs en LUTRAM, `force128` ajoute 54 slices par rapport à `region` et 186 par rapport à la référence. Les marges de setup et de hold du candidat augmentent respectivement de 275 ps et 8 ps. Les quatre images tiennent le timing.

| [Routage](comparison.csv) | Slices | Occupation | LUT | FF | Setup | Hold | Groupes de commande |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Origine · region](../../density/region/metrics.csv) | **12 997** | 82,00 % | 33 375 | 41 622 | +1,578 ns | +16 ps | 1 234 |
| [Origine · force128](../../density/force128/metrics.csv) | **12 997** | 82,00 % | 33 373 | 41 629 | +1,464 ns | +19 ps | 1 342 |
| [LUTRAM · region](../uart/metrics.csv) | 13 129 | 82,83 % | 33 274 | 39 984 | +1,427 ns | +13 ps | 1 231 |
| [LUTRAM · force128](metrics.csv) | 13 183 | 83,17 % | 33 278 | 39 986 | +1,702 ns | +21 ps | 1 383 |

Les quatre images utilisent 54 BRAM36 et cinq DSP. À occupation égale sur l’UART d’origine, `region` a 114 ps de marge supplémentaire en setup, 3 ps de moins en hold et 108 groupes de commande de moins. Il reste 2 853 slices libres sur cette référence contre 2 667 avec la LUTRAM sur `force128`.

## Pourquoi le gain local ne suffit pas

Le [décompte des sites](packing.csv) distingue les slices qui contiennent au moins une cellule UART, même quand d’autres blocs les partagent, de toutes les autres slices. Ces deux catégories sont disjointes.

| Placement | Sites avec UART | Dont réservés à l’UART | Sites sans UART | Total |
|---|---:|---:|---:|---:|
| Origine · region | 738 | 639 | 12 259 | 12 997 |
| Origine · force128 | 733 | 635 | 12 264 | 12 997 |
| LUTRAM · region | 437 | 336 | 12 692 | 13 129 |
| LUTRAM · force128 | 454 | 347 | 12 729 | 13 183 |

À synthèse LUTRAM identique, les 54 slices supplémentaires se répartissent entre 17 sites avec UART et 37 sans UART. À réglage `force128` identique, remplacer les compteurs d’origine par la LUTRAM économise 279 sites avec UART. Les autres sites augmentent de 465, ce qui explique le surcoût net de 186 slices.

Le reset NET dessert 9 881 entrées dans les deux placements LUTRAM. Entre [region](../uart/resets.csv) et [force128](resets.csv), il passe de 79 à 81 pilotes. Le maximum descend de 774 à 196 entrées par pilote. La répartition s’améliore sur ce critère sans réduire la surface totale. La marge de setup des chemins issus du reset NET passe de +8,361 à +7,167 ns et celle de hold de +57 à +73 ps.

Les [groupes de commande](controls.csv) passent de 1 231 à 1 383. Les 152 groupes supplémentaires correspondent exactement à la hausse des groupes portant le reset NET, de 579 à 731. Les sites avec LUT et FF augmentent de 45, ceux avec LUT seules de 41. Les sites avec FF seuls diminuent de 23 et les autres de 9, soit un solde de +54.

## Contrôles de l’image LUTRAM sur force128

Les [contrôles finaux](signoff.txt) passent aux coins lent et rapide. Avec des délais MII resserrés de 1 ns, les marges atteignent +5,299 ns en RX et +1,857 ns en TX. Les 66 135 connexions sont routées sans erreur. Les [3 369 traversées sûres](cdc.txt) comprennent deux chemins synchrones SYS vers NET de plus que sur `region`.

Les [contrôles de l’image](../../check.py) retrouvent les 12 avertissements DRC et 72 avertissements de méthodologie attendus, dont ULMTCS-1. Les quatre [paires Gray](gray.tsv) restent sur des sites adjacents avec au moins 160 ps de marge en hold. Les [trois autres paires surveillées](sync.tsv) partagent chacune un site entre les deux étages.

## Méthode

Les deux versions de l’UART ont chacune une synthèse. Pour chaque version, les deux placements partent du même checkpoint de synthèse. Le nouvel essai réutilise [la synthèse de l’UART en LUTRAM](../uart/input.sha256). Les trois autres images sont celles de la [comparaison des resets](../../density/README.md) et du [premier essai UART](../README.md). Un seul routage a été mesuré par combinaison. Les écarts observés dépendent du placement.

Les deux profils appliquent `ExploreArea`, `AltSpreadLogic_high` et l’optimisation physique `Explore` sur Arty A7-100T. Vivado 2026.1 utilise les horloges 100/50/25 MHz avec 50 ps d’incertitude de hold. Le [réglage](../../density/reset.tcl) modifie uniquement la distribution du reset NET. SYS reste groupé par région d’horloge avec une cible de 64 charges par pilote.

- `region` conserve le regroupement par région d’horloge sur NET sans cible numérique.
- `force128` retire ce regroupement sur NET et vise 128 charges par pilote. La cible peut être dépassée. Les rapports de reset comptent les entrées physiques desservies.

Les [comparaisons cycle par cycle et preuves UART](../README.md#compteurs-uart) portent sur le même RTL et restent valables avant placement. Elles n’ont pas été relancées. Les contrôles physiques ne démontrent pas l’équivalence formelle entre les deux netlists routées. Aucun chargement sur carte, aucune modification du réseau ou de TxHDL.

## Placement incrémental

Le placement attribue un emplacement physique aux cellules logiques du FPGA. Le routage choisit les connexions entre elles. En [mode incrémental](https://docs.amd.com/r/2026.1-English/ug904-vivado-implementation/Incremental-Mode), Vivado compare la nouvelle conception à une version de référence déjà routée. Il peut reprendre les positions des cellules correspondantes et leurs connexions. Il garde la possibilité de les modifier pour tenir le timing ou réussir le routage.

L’intérêt ici serait de limiter les déplacements hors de l’UART, sans garantie de gain en slices. La licence BASIC installée [refuse cette fonction](../uart/incremental.txt). Les deux essais utilisent un placement et un routage complets.

## Rejeu local

La commande suivante produit le nouveau placement dans un dossier vierge et conserve les trois références. Les checkpoints, les images et les clés de test restent privés.

```bash
set -eu
root=$PWD
study="$root/docs/reports/slices-20261231"
here="$study/uart-crc-nd/force128"
original="$root/out/density.iXw9okNX"
uart="$root/out/three.CQkbk3TH/uart"
work=$(mktemp -d "$root/out/uart-force128.XXXXXXXX")
(cd "$uart" && sha256sum -c "$here/../uart/input.sha256")
ln -s "$uart/region" "$work/region"
cd "$work"
bash "$study/replay.sh" "$uart/synth/post_synth.dcp" "$work/force128" force128
for profile in region force128; do
    vivado -mode batch -nojournal -nolog -source "$root/tools/vivado/report_resets.tcl" \
        -tclargs "$work/$profile/route/post_route.dcp" "$work/resets-$profile"
done
vivado -mode batch -nojournal -nolog -source "$study/selection/pair/sync.tcl" \
    -tclargs "$work/force128/route/post_route.dcp" "$work/force128/sync.tsv"
bash "$here/compare.sh" "$original" "$work" "$work/tables"
```

Le [comparateur](compare.sh) vérifie que chaque paire de placements utilise la même synthèse et les réglages attendus. Les lignes `reference-*` correspondent à l’UART d’origine et les lignes `uart-*` aux compteurs en LUTRAM. La colonne `saved_slices` indique l’économie par rapport à l’UART d’origine sur `region`.

Pour contrôler l’image locale de cette campagne depuis la racine du dépôt, lancer la commande suivante. Un autre routage nécessite une nouvelle revue des empreintes et rapports.

```bash
python3 docs/reports/slices-20261231/check.py uart-crc-nd/force128 out/three.CQkbk3TH/uart/force128
```
