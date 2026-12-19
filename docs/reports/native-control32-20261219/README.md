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
Les essais Gigabit ci-dessus sont des simulations. La carte et le bitstream
sur le réseau physique restent à qualifier pour cette révision.
