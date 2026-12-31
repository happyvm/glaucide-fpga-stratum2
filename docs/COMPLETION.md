# Glaucide — Plan de complétude à 100 %

**Suivi au 31 décembre 2026.** La [feuille de route active](feature-roadmap.md) part de `73712ac` sur `opt/limiter-timing`. Voir les [dernières images routées](status.md), [l’audit reproductible](reports/audit-20261230/README.md) et le [premier lot de corrections locales](reports/roadmap-20261230/README.md). Les estimations historiques ci-dessous datent de `b0fab50` et restent sans valeur de certification.

**17 P0 ouverts au lot 26.** Le [lot 26](reports/store-20261231/README.md) vérifie les mémoires TX, les 33 canaux de métadonnées et le découpage des extensions. Le second routage reproduit les octets de configuration du lot 25. Le [lot 25](reports/retry-20261231/README.md) corrige le doublon à la reprise TX et reconduit la qualification locale du profil SFD à 87,22 % des slices. La [qualification hors carte](reports/offline-20261231/README.md) clôt U01 et T02 sur la référence SFD. S01, R02 et P02 restent ouverts. Le [bilan local](reports/local-20261231/README.md) clôt T01 sur le bitstream SFD identifié, étend les preuves T02 et P02 et résout trois écarts de simulation U01. Les [dix critères étudiés](reports/qualification-20261231/README.md) comportent encore des travaux de qualification. Le décompte porte sur les lignes non cochées marquées `(P0)`. La [matrice des 278 scénarios RFC](reports/rfc-20261230/README.md) clôt R01. Les [corrections des KoD](reports/kod-policy-20261230/README.md) traitent une partie de R02 en simulation. La [qualification simulée de la pile réseau](reports/network-20261230/README.md) clôt N01 sur le profil scindé v9. La [progression sous concurrence](reports/tx-admission-20261230/README.md) et la [précision au départ](reports/tx-accuracy-20261230/README.md) restent à qualifier.

## Périmètre et méthode

Cible : appliance NTP stratum 2 sur Artix-7, Ethernet 100 Mbit/s, IPv4/IPv6, quatre amonts, AES-CMAC et mode entrelacé. NTS, Gigabit, modes symétrique et broadcast ne sont pas des prérequis v1. Les pourcentages sont les estimations de maturité précédemment données, pas des taux de couverture mesurés. Un domaine atteint 100 % lorsque ses critères d'acceptation sont satisfaits et documentés pour le même candidat de release. Les seuils proposés ci-dessous sont des objectifs à ratifier, pas des performances acquises. P0 = bloquant pour la qualification ; P1 = bloquant pour la production ; P2 = industrialisation.

**Historique des essais physiques.** Le candidat `b0fab50` a été chargé sur l'Arty et testé sur le banc physique. La [qualification des 18 et 19 décembre](reports/lab1-20261218/README.md) documente 2 363 392 échanges sans perte à 99,122 Mbit/s, les tirs natifs ntpperf, le corpus réseau et un incident LAN avec récupération de synchronisation. Les résultats de simulation, de preuve et de routage complètent la validation physique. Les tests RFC ne constituent pas une certification exhaustive.

## 1. Serveur NTP — 99 % → 100 %

La [décomposition TX](reports/tx-wait-20261222/README.md) localise les attentes. S01 reste ouvert jusqu’à la qualification d’une correction. Le [lot T2/T3](reports/clock-step-20261230/README.md) corrige en simulation le [mélange des époques](reports/rust-review-20261222/second-pass.md).

