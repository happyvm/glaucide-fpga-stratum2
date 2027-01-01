# Gigue du filtre NTP · Accumulation directe des carrés

**Conserver le filtre actuel pour la surface.** Le candidat est équivalent sur les profils vérifiés. Avec `region`, il améliore les marges temporelles et consomme 180 slices de plus sur le FPGA complet. Le changement reste disponible en [patch](change.patch) pour le rejeu. Aucun changement de TxHDL, aucune programmation de la carte, aucun trafic réseau.

## Mesure sur Arty A7-100T

| [Mesure après routage](comparison.csv) | Référence | Accumulation directe | Écart |
|---|---:|---:|---:|
| Slices | 12 997 | 13 177 | +180 |
| Occupation | 82,00 % | 83,14 % | +1,14 point |
| Slices libres | 2 853 | 2 673 | −180 |
| Marge avant le seuil de 13 472 | 475 | 295 | −180 |
| LUT | 33 375 | 33 274 | −101 |
| FF | 41 622 | 41 547 | −75 |
| BRAM36 / DSP | 54 / 5 | 54 / 5 | 0 / 0 |
| Marge de setup | +1,578 ns | +1,806 ns | +228 ps |
| Marge de hold | +16 ps | +19 ps | +3 ps |
| Groupes de commandes | 1 234 | 1 233 | −1 |

La [référence](../density/README.md) et le candidat utilisent l’accumulateur partagé de la sélection, quatre amonts, les ports complets, les clés de test et la même instrumentation SFD. Vivado 2026.1 cible `xc7a100tcsg324-1` à 100/50/25 MHz avec 50 ps d’incertitude de hold. Le profil `region` conserve le regroupement du reset réseau par région, `ExploreArea`, `AltSpreadLogic_high`, l’optimisation physique `Explore` et le routage standard. Le résultat porte sur un placement par version.

### Pourquoi le gain local disparaît

Le [rapport hiérarchique et le décompte des sites](packing.csv) montrent que le filtre passe de 2 028 à 1 940 LUT, de 905 à 825 FF et de 159 à 139 CARRY4. La mémoire distribuée reste à 603 LUT. Le [relevé des registres](banks.csv) confirme que les 80 FF de `jsum` ont disparu. La marge de setup aux entrées de `macc` baisse de 35,160 à 33,515 ns. Celle du dividende `dv` passe de 28,774 à 33,662 ns.

- Les sites contenant uniquement le filtre passent de 410 à 380 et les sites partagés avec lui de 242 à 257. Au total, le filtre occupe **15 sites de moins**.
- Les sites sans aucune cellule du filtre passent de 12 345 à 12 540, soit **195 sites de plus**. L’écart total atteint donc +180.
- Sur l’ensemble du FPGA, 2 940 sites hébergent des FF sans LUT, contre 2 810 précédemment. Le placement s’est redistribué. Les 195 sites supplémentaires ne constituent pas un coût fixe de la logique du filtre.

## Modification vérifiée

Le [changement Rust](change.patch) conserve le séquenceur et les largeurs de calcul du [filtre](../../../../rtl/src/clock_filter.rs). Pendant le vieillissement, chaque produit part de zéro. Une fois les huit âges parcourus, le filtre remet `macc` à zéro. À partir du deuxième rang utile, chaque carré s’accumule directement dans ce registre. La somme atteint au plus 7 × 2⁷², strictement moins que 2⁷⁵. Le diviseur la reçoit sur 80 bits comme auparavant. Le cycle de `S_JACC` conserve le calendrier des sorties même si l’addition a disparu. Le sélecteur conserve ses quatre registres de gigue de 64 bits.

## Équivalence et tests

La [première étude](../simplicity/README.md) portait sur une transformation du Verilog. Ici, les deux exemplaires du [comparateur](verify.py) viennent de `top_gen`. Le profil serveur seul est inchangé. Pour les profils natif, clair, mixte, métadonnées complètes et diagnostic SFD, le reste de chaque top et les fichiers associés restent identiques. Les copies de travail, les clés de test et les images restent privées.

