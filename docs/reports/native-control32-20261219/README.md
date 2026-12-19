# ARP, ICMPv4 et ICMPv6/NDP natifs 32 bits

La révision `755b714` remplace les convertisseurs intermédiaires des trois
branches de contrôle par des moteurs 32 bits. Les trames Ethernet, IP, UDP,
NTP, ARP et ICMP utilisent ainsi des mots de quatre octets dans le cœur
réseau. Les interfaces physiques MII conservent leur largeur et leurs
convertisseurs de frontière.

## Validation fonctionnelle et débit

Les [39 scénarios ciblés](replay.csv) ont réussi en Rust et en rejeu Verilog
strict, représentant 112 bancs. Ils couvrent les trames ARP tronquées, les
options NDP invalides, les checksums ICMP corrompus, les quatre positions de
dernier octet, les blocages de sortie et les rafales mixtes avec NTP/xleave.

Les suites Rust complètes des deux architectures affectées sont également
validées ([211 tests](rust-top-results.csv), 63 pour `top_native32` et 148
pour `top_split32`). Les 68 tests complémentaires du générateur, ARP, ping4,
ICMPv6 et checksum 32 bits passent, ainsi que les trois nouveaux tests directs
des moteurs natifs. Le total de cette qualification est de 282 tests Rust
distincts sans échec restant, incluant la reprise du scénario PHY retardé.

Le banc Gigabit de rafale mixte ICMP/NTP précédemment mesuré à 1 762 mots
dans le FIFO RX atteint désormais un pic de **2 mots**. Toutes les réponses
valides attendues sont reçues. La capacité du FIFO reste dimensionnée pour
absorber les blocages de transmission.

Le test de démarrage avec indisponibilité du lien pendant 7 s utilise une
accélération temporelle de 4 000 au lieu de 50 000. Le taux de tentatives de
résolution à 50 000 fois le temps réel dépassait artificiellement le débit
du MII simulé et la file de trames faisait expirer les nonces avant leur SFD.
Le délai d'indisponibilité et la limite d'acquisition de 30 s sont inchangés.
Le scénario corrigé réussit en Rust et en Verilog.

## Vivado 2026.1

Profil Arty XC7A100T-1, quatre amonts français, 1 024 clés de test AES-CMAC,
instrumentation de charge et trois horloges MMCM. Le placement-routage
applique une incertitude de hold de 50 ps. Le Verilog généré à partir de la
révision finale est identique au Verilog routé, hors commentaires.

| Domaine | Fréquence | WNS (ns) | WHS (ns) |
|---|---:|---:|---:|
| Horodatage | 100 MHz | +2,541 | +0,024 |
| Réseau | 50 MHz | +2,862 | +0,026 |
| Servo/filtre | 25 MHz | +15,795 | +0,018 |
| Global, traversées incluses | — | +2,541 | +0,013 |

Tous les 66 058 nets à router sont routés, sans erreur. TNS et THS sont nuls.
Les contrôles DRC du bitstream comportent zéro erreur et les neuf avertissements
de configuration et de pipeline DSP déjà relevés précédemment.

| Ressources | Avant | Après | Delta | Occupation |
|---|---:|---:|---:|---:|
| LUT | 32 973 | 33 024 | +51 | 52,09 % |
| Registres | 42 688 | 42 075 | -613 | 33,18 % |
| Slices | 13 930 | 13 763 | -167 | 86,83 % |
| BRAM | 54 | 54 | 0 | 40,00 % |
| DSP | 4 | 4 | 0 | 1,67 % |

La référence est le [placement-routage post-co-simulation](../post-cosim-timing-20261219/README.md).
Le bitstream de charge est disponible localement sous
`out/native-control32/vivado/arty_ntp_load.bit` (SHA-256
`36124f800bc44288a7914578063c4faed8f4bfc356bea81c0c4efab1a08e7a9d`).
Les essais Gigabit ci-dessus sont des simulations.

## Validation ICMP sur l’Arty à 100 Mbit/s

Le 19 décembre 2026, l’Arty XC7A100T a été programmée par JTAG avec le
bitstream de référence post-co-simulation puis avec celui de `755b714`.
Chaque configuration a reçu 240 000 requêtes ICMP sur le LAN, en IPv4, IPv6
et trafic alterné, à 10, 50 ou 90 Mbit/s demandés (préambule, IFG et FCS
compris). Les charges utiles font 32, 63, 511 ou 1 452 octets. Chaque couple
est testé à débit régulier et avec des rafales espacées de 2 ms. Le débit
réel de l'injecteur est enregistré et peut être inférieur au débit demandé
pour les petites trames. La capture vérifie le numéro de séquence, la
longueur, le contenu de la charge utile et le checksum des réponses.

