# État du projet

Serveur NTP **stratum 2, IPv4 + IPv6**, entièrement en logique, sur Arty A7-100T, écrit en TxHDL (Rust → Verilog).

## Ce qui existe

**Une carte serveur complète** (`ArtyBoard`, 45 modules) et **une carte stratum 2 complète** (`ArtyBoardWithClient`, 52 modules), générées par `cargo run -p ntp_fpga --bin top_gen [-- --with-client]` dans `out/top/` (un fichier de netlist + wrapper de carte + liste de fichiers). Les deux sont simulées au cycle près, sur des broches MII simulées à 25 MHz réels, avec les trames des vecteurs de référence.

| Domaine | Modules |
|---|---|
| MAC / PHY | `mii_rx`, `mii_tx`, `rx_path` (passage d'horloge + horodatage SFD), `tx_path` (stockage de trame + horodatage), `fcs_check`, `crc32`, `phy_init` (reset + MDIO) |
| Ethernet / ARP / voisins | `eth_rx`, `eth_tx`, `tx_arb`, `arp` (avec expiration), `nbr_cache`, NS/NA dans `icmpv6` |
| IPv4 | `ipv4_rx`, `ipv4_tx`, `icmp_echo`, `udp4_rx`, `udp4_tx` |
| IPv6 | `ipv6_rx`, `ipv6_tx`, `icmpv6`, `udp6_rx`, `udp6_tx` |
| NTP serveur | `ntp_server` (réponses, limiteur de débit, KoD), `ntp_demux`, `ntp_reply_route` |
| NTP client / synchro | `ntp_client`, `clock_filter`, `selection`, `servo`, `sync_state`, `refid` |
| Horloge, config, top | `clock` (`DisciplinedClock`), `config` (statique, sans DHCP), `top`, `top_client`, `ip_arb`, `udp_arb` |

**Vérification**
- Les tests Rust couvrent les unités, les échanges de bout en bout et le MII simulé. La [matrice RFC](ntp-rfc-tests.md) recense 278 tests nommés sur 33 RFC, tous actifs. Les modèles Python se trouvent dans `tools/golden/` et `tools/golden/ntpclient/`.
- Le [suivi des preuves formelles](formal-report.md) couvre notamment la validation du checksum, la capture du cookie TX et l’équivalence des canaux Arty avec ceux de TxHDL.
- Le [profil français après routage Vivado](timing.md#sélection-et-redémarrage-du-filtre-18-décembre-2026) utilise 32 651 LUT, 42 397 bascules, 54 BRAM et 4 DSP avec le client, le serveur mixte et le diagnostic UART. Les 13 939 slices occupées représentent 87,94 % du FPGA. À 100/50/25 MHz, les minima globaux atteignent +2,635 ns en setup et +8 ps en hold avec 50 ps d’incertitude supplémentaire. La commande de capture de l’horodatage TX à 100 MHz limite le setup. Le minimum de hold se situe sur la traversée des échantillons de 50 vers 25 MHz. Les [estimations historiques](resources.md) décrivent les anciens profils.

## Mesuré en simulation
- Sur le MII simulé à 100 Mbit/s, l’écart absolu entre T3 et le SFD reste sous 20,03 ns sur les phases testées sans concurrence, avec et sans CMAC. En rafale ICMP, le T3 classique peut précéder le départ de 240,15 µs. Avec xleave, l’écart au SFD confirmé de la réponse précédente est de +4,89 à +5,12 ns. Ces mesures excluent le délai du PHY.
- Servo (modèle fermé, poll 64 s, bruit 100 µs) : décalage de 50 ms absorbé sans saut, de 500 ms par un saut, dérive de 50 ppm apprise à 0,3 ppm, résiduel < 1 ms.
- Synchronisation de bout en bout : après 4 réponses d'amont, le servo saute l'horloge réelle du montant commandé, et le serveur répond en stratum amont + 1, LI 0.
- Débit : une requête de 48 octets traitée en 98 cycles, contre ≈ 917 disponibles au débit ligne.

## Hypothèses et limites connues
- **Configuration statique uniquement** (pas de DHCP/BOOTP/DHCPv6), adresse IPv6 globale statique, pas de SLAAC.
- Le profil mixte accepte des clients sans clé et des clients AES-CMAC avec une table de 1 024 clés. Le serveur prend en charge xleave. Le mode entrelacé client est disponible dans le profil Chrony. La seconde intercalaire est implémentée dans le profil scindé et sa mesure physique reste à qualifier. NTS et les modes symétrique et diffusion restent hors du profil implémenté.
- Les caches ARP et voisins ne vieillissent pas (`flush` possible).
- Le client du profil scindé utilise le T1 confirmé au SFD TX. Le profil français choisit un port local dans la plage dynamique à la première émission de chaque association et le conserve pour les sondages suivants. Le port distant reste 123.
- Le client écarte les réponses horaires dont la date de référence est postérieure à T3. La sélection et l’état publié prennent en compte le signe du délai racine.
- Le chemin natif 32 bits valide les longueurs des champs d’extension. Le client amont avec clé vérifie le tag AES-CMAC sur l’en-tête et les extensions en IPv4 et IPv6. Le serveur mixte vérifie également les extensions signées en IPv4 et IPv6 et émet des réponses de 48 ou 68 octets. Les régressions et les limites sont consignées dans [l’inventaire RFC](ntp-rfc-tests.md).
- Le profil scindé a été placé, routé et chargé en SRAM sur l'Arty A7-100T. Les marges dépendent de l’image, du profil d’instrumentation et des contraintes. Voir [les rapports Vivado](timing.md) et [la mise en service](bringup-debug.md).

## Image actuellement chargée sur l’Arty

Le 18 décembre 2026, le bitstream du commit `343bee0` a été chargé par JTAG avec quatre amonts français et 1 024 clés de banc. La carte fonctionne en strate 2. Les extensions signées en IPv4 et IPv6, y compris les paquets de taille MTU et les échanges xleave, ont été validées avant et après la campagne. Celle-ci totalise 2 363 392 réponses sur autant de requêtes et atteint 99,14 Mbit/s avec 16 384 clients. Les 1 181 696 tags de réponse signée sont valides. [Mesures détaillées](timing.md#image-française-et-charge-avec-extensions-signées-18-décembre-2026)

## Image avec validation des extensions et ports amont dynamiques

Vivado 2026.1 a placé et routé le commit `98f3c31` pour l’Arty A7-100T,
avec quatre amonts français, 1 024 clés de test et l’instrumentation de charge.
Le budget de hold est de 50 ps pour chacune des trois horloges.

| Chemins après routage | Setup minimal | Hold minimal |
|---|---:|---:|
| Horodatage, 100 MHz | +1,242 ns | +30 ps |
| Réseau, 50 MHz | +2,071 ns | +24 ps |
| Synchronisation, 25 MHz | +19,000 ns | +19 ps |
| Ensemble du design, traversées incluses | **+1,070 ns** | **+5 ps** |

Le routage se termine sans erreur. Le design occupe 38 334 LUT sur 63 400
(60,46 %), 43 477 bascules, 52,5 tuiles BRAM et 4 DSP. La suite Rust compte
1 353 succès, 0 échec et 3 tests ignorés. Les 109 tests Python passent.

Le bitstream `arty_ntp_load.bit` a été chargé en SRAM par JTAG le
16 décembre 2026. La carte a retrouvé la strate 2. Les modes classique et
xleave ont fonctionné en IPv4 et IPv6, sans clé et avec les clés de test
1 et 1 024. Rapports et journaux locaux dans `out/vivado_ntp_ports_t1/`.

## Image des corrections RFC

Vivado 2026.1 a placé et routé le commit `3ab7015` pour l’Arty A7-100T,
avec quatre amonts français, 1 024 clés de test et l’instrumentation de charge.
Le flux applique 50 ps d’incertitude de hold aux trois horloges. Le routage
se termine sans erreur et aucun endpoint interne n’est dépourvu de contrainte.

| Chemins après routage | Setup minimal | Hold minimal |
|---|---:|---:|
| Horodatage, 100 MHz | +1,395 ns | +27 ps |
| Réseau, 50 MHz | +2,011 ns | +6 ps |
| Synchronisation, 25 MHz | +16,913 ns | +44 ps |
| Ensemble du design, traversées incluses | **+1,064 ns** | **+6 ps** |

L’image utilise 37 998 LUT sur 63 400 (59,93 %), 43 091 bascules
(33,98 %), 52,5 tuiles BRAM sur 135 et 4 DSP. Le bitstream
`arty_ntp_load.bit` a été chargé en SRAM par JTAG le 16 décembre 2026.
La carte a retrouvé la strate 2 après redémarrage. Les échanges classiques
et xleave ont réussi en IPv4 et en IPv6, sans clé et avec les clés de test
1 et 1 024. Les rapports et les journaux locaux sont dans
`out/vivado_rfc_corrections/`.

## Validation des corrections RFC en copie de travail

Vivado 2026.1 a placé et routé le profil français scindé sur l’Arty A7-100T,
avec 1 024 clés synthétiques et l’UART de diagnostic. Le flux applique
50 ps d’incertitude de hold à chacune des trois horloges internes.

| Chemins après routage | Setup minimal | Hold minimal |
|---|---:|---:|
| Horodatage, 100 MHz | +1,232 ns | +25 ps |
| Réseau, 50 MHz | +2,175 ns | +24 ps |
| Discipline, 25 MHz | +10,979 ns | +32 ps |
| Ensemble du design, traversées incluses | **+1,185 ns** | **+15 ps** |

Le rapport indique 37 315 LUT sur 63 400 (58,86 %), 41 261 bascules,
52,5 tuiles BRAM et 4 DSP. Les 67 987 nets à router sont tous routés.
Le bitstream de diagnostic a été généré sans erreur DRC. Il contient
des clés synthétiques et reste un artefact local de validation.
Rapports dans `out/rfc-regression-timing/vivado/reports/`.

## Constats de la rédaction du guide de mise en service (T5.4)
- **L'asymétrie de latence du PHY est invisible à NTP** : une carte à la fois client et serveur du même hôte ramène l'offset vu par l'hôte à environ 0 quel que soit le biais d'horodatage. Seule la somme des latences RX + TX est observable ; les biais ne peuvent pas être réglés par le seul offset. `docs/bringup.md` §5.3 donne le raisonnement (à confirmer) ; le design n'a pas de sortie PPS.
- **Le servo ne saute l'horloge qu'à l'état initial.** Ensuite un grand décalage est résorbé en glissement (500 ppm au plus, soit 0,5 ms par seconde) ; pendant ce temps `synced = 0`. Un nouveau saut demande un reset.
- La politique serveur permet les réponses RATE ou le rejet silencieux. Le client applique un recul borné pour RATE et suspend l’association concernée pour DENY ou RSTR.
- Les requêtes de contrôle `ntpq` (mode 6) ne reçoivent pas de réponse : le serveur ne traite que le mode 3.
- Avec la config `Board`, l'amont IPv6 passe par `fe80::1` : `2001:db8::1` n'est pas dans le /64 de la carte.
- Le script `build.tcl` écrit le bitstream avant le verdict de timing : un échec laisse quand même un `arty_ntp.bit`.

## Interopérabilité avec un vrai client (chrony 4.9)
Voir `docs/chrony-interop.md` : le design simulé cycle par cycle, branché à un vrai `chronyd` (temps virtuel couplé à la simulation), est **sélectionné par chrony** en stratum 2 (reach 377, aucune ligne Invalid/Unacceptable), toutes les réponses sont exactes à l'octet, les champs vus par chrony (stratum, précision −24, dispersion racine, Reference ID) sont ceux attendus ; en stratum 16 chrony ne le sélectionne pas. L'offset résiduel mesuré par chrony (+4 ns, σ 0) correspond aux erreurs de timestamp de la simulation. **Limites : IPv4 seulement** (le conteneur n'a pas de sockets IPv6), une seule paire de phases MII, ni latence du PHY ni pile de l'hôte, la carte avec client non testée avec chrony. Reproduction : `tools/chrony/build.sh && tools/chrony/run.sh` (environ 5 minutes).

## Reste à faire
1. Rejouer le placement-routage sur chaque image candidate avec le budget de 50 ps et mettre à jour [les mesures](timing.md).
2. Relancer les mesures longues contre Chrony et la caractérisation de l’asymétrie du PHY sur carte.
3. **Revue de sécurité** (T5.5) : réflexion/amplification (réponse ≤ requête, limiteur par source), usurpation.
4. **Preuves formelles restantes** : `docs/formal-report.md`.
5. Documentation utilisateur finale (T5.6).
