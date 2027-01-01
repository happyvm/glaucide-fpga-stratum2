# Métadonnées IPv6 · Deux banques de registres alternées

**Conserver les files actuelles et le placement `net_auto`.** La bascule entre deux banques donne les mêmes résultats à chaque cycle. La surface augmente de **44 slices** et les marges de setup et de hold progressent de 155 ps et 2 ps. La référence reste à **12 884 slices sur 15 850 (81,29 %)**, soit 204 à libérer pour atteindre 80 %.

## Mesure sur Arty A7-100T

Vivado 2026.1 cible le `xc7a100tcsg324-1` avec le diagnostic SFD, les quatre amonts, les clés de banc, la télémétrie et les ports UDP complets. Le [candidat](input.sha256) et la [référence](../packing/README.md) utilisent les mêmes directives `ExploreArea`, `AltSpreadLogic_high` et optimisation physique `Explore`, puis le routage standard. Le reset NET est libre, SYS et le maintien au démarrage restent regroupés par région. Les horloges fonctionnent à 100/50/25 MHz avec 50 ps d’incertitude de hold. Une mesure par implémentation.

| [Après routage](comparison.csv) | Tête et seconde case | Banques alternées | Écart |
|---|---:|---:|---:|
| Slices | 12 884 | 12 928 | +44 |
| Occupation | 81,29 % | 81,56 % | +0,28 point¹ |
| Slices libres | 2 966 | 2 922 | −44 |
| Marge avant le seuil de 13 472 | 588 | 544 | −44 |
| LUT | 33 381 | 33 809 | +428 |
| FF | 41 549 | 41 574 | +25 |
| BRAM36 / DSP | 54 / 5 | 54 / 5 | 0 / 0 |
| Groupes de commandes | 808 | 835 | +27 |
| Setup | +1,559 ns | +1,714 ns | +155 ps |
| Hold | +14 ps | +16 ps | +2 ps |

¹ Écart calculé avant arrondi à partir de 44 / 15 850.

## Coût des quatre files

| File | Bits par entrée | LUT actuelles | LUT alternées | FF actuels | FF alternés |
|---|---:|---:|---:|---:|---:|
| `u6m` | 352 | 528 | 630 | 706 | 714 |
| `open6m` | 273 | 140 | 140 | 548 | 549 |
| `n6m` | 300 | 153 | 452 | 602 | 607 |
| `s6m` | 284 | 286 | 380 | 570 | 576 |
| **Total** | **1 209** | **1 107** | **1 602** | **2 426** | **2 446** |

Les deux organisations stockent 2 418 bits de données. Le candidat déplace la sélection des données vers la sortie, avec un choix de banque et un masquage à vide. Les quatre files consomment 495 LUT et 20 FF de plus. La file `n6m` représente à elle seule 299 de ces LUT supplémentaires. Le reste du circuit utilise 67 LUT de moins et cinq FF de plus.

Le [décompte des sites physiques](packing.csv) sépare les catégories sans double comptage. Les sites occupés uniquement par ces files passent de 419 à 472 (+53). Les sites partagés avec les autres blocs passent de 328 à 700 (+372). Enfin, les sites sans ces files passent de 12 137 à 11 756 (−381). L’écart global vaut donc +44 slices. La modification du placement hors des files peut varier lors d’une autre intégration.

## Contrôles physiques

Les [contrôles finaux](signoff.txt) passent aux coins lent et rapide et avec les délais MII resserrés de 1 ns. Les 68 409 connexions sont routées. L’[inventaire CDC](cdc.txt) demeure identique à la référence avec 3 289 traversées sûres. Les huit horloges, neuf chemins de hold et exceptions vérifiés sont conformes. Les huit contrôles négatifs détectent les écarts injectés.

Les 12 avertissements DRC et les 71 avertissements de méthodologie restent dans les catégories attendues. Les 57 mémoires signalées correspondent aux mêmes instances que dans la référence. Les sept PDRC-190 concernent les trois resets et les [quatre paires Gray](gray.tsv) sur sites adjacents. La marge de hold sur ces paires vaut au moins +160 ps. Les [trois autres paires surveillées](sync.tsv) sont chacune sur un même site. Le nombre de [groupes de commandes](controls.csv) augmente de 27, sans alerte ULMTCS-1.

Les [registres du circuit routé](registers.csv) comprennent bien deux banques de largeur complète dans chacune des quatre files. Les 28 FF de commande se répartissent en 13 sélecteurs de tête, 11 validités de tête et quatre validités de seconde case, répliques comprises. La référence en utilise huit. Le [reset NET](resets.csv) dessert 10 708 charges avec un pilote, avec +4,575 ns en setup et +397 ps en hold.

Le [chemin qui limite le setup](paths.csv) relie toujours l’accumulateur d’horloge au contrôle d’expiration TX. Sur les chemins traversant les sorties des primitives des files, les marges de setup minimales passent de [4,419 ns](base-timing.csv) à [4,838 ns](timing.csv). Elles baissent cependant sur `n6m` et `s6m`. Le nombre de cycles de traitement reste identique.

## Fonctionnement

