# T01 · Raccourcir la prédiction de T3

31 décembre 2026 · Lot 21 · branche `opt/limiter-timing` · [référence ef82662](../vivado-20261230/README.md)

**Le bitstream SFD du lot 21 passe à 100/50/25 MHz avec 50 ps d’incertitude de hold.** Sa marge globale gagne 1,010 ns en setup et 13 ps en hold par rapport à `ef82662`. La prédiction produit les mêmes dates au même cycle. Les mesures sur carte restent celles de [décembre](../sfd-latency-20261219/README.md).

## Comparaison des routages

Vivado 2026.1 sous Linux cible le même `xc7a100tcsg324-1` avec quatre amonts français, des ports éphémères, 1 024 clés synthétiques et l’instrumentation SFD. Tous les essais utilisent les contraintes du [flot de carte](../../../tools/vivado/bringup_debug.tcl). Le [script de mesure](measure.py) relit les rapports et les chemins extraits des checkpoints, y compris celui du lot 20. Les CSV indiquent les temps en nanosecondes.

| Profil | LUT | FF | Slices | WNS | WHS | Setup FCS → T3 | Hold minimal de `rm_chan` |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Lot 20](baseline.csv) | 34 379 | 41 794 | 14 002 | +0,107 ns | +4 ps | +0,107 ns | +4 ps |
| [Lot 21 par défaut](default.csv) | 34 429 | 41 793 | 13 899 | +1,117 ns | +17 ps | +1,546 ns | +67 ps |
| [Lot 21 Explore](explore.csv) | 34 429 | 41 793 | 13 899 | +1,117 ns | +17 ps | +1,543 ns | +67 ps |
| [Lot 21 AltSpreadLogic_high](spread.csv) | 34 437 | 41 787 | 13 250 | +1,241 ns | +11 ps | +2,024 ns | +90 ps |

