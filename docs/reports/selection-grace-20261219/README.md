# Maintien de la synchronisation pendant une perte transitoire de majorité

## Observation physique

Dans la [campagne au poll de 64 secondes](../population64-20261219/README.md), le premier tir à 250 000 clients mixtes a reçu quatre réponses de strate 16 pendant un cycle de requêtes xleave. Le débit était d'environ 3 906 requêtes/s. Les quatre amonts restaient valides, le compteur de polls manqués n'a pas augmenté, et les observations UART avant et après l'incident indiquaient une carte synchronisée. L'offset sélectionné était inférieur au seuil anti-spike du servo. La durée observée est compatible avec une transition de sélection beaucoup plus courte que la période d'échantillonnage UART.

Le test de sélection démontre que des mesures successives des quatre pairs peuvent produire une majorité ancienne, deux paires disjointes sans majorité, puis une majorité nouvelle au cours du même poll. Avec des offsets de ±20 ms, ce cas se situe largement en dessous du seuil de saut du servo. Dans le code précédent, la sélection canonique non valide (valid=0, stratum=0) faisait immédiatement passer le serveur en strate 16. Le nouveau test Rust qui simule cette transition d'environ une milliseconde échoue sur le code précédent et réussit après correction.

## Correction

L'état de synchronisation conserve pendant au plus 100 ms le dernier Selected utilisable lorsqu'une sélection canonique vide arrive pendant une discipline encore valide et fraîche. Les nouvelles sélections vides ne repoussent jamais cette échéance. Une nouvelle sélection utilisable termine le délai et devient le nouveau pair de référence. Le dernier timestamp de correction et les métriques du pair conservé ne sont pas remplacés par une sélection vide; la dispersion continue de vieillir normalement.

Un statut explicitement inutilisable, la perte du verrouillage du servo, l'expiration de la correction et le changement d'époque continuent de retirer immédiatement la synchronisation. Une absence persistante de majorité retire la synchronisation à la fin des 100 ms. La politique de décision de la sélection, la majorité requise et la discipline du servo restent identiques.

Les sept bits auparavant réservés dans le mot UART de discipline transportent désormais trois compteurs saturants. Ils comptent les sélections vides reçues alors que le serveur était synchronisé (maximum 7), les passages du servo de synchronisé à non synchronisé (maximum 3) et les passages du serveur de synchronisé à non synchronisé (maximum 3). Les métriques Prometheus correspondantes permettent de distinguer les causes de transitions plus brèves que la période UART, sans augmenter la taille d'un relevé.

## Validation logicielle et Vivado

- La régression ciblée de perte transitoire de majorité échoue sur le code précédent, puis passe avec le correctif.
- Tests ciblés sélection et état de synchronisation, 74 réussites. Les trois tests d'intégration de perte persistante de majorité vérifient désormais l'alarme à la fin du délai; les 21 tests de la chaîne de synchronisation passent.
- Suite Rust du workspace en release, 1 479 réussites, 0 échec, 3 ignorés.
- Modèles Python NTP, 111 réussites. Outils de télémétrie UART, 9 réussites.

Vivado 2026.1 a placé et routé le profil Arty A7-100T à trois horloges, quatre amonts français, 1 024 clés de banc AES-CMAC et instrumentation de charge. Le bitstream est généré sans erreur DRC avec 50 ps d'incertitude de hold.

| Domaine | Fréquence | WNS (ns) | WHS (ns) |
|---|---:|---:|---:|
| Horodatage | 100 MHz | +2,716 | +0,024 |
| Servo/filtre | 25 MHz | +16,352 | +0,011 |
| Réseau | 50 MHz | +2,646 | +0,023 |
| Global, traversées incluses | — | +2,646 | +0,005 |

| Ressources | Avant | Après |
|---|---:|---:|
| LUT | 32 646 | 32 741 |
| Registres | 42 437 | 42 473 |
| Slices occupées | 13 763 | 13 914 |
| BRAM (tuiles) | 54 | 54 |
| DSP | 4 | 4 |

La carte xc7a100t a été reprogrammée en JTAG à 03:29:07 UTC. SHA-256 du bitstream chargé = f53729a325bd40e6db796838d5ea3e157a00ef83a638a87871bb613967212b8e.

## Qualification physique à 250 000 clients

Le nouveau bitstream a atteint la strate 2 en moins de 25 secondes après programmation. La requête NTP externe a confirmé LI=0 et la strate 2. Trois rejeux du scénario qui avait produit les quatre réponses en strate 16 ont ensuite été effectués, chacun avec 250 000 adresses réparties entre les quatre profils, un cycle classique régulier, un cycle xleave régulier et un cycle xleave avec rafales.

| Tir | Requêtes | Réponses horaires | KoD | Pertes | Strate 16 | Cadence active des rafales |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 750 000 | 750 000 | 0 | 0 | 0 | 71 338 req/s |
| 2 | 750 000 | 750 000 | 0 | 0 | 0 | 72 243 req/s |
| 3 | 750 000 | 750 000 | 0 | 0 | 0 | 72 167 req/s |
| Total | 2 250 000 | 2 250 000 | 0 | 0 | 0 | — |

Aucune erreur FCS, aucun underrun MII TX et aucun MAC invalide. Les tentatives xleave ont toutes reçu une réponse classique de repli, conformément à la capacité du cache.

Durant environ 9 min 51 s, les 579 observations UART sont restées synchronisées. Le pair sélectionné a changé de 0 à 2 pendant les rejeux, sans perte de verrouillage du servo ou du serveur. Aucun des nouveaux compteurs de diagnostic n'a augmenté. La sélection vide reproduite dans la simulation n'a donc pas été observée sur ces trois rejeux physiques. Le mécanisme est corrigé et testé, mais l'absence de télémétrie événementielle sur l'ancien bitstream empêche d'attribuer définitivement les quatre réponses historiques à cette seule cause.

Après la campagne, les quatre reach sont à 255, les 67 requêtes amont ont obtenu 67 réponses et la carte reste synchronisée en strate 2. Les nouveaux compteurs UART sont disponibles sur le même exporteur Prometheus.

[Résultats détaillés par profil et phase](summary.csv), [compteurs FPGA](runs.csv), [observations UART](monitor.csv), [démarrage](startup.log).
