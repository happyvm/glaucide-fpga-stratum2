# Sélection NTP · Accumulateur commun au regroupement et à la gigue

**Modification retenue le 31 décembre 2026.** Sur le profil SFD avec les directives area, le circuit complet libère **304 slices**. Le [sélecteur](../../../../rtl/src/selection.rs) conserve le même nombre de cycles et le même protocole de transfert. La référence de qualification reste le lot 26. Aucun chargement sur carte.

Les [deux essais suivants](pair/README.md) réutilisent séparément le reste de racine carrée et le maximum de regroupement. Ils ajoutent 201 et 228 slices à ce routage. La version à 13 012 slices est conservée.

## Comparaison après routage

| Mesure | [Area initial](../area/metrics.csv) | [Area après partage](metrics.csv) | Écart |
|---|---:|---:|---:|
| Slices | 13 316 | 13 012 | −304 |
| Occupation | 84,01 % | 82,09 % | −1,92 point |
| Slices libres | 2 534 | 2 838 | +304 |
| Marge avant le seuil de 85 % | 156 | 460 | +304 |
| LUT | 33 504 | 33 369 | −135 |
| FF | 41 759 | 41 622 | −137 |
| BRAM36 / DSP | 54 / 5 | 54 / 5 | 0 / 0 |
| Marge de setup | +1,195 ns | +1,621 ns | +426 ps |
| Marge de hold | +13 ps | +7 ps | −6 ps |
| Groupes de commandes | 1 243 | 1 229 | −14 |

Le profil de départ est celui de `5af99c3`, avec ports complets, quatre amonts, clés de banc, compteurs et diagnostic SFD. Les deux synthèses sont distinctes. Les tops générés ne diffèrent que dans le sélecteur. Vivado 2026.1 utilise `ExploreArea`, `AltSpreadLogic_high`, l’optimisation physique `Explore` et le routage standard sur `xc7a100tcsg324-1` à 100/50/25 MHz avec 50 ps d’incertitude de hold. Ce routage se situe à 15 slices du seuil de 82 % (12 997).

### Où se fait le gain

Le rapport hiérarchique Vivado attribue au sélecteur 3 032 LUT et 2 136 FF, contre 3 113 LUT et 2 206 FF auparavant. Le bloc conserve ses quatre DSP. Les [sites du sélecteur](units.csv) passent de [1 096 à l’origine](../area/units.csv) à 1 071. Les sites exclusifs passent de 745 à 801 et les sites partagés avec un autre bloc de 351 à 270.

Le placement redistribue aussi les [autres blocs](sites.csv). Sur l’ensemble du FPGA, 267 slices de moins combinent LUT et FF, 97 de moins contiennent des FF sans LUT, 84 de plus contiennent des LUT sans FF et 24 de moins hébergent uniquement d’autres primitives. L’économie de 304 slices décrit ce couple de routages. Elle ne constitue pas un coût intrinsèque de l’additionneur supprimé.

## Partage de l’additionneur

Le multiplicateur de 34 × 34 bits est déjà commun aux phases de sélection. La division et la racine carrée partagent aussi un soustracteur. L’essai porte sur les deux accumulateurs qui reçoivent les produits `mq` de 68 bits.

- En phase `CLU`, le calcul des écarts au carré utilise les 70 bits faibles de la somme de 95 bits. Le décalage de 34 bits réservé à la seconde partie d’un produit pondéré est désactivé. L’addition modulo 2⁷⁰ redonne la somme initiale même en cas de débordement. Le maximum est comparé à la somme incluant le dernier produit de chaque ligne, avant remise à zéro.
- La phase `SYS2` remet à zéro les 95 bits de `jj` avant la combinaison. Le calcul de gigue récupère alors tout l’accumulateur. Il conserve le décalage de 34 bits sur la partie haute. Les deux opérations s’excluent dans l’automate et aucune phase n’est ajoutée.

## Vérification cycle par cycle

La [preuve par induction](equivalence.py) porte sur les deux sélecteurs Verilog générés. Pour chaque profil, le script vérifie d’abord que le reste du top est identique. Il développe les mémoires à quatre lignes avec Yosys 0.66 et vérifie l’initialisation à zéro des registres ainsi que leur horloge. Les deux modules ont respectivement 3 474 et 3 404 bits d’état après élimination des signaux inutilisés.

À un front quelconque, les registres communs sont égaux, à l’exception de `jj` dont la relation dépend de la phase. En `CLU` (état 5), les 70 bits faibles du candidat coïncident avec `acc`. De `CMBI` à `DIVN` (états 9 à 13 inclus), les deux valeurs de `jj` coïncident sur 95 bits. Ailleurs le contenu des accumulateurs est libre. Le solveur vérifie que cette relation est préservée au front suivant et que les sorties `stats_ready`, `selected_valid` et les 509 bits de `selected_data` coïncident, y compris à vide. Les entrées, la disponibilité en aval et le reset sont arbitraires. La preuve concerne les modules logiques en simulation binaire synchrone. Elle ne modélise pas les délais physiques.

