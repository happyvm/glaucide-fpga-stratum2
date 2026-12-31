# Date limite d'une annonce de saut

Le [banc](late.sv) associe les blocs de statut et de commande générés à 25 MHz. Les essais utilisent le 1ᵉʳ juillet 2015 à 00:00 UTC comme frontière calendaire. On note `t` le premier front qui voit la seconde cible. Ce front correspond à 23:59:59 pour une suppression LI 2 et à minuit pour une insertion LI 1.

Une sélection reçue à `t−2` rend son vote immédiat visible à `t−1`, à temps pour que le contrôleur l'arme. Une première annonce reçue à `t−1` arrive trop tard. Un retrait reçu à `t−1` peut encore annuler la commande. Un retrait présenté à `t` n'est enregistré qu'après la décision. La publication sur le statut reste distincte de cette commande immédiate.

| Sur 47 cas | [Référence](before.csv) | [Candidat](after.csv) |
|---|---:|---:|
| Commandes ponctuelles attendues | 17 | 17 |
| Insertions à la cible malgré un retrait reçu à `t−1` | 2 | 0 |
| Commandes tardives LI 1 | 1 | 0 |
| Commandes tardives LI 2 | 13 | 0 |
| Cycles avec une annonce arrivée à échéance | 13 | 0 |

La référence pouvait émettre LI 2 à la fraction `0xfffff158`, environ 0,87 µs avant minuit. Les essais couvrent aussi le démarrage à mi-seconde, le retour d'un vote après retrait, le changement de signe, le premier échantillon de fraction non nulle, la répétition de la seconde et l'armement du mois suivant sans reset. Le cas `start_mid` compte les fronts depuis la sortie de reset. Pour les autres, un cycle de commande 0 désigne le front cible et −1 indique l'absence de commande.

Les instants UTC sont injectés et la commande est observée sans retour sur l'accumulateur. Les scénarios `servo` et `alarm` imposent directement une priorité au port de commande. Ils vérifient le comportement local en cas de collision sans établir qu'un servo en production peut déclencher une acquisition après verrouillage. Le banc ne mesure ni la justesse UTC après une annonce manquée ni le calendrier de reprise du service.

Pour le rejeu, définir `before` et `top` avec les chemins des Verilog compacts de référence et du candidat. Depuis ce répertoire, exécuter les deux commandes avec Icarus Verilog.

```bash
set -euo pipefail
bash run.sh "$before" +before | diff -u before.csv -
bash run.sh "$top" | diff -u after.csv -
```
