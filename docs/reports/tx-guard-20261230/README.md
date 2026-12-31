# S01, S02 et D02 — Garde TX avant une seconde intercalaire

**Les 48 réponses de strate 2 décalées de près d’une seconde et les 16 confirmations ambiguës du [neuvième lot](../discipline-20261230/txsfd/scope.md) disparaissent au rejeu.** Le dixième lot local empêche leur émission. Cela coûte deux brèves interruptions NTP chaque fin de mois, y compris si aucun saut n’est annoncé. La garde ne réduit pas l’écart T3 − SFD sous contention ordinaire.

## Quand suspendre les réponses

En fin de mois UTC, le [calendrier](../../../rtl/src/sync_state.rs) réserve le dernier 1/64 s avant 23 h 59 min 59 s pour une suppression LI 2 et avant minuit pour une insertion LI 1. Un vote peut encore changer près de la cible, alors que le MAC a déjà entamé un préambule. Attendre la confirmation du vote pour fermer la sortie laisserait passer certaines trames. Le matériel déclenche donc la garde indépendamment du vote et de la synchronisation.

Chaque fenêtre dure 15,625 ms à l’heure NTP, prolongées de 31 cycles de discipline, soit 1,24 µs à 25 MHz. Les horloges, la publication des instantanés et les paquets déjà en cours ajoutent leurs délais propres. Une insertion répète la dernière seconde et peut donc provoquer une nouvelle fenêtre. Le service peut aussi rester en alarme après un saut.

1. Le [contrôleur LI](../../../rtl/src/client_sync.rs) arme la commande avant la seconde cible. Le [banc des votes](late/scope.md) distingue la fin de la fenêtre publique et le retrait effectif du vote. Une sélection reçue deux fronts avant la cible peut encore armer le saut. Un retrait reçu au front précédent l’annule. Une annonce trop tardive ne produit aucune commande pendant la seconde restante.
2. Le [canal de statut](../../../rtl/src/split_clock.rs) transporte la garde sur le bit 5 de l’octet interne, entre LI et la strate. Un décalage d’époque masque la strate et LI en conservant la garde. La largeur du canal reste de 217 bits.
3. Le [serveur](../../../rtl/src/ntp_server32.rs) mémorise la garde dès la prise des métadonnées. Il retire la requête sans ouvrir de réponse ou annule les métadonnées en attente. Si le transport les a déjà prises, le flux se termine avec `err` sur le seul dernier mot, même après le mot 40 ou pendant la signature. Le magasin revient au début de la trame. Aucun nouveau contexte n’est sauvegardé. Une paire déjà consommée à la décision n’est pas rendue.
4. Si le dernier mot valide a déjà quitté le serveur, la réponse suit le chemin normal. Le [budget de vidage](bound/README.md) atteint **12,60928 ms** du dernier mot au SFD sur le profil compact 100 Mbit/s. Ce chiffre dépend de limites d’attente par producteur, de la progression des horloges et du débit. La marge de 3,008 ms avant déduction du préavis ne constitue pas une preuve de bout en bout.

## Résultats sur le Verilog généré

