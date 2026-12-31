# Bancs, hypothèses et garanties

Ce relevé complète [les propriétés Rust](properties.csv). Les numéros de
ligne de ce CSV permettent d’ouvrir les conditions exactes depuis la racine
du dépôt. Les bancs cités ici portent sur des variantes ou des moniteurs
distincts. Leurs effectifs ne se cumulent pas avec les 620 `check!`.

## Réservation et prédiction du SFD

Les [cinq modules de routage](../tx-latency-20261230/proof/README.md) conservent 51 assertions Rust et en reçoivent 75 dans les moniteurs. Les 126 assertions sont vérifiées par induction. Les 53 témoins incluent quatre fenêtres longues. Le [contrat du prédicteur](../tx-latency-20261230/clock/README.md) ajoute sept assertions à celle du RTL et vérifie six témoins. Sa modélisation admet zéro ou un front observable de TX par cycle réseau, un reset commun et des corps de trame de 60 à 1 514 octets. L'échéance réelle du dernier mot FCS d'une sonde en concurrence reste une hypothèse à vérifier séparément.

## Confirmation du SFD TX

Après la [prise au lancement](../tx-launch-20261230/README.md), les moniteurs du [MAC](../tx-launch-20261230/mac/README.md) et du [magasin](../tx-launch-20261230/store/README.md) donnent respectivement 31 et 26 assertions par PDR. Les deux inductions de fin de trame en vérifient 78 et 82. Les périmètres se recouvrent. Ces totaux ne s’additionnent pas au catalogue Rust.

