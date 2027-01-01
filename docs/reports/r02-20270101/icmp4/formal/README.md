# R02 · Débit et attente des erreurs ICMPv4

Le [moniteur local](monitor.svh) établit **au moins 5 000 000 cycles NET entre deux admissions d’erreur** dans `arty_top_core_unreachable4`, soit **100 ms à 50 MHz**, entre deux remises à zéro. Une admission correspond au front `verified` qui engage l’erreur en attente de transmission. La propriété est commune aux trois types de réponse et à toutes les sources. Elle ne donne aucune borne entre deux SFD sur le fil.

Les [trois générations](../inputs.sha256) contiennent le même module octet pour octet. Chaque exécution du [pilote](check.py) vérifie séparément les profils compact (`rtl`), clair (`plain`) et SFD (`synth/rtl`). Les [résultats](results.txt) donnent **32 assertions établies par induction et six témoins atteints par profil**. Les deux contre-épreuves utilisent chacune une copie privée du module commun.

## Portée

- Au front d’admission `k`, le compteur charge 4 999 999. Il décroît ensuite d’une unité par cycle jusqu’à zéro, même en cas d’attente TX. Le moniteur le compare à un compteur indépendant qui croît jusqu’à 5 000 000. Aucune nouvelle collecte ne peut commencer avant `k + 5 000 000`. À ce front, si la sortie de l’erreur précédente est terminée, un nouvel en-tête sans options présenté par le classificateur peut être pris. Le [banc MII](../mii.md) complète cette vérification aux deux côtés de la frontière.
- Tant que les métadonnées attendent l’accord, le module conserve l’erreur. Quand le récepteur bloque pendant la transmission, l’index et le mot de données restent stables. Le mot d’indice 6 reprend directement l’adresse IPv4 locale. Sa stabilité est donc vérifiée à adresse égale. La mémoire de citation n’est plus réécrite pendant cette attente et le mot relu correspond à l’index courant. L’interface TxHDL signale les transferts effectifs, sans imposer que les broches des métadonnées soient constantes hors transfert.
- Le modèle conserve les registres, leur initialisation et la mémoire du Verilog généré. Les entrées sont libres, y compris les blocages et le reset NET. Le pilote désactive les contrôles intégrés du générateur et vérifie l’absence de directives `assume`. La preuve ne suppose aucune progression de la sortie. Elle ne valide ni le classificateur amont ni le délai jusqu’à l’émission effective.
- Les témoins atteignent les trois admissions, la reprise des métadonnées, la fin de transmission et la reprise sur un mot de la mémoire de citation. Les entrées libres peuvent représenter des combinaisons absentes du top complet. Les contre-épreuves raccourcissent la recharge d’un cycle puis, séparément, ignorent la disponibilité de la sortie. Le pilote exige un contre-exemple sur l’assertion visée, aux étapes 4 et 5 dans ce rejeu.

## Rejeu hors ligne

Depuis la racine du dépôt avec Python 3, SBY 0.72, Yosys 0.66 et Z3 4.13.3, définir `TOPS` comme le répertoire privé des trois générations. L’induction utilise une profondeur de 3, la recherche de témoins 16 et les contre-épreuves 8. Les modèles et les traces restent sous `out/`.

```bash
set -euo pipefail
umask 077
D="$PWD/docs/reports/r02-20270101/icmp4/formal"
(cd "$TOPS" && sha256sum -c "$D/../inputs.sha256")
mkdir -p out
W=$(mktemp -d "$PWD/out/ic4-formal.XXXXXXXX")
python3 "$D/check.py" "$TOPS" "$W" | diff -u "$D/results.txt" -
```
