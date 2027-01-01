# S01 · Inactivité du MAC pendant l’attente NTP

**1er janvier 2027 · Les 90 attentes sous charge se déroulent avec le MAC continuellement occupé.** Les 26 attentes avec un MAC inactif correspondent chacune à une sonde NTP amont IPv4 en préparation. Elles durent au plus **0,96 µs**. Le maximum sous charge atteint **150,74 µs**. Ces délais mesurent l’intervalle entre l’éligibilité au routeur et la prise de la réponse, avant son émission.

## Observations sur le top

Le [rejeu](streams.py) assemble 60 [scénarios de longueurs variables](../s01-mixed-20270101/README.md) et 45 [scénarios de concurrence avec le client](../s01-top-20270101/campaign.py). Les deux profils locaux `floor39` donnent les mêmes événements. Les [comptages](cases.csv) sont par profil, avec clients en clair et quatre amonts IPv4. Les horloges restent actives après reset.

| Groupe | Scénarios | Prises | Attentes | Avec MAC inactif | Attente maximale |
|---|---:|---:|---:|---:|---:|
| Longueurs et phases TX | 40 | 160 | 0 | 0 | 0 |
| Remplissage du magasin | 20 | 120 | 90 | 0 | 150,74 µs |
| Échéance naturelle du client | 4 | 8 | 2 | 2 | 0,96 µs |
| Échéance avancée dans le banc | 41 | 82 | 24 | 24 | 0,92 µs |
| Total | 105 | 370 | 116 | 26 | 150,74 µs |

Le [moniteur](monitor.svh) observe les refus du magasin en SYS, la sortie du FCS et les entrées de l’arbitre Ethernet en NET. L’[analyse](measure.py) reconstruit l’occupation MAC du premier octet accepté à la première occasion de repartir, intervalle intertrame inclus. Elle compare les deux profils et reprend les contrôles de vidage des bancs précédents.

- **Sous charge**, sur 348 629 fronts NET d’attente cumulés, la file de sortie du FCS est pleine sur 327 974 fronts (94,1 %). Elle accepte 20 497 mots et le FCS absorbe 158 mots terminaux sans sortie immédiate. Les 19 840 fronts de réservation avant première ouverture sont inclus dans le total. La saturation aval explique l’essentiel du délai observé.
- **Pendant les 26 attentes courtes**, le seul engagement est une sonde amont. Le compteur de mots commis encore à lire reste nul et le MAC reste inactif durant les 337 fronts TX correspondants. En NET, 166 fronts attendent un en-tête admissible, 13 correspondent à la prise de l’en-tête par le préfixe, 470 émettent un mot et 25 préparent la fin. Aucun de ces intervalles n’attend un mot de charge utile à l’arbitre.
- **Exemple naturel** `natural1`. Accord de la sonde au front NET 1 562 517, demande éligible au front suivant, fin FCS au front 1 562 565, prise NTP au front 1 562 566. Le magasin valide la sonde 40 ns après la prise et le MAC commence 293 ns après la prise. La réservation attend la fin de production de la trame concurrente. Le MAC peut encore être vide à cette date.

Aucune des 370 demandes n’atteint une deuxième ouverture. Les traces ne testent donc pas directement une série de refus complets.

## Du blocage au travail disponible

Les [cinq inductions](prove.py) sur modules générés communs aux deux profils comptent 130 assertions, invariants repris compris. Les [résultats](results.txt) incluent neuf témoins et trois contrôles négatifs. Réduire le démarrage à deux fronts, exclure toute file pleine ou omettre la prise d’en-tête du préfixe fait échouer les assertions correspondantes.

La composition suivante suppose SYS/NET/TX à 100/50/25 MHz, horloges continues, synchronisation numérique nominale, trames complètes de 64 à 1 518 octets FCS inclus, sans reset, abandon, retrait, masquage ni erreur. Elle utilise les preuves antérieures de publication et de confirmation.

1. Quand `ef_tx_ready` vaut zéro, le [canal à deux places](chan.svh) avait un mot non accepté au front NET précédent. La FIFO de traversée était donc pleine. Au rapport 2:1, le [modèle de traversée](cross.svh) impose un manque de place dans `fast_words` dans les 24 demi-périodes SYS précédentes. Il couvre les fronts simultanés et les fronts NET entre deux fronts SYS. Le même lemme de canal implique un refus du magasin au front SYS précédent. On retient **200 ns** de recul, couvrant 20 + 120 + 10 ns et l’écart de phase.
2. D’après les [invariants de place](../s01-space-20270101/space.svh), la mémoire pleine laisse au moins 645 mots commis ou en cours de retour. Si les 64 places de suivi bloquent la fin, au moins 1 008 mots sont commis. Un seul mot au plus peut être en cours de retour, car les trois fronts SYS de retour prennent au plus 30 ns entre deux lectures espacées d’au moins 40 ns. Il reste donc **au moins 644 mots commis à lire**.
3. La [publication](../store-20261231/README.md) prend au plus 270 ns. On réserve ensuite 20 fronts TX pour la [confirmation précédente](../s01-service-20270101/README.md), 88 pour épuiser le travail aval initial, trois pour la première lecture et trois pour le démarrage du MAC. Le total de **4 830 ns** couvre ces délais même en les additionnant. Si le préfixe a déjà commencé, sa lecture continue. Le [moniteur MAC](busy.svh) démontre qu’à partir du troisième front après la première prise aucun trou n’apparaît tant que le magasin alimente le train, avec jusqu’à 20 fronts de retour après chaque mot terminal.
4. Même en commençant par une fin partielle, 644 mots contiennent au plus 41 fins et donc au moins 2 453 octets. Le moniteur prouve la conservation des octets, un maximum de 14 octets en attente après lecture et l’impossibilité de deux prises MAC consécutives. Pour sortir les 644 mots du magasin, il faut au moins 2 439 prises MAC, espacées d’au moins 80 ns. Elles s’étalent donc sur **195,040 µs au minimum**.

