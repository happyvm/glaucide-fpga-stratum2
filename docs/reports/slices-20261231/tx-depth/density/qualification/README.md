# Validation hors carte de la référence à deux entrées avec `floor39`

**Décision du 31 décembre 2026.** Garder `floor39` pour la surface locale. Les 1 088 tests du projet passent et les 43 500 bancs de co-simulation retrouvent les résultats attendus. Deux des 50 cibles formelles échouent comme lors de la campagne précédente. P02 reste ouvert.

## Périmètre

Branche `opt/limiter-timing`, base `5af99c3` avec les modifications locales de sélection et les ports UDP complets. Les douze files TX conservent leurs deux entrées. Les [cinq profils régénérés](profiles.csv) sont identiques octet pour octet à ceux de la sélection partagée. Le profil mixte `rtl` correspond à `after/arty_top.v` dans le [manifeste de la synthèse](../../../selection/input.sha256). Le Verilog SFD instrumenté et le point de contrôle après synthèse ont également été vérifiés contre ce manifeste.

`floor39` agit après la synthèse. La co-simulation et les preuves logiques portent sur les modules générés. Les [contrôles physiques](../README.md) portent sur le placement routé et son image. Nouvelle vérification des empreintes, du routage et des rapports de timing existants, sans nouvelle implémentation Vivado, sans simulation temporelle après routage et sans accès à la carte.

## Tests Rust

Les [1 088 tests de `ntp_fpga`](rust.csv) passent. Le lancement ordinaire compte 1 087 succès dont 149 sur `top_split32`. Le test long à ±500 ppm, ignoré par défaut, passe séparément. Le rapprochement des noms avec les sources confirme l’inventaire complet.

En complément, les tests des autres bibliothèques du workspace passent également, avec 78 succès pour `txhdl`, 12 pour `txhdl_macros` et 265 pour `txhdl_parts`. Le total des tests exécutables du workspace est de **1 443 succès**. Deux exemples de documentation TxHDL portent explicitement la balise `ignore`. En forçant leur exécution, les macros `config!` dans `lib/src/comp.rs:1350` et `regmap!` dans `lib/macros/regmap.rs:5` sont hors portée. Ces deux exemples échouent à la compilation et ne figurent pas dans les 1 443 succès. TxHDL reste inchangé.

## Co-simulation Rust/Verilog

Le [bilan des 53 suites](suites.csv) est identique à celui de la [campagne précédente](../../../ports17/qualification/suites.csv). Le pilote a rejoué l’inventaire complet dans un répertoire neuf. Le [contrôle final](../../../../../../tools/cosim/qualify.py) a rapproché les noms des tests, les exécutables, les empreintes des outils et les preuves de comparaison. Les [exceptions à vide](../../../../../../tools/cosim/idle.csv) et la [liste des compilations](../../../../../../tools/cosim/compile.csv) sont inchangées.

| Classe | Tests | Résultat |
|---|---:|---|
| `PASS` | 1 005 | 42 983 bancs strictement identiques |
| `PASS_IDLE_READY` | 6 | 517 bancs avec un écart connu sur `bytes_ready` lorsque `bytes_valid=0`. Les transferts concordent. |
| `COMPILE_ONLY` | 21 | 29 modules compilés, sans comparaison comportementale |
| `HOST_ONLY` | 55 | Tests logiciels et de génération |
| `IGNORED` | 1 | Horloge à ±500 ppm, rejouée séparément |

Le [banc long](../../../ports17/qualification/clock.py) vérifie séparément la progression de l’heure Rust puis compare `time_rw` et `stepped` à chaque cycle sous Icarus. Les [deux traces](clock.csv) concordent sur 100 000 001 échantillons par signe, soit 200 000 002 hors du total des 43 500 bancs. Les 20 tests Python du pilote formel et les 14 du pilote de co-simulation passent également.

## Preuves locales

Le [relevé des 50 cibles](units.csv) est identique au [relevé antérieur](../../../ports17/qualification/units.csv). Les 48 réussites comprennent 23 inductions SMT, 23 preuves PDR, le contrôle du CRC et la vérification bornée du chemin TX à 13 pas avec reset des deux domaines. Cette dernière ne permet aucune conclusion au-delà des 13 pas. Les sept campagnes de couverture à profondeur 24 passent. Les deux verdicts PDR négatifs ont fait échouer le lot complémentaire et restent visibles dans le relevé.

