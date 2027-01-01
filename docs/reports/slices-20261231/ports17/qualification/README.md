# O02 · Rejeu Rust/Verilog et preuves locales du 31 décembre 2026

**Archive antérieure au retrait de la variante.** Les [contrôles après retrait](../README.md#contrôles-après-retrait) portent sur les profils à ports complets.

Campagne locale sur `opt/limiter-timing`, base `5af99c3` avec les changements O02 du répertoire de travail. Les [empreintes du comparatif](../input.sha256) distinguent les profils. Aucun accès à la carte, aucun trafic réseau, aucune nouvelle implémentation Vivado. Les simulations MII utilisent des modèles locaux.

## Co-simulation Rust/Verilog

**Aucun nouvel écart sur les 43 500 bancs du pilote standard.** Les 1 088 tests Rust passent, dont 149 dans `top_split32` et le test long lancé séparément. Le [bilan des 53 suites](suites.csv) est identique à [celui du lot 25](../../../retry-20261231/suites.csv). Le pilote a travaillé dans un répertoire neuf sans importer de verdicts antérieurs. [Le contrôle final](../../../../../tools/cosim/qualify.py) a rapproché les journaux des sources, de l’inventaire Cargo et des empreintes.

| Classe du pilote | Tests | Vérification réalisée |
|---|---:|---|
| `PASS` | 1 005 | 42 983 bancs strictement identiques |
| `PASS_IDLE_READY` | 6 | 517 bancs de CRC et de flux. Seul `bytes_ready` diffère quand `bytes_valid=0`. La comparaison des transferts passe et la [liste des exceptions](../../../../../tools/cosim/idle.csv) reste inchangée. |
| `COMPILE_ONLY` | 21 | 29 modules Verilog compilés, sans comparaison comportementale |
| `HOST_ONLY` | 55 | Tests logiciels et de génération, sans circuit à simuler |
| `IGNORED` | 1 | Dérive à ±500 ppm, vérifiée séparément dans les deux moteurs |

Le [banc complémentaire](clock.py) instrumente une copie temporaire du [test d’horloge](../../../../../rtl/tests/clock_disc.rs#L290). Chaque valeur Rust doit suivre la progression annoncée par la [trace à pas constant](clock.csv). Icarus vérifie ensuite `time_rw` et `stepped` à chaque cycle sur le Verilog du même module. Les deux signes donnent chacun 100 000 001 échantillons identiques, soit **200 000 002** au total. Ce complément est exclu des 43 500 bancs.

La campagne couvre l’inventaire complet du dépôt. Les 1 011 cas comparés par le pilote et le test long portent sur les stimuli des bancs. La preuve de toutes les séquences possibles reste distincte.

## Preuves unitaires

Le [relevé par cible](units.csv) couvre les 50 sélecteurs de [formal_gen](../../../../../rtl/src/bin/formal_gen.rs). **48 passent et 2 échouent.** Un sélecteur peut contenir plusieurs assertions. Ce total ne mesure ni la couverture de toutes les propriétés P02 ni celle du système assemblé.

| Méthode | Résultat et portée |
|---|---|
| Induction SMT | 23 succès. `selection` suppose les identifiants et le nombre d’amonts fixes. Le serveur en clair est vérifié pour des contenus initiaux quelconques de la RAM de quotas. |
| ABC PDR | 23 succès et 2 échecs. Aucune borne de profondeur pour les succès. Le contrôle `ipv4_hdr_equiv` passe par PDR sur le même Verilog que la tentative SMT interrompue à la limite de 600 s. |
| Vérification bornée | `tx_path` passe à profondeur 13 avec reset des deux domaines. Aucune conclusion au-delà de cette borne. |
| SAT sur le CRC | `crc_word32` passe le reset et les quatre longueurs utiles du mot. Le [banc](../../../crc-word32-20261230/README.md) détecte la modification volontaire. |

La dernière colonne du CSV indique les campagnes `cover` réussies à profondeur 24. Les alias `csum32` et `udp_rx32` ont leur propre exécution. Les preuves ciblées sur le top et les comparaisons MII sont comptabilisées séparément.

### Routage des réponses

Le témoin PDR de `ntp_reply_route` échoue à l’étape 1. SMTBMC reproduit les deux échecs à profondeur 4. Au départ, le suivi est actif et le compteur vide. L’entrée libre `finished` vaut 1 sans admission. La soustraction sur huit bits produit 255. Les assertions des [lignes 116 et 117](../../../../../rtl/src/ntp_reply_route32.rs#L116) rejettent la fin sans crédit et le débordement.

Dans le [top scindé](../../../../../rtl/src/top_split32.rs#L583), la fin provient du FCS et les admissions des producteurs. Le [banc du routeur](../../../tx-admission-20261230/proof/README.md) passe ses 38 assertions sous quatre hypothèses et atteint les 14 objectifs de couverture. Les contrôles des [accords](../../../tx-admission-20261230/credits/README.md), des [transferts](../../../tx-admission-20261230/flow/README.md) et des [étages terminaux](../../../tx-admission-20261230/tails/README.md) passent. La [composition arithmétique](../../../tx-admission-20261230/balance/README.md) exclut le retrait à vide et borne la dette à 27 sous les contrats locaux. P02 doit encore justifier dans le circuit assemblé les hypothèses reliant ces contrats, notamment la correspondance des longueurs et des fins avec les mots réellement émis.

### Temporisation RATE

Deux passages PDR de `ntp_client` donnent des témoins aux étapes 112 et 69. Ces nombres dépendent du témoin choisi par le solveur. Le rejeu Yosys identifie [l’assertion de temporisation collective](../../../../../rtl/src/ntp_client32.rs#L1411). Après une décision autorisée, la base de temps recule et le délai écoulé repasse sous le seuil lors de la demande de résolution IPv6. La configuration des amonts et le sondage sont également libres. Une recherche bornée à dix étapes passe et manque ce cas.

[Le module isolé](../../../../../rtl/src/ntp_client32.rs#L289) utilise `TAGGED=false`. [Le profil scindé](../../../../../rtl/src/top_split32.rs#L127) utilise `TAGGED=true` avec suivi des changements d’époque. P02 doit relier le contrôle à cette configuration et rejouer la transition du planificateur jusqu’à l’émission, avec temps régulier puis saut signalé. Les deux traces concernent des modules communs aux variantes. Elles ne démontrent ni une régression introduite par le stockage sur 17 bits ni l’absence d’erreur dans le top.

## Vérifications sur les profils générés

Les simulations Rust utilisaient les ports complets. La compression expérimentale intervenait dans `top_gen`. Les vérifications suivantes portaient directement sur le Verilog produit.

- Les [preuves locales du top](../../../qualification-20261231/proofs.sh) passent sur les deux familles de profils, notamment la réservation, le commit, les files et les traversées d’horloge. Les dix contrôles de [chemins](../../../offline-20261231/paths.sh) passent sur chaque variante mixte. Les contrôles de redémarrage, d’horodatage, de sérialisation et d’alarme passent également.
- Les [contrôles de progression](../../../retry-20261231/README.md) et du [stockage TX](../../../store-20261231/run.sh) passent sur la référence et le candidat. Les tables de budget et de pause sont identiques aux références. Les vérifications du profil SFD utilisent les Verilog locaux associés aux placements précédents.
- Dans l’essai à 17 bits, les 32 codecs passent en clair, en mixte et en SFD. Les preuves des producteurs, de la réception et des 33 files passent sur les profils en clair et mixte. Le [comparateur MII](../../../../../tools/mixed/check_arty_channels.py) confirme 3 388 puis 1 104 quartets identiques aux mêmes cycles. Les simulations MII du profil de référence reproduisent les tableaux attendus.
- Les [307 résultats RFC](../../../rfc-20261230/README.md) ont été rejoués après détection d’une empreinte périmée. Seule l’empreinte des sources a changé. Les six suites Python du pilote et les cinq tests de la matrice passent.

## Rejeu hors carte

La campagne utilise Icarus Verilog 13, Yosys 0.66, SymbiYosys 0.72 et Z3 4.13.3. Depuis la racine du dépôt, avec les dépendances Cargo disponibles hors ligne, utiliser un répertoire neuf et laisser `GLAUCIDE_COSIM_DIR` non défini. Les commandes suivantes couvrent la co-simulation et les preuves unitaires.

```bash
set -euo pipefail
mkdir -p out
work=$(mktemp -d "$PWD/out/o02.XXXXXXXX")
report=$PWD/docs/reports/slices-20261231/ports17/qualification
offline=$PWD/docs/reports/offline-20261231
export CARGO_NET_OFFLINE=true CARGO_PROFILE_RELEASE_OPT_LEVEL=1 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=256
export GLAUCIDE_COSIM_OUTPUT="$work/replay" COSIM_TOOL_TARGET_DIR="$work/fst"
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden${PYTHONPATH:+:$PYTHONPATH}"
unset PYTHONOPTIMIZE GLAUCIDE_COSIM_DIR
cargo build --release --offline --locked -p ntp_fpga --bin formal_gen --bin top_gen
gen=$(realpath "${CARGO_TARGET_DIR:-target}/release/formal_gen")
test_args=(--release --offline --locked -p ntp_fpga)
cargo test "${test_args[@]}" --no-run --message-format=json > "$work/tests.jsonl"
cargo test "${test_args[@]}" --no-fail-fast > "$work/all.log" 2>&1
cargo test "${test_args[@]}" --test clock_disc -- --ignored > "$work/long.log" 2>&1
bash tools/cosim/run.sh --inventory "$work/tests.jsonl" --jobs 14 --timeout 7200
python3 tools/cosim/qualify.py --inventory "$work/tests.jsonl" \
    --fst2tb "$COSIM_TOOL_TARGET_DIR/release/fst2tb" --ordinary "$work/all.log" \
    --long "$work/long.log" --output "$work/qualified" "$work"/replay/full.*/results.csv
python3 "$report/clock.py" "$work/tests.jsonl" "$work/long-clock"
for name in induction transport server; do
    bash "$offline/$name.sh" "$gen" "$work/$name"
done
bash "$report/units.sh" "$gen" "$work/extra-units"
```

La dernière commande [units.sh](units.sh) termine en erreur si une cible échoue. Les deux lignes `CHECK` correspondent ici à des verdicts `FAIL` de PDR. Pour identifier les assertions du témoin, utiliser ce bloc dans le même shell après l’échec.

```bash
for name in ntp_reply_route ntp_client; do
    (
        cd "$work/extra-units/$name/$name"
        yosys-witness aiw2yw engine_0/trace.aiw model/design_aiger.ywa engine_0/replay.yw
        yosys -Q -T -p 'read_rtlil model/design_prep.il; sim -r engine_0/replay.yw -vcd replay.vcd'
    )
done
```

Les étapes du [pilote du projet](../../../../../tools/qualify-local.sh) ont été lancées par groupes. Les commandes ci-dessus restent utilisables pour les tests Rust, la co-simulation et les preuves unitaires sur les sources actuelles. La génération du candidat à 17 bits a été retirée. Le lancement intégral du pilote par défaut relancerait une implémentation.
