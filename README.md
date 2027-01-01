# glaucide-fpga-stratum2

Serveur NTP **stratum 2**, **IPv4 + IPv6**, entièrement en logique FPGA, sur **Digilent Arty A7-100T**
(`xc7a100tcsg324-1`, PHY TI DP83848J en MII 100 Mb/s). Le langage est
[TxHDL](https://github.com/filmil/hdl-txhdl) (HDL transactionnel embarqué en Rust, sortie Verilog),
épinglé au commit de `tools/setup.sh`.

Le FPGA est client NTP de serveurs de stratum 1 (jusqu'à 4, configurés à la synthèse) et sert ses
propres clients en UDP/123. T2 est associé au SFD de réception. Le serveur classique
estime T3 avant l’émission. Le mode entrelacé peut réutiliser le SFD TX confirmé de l’échange précédent.

Sur l'Arty du banc, le profil [`--fr-upstream`](docs/bringup-debug.md#quatre-sources-françaises-de-stratum-1)
câble quatre sources françaises de stratum 1 et fixe l'adresse de la carte à `192.168.0.250/24`.
Il nécessite trois sources concordantes au démarrage.

## État du projet

| Élément | État |
|---|---|
| Routage précédent | [R02 D1 avec ND6, SFD `floor39`](docs/reports/r02-20270101/discipline/integration/confirmation/floor39/README.md). 34 571 LUT, 43 332 FF, 12 150 slices (76,66 %), 54 BRAM et 5 DSP. WNS +1,737 ns et WHS +10 ps. |
| Client IPv6 | [Le délai des sollicitations part de la confirmation du SFD](docs/reports/r02-nd6-20270101/confirmed/README.md). En simulation, les 56 cas respectent l’espacement entre relances et le délai après le troisième départ. La [reprise des quatre amonts](docs/reports/r02-nd6-20270101/confirmed/mii/README.md) passe sur les deux profils. La [garde par voisin](docs/reports/r02-nd6-20270101/guard/README.md) garantit aussi la seconde entre résolutions indépendantes à configuration fixe, hors reset. Après reprise à 79 s, Verilator mesure 1,218751080 s contre 19,520 µs auparavant. Le [cache des voisins](docs/reports/r02-nd6-20270101/cache/README.md) applique les annonces de changement aux entrées complètes. La sonde suivante utilise la nouvelle MAC autorisée. Le [client vérifie la joignabilité](docs/reports/r02-nd6-20270101/nud/README.md) par trois sollicitations unicast au maximum. La résolution reprend au sondage suivant en cas d’échec. |
| Démarrage IPv6 | [DAD sur le profil France scindé](docs/reports/r02-nd6-20270101/dad/README.md). Le serveur vérifie l’adresse de lien puis la globale avant usage. En simulation sans blocage TX, elles deviennent disponibles environ 1,34 s et 2,68 s après la montée du lien. Un doublon sur l’adresse de lien suspend IPv6. IPv4 reste disponible. Cette évolution fait partie du [routage R02](docs/reports/r02-20270101/arty/README.md). |
| Discipline de l’horloge | [Saut confirmé en service](docs/reports/r02-20270101/discipline/integration/README.md) sur le profil à quatre amonts. Le servo retire le verrouillage, attend deux majorités concordantes et revalide l’heure après le saut. En simulation, le retour en strate 2 après ±1 s prend environ 15 min à délais fixes après un saut initial. Les délais variables avant confirmation restent à qualifier. |
| Dernier candidat routé | [R02 après démarrage à froid et ICMPv4](docs/reports/r02-20270101/arty/README.md). Deux routages SFD `floor39`, 36 236 LUT, 45 103 FF, **12 134 slices (76,56 %)**, 54 BRAM et 5 DSP. WNS +1,319 ns et WHS +9 ps avec 50 ps d’incertitude de hold. [R02 reste ouvert](docs/feature-roadmap.md#reste-à-clore-en-r02). |
| Référence sur carte | [R02 `04b5920`, diagnostic SFD](docs/reports/r02-20270101/arty/board/README.md), chargé en JTAG volatil le 1er janvier 2027. Horodatage 100 MHz, réseau 50 MHz, discipline 25 MHz. |
| Mesures sur carte | [2 048 réponses sur 2 048](docs/reports/r02-20270101/arty/board/README.md), dont 1 024 signées, jusqu’à 12 requêtes/s. Les p95 internes entre SFD vont de 10,125 à 18,465 µs. Les [essais à 100 Mbit/s](docs/reports/r02-20270101/arty/simulation/README.md) sont simulés. |
| Horloge et discipline | [Sauts entre T2 et T3](docs/reports/clock-step-20261230/README.md), [générations successives](docs/reports/four-step-20261230/README.md), [servo et mesures en transit](docs/reports/discipline-20261230/README.md), [seconde intercalaire](docs/reports/tx-guard-20261230/README.md). |
| Service TX à 100 Mbit/s | [S01 clos hors carte](docs/reports/s01-ntp-20270101/README.md). De la prise serveur au dernier quartet du FCS sous horloges continues, plafond calculé de 9,61283 ms et maximum simulé de 411,986 µs. |
| Émission en simulation | [Reprise des sondes après arrêt TX](docs/reports/retry-20261231/README.md), [Admission après saturation](docs/reports/tx-admission-20261230/README.md), [annulation après arrêt TX](docs/reports/tx-expiry-20261230/README.md) et [précision au départ MII](docs/reports/tx-accuracy-20261230/README.md). |
| Optimisation locale | Le [placement area](docs/reports/slices-20261231/README.md) libère 508 slices et la [mutualisation dans la sélection NTP](docs/reports/slices-20261231/selection/README.md) en libère 304 de plus. Le [réglage du reset réseau](docs/reports/slices-20261231/density/README.md) en libère encore 15. Le [placement local `net_auto`](docs/reports/slices-20261231/packing/README.md) libère 113 slices supplémentaires et atteint 12 884 slices (81,29 %), avec +1,559 ns en setup et +14 ps en hold. Le [placement local `floor39`](docs/reports/slices-20261231/tx-depth/density/README.md) atteint 11 618 slices avant correction. Avec la [réouverture ARP et ICMP](docs/reports/s01-turn-20270101/README.md), le routage local occupe **11 703 slices (73,84 %)** avec +0,969 ns en setup et +16 ps en hold. |
| Réseau et client | [2 309 trames simulées](docs/reports/network-20261230/README.md), [retrait des associations](docs/reports/kod-20261230/README.md), [cadence après RATE et KoD sans action](docs/reports/kod-policy-20261230/README.md). |
| Validation locale | [R02 démarrage France](docs/reports/r02-20270101/cold/README.md) et [ICMPv4](docs/reports/r02-20270101/icmp4/README.md) avec [1 152 tests Rust](docs/reports/r02-20270101/tests.csv), 33 bancs Rust/Verilog et 200 entrées MII. [R02 IPv4](docs/reports/r02-20270101/ipv4/README.md) avec 1 144 tests Rust, 11 tests ciblés sur 215 bancs Rust/Verilog et 96 entrées MII. [R02 NUD](docs/reports/r02-nd6-20270101/nud/README.md) avec 1 142 tests Rust, 64 tests en co-simulation et 72 scénarios MII. [R02 cache IPv6](docs/reports/r02-nd6-20270101/cache/README.md) avec [1 135 tests Rust](docs/reports/r02-nd6-20270101/cache/tests.csv), 57 tests en co-simulation et 96 scénarios MII. [R02 DAD](docs/reports/r02-nd6-20270101/dad/README.md) avec 1 127 tests Rust, 21 tests en co-simulation et 72 scénarios MII. [R02 X1 et X2](docs/reports/r02-20270101/extensions/README.md) avec 1 123 tests Rust, test long compris, 27 tests en co-simulation et 120 scénarios MII. [R02 D1](docs/reports/r02-20270101/discipline/integration/confirmation/README.md) avec 1 120 tests Rust par défaut, le test long à ±500 ppm, 432 scénarios ciblés Rust/Verilog, 40 trajectoires du client et 744 requêtes MII autour des reculs. [Lot 26](docs/reports/store-20261231/README.md) avec 1 088 tests Rust, 245 tests Python et 160 simulations TX. Réutilisation des 43 500 comparaisons Rust/Verilog après contrôle des empreintes et journaux. [Preuves partielles](docs/formal-report.md) et [historique des lots](docs/status.md). |
| Régressions RFC | [281 scénarios sur 33 RFC](docs/reports/rfc-20261230/matrix.md) et [résultats des 12 bancs](docs/reports/rfc-20261230/README.md). Le [registre de 417 fiches](docs/reports/r02-20270101/registre.md) distingue les écarts et les limites. |
| À qualifier | Précision aux SFD, sélection, [réaction du PHY aux trames écourtées](docs/reports/s01-resume-20270101/README.md), associations et limiteur. Voir la [feuille de route](docs/feature-roadmap.md). |

Le serveur mixte accepte les clients sans clé et AES-CMAC, en classique et en xleave.
Le profil français utilise des amonts classiques et un port UDP dynamique par association.
Le profil scindé implémente le vote et le passage des secondes intercalaires. Leur
qualification physique reste ouverte. Le réseau est statique. NTS, les modes symétrique,
diffusion et contrôle sont hors profil. Voir les [régressions par RFC](docs/ntp-rfc-tests.md).

**Limites IP de la v1.** Les échanges NTP doivent arriver sans fragmentation.
Une requête fragmentée reste sans réponse et une réponse amont fragmentée
ne fournit aucune mesure. Le cas IPv6 atomique directement suivi d’UDP reste
accepté. Le filtre vérifie les options IPv4 sans les remettre à l’application.
Une requête IPv6 avec Hop-by-Hop ou Destination Options reste sans réponse.

Le [réassemblage, les options IPv4 avancées et le parcours des extensions IPv6](docs/feature-roadmap.md#r04--réassemblage-ipv4-et-ipv6-p2)
sont reportés en P2. IPsec (AH et ESP) est hors périmètre v1.

Le [serveur NTP mixte](docs/reports/r02-20270101/extensions/README.md)
accepte les extensions signées. En clair, envoyer exactement 48 octets de
charge NTP. Une extension en clair, même valide, laisse la requête sans réponse.

La [réception IPv4](docs/reports/r02-20270101/ipv4/README.md) accepte un TTL nul
à destination locale et rejette la diffusion dirigée du sous-réseau en source.
La discipline de l’horloge diffère de la référence NTPv4. La v1 ne revendique
pas la conformité intégrale d’un hôte IP ou d’un serveur secondaire NTPv4.

## Architecture

```mermaid
flowchart LR
  PHY1[DP83848J] -- MII RX --> mii_rx --> rx_path["rx_path<br/>(passage d'horloge,<br/>horodatage SFD)"] --> fcs_check --> eth_rx
  eth_rx --> arp
  eth_rx --> ipv4_rx
  eth_rx --> ipv6_rx
  ipv4_rx --> icmp_echo
  ipv4_rx --> udp4_rx
  ipv6_rx --> icmpv6["icmpv6<br/>(echo, NS/NA)"]
  ipv6_rx --> udp6_rx
  udp4_rx --> demux["ntp_demux<br/>(carte avec client)"]
  udp6_rx --> demux
  demux -- requêtes mode 3 --> ntp_server
  demux -- réponses mode 4 --> ntp_client
  ntp_client --> clock_filter --> selection --> servo
  servo -- trim / saut --> clock["DisciplinedClock<br/>(32.32 s)"]
  selection --> sync_state
  servo --> sync_state
  sync_state -- stratum, LI, refid --> ntp_server
  clock -- time --> rx_path
  clock -- time --> ntp_server
  clock -- time --> ntp_client
  ntp_server --> udp4_tx
  ntp_server --> udp6_tx
  ntp_client --> udp4_tx
  ntp_client --> udp6_tx
  udp4_tx --> ipv4_tx
  udp6_tx --> ipv6_tx
  arp --> tx_arb
  icmp_echo --> ipv4_tx
  icmpv6 --> ipv6_tx
  ipv4_tx --> tx_arb
  ipv6_tx --> tx_arb
  tx_arb --> eth_tx --> tx_path["tx_path<br/>(mémoire de trame,<br/>passage d'horloge)"] --> mii_tx -- MII TX --> PHY2[DP83848J]
  phy_init -. MDIO / reset .-> PHY1
```

Ce schéma fonctionnel regroupe les étages de transport. Sur le
[profil scindé](rtl/src/top_split32.rs), les horloges RX et TX du PHY
à 25 MHz sont distinctes de celle de la discipline. Les confirmations du SFD TX
reviennent au réseau par le [pont de transactions](rtl/src/split_clock.rs).

## Démarrage rapide

Prérequis : `git`, une chaîne Rust (`cargo`), Python 3 ; voir [docs/user-guide.md](docs/user-guide.md).

```sh
bash tools/setup.sh
cargo test --release --locked -p ntp_fpga
python3 -m unittest discover tools/golden
python3 -m unittest discover tools/golden/ntpclient
python3 -m unittest discover tools/mixed
cargo build --release --locked -p ntp_fpga --bin top_gen
target/release/top_gen out/serveur
target/release/top_gen out/mono --with-client
target/release/top_gen out/scinde --with-client --native32 --split-clocks
```

Les anciens profils intermédiaires `--transport32` et `--udp32` ont été retirés.
Les variantes serveur seul et stratum 2 utilisent les moteurs réseau natifs 32 bits.

Avant de construire pour un réseau réel, adaptez les adresses : [docs/config-guide.md](docs/config-guide.md).
Les valeurs par défaut (`config::Board`) sont des adresses de documentation (`192.0.2.0/24`,
`2001:db8::/32`) et des amonts fictifs.

## Plan du dépôt

| Chemin | Contenu |
|---|---|
| `rtl/src/` | crate Rust `ntp_fpga` : une unité TxHDL par fichier (`top.rs`, `top_client.rs`, `config.rs`, ...) |
| `rtl/src/bin/` | `top_gen` (Verilog de la carte), `gen_all` (un module), `formal_gen` (unités à prouver), `clock_sim` |
| `rtl/hdl/arty_top_board.v` | enveloppe de carte écrite à la main : MMCM, tampons d'horloge, séquence de reset, E/S du PHY |
| `rtl/tests/` | tests d'intégration et de système (simulation au cycle près) |
| `constraints/` | broches et délais d'E/S MII (`arty_a7_100.xdc`), notes de vérification |
| `tools/vivado/` | script de construction non interactif et contraintes de timing du top |
| `tools/golden/` | modèle de référence Python (protocole ; `ntpclient/` : filtre, sélection, servo, client) |
| `tools/formal/` | `prove.sh` (SymbiYosys), `contracts.py` (garanties/hypothèses) |
| `tools/setup.sh`, `tools/gen_verilog.sh`, `tools/estimate_resources.py` | clone de TxHDL, Verilog module par module, estimation de ressources |
| `tools/cargo/` | manifestes Cargo pointant vers les sources de TxHDL |
| `.github/workflows/` | définitions historiques, voir [validation locale](#ci) |
| `docs/` | documentation (ci-dessous) |

Cargo sert à simuler et à générer le Verilog. TxHDL amont utilise Bazel ; cette chaîne n'a pas été testée ici
(dépendance `filmil/bazel-rules-bid` bloquée par le proxy du conteneur où le projet a été écrit).

## Documentation

| Document | Contenu |
|---|---|
| [docs/user-guide.md](docs/user-guide.md) | prérequis, construction, choix de la carte, tests, preuves, table des modules |
| [docs/config-guide.md](docs/config-guide.md) | configurer adresses, amonts, limiteur de débit ; écrire son jeu de configuration |
| [docs/bringup.md](docs/bringup.md) | mise en service sur la carte, vérifications fonctionnelles, mesures, tableau de résultats |
| [docs/status.md](docs/status.md) | état, chiffres mesurés en simulation, limites, reste à faire |
| [docs/architecture.md](docs/architecture.md) | objectif, chaîne de données, décisions (statique, sans DHCP) |
| [docs/feature-roadmap.md](docs/feature-roadmap.md) | fonctionnalités à développer et estimation des tests RFC restants |
| [docs/roadmap.md](docs/roadmap.md) | découpage historique des tâches |
| [docs/formal.md](docs/formal.md), [docs/formal-report.md](docs/formal-report.md) | méthode et suivi des preuves formelles |
| [docs/research-network.md](docs/research-network.md) | idées adaptées de Forencich, Netnod et Taxi, et pistes de réduction des métadonnées |
| [docs/reports/split32/README.md](docs/reports/split32/README.md) | mesures du cœur NTP32 et des domaines 100/50/25 MHz |
| [docs/server-cmac.md](docs/server-cmac.md) | serveur mixte et provisionnement des clés AES-CMAC |
| [docs/resources.md](docs/resources.md) | estimation des ressources (Yosys, sans Vivado) |
| [docs/top-client-hooks.md](docs/top-client-hooks.md) | câblage du client dans le top stratum 2 |
| [docs/references.md](docs/references.md), [docs/questions.md](docs/questions.md) | projets de référence ; questions ouvertes |
| [docs/security.md](docs/security.md) | périmètre de confiance, risques ouverts et revue historique |
| [docs/timing.md](docs/timing.md) | marges de placement-routage par version et instrumentation |

## Sécurité

Réserver les images de banc au réseau de laboratoire autorisé. Le [serveur mixte](docs/server-cmac.md)
répond sur 48 octets en clair et 68 avec AES-CMAC. Les clés serveur ne configurent
pas les amonts. Le quota de huit admissions par compteur et par seconde NTP laisse
passer des réponses supplémentaires et des KoD. Consulter [la revue](docs/security.md)
avant toute qualification hors laboratoire.

## CI

Le projet privilégie la validation locale. Les fichiers GitHub Actions historiques
conservent leurs déclencheurs. Vérifier leur état côté dépôt avant toute publication.
Les [commandes locales](docs/reports/audit-20261230/README.md) couvrent les tests et
les preuves ciblées. Pour chaque candidat matériel, refaire le placement-routage
Vivado à 100/50/25 MHz avec 50 ps d’incertitude de hold et la même instrumentation.
