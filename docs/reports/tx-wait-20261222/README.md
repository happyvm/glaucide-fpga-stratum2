# Attente des réponses NTP sous charge ICMP, 22 décembre 2026

Sur le RTL de `73712ac`, **un seul écho IPv4 reçu juste après la requête NTP signée suffit à reproduire le pic de 254–255 µs**. Il réserve le chemin de construction de la trame pendant sa réception, puis occupe le MII pendant son émission. Le palier habituel de 121–123 µs correspond à une réponse NTP déjà validée en mémoire TX qui attend la fin de l'écho précédent.

## Comparaison avec la carte

Les [relevés du 19 décembre](../sfd-latency-20261219/README.md) contiennent 29 réponses IPv4 CMAC sur 256 entre 253,565 et 253,765 µs et 32 IPv6 CMAC sur 256 entre 255,165 et 255,275 µs sous ICMP à 89,92 Mbit/s. Aucune des 512 réponses en clair sous charge ne dépasse 200 µs. Les mesures physiques donnent la durée totale. Les étapes internes ci-dessous proviennent du Verilog généré, simulé sur les broches MII.

Durées simulées en µs entre T2 et le SFD TX confirmé, avec les corrections du diagnostic. Chaque écho transporte 1 452 octets de données. Les trames RX sont séparées par l'intervalle minimal de 960 ns. Chaque ligne est un essai indépendant par profil.

| Ordre RX | IPv4 clair | IPv4 CMAC | IPv6 clair | IPv6 CMAC |
|---|---:|---:|---:|---:|
| NTP seul | 10,095 | 16,735 | 11,815 | 18,455 |
| ICMPv4 puis NTP puis ICMPv6 | 121,415 | 121,415 | 121,415 | 121,415 |
| ICMPv6 puis NTP | 123,055 | 123,055 | 123,055 | 123,055 |
| ICMPv6 puis NTP puis ICMPv4 | 123,055 | 253,575 | 123,055 | 255,175 |
| NTP puis ICMPv4 | 10,095 | 253,575 | 11,815 | 255,175 |

Cette expérience reproduit les durées caractéristiques. Les traces UART historiques ne donnent ni l'ordre RX exact autour de chaque sonde ni les arbitrages internes. La fréquence des pics dépend du trafic et de sa phase.

## Chronologie des transactions

Temps en µs depuis le front SFD RX simulé de la requête NTP. Les trois cas commencent par ICMPv6 puis NTP CMAC. Les deux colonnes de droite ajoutent ICMPv4 immédiatement après NTP. Les fronts bruts et les horodatages corrigés diffèrent ici d'environ 9 ns sur la durée totale.

| Événement | IPv4 sans écho suivant | IPv4 avec écho suivant | IPv6 avec écho suivant |
|---|---:|---:|---:|
| Métadonnées de réponse NTP acceptées | 12,193 | 12,193 | 13,813 |
| Écho suivant accepté par l'arbitre IPv4 | — | 14,773 | 16,373 |
| Écho suivant accepté par l'arbitre Ethernet | — | 14,813 | 16,413 |
| Dernier mot NTP signé accepté | 14,933 | 14,933 | 16,553 |
| Descripteur UDP déposé pour IP | 15,073 | 15,073 | 16,693 |
| Descripteur UDP pris par l'arbitre IP | 15,093 | **131,073** | 16,713 |
| En-tête Ethernet proposé par IP | 15,113 | 131,093 | 16,733 |
| En-tête pris par l'arbitre Ethernet | 15,133 | 131,113 | **132,713** |
| Dernier mot avec FCS produit | 15,793 | 131,813 | 133,513 |
| Trame NTP validée en mémoire TX (commit) | 15,853 | 131,873 | 133,573 |
| Pointeur publié à 25 MHz | 15,966 | 131,966 | 133,686 |
| Premier mot NTP sorti de la mémoire TX | 121,286 | 251,806 | 253,406 |
| SFD TX de la réponse NTP | **123,046** | **253,566** | **255,166** |

### Attente avant le commit

Le [serveur NTP](../../../rtl/src/ntp_server32.rs) publie les métadonnées avant la fin de la signature. Entre métadonnées et dernier mot, il faut 2,740 µs en CMAC et 0,240 µs en clair. Les émetteurs [UDP4](../../../rtl/src/udp4_tx32.rs) et [UDP6](../../../rtl/src/udp6_tx32.rs) attendent le message complet pour finaliser le checksum. Le descripteur IP part 140 ns après le dernier mot NTP.

L'[écho IPv4](../../../rtl/src/icmp_echo32.rs) demande une réponse dès le premier mot ICMP. Son checksum est vérifié en fin de trame. Dans les deux cas longs, il obtient IPv4 **300 ns avant** le dépôt du descripteur UDP. Les arbitres gardent leur sélection jusqu'au dernier mot, y compris pendant les cycles sans donnée entre deux mots reçus du MII.

