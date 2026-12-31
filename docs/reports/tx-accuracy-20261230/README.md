# S02 et D02 · Vérifier le T3 classique au départ MII

**Sur 360 réponses classiques simulées, 305 sont complètes et 55 sont annulées sans confirmation.** L’écart absolu maximal entre le T3 des réponses complètes et la date interne au SFD est de **94,995 ns**. Sur les mêmes stimuli, le [compteur de cadence seul](../tx-deadline-20261230/README.md) laissait passer huit réponses au-delà de 100 ns et supprimait cinq réponses dans la cible.

Seizième lot local du 30 décembre 2026 sur `opt/limiter-timing`. Le profil Arty scindé v9 utilise les horloges SYS, NET et MII à 100, 50 et 25 MHz. Les essais de bout en bout utilisent des clés synthétiques. Les [empreintes des cinq profils](profiles.csv) sont identiques avec le générateur Rust en compilation de développement et en compilation optimisée. Le profil compact avec 1 024 clés a pour empreinte abrégée `ba3dc917`.

## Pourquoi le retard cumulé ne suffit pas

La mesure du lot précédent commence au premier mot accepté par le magasin. T3 est déjà figé pour le calcul de la signature et de la somme UDP. Une pause avant ce premier mot lui échappe. Ensuite, l’erreur de prédiction peut ajouter ou retrancher plusieurs dizaines de nanosecondes au retard mesuré. Avancer ou reculer le seuil de cadence déplace donc les deux erreurs de décision.

Le [serveur](../../../rtl/src/ntp_server32.rs) mémorise le mode au transfert du mot contenant les octets 40 à 43 de la réponse. Sur MII à vitesse réelle, le [bloc FCS](../../../rtl/src/fcs32.rs) marque les réponses classiques hors KoD dans le bit de données 0 d’un dernier mot dont seuls les deux octets hauts sont valides. Une trame de contrôle de même alignement peut porter la valeur résiduelle de ce bit. Le [magasin TX](../../../rtl/src/tx_words32.rs) exige aussi une réponse NTP serveur de stratum non nul pour l’utiliser.

Le magasin recompose les 64 bits de T3 dans les mots Ethernet, indépendamment du cookie T2. Il conserve, pour chacune des 64 places, le mode et la borne basse `T3 − 343`. À la capture du SFD, le comparateur accepte un écart non signé de 0 à 858 depuis cette borne, modulo 2⁶⁴. Cela revient à accepter ±429 unités NTP autour de T3 après correction de 86 unités pour la synchronisation. Une unité vaut 2⁻³² seconde. La dernière valeur acceptée est de 99,88 ns et la première valeur refusée de 100,12 ns environ.

En mode entrelacé, T3 désigne un départ antérieur. Ces réponses conservent le contrôle de cadence. Le marquage est désactivé sur les profils mono-horloge et avec les horloges de simulation accélérées. La quarantaine après arrêt long reste prioritaire. Une décision de rejet au SFD coupe la transmission et empêche la confirmation. Le créneau reste consommé et les broches peuvent déjà avoir émis **18 quartets**, soit le préambule, le SFD et un octet de destination.

## Résultats distincts sur le circuit intégré simulé

