# Tests par mutation du statut NTP et du profil France

30 décembre 2026 · [Glaucide](https://github.com/happyvm/glaucide-fpga-stratum2) · `opt/limiter-timing` · `73712ac` · Codex, méthode `mutation-testing`

[Roadmap](../../../feature-roadmap.md#tests-par-mutation) · [Résultats par mutation](results.csv) · [Contre-exemples et traces](traces.txt) · [Rejeu](replay.sh)

**Les suites Rust ciblées détectent 17 des 67 mutations. Les contrôles complémentaires détectent les 49 écarts restants qui modifient le comportement.** Le seul survivant final est un témoin équivalent. Le point nouveau concerne la fin du dernier jour UTC. Une mutation laisse le vote de seconde intercalaire (LI) actif à minuit pendant 18 cycles du simulateur Rust. Les tests à heure fixe laissent passer cette erreur. Le test en continu la détecte.

## Périmètre et comptage

Le [pilote local v1](campaign.py) utilise `rustc` et les dépendances épinglées du projet. Les exécutables `mewt` et `muton` sont absents de l’environnement. Une substitution unique par copie de `rtl/src` permet de viser les expressions Rust que les macros TxHDL transforment. Les variantes partagent les mêmes tests et les mêmes dépendances. Les 67 mutations compilent et terminent. Aucune exclusion après compilation, aucun délai dépassé, aucun cas indécis. La référence B reste hors dénominateur.

| Contrôles cumulés, dans l’ordre d’attribution | Détections supplémentaires | Total brut sur 67 | Sur 66 après retrait de S10 |
|---|---:|---:|---:|
| Suites Rust du module touché | 17 | 17 (25,37 %) | 17 (25,76 %) |
| Simulation MII existante `french_polls` | 1 | 18 (26,87 %) | 18 (27,27 %) |
| Propriété existante `leap_calendar` | 46 | 64 (95,52 %) | 64 (96,97 %) |
| Destinations indépendantes dans les deux modes | 1 | 65 (97,01 %) | 65 (98,48 %) |
| Matrice à dates fixes, puis franchissement continu de minuit | 0 puis 1 | 66 (98,51 %) | 66 (100 %) |

Les quatre suites de référence passent **89/89**. Le pilote exécute ensuite 2 348 tests Rust cumulés, une suite par mutant. Les 48 entrées du calendrier pèsent à elles seules 48/67. Le taux décrit ce lot dirigé. Il ne permet aucune extrapolation aux 996 tests, au matériel ou à la sécurité du service. Les 49 survivants Rust distinguables concernent l’intégrité de l’état publié ou de la configuration, niveau 2 du classement du skill (49/49). Les priorités de livraison P0 et P1 figurent dans la roadmap.

| Source et mutations | Tests Rust par variante | Détections Rust | Vérification discriminante |
|---|---:|---:|---|
| [Calendrier M01–M48](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L523) | 38 | 2/48 | Le [test de fin de mois](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/tests/sync_state.rs#L219) détecte M02 et M42. |
| [Statut S01–S11](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L372) | 38 | 9/11 | Les tests détectent les changements de seuil de 2100, de fenêtre, de strate, de fraîcheur et de grâce, du RefID, du vote et de l’époque. S10 et S11 sont analysés ci-dessous. |
| [Saturations D1–D4](../../../../rtl/src/root_distance.rs#L34) | 2 | 4/4 | Les [bornes arithmétiques](../../../../rtl/tests/root_distance.rs#L33) détectent la perte du premier bit de débordement de chaque terme. |
| [Servo T1–T2](../../../../rtl/src/servo.rs#L214) | 32 | 2/2 | Les [cas à égalité](../../../../rtl/tests/servo.rs#L32) détectent `>` remplacé par `>=` pour STEPT et PANICT positifs. |
| [Générateur G1–G2](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen.rs#L216) | 17 | 0/2 | Les destinations émises en simulation distinguent les deux variantes. |

Le [CSV](results.csv) donne la ligne, les deux expressions, la suite, les tests en échec et le premier contrôle qui distingue chaque mutation. Une case de contrôle vide indique un contrôle non exécuté. `FAIL` signifie que le test a détecté une différence. Les identifiants S du rapport sont locaux à cette campagne. Les trois propriétés de [publication atomique](../property/README.md) déjà en échec sur B restent hors calcul. Seule la propriété de calendrier, verte sur B, participe à ce score.

## Témoin équivalent

**S10 · [maximum du jitter](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L398).** Le multiplexeur choisit entre deux entiers non signés de 64 bits, `jit` et `floor`. Le prédicat `jit >= floor` change le choix uniquement à égalité. Les entrées ont alors les mêmes bits. Le résultat ajouté à la dispersion reste identique pour tout couple, y compris aux extrêmes. Le [contrôle](edges.py) atteint l’égalité pour les 256 valeurs de précision, ainsi que les deux voisins de chaque plancher, zéro et le maximum. Les 1 280 comparaisons au modèle Python passent sur B et S10. Aucun test fonctionnel supplémentaire ne peut différencier ces deux expressions.

## Écarts observables

### G1 et G2 · Profil France · Niveau 2 · P0

**G1 · [choix du profil](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen.rs#L216).** La branche France utilise `BoardAconet`. Les 17 tests du générateur passent. La simulation ne retrouve aucune des quatre destinations françaises et observe une seule destination IPv4, `193.171.23.163`. Le [banc MII](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/tools/mixed/check_arty_channels.py#L213) refuse ce profil faute de quatre adresses distinctes. La qualification doit également comparer les destinations à la liste approuvée dans les deux modes.

**G2 · [écriture du fichier](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen.rs#L230).** La copie du générateur remplace uniquement `82.65.124.136` par `192.0.2.123` lors de l’écriture. Les 17 tests et le banc MII passent. Le banc extrait ses attentes du fichier qui contient déjà le changement. Les 1 104 demi-octets et leurs cycles concordent entre modes malgré la mauvaise destination. Le [contrôle indépendant](profiles.py) compare les mêmes trames à la [liste revue](../fr_profile.py) et rejette la substitution dans les deux modes. La qualification doit imposer une émission par destination attendue, sans adresse supplémentaire.

### S11 · Fermeture de la fenêtre LI · Niveau 2 · P1

Le [calcul de la fenêtre](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L572) exclut le cas où la distance au prochain minuit vaut zéro. S11 remplace cette condition par `Bit::One`. À minuit, l’ancien registre de fin de mois reste vrai durant le [recalcul](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L720). La garde rend ce délai invisible sur la version d’origine. Le test Rust passe directement à minuit + 2 s. La propriété et la matrice redémarrent le bloc et attendent sa stabilisation à chaque heure. Les trois méthodes acceptent S11.

Le [test continu](edges.py) conserve le même état, un serveur synchronisé de strate 2 et un vote 1 ou 2. Il commence 172 unités de 2⁻³² s avant la limite, puis avance de 172 unités par cycle. Sur les six fermetures, B publie immédiatement LI 0. S11 conserve le vote sur les 18 premiers échantillons Rust sur 24. Le test de régression doit vérifier LI dès le premier cycle et pendant tout le recalcul.

**Observation sur le code d’origine.** À l’ouverture du dernier jour, le vote apparaît au 19ᵉ échantillon Rust et au 18ᵉ échantillon du [Verilog à 25 MHz](midnight.sv). Le banc Rust lit la sortie calculée au front à partir des registres antérieurs. Le banc Verilog lit au front descendant après mise à jour des registres et de la sortie combinatoire. Les six ouvertures et les six fermetures reproduisent les mêmes séquences pour chaque vote et chaque date. L’écart d’un échantillon concerne le point de lecture. La visibilité du délai d’ouverture dans une réponse NTP reste à mesurer. La simulation Verilog porte uniquement sur B.

### M01–M48 · Jours de fin de mois · Niveau 2 · P1

Chaque mutation avance une entrée de la table d’un jour. Le [test Rust](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/tests/sync_state.rs#L219) exerce cinq dates qui se ramènent à deux entrées distinctes du cycle. Il détecte M02 et M42. La [propriété existante](../property/run.py#L188) avec la graine `20261230` et la [matrice déterministe](calendar_check.py) détectent chacune les 48 variantes. Les deux contrôles détectent aussi S01 à S03.

La matrice couvre les 48 fins de mois de 2000 à 2003, puis février 2036 et février 2100, aux décalages −86 401, −86 400, −1 et 0 s par rapport au premier jour du mois suivant. Les deux votes donnent 400 cas sur B. La table suivante détaille chaque survivant Rust. La date absente des exemples Rust est le cas à ajouter. Les deux valeurs donnent LI à 23 h 59 min 59 s la veille et le dernier jour, avec un vote de 1. Chaque couple différent de la référence démontre un effet observable. Les [traces](traces.txt) donnent aussi le vote 2 et le cas réduit par Hypothesis pour chaque entrée.

| Mutation et ligne | Jour du cycle avant → après | Dernier jour UTC à ajouter | LI observé | LI attendu |
|---|---|---|---|---|
| [M01 · 523](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L523) | 30 → 29 | 2000-01-31 | 1, 0 | 0, 1 |
| [M03 · 525](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L525) | 90 → 89 | 2000-03-31 | 1, 0 | 0, 1 |
| [M04 · 526](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L526) | 120 → 119 | 2000-04-30 | 1, 0 | 0, 1 |
| [M05 · 527](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L527) | 151 → 150 | 2000-05-31 | 1, 0 | 0, 1 |
| [M06 · 528](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L528) | 181 → 180 | 2000-06-30 | 1, 0 | 0, 1 |
| [M07 · 529](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L529) | 212 → 211 | 2000-07-31 | 1, 0 | 0, 1 |
| [M08 · 530](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L530) | 243 → 242 | 2000-08-31 | 1, 0 | 0, 1 |
| [M09 · 531](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L531) | 273 → 272 | 2000-09-30 | 1, 0 | 0, 1 |
| [M10 · 532](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L532) | 304 → 303 | 2000-10-31 | 1, 0 | 0, 1 |
| [M11 · 533](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L533) | 334 → 333 | 2000-11-30 | 1, 0 | 0, 1 |
| [M12 · 534](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L534) | 365 → 364 | 2000-12-31 | 1, 0 | 0, 1 |
| [M13 · 535](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L535) | 396 → 395 | 2001-01-31 | 1, 0 | 0, 1 |
| [M14 · 536](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L536) | 424 → 423 | 2001-02-28 | 1, 0 | 0, 1 |
| [M15 · 537](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L537) | 455 → 454 | 2001-03-31 | 1, 0 | 0, 1 |
| [M16 · 538](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L538) | 485 → 484 | 2001-04-30 | 1, 0 | 0, 1 |
| [M17 · 539](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L539) | 516 → 515 | 2001-05-31 | 1, 0 | 0, 1 |
| [M18 · 540](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L540) | 546 → 545 | 2001-06-30 | 1, 0 | 0, 1 |
| [M19 · 541](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L541) | 577 → 576 | 2001-07-31 | 1, 0 | 0, 1 |
| [M20 · 542](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L542) | 608 → 607 | 2001-08-31 | 1, 0 | 0, 1 |
| [M21 · 543](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L543) | 638 → 637 | 2001-09-30 | 1, 0 | 0, 1 |
| [M22 · 544](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L544) | 669 → 668 | 2001-10-31 | 1, 0 | 0, 1 |
| [M23 · 545](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L545) | 699 → 698 | 2001-11-30 | 1, 0 | 0, 1 |
| [M24 · 546](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L546) | 730 → 729 | 2001-12-31 | 1, 0 | 0, 1 |
| [M25 · 547](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L547) | 761 → 760 | 2002-01-31 | 1, 0 | 0, 1 |
| [M26 · 548](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L548) | 789 → 788 | 2002-02-28 | 1, 0 | 0, 1 |
| [M27 · 549](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L549) | 820 → 819 | 2002-03-31 | 1, 0 | 0, 1 |
| [M28 · 550](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L550) | 850 → 849 | 2002-04-30 | 1, 0 | 0, 1 |
| [M29 · 551](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L551) | 881 → 880 | 2002-05-31 | 1, 0 | 0, 1 |
| [M30 · 552](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L552) | 911 → 910 | 2002-06-30 | 1, 0 | 0, 1 |
| [M31 · 553](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L553) | 942 → 941 | 2002-07-31 | 1, 0 | 0, 1 |
| [M32 · 554](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L554) | 973 → 972 | 2002-08-31 | 1, 0 | 0, 1 |
| [M33 · 555](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L555) | 1003 → 1002 | 2002-09-30 | 1, 0 | 0, 1 |
| [M34 · 556](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L556) | 1034 → 1033 | 2002-10-31 | 1, 0 | 0, 1 |
| [M35 · 557](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L557) | 1064 → 1063 | 2002-11-30 | 1, 0 | 0, 1 |
| [M36 · 558](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L558) | 1095 → 1094 | 2002-12-31 | 1, 0 | 0, 1 |
| [M37 · 559](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L559) | 1126 → 1125 | 2003-01-31 | 1, 0 | 0, 1 |
| [M38 · 560](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L560) | 1154 → 1153 | 2003-02-28 | 1, 0 | 0, 1 |
| [M39 · 561](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L561) | 1185 → 1184 | 2003-03-31 | 1, 0 | 0, 1 |
| [M40 · 562](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L562) | 1215 → 1214 | 2003-04-30 | 1, 0 | 0, 1 |
| [M41 · 563](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L563) | 1246 → 1245 | 2003-05-31 | 1, 0 | 0, 1 |
| [M43 · 565](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L565) | 1307 → 1306 | 2003-07-31 | 1, 0 | 0, 1 |
| [M44 · 566](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L566) | 1338 → 1337 | 2003-08-31 | 1, 0 | 0, 1 |
| [M45 · 567](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L567) | 1368 → 1367 | 2003-09-30 | 1, 0 | 0, 1 |
| [M46 · 568](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L568) | 1399 → 1398 | 2003-10-31 | 1, 0 | 0, 1 |
| [M47 · 569](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L569) | 1429 → 1428 | 2003-11-30 | 1, 0 | 0, 1 |
| [M48 · 570](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L570) | 1460 → 1459 | 2003-12-31 | 1, 0 | 0, 1 |

## Reproduction locale

Prérequis de la campagne — Rust 1.100.1, Python 3.14.8, Icarus Verilog 13.0 avec `vvp`, Bash, `uv`, dépendances Cargo disponibles hors ligne. Le [pilote](campaign.py) récupère les artefacts des dépendances avec Cargo en mode release, puis compile les copies et les tests avec `rustc` sans optimisation, assertions de débogage et contrôles de débordement désactivés. Le banc de synchronisation ajoute [la sonde](../property/probe.rs) hors du dépôt et l’exclut des 38 tests ordinaires. Les mutations G1 et G2 réutilisent la bibliothèque de référence. Aucun changement de TxHDL, de dépendance du projet ou de configuration réseau. Les trames restent en simulation.

Depuis la racine du dépôt, sur la révision indiquée, le [script](replay.sh) conserve les journaux dans un nouveau répertoire de travail. Il compare le [tableau calculé](results.csv) et les [traces](traces.txt) à la référence. Un écart après une correction nécessite une revue des différences avant toute mise à jour des résultats.

```sh
d="$PWD/docs/reports/audit-20261230/mutation"
work=$(mktemp -d)
uv venv --python /usr/bin/python3 "$work/env"
uv pip install --python "$work/env/bin/python" hypothesis==6.179.0 sortedcontainers==2.4.0
export PYTHON="$work/env/bin/python"
JOBS=5 bash "$d/replay.sh" "$work/run"
```

La commande `bash "$d/replay.sh" "$work/run" --recheck` rejoue les contrôles supplémentaires et les simulations avec les exécutables déjà construits. Elle réutilise le résultat des suites Rust. Les lignes `PROPERTY FAIL` indiquent le jour de la limite depuis le 1ᵉʳ janvier 2000, le décalage en secondes, le vote et les valeurs LI constatée et attendue. Les lignes `DIFF` donnent la date civile de la limite. Les lignes `OPEN` et `CLOSE` donnent les 24 échantillons successifs. Les lignes `RTL` expriment la limite en secondes NTP sur 32 bits.

## Suites proposées

1. **P0 · U01** — intégrer le contrôle indépendant des quatre destinations à la qualification locale.
2. **P1 · D02/U03** — conserver la matrice du calendrier et la traversée de minuit avec état continu. Définir la latence admise à l’ouverture et contrôler la valeur capturée dans une réponse.
3. **P1 · U03** — étendre la prochaine campagne à d’autres familles fonctionnelles. Publier chaque dénominateur séparément. Le lot actuel ne laisse aucun survivant inexpliqué.
