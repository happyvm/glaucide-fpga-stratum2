# Qualification de populations de clients NTP à poll 64 s

## Méthode

La campagne utilise le bitstream de l'Arty A7-100T du [correctif servo](../servo-spike-holdover-20261219/README.md), avec MII à 100 Mbit/s, quatre amonts français, 1 024 clés de banc AES-CMAC et configuration de limiteur inchangée. Les trames sont émises depuis l'interface Ethernet physique du PC Windows avec WinPcap. Les adresses synthétiques sont distinctes et les réponses sont associées aux requêtes à partir des adresses, ports et timestamps NTP. Les MAC signés sont vérifiés après capture.

Deux séries sont prévues pour les populations de 100 000, 250 000, 500 000 et 1 000 000 clients.

- Population mixte totale, répartie à parts égales entre IPv4 clair, IPv4 CMAC, IPv6 clair et IPv6 CMAC.
- Population entière dans chacun des quatre profils pris isolément.

Les clients IPv4 ont chacun une adresse synthétique distincte. Les clients IPv6 ont chacun une adresse dans un préfixe /64 distinct, conformément à la clé du limiteur IPv6. Les clés CMAC sont réutilisées sur les associations au-delà des 1 024 identifiants provisionnés. Les adresses et ports restent fixes entre les cycles d'une même population.

Chaque essai parcourt trois cycles de poll de 64 secondes. Le premier cycle émet des requêtes classiques et initialise les cookies. Le deuxième réutilise les cookies effectivement reçus pour les requêtes xleave au même rythme. Le troisième conserve la population et les cohorts de clients par seconde, mais concentre chaque cohort au début de sa seconde à une cadence demandée de 80 000 requêtes/s. Le rythme actif et la durée réellement observés sont rapportés. La première requête est classique lorsque le client n'a pas encore obtenu de cookie horaire.

La permutation des adresses est déterministe et répétable. La campagne mesure un poll stable de clients indépendants et des rafales cohérentes avec ce poll; elle ne représente pas une distribution aléatoire complète des réseaux de l'Internet. Aucun port miroir ni changement de configuration IP du PC n'est nécessaire.

## Population mixte

Dans les cellules « horaire / KoD / pertes », chaque chiffre est un nombre de réponses ou de requêtes distinctes pendant un cycle de poll. Une réponse de repli classique reste une réponse horaire valide.

| Clients au total | Classique régulier | Xleave régulier | Xleave en rafale | Xleave réel (régulier / rafale) | Replis (régulier / rafale) | Rafale active (req/s) |
|---:|---:|---:|---:|---:|---:|---:|
| 100 000 | 100 000 / 0 / 0 | 100 000 / 0 / 0 | 100 000 / 0 / 0 | 0 / 0 | 100 000 / 100 000 | 72 297 |
| 250 000 | 250 000 / 0 / 0 | 250 000 / 0 / 0 | 250 000 / 0 / 0 | 0 / 0 | 250 000 / 250 000 | 71 473 |
| 500 000 | 500 000 / 0 / 0 | 500 000 / 0 / 0 | 499 498 / 502 / 0 | 0 / 0 | 500 000 / 499 498 | 68 266 |
| 1 000 000 | 1 000 000 / 0 / 0 | 1 000 000 / 0 / 0 | 1 000 000 / 0 / 0 | 0 / 0 | 1 000 000 / 1 000 000 | 72 654 |

## Populations par profil isolé