La référence conserve une tête et une seconde case. Lorsqu’une file pleine perd son premier élément, la seconde valeur est recopiée dans la tête. Le [candidat](banks.v) conserve les deux cases en registres, avec un bit `front` pour désigner la banque de lecture. La sortie est forcée à zéro à vide. Le reset synchrone efface les validités et replace la tête sur la banque 0. Le contenu résiduel des banques reste invisible tant qu’une nouvelle écriture ne l’a pas rendu valide.

| Occupation avant le front | Comportement hors reset |
|---|---|
| Vide | Une écriture remplit la banque désignée par `front`. |
| Un élément | Une écriture remplit l’autre banque. Si la tête est consommée, `front` bascule au même front, y compris en cas d’écriture simultanée. |
| Deux éléments | L’entrée reste bloquée pendant tout le cycle. Une lecture fait basculer `front` et expose la seconde valeur au cycle suivant. |

Le [script de préparation](../memory/prepare.py) spécialise uniquement les quatre instances dans une copie privée du Verilog généré. Les profils clair, mixte et SFD sont vérifiés par comparaison intégrale des tops avec la substitution attendue. Le wrapper SFD est identique. Aucune modification de TxHDL.

## Équivalence et preuves

- Le [canal de référence](channel.txt) est équivalent par induction au modèle TxHDL pour les 32 largeurs du profil mixte. Les [quatre preuves du candidat](proof.csv) utilisent le canal extrait du top SFD. SymbiYosys et Z3 établissent la base et le pas d’induction à profondeur de travail cinq, avec données, validité, disponibilité et reset libres. Le [banc](../memory/prove.py) vérifie `tx_ready`, `rx_valid`, chaque bit de sortie même à vide, la seconde valeur à file pleine et la séparation des banques en lecture et écriture simultanées.
- Les 16 objectifs de couverture sont atteints. Chaque largeur couvre une pause à file pleine, le reset à file pleine, la présentation d’une nouvelle donnée pendant la lecture à file pleine et le remplacement simultané de l’unique valeur. Les [quatre contrôles négatifs](negative.csv) détectent une écriture dans la mauvaise banque, une sortie non masquée à vide, un sélecteur qui ne bascule plus et l’écrasement d’une file pleine. Ces témoins utilisent uniquement l’égalité de la donnée de sortie.
- Pour chaque profil, les [preuves de métadonnées](metadata.csv) couvrent les 32 codecs et la classe du préfixe IPv6, la séquence des 33 files dans leurs domaines de valeurs, 15 contrôles des producteurs et quatre de la réception. Treize témoins négatifs sont rejetés par profil. Les [contrôles des files](../../store-20261231/channels.py) lisent la banque opposée à `front` pour vérifier la seconde valeur.
- Dans les [16 simulations MII](mii.csv), quatre copies passives du canal de référence vérifient les interfaces à chaque front NET. Les traces concordent sur 937 248 cycles NET et 135 848 quartets TX, pour les profils clair et mixte avec des phases TX de 8 et 21 ns. Les secondes cases de `u6m`, `open6m`, `n6m` et `s6m` reçoivent respectivement 4, 8, 2 et 26 écritures. Les dix [scénarios mixtes supplémentaires](../memory/mixed.sh) reproduisent les [compteurs](../channels.csv) et 373 182 lignes de journaux à l’octet près.
- Les [simulations UNISIM](mapped.txt) comparent le canal d’origine à chaque netlist synthétisée isolément, avant et après le front. Les quatre largeurs passent chacune 8 192 cycles et les 24 combinaisons d’occupation, reset, offre et demande. Le premier contrôle de structure attendait trois FF de commande. Vivado a produit deux répliques de `head_v` en plus. Le [contrôle corrigé](../memory/map.tcl) vérifie chaque bit des banques et exclut RAM et SRL. Le [décompte des registres](verify.py) identifie les copies des commandes séparément.

L’induction porte sur le RTL et les simulations UNISIM sur les quatre synthèses isolées. Ces résultats ne démontrent pas l’équivalence formelle de la netlist routée du FPGA complet. Les sources Rust sont inchangées. La suite Rust complète et les preuves sans lien avec les files n’ont pas été relancées. Aucun accès à la carte ni au réseau de test.

## Rejeu local

Le [script de rejeu](run.sh) regroupe les étapes de cette campagne. Il exige Rust et les dépendances du projet déjà disponibles, Python 3, Yosys, SymbiYosys, Z3, Icarus et Vivado 2026.1 avec `XILINX_VIVADO` défini pour les bibliothèques UNISIM. Depuis la racine du dépôt, partir des dossiers de la [sélection partagée](../selection/README.md) et de [`net_auto`](../packing/README.md). Conserver le répertoire de travail privé, y compris les sources générées avec clés de banc.

```bash
bash docs/reports/slices-20261231/banks/run.sh \
    "$PWD/out/select-area.VT0xpFB5" "$PWD/out/packing.kgoCMiLs/net_auto" \
    "$PWD/out/replay-banks"
```

Le [contrôle de l’image](../check.py) confronte les rapports et les empreintes des fichiers locaux à ceux de cette campagne. Un autre routage nécessite une nouvelle revue.

```bash
python3 docs/reports/slices-20261231/check.py banks out/banks.uT3rvLe3/banks/net_auto
```
