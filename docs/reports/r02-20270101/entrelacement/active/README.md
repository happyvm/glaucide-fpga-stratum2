# E1 · Interruptions TX successives et provenance de T3

**Verdict du 1er janvier 2027.** Sur les deux profils France v1, une ancienne réponse sans sauvegarde ne peut pas fournir le T3 d'une nouvelle réponse de même case et de même T2 après un saut. Même si TX s'arrête plusieurs fois avant le SFD, le compteur du client observe au plus **433 297 transitions** avant le retour d'une sonde en vol. Son retrait sans retour exige plus de 524 288 transitions. Il reste **90 991 transitions** de marge. Ce résultat porte sur l'ordre des événements. Une suspension de TX peut durer indéfiniment.

## Périmètre

- Profils compact et diagnostic SFD du [routage ND6](../../../r02-nd6-20270101/floor39/README.md). Quatre amonts IPv4 distincts en clair. Serveur IPv4 et IPv6, en clair et signé. Même demi-ère pour les dates sauvegardées. Une époque désigne ici la génération de l'horloge depuis le dernier saut.
- [Contrats S01](../../../s01-ntp-20270101/README.md) de longueur, de conservation et de progression. SYS, NET, SYNC et RX continus à 100, 50, 25 et 25 MHz. Les fronts montants TX sont espacés **d'au moins 40 ns**, sans maximum et sans contrainte de phase au redémarrage. Réception continue dans une trame, sans perte, débordement ni blocage de l'écriture RX. Files en état atteignable, offres maintenues, aucune purge ni sous-alimentation du MAC. [Reset commun](../delayed/order.md#reset-commun-de-la-carte) effectivement capturé dans chaque domaine.
- Deux issues supplémentaires pour les réponses périmées. Une [annulation terminale](../../../../../rtl/src/tx_words32.rs#L381) reprend le préfixe non commis, même magasin plein. Le [FCS](../../../../../rtl/src/fcs32.rs#L194) termine l'engagement NET. Une réponse [masquée après commit](../../../../../rtl/src/tx_words32.rs#L736) conserve son créneau interne et compte intégralement dans le calcul. Le masquage change les broches et le succès de la confirmation, sans suspendre la lecture. Le [rejet pour ancienneté](../../../../../rtl/src/tx_words32.rs#L497) ne vise pas les sondes du client.
- Commandes du [servo et du calendrier réels](../epochs/README.md). Aucune injection de statut synchronisé, de confirmation ni de mesure amont. Le passage à l'époque épuisée bloque le service. Hors périmètre, réinitialisation d'un seul domaine, perte physique du verrouillage, métastabilité et latence du PHY.

## Pourquoi une nouvelle sauvegarde ne peut pas précéder le retour ancien

Soit N le premier front NET qui constate un saut et R une réponse de l'ancienne époque. La [preuve du cache](../delayed/README.md) couvre les anciennes paires sauvegardées. Si R n'avait rien sauvegardé, elle couvre aussi un retour reçu avant la nouvelle insertion ou sur son front. Il reste à exclure un succès de R reçu **strictement après** cette insertion.

1. Si le SFD interne de R a déjà eu lieu à N, les T1 antérieurs sont [déjà livrés](../delayed/spacing.md). Sinon, pour pouvoir encore réussir, R a dû [figer T3](../../../../../rtl/src/ntp_server32.rs#L902) avant N. Ce qui compte est le transfert effectif des octets 40 à 43. Le [bilan des mots](../../../p02-length-20261231/link.svh) exclut que le onzième mot soit accepté si les douze ou dix-sept mots de R doivent encore traverser le routeur et que la file ne contient que deux places. Le routeur a donc déjà pris R.
2. Soit A cette prise. Le [routeur](../../../../../rtl/src/ntp_reply_route32.rs#L105) exige zéro engagement restant jusqu'à la fin NET et aucun accord concurrent. Les [invariants de liaison](../../../s01-turn-20270101/joins.py) et la [réservation](../../../s01-turn-20270101/round.svh) laissent les ports libres pour R, même si le magasin en aval est plein. Le [descripteur UDP](../../../s01-ntp-20270101/README.md#de-laccord-à-la-publication-udp) est publié au plus tard à A + 337. Un front pour [l'accord IP](../../../../../rtl/src/ip_arb32.rs#L45), un pour l'en-tête [IPv4](../../../../../rtl/src/ipv4_tx32.rs#L86) ou [IPv6](../../../../../rtl/src/ipv6_tx32.rs#L68), puis un pour [l'accord Ethernet](../../../../../rtl/src/tx_arb32.rs#L142) conduisent à **A + 340 au plus**. Ces transferts d'en-tête disposent chacun d'une place, indépendamment de la sortie FCS. L'arbitre garde son choix jusqu'à la fin. Une réouverture avant A + 352 exigerait déjà la fin de R.
3. Les sondes dont le T1 peut précéder R ont donc déjà passé la fin NET à A. Leurs requêtes appartiennent à une époque antérieure. [Le magasin et le canal commun](../../../p02-retire-20261231/README.md) conservent l'ordre des succès. Une annulation de R sans succès écarte directement le cas recherché.
4. Supposons un premier T1 attribué à tort. La borne ci-dessous interdit le retrait pour expiration avant ce retour. Une attribution correcte antérieure de cette même sonde est exclue par l'unicité de la confirmation. Le [client](../pending/README.md) conserve donc son identifiant. S'il est unique, seule la bonne case est choisie. S'il est en double, le client refuse l'écriture. Les anciens retours ne peuvent ainsi créer une ancre pour une sonde plus récente.
5. [D2](../../discipline/README.md) invalide les anciennes mesures. Le [chaînage des époques](../epochs/README.md) exige, pour sauvegarder à nouveau, une sélection issue de la nouvelle époque, donc un T1 d'une sonde émise à partir de N. Cette sonde ne peut passer devant R. Si le temps saute de nouveau, la même exigence s'applique à la génération retenue. Si TX ne reprend jamais, la nouvelle sauvegarde reste impossible tant que R attend son départ.

C'est une composition d'inductions locales, de l'ordre des liaisons et d'un budget de service. Elle ne suppose aucun délai minimal en secondes entre deux sauts. La [série de 104 simulations](../bursts/README.md) illustre la limite de cette composition. Quand le banc impose à la fois un retour retenu après le SFD et une resynchronisation sans T1, 16 essais reproduisent l'attribution incorrecte. Les 48 cas avec sauts et reprise laissée au circuit restent en alarme. Les commandes injectées servent à solliciter le chemin des dates, elles ne sont pas toutes réalisables par le servo.

## À quel front un saut impose-t-il encore un abandon ?

Le [moniteur du serveur](freeze.svh) part du transfert de la métadonnée de sortie et compte les mots acceptés. Il mémorise chaque changement d'époque sans supposer que les étiquettes sont croissantes. Il reprend les [abstractions de P02](../../../p02-cache-20261231/prove.py) sur la décision d'authentification et le compteur de cadence. Les entrées de temps, de disponibilité et de synchronisation sont libres.

- Si l'étiquette reçue est déjà périmée ou change avant la publication de la métadonnée, la demande ne peut pas ouvrir une sortie.
- Quand le saut survient après cette publication, **jusqu'au transfert du onzième mot inclus**, le dernier mot doit signaler l'abandon, même si l'étiquette reprend ensuite sa valeur initiale. Un saut ultérieur peut laisser finir la trame. Le magasin peut encore la masquer.
- Toute sauvegarde exige une sortie complète, la synchronisation, la même époque qu'à la publication et aucun saut intermédiaire.

Les [douze assertions par profil](freeze.txt) passent par induction de profondeur 3. Les témoins distinguent l'abandon, la fin valide avec saut tardif et le retour forcé de l'étiquette d'origine. Le dernier cas porte sur le serveur isolé. Le compteur du top interdit cette réutilisation.

Le [pilote du serveur](freeze.py) rejoue les entrées externes d’un témoin sur une copie du profil compact qui ignore l’abandon mémorisé. L’assertion sur le dernier mot échoue au pas 33. Ce contrôle négatif remplace une recherche libre interrompue au pas 14. Les inductions et les recherches de témoins gardent leurs entrées libres.

## Borne en fronts actifs

Le [calcul rejouable](budget.py) commence quand le client écrit les octets 40 à 43, au front où il ouvre son attente. La [sonde](../../../s01-ntp-20270101/poll.svh) atteint la publication UDP en sept fronts NET au plus. On réserve huit fronts TX avec la phase initiale. La suite traite chaque préfixe de l'attente, y compris si TX s'immobilise.

### De la publication à la fin NET

Le [décompte des sélections](../../../s01-ntp-20270101/README.md#de-la-publication-à-la-fin-net) donne 22 lancements Ethernet jusqu'à la sélection de la sonde, puis cinq autres possibles avant sa fin. Avec les cinq dettes initiales, au plus 27 trames produisent des mots FCS jusqu'à cette fin. On majore séparément les publications IP vers Ethernet à 29, les accords IP à 33 et les publications UDP à 35. Aucune nouvelle réponse serveur n'est admise devant une sonde qui attend sa fin NET.

On paie d'abord 4 096 fronts TX. Pour le prochain front actif k non facturé, on regarde le dernier front NET **strictement antérieur**. Deux positions examinées sont espacées d'au moins deux fronts NET, même si les pauses changent leur parité. Il y a deux cas.

- **Sortie FCS disponible.** Facturer ce seul front à l'[inventaire des causes de progression ou d'attente](../../../s01-source-20270101/README.md#attribution-des-cycles-sans-émission). Les reculs fixes conservent les positions distinctes pour chaque cause. Les échos initiaux ont fini leur réception après les 4 096 fronts, même avec sept fronts NET de recul. Pour un nouvel accord, les positions liées à la fin RX tiennent dans 121 820 + 7 × 20 ns. À 40 ns au minimum entre positions, il y en a au plus 3 050, bornes incluses. La somme vaut **128 255** avec le départ. Elle comprend 27 × 381 mots ou fins différées, 32 préfixes, 3 × 27 accords courants ou récents, 2 × (29 + 33) + 35 transitions amont, 370 × 35 absorptions de bourrage et 3 050 × 33 positions RX tardives, en plus des 4 096 fronts.
- **Sortie FCS bloquée.** Un [refus du magasin](../../../s01-idle-20270101/README.md#du-blocage-au-travail-disponible) remonte à 200 ns au plus avant le front NET, donc 220 ns avant k. Il implique [645 mots commis ou en retour](../../../s01-space-20270101/README.md) au moins. Les 64 places de suivi saturées en impliquent 1 008. Un seul crédit au plus est en retour, car les trois fronts SYS prennent au plus 30 ns. Au plus six lectures ont suivi le refus. Il reste au moins 638 mots commis, dont on retient **600**. Aucun retour arrière ne les efface.

Dans le second cas, facturer **12 500 fronts actifs consécutifs**, k compris, ou le reste de l'intervalle s'il est plus court. Reprendre ensuite au premier front non facturé. Le [vidage d'un préfixe commis](../../../store-20261231/budget.py) coûte au plus six fronts TX et trois SYS pour la publication, puis 88 + 1 024 × 8 + 64 × 43 + 65 × 22 fronts TX. On réserve 22 fronts par résolution au lieu de 20 pour les phases aux limites. Trois SYS coûtent au plus un front actif. Le total de 12 469 tient dans un bloc. Le [canal de retour](../../../s01-service-20270101/README.md#retour-de-confirmation-et-service-après-commit) redevient disponible en 100 ns avant toute nouvelle demande, séparée d'au moins 20 fronts TX. Allonger leurs intervalles conserve cette inégalité.

Chaque bloc complet consomme ainsi au moins 600 mots **distincts**. Le magasin et les files initiales en contiennent au plus 1 024 + 20. Même en imputant 380 mots à chacun des cinq engagements initiaux et des 27 lancements, on ne dispose que de **13 204 mots**. Il y a au plus 22 blocs entiers, plus un bloc éventuellement tronqué. On réserve un front de limite supplémentaire. Aucun poste ne dépend du nombre de pauses.

### De la fin NET à l'observation du retour

La [traversée](../../../s01-passage-20270101/README.md#passage-du-nombre-de-sélections-au-temps) contient au plus 2 + 16 + 2 mots. Pour chacun, 250 fronts actifs couvrent les 200 ns entre files, la publication, 88 + 22 + 1 fronts pour une première lecture, trois SYS de retour de crédit et encore 88 + 22 fronts et un SYS pour rendre une place de suivi. Après commit, on ajoute un bloc entier, puis 30 fronts pour la résolution et la livraison à NET.

Le [moniteur du compteur](ticks.svh) utilise deux activations d'horloge indépendantes, y compris simultanées. Entre resets, la somme des trois différences de phase entre étages ne croît que d'une unité au plus par front TX. Chaque transition observée par NET consomme une unité. Par sommation, même en commençant en plein trafic, on ajoute au plus **trois transitions** à l'ensemble de l'intervalle. Les cinq assertions passent par induction de profondeur 2 sur le module commun. Les trois témoins sont atteints et les deux modifications qui provoquent un surcomptage sont rejetées.

| Poste | Plafond |
|---|---:|
| Publication | 8 |
| Départ et positions disponibles | 128 255 |
| 22 blocs complets et un dernier bloc | 287 500 |
| Limite NET | 1 |
| Jusqu'au commit | 5 000 |
| Vidage après commit et livraison | 12 530 |
| Transitions déjà dans le synchroniseur | 3 |
| **Total** | **433 297** |
| [Seuil de retrait](../pending/README.md) | 524 288 |
| **Marge** | **90 991** |

## Rejeu

Le premier essai du magasin et une tentative avec déroulage ont atteint la limite de 180 s. En portant uniquement la limite à 900 s, l'induction des 60 assertions a abouti en 258 s. Le modèle SMT est identique à celui du premier essai. La modification du délai dans le script de rejeu porte uniquement sur le travail temporaire du magasin.

Le rejeu complet a reproduit les [résultats locaux](results.txt) à l’identique. Ils regroupent le compteur, la publication, les files, les arbitres, les causes d'attente et la capacité du magasin. Le [tableau calculé](budget.csv) est vérifié séparément. Utiliser les deux Verilog privés du profil France et les outils S01. Depuis la racine du dépôt, avec un répertoire neuf sous `out/`.

```bash
set -eu
umask 077
D=docs/reports/r02-20270101/entrelacement/active
W=$(mktemp -d "$PWD/out/e1-server.XXXXXXXX")
TMPDIR="$W" python3 -B "$D/freeze.py" "$COMPACT" "$SFD" "$W/check" > "$W/freeze.txt"
diff -u "$D/freeze.txt" "$W/freeze.txt"
bash "$D/verify.sh" "$COMPACT" "$SFD" "$PWD/out/e1-active-replay"
```
