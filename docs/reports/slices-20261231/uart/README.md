# UART SFD · Lecture indexée par mot

**Essai du 31 décembre 2026 écarté pour la surface.** Le circuit complet occupe **264 slices de plus** après routage. Garder [l’UART d’origine](../../../../rtl/hdl/arty_debug_uart.v) avec la capture à décalage. Le [candidat](indexed.patch) reste rejouable hors du RTL de production. Aucun changement de TxHDL, de carte ou d’exporteur.

## Comparaison après routage

| Mesure | [Area initial](../area/metrics.csv) | [Area avec index](metrics.csv) | Écart |
|---|---:|---:|---:|
| Slices | 13 316 | 13 580 | +264 |
| Occupation | 84,01 % | 85,68 % | +1,67 point |
| Slices libres | 2 534 | 2 270 | −264 |
| LUT | 33 504 | 33 107 | −397 |
| FF | 41 759 | 41 750 | −9 |
| BRAM36 / DSP | 54 / 5 | 54 / 5 | 0 / 0 |
| Marge de setup | +1,195 ns | +1,577 ns | +382 ps |
| Marge de hold | +13 ps | +11 ps | −2 ps |
| Groupes de commandes | 1 243 | 1 299 | +56 |

Le seuil indicatif de 13 472 slices laisse 156 slices de marge à l’original. Le candidat le dépasse de 108 slices. Le budget O03 reste inchangé.

La synthèse Vivado 2026.1 a été refaite avec le seul changement de l’UART. Les fichiers générés `arty_top.v` et `arty_top_board.v` correspondent à ceux du lot 26 octet pour octet. Les deux placements utilisent `ExploreArea`, `AltSpreadLogic_high`, l’optimisation physique `Explore` et le routage standard sur `xc7a100tcsg324-1` à 100/50/25 MHz, avec 50 ps d’incertitude de hold. Le résultat vaut pour ces deux routages.

## Répartition physique

Le rapport hiérarchique Vivado attribue à l’UART 891 LUT et 3 533 FF, contre 1 306 LUT et 3 555 FF initialement. Les [sites du candidat](units.csv) et [ceux de la référence](../area/units.csv) montrent que les slices exclusives de l’UART passent de 651 à 678 et les sites partagés avec au moins un autre bloc de 101 à 273. Les colonnes LUT et FF des fichiers par unité comptent uniquement les sites exclusifs.

À l’échelle du circuit, le relevé des primitives par site retrouve l’écart exact. Les sites associant LUT et FF passent de 8 725 à 8 537 (−188), ceux avec FF sans LUT de 2 914 à 3 190 (+276), ceux avec LUT sans FF de 1 608 à 1 789 (+181) et les autres de 69 à 64 (−5). Vivado utilise aussi davantage de multiplexeurs F7 et F8, respectivement 244 et 69 contre 110 et 24. Ces mesures décrivent un placement moins dense. Elles ne permettent pas d’imputer chaque slice supplémentaire au sélecteur de mot.

## Contrôles Vivado

Les 68 419 connexions routables sont routées sans erreur. Les [3 369 traversées CDC](cdc.txt) sont classées sûres. Les neuf traversées supplémentaires relient les horloges synchrones SYS et NET. L’alerte ULMTCS-1 reste présente avec 1 299 groupes de commandes (8,20 %). Les [contrôles finaux](signoff.txt) passent aux coins lent et rapide et avec les délais MII resserrés de 1 ns. Le [vérificateur](../check.py) confirme les 12 avertissements DRC, les 72 avertissements méthodologiques, les neuf chemins de hold et les [huit mesures Gray](gray.tsv). La commande `python3 check.py uart DOSSIER_AREA` depuis le répertoire parent vérifie le placement original de cet essai à partir des [empreintes du DCP et du bitstream](images.sha256).

## Fonctionnement et équivalence

Le profil SFD envoie 32 compteurs puis 45 mots d’état, soit 2 464 bits et 697 octets de texte par ligne. L’UART d’origine décale toute la capture de quatre bits à chaque chiffre hexadécimal. L’essai fige les 77 mots et charge un registre de 32 bits pendant l’espace qui précède chaque mot. Seul ce registre se décale pendant les huit chiffres. L’état reste prélevé un cycle avant les compteurs. Le débit, l’ordre des octets, les fronts TX et les compteurs cumulés font partie du contrat.

