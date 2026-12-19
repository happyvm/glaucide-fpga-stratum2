# Maintien de la synchronisation lors des spikes du servo

## Reproduction du défaut

La [campagne précédente](../mode-max-20261219/README.md) a montré une perte de synchronisation alors que les quatre amonts restaient accessibles. Au changement du pair sélectionné 0 vers 3, le jitter transmis au servo est passé d'environ 6,56 ms à 0,42 ms. L'offset sélectionné d'environ −1,41 ms dépassait alors le seuil anti-spike de 1,26 ms, calculé comme le maximum de 1 ms et de trois fois le jitter.

Le servo utilise SPIK pour deux situations différentes. Un petit écart rejeté par le seuil de jitter et un grand écart supérieur à 128 ms provoquaient tous deux une sortie de l'état synchronisé. Une série de mesures à −1,51 ms avec 0,38 ms de jitter reproduit une alternance SPIK/SYNC et une alternance du drapeau de synchronisation alors que la dernière correction reste fraîche. Le modèle précédent renvoie six fois synced=0 sur douze mises à jour successives. Le modèle corrigé conserve synced=1 sur les douze mises à jour.

## Correction

Le registre small_spike distingue l'entrée en SPIK due à un petit écart rejeté depuis SYNC. Le servo continue de publier la synchronisation de la dernière correction valide pendant le holdover. La mesure rejetée ne change pas la fréquence, le trim ni le timestamp de référence. Une mesure validée corrige l'horloge suivant le comportement existant. L'expiration de huit intervalles de poll, les offsets supérieurs à 128 ms et l'état PANIC retirent toujours la synchronisation.

Les tests Rust couvrent les offsets répétés des deux signes avec la valeur physique observée, la rotation des pairs, la réinitialisation du drapeau lors d'une nouvelle correction, l'expiration du holdover et le passage à un grand écart. Le modèle Python et les vecteurs bit exact suivent cette sémantique.

## Validation logicielle et implémentation

- Suite Rust du workspace en release, 1 475 réussites, 0 échec, 3 ignorés.
- Suite ciblée du servo, 32 réussites.
- Modèles Python NTP, 110 réussites.
- Outils de télémétrie UART, 8 réussites.
- Profil de carte Arty A7-100T à trois horloges, quatre amonts français, AES-CMAC serveur avec 1 024 clés de banc, instrumentation de charge active.

Vivado 2026.1 a généré le bitstream avec les contraintes de setup et 50 ps d'incertitude de hold, sans erreur DRC de bitstream.

| Domaine | Fréquence | WNS (ns) | WHS (ns) |
|---|---:|---:|---:|
| Horodatage | 100 MHz | +2,444 | +0,021 |
| Servo/filtre | 25 MHz | +18,784 | +0,018 |
| Réseau | 50 MHz | +2,548 | +0,016 |
| Global, traversées incluses | — | +1,482 | +0,010 |

| Ressources | Avant | Après |
|---|---:|---:|
| LUT | 32 651 | 32 646 |
| Registres | 42 397 | 42 437 |
| Slices occupées | 13 939 | 13 763 |
| BRAM (tuiles) | 54 | 54 |
| DSP | 4 | 4 |

La répartition des primitives et les ressources varient légèrement lors d'un nouveau placement. Le changement fonctionnel du servo représente un seul registre de contrôle supplémentaire.

## Validation sur la carte

Le bitstream a été chargé en JTAG à 01:30:52 UTC. SHA-256 du bitstream chargé = d6760b3d93d99addfca56365fc10c4a5254cf781e305ffae5a9906a0b319267d. Le nouveau démarrage a atteint la strate 2 en moins de 30 secondes, avec 31 réponses amont pour 31 requêtes. Une requête UDP émise depuis Windows a confirmé la strate 2 et LI=0.

Les neuf confirmations interrompues ou restantes de la campagne précédente ont été reprises sous le même profil physique Ethernet. Les confirmations xleave utilisent 2 048 associations et durent au moins 20 secondes.

| Profil xleave | Réponses historiques/s | Débit sur fil (Mbit/s) | Pertes au PC |
|---|---:|---:|---:|
| IPv4 clair (rejeu du tir de désynchronisation) | 19 964 | 63,49 | 0 |
| IPv4 CMAC | 20 621 | 81,17 | 0 |
| IPv6 clair | 20 245 | 83,36 | 1 835 |
| IPv6 CMAC | 19 910 | 83,52 | 4 031 |
| IPv4 CMAC + extensions | 19 791 | 83,17 | 0 |
| IPv6 CMAC + extensions | 19 578 | 84,14 | 0 |

Les deux confirmations classiques avec extensions ont atteint 100,18 Mbit/s en IPv4 et 97,95 Mbit/s en IPv6 sans perte. Le tir xleave IPv4 à 16 384 associations est monté à 89,64 Mbit/s avec 1 192 pertes après émission MII. La limite physique exacte de ce dernier profil reste masquée par les performances du générateur PC.

Quatre tirs mixtes supplémentaires, chacun de 2 363 392 requêtes et 16 384 clients, ont complété la validation sous charge.

| Tir mixte | Charge (Mbit/s) | Requêtes | Pertes au PC |
|---|---:|---:|---:|
| 1 | 96,65 | 2 363 392 | 0 |
| 2 | 96,95 | 2 363 392 | 1 107 |
| 3 | 96,38 | 2 363 392 | 0 |
| 4 | 97,10 | 2 363 392 | 0 |

Au total, 20 979 556 requêtes sont parties du PC et 20 971 391 réponses ont été capturées. Les 8 165 pertes (0,03892 %) appartiennent à des tirs dont les compteurs attestent la réception NTP et l'émission MII de toutes les requêtes. Aucune réponse invalide, aucun MAC erroné, aucun underrun MII TX et aucune erreur FCS. Aucun paquet NTP non synchronisé n'a été émis par le FPGA.

La télémétrie a enregistré 341 observations sur 5 min 47 s pendant les tirs, toutes synchronisées. Le pair 0 est resté sélectionné. Les offsets observés étaient inférieurs au seuil anti-spike dans ce rejeu physique. Le cas spécifique du changement de pair et des spikes persistants est donc reproduit par les tests Rust et le modèle, tandis que le rejeu matériel confirme le fonctionnement sous charge.

Le binaire ntpperf natif a également été relancé depuis WSL à 50 requêtes/s en IPv4 classique et interleaved. Les deux modes ont reçu 161 réponses sur 161. Ce témoin passe par le relais UDP et le NAT WSL, ce qui explique 118 KoD dans chaque tir et limite la part xleave. Les mesures de capacité ci-dessus utilisent le banc Ethernet direct qui préserve toutes les adresses et couvre IPv6 et CMAC.

À la dernière vérification, la carte était en strate 2, le PHY actif, les quatre reach à 255 et les 55 requêtes amont avaient obtenu 55 réponses.

[Détail des profils](profiles.csv), [tirs mixtes](mixed.csv), [télémétrie continue](sync-monitor.csv) et [journal ntpperf natif](ntpperf-native.log).

Q01 reste ouvert sur le palier mixte de référence à 99,14 Mbit/s sans perte. Q02 reste ouvert sur les distributions de latence et la précision par profil. Le défaut de synchronisation identifié dans Q03 a été corrigé et le rejeu sous charge terminé.
