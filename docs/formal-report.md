# Suivi des preuves formelles

## Sélection, servo et redémarrage du filtre

Le [banc Yosys de la sélection](../tools/formal/selected_stages.sh)
extrait les modules du Verilog à horloges séparées. Il vérifie par
induction que le registre de 494 bits se comporte comme une file à une
place. Les écritures, lectures et resets sont libres, y compris pendant
un blocage prolongé ou un remplacement du mot pendant sa lecture.
Une variante qui écrase le registre pendant un blocage échoue.

La réduction de profondeur repose sur les propriétés suivantes des
producteurs et lecteurs actuels à 25 MHz.

- Un résultat accepté ou un reset ramène la sélection au repos au cycle
  suivant. Elle y reste sans nouvelle statistique. Une fois la statistique
  présentée, aucun résultat ne peut être émis des cycles 0 à 166 inclus.
  Deux émissions sont donc espacées d’au moins 168 cycles.
- Le servo accepte toute donnée présentée au repos. Il revient au repos
  au plus tard 61 cycles après la lecture, même si le poll est hors plage.
  L’autre lecteur, `SyncState`, accepte toute donnée valide.

Ces vérifications portent sur les séquenceurs réels avec des décisions
arithmétiques rendues libres. Les compteurs et transitions d’état sont
conservés. Un reset vide les files et redémarre les deux séquenceurs.
La [comparaison Icarus](../tools/mixed/check_selected.sh) vérifie cycle
par cycle le chemin complet, du filtre aux sorties de discipline, avec
une et deux places. Elle inclut une interruption par reset à chacun
des deux étages. Une file à une place peut bloquer son producteur plus
tôt qu’une file à deux places si un futur lecteur ralentit.

Le [banc du filtre](../tools/formal/filter_restart.sh) vérifie sur une
transition que le reset efface les quatre bits de validité et que le
premier événement d’un amont remplace son historique de joignabilité
et invalide son ancien résultat. La RAM initiale, les entrées et la
décision de détection de boucle sont libres. Si le premier événement
est une absence de réponse, les métadonnées et la génération publiée
repassent à zéro. Neutraliser la détection du premier événement produit
un contre-exemple. Le [test Rust](../rtl/tests/clock_filter.rs) compare
le redémarrage à chaud au démarrage à froid sur les quatre amonts.

## Métadonnées IPv6 et NTP

Le [banc Yosys](../tools/formal/arty_metadata.py) vérifie les 22 paires
d’encodage et de décodage extraites du Verilog généré. Il construit les
mots admis dans l’ordre des champs d’origine, indépendamment des règles
du générateur. Les adresses locales viennent du module de configuration.
Les adresses distantes, les ports variables, les horodatages et les
données à citer dans les erreurs ICMPv6 restent libres. La preuve accepte
toutes les longueurs sur 16 bits avant validation UDP et toutes les valeurs
sur 11 bits pour le corps reçu après validation.

Pour chaque canal, le mot décodé doit égaler le mot émis quand la sortie
est valide et zéro quand elle est vide. En remplaçant le bit 185 de
`n6m_tx_data` par le bit 184 sur une copie du profil français, Yosys
trouve un contre-exemple. Cette preuve suppose les contraintes des
producteurs. La simulation vérifie ces contraintes à chaque écriture
acceptée avec `CHECK_METADATA`. La preuve séquentielle du stockage et
des blocages est décrite ci-dessous.

## Canaux Arty à deux entrées

Le [banc Yosys](../tools/formal/arty_channel.sh) extrait le canal du
Verilog de la carte et relève les largeurs de toutes ses instances.
Pour chacune, il compare par induction le canal optimisé à la
[référence TxHDL](../rtl/hdl/tests/txhdl_channel_ref.v) que le générateur
vérifie avant substitution. Les entrées `rst`, `tx_valid`, `rx_ready`
et `tx_data` sont libres à chaque cycle. La preuve vérifie ensemble
les conditions suivantes.

- Les deux canaux présentent les mêmes signaux `tx_ready` et `rx_valid`.
- Les données de sortie sont identiques, y compris à vide et après reset.
- Lorsque la file est pleine, le premier mot est valide et le deuxième
  mot est identique dans les deux réalisations. Cet invariant permet
  de couvrir un blocage de durée arbitraire.

