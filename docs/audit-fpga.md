# Audit FPGA du cœur NTP 32 bits à trois horloges

Analyse du 14 décembre 2026 sur la branche `opt/limiter-timing`, révision `178f20b`.
Cible Arty A7-100T, `xc7a100tcsg324-1`. Variante avec client générée par
`top_gen --with-client --native32 --split-clocks`. Les résultats concernent cette
variante précise. Le RTL de production reste inchangé.

**Décision proposée** — Tester d'abord la largeur de la somme IPv4, puis celle
de l'incrément du compteur, chacune contre la référence. Ensuite traiter le
client NTP et supprimer une conversion de métadonnées IP → UDP. Le filtre et le
servo ont de la marge à 25 MHz. Les accélérer ne résoudrait aucun des deux
problèmes de fréquence observés.

## Ce qui limite la fréquence

[Placement de référence](reports/split32/physical_metrics.json) ·
[Registres critiques](reports/split32/critical_registers.json) ·
[Journal de routage](reports/split32/route.log) ·
[14 essais avec leurs chemins](reports/split32/audit_routes.csv)

| Domaine | Cible | Fmax estimée | Marge de période | Chemin déterminant |
|---|---:|---:|---:|---|
| Réseau | 50 MHz | 47,50 MHz | **−1,053 ns** | `v4p_chan.head_v → ipv4_rx.h_chan.tx_data[33]` |
| Temps et capture | 100 MHz | 100,90 MHz | **+0,089 ns** | `clock.step[64] → clock.acc[90]` |
| Filtre, sélection, servo | 25 MHz | 32,54 MHz | +9,269 ns | `selection.ia[0] → selection.dx[93]` |
| MII RX / TX | 25 MHz | 134,44 / 133,51 MHz | +32,562 / +32,510 ns | Logique interne RX / TX |

Le routage prend environ **17 ns sur 21** côté réseau et **7,8 ns sur 9,9**
côté temps. Réduire les distances, le nombre de connexions et la diffusion des
commandes compte autant que réduire la profondeur logique. Les marges ci-dessus
sont des différences de périodes calculées depuis les Fmax. Elles ne valent
pas un rapport temporel Vivado sur carte.

Sur six implémentations du même RTL `cef19dca`, la fréquence réseau va de
39,01 à 47,50 MHz et celle du temps de 90,24 à 110,52 MHz. Les options de
synthèse et d'empaquetage varient. Ce ne sont pas six tirages aléatoires
indépendants. Les autres chemins réseau observés passent par T3, la dispersion
du client, le checksum UDPv6 et le compteur Weyl. **Aucun des 14 essais,
toutes variantes confondues, n'atteint les trois cibles simultanément.**

Les [deux accumulateurs parallèles](research-network.md) avec un autre
mappage des retenues ont donné 49,70 MHz réseau mais 90,09 MHz temps.
L'essai de sélection tardive du saut a donné 49,40 et 73,56 MHz respectivement.
Éviter de réintroduire ces ensembles de changements tels quels ou d'additionner
les meilleurs résultats de placements différents.

## Mesures nouvelles sur le Verilog généré

[Script de preuve et de synthèse](reports/split32/audit_bounds.py) ·
[Résultats détaillés](reports/split32/audit_bounds.json)

| Bloc isolé et changement unique | LUT avant → après | Bascules avant → après | Profondeur maximale vers D |
|---|---:|---:|---:|
| Extraction IPv4, somme 32 → 20 bits | 181 → 164 | 456 → 444 | 8 → 7 LUT |
| Classification IPv4, test par complément | 257 → 253 | 56 → 56 | 7 → 7 LUT |
| Compteur, incrément préparé 96 → 38 bits | 371 → 371 | 169 → 167 | 55 CARRY4 dans les deux cas, profondeur non comparée |

Yosys 0.71+243, cible xc7, blocs isolés avec toutes leurs sorties visibles,
sans entrées/sorties physiques, buffers d'horloge ni multiplexeurs larges.
Les chaînes CARRY4 sont autorisées pour le compteur et désactivées pour les
deux autres comparaisons. Les profondeurs comptent les LUT successives jusqu'à
l'entrée D des bascules, hors CE, reset et routage. Le script ne modifie que
des copies temporaires du Verilog. Ces trois mesures ne sont ni additives
ni des estimations de gain en MHz.

