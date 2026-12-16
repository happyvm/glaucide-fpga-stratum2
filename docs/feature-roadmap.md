# Fonctionnalités à développer et couverture RFC

L’image de référence sur l’Arty A7-100T est celle du commit `3ab7015`. Elle sert les clients NTP IPv4 et IPv6 en classique et en xleave, avec ou sans AES-CMAC. Elle dispose de quatre amonts statiques, de 1 024 clés de test et de compteurs UART. Après routage, elle occupe 59,93 % des LUT et 90,26 % des slices. Sa marge globale de hold est de +6 ps après application des 50 ps d’incertitude. [État et validation sur carte](status.md)

Le chemin natif 32 bits sans CMAC vérifie la longueur de chaque champ d’extension. Le client du profil français scindé utilise un port dynamique distinct pour chaque association. Les formats du serveur mixte sont de 48 et 68 octets. [Couverture et résultats détaillés](ntp-rfc-tests.md#extensions-sans-authentification-et-fins-ambiguës)

## Ordre proposé

| Priorité | Fonctionnalité | Intérêt et critère d’acceptation |
|---|---|---|
| 1 | Rendre le diagnostic de synchronisation exploitable à distance | Exposer via l’UART et un collecteur hôte l’amont sélectionné, le registre de reach, l’âge de la dernière mesure, les rejets par cause et les pertes par étage. Reprendre le tableau Chrony/Prometheus/Grafana pour corréler ces événements aux écarts, à la gigue et à la charge. [Mise en service et compteurs](bringup-debug.md) |
| 2 | Gérer les annonces et le passage des secondes intercalaires | Définir comment le FPGA qualifie les annonces amont et traite un désaccord entre sources. Vérifier LI 1 et 2, le changement de jour ou de mois, l’effacement après l’événement et le retour à l’état non synchronisé si nécessaire. [RFC 5905 §7.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-7.3), [RFC 8633 §3.7.1](https://www.rfc-editor.org/rfc/rfc8633.html#section-3.7.1) |
| 2 | Implémenter xleave côté client amont | Exploiter les SFD réels pour gagner en précision côté amont. Vérifier les quatre horodatages avec une référence indépendante, le repli classique, la perte et la reprise. Mesurer le gain d’offset et de gigue face à Chrony au repos et sous charge avant de retenir l’option en production. [RFC 9769 §2](https://www.rfc-editor.org/rfc/rfc9769.html#section-2) |
| 2 | Ajouter une sortie PPS de mesure | Mesurer la phase de l’horloge FPGA avec un instrument externe et séparer cette mesure du biais réseau et PHY. Garder cette sortie activable sur un profil de diagnostic avec une broche et des contraintes vérifiées. |
| 3 | Étendre AES-CMAC aux paquets avec extensions | À engager si une extension authentifiée est nécessaire. Réutiliser le parseur, puis vérifier le CMAC sur toute la portion prescrite pour des messages de longueur variable. Mesurer latence, débit et ressources avec les mêmes 1 024 clés. [RFC 7822](https://www.rfc-editor.org/rfc/rfc7822.html#section-3), [RFC 8573 §3](https://www.rfc-editor.org/rfc/rfc8573.html#section-3) |
| 3 | Préparer le gigabit physique | Le chemin logique 32 bits a déjà été mis en charge en simulation. La validation à 1 Gb/s demande une cible dotée d’un PHY et d’une interface adaptés. Sélectionner la cible avant de modifier le front réseau, puis mesurer débit, compteurs de perte et écart au SFD sur le lien réel. |

NTS, les modes symétrique, diffusion et manycast, et le complément UDP à l’émission peuvent attendre un besoin d’interopérabilité précis. Pour la rotation des clés, qualifier d’abord le besoin de mise à jour sans redémarrage avant d’ajouter une commande d’écriture au FPGA.

## Combien de tests RFC restent utiles

L’inventaire contient **205 tests Rust nommés sur 15 RFC**. Les tests couvrent les champs NTP, la cadence, les KoD, le filtrage, le passage d’ère, les checksums, les clés AES-CMAC et le mode entrelacé serveur. Réutiliser les matrices et les bancs existants avant de créer un nouveau test nommé. [Matrice RFC](ntp-rfc-tests.md)

**Sur le profil actuel, prévoir 3 à 5 scénarios Rust ciblés.** Les trois premiers ont un intérêt concret en intégration. Vérifier le rejet d’une référence future avec une réponse signée sur MII et la reprise du même sondage. Vérifier la valeur du délai racine signé décodée dans une réponse réelle aux bornes de zéro. Vérifier le premier échange classique et entrelacé après réinitialisation en présence de mesures ou transmissions en file. Ajouter jusqu’à deux scénarios si les mesures sur carte révèlent des interactions sous charge que les bancs actuels ne reproduisent pas.

**Avec les fonctions nouvelles, prévoir 15 à 21 scénarios supplémentaires.** Cette estimation compte des scénarios paramétrables, indépendamment du nombre de fonctions Rust et du nombre de permutations IPv4/IPv6. Elle couvre toutes les lignes ci-dessous, y compris les extensions signées si elles sont retenues.

| Lot | Scénarios estimés | Invariants à vérifier |
|---|---:|---|
| RFC 5905 et 8633, secondes intercalaires | 5 à 7 | Annonces LI 1 et 2, désaccord, frontière calendaire, effacement et redémarrage. |
| RFC 9769, xleave côté client | 6 à 8 | Passage classique vers entrelacé, calcul T1–T4, réponse absente ou répétée, repli et reprise. |
| RFC 7822 et 8573, extensions signées | 4 à 6 | Tag valide sur longueur variable, octet d’extension altéré, clé ou tag incorrect, fin tronquée et politique du profil mixte. |

La couverture d’un lot se juge sur les règles applicables reliées à un test et sur les écarts documentés. Pour l’image de carte, rejouer aussi deux campagnes complémentaires. La première mesure l’acquisition et la stabilité avec Chrony sur une durée suffisante pour observer les reprises. La seconde augmente la charge jusqu’à observer le premier décrochage et identifie l’étage concerné à partir des compteurs. Après chaque modification RTL, comparer les ressources avec la même instrumentation, puis vérifier le placement-routage à 100/50/25 MHz avec les 50 ps d’incertitude de hold avant le chargement.
