# Fonctionnalités à développer et couverture RFC

L’image de référence sur l’Arty A7-100T est celle du commit `98f3c31`. Elle sert les clients NTP IPv4 et IPv6 en classique et en xleave, avec ou sans AES-CMAC. Elle dispose de quatre amonts statiques, de 1 024 clés de test et de compteurs UART. Après routage, elle occupe 60,46 % des LUT. Sa marge globale de hold est de +5 ps après application des 50 ps d’incertitude. [État et validation sur carte](status.md)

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

Le chemin natif accepte les datagrammes UDP IPv6 atomiques indépendamment des autres fragments. Le réassemblage des fragments multiples reste hors du profil. [Régression IPv6](ntp-rfc-tests.md#fragments-ipv6-et-récupération-du-chemin-udp)

## Combien de tests RFC restent utiles

L’inventaire contient **268 tests Rust nommés sur 33 RFC, dont 264 actifs**. Les tests couvrent les champs NTP, la cadence, les KoD, le filtrage, le passage d’ère, les checksums, les clés AES-CMAC et le mode entrelacé serveur. Réutiliser les matrices et les bancs existants avant de créer un nouveau test nommé. [Matrice RFC](ntp-rfc-tests.md)

**Un scénario ignoré couvre un écart déjà documenté sur le profil actuel.**
Le banc attend un message ICMPv6 Port Unreachable pour un datagramme UDP
unicast destiné à un port fermé. [RFC 4443 §3.1](https://www.rfc-editor.org/rfc/rfc4443.html#section-3.1)

**Deux autres scénarios ignorés ciblent des fonctionnalités à venir.** Des tests actifs vérifient le champ Poll après RATE, la purge du cache xleave au reset et le rejet des deux annonces NDP non conformes.
Relancer les scénarios ignorés depuis la racine du dépôt.

```sh
cargo test --release -p ntp_fpga --test ntp_client --test ntp_server_native32 --test sync_state --test top_split32 --no-fail-fast -- rfc --ignored
```

| Lot | Test existant | Couverture restante |
|---|---|---|
| RFC 5905 §7.3 et RFC 8633 §3.7, secondes intercalaires | Fenêtre de publication de LI 1 et 2 le dernier jour UTC du mois. | Qualification d’annonces divergentes, ajout et retrait effectifs de la seconde, effacement et reprise sur redémarrage. |
| RFC 9769 §2, xleave côté client | Horodatages envoyés lors du premier passage classique vers entrelacé. | Calcul T1–T4 côté client, doublons propres à xleave, perte, repli et reprise. |
| RFC 7822 §3 et RFC 8573 §3, extensions signées | Le client amont authentifie la chaîne complète en IPv4 et IPv6, jusqu’à une MTU de 1 500 octets. Le serveur utilise un format fixe. | Acceptation côté serveur, coexistence avec les requêtes sans clé et comportement avec les extensions prises en charge. |

La couverture d’un lot se juge sur les règles applicables reliées à un test et sur les écarts documentés. Pour l’image de carte, rejouer aussi deux campagnes complémentaires. La première mesure l’acquisition et la stabilité avec Chrony sur une durée suffisante pour observer les reprises. La seconde augmente la charge jusqu’à observer le premier décrochage et identifie l’étage concerné à partir des compteurs. Après chaque modification RTL, comparer les ressources avec la même instrumentation, puis vérifier le placement-routage à 100/50/25 MHz avec les 50 ps d’incertitude de hold avant le chargement.