Les preuves par induction du sélecteur passent sur les profils natif, clair, mixte, métadonnées complètes et SFD. Les deux comparaisons du sélecteur avec et sans pauses concordent sur 1 288 856 cycles. Les dix contrôles de chemins, le commit, les files, les traversées d’horloge, la réservation, la progression, le stockage TX et la reprise PANIC passent. Les contrôles des crédits, du transfert des mots et de fin de trame ont aussi été relancés. Le vérificateur de contrats signale 18 avertissements et zéro erreur. Les 32 codecs passent sur les profils clair, mixte et SFD.

Les simulations MII reproduisent les tableaux attendus pour les sauts, les doublons, les trames mixtes, les limites et les réponses entrelacées. Ces simulations utilisent des modèles locaux. Elles ne mesurent ni la latence ni la précision sur l’Arty.

## Propriétés du routeur et du client

Les contre-exemples de la [campagne précédente](../../../ports17/qualification/README.md) se reproduisent. Les témoins ABC ont été convertis avec `yosys-witness` puis rejoués dans Yosys sur le modèle de chaque unité. Le numéro de pas peut varier selon le témoin.

- **Routeur de réponses, pas 1.** Quand le suivi est actif avec zéro crédit, l’entrée libre de fin de trame est à 1. Le calcul sur huit bits produit 255. Deux [assertions du routeur](../../../../../../rtl/src/ntp_reply_route32.rs#L116) échouent. Dans le [banc sous contrat](../../../../tx-admission-20261230/proof/README.md), les 38 assertions passent sous quatre hypothèses et les 14 objectifs de couverture sont atteints. Reste à démontrer dans le circuit complet qu’une fin sans crédit est impossible, même au reset et lors d’un abandon.
- **Client NTP, pas 65.** Dans le [client isolé](../../../../../../rtl/src/ntp_client32.rs#L1411), après une décision autorisée, la base de temps recule et le paramètre de sondage varie. Au moment de la demande de résolution IPv6, le compteur du groupe vaut 6 pour un délai requis de 8 388 608 unités. La propriété de temporisation RATE échoue. Le [top multihorloge](../../../../../../rtl/src/top_split32.rs#L127) active le suivi d’époque. Il reste à vérifier le trajet de la décision à l’émission dans cette configuration, à temps régulier puis avec un saut signalé.

**Suivi P02.** Le [rejeu avec les connexions et la configuration du top](../../../../p02-top-20261231/README.md) exclut les deux contre-exemples pour ce profil. Les verdicts unitaires ci-dessus restent inchangés. La vérification de bout en bout reste ouverte.

## Rejeu

Les campagnes utilisent Rust 1.100.1, Icarus Verilog 13.0, Yosys 0.66, SymbiYosys 0.72 et Z3 4.13.3. Les sources TxHDL sont à la révision `cacb2413`. Les fichiers de simulation, journaux bruts, traces et images restent dans un répertoire privé.

Depuis la racine du dépôt, utiliser le [rejeu hors carte](../../../ports17/qualification/README.md#rejeu-hors-carte) avec les sources actuelles et un répertoire neuf. Pour cette campagne, le pilote standard utilise 15 tâches et aucun fichier de verdict antérieur. Les deux modes Cargo complémentaires ci-dessous couvrent le reste du workspace. Le second force également les blocs de documentation explicitement ignorés.

```bash
cargo test --release --offline --locked --workspace --exclude ntp_fpga --no-fail-fast
cargo test --release --offline --locked --workspace --exclude ntp_fpga --no-fail-fast -- --include-ignored
```

Le [relevé unitaire](units.py) lit les configurations SBY, les journaux et les verdicts de chaque tâche et compare la liste des cibles au générateur. Après les quatre lots de preuves, exécuter `python3 "$report/units.py" "$work" > "$work/units.csv"` avec `report` pointant sur ce dossier. Le programme écrit aussi les échecs et renvoie un code non nul si une cible échoue.

Les [contrôles du sélecteur](../../../selection/verify.sh) partent du lot 26. Les [preuves du top](../../../../qualification-20261231/proofs.sh), les [dix contrôles de chemins](../../../../offline-20261231/paths.sh) et le [stockage TX](../../../../store-20261231/run.sh) utilisent les profils régénérés et, pour le stockage, le Verilog SFD identifié ci-dessus. La liste des autres bancs locaux suit [le pilote hors carte](../../../../../../tools/qualify-local.sh). Son exécution intégrale par défaut demanderait une nouvelle implémentation et comparerait les empreintes des anciens profils.