En conséquence, si le FCS est bloqué au temps `t`, chaque front TX entre `t + 6,4 µs` et `t + 164 µs` est occupé sous ces hypothèses. Les marges couvrent le démarrage et le recul vers le magasin. Sur **1 071 443 fronts NET bloqués** par profil, le dernier refus du magasin remonte à 20 ns au plus et tous les intervalles prédits sont occupés. Cette vérification englobe les blocages hors attente NTP.

## Fenêtres consécutives

On reprend le [bilan de travail](../s01-mixed-20270101/README.md#bilan-de-travail-sur-plusieurs-fenêtres) avec une même demande continuellement éligible, quatre amonts IPv4 et des trames respectant les plafonds du profil. Pour N fenêtres complètes manquées de 16 384 fronts NET, soit 8 192 fronts TX chacune, on note I le **total** des fronts TX inoccupés. Le bilan précédent impose `1 644 N ≤ 94 962 + I`.

Pour chaque front TX inoccupé d’indice k dans sa fenêtre, le [calcul](budget.py) désigne un front NET antérieur.

| Indice TX | Fenêtre NET | Indice NET | Retard du front TX |
|---|---|---:|---:|
| 0 à 4 095 | précédente | 8 193 + 2k | 163,82 à 163,86 µs |
| 4 096 à 8 191 | courante | 2k − 320 | 6,40 à 6,44 µs |

Le front TX tombe dans l’intervalle semi-ouvert de 40 ns commençant au front NET 2k. La parité sépare les deux lignes, avec 8 192 positions distinctes vérifiées. On facture séparément les 4 096 premiers fronts de la première fenêtre. À toute autre position désignée, la sortie FCS est disponible, sinon le front TX serait occupé.

Chaque position disponible se facture à l’une des catégories suivantes.

- **Mot émis**. Au plus 27 × 380 mots antérieurs et 16 + 24 + 380 + 380 = 800 nouveaux mots par fenêtre.
- **Préparation locale**. Le [FCS](fcs.svh) sans sortie prend un terminal sans bourrage ou manque d’entrée. Dans le second cas, la [preuve Ethernet](gaps.svh) remonte de deux fronts à une prise d’en-tête par le préfixe ou de trois fronts à une absence à l’arbitre. Elle distingue aussi la purge après dépassement de longueur, exclue ici. Une prise d’en-tête et une transition terminale coûtent au plus deux fronts par trame, soit `2 × (27 + 4 N)`.
- **Manque à l’arbitre**. On note H le nombre total de fronts NET d’indices **7 869 à 16 380** dans les N fenêtres où l’arbitre a de la place mais aucun en-tête admissible en phase d’en-tête, ou aucun mot de la source sélectionnée en phase de données. Le recul fixe de trois fronts conserve les positions distinctes. Compter toute la plage majore les positions réellement utilisées.

```text
I ≤ 4 096 + 27 × 380 + 800 N + 2 × (27 + 4 N) + H
836 N ≤ 109 372 + H
```

**Une attente infinie nécessiterait au moins 836 fronts NET de manque par fenêtre en moyenne à long terme**, soit 16,72 µs, après le front 7 868. Cette condition nécessaire est un résultat de composition sous hypothèses. Les inductions ne donnent pas encore de plafond à H. À titre d’exemple, démontrer `H ≤ 128 × (27 + 4 N)` exclurait 349 fenêtres complètes de refus. Ce budget est hypothétique.

**Suite de S01.** Le [lot sur les producteurs IP et la réception](../s01-source-20270101/README.md) suit les cycles sans émission jusqu’à la RAM RX. Il en déduit une borne de prise pour le serveur sous hypothèses. Les autres classes et les gardes restent à qualifier.

## Rejeu local

Depuis ce répertoire, avec les deux Verilog locaux, une chaîne C++, Python et les versions consignées dans les résultats, choisir un répertoire privé neuf.

```sh
bash run.sh "$COMPACT" "$SFD" "$WORK"
```

Le [pilote](run.sh) refait les inductions et le calcul, compile les deux tops, compare les événements puis vérifie le tableau archivé. Les mesures portent sur le modèle numérique. Aucun accès à la carte, au réseau ou à l’UART, aucun lancement Vivado, aucune modification de TxHDL ni du RTL de production.
