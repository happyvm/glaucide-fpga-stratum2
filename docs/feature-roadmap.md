# Fonctionnalités à développer et couverture RFC

L’image de référence sur l’Arty A7-100T est celle du commit `343bee0`. Elle sert les clients NTP IPv4 et IPv6 en classique et en xleave, avec ou sans AES-CMAC. Elle dispose de quatre amonts statiques, de 1 024 clés de test et de compteurs UART. Après routage, elle occupe 61,56 % des LUT. Sa marge globale de hold est de +9 ps après application des 50 ps d’incertitude. [État et validation sur carte](status.md)

Le chemin natif 32 bits sans CMAC vérifie la longueur de chaque champ d’extension. Le client du profil français scindé utilise un port dynamique distinct pour chaque association. Le serveur mixte accepte des requêtes classiques de 48 octets et des requêtes AES-CMAC de longueur variable. Il répond sur 48 ou 68 octets. [Couverture et résultats détaillés](ntp-rfc-tests.md#extensions-sans-authentification-et-fins-ambiguës)

## Ordre proposé

| Priorité | Fonctionnalité | Intérêt et critère d’acceptation |
|---|---|---|
| 1 | Rendre le diagnostic de synchronisation exploitable à distance | Le profil de diagnostic expose via l’UART la sélection, le reach, l’âge des mesures et six causes de rejet. Le collecteur Prometheus et le tableau Grafana sont disponibles, avec les compteurs des étages réseau et les mesures de temps. Déployer ce profil sur l’Arty et raccorder le collecteur à la VM de lab1. [Mise en service et compteurs](bringup-debug.md) |
| 2 | Gérer les annonces et le passage des secondes intercalaires | La sélection exige un accord d’au moins deux survivants et d’une majorité stricte des amonts configurés. Le profil scindé qualifie la fenêtre du dernier jour UTC, publie le LI et commande une correction d’une seconde au passage prévu. Le calendrier se réfère à l’intervalle d’ère 2000–2136. La correction est commandée depuis le domaine à 25 MHz puis appliquée par l’accumulateur à 100 MHz. Le banc multi-horloges mesure une application 349 ns après la frontière nominale pour LI 1 et 329 ns pour LI 2. Qualifier la reprise après une coupure d’alimentation proche de l’événement et mesurer ce délai sur carte. [RFC 5905 §7.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-7.3), [RFC 8633 §3.7.1](https://www.rfc-editor.org/rfc/rfc8633.html#section-3.7.1) |
| 2 | Qualifier xleave côté client amont | Le profil Chrony permet d’activer l’entrelacement avec `GLAUCIDE_UPSTREAM_XLEAVE`. L’Arty a confirmé les réponses entrelacées signées de Chrony en IPv4 et IPv6 et atteint la strate 2. Mesurer le gain d’offset et de gigue au repos et sous charge avant de retenir l’option en production. [RFC 9769 §2](https://www.rfc-editor.org/rfc/rfc9769.html#section-2) |
| 2 | Ajouter une sortie PPS de mesure | Mesurer la phase de l’horloge FPGA avec un instrument externe et séparer cette mesure du biais réseau et PHY. Garder cette sortie activable sur un profil de diagnostic avec une broche et des contraintes vérifiées. |
| 2 | Authentification par association amont | Le profil natif permet désormais de mélanger les associations classiques et AES-CMAC, avec une clé par slot. Les clés serveur restent provisionnées indépendamment. |
| 3 | Étendre AES-CMAC aux requêtes avec extensions côté serveur | Le serveur vérifie la chaîne d’extensions et le CMAC sur l’en-tête et les extensions, en IPv4 et IPv6 jusqu’à la MTU de 1 500 octets. Les réponses signées conservent 68 octets. La campagne sur carte atteint 99,14 Mbit/s avec 16 384 clients et aucune perte observée. [RFC 7822](https://www.rfc-editor.org/rfc/rfc7822.html#section-3), [RFC 8573 §3](https://www.rfc-editor.org/rfc/rfc8573.html#section-3) |
| 3 | Préparer le gigabit physique | Le chemin logique 32 bits a déjà été mis en charge en simulation. La validation à 1 Gb/s demande une cible dotée d’un PHY et d’une interface adaptés. Sélectionner la cible avant de modifier le front réseau, puis mesurer débit, compteurs de perte et écart au SFD sur le lien réel. |

NTS, les modes symétrique, diffusion et manycast, et le complément UDP à l’émission peuvent attendre un besoin d’interopérabilité précis. Pour la rotation des clés, qualifier d’abord le besoin de mise à jour sans redémarrage avant d’ajouter une commande d’écriture au FPGA.

Le chemin natif accepte les datagrammes UDP IPv6 atomiques indépendamment des autres fragments. Le réassemblage des fragments multiples reste hors du profil. [Régression IPv6](ntp-rfc-tests.md#fragments-ipv6-et-récupération-du-chemin-udp)

## Combien de tests RFC restent utiles

L’inventaire contient **274 tests Rust nommés sur 33 RFC, tous actifs**. Les tests couvrent les champs NTP, la cadence, les KoD, le filtrage, le passage d’ère, les checksums, les clés AES-CMAC et le mode entrelacé serveur. Réutiliser les matrices et les bancs existants avant de créer un nouveau test nommé. [Matrice RFC](ntp-rfc-tests.md)

**Le scénario ICMPv6 Port Unreachable est actif dans les deux cœurs natifs.**
Les tests vérifient la citation jusqu’à la MTU minimale, les fragments atomiques,
le checksum et la limitation du débit des erreurs. [RFC 4443 §3.1](https://www.rfc-editor.org/rfc/rfc4443.html#section-3.1)

**Le scénario de qualification de la fenêtre UTC est actif.** Des tests actifs vérifient le champ Poll après RATE, la purge du cache xleave au reset et le rejet des deux annonces NDP non conformes.
Le seul test ignoré par défaut simule la dérive à ±500 ppm pendant une seconde à 100 MHz. Il peut être exécuté séparément.

```sh
cargo test --release -p ntp_fpga --test clock_disc -- --ignored
```

| Lot | Test existant | Couverture restante |
|---|---|---|
| RFC 5905 §7.3 et RFC 8633 §3.7, secondes intercalaires | Les tests couvrent les annonces divergentes, la perte d’une voix, un falseticker, la fenêtre du dernier jour UTC, l’ère 2036, l’année 2100 et le déclenchement unique du saut de seconde. | Reprise après coupure d’alimentation proche de l’événement et caractérisation temporelle sur carte. |
| RFC 9769 §2, xleave côté client | Passage classique vers entrelacé, calcul sur les horodatages de l’échange précédent, repli après perte et AES-CMAC en IPv4 et IPv6. | Mesure indépendante de l’offset et de la gigue face à Chrony sur la carte. |
| RFC 7822 §3 et RFC 8573 §3, extensions signées | Le client et le serveur authentifient la chaîne complète en IPv4 et IPv6 jusqu’à une MTU de 1 500 octets. Les tests mélangent requêtes classiques et signées, vérifient les tags altérés et le rejeu xleave. | La charge a été validée sur carte. La prise en charge sémantique de types d’extension reste conditionnée à un besoin précis. |

La couverture d’un lot se juge sur les règles applicables reliées à un test et sur les écarts documentés. Pour l’image de carte, rejouer aussi deux campagnes complémentaires. La première mesure l’acquisition et la stabilité avec Chrony sur une durée suffisante pour observer les reprises. La seconde augmente la charge jusqu’à observer le premier décrochage et identifie l’étage concerné à partir des compteurs. Après chaque modification RTL, comparer les ressources avec la même instrumentation, puis vérifier le placement-routage à 100/50/25 MHz avec les 50 ps d’incertitude de hold avant le chargement.