1. **Somme IPv4.** Dans [PrefixStrip32](../rtl/src/prefix32.rs#L53),
   l'en-tête est publié dans l'ordre `{data, sum, complete, payload}`.
   Le bit 33 de cette sortie est donc `sum[31]`. Avec cinq mots de 32 bits,
   le maximum vaut 10 × 65 535 = 655 350, inférieur à 2²⁰. L'induction SAT
   confirme la borne sur le module généré, sous l'hypothèse que tout mot
   valide non final possède `keep = 1111`. Les blocages, interruptions du flux,
   données et fins tronquées sont libres. Le synthétiseur conserve une logique
   pour ce bit toujours nul sur les flux légaux.
2. **Incrément.** L'induction établit `p_inc[95:38] == 0` sans hypothèse sur
   les entrées de [l'horloge](../rtl/src/clock.rs#L248). Dans la netlist du
   cœur, les bits 39 à 95 sont déjà reliés au même signal, qui alimente 170
   broches. D'où la faible économie de bascules. La réduction peut simplifier
   le câblage des bits hauts. Le chemin de référence part toutefois de `step`.
3. **Checksum.** Pour [csum_ok](../rtl/src/csum.rs), la somme des deux moitiés
   de 16 bits vaut `0xffff` si elles sont complémentaires, ou `0x1fffe` si
   elles valent toutes deux `0xffff`. Le test `lo == !hi || acc == 0xffffffff`
   en notation Rust sur des entiers non signés est équivalent pour les 2³²
   entrées, vérifié par SAT sur le prédicat généré. Conserver le second cas
   dans la fonction générique. Cette identité concerne la vérification d'une
   somme reçue, pas le calcul du checksum à transmettre.

## Priorité 1 — Stabiliser les 50 et 100 MHz

### Premiers essais indépendants

| Ordre | Modification proposée | Risque à contrôler |
|---|---|---|
| F1 | Spécialiser `PrefixStrip32<20>` avec accumulateur 20 bits et extension par zéros à l'interface. Garder le reste identique pour isoler l'effet sur la route en échec. | Ne pas appliquer 20 bits au préfixe IPv6 de 40 octets. Vérifier les fins partielles et les blocages. |
| F2 | Réduire `p_inc` à 38 bits dans la variante pipeline. Conserver le calcul signé du trim avant réduction, l'initialisation nominale, l'extension par zéros et l'accumulateur 96 bits. | Tester clamp, dépassement d'ère, trim et saut simultanés. Garder le retard de correction actuel de deux cycles. |
| F3 | Dans [CommandReceive](../rtl/src/split_clock.rs#L277), enregistrer à chaque cycle rapide le saut reçu si `fire`, zéro sinon, y compris si la FIFO est vide. Utiliser cette donnée déjà masquée à la place du multiplexeur commandé par `step_en` devant l'additionneur de la variante split. | Garder l'impulsion séparée, son cycle exact et les sauts consécutifs. Le chemin générique accepte aujourd'hui un saut non nul sans impulsion. Ne pas modifier ce contrat. |
| F4 | Dans [le client](../rtl/src/ntp_client32.rs#L376), séparer l'adressage des pairs, la lecture des tables et les tests d'expiration. Prélever ensemble index, état, dates et heure de décision avant les soustractions de `SCAN`. La décision finale est déjà enregistrée. | Invalider une prélecture devenue obsolète après réception, changement de pair ou KoD. Vérifier priorité RX, délais, iburst et retour à zéro des compteurs. |
| F5 | Dans [la dispersion](../rtl/src/ntp_client32.rs#L605), remplacer l'arrondi sur 49 bits par `plo[47:32] + (plo[31:0] != 0)` sur **17 bits**, puis additionner `phi` et les précisions préenregistrées. Découper avant publication de `Sample` si nécessaire. | Comparer bit à bit à la formule initiale. Conserver l'association avec le pair et la stabilité si la sortie bloque. |
| F6 | Pour [T3](../rtl/src/ntp_server32.rs#L378) et T1, préadditionner la période fixe de [LatAdj](../rtl/src/clocked_helpers.rs) aux compensations IPv4/IPv6 quand `extra` est nul, puis sélectionner la valeur assez tôt. | Respecter le cycle de lecture du temps, le choix de famille et la borne T3 ≥ T2. Mesurer l'erreur SFD avant toute recalibration. |

### Chemins de repli selon les prochains rapports

| Piste | Action et condition de validation |
|---|---|
| F7 | Réduire `count` de 16 à 5 bits pour IPv4, ou compter les cinq positions sur 3 bits et décoder `keep` en fin de trame. Préserver la distinction entre en-tête incomplet, payload vide et dernier octet utile. |
| F8 | Dans [IpClass32](../rtl/src/ip_rx32.rs#L90), essayer le test par complément, puis séparer validation et publication si l'admission devient critique. Préserver le rejet sans fuite de métadonnée ou de payload. |
| F9 | Dans [UDP RX](../rtl/src/udp_rx32.rs#L100), accumuler séparément les adresses IPv6 pendant `PORTS` et `LENGTH`, puis distinguer somme et repliement dans `PREP`. Aligner la graine avec le premier mot accepté. UDP TX a déjà plusieurs étapes. |
| F10 | Dans [IPv4 TX](../rtl/src/ipv4_tx32.rs#L103), calculer le checksum pendant les deux premiers mots, car il n'est émis qu'au troisième. Figer les champs à l'acceptation et progresser sur les seuls transferts effectifs. |
| F11 | Si `rng_w` redevient limitant, comparer la chaîne de retenue actuelle à deux segments de 32 bits avec les deux résultats hauts préparés en parallèle. Conserver la séquence Weyl exacte et le nombre d'avances par décision. |
| F12 | Sur [l'additionneur 96 bits](../rtl/src/clock.rs), comparer le découpage actuel en blocs de 32 bits à des segments plus courts ou à une chaîne native avec Vivado. Garder la rétroaction à un tick par cycle. Un étage naïf dans cette boucle fausserait le temps. |
| F13 | Examiner `uq6_chan.head_v` (586 entrées), `i6m_chan.head_v` (457), `udp6_rx.native.core.st` (394 par bit) et `step_en` (255). Si le routage confirme la dispersion, rapprocher les consommateurs ou répliquer localement leurs commandes enregistrées. Ne pas répliquer le premier étage d'un synchroniseur. |
| F14 | Comparer les directives de placement et d'optimisation physique sur une netlist fixe. Le flot Vivado prévoit déjà `phys_opt_design`. Tester une zone de placement souple autour du compteur ou du couple préfixe/classification seulement si les chemins traversent des régions éloignées. Vérifier congestion et hold après chaque essai. |

## Priorité 2 — Réduire les ressources

[Inventaire de synthèse](reports/split32/input_manifest.json) ·
[Ventilation par canal et par horloge](reports/split32/audit_storage.json) ·
[Script de comptage](reports/split32/audit_storage.py)

Le cœur utilise **50 054 LUT** dont 48 246 logiques et 1 808 de mémoire
distribuée, **42 095 bascules**, 5 BRAM36, 12 DSP et 766 CARRY4 avant
empaquetage. Les cellules `SLICE_LUTX` du placement ne se comparent pas
directement aux LUT de synthèse.

| Domaine | Bascules totales | Dont données de files larges |
|---|---:|---:|
| Réseau | 30 547 | 14 666 |
| Discipline | 9 339 | 3 230 |
| Temps | 1 720 | 0 |
| RX / TX MII | 274 / 215 | 0 |
| Ensemble | 42 095 | **17 896 (42,5 %)** |

Comptage des sorties Q uniques nommées `head`, `h1`, `head_v` et `tail_v`
dans les canaux `*_chan`. Les 25 944 bascules internes et les 42 bascules des
deux canaux externes donnent 25 986 au total. La colonne de droite ne garde
que les signaux d'au moins 200 bits déclarés et compte les bits physiquement
présents. Les tailles ci-dessous sont des **coûts observés**, avec des
recouvrements possibles. En supprimer la totalité ferait perdre le stockage
et le découplage.

| Ordre | Cible et coût observé | Essai proposé |
|---|---|---|
| R1 | [Adaptations IP → UDP](../rtl/src/rx_layers32.rs) — IPv6 `ipv6_rx.u_chan → u6m_chan → udp6_rx.m_chan`, 770 + 770 + 772 FF. IPv4, 3 × 386 FF. Total 3 470 FF. | Fusionner `Desc4/6` puis `Meta4/6` en une conversion de `IpDesc32` vers `Meta` pour UDP. Commencer par retirer la file intermédiaire (1 156 FF brutes). Préserver la voie ICMP, le débit et une coupure enregistrée du signal ready. Mesurer l'occupation avant et après. |
| R2 | `n6m_chan` 772 FF, `s6m_chan` 770, `q6_chan` et `uq6_chan` 644 chacun. | Définir les champs indispensables par consommateur après le démultiplexage NTP. Reconstituer les constantes locales en sortie. Inspecter la netlist après optimisation, car certains bits sont déjà supprimés. |
| R3 | Canaux TxHDL à deux entrées avec données larges. | Mesurer le remplissage maximal et les blocages en cascade. Tester une entrée sur les liaisons à faible cadence ou une file de descripteurs avec index court. Garantir réservation, libération sur erreur, ordre et absence de réutilisation prématurée. Éviter les boucles combinatoires ready/valid. |
| R4 | `rx_path.data.mem` absorbe les 104 RAM64M, soit 416 LUT de mémoire distribuée. | Comparer la FIFO 512 × 38 à une mémoire bloc double horloge avec lecture synchrone, prélecture et crédit de sortie. Vérifier le mode de port, le nombre réel de blocs, les seuils vide/plein, les resets et l'association SFD/trame. |
| R5 | [Discipline](../rtl/src/client_sync.rs) — `st_chan` 812 FF, `sel_chan` 734, `smp_chan` et `sync.a_chan` 670 chacun, `ss_chan` 606. | Fusionner les copies de `Sample` ou `Selected` avec acquittement de chaque lecteur. Tester une donnée conservée jusqu'au dernier acquittement. Ne pas bloquer le servo si l'état serveur attend. |
| R6 | [Filtre](../rtl/src/clock_filter.rs) — 134 des 348 RAM32M. `filter.cp` atteint 407 charges par bit. | Grouper les champs lus ensemble, sérialiser les lectures d'historique ou partager un port synchrone avec [la sélection](../rtl/src/selection.rs). Vérifier simultanéité des écritures, vieillissement, échantillons manqués et durée de traitement de quatre pairs. |
| R7 | [Traversées d'horloges](../rtl/src/split_clock.rs) — `samples` 56 RAM32M, `status_cross` 34, `command_cross` 22. | Vérifier les bits survivants avant modification. `ClientGlue` publie le même RefID deux fois. [Le servo](../rtl/src/servo.rs#L610) émet un saut dont les 32 bits bas sont nuls. Transporter une seule copie ou les seuls bits utiles dans ce profil. Conserver les bits bas du temps exploités par [l'entropie](../rtl/src/entropy.rs#L151). |
| R8 | Instantanés d'état fréquents. | N'émettre que les changements d'état si la fraîcheur du dernier état reste bornée. Comparer les coûts de détection et d'activité. Ne jamais agréger les impulsions de saut, ni perdre une mise à jour lors d'une saturation. |
| R9 | 12 DSP, quatre chacun pour le client, la sélection et l'état de synchronisation. | Si les DSP deviennent limitants, séquencer les produits à 25 MHz. Pour le client, évaluer le calcul de dispersion côté lent en transportant les opérandes utiles. Comptabiliser l'élargissement éventuel de la FIFO et le coût multiplexeurs/contrôle. |
| R10 | `server.rl` utilise déjà quatre BRAM36, `tx_path.store.mem` une. | Conserver ces inférences. Une file de deux mots de 400 bits demande de nombreux ports en parallèle. Préférer une réduction de largeur ou une sérialisation justifiée par la cadence à une conversion systématique en BRAM. |
| R11 | Registres larges de données, reset et validation partagés. | Examiner les groupes de signaux de commande après placement. Éviter les remises à zéro de données inobservables si un bit valide suffit. Prouver l'absence de fuite de données anciennes ou indéfinies après reset, trame invalide et abandon. |

**Suivi R2, 18 décembre 2026.** Les [22 files de métadonnées IPv6 et NTP](timing.md#métadonnées-ipv6-et-ntp-18-décembre-2026)
stockent désormais 39,6 % de bits en moins par emplacement. La largeur
des longueurs reçues ne change qu’après validation UDP. Le générateur
conserve les horodatages et les adresses des correspondants en entier.
Le [banc MII](formal-report.md#métadonnées-ipv6-et-ntp) vérifie que les
22 producteurs respectent les valeurs représentables pendant ses scénarios.

**Suivi R3 et R11, 18 décembre 2026.** Le [canal Arty à deux entrées](timing.md#canaux-arty-18-décembre-2026)
réduit de 48,4 % les LUT des canaux et de 21,0 % les slices qui les
hébergent. Seule la tête doit revenir à zéro à vide. Le bit de validité
protège le mot de réserve. Le débit, la profondeur et le comportement
face aux blocages restent identiques par [preuve d’équivalence](formal-report.md#canaux-arty-à-deux-entrées).

**Suivi R5, 18 décembre 2026.** Les [trois liaisons de sélection](timing.md#sélection-et-redémarrage-du-filtre-18-décembre-2026)
à 25 MHz passent à une place chacune. Le servo et l’état serveur
conservent leurs registres et leurs acquittements indépendants.
Les [bornes de traitement](formal-report.md#sélection-servo-et-redémarrage-du-filtre)
justifient cette réduction pour ces trois liaisons uniquement. Les files
`Sample`, les traversées d’horloges et le réseau gardent leur profondeur.

## Priorité 3 — Débit, latence et évolution gigabit

À 50 MHz, 32 bits par cycle offrent un plafond brut de **1,6 Gbit/s** par
chemin. Il faut aussi tenir la cadence des paquets. Pour Ethernet sans VLAN,
en incluant préambule, SFD, FCS et intervalle intertrame, une requête NTP de
48 octets laisse **45,6 cycles** en IPv4 (114 octets sur le fil) et **53,6**
en IPv6 (134 octets) à 1 Gbit/s. Une trame Ethernet minimale laisse 33,6
cycles. Ce sont des budgets moyens entre débuts de trames. La latence totale
peut être plus élevée si des paquets progressent simultanément.

1. **Mesurer la marge réelle.** Instrumenter la simulation avec occupation
   maximale, cycles bloqués par étage, intervalle entre requêtes acceptées,
   latences médiane, p99 et maximale, erreurs T1/T3, pertes et doublons.
   Distinguer les rejets voulus du limiteur des pertes par saturation.
2. **Élargir les tests.** Les [essais archivés](reports/split32/final_stress8192.log)
   couvrent 8 192 requêtes par profil IPv4, IPv6 et mixte. Le [générateur](../rtl/tests/support/native_gigabit_cases.rs#L6)
   désactive pairs amont, limiteur et KoD. Ajouter des pairs actifs, sauts,
   rafales de petites trames, paquets invalides, ARP/ND/ICMP simultanés et
   contention TX. Tester des phases et blocages variés, puis vérifier les
   réponses et rejets contre un modèle indépendant.
3. **Serveur.** Les [deux voies de hachage](../rtl/src/ntp_server32.rs)
   travaillent déjà en radix 4 pendant 16 cycles, puis fusion et lecture BRAM.
   Si l'attente domine, précharger la clé plus tôt ou chevaucher deux requêtes
   avec transfert explicite du résultat en cas de même compartiment du
   limiteur. Préserver les compteurs, le secret, la décision KoD et l'ordre.
4. **Rafale ICMP absorbée par la FIFO RX du cœur à horloges séparées.**
   Les [voies ICMP et ICMPv6](../rtl/src/control32.rs) lisent un octet par
   cycle à 50 MHz, soit au mieux 400 Mbit/s, contre 1 Gbit/s offert par le
   banc. La [rafale de reproduction](../rtl/tests/top_split32.rs)
   tronquait six trames avec l'ancienne FIFO de 512 mots. Trois pings
   valides sur douze perdaient leur réponse, les séquences 19, 21 et 23.
   Avec 2 048 mots, le banc mesure un pic de 1 762 mots. Les douze pings
   valides et les douze requêtes NTP reçoivent une réponse dans la même
   rafale. L'écart maximal entre l'espacement des T2 et celui des trames
   sur le fil vaut 6,07 ns. Le banc observe le vidage, récupère les
   16 crédits d'horodatage et vérifie que le trafic suivant passe.
   Le débit ICMP soutenu reste borné par la voie à un octet par cycle.
   Un flot ICMP long à 1 Gbit/s exige encore d'accélérer cette voie ou
   d'isoler sa congestion en amont de la FIFO partagée.
5. **Horodatage.** Refaire les [huit phases MII](reports/split32/final_timestamp.log)
   après toute modification de latence. Conserver les fenêtres historiques
   T1 − SFD de −24,9 à +10,0 ns et T3 − SFD de −24,9 à +10,2 ns. Ajouter les
   mesures sous contention. Un délai de file variable ne se corrige pas avec
   une constante. Étudier une capture plus proche de la sortie MAC et la
   correction du checksum associé si l'erreur dépend de la charge.
6. **Carte gigabit.** Le test simule cinq octets par huit pas de 5 ns et
   un repère SFD simulé. Le DP83848 de la carte est limité à 10/100.
   Un MAC/PHY adapté, ses horloges, ses FIFO, ses contraintes d'E/S et sa
   calibration sur matériel restent à valider séparément.

## Critères pour retenir une modification

- Comparer la référence, F1 seul, F2 seul, puis leur combinaison. Tester F3
  séparément si le chemin du saut reste critique. Appliquer R1 ensuite en
  surveillant le déplacement des chemins critiques et la latence. Conserver
  le même profil, les mêmes contraintes et les mêmes options pour chaque
  comparaison. Refaire plusieurs placements par variante.
- Rejouer [les tests du profil](reports/split32/README.md), les cas limites de
  checksum, les sauts uniques et consécutifs, la stabilité sous blocage et les
  tests de débit. Comparer les transactions à latence alignée et les événements
  d'horloge cycle par cycle. Ne pas élargir les tolérances pour faire passer
  un changement.
- Examiner les 20 à 50 pires chemins par domaine, les délais de routage, la
  congestion et les ressources. Garder une réalisation qui respecte **ensemble**
  100/50/25 MHz, MII RX/TX et les chemins entre horloges. À résultats
  fonctionnels égaux, privilégier la marge reproductible puis le coût total.
- Exécuter le [flot Vivado carte](../tools/vivado/README.md) et contrôler
  setup, hold, WNS/TNS, WHS/THS, chemins non contraints, E/S et CDC. Les trois
  horloges internes partagent le MMCM. Garder leurs relations dans le
  [XDC](../tools/vivado/top_timing.xdc). Contrôler les synchroniseurs et le
  décalage entre bits des pointeurs Gray côté MII. Le bilan nextpnr porte
  sur le cœur seul. Les six comparaisons entre horloges internes à des
  budgets de 10 ou 20 ns ne valident pas le hold.

## Reproduire les mesures de cet audit

Depuis la racine du dépôt, avec Python 3 et Yosys dans le chemin de recherche
(ou variable `YOSYS` pointant sur l'exécutable), fournir le Verilog généré
et, pour le comptage, la netlist Yosys JSON aplatie avant empaquetage. Les
grosses netlists de référence restent locales. Les empreintes SHA-256 figurent
dans les deux résultats JSON. Les sondes ciblent les noms de cette génération
et doivent être revues si le générateur change.

```sh
python3 docs/reports/split32/audit_bounds.py /chemin/vers/split32.v
python3 docs/reports/split32/audit_storage.py /chemin/vers/retained.json
```

Le CSV regroupe les fréquences et les premiers noms de registres de départ
et d'arrivée de chaque domaine interne, extraits des rapports locaux
`physical_metrics.json` et `critical_registers.json` des
[12 placements split32](reports/split32/attempts.csv) et des
[deux essais du préfixe](reports/prefix-lanes/RAPPORT.md).
Les preuves SAT et les six synthèses de blocs sont nouvelles. Le routage et
les régressions fonctionnelles cités proviennent des archives.
