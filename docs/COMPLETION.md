# Glaucide — Plan de complétude à 100 %

**Suivi au 1er janvier 2027.** La [feuille de route active](feature-roadmap.md) part de `73712ac` sur `opt/limiter-timing`. Voir les [dernières images routées](status.md), [l’audit reproductible](reports/audit-20261230/README.md) et le [premier lot de corrections locales](reports/roadmap-20261230/README.md). Les estimations historiques ci-dessous datent de `b0fab50` et restent sans valeur de certification.

**15 P0 ouverts après clôture de [P02](reports/p02-cache-20261231/README.md) et [S01](reports/s01-ntp-20270101/README.md) sur le profil numérique de `floor39`.** Le [lot 26](reports/store-20261231/README.md) vérifie les mémoires TX, les 33 canaux de métadonnées et le découpage des extensions. Le second routage reproduit les octets de configuration du lot 25. Le [lot 25](reports/retry-20261231/README.md) corrige le doublon à la reprise TX et reconduit la qualification locale du profil SFD à 87,22 % des slices. La [qualification hors carte](reports/offline-20261231/README.md) clôt U01 et T02 sur la référence SFD. R02 reste ouvert après la [relecture finale](reports/r02-20270101/finale/README.md). Le [bilan local](reports/local-20261231/README.md) clôt T01 sur le bitstream SFD identifié, étend les preuves T02 et P02 et résout trois écarts de simulation U01. Les [dix critères étudiés](reports/qualification-20261231/README.md) comportent encore des travaux de qualification. Le décompte porte sur les lignes non cochées marquées `(P0)`. La [matrice des 281 scénarios RFC](reports/rfc-20261230/README.md) clôt R01. Les [corrections des KoD](reports/kod-policy-20261230/README.md) traitent une partie de R02 en simulation. La [qualification simulée de la pile réseau](reports/network-20261230/README.md) clôt N01 sur le profil scindé v9. La [précision au départ](reports/tx-accuracy-20261230/README.md) reste à qualifier sur carte.

[Banc R02 du 1er janvier](reports/r02-20270101/arty/board/README.md) sur `04b5920` après routage `floor39` et chargement JTAG volatil. Les 2 048 requêtes IPv4 et IPv6, claires et signées, ont obtenu une réponse valide en strate 2. La limite de 12 requêtes/s sur le LAN partagé laisse ouverts les essais physiques de saturation et de précision.

## Périmètre et méthode

Cible : appliance NTP stratum 2 sur Artix-7, Ethernet 100 Mbit/s, IPv4/IPv6, quatre amonts, AES-CMAC et mode entrelacé. NTS, Gigabit, modes symétrique et broadcast ne sont pas des prérequis v1. Les pourcentages sont les estimations de maturité précédemment données, pas des taux de couverture mesurés. Un domaine atteint 100 % lorsque ses critères d'acceptation sont satisfaits et documentés pour le même candidat de release. Les seuils proposés ci-dessous sont des objectifs à ratifier, pas des performances acquises. P0 = bloquant pour la qualification ; P1 = bloquant pour la production ; P2 = industrialisation.

**Historique des essais physiques.** Le candidat `b0fab50` a été chargé sur l'Arty et testé sur le banc physique. La [qualification des 18 et 19 décembre](reports/lab1-20261218/README.md) documente 2 363 392 échanges sans perte à 99,122 Mbit/s, les tirs natifs ntpperf, le corpus réseau et un incident LAN avec récupération de synchronisation. Les résultats de simulation, de preuve et de routage complètent la validation physique. Les tests RFC ne constituent pas une certification exhaustive.

## 1. Serveur NTP — 99 % → 100 %

La [décomposition TX](reports/tx-wait-20261222/README.md) localise les attentes. Les [bornes de service sous concurrence](reports/s01-ntp-20270101/bounds.csv) couvrent les quatre classes sous horloges continues. Le [lot T2/T3](reports/clock-step-20261230/README.md) corrige en simulation le [mélange des époques](reports/rust-review-20261222/second-pass.md).