- [x] S01/S02 (P0, simulation) [Réduire l’écart de T3 en contention](reports/tx-latency-20261230/README.md). Sur 62 scénarios, les 23 réponses de plus de 200 µs disparaissent. Les 72 réponses des sept rafales mixtes et les 32 réponses en concurrence avec une sonde respectent la cible de 100 ns au SFD confirmé.
- [x] S01 (P0, simulation) [Admission après saturation](reports/tx-admission-20261230/README.md) sur Arty scindé. Le suivi des trames jusqu’au FCS, abandons compris, ramène l’écart à 21,653 ns au plus sur les 20 réponses de reprise avec trois échos. Les 14 dépassements par ARP disparaissent. Les [contrats locaux](reports/tx-admission-20261230/balance/README.md) donnent un maximum de 27 engagements.
- [x] S01 et S02 (P0, routeur) [Lot 22](reports/qualification-20261231/README.md). Borne de prise conditionnelle, témoins de délai et vérification des octets et des délais MII sur 160 échanges NTP.
- [x] S01 (P0, périmètre local) [Lot 24](reports/offline-20261231/README.md). Rotation et service au MAC prouvés sous hypothèses. Deux sondes à 18,24 µs à la reprise TX en simulation.
- [x] S01 (P0, progression locale) [Lot 25](reports/retry-20261231/README.md). Arbitrage UDP et IP au plus tard à la deuxième occasion éligible. De la prise du mot 40 à la demande IP, au plus 7 cycles NET en clair et 132 en signé sous les hypothèses du banc. Au plus trois autres prises IP après publication.
- [x] S01 (P0, progression TX) [Lot 26](reports/store-20261231/README.md). Borner la publication d’un commit à six fronts TX et trois SYS. Borner le vidage interne à 493,550 µs sous horloges continues et confirmations disponibles. Vérifier la reprise à mémoire pleine et les 91 FCS par simulation sur 40 phases et deux profils.
- [ ] S01 (P0) Établir la [progression sous concurrence durable](reports/tx-admission-20261230/proof/README.md) des réponses, des sondes et des contrôles. Borner le service minimal, les blocages avant engagement Ethernet et les délais jusqu’au FCS pour les trafics admis, y compris les files pleines. Étendre les [40 suites de deux réponses](reports/tx-latency-20261230/authfollow/README.md) et vérifier le [budget de vidage](reports/tx-guard-20261230/bound/README.md) avec les deux fenêtres, les suspensions MII et les sauts imprévus.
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

