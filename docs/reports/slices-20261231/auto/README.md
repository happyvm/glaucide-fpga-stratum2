# Distribution des resets SYS et de démarrage, UART en LUTRAM

**Garder `net_auto` et les compteurs d’origine.** Aucun des quatre routages ne réduit la surface. Le meilleur reste à **12 884 slices sur 15 850 (81,29 %)**. Il reste 2 966 slices libres et 588 avant le seuil de 85 %. Atteindre 80 % impose de descendre à 12 680 slices, soit encore **204 à gagner**.

## Résultats sur Arty A7-100T

| [Routage](comparison.csv) | Slices | Écart | Occupation | LUT | FF | Groupes | Setup (ns) | Hold (ps) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [net_auto](../packing/net_auto/metrics.csv) | **12 884** | 0 | **81,29 %** | 33 381 | 41 549 | 808 | +1,559 | +14 |
| [sys_auto](sys_auto/metrics.csv) | 12 923 | +39 | 81,53 % | 33 379 | 41 531 | 756 | +1,527 | +14 |
| [root_auto](root_auto/metrics.csv) | 12 919 | +35 | 81,51 % | 33 379 | 41 544 | 808 | +0,798 | +21 |
| [all_auto](all_auto/metrics.csv) | 12 901 | +17 | 81,39 % | 33 369 | 41 528 | 756 | +1,001 | +7 |
| [uart_auto](uart_auto/metrics.csv) | 13 095 | +211 | 82,62 % | 33 276 | 39 902 | 829 | +1,475 | +18 |

Les cinq versions utilisent 54 BRAM36 et cinq DSP. La ligne `reference` du CSV correspond à `net_auto`. Les valeurs négatives de `saved_slices` désignent une occupation supérieure à la référence.

## Pourquoi conserver les réglages actuels

### Resets

Les trois modifications de distribution réduisent le nombre de bascules dans `u_reset`, qui passe de 76 à 58 avec `sys_auto`, 71 avec `root_auto` et 55 avec `all_auto`. Ces économies expliquent la totalité des FF gagnés pour ces trois essais. Le [nombre de sites avec registres](fill.csv) augmente pourtant de 51, 26 et 7 respectivement. Dans le cas le plus proche de la référence, `all_auto`, les [sites sans registre](controls.csv) augmentent aussi de dix, soit 17 slices supplémentaires au total.

La [marge de setup minimale](paths.csv) de `net_auto` et de `sys_auto` se situe entre l’accumulateur d’horloge et le contrôle d’expiration du stockage TX. Avec `root_auto` et `all_auto`, elle se déplace vers le trajet de `startup_hold` à 100 MHz vers le reset SYNC à 25 MHz. La contrainte entre les deux fronts est de 10 ns. Le routage seul prend respectivement 8,252 et 7,955 ns. Les deux configurations perdent 761 et 558 ps de marge globale de setup par rapport à `net_auto`.

| [Distribution mesurée](resets.csv) | Pilotes SYS | Pilotes de démarrage | Charges par pilote NET | Setup du démarrage (ns) | Setup NET (ns) |
|---|---:|---:|---:|---:|---:|
| `net_auto` | 17 | 6 | 10 701 | +5,603 | +5,244 |
| `sys_auto` | 1 | 4 | 10 701 | +5,828 | +2,627 |
| `root_auto` | 17 | 1 | 10 701 | +0,798 | +3,660 |
| `all_auto` | 1 | 1 | 10 701 | +1,001 | +4,293 |
| `uart_auto` | 25 | 5 | 9 881 | +5,414 | +4,081 |

Dans les cinq routages, un seul pilote dessert NET. Les 1 271 charges SYS sont réparties sur 17 pilotes dans la référence. Leur regroupement sur un seul pilote réduit de 52 les groupes du domaine SYS dans `sys_auto` et `all_auto`. Les autres domaines gardent leurs effectifs dans ces deux essais.

### UART

| [Mesure physique](uart.csv) | Origine | LUTRAM | Écart |
|---|---:|---:|---:|
| Sites occupés uniquement par l’UART | 648 | 352 | −296 |
| Sites partagés avec l’UART | 108 | 94 | −14 |
| Sites sans UART | 12 128 | 12 649 | +521 |
| Total | 12 884 | 13 095 | +211 |

L’UART utilise 1 109 LUT dont 54 LUT de mémoire, 1 907 FF et 17 CARRY4. Le bloc économise 197 LUT, 1 648 FF et 246 CARRY4. Les sites qui contiennent de la logique UART diminuent de 310. À l’échelle du circuit complet, les 105 LUT et 1 647 FF en moins s’accompagnent d’une hausse de 211 slices. La répartition ci-dessus décrit les deux placements observés. Elle ne permet pas de prédire le placement d’une prochaine version.