Les profils natif, clair, mixte et à métadonnées complètes passent, ainsi que le top de diagnostic SFD utilisé pour Vivado. Le profil serveur seul est inchangé octet pour octet. La [preuve des métadonnées](../../../../tools/formal/selection_metadata.sh) passe séparément. Quatre modifications temporaires ont chacune fait échouer la preuve comme attendu. Elles inversaient un bit de la somme, déplaçaient le produit de 33 bits au lieu de 34, omettaient la remise à zéro en `SYS2` ou ignoraient la disponibilité de sortie.

Le [banc Icarus](compare.sv) applique les [vecteurs de référence](../../../../tools/golden/ntpclient/vectors/selection.txt) aux deux versions en parallèle. Il compare les sorties à chaque cycle et les résultats au modèle Python à chaque événement. Les [deux passages](cycles.txt) couvrent chacun 473 scénarios et 1 994 événements. Ils comptent 632 492 cycles sans pause et 656 364 avec des pauses de 1 à 23 cycles en sortie. Les 1 288 856 cycles concordent, dont 23 872 cycles d’attente. Chaque passage effectue 752 accumulations de regroupement et 4 814 de gigue. Le maximum mesuré avant disponibilité reste de 545 cycles, soit 21,8 µs à 25 MHz.

Les [1 088 tests Rust](rust.csv) passent, dont 38 pour la sélection et 149 pour le top multihorloge. Le total inclut le test long à ±500 ppm. Après compilation, les exécutables de test Cargo ont été répartis en parallèle et chaque suite est comptée une seule fois. La commande de rejeu ci-dessous couvre le même périmètre.

## Timing et traversées

Le [relevé des entrées D](banks.csv) effectué sur les deux checkpoints routés confirme la disparition des 70 FF de `acc`. Les 95 FF de `jj` et les 70 FF du maximum `maxs` subsistent. À 25 MHz, les pires marges de setup et de hold aux entrées de `jj` valent respectivement +27,502 ns et +44 ps. Sur `maxs`, elles valent +28,034 ns et +310 ps. La marge de hold globale de +7 ps se trouve dans `udp4_tx`, entre `finish_reg[22]` et `folded_reg[12]` à 50 MHz. Elle inclut les 50 ps d’incertitude.

Vivado route les 67 605 connexions sans erreur. Les [3 360 traversées CDC](cdc.txt) restent classées sûres. Les seules variations d’inventaire concernent les chemins synchrones SYS vers 25 MHz (109 à 108) et SYS vers NET (1 656 à 1 657). Les 1 229 groupes de commandes représentent 7,75 % des 15 850 slices. Vivado maintient l’alerte ULMTCS-1 au-dessus de la recommandation de 7,5 %.

Les [contrôles finaux](signoff.txt) passent aux coins lent et rapide, y compris avec les délais externes MII resserrés de 1 ns. Le [contrôle de l’image](../check.py) vérifie les huit horloges, neuf chemins de hold, les [quatre paires Gray](gray.tsv), les exceptions et l’inventaire des avertissements (12 DRC, 72 de méthodologie). Les [empreintes de départ](input.sha256) distinguent `ref.rs` et `before` (lot 26) de `shared.rs` et `after` (essai retenu). Les [empreintes finales](images.sha256) identifient le DCP et le bitstream de cette exécution. Depuis le répertoire parent, `python3 check.py selection DOSSIER_AREA` les vérifie avec les rapports locaux.

## Rejeu local

Le [script de validation](verify.sh) attend le répertoire local du lot 26 et ses profils. Il compare le profil serveur et les quatre profils client, puis lance la [simulation](replay.py). Les commandes suivantes utilisent Rust, Yosys, Icarus et Vivado 2026.1 depuis la racine du dépôt. Les sorties de synthèse, clés et bitstreams restent hors du dépôt.

```bash
set -eu
root=$PWD
study="$root/docs/reports/slices-20261231"
ref="$root/out/store-9cac43f/build"
work=$(mktemp -d "$root/out/select-area.XXXXXXXX")
export CARGO_TARGET_DIR="$work/build"
cargo build --release --locked -p ntp_fpga --bin top_gen --bin formal_gen
cargo test --release --locked -p ntp_fpga -- --include-ignored
bash tools/formal/selection_metadata.sh "$CARGO_TARGET_DIR/release/formal_gen"
bash "$study/selection/verify.sh" "$CARGO_TARGET_DIR/release/top_gen" "$ref" "$work/profiles"
cd "$work"
GLAUCIDE_SERIAL_SYNTH=1 GLAUCIDE_SYNTH_ONLY=1 vivado -mode batch -nojournal -nolog \
    -source "$root/tools/vivado/bringup_debug.tcl" -tclargs "$work/profiles/rtl" "$work/synth" --sfd-latency
cmp "$ref/route/rtl/arty_top_board.v" synth/rtl/arty_top_board.v
python3 "$study/selection/equivalence.py" "$ref/route/rtl/arty_top.v" synth/rtl/arty_top.v proof-sfd
bash "$study/replay.sh" "$work/synth/post_synth.dcp" "$work/area" area
```

Avec le répertoire du placement area initial dans `initial`, comparer les deux routages localement.

```bash
python3 "$study/compare.py" "$initial" "$work/area"
vivado -mode batch -nojournal -nolog -source "$study/selection/paths.tcl" \
    -tclargs "$initial/route/post_route.dcp" "$work/area/route/post_route.dcp" "$work/banks.csv"
```
