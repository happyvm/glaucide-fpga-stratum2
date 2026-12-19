# Régression matérielle après compactage des canaux — 19 décembre 2026

La carte Arty A7-100T est programmée avec le bitstream du commit `f68daa4` (SHA-256 `71fa50c0d77da65f87d8c69cd46bfda7742f1e1650bb4d37645bb251d5b99ebd`), qualifié dans le [rapport Vivado précédent](../channel-metadata-20261219/README.md). La référence A/B est le bitstream `b9d9c52` effectivement chargé avant cette campagne, avec les mêmes quatre amonts français, 1 024 clés de test et l'instrumentation UART. Le dernier chargement JTAG de `f68daa4` s'est achevé vers 18:08:06 (heure locale). À 18:08:32, les réponses NTP IPv4 et IPv6 portaient déjà la strate 2 et LI=0. L'image reste active sur la carte.

## Méthode

Les tirs utilisent le PC Windows et son interface Ethernet physique comme dans les campagnes précédentes. Les profils de charge NTP classiques et xleave sont exercés avec le générateur PC étendu (Npcap, adresses synthétiques et vérification AES-CMAC), car le ntpperf natif disponible ne prend en charge que les destinations et réseaux sources IPv4 et ne propose pas ces modes AES-CMAC. Aucun changement de réseau ni port miroir. La passerelle et la synchronisation sont contrôlées avant et après chaque tir. Aucun incident n'a déclenché ces protections.

Le banc historique `XFastProfileLoad` réutilisait des cookies même lorsque le mode classique était demandé. Ce défaut local a été corrigé pour n'insérer un cookie que si `Interleaved` est vrai. Les 18 tirs classiques de référence ont été rejoués après restauration temporaire de l'ancien bitstream. Les huit tirs xleave précédents utilisaient déjà le mode voulu. Les résultats classiques retenus vérifient explicitement zéro tentative xleave, zéro hit et zéro repli. La copie corrigée du banc et les relevés bruts sont conservés dans `out/board-regression-f68daa4/`. Les clés ne sont pas publiées.

## ICMP

30 tirs par version, soit 240 000 requêtes chacun. IPv4 et IPv6 (32 octets), puis trafic alterné IPv4/IPv6 (63, 511 et 1 452 octets), à 10, 50 ou 90 Mbit/s demandés, en émission régulière ou par rafales. Les réponses sont validées par numéro de séquence, charge et checksum.

| Trafic | Requêtes/version | Réponses PC avant | Réponses PC après | Requêtes FPGA après |
|---|---:|---:|---:|---:|
| IPv4, 32 octets | 60 000 | 35 307 | 35 111 | 60 000 |
| IPv6, 32 octets | 60 000 | 40 872 | 41 627 | 60 000 |
| Mixte, 63/511/1452 octets | 120 000 | 114 799 | 115 005 | 120 000 |
| Total | 240 000 | 190 978 | 191 743 | 240 000 |

Le FPGA a traité les 240 000 requêtes de chaque image et tous les tirs ont au moins autant de SFD TX que de requêtes (les compteurs TX incluent quelques trames de fond). Aucune erreur FCS ou underrun MII TX et aucune réponse ICMP invalide ou dupliquée. Les pertes de capture des petits paquets à forte cadence restent comparables à la [qualification ICMP précédente](../native-control32-20261219/README.md) et se produisent après le SFD TX mesuré. Les 400 pings de mesure de latence par version réussissent. Les données détaillées et compteurs NIC sont disponibles dans [la référence](before-icmp.csv) et [la nouvelle image](after-icmp.csv).

| Trafic | P50 avant (ms) | P50 après | P95 avant | P95 après |
|---|---:|---:|---:|---:|
| IPv4 32 octets | 0,358 | 0,297 | 0,536 | 0,514 |
| IPv4 1 452 octets | 0,690 | 0,536 | 1,287 | 0,672 |
| IPv6 32 octets | 0,469 | 0,310 | 0,708 | 0,494 |
| IPv6 1 452 octets | 0,605 | 0,545 | 0,749 | 0,722 |

Ces latences de ping incluent le chemin PC et le réseau local. Elles ne constituent pas une mesure isolée du pipeline FPGA.

## Charge NTP

26 tirs par version, soit 4 257 600 requêtes chacune. Pour chacun des quatre profils IPv4/IPv6, clair/CMAC, les tirs classiques utilisent 16 384 clients, à 10 000 req/s et à 50/90 Mbit/s demandés ; le dernier palier est également testé par rafales. Les tirs entrelacés utilisent 2 048 associations à 24 000 req/s et 16 384 associations par rafales à 90 Mbit/s demandé. Deux tirs supplémentaires vérifient les extensions signées en IPv4 et IPv6. Les fenêtres d'émission visent trois secondes chacune.

| Profil | Requêtes/version | Pertes PC avant | Pertes PC après | Horaires après | KoD après | Charge après maximale (Mbit/s) |
|---|---:|---:|---:|---:|---:|---:|
| IPv4 clair | 1 154 628 | 13 027 | 0 | 621 662 | 532 966 | 82,30 |
| IPv4 CMAC | 1 117 710 | 0 | 0 | 671 481 | 446 229 | 90,02 |
| IPv6 clair | 997 518 | 1 548 | 0 | 585 119 | 412 399 | 90,03 |
| IPv6 CMAC | 987 744 | 2 045 | 0 | 649 956 | 337 788 | 90,00 |
| Total | 4 257 600 | 16 620 | 0 | 2 528 218 | 1 729 382 | — |

Les 26 tirs finaux ont capturé chacune des réponses, avec aucun mauvais MAC, réponse invalide, doublon ou réponse non synchronisée. Pour chaque tir, les compteurs NTP RX, métadonnées de réponse et MII TX attestent au moins autant de transactions que les requêtes soumises sur les deux versions. Les différences de quelques trames comprennent le trafic amont et de fond. Les compteurs FCS et underrun n'ont augmenté sur aucun tir. Le limiteur reste actif ; le nombre de KoD et de réponses horaires varie avec le cadencement et la position des fenêtres d'une seconde. Le générateur PC n'a atteint que 82,30 Mbit/s dans les tirs IPv4 clair de cette campagne, donc la comparaison de ce profil porte sur la charge effectivement injectée. Zéro perte PC sur la nouvelle campagne ne prouve pas une disparition permanente des pertes après l'interface MII.

| Xleave, 2 048 associations | Hits avant | Hits après | Replis avant | Replis après |
|---|---:|---:|---:|---:|
| IPv4 clair | 55 851 | 49 926 | 0 | 0 |
| IPv4 CMAC | 55 498 | 55 790 | 0 | 0 |
| IPv6 clair | 50 536 | 53 609 | 70 | 76 |
| IPv6 CMAC | 49 230 | 53 177 | 0 | 0 |

Les différences de hits suivent principalement les KoD, avec zéro perte sur ces huit tirs. Le profil IPv6 clair conserve un faible taux de repli comparable à la référence. Les hits observés côté PC concordent avec les compteurs matériels sur les tirs à 2 048 associations. Les détails par tir sont dans [la référence](before-ntp.csv) et [la nouvelle image](after-ntp.csv).

À l'issue de la campagne, les réponses de contrôle restent en mode serveur, VN4, strate 2, LI=0 et Origin correct en IPv4 et IPv6. La carte reste programmée en JTAG volatil avec `f68daa4`.