Le placement par défaut occupe **87,69 % des slices**. Le bilan par rapport au lot 20 est de 50 LUT de plus, un registre et 103 slices de moins, à 54 BRAM et cinq DSP constants. Le bloc `lat` passe de 88 à 106 LUT et conserve 20 registres et un DSP. L’occupation en slices dépend aussi du regroupement réalisé par Vivado. Par rapport au [diagnostic SFD de départ](../vivado-20261230/README.md#comparaison-des-placements-routages), le lot 21 ajoute 2 639 LUT, 1 683 FF et 515 slices. La ROM des clés du diagnostic de départ diffère.

Sur le routage par défaut, Vivado confirme les 67 164 connexions, sans erreur, et 127 488 points de contrôle de setup et de hold sans violation. TNS et THS sont nuls. La marge de largeur d’impulsion minimale est de +3 ns. Le chemin de setup le plus contraint est maintenant à 100 MHz, de `clock/acc[33]` à `tx_path/store/expire` (8,632 ns). Le hold minimal est dans le débogage UART à 50 MHz, au bit 927 de `remaining`.

### Chemin de prédiction

| Départ vers T3[61] | Logique | Routage | Délai total | Niveaux | CARRY4 | DSP |
|---|---:|---:|---:|---:|---:|---:|
| Lot 20, état FCS[2] | 11,801 ns | 7,995 ns | 19,796 ns | 33 | 24 | 1 |
| Lot 21 par défaut, état FCS[0] | 11,085 ns | 7,290 ns | 18,375 ns | 24 | 18 | 1 |

La marge gagne 1,439 ns sur le chemin FCS → T3. Le délai des données baisse de 1,421 ns. L’écart entre ces deux gains tient aux conditions d’horloge et de capture. Depuis le seul compteur `lat/remaining`, la marge passe de +2,072 à +7,911 ns. Cette deuxième mesure manquerait le chemin depuis FCS. Le [script de diagnostic](../vivado-20261230/paths.tcl) couvre les 64 entrées D de T3 pour chaque groupe de départs et les 195 entrées de métadonnées accessibles depuis `tail`. Le bit 64 limite encore le hold de ce canal sur le placement par défaut.

### Sensibilité au placement et traversées

Le [second flot](placement.tcl) repart du checkpoint de synthèse du lot 21, réapplique les 50 ps et conserve `phys_opt_design -directive Explore` et le routage standard. Avec `place_design -directive Explore`, l’empreinte de fin de placement est la même que par défaut (`120d02f51`). Le routage change et la marge de T3 varie de 3 ps. Ces deux exécutions ne suffisent donc pas à établir la robustesse à un changement de placement.

Avec `AltSpreadLogic_high`, l’empreinte de placement passe à `d976b730`. Vivado route 67 171 connexions sur 67 171. Le setup gagne 124 ps et le hold perd 6 ps par rapport au placement par défaut. Les 13 250 slices occupent 83,60 % de la cible. Le chemin de setup le plus contraint part désormais de `ef_chan/tail_v_reg_inv` et arrive à T3[61] en 18,629 ns. Le départ FCS seul donnerait +2,024 ns au lieu de +1,241 ns. Le hold minimal se situe au bit 56 de `v6m_chan`. Sur `rm_chan`, le pire chemin passe au bit 128. Le skew maximal atteint 1,227 ns. Les trois liaisons de reset conservent au moins +121 ps en hold. Les 3 361 points de traversée sont classés sûrs.

Les deux variantes supplémentaires restent des essais sur checkpoint. Le flot par défaut garde la meilleure marge de hold observée et reste celui du bitstream. Ces résultats ne préjugent pas du placement avec une autre ROM de clés.

Sur le placement par défaut, Vivado classe 3 360 points sur 3 360 comme sûrs. Les onze groupes mesurés après routage ont un skew maximal de 1,356 ns sur les données RX, contre 1,070 ns au lot 20. Le pointeur de commit avec sa requête atteint 1,003 ns et la phase TX avec son SFD 1,347 ns. La limite de 10 ns sert uniquement au diagnostic après routage. La capture cohérente, l’annulation après arrêt TX et le comportement pendant un reset restent à justifier.

Les trois PDRC-190 concernent la liaison `pending[1] → local_reset[0]` du [reset local](../../../rtl/hdl/arty_reset.v), entre deux slices. Les marges de hold sont respectivement de +157, +173 et +201 ps pour le verrouillage, RX et TX. Ces valeurs concernent les chemins synchrones. Elles ne suffisent pas à établir la fiabilité des synchroniseurs. Le rapport de méthodologie compte aussi 57 SYNTH-6, quatre SYNTH-10 et trois TIMING-28.

Les contrôles du bitstream gardent douze avertissements, dont un CFGBVS-1, trois DPIP-1, trois DPOP-1 et cinq DPOP-2. Aucun point interne sans contrainte n’est signalé. Les exceptions concernent notamment MDIO, MDC, le reset du PHY et la sortie UART. Une horloge est définie sur `eth_ref_clk`. Les six paires ignorées correspondent à des chemins inexistants. [T01 et T02](../../COMPLETION.md) restent ouverts pour la justification des exceptions, des entrées-sorties, des coins de fonctionnement, des avertissements et des traversées.

## Modification du calcul

Le calcul déduisait d’abord les cycles nécessaires à la préparation de la réponse, puis convertissait l’attente résiduelle en fraction NTP. La [nouvelle conversion](../../../rtl/src/tx_schedule.rs#L79) commence la multiplication dès que le compteur et la longueur de trame sont disponibles. La correction de durée et l’arrondi se calculent en parallèle. Le registre de T3, la position du SFD, les confirmations et la cadence des trames restent au même cycle.

Pour un compteur `L`, une longueur `B` et un coût de préparation `W` de 40, 45, 170 ou 175 cycles, les deux expressions suivantes donnent la même correction. La durée supplémentaire `H` vaut 96 cycles si une trame se termine sur ce front, zéro sinon. Le coefficient `S` vaut 10 995.

```text
R = L + 4 × B
Q = min(65535, R + H)
ancien = (max(0, Q − W) × S + 64) >> 7

nouveau = 0                                      si Q ≤ W
          (65535 × S + 64 − W × S) >> 7          si R + H > 65535
          (R × S + (H × S + 64 − W × S)) >> 7    sinon
```

Le produit maximal avant saturation vaut `327675 × 10995` et tient sur 32 bits. Le terme entre parenthèses peut être négatif. L’addition dans `U<32>` reconstitue la valeur positive modulo 2³² avant le décalage. L’ancien calcul de l’attente reste observable par le banc de preuve. La mise à jour du compteur et la détection des fronts restent inchangées.

## Équivalence et contrôles négatifs

La [comparaison des profils](compare.py) vérifie les empreintes des [anciens](../kod-policy-20261230/profiles.csv) et des [nouveaux fichiers](profiles.csv). Les deux tops mono-horloge sont identiques. Dans les trois tops scindés, seul le module `arty_top_core_lat` change. Ses ports, registres, transitions, resets, calcul de l’attente et addition finale restent identiques. Les trois instances de ce module sont identiques entre elles.

Le [contrôle SAT](check.py) confronte deux exemplaires du module généré. Il libère les compteurs et les longueurs sur 16 bits et vérifie que le multiplicateur reçoit bien `R`. À somme brute, présence de trame, route et signature égales, les sorties doivent être identiques. La définition exacte du produit est vérifiée avant de le remplacer par une valeur libre partagée. Cette substitution conserve toutes les valeurs possibles du produit réel.

Le [banc Icarus](exact.sv) rétablit le multiplicateur réel. Il parcourt les 65 536 sommes sans trame et les 327 672 sommes avec trame pour chacune des quatre combinaisons famille et signature. La comparaison porte sur les 64 bits de la latence, le compteur saturé et l’attente. Les [1 572 832 classes](exact.csv) concordent avec la formule du lot 20. Les [contrôles négatifs](check.txt) détectent une dépendance indue à la longueur pour une même classe, un changement d’échelle, une unité d’arrondi en moins, une saturation erronée et la suppression du contrôle de l’inactivité.

Le [contrat des fronts MII](../tx-latency-20261230/clock/README.md) passe par induction et les cinq témoins du contrat et celui du RTL sont atteints. Les sept mutations historiques sont rejetées. La mutation de débordement cible désormais explicitement le compteur car la saturation intervient aussi dans la conversion. L’écart numérique maximal de 60 unités de fraction NTP par rapport au temps idéal est inchangé. L’égalité avec la formule du lot 20 ne mesure pas l’erreur physique au PHY.

## Régressions sur MII simulé

Les 1 085 tests Rust ordinaires, dont 149 sur `top_split32`, et le test long à 500 ppm passent. Le total est de **1 086 succès Rust et 226 succès Python**. Les deux passages de la [matrice RFC](../rfc-20261230/README.md) donnent 307 succès chacun, inclus dans la suite. Les contrôles Icarus du filtre et de la sélection couvrent respectivement 1 100 événements et 432 résultats, dont 324 utilisables. Après le formatage Rust, une nouvelle génération des cinq profils donne des fichiers Verilog identiques à ceux des essais et du routage avant instrumentation.

Le rejeu du profil compact retrouve les valeurs des tableaux de référence, y compris les annulations et les horodatages des réponses classiques et signées.

| Contrôle | Observation |
|---|---|
| [Latence de T1 et T3](../tx-launch-20261230/latency.csv) | Quatre tests, 116 mesures et 52 lignes de synthèse identiques. |
| [36 scénarios de pauses TX](../tx-accuracy-20261230/repeated/README.md) | 305 réponses sur 360 confirmées, écart maximal au SFD de 94,995 ns. Les 55 autres sont retirées. |
| [Mode classique ou entrelacé](../tx-accuracy-20261230/mode/README.md) | 80 cas identiques et 48 traces altérées rejetées. |
| [Saut d’une seconde autour du SFD](../tx-accuracy-20261230/jump/README.md) | 24 sauts, 16 annulations et huit captures conservées. Les 96 traces altérées sont rejetées. |
| [Charge mixte](../network-20261230/mix/frames.csv) | Les 368 lignes, dont 22 RATE, restent identiques. Le délai NTP maximal simulé vaut 123,059 µs. |
| [Canaux du profil scindé](../../../tools/mixed/check_arty_channels.py) | 32 codecs de métadonnées validés et deux comparaisons de 3 388 et 1 104 demi-octets aux mêmes cycles. |

Le RTT, l’écart de T3 à l’émission et le délai combinatoire du FPGA sont trois mesures distinctes. La modification réduit le dernier. Elle préserve les délais simulés sur le fil. Aucune charge n’a été envoyée sur le réseau et aucune carte n’a été programmée.

## Rejeu

Depuis la racine du dépôt, avec les outils locaux du projet, Icarus, Yosys, SymbiYosys et Z3. Utiliser Vivado 2026.1 pour la partie physique. Conserver les sorties dans `out/`. L’option de comparaison à la référence attend un répertoire contenant les cinq profils produits à `ef82662` par le même générateur, avant instrumentation SFD.

```bash
set -euo pipefail
export PYTHONPATH="$PWD" CARGO_BUILD_JOBS=2
root="$PWD"
r=docs/reports
d="$r/t3-path-20261231"
mkdir -p out
w=$(mktemp -d "$root/out/t3-path.XXXXXX")
cargo test --release --offline --locked -p ntp_fpga --no-fail-fast >"$w/all.log" 2>&1
cargo test --release --offline --locked -p ntp_fpga --test clock_disc -- --ignored >"$w/long.log" 2>&1
python3 "$r/inventory-20261230/inventory.py" --candidate "$w/all.log" "$w/long.log"
cargo build --offline --locked --release -p ntp_fpga --bin top_gen
exe="${CARGO_TARGET_DIR:-target}/release/top_gen"
python3 "$r/tx-expiry-20261230/profiles.py" "$exe" "$w/profiles" > "$w/profiles.csv"
diff -u "$d/profiles.csv" "$w/profiles.csv"
if test -n "${REFERENCE_PROFILES:-}"
then
  python3 "$d/compare.py" "$REFERENCE_PROFILES" "$w/profiles"
fi
v="$w/profiles/rtl/arty_top.v"
python3 "$d/check.py" "$v" | diff -u "$d/check.txt" -
c="$r/tx-latency-20261230/clock"
bash "$c/run.sh" "$v" "$w/clock"
diff -u "$c/conversion.csv" "$w/clock/conversion.csv"
python3 "$c/mutate.py" "$w/clock" | diff -u "$c/mutations.txt" -
a="$r/tx-accuracy-20261230"
mkdir -p "$w"/{repeated,mode,jump}
python3 "$a/repeated/accuracy.py" "$v" "$w/repeated" | diff -u "$a/repeated/accuracy.csv" -
diff -u "$a/repeated/changes.csv" "$w/repeated/changes.csv"
python3 "$a/mode/mode.py" "$v" "$w/mode" | diff -u "$a/mode/results.csv" -
python3 "$a/mode/controls.py" "$w/mode"
python3 "$a/jump/probe.py" "$v" "$w/jump" | diff -u "$a/jump/results.csv" -
python3 "$a/jump/controls.py" "$w/jump"
mix="$r/network-20261230/mix"
python3 "$mix/traffic.py" "$v" "$w/mix" --distinct-kod | diff -u "$r/kod-20261230/mix.csv" -
diff -u "$mix/frames.csv" "$w/mix/frames.csv"
bash "$r/tx-guard-20261230/latency.sh" 2>&1 | python3 "$r/tx-latency-20261230/latency.py" | diff -u "$r/tx-launch-20261230/latency.csv" -
```

À la suite de ces commandes, les trois routages partagent le même checkpoint de synthèse. Les deux variantes supplémentaires produisent uniquement des checkpoints et des rapports. Les mesures de skew interviennent après routage. Aucune commande ne programme la carte.

```bash
d="$root/docs/reports/t3-path-20261231"
paths="$root/docs/reports/vivado-20261230/paths.tcl"
cd "$w"
vivado -mode batch -source "$root/docs/reports/cdc-20261230/route.tcl" \
  -tclargs "$w/profiles/rtl" "$w/route" --sfd-latency
vivado -mode batch -source "$paths" -tclargs "$w/route/post_route.dcp" "$w/paths"
python3 "$d/measure.py" "$w/route" "$w/paths" > default.csv
vivado -mode batch -source "$d/placement.tcl" -tclargs "$w/route/post_synth.dcp" "$w/other" Explore
vivado -mode batch -source "$paths" -tclargs "$w/other/post_route.dcp" "$w/review"
python3 "$d/measure.py" "$w/other" "$w/review" > explore.csv
vivado -mode batch -source "$d/placement.tcl" -tclargs "$w/route/post_synth.dcp" "$w/spread" AltSpreadLogic_high
vivado -mode batch -source "$paths" -tclargs "$w/spread/post_route.dcp" "$w/audit"
python3 "$d/measure.py" "$w/spread" "$w/audit" > spread.csv
if test -n "${REFERENCE_ROUTE:-}"
then
  vivado -mode batch -source "$paths" -tclargs "$REFERENCE_ROUTE/post_route.dcp" "$w/baseline"
  python3 "$d/measure.py" "$REFERENCE_ROUTE" "$w/baseline" > baseline.csv
fi
```

Pour la mesure historique, `REFERENCE_ROUTE` désigne le chemin absolu du répertoire de [routage du lot 20](../vivado-20261230/README.md#rejeu-et-traçabilité) contenant le checkpoint et ses rapports. Les empreintes SHA-256 ci-dessous identifient les fichiers de cette exécution. Le bitstream est conservé hors Git et contient uniquement des clés synthétiques de test. Ne pas le déployer.

| Fichier | SHA-256 |
|---|---|
| `profiles/rtl/arty_top.v` | `4c1691985496f801bf43dbfb66a284b28d93bc2f584a6d4cbcfedb026e7c23b1` |
| `route/rtl/arty_top.v` | `2f15de354c1cb7a211fba943247f754c343f25f88c4a9bbb0dadc85acdd480a1` |
| `route/rtl/arty_top_board.v` | `7079242fe1f65cdd50bf12e7d88c5ba4d44fc17d0ba91472d34f86b3c9e00f48` |
| `route/arty_ntp_load.bit` | `16f779bcb84e260d4b728407d138869982a06a883f186c6ff4e290a36ab4b482` |
