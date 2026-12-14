# Idées examinées dans les piles Ethernet/NTP FPGA

Examen du 14 décembre 2026, après le commit `235781f`.
Les mécanismes sont réimplémentés en TxHDL ; aucun RTL tiers n'est incorporé.

| Projet et source | Mécanisme observé | Application dans Glaucide |
|---|---|---|
| [Forencich ip_eth_rx_64](https://github.com/alexforencich/verilog-ethernet/blob/master/rtl/ip_eth_rx_64.v) (MIT) | Sommes partielles enregistrées et validation différée du checksum | Séparer les accumulations des deux demi-mots du flux32 ; les réunir au cycle déjà consacré à l'envoi de l'en-tête. |
| [Netnod nts_rx_buffer](https://github.com/Netnod/nts/blob/master/src/rtl/nts_engine/nts_rx_buffer.v) (BSD-3-Clause) | Arbre de sommes en étapes, retenues conservées explicitement, indicateur de fin retardé avec les données | Éviter les additions en cascade ; conserver l'association entre la fin d'un paquet et son checksum malgré les bulles. |
| [Taxi zircon_ip_rx_ingress](https://github.com/fpganinja/taxi/blob/master/src/zircon/rtl/zircon_ip_rx_ingress.sv), [len_cksum](https://github.com/fpganinja/taxi/blob/master/src/zircon/rtl/zircon_ip_len_cksum.sv), [rx_parse](https://github.com/fpganinja/taxi/blob/master/src/zircon/rtl/zircon_ip_rx_parse.sv) (CERN-OHL-S-2.0) | Deux branches parallèles pour checksum/longueur et parsing ; métadonnées mises en mémoire ; ready/valid enregistrés | Examiner séparément le chemin des métadonnées et celui des données. Les canaux TxHDL ont déjà du stockage : ne pas ajouter aveuglément une autre FIFO. |

## Modification mise à l'épreuve

`PrefixStrip32` calculait `somme + demi_mot_haut + demi_mot_bas` pendant
chaque transfert d'en-tête. Deux additions pouvaient donc se suivre sur la
boucle de réception. Dans cet essai, deux accumulateurs indépendants traitent les
deux voies ; leur somme est publiée pendant l'état d'envoi d'en-tête qui
existait déjà. Aucun cycle ni nouvelle compensation temporelle n'est ajouté.
L'exclusion des octets de payload pour l'en-tête Ethernet de14 octets est
conservée. Les sommes restent sur32 bits, avec le même résultat modulo2^32.

Les tests comparent aussi la somme brute des en-têtes complets à une somme
logicielle indépendante, avec des blocages et des longueurs de fin variées.
Les tests de paquets invalides restent ceux des moteurs IPv4/IPv6 complets.
Le gain de fréquence doit être évalué après routage ; le nombre d'étapes
logiques seul ne le démontre pas. Pour ce candidat nextpnr, les cônes
arithmétiques de l'extracteur d'en-tête sont également mappés vers les
CARRY4 : la comparaison porte sur cet ensemble de changements, pas sur
une mesure isolée de la seule modification Rust.

## Pistes suivantes

- Séparer la décision d'admission IPv4 et la publication des métadonnées si
  leur chemin reste critique. Vérifier les bulles, le blocage de sortie et le
  débit des petits paquets ; recalibrer les timestamps si la latence change.
- Utiliser des lectures synchrones et des buffers paquet en BRAM là où une
  mesure des ressources montre une grande mémoire distribuée. Le budget
  actuel de5 BRAM ne justifie pas à lui seul une conversion systématique.
- Conserver les timestamps SFD et leur contexte comme métadonnées du paquet,
  indépendamment du nombre de cycles des calculs de protocole.

Ces pistes ne sont pas déclarées réalisées ni validées en timing.

## Une régression utile tirée des problèmes signalés

[Forencich #264](https://github.com/alexforencich/verilog-ethernet/issues/264)
signale le rejet de certains checksums valides, dont la somme `0x2fffd`.
Notre `csum_ok` replie déjà la somme32 entière avant sa comparaison ; sa
borne ne dépend donc pas de la même hypothèse sur une somme partielle.
Un test supplémentaire vérifie les65537 multiples non nuls de65535
représentables sur32 bits, ainsi que leurs voisins. Il protège aussi la
distinction entre zéro positif (invalide) et zéro négatif (valide).

## Où chercher le prochain gain de surface

Le relevé des sorties de FF de la netlist retenue (RTL `cef19dca`) trouve25944 FF
rattachées aux registres nommés `head`, `h1`, `head_v` et `tail_v` des canaux,
sur42095 FF au total. Parmi elles,17896 portent les données des canaux de
largeur au moins200 bits. Ce classement par noms de registres ne remplace
pas une mesure isolée par module ; ces chiffres ne sont pas un gain estimé.

Cela donne une priorité concrète au stockage des contextes réseau :
conserver les grandes métadonnées dans une RAM de descripteurs et faire
circuler un index entre certains étages, comme le stockage de métadonnées
observé dans Taxi. Il faudra dimensionner les accès concurrents et garder
le timestamp attaché au bon paquet. Les buffers d'en-têtes et les files de
contrôle n'ont pas tous les mêmes contraintes : une suppression globale des
files ou de leur capacité n'est pas proposée.

Pour une version à descripteurs, les invariants à tester seraient : un
propriétaire par contexte, libération sur chaque chemin de rejet, absence
de réutilisation avant le dernier consommateur, et conservation du couple
identifiant/timestamp sous blocage. Les accès RAM et la capacité du pool
se dimensionnent sur le nombre maximal de paquets en vol, pas seulement
sur le nombre de clients NTP configurés.

## Résultat de l'essai : non retenu dans le code actif

Le [rapport de routage](reports/prefix-lanes/RAPPORT.md) compare les deux
placements de l'expérience et la référence conservée. Le meilleur réseau
expérimental atteint49.70MHz, mais le domaine d'horodatage descend à90.09MHz.
La modification de l'extracteur est donc retirée du code actif ; son patch
reste archivé. Le test de checksum et les comparaisons de somme d'en-tête
sont conservés. Le code actif garde la référence100.90/47.50/32.54MHz.
