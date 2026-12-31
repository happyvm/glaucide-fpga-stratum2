# N01 · Qualification locale de la pile réseau au MII

**Les 2 309 trames injectées donnent les 1 119 réponses et les 1 190 silences attendus.** Les 95 simulations se terminent avec les 16 crédits de réception disponibles et les files observées vidées, sans reset de récupération. Le [bilan des compteurs](totals.csv) sépare les réponses aux demandes des résolutions ARP de démarrage.

Dix-septième lot local du 30 décembre 2026, sur `opt/limiter-timing`. Le candidat est le circuit scindé v9 du [lot précédent](../tx-accuracy-20261230/README.md), sans modification du RTL. Les tests exercent le Verilog généré aux broches MII simulées à 100 Mbit/s. Les horloges SYS, NET et MII valent 100, 50 et 25 MHz. Les adresses utilisées ne sortent pas du simulateur. Les clés sont synthétiques.

## Critères et observations

| Banc | Simulations | Entrées RX | Réponses | Silences attendus |
|---|---:|---:|---:|---:|
| [MTU et longueurs IP et UDP](length/README.md) | 4 | 182 | 50 | 132 |
| [Options, fragmentation et extensions IP](ip/README.md) | 19 | 175 | 117 | 58 |
| [FCS, erreur PHY et sommes](integrity/README.md) | 60 | 1 232 | 328 | 904 |
| [Rafales mêlant trames correctes et erronées](integrity/README.md#trames-mêlées-et-tours-de-file) | 2 | 352 | 256 | 96 |
| [Charge mixte et sondes de reprise](mix/README.md) | 10 | 368 | 368 | 0 |
| **Total** | **95** | **2 309** | **1 119** | **1 190** |

- **Longueurs.** Le récepteur accepte les échos et les demandes NTP signées à la MTU de 1 500 octets. L’excédent Ethernet après la longueur IP reste du bourrage dans la limite de trame. Une longueur UDP différente de la charge IP est rejetée. Les 18 témoins de reprise reçoivent une réponse NTP normale. Pour que le quota par préfixe ne masque pas les résultats, les cas IPv6 du banc de longueurs sont répartis en trois simulations. Chaque groupe de rejets reste avec sa sonde de reprise.
- **Fragmentation.** En IPv4, le filtre exclut les fragments et les options de routage par source. Il accepte les dix longueurs d’en-tête avec options testées. En IPv6, il traite UDP ou ICMPv6 directs et le fragment atomique suivi directement d’UDP. Les fragments à réassembler restent silencieux. Le banc vérifie aussi trois erreurs ICMPv6 pour port fermé, dont une citation exacte de 1 232 octets.
- **Intégrité.** Une erreur du PHY ou du FCS atteint le dernier mot du flux. Les tests des sommes d’en-tête IPv4, UDP et ICMP conservent un FCS correct pour isoler chaque verdict. Les deux profils distinguent une somme UDP absente d’un zéro calculé. Chaque rafale de 176 trames franchit deux tours de la mémoire des confirmations.
- **Charge mixte.** Les échanges ARP, NDP, ICMPv4, ICMPv6 et NTP en clair et avec CMAC comprennent 288 demandes de charge et 80 sondes. Des 160 réponses NTP, 138 donnent l’heure et 22 signalent la limitation par KoD RATE. Aucune perte ni duplication n’est observée sur ces dix simulations. Le maximum de 123,059 µs entre SFD RX et TX mesure le délai de réponse. L’écart maximal entre T3 et le SFD simulé des réponses horaires est de 46,100 ns.

## Restitution des crédits et vérifications indépendantes

Le [moniteur commun](integrity/monitor.sv) relève les crédits au domaine RX, les horodatages délivrés au domaine SYS, les admissions et fins au domaine NET et les validations, abandons et acquittements au magasin TX. Le [rapprochement](count.py) compare ces nombres aux SFD RX et aux intervalles TX_EN. Il exige un bilan équilibré séparément pour chaque simulation, afin qu’une série ne puisse pas compenser une autre.

Les 2 309 crédits consommés ont été restitués. Le total TX comprend une demande ARP initiale par simulation. Les nombres d’octrois et de fins concordent avec la somme des validations et des abandons avant validation. Les 1 214 validations, dont 95 ARP de démarrage, ont autant d’acquittements. Les 256 abandons ne donnent aucune trame sur le MII. Ce bilan par série ne démontre pas à lui seul l’attribution de chaque fin à un engagement précis.

Les [onze tests Rust rejoués en co-simulation](cosim.csv) concordent sur 44 traces. Ils couvrent notamment une trame coupée à 1 518 octets, la reprise après débordement, la propagation de l’erreur terminale et le rejet sous contre-pression. Ils appartiennent aux [1 066 tests du candidat](../inventory-20261230/README.md). Le rejeu a utilisé une copie isolée dont les sources Rust et les manifestes Cargo ont été comparés à ceux du dépôt.

Les contrôles négatifs détectent 18 altérations des traces de longueur, 103 des traces IP et 708 par configuration pour l’intégrité. Ils testent le pouvoir de détection des bancs en modifiant les observations dans des copies en mémoire.

## Portée

N01 demande de tester la politique du profil. Le résultat couvre les corpus ci-dessus. Il ne garantit ni un service minimal sous concurrence durable, ni la conformité exhaustive aux RFC. Les autres critères du [plan de qualification](../../COMPLETION.md) couvrent notamment S01 pour la progression, R01 et R02 pour les règles normatives, N03 pour les incidents de lien, Q01 et Q02 pour les mesures sur carte.

Les tests utilisent une synchronisation préchargée, des horloges continues et un lien simulé sans changement de vitesse. Le profil compact avec 1 024 clés est utilisé sur chaque banc. Les 31 simulations d’intégrité supplémentaires utilisent la variante à métadonnées complètes à une phase distincte. Ces deux variables changent ensemble. Aucune charge sur le LAN, aucune programmation de carte et aucune nouvelle mesure de timing physique.

## Rejeu

Depuis la racine du dépôt, avec les dépendances Cargo disponibles hors ligne, Python 3.10 ou plus récent, Icarus et OpenSSL 3 ou plus récent. La co-simulation demande aussi les [outils de conversion des traces](../../../tools/cosim/README.md). Les [empreintes attendues](../tx-accuracy-20261230/profiles.csv) identifient les deux circuits du lot. Les pilotes comparent les résultats aux CSV du dépôt.

```bash
set -euo pipefail
export CARGO_BUILD_JOBS=2 RUST_TEST_THREADS=3 PYTHONDONTWRITEBYTECODE=1
d=docs/reports/network-20261230
w=$(mktemp -d)
cargo build --release --offline --locked -p ntp_fpga --bin top_gen
python3 -B "$d/../tx-expiry-20261230/profiles.py" target/release/top_gen "$w/profiles" \
    | diff -u "$d/../tx-accuracy-20261230/profiles.csv" -
bash "$d/replay.sh" "$w/profiles" "$w/run"
bash "$d/cosim.sh" "$w/co" | diff -u "$d/cosim.csv" -
```

La commande suivante relit les journaux MII déjà produits et répète les contrôles négatifs sans relancer Icarus.

```bash
bash "$d/replay.sh" "$w/profiles" "$w/run" --recheck
```