- [x] S01/S02 (P0, simulation) [Réduire l’écart de T3 en contention](reports/tx-latency-20261230/README.md). Sur 62 scénarios, les 23 réponses de plus de 200 µs disparaissent. Les 72 réponses des sept rafales mixtes et les 32 réponses en concurrence avec une sonde respectent la cible de 100 ns au SFD confirmé.
- [x] S01 (P0, simulation) [Admission après saturation](reports/tx-admission-20261230/README.md) sur Arty scindé. Le suivi des trames jusqu’au FCS, abandons compris, ramène l’écart à 21,653 ns au plus sur les 20 réponses de reprise avec trois échos. Les 14 dépassements par ARP disparaissent. Les [contrats locaux](reports/tx-admission-20261230/balance/README.md) donnent un maximum de 27 engagements.
- [x] S01 et S02 (P0, routeur) [Lot 22](reports/qualification-20261231/README.md). Borne de prise conditionnelle, témoins de délai et vérification des octets et des délais MII sur 160 échanges NTP.
- [x] S01 (P0, périmètre local) [Lot 24](reports/offline-20261231/README.md). Rotation et service au MAC prouvés sous hypothèses. Deux sondes à 18,24 µs à la reprise TX en simulation.
- [x] S01 (P0, progression locale) [Lot 25](reports/retry-20261231/README.md). Arbitrage UDP et IP au plus tard à la deuxième occasion éligible. De la prise du mot 40 à la demande IP, au plus 7 cycles NET en clair et 132 en signé sous les hypothèses du banc. Au plus trois autres prises IP après publication.
- [x] S01 (P0, progression TX) [Lot 26](reports/store-20261231/README.md). Borner la publication d’un commit à six fronts TX et trois SYS. Borner le vidage interne à 493,550 µs sous horloges continues et confirmations disponibles. Vérifier la reprise à mémoire pleine et les 91 FCS par simulation sur 40 phases et deux profils.
- [x] S01 (P0, progression locale) [Banc de concurrence du 1er janvier](reports/s01-service-20270101/README.md). Canal de confirmation disponible à temps. Sur 80 essais, maximum de 363,449 µs du commit au SFD et 370,009 µs au dernier quartet du FCS hors pause. Les 2 760 trames complètes sont confirmées une fois chacune.
- [x] S01 (P0, routeur) [Délais sur plusieurs réouvertures](reports/s01-service-20270101/results.txt). Pour quatre concurrents, prise en 7,53662 ms si la demande reste éligible et si chaque fenêtre vide les engagements ou en retire cinq à temps. Vérification du débit réel encore ouverte.
- [x] S01 (P0, top complet) [Reproduire le report avec les producteurs réels](reports/s01-top-20270101/README.md). Sur chaque profil, 129 réouvertures consécutives avec fin et attribution ARP simultanées sous pauses TX. Les 258 prises des 101 essais sans pause interviennent en 960 ns au plus. Les 103 assertions sur le chemin NET passent sur les deux profils.
- [x] S01 (P0, magasin TX) [Borner le retour de place](reports/s01-space-20270101/README.md). Sous horloges nominales et contrat de trame, la [borne révisée](reports/s01-mixed-20270101/README.md) pour 645 retours vaut 276,460 µs. Dans le cas à 22 entrées, la file FCS est pleine pendant 95 % des 1 120 cycles NET après réouverture.
- [x] S01 (P0, fin RX) [Traiter les 15 cas au masque 29](reports/s01-tail-20270101/README.md). Le dernier mot de l’écho IPv4 est déjà en mémoire RX à la réouverture et l’erreur IPv6 est préparée localement. Les 368 derniers mots d’écho passent sans attente de donnée. La prise intervient au plus tard 481 cycles NET avant la dernière occasion dans les 15 cas.
- [x] S01 (P0, horloges continues) [Couvrir les longueurs variables, les réceptions en cours et les fenêtres consécutives](reports/s01-mixed-20270101/README.md). 60 scénarios par profil, 13 700 trames, 280 prises NTP en 150,74 µs au plus. Les refus sur plusieurs fenêtres sont reproduits sur le routeur isolé avec des fins programmées.
- [x] S01 (P0, occupation MAC) [Distinguer la saturation aval des attentes de production](reports/s01-idle-20270101/README.md). Les 90 attentes sous charge gardent le MAC occupé. Les 26 attentes avec MAC inactif concernent le client amont et durent au plus 48 cycles NET. Les 105 scénarios par profil donnent des événements identiques. La composition des preuves locales donne une condition nécessaire de refus durable à l’arbitre Ethernet.
- [x] S01 (P0, serveur sous concurrence) [Borner la prise à partir de la première ouverture éligible](reports/s01-source-20270101/README.md). Sous le contrat à horloges continues et trames valides, au plus 145 fenêtres complètes manquées. Les 360 échos suivis par profil donnent une dernière absence au plus 213 ns après rangement de la fin RX. Les 18 inductions, deux vérifications SAT et 105 scénarios par profil passent.
- [x] S01 (P0, réservation) [Vérifier les occasions d’accord entre prises serveur](reports/s01-access-20270101/README.md). Une sonde IPv4 maintenue ne peut manquer deux prises successives sous le contrat du profil. Les 59 scénarios par profil reproduisent aussi des refus prolongés pour ARP et ICMPv6. La répétition du refus est démontrée sur le contrôle des arbitres sous entrées périodiques.
- [x] S01 (P0, arbitrage) [Conserver le droit de transfert des contrôles](reports/s01-turn-20270101/README.md). Sous le contrat du profil, une seule prise NTP peut dépasser l’offre maintenue. Les essais ciblés couvrent 139 scénarios par version, 167 tests Rust et 70 bancs Rust/Verilog. Le routage local utilise 11 703 slices et respecte le timing.
- [x] S01 (P0) [Clôture de la progression TX](feature-roadmap.md#s01--progression-tx). Justifier une borne de service par classe sous [concurrence durable](reports/tx-admission-20261230/proof/README.md), de l’admission au FCS. Borner en temps la libération des ports ARP et ICMP avec les accords différés. Borner le vidage initial et la suite du service des sondes après accord UDP4. Vérifier les deux fenêtres de garde et la reprise après interruption, sans perte ni doublon hors retraits prévus.
  - **Clos le 1er janvier 2027 sur le [profil numérique](reports/s01-ntp-20270101/README.md)** de `5af99c3` avec réouverture locale, horloges continues à 100 Mbit/s, quatre amonts IPv4 en clair. De l’accord au FCS, les [plafonds](reports/s01-ntp-20270101/bounds.csv) atteignent 2,01201 ms pour ARP, 6,85169 ms pour ICMP, 9,61283 ms pour les réponses et 18,53627 ms pour les sondes IPv4. Les [producteurs ICMPv6](reports/s01-mux-20270101/README.md) et les [sondes simultanées](reports/s01-ntp-20270101/burst/README.md) sont couverts.
  - Les [deux gardes LI](reports/s01-calendar-20270101/mixed/README.md) conservent 6,007105 ms de marge calculée. Les [664 reprises par profil](reports/s01-resume-20270101/README.md) donnent une confirmation unique pour chaque réponse complète, aucune pour les retraits. Le comportement physique face aux préfixes écourtés relève de S02.
- [x] S01/S02/D02 (P0, simulation) Prévenir le départ des réponses lors d’une seconde intercalaire programmée. Les [92 scénarios TX](reports/tx-guard-20261230/README.md) ne produisent plus les 48 réponses décalées ni les 16 confirmations ambiguës. Les 100 demandes en garde restent sans réponse, y compris sans vote. Les [47 scénarios de vote](reports/tx-guard-20261230/late/scope.md) confirment l’annulation des deux signes jusqu’au dernier front précédant la cible.
- [x] S02/D02 (P0, simulation) Écarter les requêtes ayant traversé [quatre sauts avant la prise des métadonnées](reports/four-step-20261230/README.md). Les 96 demandes périmées restent sans réponse, les 96 suivantes sont servies en alarme et les huit témoins sont inchangés. Les 40 essais aux limites incluent le rejet à générations égales après épuisement. Les 32 essais de reprise vérifient le retour du service en alarme avec un reset simultané ou les cinq sorties de `arty_reset.v`.
- [x] S02/D02 (P0, simulation) Distinguer [deux sauts avant la prise des métadonnées](reports/double-step-20261230/README.md). Les 64 requêtes concernées sont écartées et les 64 suivantes reçoivent une réponse en alarme. Les quatre témoins restent identiques. Douze cas supplémentaires vérifient le cache entrelacé avec une paire déjà confirmée.
- [x] S02/D02 (P0, simulation) Protéger les réponses en vol jusqu’au transfert du mot 40, empêcher la sauvegarde en alarme sur le serveur discipliné et vérifier la reprise. Les 68 scénarios classiques, les 20 entrelacés et les 24 sous contention ICMP passent avec les deux formats de métadonnées.
- [x] S02/D02 (P0, simulation) [Prendre le SFD au lancement](reports/tx-launch-20261230/README.md). Vérifier T1 sur 40 phases TX avec et sans arrêt, les six restitutions entrelacées après interruption et le rejet de la confirmation de l’ancienne génération après resynchronisation.
- [x] S02 (P0, simulation) [Annuler une réponse périmée après validation](reports/tx-expiry-20261230/README.md). Les 22 arrêts de 100 µs avant le SFD ne produisent plus de réponse complète ni de confirmation. Les 33 sondes de reprise passent. Sur 200 demandes, la garde de reprise supprime deux réponses erronées et deux encore précises en plus des 63 déjà écartées.
- [x] S02 (P0, simulation) Détecter le [retard cumulé entre premier mot et SFD](reports/tx-deadline-20261230/repeated/README.md). Sur 26 cas, 20 réponses supplémentaires sont retirées sans confirmation. Les 216 réponses conservées restent à 84,983 ns du SFD au plus et les 52 sondes de reprise passent.
- [x] S02 (P0, simulation) [Comparer le T3 classique au lancement effectif](reports/tx-accuracy-20261230/README.md). Sur 360 réponses, les huit dépassements résiduels disparaissent et cinq réponses précises sont rétablies. Les 305 réponses complètes restent à 94,995 ns du SFD au plus. Les [20 réponses entrelacées](reports/tx-accuracy-20261230/mode/README.md) reprennent leur marque historique.
- [x] S02/D02 (P0, simulation) [Rejouer les 24 sauts de ±1 seconde autour du SFD](reports/tx-accuracy-20261230/jump/README.md). Les 16 sauts précédant la capture retirent la réponse sans confirmation, même dans les huit cas où T3 était juste au départ. Les huit autres préservent la confirmation. Les 24 requêtes suivantes reçoivent une réponse classique LI 3, strate 16.
- [ ] S02 (P0) Qualifier les préfixes écourtés au PHY. Étendre la [preuve locale du mode](reports/tx-accuracy-20261230/hold/README.md) et les [contrôles de longueur](reports/tx-accuracy-20261230/queue/README.md) aux producteurs réels, aux abandons, resets, blocages prolongés, KoD et états non synchronisés sous trafic concurrent. Vérifier les délais sur carte et les cas proches de 100 ns avec une référence indépendante.
- [ ] S03 (P1) Vérifier interopérabilité avec chrony, ntpd/NTPsec et Windows Time pour les modes effectivement supportés.

**Acceptation :** aucun paquet invalide accepté dans le corpus négatif ; aucune réponse erronée dans le corpus positif ; erreur T3 classique bornée et publiée (objectif proposé ≤ 100 ns au SFD sur trafic admis, hors PHY) ; toute limitation documentée.

## 2. Client NTP — 98 % → 100 %

- [ ] C01 (P0) Valider sur carte les quatre associations, IPv4 et IPv6, CMAC amont et xleave client, y compris renouvellement de session et fallback classique.
- [x] C02 (P0) [Matrice des associations](reports/neighbor-20261230/matrix.md) et [douze scénarios MII](reports/neighbor-20261230/README.md). Perte, retard, duplication, réordonnancement, réponses usurpées et KoD RATE/DENY/RSTR contrôlés. Reprise sans reset après changement de MAC et indisponibilité de la passerelle vérifiée en IPv4 et IPv6. Les essais physiques relèvent de C01 et E02.
- [ ] C03 (P1) Vérifier le polling, les ports dynamiques, la récupération après coupure et le passage d'ère 2036 ; qualifier l'entropie des identifiants/ports.

**Acceptation :** aucune mesure périmée ou non authentique utilisée selon le profil ; récupération automatique après retour d'une majorité admissible ; délais d'acquisition et de récupération publiés.

## 3. Pile réseau IPv4/IPv6 — 98 % → 100 %

- [x] N01 (P0) [Tester la pile IPv4/IPv6 en simulation MII](reports/network-20261230/README.md). Les 95 simulations du profil scindé v9 couvrent MTU, longueurs incohérentes, FCS, sommes, fragmentation et extensions IPv6, ARP, NDP et échos en charge mixte. Les 2 309 trames donnent 1 119 réponses et 1 190 silences attendus. Les 2 309 crédits RX sont rendus et les nombres d’octrois et de fins TX concordent pour chaque simulation. La charge prolongée, le matériel et la conformité normative restent suivis séparément.
- [x] N02 (P1) [Vieillissement des caches ARP et NDP](reports/neighbor-20261230/README.md). À 50 MHz continus, l’ancienne entrée expire dans les 128 s suivant son écriture. Le prochain sondage sollicite à nouveau la passerelle. Le délai jusqu’à la mesure dépend ensuite des réponses.
- [ ] N03 (P1) Tester link flap, renégociation PHY, adresses dupliquées et changements réseau ; vérifier que les paquets rejetés ne bloquent pas les files.

**Acceptation :** comportement documenté pour chaque classe de paquet, récupération sans reset manuel, absence de fuite de crédits ou de blocage permanent. DHCP/SLAAC facultatifs si configuration statique assumée.

## 4. Conformité du profil RFC — 97 % → 100 %

Le pourcentage du titre est une estimation historique d’avancement. La [qualification R02](reports/r02-20270101/finale/README.md) se décide sur les obligations applicables et les écarts motivés. Aucun taux de conformité n’est déduit des tests ou du nombre de fiches.

- [x] R01 (P0) [Relier les 281 scénarios sur 33 RFC aux paragraphes, au code et aux résultats](reports/rfc-20261230/matrix.md). Les [293 correspondances](reports/rfc-20261230/README.md) distinguent force normative, rôle, observation et limite. Les 12 bancs passent 306 exécutions nommées et huit autres sélectionnées par le filtre.
- [x] R02 (P0, KoD en simulation) [Vérifier la même sonde après un code X, le retrait groupé sur DENY et RSTR et les dates de RATE en mode entrelacé](reports/kod-20261230/README.md). Le filtre invalide la fenêtre de chaque association retirée. Les 368 demandes du banc MII mixte conservent leurs délais.
- [x] R02 (P0, client en simulation) [Écarter les KoD sans action et ralentir les sondes du même serveur après RATE](reports/kod-policy-20261230/README.md). Sur 36 observations, les 12 réponses horaires précédées de INIT, STEP ou ZZZZ sont acceptées et les huit départs prématurés d’une seconde association disparaissent.
- [x] R02 (P0, serveur) [Lot 22](reports/qualification-20261231/README.md). Caractériser le repli classique en cas de T2 répété sur les deux familles et les deux voies du cache. Reproduire T2 sur quatre phases MII et exclure le recul injecté à la sortie du servo.
- [x] R02 (P0, périmètre local) [Lot 24](reports/offline-20261231/README.md). Vingt essais de cadence dont deux avec perte de confirmation. Choix de T3 et alarmes du servo vérifiés par SAT.
- [x] R02 (P0, client et servo) [Lot 25](reports/retry-20261231/README.md). Corriger la double sonde en reprise TX, contrôler le retrait après perte et la propagation de PANIC au statut interne.
- [x] R02 (P0, extensions) [Lot 26](reports/store-20261231/README.md). Documenter les politiques de réception et vérifier par SAT les longueurs de champs, la fin de la zone couverte et la distinction entre profils clair et mixte.
- [x] R02 (P0, première revue documentaire) [Examiner les sept priorités et indexer les 33 RFC](reports/r02-20261231/README.md). Écarts établis sur le réassemblage IPv4 et IPv6, les options IPv4 et la remise des erreurs ICMP. La première revue précédait le registre et les corrections du 1er janvier.
- [x] R02 (P0, décision de profil) [Retenir 128 ms pour le seuil de saut du servo](reports/r02-20261231/README.md#seuil-de-saut-du-servo). Les conditions de reprise après PANIC sont actées en D3.
- [x] R02 (P0, périmètre v1) [Reporter les options IPv4 avancées et le parcours des extensions IPv6 en P2](reports/r02-20261231/README.md#limites-de-la-v1). IPsec (AH et ESP) est hors périmètre. Les extensions NTP sont suivies séparément en X1 et X2.
- [x] R02 (P0, profil du 1er janvier) [KoD et cadence TX](reports/r02-20270101/kod/README.md) avec quatre adresses distinctes, [remise des erreurs ICMP à NTP](reports/r02-20270101/icmp/README.md), apprentissage IPv6 provisoire et reprise des contrôles IP de N01.
- [x] R02 (P0, dossier de revue) [417 fiches sur 33 RFC](reports/r02-20270101/registre.md) et [première relecture](reports/r02-20270101/relecture.md). Les preuves couvrent notamment les deux voies du cache, le STEP initial et le retrait du statut synchronisé après PANIC.
- [x] R02 (P0, client IPv6) [Après trois sollicitations sans réponse, abandonner puis reprendre quand le voisin revient](reports/r02-nd6-20270101/README.md). Le résultat local est conservé par association. Dix simulations MII passent sur deux profils. Ces résultats supposent TX disponible.
- [x] R02 (P0, mesure ND6) [Vérifier la cadence au SFD après arrêt de TX](reports/r02-nd6-20270101/spacing/README.md). Sur le producteur précédent, par profil, 13 des 28 scénarios ont au moins un intervalle inférieur à une seconde et deux expirent avant le troisième SFD.
- [x] R02 (P0, correction ND6) [Déclencher le temporisateur au retour du SFD de la sollicitation](reports/r02-nd6-20270101/confirmed/README.md). Sur les 56 scénarios, zéro intervalle trop court et zéro expiration anticipée. [Reprise vérifiée](reports/r02-nd6-20270101/confirmed/mii/README.md) avec un et quatre amonts. Le résultat concerne les tentatives d’une même résolution sur les deux profils simulés.
- [x] R02 (P0, cadence ND6) [Reproduire les départs à 19,520 µs](reports/r02-nd6-20270101/independent/README.md) puis [garantir une seconde entre toutes les sollicitations du même voisin](reports/r02-nd6-20270101/guard/README.md). Les profils compact et SFD conservent la garde après une annonce précoce et laissent progresser les cibles distinctes.
- [x] R02 (P0, implantation ND6) [Comparer le profil France SFD `floor39` à `83143b8`](reports/r02-nd6-20270101/floor39/README.md). Le routage occupe 12 107 slices (+158) et respecte les trois fréquences, avec +168 ps de setup et +13 ps de hold. La garde du client nécessite un amont IPv6 pour être conservée.
- [x] R02 (P0, état des voisins) [Qualifier le changement de MAC, la reprise à l’expiration et le DAD au démarrage](reports/r02-nd6-20270101/profile/README.md). Le diagnostic précède le traitement du DAD local et la mise à jour des entrées complètes.
- [x] R02 (P0, E1) [Rattacher la confirmation à la bonne réponse après plusieurs interruptions TX et sauts d’horloge](reports/r02-20270101/entrelacement/active/README.md). Sur les deux profils France, 90 991 transitions de marge avant le seuil de retrait de T1. La [réacquisition](reports/r02-20270101/entrelacement/epochs/README.md) exige une nouvelle mesure. [104 simulations](reports/r02-20270101/entrelacement/bursts/README.md) dont 48 contrôles avec synchronisation forcée hors contrat.
- [x] R02 (P0, E2 clos pour la v1) [Évaluer la répétition des dates et la reprise après une seconde intercalaire](reports/r02-20270101/entrelacement/repeat/README.md). La barrière et les corrections d’horodatage protègent les T2 encore utilisables sur le profil France. Les 48 scénarios du serveur et 72 du client passent. Les dates mesurées et le repli classique sont conservés. L’écart à la régénération est accepté pour la v1.
- [x] R02 (P0, D1 mesuré) [Caractériser la convergence du servo](reports/r02-20270101/discipline/slew/README.md). Douze trajectoires sur le profil France. Pour ±1 s, le retour en strate 2 précède de plus de 16 min le retour durable sous 1 ms dans les deux cadences simulées.
- [x] R02 (P0, D1 clos hors carte) [Confirmer le saut et revalider la strate 2](reports/r02-20270101/discipline/integration/confirmation/README.md). Les 40 trajectoires couvrent gigue, pertes, dérive et contrôles sans saut. Les 756 réponses près de l’échéance de maintien et les [744 requêtes lors des reculs](reports/r02-20270101/discipline/integration/rewind/README.md) vérifient les deux tops. La revalidation prend jusqu’à 1 h 44 min 32 s dans les essais avec dérive et asymétrie.
- [x] R02 (P0, implantation D1) [Routage France SFD avec `floor39`](reports/r02-20270101/discipline/integration/confirmation/floor39/README.md). 12 150 slices, 76,66 %, WNS +1,737 ns et WHS +10 ps après ajout de la confirmation sous délais variables. Aucune intervention sur carte.
- [x] R02 (P0, D2 et D3) [Vérifier l’invalidation après saut et la reprise autonome](reports/r02-20270101/discipline/README.md). Les quatre associations invalident leur historique temporel. Deux bonnes corrections de même génération lèvent PANIC. Les [672 simulations des réponses](reports/r02-20270101/discipline/publication/README.md) confirment la propagation et le maintien du statut des trames déjà décidées.
- [x] R02 (P0, X1) [Limiter les requêtes claires du serveur mixte à 48 octets de charge NTP](reports/r02-20270101/extensions/README.md#x1--compatibilité-des-requêtes-en-clair) en IPv4 et IPv6 pour la v1. Les extensions en clair, même valides, restent sans réponse. Le [chemin clair](reports/r02-20270101/extensions/format/README.md) est vérifié sur les deux profils mixtes.
- [x] R02 (P0, X2) [Extensions NTP signées](reports/r02-20270101/extensions/README.md#x2--messages-signés) qualifiées en IPv4 et IPv6 pour le client et le serveur.
- [x] R02 (P0, DAD local) [Vérifier l’unicité des adresses avant le service IPv6](reports/r02-nd6-20270101/dad/README.md) sur le profil France scindé. Contrôler le départ des sondes, le délai complet, les conflits et la continuité d’IPv4. Qualification hors carte sous hypothèses multicast documentées.
- [x] R02 (P0, cache IPv6) [Actualiser les entrées complètes du cache](reports/r02-nd6-20270101/cache/README.md). Destination des sondes après changement de MAC, état STALE, perte et reprise du rôle de routeur vérifiés sur 96 simulations MII avec amonts IPv6 et DAD désactivé.
- [x] R02 (P0, NUD) [Vérifier la joignabilité des voisins IPv6](reports/r02-nd6-20270101/nud/README.md) par trois sondes unicast au maximum et reprendre la résolution au sondage suivant. Routes statiques et amonts IPv6 simulés avec DAD désactivé.
- [x] R02 (P0, revue indépendante) [Relire les 417 fiches et les décisions](reports/r02-20270101/finale/README.md). Avis IPv4, IPv6 et NTP consignés. Les clôtures fonctionnelles restent bornées aux configurations évaluées.
- [x] R02 (P0, IPv4) [Vérifier la livraison à TTL nul et le rejet de la diffusion dirigée en source](reports/r02-20270101/ipv4/README.md) dans les deux rôles. Fiches 18, 73, 77 et 135 établies dans le profil v1.
- [x] R02 (P0, démarrage) [Borner la première date acceptée par le profil France](reports/r02-20270101/cold/README.md). Sept assertions et sept témoins. Reprise en strate 2 après refus d’une date trop ancienne.
- [x] R02 (P0, ICMPv4) [Signaler les protocoles et ports fermés ainsi que les erreurs d’options localisables](reports/r02-20270101/icmp4/README.md). Citations et continuité du service vérifiées sur les deux profils. Minimum de 100 ms entre admissions.
- [ ] R02 (P0) [Qualifier le service NTP v1 sur datagrammes complets](feature-roadmap.md#suites-de-la-relecture-normative). Statuer sur la portée de la discipline NTP, le choix des ports, la portée du plancher après acquisition, les limites des diagnostics IPv4 et les conditions du réseau administré. Faire relire les décisions modifiées.
- [ ] R03 (P1) Vérifier RFC 5905, 8573, 9769 et exigences réseau applicables ; couvrir secondes intercalaires, 2036, KoD, extensions et cas négatifs.
- [ ] R04 (P2) [Réassemblage IPv4 et IPv6](feature-roadmap.md#r04--réassemblage-ipv4-et-ipv6-p2). Traiter la réception en plusieurs fragments, les expirations et leurs notifications ICMP. Réexaminer ce point si un besoin d’interopérabilité apparaît ou si la conformité complète de l’hôte IP devient un objectif.
- [ ] R05 (P2) [Options IPv4](feature-roadmap.md#r05--options-ipv4-p2). Étendre leur traitement, leur remise aux couches supérieures et leur sélection en émission.
- [ ] R06 (P2) [Extensions IPv6](feature-roadmap.md#r06--extensions-ipv6-p2). Parcourir les en-têtes supplémentaires, notamment Hop-by-Hop et Destination Options. IPsec est exclu.

**Acceptation de R02.** Tracer toutes les exigences, y compris les écarts reportés. Aucun MUST ou MUST NOT du profil retenu ne doit rester en échec ou sans preuve. Motiver les écarts aux SHOULD et SHOULD NOT et consigner la revue indépendante. [Les écarts IP de R04 à R06](reports/r02-20261231/README.md#limites-de-la-v1) restent documentés même après clôture de R02.

## 5. AES-CMAC — 99 % → 100 %

- [x] A01 (P0) [Comparaison AES-CMAC avec OpenSSL](reports/cmac-validation-20261230/README.md). Les cœurs client et serveur couvrent chacun 360 longueurs. Les 776 rejets et 776 reprises sont conformes. Les 38 vecteurs du dépôt concordent avec OpenSSL. Deux clés publiques ont servi aux simulations. La saturation reste suivie en A03.
- [ ] A02 (P1) Définir provisionnement, rotation, révocation, stockage et effacement des clés ; empêcher leur fuite dans logs et artefacts publics.
- [x] A03 (P0) [Aucun repli en clair des associations signées sous saturation](reports/cmac-backpressure-20261230/README.md). Les douze scénarios du client rejettent les 544 réponses inadmissibles. Sur le MII simulé du profil mixte, les 16 sondages amont restent signés, les 16 réponses valides sont acceptées et les 32 autres rejetées. Les huit réponses signées du serveur concordent avec OpenSSL. Débit soutenu sur carte à mesurer en Q02.

**Acceptation :** 1 024 clés utilisables et vérifiées, aucun tag incorrect accepté dans les tests, procédure de gestion des secrets validée ; limites de protection physique documentées.

## 6. Xleave — 98 % → 100 %

- [x] X01 (P0) [Matrice des 26 cas Rust](reports/xleave-20261230/x01.md) et [rejeu MII](reports/xleave-20261230/README.md). Collisions, évictions, consommation unique, reset, changement d’ère, vingt contrôles de péremption et huit rafales simultanées IPv4/IPv6 en clair et avec CMAC validés localement.
- [x] X02 (P0) [Origine du T3 historique](reports/xleave-20261230/README.md). Les 172 réponses entrelacées simulées reprennent les 64 bits du bon SFD confirmé. La [preuve de continuité](reports/xleave-20261230/tail/scope.md) exclut une coupure après succès hors reset sur les longueurs admises, avec horloge TX active. Les 24 essais de reset commun écartent les 48 anciennes paires, y compris après troncature du FCS.
- [ ] X03 (P1) Qualifier client et serveur avec chrony réel, cache saturé et fallback classique.

**Acceptation :** aucun cookie attribué au mauvais échange ; fallback conforme ; objectif proposé ≤ 20 ns d'erreur interne T3 entrelacé sur scénarios admis, hors PHY ; résultats physiques publiés.

## 7. Filtrage et sélection — 98 % → 100 %

- [ ] F01 (P0) Rejouer le défaut de reset chaud sur le dernier bitstream ; vérifier invalidation des quatre historiques, même sans réponse au premier poll.
- [x] F02 (P0) [Sélection et reprise sur mesures fraîches](reports/refid-20261230/README.md). Falsetickers, corrélation, boucles RefID, perte de majorité, changement de pair et égalités couverts. Les 60 cas de boucle sont exclus et les 432 autres scénarios conservent leurs résultats. Une majorité extérieure corrélée demeure un risque de déploiement.
- [ ] F03 (P1) Compléter les preuves de sélection, de fraîcheur et de non-famine ; comparer les calculs à un oracle indépendant.

**Acceptation :** aucune sélection issue d'un historique invalidé ; aucune source hors politique de sélection ; résultats arithmétiques conformes aux tolérances déclarées.

## 8. Discipline d'horloge — 97 % → 100 %

- [ ] D01 (P0) Qualifier acquisition, step/slew, dérive, bruit, asymétrie, changements de température et perte d'amonts.
- [x] D02/F02 (P0, simulation) [Générations amont et gigue du filtre](reports/upstream-step-20261230/README.md). Rejeter une majorité ancienne dès sa première arrivée, invalider les pairs silencieux, reprendre après des sauts rapprochés et publier ensemble gigue et dispersion sans avancer T4.
- [x] D02/T02 (P0, simulation) [Arrêt des horloges MII pendant le reset](reports/cdc-20261230/README.md). 56 échecs sur 64 par format avant correction, aucun après. La libération du cœur exige deux acquittements locaux. La gestion PHY reste indépendante.
- [x] D02 (P0, simulation) [Pertes et servo pendant un saut](reports/discipline-20261230/README.md). Vérifier la génération des pertes en attente, l’interruption du calcul jusqu’à FIN2, le préavis LI, l’attente de la première correction après acquisition et l’absence d’intégration entre générations.
- [x] D02 (P0, simulation) [Calendrier de février 2136](reports/tx-latency-20261230/calendar/README.md). Corriger les 86 400 derniers calculs de minuit de l’intervalle de dépliage et rejouer les 1 633 mois complets.
- [x] D02 (P0, simulation) [Lot 22](reports/qualification-20261231/README.md). Vérifier 96 sauts autour du SFD, quatre phases et deux amplitudes dans les deux sens.
- [ ] D02 (P0) Qualifier le statut après une annonce LI manquée, T1, les changements de pair et les sauts rapprochés. Compléter les [essais de confirmation](reports/tx-accuracy-20261230/jump/README.md) par un balayage de phase, puis vérifier le retour du filtre à la synchronisation. Compléter les essais d’ère, de reset chaud et de non-répétition. Vérifier la précision sur carte, la reprise après arrêt des horloges MII et la resynchronisation des quatre amonts après 32 768 sauts et reset commun.
- [ ] D03 (P1) Définir le budget de holdover, les seuils de désynchronisation et la politique de retour en stratum 16.

**Acceptation :** pas de synchronisation annoncée hors budget ; comportement temporel et délai de récupération mesurés ; limites de fréquence et de slew respectées.

## 9. Optimisation FPGA — 93 % → 100 %

- [x] O01 (P1) [Comparer les optimisations de placement et de surface](reports/slices-20261231/README.md) sur la même synthèse SFD, avec les mêmes clés de banc, la même instrumentation, les mêmes contraintes et Vivado 2026.1.
- [ ] O02 (P1) Réduire les canaux et registres inutiles sans modifier leur contrat. Le [compactage des ports](reports/slices-20261231/ports17/README.md) économise 150 FF dans cinq files, mais coûte 88 slices sur area et 178 sur seq. Variante supprimée, ports complets conservés. [Conserver deux cases sur les quatre files IPv6](reports/slices-20261231/open6m/README.md). La réduction de `open6m` change les cycles d’admission.
- [ ] O03 (P1) Établir un budget pour les fonctions d'administration restantes ; objectif indicatif ≤ 85 % de slices, ou démontrer une marge suffisante sur plusieurs placements.

**Acceptation de l’optimisation.** Respecter le budget et démontrer l’équivalence et la non-régression. Aucune optimisation supplémentaire n’est obligatoire si le budget final est tenu. Le [lot 26](reports/store-20261231/README.md) occupe 13 824 slices. Le [comparatif O01](reports/slices-20261231/comparison.csv) donne 13 316 slices pour area, avec une alerte de placement supplémentaire. Le [partage de l’accumulateur de sélection](reports/slices-20261231/selection/README.md) ramène ce placement à 13 012 slices et laisse 460 slices avant 85 %. Sur cette même synthèse, le [profil local `region`](reports/slices-20261231/density/README.md) atteint 12 997 slices et porte cette marge à 475 slices. Le [réglage local `net_auto`](reports/slices-20261231/packing/README.md) atteint 12 884 slices et porte la marge à 588 slices sans alerte ULMTCS-1. Le [placement local `floor39`](reports/slices-20261231/tx-depth/density/README.md) atteint 11 618 slices, soit 1 062 sous 80 %. Il reste 1 034 sites accessibles avec la réservation active. Les futures fonctions d’administration restent à intégrer et à mesurer.

## 10. Timing et CDC — 97 % → 100 %

- [x] T01/T02 (P0, candidat local) [Router le profil SFD et examiner les traversées du lot 20](reports/vivado-20261230/README.md). 67 094 connexions routées, WNS +107 ps, WHS +4 ps, 88,34 % des slices. Le diagnostic après routage couvre le commit et les phases TX sur onze groupes de signaux.
- [x] T01/T02 (P0, lot 21) [Raccourcir la conversion de l’attente vers T3](reports/t3-path-20261231/README.md). Les 1 572 832 classes de calcul concordent. Les trois routages passent sur deux placements distincts. La marge de hold de `rm_chan` atteint +67 ps sur le bitstream de test. Les trois liaisons de reset signalées ont été mesurées.
- [x] T01 et T02 (P0, rapports) [Lot 22](reports/qualification-20261231/README.md). Contrôler automatiquement les trois routages du lot 21 et rejouer les contrats locaux de transfert TX.
- [x] T01 (P0) [Clôture sur le bitstream SFD du lot 23](reports/local-20261231/README.md). Placement-routage à 100/50/25 MHz avec 50 ps d’incertitude de hold, T3, expiration, canaux réseau, contraintes I/O, horloges, exceptions, avertissements et coins lent et rapide vérifiés. Refaire le contrôle sur toute image différente avant livraison.
- [x] T02 (P0, candidat local) [Lot 23](reports/local-20261231/README.md). Vérifier les deux petites FIFO RX et le comptage des fronts TX avec libération dissociée des resets.
- [x] T01/T02 (P0, routage) [Lot 25](reports/retry-20261231/README.md). Revoir les quatre nouveaux PDRC-190 sur le DCP, WNS +1,154 ns et WHS +16 ps sur le circuit complet.
- [x] T02 (P0) [Clôture numérique sur la référence SFD](reports/offline-20261231/README.md). Les [justifications physiques du lot 23](reports/local-20261231/README.md) sont complétées par la composition des horloges, du reset et du pointeur de commit. La cadence, la quarantaine et la lecture de la tête sont vérifiées par induction. Le contrat de comptage exige au plus un front TX par période NET. La précision physique au SFD reste en S02.
- [ ] T03 (P1) Traiter ou justifier les neuf DRC ; répéter les placements avec plusieurs jeux de clés et stratégies.

**Acceptation :** WNS/WHS ≥ 0, TNS/THS = 0, aucun chemin interne non contraint ni CDC dangereux non justifié ; marge d'ingénierie validée. Le [diagnostic SFD du sixième lot](reports/cdc-20261230/README.md#traversées-physiques) conserve une marge de hold de +19 ps avec 50 ps d’incertitude additionnelle et des clés synthétiques. La marge du candidat final reste à valider.

## 11. Tests automatisés — 98 % → 100 %

- [x] U01 (P0, reprise locale) [Lot 22](reports/qualification-20261231/README.md). Vérifier les empreintes des entrées et les états de validité inconnus. Rejouer 32 scénarios ciblés.
- [x] U01 (P0, simulation) [Lot 23](reports/local-20261231/README.md). Aligner les signaux directs du calendrier TX et vérifier les trois cas divergents sans tolérance sur les octets ni sur la disponibilité.
- [x] U01 (P0, nouvelle référence) [Lot 25](reports/retry-20261231/README.md). Intégrer le retrait client, l’arbitrage, le transport UDP, les alarmes et la revue des synchroniseurs au pilote local. [1 088 cas rapprochés](reports/retry-20261231/suites.csv) sans nouvelle exception.
- [x] U01 (P0) [Qualification locale du lot 24](reports/offline-20261231/README.md). Le [pilote](../tools/qualify-local.sh) regroupe Rust, Python, test long, génération, preuves, MII, Vivado et rapprochement des 1 086 cas de rejeu. Toute nouvelle exception exige une revue. Rejouer sur le SHA de livraison.
- [x] U02 (P0) [Inventaires réconciliés](reports/inventory-20261230/README.md). Le total de 1 315 se reconstitue avec 960 tests Glaucide et 355 tests TxHDL. Les 1 120 tests suivants portent sur Glaucide seul. Neuf ajouts nets et 133 exécutions retirées sur onze bancs expliquent le retour à 996. Les quatre premiers lots locaux ajoutent 27 cas et les douze suivants 43, soit 1 066 réussites dont le test long. Le dix-neuvième lot ajoute dix cas et porte le total à 1 076. Les dix cas du vingtième lot portent ce total à 1 086. Les journaux disponibles ont été vérifiés par nom. La commande du 16 décembre reste inconnue.
- [ ] U03 (P1) Première [campagne de mutation](feature-roadmap.md#tests-par-mutation) réalisée sur 67 variantes. Les 400 dates et 12 transitions du calendrier sont intégrées en Rust et rejouées sur le Verilog. Étendre les mutations, ajouter le fuzzing des paquets, l’injection de fautes et les tests matériels automatisés. Résoudre ou documenter les deux doctests TxHDL ignorés.

**Acceptation :** tous les tests obligatoires passent sur le SHA de release ; aucune exclusion inexpliquée ; artefacts et journaux archivés ; couverture des exigences et scénarios critiques complète.

## 12. Preuves formelles — 88 % → 100 %

- [x] P01 (P0) [Inventaire et comparaison des modules](reports/proof-inventory-20261230/README.md). Le catalogue relie 635 assertions, 48 hypothèses et 171 témoins Rust aux unités et aux bancs concernés. 29 des 102 modules générés ont changé depuis le lot quatre sauts, dont `arty_top` pour le reset du PHY. Les garanties retenues sont vérifiées dans P02.
- [x] P02 (P0, CRC par mot) [Vérifier les quatre masques valides](reports/crc-word32-20261230/README.md) du CRC Ethernet par rapport à la récurrence bit à bit. Le contrôle négatif détecte le bit altéré.
- [x] P02/T02 (P0, FIFO RX) [Prouver les 23 assertions de contrôle et les cinq assertions de données](reports/cdc-20261230/rx/README.md) de la file RX à deux horloges. Les quatre témoins et les trois mutations sont vérifiés en période de service sans reset.
- [x] P02 (P0, limiteur) [Lot 22](reports/qualification-20261231/README.md). Vérifier la décision combinatoire et la lecture et mise à jour d’une case arbitraire du compteur.
- [x] P02 (P0, périmètre local) [Lot 24](reports/offline-20261231/README.md). Induction pour le transport et le serveur en clair, discipline et calculs, contrôle des canaux et métadonnées. Le contrôle global de `tx_path` reste borné à 13 pas.
- [x] P02 (P0, transport) [Lot 25](reports/retry-20261231/README.md). Prouver la conservation d’un mot arbitraire dans les deux émetteurs UDP et le service résiduel, y compris lors des attentes aval.
- [x] P02 (P0, intégrité locale) [Lot 26](reports/store-20261231/README.md). Vérifier la conservation des mots en traversée NET vers SYS et dans le magasin TX, les 32 codecs et leurs producteurs sous hypothèses, puis l’équivalence du consommateur du préfixe IPv6.
- [x] P02 (P0, configuration de `floor39`) [Confronter les deux témoins unitaires au top](reports/p02-top-20261231/README.md). Le FCS ne peut terminer une trame sans crédit. Les quatre amonts distincts excluent la temporisation collective et le client annule les demandes périmées avant leur transfert à UDP.
- [x] P02 (P0, NTP vers UDP) [Contrat de longueur des sondes et réponses](reports/p02-length-20261231/README.md). Les sept paires de files conservent les mots, les ports et les longueurs jusqu’aux collecteurs UDP. Le signal d’abandon parvient au dernier mot du datagramme.
- [x] P02 (P0, UDP vers MAC) [Arbitrages, file de confirmations et rejeu MII](reports/p02-mac-20261231/README.md). Les preuves locales et 200 simulations couvrent les blocages, expirations et resets. La fin MII peut suivre la confirmation interne.
- [x] P02 (P0, retour TX) [Publication, retrait et confirmation](reports/p02-retire-20261231/README.md). Les trois inductions relient chaque retrait à la bonne tête et suivent la confirmation jusqu’aux entrées du client et du serveur, y compris après un reset commun. La confirmation peut précéder le dernier quartet.
- [x] P02 (P0, émission MII) [Du corps Ethernet au dernier quartet](reports/p02-wire-20261231/README.md). Relier le cookie et le SFD aux octets visibles, vérifier le CRC et le FCS et distinguer la fin normale de la coupure sur reset.
- [x] P02 (P0, catalogue) Figer le [catalogue critique v1](reports/p02-catalog-20261231/README.md) et contrôler ses [résultats](reports/p02-catalog-20261231/results.csv). Les 26 obligations sont démontrées dans leur périmètre. Les activations et les limites sont consignées séparément.
- [x] P02 (P0) [Clôture des preuves formelles](feature-roadmap.md#p02--preuves-formelles) sur le profil scindé de `floor39`. Les preuves [SRV05 et SRV06](reports/p02-cache-20261231/README.md) couvrent les deux voies du cache, les douze mots de réponse et les dates émises. Les 60 simulations servent de témoins. Les deux échecs unitaires à entrées libres sont exclus pour cette configuration. Aucune dérogation.
- [ ] P03 (P1) Vérifier sûreté et vivacité des CDC dans un modèle adapté, resets et backpressure ; compléter covers et tests de mutation anti-vacuité.

**Acceptation :** toutes les propriétés critiques du catalogue approuvé sont prouvées ou couvertes par une justification et une méthode alternative explicitement acceptées ; aucun FAIL/UNKNOWN non traité. Ne pas assimiler cela à une preuve du système entier.

## 13. Performances réseau — 98 % → 100 %

- [ ] Q01 (P0) Reproduire sur le dernier bitstream les 2 363 392 échanges sans perte, 16 384 clients et 99,14 Mbit/s obtenus sur `343bee0`.
- [ ] Q02 (P0) Mesurer séparément IPv4/IPv6, clair/CMAC, classique/xleave, tailles de trames, débit RX/TX, latences p50/p95/p99/max et précision sous charge.
- [ ] Q03 (P1) Tester surcharge durable, collisions du limiteur, trafic ICMP concurrent et maintien de la synchronisation amont ; distinguer pertes, rejets intentionnels et KoD.

**Suivi physique :** les tirs sur lab1 et les limites restant à
qualifier sont détaillés dans le [rapport Q01–Q03](reports/lab1-20261218/README.md#q01-et-q02--charge-mixte-et-latence).
Les [reprises sur le PC](reports/pc-20261219/README.md) confirment
2 363 392 échanges sans perte à 97,93 Mbit/s et 409 600 à
100,46 Mbit/s. La comparaison de captures isole également
des pertes avant l'entrée MII sur le chemin lab1.

La [campagne des plafonds par profil](reports/mode-max-20261219/README.md)
mesure indépendamment le débit Ethernet, les réponses horaires, les KoD,
les réponses réellement entrelacées et les effets de capacité du cache.
Le volet Q02 relatif aux distributions de latence et à la précision
sous charge reste ouvert.

Le [rejeu après correction du servo](reports/servo-spike-holdover-20261219/README.md)
termine les confirmations interrompues par la désynchronisation.
Le rejeu et les tirs mixtes totalisent 20,98 millions de requêtes,
avec la synchronisation maintenue pendant toute la campagne.

La [qualification des populations au poll de 64 s](reports/population64-20261219/README.md)
couvre jusqu'à un million de clients mixtes et un million dans chacun des
quatre profils isolés. Elle mesure les KoD, pertes et replis xleave en
trafic régulier et en rafales. Une brève transition de synchronisation
observée dans un tir interrompu reste à caractériser.

Le [suivi de la grâce de sélection](reports/selection-grace-20261219/README.md)
reproduit une désynchronisation transitoire lors d'une perte momentanée
de majorité et vérifie le correctif sur trois rejeux à 250 000 clients.
La télémétrie distingue désormais les sélections vides et les pertes de
synchronisation du servo et du serveur.

**Acceptation :** aucune perte inexpliquée au débit contractuel pour chaque profil ; surcharge maîtrisée sans blocage ; débit maximal et limites publiés. Le gigabit simulé ne constitue pas une qualification gigabit physique.

## 14. Sécurité globale — 85 % → 100 %

Le [modèle de menaces](reports/audit-20261230/glaucide-fpga-stratum2-threat-model.md) couvre neuf scénarios sur LAN et Internet. La [grille de maturité](reports/audit-20261230/maturity.md) évalue neuf axes sur pièces. Les deux revues alimentent la [campagne en cinq passes](feature-roadmap.md#campagne-daudit-en-cinq-passes). Les estimations historiques restent inchangées.

- [x] SEC01a (P0) Documenter les frontières et les risques du service mixte en distinguant LAN et exposition Internet éventuelle sur `73712ac`.
- [x] SEC01b et SEC02 (P0, revue interne) [Lot 22](reports/qualification-20261231/README.md). Réexaminer les neuf risques et quantifier les réponses horaires et RATE du banc mixte.
- [ ] SEC01b (P0) Vérifier sur le candidat les mesures retenues pour TM-001 à TM-009, notamment la réflexion, l’usurpation de source, le voisinage ARP/NDP, la confiance dans les amonts, les files et les clés. Consigner le risque résiduel et obtenir une revue indépendante. SEC01 reste ouvert jusqu’à ce verdict.
- [ ] SEC02 (P0) Vérifier le limiteur par source et global, collisions, répartition équitable, amplification en octets sur le fil et politique KoD.
- [ ] SEC03 (P1) Sécuriser administration, firmware, provisionnement et mises à jour ; inventorier dépendances, licences et vulnérabilités ; définir politique de divulgation et support.

**Acceptation :** aucun risque critique/élevé non traité ou accepté explicitement ; revue indépendante ; exposition Internet interdite tant que la qualification de sécurité n'est pas terminée.

## 15. Endurance — 60 % → 100 %

- [ ] E01 (P0) Campagnes 24 h, 7 jours puis 30 jours sur le candidat final avec trafic mixte et télémétrie continue.
- [ ] E02 (P0) Injecter coupures réseau, perte d'amonts, resets chauds/froids et coupures électriques ; tester débordement des compteurs et vieillissement des états.
- [ ] E03 (P1) Répéter sur plusieurs cartes et températures dans la plage déclarée.

**Acceptation :** 30 jours sans blocage ni reset imprévu, aucune corruption ou perte inexpliquée ; incidents injectés récupérés selon SLA proposé ; journaux et statistiques conservés.

## 16. Qualification métrologique — 45 % → 100 %

- [ ] M01 (P0) Ajouter un moyen de mesure PPS ou équivalent et une référence UTC traçable indépendante ; caractériser l'incertitude du banc.
- [ ] M02 (P0) Mesurer et calibrer les latences RX/TX du PHY, leur asymétrie et leur variation avec température, câble et charge.
- [ ] M03 (P0) Mesurer erreur UTC, jitter, dérive, stabilité (TDEV/MTIE si pertinent), acquisition et holdover ; distinguer erreur de timestamp interne et erreur UTC.
- [ ] M04 (P1) Comparer à chrony logiciel et à une référence matérielle sur le même réseau ; définir les spécifications garanties avec marges.

**Acceptation :** budget d'incertitude documenté, mesures reproductibles sur plusieurs unités et conditions ; seuils UTC approuvés avant qualification. Ne pas déduire une précision UTC de 5 ns des mesures SFD simulées.

## 17. Administration — 45 % → 100 %

- [ ] ADM01 (P1) Configuration persistante sans recompilation : IP, masque, passerelle, amonts, poll, clés, limiteur ; validation et rollback atomique.
- [ ] ADM02 (P1) Démarrage autonome depuis flash, configuration usine, récupération et mise à jour firmware avec contrôle d'intégrité et retour arrière.
- [ ] ADM03 (P1) Interface locale ou réseau sécurisée ; télémétrie exploitable (état, stratum, reach, offset, dispersion, jitter, température, erreurs et compteurs).
- [ ] ADM04 (P1) Export supervision (par exemple Prometheus via contrôleur externe), alertes, sauvegarde/restauration et documentation opérateur.

**Acceptation :** un opérateur configure, redémarre, supervise, met à jour et récupère l'appliance sans Vivado ni JTAG ; les fonctions d'administration ne perturbent pas le plan NTP. Un microcontrôleur externe est une option, pas une obligation.

## 18. Industrialisation — 15 % → 100 %

- [ ] I01 (P2) Spécifications produit, choix FPGA/oscillateur/PHY, alimentation, protections ESD, PCB, boîtier et thermique ; revue DFM/DFT.
- [ ] I02 (P2) Prototypes EVT/DVT/PVT, banc de test de fabrication, programmation, calibration et traçabilité par numéro de série.
- [ ] I03 (P2) Nomenclature, fournisseurs, disponibilité, coûts, rendement, procédures qualité, emballage, SAV et garantie.
- [ ] I04 (P2) Identifier et satisfaire les obligations UE applicables (CEM, RoHS, DEEE, sécurité électrique selon alimentation, cybersécurité/CRA selon calendrier et classification) ; dossier technique, essais, déclaration UE et marquage CE lorsque requis.

**Acceptation :** lot pilote reproductible et accepté, conformité applicable démontrée, coûts et support validés, documentation et traçabilité disponibles. Les obligations exactes nécessitent une analyse réglementaire du produit final.

## 19. Les quatre niveaux globaux

| Niveau | Estimation | Conditions pour 100 % |
|---|---:|---|
| Cœur FPGA | 98 % | Clôturer S, C, N, R, A, X, F, D, O, T, U, P pour le périmètre RTL ; corriger ou borner T3 classique ; figer un SHA reproductible. |
| Prototype stratum 2 | 97 % | Cœur qualifié, dernier bitstream chargé, tests physiques Q, acquisition et resets validés, métrologie M documentée pour le banc. |
| Appliance production | 83 % | Prototype qualifié, SEC, E, M et ADM terminés ; SLA, procédures de déploiement, supervision, mises à jour et récupération validés. |
| Produit commercialisable | 55 % | Appliance qualifiée, I terminé, conformité réglementaire applicable, fabrication, support, documentation et conditions de vente prêts. |

Ces niveaux sont des jalons imbriqués et non une moyenne arithmétique des 18 domaines.

## 20. Jalons historiques

1. Figer le candidat RTL après correction de T3 et de la cohérence temporelle. Appliquer les critères du [plan actif](feature-roadmap.md) avant tout essai physique autorisé.
2. Clôturer les régressions RFC, le signoff timing/CDC, les preuves critiques et l'audit de sécurité.
3. Construire le banc métrologique et lancer l'endurance ; qualifier charge et holdover.
4. Concevoir le plan d'administration et le démarrage autonome ; réexécuter la qualification sur l'image intégrée.
5. Développer le PCB et lancer EVT/DVT/PVT, conformité et préparation commerciale.

Pour chaque tâche : conserver SHA, configuration, version des outils, commande, résultats attendus/obtenus, artefacts, date et responsable. Une tâche ne passe à DONE qu'après vérification de son critère d'acceptation. Les tâches peuvent être parallélisées mais les résultats doivent être réconciliés sur le candidat final.

## Sources de référence

- [Commit analysé](https://github.com/happyvm/glaucide-fpga-stratum2/commit/b0fab50519b2c07aa0a27de0b54464ccc570c06d)
- [État](https://github.com/happyvm/glaucide-fpga-stratum2/blob/b0fab50519b2c07aa0a27de0b54464ccc570c06d/docs/status.md)
- [Timing](https://github.com/happyvm/glaucide-fpga-stratum2/blob/b0fab50519b2c07aa0a27de0b54464ccc570c06d/docs/timing.md)
- [Preuves formelles](https://github.com/happyvm/glaucide-fpga-stratum2/blob/b0fab50519b2c07aa0a27de0b54464ccc570c06d/docs/formal-report.md)
- [Matrice RFC](https://github.com/happyvm/glaucide-fpga-stratum2/blob/b0fab50519b2c07aa0a27de0b54464ccc570c06d/docs/ntp-rfc-tests.md)

Ce plan est une revue de maturité et une proposition de critères, pas un audit exhaustif du code ni une exécution indépendante des tests. Les cases ouvertes représentent les preuves ou travaux à obtenir ; certaines fonctions peuvent déjà exister sans que leur qualification soit établie.
