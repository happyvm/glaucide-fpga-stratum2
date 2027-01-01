# R02 · Deux voisins IPv6 distincts

**La garde du voisin A laisse partir la sollicitation du voisin B.** Les [quatre simulations Icarus](results.csv) mesurent **19,520 µs** entre les SFD à destination de `fe80::1` et de `fe80::42`. Une sonde NTP s’intercale entre les deux. À 100 Mbit/s, la première sollicitation de 98 octets, la sonde de 122 octets et deux intervalles de 12 octets occupent exactement ces 19,520 µs.

Le [banc](pair.sv) active deux amonts, `2001:db8:99::1` via la passerelle A et B directement sur le lien. L’horloge TX s’arrête au cycle NET 20. Le client demande A au cycle 24. Une annonce non sollicitée reçue sur MII permet l’apprentissage dès le cycle 502. La demande de B est déposée au cycle 12 500 013 pendant que `nd_held` désigne encore A. Le producteur prend B un cycle après la confirmation du SFD de A.

Pour les deux profils compact et SFD, le banc rétablit TX au cycle 15 000 000 puis, dans un autre essai, au cycle 25 165 680. Dans ce dernier essai les deux compteurs évoluent séparément.

| Cycle NET | Voisin maintenu | Compteur A | Compteur B |
|---:|:---:|---:|---:|
| 8 388 608 | A | 8 | 0 |
| 16 777 216 | A | 8 | 7 |
| 25 165 824 | B | 7 | 8 |

Le banc compare les masques et les compteurs aux valeurs attendues à chaque front NET exécuté. Il accélère seulement les plages inactives pendant l’arrêt de TX, par multiples de huit cycles NET, en préservant les échéances de l’horloge, du cache et des gardes. Le [pilote](run.py) décode les trames MII, contrôle les cibles, les adresses, les FCS, les sommes ICMPv6 et UDPv6 et la confirmation de la sonde. Ce témoin complète le [cas où les amonts partagent un voisin](../exact/README.md). Aucun accès à la carte.

## Rejeu local

Depuis la racine avec Icarus Verilog 13, Python 3.10 ou plus récent et les deux profils du candidat générés dans `ND`.

```bash
set -euo pipefail
umask 077
unset PYTHONOPTIMIZE
D=docs/reports/r02-nd6-20270101/guard/other
WORK=$(mktemp -d out/nd-other.XXXXXXXX)
python3 -B "$D/run.py" "$ND" "$WORK" | diff -u "$D/results.csv" -
```
