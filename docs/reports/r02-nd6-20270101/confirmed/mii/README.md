# R02 · Reprise des sondes NTP après confirmation des sollicitations IPv6

**16 simulations sur 16 passent.** Le [banc MII](nd6.sv) exécute huit scénarios sur chacun des deux profils du top Verilog complet, compact et diagnostic SFD. Les deux profils donnent les mêmes traces dans le [relevé](results.csv). Même quand TX reste arrêté pendant 4,2 s, le client accepte la réponse à sa première sollicitation et envoie ses quatre sondes sans déclarer d’échec.

## Scénarios

Une ou quatre associations partagent la passerelle `fe80::1`. Une sollicitation de voisin est notée NS et une annonce de voisin NA. Le nombre de notifications est celui reçu par chaque association.

| Amonts | Arrêt TX | Arrivée de la NA | NS émises | Notifications par amont | Sondes NTP |
|---:|---|---|---:|---:|---:|
| 4 | Aucun | S=1 après NS 1 | 1 | 0 | 4 |
| 1 | Aucun | S=1 après NS 4 | 4 | 1 | 1 |
| 4 | Aucun | S=1 après NS 4 | 4 | 1 | 4 |
| 1 | Aucun | S=0 après NS 4 | 4 | 1 | 1 |
| 4 | Aucun | S=1 en validation à la dernière échéance | 3 | 0 | 4 |
| 4 | 4,2 s avant NS 1 | S=1 après NS 1 | 1 | 0 | 4 |
| 4 | 1,5 s avant NS 3 | S=1 après NS 4 | 4 | 1 | 4 |
| 4 | 100 µs avant NS 1 | S=0 pendant l’arrêt | 1 | 0 | 4 |

La quatrième NS appartient toujours à une nouvelle commande. Le [contrôle](run.py) vérifie que les deux relances internes et l’échec éventuel interviennent chacun **67 108 864 cycles NET après la confirmation** de la NS précédente, soit 1,34217728 s à 50 MHz. Quand une NA est en validation à l’échéance, le compteur reste à sa valeur terminale pendant la vérification. La NA injectée 448 cycles avant l’échéance est acceptée trois cycles après celle-ci, sans échec ni nouvelle commande.

## Deux courses entre réception, départ et expiration

**Arrêt TX de 1,5 s avant NS 3.** Le producteur livre le dernier mot au cycle 134 217 951. Le banc arrête TX au cycle 134 217 952, puis le relance au cycle 209 217 952. Le SFD apparaît au cycle 209 217 995 et sa confirmation au cycle 209 217 999. L’échec intervient au cycle 276 326 863. Une seule notification locale porte le masque `0xf` au cycle suivant. Après le retrait des quatre demandes, le client ouvre une nouvelle résolution au cycle 375 781 263. Le voisin répond à la quatrième NS et le client envoie une sonde par amont.

**NA provisoire pendant l’arrêt.** TX s’arrête au cycle 52. Le voisin annonce sa présence à tous les nœuds avec S=0. L’apprentissage intervient au cycle 502. La NS déjà engagée part au cycle 5 095 après la reprise de TX. Sa confirmation au cycle 5 099 libère le producteur sans réarmer le temporisateur. Le compteur de tentatives et le temporisateur restent à zéro pendant toute la suite de cette trace.

## Mesure et limites

- Le banc date le SFD au front montant TX qui lance le quartet haut de `D5` et vérifie ce quartet au front descendant. Les dates correspondent aux intervalles du compteur NET de 20 ns. Le [banc précédent](../../mii/README.md) datait le front descendant, un intervalle NET plus tard dans cette configuration.
- Les colonnes `ns_end`, `ns_sfd` et `confirmed` distinguent respectivement le dernier transfert interne, le départ et le retour synchronisé. Une confirmation après apprentissage est incluse dans `confirmed`, même si elle ne lance aucun délai. Le banc exige une confirmation par NS et aucune pour les sondes UDP.
- Le [décodeur](../../mii/frames.py) recalcule FCS et sommes ICMPv6 et UDPv6. Il vérifie la destination de chaque NS, la MAC apprise et chaque destination des sondes NTP. Le banc contrôle les demandes en attente et leur retrait à chaque front simulé.
- Le banc accélère les attentes stables en avançant l’accumulateur SYS, le diviseur du client et le temporisateur uniquement lorsqu’il est armé. Les sauts sont pairs pour conserver la phase TX. Ils s’arrêtent avant la reprise, les échéances et les ticks du client. Aucun transfert MII n’est sauté. La colonne `skipped_cycles` totalise les cycles avancés.
- Ce rejeu couvre une passerelle commune et une phase TX, sans trafic extérieur, ni saut d’heure NTP, ni remise à zéro en cours de résolution. Toutes les adresses de test sont imposées dans le banc local. Aucune carte ni interface réseau n’intervient.

## Rejeu

Depuis la racine du dépôt, avec Icarus Verilog, Python 3.10 ou ultérieur et `PROFILS` pointant sur le dossier des deux tops générés, les commandes suivantes contrôlent aussi les empreintes des fichiers Verilog.

```bash
set -eu
umask 077
D=docs/reports/r02-nd6-20270101/confirmed/mii
TMPDIR=$(mktemp -d "$PWD/out/nd6-mii.XXXXXXXX")
export TMPDIR
trap 'rm -rf "$TMPDIR"' EXIT
python3 -B "$D/run.py" --workers 4 "$PROFILS"/{rtl,synth/rtl}/arty_top.v > "$TMPDIR/results.csv"
cmp "$TMPDIR/results.csv" "$D/results.csv"
```