Sur le profil français avec serveur CMAC, les 37 largeurs de 1 à 529 bits
des files à deux places passent avec Yosys 0.71+243. La largeur de 494 bits
relève désormais de la preuve des files à une place ci-dessus.
Sur une copie modifiée pour oublier le second
mot lors d’une lecture à file pleine, Yosys trouve un contre-exemple dès
la largeur de 1 bit.

Le [banc MII](../tools/mixed/check_arty_channels.py) compare le cycle
et la valeur de chaque demi-octet transmis par les quatre réalisations.
Le scénario mixte exige une écriture dans chacune des 22 files. Il
vérifie six réponses NTP avec et sans AES-CMAC en IPv4 et IPv6, dont
deux sur l’adresse locale au lien. Il vérifie aussi la découverte des
voisins, deux échos et la citation d’un datagramme UDP avec fragment
atomique. Une adresse voisine et deux longueurs incohérentes ne doivent
déclencher aucune réponse.

Après cette séquence, le banc avance le temps vu par le client pour
déclencher ses interrogations sans simuler les pauses entre amonts.
Les horloges MII continuent de tourner. Le profil de test interroge un
amont IPv4 et un IPv6 depuis le port 123 et reçoit deux réponses périmées.
Le profil français utilise des ports éphémères. Les commandes sont dans
le [guide utilisateur](user-guide.md).

## Checksum IPv4 et cookie TX, 18 décembre 2026

Les deux preuves suivantes passent avec Yosys 0.71+243. Le second
test utilise le Verilog du profil natif 32 bits à horloges séparées.

```sh
cargo build --release -p ntp_fpga --bin formal_gen
target/release/formal_gen csum16_equiv > out/csum16_equiv.v
yosys -p 'read_verilog -formal out/csum16_equiv.v; prep -top csum16_equiv; async2sync; chformal -lower; sat -seq 2 -set rst 0 -prove-asserts -verify -show-inputs'
bash tools/formal/tx_cookie.sh out/opt-ip-cookie/rtl/arty_top.v
```

- **Checksum de réception.** Les deux entrées libres de 16 bits forment
  les 32 bits de l’accumulateur. Le verdict par comparaison est équivalent
  à deux replis des retenues suivis de la comparaison à `0xffff`, y
  compris pour `0x00000000` et `0xffffffff`. Cette propriété couvre
  l’arithmétique. Les tests de trames vérifient les mots qui entrent dans
  la somme et la sélection du résultat avec et sans options IPv4.
- **Cookie TX.** Le [banc d’induction](../tools/formal/tx_cookie.sh)
  compare les trois champs de 16, 32 et 16 bits à un registre à décalage
  qui ne change que sur les mots acceptés. À chaque position, la preuve
  porte sur les champs déjà reçus, puis sur les 64 bits publiés lors de
  la validation d’une trame NTP. Les quatre pointeurs sont libres afin
  de couvrir les blocages et le retour à zéro des deux files. Le banc
  vérifie aussi l’équivalence entre le test des bits de tour et la
  soustraction des pointeurs. La traversée d’horloge et l’ordre des
  confirmations sur le fil sont testés en simulation.

Deux modifications volontaires sur des copies du Verilog ont donné
un contre-exemple chacune. La première change la constante du cas
`0xffffffff`. La seconde capture le mauvais demi-mot au début du cookie.

## Dispersion et sondage du client, 18 décembre 2026

Le [banc Yosys](../tools/formal/filter_client.sh) isole deux calculs du
Verilog à horloges séparées. La commande suivante vérifie les deux
propriétés avec le solveur SAT de Yosys.

```sh
bash tools/formal/filter_client.sh out/opt-diagnostics/rtl/arty_top.v
```

- Le filtre code la dispersion d’entrée sur 37 bits. Le banc relie cette
  valeur à l’entrée du calcul de vieillissement, en contournant la mémoire.
  Pour toute dispersion sur 64 bits et tout accumulateur d’âge sur 80 bits,
  le résultat et l’éligibilité sont identiques à ceux d’une addition sur
  65 bits avec saturation à 16 secondes. Le retrait du bit de dépassement
  dans une copie de contrôle fait échouer la preuve.
- Pour chaque amont, le masque de sondage régulier correspond au plus grand
  des deux exposants du cycle précédent, celui du sondage borné à 4…17 et
  celui du recul après un KoD `RATE`. Les quatre valeurs de recul, le
  sondage et l’index de lecture sont libres. La preuve porte sur deux cycles
  hors reset. L’inversion de deux entrées est détectée.

