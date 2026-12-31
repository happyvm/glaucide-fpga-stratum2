# Maturité de Glaucide au 30 décembre 2026

## Synthèse

**15/36, soit 1,67/4** sur la grille adaptée de `code-maturity-assessor` (Trail of Bits, neuf axes). Glaucide est un prototype NTP stratum 2 sur Arty A7-100T. Trois points forts ressortent de la révision `73712ac` — calculs à largeur explicite, comparaison entre plusieurs modèles et traçabilité des mesures jusqu’aux broches MII. Les trois faiblesses prioritaires sont la sélection ambiguë du profil, la cohérence du temps publié lors des transitions et la difficulté de contrôler les grands outils de simulation.

**Décision proposée** — poursuivre la qualification sur LAN. Avant d’élargir le service, traiter les obstacles P0 de la [roadmap](../../feature-roadmap.md#décisions-avant-déploiement). Examiner séparément le [risque Internet](glaucide-fpga-stratum2-threat-model.md). Le score décrit les preuves disponibles et ne mesure ni un pourcentage d’achèvement ni la probabilité d’un incident.

## Méthode et périmètre

La grille d’origine concerne les contrats intelligents. Les axes « décentralisation » et « ordre des transactions » deviennent ici indépendance des sources et contrôle de l’image, puis ordre des événements temporels et des trames. Les mécanismes financiers n’entrent pas dans l’évaluation. Chaque axe reçoit le même poids, de 0 (absent) à 4 (fort), avec 1 (faible), 2 (intermédiaire) et 3 (satisfaisant). Un critère faible avéré plafonne l’axe à 1. Les pratiques hors dépôt sont inconnues selon le cadrage retenu. Elles ne donnent aucun crédit supplémentaire et leur absence réelle ne peut être déduite du dépôt.

La lecture porte sur le profil scindé France, les outils de génération et de diagnostic, les tests et les rapports locaux. Les [résultats antérieurs](README.md#portée-de-la-vérification) sont réutilisés. La mesure de complexité est nouvelle. Aucun essai physique, accès à l’exporteur actif ou nouveau routage.

La [mesure LLVM ultérieure](coverage.md) quantifie les lignes et issues de branche des 996 tests. Le [dossier TX](audit-context/DOSSIER.md) précise les contrats entre huit fonctions. Les notes ci-dessous restent celles de la revue initiale.

## Grille de maturité

| Axe | Note /4 | Preuve et limite déterminante |
|---|---:|---|
| 1. Arithmétique | 2 | Arrondis et saturations documentés. Des cas de gigue et de vieillissement restent à aligner sur une référence. |
| 2. Journalisation et exploitation | 2 | Export des états et pertes disponible. La continuité après redémarrage reste ambiguë. |
| 3. Authentification et accès | 1 | Le mode mixte est intentionnel. La configuration effective des clés peut diverger de la demande. |
| 4. Gestion de la complexité | 1 | Deux boucles de simulation concentrent trop de décisions pour être vérifiées isolément. |
| 5. Indépendance et contrôle du déploiement | 2 | Quatre associations et vote de démarrage. Chemins indépendants et procédure de relève à démontrer. |
| 6. Documentation | 2 | Architecture et profils détaillés. Correspondance entre exigences, code et résultats incomplète. |
| 7. Ordre des événements | 1 | Les essais reproduisent des mélanges de statut et d’époque ainsi que des attentes TX. |
| 8. Opérations bas niveau | 2 | Accès partagés justifiés. Une précondition sur les indices repose encore sur les appelants. |
| 9. Tests et vérification | 2 | Tests nominaux, négatifs et preuves locales. La couverture des mutations reste partielle. Les branches Rust et les transitions RTL sont suivies séparément. |

## Analyse et progression attendue

1. **Arithmétique.** Le [filtre](../../../rtl/src/clock_filter.rs#L107) borne la différence avant élévation au carré. Le [statut](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L73) spécifie le passage à 16.16 et les saturations. Le [banc du servo](../../../rtl/tests/servo.rs#L38) varie les décalages. La [gigue du meilleur échantillon conservé](../rust-review-20261222/third-pass.md#1-la-gigue-du-premier-échantillon-peut-rester-à-zéro) demande une décision sur la date de recalcul. Figer la règle, documenter la demi-ère et vérifier les valeurs aux bornes dans les trois modèles.
2. **Journalisation.** L’[exporteur](../../../tools/ntpperf/uart_exporter.py#L30) expose l’âge du relevé, la synchronisation et des compteurs saturés. Des [rapports tronqués ou anciens](../rust-review-20261222/third-pass.md#6-limites-du-diagnostic-uart-et-des-mesures-sfd) peuvent rendre un diagnostic trompeur. Tester une nouvelle session au reset, la détection d’un rapport périmé et le déclenchement d’une alerte. Documenter qui vérifie la récupération et sur quelle référence.
3. **Accès.** La [lecture de la table](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen.rs#L39) contrôle les entrées, mais la [sélection du fichier](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen.rs#L180) peut ignorer une option. Le [contrôle de provisionnement](provision.py) reproduit deux ambiguïtés. Les [images contiennent les clés](../../server-cmac.md#provisionnement). Vérifier le profil effectif sans exposer de secret, distinguer droits de lecture, génération et programmation, puis démontrer révocation et rotation avec des clés de test.
4. **Complexité.** Les boucles de [ntpperf_bridge](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/ntpperf_bridge.rs#L875) et de [chrony_bridge](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/chrony_bridge.rs#L537) combinent progression du temps virtuel, traitement de trames et gestion des participants. Isoler d’abord la décision de progression et les sorties anticipées dans les outils hôtes. Vérifier les traces avant et après. Les [37 paires de déclarations de modules](rust.md#clippy) ont une justification possible liée aux horloges. Examiner les inclusions séparément.
5. **Indépendance.** Le [profil France](../../../rtl/src/config.rs#L239) et la [règle de démarrage](../../../rtl/src/selection.rs#L79) documentent la diversité logique. Après la première sélection, le vote porte sur les sources éligibles. Quatre adresses ne prouvent pas quatre chemins indépendants. La [SRAM est volatile](../../bringup.md#2-programmation-de-la-carte). Documenter les domaines de panne communs, le secours côté client et la restauration d’une image approuvée après coupure.
6. **Documentation.** Le [schéma des flux](../../architecture.md#chaîne-de-données), le [guide des variantes](../../user-guide.md#2-du-clone-à-outtop) et les [résultats par image](../../status.md#ce-qui-existe) rendent les expériences interprétables. Le [plan R01](../../COMPLETION.md#4-conformité-du-profil-rfc--97---100-) reste ouvert. Associer chaque exigence au profil, à la preuve et à un écart justifié ou résolu.
7. **Ordre.** L’[arbitre IP](../../../rtl/src/ip_arb32.rs#L42) départage les demandes présentes puis [garde la voie jusqu’au dernier mot](../../../rtl/src/ip_arb32.rs#L117). Le [rejeu TX](../tx-wait-20261222/README.md#attente-avant-le-commit) montre le coût d’une attribution antérieure. Le [statut à la décision](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L590) et [T3](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L693) peuvent appartenir à deux époques lors d’un [saut simulé](../rust-review-20261222/second-pass.md#1-une-réponse-de-strate-2-peut-mélanger-deux-bases-de-temps). Vérifier séparément cohérence de la réponse, progression des sources et erreur T3 au SFD.
8. **Bas niveau.** Le [partage mémoire Chrony](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/chrony_bridge.rs#L417) suppose un indice inférieur à 512. Les indices constatés restent entre 0 et 6. Son [équivalent ntpperf](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/ntpperf_bridge.rs#L491) impose déjà la borne. Introduire le garde avant l’arithmétique de pointeur puis vérifier la limite en release. Distinguer ce point préventif de la panique déjà reproduite du [décodeur de sortie](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/chrony_bridge.rs#L333).
9. **Vérification.** Les [996 succès Rust, 208 Python et preuves partielles](README.md#portée-de-la-vérification) incluent des essais multihorloges. Le [générateur de trames](../../../rtl/tests/security_robustness.rs#L382) complète les cas dirigés. Deux [mutations du profil](rust.md#p0--vérifier-les-destinations-indépendamment-du-générateur) illustrent les limites d’attentes dérivées du résultat lui-même. Intégrer le [témoin indépendant](fr_profile.py) aux contrôles locaux, puis inventorier les branches et transitions non couvertes. Les reproductions expérimentales et les erreurs Clippy restent distinctes du décompte des tests de référence.

### Mesure de complexité Rust

Analyse locale de 87 fichiers suivis sous `rtl/src` avec `syn` 2.0.119, avant expansion des macros. Sur 344 fonctions libres et méthodes d’implémentation, 17 ont un indice supérieur ou égal à 11. Approximation syntaxique de la complexité cyclomatique par fonction, calculée comme 1 plus un point par `if`, `for`, `while`, `?`, `&&`, `||` et par branche de `match` au-delà de la première. Profondeur maximale des `if`, boucles et `match` imbriqués. Les lignes incluent signature, commentaires et lignes vides.

| Fonction | Lignes | Indice | Profondeur |
|---|---:|---:|---:|
| [ntpperf_bridge, run](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/ntpperf_bridge.rs#L875) | 711 | 106 | 10 |
| [chrony_bridge, run](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/chrony_bridge.rs#L537) | 400 | 59 | 8 |
| [top_gen, main](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen.rs#L158) | 93 | 14 | 4 |
| [ntp_server32, run](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L363) | 645 | 14 | 2 |
| [ntp_client32, run](../../../rtl/src/ntp_client32.rs#L410) | 1 000 | 12 | 2 |
| [selection, run](../../../rtl/src/selection.rs#L456) | 848 | 2 | 2 |

La dernière ligne illustre la limite de la mesure. Les multiplexeurs, opérations sur `Bit` et transitions dans les macros TxHDL échappent à ce comptage. Le [chemin de discipline](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/client_sync.rs#L111) comporte au moins quatre étapes logiques depuis l’entrée du filtre jusqu’au servo ou au statut, en passant par sélection et duplication. Les sorties suivent ensuite des chemins séparés. Compléter l’analyse par les transitions couvertes et la cohérence entre ces sorties. L’indice Rust ne prédit ni le chemin critique ni les ressources FPGA.

## Plan d’amélioration

Ordres de grandeur proposés pour un premier lot par une personne, hors attente machine, campagnes d’endurance et requalification physique. Les horizons sont indicatifs.

| Priorité | Effort estimé | Livrable et effet attendu |
|---|---|---|
| P0, immédiat | 2 à 4 jours | Validation typée des options, contrôle indépendant du profil et manifeste de génération pour détecter les divergences avant livraison. |
| P0, immédiat | 5 à 10 jours | Cas minimaux de changement d’époque et de contention, vérification de la cohérence et première borne de service. Conserver les deux problèmes séparés. |
| P1, horizon 1 à 2 mois | 3 à 6 jours | Scinder la gestion du temps des bridges, contrôler les bornes, rejouer les traces et Clippy. |
| P1, horizon 1 à 2 mois | 4 à 8 jours | Exercice local de restauration et de rotation avec données de test, alerte sur état obsolète et vérification du profil restauré. |
| P2, horizon 2 à 4 mois | 5 à 10 jours | Automatiser les inventaires de couverture et les rapports de dérive des exigences. La conformité obligatoire R01/R02 reste P0. |
