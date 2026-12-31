# D02 — Calculs du servo pendant un saut

**Le servo corrigé conserve la dernière fréquence validée dans les 7 538 interruptions simulées.** La sortie `synced` reste basse depuis l’interruption jusqu’à la prochaine mesure admissible. Dans les 6 289 cas où la génération n’est pas épuisée, cette mesure rétablit le service sans intégrer le temps de l’ancienne génération. La répétition du même T4 dans la nouvelle génération reste sans effet.

## Défaut reproduit

En état FREQ avec un sondage toutes les 16 secondes, deux mesures de +2⁻¹³ s établissent une correction de fréquence de +703 687 unités. La mesure suivante indique −2⁻¹¹ s. La référence et le candidat sans interruption donnent les mêmes consignes. Un saut de +1 s présenté au dernier front du calcul révèle la différence.

| Condition à FIN2 | Fréquence apprise | Consigne `trim` | `synced` |
|---|---:|---:|---:|
| Sans saut, les deux versions | +703 687 puis −2 111 062 | −4 925 811 | 1 |
| +1 s, ancienne version | −2 111 062 | −4 925 811 | 1 |
| +1 s, version corrigée | +703 687 | +703 687 | 0 |

Une unité de consigne représente 2⁻⁶⁴ s par top de l’accumulateur à 100 MHz. Dans la version initiale, au front de FIN2 l’intégrateur a déjà été mis à jour en FIN. Annuler uniquement l’écriture de `tr` en FIN2 aurait donc conservé une partie de la correction périmée.

## Rejeu et témoins

Le [banc Icarus](bench.sv) pilote exclusivement les entrées du [servo](../../../../rtl/src/servo.rs) extrait du profil scindé à 1 024 clés synthétiques. Chaque essai repart du reset. Les intervalles entre sélections sont accélérés. L’instant de référence P est le front de retrait de la sélection. Les délais suivent les cycles à 25 MHz. Les unités du temps NTP et des décalages sont de 2⁻³² s. Pendant le calcul, le banc avance l’instant de 172 unités par cycle, sauf aux discontinuités injectées.

Le [pilote Python](replay.py) calcule les valeurs attendues en arithmétique entière pour les 22 configurations. La phase d’entrée est NSET, FREQ ou SYNC, un retour depuis SPIK ou PANIC, ou une correction persistante en SPIK. Le sondage couvre les exposants 4 à 10 en FREQ et les exposants 4, 6 et 10 pour chaque autre cas. Le candidat conserve la durée de traitement des 22 témoins ordinaires. Les résultats des interruptions sont séparés dans les tableaux [avant](before.csv) et [après](after.csv).

| Stimulus distinct | Cas | Fréquence modifiée | Registre `tr` différent | `trim` différent | `synced` haut |
|---|---:|---:|---:|---:|---:|
| Sauts directs, ancienne version | 4 996 | 3 636 | 4 996 | 4 656 | 3 237 |
| Sauts directs, candidat | 4 996 | 0 | 0 | 0 | 0 |
| Préavis de saut, candidat | 2 542 | 0 | 0 | 0 | 0 |

Les compteurs comparent chaque consigne à la fréquence apprise avant le calcul interrompu. Ils décrivent les sorties stabilisées avant la reprise. Sur le candidat, les observations intermédiaires sont aussi vérifiées après chaque front à partir de l’interruption.

- Les 4 996 discontinuités directes couvrent tous les fronts de P+1 à P+50+poll inclus, soit de LOAD à FIN2. Le banc injecte une avance ou un recul d’une seconde, quatre générations franchies d’un coup ou l’épuisement de `0x7fff` à `0x8000`. Dans les 1 249 cas d’épuisement, une sélection portant la génération épuisée reste inopérante.
- Les 2 542 notifications de seconde intercalaire portent la génération en vigueur. Le transfert survient un front après la commande simulée. La nouvelle photographie de l’horloge revient neuf fronts après la notification, avec une variation de ±1 s. Le balayage se prolonge jusqu’au premier front après FIN2. Dans ces 44 cas limites, la commande coïncide avec FIN2. Le banc vérifie la valeur de `trim` **avant** le front de consommation de la notification et à chaque front suivant.
- Pour chaque reprise hors épuisement, le même T4 numérique est admissible une fois dans la nouvelle génération. Le banc vérifie l’heure de correction, la fréquence, la composante de phase et la synchronisation. Une sélection tardive de l’ancienne génération ou un doublon de la nouvelle avec un décalage de 1 001 s ne peut provoquer ni PANIC ni pas d’horloge.

Quatre essais supplémentaires de démarrage vérifient le pas unique positif ou négatif et le retour après une ou quatre générations. Vingt témoins en IDLE déplacent une sélection périmée sur chacun des dix fronts du délai de retour, avant et après apprentissage de la fréquence. Quatre essais font coïncider la mesure fraîche et la nouvelle génération, avec ou sans avis portant la génération précédente. Le compteur FREQ repart de 1 au lieu de passer directement de 3 à 4. Le dernier témoin interdit une correction persistante sur un recul d’horloge et à 899 s, puis la déclenche à 900 s.

Les [neuf mutations](mutations.txt) visent la restauration de fréquence, la validation en FIN2, le masque de synchronisation, la fin de l’attente, le transfert du calcul nominal, la priorité de l’annonce, l’intégration, le compteur FREQ et le seuil STEPOUT. Le [pilote](mutate.py) vérifie d’abord le témoin sur le module original. Seul l’échec attendu sur la copie modifiée valide chaque test.

## Reproduction

Utiliser Python 3.10 ou plus récent et Icarus Verilog avec le mode SystemVerilog 2012. Le répertoire `d` contient ce rapport. La variable `top` désigne le fichier `arty_top.v` généré du candidat. Le paramètre facultatif `--raw` produit les observations détaillées. La version antérieure se rejoue avec le fichier du [lot précédent](../../neighbor-20261230/README.md), empreinte SHA-256 `6d75d65a5f82af6f67620aa3ab9058102b74bcc6bd9eab8f3fae0e0fb66ff373`.

```bash
set -euo pipefail
python3 -B "$d/replay.py" "$top" | diff -u "$d/after.csv" -
python3 -B "$d/mutate.py" "$top" | diff -u "$d/mutations.txt" -
python3 -B "$d/replay.py" "$old_top" --baseline | diff -u "$d/before.csv" -
```

Ce banc porte sur les entrées du servo. Il exerce des combinaisons simultanées aux ports pour tester leur priorité. L’instant réel du saut dans l’accumulateur, le délai de traversée, les sélections effectivement générées par les amonts, la publication réseau et les effets physiques demandent des contrôles complémentaires.
