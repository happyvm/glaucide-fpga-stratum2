# Qualification sur lab1, 18 et 19 décembre 2026

## Candidat et conditions

- RTL `b0fab50519b2c07aa0a27de0b54464ccc570c06d`, Arty A7-100T à 100/50/25 MHz, quatre amonts français, 1 024 clés de banc CMAC et UART à 59 mots.
- Image chargée par JTAG le 18 décembre. Empreinte SHA-256 du bitstream `d10c0aae7ae8c4679b29b7cb055782495d19095397fc3126002a7e44071bb26b`.
- Générateur sur le serveur physique lab1, interface Linux `br0` reliée à `eno1` (2,5 Gbit/s duplex intégral), Arty à 100 Mbit/s.
- ntpperf natif de Miroslav Lichvar, commit `aee54465b28d87a70b5e8e9d2bef1717e98e3c4f`, compilé avec la libpcap du système et installé dans `/usr/local/bin/ntpperf`.
- Journaux bruts, captures Ethernet, programmes du banc et commandes sur lab1 dans `/var/tmp/glaucide-qualification-b0fab50`. Les clés de banc restent dans un dossier privé.

La campagne distingue deux générateurs. ntpperf utilise sa cadence et
ses modes NTP classique et entrelacé. Le générateur mixte Linux
utilise les trames Ethernet directes, une cadence par taille de trame,
16 384 IP synthétiques, des extensions signées de 16, 20, 24 ou 28
octets et une vérification AES-CMAC indépendante de chaque réponse.
Les débits indiqués incluent FCS, préambule et intervalle intertrame.

Un premier exemple reproductible avec ntpperf est le suivant.

```sh
ntpperf -B -i br0 -m 02:4e:54:50:00:01 -d 192.168.0.250 -s 10.77.0.0/18 -r 10000 -t 6
ntpperf -I -i br0 -m 02:4e:54:50:00:01 -d 192.168.0.250 -s 10.77.0.0/18 -r 40000 -t 6
```

Le tir mixte de référence sur lab1 se reproduit ainsi, depuis le
dossier de campagne, avec son binaire `mixed` et le fichier de clés
privé déjà provisionné.

```sh
./mixed br0 84:47:09:aa:8f:ed private/bench.keys 16384 2363392 99.14 1
```

## Q01 et Q02 — charge mixte et latence

| Tir | Débit offert mesuré | Requêtes | Réponses confirmées | Pertes | KoD RATE |
|---|---:|---:|---:|---:|---:|
| mix-10 | 10,000 Mbit/s | 81 920 | 81 920 | 0 % | 0 |
| mix-85 | 84,995 Mbit/s | 491 520 | 491 520 | 0 % | 237 116 |
| mix-99 | 99,122 Mbit/s | 2 363 392 | 2 363 392 | 0 % | 1 355 984 |
| mix-105 | 104,979 Mbit/s | 655 360 | 626 150 | 4,457 % | 341 408 |
| mix-112 | 111,946 Mbit/s | 655 360 | 587 156 | 10,407 % | 325 935 |
| mix-99-repeat | 76,347 Mbit/s | 2 363 392 | 2 363 392 | 0 % | 1 108 895 |
| mix-99-final | 60,984 Mbit/s | 2 363 392 | 2 363 392 | 0 % | 834 466 |

Le premier tir à 99,122 Mbit/s confirme les 16 384 clients, les
2 363 392 échanges et les 1 181 696 MAC de réponse signée. Il manque
0,018 Mbit/s au seuil strict de 99,14 Mbit/s. Les répétitions demandées
à 99,2 et 99,3 Mbit/s ont toutes deux été ralenties sur le chemin
d'émission de lab1. Elles consolident la non-régression fonctionnelle
mais pas le seuil de débit. Aucun paquet invalide, mauvais MAC,
doublon ni état non synchronisé lors de ces tirs.

Les latences du premier tir à 99,122 Mbit/s sont mesurées entre
l'envoi logiciel sur lab1 et la capture Linux de la réponse. Elles
incluent le système, le réseau, les PHY et le serveur.

| Profil | Réponses | Temps valides | KoD RATE | p50 | p95 | p99 | Maximum |
|---|---:|---:|---:|---:|---:|---:|---:|
| IPv4 clair | 590 848 | 232 950 | 357 898 | 67,85 µs | 89,37 µs | 108,52 µs | 336,91 µs |
| IPv4 CMAC | 590 848 | 280 115 | 310 733 | 71,88 µs | 89,64 µs | 109,93 µs | 331,95 µs |
| IPv6 clair | 590 848 | 256 250 | 334 598 | 73,61 µs | 95,17 µs | 112,67 µs | 331,09 µs |
| IPv6 CMAC | 590 848 | 238 093 | 352 755 | 79,84 µs | 99,94 µs | 117,79 µs | 343,32 µs |

Les quatre profils ont également été tirés séparément. Chacun a
reçu ses 262 144 réponses. Les deux profils IPv4 ont atteint
41,838 et 52,000 Mbit/s du fait de retards d'émission, les profils
IPv6 97,955 et 97,979 Mbit/s. Les résultats détaillés sont dans
[mixed-summary.csv](mixed-summary.csv) et [mixed-profiles.csv](mixed-profiles.csv).

## ntpperf natif

ntpperf a passé les paliers stricts de 1 000 et 10 000 requêtes/s
en mode classique et entrelacé, ainsi que 40 000 en mode entrelacé.
Les captures ont enregistré tous les paquets envoyés et leurs réponses
sur ces paliers. Aux débits supérieurs, ntpperf arrête généralement
l'essai parce que sa cadence prévue n'est plus tenue. Les reprises avec
`-l -p 4` produisent des rafales et un débit moyen inférieur à la consigne.

