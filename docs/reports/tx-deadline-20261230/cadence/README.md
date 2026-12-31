# Calcul du retard cumulé

Sur le [magasin scindé](../../../../rtl/src/tx_words32.rs), la cadence nominale correspond à quatre fronts SYS par transition TX observée. Le registre `lag` ajoute une unité par front SYS sans transition et retranche trois unités au front qui constate le changement. Le compteur se fige dès la huitième absence consécutive. L’arrêt long relève alors de la [quarantaine](../queue/README.md).

Le premier mot accepté enregistre la valeur précédant le dernier front TX observé, y compris si ce front arrive au même cycle SYS. Au SFD, le comparateur utilise la valeur qui précède le front suivant la même convention. Un intervalle à cinq échantillons suivi d’un intervalle à trois contribue donc pour zéro. Une portion d’intervalle commencée avant le premier mot peut encore compter si la transition arrive après ce mot.

Le [moniteur indépendant](cadence.svh) sépare les intervalles achevés de l’intervalle courant. Après la première transition, chaque nouvel intervalle de `n` cycles SYS contribue pour `min(n, 8) − 4`. La soustraction porte sur 18 bits et le test de signe évite de confondre une avance modeste avec un retard. L’interprétation du résultat signé suppose une différence vraie comprise entre −131 072 et +131 071 unités. La durée totale du compteur depuis le démarrage peut être arbitraire. La preuve ne borne pas la durée d’attente d’une trame.

Les [six assertions](results.txt) passent par induction à profondeur quatre. Les six témoins couvrent les deux côtés du seuil de neuf, une avance d’une unité, les deux sens de passage par zéro et la saturation. Le reset et les entrées `tick` et `lag_head` sont libres. La [preuve des horloges](../cross/README.md) et celle de [l’alignement dans la file](../queue/README.md) examinent ces entrées séparément.

Les six altérations du Verilog de travail sont détectées par les propriétés attendues. Elles modifient la prise en compte d’un front ou d’une absence, la capture simultanée, le signe, le seuil ou l’ordre de soustraction. Les contre-exemples restent dans le répertoire temporaire.

## Rejeu

Avec les [variables du lot](../README.md#rejeu), Python, Yosys et Z3.

```sh
python3 -B "$d/cadence/check.py" "$top" "$work/cadence" | diff -u "$d/cadence/results.txt" -
```
