# Mesures MII sans accélération des compteurs

**À la reprise de TX, deux sollicitations d’une même résolution peuvent partir à moins d’une seconde d’intervalle.** Le [banc Verilator](exact.cpp) évalue chaque front du top complet. Il confirme sur les profils compact et diagnostic SFD que le magasin TX valide les deux sollicitations aux mêmes instants dans les quatre scénarios. La pause de TX décale le départ de la première trame et peut rapprocher les deux SFD.

## Mesures

Les temps sont exprimés en nanosecondes depuis le premier front SYS et NET après la levée du reset. Un SFD est daté au front montant TX qui fait apparaître le quartet haut de l’octet `D5` sur `txd` avec `tx_en` actif. Les [huit passages](results.csv) donnent les mêmes mesures sur les deux profils pour chaque scénario.

| Pause de TX | Premier SFD | Deuxième SFD | Écart entre SFD |
|---:|---:|---:|---:|
| 0 | 2 165 | 1 342 179 965 | 1 342 177 800 |
| 342 178 440 | 342 179 965 | 1 342 179 965 | 1 000 000 000 |
| 342 178 480 | 342 180 005 | 1 342 179 965 | 999 999 960 |
| 1 342 187 200 | 1 342 188 725 | 1 342 197 525 | 8 800 |

Le dernier mot de la première NS est transféré à **1 020 ns**. Le magasin TX valide cette trame à **1 280 ns**. La relance à **1 342 178 300 ns** produit le second transfert complet à **1 342 178 820 ns**, puis le second engagement à **1 342 179 080 ns**. Dans le dernier scénario les deux trames sont donc engagées avant la reprise de TX à **1 342 187 525 ns**. À 100 Mbit/s, 98 octets de trame et 12 octets d’intervalle occupent 8 800 ns. Les deux départs sont alors aussi proches que le permet le lien.

Le premier front TX supprimé aurait eu lieu à 325 ns. Les durées de pause du tableau comptent les fronts absents à raison de 40 ns par front. Les deux valeurs autour de la seconde diffèrent d’un seul front TX. Cette frontière est celle du stimulus choisi. Une suspension commençant à un autre moment, un autre déphasage ou une file déjà occupée peuvent la déplacer.

## Méthode et limites

- Le [lanceur de compilation](build.sh) crée une copie privée de chaque profil. Il y remplace uniquement les quatre adresses des amonts et leurs quatre bits de famille, comme dans le [banc MII](../../mii/README.md). Les quatre adresses de documentation utilisent le même prochain saut `fe80::1`. Aucune réponse n’est injectée.
- Le [module de mesure](top.sv) instancie `arty_top`. Le pilote maintient les resets pendant 20 périodes NET, puis les relâche ensemble. SYS tourne à 100 MHz, NET à 50 MHz et SYNC, RX et TX à 25 MHz. Les fronts montants de RX et de TX arrivent 5 ns après les fronts montants NET de rang pair. Seule TX est suspendue, après huit fronts actifs hors reset. Le pilote ne modifie aucun registre et n’accélère aucun intervalle. Les nanosecondes sont déduites des indices de fronts. Le temps CPU n’intervient pas.
- Le [contrôle](check.py) exige une seule commande, deux transferts complets en sortie ICMPv6, une relance au terme des 2²⁶ fronts NET et deux engagements complets du magasin. Il [vérifie](../../mii/frames.py) les deux trames de 98 octets, préambule et FCS inclus, leur cible, la somme ICMPv6, le groupe multicast et leur identité octet par octet. Dans le cas le plus long, il exige que les deux engagements précèdent le premier front TX rétabli. Le pilote vérifie aussi l’absence de rupture de flux au MAC.
- La mesure porte sur les sorties MII simulées du top et sur les deux premières sollicitations. Elle suppose les autres horloges continues et l’absence de reset durant la pause. La fréquence des arrêts d’horloge du PHY réel, les délais de broche, la congestion sous horloges continues et le comportement de la logique externe de reset restent hors de ce banc.

## Rejeu local

Depuis la racine avec Verilator 5.048, G++, Bash, Python 3.10 ou plus récent et les [profils générés](../../README.md#rejeu-local) dans `ND`. Le lanceur exécute huit simulations en parallèle. Conserver les Verilog, les journaux et les exécutables dans un répertoire privé.

```bash
set -euo pipefail
umask 077
D=docs/reports/r02-nd6-20270101/spacing/exact
WORK=$(mktemp -d out/nd-exact.XXXXXXXX)
bash "$D/run.sh" "$ND" "$WORK" | diff -u "$D/results.csv" -
```