- [x] R01 (P0) [Relier les 278 scénarios sur 33 RFC aux paragraphes, au code et aux résultats](reports/rfc-20261230/matrix.md). Les [290 correspondances](reports/rfc-20261230/README.md) distinguent force normative, rôle, observation et limite. Deux passages donnent les mêmes 303 succès nommés sur 12 bancs.
- [x] R02 (P0, KoD en simulation) [Vérifier la même sonde après un code X, le retrait groupé sur DENY et RSTR et les dates de RATE en mode entrelacé](reports/kod-20261230/README.md). Le filtre invalide la fenêtre de chaque association retirée. Les 368 demandes du banc MII mixte conservent leurs délais.
- [x] R02 (P0, client en simulation) [Écarter les KoD sans action et ralentir les sondes du même serveur après RATE](reports/kod-policy-20261230/README.md). Sur 36 observations, les 12 réponses horaires précédées de INIT, STEP ou ZZZZ sont acceptées et les huit départs prématurés d’une seconde association disparaissent.
- [x] R02 (P0, serveur) [Lot 22](reports/qualification-20261231/README.md). Caractériser le repli classique en cas de T2 répété sur les deux familles et les deux voies du cache. Reproduire T2 sur quatre phases MII et exclure le recul injecté à la sortie du servo.
- [x] R02 (P0, périmètre local) [Lot 24](reports/offline-20261231/README.md). Vingt essais de cadence dont deux avec perte de confirmation. Choix de T3 et alarmes du servo vérifiés par SAT.
- [x] R02 (P0, client et servo) [Lot 25](reports/retry-20261231/README.md). Corriger la double sonde en reprise TX, contrôler le retrait après perte et la propagation de PANIC au statut interne.
- [x] R02 (P0, extensions) [Lot 26](reports/store-20261231/README.md). Documenter les politiques de réception et vérifier par SAT les longueurs de champs, la fin de la zone couverte et la distinction entre profils clair et mixte.
- [ ] R02 (P0) Recenser les obligations absentes des bancs, justifier chaque SHOULD non suivi et corriger tout MUST applicable non satisfait. Poursuivre les [priorités de la revue](reports/rfc-20261230/README.md#priorités-de-r02) sur la cadence au SFD pendant les blocages aval, les dates répétées, les sauts et alarmes du servo, puis les exigences réseau et les extensions.
- [ ] R03 (P1) Vérifier RFC 5905, 8573, 9769 et exigences réseau applicables ; couvrir secondes intercalaires, 2036, KoD, extensions et cas négatifs.

**Acceptation :** 100 % des exigences applicables tracées ; aucun MUST applicable ouvert ; revue indépendante. Ne pas annoncer une conformité universelle aux RFC hors périmètre.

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

- [ ] O01 (P1) Comparer les optimisations sur profil identique : clés, instrumentation, contraintes et version Vivado.
- [ ] O02 (P1) Réduire les canaux et registres inutiles sans modifier leur contrat ; privilégier les gains de slices réellement mesurés.
- [ ] O03 (P1) Établir un budget pour les fonctions d'administration restantes ; objectif indicatif ≤ 85 % de slices, ou démontrer une marge suffisante sur plusieurs placements.

**Acceptation :** budget de ressources respecté, équivalence et non-régression démontrées ; aucune optimisation supplémentaire obligatoire si le budget final est tenu. Référence actuelle : 32 651 LUT, 42 397 FF, 54 BRAM36, 4 DSP, 87,94 % des slices.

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

- [x] P01 (P0) [Inventaire et comparaison des modules](reports/proof-inventory-20261230/README.md). Le catalogue relie 635 assertions, 48 hypothèses et 171 témoins Rust aux unités et aux bancs concernés. 29 des 102 modules générés ont changé depuis le lot quatre sauts, dont `arty_top` pour le reset du PHY. La vérification des garanties reste en P02.
- [x] P02 (P0, CRC par mot) [Vérifier les quatre masques valides](reports/crc-word32-20261230/README.md) du CRC Ethernet par rapport à la récurrence bit à bit. Le contrôle négatif détecte le bit altéré.
- [x] P02/T02 (P0, FIFO RX) [Prouver les 23 assertions de contrôle et les cinq assertions de données](reports/cdc-20261230/rx/README.md) de la file RX à deux horloges. Les quatre témoins et les trois mutations sont vérifiés en période de service sans reset.
- [x] P02 (P0, limiteur) [Lot 22](reports/qualification-20261231/README.md). Vérifier la décision combinatoire et la lecture et mise à jour d’une case arbitraire du compteur.
- [x] P02 (P0, périmètre local) [Lot 24](reports/offline-20261231/README.md). Induction pour le transport et le serveur en clair, discipline et calculs, contrôle des canaux et métadonnées. Le contrôle global de `tx_path` reste borné à 13 pas.
- [x] P02 (P0, transport) [Lot 25](reports/retry-20261231/README.md). Prouver la conservation d’un mot arbitraire dans les deux émetteurs UDP et le service résiduel, y compris lors des attentes aval.
- [x] P02 (P0, intégrité locale) [Lot 26](reports/store-20261231/README.md). Vérifier la conservation des mots en traversée NET vers SYS et dans le magasin TX, les 32 codecs et leurs producteurs sous hypothèses, puis l’équivalence du consommateur du préfixe IPv6.
- [ ] P02 (P0) Relier les preuves des producteurs, des canaux et du magasin jusqu’au MAC, y compris les longueurs NTP en cas d’interruption. Compléter le limiteur, l’arithmétique NTP, la sélection et le servo.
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