| Profil | Clients | Classique régulier (horaire / KoD / pertes) | Xleave régulier (horaire / KoD / pertes) | Xleave en rafale (horaire / KoD / pertes) | Xleave réel (régulier / rafale) | Replis (régulier / rafale) | Rafale active (req/s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| IPv4 clair | 100 000 | 100 000 / 0 / 0 | 100 000 / 0 / 0 | 100 000 / 0 / 0 | 0 / 0 | 100 000 / 100 000 | 75 545 |
| IPv4 clair | 250 000 | 250 000 / 0 / 0 | 250 000 / 0 / 0 | 250 000 / 0 / 0 | 0 / 0 | 250 000 / 250 000 | 74 894 |
| IPv4 clair | 500 000 | 500 000 / 0 / 0 | 500 000 / 0 / 0 | 500 000 / 0 / 0 | 0 / 0 | 500 000 / 500 000 | 74 741 |
| IPv4 clair | 1 000 000 | 1 000 000 / 0 / 0 | 1 000 000 / 0 / 0 | 1 000 000 / 0 / 0 | 0 / 0 | 1 000 000 / 1 000 000 | 74 329 |
| IPv4 CMAC | 100 000 | 100 000 / 0 / 0 | 100 000 / 0 / 0 | 100 000 / 0 / 0 | 0 / 0 | 100 000 / 100 000 | 70 479 |
| IPv4 CMAC | 250 000 | 250 000 / 0 / 0 | 250 000 / 0 / 0 | 250 000 / 0 / 0 | 0 / 0 | 250 000 / 250 000 | 70 244 |
| IPv4 CMAC | 500 000 | 500 000 / 0 / 0 | 500 000 / 0 / 0 | 500 000 / 0 / 0 | 0 / 0 | 500 000 / 500 000 | 69 613 |
| IPv4 CMAC | 1 000 000 | 1 000 000 / 0 / 0 | 1 000 000 / 0 / 0 | 998 938 / 3 / 1 059 | 0 / 0 | 1 000 000 / 998 938 | 69 115 |
| IPv6 clair | 100 000 | 100 000 / 0 / 0 | 100 000 / 0 / 0 | 100 000 / 0 / 0 | 0 / 0 | 100 000 / 100 000 | 75 227 |
| IPv6 clair | 250 000 | 250 000 / 0 / 0 | 250 000 / 0 / 0 | 250 000 / 0 / 0 | 0 / 0 | 250 000 / 250 000 | 71 212 |
| IPv6 clair | 500 000 | 500 000 / 0 / 0 | 500 000 / 0 / 0 | 500 000 / 0 / 0 | 0 / 0 | 500 000 / 500 000 | 74 993 |
| IPv6 clair | 1 000 000 | 1 000 000 / 0 / 0 | 1 000 000 / 0 / 0 | 999 994 / 6 / 0 | 0 / 0 | 1 000 000 / 999 994 | 74 743 |
| IPv6 CMAC | 100 000 | 100 000 / 0 / 0 | 100 000 / 0 / 0 | 100 000 / 0 / 0 | 0 / 0 | 100 000 / 100 000 | 71 956 |
| IPv6 CMAC | 250 000 | 250 000 / 0 / 0 | 250 000 / 0 / 0 | 250 000 / 0 / 0 | 0 / 0 | 250 000 / 250 000 | 68 608 |
| IPv6 CMAC | 500 000 | 500 000 / 0 / 0 | 500 000 / 0 / 0 | 499 824 / 0 / 176 | 0 / 0 | 500 000 / 499 824 | 68 756 |
| IPv6 CMAC | 1 000 000 | 1 000 000 / 0 / 0 | 999 796 / 0 / 204 | 998 336 / 7 / 1 657 | 0 / 0 | 999 796 / 998 336 | 68 903 |

## Intégrité et synchronisation

- 21 essais terminés avec 30 750 000 requêtes et 30 746 904 réponses reçues.
- 3 096 pertes au PC (0,01007 %), 9 734 KoD, 0 réponses en strate non synchronisée dans les séries terminées.
- MAC invalides 0, réponses invalides 0, doublons 0.
- v4-cmac-1000000 a perdu 1 059 réponses au PC. NTP RX FPGA 3 000 003, MII TX FPGA 3 000 018, requêtes soumises 3 000 000.
- v6-cmac-1000000 a perdu 1 861 réponses au PC. NTP RX FPGA 3 000 003, MII TX FPGA 3 000 022, requêtes soumises 3 000 000.
- v6-cmac-500000 a perdu 176 réponses au PC. NTP RX FPGA 1 500 003, MII TX FPGA 1 500 019, requêtes soumises 1 500 000.

Les 10 250 000 requêtes classiques régulières ont toutes obtenu une réponse horaire, sans KoD. Sur les 10 250 000 requêtes xleave régulières, 204 réponses ont manqué au PC, sans KoD. Les 10 250 000 requêtes en rafale ont produit 9 734 KoD et 2 892 pertes au PC. Toutes les réponses horaires aux tentatives xleave ont été des réponses classiques de repli.

Les compteurs MII confirment l'émission d’au moins autant de trames que les requêtes soumises dans les trois essais comportant des pertes côté PC. Aucune nouvelle erreur FCS ou underrun MII TX et aucun abandon déclaré par WinPcap.

### Effet du cadencement à un million de clients

Le premier essai mixte à un million de clients avait une durée réelle de 65,26 s puis 65,30 s pour ses deux cycles réguliers. Le temps supplémentaire était dû à la latence de transmission des files WinPcap. Le cycle de rafales a ensuite rattrapé le retard et a produit 9 216 KoD (0,9216 %), sans perte physique. Le minuteur du banc a été ajusté pour les essais isolés et le million mixte a été répété avec deux cycles de 63,997 s et 63,999 s. Ce rejeu a obtenu trois millions de réponses horaires complètes, sans KoD ni perte, y compris les rafales actives à 72 654 requêtes/s. Les deux mesures sont conservées dans le CSV.

### Synchronisation pendant la campagne

Le premier essai à 250 000 clients mixtes a été interrompu après quatre réponses de strate 16 lors d'un cycle xleave. Le serveur a retrouvé immédiatement la strate 2. Les quatre amonts restaient accessibles. La campagne a été reprise et tous les essais complets ont terminé sans autre réponse non synchronisée. La cause exacte de la brève transition n'est pas établie. La protection interrompait alors le tir dès la première réponse non synchronisée; elle a ensuite été configurée pour arrêter la charge si la désynchronisation persistait pendant cinq observations consécutives.

La télémétrie a enregistré 4 134 observations sur 72 min 49 s, toutes synchronisées, et neuf changements d'amont sélectionné. Les quatre amonts ont conservé un reach de 255. Le compteur de requêtes amont manquées est resté nul. La granularité de la télémétrie est une seconde; les quatre réponses de strate 16 prouvent une transition plus brève que les observations.

### Préfixes IPv6 et taille du cache

Un essai préliminaire à 100 clients IPv6 par mode avec les deux modes IPv6 partageant un seul /64 a produit 75 à 85 KoD par cent requêtes suivant la phase. En utilisant un /64 distinct par client IPv6, le même essai a obtenu toutes ses réponses horaires. Le regroupement des adresses d'un même /64 est une propriété volontaire du limiteur.

Le cache xleave est limité à 1 024 ensembles de deux voies dans chacune des partitions (clair et authentifié). À poll 64 s, les entrées sont renouvelées bien avant le retour d'une association lorsque la population atteint 100 000 clients ou davantage. Cette campagne n'a observé aucune réponse entrelacée effective pour les populations principales, mais les clients ont reçu les réponses classiques de repli.

Les résultats démontrent une capacité de service classique d'un million d'adresses IPv4 indépendantes ou de préfixes IPv6 indépendants à poll 64 s, dans les distributions et cadencements mesurés. Un million de clients derrière un même NAT IPv4 ou dans un même /64 IPv6 ne constituent pas un million de clés de limiteur indépendantes.

[Résultats détaillés par profil et phase](summary.csv), [compteurs FPGA par essai](runs.csv), [télémétrie](monitor.csv), [journal du tir interrompu](interrupted.log). Les programmes du banc, journaux bruts et clés restent localement dans out/population64 et dans le dossier privé de clés de banc.

Le [suivi de la désynchronisation transitoire](../selection-grace-20261219/README.md) documente la reproduction d'une perte momentanée de majorité, la correction, les diagnostics supplémentaires et les trois rejeux physiques à 250 000 clients sans réponse non synchronisée.
