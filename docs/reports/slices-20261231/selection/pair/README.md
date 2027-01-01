# Sélection NTP · Deux partages de registres évalués séparément

**Décision du 31 décembre 2026 — conserver la [référence à 13 012 slices](../README.md).** Les deux modifications sont fonctionnellement équivalentes. Aucune ne libère de slices sur le circuit complet avec les directives area. Les deux essais restent dans ce rapport. Le [sélecteur de travail](../../../../../rtl/src/selection.rs) conserve ses registres séparés. Aucune combinaison des deux essais n’a été mesurée.

## Comparaison après routage

| [Mesure Vivado](comparison.csv) | [Référence](../metrics.csv) | [Restes](rem/metrics.csv) | [Maximum et carré](square/metrics.csv) |
|---|---:|---:|---:|
| Slices occupées | 13 012 | 13 213 | 13 240 |
| Écart en slices | — | **+201** | **+228** |
| Occupation | 82,09 % | 83,36 % | 83,53 % |
| Slices libres | 2 838 | 2 637 | 2 610 |
| Marge avant 85 % | 460 | 259 | 232 |
| LUT | 33 369 | 33 366 | 33 416 |
| FF | 41 622 | 41 606 | 41 563 |
| BRAM36 / DSP | 54 / 5 | 54 / 5 | 54 / 5 |
| Setup | +1,621 ns | +1,250 ns | +1,912 ns |
| Hold | +7 ps | +4 ps | +6 ps |
| Groupes de commandes | 1 229 | 1 222 | 1 196 |

Même profil SFD avec quatre amonts, clés de banc, compteurs et ports complets. Chaque variante dispose de sa propre synthèse. Vivado 2026.1 cible le `xc7a100tcsg324-1` à 100/50/25 MHz avec 50 ps d’incertitude de hold, `ExploreArea`, `AltSpreadLogic_high`, optimisation physique `Explore` et routage standard. La référence reste à 15 slices de la cible de 82 % (12 997). Le lot 26 demeure la référence de qualification. Aucune intervention sur carte.

### Pourquoi les FF économisés ne libèrent pas de slices

Les [relevés sur les checkpoints routés](banks.csv) confirment la disparition des 34 FF de `dr` ou des 68 FF de `sq`. Vivado n’implémente que 37 des 39 bits de `sr`, les deux bits de poids fort étant éliminés par décalage. Le rapport hiérarchique du sélecteur passe de 3 032 LUT et 2 136 FF à 3 042 LUT et 2 102 FF pour les restes, ou 3 069 LUT et 2 068 FF pour le maximum et le carré. Les quatre DSP du sélecteur restent en place.

Le [décompte des sites physiques](packing.csv) explique l’écart global. Avec les restes, 154 slices supplémentaires contiennent des LUT sans FF et 144 des FF sans LUT, tandis que 121 de moins combinent les deux et que 24 de plus hébergent d’autres primitives seules. Avec le carré, 184 slices supplémentaires combinent les deux, 42 de moins contiennent des LUT seules, 45 de plus des FF seuls et 41 de plus d’autres primitives seules.

Les sites occupés au moins en partie par le sélecteur passent de [1 071](../units.csv) à [1 095](rem/units.csv) et [1 091](square/units.csv). Le reste du circuit se redistribue aussi. Chaque chiffre décrit un routage unique. On ne peut ni attribuer tout l’écart aux registres supprimés ni additionner les résultats.

## Ce qui change dans le sélecteur

Les deux essais partent de la [même référence](../README.md) à 13 012 slices, avec l’accumulateur commun de 95 bits. Chaque modification s’applique seule. Le sélecteur garde les mêmes états et la même interface.

- [Restes de division et de racine carrée](rem/change.patch) (`rem`). Les divisions lisent les 34 bits faibles de `sr`, large de 39 bits. Chaque opération recharge son reste initial. L’invariant impose l’égalité avec `dr` dans les états 10, 13 et 14 et avec le reste complet de la racine dans l’état 15.
- [Maximum de regroupement et carré](square/change.patch) (`square`). `maxs` conserve le maximum sur 70 bits pendant les états 5 et 6. Ensuite ses 68 bits faibles conservent le carré utile à la combinaison puis à la gigue. La preuve vérifie aussi que `ms ≥ 2` implique l’état 11. Le pipeline du multiplicateur peut ainsi tourner en continu sans lire un carré périmé.