| Banc | Résultat et portée |
|---|---|
| [Pauses répétées et seuil](repeated/README.md) | 36 scénarios sur deux phases TX. Les 13 changements de décision sont expliqués individuellement. Les 72 sondes de reprise, 216 annonces de voisinage, 216 réponses ARP et 36 ARP de démarrage passent. |
| [Alternance des modes](mode/README.md) | 52 classiques complètes, huit classiques tardives retirées et 20 entrelacées exactes dans les deux banques. Dans huit essais, le serveur a déjà changé de mode quand le dernier mot sort de la file Ethernet. Les 48 traces altérées sont rejetées. |
| [Sauts de ±1 seconde](jump/README.md) | Seize coupures sans confirmation, dont huit après un départ précis suivi d’un saut avant capture. Les huit sauts au front de capture ou après conservent la confirmation correcte. Les 24 requêtes suivantes reçoivent une réponse classique LI 3, strate 16. Les 96 traces altérées sont rejetées. |
| [Trafic concurrent](../tx-admission-20261230/traffic/README.md) | Les références de contention, des rafales mixtes, des sondes concurrentes et de la variation de fréquence de ±100 ppm sont reproduites. Les [quatre essais de latence Rust](../tx-launch-20261230/latency.csv) donnent les mêmes mesures. |
| [Files après saturation](../tx-expiry-20261230/queue/README.md) | Les courbes de remplissage et de reprise, les trains de réponses, la [télémétrie](../tx-expiry-20261230/telemetry/README.md) et l’[historique entrelacé](../tx-launch-20261230/history.csv) reproduisent les références. |

Les bancs utilisent des corpus différents. Les annulations à T3 juste du banc de saut correspondent à une capture système décalée d’une seconde après le départ réel. Ce coût s’ajoute à celui de la garde de reprise dans les scénarios qui la déclenchent. Le seul banc de pauses répétées ne permet pas de borner le taux de perte en exploitation.

## Garanties locales et limites

- Le [maintien du mode](hold/README.md) repose sur les deux places du canal et le décompte des engagements du routeur. Le [contrôle du FCS](fcs/README.md) montre par induction que le marqueur laisse inchangés les octets transmis, les signaux de transfert et les registres internes.
- Les [73 assertions du magasin](queue/README.md) couvrent capture, correspondance des trois mémoires, expiration, bornes au passage d’ère et confirmation. Les 48 témoins et les 24 mutations passent. Le banc de rotation force 192 validations, 96 confirmations, 96 rejets et neuf abandons.
- Le [retour d’annulation](cross/README.md) fait intervenir neuf assertions de disponibilité et 48 assertions multihorloges. Il dépend des rapports de fréquence, des resets et de la présence de l’entrée validée lors d’un départ. Ces preuves locales ne forment pas une preuve du circuit entier.
- La longueur émise par les producteurs internes est un contrat. Une réponse artificiellement raccourcie sans signaler `err` peut réutiliser 16 bits du T3 précédent. Les formats locaux de 48 et 68 octets respectent cette condition. Aucun chemin depuis une requête réseau n’a été établi pour ce cas.

**S02 et D02 restent ouverts.** Il faut notamment qualifier le préfixe transmis au PHY, la conservation de la longueur et du mode en présence de resets, les sauts rapprochés et la resynchronisation du filtre. La mémoire de 64 × 65 bits et le chemin du comparateur 64 bits vers la commande d’annulation demandent un placement et un routage avec contrôle du timing. Les mesures se rapportent à l’horloge du circuit. La précision UTC et les délais du PHY demandent une référence indépendante. Aucun essai sur carte, aucune charge réseau ni aucun routage Vivado dans ce lot.

## Régressions

Le [contrôle par nom](../inventory-20261230/README.md) donne 1 065 tests Rust ordinaires, dont 149 multihorloges, plus le test long du compteur. La suite complète a tourné sur une copie de travail isolée. Les sources de `rtl/`, `Cargo.toml` et `Cargo.lock` ont été comparées à celles du dépôt. Les 226 tests Python passent.

Les essais de garde de fin de mois, de vote, de reprise et de KoD RATE reproduisent les [références antérieures](../tx-guard-20261230/README.md) avec le [banc adapté à la prise du SFD au lancement](../tx-launch-20261230/guard.sh).

Les [13 tests en co-simulation](cosim.csv) concordent sur 47 traces, dont les deux nouveaux cas du [bloc FCS](../../../rtl/tests/fcs32.rs) et du [magasin](../../../rtl/tests/tx_words32.rs). Le contrôle des 32 codecs de métadonnées et de l’admission des préfixes IPv6 passe. Clippy signale 269 avertissements par emplacement principal, dont 74 sur les inclusions multiples, sans erreur ni augmentation du nombre depuis v8. Les contrats donnent 18 avertissements et zéro erreur.

