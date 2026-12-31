# Glaucide FPGA Stratum 2 — modèle de menaces du 30 décembre 2026

## Executive summary

**Maintenir la qualification sur LAN et différer l’ouverture Internet.** Sur les deux périmètres, la priorité est de vérifier que le profil généré correspond à la demande et que chaque réponse publie un temps cohérent. Pour un service public, deux risques augmentent particulièrement — le volume de réponses dirigées vers des tiers et la contention qui dégrade le service horaire. La signature des réponses aux clients ne garantit ni la qualité des amonts ni l’exactitude de l’heure. Les [critères de qualification](../../feature-roadmap.md#décisions-avant-déploiement) restent ouverts.

## Scope and assumptions

- **Périmètre retenu.** Deux scénarios distincts, LAN actuel et futur service Internet, chacun avec clients en clair et signés. Les pratiques opérationnelles hors dépôt restent inconnues. Le mode mixte est une exigence.
- **Référence.** Profil scindé France sur Arty A7-100T à `73712ac`, avec table serveur, quatre amonts IPv4 et service IPv4/IPv6. Distinguer l’[image réseau du diagnostic SFD](../../status.md). Les outils hôtes et la génération interviennent dans la chaîne de livraison. Les bancs de simulation restent hors du FPGA.
- **Hypothèses.** Sur LAN, seuls des clients du réseau admis atteignent le service, sans présumer de leur fiabilité. Sur Internet, UDP/123 devient public. Dans les deux cas, on suppose que le poste de construction, JTAG et la télémétrie restent hors de l’exposition publique. Aucun filtrage externe, contrôle d’accès ou dispositif anti-usurpation n’est crédité sans preuve.
- **Limites.** Revue du dépôt et des résultats déjà produits. Aucun test réseau, interrogation de l’exporteur, accès aux clés, programmation ou audit physique. Les configurations réelles des opérateurs, du commutateur, des hôtes et les protections du silicium ne sont pas établies. La grille exprime des risques conditionnels, sans attester d’incident.
- **Questions ouvertes.** Quels réseaux et débits sont admis à la frontière ? Quels chemins et opérateurs les amonts partagent-ils ? Qui peut lire les sorties de construction ou charger la carte ? Quels seuils d’erreur horaire et de reprise seront contractuels ? Les réponses peuvent modifier les niveaux ci-dessous.

## System model

### Primary components

Le [chemin réseau](../../architecture.md#chaîne-de-données) relie MII, Ethernet, IP, UDP, client et serveur. Le [filtre, la sélection, le servo et le statut](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/client_sync.rs#L111) alimentent l’horloge et la réponse. Les [horloges du système et du PHY](../../architecture.md#horloges-et-contrats) imposent des passages entre domaines. Les [outils de génération](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen.rs#L143) et l’[exporteur de diagnostic](../../../tools/ntpperf/uart_exporter.py#L72) s’exécutent sur hôte.

### Data flows and trust boundaries

- **B1 · Clients → FPGA → clients.** Ethernet/MII, IPv4 ou IPv6 et UDP/123. [Le serveur mixte](../../server-cmac.md) valide le format et les extensions, exige une association et un tag valides pour la voie signée, conserve la voie en clair et applique un [quota partagé par compteur](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L571). Le trafic reste lisible sur le lien. Le quota ne garantit pas de plafond total des octets émis.
- **B2 · FPGA ↔ amonts.** Sondages IPv4 vers UDP/123, port source dynamique. Le client contrôle [l’association](../../../rtl/src/ntp_client32.rs#L733) et [l’origine de la réponse](../../../rtl/src/ntp_client32.rs#L1202). Les [amonts France](../../../rtl/src/config.rs#L239) ne bénéficient pas de la table d’authentification des clients du serveur. Aucun chiffrement de ce trafic n’est présumé.
- **B3 · Voisinage et PHY → FPGA.** MII et liaison locale MDIO pour le PHY, ARP, NDP et ICMP sur Ethernet. [ARP](../../../rtl/src/arp32.rs#L191) et [NDP](../../../rtl/src/icmpv6_32.rs#L178) conditionnent l’apprentissage des réponses. Le voisinage n’est pas authentifié. La politique de débit NTP ne couvre pas automatiquement les échos.
- **B4 · Discipline → serveur → émission.** Transferts matériels internes de statut, d’époque et d’horodatage, puis confirmation SFD. La confiance repose sur la cohérence temporelle entre voies et sur [l’arbitrage par trame](../../../rtl/src/ip_arb32.rs#L81). Cette frontière interne concerne l’intégrité des données. Elle n’ajoute pas d’interface réseau.
- **B5 · Opérateur et dépendances → générateur → Vivado → carte.** Fichier de clés, arguments et configuration Rust, puis Verilog, checkpoints, bitstream et chargement [USB/JTAG](../../bringup.md). [Validation de la table](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen.rs#L39) et [révision TxHDL épinglée](../../../tools/setup.sh#L5). Les permissions et le chiffrement des fichiers, leur conservation et l’autorisation de programmer restent à vérifier.
- **B6 · Carte de diagnostic → hôte → collecteur.** Rapports [UART](../../bringup-debug.md) vers le port série ou l’entrée standard, puis HTTP GET sur `/metrics`. [L’exporteur](../../../tools/ntpperf/uart_exporter.py#L75) écoute par défaut en local, sans authentification ni TLS intégrés. L’accès réel dépend de l’hôte. Aucun canal de commande du FPGA par cette route n’est identifié.

#### Diagram

```mermaid
flowchart LR
  subgraph Net["Réseaux"]
    C["Clients"]
    A["Amonts"]
    V["Voisins"]
  end
  subgraph Card["Arty"]
    N["Réseau et serveur"]
    D["Client et discipline"]
    U["Diagnostic"]
  end
  subgraph Ops["Hôtes"]
    G["Génération privée"]
    E["Exporteur"]
    M["Collecteur"]
  end
  C -->|Requêtes| N
  N -->|Réponses| C
  V -->|ARP NDP ICMP| N
  N -->|Sondages| A
  A -->|Échantillons| N
  N -->|Mesures| D
  D -->|Heure et statut| N
  G -->|JTAG| N
  N -->|Compteurs| U
  U -->|UART| E
  E -->|HTTP| M
```

## Assets and security objectives

| Asset | Why it matters | Security objective (C/I/A) |
|---|---|---|
| Temps, strate, LI, T2/T3 et état du servo | Les clients décident s’ils peuvent employer l’heure annoncée. | I, A |
| Réponses, capacité TX, progression des sondages et caches | Une même voie physique dessert les flux et les tiers peuvent subir le trafic de sortie. | A, I |
| Associations et clés, Verilog, checkpoints et bitstreams | Ces éléments déterminent le service signé et les secrets à protéger. | C, I |
| Sources, outils, profils et verdict de livraison | Le comportement matériel dépend de l’image chargée. | I, A |
| Mesures, journaux et état de session | Le diagnostic guide les décisions de reprise. | I, A, C pour les données internes |

C désigne la confidentialité, I l’intégrité et A la disponibilité.

## Attacker model

### Capabilities

Un client joignable peut utiliser la voie en clair. Un client provisionné peut utiliser sa propre association. Un équipement présent sur le même lien peut interagir avec le voisinage. Une source de temps défaillante ou un chemin perturbé peut affecter les échantillons. Un accès local distinct est nécessaire pour lire les artefacts privés ou intervenir dans la génération. Les erreurs d’exploitation sont incluses quand elles ont le même effet sur le service.

### Non-capabilities

Un client UDP ordinaire ne reçoit pas, par hypothèse, de privilèges sur le poste, le port série ou JTAG. L’ouverture d’UDP/123 ne rend pas ARP, MDIO ou l’exporteur accessibles depuis Internet. L’usurpation de source dépend du réseau. La maîtrise de plusieurs amonts, la possession de clés tierces et la modification physique de la carte ne sont pas supposées.

## Entry points and attack surfaces

| Surface | How reached | Trust boundary | Notes | Evidence (repo path / symbol) |
|---|---|---|---|---|
| Serveur mixte | UDP/123, IPv4 et IPv6 | B1 | Requêtes, extensions, associations et quota | [ntp_server32](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L426) |
| Client embarqué | Réponses aux sondages | B2 | Démultiplexage, association, sélection | [ntp_demux32](../../../rtl/src/ntp_demux32.rs#L13), [selection](../../../rtl/src/selection.rs#L79) |
| Voisinage et contrôle | Ethernet, ICMP, PHY | B3 | Apprentissage local, disponibilité et files communes | [arp32](../../../rtl/src/arp32.rs#L193), [enveloppe PHY](../../../rtl/hdl/arty_top_board_split32.v#L39) |
| État interne | Horloges, reset et confirmations | B4 | Statut, timestamps et contention | [top_split32](../../../rtl/src/top_split32.rs), [ip_arb32](../../../rtl/src/ip_arb32.rs#L117) |
| Génération | Sources verrouillées, CLI, fichiers et environnement de compilation | B5 | L’opérateur choisit le profil. Les tests emploient des données synthétiques. | [top_gen](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen.rs#L158), [config](../../../rtl/src/config.rs#L302) |
| Chargement | Fichiers locaux et JTAG | B5 | Le diagnostic et l’image réseau ont des procédures distinctes. | [build.tcl](../../../tools/vivado/build.tcl#L71), [bringup_debug.tcl](../../../tools/vivado/bringup_debug.tcl#L333) |
| Supervision | UART, entrée standard et HTTP | B6 | Service de lecture sur hôte | [uart_exporter](../../../tools/ntpperf/uart_exporter.py#L80) |

Les bridges de simulation et les scénarios de test sont des outils de développement. Une erreur de leur part peut fausser un verdict de qualification. Les [définitions historiques de workflows](../../../.github/workflows/ci.yml#L5) sont des entrées potentielles de construction côté dépôt. Leur état distant est inconnu. La qualification prévue ici est locale.

## Top abuse paths

1. **TM-001.** Paramétrage ambigu → génération d’un autre profil de clés → service signé attendu indisponible malgré la réussite de la génération.
2. **TM-002.** Source ou chemin commun défaillant → échantillons biaisés ou absents → dérive ou perte de synchronisation visible par les clients.
3. **TM-003.** Changement d’époque pendant une réponse → statut et dates incohérents → client susceptible de retenir une mesure invalide.
4. **TM-004.** Origine réseau non fiable → réponses vers un tiers ou excès de volume agrégé → consommation de capacité chez le tiers et sur le lien.
5. **TM-005.** Concurrence entre trames et sondages → attente après attribution de la voie → précision réduite ou progression retardée.
6. **TM-006.** Voisinage local incorrect ou périmé → association de passerelle inadaptée → amonts injoignables.
7. **TM-007.** Relevé ancien, incomplet ou consultable hors du périmètre prévu → diagnostic trompeur ou diffusion d’informations opérationnelles.
8. **TM-008.** Accès non autorisé à une sortie de génération → perte de confidentialité des associations → remplacement nécessaire des secrets concernés.
9. **TM-009.** Mauvaise provenance ou verdict incomplet → chargement d’une image non qualifiée → comportement différent de celui validé.

## Threat model table

Les paires se lisent **LAN / Internet**. Les niveaux de vraisemblance sont qualitatifs. Une simulation reproduit un comportement, sans mesurer la fréquence réelle des conditions qui le déclenchent.

| Threat ID | Threat source | Prerequisites | Threat action | Impact | Impacted assets | Existing controls (evidence) | Gaps | Recommended mitigations | Detection ideas | Likelihood | Impact severity | Priority |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| TM-001 | Exploitation, B5/B1 | Génération d’une table | Option ignorée | Profil signé incorrect | Associations | [Validation](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen.rs#L39) | [Deux ambiguïtés reproduites](rust.md#p0--valider-les-options-avant-de-générer) | Rejeter les conflits avant écriture et comparer à un manifeste indépendant | Vérifier profil, nombre d’associations et tests positifs et négatifs | Moyenne / moyenne, dépend de la commande | Élevée, image entière concernée | high / high |
| TM-002 | Amonts ou chemins, B2 | Échantillons affectés ou indisponibles | Dégrader la référence | Temps erroné ou indisponible | Horloge et clients | [Vote initial](../../../rtl/src/selection.rs#L79), contrôle d’origine | Indépendance non établie, vote sur éligibles après acquisition | Documenter les domaines de panne, tester perte et retour de majorité, comparer à une référence indépendante | Suivre écart externe, pairs éligibles, LI et durée de maintien | Moyenne / moyenne, mêmes amonts | Élevée, erreur potentiellement commune | high / high |
| TM-003 | Transition de temps, B4/B1 | Réponse en cours lors d’un saut | Publier des états incompatibles | Mesure horaire invalide | T2, T3, LI et strate | [Statut](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/sync_state.rs#L125) | [Cas reproduit en simulation](../rust-review-20261222/second-pass.md) | Garantir une époque cohérente ou invalider la réponse et son état entrelacé | Comparer les neuf phases LI et compter les réponses invalidées lors des sauts | Moyenne / moyenne, fenêtre liée aux transitions | Élevée, statut potentiellement crédible | high / high |
| TM-004 | Clients, B1 | Service joignable, usurpation possible pour la réflexion | Produire des réponses non souhaitées | Trafic vers des tiers et saturation | Lien et tiers | [Compteurs et KoD](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L571) | Aucune borne globale démontrée incluant admissions probabilistes et KoD | Définir un budget total, vérifier filtrage d’entrée et comptabilité en octets sur le fil | Suivre octets RX/TX, KoD, refus et sorties par famille | Faible / élevée, population publique ouverte | Élevée, capacité et tiers exposés | medium / high |
| TM-005 | Trafic concurrent, B1/B3/B4 | Voie partagée occupée | Retarder le service | Décalage de T3 et attentes | Précision et disponibilité | [Alternance](../../../rtl/src/ip_arb32.rs#L95) | [Retard mesuré](../tx-wait-20261222/README.md), borne non établie | Vérifier équité, réservation bornée et traitement de la trame déjà engagée | Suivre T3 − SFD, attente avant et après commit, pertes et progrès par source | Moyenne / élevée, concurrence moins maîtrisée en public | Moyenne / élevée selon durée et population touchée | medium / high |
| TM-006 | Voisin ou panne locale, B3 | Présence sur lien ou changement de MAC | Perturber la résolution | Perte de route amont | Cache et disponibilité | [ARP sollicité](../../../rtl/src/arp32.rs#L193), [NDP](../../../rtl/src/icmpv6_32.rs#L178) | [Renouvellement à qualifier](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L453) | Tester invalidation, renouvellement et récupération sous changement de passerelle | Alerter sur durée de résolution et perte simultanée des pairs | Moyenne / moyenne, condition locale | Moyenne, interruption possible | medium / medium |
| TM-007 | Collecte ou lecteur, B6 | Rapport interrompu ou accès au port HTTP | Fausser la lecture ou exposer des mesures | Incident mal détecté | Diagnostic | [Âge UART](../../../tools/ntpperf/uart_exporter.py#L30) | [Sessions et troncature](../rust-review-20261222/third-pass.md), accès externes inconnus | Restreindre la collecte, rejeter les relevés incomplets, séparer les démarrages | Alerter sur âge, format, redémarrage et divergence avec le serveur | Moyenne / moyenne, même périmètre prévu | Moyenne, diagnostic affecté | medium / medium |
| TM-008 | Lecteur local, B5 | Droit de lecture sur artefacts privés | Consulter des données confidentielles | Renouvellement des clés | Clés et images | [Consignes de conservation](../../server-cmac.md#provisionnement) | Permissions et rotation non attestées | Isoler les sorties, contrôler les accès, tester révocation et régénération | Auditer les accès et contrôler l’inventaire sans journaliser les clés | Faible / faible sous hypothèse d’isolation, à confirmer | Moyenne en essais, élevée avec secrets réels | medium / medium |
| TM-009 | Chaîne de livraison, B5 | Intervention sur sources, outils ou image | Déployer un candidat différent du candidat testé | Validation invalidée | Configuration et matériel | [Révision fixée](../../../tools/setup.sh#L5), [verdict diagnostic](../../../tools/vivado/bringup_debug.tcl#L333) | [Le flux standard écrit avant le verdict](../../../tools/vivado/build.tcl#L71) | Associer empreintes, profil et verdict au même bitstream, bloquer la promotion en cas d’échec et tester le retour arrière | Comparer le manifeste avant chargement et conserver le journal de livraison | Faible / faible, opération locale contrôlée par hypothèse | Élevée, tous les services de la carte | medium / medium |

## Criticality calibration

- **critical** — impact systémique avéré avec exposition directe et sans confinement efficace. Exemples conditionnels, une image de production altérée distribuée à tout le parc ou la perte confirmée de toutes les clés de production avec utilisation en cours. Aucun scénario de ce niveau établi ici.
- **high** — intégrité horaire ou service global menacé de façon plausible. Exemples, réponse incohérente annoncée synchronisée ou flux public de réponses sans budget démontré.
- **medium** — précondition locale ou effet circonscrit. Exemples, changement de passerelle sans reprise ou rapport UART périmé.
- **low** — impact transitoire et immédiatement détecté sans modification du service. Exemples, perte isolée d’un relevé signalée ou rejet explicite d’un profil avant toute écriture.

La priorité de livraison tient aussi compte du calendrier. TM-005 reste P0 pour la précision sur LAN. Reclasser TM-008 et TM-009 en **high** si des secrets réels ou des images destinées au public sont accessibles hors du périmètre contrôlé. Revoir TM-007 si la supervision est exposée. Un classement Internet ne vaut pas autorisation d’ouverture.

## Focus paths for security review

| Path | Why it matters | Related Threat IDs |
|---|---|---|
| [rtl/src/bin/top_gen.rs](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen.rs#L158) | La ligne de commande détermine le profil et l’inclusion de la table. | TM-001, TM-008 |
| [rtl/src/config.rs](../../../rtl/src/config.rs#L239) | La configuration lie chaque amont au profil réellement compilé. | TM-001, TM-002 |
| [rtl/src/client_sync.rs](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/client_sync.rs#L111) | La sélection alimente séparément le servo et le statut. | TM-002, TM-003 |
| [rtl/src/ntp_server32.rs](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L570) | La décision d’admission et la construction de la réponse déterminent le volume et le statut annoncés. | TM-003, TM-004 |
| [rtl/src/ip_arb32.rs](../../../rtl/src/ip_arb32.rs#L42) | L’ordre des attributions influence l’attente non préemptible. | TM-005 |
| [rtl/src/top_split32.rs](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L453) | L’intégration décide de la gestion des voisins et de la configuration du limiteur. | TM-004, TM-006 |
| [tools/ntpperf/uart_exporter.py](../../../tools/ntpperf/uart_exporter.py#L72) | La collecte associe les mesures du diagnostic au service HTTP de l’hôte. | TM-007 |
| [tools/vivado/](../../../tools/vivado/) | Les deux flux écrivent les artefacts et contrôlent le timing dans un ordre différent. | TM-008, TM-009 |

**Contrôle de couverture.** Les six frontières B1 à B6 et les entrées recensées figurent dans les scénarios. La construction, les tests, le service sur carte et la supervision sont séparés. Les deux périmètres et le mode mixte sont confirmés. Les hypothèses d’exploitation restent à valider avant la [qualification indépendante](../../COMPLETION.md).
