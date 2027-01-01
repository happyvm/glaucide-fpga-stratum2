# R02 · Émission des erreurs ICMPv4 sur les broches MII

Le [banc local](mii.py) vérifie séparément les profils France compact et SFD du 1er janvier 2027. Les [résultats par trame](mii.csv) sont identiques entre profils. Sur chacun, **100 datagrammes donnent 20 erreurs ICMPv4, 43 silences attendus, 36 réponses NTP et une réponse Echo**. Chaque série débute par une requête NTP en clair et finit par une requête signée. Le contrôle porte aussi sur l’unique ARP de démarrage de chacune des 18 séries.

| Réponse par profil | Nombre | Octets cités | SFD RX → admission de l’erreur | SFD RX → SFD TX |
| --- | ---: | --- | --- | --- |
| Protocole inconnu, type 3 code 2 | 3 | 28 ou 68 | 6,173 à 7,353 µs | 7,646 à 9,006 µs |
| Port UDP fermé, type 3 code 3 | 9 | 28 ou 32 | 5,613 à 121,913 µs | 7,086 à 123,366 µs |
| Option malformée, type 12 code 0 | 8 | 32 à 68 | 6,493 à 9,373 µs | 7,966 à 11,046 µs |
| NTP en clair | 18 | — | — | 10,086 µs |
| NTP signé | 18 | — | — | 16,726 µs |
| Echo | 1 | — | — | 7,166 µs |

Le plus long délai correspond au datagramme de 1 500 octets, dont la vérification exige la réception complète. Sur les [versions IPv4 antérieures](../ipv4/inputs.sha256), le même corpus donne 63 silences par profil. Les 37 réponses NTP et Echo gardent exactement leurs délais après correction. Le vecteur `closed_options` de [N01](../../network-20261230/ip/check.py) produit désormais le type 3 code 3 avec les quatre octets d’options reçus. Le rejeu des rapports historiques conserve ses attentes initiales.

## Contrôles effectués

- Les symboles MII reçus sont comparés aux entrées, y compris les deux FCS volontairement incorrects. Le banc N01 reconstruit toutes les sorties, contrôle FCS, ordre de publication, horodatage au SFD, confirmation et retrait. Il recalcule les sommes IPv4 et UDP des réponses NTP, la signature si présente et vérifie la strate 2 et les dates.
- Pour chaque erreur, les adresses Ethernet et IP sont inversées, le TTL est de 64 et la somme ICMP est vérifiée. La citation doit contenir exactement l’en-tête IPv4 reçu, options comprises, puis huit octets de données. Le pointeur de type 12 vise la longueur fautive, le type si cette longueur manque, ou le premier octet non nul après la fin des options. Le banc vérifie notamment les positions 31 et 59.
- Les contrôles de silence couvrent les erreurs ICMP, le routage par source, les fragments, les adresses interdites, la diffusion IP et Ethernet, les troncatures, les sommes invalides et les longueurs UDP incohérentes. Le service UDP 123 et les réponses du port 123 aux ports 49 152 et 65 535 restent réservés. Une somme UDP omise en IPv4 est acceptée. Le cas minimal contient huit octets UDP et un bourrage Ethernet non nul qui doit rester hors du calcul et de la citation.

## Réarmement

Le [moniteur](timer.sv) repère le front NET `k` qui recharge le compteur à 4 999 999. Il vérifie le décrément à chaque cycle simulé. Le front de recharge suit d’un cycle la consommation du dernier mot, après la fin de la réception MII et avant la publication TX.

Dans les deux seules séries `expiry_minus_one` et `expiry`, le banc raccourcit une fois le compteur sur front descendant, après le deuxième en-tête. Les en-têtes sans options sont espacés de 1 156 fronts NET. Le journal conserve la réduction exacte pour reconstruire le décalage `boundary_net` du troisième en-tête par rapport à `k`.

| Décalage reconstitué | Capture du troisième en-tête | Nouvelle admission |
| ---: | --- | --- |
| 4 999 999 fronts | Refusée | Au quatrième datagramme |
| 5 000 000 fronts | Acceptée | 95 fronts après la capture du troisième |

Le seuil correspond à **100 ms à 50 MHz**. L’essai couvre les deux côtés du seuil en accéléré. Il ne simule pas cinq millions de cycles consécutifs et ne garantit aucun intervalle entre SFD TX si le MAC est bloqué. Les délais observés concernent des trames espacées, une phase des horloges 100/50/25 MHz et un statut synchronisé préchargé. Ils ne mesurent ni le démarrage à froid ni le comportement physique de la carte.

## Rejeu hors ligne

Depuis la racine du dépôt, avec Python 3, OpenSSL et Icarus Verilog 13, définir `TOPS` comme le dossier privé contenant `rtl/arty_top.v` et `synth/rtl/arty_top.v` aux [empreintes attendues](inputs.sha256). Le profil en clair seul ne fait pas partie de cette expérience. Les journaux, les stimuli et les binaires restent dans le répertoire privé.

```bash
set -euo pipefail
umask 077
D=docs/reports/r02-20270101/icmp4
mkdir -p out
W=$(mktemp -d "$PWD/out/r02-icmp4.XXXXXXXX")
export TMPDIR="$W" PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden"
unset PYTHONOPTIMIZE
python3 "$D/mii.py" "$TOPS" "$W/run" | diff -u "$D/mii.csv" -
python3 "$D/mii.py" "$TOPS" "$W/run" --recheck | diff -u "$D/mii.csv" -
```

Pour le témoin négatif, le même script accepte `--before` avec le répertoire des deux [anciens profils](../ipv4/README.md) et un autre répertoire de travail. Cette option vérifie également les empreintes des entrées.

```bash
python3 "$D/mii.py" "$OLD_TOPS" "$W/old" --before > "$W/old.csv"
python3 "$D/mii.py" "$OLD_TOPS" "$W/old" --before --recheck | diff -u "$W/old.csv" -
awk -F, '$4 ~ /^(ntp|cmac|echo)$/' "$W/old.csv" > "$W/controls.csv"
awk -F, '$4 ~ /^(ntp|cmac|echo)$/' "$D/mii.csv" | diff -u "$W/controls.csv" -
```