## Rejeu

Depuis la racine du dépôt avec les dépendances hors ligne de Cargo, Python, OpenSSL, Tcl, Icarus et les [outils de co-simulation](../../../tools/cosim/README.md). Les sous-rapports indiquent les commandes complémentaires pour ABC, Yosys, SBY et Z3. Utiliser un répertoire temporaire neuf et enchaîner les bancs en série.

```bash
set -euo pipefail
export CARGO_BUILD_JOBS=2 RUST_TEST_THREADS=3 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
d=docs/reports/tx-accuracy-20261230
admission=docs/reports/tx-admission-20261230
prev=docs/reports/tx-expiry-20261230
launch=docs/reports/tx-launch-20261230
work=$(mktemp -d)
cargo build --release --offline --locked -p ntp_fpga --bin top_gen
python3 "$prev/profiles.py" target/release/top_gen "$work/profiles" | diff -u "$d/profiles.csv" -
top="$work/profiles/rtl/arty_top.v"
full="$work/profiles/full/arty_top.v"
plain="$work/profiles/plain/arty_top.v"
python3 tools/formal/arty_metadata.py "$top"
cargo test --release --offline --locked -p ntp_fpga --no-fail-fast >"$work/tests.log" 2>&1
cargo test --release --offline --locked -p ntp_fpga --test clock_disc -- --ignored >"$work/slow.log" 2>&1
python3 "$d/../inventory-20261230/inventory.py" --candidate "$work/tests.log" "$work/slow.log"
for suite in golden golden/ntpclient formal ntpperf mixed; do
    python3 -m unittest discover "tools/$suite"
done
python3 tools/formal/contracts.py
cargo clippy --release --offline --locked -p ntp_fpga --all-targets --no-deps --keep-going
bash "$d/cosim.sh" "$work/co" | diff -u "$d/cosim.csv" -
bash "$d/../tx-guard-20261230/latency.sh" 2>&1 | python3 "$d/../tx-latency-20261230/latency.py" | diff -u "$launch/latency.csv" -
python3 "$prev/queue/backlog.py" "$top" "$work/load" --thresholds 0 | diff -u "$prev/queue/feedback.csv" -
python3 "$prev/queue/backlog.py" "$top" "$work/sweep" --thresholds 0 --holds 250000 300000 350000 400000 500000 550000 | diff -u "$prev/queue/sweep-feedback.csv" -
python3 "$prev/queue/train.py" "$top" "$work/trains" | diff -u "$prev/queue/v6.csv" -
python3 "$prev/telemetry/check.py" "$work/profiles/rtl" "$work/tap" | diff -u "$prev/telemetry/events.csv" -
bash "$admission/traffic/run.sh" "$top" "$work/traffic"
python3 "$admission/traffic/compare.py" "$work/traffic" | diff -u "$admission/traffic/deltas.csv" -
diff -u "$admission/traffic/mix.csv" "$work/traffic/mix.csv"
bash "$launch/history.sh" "$top" "$full" "$work/history"
python3 "$launch/history.py" "$work/history" | diff -u "$launch/history.csv" -
bash "$launch/guard.sh" "$top" "$full" "$work/guard"
mkdir -p "$work/repeated" "$work/mode" "$work/jump"
python3 -B "$d/repeated/accuracy.py" "$top" "$work/repeated" | diff -u "$d/repeated/accuracy.csv" -
diff -u "$d/repeated/changes.csv" "$work/repeated/changes.csv"
python3 -B "$d/mode/mode.py" "$top" "$work/mode" | diff -u "$d/mode/results.csv" -
python3 -B "$d/mode/controls.py" "$work/mode"
python3 -B "$d/jump/probe.py" "$top" "$work/jump" | diff -u "$d/jump/results.csv" -
python3 -B "$d/jump/controls.py" "$work/jump"
```