La [preuve par induction](../simplicity/filter.py) vérifie les initialisations puis la conservation de la relation entre les accumulateurs et l’identité des autres registres. Les 456 bits de sortie doivent coïncider même hors transfert. Les entrées, les pauses et le reset sont libres. La première requête SAT sur le profil natif a dépassé 90 secondes. La preuve a donc été divisée sur les 16 encodages possibles de l’état courant, y compris les deux inutilisés. Les [80 vérifications](equivalence.txt) passent. Après développement des mémoires, le modèle passe de 10 452 à 10 372 bits d’état et de deux additions de 80 bits à une.

SymbiYosys avec Z3 démontre les 66 assertions du filtre et les dix [invariants auxiliaires](../../../../tools/formal/clock_filter_invariants.vh) par induction de profondeur trois. Les [dix contrôles complémentaires](paths.txt) du projet passent, notamment la reprise après reset, le calcul de dispersion et le transport des statistiques. Ces preuves portent sur les modules logiques avant placement.

Le [banc Icarus](compare.sv) lit les [1 100 événements](../../../../tools/golden/ntpclient/vectors/filter.txt) du modèle Python. Il compare le filtre SFD initial et le candidat sur tous les cycles et chaque statistique au modèle. Chaque passage traite 6 174 carrés et 832 rafraîchissements. La plus longue attente avant l’état de sortie atteint 609 cycles sur ce corpus. Les [deux passages](cycles.txt) totalisent **984 010 cycles** dont 13 162 cycles de pause. Les [trois contrôles négatifs](negative.txt) comparent uniquement les interfaces. Oublier la remise à zéro après vieillissement, perdre les carrés précédents ou sauter le cycle de fin du produit provoque chaque fois une différence visible.

Les [1 088 tests Rust](rust.csv) du candidat passent, dont 38 pour le filtre, 149 pour le top multihorloge et le test long de l’horloge à ±500 ppm. La [co-simulation Rust/Verilog](cosim.csv) cible les 38 tests de `clock_filter`. Pour 37 tests, les 160 bancs concordent strictement sur 20 493 471 vecteurs, dont 15 801 785 pour les 5 040 permutations de délais. Le dernier test vérifie uniquement la compilation du Verilog.

## Contrôles de l’image

Les [contrôles finaux](signoff.txt) passent aux coins lent et rapide, ainsi qu’avec les délais MII resserrés de 1 ns. Le rapport recense 67 574 connexions et [3 358 traversées sûres](cdc.txt). Le seul changement de l’inventaire CDC concerne le groupe synchrone SYS vers NET qui passe de 1 657 à 1 655 chemins.

Les 12 avertissements DRC et les 72 avertissements de méthodologie sont contrôlés, dont ULMTCS-1 pour 1 233 groupes de commandes. Les 57 mémoires signalées correspondent aux mêmes instances que sur la référence. Les sept PDRC-190 concernent les trois resets et les [quatre paires Gray](gray.tsv) sur sites adjacents. La marge de hold sur ces paires vaut au moins +161 ps. Les [trois autres paires surveillées](sync.tsv) sont chacune sur un même site.

## Rejeu local

Le [script de rejeu](run.sh) regroupe les étapes exécutées pendant l’essai. Il recrée le filtre à partir de `5af99c3`, applique le patch dans une copie, vérifie les empreintes des sources Rust puis lance les tests, les preuves, la co-simulation et Vivado. Les mesures ont été faites par étapes, avec la compilation des tests suivie de l’exécution des suites Cargo en parallèle. Le script utilise la commande Cargo qui inclut le test long. Prévoir Rust, Yosys, SymbiYosys, Z3, Icarus Verilog, Python 3 et Vivado 2026.1 sur le PATH. Les dossiers privés de référence sont ceux de la [sélection partagée](../selection/README.md) et du [placement region](../density/README.md).

```bash
study=docs/reports/slices-20261231
bash "$study/filter/run.sh" "$PWD/out/select-area.VT0xpFB5" \
    "$PWD/out/density.iXw9okNX/region" "$PWD/out/store-9cac43f/build/profiles/synthetic.keys" \
    "$PWD/out/replay-direct-filter"
```

Le contrôle suivant relit les rapports privés de l’essai initial et les compare aux [empreintes de départ](input.sha256) et aux [images de cette campagne](images.sha256). Un nouveau placement nécessite sa propre revue.

```bash
study=$PWD/docs/reports/slices-20261231
work=$PWD/out/filter-direct.5KEQ5Ont
(cd "$work" && sha256sum -c "$study/filter/input.sha256")
python3 "$study/check.py" filter "$work/region"
```
