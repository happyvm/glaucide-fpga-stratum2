# Glaucide — Plan de complétude à 100 %

**Référence :** branche `opt/limiter-timing`, commit `b0fab50519b2c07aa0a27de0b54464ccc570c06d`, 18 décembre 2026.

## Périmètre et méthode

Cible : appliance NTP stratum 2 sur Artix-7, Ethernet 100 Mbit/s, IPv4/IPv6, quatre amonts, AES-CMAC et mode entrelacé. NTS, Gigabit, modes symétrique et broadcast ne sont pas des prérequis v1. Les pourcentages sont les estimations de maturité précédemment données, pas des taux de couverture mesurés. Un domaine atteint 100 % lorsque ses critères d'acceptation sont satisfaits et documentés pour le même candidat de release. Les seuils proposés ci-dessous sont des objectifs à ratifier, pas des performances acquises. P0 = bloquant pour la qualification ; P1 = bloquant pour la production ; P2 = industrialisation.

**Validation physique :** le candidat `b0fab50` a été chargé sur l'Arty et testé depuis lab1. La [qualification des 18 et 19 décembre](reports/lab1-20261218/README.md) documente 2 363 392 échanges sans perte à 99,122 Mbit/s, les tirs natifs ntpperf, le corpus réseau et un incident LAN avec récupération de synchronisation. Les résultats de simulation, de preuve et de routage complètent la validation physique. Les tests RFC ne constituent pas une certification exhaustive.

## 1. Serveur NTP — 99 % → 100 %

- [ ] S01 (P0) Corriger ou borner l'avance de T3 classique sous contention (jusqu'à 240,15 µs en simulation) : réservation du chemin TX, horodatage tardif ou politique de rejet explicite ; recalculer checksum et CMAC si nécessaire.
- [ ] S02 (P0) Tester les réponses classiques, entrelacées, signées, KoD, non synchronisées et malformées sur les deux familles IP, sous trafic concurrent.
- [ ] S03 (P1) Vérifier interopérabilité avec chrony, ntpd/NTPsec et Windows Time pour les modes effectivement supportés.

**Acceptation :** aucun paquet invalide accepté dans le corpus négatif ; aucune réponse erronée dans le corpus positif ; erreur T3 classique bornée et publiée (objectif proposé ≤ 100 ns au SFD sur trafic admis, hors PHY) ; toute limitation documentée.

## 2. Client NTP — 98 % → 100 %

- [ ] C01 (P0) Valider sur carte les quatre associations, IPv4 et IPv6, CMAC amont et xleave client, y compris renouvellement de session et fallback classique.
- [ ] C02 (P0) Tester perte, retard, duplication, réordonnancement, réponses usurpées, KoD RATE/DENY/RSTR, changement de MAC et indisponibilité de passerelle.
- [ ] C03 (P1) Vérifier le polling, les ports dynamiques, la récupération après coupure et le passage d'ère 2036 ; qualifier l'entropie des identifiants/ports.

**Acceptation :** aucune mesure périmée ou non authentique utilisée selon le profil ; récupération automatique après retour d'une majorité admissible ; délais d'acquisition et de récupération publiés.

## 3. Pile réseau IPv4/IPv6 — 98 % → 100 %

- [ ] N01 (P0) Tester MTU, longueurs incohérentes, FCS/checksums, fragmentation et extensions IPv6 selon politique déclarée, ARP/NDP et ICMP en charge mixte.
- [ ] N02 (P1) Ajouter vieillissement ou invalidation automatique des caches ARP/NDP et récupération après changement de passerelle.
- [ ] N03 (P1) Tester link flap, renégociation PHY, adresses dupliquées et changements réseau ; vérifier que les paquets rejetés ne bloquent pas les files.

**Acceptation :** comportement documenté pour chaque classe de paquet, récupération sans reset manuel, absence de fuite de crédits ou de blocage permanent. DHCP/SLAAC facultatifs si configuration statique assumée.

## 4. Conformité du profil RFC — 97 % → 100 %

- [ ] R01 (P0) Transformer les 278 tests sur 33 RFC en matrice exigence/section/MUST-SHOULD-MAY/applicabilité/test/preuve/résultat.
- [ ] R02 (P0) Recenser les écarts volontaires, justifier chaque SHOULD non suivi, corriger tout MUST applicable non satisfait.
- [ ] R03 (P1) Vérifier RFC 5905, 8573, 9769 et exigences réseau applicables ; couvrir secondes intercalaires, 2036, KoD, extensions et cas négatifs.

**Acceptation :** 100 % des exigences applicables tracées ; aucun MUST applicable ouvert ; revue indépendante. Ne pas annoncer une conformité universelle aux RFC hors périmètre.

## 5. AES-CMAC — 99 % → 100 %

- [ ] A01 (P0) Comparer les tags à une implémentation indépendante et aux vecteurs connus AES-CMAC ; tester toutes les tailles d'extensions supportées et tags altérés.
- [ ] A02 (P1) Définir provisionnement, rotation, révocation, stockage et effacement des clés ; empêcher leur fuite dans logs et artefacts publics.
- [ ] A03 (P0) Vérifier absence de downgrade involontaire pour les associations exigeant CMAC et comportement sous saturation.

**Acceptation :** 1 024 clés utilisables et vérifiées, aucun tag incorrect accepté dans les tests, procédure de gestion des secrets validée ; limites de protection physique documentées.

