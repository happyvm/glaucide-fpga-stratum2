# S02 · Pauses trop brèves pour le détecteur d’arrêt TX

Le [lot suivant](../../tx-deadline-20261230/README.md) mesure le retard par trame et précise les limites de cette approche sur le circuit v8. Les résultats ci-dessous concernent le lot v7.

**Un compteur de retard supprime les 20 réponses décalées de plus de 100 ns dans les 22 simulations comparées. Il retire aussi quatre réponses à moins de 85 ns.** Un autre essai montre qu’il peut même retirer une réponse à moins de 35 ns. Ces variantes utilisent des copies temporaires du Verilog. Le [code du magasin TX](../../../../rtl/src/tx_words32.rs) garde la détection après huit absences consécutives.

## Seuil fixe

Le récepteur à 100 MHz observe les changements de phase de TX à 25 MHz. En cadence nominale, un échantillon de changement est suivi de trois absences. À phases fixes et avec des pauses multiples de 10 ns, une pause supplémentaire de 40 ns produit sept absences. Au huitième front SYS, le changement de phase est déjà visible. Le compteur se remet à zéro sans alarme.

Le [balayage](sweep.csv) compare quatre seuils sur deux phases, avec un témoin et cinq séquences sur les réponses 1 et 8. La colonne `gaps` dénombre les entrées en quarantaine hors démarrage. Plusieurs défauts pendant les 4 µs de reprise peuvent ne donner qu’une entrée. La colonne `recovery_ns` donne l’erreur absolue maximale de T3 sur les deux réponses finales.

| Absences requises | Allongement minimal détecté dans ces essais | Alerte de démarrage à 8 / 21 ns de phase | Pire écart conservé |
|---:|---:|---|---:|
| 8 | Au-delà de 40 ns | aucune / aucune | 185,100 ns |
| 7 | 40 ns | aucune / aucune | 185,100 ns |
| 6 | 30 ns | aucune / 535 ns | 185,100 ns |
| 5 | 20 ns | 525 ns / 525 ns | 185,100 ns |

Les [alarmes au démarrage](sweep.py) se produisent après le reset à 485 ns et avant la première validation ARP à 1 475 ns, même sur le témoin. Aucune réponse NTP n’est alors en file. Quinze allongements de 10 ns dans un seul préambule passent sous les quatre seuils.

## Fenêtre de huit intervalles

Le [prototype à fenêtre](window.py) conserve les sept derniers nombres d’absences, chacun saturé à sept. Il déclenche aussi une alarme au 29ᵉ échantillon sans changement en comptant ces sept intervalles et celui en cours. Les [18 essais](window.csv) retirent les 16 réponses du [banc initial](../repeated/README.md) qui dépassaient 100 ns et conservent les quatre réponses de `short20`.

La fenêtre reste trop courte si le retard se répartit sur une trame plus longue. Dans [les essais ARP](lag.csv), la réponse IPv6 4 est déjà validée à 101 895 ns. La première pause de la trame ARP 3 arrive à 102 088 ou 102 101 ns. Quinze pauses de 10 ns espacées de quatre quartets ou huit de 20 ns espacées de huit quartets décalent son SFD. Le circuit v7 et la fenêtre laissent passer les quatre réponses décalées de 165,077 à 185,100 ns.

## Retard cumulé

La [troisième variante](lag.py) ajoute une unité par échantillon sans changement. Au retour d’un changement, elle retire trois unités avec un plancher à zéro. Un changement sur 1 024 en retire quatre pour tolérer une faible dérive. La huitième unité manquante déclenche la quarantaine. Le premier changement après une alarme remet le retard à zéro.

Les [22 simulations de cette variante](lag.csv) couvrent les 18 essais initiaux et les quatre essais ARP. Sur 220 réponses NTP préparées, 172 sont émises avec un écart maximal de 55,181 ns. Le banc exige les indices exacts des 48 annulations, dont 24 déjà présentes avec les pauses longues. Les 44 sondes de reprise passent. L’essai de période TX de 39 996, 40 000 et 40 004 ps reproduit les observations du [trafic sans panne](../traffic/README.md) sur 96 trames, dont 48 NTP.

Le [contrôle de deux préambules distincts](carry.csv) montre le coût de ce choix. À la phase 8 ns, trois pauses de 10 ns sur la seule réponse 4 donnent −44,936 ns sans retrait. Ajouter les mêmes pauses sur la réponse 1 fait retirer la réponse 4, pourtant à −34,925 ns sur le témoin v7. À la phase 21 ns, la réponse 1 est retirée alors qu’elle aurait été à −34,692 ns. Les huit simulations de ce contrôle sont indépendantes du bilan des 22 précédentes.

Les valeurs de cette variante dépendent de la phase initiale et du résidu du compteur. Un échantillon de tolérance toutes les 1 024 transitions est un choix expérimental. Les trois périodes testées ne suffisent pas à exclure les fausses alarmes sous gigue ou dérive durable.

Les [six assertions du détecteur](lag_check.svh) vérifient par induction son équivalence à un décompte de marge et la durée de quarantaine. Le [rejeu des deux horloges](check.py) garde le détecteur connecté et vérifie par PDR huit assertions, dont l’exclusion entre alarme et observation du SFD. Les [six témoins](results.txt) sont atteints. Les hypothèses de la [preuve initiale](../../tx-expiry-20261230/store/README.md#retour-de-lannulation-et-résolution) restent en vigueur, en particulier trois fronts SYS entre les fronts TX. Ces preuves portent sur la logique du détecteur et la propagation de l’annulation.

**Décision à instruire pour S02.** Distinguer le retard postérieur au calcul de T3 de celui que le calendrier a déjà incorporé. Vérifier la première phase après reset, les changements de fréquence, les réponses encore en préparation et les retraits avant le SFD. Le maintien d’un retard global peut faire perdre une réponse précise à cause d’un événement antérieur.

## Rejeu

Les commandes utilisent les [variables du lot](../README.md#rejeu) et le répertoire de trafic créé par son rejeu. Les copies de simulation restent dans le répertoire temporaire.

```bash
python3 "$d/gaps/sweep.py" "$top" "$work/sweep-gap" | diff -u "$d/gaps/sweep.csv" -
python3 "$d/gaps/window.py" "$top" "$work/window" | diff -u "$d/gaps/window.csv" -
python3 "$d/gaps/lag.py" "$top" "$work/lag" | diff -u "$d/gaps/lag.csv" -
python3 "$d/gaps/carry.py" "$top" "$work/carry" | diff -u "$d/gaps/carry.csv" -
python3 "$d/gaps/check.py" "$top" "$work/lag-proof" | diff -u "$d/gaps/results.txt" -
python3 "$work/traffic/docs/reports/tx-latency-20261230/mix/drift.py" "$work/lag-proof/arty_top.v" "$work/lag-drift" --period 40004 40000 39996 | diff -u "$work/traffic/drift.csv" -
```
