# D1 · Délais variables avant la confirmation du saut

**Référence antérieure à la correction D1.** Le [banc actuel](../../qualification/README.md) vérifie la confirmation et la revalidation. Le script historique retire la modification dans une copie temporaire et contrôle les empreintes des quatre sources avant le rejeu.

**Le servo reste en correction progressive** dans les quatre simulations où la fréquence modifie l’écart à la référence. Aucun premier témoin de saut ne s’arme en 56 tours. Après l’apparition d’un écart commun de ±1 s, la strate passe de 2 à 16 à 0,607 s. La première commande de fréquence atteint ±500 ppm à **1 152,255 s**. Les résultats sont identiques avec ou sans saut d’acquisition préalable de +10 s.

| Erreur imposée | Premier retour en strate 2, temps local depuis le début de l’écart | Saut en service |
|---|---:|---|
| +1 s | 3 456,005 s | Aucun |
| −1 s | 3 392,005 s | Aucun |

Les [huit scénarios](results.csv) reprennent le [client à quatre amonts](../README.md) et le RTL final. Ici, les délais de trajet varient **dès le premier tour décalé**. Pendant vingt tours, chaque pair atteint son minimum de 5 ms toutes les huit périodes, deux périodes après le précédent. Les trajets durent de 5 à 8,5 ms puis reprennent des valeurs fixes de 5, 6, 7 et 8 ms. Le filtre retient les échantillons de moindre délai. Même lorsque les quatre amonts répondent, ces minima déphasés compliquent la réunion de trois dates récentes et concordantes. Le banc observe directement l’armement et la confirmation du servo.

Les quatre témoins `apply_trim=false` gardent artificiellement l’écart à ±1 s en ignorant la commande de fréquence. Dans ce cas, après le retour des délais fixes, le premier témoin s’arme à 1 792,256 s. Le servo commande le saut à 1 920,256 s, 128 s plus tard. Ce témoin s’arrête à la commande. Il montre la sensibilité du résultat au maintien artificiel d’une erreur constante.

## Portée du modèle

Le [modèle de fréquence](early.rs) compte les intervalles en temps local nominal. Pour une commande constante `u` sur une durée locale `dt`, il cumule l’avance sur la référence selon `dt × u / (INCR + u)`, avec l’incrément nominal de l’horloge SYS et les commandes effectivement produites par le servo. Pour chaque échange, l’écart est évalué au milieu du trajet simulé. Le banc couvre aussi l’échéance de chaque correction de fréquence. Il ne simule ni chaque front de l’oscillateur ni la traversée des horloges. Les temps de retour sont des résultats du modèle. La mesure de précision physique reste distincte.

Les dates du CSV sont en nanosecondes locales depuis l’échéance du premier tour décalé. Les champs vides indiquent une transition absente pendant l’observation. `sent` dénombre les sondes par amont. Pour rejouer ces essais avec la cadence standard, utiliser le [script principal](../run.sh) depuis la racine.

```bash
bash docs/reports/r02-20270101/discipline/integration/cadence/run.sh final
```
