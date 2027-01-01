# R02 · Retour du SFD à ICMPv6, sans accélération des compteurs

Le [banc Verilator](exact.cpp) rejoue les quatre scénarios de la [mesure initiale](../../spacing/exact/README.md) sur les profils compact et diagnostic SFD. Il observe les deux premières sollicitations d’une même résolution sur les sorties MII du top complet. Les quatre amonts partagent le prochain saut `fe80::1`. Le banc n’injecte aucune annonce de voisin.

## Mesures

| Pause de TX | Premier SFD | Confirmation NET | Deuxième SFD | Écart avant | Écart après |
|---:|---:|---:|---:|---:|---:|
| 0 | 2 165 | 2 240 | 1 342 181 165 | 1 342 177 800 | 1 342 179 000 |
| 342 178 440 | 342 179 965 | 342 180 040 | 1 684 358 965 | 1 000 000 000 | 1 342 179 000 |
| 342 178 480 | 342 180 005 | 342 180 080 | 1 684 359 005 | 999 999 960 | 1 342 179 000 |
| 1 342 187 200 | 1 342 188 725 | 1 342 188 800 | 2 684 367 725 | 8 800 | 1 342 179 000 |

Les temps sont exprimés en nanosecondes depuis le premier front SYS et NET après la sortie de reset. Les deux pauses proches de 342 ms diffèrent d’une période TX. Les noms `equal` et `short` du [CSV](results.csv) désignent les scénarios qui, [avant correction](../../spacing/exact/results.csv), donnaient exactement une seconde ou une période de moins. Pour chaque pause, le premier front TX supprimé aurait eu lieu à 325 ns.

**Les huit relectures donnent un écart de 1,342179 s entre les deux départs.** Pour cette phase des horloges, la confirmation arrive 75 ns après chaque SFD. Le transfert du dernier mot de la première sollicitation à 1 020 ns et son engagement à 1 280 ns sont inchangés. Les octets émis, le premier SFD et le calendrier des pauses sont identiques à ceux des huit témoins initiaux.

Lors de la pause la plus longue, l’ancienne logique engageait déjà la deuxième trame à 1 342 179 080 ns, avant le retour de TX à 1 342 187 525 ns. La confirmation de la première sollicitation intervient désormais à 1 342 188 800 ns. La relance suit à 2 684 366 080 ns, exactement 1 342 177 280 ns plus tard. Le deuxième engagement a lieu à 2 684 366 860 ns.

## Contrôles

- Le [module de mesure](top.sv) observe le transfert du dernier mot ICMPv6, l’engagement de la trame complète, la confirmation `nd_launch`, le compteur d’essais et le temporisateur. Le pilote date le SFD directement sur le bus MII au front TX qui fait apparaître le quartet haut de `D5` avec `tx_en` actif.
- À chaque front NET, le pilote contrôle que la sollicitation transférée reste en attente avec un temporisateur nul jusqu’à la confirmation. Il exige que chaque confirmation corresponde à une trame déjà commencée et que le compteur d’essais suive exactement les départs confirmés. Il compare le temporisateur au nombre de fronts écoulés depuis la confirmation et rejette tout échec de résolution ou toute rupture de flux au MAC.
- Le [contrôle des traces](check.py) exige une commande, deux transferts complets, deux engagements, deux confirmations pendant les trames et une seule relance après 2²⁶ fronts NET. Il vérifie l’écart entre SFD, l’identité octet par octet des deux sollicitations et les [champs des trames](../../mii/frames.py) de 98 octets, dont la cible, le groupe multicast, la somme ICMPv6 et le FCS.
- Le [lanceur de compilation](build.sh) crée une copie privée du top avec les quatre adresses IPv6 de documentation et leurs bits de famille. Le pilote maintient les resets pendant 20 périodes NET puis les relâche ensemble. SYS tourne à 100 MHz, NET à 50 MHz et SYNC, RX et TX à 25 MHz. Les fronts montants de RX et de TX arrivent 5 ns après les fronts montants NET de rang pair. Seule TX est suspendue, après huit fronts actifs hors reset. Aucun registre n’est forcé et tous les fronts actifs sont simulés.

Ce banc s’arrête à la fin de la deuxième trame. Les trois départs, le délai de réponse final et la reprise du service font l’objet des [autres contrôles R02](../README.md). Ces mesures concernent les sorties simulées, sans caractérisation des broches ni du PHY réel.

## Rejeu local

Depuis la racine avec Verilator 5.048, G++, Bash, Python 3.10 ou plus récent et les deux profils générés du candidat dans `ND`. Le lanceur exécute huit simulations en parallèle. Conserver les Verilog, les journaux et les exécutables dans un répertoire privé.

```bash
set -euo pipefail
umask 077
D=docs/reports/r02-nd6-20270101/confirmed/exact
WORK=$(mktemp -d out/nd-exact.XXXXXXXX)
bash "$D/run.sh" "$ND" "$WORK" | diff -u "$D/results.csv" -
```
