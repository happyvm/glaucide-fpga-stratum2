# Plafonds de débit NTP par profil sur l'Arty, 19 décembre 2026

Campagne physique avec le bitstream de production b0fab50, Ethernet MII à 100 Mbit/s et horloges 100/50/25 MHz. Le PC Windows émet directement sur son interface Ethernet physique à 2,5 Gbit/s via WinPcap. Le FPGA, le limiteur, les clés de banc et les paramètres réseau restent identiques à la [qualification précédente](../pc-20261219/README.md).

Le binaire ntpperf natif de référence fournit les modes -B et -I en IPv4. Les essais ci-dessous utilisent le générateur Ethernet du PC pour couvrir également IPv6, les 1 024 clés AES-CMAC et les extensions signées. Le NAT WSL ne permet pas de conserver les 16 384 adresses synthétiques. Toutes les réponses signées sont vérifiées cryptographiquement.

Les paliers classiques utilisent 16 384 adresses. Les paliers xleave varient de 1 024 à 16 384 associations et utilisent les cookies T2 effectivement reçus. Le compteur matériel xleave est comparé aux réponses portant le timestamp d'origine entrelacé. Les réponses classiques de repli, les KoD et les premières requêtes sans historique sont comptés séparément. Les premières mesures xleave IPv4 clair utilisent une permutation des clients tournée par ronde. Les mesures suivantes conservent leur ordre afin de limiter les cookies périmés générés par anticipation dans le banc. Pour les derniers essais authentifiés à haut débit, le contrôle du CMAC est effectué sur toutes les réponses capturées après le tir pour éviter de retarder la mise à jour des cookies.

Le débit sur fil théorique inclut le préambule, le FCS et l'intervalle minimal entre trames. Les tailles des requêtes sont respectivement de 114, 134, 134 et 154 octets sur fil en IPv4 clair, IPv4 CMAC, IPv6 clair et IPv6 CMAC. Les extensions signées varient de 16 à 28 octets, soit 22 octets en moyenne. Les valeurs d'environ 100 à 101 Mbit/s proviennent de la durée mesurée côté PC et indiquent la saturation du lien nominal de 100 Mbit/s.

## Mode classique

Les maxima des colonnes sont indépendants. Le débit utile compte les réponses horaires de strate 2 avec LI égal à zéro. Le maximum sans KoD est un palier observé avec cette distribution de clients.

| Profil | Meilleur palier sans perte, req/s | Charge sur fil, Mbit/s | Débit utile maximal, réponses/s | Palier tout horaire sans KoD, req/s | Meilleur tir ≥10 s sans perte, Mbit/s |
|---|---:|---:|---:|---:|---:|
| IPv4 clair | 106 118 | 96,78 | 41 981 | 10 961 | 86,08 |
| IPv4 CMAC | 92 506 | 99,17 | 42 697 | 11 496 | 98,36 |
| IPv6 clair | 93 561 | 100,30 | 41 889 | 11 497 | 100,15 |
| IPv6 CMAC | 81 649 | 100,59 | 42 861 | 9 998 | 99,30 |
| IPv4 CMAC + extensions | 80 294 | 100,21 | 37 090 | 16 988 | 25,56 |
| IPv6 CMAC + extensions | 71 355 | 100,47 | 39 640 | 9 996 | 21,81 |

## Mode interleaved

Le trafic xleave à 16 384 clients comprend de nombreux replis classiques. Le pic xleave réel compte les réponses historiques uniques reçues par seconde au meilleur palier sans perte. La confirmation soutenue compte les tirs d’au moins 12 secondes.

| Profil | Charge maximale à 16 384 clients sans perte, Mbit/s | Requêtes/s au palier précédent | Pic xleave réel, réponses/s | Associations au pic | Charge au pic, req/s | Meilleur xleave ≥12 s, réponses/s | Xleave sans KoD, réponses/s |
|---|---:|---:|---:|---:|---:|---:|---:|
| IPv4 clair | 86,59 | 94 941 | 22 235 | 2 048 | 93 839 | 17 805 | 15 596 |
| IPv4 CMAC | 99,75 | 93 052 | 21 455 | 2 048 | 75 859 | 18 568 | 15 701 |
| IPv6 clair | 100,22 | 93 486 | 20 839 | 2 048 | 77 668 | 17 830 | 15 679 |
| IPv6 CMAC | 100,35 | 81 449 | 20 357 | 2 048 | 60 591 | 18 573 | 15 704 |
| IPv4 CMAC + extensions | 100,24 | 80 324 | 20 802 | 2 048 | 65 893 | 17 854 | 15 718 |
| IPv6 CMAC + extensions | 100,39 | 71 302 | 20 826 | 2 048 | 59 763 | 18 417 | 15 711 |

## Capacité du cache xleave

Le cache comporte 1 024 ensembles par partition, deux voies par ensemble, une partition indexée par adresse IP pour le mode clair et une autre par identifiant de clé pour le mode authentifié. Les tests à 24 000 requêtes/s montrent l’effet de sa capacité.

