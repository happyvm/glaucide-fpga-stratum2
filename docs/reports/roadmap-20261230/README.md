# Premier lot de corrections du 30 décembre 2026

Branche `opt/limiter-timing`, copie de travail sur `73712ac4dc1038a2d74992bff7aec6bbcdb9bad9`. [Roadmap](../../feature-roadmap.md) · [Audit initial](../audit-20261230/README.md)

**Les 45 réponses simulées présentent un statut cohérent, contre 34 sur 45 sur la référence.** Le générateur refuse les configurations ambiguës. Le profil de diagnostic SFD avec clés synthétiques passe le routage local. Aucune programmation de carte, aucune charge réseau et aucun changement de TxHDL.

## Statut NTP

[SyncState](../../../rtl/src/sync_state.rs#L590) propage le vote de seconde intercalaire (LI) dans les trois étages de la strate et du RefID. Sur le profil scindé, cela représente 120 ns. La fenêtre UTC est calculée sur la seconde courante. Une sortie distincte conserve le vote immédiat pour [LeapApply](../../../rtl/src/client_sync.rs#L27), avec le même indicateur de synchronisation publié. Le contrôleur peut annuler une correction avant que la nouvelle sélection soit visible au serveur. Un LI réservé à l’alarme ne peut pas être annoncé en état synchronisé.

| Événement injecté | Phases | Réponses incohérentes sur `73712ac` | Après correction |
|---|---:|---:|---:|
| Changement de pair et de vote | 9 | 3 | 0 |
| Expiration de la grâce de sélection | 18 | 4 | 0 |
| Perte de verrouillage pendant la grâce | 18 | 4 | 0 |

- Au changement de pair, le [banc initial](../rust-review-20261222/status.py) observe [trois réponses mixtes](../rust-review-20261222/status.csv) aux phases 1 490 à 1 492. Les [nouvelles traces](selection.csv) donnent trois réponses de la nouvelle sélection et six de l’ancienne. Les colonnes de transition mixte sont vides aux deux fréquences.
- Pour chaque retrait, le [banc Verilog](grace.sv) part d’une sélection synchronisée, introduit une sélection vide à la fourche commune du servo et du statut, puis vérifie la grâce. Il accélère l’échéance en modifiant une fois le début de la grâce ou provoque la perte de verrouillage en modifiant une fois l’état du servo. Le reste du chemin, des registres au MII, fonctionne librement. Le [décodeur](grace.py) vérifie la trame, les sommes de contrôle, le port de retour et l’Origin NTP. Les votes 1 et 2 sont testés chacun sur neuf phases par événement.
- Sur [la référence](grace-73712ac.csv), la transition incorrecte apparaît dans 36/36 cas à 25 MHz, dans 12/36 à 50 MHz et dans 8/36 réponses. Aux phases 1 492 et 1 493, LI tombe à 0 avec la strate encore à 2. Sur [le candidat](grace.csv), 16 réponses gardent le vote et la strate 2, les 20 autres annoncent LI 3 et strate 16. Les colonnes `mixed_slow` et `mixed_net` comptent les échantillons incohérents pendant la transition. Les phases ciblent la décision du serveur et ne mesurent aucune fréquence d’incident.

**Limite P0 de ce premier lot, traitée depuis dans le [lot T2/T3](../clock-step-20261230/README.md).** Les onze cas du [banc de saut](../rust-review-20261222/leap.py) reproduisent le [CSV initial](../rust-review-20261222/leap.csv) à l’identique. Le comptage supplémentaire des fronts `step` donne zéro pour le témoin et un pour chacun des dix cas de saut. Le mélange d’époques entre T2 et T3 et la sauvegarde éventuelle d’un contexte en alarme restent ouverts. La prochaine correction doit couvrir les réponses déjà en cours.

## Vérification fonctionnelle et formelle

- **Rust en release** — 1 007 tests ordinaires passent, dont 148 dans `top_split32`. Le test long de l’horloge à ±500 ppm passe séparément, soit 1 008 réussites au total. Douze cas s’ajoutent aux 996 de référence, dont trois pour la CLI, quatre pour Chrony et cinq pour la publication et le calendrier.
- **Python** — 212 réussites, dont 65 pour le modèle réseau, 111 pour le client, 20 pour les contrats formels, 12 pour la télémétrie et 4 pour les destinations du profil France.
- **Propriétés** — les [trois exemples réduits](../audit-20261230/property/examples.json) et les 11 propriétés passent avec les graines `20261230` et `73712`, soit 9 112 exécutions par graine. Les 10 scénarios du [bloc Verilog](../audit-20261230/property/replay.sv) passent à temps fixe et avec progression de 172 unités de 2⁻³² s par cycle.
- **Co-simulation** — neuf tests de calendrier, LI et commande produisent 440 traces Rust/Verilog conformes avec le moteur de rejeu en flux de `tools.cosim.replay`. Cette voie évite la dépendance `wellen` de `fst2tb` indisponible hors ligne. Les 400 dates et 12 passages en continu de la [matrice](../../../rtl/tests/support/ntp_rfc_sync_matrix.rs#L202) sont inclus. M01, M48 et S11 échouent comme prévu sur les copies mutées de la référence. Sur le Verilog corrigé, le dernier jour s’ouvre au 18ᵉ échantillon et se ferme immédiatement. La visibilité du délai d’ouverture dans une réponse reste à mesurer.
- **SymbiYosys** — SBY 0.72, Yosys 0.66, Z3 4.13.3. Les 30 assertions passent par induction à profondeur 5 sur `SyncState` et sur le bloc avec époque extrait du Verilog scindé. Les cinq témoins sont atteints sur chaque variante à profondeur 24. Au pas 19, le contrôleur voit déjà un retrait alors que la publication porte encore LI 2. Aucun choix de date ou d’entrée n’est imposé dans ces deux preuves. L’invariant porte sur le vote associé au statut dans la fenêtre calculée. Les tests de calendrier vérifient les dates indépendamment.
- **Renforcement de la preuve** — une première induction admettait un état initial arbitraire où la sélection était simultanément valide et en grâce. La version finale démontre l’exclusion de cet état et l’alignement du vote à chaque étage, sans hypothèse supplémentaire. Le [pilote formel](../../../tools/formal/prove.sh) active `-unroll-limit` seulement lorsque le lecteur Verilog de Yosys annonce cette option.

## Génération et outils Rust

Le [parseur](../../../rtl/src/bin/top_gen/options.rs) n’accepte que la forme documentée `--cmac-server-keys=FICHIER`. Le [banc de refus](reject.py) vérifie 28 commandes avec et sans répertoire préexistant. Les 56 exécutions échouent proprement sans écriture ni divulgation des marqueurs de test. Le [banc de provisionnement](../audit-20261230/provision.py) sort à 0.

Le contrôle du changement de parseur seul, avant modification du statut, compare les quatre fichiers de 35 configurations. Les 140 fichiers sont identiques octet pour octet. Les profils couvrent serveur, client avec ou sans `--native32`, puis 4 choix d’amont × 4 modes de canaux × 2 modes de provisionnement. Une clé synthétique à la compilation rend le profil Chrony valide pour ce contrôle. La modification de LI change ensuite le Verilog de la discipline.

Le [banc MII](../../../tools/mixed/check_arty_channels.py#L216) vérifie les quatre adresses revues indépendamment du Verilog. Les deux mutations historiques G1 et G2 sont refusées dans les deux modes. Sur le candidat, les 3 388 demi-octets du banc mixte et les 1 104 du profil France concordent entre modes, cycles compris. Le contrôle serveur CMAC passe pour IPv4 et IPv6 avec les clés publiques des créneaux 1 et 1 024.

Le [bridge Chrony](../../../rtl/src/bin/chrony_bridge.rs#L305) contrôle l’en-tête et la longueur IPv4 avant découpage, préserve la requête en attente en cas de réponse NTP tronquée et borne les accès atomiques à 512 mots. Les trames et champs décodés sont identiques pour les 1 473 longueurs UDP valides de 0 à 1 472 octets. Les essais utilisent des données en mémoire. Le shim et Chrony n’ont pas été démarrés.

Les trois erreurs Clippy `never_loop` disparaissent. La sonde de `ntpperf_bridge` conserve le paquet en attente et les deux tests client exécutent leurs 100 cycles. Clippy sort à 0 sur toutes les cibles de `ntp_fpga`. Il reste 273 emplacements d’avertissement distincts par fichier, ligne, colonne et code, dont 74 `duplicate_mod`. Aucun masquage de diagnostic n’est ajouté.

## Routage du candidat SFD

Vivado 2026.1, Arty A7-100T `xc7a100tcsg324-1`, quatre amonts France, canaux compacts, 1 024 clés synthétiques et instrumentation `--sfd-latency`. Le test n’utilise aucune clé du banc physique.

| Mesure après routage | Résultat |
|---|---|
| Horloges et contrainte | 100 / 50 / 25 MHz, incertitude de hold de 50 ps |
| Setup et hold | WNS +1,903 ns, WHS +0,007 ns, TNS et THS nuls |
| Ressources | 31 795 LUT, 40 087 registres, 13 373 slices (84,37 %), 54 BRAM, 4 DSP |
| Routage | 63 474 connexions routables entièrement routées, zéro erreur |
| Couverture temporelle | Aucun point interne sans contrainte. Un port d’entrée et quatre ports de sortie en faux chemin, une horloge en sortie. |
| CDC | 3 263 points classés sûrs par Vivado, aucun point dangereux ou inconnu. Quatre avertissements de groupes asynchrones entre MII et horloge système. |
| DRC bitstream | Neuf avertissements, un sur CFGBVS et CONFIG_VOLTAGE, huit sur les étages de DSP. Aucun avertissement critique ni erreur. |

Le routage a débuté avant l’ajout des trois invariants intermédiaires et du témoin de retrait. La comparaison du Verilog final et de l’entrée de routage, prétraités avec `iverilog -g2012 -E` sans `FORMAL` et sans lignes vides, donne le même SHA-256 `66565df8075c4a0b9b3d405a5285c6e82658402d3369cc35809b3061aa10a8d3`. Les autres fichiers de génération sont inchangés. La preuve du profil scindé utilise le Verilog final. Le bitstream local reste hors dépôt sous `out/roadmap-20261230/route/arty_ntp_load.bit`, SHA-256 `d46cbe439218e62e14a79e3c27477951c7b60192ab05a0c6ad7f34db32c176b5`. Ces chiffres concernent cette copie de travail. Un candidat de livraison devra porter une révision figée et être qualifié sur cette révision.

## Rejeu local

Depuis la racine du dépôt avec les dépendances épinglées, Rust 1.100.1, Python 3.14.8, Icarus 13.0 et les outils formels sur le PATH. Les fichiers de simulation et de génération restent dans un dossier temporaire. Les tests de propriétés se rejouent avec [le banc Hypothesis](../audit-20261230/property/README.md#reproduction-locale). Sur le candidat, les commandes de ce banc doivent sortir à 0.

```sh
set -eu
d="$PWD/docs/reports/roadmap-20261230"
work=$(mktemp -d)
export PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1
cargo test --release --offline --locked -p ntp_fpga
cargo test --release --offline --locked -p ntp_fpga --test clock_disc -- --ignored
cargo clippy --release --offline --locked -p ntp_fpga --all-targets --no-deps
for suite in golden golden/ntpclient formal ntpperf mixed; do
    python3 -m unittest discover "tools/$suite"
done
cargo build --offline --locked --release -p ntp_fpga --bin top_gen --bin formal_gen
gen="$PWD/target/release/top_gen"
python3 "$d/reject.py" "$gen"
python3 "$d/../audit-20261230/provision.py" "$gen"
python3 -m tools.mixed.check_arty_channels "$gen"
python3 -m tools.mixed.check_server_cmac "$gen"
python3 "$d/../rust-review-20261222/status.py" "$gen" > "$work/selection.csv"
diff -u "$d/selection.csv" "$work/selection.csv"
"$gen" "$work/fr" --with-client --native32 --split-clocks --fr-upstream
python3 "$d/grace.py" "$work/fr/arty_top.v" > "$work/grace.csv"
diff -u "$d/grace.csv" "$work/grace.csv"
export FORMAL_GENERATOR="$PWD/target/release/formal_gen" FORMAL_WORK_DIR="$work/proof"
bash tools/formal/prove.sh sync_state prove 5
bash tools/formal/prove.sh sync_state cover 24
```

Le [banc de grâce](grace.py) retourne un code non nul sur la référence `73712ac` après émission du CSV. Le [contrôle de la variante avec époque](tagged.sby) et le routage se rejouent avec le profil suivant, sans accès à la carte.

```sh
python3 -c 'for i in range(1,1025): print(f"{i} AES128 HEX:{i:032x}")' > "$work/synthetic.keys"
"$gen" "$work/rtl" --with-client --native32 --split-clocks --fr-upstream \
    "--cmac-server-keys=$work/synthetic.keys"
sed -n '/^module arty_top_core_sync_engine_state(/,/^endmodule/p' "$work/rtl/arty_top.v" > "$work/state.v"
cp "$d/tagged.sby" "$work/"
(cd "$work" && sby -f tagged.sby)
tcl="$PWD/tools/vivado/bringup_debug.tcl"
(cd "$work" && vivado -mode batch -source "$tcl" -tclargs "$work/rtl" "$work/route" --sfd-latency)
```
