# Régression matérielle après fusion des files de métadonnées

La carte Arty A7-100T est programmée en JTAG volatil avec le bitstream du commit `a230cc8` (SHA-256 `9ec605f4e8454f769ea502220deb37e2578fc9b6196e148d505b83a98d167838`), qualifié dans le [rapport Vivado](../ipv6-prefix-chain-20261219/README.md). Ce bitstream intègre aussi les optimisations de T3, du filtre et des descripteurs du commit `8d1b357`. La référence est le bitstream `f68daa4` encore actif au début de la campagne. Les deux images utilisent les quatre amonts français, 1 024 clés de test et l'instrumentation UART.

La référence a été mesurée à nouveau juste avant le chargement. La programmation JTAG s'est achevée à 19:40:50 (heure locale). À 19:41:14, les réponses IPv4 et IPv6 confirmaient déjà la strate 2, LI=0 et l'Origin correct. Cette image reste active sur la carte.

## Méthode

Les mêmes profils et cadences que la [campagne précédente](../board-regression-f68daa4/README.md) sont repris sur l'interface Ethernet physique du PC. Les tirs NTP utilisent le générateur de charge PC étendu avec Npcap, vérification AES-CMAC et clients IPv4/IPv6 distincts. Le ntpperf natif disponible ne prend pas en charge les profils IPv6 et CMAC de cette campagne. Aucun changement de configuration réseau ni port miroir. La synchronisation et la passerelle sont vérifiées avant et après chaque tir.

## ICMP

30 tirs par version, soit 240 000 requêtes chacun, à 10, 50 ou 90 Mbit/s demandés en trafic régulier ou par rafales. Les réponses sont vérifiées par numéro de séquence, charge et checksum.

| Trafic | Requêtes/version | Réponses PC référence | Réponses PC candidat | Requêtes FPGA candidat |
|---|---:|---:|---:|---:|
| IPv4, 32 octets | 60 000 | 35 452 | 35 915 | 60 000 |
| IPv6, 32 octets | 60 000 | 41 990 | 42 471 | 60 000 |
| Mixte, 63/511/1452 octets | 120 000 | 114 439 | 115 061 | 120 000 |
| Total | 240 000 | 191 881 | 193 447 | 240 000 |

Chaque tir des deux versions présente autant de requêtes ICMP traitées que de requêtes soumises et au moins autant de SFD TX. Aucune erreur FCS ou underrun MII TX et aucune réponse ICMP invalide ou dupliquée. Les pertes de capture des petits paquets à forte cadence restent comparables et se situent après le SFD TX mesuré. Les résultats à 10 Mbit/s présentent zéro perte PC. Les 400 pings de mesure de latence par version réussissent.

| Trafic | P50 référence (ms) | P50 candidat | P95 référence | P95 candidat |
|---|---:|---:|---:|---:|
| IPv4 32 octets | 0,295 | 0,312 | 0,445 | 0,465 |
| IPv4 1452 octets | 0,533 | 0,521 | 0,705 | 0,648 |
| IPv6 32 octets | 0,332 | 0,328 | 0,522 | 0,490 |
| IPv6 1452 octets | 0,601 | 0,543 | 0,806 | 0,700 |

Les latences de ping incluent le chemin PC et le réseau local. Les détails et compteurs NIC sont disponibles dans [la référence](before-icmp.csv) et [le candidat](after-icmp.csv).

## NTP

26 tirs par version, avec 4 257 600 requêtes chacun. Pour chaque famille et mode d'authentification, les tirs classiques utilisent 16 384 clients, à 10 000 req/s et à 50/90 Mbit/s demandés. Le dernier palier est également testé par rafales. Les tirs xleave utilisent 2 048 associations à 24 000 req/s et 16 384 associations par rafales au dernier palier. Deux tirs supplémentaires vérifient les extensions signées en IPv4 et IPv6.

| Profil | Requêtes/version | Pertes PC référence | Pertes PC candidat | Horaires candidat | KoD candidat | Charge effective maximale candidat (Mbit/s) |
|---|---:|---:|---:|---:|---:|---:|
| IPv4 clair | 1 154 628 | 0 | 0 | 619 894 | 534 734 | 84,686 |
| IPv4 CMAC | 1 117 710 | 0 | 0 | 688 161 | 429 549 | 90,024 |
| IPv6 clair | 997 518 | 7 182 | 4 895 | 565 341 | 427 282 | 90,024 |
| IPv6 CMAC | 987 744 | 0 | 0 | 637 776 | 349 968 | 89,998 |
| Total | 4 257 600 | 7 182 | 4 895 | 2 511 172 | 1 741 533 | — |

Les 26 tirs de chaque version ont zéro réponse invalide, mauvaise authentification, doublon ou désynchronisation. Tous les compteurs NTP RX, métadonnées de réponse et MII TX attestent au moins autant de transactions que de requêtes soumises. Les compteurs FCS et underrun sont restés à zéro. Les quelques transactions supplémentaires correspondent au trafic de fond. Le nombre de KoD dépend du cadencement et des fenêtres du limiteur actif. La charge IPv4 claire effectivement injectée est inférieure à 90 Mbit/s à cause du générateur PC. Les valeurs sont dans [la référence](before-ntp.csv) et [le candidat](after-ntp.csv).

| Xleave, 2 048 associations | Hits référence | Hits candidat | Replis référence | Replis candidat |
|---|---:|---:|---:|---:|
| IPv4 clair | 49 676 | 48 877 | 0 | 0 |
| IPv4 CMAC | 55 141 | 53 939 | 0 | 0 |
| IPv6 clair | 55 686 | 55 710 | 82 | 79 |
| IPv6 CMAC | 55 722 | 55 791 | 26 | 0 |

Les hits des quatre tirs concordent avec les compteurs matériels et les différences suivent principalement la répartition des KoD.

### Vérification des pertes IPv6 côté PC

Sur la référence, 7 182 réponses sont manquantes au PC pendant la rafale xleave IPv6 claire. Le candidat présente 92 et 4 803 réponses manquantes pendant deux tirs IPv6 clairs classiques (50 Mbit/s régulier et 90 Mbit/s par rafales). Dans chacun des trois cas, les compteurs NTP RX, métadonnées TX et SFD TX sont complets. La capture Npcap ne signale aucun drop.

Les trois tirs sont répétés trois fois chacun sur le candidat, dans les mêmes conditions. Les neuf tirs présentent zéro perte sur **1 930 959 requêtes**, 1 103 921 réponses horaires et 827 038 KoD. Les neuf compteurs NIC de rejet et d'erreur, ainsi que FCS et underrun, restent à zéro. L'anomalie de capture n'a pas été reproduite. Les résultats détaillés sont dans [les tirs supplémentaires](recheck-ntp.csv).

Au total, le candidat a traité 6 188 559 requêtes NTP et 240 000 requêtes ICMP dans cette campagne. Les compteurs matériels sont complets sur tous les tirs. Aucune régression fonctionnelle FPGA n'est détectée. Les pertes ponctuelles côté PC observées après le SFD restent un phénomène du chemin de réception externe à caractériser.

À l'issue de la campagne, les réponses de contrôle restent en mode serveur VN4, strate 2, LI=0 et Origin correct en IPv4 et IPv6. Les compteurs FCS et MII TX underrun sont toujours à zéro.