## Vérification de chaque essai

La [preuve Yosys SAT](../equivalence.py) vérifie les initialiseurs à zéro, la conservation de la relation entre les états et les **511 bits en sortie à chaque cycle**, même hors validité. Elle laisse les entrées et le reset libres. L’état logique passe de 3 404 bits à 3 370 pour `rem` et à 3 336 pour `square`. Les profils natif, clair, mixte, métadonnées complètes et diagnostic SFD passent. Le reste de chaque top est identique et le profil serveur seul est inchangé. Les [quatre contrôles négatifs](negative.py) provoquent bien un échec de preuve, avec une tranche décalée ou une valeur périmée pour chaque essai.

Le [banc Icarus](../compare.sv) compare les deux sélecteurs en parallèle et confronte les résultats aux vecteurs du modèle. Chaque passage traite 473 scénarios et 1 994 événements. Les [comptages](../cycles.txt) concordent pour les deux variantes. On obtient 632 492 cycles sans pause et 656 364 avec pauses, soit **1 288 856 cycles par variante sans écart**, dont 23 872 cycles bloqués en sortie. Le maximum observé avant disponibilité reste de 545 cycles à 25 MHz.

Les 114 tests Rust ciblés passent pour chaque variante, dont 38 de sélection, 26 de synchronisation client, 48 de statut et deux de distance racine. Les 1 088 tests de la référence correspondent à la campagne précédente.

Les [résultats des restes](rem/validation.txt) et [du carré](square/validation.txt) incluent trois autres vérifications ciblées.

- [Sélecteur](../../../../../tools/formal/prove.sh) avec SBY et Z3, induction de profondeur cinq réussie pour les 43 assertions. Les identifiants et le nombre d’amonts sont symboliques et fixes, comme dans `ClientSync`. Cette hypothèse concerne ce banc uniquement.
- [Métadonnées](../../../../../tools/formal/selection_metadata.sh) prouvées par induction.
- [Transfert vers le servo et le statut](../../../../../tools/formal/selected_stages.sh) sur chaque top SFD. Le registre de sortie respecte la file à une entrée. Les résultats sont espacés d’au moins 168 cycles et le servo revient au repos en 61 cycles au plus.

## Contrôles physiques

Les [chemins locaux](banks.csv) du reste partagé conservent +24,581 ns en setup et +67 ps en hold à 25 MHz. Ceux du maximum partagé conservent +25,012 ns et +215 ps. Les marges globales, plus faibles, figurent dans le tableau.

Le contrôle par image vérifie le DCP et le bitstream avec leurs empreintes, huit horloges, neuf chemins de hold, les exceptions et 12 avertissements DRC. L’inventaire de méthodologie diffère entre les deux placements. Les trois alertes PDRC-190 sur les resets sont communes. Les [mesures des synchroniseurs](sync.tcl) vérifient une seule charge, sans logique combinatoire entre les deux étages, et les deux marges de timing à 25 MHz.

- **Restes** — 74 avertissements de méthodologie. ULMTCS-1 demeure. Parmi les neuf PDRC-190 figurent les [quatre paires Gray](rem/gray.tsv) et les [deux paires](rem/sync.tsv) `misses/req` et `status_cross/ack` placées dans des slices distinctes.
- **Maximum et carré** — 70 avertissements de méthodologie. Vivado ne signale pas ULMTCS-1. Les [quatre paires Gray](square/gray.tsv) ont chacune leurs deux étages dans la même slice. Les six PDRC-190 couvrent les resets et les [trois paires](square/sync.tsv) `misses/req`, `samples/req` et `status_cross/ack`.

