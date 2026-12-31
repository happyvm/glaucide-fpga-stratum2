# T02/D02 · Preuve de la remise à zéro avec horloges MII arrêtables

**Le 30 décembre 2026, ABC PDR a prouvé les 22 assertions sans borne de temps.** Le [RTL vérifié](../../../../rtl/hdl/arty_reset.v) a pour SHA256 `67773e772953ab6c6c6fc1c53ba70cbb3a9d03979e106c0518014ec280ba3738`. Le compteur de garde est celui de la carte, à 160 cycles. Le pilote ajoute les observateurs dans une copie temporaire du module `arty_reset`. Les trois modules du fichier restent présents avec leurs valeurs initiales et leurs horloges d’origine.

Dans cette variante, une perte de verrouillage remet les deux étages de `arm` à zéro de façon asynchrone. La sortie `arm[1]` commande l’effacement de `seen`, dont la libération est désormais synchrone avec le domaine MII. L’ancien câblage direct de `lock_reset` sur les entrées CLR des deux registres `seen` avait donné deux alertes CDC-7. Le [nouveau routage](../README.md#traversées-physiques) confirme leur disparition et des marges positives de recovery et de removal dans chaque domaine.

## Ce qui est garanti

La tâche `prove` de [reset.sby](reset.sby) laisse libres les niveaux des cinq horloges et de `locked` à chaque pas global. Aucune hypothèse de fréquence, d’ordre ou de reprise des horloges. Le [moniteur](monitor.svh) observe les niveaux précédents et actuels sur cette grille. Il compte les fronts depuis la dernière demande sans utiliser les registres internes de l’acquittement.

- Une perte de verrouillage observée pendant un seul pas global, même entre deux fronts SYS, impose `lock_reset` aux deuxième et troisième fronts SYS suivants s’ils se produisent. Le premier front SYS qui échantillonne `lock_reset` réarme la garde et efface les deux acquittements visibles. Une libération de la génération précédente peut encore se terminer pendant le délai de détection.
- Après cette capture, chaque acquittement implique qu’au moins trois fronts locaux ont eu lieu depuis la fin de `lock_reset`. Au troisième front ou après, le domaine correspondant a échantillonné sa remise à zéro déjà active **avant le front**. Un ancien niveau haut de `rst_rx` ou `rst_tx` avec une horloge arrêtée ne suffit donc pas.
- La garde commune tient chaque domaine MII déjà réinitialisé jusqu’à la levée de `startup_hold`. Sa levée exige les deux acquittements frais et la fin des 160 cycles. Dès que ces conditions sont réunies, le prochain front SYS libère la garde en l’absence de nouvelle demande. Les feuilles SYS, NET et SYNC échantillonnent la garde sur leur propre front.
- Le compteur et la sortie `rst_phy` progressent avec SYS indépendamment des horloges MII. Un domaine MII peut rester bloqué sans empêcher la libération de la gestion du PHY. Dans cette situation, la barrière reste fermée pour le cœur.

## Témoins et contrôles négatifs

La tâche `cover` applique seule les contraintes de [coverage.svh](coverage.svh). Sur cette grille déterministe, les deux horloges MII s’arrêtent au pas 368. Le signal `locked` tombe au pas 376 pendant un pas, sans front montant SYS. RX redémarre à partir de 716 et TX à partir de 744. Les quatre témoins Z3 sont atteints dans la limite de 795 pas.

| Pas global | État observé |
|---|---|
| 366 | Les cinq domaines sont sortis du reset initial. |
| 712 | Le reset de gestion du PHY est levé, le cœur attend les deux acquittements. |
| 736 | RX a acquitté, TX manque toujours, RX reste en reset. |
| 790 | Les cinq domaines sont à nouveau actifs. |

Le [pilote](replay.py) effectue trois mutations locales indépendantes. Les [résultats du rejeu](results.txt) indiquent le pas fautif observé dans chaque contre-exemple confirmé par Z3. Le pilote exige un échec d’assertion, un code de sortie correspondant et une trace VCD. Une erreur de l’outil échoue au contrôle.

| Mutation | Pas | Propriété violée |
|---|---|---|
| `arm_sync`, effacement des deux étages uniquement sur un front MII | 21 | Un acquittement RX ancien redevient visible. |
| `seen_sync`, effacement du témoin uniquement sur un front MII | 20 | Un acquittement RX ancien redevient visible. |
| `omit_tx`, retrait de la condition TX | 329 | La garde tombe avant la remise à zéro effective des deux domaines. |

## Équivalence des sorties

Une [comparaison indépendante](compare.py) reconstruit en mémoire le câblage précédent et vérifie son SHA256 `1113e3ce72df52608318075c6a2f541f100bbe8100930b51accc436bbe81d187`. Les deux modules reçoivent simultanément les mêmes niveaux arbitraires de `locked` et des cinq horloges. ABC PDR prouve sans borne les six égalités des sorties `rst_sys`, `rst_phy`, `rst_net`, `rst_sync`, `rst_rx` et `rst_tx` à chaque pas global. Ce contrôle supplémentaire porte sur la séquence logique à l’interface. Les chemins physiques internes diffèrent.

## Limites

Le modèle multiclock de Yosys utilise `clk2fflogic` et une grille discrète commune. En cas de disparition d’un reset asynchrone en même temps que le front actif, le registre reste réinitialisé pour ce front. Une impulsion doit exister au moins un pas sur la grille. La largeur minimale physique, la métastabilité, la distribution des signaux, les marges temporelles et la reprise effective des horloges relèvent des contrôles matériels. Les résultats portent sur le module de reset. Le câblage du top, la gestion MDIO, les pointeurs des FIFO, les cookies et les trames relèvent des bancs d’intégration.

## Rejeu

Depuis la racine avec SBY 0.72, Yosys 0.66 et son ABC, Z3 4.13.3 et Python 3 disponibles dans le terminal.

```sh
python3 -B docs/reports/cdc-20261230/formal/replay.py
python3 -B docs/reports/cdc-20261230/formal/compare.py
```

Le pilote travaille séquentiellement dans `out/reset-20261230/formal/`. Les six sous-répertoires `safety`, `reach`, `arm_sync`, `seen_sync`, `omit_tx` et `equivalence` contiennent les journaux `run.log`. Les traces sont sous `result/engine_0/`. Chaque rejeu régénère ces résultats. Les pas de contre-exemple peuvent dépendre de la version des outils.