À 163 840 requêtes/s demandées, ntpperf a utilisé 16 384 clients.
La capture Ethernet compte 187 086 requêtes, 173 573 réponses valides
et 13 513 pertes à 31,383 Mbit/s moyens. Le moniteur de l'Arty compte
173 652 requêtes NTP reçues et autant de réponses décidées durant la
fenêtre UART, qui inclut des sondes supplémentaires. Cet essai ne
qualifie pas un débit de 163 840 requêtes/s soutenu. La capture indépendante
permet également de distinguer les réponses RATE des réponses horaires.

Les résultats de tous les tirs natifs, dont les essais interrompus,
sont conservés dans [native-summary.csv](native-summary.csv).

## Q03 — ICMP, pertes et récupération

Un tir de 983 040 requêtes NTP avec ICMPv4 a passé sans perte à
71,869 Mbit/s mesurés. Un tir ultérieur à 55,404 Mbit/s a perdu
639 096 requêtes NTP (65,01 %) et 73 % des pings IPv4. L'outil ping6
de cette distribution a refusé la cadence décimale demandée dans
ce tir. Il a donc été remplacé par un émetteur ICMPv6 natif lors du
tout dernier tir.

Ce dernier essai, après récupération de la strate 2, a répondu à
501 492 des 655 360 requêtes NTP à 33,655 Mbit/s, soit 23,48 %
de pertes. Les 2 476 pings v4 ont obtenu 1 802 réponses, et
les 2 500 requêtes ICMPv6 ont obtenu 1 814 réponses.

Les compteurs FPGA localisent une part déterminante des pertes
en amont du traitement NTP. Durant le tir à 55,404 Mbit/s, le
moniteur a compté 345 444 SFD RX, 344 512 requêtes NTP et 345 130
SFD TX, sans FCS erroné ni underrun TX. Le compteur RX est très
inférieur aux 983 040 envois annoncés par le générateur. Le
dernier tir a également produit environ 501 502 requêtes NTP
reçues selon le moniteur, dont 501 492 vues par le générateur.
Ces écarts indiquent des pertes avant l'entrée MII, sans
identifier à eux seuls l'équipement responsable sur le LAN.
Les latences Linux de certaines réponses augmentent jusqu'à
866 ms pendant ces incidents.

Les amonts ont ensuite perdu leur reach simultanément, après le
dernier échantillon valide vers 23:12:48 UTC. Le moniteur a observé
la première perte des quatre sondages vers 23:13:54, puis le passage
en strate 16 à 23:18:10 lorsque les historiques ont cessé d'être
admissibles. Les réponses amont valides ont repris vers 23:25:38.
La carte a retrouvé la strate 2 à 23:28:48 sans reset. L'origine
exacte de cet incident commun aux quatre amonts reste à établir.

[Compteurs UART par tir](uart-stage-summary.csv) et
[sondages de récupération](recovery.log).

## S01, S02, A01, N01 et X01

Les sondes xleave comparent le T3 annoncé lors du premier échange
au timestamp historique retourné après confirmation TX. Ce banc
mesure l'écart de la prédiction du T3 classique. Il ne dispose
pas d'une référence SFD physique indépendante. À 99,122 Mbit/s,
les écarts maximaux observés sont d'environ 9,965 µs en IPv4 clair,
3,405 µs en IPv4 CMAC, 8,245 µs en IPv6 clair et 1,585 µs en IPv6 CMAC.
Le critère S01 de 100 ns reste ouvert.

Les extensions signées de 16, 20, 24, 28 octets, les chaînes de
champs et les corps de taille MTU ont été vérifiés en IPv4 et
IPv6, avec les clés 1 et 1 024 et des échanges classiques et
entrelacés. Les dix cas négatifs ont été rejetés. Les 22 cas
réseau supplémentaires ont testé notamment les longueurs IP/UDP,
les checksums, les options IPv4, les fragments atomiques IPv6
et plusieurs classes de fragments non pris en charge.
Les 22 verdicts correspondent au profil natif déclaré, y compris
l'acceptation d'une option NOP IPv4 correctement formée.
Ce dernier corpus a été rejoué en strate 16 et vérifie aussi que
les datagrammes valides reçoivent une réponse pendant la désynchronisation.

[Corpus d'extensions](extensions.log) et
[verdicts réseau](network-negative-corrected.log).

## E01 — endurance

Une première campagne de 24 h à 1 Mbit/s mixte a été démarrée
après les tirs, puis interrompue lorsque la désynchronisation
amont a été constatée. Elle avait comptabilisé 16 cycles complets
avant son arrêt. Les journaux sont conservés.

La campagne est redémarrée le 18 décembre à 23:30:11 UTC après le
retour en strate 2, en tant que service transitoire
`glaucide-endurance-b0fab50-recovery.service` sur lab1. Elle vérifie
les réponses des 16 384 clients, le statut de synchronisation,
les tags et la télémétrie UART exportée depuis le PC. Les
journaux sont dans le sous-dossier `endurance` de la campagne.
Les deux premiers cycles après reprise ont obtenu 65 536 réponses
horaires sur autant de requêtes. Les deux relevés UART ont confirmé
la synchronisation et l'état de la sélection.
Les durées de 24 h, 7 jours et 30 jours restent à qualifier.

## Décision de qualification

Q01 est pratiquement reproduit à 99,122 Mbit/s, mais reste ouvert
pour le seuil strict de 99,14 Mbit/s. Q02 est partiellement
documenté. Q03 reste ouvert du fait des pertes sur le LAN et de
la perte de synchronisation observée. La récupération sans
intervention a été démontrée. S01 reste ouvert du fait des écarts
T3 sous contention. Les vérifications physiques de S02, A01 et
N01 sont complétées pour les scénarios mesurés.
