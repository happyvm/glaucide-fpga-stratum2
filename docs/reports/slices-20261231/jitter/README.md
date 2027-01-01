# Sélection NTP · Gigue sur 35 bits par amont

**Conserver les quatre registres de 64 bits.** Le sélecteur compact retire 116 FF, mais le circuit complet occupe **436 slices de plus**. Il ne reste que 39 slices avant le seuil de 85 %. Le [patch](change.patch) reste dans le rapport. Aucun changement de TxHDL, aucune programmation de la carte, aucun trafic réseau.

## Mesure sur Arty A7-100T

Vivado 2026.1 a synthétisé le profil SFD avec les [sources de l’essai](input.sha256). Les deux placements complets utilisent [`region`](../density/README.md), les horloges 100/50/25 MHz et une incertitude de hold de 50 ps. Chaque version a été routée une fois. Les écarts décrivent ces deux placements.

| [Après routage](comparison.csv) | Référence | Gigue sur 35 bits | Écart |
|---|---:|---:|---:|
| Slices | 12 997 | 13 433 | +436 |
| Occupation | 82,00 % | 84,75 % | +2,75 points |
| Slices libres | 2 853 | 2 417 | −436 |
| Marge avant le seuil de 13 472 | 475 | 39 | −436 |
| LUT | 33 375 | 33 338 | −37 |
| FF | 41 622 | 41 517 | −105 |
| BRAM36 / DSP | 54 / 5 | 54 / 5 | 0 / 0 |
| Marge de setup | +1,578 ns | +1,231 ns | −347 ps |
| Marge de hold | +16 ps | +12 ps | −4 ps |
| Groupes de commandes | 1 234 | 1 188 | −46 |

### Où passent les slices ?

Les [quatre registres](banks.csv) passent de 256 à 140 FF et de 79 à 67 sites. Vivado élimine les copies de contrôle sur 64 bits. Le [sélecteur entier](packing.csv) perd 24 LUT, 116 FF et 4 CARRY4. Les registres de reset passent de 149 à 160 FF, ce qui ramène l’économie globale à 105 FF.

| Sites physiques, comptés une seule fois | Référence | Gigue sur 35 bits | Écart |
|---|---:|---:|---:|
| Sélecteur seul | 789 | 841 | +52 |
| Sélecteur et autres blocs | 281 | 278 | −3 |
| Sans sélecteur | 11 927 | 12 314 | +387 |
| Ensemble | 12 997 | 13 433 | +436 |

Le sélecteur touche donc 49 sites supplémentaires. Le reste de l’écart se trouve hors de ce bloc. Sur tout le FPGA, les sites qui combinent LUT et FF passent de 8 462 à 8 294 (−168). Ceux avec LUT sans FF augmentent de 277, ceux avec FF sans LUT de 301 et les autres de 26. Ce décompte explique le total observé sans attribuer les déplacements à une cause unique.

## Pourquoi 35 bits suffisent

Le [sélecteur](../../../../rtl/src/selection.rs) conserve une mesure de gigue par amont. Le [changement Rust](change.patch) garde les 34 bits faibles et calcule le OU des 30 bits supérieurs à chaque écriture. Ce bit signale un dépassement pour le minimum saturé. Le calcul du carré utilise les 34 bits faibles. La distance sature déjà sur 33 bits. La valeur de 64 bits ne peut pas être reconstituée, mais ces trois calculs donnent exactement les mêmes résultats. L’interface `PeerStat`, les deux entrées du canal et le séquencement restent identiques.

Les quatre mesures originales restent disponibles pour les assertions indépendantes et les sondes du banc. Le [contrôle physique](banks.py) recherche les deux familles de registres dans les checkpoints routés et vérifie chaque indice de bit.

## Équivalence et tests

