# S02 · Annulation des réponses après un arrêt de TX

**Les 22 interruptions de 100 µs placées après validation et avant le lancement du SFD ne laissent plus sortir de réponse complète avec un T3 périmé.** Les 22 identifiants sont retirés en échec. La requête suivante reçoit une réponse dans chaque cas. La coupure peut laisser un début de trame aux broches MII.

Ce treizième lot local du 30 décembre 2026 concerne le profil scindé à 100/50/25 MHz. Les essais utilisent le Verilog généré avec des clés synthétiques. Le [lot précédent](../tx-launch-20261230/README.md) couvre les arrêts après la prise du SFD. Le [défaut distinct de calcul de T3](queue/README.md) en saturation décrit ici est corrigé dans les scénarios du [lot suivant](../tx-admission-20261230/README.md).

## Décision de sortie

Le [magasin TX](../../../rtl/src/tx_words32.rs) observe à 100 MHz la phase d’un compteur de Johnson à deux bits qui avance à chaque front montant de TX. Deux étages de synchronisation précèdent la détection. Huit échantillons consécutifs sans changement déclenchent le marquage des identifiants encore en file. La limite tient compte d’une validation et d’un retrait simultanés. Elle couvre aussi les validations des 400 cycles système suivant le dernier défaut.

Un bit par entrée distingue les réponses du serveur des sondes amont, des réponses RATE et du reste du trafic. La décision vaut aussi pour les réponses entrelacées et les réponses en alarme. Une tête déjà lancée conserve sa confirmation. Si la tête est une réponse périmée qui n’a pas franchi son SFD, le magasin maintient la demande d’annulation jusqu’au retrait. Le domaine TX reçoit cette demande après deux étages de synchronisation.

Le [MAC](../../../rtl/src/mii_tx.rs) coupe les sorties enregistrées TX_EN et TXD et consomme le reste du créneau prévu. Le calendrier conserve la sérialisation et l’intervalle entre trames. La marque interne du SFD permet au magasin de résoudre la trame en échec, sans publier d’horodatage. Le compteur de départs du [diagnostic](telemetry/README.md) vérifie séparément si le SFD a atteint les broches.

## Résultats

| Contrôle | Constat |
|---|---|
| [Position de l’arrêt](stall/README.md) | Avant correction, 22 réponses signées sur 22 sortaient avec 99 994,708 ns d’avance. Après correction, aucune ne sort en entier et les deux interruptions après lancement préservent la réponse. Les 33 sondes de reprise passent, essais proches du seuil compris. |
| [Réponses en vol et reprise](queue/README.md) | Sur 200 demandes pendant 15 essais, 133 réponses sortent et 67 sont annulées. L’écart maximal des réponses émises atteint 25,379 ns. Les 4 µs ajoutent quatre suppressions, dont deux réponses encore précises. |
| [Historique entrelacé](history/README.md) | Dans 24 séquences IPv4 et IPv6, aucune des 12 annulations ne publie de confirmation. Les 84 trames complètes comprennent 44 T3 historiques exacts. |
| [Magasin et traversées](store/README.md) | 64 assertions locales et 25 témoins. Les deux inductions avec le MAC portent sur 99 et 103 assertions. Les 11 mutations sont détectées. |
| [MAC](mac/README.md) | 32 assertions et 20 objectifs de couverture sur chacune des deux références. Neuf mutations détectées. Les 286 essais dirigés vérifient aussi la trame suivante. |
| [Télémétrie](telemetry/events.csv) | Une cible entièrement silencieuse n’incrémente plus le compteur SFD. Un SFD effectivement présenté peut être compté avant une troncature. Seul un succès livre une mesure de latence. |
| [Co-simulation](cosim.csv) | Six tests Rust confrontés au Verilog, 19 traces conformes. Le passage par zéro de l’indice couvre 132 trames, 64 retraits en échec et 68 succès. |

## Régressions sur le candidat

Le [contrôle par nom](../inventory-20261230/README.md) relève 1 060 réussites ordinaires, dont 148 tests multihorloges, et le test long du compteur, soit **1 061 tests Rust**. Les 226 tests Python passent. Clippy ne signale aucune erreur. Le décompte par emplacement principal conserve les 269 avertissements du lot précédent, dont 74 sur les modules inclus plusieurs fois. Après suppression de quatre appels inutiles à `clone` dans le nouveau banc, les six tests du magasin et les 19 traces de co-simulation ont été rejoués avec succès. La vérification des contrats donne zéro erreur et 18 avertissements. Le contrôle des 32 conversions de métadonnées et de l’admission des préfixes IPv6 passe sur le compact.

