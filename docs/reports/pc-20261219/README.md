# Reprise de qualification depuis le PC, 19 décembre 2026

Le même bitstream `b0fab50` est resté chargé sur l'Arty. Le PC
Windows utilise son interface Ethernet physique et WinPcap. Les
requêtes de charge alternent IPv4 et IPv6, authentifiées ou non.
Les 1 024 clés de banc sont utilisées et chaque MAC émise est
vérifiée. Les profils signés incluent des extensions de 16, 20,
24 ou 28 octets. Un témoin UDP en WSL passe simultanément
par le réseau NAT de Windows à deux requêtes par seconde.

## Comparaison des captures PC et lab1

Les captures ont été réalisées à la fois sur le bridge Linux
et l'interface physique `eno1` de lab1. Le PC a ensuite rejoué
les mêmes 81 920 requêtes IPv4 avec sa propre MAC Ethernet.
Le contenu IP, UDP et NTP de chaque requête est identique dans
les deux captures. Les checksums observés sont valides.

| Émetteur | Requêtes | Réponses | Pertes |
|---|---:|---:|---:|
| Lab1, bridge `br0` | 81 920 | 71 109 | 13,20 % |
| Lab1, interface physique `eno1` | 81 920 | 70 332 | 14,15 % |
| PC, rejeu des requêtes capturées sur lab1 | 81 920 | 81 920 | 0 % |
| WSL, UDP ordinaire en parallèle du premier tir lab1 | 11 000 | 11 000 | 0 % |

Les 10 811 requêtes perdues lors du premier tir lab1 sont
réparties en seulement trois blocs successifs, jusqu'à 6 293
requêtes contiguës. Les 4 096 adresses IPv4 sont affectées, sans
qu'une adresse soit systématiquement rejetée. Le FPGA compte
les 81 920 requêtes et les 81 920 réponses lors du rejeu PC.
Les captures de lab1 contiennent toutes les requêtes émises par le
logiciel, mais la télémétrie MII confirme la perte avant traitement
NTP. La capture en sortie du noyau ne garantit pas la présence de
chaque trame sur le câble.

Les mesures orientent vers le chemin lab1 (contrôleur RTL8125,
pilote r8169, câble ou port du switch). Les compteurs matériels
observés n'ont pas montré d'erreur d'émission déclarée. La mesure
reste insuffisante pour isoler un de ces composants.

[Comparaison des captures](capture-comparison.log) et
[distribution des pertes](burst-analysis.log).

## Tirs de qualification PC

| Palier | Débit réel | Requêtes | Réponses | Pertes |
|---|---:|---:|---:|---:|
| 4 000 req/s | 4,64 Mbit/s | 4 096 | 4 096 | 0 % |
| 10 000 req/s | 11,60 Mbit/s | 81 920 | 81 920 | 0 % |
| 40 000 req/s | 46,30 Mbit/s | 245 760 | 245 760 | 0 % |
| 70 000 req/s | 80,87 Mbit/s | 327 680 | 327 680 | 0 % |
| 84 000 req/s | 95,61 Mbit/s | 491 520 | 491 520 | 0 % |
| Référence longue | 97,93 Mbit/s | 2 363 392 | 2 363 392 | 0 % |
| Surcharge courte | 100,46 Mbit/s | 409 600 | 409 600 | 0 % |
| Répétition longue | 83,38 Mbit/s | 2 363 392 | 2 340 520 | 0,968 % |
| Répétition finale | 93,69 Mbit/s | 2 363 392 | 2 362 018 | 0,058 % |

Les répétitions longues demandées à 87 000 et 86 900 req/s ont
été ralenties sur le chemin d'émission PC. Contrairement aux
pertes du premier tir lab1, les compteurs MII de l'Arty attestent
ici la réception de toutes les requêtes et l'émission de toutes
les réponses, avec de rares trames de fond dans les fenêtres de
mesure. Pour la dernière répétition, les compteurs NTP donnent
exactement 1 181 696 requêtes par famille et 2 363 392 SFD TX,
alors que la capture PC a retrouvé 2 362 018 réponses.
La perte constatée se situe après l'émission MII du FPGA.

Au total, 8 650 752 requêtes ont été soumises, 8 626 506 réponses
vérifiées, aucune réponse invalide, aucun mauvais MAC, aucune
erreur FCS et aucun underrun MII TX. La strate 2 est restée
valide sur tous les paliers. Le témoin UDP WSL a reçu ses 360
réponses (dont 92 KoD). Le journal de la passerelle n'a pas
signalé de nouvelle panne WAN ni de redémarrage pendant cette
campagne.

Le maximum de l'écart de prédiction T3 comparé au timestamp
entrelacé historique atteint environ 9,965 µs. S01 reste ouvert.
La référence longue sans perte à 97,93 Mbit/s et le tir court
sans perte à 100,46 Mbit/s renforcent Q01, dont le seuil strict
de 99,14 Mbit/s sur 2 363 392 échanges reste à reproduire.

[Résultats et compteurs MII](summary.csv).

Les captures brutes, programmes du banc et journaux restent
localement dans `out/opt-sel-reset/network-compare` et
`out/opt-sel-reset/pc-qualification`. Les fichiers de clés ne
sont pas publiés. Le bitstream n'a pas été modifié.
