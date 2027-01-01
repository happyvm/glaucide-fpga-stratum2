# S01 · Quatre échéances de sondes simultanées

**1er janvier 2027 · Une sonde peut obtenir UDP4 pendant que le paquet précédent occupe encore l’émetteur UDP.** Sur les [48 accords par profil](cases.csv), 22 rencontrent `udp4_tx.st == 3`, dont six avec le magasin plein. Les événements concordent sur les deux tops. Chaque sonde reçoit sa propre confirmation.

Le [banc](multi.svh) avance les quatre échéances sur un même front descendant NET après apprentissage de la passerelle dans le modèle. Le premier pair en est à la reprise de résolution, les trois autres au décalage d’amorçage. Seuls les champs de date des quatre minuteurs sont ajustés. Le client choisit l’ordre, les arbitres et les files du top restent libres. Les [12 essais](simulate.py) combinent deux phases TX, des annonces de voisinage et des séries avec ou sans requêtes NTP en clair ou signées sur les entrées MII simulées.

Dans `run-770-19`, l’échéance survient pendant les 770 annonces. À chacun des quatre accords, le magasin contient 1 024 mots. La quatrième sonde trouve aussi `ut4r_rx_valid` haut. Les temps sont en microsecondes.

| Pair | État UDP4 à l’accord | Accord → publication | Publication → confirmation | Accord → confirmation | Accord → dernier quartet FCS |
|---|---:|---:|---:|---:|---:|
| 0 | 0 | 0,340 | 416,620 | 416,960 | 417,124 |
| 1 | 3 | 11,980 | 422,460 | 434,440 | 434,604 |
| 2 | 3 | 17,540 | 422,740 | 440,280 | 440,444 |
| 3 | 3 | 17,540 | 423,020 | 440,560 | 440,724 |

La publication est le transfert dans `ut4r`. La confirmation correspond au front où le client reconnaît son nonce et ancre T1. Elle peut précéder la fin du FCS puisque le SFD a déjà été observé. Le [contrôle](check.py) suit les publications UDP4 dans l’ordre des accords, réponses locales comprises. Il décode la destination et le nonce de chaque sonde MII, recalcule le ticket, vérifie les CRC et rapproche le pair, la capture et la confirmation.

Sur les [deux profils](results.txt), le maximum de l’accord à la confirmation vaut **440,560 µs** pour un [plafond](../bounds.csv) de 18 537,260 µs. Depuis le mot d’octet 40, il vaut 423,160 µs pour un plafond de 9 607,220 µs. Ces essais vérifient le cas du prédécesseur avec des échéances rapprochées artificiellement. Ils ne mesurent pas la fréquence de cette situation en fonctionnement courant.

## Rejeu local

Depuis la racine, désigner les deux fichiers Verilog privés et un dossier neuf. Les trames restent dans la simulation Verilator.

```sh
set -euo pipefail
umask 077
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden:${PYTHONPATH:-}"
D=docs/reports/s01-ntp-20270101/burst
mkdir "$WORK"
bash "$D/build.sh" "$COMPACT" "$WORK/compact"
bash "$D/build.sh" "$SFD" "$WORK/sfd"
python3 "$D/simulate.py" "$WORK/compact"
python3 "$D/simulate.py" "$WORK/sfd"
python3 "$D/check.py" "$WORK" "$WORK/cases.csv"
cmp "$D/cases.csv" "$WORK/cases.csv"
```
