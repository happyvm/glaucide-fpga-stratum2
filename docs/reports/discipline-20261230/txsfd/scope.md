# S01, S02 et D02 — Du mot 40 au retour de l’horodatage TX

**Dans 48 des 92 scénarios simulés, une réponse classique de strate 2 franchit un saut d’une seconde avant son départ.** Les 48 paquets annoncent le vote LI correspondant, 1 ou 2. Le signe et la taille de l’écart sont ceux du saut, combinés avec le délai de mise en file. Le cas se produit également à vide. Le nombre d’essais reflète la grille choisie et ne mesure aucune fréquence d’incident.

Le [rejeu avec garde](../../tx-guard-20261230/README.md) réutilise ces entrées et ces échéances pour le candidat suivant. Les mesures de ce rapport décrivent le circuit avant correction.

## Deux intervalles distincts

Le [serveur](../../../../rtl/src/ntp_server32.rs) choisit définitivement T3 lors du transfert du mot commençant à l’octet 40 de la charge NTP, au front où `send_o && at40`. Si le réseau constate la nouvelle génération à temps, le serveur annule la trame par le bit d’erreur final. Après ce front, le passage par le calcul de signature, le transport, le magasin et la file MII n’entraîne plus de comparaison de génération susceptible de retirer cette réponse. Une signature correcte authentifie alors les dates choisies avant le saut.

Le circuit de confirmation prélève l’heure rapide **67 ns après le SFD TX** dans la phase étudiée. La compensation fixe restitue le compteur au SFD à une unité de 2⁻³² s près quand la marche de l’horloge est continue. Si une discontinuité survient pendant ces 67 ns, elle se retrouve dans la confirmation. Sa valeur peut différer d’une seconde de l’heure de départ même si T3 était correctement prédit.

| Scénario du [CSV](results.csv) | Cas | Résultat pour la réponse ciblée |
|---|---:|---|
| `control` | 4 | En l’absence de saut, T3 dépasse la lecture de l’accumulateur au SFD de 21 ou 22 unités de 2⁻³² s. |
| `fence` | 8 | La génération change côté réseau au plus tard au mot 40. Huit retours du pointeur, aucun commit ni départ NTP. |
| `lag` | 8 | Saut appliqué 10 ou 30 ns avant le mot 40, visible trop tard côté réseau. |
| `tail` | 8 | Saut 10 ou 30 ns après le mot 40. La trame signée peut encore être en calcul. |
| `saved` | 8 | Saut après la sauvegarde du contexte, avant le commit. |
| `queued`, `before` | 16 | Saut après le commit, avant le départ. Dans `before`, il précède le SFD de 23 ns. |
| `load` | 8 | Un écho ICMPv4 long occupe la sortie. Le délai du mot 40 au SFD est de 107,373 à 113,013 µs. |
| `history` | 8 | T3 entrelacé reprend les 64 bits de la confirmation précédente, vérifiés sur le fil. |
| `between`, `late` | 16 | Saut 17 ou 57 ns après le SFD. T3 reste proche de l’heure de départ. La confirmation reçue par le serveur est décalée de ±1 s. |
| `after` | 8 | Saut 97 ns après le SFD, après la capture. Ni T3 ni la confirmation ne prennent la seconde supplémentaire. |

Les 48 cas classiques concernés vont de `lag` à `load` inclus. Le CSV donne **T3 moins heure au SFD**, en entier signé modulo 2⁶⁴, avec 32 bits de fraction. Le résidu après retrait de la seconde signée va de −111,315 µs à +5,123 ns. Il s’agit du compteur RTL à 100 MHz échantillonné sur le signal SFD du MAC. Il n’y a ni interpolation entre ses fronts ni correction du PHY. Les huit valeurs historiques ne sont pas comparées au SFD courant. Le RTT calculé par un client qui soustrait T3 − T2 est une autre grandeur.

