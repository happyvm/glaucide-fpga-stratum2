# D1 · Référence sans saut d’horloge en service

**1er janvier 2027.** Dans les [neuf scénarios](loop.csv), le servo ne commande aucun saut. Un amont absent ou décalé parmi quatre laisse le statut en strate 2. Quand tous les amonts qui répondent se décalent d’une seconde, le statut passe en strate 16 bien avant la première commande de correction de fréquence.

Le [banc Rust](loop.rs) de référence reprend dans une copie les trois fichiers de discipline de `83143b8`, identiques au lot ND6. Il exerce `ClientSync<BoardFrance, true>` sans réseau. Il injecte une mesure ou un échec de sondage toutes les 16 s, en rotation sur quatre amonts, soit 64 s par amont. Les réponses indiquent la strate 1 et un délai fixe de 5 à 8 ms selon l’amont. Huit tours précèdent le changement, avec un statut initial vérifié en strate 2.

## Perte et retour des amonts

La perte de l’amont 0 pendant 512 s laisse les trois autres disponibles. Le statut reste synchronisé. Lors d’un silence total de 640 s, les résultats sont identiques avec ou sans cette perte préalable.

- Le statut passe en strate 16 **304,100 015 640 s** après le premier échec de la période de silence total.
- Il retrouve la strate 2 **192,000 023 800 s** après la première réponse au retour. Le banc a alors injecté respectivement 4, 3, 3 et 3 mesures fraîches. Ce décompte décrit le scénario observé.

La commande de fréquence reste nulle dans ces trois essais.

## Décalage persistant de +1 s ou −1 s

Les délais partent de la première mesure décalée. Les deux signes donnent les mêmes délais. Dans le cas à trois répondants, le quatrième amont est absent dès le début du banc.

| Amonts décalés parmi les répondants | Passage en strate 16 | Première correction de fréquence | Strate finale |
|---|---:|---:|---:|
| 1 sur 4 | Aucun | Aucune | 2 |
| 4 sur 4 | 16,100 030 200 s | 912,000 036 920 s | 16 |
| 3 sur 3 | 32,000 041 040 s | 960,000 034 200 s | 16 |

Quand tous les répondants sont décalés, la correction a le signe attendu et atteint `MAXTRIM` en valeur absolue. **Le banc ne mesure pas la convergence.** L’heure locale avance à rythme fixe, sans appliquer les corrections. Le banc simule des fenêtres de cycles SYNC de 40 ns autour des événements et, si nécessaire, autour de l’expiration de la grâce de 100 ms. Les délais mesurés aux sorties de `ClientSync` dépendent du calendrier et des mesures injectées.

Depuis la racine, [le script de rejeu](run.sh) exécute le test hors ligne dans une copie sous `out/` et compare le CSV obtenu au [relevé de référence](loop.csv).

```bash
bash docs/reports/r02-20270101/discipline/fast/run.sh
```