## 6. Xleave — 98 % → 100 %

- [ ] X01 (P0) Tester collisions, évictions, cookies consommés, expirations, reset, changement d'ère et concurrence IPv4/IPv6 signée/non signée.
- [ ] X02 (P0) Vérifier que le timestamp historique provient exclusivement du SFD TX confirmé du bon échange.
- [ ] X03 (P1) Qualifier client et serveur avec chrony réel, cache saturé et fallback classique.

**Acceptation :** aucun cookie attribué au mauvais échange ; fallback conforme ; objectif proposé ≤ 20 ns d'erreur interne T3 entrelacé sur scénarios admis, hors PHY ; résultats physiques publiés.

## 7. Filtrage et sélection — 98 % → 100 %

- [ ] F01 (P0) Rejouer le défaut de reset chaud sur le dernier bitstream ; vérifier invalidation des quatre historiques, même sans réponse au premier poll.
- [ ] F02 (P0) Tester falsetickers, sources corrélées, boucles RefID, majorité perdue, changement de meilleur pair et égalités.
- [ ] F03 (P1) Compléter les preuves de sélection, de fraîcheur et de non-famine ; comparer les calculs à un oracle indépendant.

**Acceptation :** aucune sélection issue d'un historique invalidé ; aucune source hors politique de sélection ; résultats arithmétiques conformes aux tolérances déclarées.

## 8. Discipline d'horloge — 97 % → 100 %

- [ ] D01 (P0) Qualifier acquisition, step/slew, dérive, bruit, asymétrie, changements de température et perte d'amonts.
- [ ] D02 (P0) Tester secondes intercalaires positives/négatives, passage d'ère, reset chaud et absence de corrections répétées d'un même échantillon.
- [ ] D03 (P1) Définir le budget de holdover, les seuils de désynchronisation et la politique de retour en stratum 16.

**Acceptation :** pas de synchronisation annoncée hors budget ; comportement temporel et délai de récupération mesurés ; limites de fréquence et de slew respectées.

## 9. Optimisation FPGA — 93 % → 100 %

- [ ] O01 (P1) Comparer les optimisations sur profil identique : clés, instrumentation, contraintes et version Vivado.
- [ ] O02 (P1) Réduire les canaux et registres inutiles sans modifier leur contrat ; privilégier les gains de slices réellement mesurés.
- [ ] O03 (P1) Établir un budget pour les fonctions d'administration restantes ; objectif indicatif ≤ 85 % de slices, ou démontrer une marge suffisante sur plusieurs placements.

**Acceptation :** budget de ressources respecté, équivalence et non-régression démontrées ; aucune optimisation supplémentaire obligatoire si le budget final est tenu. Référence actuelle : 32 651 LUT, 42 397 FF, 54 BRAM36, 4 DSP, 87,94 % des slices.

## 10. Timing et CDC — 97 % → 100 %

- [ ] T01 (P0) Refaire le signoff du bitstream final à 100/50/25 MHz, avec contraintes I/O, horloges générées, exceptions justifiées et coins PVT supportés.
- [ ] T02 (P0) Auditer reset, synchroniseurs, FIFO Gray, contraintes de skew et chemins inter-domaines ; vérifier la cohérence des données multibits.
- [ ] T03 (P1) Traiter ou justifier les neuf DRC ; répéter les placements avec plusieurs jeux de clés et stratégies.

**Acceptation :** WNS/WHS ≥ 0, TNS/THS = 0, aucun chemin interne non contraint ni CDC dangereux non justifié ; marge d'ingénierie validée. Les +8 ps de hold actuels incluent déjà 50 ps d'incertitude additionnelle mais restent faibles.

## 11. Tests automatisés — 98 % → 100 %

- [ ] U01 (P0) CI reproductible : Rust, Python, Verilog généré, preuves, tests longs et synthèse de référence. Le [rejeu Rust/Verilog](../tools/cosim/README.md) découvre la suite Glaucide, capture les bancs et répartit les cas en processus locaux ; terminer la qualification des comparaisons et des exceptions.
- [ ] U02 (P0) Réconcilier les inventaires de tests (1 315 précédemment, 1 120 dans le dernier rapport) et expliquer exclusions et changements de périmètre.
- [ ] U03 (P1) Ajouter fuzzing des paquets, injection de fautes, mutations et tests matériels automatisés ; résoudre ou documenter les deux doctests TxHDL ignorés.

**Acceptation :** tous les tests obligatoires passent sur le SHA de release ; aucune exclusion inexpliquée ; artefacts et journaux archivés ; couverture des exigences et scénarios critiques complète.

## 12. Preuves formelles — 88 % → 100 %

- [ ] P01 (P0) Inventorier propriétés, hypothèses, garanties et modules modifiés depuis la dernière preuve.
- [ ] P02 (P0) Compléter limiteur, arithmétique NTP, sélection, servo, intégrité des données et équivalence des transformations de canaux/métadonnées.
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

- [ ] SEC01 (P0) Rédiger modèle de menace et audit : réflexion, amplification, spoofing, empoisonnement ARP/NDP, sources malveillantes, épuisement des files/caches et clés.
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

## 20. Ordre d'exécution recommandé

1. Figer le candidat RTL et corriger/borner T3 classique ; charger la carte et reproduire les tests physiques.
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
