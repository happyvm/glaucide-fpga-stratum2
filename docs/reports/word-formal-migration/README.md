# Migration des vérifications réseau vers 32 bits

Les noms historiques du générateur de preuves restent utilisables. Ils génèrent désormais les machines réseau natives à mots de 32 bits. Les moteurs à flux d'octets ont été retirés. `FrameByte` reste utilisé aux interfaces MII et aux convertisseurs de flux. Les opérations scalaires de référence (CRC notamment) restent disponibles pour les équivalences.

Les tests unitaires ARP, Ethernet/IP/UDP, ICMP/ND, serveur et client NTP, arbitres, CRC/FCS et checksum exercent les machines natives. Les adaptateurs utilisés par certains bancs convertissent uniquement leurs vecteurs de paquets en mots et reconstruisent les octets pour les comparaisons. Une fin de flux partielle est représentée par `keep`; les longueurs des extensions NTP acceptées dans les bancs respectent RFC 7822.

## Résultats formels

SymbiYosys, Yosys, ABC PDR et Bitwuzla (OSS CAD Suite 2026-12-12). Le fichier [proofs.csv](proofs.csv) donne le résultat final de chaque unité migrée. 25 unités passent en preuve non bornée et 7 passent en BMC. Les essais d'induction/PDR des sept dernières unités n'ont pas abouti dans le budget de calcul. Une preuve bornée ne permet pas de généraliser la propriété au-delà des cycles explorés. Le banc préexistant `crc_word32`, déjà natif 32 bits, a aussi été relancé ; le solveur a atteint la limite de 90 secondes sans verdict.

Les hypothèses RX/TX sur la forme des mots et les longueurs proviennent des producteurs. Le test formel TX emploie la petite mémoire de la configuration de preuve et un reset commun observé sur les deux horloges avant la désactivation du reset. Il vérifie la sûreté entre épisodes de reset. Les contrats ont été contrôlés par `tools/formal/contracts.py` (0 erreur, 18 avertissements). Les 20 tests Python du vérificateur de contrats passent.

Pour rejouer les preuves, générer les unités avec `tools/formal/prove.sh`. Reprendre le mode et la profondeur du CSV. Pour les lignes Bitwuzla, fournir `FORMAL_SOLVER=bitwuzla`. Les preuves portent sur les propriétés présentes dans les unités; la campagne ne couvre pas tous les points de couverture ou mutations possibles.

## Rejeu Verilog ciblé

Les tests `rate_limiter`, `seconds_counter_and_era_wraparound` et `vectors_byte_exact` du serveur NTP passent sur le Verilog généré (20 bancs). Le test de génération FCS passe en compilation Verilog.

## Régression Rust

La campagne release a exécuté 994 tests actifs. Trois bancs ont été corrigés après la première exécution (longueur de trame FCS comprenant le CRC, et position du changement de seconde du limiteur), puis rejoués avec succès. Les 141 tests du client et les 12 tests du transport TX sont également repassés après retrait des anciens paramètres de largeur. Le test lent `trim_500_ppm_over_one_second`, ignoré par défaut, a été exécuté séparément et a réussi. Le changement de code ne touche pas la dépendance TxHDL.