| Essai | Résultat et portée |
|---|---|
| [Calendrier](calendar/scope.md) | 9 800 essais, 1 633 fins de mois. Les 6 532 activations et libérations attendues ont lieu, avec LI 0, en synchronisation ou en alarme. |
| [Commande LI](late/scope.md) | 47 scénarios. Les 17 commandes ponctuelles attendues restent présentes. Les 14 commandes tardives et deux insertions malgré un retrait disparaissent. Les [douze retraits](late/withdraw.csv) suivent la même règle pour les deux signes. |
| [Boucle de discipline](loop.sh) | Les 36 sauts, les deux témoins, les 20 acquisitions et les quatre mutations de la [boucle](../discipline-20261230/leap/scope.md) restent conformes. Le banc isole le bit interne de garde pour comparer les champs NTP. |
| [Rejeu compact](results.csv) et [complet](results-full.csv) | 92 scénarios par profil, 88 sauts aux instants d’origine et quatre témoins sans vote. Les 100 demandes par profil sont inhibées, y compris les huit demandes de préparation de l’historique. Aucun commit NTP, aucune confirmation. Les huit longs échos ICMP passent par profil. |
| [Entrée en garde compacte](entry.csv) | Sur 57 essais, 12 refus avant décision, 6 annulations à la prise des métadonnées de réponse, 15 retours du pointeur dont 3 au dernier mot et 24 départs valides. Parmi eux 12 réponses ont déjà quitté le serveur lorsque la garde arrive. Leur SFD suit de 1,253 à 1,453 µs. |
| [Entrée en garde complète](entry-full.csv) | Les mêmes 57 préchargements donnent 12 refus, 18 retours du pointeur et 27 départs valides, dont 15 se terminent après le début de la garde. Leur SFD suit de 1,053 à 1,653 µs. |
| [Reprise au MII](recovery/scope.md) | 24 scénarios, dont quatre réouvertures entre prise et décision. Sur 192 demandes, 48 sont inhibées et 144 réponses vérifiées, dont 72 signées et 60 entrelacées. Après chacun des huit sauts, 16 mesures retardées ne rétablissent pas le service. Les 16 suivantes, de la génération courante, le resynchronisent. |
| [Limiteur et KoD](kod/scope.md) | Sur 192 autres demandes, les 64 en garde sont toutes silencieuses. Les 128 autres donnent 68 réponses normales et 60 RATE. Les 64 signatures sont vérifiées, dont 30 RATE. Le limiteur continue de compter pendant la garde. |

Le [pilote du rejeu](replay_guard.py) reproduit les paquets et échéances jusqu’à la demande ciblée. Le cas `history` réinjecte le [T2 de référence](cookies.csv) puisque la première demande est elle aussi inhibée. La reprise utilise un [banc distinct](recovery/recover.py) avec une véritable paire établie avant la garde. Les horodatages des CSV sont en nanosecondes de simulation. Le statut est initialisé artificiellement pour le rejeu MII. L’accumulateur applique la commande réelle. Les deux profils utilisent les mêmes clés synthétiques publiques, le même calendrier et une phase TX.

La [sonde](guard.sv) relève le premier front de discipline actif et le premier front réseau avec garde. Le [balayage d’entrée](entry.py) mesure entre 180 et 380 ns en compact et entre 340 et 500 ns avec métadonnées complètes. Dans les 88 cas avec saut de chaque profil, la garde retombe entre 1,16 et 1,36 µs après l’arrivée de la génération réseau en compact et entre 1,32 et 1,48 µs en complet. Les 92 lignes des deux historiques diffèrent seulement par l’instant de réouverture. Le [contrôle de provenance](../xleave-20261230/score.py) compare le contenu transmis, les validations du magasin et les captures retournées au serveur.

## Écart résiduel sous contention ordinaire

Les [quatre tests Rust](latency.sh) rejouent les deux phases MII du [banc multihorloge](../../../rtl/tests/top_split32.rs). Le [CSV](latency.csv) donne les valeurs en ns avec la précision disponible dans la sortie du banc. Les 32 réponses classiques sous rafale dépassent toutes la cible envisagée de 100 ns.

| Profil | T3 classique moins SFD TX, huit réponses par ligne | Dont écho en émission à la fin de la réception |
|---|---:|---:|
| IPv4 clair | −125,180 à −112,830 µs | 8 |
| IPv4 CMAC | −118,380 à −106,190 µs | 2 |
| IPv6 clair | −123,140 à −111,140 µs | 2 |
| IPv6 CMAC | −240,020 à −116,310 µs | 2 |

Dans le banc sans concurrence, l’écart absolu maximal est de 20,023 ns après arrondi. Ajouter la signature augmente le délai entre SFD de 6,60 à 6,64 µs. Dans les deux bancs de confirmation sous écho, l’écart de T1 est de +4,89 ns sur les seize mesures et le T3 entrelacé diffère du SFD **précédent** de +4,889 à +5,122 ns sur seize réponses. Les délais du PHY et l’erreur UTC sont hors périmètre.

La matrice distincte des [62 stimuli Icarus](../audit-20261230/tx-grants.csv) donne 23 intervalles RX SFD → TX SFD supérieurs à 200 µs, dont le plus long atteint 255,486 µs. Pour l’écart absolu entre T3 et le SFD TX confirmé, 21 dépassent 200 µs et le maximum est de 237,115 µs. Ces deux mesures décrivent des intervalles différents.