Les [3 368 traversées](rem/cdc.txt) et [3 359 traversées](square/cdc.txt) sont classées sûres. Seul le nombre de chemins synchrones SYS vers NET varie par rapport aux 3 360 traversées de référence. Les contrôles des [restes](rem/signoff.txt) et du [carré](square/signoff.txt) passent aux coins lent et rapide, y compris avec les délais externes MII resserrés de 1 ns. Ces contrôles locaux ne constituent pas une qualification sur carte.

## Rejeu local

Depuis la racine, [prepare.sh](prepare.sh) reconstruit la référence à partir de `5af99c3` et du [partage initial](base.patch), puis applique séparément les deux modifications dans des copies de travail. Il vérifie les trois empreintes Rust. Le répertoire local du lot 26 fournit les profils de comparaison et les clés de banc. Les sorties privées restent sous `out/`.

```bash
set -eu
root=$PWD
study="$root/docs/reports/slices-20261231/selection"
pair="$study/pair"
lot="$root/out/store-9cac43f/build"
work=$(mktemp -d "$root/out/select-pair.XXXXXXXX")/runs
bash "$pair/prepare.sh" "$work"
for name in base rem square; do
    w="$work/$name"
    export CARGO_TARGET_DIR="$w/build"
    bin="$w/build/release"
    (cd "$w/project" && cargo build --release --locked -p ntp_fpga --bin top_gen --bin formal_gen)
    if [[ $name == base ]]; then
        bash "$study/verify.sh" "$bin/top_gen" "$lot" "$w/verify"
    else
        (cd "$w/project" && cargo test --release --locked -p ntp_fpga \
            --test selection --test client_sync --test sync_state --test root_distance)
        bash "$study/verify.sh" "$bin/top_gen" "$lot" "$w/verify" "$name" "$work/base/verify"
        python3 "$pair/negative.py" "$work/base/verify/rtl/arty_top.v" \
            "$w/verify/rtl/arty_top.v" "$w/negative" "$name"
        bash tools/formal/selection_metadata.sh "$bin/formal_gen"
        FORMAL_STATIC_PEER_IDS=1 FORMAL_WORK_DIR="$w/formal" FORMAL_GENERATOR="$bin/formal_gen" \
            bash tools/formal/prove.sh selection prove 5
    fi
    (cd "$w" && GLAUCIDE_SERIAL_SYNTH=1 GLAUCIDE_SYNTH_ONLY=1 \
        vivado -mode batch -nojournal -nolog -source "$root/tools/vivado/bringup_debug.tcl" \
        -tclargs "$w/verify/rtl" "$w/synth" --sfd-latency)
    if [[ $name != base ]]; then
        cmp "$work/base/synth/rtl/arty_top_board.v" "$w/synth/rtl/arty_top_board.v"
        python3 "$study/equivalence.py" "$work/base/synth/rtl/arty_top.v" \
            "$w/synth/rtl/arty_top.v" "$w/proof-sfd" "$name"
        bash tools/formal/selected_stages.sh "$w/synth/rtl/arty_top.v"
    fi
    bash "$study/../replay.sh" "$w/synth/post_synth.dcp" "$w/area" area
    if [[ $name != base ]]; then
        (cd "$w" && vivado -mode batch -nojournal -nolog -source "$pair/sync.tcl" \
            -tclargs area/route/post_route.dcp area/sync.tsv)
    fi
    mkdir -p "$work/impl"
    ln -s "$w/area" "$work/impl/$name"
done
python3 "$study/../compare.py" "$work/impl/base" "$work/impl/rem" "$work/impl/square"
(cd "$work" && vivado -mode batch -nojournal -nolog -source "$study/paths.tcl" \
    -tclargs impl/base/route/post_route.dcp impl/rem/route/post_route.dcp \
    impl/square/route/post_route.dcp banks.csv)
```

Le [contrôle des images archivées](../../check.py) accepte `selection/pair/rem` et `selection/pair/square` suivis du répertoire area de l’exécution correspondante. Il vérifie les empreintes des fichiers originaux. Une nouvelle exécution produit ses propres empreintes.

Le [test des inventaires](test_pair_review.py) se lance avec `python3 "$pair/test_pair_review.py" "$work"` sur les rapports des images archivées. Il refuse les mesures de l’autre placement, un second étage incorrect et une alerte supplémentaire.