- [Comparaison directe](compare.sv) avec le RTL de `5af99c3` sur [neuf scénarios](cycles.txt). Aucune différence sur **103 387 594 cycles**. Le banc compare TX après chaque front montant et l’octet à chaque lancement. Il exige deux lignes complètes après le dernier reset, soit 7 128 octets cumulés sur les neuf cas.
- Sur le profil SFD à 50 MHz et 115 200 bauds, Verilator 5.048 simule les périodes entières de 50 millions de cycles, soit 103 025 680 cycles avec le reset et la fin de la deuxième ligne. Les huit simulations Icarus à quatre états accélèrent l’émission. Elles exercent les trois largeurs utilisées, les resets en cours de ligne, les échéances pendant l’émission et les lignes consécutives. Le cas SFD de période 21 608 enchaîne deux rapports avec le délai minimal.
- [Vérification symbolique](payload.py) avec Yosys 0.66 et Z3. Le script contrôle que les compteurs, le contrôleur et le sérialiseur sont communs aux deux RTL, puis extrait les deux chemins de données. Le premier contrôle prouve leur stabilité pendant l’émission d’un octet sans nouvelle capture. Le second exclut tout écart sur les 697 octets pour des entrées arbitraires de 1 024 bits de compteurs, 1 440 bits d’état et trois bits PHY. Il impose la séquence de capture et de lancement d’une ligne SFD sans reset. Cette preuve locale complète la simulation cycle par cycle. Elle ne couvre pas tous les scénarios de reset ni le circuit après routage.
- Le [banc indépendant](../../../../rtl/hdl/tests/arty_debug_uart_tb.v) reconstruit les bits attendus depuis l’historique des entrées. Le nouveau cas SFD à 45 mots passe avec les deux versions. Les 12 tests de `test_uart_load.py` et le [banc de cadrage série](../../../../rtl/hdl/arty_debug_uart_tb.v) passent.

Les contrôles négatifs sur des copies temporaires détectent un mauvais champ initial, un décalage de trois bits, un mauvais quartet, une inversion du bit faible des compteurs ou de l’état et un déplacement pendant une émission. Le banc de simulation détecte également une sortie TX décalée d’un bit.

## Rejeu local

Pour la vérification seule, lancer `bash docs/reports/slices-20261231/uart/compare.sh` depuis la racine. Le script reconstruit le candidat dans un répertoire temporaire.

Pour reproduire également le routage, utiliser les commandes ci-dessous avec Icarus, Verilator, Yosys, Z3 et Vivado 2026.1 dans le PATH. Les profils et images de travail restent locaux. Les [empreintes](input.sha256) distinguent le fichier d’origine `ref.v` du candidat `indexed.v`.

```bash
set -eu
study="$PWD/docs/reports/slices-20261231"
ref="$PWD/out/store-9cac43f/build"
work=$(mktemp -d "$PWD/out/uart-area.XXXXXXXX")
git show 5af99c3:rtl/hdl/arty_debug_uart.v > "$work/ref.v"
patch -s -o "$work/indexed.v" "$work/ref.v" "$study/uart/indexed.patch"
bash "$study/uart/compare.sh" "$work/indexed.v"
iverilog -g2012 -s arty_debug_uart_tb -o "$work/framing" "$work/indexed.v" rtl/hdl/arty_debug_uart_tb.v
vvp "$work/framing"
(cd "$ref" && sha256sum -c "$study/input.sha256")
mkdir -p "$work/project/rtl" "$work/project/tools"
cp -R constraints "$work/project/"
cp -R tools/ntpperf tools/vivado "$work/project/tools/"
cp -R rtl/hdl "$work/project/rtl/"
cp "$work/indexed.v" "$work/project/rtl/hdl/arty_debug_uart.v"
python3 -m unittest discover -s "$work/project/tools/ntpperf" -p 'test_uart*.py'
cd "$work"
GLAUCIDE_SERIAL_SYNTH=1 GLAUCIDE_SYNTH_ONLY=1 vivado -mode batch -nojournal -nolog \
    -source "$work/project/tools/vivado/bringup_debug.tcl" -tclargs "$ref/profiles/rtl" "$work/synth" --sfd-latency
for f in arty_top.v arty_top_board.v; do cmp "$ref/route/rtl/$f" "synth/rtl/$f"; done
bash "$study/replay.sh" "$work/synth/post_synth.dcp" "$work/area" area
```