Les deux vérifications réussissent sur le RTL `4140993`. La simulation
couvre en complément l’adressage des huit échantillons par amont, les
transitions du planificateur et les échanges réseau.

## Sélection des quatre amonts, 18 décembre 2026

La preuve ciblée [selection_metadata.sh](../tools/formal/selection_metadata.sh)
réussit par induction temporelle dans Yosys. Elle compare, pour chaque
amont mis à jour depuis le dernier reset, les 288 bits des six champs en
mémoire aux valeurs reçues sur le port d’entrée. Elle vérifie l’adresse
du candidat pendant le calcul, celle du gagnant à l’émission et les
données correspondantes, y compris si la sortie attend. La substitution
du délai racine au RefID à l’écriture dans une copie de contrôle produit
un contre-exemple dès le deuxième cycle.

```sh
cargo build --release -p ntp_fpga --bin formal_gen
bash tools/formal/selection_metadata.sh target/release/formal_gen
```

Cette preuve porte sur le stockage et la lecture. La recherche bornée
sur les 35 assertions du bloc complet à 20 cycles a dépassé 160 secondes
sans conclure. Les propriétés arithmétiques et la borne de 545 cycles
restent couvertes en simulation pour cette révision.

## Suivi par module

Légende : **Auteur** = propriétés écrites par l'auteur du RTL (avant la décision « Partage des rôles », voir `docs/formal.md`) ; **Revu** = relues et complétées par l'orchestrateur à partir du catalogue/RFC ; ✅ prouvé (k-induction non bornée) ; 🔶 partiel (voir note).