- La [preuve d’équivalence](prove.py) vérifie l’initialisation et la conservation de la relation entre les états des deux sélecteurs Verilog générés. Les autres registres et les 511 bits de sortie doivent coïncider à chaque cycle, y compris à vide. Entrées, pauses et reset sont libres. Les [cinq profils](equivalence.txt) passent avec 3 404 et 3 288 bits d’état après développement des mémoires et retrait des témoins. Le reste des tops est inchangé. Le profil serveur seul est identique octet pour octet.
- Le [banc Icarus](../selection/compare.sv) compare les deux sélecteurs à chaque cycle et les résultats aux vecteurs du projet. Les 473 scénarios et 1 994 événements sont joués deux fois, avec et sans pauses. Les [1 288 856 cycles](cycles.txt) concordent, dont 23 872 cycles bloqués en sortie. Le maximum observé avant présentation du résultat reste de 545 cycles.
- Le [banc de seuils](limits.sv) couvre 99 valeurs par amont, dont les voisins immédiats des puissances de deux de 2³² à 2⁶³. Les 396 résultats concordent sur 67 874 cycles. Les [deux contrôles négatifs](limits.sh) détectent la suppression du bit de dépassement à 2³⁴ et la perte du bit faible à 257.
- [SymbiYosys et Z3](formal.txt) démontrent par induction de profondeur cinq les 47 assertions, dont les quatre relations avec les témoins de 64 bits. Ce banc maintient les identifiants et le nombre d’amonts symboliques et fixes comme dans `ClientSync`. La [preuve des métadonnées](../../../../tools/formal/selection_metadata.sh) et le [contrôle de la file vers le servo](../../../../tools/formal/selected_stages.sh) passent séparément. La sélection espace ses sorties d’au moins 168 cycles et le servo redevient disponible en 61 cycles au plus.
- Les [1 088 tests Rust](rust.csv) du candidat passent, dont 149 sur le top multihorloge. La [co-simulation Rust/Verilog](cosim.csv) porte sur les 38 tests du sélecteur. Les 37 tests avec rejeu passent sur 2 390 bancs et 5 441 747 vecteurs. Le dernier vérifie la compilation du Verilog.

## Contrôles de l’image locale

Les [contrôles finaux](signoff.txt) passent aux coins lent et rapide et avec les délais MII resserrés de 1 ns. Les [mesures](metrics.csv) comptent 67 438 connexions et [3 359 traversées sûres](cdc.txt). Le seul changement de l’inventaire CDC concerne le groupe synchrone SYS vers NET qui passe de 1 657 à 1 656 chemins.

Le [contrôle de l’image](../check.py) valide les huit horloges, neuf chemins de hold, les exceptions et l’inventaire des 12 avertissements DRC et 67 avertissements de méthodologie. Les 57 mémoires signalées sont les mêmes que dans la référence. L’alerte ULMTCS-1 disparaît. Les trois PDRC-190 concernent les resets. Les [quatre paires Gray](gray.tsv) partagent un site, avec au moins 69 ps de marge de hold. Chacune des [trois autres paires surveillées](sync.tsv) tient aussi sur un même site.

## Rejeu local

Le [script](run.sh) regroupe les étapes exécutées séparément dans une copie privée. Il repart des sources de la [sélection partagée](../selection/README.md) et compare le candidat au [placement de référence](../density/README.md). Utiliser Rust, Python 3, Icarus Verilog, Yosys, SymbiYosys, Z3 et Vivado 2026.1 sur le PATH, avec les dépendances Cargo disponibles hors ligne. Depuis la racine du dépôt, passer les quatre chemins suivants.

```bash
bash docs/reports/slices-20261231/jitter/run.sh \
    "$selection_partagee" "$placement_region" "$cles_de_test" "$nouveau_dossier"
```

Le contrôle suivant vise les [empreintes de cette campagne](images.sha256). Un nouveau routage nécessite une revue de ses propres rapports.

```bash
python3 docs/reports/slices-20261231/check.py jitter out/jitter.JIlfUKph/region
```