| Trafic | Débit demandé | Ancien, réponses PC | Nouveau, réponses PC |
|---|---:|---:|---:|
| IPv4, 32 octets | 10 Mbit/s | 100 % | 100 % |
| IPv4, 32 octets | 50 Mbit/s | 45,63 % | 45,55 % |
| IPv4, 32 octets | 90 Mbit/s | 30,81 % | 32,89 % |
| IPv6, 32 octets | 50 Mbit/s | 67,33 % | 65,42 % |
| IPv6, 32 octets | 90 Mbit/s | 40,56 % | 41,67 % |
| IPv4/IPv6, 63 octets | 50 Mbit/s | 100 % | 100 % |
| IPv4/IPv6, 63 octets | 90 Mbit/s | 79,66 % | 75,16 % |
| IPv4/IPv6, 511 ou 1 452 octets | 90 Mbit/s | 100 % | 100 % |

Le tableau montre les tirs réguliers. Sur les 30 tirs, les captures PC
recensent 191 816 réponses avant et 191 671 après sur 240 000 requêtes.
Aucun doublon, checksum invalide ou abandon signalé par Npcap.
Les différences de capture varient selon le cadencement effectif.

Douze tirs complémentaires de 10 000 requêtes chacun ont été mesurés
par UART pour chaque bitstream. Tous les ICMP attendus atteignent le
cœur FPGA et chaque tir présente au moins 10 000 SFD TX. Aucune erreur
FCS RX ou sous-alimentation MII TX. Sur la campagne complète du nouveau
bitstream, les compteurs ICMP progressent exactement de 120 000 pour
IPv4 et 120 000 pour IPv6 et le compteur SFD TX de 240 006 (trafic de
fond inclus). En conséquence, les résultats au PC ne permettent pas de
conclure à une hausse du débit ICMP du FPGA à 100 Mbit/s.

Un contrôle complémentaire du compteur RX unicast Windows
sur 10 000 échos IPv4 de 32 octets, à 79,11 Mbit/s effectifs, mesure
3 154 trames entrantes toutes causes confondues, pour 3 113 réponses
capturées. À 10 Mbit/s, 10 000 réponses sur 10 000 sont capturées et
10 071 trames entrantes comptées. À 89,87 Mbit/s avec des échos de
511 octets, 10 000 réponses sont également capturées et 10 101 trames
entrantes comptées. Les compteurs de rejet et d'erreur Windows restent
nuls. La perte intervient donc entre le SFD TX mesuré sur l'Arty et
le comptage RX Windows de la carte réseau du PC. Ces mesures ne localisent pas
la perte entre PHY, commutation et réception matérielle.

### Latence à faible charge

100 pings par famille et longueur, mesure aller-retour sur le PC en ms.

| Trafic | P50 avant | P50 après | P95 avant | P95 après |
|---|---:|---:|---:|---:|
| IPv4, 32 octets | 0,367 | 0,289 | 0,565 | 0,490 |
| IPv6, 32 octets | 0,318 | 0,313 | 0,502 | 0,486 |
| IPv4, 1 452 octets | 0,546 | 0,587 | 0,715 | 0,817 |
| IPv6, 1 452 octets | 0,546 | 0,547 | 0,717 | 0,756 |

Les 800 pings réussissent. La variation de la latence locale est de
l'ordre du bruit de mesure du PC et ne démontre pas un gain généralisé.
Le nouveau bitstream reste actif sur la carte ; une requête NTP finale
confirme le mode serveur 4, la strate 2 et LI=0.

Données : [référence](hardware-baseline.csv), [32 bits](hardware-native32.csv),
[UART référence](hardware-baseline-uart.csv), [UART 32 bits](hardware-native32-uart.csv),
[contrôle NIC](hardware-native32-nic.csv). Les lignes UART contiennent,
après le scénario, les deltas `rx_end`, `icmp4`, `icmp6`, `tx_enqueued`,
`mii_rx_sfd`, `mii_tx_sfd`, `fcs_error`, `mii_tx_underrun`. Les lignes
NIC contiennent les deltas RX unicast, RX rejet, RX erreur, TX unicast.
