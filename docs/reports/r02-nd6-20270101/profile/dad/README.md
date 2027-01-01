# R02 · Démarrage IPv6 et détection d’adresses dupliquées (DAD)

**Le top répond aux sondes DAD des autres hôtes sur ses deux adresses.** Il n’émet aucune sollicitation IPv6 pendant les 261,957 µs observées après la sortie de reset. Les deux profils envoient uniquement une requête ARP pour leur passerelle IPv4 avant la première entrée RX, à 100,057 µs.

Le [banc MII](dad.sv) laisse les quatre amonts IPv4 et toutes les adresses du top inchangés. Il exécute tous les fronts SYS, NET et MII à 100, 50 et 25 MHz. Les [résultats](results.csv) sont identiques sur les profils compact et SFD. Les valeurs suivantes sont en nanosecondes depuis la sortie de reset. RX indique le premier quartet du préambule et TX le quartet haut du SFD.

| Adresse testée | DAD RX | Annonce TX | NTP RX | Réponse NTP TX |
|---|---:|---:|---:|---:|
| `fe80::4e:54ff:fe50:1` | 100 057 | 109 342 | 178 457 | 190 862 |
| `2001:db8:0:1::50:1` | 139 257 | 148 542 | 220 217 | 232 622 |

Deux hôtes simulés émettent chacun une NS depuis `::`, sans option d’adresse MAC, vers le groupe commun `ff02::1:ff50:1`. Chaque NA reprend la bonne cible et utilise cette adresse comme source. La destination est `ff02::1`, le Hop Limit vaut 255, les bits R et S sont nuls, O vaut 1 et l’option TLLA donne la MAC locale. Le banc vérifie aussi l’absence de résolution et d’apprentissage ICMPv6 locaux.

Deux autres hôtes envoient ensuite une requête NTPv4 en clair chacun. Les réponses reprennent la MAC, l’IPv6 et le port UDP du bon demandeur, avec le bon horodatage d’origine. Elles signalent l’état non synchronisé du démarrage (mode serveur, LI = 3, stratum 16). Le [pilote](run.py) vérifie les FCS et les sommes ICMPv6 et UDPv6.

Cette fenêtre montre que les adresses répondent dès le démarrage. Elle ne démontre ni une vérification d’unicité initiée par la carte, ni la gestion d’un conflit tardif, ni la précision de l’heure. Aucun essai physique. Dans le [producteur ICMPv6](../../../../../rtl/src/icmpv6_32.rs#L149), le départ d’une NS dépend d’une commande de résolution ou de sa relance. La [réponse aux sondes DAD](../../../../../rtl/src/icmpv6_32.rs#L195) suit une branche distincte.

## Rejeu local

Depuis la racine avec Icarus Verilog 13, Python 3.10 ou plus récent et les deux profils générés du candidat dans `ND`.

```bash
set -euo pipefail
umask 077
unset PYTHONOPTIMIZE
D=docs/reports/r02-nd6-20270101/profile/dad
WORK=$(mktemp -d out/nd-dad.XXXXXXXX)
python3 -B "$D/run.py" "$ND" "$WORK" | diff -u "$D/results.csv" -
```
