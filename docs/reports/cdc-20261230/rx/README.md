# T02 et P02 · FIFO RX de 2 048 mots

30 décembre 2026 · [Pointeurs et données](../../../../rtl/src/rx_word_fifo.rs) · [Qualification CDC](../README.md)

Le [pilote](prove.py) extrait le module `arty_top_core_rx_path_data` du profil français scindé avec 1 024 clés synthétiques. Les horloges RX et système peuvent s’arrêter indépendamment ou avoir des fronts simultanés. Les deux preuves partent des pointeurs initialisés à zéro et supposent les resets inactifs pendant le service. Le [contrôleur de reset](../formal/README.md) et les [scénarios de reprise](../README.md) font l’objet de vérifications distinctes.

## Pointeurs et accès

[23 assertions](monitor.svh) passent par [induction temporelle Yosys SAT](induct.ys) après transformation multihorloge. Les états de référence suivent les deux pointeurs binaires dans deux étages fictifs. Chaque valeur Gray réellement synchronisée doit correspondre à la valeur de référence du même étage. Les distances sont calculées modulo 4 096 et restent dans l’ordre suivant.

```text
0 ≤ disponible vu en lecture ≤ disponible à l’étage précédent
  ≤ mots en RAM restant à prélever
  ≤ occupation à l’étage précédent ≤ occupation vue en écriture ≤ 2 048
```

Le registre de sortie peut détenir un mot de plus. Aucun accès en lecture à vide, aucune écriture à pleine capacité et aucune lecture et écriture simultanées d’une même adresse ne sont possibles dans ce modèle. À chaque source, le code Gray change d’un seul bit lors d’une progression. Un registre de destination peut sauter des valeurs. Le contrôle porte aussi sur les périodes sans front local.

L’adresse observée est symbolique sur onze bits. Avant la première écriture à cette adresse, aucun des deux pointeurs binaires n’a pu faire le tour et le pointeur de lecture ne dépasse pas celui d’écriture. Le prélèvement à cette adresse implique une écriture préalable. Cette formulation évite un test d’appartenance à un intervalle circulaire qui avait dépassé 120 s pendant l’induction. Les [deux témoins](rx.sby) atteignent au pas global 6 un décalage entre les étages des deux sens, puis un registre de sortie bloqué alors que des mots restent en RAM.

## Intégrité du mot

[Cinq autres assertions](word.svh) passent par [induction Z3](word.sby) à profondeur quatre. Le banc retire la seule initialisation de la mémoire, afin de laisser son contenu initial arbitraire comme après un reset chaud. Il reprend comme hypothèse l’absence d’accès simultanés à la même adresse démontrée par le banc des pointeurs. Une copie de référence conserve les 38 bits de la dernière écriture acceptée pour une adresse arbitraire. Lors de son prélèvement, la valeur attendue reste enregistrée indépendamment du prochain contenu de cette case. Les assertions portent sur la mémoire, l’occupation et la disponibilité du registre de sortie et les 38 bits du mot transféré.

Deux témoins atteints au pas 6 montrent un mot non nul bloqué, puis une livraison avec prélèvement simultané d’un autre mot. Les témoins sont indépendants. Les preuves portent sur le modèle numérique de cette FIFO. Elles ne couvrent pas les autres files, les contraintes analogiques, l’ordre de traitement hors de la FIFO ou la progression sous blocage permanent.

## Rejeu et contrôles négatifs

```sh
python3 docs/reports/cdc-20261230/rx/prove.py out/reset-arm-20261230/rtl/arty_top.v --mutations
```

Les trois mutations portent uniquement sur des copies temporaires. Prendre le premier étage Gray en lecture, publier le pointeur binaire en écriture et inverser le bit bas de l’adresse de lecture doivent produire chacun un verdict `FAIL` explicite. Le pilote refuse un résultat inconnu ou une erreur du banc. Le rejeu requiert Yosys avec `clk2fflogic` et `chformal -lower`, SymbiYosys et Z3.
