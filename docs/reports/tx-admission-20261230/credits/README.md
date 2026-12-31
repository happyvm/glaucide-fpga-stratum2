# S01 · Conservation des crédits jusqu’au FCS

Le [modèle expérimental v6](../../tx-expiry-20261230/queue/feedback.py#L8-L30) et le [chemin split32 v7](../../../../rtl/src/top_split32.rs#L631-L677) ont les mêmes points de comptage. La revue de la structure donne un premier plafond de 30 crédits. La [composition avec la preuve du chemin Ethernet](../balance/README.md) le ramène à **27 crédits**. Aucun abandon silencieux identifié après octroi si chaque producteur termine son paquet et si l’aval progresse. Les preuves locales v7 ci-dessous vérifient les signaux. La conservation de bout en bout reste une conclusion de revue.

## Un identifiant logique par octroi

À chaque front NET hors reset, ajouter le nombre d’octrois simultanés et soustraire un crédit si `ef_tx_valid && ef_tx_ready && ef_tx_data[1]`. Le script ne transporte aucun identifiant. Pour vérifier l’appariement, attribuer à chaque octroi le couple (source, numéro local) et le suivre avec son descripteur.

| Octroi initial | Premier emplacement compté | Transferts du même identifiant |
|---|---|---|
| [Réponse serveur](../../../../rtl/src/ntp_reply_route32.rs#L98-L164) `route.take` | `q4` ou `q6` | `uarb.t0` → `uq` puis chemin UDP |
| [Sonde client](../../../../rtl/src/udp_arb32.rs#L47-L89) `uarb4/6.t1` | `uq4` ou `uq6` | UDP → `ut*r` → `arb.t1` → `a*r` |
| [Contrôle IP](../../../../rtl/src/ip_arb32.rs#L46-L81) `arb4/6.t0` | `a4r` ou `a6r` | Comme UDP, IP → `h1/h2` → `tx_arb.t1/t2` → `eh` |
| [ARP](../../../../rtl/src/tx_arb32.rs#L139-L201) `tx_arb.t0` | `eh` | Les sept mots de [charge ARP](../../../../rtl/src/arp32.rs#L455-L463) suivent l’en-tête |

Chaque arbitre transfère le descripteur au front d’octroi et garde la source jusqu’au dernier mot accepté. Les branches peuvent se dépasser. Une FIFO globale ordonnée par octroi attribuerait parfois le mauvais identifiant. Dès `eh`, l’ordre est commun. [`h3/p3`](../../../../rtl/src/top_split32.rs#L675-L677) sont reliés à [Idle](../../../../rtl/src/clocked_helpers.rs#L9-L38). Toute activation de cette voie exigera de compter aussi `tx_arb.t3`.

## Abandons et blocages

- Le [serveur](../../../../rtl/src/ntp_server32.rs#L696-L746) peut annuler avant les métadonnées. Ensuite il clôt une réponse invalidée par `last.err`. Le [client](../../../../rtl/src/ntp_client32.rs#L970-L994) annule avant émission de la requête. [UDP4](../../../../rtl/src/udp4_tx32.rs#L87-L170) et [UDP6](../../../../rtl/src/udp6_tx32.rs#L88-L175) attendent le dernier mot, même après saturation du tampon, puis signalent l’erreur en fin de sortie.
- Une [troncature reçue avec `last`](../../../../rtl/src/ip_rx32.rs#L261-L280) conserve une fin en erreur. [ICMPv6](../../../../rtl/src/icmpv6_32.rs#L246-L262) transmet la fin de l’écho ou génère celle du message ND. En amont de l’arbitre IP, le [multiplexeur IPv6](../../../../rtl/src/icmp6_unreachable32.rs#L250-L269) transmet cette fin ou celle de l’erreur de port.
- [IPv4](../../../../rtl/src/ipv4_tx32.rs#L119-L178) et [IPv6](../../../../rtl/src/ipv6_tx32.rs#L93-L154) terminent une longueur invalide, tronquée ou dépassée par un seul dernier mot en erreur. [FrameBound32](../../../../rtl/src/eth_tx32.rs#L85-L122) fait de même au-delà de 1 514 octets. La purge éventuelle du reste ne restitue aucun crédit supplémentaire.
- [FcsAppend32](../../../../rtl/src/fcs32.rs#L147-L200) termine par `fcs | tail1 | abort`. Compter aussi `abort`, dont `body_len` vaut zéro. Exclure `tail0`. Aucun second retrait au [commit ou rewind](../../../../rtl/src/tx_words32.rs#L338-L363), à l’expiration ou au SFD.
- Un flux interrompu sans `last` peut retenir un crédit indéfiniment, notamment en collecte UDP ou pendant un [écho relayé](../../../../rtl/src/icmp_echo32.rs#L38-L60). Un aval bloqué peut produire le même effet. Un délai de garde ne permet pas de restituer un crédit sans annuler sa trame. `rst_net` efface ensemble compteur, files et états NET. Écarter les transferts de ce front et redémarrer les identifiants.

## Borne indépendante du rythme des octrois

Les [files](../../../../rtl/src/top_split32.rs#L310-L349) ont [deux places](../../../../rtl/hdl/arty_channel.v#L10-L35). Compter par famille cinq files de descripteurs indépendantes (`q`, `uq`, `ut*r`, `a*r`, `h1/2`) et une requête détenue par UDP avant émission vers IP. Les files de données représentent les mêmes paquets. Les entrées client, contrôle et ARP en attente de leur premier octroi sont hors compteur.

Ajouter deux places dans `eh`, une dans le [préfixe Ethernet](../../../../rtl/src/eth_tx32.rs#L30-L69), quatre pour les marqueurs de fin dans [les deux files internes](../../../../rtl/src/eth_tx32.rs#L139-L144) et une pour la fin retenue par le FCS. Le limiteur transfère ou purge sans stocker de fin. La borne prudente vaut **2 × (5 × 2 + 1) + 2 + 1 + 4 + 1 = 30**, sans supposer ces places simultanément occupables.

Cinq bits de stockage et six bits de calcul suffisent pour cette borne. [La v7](../../../../rtl/src/ntp_reply_route32.rs#L101-L118) en utilise sept et huit, vérifie le résultat avant réduction et interdit un retrait avec compteur initial nul, même si un octroi simultané masque le défaut. Un solde final nul peut cacher une perte compensée par un doublon. Il ne garantit ni la progression ni l’ordre après expiration du masque.

## Charge fil d’un seul front de réouverture

À 100 Mbit/s, le [calendrier](../../../../rtl/src/tx_schedule.rs#L55-L62) facture quatre cycles NET de 20 ns par octet. Chaque corps Ethernet réussi occupe au moins 60 octets et au plus 1 514. Ajouter 4 octets de FCS, 8 de préambule et SFD et 12 d’intervalle [MII](../../../../rtl/src/mii_tx.rs#L22-L44), y compris après la dernière trame.

| Octroi concurrent | Corps avant FCS, en octets | Octets fil avec intervalle |
|---|---:|---:|
| Contrôle IPv4 et contrôle IPv6 à la MTU | 2 × (14 + 1 500) | 2 × 1 538 |
| Sonde IPv4 en clair ou signée | 14 + 20 + 8 + (48 ou 68) | 114 ou 134 |
| Sonde IPv6 en clair ou signée | 14 + 40 + 8 + (48 ou 68) | 134 ou 154 |
| [Résolution ARP](../../../../rtl/src/arp32.rs#L308-L341) | 14 + 28, complétés à 60 | 84 |

Les [sondes](../../../../rtl/src/ntp_client32.rs#L23-L26) portent exactement 48 octets NTP, plus 4 d’identifiant et 16 de tag si [la clé amont est active](../../../../rtl/src/ntp_client32.rs#L571-L574). [Le mode entrelacé](../../../../rtl/src/ntp_client32.rs#L1042-L1064) remplit les champs existants aux positions 24 à 39. Les extensions acceptées en réception ne rallongent pas la sonde.

En laissant les cinq octrois indépendants, le maximum additif vaut **3 448 octets fil, soit 13 792 cycles NET ou 275,84 µs**. La fenêtre de [16 383 cycles](../../../../rtl/src/ntp_reply_route32.rs#L197-L207) dépasse ce coût de 2 591 cycles. Le [client unique](../../../../rtl/src/ntp_client32.rs#L1388-L1413) doit toutefois finir ses 12 ou 17 mots avant une autre sonde. Les [files `cy4/cy6`](../../../../rtl/src/top_split32.rs#L322-L325) de deux mots ne peuvent les absorber avant l’octroi UDP. La borne indépendante évite de devoir prouver cette exclusion.

Dans les trois RTL v7 [France](../../../../rtl/src/bin/top_gen.rs#L18), les quatre `up*_v6` et les identifiants de clé du client valent zéro. La seule sonde possible est IPv4 en clair, d’où une enveloppe de **3 274 octets, 13 096 cycles NET ou 261,92 µs**. Ces calculs isolent la charge ajoutée au calendrier sur un front. Ils excluent le reliquat antérieur, les attentes internes et les arrêts TX. Ils ne bornent pas le délai jusqu’à `finished`.

## Preuves locales v7

Le [rejeu](run.py) compare les définitions complètes des six modules et contrôle leur raccordement sur les profils compact `28ed19e5`, complet `948bcfd9` et sans signature `9fc4cca3`. Il vérifie par inspection du Verilog les horloges et resets NET, les ports des files entre producteurs et FCS, les sources inactives de la voie 3, `track=1`, la réservation commune, les notifications au routeur et `body_len` au calendrier. La vérification des fils ne démontre pas le contenu des adaptateurs de métadonnées.

| Module | Assertions prouvées | Témoins atteints | Hypothèses générées |
|---|---:|---:|---:|
| [IP4 et IP6](control.svh) | 2 × 25 | 2 × 10 | 0 |
| [UDP4 et UDP6](../../tx-latency-20261230/proof/poll.svh) | 2 × 26 | 2 × 11 | 0 |
| [Ethernet](ethernet.svh) | 32 | 11 | 4 |
| [FCS](fcs.svh) | 18 | 7 | 3 |
| **Total** | **152** | **60** | **7** |

- Les [observateurs IP et UDP](../../tx-latency-20261230/proof/arb.svh) et celui d’Ethernet suivent le dernier port accordé, y compris pendant les blocages. Hors reset, `control` et `arp` coïncident avec le transfert sur la voie 0. `poll` vaut zéro hors transfert client sur la voie 1, 192 pour 68 octets et 64 sinon. `reserve` masque uniquement les nouveaux octrois concernés. Les trames ouvertes peuvent aller jusqu’au dernier mot, y compris en erreur. L’arbitre Ethernet suppose `err ⇒ last` sur ses quatre entrées valides. Sa voie 3 reste libre dans la preuve locale.
- Le FCS suppose un `keep` contigu non vide et réserve aux derniers mots les masques partiels et `err`. Hors reset, `finished` équivaut au transfert d’un dernier mot en sortie. Un abandon termine dès le transfert en entrée avec longueur nulle. Après un dernier mot valide sans erreur, un décompte indépendant impose la fin en deux créneaux disponibles ou, avec bourrage, au plus seize. Un créneau correspond à un front où `out_ready` vaut 1. Le moniteur recompte sur 16 bits les octets acceptés, puis vérifie la longueur au succès avec un minimum de 60. L’interprétation en octets suppose que la taille tient sur 16 bits, ce que permet la limite Ethernet.
- Les resets restent libres en preuve et effacent le suivi au même front que les états NET. Aucun délai maximal n’est imposé aux blocages. La [preuve du routeur](../proof/run.py) traite séparément le compteur et la durée du masque.

## Rejeu

[SBY](check.sby) v0.72, Yosys 0.66 et Z3 4.13.3 vérifient le cas initial et l’induction à profondeur 4. Les témoins utilisent 8 pas pour les arbitres et 20 pour le FCS. Pour accélérer uniquement la recherche des témoins, `WITNESS` propose au FCS quatre scénarios avec bourrage, fin partielle, fin alignée ou abandon. Les [résultats](results.txt) incluent dix mutations rejetées avec contre-exemple, dont un crédit sur simple offre, une coupure pendant la réservation et un abandon sans restitution.

Depuis la racine du dépôt avec les trois outils dans le `PATH`, exécuter en série les commandes suivantes.

```sh
d=docs/reports/tx-admission-20261230/credits
v=out/tx-admission-20261230/v7
w=out/tx-admission-20261230/credits
mkdir -p "$w"
python3 "$d/run.py" "$v/rtl/arty_top.v" "$w/check" \
  --same "$v/full/arty_top.v" --same "$v/plain/arty_top.v" \
  --mutations > "$w/results.txt" && diff -u "$d/results.txt" "$w/results.txt"
```
