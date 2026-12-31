# Fonctionnalités à développer et couverture RFC

## Priorités du 31 décembre 2026

Référence de travail sur `opt/limiter-timing` — réseau `a230cc8`, diagnostic SFD `73712ac`.
Les [mesures par image](status.md) et [l’audit local](reports/audit-20261230/README.md)
servent de référence. Les identifiants renvoient au [plan de qualification](COMPLETION.md).
Le [premier lot](reports/roadmap-20261230/README.md) a corrigé les erreurs de configuration et aligné le vote LI sur la sélection. Le [deuxième lot](reports/clock-step-20261230/README.md) protège les réponses lors des sauts d’horloge. Le [troisième lot](reports/double-step-20261230/README.md) couvre deux sauts avant la prise des métadonnées. Le [quatrième lot](reports/four-step-20261230/README.md) empêche la réutilisation d’une génération après quatre sauts ou davantage. Le [cinquième lot](reports/upstream-step-20261230/README.md) étend la génération aux amonts et actualise la gigue du filtre. Le [sixième lot](reports/cdc-20261230/README.md) attend les confirmations de reset des domaines RX et TX. Le [septième lot](reports/refid-20261230/README.md) empêche les cycles de références et leurs descendants de voter. Le [huitième lot](reports/neighbor-20261230/README.md) rétablit les mesures après remplacement de la passerelle. Le [neuvième lot](reports/discipline-20261230/README.md) protège le filtre et le servo pendant un changement de génération. Le [dixième lot](reports/tx-guard-20261230/README.md) ferme la sortie NTP avant les deux échéances LI possibles de chaque fin de mois. Ces corrections sont locales. La dernière image documentée sur carte reste `73712ac`.

### Lot 26 · Attente TX et conservation des données

Le [rapport du lot 26](reports/store-20261231/README.md) porte sur le même RTL. **U01 et T02 restent clos sur le profil numérique SFD. S01, P02 et R02 restent ouverts.** Le décompte global reste à 17 P0. Aucun changement de comportement ni de ressources FPGA.