| Module | Propriétés | Revue | Preuve | Notes |
|---|---|---|---|---|
| `crc32::crc32_step` | orchestrateur (F1.1) | indépendant | ✅ `crc_equiv` | équivalence avec la matrice GF(2) calculée en Python, 2^40 entrées ; mutation détectée |
| `crc32::FrameCrc` | auteur | à faire | ✅ | init après `last` |
| `fcs_check` | auteur + orchestrateur | **Revu** | ✅ | ajout d'un témoin de position symbolique `pick` : l'octet sorti à la position p est l'octet entré à la position p, pour tout p ; mutation « un bit changé sur le 8e octet » détectée (l'ancienne propriété ne contraignait que le premier octet) |
| `mii_rx` | auteur | à faire | ✅ | troncature à 1518 octets : simulation seule |
| `mii_tx` | auteur | à faire | ✅ | mutation détectée seulement en `bmc` ; troncature : simulation seule |
| `eth_rx` | auteur | à faire | ✅ | hypothèse `local_mac` unicast (garant T4.1) |
| `eth_tx` | auteur | à faire | ✅ | 3 couvertures profondes : simulation seule |
| `tx_arb` | auteur | à faire | ✅ | borne de non-famine prouvée |
| `tx_path` | auteur | à faire | 🔶 | une seule horloge dans le prouveur ; rapports d'horloges, bornes de timestamp : simulation seule |
| `rx_path` | auteur | à faire | 🔶 | idem ; `rx_egress` prouvé à profondeur 8 |
| `csum` | auteur | à faire | ✅ | référence de repli à deux étages, pas une congruence mod 0xFFFF |
| `phy_init` | auteur | à faire | ✅ | instance raccourcie, mêmes logique ; 4 couvertures : simulation seule |
| `clock::DisciplinedClock` | auteur | à faire | ✅ | accumulateur 96 bits complet |
| `arp` | auteur + orchestrateur | **Revu** | ✅ | refonte sécurité (F5/F6) : apprentissage uniquement depuis la réponse à notre propre résolution, prouvé (`learn` ⇒ résolution en cours, `op` = 2, `spa` = adresse résolue, trame sans erreur, MAC source ni de groupe ni nul). **Défaut trouvé par la preuve** : une réponse sollicitée avec MAC source nul était apprise ; corrigé (`sha != 0`) et couvert par le test `solicited_reply_with_null_or_group_mac_is_not_learned` (échoue sans la correction) |
| `selection` | orchestrateur | **Revu** | 🔶 | 8 itérations de renforcement d'induction (chaque contre-exemple = un état inatteignable à exclure). Prouvé : pair utilisable ⇒ strate 1..15 et leap ≠ 3 ; éligible ⇒ utilisable et distance racine < MAXDIST ; sélection valide ⇒ `ever` ; survivant éligible ; le clustering ne tourne qu'avec 4 survivants et en laisse au moins 3 ; recherche du pair système (meilleur trouvé = survivant, tout survivant examiné a positionné `bv`) ; pair système survivant, éligible, de distance racine < MAXDIST. Mutation « `keep` sans `sv_o` » détectée par « le pair système est un survivant ». **Hypothèse non prouvée** (moniteur `m_ne`) : l'intersection laisse au moins un survivant (raisonnement sur les rangs de Marzullo ; vérifié par simulation et par les vecteurs dorés seulement). Non prouvés : exactitude arithmétique (offset, jitter), majorité de démarrage F4 (comptage des truechimers), liveness (≤ 545 cycles) : simulation |
| `icmp_echo` | orchestrateur | **Revu** | ✅ | une seule réponse par requête acceptée, aucun octet hors réponse, type et code 0, exactement un `last`, message non-echo sans réponse ; mutation (code attendu 1) détectée, 5 couvertures atteintes. Non prouvé : la correction arithmétique du checksum incrémental (simulation + modèle doré) |
| `ipv4_rx` | orchestrateur | **Revu** | ✅ | le verdict est reformulé à partir des octets bruts (moniteurs `m_b0`, `m_b6`, `m_b7`, `m_mc`), indépendamment de `ok`/`accept` : version/IHL, pas de groupe (I0, E1), pas de fragment, TTL ≠ 0, longueur > 20, destination = `local_ip`, source unicast (0/8, 127/8, 224/4, 240/4, soi-même) ; protocole 1 → ICMP, 17 → UDP ; méta avant tout octet ; paquet terminé avec la trame ; un paquet sans erreur porte exactement longueur totale − 20 octets. 3 mutations (127/8, source ≠ `local_ip`, `tl > 19`) détectées. Hypothèses : trame ≤ 1518 octets, `local_ip` constante (configuration). Non prouvé : le checksum d'en-tête (`csum`) |
| `udp4_rx` | orchestrateur | **Revu** | ✅ | transmis seulement vers le port 123 avec longueur UDP = longueur IP > 8 (U2) ; un datagramme qui finit dans l'en-tête n'émet rien ; un datagramme abandonné n'émet rien ; un datagramme sans `err` porte exactement longueur UDP − 8 octets ; `err` seulement avec `last` ; méta avant le premier octet. 3 mutations (`> 7`, `end_len` décalé, `err` sans écart de longueur) détectées. Non prouvé : le checksum UDP (pseudo-en-tête) |
| `ntp_demux` | orchestrateur | **Revu** | ✅ | mode 4 → paire client, tout autre mode → paire serveur, décidé sur le premier octet ; méta avant tout octet ; un datagramme n'est décidé qu'entre deux datagrammes ; octets transmis seulement dans un datagramme. Mutation (masque de mode) détectée. Hypothèse (protocole des canaux) : une transaction offerte n'est ni retirée ni modifiée avant d'être prise. Non prouvé : transparence des octets (structurelle, vérifiée par les tests) |
| `ntp_server` | orchestrateur | **Revu** | ✅ | prouvé par k-induction à profondeur 3 (une profondeur de 20 ne terminait pas en 25 min : la mémoire de 4096 mots du limiteur et le produit série la rendent très lente). Réponse uniquement pour une requête valide (≥ 48 octets, sans `err`, port source non réservé, mode 3, VN 3 ou 4, reformulés depuis l'octet brut) ; image de la réponse (mode 4, VN de la requête, LI/strate 0/1..15/16 selon la synchro, KoD `RATE` : LI 3, strate 0, pas de référence, Receive = Transmit = Origin, Origin = Transmit de la requête, Poll recopié, Receive = estampille matérielle) ; séquencement (une requête à la fois, méta puis exactement 48 octets, `last` sur le 48e) ; les 48 octets émis sont exactement l'image (octets 0..39, registres à décalage vérifiés octet par octet) puis T3 (octets 40..47) ; T3 ≥ T2 (horloge ou estampille de réception), KoD : T3 = Origin. 8 mutations détectées (écrêtage de T3, strate du KoD, version, LI, VN 2 accepté, décalage, Receive, position de l'octet 40). Les `check!` sont aussi actifs en simulation (tests ntp_server, top, robustesse). **Non prouvé** : la sémantique du limiteur (au plus `limit` réponses par fenêtre et par seau : mémoire et hash, simulation + ntpperf) ; la distribution des fuites ; les couvertures profondes (une réponse complète demande ~100 cycles, au-delà de la profondeur de cover) |
| `ipv6_rx` | orchestrateur | **Revu** | ✅ | miroir d'`ipv4_rx`, verdict reformulé depuis les octets bruts (moniteurs `m_b0`, `m_s8`) et les fils de configuration : version 6, source Ethernet non de groupe, longueur de charge ≠ 0, hop limit ≠ 0, source non multicast, prochain en-tête 58 → ICMPv6 / 17 → UDP, destination = nos adresses unicast sur notre MAC unicast ou groupe sollicité avec le MAC `33:33:ff:…` correspondant (ICMPv6 seulement), UDP jamais vers le groupe sollicité, source UDP ni `::`, ni `::1`, ni IPv4-mappée, ni nos adresses (G9) ; méta avant tout octet ; un paquet sans erreur porte exactement la longueur de charge. 4 mutations (G9, UDP vers groupe sollicité, hop 0, source multicast) détectées ; 5 couvertures atteintes (profondeur 70). Hypothèse : les fils de configuration sont constants. Pas de rejet des en-têtes d'extension à prouver au-delà de G2 (tout prochain en-tête ≠ 58/17 est abandonné) |
| `udp6_rx` | orchestrateur | **Revu** | ✅ | mêmes propriétés qu'`udp4_rx` (port 123, longueur UDP = longueur IP > 8, un datagramme sans `err` porte exactement longueur − 8 octets, rien d'émis pour un datagramme abandonné ou coupé dans l'en-tête, méta avant tout octet) et en plus : un checksum UDP nul n'est jamais transmis en IPv6 (RFC 8200 §8.1). 4 mutations (`> 7`, checksum nul toléré, `err` sans écart de longueur, port) détectées, couvertures atteintes. Non prouvé : le checksum avec pseudo-en-tête 128 bits |
| `nbr_cache` | orchestrateur | **Revu** | ✅ | aucune adresse en double dans le cache (6 paires) ; une entrée dont l'adresse vient d'être apprise porte le MAC appris ; un succès rend ce MAC, un échec rend 0, un cache vide ne répond jamais « trouvé » ; après un `flush` toutes les entrées sont invalides et le pointeur à 0, même avec un `learn` dans le même cycle. 3 mutations (doublon, `flush` incomplet, MAC par défaut) détectées, 5 couvertures atteintes. Non prouvé : l'ordre d'éviction (tourniquet) : simulation |
| `icmpv6` | orchestrateur | **Revu** | 🔶 | prouvé (profondeur 8) : écho (type 129, code 0, une seule réponse par requête acceptée, pas d'écho vers un groupe multicast) ; séquencement (une requête suivie d'exactement une trame, 32 octets exactement pour un NA/NS généré, `last` sur le 32e, jamais d'`err` sur une trame générée) ; NA seulement pour un NS de hop limit 255, ≥ 24 octets, checksum bon, cible une de nos adresses non multicast (M1, M2) ; jamais de sollicitation vers nos propres adresses (N3) ; **apprentissage F5 : un voisin n'est appris que depuis un NA bien formé, hop limit 255, S = 1, source = cible, cible = adresse en cours de résolution**. 5 mutations (hop limit du NS, drapeau S, source = cible, sollicitation de soi-même, type d'écho) détectées. **Constat** : les comparaisons `rsv_r` et `src_tgt_r` sont enregistrées un cycle avant leur emploi : si le délai de la sollicitation expire exactement dans ce cycle, le NA est appris un cycle après l'expiration (le NA avait été reçu avant l'expiration ; sans conséquence, documenté dans la propriété). Non prouvé : l'exactitude des checksums (pseudo-en-tête, simulation + modèle doré), le comptage des options NDP, les adresses de destination du NA (DAD : ff02::1), les couvertures profondes (hors portée du solveur, exercées par les tests de simulation où les `check!` sont actifs) |
| `ip_arb4`, `ip_arb6`, `udp_arb4`, `udp_arb6`, `meta_arb` | orchestrateur | **Revu** | ✅ | cinq arbitres à deux entrées de même structure (tourniquet par paquet) : une source n'est accordée qu'entre deux paquets, un seul octet-flux par cycle et seulement de la source accordée, jamais d'octet hors paquet, le paquet finit sur le `last` de la source accordée, à égalité la source non servie en dernier gagne, une source seule gagne. 3 mutations (octroi en cours de paquet, tourniquet inversé, octet sans offre) détectées, couvertures atteintes. Non prouvé : la non-famine (bornée en simulation ; `tx_arb` la prouve pour 3 sources) |
| `udp4_tx`, `udp6_tx` | orchestrateur | **Revu** | ✅ | rien n'est émis avant la fin de la charge (la requête IP n'est envoyée qu'après le dernier octet) ; requête puis exactement une trame de 8 + n octets, `last` sur le (8 + n)-ième ; au plus 128 octets de charge tamponnés, au moins 1 ; un datagramme sans abandon a la longueur annoncée par la requête, sinon (longueur différente, dépassement de 128, `err` en amont) il se termine par `last & err`. 2 mutations par unité (`last` décalé, abandon sans écart de longueur), plus le seuil de 128 pour `udp4_tx`, détectées ; couvertures atteintes sauf le dépassement de 128 octets (hors portée du solveur). Non prouvé : le checksum UDP (pseudo-en-tête), le contenu du tampon, la copie de `tot` dans `len` de la requête IP (vérifiée par les tests) |
| `ipv4_tx` | orchestrateur | **Revu** | ✅ | prouvé à profondeur 3 en quelques secondes (les tentatives précédentes à grande profondeur ne terminaient pas). Flux : une requête n'est prise qu'entre deux paquets, `hdr` puis 20 octets d'en-tête puis la charge, un paquet sans `err` porte exactement la longueur annoncée, la longueur annoncée termine le paquet, une requête invalide (longueur 0 ou > 65515) se termine par `last & err` dès l'en-tête, `err` seulement avec `last`. En-tête : les 20 octets émis sont exactement l'image construite à la requête (registres à décalage vérifiés octet par octet) : version 4 / IHL 5, DSCP 0, longueur totale = 20 + longueur, identification 0, DF, TTL 64, protocole, source = `local_ip`, destination, checksum (dont la valeur est prouvée à part par `ipv4_hdr_equiv`). 5 mutations (DF, octet décalé, destination ↔ source, longueur, `err`) détectées, couvertures atteintes |
| `ipv6_tx` | orchestrateur | **Revu** | ✅ | même méthode qu'`ipv4_tx` (profondeur 3, 45 s) : flux (en-tête de 40 octets, longueur annoncée exacte, requête invalide — longueur 0 ou > 1460 — abandonnée dès l'en-tête avec `last & err`, `err` seulement avec `last`) et en-tête : les 40 octets émis sont exactement l'image construite à la requête (trois registres à décalage vérifiés octet par octet) : version 6, classe et étiquette de flux 0, longueur de charge, prochain en-tête, hop limit, adresse source, adresse destination. 5 mutations (version, chaînage des registres, source ↔ destination, seuil de 1460, `err`) détectées, couvertures atteintes |
| `ntp_reply_route` | orchestrateur | à revoir | 🔶 | contrôles de poignée de main seulement (routage entre deux réponses, octets seulement dans une réponse, attente de place du canal de la famille) ; le routage par famille est structurel et reste couvert par les tests `top` |
| `ntp_client` | orchestrateur | **Revu** | 🔶 | prouvé à profondeur 3 en 2 s. **Anti-usurpation (F3)** : une réponse n'est utilisée que si elle est de mode 4, VN 3 ou 4, qu'il existe une requête en cours (`out`) et que son Origin est le nonce envoyé (comparaison recalculée dans `CHK`, la comparaison enregistrée `oke` étant encore valable), de strate 1..15 et sans alarme LI 3 ; une seconde réponse à la même requête n'est pas authentique ; un `Sample` n'est construit qu'à partir d'une réponse authentique et utilisable ; **KoD (F9)** : le repli RATE n'est appliqué que pour une réponse authentique de strate 0 portant « RATE », une mort de slot que pour « DENY » ou « RSTR » ; jamais de KoD en attente hors des états réponse et MISS. 5 mutations (`oke` retiré, strate ≥ 16 acceptée, mode 3 accepté, authenticité sans requête en cours, RATE sans code) détectées. **Non prouvé** : l'ordonnanceur (échelonnement, iburst, échéance), l'arithmétique (offset, délai, dispersion), l'exactitude du nonce (entropie), le contenu de la requête émise (champs, 48 octets), les couvertures (hors portée du solveur ; exercées par les tests de simulation où les `check!` sont actifs : 28 + 15 + 8 tests) |

| `clock_filter` | orchestrateur | **Revu** | 🔶 | prouvé par k-induction à profondeur 3 (45 à 90 s ; profondeur 2 : jusqu'à 3 min). Événements : un seul à la fois, jamais échantillon et `miss` ensemble, un `PeerStat` par événement pour le pair de l'événement ; `reach` décale d'un bit (échantillon : 1, `miss` : 0) ; l'échantillon pris est l'étage d'âge 0 ; métadonnées et `tnow` = ceux de l'échantillon. Passe de vieillissement : un étage utilisable a son bit `reach` et une dispersion vieillie < MAXDISP. **Tri (RFC 5905 §10)** : la recherche de chaque rang retient le délai minimal des candidats, le plus récent à égalité ; le rang 0 (offset, délai, t4) est un étage utilisable de délai minimal ; le `PeerStat` qui suit une mise à jour acceptée porte ce délai minimal, relu directement dans la mémoire des étages. Au plus 8 rangs, `mcnt` = nombre d'étages classés ≤ 8 ; somme de dispersion ≤ MAXDISP (1 − 2^−r), donc dispersion publiée < MAXDISP ; jitter 0 avec un seul étage ; t4 accepté strictement plus récent que le précédent (A.5.2) ; sans mise à jour acceptée le résultat reste inchangé, tous champs ensemble ; `valid` ⇒ résultat, `reach` ≠ 0, strate 1..15, LI ≠ 3 ; échantillon d'un pair inutilisable ou `miss` qui vide `reach` ⇒ `valid` = 0. Cadre : un étage n'est écrit qu'à la prise d'un échantillon (emplacement avant la tête de son pair), tête/`reach` qu'à un événement du pair, `tnow`/métadonnées qu'à un échantillon du pair, résultat qu'à une mise à jour acceptée du pair. **Méthode** : les propriétés de tri et de cadre portent sur un âge / une adresse témoin (`m_w`, `m_wa` : compteurs des cycles d'inactivité, figés pendant un traitement ; l'unité inactive ne change rien d'autre et l'environnement peut attendre : tout état atteignable l'est avec chaque valeur du témoin) — les huit copies explicites ne terminaient pas (> 9 min) alors que chacune seule passe en 5 s. 19 mutations détectées (comparaison du tri inversée, égalité au plus ancien, `miss` qui décale 1, `reach` non décalé, LI ou strate 16 acceptés, `reach` ignoré, étage expiré utilisable, test « plus récent » retiré, offset d'un autre étage, écriture à l'ancienne tête, tête dans l'autre sens, étage sans `reach` vieilli, résultat sans étage, délai stocké ≠ rang 0, étage reclassé, `miss` qui écrit `tnow` ou un étage, résultat écrit pour un autre pair) ; la mutation « `miss` qui écrit `tnow` » n'était pas détectée avant l'ajout des propriétés de cadre. **Constat** : `rst` ne remet pas les mémoires à zéro (étages, `reach`, résultat) : « résultat nul tant que rien n'est accepté » n'est vrai que depuis la mise sous tension, pas après un `rst` en fonctionnement ; il n'est donc pas prouvable par induction (simulation seulement). **Non prouvé** : l'arithmétique (dispersion vieillie = disp + PHI·âge : multiplieur série ; valeur de la somme de dispersion ; jitter = isqrt(somme / (m − 1)) et jitter ≤ MAXDISP : diviseur et racine) — vecteurs dorés `filter.txt` ; la borne de 640 cycles. Couvertures : 3 atteintes (prise d'un échantillon, d'un `miss`, fin de la passe de vieillissement au pas 11) ; les 5 autres demandent 20 à 300 cycles et sont hors de portée du solveur (plus de 5 min pour atteindre le pas 19) : elles sont exercées par les tests de simulation, où les `check!` sont actifs |
| `sync_state` | orchestrateur | **Revu** | ✅ | profondeur 3, 5 s. Les sorties attendues sont recalculées en un pas à partir du dernier `Selected` utilisable tel qu'il a été dépilé (moniteurs `ms_*`) et des fils, puis retardées comme le pipeline (`x1`, `x2`, `x3`) : `synced` ⇔ trois cycles plus tôt le dernier `Selected` était utilisable (valide, strate 1..14), le servo convergé et la mise à jour vieille d'au plus 1024 s ; `synced` seulement après un `Selected` utilisable ; synchronisé : strate = strate de la source + 1, dans 2..15, LI 0 ; sinon strate 16 et LI 3 ; Reference ID = le nôtre pour le pair de la source ; Reference Timestamp = instant de la dernière mise à jour, secondes entières (F10, jamais de fraction) ; root delay = sat32(root delay source + ceil16(délai)) ; **root dispersion = sat32(root disp source + ceil48((disp + max(jitter, 2^précision))·2^32 + PHI·âge))**, exactement (arrondi réécrit autrement, plancher de précision par table) ; root delay et root dispersion jamais inférieurs à ceux de la source. 9 mutations détectées (strate 15 acceptée, `servo_synced` ignoré, strate sans + 1, arrondi de la dispersion, Reference ID permuté, constante PHI, délai de péremption, fraction du Reference Timestamp, plancher de jitter) ; 4 couvertures atteintes. Limite : le produit PHI·âge du moniteur prend le même opérande (registre d'âge, prouvé égal à l'âge attendu) et la même découpe 32 + 32 bits que le design, avec la constante 64425 écrite en clair — z3 ne prouve pas l'égalité de deux multiplieurs différents dans le temps imparti. Non prouvé : rien d'autre que cette découpe du produit |
| `servo` | orchestrateur | **Revu** | ✅ | profondeur 3, 5 s. Bornes : `trim`, l'intégrateur et le trim avec rattrapage dans [−MAXTRIM, +MAXTRIM] (± 500 ppm), amplitude de rattrapage ≤ MAXTRIM ; anti-windup : l'intégrateur ne bouge jamais contre l'offset et au plus jusqu'à MAXTRIM − rattrapage, et ne change qu'en fin de traitement. Saut : `step_en` exactement le cycle après un événement valide en NSET avec \|offset\| > STEPT (reformulé depuis l'offset brut), un seul cycle, mot de saut = offset au format de l'accumulateur, inchangé sans `step_en` ; **au plus un saut après reset**, plus jamais NSET ensuite. États : NSET/SPIK/FREQ/SYNC/PANIC seulement, changement uniquement sur événement valide, NSET → FREQ, > PANICT → PANIC (jamais suivi), > STEPT → SPIK (ignoré en FREQ/SYNC) ; `synced` seulement en FREQ ou SYNC. Sans événement valide (aucun, ou `valid` = 0) rien ne change (holdover) ; un calcul ne démarre que sur un événement valide ; chronologie du traitement (MUL1 : P+1..P+30, SHR, MUL2, FIN : P+48+poll, FIN2 : P+49+poll, ≤ 60 cycles). 13 mutations détectées (écrêtage retiré, limite anti-windup, saut hors NSET, saut sans seuil, événement invalide traité, seuil STEPT, PANIC suivi, sens de l'intégrateur, mot de saut décalé, MUL1 raccourci…) ; 5 couvertures atteintes dont un traitement complet (pas 54). **Non prouvé** : l'arithmétique du PI (produits `a·CQ`, `c·m`, valeur de `freq`/`tr`) — modèle doré `servo.py` ; l'expiration du rattrapage (`sx`, `x8`) ; la qualité de boucle (simulation) |
| `entropy` | orchestrateur | **Revu** | ✅ | profondeur 3, 3 s. Chaque cycle est un pas de xoshiro256++ tel que publié (référence réécrite dans l'ordre du code C de Blackman et Vigna) suivi du XOR de `ev` dans `s1` et de `time` dans `s2` ; amorçage `seed ^ K0`, `seed ^ K1`, `K2`, `K3` au premier cycle ; `rnd` = rotl(s0 + s3, 23) + s0 de l'état deux cycles plus tôt ; **sans brassage l'état n'est jamais nul** (bijection, amorçage non nul). 7 mutations détectées, 3 couvertures. **Constat** (couverture atteinte) : avec des entrées de brassage choisies par un adversaire (`ev`, `time` libres), l'état nul est atteignable et y reste tant que `ev` = `time[63:0]` = 0 ; hors modèle de menace (voir l'en-tête : `time` avance à chaque cycle), non corrigé. Non prouvé : toute propriété statistique |
| `refid` | — | — | — | fonctions `const fn` pures (MD5 d'un bloc), pas une unité TxHDL : rien à prouver avec SymbiYosys ; vecteurs RFC 1321 et modèle doré dans `rtl/tests/refid.rs` |
