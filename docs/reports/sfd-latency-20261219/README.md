# Latence matérielle SFD RX vers SFD TX du serveur NTP

## Instrumentation

L'image `--sfd-latency` est une configuration optionnelle de diagnostic construite à partir du candidat réseau `a230cc8`. La dépendance TxHDL et le chemin de traitement des paquets restent identiques. Le module `arty_debug_sfd_source` observe la file de cookies TX existante dans le domaine 100 MHz. Il utilise le T2 issu du SFD RX et le timestamp matériel du SFD TX de la même réponse classique, avec les corrections de biais existantes. Il ignore les requêtes amont, les KoD et les trames TX échouées. L'identification IPv4/IPv6 et CMAC est conservée à côté du cookie TX dans une mémoire de 64 entrées, avec les mêmes pointeurs d'écriture et de lecture.

La différence est calculée en ticks NTP 32.32 (2^-32 seconde). Le transfert vers le domaine de diagnostic 50 MHz utilise un toggle synchronisé et une donnée maintenue stable. La file circulaire de 16 échantillons, le compteur de séquence et le compteur des mesures invalides sont transmis dans le rapport UART à 1 Hz. Les ports de destination UDP 20000 à 20255 sélectionnent les sondes du banc. Une différence négative, d'au moins 250 ms, ou un timestamp RX nul est comptée comme invalide. Le compteur de séquence permet de détecter toute perte du ring lorsque le débit de sondes dépasse sa capacité entre les rapports.

Le parseur UART et l'exporteur conservent la compatibilité avec les anciens formats. Les métriques `glaucide_sfd_latency_sequence`, `glaucide_sfd_latency_invalid_total` et `glaucide_sfd_latency_word{slot="…"}` exposent le ring. Le décodeur `tools/ntpperf/sfd_latency.py` fournit le profil et les microsecondes à partir des mots et des séquences. Les 12 tests Python/Verilog passent, dont la corrélation des profils et cookies, la frontière d'ère, les complétions rejetées, la rotation des pointeurs et le reset.

## Synthèse et programmation

Le placement-routage Vivado 2026.1 sur XC7A100TC-SG324-1 respecte les budgets 100/50/25 MHz avec 50 ps d'incertitude de hold. WNS global +1,940 ns, WHS +11 ps, TNS/THS nuls. Les marges de setup par domaine sont +1,940/+3,628/+17,520 ns (100/50/25 MHz). La taille de l'image instrumentée est de 31 790 LUT, 40 110 registres, 13 384 slices (84,44 %), 54 BRAM et 4 DSP. Le coût du diagnostic par rapport au candidat de production est de 238 LUT, 1 415 registres et 241 slices. Les rapports CDC ne signalent aucun chemin dangereux ou inconnu. Le DRC de bitstream ne signale aucune erreur.

Le bitstream `out/sfd-latency-board/vivado/arty_ntp_load.bit` (SHA-256 `f89e7eaa83f6a98e0895e68e50d273517f95d222ccb3c6597697a5609aaf1fcc`) a été chargé en JTAG volatil à 20:09:45 (heure locale). À 20:10:10, les réponses IPv4 et IPv6 confirmaient la strate 2 et LI=0. L'exporteur UART Windows a également été relancé avec le décodeur compatible. La carte conserve cette image instrumentée.

## Mesures physiques

256 clients synthétiques distincts par profil et condition (12 sondes NTP/s), avec réponses classiques et validation des tags AES-CMAC. Les requêtes utilisent les ports de sonde. Pour l'essai chargé, le même générateur Npcap insère les sondes à des phases variables dans un flux de grands échos ICMP IPv4/IPv6 (payload 1 452 octets). Le trafic ICMP mesuré atteint 89,92 Mbit/s sur chacun des quatre tirs chargés. Les 156 928 requêtes ICMP de chaque tir sont toutes comptées par le FPGA. Les 2 048 sondes NTP donnent toutes une réponse horaire sans KoD, erreur FCS, underrun, mauvais MAC, duplication, désynchronisation ou perte de mesure UART.

Les valeurs sont les durées SFD RX à SFD TX du FPGA, en microsecondes. Les délais des PHY externes et du réseau ne sont pas inclus. Les percentiles p95 et p99 utilisent le rang supérieur entier.

| Profil | Condition | Min | P50 | P95 | P99 | Max |
|---|---|---:|---:|---:|---:|---:|
| IPv4 clair | À vide | 10,095 | 10,105 | 10,125 | 10,125 | 10,125 |
| IPv4 CMAC | À vide | 16,715 | 16,735 | 16,745 | 16,745 | 16,745 |
| IPv6 clair | À vide | 11,815 | 11,825 | 11,845 | 11,845 | 11,845 |
| IPv6 CMAC | À vide | 18,435 | 18,445 | 18,465 | 18,465 | 18,465 |
| IPv4 clair | ICMP 89,92 Mbit/s | 110,985 | 122,810 | 123,125 | 123,145 | 123,155 |
| IPv4 CMAC | ICMP 89,92 Mbit/s | 109,995 | 123,035 | 253,605 | 253,755 | 253,765 |
| IPv6 clair | ICMP 89,92 Mbit/s | 111,195 | 123,035 | 123,125 | 123,145 | 123,155 |
| IPv6 CMAC | ICMP 89,92 Mbit/s | 108,005 | 122,805 | 255,195 | 255,205 | 255,275 |

À vide, le surcoût médian CMAC est de 6,630 µs en IPv4 et 6,620 µs en IPv6. Le surcoût IPv6 est de 1,720 µs en clair et 1,710 µs avec CMAC. Sous charge, la médiane se situe autour de 123 µs pour les quatre modes. 29/256 (11,33 %) des réponses IPv4 CMAC et 32/256 (12,50 %) des réponses IPv6 CMAC dépassent 200 µs. Aucune réponse claire ne dépasse ce seuil.

Un écho IPv6 de taille maximale occupe environ 121 µs de transmission à 100 Mbit/s. Les deux concentrations observées, vers 123 µs et 254–255 µs, sont compatibles avec une attente d'une ou deux trames de taille maximale. La mesure de bout en bout SFD ne permet pas de localiser séparément l'attente RX, l'arbitrage et le stockage TX. Une mesure supplémentaire entre la disponibilité de la réponse, sa validation dans le magasin TX et le SFD réel permettrait de localiser ces délais avant de modifier l'arbitrage.

[Résumé CSV](summary.csv) et huit CSV d'échantillons individuels dans ce répertoire. Les fichiers de simulation et de charge PC, ainsi que les journaux bruts, sont conservés dans le répertoire local `out/sfd-latency-board/`. La carte reste synchronisée en strate 2 et ses compteurs FCS et underrun sont à zéro à la fin de la campagne.