## Preuves et limites

Les [neuf tâches SymbiYosys](../four-step-20261230/epoch.sh) passent sur les deux versions compactes. Le candidat satisfait 33 assertions et atteint 30 témoins, contre 27 et 23 sur la référence. Les [onze mutations](mutations.txt) sont détectées, dont quatre sur la garde. Le [moniteur de statut](../four-step-20261230/epoch_status.sv) contrôle le bit pendant un changement d’époque. Le [moniteur du serveur](../four-step-20261230/epoch_monitor.sv) suit l’historique depuis la prise de la requête jusqu’au dernier mot, même sous blocage. Les témoins longs de signature sont atteints à l’étape 40. Le [périmètre formel](../proof-inventory-20261230/campaigns.md) précise les abstractions, notamment la fin des calculs de signature.

La [preuve de l’échéance](proof/deadline.sv) ajoute douze assertions et sept témoins distincts. L’induction Z3 à profondeur quatre établit la condition de déclenchement, la priorité du servo, le signe, la génération transmise et le masquage de l’annonce à l’échéance. Le premier essai PDR sur les ports seuls a été arrêté après obtention de la preuve inductive. Quatre invariants vérifient le lien entre l’historique des entrées et les registres du contrôleur. Ils sont démontrés, sans hypothèse sur leur valeur. Les [sept mutations supplémentaires](proof/mutations.txt) échouent sur les sorties, même après retrait des quatre invariants. Les entrées sont libres à chaque front, y compris les secondes et la date de minuit. Le banc suppose que le canal de commande est prêt. Sa disponibilité est couverte par le [banc de notification](../discipline-20261230/proof/notice.py). La non-répétition concerne la dernière frontière consommée, jusqu’à une nouvelle commande ou un reset.

S01, S02 et D02 restent ouverts. La garde suppose un calendrier établi avant l’échéance et un réseau qui progresse. Elle ne couvre pas une suspension du PHY avec réponse déjà en file, les sauts imprévus, T1 côté client ou la justesse UTC après une annonce manquée. Le [cas isolé de février 2136](calendar/scope.md) reproduit une erreur de calcul du minuit suivant à la limite du dépliage. Les mesures de ce lot sont locales, sans routage Vivado, programmation de carte ni trafic physique.

## Régressions et rejeu

L’[inventaire Rust](../inventory-20261230/README.md) donne 1 055 tests réussis, dont 148 multihorloges et le test long de dérive à 500 ppm. Les 226 tests Python passent. Clippy signale 271 emplacements distincts, avec des totaux par catégorie inchangés depuis le lot précédent, dont 74 pour `duplicate_mod`, sans erreur. Le premier rejeu Rust a signalé un témoin qui attendait la strate 2 dans l’octet interne pendant la garde. Le [test de minuit](../../../rtl/tests/support/ntp_rfc_sync_matrix.rs) exige désormais la valeur complète 34 pendant les 31 fronts de maintien puis 2 à la réouverture. Le rejeu complet passe avec cette vérification.

Les [41 traces de co-simulation](cosim.csv) concordent sur les deux nouveaux tests Rust et six essais existants du calendrier et de traversée du statut. Les [62 chronologies d’arbitrage TX](../audit-20261230/tx-grants.csv) sont identiques hors garde. Le profil de ce dernier banc utilise une seule clé synthétique. La politique de service n’a pas changé entre les arbitres IP et Ethernet.

Dans les essais à [deux](../double-step-20261230/double_mii.py) et [quatre sauts](../four-step-20261230/four_mii.py), les sauts sont injectés indépendamment d’un vote. Pour les deux versions de métadonnées, la macro `ORDINARY_DAY` du [préchargement](../rust-review-20261222/leap.sv) avance la date, T4 et la dernière correction d’un jour lorsque LI vaut zéro et que le RTL contient une garde. Cela permet d’exercer le rejet par génération en dehors de la fermeture mensuelle. Les 80 scénarios doubles et 176 scénarios quadruples concordent avec leurs CSV historiques sur chacun des deux profils. Le banc de garde conserve sa date d’origine. Les cas de vieillissement à T2 absolu ne sont pas décalés. Les huit contrôles compacts de chaîne et de promotion à phase 8 ns et les six témoins d’âge passent.

