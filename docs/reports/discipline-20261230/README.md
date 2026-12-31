# D02 — Pertes, discipline et horodatages pendant un saut

**Le neuvième lot local corrige les pertes tardives, les calculs interrompus et la synchronisation prématurée à l’acquisition.** D02 reste ouvert. Au départ d’une réponse, le [banc TX](txsfd/scope.md) reproduit 48 cas de strate 2 avec près d’une seconde d’écart entre T3 et le SFD. Ni l’arbitrage TX ni les règles de départ n’ont été changés dans ce lot.

Le [dixième lot](../tx-guard-20261230/README.md) reprend les votes tardifs et rejoue les 92 scénarios TX avec une garde avant chaque échéance. Les résultats ci-dessous décrivent la version qui précède cette garde.

## Ce qui change

- [Client et filtre](loss/scope.md). Le client marque la perte avec la génération de la décision, y compris si aucune requête n’a pu partir. Le canal `miss` passe de 2 à 18 bits. Le filtre retire toutes les pertes, mais seules celles de sa génération courante non épuisée font vieillir le pair. Une perte en avance ne crée aucune génération. Une mesure garde la priorité.
- [Servo](servo/scope.md). La fréquence et le trim sont validés ensemble en FIN2 sur le profil scindé. Un changement de génération en cours de calcul conserve la dernière fréquence validée et inhibe l’intégration entre générations. L’état de discipline, T4 et la date d’admission peuvent déjà avoir changé. Ils ne sont pas restaurés. La première mesure de la génération suivante est évaluée dans cet état.
- [Seconde intercalaire](leap/scope.md). Chaque commande LI transmet la génération sur un canal enregistré vers le servo. En cas de collision avec FIN2, le résultat provisoire est masqué avant son prélèvement et la fréquence est restaurée. Une consigne antérieure déjà envoyée à l’accumulateur peut terminer sa propagation. L’avis suppose la livraison de la commande et le retour de l’heure.
- [Acquisition](leap/scope.md#attente-du-saut-dacquisition). Le servo reste en alarme jusqu’à une correction admissible après le saut initial. Les générations restent inchangées lors d’un passage naturel d’ère. Les profils dépourvus de marquage de génération conservent le calendrier de calcul antérieur.

## Résultats locaux du 30 décembre 2026

| Banc | Résultat et portée |
|---|---|
| [Décision de perte](loss/producer.csv) | 84 contrôles sur quatre pairs et sept chemins, dont RATE, DENY, RSTR, le pair désactivé et l’échec de résolution. L’étiquette reste stable sous blocage. |
| [Deux files vers le filtre](loss/after.csv) | 80 scénarios, 880 événements retirés. Les 32 cas de péremption anticipée attendent désormais huit pertes de la bonne génération au lieu de sept. Le banc accélère les sondages. |
| [Calcul isolé](servo/after.csv) | 22 témoins ordinaires, 4 996 sauts directs et 2 542 notifications. Aucun des 7 538 calculs interrompus ne publie de consigne périmée. Les 6 289 reprises sont vérifiées et les 1 249 épuisements restent inhibés. |
| [Boucle de discipline](leap/after.csv) | 36 sauts et deux témoins depuis le reset, en partant du canal Sample. Les 28 envois tardifs observés auparavant disparaissent. Aucune des 36 premières corrections suivantes n’intègre la discontinuité. |
| [Démarrage](leap/startup.csv) | 20 acquisitions de ±1 s, dix phases. Le signal interne de synchronisation ne monte plus pendant les un à huit cycles prématurés. |
| [Retrait LI](leap/withdraw.csv) | Sur douze essais, le retrait au dernier front précédant la cible annule seulement LI 2. À deux fronts d’avance, les deux commandes sont annulées. |
| [SFD RX](rxsfd/scope.md) | 96 scénarios, 176 réponses dont 80 signées. Entre le prélèvement MII et la capture, 111 à 120 ns. Les 48 réponses dont T2 se décale pendant la traversée annoncent toutes LI 3, strate 16. |
| [SFD TX](txsfd/scope.md) | 92 scénarios dont huit annulations. Outre les 48 réponses classiques décalées, 16 sauts déplacent la confirmation de ±1 s entre le SFD et sa capture. Les contrôles de reprise distinguent une confirmation reçue et une paire effectivement réutilisable. |

Les [cinq mutations des pertes](loss/mutations.txt), [neuf du servo](servo/mutations.txt), [quatre de la boucle](leap/mutations.txt) et [quatre de la réception](rxsfd/mutations.txt) sont détectées par les diagnostics attendus. Les [cinq tests Rust ajoutés](cosim.csv) concordent avec le Verilog sur 129 traces. L’[inventaire](../inventory-20261230/README.md) confirme 1 053 réussites Rust, dont 148 multihorloges et le test long. Les 226 tests Python passent aussi.

### Rejeux des lots précédents

Les 368 scénarios de [saut et reprise](../four-step-20261230/README.md) passent avec les deux formats de métadonnées. Les quatre décalages de retour du pointeur suivent la [référence ARP du cinquième lot](../upstream-step-20261230/delta/README.md). Les 62 [chronologies TX](../audit-20261230/tx-grants.csv) sont inchangées. Sur les bancs qui simulent une carte déjà synchronisée, la préparation initiale lève également le nouveau masque du servo une fois que la première génération est arrivée. La boucle de discipline et les essais d’acquisition démarrent sans ce préchargement.

Les 492 scénarios de sélection et les 2 304 scénarios de dépendances retrouvent les deux oracles du [lot RefID](../refid-20261230/README.md). Les [essais entrelacés](../xleave-20261230/README.md) conservent leurs résultats pour les 83 scénarios de provenance, les 20 de péremption et les 24 de reset. Les preuves de continuité, de capture et de retour passent à nouveau. Le banc [CMAC sous blocage](../cmac-backpressure-20261230/README.md) contrôle désormais les 18 bits du message de perte. Les douze cas directs et les deux profils MII, avec et sans signature serveur, reproduisent les CSV de référence.

## Garanties et limites

Le [servo scindé](proof/tagged.sh) conserve ses 37 assertions internes. Les [onze assertions ajoutées au banc](proof/servo.vh) passent avec elles par induction à profondeur cinq. Une première tentative sur le masque d’acquisition ne concluait pas par induction. La preuve vérifie aussi que l’attente du saut implique le maintien du masque. Cette relation est démontrée sans hypothèse sur les entrées.

Le [banc de notification](proof/notice.py) reprend les trois instances câblées du profil. PDR établit l’assertion de `LeapApply` et [sept assertions externes](proof/notice.v). Le témoin atteint une réception pendant un calcul au pas 3. Le [contrôle SAT des pertes](proof/loss.py) examine deux états successifs à partir de registres arbitraires. Il vérifie la génération, le pair bloqué, les conditions d’écriture et la conservation des têtes, des registres de présence et de validité. Une mutation de chaque module invalide le résultat.

Ces vérifications ne prouvent ni la livraison physique du saut à travers toutes les horloges, ni la précision UTC. Le banc de boucle utilise le vrai chemin de commande et le retour de temps, avec des échantillons synthétiques. Les essais MII de frontière initialisent une acquisition synthétique. Le rétablissement du statut entre requêtes du banc TX est forcé. Aucune mesure sur carte ne provient de ce lot.

## Rejeu

Les commandes de cette section reproduisent l’état du neuvième lot. Pour le RTL avec garde, utiliser le [pilote du dixième lot](../tx-guard-20261230/README.md#régressions-et-rejeu) pour les scénarios TX. Leurs réponses attendues ont changé.

Depuis la racine du dépôt, avec Python 3.10 ou plus récent, Icarus Verilog, OpenSSL, Yosys, SymbiYosys, Z3 et ABC disponibles. Les clés sont des valeurs synthétiques publiques. Les répertoires de travail reçoivent les traces et les résultats des outils.

```bash
set -euo pipefail
d="$PWD/docs/reports/discipline-20261230"
work=$(mktemp -d)
export TMPDIR="$work" PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" PYTHONDONTWRITEBYTECODE=1
export CARGO_BUILD_JOBS=2 RUST_TEST_THREADS=3 CARGO_PROFILE_RELEASE_OPT_LEVEL=1
cargo build --release --offline --locked -p ntp_fpga --bin top_gen --bin formal_gen
python3 -c 'for i in range(1,1025): print(f"{i} AES128 HEX:{i:032x}")' > "$work/synthetic.keys"
target/release/top_gen "$work/rtl" --with-client --native32 --split-clocks --fr-upstream \
  "--cmac-server-keys=$work/synthetic.keys"
top="$work/rtl/arty_top.v"
sha256sum "$top"
bash "$d/qualify.sh" "$top" "$work/control"
python3 "$d/rxsfd/replay.py" "$top" "$work/rx" | diff -u "$d/rxsfd/results.csv" -
python3 "$d/rxsfd/mutate.py" "$top" | diff -u "$d/rxsfd/mutations.txt" -
python3 "$d/txsfd/sweep.py" "$top" "$work/tx" | diff -u "$d/txsfd/results.csv" -
python3 "$d/txsfd/windows.py" "$d/txsfd/results.csv" | diff -u "$d/txsfd/windows.csv" -
bash "$d/cosim.sh" "$work/cosim" | diff -u "$d/cosim.csv" -
cargo test --release --offline --locked -p ntp_fpga --no-fail-fast >"$work/tests.log" 2>&1
cargo test --release --offline --locked -p ntp_fpga --test clock_disc -- --ignored >"$work/slow.log" 2>&1
python3 "$d/../inventory-20261230/inventory.py" --candidate "$work/tests.log" "$work/slow.log"
```

Le niveau d’optimisation 1 utilisé pour les essais réduit la durée de compilation. La compilation standard `cargo build --release` reproduit le même Verilog compact octet pour octet. Clippy passe sur toutes les cibles de `ntp_fpga`, dépendances exclues, avec 271 emplacements d’avertissement dont 74 `duplicate_mod`, comme au lot précédent. Le contrôle des contrats signale 18 avertissements, sans erreur.

Le profil compact à 1 024 clés contient 102 modules et son SHA-256 est `595cf27205f43fdcc2c7e1d249afbdeaff0481d6c8d7e0e4eff1b6e20d050fa4`. La variante à métadonnées complètes donne `a84c8727a80fd60d3ca885633fee54e185fb22cc94336648d8416f27e88e7d23`. Les résultats Vivado du [sixième lot](../cdc-20261230/README.md) ne qualifient pas ces circuits. Le [plan actif](../../feature-roadmap.md) conserve les essais de frontière LI, de reprise physique, de confirmation T1 et de départ TX.
