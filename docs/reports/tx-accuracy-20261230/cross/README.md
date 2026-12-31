# S02 · Décision au SFD et retour vers le MAC

Le [rejeu](run.sh) extrait le magasin v9 des trois profils scindés. Il réutilise les preuves du lot précédent en ouvrant le signal `missed` après sélection entre l’écart de T3 et la cadence. Le calcul et le choix de la référence sont traités [séparément](../queue/README.md).

- La [disponibilité de la tête](read.txt) est vérifiée par neuf assertions. Elle suppose les resets inactifs depuis l’initialisation et la présence d’une entrée validée lors d’un départ TX. Le [détail des hypothèses](../../tx-deadline-20261230/read/README.md) reste celui du banc v8.
- Le calcul de [cadence](../../tx-deadline-20261230/cadence/README.md) reproduit les six assertions, six témoins et six altérations du lot précédent.
- Les [48 assertions multihorloges](results.txt) vérifient phase, capture et retour d’annulation. Le témoin sans mise en quarantaine atteint la décision au pas 25 et l’annulation au MAC au pas 44, trois fronts TX après le lancement interne. Le créneau est consommé sans succès ni publication de la marque.
- Les deux contrôles de fin de trame passent avec 99 et 103 assertions. Les huit traces de fin de trame et les six injections d’expiration reproduisent les [références historiques](../../tx-expiry-20261230/store/README.md).

Le [contrat des horloges](../../tx-deadline-20261230/cross/README.md) exige au moins trois fronts SYS entre les fronts TX pour le retour d’annulation. Le modèle numérique ne vérifie ni la métastabilité ni la fermeture du timing après routage. La coupure peut laisser apparaître 18 quartets aux broches.

## Rejeu

Avec les [variables du lot](../README.md#rejeu), SBY, Yosys, ABC, Z3 et Icarus.

```bash
bash "$d/cross/run.sh" "$top" "$full" "$plain" "$work/cross"
diff -u "$d/cross/read.txt" "$work/cross/read.txt"
diff -u "$d/cross/results.txt" "$work/cross/return/results.txt"
```