Les [96 scénarios autour du SFD RX](../discipline-20261230/rxsfd/results.csv) reproduisent le CSV antérieur et détectent les quatre mutations. Les métadonnées sont prises après la réouverture. Si le saut intervient entre le SFD RX et la capture, les 48 réponses dont T2 se décale transportent toujours LI 3 et la strate 16. L’inhibition dépend de l’instant où le serveur prend les métadonnées. Une demande reçue par le PHY pendant la garde peut donc être traitée après la réouverture.

Le profil scindé avec quatre amonts français et 1 024 clés de test publiques donne les empreintes SHA-256 suivantes avant instrumentation SFD.

| Profil | Empreinte de `arty_top.v` |
|---|---|
| Référence compacte, lot 9 | `595cf27205f43fdcc2c7e1d249afbdeaff0481d6c8d7e0e4eff1b6e20d050fa4` |
| Candidat compact | `bab46b610e42a41d7951dfc5bcb1e05e70c2739e108048454b26e7d473766c34` |
| Candidat complet | `fb469a1c73a6a47c929ac382d9205119dccee595a9885e3fa53a0d180c8b4a4d` |

Depuis la racine du dépôt avec les dépendances Rust en cache, Python 3.10 ou plus récent, Icarus Verilog, OpenSSL, Yosys, SymbiYosys, Z3 et ABC disponibles, le [pilote](replay.sh) vérifie les CSV des deux profils. Les cas de référence sans garde et la [limite de février 2136](calendar/scope.md) se rejouent séparément.

```bash
set -euo pipefail
d="$PWD/docs/reports/tx-guard-20261230"
work=$(mktemp -d)
export TMPDIR="$work" PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" PYTHONDONTWRITEBYTECODE=1
export CARGO_BUILD_JOBS=2 RUST_TEST_THREADS=3
cargo build --release --offline --locked -p ntp_fpga --bin top_gen
python3 -c 'for i in range(1,1025): print(f"{i} AES128 HEX:{i:032x}")' > "$work/synthetic.keys"
options=(--with-client --native32 --split-clocks --fr-upstream "--cmac-server-keys=$work/synthetic.keys")
target/release/top_gen "$work/rtl" "${options[@]}"
target/release/top_gen "$work/full" "${options[@]}" --full-metadata
top="$work/rtl/arty_top.v"
full="$work/full/arty_top.v"
sha256sum "$top" "$full"
bash "$d/replay.sh" "$top" "$full" "$work/replay"
bash "$d/proof/run.sh" "$top" "$work/deadline"
python3 "$d/proof/mutate.py" "$work/deadline" | diff -u "$d/proof/mutations.txt" -
bash "$d/cosim.sh" "$work/cosim" | diff -u "$d/cosim.csv" -
bash "$d/latency.sh" 2>&1 | python3 "$d/latency.py" | diff -u "$d/latency.csv" -
python3 "$d/../audit-20261230/tx_matrix.py" --grants | diff -u "$d/../audit-20261230/tx-grants.csv" -
python3 "$d/../discipline-20261230/rxsfd/replay.py" "$top" "$work/rx" | diff -u "$d/../discipline-20261230/rxsfd/results.csv" -
python3 "$d/../discipline-20261230/rxsfd/mutate.py" "$top" | diff -u "$d/../discipline-20261230/rxsfd/mutations.txt" -
four="$d/../four-step-20261230"
bash "$four/epoch.sh" "$top" | tee "$work/epoch.log"
proof=$(sed -n 's/^Proof directory //p' "$work/epoch.log")
bash "$four/epoch_mutations.sh" "$proof" | awk '/ detected at /{print $1}' | diff -u "$d/mutations.txt" -
cargo test --release --offline --locked -p ntp_fpga --no-fail-fast >"$work/tests.log" 2>&1
cargo test --release --offline --locked -p ntp_fpga --test clock_disc -- --ignored >"$work/slow.log" 2>&1
python3 "$d/../inventory-20261230/inventory.py" --candidate "$work/tests.log" "$work/slow.log"
```