Avec les mêmes compteurs en LUTRAM, le passage de [`region`](../uart-crc-nd/README.md) à `net_auto` libère 34 slices (13 129 → 13 095). Avec les compteurs d’origine, il en libère 113 (12 997 → 12 884). La variante UART reste donc écartée pour les trois distributions testées, y compris [`force128`](../uart-crc-nd/force128/README.md).

## Contrôles physiques

Les quatre vérifications finales passent aux coins lent et rapide et avec les délais MII resserrés de 1 ns. Les huit horloges, les neuf chemins de hold contrôlés et les exceptions sont conformes au profil. L’inventaire des traversées d’horloge est identique à celui de [`net_auto`](../packing/net_auto/cdc.txt), avec 3 289 traversées sûres. Aucun retour de l’alerte ULMTCS-1.

Les 12 avertissements DRC et les 71 avertissements de méthodologie correspondent aux catégories attendues, dont les mêmes 57 mémoires. Sept PDRC-190 concernent les trois resets et les quatre paires Gray. La plus faible marge de hold relevée sur ces paires vaut +160 ps sur l’ensemble de la campagne.

## Méthode

La référence est le [routage `net_auto`](../packing/README.md) contrôlé à nouveau sur son checkpoint. Les trois essais de distribution partent de la [même synthèse SFD](../selection/input.sha256). L’essai des compteurs reprend le [checkpoint UART en LUTRAM](../uart-crc-nd/uart/input.sha256). Les deux fichiers générés `arty_top.v` et `arty_top_board.v` sont identiques entre les deux synthèses. La différence porte sur le [module UART](../uart-crc-nd/uart/change.patch).

| Essai | Reset NET | Reset SYS | Maintien au démarrage | Compteurs UART |
|---|---|---|---|---|
| `net_auto` | Libre | Par région, cible 64 | Par région | Registres |
| `sys_auto` | Libre | Libre | Par région | Registres |
| `root_auto` | Libre | Par région, cible 64 | Libre | Registres |
| `all_auto` | Libre | Libre | Libre | Registres |
| `uart_auto` | Libre | Par région, cible 64 | Par région | LUTRAM |

Dans les [réglages de distribution](../density/reset.tcl), « libre » signifie que Vivado peut répartir les charges sans cible numérique de fanout ni regroupement imposé par région d’horloge. Les registres de reset, la [séquence de démarrage](../../../../rtl/hdl/arty_reset.v) et la distribution du domaine SYNC à 25 MHz restent dans le circuit. Les quatre essais utilisent Vivado 2026.1 sur `xc7a100tcsg324-1` avec deux threads, `ExploreArea`, `AltSpreadLogic_high`, optimisation physique `Explore` et routage standard. Horloges à 100/50/25 MHz, incertitude de hold de 50 ps. Un routage complet par configuration.

Le [comparateur](../packing/compare.sh) contrôle les empreintes des synthèses, les directives et les réglages réellement appliqués. La [mesure des resets](../../../../tools/vivado/report_resets.tcl) compte les pilotes et les broches de charge physiques. Les requêtes de timing ciblent séparément le pire chemin de setup et de hold issu de chaque famille. Le [contrôle des résultats](resets.py) vérifie que le pic de charges est compatible avec le total et que la marge la plus faible correspond au rapport Vivado.

Aucun changement des sources de production ou de TxHDL. Les [preuves et simulations de l’UART](../uart-crc-nd/README.md#compteurs-uart) restent celles de la synthèse évaluée précédemment. Aucun nouveau test Rust ni nouvelle preuve d’équivalence des netlists routées. Aucun accès à la carte ni au réseau de test. Les checkpoints et images restent privés.

## Rejeu local

Depuis la racine du dépôt, utiliser les deux synthèses existantes et un dossier neuf. Les commandes suivantes lancent les quatre essais indépendants puis produisent les tableaux de comparaison.

```bash
set -eu
root=$PWD
study="$root/docs/reports/slices-20261231"
ref="$root/out/select-area.VT0xpFB5"
uart="$root/out/three.CQkbk3TH/uart"
base="$root/out/packing.kgoCMiLs/net_auto"
work=$(mktemp -d "$root/out/auto.XXXXXXXX")
for name in sys_auto root_auto all_auto; do
    bash "$study/packing/run.sh" "$ref/synth/post_synth.dcp" "$work" "$name"
done
bash "$study/packing/run.sh" "$uart/synth/post_synth.dcp" "$work" uart_auto
bash "$study/packing/compare.sh" "$base" "$work" "$work/tables"
```

Le [contrôle des quatre images](../check.py) confronte les rapports et les empreintes aux données de la campagne initiale. Un nouveau routage peut nécessiter une nouvelle revue.

```bash
for name in sys_auto root_auto all_auto uart_auto; do
    python3 docs/reports/slices-20261231/check.py "auto/$name" "out/auto.NtL5BxG2/$name"
done
```