| Profil | 2 048 associations, xleave/s | 4 096 associations, xleave/s |
|---|---:|---:|
| IPv4 clair | 17 243 | 483 |
| IPv4 CMAC | 16 302 | 80 |
| IPv6 clair | 16 802 | 464 |
| IPv6 CMAC | 17 465 | 85 |

Le limiteur utilise 4 096 buckets partagés, chacun autorisant huit requêtes par seconde, avec une fraction de fuite de 1/16 au-delà. Les collisions entre adresses expliquent les KoD avant la saturation Ethernet pour ces trains de charge.

## Pertes et intégrité

- 161 tirs, 54 617 905 requêtes soumises, 54 560 572 réponses reçues, dont 26 042 971 horaires et 28 381 693 KoD.
- 57 333 réponses absentes au PC, soit 0,10497 %. Parmi elles, 57 319 appartiennent à des tirs où les compteurs NTP RX et MII TX attestent au moins autant de trames que les requêtes soumises.
- 0 MAC invalides, 0 réponses invalides, 0 doublons, 135 908 réponses non synchronisées, 0 erreurs FCS supplémentaires et 0 underruns MII TX supplémentaires.
- Synchronisation valide après 160/161 tirs.

| Tir avec perte | Requêtes envoyées | Réponses absentes au PC | NTP RX FPGA | MII TX FPGA |
|---|---:|---:|---:|---:|
| basic0-burstlong-004117 | 1 342 104 | 88 | 1 342 104 | 1 342 108 |
| basic0-wide-122807-005841 | 859 649 | 41 195 | 859 649 | 859 649 |
| basic1-reglong-004227 | 1 152 996 | 7 678 | 1 152 996 | 1 152 996 |
| basic2-88620-003509 | 354 480 | 126 | 354 480 | 354 480 |
| basic2-95150-003534 | 380 600 | 1 034 | 380 601 | 380 601 |
| basic2-reglong-004317 | 1 152 996 | 7 | 1 152 989 | 1 152 994 |
| basic3-burstlong-004349 | 993 504 | 7 | 993 497 | 993 497 |
| xl0-reg-confirmpeak-010230 | 1 069 080 | 5 696 | 1 069 080 | 1 069 084 |
| xl2-cache2-wire-005002 | 768 664 | 1 502 | 768 664 | 768 664 |

Les compteurs MII incluent quelques trames de fond et les compteurs UART sont échantillonnés avant et après le tir. Ces différences sont conservées dans le CSV. Un débit observé côté PC inférieur au plafond du lien peut aussi venir du générateur ou du cadencement de la capture. Les mesures identifient les meilleurs paliers physiques observés et les limites fonctionnelles du limiteur et du cache pour ces profils.

## Désynchronisation en fin de campagne

Le dernier tir de confirmation xleave IPv4 clair, lancé à 01:02:31 UTC pour 15 secondes, a commencé en strate 2. La sélection est passée du pair 0 au pair 3. Le banc a capturé 135 908 réponses non synchronisées (strate 16) pendant ce tir. Le banc a ensuite refusé de démarrer le palier suivant parce que le drapeau de synchronisation était bas.

Les quatre pairs sont restés valides, leur reach est resté à 255 et le compteur de requêtes amont manquées est resté à 145. La passerelle LAN répondait et le PHY indiquait le lien actif. Le dernier offset du servo était voisin de −1,5 ms, avec un jitter voisin de 0,38 ms. Le seuil anti-spike du servo (maximum de 1 ms et trois fois le jitter) est une piste cohérente à vérifier. L'état interne du servo n'est pas exposé par la télémétrie de ce bitstream, ce qui empêche d'attribuer définitivement la désynchronisation à cet état.

Les confirmations longues supplémentaires et le dernier tir IPv4 xleave à 16 384 associations ont été interrompus par cette protection. Les plafonds observés précédemment restent les mesures physiques disponibles, et Q03 reste ouvert sur le maintien de la synchronisation.

À 01:08:20 UTC, après plus de cinq minutes sans tirs, la carte était toujours non synchronisée. Les 20 nouvelles requêtes amont enregistrées depuis le relevé de fin de tir avaient reçu leurs réponses. Les quatre reach étaient encore à 255. La télémétrie de récupération est disponible dans [recovery.csv](recovery.csv).

[Détail des tirs et des compteurs](summary.csv). Les journaux, programmes de banc et relevés bruts sont conservés dans le répertoire local ignoré out/opt-sel-reset/mode-max. Les clés ne sont pas publiées. Q02 reste ouvert pour les mesures complètes de latence par profil et de précision sous charge.

**Suivi :** le [rapport de correction du servo](../servo-spike-holdover-20261219/README.md) documente la reproduction du défaut, le nouveau bitstream et la reprise des tirs interrompus.