- Pour NTP IPv4, le descripteur attend **116,000 µs** dans la file UDP vers [l'arbitre IPv4](../../../rtl/src/ip_arb32.rs). L'arbitrage Ethernet ne prend ensuite que 20 ns.
- Pour NTP IPv6, le descripteur passe en 20 ns au niveau IP. L'en-tête IPv6 attend **115,980 µs** devant [l'arbitre Ethernet](../../../rtl/src/tx_arb32.rs). Cet arbitre accepte l'en-tête au cycle réseau suivant le dernier mot de l'écho IPv4.

Dans les deux cas, la réponse perd 115,980 µs avant le commit par rapport à son profil à vide. L'écho IPv6 suivant demande le chemin environ 1,62 µs plus tard que son équivalent IPv4, ce qui laisse passer NTP signé dans les séquences testées.

### Attente après le commit

Le [magasin TX](../../../rtl/src/tx_words32.rs) libère les trames dans l'ordre des commits. Le transfert du pointeur prend 93 ou 113 ns dans ces essais. Aucun blocage pour mémoire pleine, saturation de cookies, abandon ou underrun n'a été détecté.

Dans le cas courant, l'écho précédent est déjà sur le lien. Le temps entre ses deux SFD successifs (écho puis NTP) correspond exactement au coût de l'écho sur le fil, préambule et intervalle intertrame compris. À 100 Mbit/s, il vaut 1 518 × 80 ns = 121,440 µs en IPv4 et 1 538 × 80 ns = 123,040 µs en IPv6. Son SFD TX tombe respectivement 34 ns avant ou 6 ns après le SFD RX de NTP.

Dans le cas long IPv4, l'écho suivant obtient Ethernet à 14,813 µs et fournit son dernier mot à 131,093 µs. Le commit NTP intervient à 131,873 µs, juste avant le SFD TX de cet écho à 132,126 µs. Le SFD NTP suit 121,440 µs plus tard. L'attente commit → SFD atteint donc **121,693 µs** en IPv4 et **121,593 µs** en IPv6. La suppression de l'écho précédent conserve ces durées.

## Contrôles de causalité et précision

- Avec ICMPv6 avant et ICMPv4 après, le balayage ajoute de 0 à 400 ns après NTP par pas de 40 ns. Le pic disparaît à +320 ns en IPv4 signé et +360 ns en IPv6 signé. Ces seuils dépendent des phases et de l'état des arbitres du banc.
- Avec 32, 512, 1 024 et 1 452 octets de données dans l'écho suivant, le délai brut IPv4 signé atteint respectivement 130,886, 169,286, 210,246 et 253,566 µs. Pour les petits échos, l'émission attend encore la fin de l'écho précédent. À 1 452 octets, le chemin de réception de l'écho suivant détermine à lui seul l'instant de son départ.
- Le T3 classique transmis précède le SFD TX confirmé de **236,835 µs** en IPv4 signé et **236,715 µs** en IPv6 signé pour les deux cas longs à intervalle minimal. À vide, T3 est 5,1 ns après le SFD confirmé sur cette phase. Le RTT NTP soustrait T3 − T2 et ne permet pas à lui seul de localiser cette erreur.

Une priorité NTP appliquée uniquement entre demandes simultanées arriverait trop tard dans ces cas. Pour étudier une correction, le point de décision utile se situe entre la disponibilité des métadonnées NTP et l'admission de l'écho, aux deux niveaux d'arbitrage. Le délai résiduel d'une trame déjà sur le fil reste à traiter séparément pour la précision de T3.

## Reproduction hors ligne

Depuis la racine du dépôt, avec TxHDL épinglé par le projet, Cargo 1.100.1, Python 3.14.8, OpenSSL 4.0.3 et Icarus Verilog 13.0.

```sh
bash tools/setup.sh
cargo build --release --locked -p ntp_fpga --bin top_gen
PYTHONPATH=. python3 docs/reports/tx-wait-20261222/measure.py > /tmp/tx-wait.csv
diff -u docs/reports/tx-wait-20261222/results.csv /tmp/tx-wait.csv
cargo test --release --locked -p ntp_fpga --test top_split32 server_t3_error -- --nocapture
```

Le [script](measure.py) exécute 50 scénarios sur le profil de simulation Board avec client, native32, horloges 100/50/25 MHz, MII 25 MHz, une clé publique de test et serveur en strate 16. Le [moniteur passif](watch.sv) observe le [banc MII](../../../rtl/hdl/tests/arty_channels_tb.sv) avec ses phases fixes. Il enregistre les transferts valid/ready, les commits et les confirmations. Chaque essai repart du reset. Le script contrôle le FCS, l'Origin, le tag éventuel et l'égalité entre le cookie confirmé et T2. Inverser un bit de ce cookie dans une trace de contrôle déclenche bien un échec. Les deux tests Rust ciblés passent également sur leurs propres phases et trafics.

Dans les [résultats](results.csv), les temps sont en ns. Les colonnes de meta à sfd et les événements des échos sont relatifs au SFD RX NTP. Les champs prev et following indiquent la famille IP de l'écho (0 pour absence). Les champs stamp_delta et t3_error donnent respectivement SFD TX confirmé − T2 et T3 − SFD TX confirmé. Les délais externes du PHY sont exclus.
