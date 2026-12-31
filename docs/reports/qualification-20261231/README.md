# Lot 22 · Qualification locale de dix P0

31 décembre 2026 · Circuit de [2823e54](../t3-path-20261231/README.md) · Arty A7-100T · quatre amonts, clés synthétiques, service mixte.

Les cinq profils régénérés ont les mêmes empreintes que ceux du lot 21. **Aucune modification de la logique FPGA.** Le bitstream SFD par défaut conserve 13 899 slices, un WNS de +1,117 ns et un WHS de +17 ps. Les mesures physiques sur carte restent celles de décembre. Les dix critères ont progressé et restent ouverts dans le [plan de qualification](../../COMPLETION.md).

## T01 et T02 · Timing et traversées

Le [contrôle des rapports](timing.py) complète la [mesure du lot 21](../t3-path-20261231/measure.py). Il vérifie huit horloges, neuf chemins de hold internes avec 50 ps d’incertitude ajoutée, les exceptions, les ports, les catégories de DRC et les paires de registres de reset. Les [trois routages](timing.txt) passent. Sept modifications en mémoire des rapports sont détectées par routage. Les 12 avertissements de génération et les 67 de méthodologie restent visibles. La conformité à la référence ne vaut pas justification de ces avertissements.

Le [rejeu formel](proofs.sh) couvre le [transfert du commit](../cdc-20261230/commit/README.md), les trois variantes de la [file TX](../tx-accuracy-20261230/queue/README.md), la [lecture et le retour d’annulation](../tx-accuracy-20261230/cross/README.md) et la [durée de vie du mode classique](../tx-accuracy-20261230/hold/README.md). Le retour suppose au moins trois fronts SYS entre deux fronts TX. La preuve du commit exclut les resets en cours de transfert. La preuve ABC du mode, interrompue au bout de 220 s au premier essai, passe à la relance avec une limite de 720 s. Les propriétés restent identiques. Qualifier les resets dissociés, les exceptions, les délais du PHY et les coins de fonctionnement de l’image finale.

## S01 et S02 · Délai de service

Une demande est éligible lorsque le routeur est libre, les métadonnées valides et le consommateur de la famille disponible. Le [moniteur de service](service.svh) part du premier front éligible hors réservation, avec au plus N engagements restants après ce front. Il conserve les quatre hypothèses du [contrat du routeur](../tx-admission-20261230/proof/README.md). Si la demande reste éligible, que le reset reste inactif et que chaque fin de trame attendue arrive dans les G cycles suivants, la prise a lieu au plus tard **N × G + 1 cycles** après ce front. La dernière unité couvre l’observation du compteur nul.

| N | G maximal testé | Délai de prise à 50 MHz |
|---:|---:|---:|
| 1 | 16 382 | 327,66 µs |
| 2 | 8 191 | 327,66 µs |
| 5 | 3 276 | 327,62 µs |
| 127 | 128 | 325,14 µs |