Les [quatre essais de latence Rust](../tx-launch-20261230/latency.csv) reproduisent exactement le lot précédent. Les [résultats du trafic](../tx-launch-20261230/traffic.csv) restent identiques sur les 62 scénarios de répartition, les 95 trames mixtes, les 96 trames du balayage de période TX et les 32 cas de concurrence amont. L’erreur maximale absolue de T3 atteint 54,017 ns lorsque la période varie de ±100 ppm.

Les [83 séquences de provenance](../tx-launch-20261230/history.csv) donnent 1 006 trames, 428 réponses et 172 T3 historiques exacts. Les 20 essais d’âge et les 24 essais de reset passent également. Les [92 essais de saut et 57 essais d’entrée en garde](../tx-guard-20261230/README.md) passent avec les deux formats de métadonnées. Le calendrier, la commande, la reprise et RATE conservent leurs résultats.

## Risques à qualifier

- La [preuve du retour](store/README.md) suppose au moins trois fronts SYS entre fronts TX successifs. Le préfixe peut atteindre le préambule, le SFD et un octet de destination dans ce modèle. Le MAC isolé accepte une coupure plus tardive jusqu’à deux octets. Il reste à qualifier le comportement du PHY et du commutateur sur une troncature, les marges physiques des synchroniseurs et les interruptions répétées.
- La fenêtre de 4 µs est un choix fondé sur les mesures. Un blocage du producteur avant validation peut la dépasser. La pause de 425 µs avec trois échos révèle aussi une réponse calculée **après** reprise dont T3 a 121,417 µs d’avance. La [variante expérimentale](queue/feedback.py) attend les fins de trame antérieures dans une copie de simulation. Il reste à démontrer sa progression et sa gestion des abandons.
- Le mécanisme détecte une suspension de TX. Les [sauts imprévus de l’horloge NTP](../tx-launch-20261230/jump/README.md) exigent un contrôle séparé. Le P0 S02 reste ouvert. Aucune mesure UTC, aucun routage Vivado et aucun essai sur carte ne sont revendiqués pour ce lot.

## Rejeu local

Depuis la racine, avec Bash, Rust, Python, Icarus, Tcl, OpenSSL et les dépendances des [co-simulations](../../../tools/cosim/README.md). Les [cinq profils](profiles.csv) distinguent serveur, client natif et trois configurations scindées. Le [générateur de profils](profiles.py) crée uniquement un jeu synthétique dans le répertoire temporaire. Le compact signé v6 a pour empreinte abrégée `f7d9e371` et le profil à métadonnées complètes `0c968902`.

```bash
set -euo pipefail
export CARGO_BUILD_JOBS=2 RUST_TEST_THREADS=3 PYTHONDONTWRITEBYTECODE=1
d=docs/reports/tx-expiry-20261230
prev=docs/reports/tx-launch-20261230
work=$(mktemp -d)
cargo build --release --offline --locked -p ntp_fpga --bin top_gen
python3 "$d/profiles.py" target/release/top_gen "$work/profiles" | diff -u "$d/profiles.csv" -
top="$work/profiles/rtl/arty_top.v"
full="$work/profiles/full/arty_top.v"
plain="$work/profiles/plain/arty_top.v"
python3 tools/formal/arty_metadata.py "$top"
bash "$d/cosim.sh" "$work/co" | diff -u "$d/cosim.csv" -
python3 "$d/telemetry/check.py" "$work/profiles/rtl" "$work/tap" | diff -u "$d/telemetry/events.csv" -
bash "$d/../tx-guard-20261230/latency.sh" 2>&1 | python3 "$d/../tx-latency-20261230/latency.py" | diff -u "$prev/latency.csv" -
bash "$prev/replay.sh" "$top" "$work/traffic"
bash "$prev/history.sh" "$top" "$full" "$work/history"
bash "$prev/guard.sh" "$top" "$full" "$work/guard"
```

Les notices des bancs donnent les commandes complémentaires et précisent les références historiques nécessaires. Les preuves isolées emploient Yosys, ABC, SBY et Z3.