Les [moniteurs de X02](../xleave-20261230/README.md#continuité-de-la-fin-de-trame) comptent 72 assertions sur la fin d’émission, quatre de plus avec alimentation continue, 19 sur la capture et 15 sur la traversée du retour. Ils sont extérieurs au catalogue Rust. L’assertion du pont sur la tête de file est déjà comptée. Les trois preuves sont locales. Le banc MII suit séparément la provenance du cookie à travers les RAM.

## Contrats entre producteurs et consommateurs

Le [contrôle lexical](../../../tools/formal/contracts.py) donne **0 erreur,
18 avertissements**. Parmi les 48 `assume!`, 41 ont une assertion homonyme
dans une autre unité, 7 reposent sur la [liste d’environnement](../../../tools/formal/environment_assumptions.txt).
La colonne `external_checks` énumère **toutes** les correspondances externes.
Le producteur doit encore être identifié sur le bon port et dans la bonne
configuration. Sept hypothèses ont aussi une correspondance interne, dix
libellés sont utilisés pour des conditions différentes dans une même unité
et l’entrée de longueur maximale côté FCS a un garant externe.

| Hypothèses Rust | Cas | Garants possibles et obligations de composition |
|---|---:|---|
| Forme `FrameWord32` | 29 | [Pack32](../../../rtl/src/stream32.rs#L75), [PrefixStrip32](../../../rtl/src/prefix32.rs#L106), [IpClass32](../../../rtl/src/ip_rx32.rs#L299) et les deux émetteurs IP fournissent certaines garanties. Vérifier `keep` contigu non vide (10), fin partielle (10) et `err` avec `last` (9) à chaque frontière. Une correspondance sur le chemin RX ne justifie pas à elle seule une entrée TX. |
| Longueur et erreur MII | 5 | [MII RX](../../../rtl/src/mii_rx.rs#L190), [ingress](../../../rtl/src/rx_path.rs#L119), [egress](../../../rtl/src/native_transport32.rs#L119) puis [FCS](../../../rtl/src/fcs32.rs#L80). Vérifier que la conversion en mots conserve la limite de 1 518 octets et la position d’erreur. |
| SFD, validation et crédits | 3 | L’[entrée](../../../rtl/src/rx_path.rs#L175) garantit SFD préalable et place libre à la validation. La [sortie](../../../rtl/src/native_transport32.rs#L145) garantit le retour d’un crédit. Prouver l’initialisation et la conservation des crédits à travers les deux sens du CDC. |
| Sommation UDP | 3 | Les [trois contrôles UDP](../../../rtl/src/udp_rx32.rs#L148) correspondent aux [entrées du checksum](../../../rtl/src/csum32.rs#L104). Rejouer v4 et v6, y compris les pseudo-en-têtes et le dernier mot partiel. |
| Correction nulle hors impulsion | 1 | Le [récepteur masqué](../../../rtl/src/split_clock.rs#L459) fournit l’[hypothèse d’horloge](../../../rtl/src/clock.rs#L260). Vérifier le paramétrage du profil scindé avec [check_prepared_step.py](../../../tools/formal/check_prepared_step.py) et sa mutation qui conserve la correction. |
| Environnement | 7 | Cinq contraintes `err` avec `last` pour ARP et les quatre entrées de [TxArb32](../../../rtl/src/tx_arb32.rs#L84), maintien du mot jusqu’à acceptation pour [NtpDemux32](../../../rtl/src/ntp_demux32.rs#L80), entrée 0, 1 ou 2 du [test d’outillage](../../../rtl/src/formal_smoke.rs#L21). Le dernier cas est extérieur au serveur. |

Le [banc TX](../../../tools/formal/prove.sh) injecte aussi [deux hypothèses
et un témoin](../../../tools/formal/tx_path_reset.vh). Les deux domaines
doivent observer le reset avant libération. Une fois libéré, le reset
reste inactif. La mémoire de [TxWords32Formal](../../../rtl/src/tx_words32.rs#L164)
contient 16 mots contre 1 024 en production. La [variante PHY](../../../rtl/src/bin/formal_gen.rs#L66)
raccourcit les délais. Ces restrictions ne figurent pas dans les 48 macros Rust.

## Induction des unités de discipline du 30 décembre

Le [pilote](../../../tools/formal/prove.sh) ajoute les invariants au seul artefact de preuve. Les dix assertions du [filtre](../../../tools/formal/clock_filter_invariants.vh), celle du [servo](../../../tools/formal/servo_invariants.vh) et les sept de la [sélection](../../../tools/formal/selection_invariants.vh) sont des obligations de preuve. Les compteurs de macros Rust ne les incluent pas. Le profil de sélection `FORMAL_STATIC_PEER_IDS=1` ajoute deux hypothèses. Les 128 bits d’identifiants et le nombre d’amonts actifs sont symboliques et constants, comme dans [ClientSync](../../../rtl/src/client_sync.rs). La preuve de sélection ne couvre pas une reconfiguration en vol. [Résultats initiaux](../upstream-step-20261230/README.md#renforcement-de-linduction) et [rejeu du lot F02](../refid-20261230/README.md#preuves).

## Résolution des voisins du 30 décembre

Le [lot D02](../discipline-20261230/README.md) lie au servo scindé onze assertions supplémentaires. L’induction à profondeur cinq couvre ces contrôles et les 37 assertions internes. La notification de seconde intercalaire passe par PDR avec sept assertions externes et un témoin de réception pendant un calcul. Deux contrôles SAT vérifient les pertes sur deux états successifs du client et du filtre. La traversée physique des horloges reste à qualifier.

Le [lot N02](../neighbor-20261230/proof/README.md) utilise les 45 assertions d’ARP et 17 de NDP sur les unités à 100 MHz. Le contrôle complémentaire à 50 MHz interroge six propriétés composites et 17 témoins des deux caches extraits du profil scindé. Six mutations confirment la sensibilité aux erreurs d’âge et d’actualisation. La disponibilité du voisin relève du banc MII.

## Horloges stoppables et FIFO du 30 décembre

Les [22 assertions du reset](../cdc-20261230/formal/README.md) sont injectées dans le Verilog de l’enveloppe. Les [onze assertions TX](../cdc-20261230/commit/README.md) et les [28 assertions RX](../cdc-20261230/rx/README.md) utilisent les modules extraits du profil français scindé avec resets inactifs en service. Les 61 assertions locales et les six égalités entre variantes du reset sont extérieures aux macros Rust. Les [scénarios de reprise](../cdc-20261230/README.md) testent le raccordement des domaines dans la simulation intégrée.

## Moniteurs des lots locaux du 30 décembre

| Banc | Périmètre et preuve de référence | Hypothèses et limites |
|---|---|---|
| [Anneau SFD](../audit-20261230/ring.v) | [Audit de 73712ac](../audit-20261230/README.md), induction sur [le récepteur](../../../rtl/hdl/arty_debug_sfd.v), deux compteurs et seize cases, témoin au pas 13. | Mot maintenu pendant trois fronts destination. Cadence du producteur, métastabilité et débit UART hors modèle. |
| [Publication LI](../roadmap-20261230/tagged.sby) | [Lot LI](../roadmap-20261230/README.md), 30 assertions par induction à profondeur 5 et cinq témoins à profondeur 24 sur chacune des deux variantes de [SyncState](../../../rtl/src/sync_state.rs). Retrait au pas 19. | Vote de la même sélection pendant la fenêtre calculée. Les dates relèvent des tests de calendrier. Rejouer séparément les variantes avec et sans époque. |
| [Un bit](../clock-step-20261230/README.md) et [deux bits](../double-step-20261230/README.md) | Huit assertions sur le serveur, puis 22 assertions et 15 témoins sur quatre blocs. | Ces versions pouvaient réutiliser une génération pendant l’attente. Utiliser les moniteurs du lot suivant sur le candidat courant. |
| [Compteur](../four-step-20261230/epoch_counter.sv) | [Quatre sauts](../four-step-20261230/README.md#preuves-locales), induction de huit assertions sur [EpochTime](../../../rtl/src/split_clock.rs), cinq témoins. | Pas de réutilisation d’une génération valide avant reset, épuisement persistant. Seuls trois témoins près des retenues libèrent l’état initial. |
| [FIFO RX](../four-step-20261230/epoch_rx.sv) | PDR, quatre assertions et trois témoins. [RxEgress32](../../../rtl/src/native_transport32.rs) capture la génération au SFD puis la restitue pour une case arbitraire parmi seize. | Deux `assume` supplémentaires imposent SFD avant validation et place disponible. Attente en sortie libre. |
| [Statut](../four-step-20261230/epoch_status.sv) | PDR, huit assertions et neuf témoins. Compteur de garde, conservation du bit 5, masquage des statuts périmés et alignement des trois étages de publication dans [SyncState](../../../rtl/src/sync_state.rs) et [split_clock](../../../rtl/src/split_clock.rs). | Entrée réseau libre. Le [pilote](../four-step-20261230/epoch.sh) détecte la sélection de 494 ou 509 bits. L’ancien résultat sur 494 bits ne couvre pas la comparaison complète des 16 bits. |
| [Serveur](../four-step-20261230/epoch_monitor.sv) | PDR, treize assertions et treize témoins. [NtpServer32Of](../../../rtl/src/ntp_server32.rs) refuse une requête périmée, annule au dernier mot et protège le cache. | Le [modèle](../four-step-20261230/epoch.sby) libère notamment admission, verdicts de données et fin des calculs. Le moniteur ne démontre ni l’algorithme du limiteur ni les calculs d’authentification. |
| [Provenance amont](../upstream-step-20261230/check.py) | Cinq contrôles sur les modules générés du client, du filtre, de la sélection, du servo et du statut. Vérifier les écritures T1/T4, l’admission selon la génération, le rafraîchissement du filtre à T4 inchangé et le rejet d’une génération périmée ou épuisée. | États initiaux et entrées arbitraires. SAT sur deux instants pour le client, le filtre et la sélection, un pour le servo et le statut. Les cinq mutations réduisent les comparaisons à un bit. Les files entre blocs restent à composer. |

Les quatre moniteurs du [lot quatre sauts](../four-step-20261230/epoch.sh)
retirent les blocs `FORMAL` avant d’ajouter leurs propres assertions.
Sur le [candidat avec garde](../tx-guard-20261230/README.md), leurs 33 assertions, 30 témoins et [onze mutations](../four-step-20261230/epoch_mutations.sh)
concernent ces moniteurs. Le profil antérieur garde ses 27 assertions et 23 témoins. Un succès de ce banc ne vaut pas exécution
des assertions embarquées dans les quatre unités.

La [preuve locale de l’échéance LI](../tx-guard-20261230/proof/deadline.sv) porte sur le contrôleur extrait, avec un canal prêt et des entrées libres. L’induction de profondeur quatre vérifie douze assertions, dont quatre invariants de correspondance avec l’historique des ports. Les sept témoins sont atteints et les [sept mutations](../tx-guard-20261230/proof/mutate.py) sont détectées sur les sorties. Le [rejeu MII](../tx-guard-20261230/README.md) vérifie séparément le calendrier et les traversées.

## Bancs spécialisés à reprendre sur les modules générés

| Banc et référence | Ce qui est comparé | Conditions à conserver |
|---|---|---|
| [arty_channel.sh](../../../tools/formal/arty_channel.sh), [quatre sauts](../four-step-20261230/README.md#preuves-locales) | Canal standard à deux places et [référence TxHDL](../../../rtl/hdl/tests/txhdl_channel_ref.v), induction sur chaque largeur émise. | Données, reset et blocages libres. Réextraire les largeurs de chaque candidat, y compris si le code du canal reste identique. |
| [arty_event_channel.sh](../../../tools/formal/arty_event_channel.sh), [19 décembre](../channel-metadata-20261219/README.md) | [File événementielle](../../../rtl/hdl/arty_event_channel.v) à une place, induction contre une case enregistrée. | Les quatre largeurs du 19 décembre décrivent ce profil. Reprendre toutes les instances courantes. |
| [arty_metadata_chain.sh](../../../tools/formal/arty_metadata_chain.sh), [quatre sauts](../four-step-20261230/README.md#preuves-locales) | Trois assertions PDR sur `ready`, `valid` et les données de la [file fusionnée](../../../rtl/hdl/arty_metadata_chain.v) comparée à deux files successives. | Deux bits de données indépendants. La généralisation suppose l’absence d’interaction entre bits. |
| [arty_metadata.py](../../../tools/formal/arty_metadata.py), [préfixe IPv6](../ipv6-prefix-chain-20261219/README.md) puis quatre sauts | SAT sur 32 paires d’[encodage et décodage](../../../rtl/src/bin/top_gen/metadata.rs), sortie vide et classes d’admission IPv6 avec destination arbitraire. | Domaines admis par les producteurs. La destination hors classe peut être remplacée. Vérifier les producteurs avec `CHECK_METADATA` et les files par les bancs séquentiels. |
| [event_cross.sh](../../../tools/formal/event_cross.sh), [confirmation TX](../cdc-events-20261219/README.md) | [Cinq assertions](../../../tools/formal/event_cross_harness.v), PDR sur l’ordre et la valeur de 140 bits, trois transactions au pas 59. | 100/50 MHz liés, reset initial des deux domaines et source stable jusqu’à acquittement. Attente de sortie arbitraire, aucune borne de délai. |
| [tx_cookie.sh](../../../tools/formal/tx_cookie.sh), [18 décembre](../../formal-report.md#checksum-ipv4-et-cookie-tx-18-décembre-2026) | Induction des tranches 16/32/16 bits sur mots acceptés, du cookie au commit et des tests de file pleine dans [TxWords32G](../../../rtl/src/tx_words32.rs). | Pointeurs libres. L’ordre après la traversée d’horloge demande le banc de confirmation. |
| [t3_filter_math.sh](../../../tools/formal/t3_filter_math.sh), [19 décembre](../t3-filter-ipv6-20261219/README.md) | T3 distinct contre la soustraction modulaire de référence et somme de dispersion du filtre contre une somme sur 64 bits. | Mode entrelacé, entrées T3/T2 libres. Rang inférieur à huit et bornes de dispersion sur le terme et l’accumulateur. Prouver aussi ces bornes dans le filtre. |
| [filter_client.sh](../../../tools/formal/filter_client.sh), [19 décembre](../t3-filter-ipv6-20261219/README.md) | Compression de dispersion et addition de l’âge, masque de sondage après RATE dans [le client](../../../rtl/src/ntp_client32.rs). | Bouclage des données hors adressage RAM, calcul du masque sur le cycle précédent hors reset. |
| [filter_restart.sh](../../../tools/formal/filter_restart.sh) | [Premier événement du filtre](../../../rtl/src/clock_filter.rs), génération et masque d’initialisation, remplacement de la joignabilité et des métadonnées. | Une transition depuis des registres et RAM arbitraires, détection de boucle libre. La réinitialisation par génération est nouvelle dans ce lot. |
| [selection_metadata.sh](../../../tools/formal/selection_metadata.sh), [18 décembre](../../formal-report.md#sélection-des-quatre-amonts-18-décembre-2026) | Induction du stockage et de la lecture de six champs sur 288 bits par ligne mise à jour. | Vérifie les adresses et données du candidat et du gagnant. Le BMC historique de 35 assertions à 20 cycles a dépassé 160 s. La sélection actuelle en contient 36. |
| [selected_stages.sh](../../../tools/formal/selected_stages.sh), [étages de sélection](../../formal-report.md#sélection-servo-et-redémarrage-du-filtre) | Induction de la [file](../../../rtl/hdl/arty_selected_channel.v), puis requêtes SAT sur les séquenceurs. Espacement minimal de 168 cycles et retour du servo au repos en 61 cycles au plus. | Décisions arithmétiques libres. Reprendre la largeur de 509 bits contre 494 auparavant. La disponibilité du lecteur ne prouve pas le calcul du servo. |

### Limites du catalogue

Le [catalogue par couche](../../formal.md#catalogue-des-propriétés-par-couche)
décrit les objectifs. Les sélecteurs du [tableau](targets.csv) renvoient
aux assertions effectivement écrites. Pour P02, traiter en premier les
écarts suivants.

- Le [serveur](../../../rtl/src/ntp_server32.rs#L800) contrôle notamment la
  disponibilité du hachage et de la lecture BRAM, la dépendance de RATE
  à la décision et la longueur de 48 ou 68 octets. Vérifier séparément
  l’état des seaux, les collisions, les fuites autorisées et le débit.
  Les clauses historiques « 48 octets » et « strate 2 » demandent une
  distinction selon le profil, le KoD, la strate de la source et le
  mode entrelacé.
- Le [client par défaut](../../../rtl/src/ntp_client32.rs#L256) est instancié
  avec `TAGGED=false`. Dans son assertion T1/T4, le terme `!tagged` suffit
  à rendre le prédicat vrai. Utiliser le [client étiqueté](../../../rtl/src/top_split32.rs#L82)
  pour cette obligation. Le même soin s’applique aux options des horloges,
  du [servo](../../../rtl/src/servo.rs#L495) et du [statut](../../../rtl/src/sync_state.rs#L323).
- Dans [Selection](../../../rtl/src/selection.rs#L1084), plusieurs assertions
  supposent `m_ne` dans leur antécédent. Établir l’existence d’un survivant
  à la sortie de l’intersection, puis les garanties arithmétiques du
  filtre, du choix et du servo. Ce préalable échappe au comptage des `assume!`.
- Vérifier l’intégrité des données et la composition des contrôles de flux,
  y compris checksum, CRC sur 32 bits, métadonnées, perte de verrouillage,
  reset et arrêt d’horloge MII. L’objectif de réponse de bout en bout
  demande une définition du trafic admis et des bornes d’attente. Les
  modèles qui permettent une contre-pression indéfinie ne permettent pas
  de conclure sur ce délai.

## Rejeu ciblé

Après génération locale de `formal_gen` et du profil scindé public décrit
dans le [rapport quatre sauts](../four-step-20261230/README.md#preuves-et-génération-du-bitstream),
les commandes suivantes illustrent le rejeu hors carte. Le relevé
d’inventaire lui-même ne lance aucune de ces procédures. Les pilotes
`t3_filter_math.sh` et `prove.sh` détectent la prise en charge de
`-unroll-limit` par la commande `read_verilog`. Le [rejeu du lot amont](../upstream-step-20261230/README.md)
documente les résultats sur le profil à sélection de 509 bits.

```sh
set -eu
work=$(mktemp -d)
export FORMAL_GENERATOR="$PWD/target/release/formal_gen"
export FORMAL_WORK_DIR="$work/proof"
rtl="$PWD/out/upstream-step-20261230/rtl/arty_top.v"
bash tools/formal/prove.sh ntp_client pdr 24
FORMAL_SOLVER=bitwuzla bash tools/formal/prove.sh ntp_server bmc 32
python3 docs/reports/upstream-step-20261230/check.py "$rtl" --mutations
bash tools/formal/selection_metadata.sh "$FORMAL_GENERATOR"
python3 tools/formal/check_prepared_step.py "$rtl"
python3 tools/formal/arty_metadata.py "$rtl"
for unit in arty_channel arty_event_channel filter_restart filter_client selected_stages tx_cookie t3_filter_math
do
    bash "tools/formal/$unit.sh" "$rtl"
done
bash tools/formal/arty_metadata_chain.sh "$rtl" "$work/chain"
bash tools/formal/event_cross.sh "$rtl" "$work/event"
sby --prefix "$work/ring" docs/reports/audit-20261230/ring.sby
```

Pour les autres sélecteurs, reprendre les champs `mode_b9d9c52`, `depth` et
`solver` du [CSV](targets.csv) lorsqu’ils existent. Rejouer séparément les
[tâches LI](../roadmap-20261230/README.md) et les [neuf tâches de génération](../four-step-20261230/epoch.sh),
puis leurs mutations. Conserver les verdicts, témoins, versions d’outils et
empreintes avec le RTL utilisé. Un délai dépassé, un résultat inconnu et
un témoin inaccessible restent à expliquer.
