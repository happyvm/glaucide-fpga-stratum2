# S01 · Admission NTP après saturation du chemin TX

Le [lot suivant](../tx-deadline-20261230/README.md) mesure le retard par trame et précise les limites de cette approche sur le circuit v8. Les résultats ci-dessous concernent le lot v7.

**Les 20 réponses calculées après reprise restent à 21,653 ns du SFD au plus sur les cinq essais avec saturation et trois échos.** Une résolution ARP locale pouvait aussi dépasser une réponse NTP en préparation. Le correctif empêche les 14 dépassements reproduits sur deux phases TX. Une limite distincte persiste avec les [interruptions brèves répétées](repeated/README.md).

Quatorzième lot local du 30 décembre 2026 sur la branche `opt/limiter-timing`. Les mesures portent sur le Verilog Arty scindé à 100/50/25 MHz avec clés synthétiques. Le compact signé v7 a pour empreinte abrégée `28ed19e5`. Les [cinq profils](profiles.csv) comprennent aussi la version complète, la version sans clé et les deux profils non scindés. Aucun résultat de placement ou de mesure sur carte pour ce lot.

## Cause et correction

Après un arrêt de 425 µs, le [circuit précédent](../tx-expiry-20261230/queue/README.md#s01--trame-précédente-absente-du-calcul) échantillonnait T3 à 531 235 ns. Le troisième écho, déjà engagé, attendait encore 2 640 ns avant son dernier mot de FCS. Sa durée sur le fil manquait donc au calendrier. Le SFD de la réponse partait à 873 228 ns avec un T3 en avance de 121 417,223 ns.

Le [routeur](../../../rtl/src/ntp_reply_route32.rs) additionne à chaque front NET les réponses, sondages, contrôles IP et ARP qui ont obtenu leur premier accord. Le [dernier mot accepté](../../../rtl/src/fcs32.rs) rend un crédit, y compris lors d’un abandon. Seules les fins valides ajoutent du temps au calendrier. Le serveur ne prend une réponse que si le compteur vaut zéro et qu’aucun concurrent n’obtient d’accord au même front.

Sur la [même séquence](../tx-expiry-20261230/queue/feedback.csv), le dernier écho termine à 533 875 ns. Les métadonnées sont prises au front NET suivant, à 533 895 ns. La réponse atteint le FCS à 544 755 ns, le magasin à 551 065 ns et le SFD à 873 228 ns. **L’heure inscrite dans le paquet change, le départ reste identique.** La réponse antérieure à l’arrêt reste supprimée par le [mécanisme d’expiration](../tx-expiry-20261230/README.md).

## Résultats sur le circuit intégré

| Essai | Résultat |
|---|---|
| [Trois échos et pauses de 350 à 550 µs](../tx-expiry-20261230/queue/sweep-feedback.csv), avec le [cas de 425 µs](../tx-expiry-20261230/queue/feedback.csv) | Les 20 réponses de reprise qui dépassaient 100 ns sont corrigées. Les contrôles sans saturation restent à 23,982 ns au plus. Les CSV v7 reproduisent exactement la variante de simulation du lot précédent. |
| [Cinq et six échos](balance/deep.csv) | Avec 675 et 805 µs d’arrêt, deux engagements coexistent. Les quatre réponses après chaque reprise sont livrées. Le compteur revient à zéro. |
| [Quinze rafales de reprise](../tx-expiry-20261230/queue/v6.csv) | Résultats inchangés. Sur 200 réponses préparées, 133 complètes à 25,379 ns au plus et 67 annulées, dont deux qui auraient été précises. |
| [Résolutions et réponses ARP](arp/README.md) | 88 réponses NTP, 70 réponses ARP et 18 résolutions amont. L’erreur maximale de T3 passe de 6 404,938 à 45,169 ns. Une résolution peut attendre 3,48 µs avant accord. |
| [NDP, ARP et NTP](ndp/README.md) | 160 réponses, deux résolutions et quatre ARP initiales confirmées. L’intervalle entre trames reste de 960 ns au sein des rafales. |
| [Concurrence avec les sondes signées](polls/README.md) | Les 100 sondes et 140 réponses partent aux mêmes instants. Sur 44 sondes, l’accord UDP recule de 480 ns. Le délai maximal de l’accord au FCS passe de 197 à 183 cycles NET. |
| [Arbitrage et variation de la période TX](traffic/README.md) | Aucun départ déplacé dans les 62 scénarios d’arbitrage, les 95 trames mixtes, les 96 trames du balayage de période et les 32 scénarios de concurrence amont. L’écart maximal atteint 54,017 ns à ±100 ppm. |
| [Arrêts répétés](repeated/README.md) | Les 36 sondes de reprise passent. Seize réponses complètes dépassent 100 ns après des interruptions brèves cumulées. Le pire écart vaut 185,100 ns. Les [variantes du détecteur](gaps/README.md) restent expérimentales. |

Les [83 séquences de provenance](../tx-launch-20261230/history.csv) donnent 1 006 trames, 428 réponses et 172 T3 historiques exacts. Les 20 contrôles d’âge et les 24 contrôles de reset passent. Les [92 essais de saut et 57 entrées en garde](../tx-guard-20261230/README.md) passent avec les deux formats de métadonnées, ainsi que les contrôles du calendrier, de la commande, de la reprise et de RATE.

## Conservation et progression

Les [arbitres et le FCS](credits/README.md), les [files UDP et IP](flow/README.md) et les [derniers étages Ethernet](tails/README.md) font l’objet de preuves locales. La [composition des capacités](balance/README.md) donne au plus 27 engagements sous les contrats de ces étages. Le [banc isolé](proof/rounds.csv) traite 496 réponses et 1 280 accords concurrents sur 923 980 cycles. Le compteur sur sept bits reste dans cette enveloppe sur les traces intégrées. Les 66 premières simulations vérifient son bilan pendant 748 652 fronts NET, dont 201 fins normales et 15 abandons.

Le [masque d’admission](proof/README.md) laisse terminer les propriétaires actuels. Il bloque les nouveaux accords concurrents jusqu’à 16 383 cycles de vidage, puis 352 cycles de préparation. Une expiration rouvre le passage et conserve les engagements. Sur les [huit reprises à 425 et 550 µs](balance/deadline.csv), l’accord Ethernet intervient 206 cycles avant l’échéance en mode signé et 331 en clair. Le FCS peut arriver plus tard sans remettre en cause l’ordre des trames. Avec un délai de sonde forcé à 192 cycles et un chemin initialement libre, la [marge minimale de l’en-tête](balance/README.md#marge-avant-accord-ethernet) est encore de 14 cycles. Un blocage artificiel de la sortie FCS de 10 µs peut cependant décaler T3 jusqu’à 9,515 µs.

**Le P0 S01 reste ouvert.** La borne de 334,70 µs porte sur la durée continue du masque. Dans le modèle isolé, une fin simultanée avec un nouvel accord à chaque réouverture permet de repousser le serveur sans limite. Il reste à établir le service minimal de l’aval et la progression des producteurs sur la chaîne complète. Les arrêts, resets et garanties de la garde de fin de mois demandent aussi une qualification physique.

## Profils de simulation

Le [profil de carte](../../../rtl/src/top_split32.rs) active le suivi par défaut. La spécialisation sans barrière utilisée par le [banc Gigabit](../../../rtl/tests/top_split32.rs) ne dispose pas de l’implémentation `TopCore` de la carte. Le banc accéléré évalue le débit d’une interface octet. Sa cadence de transmission et son horodatage ne qualifient pas le profil MII.

La première exécution avec la barrière sur le modèle Gigabit a échoué sur cinq tests. Le serveur a livré 475 réponses IPv4 sur 512 et 492 réponses mixtes sur 512. En IPv6, les 255 intervalles ont duré 285 600 ns au lieu de 273 360 ns. Le suivi jusqu’au FCS impose déjà au moins 50 ou 55 cycles NET par trame en IPv4 ou IPv6. Le budget Gigabit est de 45,6 ou 53,6 cycles. Il faudra permettre le chevauchement de la préparation des réponses avant de pouvoir réunir précision et débit sur une future cible Gigabit.

Sur le profil MII, le test de concurrence vérifie les octets, le départ inchangé du sondage, la demande concurrente pendant le sondage et l’accord serveur dès que le crédit est rendu. Sur la révision étudiée ici, la simulation Rust pouvait lire `finished` un front NET trop tard. Le [lot 23](../local-20261231/README.md) impose le retour du crédit au front exact du FCS. Ce scénario isolé attribue au sondage la première fin FCS suivant son dernier mot UDP. Le [banc du Verilog](traffic/offers.py) vérifie séparément la prise au premier front NET après le FCS lorsque les offres sont simultanées. Les [sept co-simulations locales](cosim.csv) couvrent 15 traces, dont les corps de 1 à 1 514 octets. L’essai du routeur seul présente cinq accords ensemble et programme des fins synthétiques pour observer le compteur. Le suivi des trames complètes est vérifié séparément dans le Verilog intégré.

## Régressions locales

Le [contrôle par nom](../inventory-20261230/README.md) donne 1 062 tests Rust ordinaires, dont 149 multihorloges, et le test long du compteur. Les 226 tests Python passent. Clippy ne signale aucune erreur. Le décompte par emplacement principal conserve les 269 avertissements du lot précédent, dont 74 sur les modules inclus plusieurs fois. La vérification des contrats remonte zéro erreur et 18 avertissements. Le contrôle des 32 conversions de métadonnées et de l’admission des préfixes IPv6 passe sur le compact.

Au rapport d’horloges du MII 100 Mbit/s et sur une paire de phases, le nouveau test en clair alterne IPv4 et IPv6 avec l’intervalle minimal. Il reçoit 128 réponses en ordre, sans perte ni doublon, avec une erreur maximale de T3 de 70,315 ns. Du premier au dernier SFD, le train de sortie dure 1,720 µs de plus que celui d’entrée. Les [quatre essais de latence Rust](../tx-launch-20261230/latency.csv) reproduisent les résultats du lot précédent.

## Rejeu

Depuis la racine du dépôt, avec les dépendances hors ligne de Cargo, Python, OpenSSL, Icarus, Tcl et les [outils de co-simulation](../../../tools/cosim/README.md). Utiliser un répertoire temporaire neuf. Les bancs de comparaison qui demandent un ancien RTL utilisent les fichiers locaux v6 identifiés dans le [rapport précédent](../tx-expiry-20261230/README.md). Le rejeu du candidat ci-dessous utilise les CSV historiques, sans nécessiter ces anciens fichiers.

```bash
set -euo pipefail
export CARGO_BUILD_JOBS=2 RUST_TEST_THREADS=3 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
d=docs/reports/tx-admission-20261230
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
bash "$d/traffic/run.sh" "$top" "$work/traffic"
python3 "$d/traffic/compare.py" "$work/traffic" | diff -u "$d/traffic/deltas.csv" -
diff -u "$d/traffic/mix.csv" "$work/traffic/mix.csv"
bash "$launch/history.sh" "$top" "$full" "$work/history"
python3 "$launch/history.py" "$work/history" | diff -u "$launch/history.csv" -
bash "$launch/guard.sh" "$top" "$full" "$work/guard"
```

Les répertoires des essais détaillent leurs vérifications complémentaires. Les preuves nécessitent également SBY, Yosys et Z3. Les références v6 et v7 sont des versions locales du circuit généré. Les clés des tests sont synthétiques.