Exemple IPv4 clair, insertion LI 1, scénario `saved`. Le serveur fixe T3 à 60 695 ns et sauvegarde le contexte à 60 715 ns. L’accumulateur recule à 61 125 ns. Le réseau constate le changement de génération à 61 255 ns, avant le commit à 61 535 ns. La trame part à 62 388 ns avec T3 en avance d’une seconde et 22 unités de 2⁻³² s. **La connaissance du saut avant le commit ne suffit donc pas à annuler la réponse.**

## Instant de décision côté réseau

Le [calcul par intervalle](windows.py) classe les 48 réponses décalées selon la première observation de la nouvelle génération à 50 MHz. Le [préambule MII](../../../../rtl/src/mii_tx.rs) commence quinze demi-octets de 40 ns avant le front de référence du SFD. Le [résultat](windows.csv) sépare l’application du saut dans l’accumulateur et son observation par la logique réseau, ici 130 ns plus tard.

| Première observation de la génération côté réseau | Réponses | Marge mesurée |
|---|---:|---|
| Entre le mot 40 et le commit | 24 | Le réseau dispose encore de 280 à 3 420 ns avant le commit. |
| Après le commit, avant le préambule | 8 | L’écho ICMP laisse 86 653 à 92 293 ns avant le préambule. |
| Pendant le préambule | 8 | Le réseau apprend le saut 67 ns après le premier demi-octet. |
| Après le SFD | 8 | Le réseau apprend le saut 107 ns après le SFD. |

Un contrôle au commit pourrait donc détecter 24 de ces 48 cas. Même une vérification idéale de la génération réseau au premier demi-octet laisserait les 16 derniers cas. Pour les secondes intercalaires programmées, étudier un préavis suffisamment tôt avant la frontière et inclure les trames déjà en file. La durée d’une telle garde reste à établir sous contention, en tenant compte des horloges et du temps de préambule. Ces effectifs ne constituent pas une estimation du taux de couverture en exploitation.

## Confirmation et reprise

Le [banc](drive.svh) lit les réponses sur les broches MII simulées. La [sonde](tx.sv) distingue application du saut, observation réseau, décision, sauvegarde du contexte, commit, SFD, capture et enregistrement de la confirmation. La colonne `record_ns` date cette dernière écriture. Une confirmation peut être écrite même si la génération a interdit de sauvegarder le contexte. Dans les huit cas signés `lag` et `tail`, `save_ns` est vide.

Dans `tail`, `queued`, `between` et `late`, le banc rétablit artificiellement le statut après une avance de cinq secondes du compteur. Il renvoie le T2 de la réponse concernée puis celui de la réponse de reprise. Les 32 premières tentatives reviennent au mode classique. Les 32 suivantes reprennent le T3 confirmé de la nouvelle paire. Ce contrôle isole l’admissibilité de la paire dans le cache. Il ne reproduit pas l’acquisition des amonts.

## Méthode et suites

Les quatre profils sont IPv4 et IPv6, en clair et avec AES-CMAC. Le [pilote](sweep.py) réutilise le [contrôle de provenance](../../xleave-20261230/score.py), décode les trames émises et vérifie FCS, sommes de contrôle IP et UDP applicables, origines, T3 et signatures par OpenSSL. L’acquisition initiale et l’instant de la frontière sont préparés par le banc. La commande LI et le transfert de l’heure suivent le chemin du circuit. La grille porte sur une seule phase TX, une seule frontière et deux signes de saut. Elle ne couvre pas les resets avec trame en vol, les KoD ni la métastabilité.

Pour S01 et S02, distinguer les réponses encore annulables et les trames déjà remises à la sortie MII. Un contrôle limité au commit laisserait les cas `queued` et `before` ouverts. Avant de modifier l’arbitrage, qualifier une politique qui interdit le départ d’une réponse devenue périmée, préserve les trames commencées, maintient la cohérence du checksum et du CMAC et empêche qu’une confirmation ambiguë soit utilisée, côté serveur comme côté client. Le [rapport principal](../README.md) donne les commandes de rejeu.
