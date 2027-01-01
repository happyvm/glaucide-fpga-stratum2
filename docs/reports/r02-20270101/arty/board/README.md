# R02 · Essais sur Arty du 1er janvier 2027

**Image SFD du commit `04b5920` sur Arty A7-100T.** Le [second routage](../README.md) utilise les clés de test historiques du banc. Le chargement JTAG de ce [bitstream](../image.sha256) a pris 2,192 s et s’est terminé à 20 h 34 min 06 s UTC. Vivado a confirmé DONE interne et externe à 1 et CRC_ERROR à 0. Chargement en mémoire volatile, flash inchangée.

## Démarrage

Les [relevés UART](acquisition.csv) datent les premières observations à partir de la fin de la programmation. Le PHY signale le lien à environ 2 s. Les quatre amonts répondent, puis le premier réglage réinitialise la validité des mesures. Vers 24 s, les quatre amonts de strate 1 sont valides et le serveur se déclare synchronisé après 31 réponses à 31 sollicitations. La télémétrie est rafraîchie à 1 Hz. Les fractions de seconde des relevés correspondent à leur arrivée sur le PC. Les premières requêtes du banc après synchronisation confirment la strate 2.

## Comparaison à charge identique

Les deux images servent chacune 352 réponses valides à 352 requêtes, dont 176 signées. Les [paliers](rates.csv) comportent 32, 128 et 192 requêtes à respectivement 2, 8 et 12 requêtes par seconde au maximum. Chaque profil compte 88 mesures par image. Le diagnostic historique `73712ac` correspond à l’image documentée avant l’intervention. La programmation d’origine n’a pas été relue pour comparaison binaire.

| Profil | Médiane initiale | Médiane R02 | p95 initial | p95 R02 |
|---|---:|---:|---:|---:|
| IPv4 clair | 10,105 µs | 10,105 µs | 10,125 µs | 10,125 µs |
| IPv4 signé | 16,725 µs | 16,725 µs | 16,745 µs | 16,745 µs |
| IPv6 clair | 11,825 µs | 11,835 µs | 11,845 µs | 11,845 µs |
| IPv6 signé | 18,455 µs | 18,450 µs | 18,465 µs | 18,465 µs |

Les p95 observés entre SFD RX et SFD TX coïncident à la précision affichée. La plus grande variation de médiane est de 10 ns en IPv6 clair. Cette comparaison porte sur un seul passage par image.

## Tenue du service

Le palier prolongé ajoute 1 696 réponses en 141,6 s à une cadence plafonnée à 12 requêtes par seconde. Il couvre 12 échanges amont réussis. Les p95 internes des quatre profils restent identiques à ceux du tableau. Les p95 du RTT mesuré par le client vont de 652 à 723 µs. Ils incluent les délais du LAN et du poste de mesure.

Au total, **2 048 réponses valides sur 2 048 sur l’image R02**, dont 1 024 signées, soit 512 par profil. Les 2 048 mesures SFD ont été récupérées dans l’ordre attendu sans écrasement du tampon UART. Aucun RATE, aucune réponse désynchronisée, aucune erreur FCS, aucune rupture d’émission ni mesure SFD invalide. Les 235 relevés UART couvrent le démarrage et les essais. Après acquisition, le serveur reste synchronisé sur tous les relevés. À la fin de la campagne, 43 réponses amont pour 43 sollicitations depuis le redémarrage.

## Méthode et limites

Un client utilise une socket UDP par famille sur le LAN partagé, avec une seule requête en attente. Il alterne IPv4 clair, IPv6 clair, IPv4 signé et IPv6 signé. Les échanges NTPv4 classiques utilisent 48 ou 68 octets. Le client contrôle le mode serveur, LI nul, la strate 2, la date d’origine et la cohérence des dates T2 et T3 sur chaque réponse. Il vérifie aussi l’identifiant et le tag AES-CMAC des réponses signées. Une seule clé du jeu privé est exercée. Un refus, un délai dépassé ou une anomalie de télémétrie interrompt la série.

Les [statistiques en microsecondes](latency.csv) distinguent le RTT du client, le RTT diminué de T3 − T2 et la latence interne lue avec le [décodeur SFD](../../../../../tools/ntpperf/sfd_latency.py). Le client mesure le RTT autour de l’envoi et de la réception, hors calcul et vérification de signature. Le p95 est la valeur de rang ⌈0,95 × N⌉ dans la série triée. La [télémétrie](telemetry.csv) est globale. Sur chacune des deux images, elle compte une requête IPv4 supplémentaire pendant la comparaison, soit 353 réponses d’heure pour 352 sondes. Trois requêtes IPv4 supplémentaires apparaissent pendant le palier prolongé. Le compteur global atteint ainsi 2 052 réponses sur R02. Seuls les échantillons identifiés par la sonde entrent dans le tableau.

Le banc sur LAN partagé vérifie le service à cadence modérée. Les [cas à 100 Mbit/s](../simulation/README.md) sont simulés. Le [trafic ICMP à 89,92 Mbit/s du 19 décembre](../../../sfd-latency-20261219/README.md) concernait l’ancienne image. La précision absolue de T3 aux broches et les performances de la nouvelle image à saturation sur lien isolé restent à mesurer.