Les [47 assertions](service.txt) passent par induction pour chaque ligne et pour N = 1, G = 3. Ce dernier cas atteint les 17 témoins, dont l’échéance exacte, une fin tardive et un retrait. Deux altérations du moniteur produisent des contre-exemples. Le moniteur cesse de garantir le délai si l’aval dépasse G. Ces valeurs sont des hypothèses de service à confronter aux producteurs réels. Le délai exclut la construction de la réponse après sa prise et l’attente jusqu’au SFD. Le [contre-exemple de famine](../tx-admission-20261230/proof/README.md#concurrence-et-limite-de-progression) reste valable en dehors du contrat.

Sur les 160 échanges NTP des [traces MII](../network-20261230/mix/frames.csv), le maximum RX SFD → TX SFD est de 123,059 µs. L’attente entre commit et SFD atteint 113,826 µs en IPv4 clair. Les maxima par segment du [tableau](wire.csv) peuvent provenir de trames différentes. Il reste à qualifier les préfixes écourtés au PHY, les files pleines et les périodes d’arrêt prolongées.

## D02 et S02 · Sauts autour du SFD

Le [banc](steps.py) présente deux demandes IPv6 signées. Il ajoute quatre phases TX (2, 12, 24 et 34 ns), deux amplitudes (1/1 024 s et 2 s), les deux signes et six instants d’injection. Les [104 observations](steps.csv) comprennent huit témoins sans saut et **96 sauts**. Les 64 sauts antérieurs à la capture provoquent le retrait de la première réponse. Les 32 au front de capture ou après conservent la confirmation. Dans les 96 cas, la réponse suivante est classique avec LI 3 et strate 16. Les huit témoins réutilisent le SFD confirmé.

Le premier essai à 34 ns dépassait l’estimation de 20,5 ns à vide. Le front de lancement change avec la phase. Les quatre écarts à vide observés sont +65, +22, −21 et +108 unités NTP, soit au plus 25,146 ns. Ils servent de références de régression par phase en plus de la cible de 100 ns. Les deux phases historiques conservent leur limite de 5,13 ns et leurs 96 altérations sont rejetées. Les instants simulés ne mesurent pas la précision UTC. Il reste notamment T1, le retour de la synchronisation amont et le comportement physique pendant une suspension.

## R02 · Répétition de T2

Le [banc Icarus](repeat.sv) démarre à la décision du serveur en clair. Il initialise les sorties enregistrées de la recherche dans chaque voie du cache et lit les douze mots effectivement émis par le serveur. Il ne teste ni la recherche en RAM en amont ni le transport après ces mots. Les [40 cas](repeat.csv) croisent IPv4 et IPv6, voie principale et ancienne, dates ordinaires et voisinage du passage d’ère.

| Cas | Observation sur les huit combinaisons |
|---|---|
| 0 · Progression | Réponse entrelacée avec le T3 confirmé. |
| 1 · T2 égal à la date recherchée et à la dernière date enregistrée | Repli classique, barrière activée, T2 répété sans mise en cache. |
| 2 · Date recherchée plus ancienne, T2 égal à la dernière date enregistrée | Même repli malgré une entrée correspondante plus ancienne. |
| 3 · Recul de T2 | Repli classique et barrière, aucune nouvelle entrée. |
| 4 · T3 historique égal au nouveau T2 | Réponse classique avec un T3 distinct et sauvegarde. |

Les 16 répétitions forcées montrent que la barrière protège l’historique sans régénérer le T2 transmis. Le [§2 de la RFC 9769](https://www.rfc-editor.org/rfc/rfc9769.html#section-2) recommande un contrôle d’unicité lorsque la monotonie n’est pas garantie. Le [second banc](duplicate.py) utilise deux requêtes IPv6 signées sur le MII simulé et laisse le serveur, ses RAM et l’horodatage fonctionner librement. Il injecte uniquement une commande de recul au premier front SYS après la capture du premier SFD de réponse.

Sur [quatre phases](duplicate.csv), un recul de 1 341 404 unités NTP (312,320 µs) reproduit exactement le T2 de la première réponse. Les huit contrôles à une unité de part et d’autre distinguent le recul de la progression. Les douze secondes réponses sont classiques, signées, en alarme (LI 3, strate 16), avec T3 distinct de T2. Le banc vérifie aussi le contenu transmis, les sommes, la signature et la barrière sur l’historique.

La [preuve SAT de la commande](commands.py) relie les instances générées du servo et de la gestion des secondes intercalaires. À partir d’un état synchrone arbitraire, après un front, toute impulsion a une amplitude strictement supérieure à 549 755 814 unités NTP (environ 128 ms). Les [deux mutations](commands.txt) sont détectées. Ces deux producteurs ne peuvent donc pas demander le recul du banc. La preuve s’arrête avant le transfert vers l’horloge rapide.

**R02 reste ouvert.** Reprendre les essais avec des espacements compatibles avec les sauts du profil, notamment la seconde intercalaire et sa garde. Vérifier la commande après traversée, les collisions de T3 avec les T2 enregistrés et la reprise de synchronisation. Les essais ne justifient pas de déplacer une date de réception mesurée.

## P02 et SEC02 · Décision et compteur

Le [contrôle SAT](limit.py) libère les sorties de registres du serveur généré et vérifie la décision, les ports exclus, les changements d’époque, la garde, le compteur saturant au quota et l’image RATE. Les [sept mutations](limit.txt) sont rejetées. La décision de répondre suppose une requête valide, un port admis et une date encore utilisable. Une requête valide devenue périmée peut débiter le compteur sans réponse, car l’écriture dépend de `done && valid_w`.

Le [banc de compteur](bucket.py) extrait les affectations du module identifié par son empreinte. Il conserve une case symbolique parmi 4 096 et libère la valeur lue aux autres adresses. L’état avant les affectations finales, les résultats du calcul d’adresse et les décisions externes sont libres. Le [moniteur](bucket.sv) prouve par induction la correspondance avec le compteur de référence, la lecture synchrone avant décision et la saturation à huit. Les [quatre témoins](bucket.txt) couvrent notamment le passage de la seconde 0xffffffff à zéro et un reset après écriture. Les quatre mutations sont détectées. La RAM garde son contenu lors du reset logique.

Le profil autorise huit débits par case et par fenêtre de seconde NTP, puis une réponse horaire si le tirage est inférieur à 4 096 sur 65 536, sinon un RATE. Le seuil nominal de 1/16 ne garantit pas la distribution des tirages. **32 768 débits comptés ne constituent pas un plafond global de réponses.** Une nouvelle seconde observée après un saut peut rouvrir une fenêtre. Des sources partageant une case partagent aussi le quota.

Les [traces vérifiées](wire.csv) comportent 136 réponses dans le quota, deux admissions probabilistes et 22 RATE. Les 160 requêtes et leurs réponses représentent chacune au total 21 520 octets de temps de ligne, avec FCS, huit octets de préambule et SFD et douze d’intervalle nominal. Rapport maximal de 1 pour chaque échange testé, clair ou signé. Cette mesure exclut les paquets spontanés et ne donne aucune garantie d’équité. La politique LAN est conservée. Avant exposition Internet, définir un budget agrégé horaire et RATE, puis mesurer l’équité et les pertes par famille et par association.

## SEC01b · Revue des neuf risques

Les identifiants suivent le [modèle de menace](../audit-20261230/glaucide-fpga-stratum2-threat-model.md). Cette revue interne ne remplace pas l’avis indépendant requis.

| Risque | Preuve disponible | Limite restante |
|---|---|---|
| TM-001 · Profil | Cinq empreintes de génération, clés synthétiques. | Contrôler les associations réelles avant livraison. |
| TM-002 · Amonts | [Sélection et RefID](../refid-20261230/README.md) sur le lot antérieur. | Indépendance des sources et chemins à établir. |
| TM-003 · Heure | Sauts et répétitions vérifiés ici. | T1, reprise et précision UTC. |
| TM-004 · Réflexion | Décision et octets ci-dessus. | Budget global absent, confiance dans la source et équité à qualifier. |
| TM-005 · Concurrence | Borne conditionnelle et traces mixtes. | Progression réelle de l’aval, suspensions. |
| TM-006 · Voisinage | Trames ARP et NDP simulées, [reprise antérieure](../neighbor-20261230/README.md). | Vérifier le voisinage réel et le changement de passerelle. |
| TM-007 · Collecte | Douze tests UART locaux. | Fraîcheur, intégrité de bout en bout et périmètre réseau du collecteur. |
| TM-008 · Artefacts | Sorties de construction locales, profils de test. | Droits et rotation hors dépôt inconnus. |
| TM-009 · Provenance | Empreintes RTL et reprise de co-simulation contrôlées. | Associer les rapports à l’image finale et faire relire les exceptions. |

## U01 · Rejeu local

Le [lanceur](run.sh) écrit dans un nouveau répertoire sous `out/`. Il demande les outils Rust du dépôt, Python avec Scapy, Icarus, Yosys, SBY, Z3 et ABC. Préparer les dépendances Cargo verrouillées, y compris celles de `tools/cargo/fst2tb/Cargo.toml`, avant le mode hors ligne. Les chemins de sortie de Vivado suivent le [rejeu du lot 21](../t3-path-20261231/README.md#rejeu).

```bash
r=docs/reports/qualification-20261231
bash "$r/run.sh" checks
bash "$r/run.sh" proofs
bash "$r/run.sh" mii
bash "$r/run.sh" cosim
bash "$r/run.sh" timing out/t3-path-20261231
```

À partir du [lot 23](../local-20261231/README.md), les contrôles régénèrent les profils actuels. Pour les trois routages historiques, `timing` vérifie la correspondance structurelle avec le lot 21. Si le répertoire contient `final/`, il vérifie les empreintes des sources SFD, les mesures du nouveau routage et la validation aux deux coins.

Le mode `all` prend le même répertoire Vivado que `timing`, ajoute la suite Rust et le test long, puis exécute les cinq étapes. Il relit les rapports de placement. Il ne lance aucune charge réseau ni programmation. Le mode `checks` utilise le CSV de référence. La variable facultative `MIX_LOGS` permet de revérifier les journaux bruts sur une copie de travail.

Les modes `checks` et `timing` ont été exécutés directement. Les autres contrôles ont été exécutés séparément. Les 233 tests Python et les quatre contrôles de matrice passent. Sur 32 scénarios Rust ciblés, 25 passent strictement sur 179 bancs, six utilisent la qualification de `ready` sur 517 bancs et un relève du code hôte. Voir les [13 scénarios TX](../tx-accuracy-20261230/cosim.csv), les [dix scénarios KoD](../kod-policy-20261230/cosim.csv) et les [neuf scénarios CRC et flux](ready.csv). La reprise retrouve les neuf succès. Une empreinte changée entraîne le rejeu du seul test concerné sur deux fragments.

Les [1 086 succès Rust](../t3-path-20261231/README.md#régressions-sur-mii-simulé) et les trois routages proviennent du lot 21. Les deux exécutions ciblées TX et KoD ont précédé le durcissement du contrôle de `ready`. Toutes deux passent en mode strict. La qualification de toutes les spécialisations du candidat reste à terminer.