| Critère | Résultat hors carte | Suite |
|---|---|---|
| S01 | Publication du commit en 6 fronts TX et 3 SYS au plus. La [borne conditionnelle](reports/store-20261231/README.md#s01--borne-conditionnelle-après-commit) jusqu’à la fin du service interne est de 493,550 µs. Dans le [banc saturé](reports/store-20261231/wire.csv), 24 fronts TX entre trames et jusqu’à 424,920 µs du commit au SFD, 430,040 µs du commit au FCS, arrêt forcé déduit. | Relier la rotation aux réservations, à la disponibilité des sources et au retour des confirmations. Borner le service jusqu’au FCS avec les deux fenêtres et les sauts imprévus. |
| P02 | Deux mémoires TX vérifiées par induction. Les 32 canaux ordinaires et leurs producteurs passent les contrôles locaux. La réduction du préfixe IPv6 conserve l’état et les sorties valides du récepteur. | Prouver la longueur des charges NTP en cas d’interruption et composer les contrôles jusqu’au MAC. Poursuivre les preuves du limiteur, de l’arithmétique, de la sélection et du servo. |
| R02 | [Découpage des extensions](reports/store-20261231/README.md#r02--extensions-ntp) vérifié côté client et serveur. Le profil mixte impose une signature au-delà de 48 octets. | Terminer l’inventaire par obligation, les écarts du servo, les dates répétées, le réassemblage et le voisinage. |
| U01, T02 | Le [pilote local](../tools/qualify-local.sh) rejoue les contrôles ajoutés. Les deux routages ont la même charge de configuration, 87,22 % des slices, WNS +1,154 ns et WHS +16 ps. | Requalifier tout nouveau RTL avec ses propres empreintes. |

### Lot 25 · Reprise des sondes, émission UDP et alarme du servo

Le [rapport du lot 25](reports/retry-20261231/README.md) couvre les cinq P0 hors carte retenus. **U01 et T02 restent clos sur le profil numérique SFD. S01, P02 et R02 restent ouverts.** Le routage occupe 13 824 slices (87,22 %), soit 186 de moins que le lot 24, avec +1,154 ns en setup et +16 ps en hold. La carte reste sur `73712ac`.

| Critère | Avancement | Prochain contrôle |
|---|---|---|
| U01 | Le [pilote local](../tools/qualify-local.sh) intègre les nouvelles preuves, le contrôle du placement et le rejeu de la pause. La matrice RFC exige toujours un verdict après les avis de durée de Cargo. | Conserver les journaux bruts et les empreintes pour le candidat de livraison. |
| T02 | [Quatre paires de synchroniseurs](reports/retry-20261231/gray.tsv) en slices adjacentes, avec +159 ps de marge de hold au minimum sur ces liaisons. | Examiner de nouveau tout changement de site ou de contraintes. |
| S01 | Les [six pauses ordinaires](reports/retry-20261231/pause.csv) ne produisent plus de doublon à la reprise. La collecte UDP demande au plus 7 cycles NET en clair et 132 en signé depuis le mot 40 sous les hypothèses du banc. | Au plus trois prises IP concurrentes après publication. Borner l’attente entre deux prises, le service du magasin plein, le FCS et le retour de confirmation. |
| P02 | Induction du retrait client et de la mémoire UDP, arbitrage des deux familles et conservation des mots en collecte. | Démontrer la correspondance des pointeurs et des données jusqu’au MAC. |
| R02 | Réarmement différé après perte et saut, reprise des intervalles RATE. Quatre cycles pour retirer la synchronisation interne après une mesure de panique acceptée hors initialisation. | Vérifier les dates répétées, la conservation de l’alarme, la reprise et la conformité des options et extensions. |

### Lot 24 · Qualification hors carte

Le [rapport du lot 24](reports/offline-20261231/README.md) clôt U01 et T02 sur la référence numérique SFD. **Trois des cinq P0 étudiés restent ouverts.** Le routage inchangé occupe 88,39 % des slices avec +951 ps en setup et +12 ps en hold. Aucun changement de la carte.

| Critère | Résultat et décision |
|---|---|
| U01 | [Pilote local](../tools/qualify-local.sh) et [bilan par suite](reports/offline-20261231/suites.csv). Le rapprochement des journaux, des empreintes, de Cargo et des exceptions est obligatoire. Rejouer le pilote sur toute nouvelle image de référence. |
| T02 | Reset, commit et suivi des fronts composés. Le compteur de cadence, la lecture d’une case arbitraire et les deux seuils de comparaison sont vérifiés sur les valeurs échantillonnées. Le comptage intégral suppose au plus un front TX par période NET. L’erreur au SFD physique relève de S02. |
| S01 | Au plus deux en-têtes concurrents sous éligibilité continue et 41 fronts TX supplémentaires au plus pour la prise d’un octet au MAC. Relier les réservations, le magasin plein et le service jusqu’au FCS. |
| R02 | [Deux sondes espacées de 18,24 µs à la reprise](reports/offline-20261231/pause.csv). La variante 2 réarme les dates individuelle et collective après perte. Valider les confirmations tardives, les changements d’époque, RATE et les sondes signées avant intégration. Les écarts de politique du servo restent à instruire. |
| P02 | Induction pour cinq unités de transport et le serveur en clair. Le chemin TX complet reste borné à 13 pas. Poursuivre la preuve des pointeurs et de la correspondance des données, puis la composition du limiteur et du serveur mixte. |

### Lot 23 · Timing et cohérence Rust/Verilog

Le [rapport du 31 décembre](reports/local-20261231/README.md) clôt T01 pour le bitstream SFD local. Le bilan de ce lot comptait 19 P0 ouverts. La carte conserve le diagnostic `73712ac`. Les 1 086 tests Rust, dont le test long, les 233 tests Python et les quatre contrôles de la matrice RFC passent.

| Critère | Résultat local | Suite |
|---|---|---|
| T01 | 14 010 slices (88,39 %), setup +0,951 ns, hold +12 ps avec 50 ps d’incertitude. Les deux coins, onze ports MII et cinq DSP passent. | Refaire le contrôle pour toute nouvelle image. Mesurer le PHY et la carte au titre de M02. |
| U01 | Les 30 traces ciblées passent en comparaison stricte, dont les deux cas gigabit et la concurrence client/serveur en MII. Le crédit FCS est rendu au front exact. | Terminer le rejeu complet sur le Verilog et classer les exceptions. |
| T02, P02 | Les preuves portent sur les petites FIFO RX, le suivi TX vers NET et la reprise du pointeur de commit avec TX arrêté. La variante sans attente de l’acquittement est détectée. | Composer les preuves locales avec la barrière de reset. |
| T02, S02 | [Capture du SFD](reports/local-20261231/README.md#deux-fronts-de-capture-distincts). Un front SYS de retard provoque deux annulations supplémentaires sur 40 réponses classiques en simulation. Aucun dépassement de 100 ns transmis dans ces essais. | Sur [40 essais entrelacés](reports/local-20261231/interleave.csv), le seuil varie de 8 à 12 cycles. Étudier une référence de cadence commune. |

### Lot 22 · Qualification de dix P0

Le [rapport et les bancs du lot 22](reports/qualification-20261231/README.md) portent sur le même circuit que le lot 21. Les cinq profils régénérés sont identiques. Les 233 tests Python passent. Les dix critères avancent, les **20 P0** du plan restent ouverts. Le nombre de critères ne prédit pas la consommation de slices.

| P0 | Résultat local | Travail restant prioritaire |
|---|---|---|
| T01, T02 | Les trois routages existants passent le contrôle des horloges, du hold et des exceptions. Les preuves locales des traversées TX passent. | Justifier les alertes PDRC-190, vérifier les resets pendant le transfert, les délais du PHY et les coins de fonctionnement. |
| P02, U01 | Décision du limiteur vérifiée par SAT et compteur par induction. Reprise de co-simulation liée aux empreintes des entrées, 32 scénarios ciblés. | Relier la preuve aux producteurs réels, couvrir sélection, servo et arithmétique. Rejouer toutes les spécialisations sur le candidat final. |
| S01, S02 | Borne de prise de N × G + 1 cycles sous hypothèse de fin de trame en G cycles. Sur 160 échanges, le délai du commit au SFD atteint 113,826 µs. | Vérifier le service aval, les files pleines, les pauses et la réaction du PHY aux préfixes écourtés. |
| D02, R02 | Sur 96 sauts, 64 retraits et 32 confirmations. T2 se répète sur quatre phases MII après un recul injecté de 312,32 µs, exclu par la preuve des commandes du servo. | Tester des espacements compatibles avec les sauts réels, la garde de seconde intercalaire, les collisions avec T3, puis T1 et la reprise de synchronisation. |
| SEC01b, SEC02 | Neuf risques réexaminés. Les 160 réponses, dont 22 RATE, occupent autant d’octets sur le fil que les demandes correspondantes. | Garder le profil LAN mixte. Avant exposition Internet, définir le budget cumulé des réponses horaires et RATE, mesurer l’équité et obtenir une revue indépendante. |

### P0 T01 et T02 · Prédiction de T3 et routage du lot 21

**Terminé sur le candidat local.** Le [lot 21](reports/t3-path-20261231/README.md) anticipe la multiplication de la durée d’attente. Les 1 572 832 classes de calcul, les huit assertions du suivi MII et les rejeux des réponses sous charge passent. La marge du chemin FCS → T3 passe de +0,107 à +1,546 ns. Le bitstream SFD gagne 1,010 ns en setup, 13 ps en hold et libère 103 slices par rapport au [lot 20](reports/vivado-20261230/README.md). Les dates et les cycles des réponses simulées sont inchangés.

1. **T01, placement.** Comparer sur l’image finale le placement par défaut (+1,117 ns et +17 ps) à `AltSpreadLogic_high` (+1,241 ns et +11 ps). Surveiller le chemin vers l’expiration à 100 MHz et tous les départs vers T3 à 50 MHz, y compris `ef_chan`. Suivre aussi les chemins courts de l’UART et de `v6m_chan`. Conserver les fréquences 100/50/25 MHz et les 50 ps d’incertitude de hold.
2. **T01, qualification.** Vérifier les délais du PHY, les exceptions, les horloges générées et les coins de fonctionnement. Justifier la configuration électrique et le choix des registres des DSP avant de retenir un placement.
3. **T02, traversées.** Justifier les trois alertes PDRC-190 malgré les marges synchrones positives des liaisons de reset. Vérifier la capture du pointeur de commit avec sa requête, la phase avec le SFD et l’annulation après arrêt TX. Les [mesures de skew](reports/t3-path-20261231/README.md#sensibilité-au-placement-et-traversées) sont des diagnostics après routage.

### P0 S01 et S02 · T3 sous charge

Le [onzième lot](reports/tx-latency-20261230/README.md) tient compte des trames en file avant de signer T3 et réserve le chemin de réponse pendant une durée bornée. Sur les 62 scénarios, le maximum entre SFD passe de 255,486 à 123,046 µs. Les 72 réponses NTP et 23 échos des sept rafales sont intacts. En faisant varier la période TX de ±100 ppm, le pire écart de T3 au SFD confirmé atteint 54,017 ns. Les [32 collisions et témoins amont](reports/tx-latency-20261230/up/README.md) respectent la cible de 100 ns. Quatre départs de sondes sont retardés de 12,32 à 14,68 µs.

Sur le circuit du onzième lot, deux des [60 sondes signées](reports/tx-latency-20261230/authpoll/README.md) demandaient 197 cycles entre accord UDP et FCS. Avec une [deuxième réponse](reports/tx-latency-20261230/authfollow/README.md), il restait au moins quatre cycles de marge avant la prédiction de T3. Le [rejeu des 100 scénarios sur le quatorzième lot](reports/tx-admission-20261230/polls/README.md) ramène le maximum à 183 cycles et augmente la marge minimale à 18 cycles. Aucun des 240 départs NTP ne se déplace entre les lots treize et quatorze.

### P0 S02 et D02 · Prise du SFD et discontinuités

Le [douzième lot](reports/tx-launch-20261230/README.md) avance la prise au front TX qui lance le dernier quartet du SFD. Un arrêt juste après ce front décalait la confirmation et le T3 entrelacé suivant de 99 999,830 ns pour 100 µs d’arrêt. Les six réponses entrelacées du nouveau banc reprennent la bonne valeur. T1 reste inchangé bit pour bit sur les [40 phases TX](reports/tx-launch-20261230/t1/README.md). Les [172 utilisations de l’historique](reports/tx-launch-20261230/history.csv) restent conformes.

Le [treizième lot](reports/tx-expiry-20261230/README.md) supprime les 22 réponses périmées lors d’un arrêt de TX de 100 µs après validation et avant le SFD. Aucun des 12 retraits du [banc entrelacé](reports/tx-expiry-20261230/history/README.md) n’alimente l’historique. La garde de 4 µs après reprise écarte quatre réponses supplémentaires sur 200, dont deux encore précises. Qualifier le préfixe éventuellement transmis au PHY et les attentes avant validation qui dépassent la garde.

Le [quinzième lot](reports/tx-deadline-20261230/README.md) rattache le retard TX à chaque trame à partir du premier mot accepté. Les 20 réponses trop décalées du [banc de pauses répétées](reports/tx-deadline-20261230/repeated/README.md) sont annulées sans confirmation. Les 52 sondes de reprise et les témoins où deux trames distinctes sont retardées de 30 ns passent.

Le [seizième lot](reports/tx-accuracy-20261230/README.md) compare le T3 classique sérialisé à la marque de départ. Sur 36 scénarios, les huit réponses trop décalées qui échappaient au compteur sont retirées sans confirmation. Les cinq réponses auparavant retirées à tort sont rétablies. Les 305 réponses complètes restent à 94,995 ns au plus de l’horloge interne au SFD. Les 72 sondes de reprise passent. Le [rejeu du changement de mode](reports/tx-accuracy-20261230/mode/README.md) vérifie séparément 20 réponses entrelacées et les deux ordres de blocage en aval du FCS.

**S02 reste ouvert.** Vérifier les délais physiques du nouveau comparateur et le comportement du PHY face aux 18 quartets qui peuvent précéder la coupure. La [preuve du maintien du mode](reports/tx-accuracy-20261230/hold/README.md) suppose des réponses de 12 ou 17 mots et une fin attribuée à chaque engagement retiré. Étendre la preuve à la chaîne complète. Une [troncature interne sans erreur signalée](reports/tx-accuracy-20261230/queue/README.md) peut réutiliser 16 bits d’un ancien T3. Vérifier les abandons et resets, puis mesurer l’erreur UTC séparément.

**Sauts d’heure.** Le [premier essai](reports/tx-launch-20261230/jump/README.md) donnait huit décalages de T3 et huit confirmations erronées. Sur les [24 sauts rejoués en v9](reports/tx-accuracy-20261230/jump/README.md), les 16 réponses concernées sont coupées sans publication. Huit portaient pourtant un T3 juste au SFD. Les 24 réponses suivantes sont classiques en alarme. Étendre la vérification à T1, au changement de pair, aux sauts rapprochés et aux [six reprises après resynchronisation](reports/tx-launch-20261230/jump/README.md#après-resynchronisation).

### P0 S01 · Progression des flux

Le [quatorzième lot](reports/tx-admission-20261230/README.md) corrige les 121,417 µs d’avance de T3 après saturation. Le serveur attend la fin des trames engagées avant de prendre une réponse. Sur cinq durées d’arrêt TX avec trois échos, les 20 réponses après reprise restent à 21,653 ns du SFD au plus. Une résolution ARP locale pouvait aussi dépasser une réponse en préparation. Le [rejeu des deux phases](reports/tx-admission-20261230/arp/README.md) supprime les 14 dépassements et réduit le pire écart de 6 404,938 à 45,169 ns.

**Priorité locale.** Établir le service minimal de l’aval et la progression des sondages, contrôles et réponses en concurrence durable. La [preuve du routeur](reports/tx-admission-20261230/proof/README.md) limite le masque à 16 383 cycles de vidage puis 352 cycles de préparation. Une fin et un nouvel accord à chaque réouverture peuvent encore repousser le serveur sans limite dans le modèle isolé. Sur un chemin libéré, la [marge conditionnelle avant accord Ethernet](reports/tx-admission-20261230/balance/README.md#marge-avant-accord-ethernet) atteint au moins 14 cycles. Sur le quatorzième lot, une fermeture artificielle de la sortie FCS pendant 10 µs décalait pourtant T3 de 9,515 µs. Relier la durée réelle du blocage au calendrier et au remplissage du magasin, puis vérifier la garde de fin de mois et les sauts après T3. Qualifier la [traversée des fronts TX](reports/tx-latency-20261230/clock/README.md) et le chemin vers `t3p` sur le placement final.

### P0 D02, S01 et S02 · Sauts pendant la discipline et l’émission

**Corrigé localement.** Le [filtre](reports/discipline-20261230/loss/scope.md) écarte les pertes périmées, même lorsqu’une nouvelle mesure les dépasse dans les files. Les [7 538 interruptions du servo](reports/discipline-20261230/servo/scope.md) préservent la fréquence apprise. Les [36 sauts LI en boucle complète](reports/discipline-20261230/leap/scope.md) ne produisent plus de consigne tardive. Le saut initial de ±1 s pouvait annoncer la synchronisation dans le servo pendant un à huit cycles. Les vingt contrôles de phase confirment sa suppression.

**Décision à la frontière.** Les [47 essais de commande](reports/tx-guard-20261230/late/scope.md) confirment la même règle pour les deux signes. La sélection doit arriver deux fronts de discipline avant la cible pour armer le saut. Un retrait reçu au front précédent l’annule encore. Une commande manquée ne part plus en cours de seconde. La justesse UTC après une annonce manquée reste à qualifier.

**Garde TX validée en simulation.** Les [92 scénarios de référence](reports/discipline-20261230/txsfd/scope.md) incluaient 48 réponses de strate 2 décalées de près d’une seconde et 16 confirmations déplacées. Au [rejeu](reports/tx-guard-20261230/README.md), les 100 demandes en garde restent sans réponse. Le coût nominal est de deux fenêtres de 15,625 ms par fin de mois, même sans vote, avec 31 cycles de maintien à 25 MHz. Les essais de [reprise](reports/tx-guard-20261230/recovery/scope.md) vérifient le retour du service, y compris entrelacé. Il reste à démontrer le [délai de vidage](reports/tx-guard-20261230/bound/README.md) et à traiter les sauts imprévus. Le [débordement du 6 février 2136](reports/tx-latency-20261230/calendar/README.md) est corrigé sur les 86 400 secondes concernées.

### P0 X01 et X02 · Historique entrelacé

**X01 validé localement.** La [matrice](reports/xleave-20261230/x01.md) relie les 26 essais Rust aux collisions, aux évictions, à la consommation unique, au changement d’ère et au reset. Les vingt contrôles à la limite exacte de 2 048 s et les huit rafales réunissant les quatre profils passent sur le Verilog du candidat.

**X02 validé localement.** Les [172 restitutions de T3 sur 1 006 trames](reports/xleave-20261230/README.md) concordent bit pour bit avec le SFD attendu. La confirmation réseau précède la fin MII de 190 à 198 ns. Les [preuves locales](reports/xleave-20261230/README.md#continuité-de-la-fin-de-trame) contrôlent la continuité hors reset, la capture et le retour. Lors des 24 resets simulés, dont 16 interrompent le FCS, aucune des 48 anciennes paires n’est réutilisée. La qualification physique reste ouverte.

### P0 T02/D02/X02 · Reset avec horloges MII arrêtées

**Corrigé localement.** Une perte de verrouillage avec TX arrêté pouvait faire avancer le pointeur des confirmations sans trame correspondante. Avec RX arrêté, plusieurs anciennes captures pouvaient réapparaître. Le [banc de reprise](reports/cdc-20261230/README.md) reproduit 56 échecs sur 64 dans chacun des deux formats de métadonnées. Le gestionnaire du PHY démarre indépendamment du cœur, qui attend les deux confirmations de reset. Les 128 essais corrigés passent, ainsi que les 1 039 tests Rust et les 217 tests Python. Les [22 assertions du reset](reports/cdc-20261230/formal/README.md) et [onze du transfert TX](reports/cdc-20261230/commit/README.md) passent avec leurs hypothèses respectives. Les [28 assertions de la FIFO RX](reports/cdc-20261230/rx/README.md) couvrent les pointeurs, le remplissage et l’intégrité des mots de 38 bits. Restent la resynchronisation effective des quatre amonts, la revue du transfert physique des bus multibits et la qualification sur carte.

Le [routage du diagnostic SFD](reports/cdc-20261230/README.md#traversées-physiques) à 100/50/25 MHz avec 50 ps d’incertitude de hold donne WNS +2,311 ns et WHS +19 ps. La libération locale de `seen` a supprimé les deux alertes CDC-7. Vivado classe les 3 338 extrémités analysées comme sûres. Le skew maximal mesuré après routage sur les trois bus Gray est de 1,033 ns.

### P0 C02/D02/F02 · Mesures amont

Le [client et la discipline](reports/upstream-step-20261230/README.md) conservent les 16 bits de la génération. Une majorité périmée ne relance plus le servo. Une remise à jour des quatre associations préserve la temporisation RATE et le nombre de sondes encore dues. Le filtre actualise ensemble gigue et dispersion quand le même point reste premier. Les 1 100 événements du filtre et les 1 994 événements de sélection concordent avec les attentes sur le Verilog généré.

Les [1 038 tests Rust](reports/inventory-20261230/README.md), les 217 tests Python et les 100 traces de co-simulation du lot amont passent. Les 368 scénarios MII passent dans les deux formats de métadonnées. Le [décalage de quatre annulations](reports/upstream-step-20261230/delta/README.md) s’explique par le changement d’ordre avec ARP. T3 demeure identique.

**C02 et N02 validés localement.** Le [banc initial](reports/client-recovery-20261230/README.md) reproduisait huit sondages adressés à l’ancienne MAC sans nouvelle résolution. Le [rejeu de douze scénarios](reports/neighbor-20261230/README.md) valide la reprise sans reset en IPv4 et IPv6, même après perte des huit réponses d’un sondage. Chaque entrée expire au 128ᵉ top d’une seconde de l’horloge réseau. Une mesure valide nécessite ensuite un sondage et les réponses de la passerelle et de l’amont. La [matrice client](reports/neighbor-20261230/matrix.md) couvre les autres critères C02. La reprise sur carte reste en C01 et E02.

**F02 validé localement.** Dans la [matrice initiale](reports/selection-qualification-20261230/README.md), trois voix dépendantes suffisaient à provoquer un saut de ±1 s. Le [rejeu](reports/refid-20261230/README.md) écarte les 60 cas de boucle et conserve les résultats des 432 autres scénarios. Les 2 304 permutations et les essais de reprise confirment la purge des anciens minima et la réadmission sur mesures fraîches. Une majorité biaisée sans boucle observable peut toujours imposer un décalage. La diversité des références reste une exigence de déploiement.

### P0 D02/S02 · Quatre sauts avant la prise des métadonnées

**Corrigé en simulation.** Après quatre sauts, le compteur à deux bits retrouvait sa valeur de départ. Le serveur répondait aux 64 requêtes classiques et aux 32 requêtes entrelacées périmées, même quand les corrections s’annulaient. Le [nouveau banc MII](reports/four-step-20261230/README.md) confirme le rejet des 96 requêtes, sans consommation de cookie ni nouvelle sauvegarde pour ces échanges. Les 96 demandes suivantes reçoivent LI 3 et stratum 16. Les huit témoins sont inchangés. Les résultats concordent en IPv4 et IPv6, en clair et avec CMAC, pour les métadonnées compactes et complètes.

**Limite de disponibilité.** Les 15 bits du compteur distinguent 32 768 générations. Au 32 768ᵉ saut appliqué depuis le reset commun, le bit 15 reste à un. Le serveur continue de lire les demandes et cesse de produire de nouvelles réponses jusqu’au prochain reset commun. Cette protection ne dépend pas du temps passé en file. Les 40 essais aux limites et les 32 essais de reprise portent le total du nouveau banc à 176 scénarios par format. Les 16 resets simultanés et les 16 passages par `arty_reset.v` restaurent le service en alarme.

Les 1 023 tests Rust et les 212 tests Python passent. Les [preuves locales](reports/four-step-20261230/README.md#preuves-locales) valident 27 assertions et atteignent 23 témoins. Les sept mutations sont détectées. Les 65 traces de co-simulation Rust et Verilog concordent. Les 112 scénarios T2/T3, les 80 essais du double saut, les 62 chronologies TX et les 45 phases LI restent identiques. Le [routage local](reports/four-step-20261230/README.md#routage-local) respecte les contraintes à 100/50/25 MHz avec 50 ps d’incertitude de hold, WNS +2,735 ns et WHS +8 ps.

### P0 D02/S02 · Deux sauts avant la prise des métadonnées

**Les 64 requêtes périmées sont désormais écartées.** Avec le bit d’époque initial, les deux corrections rétablissaient la même parité et le serveur répondait dans les 64 cas. Le [compteur sur deux bits](reports/double-step-20261230/README.md) distingue les deux sauts, même si le réseau ne reçoit qu’un seul nouvel instantané ou si les corrections s’annulent. Les 64 demandes suivantes obtiennent LI 3 et stratum 16. Les quatre témoins sans saut restent inchangés.

Le [banc entrelacé](reports/double-step-20261230/README.md#échange-entrelacé-avec-une-paire-confirmée) ajoute huit doubles sauts et quatre témoins. Aucune des huit demandes périmées ne consomme l’ancienne paire confirmée. Les quatre témoins utilisent la bonne paire.

Le [banc à commandes injectées](reports/double-step-20261230/double_mii.py) couvre IPv4 et IPv6, en clair et avec CMAC, métadonnées compactes et complètes. Il teste la robustesse du chemin serveur à des sauts rapprochés. Les échantillons amont utilisaient encore un seul bit lors de cet essai. Les deux intervalles autour des SFD physiques restent à qualifier.

Sur la version à deux bits, les 1 017 tests Rust et les 212 tests Python passent. Les [preuves locales](reports/double-step-20261230/README.md#preuves-sur-le-verilog-généré) valident 22 assertions et atteignent 15 témoins. Le routage SFD respecte les contraintes à 100/50/25 MHz avec 50 ps d’incertitude de hold, WNS +2,335 ns et WHS +15 ps. Les 112 scénarios du lot précédent, les 45 phases LI et les 62 chronologies TX donnent les mêmes traces.

### P0 D02/S02 · Saut pendant une réponse en cours

**Aucune réponse mélangeant deux époques n’est sortie sur le MII simulé.** Sur 68 scénarios classiques, la référence produisait 46 écarts anormaux entre T2 et T3. Le serveur écarte 30 demandes avant transfert des métadonnées et annule 20 trames déjà en préparation. Ces 50 cas incluent quatre changements d’époque au cycle exact du premier mot de T3. Les 18 témoins conservent leur réponse. En mode entrelacé, huit des 20 scénarios déclenchent une annulation. Les 24 essais sous contention préservent les 24 échos ICMP en cours d’émission, même lors des 16 annulations NTP. La requête suivante reçoit une réponse dans les 112 scénarios, en IPv4 et IPv6, en clair et avec CMAC.

Le [rapport du lot à un bit](reports/clock-step-20261230/README.md) détaille les 112 scénarios, le contrôle du cache et le routage de cette version.

### P0 A01, A03 et P02 · Comparaisons indépendantes

La [campagne AES-CMAC](reports/cmac-validation-20261230/README.md) vérifie les 360 longueurs du parseur sur chacun des deux cœurs et les tags émis avec OpenSSL. A01 est clos pour le contrôle fonctionnel. Les [douze scénarios avec file pleine](reports/cmac-backpressure-20261230/README.md) rejettent 544 réponses inadmissibles. A03 est clos en simulation. Sur le [profil mixte](reports/cmac-backpressure-20261230/README.md#profil-complet-avec-service-mixte-et-amonts-signés), les deux moteurs AES travaillent simultanément pendant 480 cycles par scénario. Les 16 sondages amont restent signés. Les 20 réponses en clair, huit tags altérés et quatre doublons sont rejetés, les 16 mesures valides atteignent le filtre. La strate 2 est visible sur le fil au quatrième tour dans les deux ordres d’arrivée. La charge soutenue sur carte et le provisionnement des 1 024 clés restent à qualifier.

Après le dépassement de délai historique, les [quatre longueurs du CRC Ethernet](reports/crc-word32-20261230/README.md) sont vérifiées symboliquement sur un mot. Les sept preuves bornées de la migration restent à étendre.

### P0 N01 · Pile IPv4 et IPv6

**Validé sur le profil scindé v9 en simulation.** Les [95 simulations MII](reports/network-20261230/README.md) couvrent 2 309 trames, dont [182 cas de longueur et de MTU](reports/network-20261230/length/README.md), [175 trames de fragmentation et d’options IP](reports/network-20261230/ip/README.md) et [1 584 trames d’intégrité et de reprise](reports/network-20261230/integrity/README.md). Les [368 demandes de trafic mixte](reports/network-20261230/mix/README.md) obtiennent leur réponse prévue, dont 22 KoD RATE. Les 16 crédits de réception sont disponibles à la fin de chaque simulation. Le délai NTP maximal observé en charge mixte atteint 123,059 µs. L’écart maximal entre T3 et le SFD simulé atteint 46,100 ns sur les 138 réponses horaires du banc mixte.

La progression sous concurrence durable relève de S01. Les essais N03 de perte de lien et les essais Q01 et Q02 sur carte restent ouverts. Les écarts de politique réseau relèvent de R02.

### P0 R01 · Traçabilité des régressions RFC

**Terminé sur le candidat v9, actualisé au lot 25.** La [matrice des 33 RFC](reports/rfc-20261230/matrix.md) relie 278 scénarios à 81 rubriques par 290 correspondances. Sur les 12 bancs, les 25 scénarios partagés portent le total à 303 exécutions nommées par passage, toutes réussies. Les quatre tests de calendrier supplémentaires sélectionnés par le filtre Cargo sont isolés dans le [rapprochement reproductible](reports/rfc-20261230/README.md).

### P0 R02 · Conformité du profil

Le [dix-neuvième lot](reports/kod-20261230/README.md) corrige trois comportements en simulation. Après un KoD X inconnu, la même sonde accepte encore une réponse valide. DENY et RSTR validés retirent les associations de même adresse et de même famille, y compris leurs mesures. Le serveur entrelacé émet des dates distinctes dans RATE sans consommer la paire d’horodatages confirmée. Sur les 368 requêtes mixtes rejouées au MII, les délais restent identiques à ceux du profil v9.

Le [vingtième lot](reports/kod-policy-20261230/README.md) corrige les deux écarts des 36 observations. Les douze cas INIT, STEP et ZZZZ acceptent une réponse valide sur la même sonde. Les huit cas RATE avec deux associations préservent la mesure déjà en vol et retardent toute nouvelle sonde du groupe. Le plafond de la hausse reste à Poll 10.

**R02 reste ouvert.** Le [lot 25](reports/retry-20261231/README.md) corrige le réarmement prématuré observé au lot 24. Vérifier la séparation au SFD lorsque la file reste bloquée malgré une horloge TX active. Traiter les dates répétées, les sauts et alarmes du servo, le réassemblage, les options IP et le profil mixte. Pour chaque [point à qualifier](reports/rfc-20261230/README.md#priorités-de-r02), confronter l’obligation au rôle du FPGA, rechercher les exigences encore sans banc et faire relire les conclusions. En exploitation, [séparer les adresses amont de niveaux de confiance différents](security.md#refus-des-amonts-r02).

### Inventaire des tests

Le [lot 25](reports/retry-20261231/README.md) passe 1 088 tests Rust dont 149 multihorloges et le test long, 240 tests Python et cinq contrôles de la matrice RFC. Le [rejeu par suite](reports/retry-20261231/suites.csv) rapproche 43 500 bancs Rust/Verilog, dont 42 983 stricts et 517 avec l’exception de disponibilité à vide du lot 24.

Le [candidat du lot 21](reports/t3-path-20261231/README.md) passe 1 086 tests Rust dont 149 multihorloges et le test long, ainsi que 226 tests Python. Le [rapprochement U02](reports/inventory-20261230/README.md) distingue les 355 tests TxHDL des tests Glaucide et explique les 133 exécutions retirées. Chaque scénario retiré reste présent sur un banc natif. Le [lot 24](reports/offline-20261231/README.md) qualifie les comparaisons restantes.

Le [catalogue P01](reports/proof-inventory-20261230/README.md) recense 854 déclarations Rust et repère les 29 modules modifiés sur les 102 du profil scindé, dont `arty_top` pour le reset du PHY. Les preuves à compléter relèvent de P02.

### Travail restant

**17 critères P0 ouverts** dans le [plan de qualification](COMPLETION.md) après clôture de A01, A03, U02, P01, F02, C02, X01, X02, N01, R01, T01, T02 et U01 sur le candidat local. Le décompte porte sur les lignes non cochées marquées P0. Les étapes de simulation d’un même critère ne comptent pas séparément.

| Domaine | Critères ouverts | Nombre |
|---|---|---:|
| Émission et protocole | S01, S02 | 2 |
| Conformité RFC | R02 | 1 |
| Amonts et discipline | C01, F01, D01, D02 | 4 |
| Preuves formelles | P02 | 1 |
| Performances et endurance | Q01, Q02, E01, E02 | 4 |
| Sécurité | SEC01b, SEC02 | 2 |
| Métrologie | M01, M02, M03 | 3 |

### Prochaines étapes

| Priorité | Travail | Critère de sortie |
|---|---|---|
| P0 · S02 | Qualifier les captures de phase et de SFD | Mesurer l’erreur physique pour les deux signes autour de 100 ns et expliquer les variations de seuil de 8 à 12 cycles des 40 essais entrelacés. |
| P0 · S01/R02 | Borner le service de la sonde après la collecte UDP | Vérifier le [budget conditionnel](reports/retry-20261231/budget.csv) jusqu’au FCS et le retour de confirmation avant réarmement, y compris au sein d’un groupe RATE. |
| P0 · S01/S02 | Garantir la fin du vidage avant l’échéance LI | Le [rejeu des 92 scénarios](reports/tx-guard-20261230/README.md) élimine les départs décalés. Justifier les hypothèses du [budget de 12,61 ms](reports/tx-guard-20261230/bound/README.md) à 100 Mbit/s, étendre la couverture aux suspensions MII et assurer la continuité de la garde après un saut de phase imprévu. |
| P0 · D02/S02 | Garantir la provenance de T1 et des confirmations autour du SFD | [Prise au lancement](reports/tx-launch-20261230/README.md) vérifiée en simulation. Couvrir les sauts avant la capture de T1, l’ère, les resets, l’épuisement et la mesure des traversées sur carte avec quatre amonts. |
| P0 · S01/S02 | Qualifier la progression et T3 sous trafic continu | [62 cas et sept rafales](reports/tx-latency-20261230/README.md) sous 100 ns au SFD confirmé. Mesurer les cas de blocage en aval, le délai réel des sondages signés et IPv6, la concurrence ARP/NDP et les pertes éventuelles pendant une suspension MII. |
| P0 · SEC01b/SEC02 | Qualifier les associations et la limite globale de trafic | La validation des options et la vérification des quatre destinations sont intégrées. Contrôler les associations effectives par profil avec des données synthétiques. Décider et tester la borne globale en incluant KoD, réponses signées et admission probabiliste. [Sécurité](security.md) |
| P0 | Rejouer les contrôles de livraison sur un même candidat | Tests locaux, comparaison MII, preuves ciblées, routage 100/50/25 MHz, incertitude de hold de 50 ps, TNS/THS nuls et revue CDC. Consigner SHA et instrumentation. Réserver les essais physiques à une campagne explicitement autorisée. |
| P1 | Fiabiliser les diagnostics et le réseau | Distinguer une lecture MDIO invalide, un changement d’époque et un reset UART. Rejeter les rapports tronqués. Confirmer sur carte la reprise ARP/NDP après changement de passerelle et vérifier les destinations IPv6. [Bancs de diagnostic](reports/rust-review-20261222/third-pass.md) |
| P1 | Achever la qualification horaire et xleave amont | Couvrir les replis et pertes, la reprise près d’une seconde intercalaire, le recul après RATE et l’endurance. Mesurer l’offset et la gigue face à Chrony et à une référence indépendante. Prévoir une sortie PPS de diagnostic si nécessaire. |
| P2 | Industrialisation | Choisir le mode de provisionnement privé, la rotation des clés, le démarrage autonome et les procédures de mise à jour. Pour le Gigabit, sélectionner une carte et un PHY adaptés avant toute annonce de débit physique. |

## Priorités Rust

La [revue initiale](reports/audit-20261230/rust.md) porte sur `73712ac`. La colonne centrale décrit les [premières corrections](reports/roadmap-20261230/README.md) et les protections T2/T3 pour [un saut](reports/clock-step-20261230/README.md), [deux sauts](reports/double-step-20261230/README.md) et [quatre sauts](reports/four-step-20261230/README.md). Les essais physiques restent distincts.

| Priorité | Résultat local | Suite à donner |
|---|---|---|
| P0 · D02/S02 | Traité. Le serveur vérifie les 16 bits de génération de T2, rejette les générations épuisées puis mémorise tout changement observé jusqu’au transfert du mot à l’octet 40. Le cache vérifie la synchronisation à la décision et jusqu’au dernier mot. | Conserver les tests de [double saut](../rtl/tests/ntp_server_native32.rs#L1210), de [quatre sauts](../rtl/tests/ntp_server_native32.rs#L1237), de [blocage de T3](../rtl/tests/ntp_server_native32.rs#L1312), de [masquage du statut](../rtl/tests/split_clock.rs#L381) et de [reprise après épuisement](../rtl/tests/ntp_server_native32.rs#L1262). |
| P0 · SEC01 | Validation des options traitée. `top_gen` valide un profil typé avant écriture. Les 28 commandes invalides sont refusées avec ou sans répertoire existant. Les 35 profils valides conservent leurs quatre fichiers lors du changement de parseur seul. | Conserver le [test de refus](reports/roadmap-20261230/reject.py) et celui du [provisionnement](reports/audit-20261230/provision.py) dans la qualification locale. |
| P0 · U01 | Traité. Le [banc MII](../tools/mixed/check_arty_channels.py) rejette G1 et G2 avec métadonnées complètes et compactes. | Revoir la liste indépendante lors de tout changement d’amont. Maintenir une émission vers chacune des quatre destinations par mode. |
| P1 · U03 | Traité sur hôte. Quatre tests de `chrony_bridge` couvrent les troncatures, la corrélation des réponses et les indices 511 et 512. Les 1 473 trames valides comparées sont identiques. | Étendre les contrôles au temps virtuel du shim et aux sorties anticipées du processus. |
| P1 · U02 | Traité. Clippy passe sur toutes les cibles après suppression des trois boucles `never_loop`. La sonde conserve la trame et les deux tests client exécutent les 100 cycles. | Maintenir une sortie 0 de Clippy sur toutes les cibles locales. |
| P2 | 74 emplacements `duplicate_mod` concernent le partage de sources entre domaines d’horloge. | Justifier localement les inclusions nécessaires, puis traiter les avertissements des outils et des tests par lots. Préserver les types d’horloge et vérifier toute modification du RTL par comparaison MII et par les contrôles de livraison. |

## Campagne d’audit en cinq passes

Le périmètre couvre le service mixte en clair et signé sur LAN, puis une éventuelle ouverture Internet. Le [modèle de menaces](reports/audit-20261230/glaucide-fpga-stratum2-threat-model.md) classe les deux scénarios séparément. La [grille de maturité](reports/audit-20261230/maturity.md) évalue les preuves du dépôt. Sur `73712ac`, les deux revues sont complétées par une [mesure de couverture](reports/audit-20261230/coverage.md) et un [dossier sur huit fonctions TX](reports/audit-20261230/audit-context/DOSSIER.md).

| Passe et suivi | Méthodes prévues | Critères de sortie |
|---|---|---|
| 1 · P0 · P01/P02 | `kani` sur les calculs bornés de `clock_filter`, `servo`, `selection`, `ntp_client32` et les invariants de `config`. | Commencer par une fonction pure. Consigner domaines, largeur, hypothèses, bornes de déroulage et contre-exemples. Vérifier la compatibilité TxHDL. Toute extraction doit être comparée à l’original. Distinguer une borne explorée d’une preuve générale. |
| 2 · P0 · D02/U01/U03 | Premières passes `property-based-testing` et `mutation-testing` réalisées. Les deux substitutions du profil France font partie des [67 mutations analysées](#tests-par-mutation). Poursuivre les tests génératifs sur le service mixte et les options de génération. | Rejouer les [graines et cas réduits](reports/audit-20261230/property/README.md). Maintenir le contrôle des destinations et les transitions du calendrier dans la qualification locale. Documenter les survivants de chaque nouveau lot. |
| 2 · P1 · U02/U03 | `coverage-analysis` réalisé sur les 996 tests et huit générations. Poursuivre avec `rust-patterns` et `rust-testing`. | Conserver le [détail par fichier](reports/audit-20261230/coverage-counts.csv). Couvrir les bridges hors réseau et le profil Chrony avec des données synthétiques, qualifier les chemins non atteignables par configuration et conserver une passe Clippy sans erreur. |
| 3 · P0 · R02 et P1 · R03 | R01 terminé et premiers KoD vérifiés sur R02. Poursuivre la lecture des RFC 5905, 8573 et 9769 puis des règles réseau depuis les exigences. | Rapprocher le texte de la [matrice R01](reports/rfc-20261230/matrix.md), relever les obligations sans preuve, justifier les écarts et vérifier les corrections par une revue indépendante. |
| 4 · P0 · P02/P03/T02 | `bit-exact-verification`, `cdc-formal` et `sby` sur les écarts Python/Rust/Verilog, la publication du statut, les resets et les confirmations TX. | Comparer les bits et les cycles aux frontières pertinentes. Rejouer les neuf phases LI et les [62 scénarios TX](reports/audit-20261230/tx-grants.csv). Vérifier perte, duplication, ordre et progression sous hypothèses explicites, avec témoins de non-vacuité. |
| 4 · P1 · U03/T02 | `cocotb-testbench`, `reviewing-systemverilog` et `axi-stream-verification` sur les modules Glaucide et les files enregistrées. | Comparer au MII avec blocages et phases d’horloge variés. Vérifier la stabilité des données selon le contrat réel de chaque interface, sans présumer que les transactions TxHDL sont AXI-Stream. |
| 5 · P1 · T01–T03 | `vivado-timing-methodology-checks` pour la revue des contraintes, des exceptions, des chemins non contraints et des DRC. | Documenter les corrections ou justifications. La qualification finale reste P0 sur le même SHA à 100/50/25 MHz avec 50 ps de hold, TNS/THS nuls et revue CDC. Associer le verdict à l’image exacte et refuser toute livraison sur échec, y compris si [le bitstream existe déjà](../tools/vivado/build.tcl#L71). |
| 5 · P1 · SEC03/ADM02 | `audit-context-building` réalisé sur huit fonctions TX. Étendre la cartographie à la discipline et au RX. Poursuivre avec `supply-chain-risk-auditor`. | Relier la publication du statut au changement d’époque, épingler les entrées de construction, inventorier dépendances, licences et avis applicables. Vérifier la provenance du candidat, la rotation et le retour arrière avec des clés de test. |

### Tests par propriétés

**Après correction**, les 11 propriétés passent pour les deux graines. Chacune couvre 9 112 exécutions. Les dix cas du bloc Verilog passent avec les deux rythmes. Les [résultats MII](reports/roadmap-20261230/README.md) confirment la disparition des trois écarts ci-dessous.

Sur `73712ac`, les deux graines Hypothesis `20261230` et `73712` donnent les mêmes résultats. **8 propriétés passent sur 8 212 exécutions par graine et 3 échouent.** Les trois échecs concernent le décalage entre le vote LI et les autres champs du statut. Voir le [rapport et les commandes de rejeu](reports/audit-20261230/property/README.md), les [cas réduits](reports/audit-20261230/property/examples.json) et les [traces à 25 MHz](reports/audit-20261230/property/rtl.txt).

| Priorité | Constat reproduit | Critère de sortie |
|---|---|---|
| P0 · D02/S02 | Changement de pair, trois réponses incohérentes sur neuf avant correction. | Traité. Les neuf réponses combinent le vote et le RefID de la même sélection. Préserver la commande de seconde intercalaire indépendante du retard de publication. |
| P0 · D01/D02 | Expiration de la grâce ou perte de verrouillage, huit réponses incohérentes sur 36 sur la référence. | Traité en simulation. Les 36 réponses conservent le vote ou passent à LI 3 et strate 16. Rejouer ces cas lors des changements du servo et du filtre. |
| P1 · U03 | Les témoins sans perte de sélection, le calendrier, le passage d’ère, les seuils et les calculs saturés passent dans les domaines testés. | Conserver les bornes, les témoins et les deux graines dans la régression locale. |

### Tests par mutation

Sur `73712ac`, **89/89 tests de référence passent**. Les suites Rust ciblées détectent **17/67 mutations**. Le banc MII existant en détecte une de plus, la propriété de calendrier 46, le contrôle indépendant des destinations une et le franchissement continu de minuit une. **66/67 au total, soit 66/66 après retrait d’un témoin équivalent** sur le maximum du jitter. Les 48 entrées du calendrier dominent cet échantillon. Le score concerne uniquement ce lot. Voir le [rapport](reports/audit-20261230/mutation/mutation-testing-report.md), les [résultats par mutation](reports/audit-20261230/mutation/results.csv) et le [rejeu local](reports/audit-20261230/mutation/replay.sh).

| Priorité | Constat | Critère de sortie |
|---|---|---|
| P0 · U01 | Le banc MII historique accepte une destination erronée parmi quatre. | Traité. Le banc actuel vérifie les deux modes avec une liste indépendante et rejette G1 et G2. |
| P1 · U03 | Les anciens tests Rust détectent 2/48 décalages de fin de mois. La propriété et la matrice en détectent chacune 48/48. | Les 400 cas fixes sont intégrés dans la [suite Rust](../rtl/tests/support/ntp_rfc_sync_matrix.rs#L202) et passent en co-simulation. |
| P1 · D02/U03 | Le test continu détecte S11 dès la fermeture. Le vote apparaît au 18ᵉ échantillon RTL à l’ouverture du dernier jour. | Les six fermetures et six ouvertures sont intégrées. Définir le délai admissible à l’ouverture et mesurer la valeur capturée par le serveur. |

### Suites de la mesure de couverture

- **P0 · S01/S02** — les 23 longues attentes initiales, 11 au niveau IP et 12 au niveau Ethernet, disparaissent sur les [mêmes stimuli](reports/tx-latency-20261230/grants.csv). L’attente après commit atteint encore 113,813 µs. Vérifier l’équité en régime continu et les cas où le dernier mot FCS du paquet précédent atteint le prédicteur trop tard.
- **P0 · P02/T02** — confronter les [invariants TX](reports/audit-20261230/audit-context/DOSSIER.md#invariants-entre-fonctions) aux témoins de chaque instance. Distinguer décision simultanée, attente derrière une trame déjà attribuée et attente après commit. Rechercher un témoin de choix simultané en IPv6 et à Ethernet, absent des 62 scénarios, ou établir son inaccessibilité sous des hypothèses explicites.
- **P1 · U03** — le taux de 97,12 % des lignes concerne la bibliothèque Rust. Les deux bridges représentent 1 547 lignes sans exécution dans ces groupes historiques. Après les quatre nouveaux tests Chrony, actualiser la couverture et ajouter des tests isolés pour le temps virtuel, le décodage et les sorties anticipées. Relever séparément les résultats des bancs formels et des variantes de compilation.

### Décisions avant déploiement

- **P0 commun au LAN et à Internet** — traiter les risques TM-001 à TM-003 liés au profil, à la confiance dans les amonts et à la cohérence du temps. Conserver une voie en clair explicitement prévue et vérifier les refus sur la voie signée. Associer aux résultats un manifeste sans secrets.
- **P0 avant ouverture Internet** — qualifier aussi TM-004 et TM-005. Mesurer un plafond global en octets sur le fil et l’équité entre familles et services. Vérifier séparément la progression et l’erreur T3 sous contention. Garder la supervision hors de l’exposition publique. Maintenir les conditions de [SEC01 à SEC03](COMPLETION.md#14-sécurité-globale--85---100-) et obtenir une revue indépendante.
- **P1 exploitation** — traiter TM-006 à TM-009 sur le voisinage, la télémétrie, les artefacts et la livraison. Toute utilisation de secrets de production exige au préalable des preuves sur les accès et la rotation. Le niveau d’exposition peut relever cette priorité.

Pour chaque constat, consigner le profil, le SHA, la preuve reproductible, l’impact, la priorité, la correction attendue et le résultat du rejeu. Les essais de cette campagne sont locaux. Les mesures physiques et les tirs réseau demandent une autorisation distincte.

## Acquis et limites

Le profil scindé fournit le port dynamique des amonts français, le vote et la commande de seconde intercalaire, les compteurs UART et le diagnostic SFD. Le serveur mixte traite les extensions signées jusqu’à la MTU de 1 500 octets. L’authentification par amont et le client entrelacé sont disponibles dans le [profil Chrony](bringup-debug.md#chrony-local-comme-amont-aes-cmac). La disponibilité de ces fonctions laisse ouverts les cas limites ci-dessus.

Le réseau est statique. Le [filtre IPv6](reports/network-20261230/ip/README.md) admet les fragments atomiques suivis directement d’UDP. Le réassemblage de plusieurs fragments reste hors profil. NTS, les modes symétrique, diffusion et manycast restent hors du périmètre v1.

## Combien de tests RFC restent utiles

L’inventaire contient **278 tests Rust nommés sur 33 RFC, tous actifs**. Les tests couvrent les champs NTP, la cadence, les KoD, le filtrage, le passage d’ère, les checksums, les clés AES-CMAC et le mode entrelacé serveur. Réutiliser les matrices et les bancs existants avant de créer un nouveau test nommé. [Guide des bancs](ntp-rfc-tests.md) · [Matrice RFC](reports/rfc-20261230/matrix.md)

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
| RFC 5905 §7.3 et RFC 8633 §3.7, secondes intercalaires | Les tests couvrent les annonces divergentes, la perte d’une voix, un falseticker, la fenêtre du dernier jour UTC, l’ère 2036, l’année 2100 et le déclenchement unique du saut de seconde. La [régression MII](reports/clock-step-20261230/README.md) couvre les réponses en cours pendant une insertion ou une suppression. | Reprise après coupure d’alimentation proche de l’événement et caractérisation temporelle sur carte. |
| RFC 9769 §2, xleave côté client | Passage classique vers entrelacé, calcul sur les horodatages de l’échange précédent, repli après perte et AES-CMAC en IPv4 et IPv6. | Mesure indépendante de l’offset et de la gigue face à Chrony sur la carte. |
| RFC 7822 §3 et RFC 8573 §3, extensions signées | Le client et le serveur authentifient la chaîne complète en IPv4 et IPv6 jusqu’à une MTU de 1 500 octets. Les tests mélangent requêtes classiques et signées, vérifient les tags altérés et le rejeu xleave. | La charge a été validée sur carte. La prise en charge sémantique de types d’extension reste conditionnée à un besoin précis. |

La couverture d’un lot se juge sur les règles applicables reliées à un test et sur les écarts documentés. Sur un banc isolé et après autorisation, prévoir deux campagnes complémentaires. La première mesure l’acquisition et la stabilité avec Chrony sur une durée suffisante pour observer les reprises. La seconde augmente la charge jusqu’à observer le premier décrochage et identifie l’étage concerné à partir des compteurs. Après chaque modification RTL, comparer les ressources avec la même instrumentation, puis vérifier le placement-routage à 100/50/25 MHz avec les 50 ps d’incertitude de hold avant le chargement.
