# R02 · Deux commandes pour la même passerelle, recoupement Verilator

**Deux sollicitations indépendantes visant `fe80::1` partent à 19,520 µs d’intervalle dans le cas de reprise à 79 s.** La première a déjà donné lieu à un apprentissage provisoire avant son départ. Sa confirmation libère le producteur et laisse passer la commande suivante au front NET suivant. La garde de 2²⁶ fronts protège les relances d’une commande tant que celle-ci reste active.

Le [banc Verilator](exact.cpp) observe directement le quartet haut de `D5` sur les sorties MII du top complet. Il accélère les plages inactives. Le [témoin sans accélération](../../confirmed/exact/README.md) couvre les relances d’une seule commande. Aucun essai physique ici.

## Frontière sur les phases choisies

Les instants ci-dessous sont en nanosecondes depuis le premier front SYS et NET après la sortie de reset. La reprise correspond au premier front montant TX rétabli. Les [16 relectures](results.csv) croisent quatre dates de reprise, deux profils de top et deux marges de simulation. Les écarts sont identiques entre profils et entre marges.

| Reprise TX | SFD de la 3ᵉ NS | SFD de la 4ᵉ NS | Écart | Minimum de 1 s |
|---:|---:|---:|---:|:---|
| 77 000 001 045 | 77 000 001 885 | 78 000 001 925 | 1 000 000 040 | Respecté |
| 77 000 001 085 | 77 000 001 925 | 78 000 001 925 | 1 000 000 000 | Respecté |
| 77 000 001 125 | 77 000 001 965 | 78 000 001 925 | 999 999 960 | Trop court |
| 79 000 000 005 | 79 000 000 845 | 79 000 020 365 | 19 520 | Trop court |

Les huit lignes `BELOW` du CSV reproduisent les deux cas trop courts. La frontière à ±40 ns concerne cette phase de TX et ce scénario de sondage. Ces essais ne mesurent pas la fréquence de l’écart en exploitation.

## Déroulement

1. Les quatre amonts IPv6 de documentation partagent une passerelle. Les deux premières annonces, envoyées par le banc via RX après les deux premières sollicitations, ont le bit S à zéro. Le client apprend la MAC provisoirement. Le paramètre Poll du top vaut 6.
2. À 6,15 s, le premier amont a déjà obtenu la confirmation de son quatrième sondage. TX s’arrête jusqu’à 14 s. Les trois autres sondes attendent en file puis reçoivent leurs confirmations après la reprise. Le prochain sondage du premier amont précède ainsi celui des trois autres.
3. TX s’arrête de nouveau à 70 s. L’amont d’indice 0 demande une résolution au cycle NET 3 503 125 017. Le producteur transmet la 3ᵉ NS au cycle 3 503 125 044. Une NA S=0 arrive par RX pendant l’arrêt. L’apprentissage au cycle 3 503 125 492 précède le SFD. La première utilisation de la MAC porte son âge à 122 et, à 76 s, son âge atteint 128. L’entrée expire.
4. L’amont d’indice 1 demande la même passerelle au cycle 3 900 000 012. Dans les trois reprises proches de 77 s, la 3ᵉ NS a déjà quitté le MAC. La nouvelle commande est prise au front suivant la demande. Dans la reprise proche de 79 s, la demande reste en file jusqu’à la confirmation de la 3ᵉ NS au cycle 3 950 000 046. Celle-ci ne réarme pas le temporisateur. La nouvelle commande est prise au cycle 3 950 000 047.
5. Dans ce dernier cas, une sonde NTP sépare les deux NS sur MII. L’espacement correspond exactement à la transmission d’une NS de 98 octets et d’une sonde de 122 octets, plus deux intervalles de 12 octets, soit 244 × 80 ns à 100 Mbit/s.

## Contrôles et limites

- Le [lanceur](build.sh) remplace dans une copie privée uniquement les quatre adresses des amonts et leurs quatre bits de famille. Le [module de mesure](top.sv) ne force ni les paquets, ni les files, ni les acquittements. Le pilote injecte trois NA S=0 complètes sur les lignes RX. SYS, NET et SYNC tournent à 100, 50 et 25 MHz. Les fronts montants de RX et de TX arrivent 5 ns après les fronts montants NET de rang pair. Seule TX est suspendue.
- Les sauts sont des multiples de huit périodes NET. Le pilote reste à distance des ticks NTP, des débordements des diviseurs du cache et du client, des impulsions de service TX et des changements d’horloge. Les marges de 96 puis 192 périodes NET donnent deux simulations distinctes. Les transferts et les confirmations sont simulés front par front. Lorsque TX est arrêté, les sauts exigent une profondeur du magasin cohérente avec les trames engagées.
- Les seules avances réalisées par le banc concernent `clock.acc`, `nbr.age_div`, `client.res_div` et, lorsque TX tourne, `lat.progress`. Le pilote compare ces quatre états aux nombres de fronts théoriques à chaque front NET simulé. Il n’avance jamais le temporisateur des sollicitations et ne saute aucune période durant laquelle il est armé.
- Le [contrôle](check.py) vérifie les quatre commandes, leurs engagements, départs et confirmations, la disparition de l’entrée de cache, les 17 sondes NTP et leurs 17 confirmations. Le [décodeur](../../mii/frames.py) recalcule les sommes ICMPv6 et UDPv6 et les FCS des 21 trames. Les sollicitations et le calendrier des événements sont identiques entre marges. Le générateur pseudo-aléatoire suit les seuls fronts simulés. Les champs variables des sondes NTP entre marges se limitent au port UDP source, à la fraction du champ Transmit et aux contrôles UDP et FCS associés. Les contrôles sont vérifiés sur les trames complètes avant de comparer les champs invariants.

## Rejeu

Depuis la racine avec Verilator 5.048, G++, Bash, Python 3.10 ou plus récent et les deux profils générés du candidat dans `ND`. Le retour zéro valide la reproduction des mesures, y compris les témoins sous la seconde.

```bash
set -euo pipefail
umask 077
unset PYTHONOPTIMIZE
D=docs/reports/r02-nd6-20270101/independent/exact
WORK=$(mktemp -d out/nd-independent.XXXXXXXX)
python3 -B "$D/run.py" --workers 4 "$ND" "$WORK" | diff -u "$D/results.csv" -
```
