# D02 et S02 · Saut d’heure non annoncé près du départ

**La nouvelle prise du SFD résiste à un arrêt de TX après le lancement. Un saut de l’heure système peut encore déplacer la valeur lue.** Huit des 24 sauts testés altèrent la confirmation d’une seconde. Dans les 24 cas, le serveur exclut l’ancien contexte et répond ensuite en mode classique avec LI 3 et strate 16.

## Cas mesurés

Le [banc](probe.py) utilise deux requêtes IPv6 signées. Sans saut, la seconde reprend le SFD de la première en mode entrelacé. Le banc conserve les deux requêtes à l’identique, y compris le T2 renvoyé au serveur. Il applique une commande de +1 ou −1 seconde sur l’entrée du compteur à 100 MHz pendant un cycle. Le compteur produit alors lui-même l’événement de saut. Le changement de génération, la perte de synchronisation, le traitement des confirmations et les réponses suivent le chemin du circuit.

Les [mesures](results.csv) comparent les deux signes et deux phases de TX. Les délais ci-dessous sont relatifs au SFD de la première réponse. Chaque cellule de temps représente deux instants distincts.

| Saut appliqué | Phase 8 ns | Phase 21 ns | Effet observé sur la première réponse |
|---|---:|---:|---|
| Après validation, avant lancement | −863 ou −3 ns | −876 ou −6 ns | T3 reste dans l’ancienne génération et diffère d’environ une seconde du départ. La confirmation suit l’heure aux broches. |
| Entre lancement et capture | +7 ou +17 ns | +4 ou +14 ns | T3 correspond au départ à 5,13 ns près. La confirmation inclut le saut. |
| Au front de capture ou au suivant | +27 ou +37 ns | +24 ou +34 ns | T3 et confirmation restent dans la génération du départ. |

Au front de capture lui-même, le magasin lit l’accumulateur avant sa mise à jour. Pour les deux sauts strictement intermédiaires de chaque phase, il lit déjà la nouvelle valeur. L’avance de la prise au lancement a supprimé l’attente d’un front MII supplémentaire. Il reste les fronts de synchronisation à 100 MHz.

## Contrôle de la réponse suivante

Le [serveur](../../../../rtl/src/ntp_server32.rs) enregistre encore la confirmation associée au T2 précédent. Le témoin vérifie séparément le retrait du magasin, l’identité et les 140 bits de la confirmation jusqu’au domaine réseau. À la seconde décision, `xl_barred` vaut un, `xl_barrier` contient le T2 de la première requête, `fresh` et `synced` valent zéro. Le T3 renvoyé est celui de la seconde réponse et son écart à l’accumulateur au départ reste inférieur à 5,13 ns en valeur absolue. La comparaison porte aussi sur le préambule, les octets validés, le FCS, le checksum UDP et le CMAC.

Il s’agit d’une commande synthétique appliquée après validation de la réponse. Le banc ne démontre pas la probabilité d’un tel saut en fonctionnement normal. Il ne couvre pas les annonces LI programmées, pour lesquelles une [garde de fin de mois](../../tx-guard-20261230/README.md) intervient en amont.

## Après resynchronisation

Le [second banc](relock.py) injecte un saut de ±1 s strictement entre SFD et capture. Il attend la fin de la trame, puis fournit au filtre seize mesures de l’ancienne génération et seize de la nouvelle, réparties entre les quatre associations. La source des mesures est le [banc de reprise LI](../../tx-guard-20261230/recovery/recovery.svh). Les anciens échantillons ne déclenchent aucune correction. Les nouveaux en produisent une et rétablissent la strate 2 avant la requête suivante. Le banc ne force ni la sélection, ni le statut rétabli, ni les mémoires du serveur.

Les [six essais](relock.csv) comprennent trois situations pour chacune des phases de 8 et 21 ns. La deuxième requête remet au serveur le T2 antérieur au saut. La troisième reprend le T2 de la deuxième. Les trois requêtes sont signées en IPv6. Les colonnes `hit2` et `hit3` indiquent les réponses entrelacées effectivement émises.

| Saut et attente | Deuxième réponse | Troisième réponse |
|---|---|---|
| +1 s | Classique. Le T2 est reconnu, son âge est positif, la barrière exclut sa confirmation. | Entrelacée avec la nouvelle confirmation. |
| −1 s avec deux secondes d’attente simulées | Même rejet après rattrapage du temps local. | Entrelacée avec la nouvelle confirmation. |
| −1 s avant rattrapage | Classique. L’heure de réception reste inférieure au dernier T2 sauvegardé. | Classique. Aucun contexte plus ancien ne remplace le dernier T2 sauvegardé. |

Pour représenter les deux secondes, le pilote avance une fois l’accumulateur durant un intervalle sans trafic, sans modifier la génération. Il fait cette avance avant les deux séries de mesures, uniquement dans les deux lignes où `compressed_seconds` vaut deux. La vérification contrôle chaque T3 sur les broches, les signatures et le checksum des réponses, la valeur de la confirmation candidate, puis le choix du serveur. Dans les quatre reprises entrelacées, T3 coïncide avec le prélèvement au deuxième SFD. Le vieux T2 correspond encore à une entrée dans les six essais, sans que la confirmation décalée soit reprise.

## Rejeu

Définir `top` avec le Verilog compact du [lot de lancement](../README.md) et lancer depuis la racine du dépôt.

```bash
set -euo pipefail
d=docs/reports/tx-launch-20261230/jump
work=$(mktemp -d)
python3 -B "$d/probe.py" "$top" "$work/step" | diff -u "$d/results.csv" -
python3 -B "$d/relock.py" "$top" "$work/relock" | diff -u "$d/relock.csv" -
```
