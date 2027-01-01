# Régressions NTP par RFC

Après la [relecture normative R02](reports/r02-20270101/finale/README.md), les [corrections IPv4](reports/r02-20270101/ipv4/README.md) établissent les fiches 18, 73, 77 et 135. Les tests de livraison à TTL zéro et un et de filtrage selon le masque complètent les 314 contrôles du filtre Cargo RFC. Les deux nouvelles fonctions de test sont incluses dans la suite complète.

Le [lot suivant](reports/r02-20270101/icmp4/README.md) vérifie les erreurs IPv4 sur trois cas du filtre RFC, sans retirer le contrôle des échanges NTP. Les quatre nouveaux essais ICMPv4 et les quatre essais de [démarrage à froid](reports/r02-20270101/cold/README.md) portent le [total](reports/r02-20270101/tests.csv) à 1 152 tests.

Le [rejeu ND6 du 1er janvier](reports/r02-nd6-20270101/confirmed/README.md) distingue le nombre de recherches dans le cache et le nombre de départs de sollicitations confirmés au SFD. Pour le client IPv6, le scénario `rfc5905_s13_2_failed_resolution_counts_once_and_paces_next_attempt` injecte le résultat terminal. Les simulations MII vérifient séparément les trois départs, le délai de réponse et la reprise, y compris après suspension TX. La [garde par voisin](reports/r02-nd6-20270101/guard/README.md) vérifie la limite générale de la [RFC 4861 §7.3.3](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.3.3) entre deux commandes distinctes. Les deux tests Rust supplémentaires restent hors du filtre RFC. La [mise à jour du cache](reports/r02-nd6-20270101/cache/README.md) et le [DAD du serveur](reports/r02-nd6-20270101/dad/README.md) sont qualifiés séparément. Le [banc NUD](reports/r02-nd6-20270101/nud/mii/README.md) complète ces contrôles par la cadence des sondes unicast et le retour à la résolution multicast. Ses sept tests Rust restent hors du filtre RFC.

La [feuille de route des fonctionnalités](feature-roadmap.md#combien-de-tests-rfc-restent-utiles) estime les scénarios restants pour le profil actuel et pour les fonctions à venir.

Les tests Rust dont le nom commence par `rfc<numéro>_s<section>_` ou `rfc<numéro>_a<annexe>_` (ou par le numéro de la RFC suivi du sujet quand le texte ne numérote pas ses sections) vérifient le modèle matériel en simulation. Les entrées réseau et les horloges sont synthétiques. Les scénarios couvrent le profil client et serveur du FPGA. Ils ne constituent pas une certification complète de conformité.

La [matrice R01](reports/rfc-20261230/matrix.md) donne pour chaque scénario la rubrique retenue, la force du texte, le rôle concerné, les lignes Rust, les assertions exercées et les résultats des bancs. Le [rejeu complet](reports/rfc-20261230/README.md#reproduire) inclut les douze bancs et contrôle chaque résultat.

Les [vérifications X1 et X2 du 1er janvier 2027](reports/r02-20270101/extensions/README.md) portent la matrice à **281 scénarios** sur 33 RFC. Deux tests distinguent le type 0x2005 d’une valeur opaque dans les chaînes signées du client et du serveur. Le [cas supplémentaire](reports/r02-20270101/entrelacement/README.md) vérifie que le T3 confirmé en alarme ne valide pas un nouveau contexte de même T2.

## KoD et retrait des associations du 30 décembre 2026

Les lots 19 et 20 de R02 conservent **278 noms RFC**. Les essais dédiés aux KoD complètent les scénarios nommés. Le rejeu ciblé inclut la matrice de sondage et les deux profils MII.

```sh
cargo test --release -p ntp_fpga --test ntp_client --test clock_filter --test client_sync --test top_native32 --test top_split32 --no-fail-fast -- unknown_x_kod_ denial_ withdrawal passive_kisses_ shared_rate_ ignored_kisses_ signed_kisses_ rfc5905_s7_4_ rfc9769_s2_rate_reply rfc5905_s13_2_first_two_mii_sfds every_four_poll_outcome
```

### Lot 20 · Codes passifs et cadence partagée

Les [neuf tests client](../rtl/tests/support/ntp_kod_policy.rs), le [test de réception de plusieurs codes avant une réponse valide](../rtl/tests/security_client.rs#L518) et les [contrôles sur le RTL généré](reports/kod-policy-20261230/README.md) reprennent les deux écarts observés au lot 19. Sur les [36 relevés du lot 20](reports/kod-policy-20261230/policy.csv), les douze cas `INIT`, `STEP` et `ZZZZ` donnent une mesure sur la même sonde sans perte immédiate. Dans les huit cas `RATE` avec deux associations, l’autre réponse reste exploitable et aucune nouvelle sonde ne part dans les deux secondes.

- Les deux essais de codes passifs présentent neuf identifiants par sonde en IPv4 et IPv6, en clair et avec CMAC, en profil classique et entrelacé. Seuls `RATE`, `DENY` et `RSTR` peuvent agir en strate zéro. Une vraie réponse horaire portant le RefID `RATE` peut clore le premier sondage. Le deuxième, sans réponse horaire, produit une seule perte à l’échéance initiale.
- Les [sept essais de cadence](../rtl/tests/support/ntp_kod_policy.rs#L78) vérifient la rotation entre les membres du groupe de même famille et de même adresse, les confirmations TX tardives ou absentes, les résolutions de voisin, la saturation du recul, le saut d’horloge et l’indépendance entre groupes. Le client ne compte une perte que pour la sonde ayant reçu `RATE`. À port fixe, le premier indice en attente prend la priorité. Un indice inférieur sans sonde ouverte ne masque plus la réponse suivante.
- Le [banc MII](../rtl/tests/support/ntp_rfc_wire.rs#L207) vérifie que l’heure peut être acceptée après `INIT` sur la même sonde, en clair et avec CMAC. Les essais [en clair](../rtl/tests/support/client_recovery_cases.rs#L195) et [signés](../rtl/tests/support/ntp_cmac_cases.rs#L90) laissent aussi expirer une sonde après `INIT`, puis injectent `STEP` et `ZZZZ` avant une réponse valide sur la suivante.

La [cadence partagée](architecture.md#cadence-après-rate) se vérifie à l’admission côté client, avec des échéances alignées sur le pas de 1/64 s. Une trame déjà remise à UDP peut encore partir. La rotation suppose une configuration stable. Le cas de désactivation partielle ne qualifie pas l’ajout ou le remplacement à chaud d’un membre pendant la limitation.

### Lot 19 · Codes privés et retraits

Le [lot 19](reports/kod-20261230/README.md) a ajouté dix tests sans préfixe RFC et renforcé le banc serveur.

- Les [quatre essais des codes privés](../rtl/tests/support/ntp_kod.rs#L113) complètent le balayage des 109 codes par famille IP. Après `XATE`, une réponse horaire valide peut encore clore **le même sondage** en IPv4 et IPv6, en clair et avec CMAC, en mode classique et entrelacé. Deux KoD `X` sans réponse horaire donnent une seule perte à l’échéance. Le banc contrôle aussi la détection des doublons et la conservation du dernier T2 entrelacé.
- Les [trois essais de refus](../rtl/tests/support/ntp_kod.rs#L239) distinguent la validation d’un `DENY` ou `RSTR` sur l’association visée et son effet sur toutes les associations actives de même famille et de même adresse IP. Le retrait commence par l’association visée et se poursuit après déblocage de la sortie des pertes. Les autres serveurs restent utilisables. Les cas incluent plusieurs ports locaux, un port fixe, une origine erronée et un CMAC incorrect. En profil mixte, un refus accepté sur l’association en clair retire aussi l’association signée du même serveur, et réciproquement.
- Les [deux essais du filtre](../rtl/tests/clock_filter.rs#L1131) contrôlent l’effacement des huit mesures au retrait, l’isolation des amonts et la priorité d’un échantillon face à un retrait d’une autre génération d’horloge. Le [test de synchronisation](../rtl/tests/client_sync.rs#L649) vérifie la bascule sur le second amont, la publication de la strate 16 au dernier retrait puis la reprise.

Le [scénario serveur existant](../rtl/tests/support/ntp_rfc_wire.rs#L1182) vérifie trois `RATE` par combinaison de famille IP et de signature. Le serveur compatible avec l’entrelacement recopie intégralement l’origine, y compris zéro et la valeur maximale sur 64 bits. Il termine T2 et T3 respectivement par les bits `10` et `11` pour les rendre distincts et non nuls. Ce codage local laisse la dernière paire confirmée disponible après le retour du quota. Le profil sans entrelacement garde son encodage antérieur. À la réception, le client ignore ces deux dates de KoD, même nulles. Les [preuves locales du lot 19](formal-report.md#kod-du-30-décembre-2026) précisent la portée des vérifications sur le RTL généré.

## Relancer les contrôles

La commande ci-dessous sélectionne 277 cas nommés par RFC, quatre tests supplémentaires du module `rfc_sync_matrix` et quatre du module `rfc_discipline`. Le filtre Cargo porte sur le nom qualifié complet. Les quatre tests RFC 1071 s’exécutent dans les bancs `csum` et `ipv4_native32` de la suite complète. L’option `--no-fail-fast` maintient l’exécution des autres bancs en cas d’échec.

```sh
cargo test --release -p ntp_fpga --test clock_filter --test client_sync --test ntp_client --test ntp_server --test ntp_server_native32 --test selection --test servo --test sync_state --test top_split32 --no-fail-fast -- rfc
```

Pour cibler une section, remplacer le dernier argument `rfc` par son préfixe, par exemple `rfc5905_s7_4_`. Pour retrouver un seul scénario, on peut aussi sélectionner le banc et le numéro de RFC.

```sh
cargo test --release -p ntp_fpga --test top_split32 -- rfc9769_
cargo test --release -p ntp_fpga --test ntp_server_native32 -- rfc9769_
cargo test --release -p ntp_fpga --test ntp_client --test ntp_server_native32 --test top_split32 -- rfc7821_ rfc7822_ rfc9109_ rfc8573_ rfc5905_s9_2_crypto_nak
cargo test --release -p ntp_fpga --test clock_filter -- rfc5905_s13_2_
cargo test --release -p ntp_fpga --test selection -- rfc5905_s11_2_1_
cargo test --release -p ntp_fpga --test selection -- rfc_selection::
cargo test --release -p ntp_fpga --test servo -- rfc_discipline::
cargo test --release -p ntp_fpga --test ntp_client --test client_sync -- first_order_differences wire_metadata_is_independent ipv6_refid_uses_all single_block_md5
cargo test --release -p ntp_fpga --test csum --test ipv4_native32 -- rfc1071
cargo test --release -p ntp_fpga --test ntp_client --test top_split32 -- every_nonempty_short all_address_and_source_port empty_payload_and_wrong_destination_port upstream_distinguishes_absent
cargo test --release -p ntp_fpga --test clock_filter -- rfc_filter_matrix::
cargo test --release -p ntp_fpga --test ntp_client -- every_four_poll_outcome disabled_association_forgets
cargo test --release -p ntp_fpga --test sync_state -- rfc_sync_matrix::
cargo test --release -p ntp_fpga --test sync_state synchronised_reference_time_is_known_in_second_zero
cargo test --release -p ntp_fpga --test client_sync --test clock_filter -- rfc5905_s11_2_1_
cargo test --release -p ntp_fpga --test top_split32 -- rfc8633_s3_4_ rfc9769_s5_
cargo test --release -p ntp_fpga --test client_sync -- rfc5905_s7_3_
cargo test --release -p ntp_fpga --test ntp_client -- rfc5905_s6_ rfc5905_s8_
cargo test --release -p ntp_fpga --test ntp_client --test top_split32 -- rfc5905_s13_1_ rfc5905_s13_2_ rfc8633_s5_4_
cargo test --release -p ntp_fpga --test top_native32 --test top_split32 -- upstream_poll_recovers --nocapture
cargo test --release -p ntp_fpga --test ntp_server --test ntp_server_native32 --test top_split32 -- rfc5905_s6_ rfc5905_a5_3_ rfc9769_s2_ rfc9769_s6_
cargo test --release -p ntp_fpga --test top_split32 -- rfc5905_s9_2_valid_cmac
cargo test --release -p ntp_fpga --test sync_state -- rfc5905_s12_
cargo test --release -p ntp_fpga --test sync_state --test client_sync --test top_split32 -- rfc5905_s7_2_ rfc5905_s11_2_3_ rfc5905_s12_ rfc8633_s3_2_
cargo test --release -p ntp_fpga --test top_split32 -- server_advertises_loss rfc5905_s7_3_ipv6
cargo test --release -p ntp_fpga --test client_sync --test top_split32 -- rfc1305
cargo test --release -p ntp_fpga --test ntp_server_native32 -- rfc4330
cargo test --release -p ntp_fpga --test top_split32 -- rfc768 rfc7821 rfc8200
cargo test --release -p ntp_fpga --test client_sync --test ntp_client --test ntp_server_native32 -- rfc9748
python3 -m unittest discover tools/golden/ntpclient
```

## Somme de contrôle Internet

Le [banc Rust](../rtl/tests/csum.rs) vérifie que les sommes partielles se recomposent après chacune des 1 768 positions de coupure testées, en réalignant les octets lorsque la coupure est impaire. Un second test vérifie l’effet de l’inversion des octets, avec remplissage à zéro de la dernière paire si nécessaire. Les jeux couvrent des octets nuls, des retenues répétées et des longueurs proches de la MTU. [RFC 1071 §2](https://www.rfc-editor.org/rfc/rfc1071.html#section-2)

Le [banc IPv4 natif](../rtl/tests/ipv4_native32.rs) alterne les longueurs d’en-tête de 20 à 60 octets et vérifie le rejet d’une erreur dans le checksum ou dans chaque mot d’options. Il contrôle ensuite le contenu et l’horodatage des trames UDP et ICMP valides, y compris quand les sorties se bloquent.

## Vérifications complémentaires

| Exigence ou comportement à vérifier | État du candidat | Preuve complémentaire attendue |
|---|---|---|
| [RFC 9769 §2](https://www.rfc-editor.org/rfc/rfc9769.html#section-2), mode entrelacé du client | Le [banc amont](reports/rfc-20261230/matrix.md#rfc-9769) exerce la deuxième demande, la mesure et le repli classique. | Distinguer chaque opérande avec T1 à T4 indépendants et des T3 successifs différents. Rejouer les pertes avec les quatre associations sur carte. |
| [RFC 7822 §3](https://www.rfc-editor.org/rfc/rfc7822.html#section-3) et [RFC 8573 §3](https://www.rfc-editor.org/rfc/rfc8573.html#section-3), extensions avec CMAC | Les [essais signés](reports/rfc-20261230/matrix.md#rfc-8573) exercent les extensions jusqu’à la MTU et les altérations de paquet. | Le [profil v1 retenu en X1 et X2](reports/r02-20270101/extensions/README.md) limite les requêtes en clair du serveur mixte à 48 octets. Même un complément de somme valide laisse la requête claire sans réponse. |
| [RFC 5905 §7.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-7.3), seconde intercalaire | La [fenêtre UTC](../rtl/src/sync_state.rs#L599) publie le vote retenu le dernier jour du mois. Les scénarios où LI reste à 0 en présence de LI 1 ou 2 sont hors fenêtre ou sans quorum. La perte de synchronisation donne LI 3. | Contrôler la [garde de fin de mois](reports/tx-guard-20261230/README.md) en cas d’annonce tardive, de perte de source et de saut de phase. |
| [RFC 7821 §3.2.2](https://www.rfc-editor.org/rfc/rfc7821.html#section-3.2.2), émission facultative du complément UDP | Insertion et mise à jour de l’extension à l’émission dans le profil sans clé | Capturer le T3 et le SFD, recalculer la somme UDP sur la trame finale et vérifier le champ de complément. Faire le même échange signé pour vérifier l’absence de cette extension. |

## Extensions, authentification et ports UDP

Le [banc client](../rtl/tests/support/ntp_rfc_client.rs) utilise les tailles de la [RFC 7822 §3](https://www.rfc-editor.org/rfc/rfc7822.html#section-3) pour remplir un paquet IP de 1 500 octets. La charge UDP vaut 1 472 octets en IPv4 et 1 452 en IPv6. Le test compare un champ unique et une chaîne de champs courts. Les clients 8 et 32 bits doivent attendre la fin du datagramme et rejeter une erreur UDP tardive. Le serveur renvoie 48 octets, même en cas de limitation. Le chemin 32 bits sans clé valide les limites de chaque champ d’extension. La variante historique 8 bits traite encore le suffixe comme opaque.

Le [banc MII](../rtl/tests/support/ntp_rfc_wire.rs) vérifie séparément le profil à clé partagée. Le client vérifie les 48 octets d’en-tête et les éventuelles extensions, suivis de 4 octets d’identifiant et 16 octets de signature. Une réponse de 48 à 67 octets, un crypto-NAK au sens de la [RFC 5905 §9.2](https://www.rfc-editor.org/rfc/rfc5905.html#section-9.2), une extension absente du calcul de signature ou des données après le MAC ne doivent produire aucune mesure ni appliquer un KoD. Une réponse valide doit encore pouvoir clore le même sondage.

À la limite MTU, les [bancs MII](../rtl/tests/support/ntp_rfc_auth.rs)
envoient un paquet IPv4 ou IPv6 de 1 500 octets dont le tag AES-CMAC couvre
une chaîne de deux extensions. Le serveur mixte les authentifie et répond
également aux paquets ordinaires et signés qui suivent. Le client natif accepte les réponses horaires correctement
signées jusqu’à cette taille. Des longueurs de champs incohérentes
laissent le sondage ouvert, y compris pour un KoD signé. [RFC 7822 §3](https://www.rfc-editor.org/rfc/rfc7822.html#section-3), [RFC 8573 §3](https://www.rfc-editor.org/rfc/rfc8573.html#section-3)

Le serveur conserve les formats de réponse de 48 octets en clair et 68 octets avec AES-CMAC. Les requêtes avec extensions signées sont traitées dans le même moteur AES que les requêtes à en-tête seul. La vérification parcourt les blocs de 16 octets, avec la sous-clé K1 ou K2 selon la longueur finale. À 50 MHz, chaque bloc supplémentaire représente 40 cycles (0,8 µs), soit au maximum 70,4 µs en IPv4 et 69,6 µs en IPv6 pour une MTU de 1 500 octets, hors réception et attentes. Le calcul du T3 et la signature de réponse interviennent après la vérification.

Le banc MII vérifie aussi le rejet par le client IPv4 et IPv6 des réponses correctement signées lorsque la date de référence dépasse T3. Le même sondage accepte ensuite une date égale à T3.

La [RFC 9109 §4](https://www.rfc-editor.org/rfc/rfc9109.html#section-4) recommande la randomisation du port source côté client. Le [serveur 32 bits](../rtl/tests/ntp_server_native32.rs) est testé face à ces clients sur tous les ports UDP pour chaque famille IP. Changer de port conserve le quota de la source. Une réponse RATE doit revenir sur le port de la requête concernée. Le profil français scindé alloue un port local dans 49152–65535 à chaque association amont et le conserve entre sondages. Les quatre slots occupent des sous-ensembles disjoints de la plage. Le banc MII vérifie aussi que deux sondages vers le même amont restent ouverts sans modification de leurs indicateurs après réception du KoD DENY du second sur le port du premier.

Le [banc du serveur mixte](../rtl/tests/support/ntp_rfc_ports_and_modes.rs)
alterne sans clé et avec deux clés AES-CMAC distinctes, en changeant aussi
les ports UDP. Sur chacune des deux familles IP, le quota reste partagé
par adresse source. Une fois la limite franchie, le KoD RATE revient sur
le port de la requête et, pour une requête signée, conserve son ID de clé
avec un tag vérifié sur la réponse.

## Périmètre des RFC

L’inventaire contient 281 noms de tests Rust distincts par RFC, tous actifs. La commande principale en sélectionne 277. Les bancs `csum` et `ipv4_native32` ajoutent respectivement trois tests et un test. Un test paramétré ou commun à `top_native32` et `top_split32` compte une fois.

| RFC | Tests nommés |
|---|---:|
| 768 | 1 |
| 791 | 2 |
| 826 | 1 |
| 894 | 1 |
| 1071 | 4 |
| 1122 | 2 |
| 1305 | 2 |
| 1321 | 2 |
| 1624 | 1 |
| 2464 | 2 |
| 2474 | 1 |
| 3168 | 1 |
| 4291 | 2 |
| 4330 | 1 |
| 4443 | 3 |
| 4493 | 4 |
| 4861 | 3 |
| 4862 | 1 |
| 5227 | 1 |
| 5905 | 141 |
| 6056 | 1 |
| 6437 | 1 |
| 6724 | 1 |
| 6864 | 1 |
| 6946 | 1 |
| 7821 | 6 |
| 7822 | 15 |
| 8200 | 8 |
| 8573 | 11 |
| 8633 | 17 |
| 9109 | 8 |
| 9748 | 3 |
| 9769 | 32 |

| RFC | Fonctions exercées en Rust | Fonctions ou exigences hors du profil actuel |
|---|---|---|
| 5905 | Formats, modes client et serveur, KoD, échanges amont, filtre, sélection, discipline et sondage | Modes symétrique, diffusion et manycast, association dynamique, réacquisition après coupure près d’une seconde intercalaire et algorithme complet de discipline de référence |
| 1305 §3.2.1 | Le [banc de synchronisation](../rtl/tests/client_sync.rs) fournit quatre sources cohérentes avec un délai racine de +1, −1 puis +1 unité 16.16. Le [banc MII](../rtl/tests/support/ntp_rfc_wire.rs) vérifie que le FPGA reste en strate 2 en IPv4 et en IPv6 et compare le délai racine publié sur le réseau à la somme signée attendue. La sélection conserve le signe, et l’état publié ajoute le délai local avant de saturer au maximum positif signé. | [RFC 1305 §3.2.1](https://www.rfc-editor.org/rfc/rfc1305.html#section-3.2.1) |
| 4291 §§2.5 et 2.7 | Le banc gigabit vérifie le rejet des sources multicast pour les 256 valeurs du second octet et le rejet des destinations non attribuées au service. Les destinations locale au lien et globale de la carte répondent aux requêtes unicast intercalées. | Le cas couvre UDP/NTP unicast, avec des checksums et FCS valides. [RFC 4291 §§2.5 et 2.7](https://www.rfc-editor.org/rfc/rfc4291.html#section-2.7) |
| 4330 §5 | Le [serveur natif](../rtl/tests/ntp_server_native32.rs) répond aux requêtes SNTP unicast minimales v3 et v4 en IPv4 et en IPv6. Il vérifie le retour sur le port source, la version de la réponse et la copie intacte du champ Transmit dans Origine, y compris lorsqu’il vaut zéro. | Les versions 1 et 2 restent hors du profil implémenté et le banc observe leur rejet. La RFC 4330 a été remplacée par la RFC 5905. [RFC 4330 §5](https://www.rfc-editor.org/rfc/rfc4330.html#section-5) |
| 4493 / 8573 | Calcul AES-CMAC et authentification NTP par clé prépartagée | Le client amont et le serveur mixte vérifient une étiquette de 16 octets sur un message de longueur variable. |
| 7821 §3.2.4 et annexe A | Le [banc MII sans clé](../rtl/tests/support/ntp_rfc_wire.rs) vérifie que le client accepte un T3 compensé et que le serveur renvoie un T1 compensé dans le champ Origine, en IPv4 et en IPv6. Une modification sans compensation laisse le sondage ou le quota intact. | La compensation est appliquée par le banc. L’émission de l’extension par le FPGA reste hors du profil implémenté. [RFC 7821 §3.2.4](https://www.rfc-editor.org/rfc/rfc7821.html#section-3.2.4) et [annexe A](https://www.rfc-editor.org/rfc/rfc7821.html#appendix-A) |
| 7821 §3.4 | Le [client MII avec CMAC](../rtl/tests/support/ntp_rfc_auth.rs) écarte les réponses horaires et les KoD qui embarquent un complément avant ou après le MAC. Le sondage reste ouvert pour une réponse signée sans extension. | Le complément est exclu du profil authentifié. [RFC 7821 §3.4](https://www.rfc-editor.org/rfc/rfc7821.html#section-3.4) |
| 7822 | Validation native des champs sans MAC jusqu’à la MTU | Le chemin historique 8 bits garde le suffixe opaque. Le profil serveur mixte valide les extensions signées. |
| 8633 | Redondance et divergences d’amonts, limitation et KoD, isolement des modes de contrôle | Politique d’exploitation, surveillance, règles externes d’accès et cohérence de la politique de seconde intercalaire entre serveurs |
| 9109 | Ports dynamiques côté serveur et allocation par association côté client natif | La randomisation est activée dans le profil français scindé. Les autres profils conservent leur configuration existante. |
| 6056 §§3.2–3.3 | Trois graines déterministes font varier le port de chacune des deux associations vers le même amont. Les deux ports sont distincts et dans la plage dynamique. | Le FPGA réserve 4 096 valeurs par association, dans 49152–65535. La RFC recommande une plage disponible aussi large que possible. Ce banc ne mesure ni la distribution sur toute la plage ni la résistance à la prédiction. [RFC 6056 §§3.2–3.3](https://www.rfc-editor.org/rfc/rfc6056.html#section-3.2) |
| 9748 §§4.1–4.3 | Un RefID expérimental de strate 1 reste exploitable lorsque ses octets coïncident avec l’adresse locale. Les mêmes octets en strate 2 déclenchent la protection contre les boucles. Le client conserve sa cadence et reprend après chacun des 109 KoD expérimentaux par famille IP. Le serveur sans CMAC répond aux 4 096 types d’extension privés ou expérimentaux dans les deux familles IP. | La procédure d’attribution et la gestion du registre relèvent de l’IANA. [RFC 9748 §§4.1–4.3](https://www.rfc-editor.org/rfc/rfc9748.html#section-4.1) |
| 9769 | Serveur en mode entrelacé, repli classique, pertes, cache, changement de port et horodatages MII | Le client du profil Chrony propose l’entrelacement sur activation explicite. Les modes entrelacés symétrique et diffusion restent hors du profil. |
| 8200 §8.1 | Checksum UDP obligatoire sur les réponses amont et les requêtes NTP signées en IPv6 | Le banc couvre la réception UDP NTP sans encapsulation de tunnel. |
| 768 | Le [serveur MII](../rtl/tests/support/ntp_rfc_auth.rs) accepte les requêtes IPv4 signées avec checksum absent ou nul calculé encodé en `0xffff`. Un checksum absent laisse la vérification CMAC active. | Le cas couvre le transport IPv4 du service NTP. [RFC 768](https://www.rfc-editor.org/rfc/rfc768.html) |
| 1321 / 1071 | Vecteurs du MD5 à bloc unique pour le RefID IPv6 et calcul de la somme de contrôle Internet | MD5 est utilisé pour l’identifiant IPv6. Le flux d’authentification NTP utilise AES-CMAC. |

Les vecteurs IPv6 calculent le RefID sur les 16 octets réseau et vérifient les adresses globales, locales au lien et à représentation IPv4. Les tests client balaient les trois chemins de réception avec des différences d’horodatage signées dont la somme dépasse 64 bits. Ils vérifient le maintien des champs réseau 16.16 et le décodage de la précision sur les versions 3 et 4. Voir la [RFC 5905 §§6–8](https://www.rfc-editor.org/rfc/rfc5905.html#section-6).

Le [banc MII d’authentification](../rtl/tests/support/ntp_rfc_auth.rs) parcourt également les 1 024 identifiants avec des clés distinctes, en IPv4 et en IPv6. Les 2 048 échanges vérifient le port de retour, l’origine NTP, l’identifiant restitué et le CMAC de la réponse calculé en logiciel. [RFC 8573 §3](https://www.rfc-editor.org/rfc/rfc8573.html#section-3)

Le [banc AES-CMAC](../rtl/tests/support/ntp_rfc_auth.rs) compare à OpenSSL les tags de 33 longueurs, de 0 à 32 octets. Il vérifie l’usage de K1 pour un bloc complet et le placement de l’octet de bourrage avec K2 pour chaque taille de dernier bloc incomplet. Ce test valide aussi le générateur de vecteurs du banc. En production, le FPGA signe l’en-tête fixe NTP de 48 octets. [RFC 4493 §2.4](https://www.rfc-editor.org/rfc/rfc4493.html#section-2.4)

## Extensions sans authentification et fins ambiguës

Les [120 simulations MII du top](reports/r02-20270101/extensions/mii/README.md) comparent le serveur mixte et celui sans clés, notamment à longueurs identiques de 84 et 92 octets. Les [essais du complément de somme signé](reports/r02-20270101/extensions/signe/README.md) couvrent les trois positions du type 0x2005 et le témoin opaque en IPv4 et IPv6.

Le [jeu de 23 suffixes](../rtl/tests/support/ntp_extension_tails.rs) comprend un champ valide de 28 octets, des longueurs nulles, trop courtes, non alignées ou supérieures au contenu disponible, un en-tête ou corps tronqué, un second champ tronqué et une fin de chaîne trop courte. Les autres cas contiennent un octet isolé, quatre octets nuls, un suffixe de 20 octets après un champ valide ou un champ seul de 20 ou 24 octets. Ces tailles ont aussi une interprétation possible comme fin d’authentificateur. Le banc ne leur attribue aucune signification cryptographique. La [RFC 7822 §3](https://www.rfc-editor.org/rfc/rfc7822.html#section-3) prévoit notamment un minimum de 28 octets pour le dernier champ sans MAC et de 16 octets pour les champs précédents.

Les bancs de bout en bout rejouent la même matrice en IPv4 et en IPv6.
Le client MII refuse chaque réponse à suffixe invalide avec un checksum UDP
correct et conserve le même sondage jusqu’à la réponse valide avec deux
champs de 16 et 28 octets. Le banc gigabit côté serveur alterne chaque
requête avec extension et une requête ordinaire de même famille. Il
vérifie la réponse à chaque requête ordinaire et aux seules extensions
valides. [Client MII](../rtl/tests/support/ntp_rfc_wire.rs), [serveur gigabit](../rtl/tests/support/native_gigabit_cases.rs)

À taille totale fixe, le banc compare une chaîne valide de deux champs de 16 et 28 octets à des longueurs qui décalent, sautent ou absorbent le second en-tête. Il couvre aussi un écart d’un mot sur la longueur du dernier champ et une longueur alignée de 65 532 octets déclarée dans un champ court.

| Profil testé en IPv4 et IPv6 | Comportement observé avec checksum UDP valide |
|---|---|
| Client amont sans clé, en 8 bits | Accepte les 23 suffixes. La mesure provient de l’en-tête fixe. |
| Client amont natif 32 bits sans clé | Accepte les chaînes bien formées et laisse le sondage ouvert si l’extension est invalide. |
| Serveur natif 32 bits avec CMAC désactivé | Répond avec un en-tête de 48 octets lorsque les champs sont bien formés. Les requêtes mal formées préservent le quota. |
| Serveur mixte avec AES-CMAC activé, requêtes sans clé | Écarte les 23 suffixes sans réponse et conserve le quota pour les requêtes suivantes. |

Une erreur UDP sur le dernier mot suffit à faire rejeter les mêmes datagrammes par le client et le serveur sans clé. Le client accepte ensuite la réponse valide au sondage en cours. La validation structurelle concerne le chemin natif 32 bits sans clé.

| Règle de la [RFC 7822 §3](https://www.rfc-editor.org/rfc/rfc7822.html#section-3) | Preuve et limite actuelle |
|---|---|
| Format de champ et politique en présence d’un type inconnu | Les vecteurs couvrent les types inconnus et les longueurs incohérentes. Le chemin natif sans clé vérifie les limites, puis ignore le contenu des types inconnus. Le serveur mixte valide les extensions signées, puis ignore les types privés sans traitement sémantique. |
| §7.5.1.1 et §7.5.1.2, extensions avec MAC et compatibilité des algorithmes | Le client et le serveur vérifient les chaînes signées AES-CMAC. Aucun couple de types reconnus en v1 n’impose de MAC incompatibles. Réexaminer ce point avant d’ajouter un type imposant un MAC. |
| §7.5.1.3, MAC sans extension | Le profil CMAC exerce 20 octets, identifiant inclus, et rejette les longueurs inattendues. La négociation d’un MAC plus long reste hors du profil implémenté. |
| §7.5.1.4, extensions sans MAC | Vecteurs aux seuils de 16 octets pour un champ intermédiaire et 28 pour le dernier. Le chemin natif rejette les chaînes mal formées selon ces seuils. |

Le même balayage montre qu’un KoD `RATE` dont l’origine ou le checksum est incorrect laisse le sondage ouvert. Le `RATE` valide applique ensuite un seul recul. Un faux en-tête `DENY` placé dans un champ inconnu laisse la mesure et la cadence de rafale intactes. Côté serveur sans CMAC, les paquets opaques admis consomment le quota normal de leur adresse IP, même avec un port source différent à chaque requête. Le banc vérifie `RATE` avec le port et l’origine de chaque requête, puis le rejet silencieux lorsque les KoD sont désactivés.

Le banc serveur natif balaie désormais les 65 536 valeurs du port source UDP dans chacune des deux familles IP, sous contre-pression. Il vérifie le retour sur le port d’origine et la conservation du quota après un rejet des ports 0, 7, 13, 17, 19 et 37. Ces exclusions relèvent de la politique du FPGA. La [RFC 9109 §4](https://www.rfc-editor.org/rfc/rfc9109.html#section-4) porte sur le choix du port par le client.

## Matrices de sondage, de filtrage et d’état publié

- **Sondages.** Le [banc de cadence](../rtl/tests/support/ntp_rfc_poll_matrix.rs#L76) parcourt 256 suites de quatre sondages par famille IP et par configuration. Chaque sondage peut recevoir une mesure, rester sans réponse, recevoir `INIT` ou recevoir `RATE`. Le lot 20 vérifie qu’avec `INIT` comme en cas de silence la perte survient à l’échéance, même si le prochain départ est retardé par un `RATE` antérieur. Aux 1 536 suites de R01, le lot 19 a ajouté Poll 6 avec confirmation TX. Les **2 048 suites** couvrent les exposants initiaux 4 et 6 sans confirmation, 6 et 9 avec confirmation. Elles vérifient l’instant du sondage suivant, le compte des réponses et des pertes, la fin de la rafale et le plafond local de Poll 10. Les [96 cas de réactivation](../rtl/tests/support/ntp_rfc_poll_matrix.rs#L134) croisent deux familles IP, trois codes (`RATE`, `DENY`, `RSTR`), huit décalages et deux modes de confirmation.
- **Filtre.** Le [modèle à fenêtres glissantes](../rtl/tests/support/ntp_rfc_filter_matrix.rs) compare chaque sortie du FPGA à un modèle Rust qui trie les mesures par délai. Les 5 040 permutations précèdent chacune une nouvelle mesure de meilleur délai. Une séquence de 4 096 événements ajoute quatre sources, des pertes, des strates et indicateurs LI variés, des égalités, des décalages signés extrêmes et des dispersions hors limites. Des cas ciblés vérifient le vieillissement à 15 ppm et l’éviction autour du retour du compteur.
- **État annoncé.** Le [banc de publication](../rtl/tests/support/ntp_rfc_sync_matrix.rs) compare 4 096 ensembles de champs à un calcul sur 128 bits. Il balaye les 256 valeurs de strate amont avec et sans verrouillage, et vérifie que l’expiration repose sur la dernière correction publiée malgré un âge de mesure différent.
- **Transition au plafond de strate.** Le [banc de synchronisation](../rtl/tests/client_sync.rs) fait passer quatre sources concordantes de la strate 14 à 15, puis de nouveau à 14. Le FPGA publie successivement la strate 15, l’état non synchronisé à la strate 16 avec la dernière référence conservée, puis la strate 15 avec un horodatage de correction actualisé. [RFC 5905 §11.2.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-11.2.3)

### Date de référence pendant la seconde zéro

L’arrondi de `Reference Timestamp` à la seconde entière produisait zéro lors d’une correction dans la première seconde d’une ère. Le FPGA encode désormais ce seul résultat à un tick NTP. Le test `rfc5905_s6_synchronised_reference_time_is_known_in_second_zero` vérifie le marqueur. La résolution d’une seconde reste en vigueur pour les autres corrections. [RFC 5905 §6](https://www.rfc-editor.org/rfc/rfc5905.html#section-6)

## Pertes et reprise du mode entrelacé

Le [complément E1 sur le top](reports/r02-20270101/entrelacement/bursts/README.md) compare les profils compact et SFD dans 52 scénarios chacun. Après quatre interruptions avant le SFD et des sauts injectés à 10 ou 40 ns d’intervalle, aucune des 48 simulations sans reprise forcée ne consomme un ancien T3. En forçant la reprise sans nouvelle mesure et en retenant le retour après le SFD, le banc reproduit cette confusion dans 16 simulations. L’[ordre du chemin TX et la réacquisition](reports/r02-20270101/entrelacement/active/README.md) écartent ce cas dans le profil France. La [répétition des dates entre réponses](reports/r02-20270101/entrelacement/README.md#recul-issu-de-la-commande-li) reste traitée séparément en E2.

Le [banc E2](reports/r02-20270101/entrelacement/repeat/README.md) confronte les deux voies du cache aux répétitions de T2 et T3 classique, y compris au passage d’ère. Les [48 cas du serveur](reports/r02-20270101/entrelacement/repeat/server/results.csv) reprennent en classique puis en entrelacé. Les [72 essais du client](reports/r02-20270101/entrelacement/repeat/client/README.md) séparent l’effet du statut d’alarme et celui de l’égalité des dates. Le doublon synchronisé laisse le sondage ouvert. L’alarme en mode classique le clôt sur une perte, puis la mesure suivante passe.

Le [banc Rust xleave](../rtl/tests/support/ntp_rfc_xleave.rs) vérifie que le serveur associe une seule fois son heure de réception T2 à l’heure d’émission réellement confirmée pour la même réponse, conformément à la [RFC 9769 §2](https://www.rfc-editor.org/rfc/rfc9769.html#section-2).

- Le client simulé conserve le T2 de la dernière réponse reçue. Sur cinq sondages, le banc explore 1 024 combinaisons de quatre événements possibles par sondage. L’échange aboutit, la requête se perd, la réponse se perd après émission ou la transmission reste sans confirmation. Le banc contrôle chaque réponse, puis exige le retour au mode entrelacé au plus tard au deuxième échange réussi, y compris au passage d’ère.
- Le banc inverse séparément les 64 bits du champ Origin. Il vérifie qu’une erreur ne consomme pas la paire valide. Il inverse aussi chaque bit du T2 transmis dans la confirmation interne du SFD. Si ce T2 diffère du T2 mémorisé, le serveur répond en mode classique. Une confirmation cohérente permet ensuite de reprendre le mode entrelacé. Le banc teste les deux ordres de lecture des deux entrées du cache, leur expiration à 2 048 s et 16 paires d’adresses IPv4 qui partagent le même emplacement. La capacité et la durée de conservation sont des choix du FPGA.
- Le [§5](https://www.rfc-editor.org/rfc/rfc9769.html#section-5) décrit un client classique qui recopie T2 par erreur et ignore les réponses entrelacées. Sur 33 sondages, ce client reçoit 17 réponses classiques et ne perd jamais deux mesures consécutives. Un autre scénario vérifie le repli classique lorsque deux requêtes ont le même T2.

## Intervalle entre deux émissions et expiration des réponses

La [RFC 5905 §13.1](https://datatracker.ietf.org/doc/html/rfc5905#section-13.1) définit `last` à partir du dernier paquet envoyé. Le [§13.2](https://datatracker.ietf.org/doc/html/rfc5905#section-13.2) fixe l’intervalle entre deux paquets d’une rafale à deux secondes. Auparavant, le temps passé à résoudre l’adresse du voisin ou à attendre l’émetteur raccourcissait l’intervalle suivant.

Le [banc Rust du client](../rtl/tests/support/ntp_rfc_poll.rs) distingue le déclenchement du sondage, l’émission et l’arrivée de la réponse.

- Les chemins 8 et 32 bits enregistrent l’instant où le client transmet le premier mot de T1. Sur le cœur à horloges séparées, la confirmation du délimiteur de début de trame (SFD) remplace cet instant pour l’amont concerné. Sans émission, un échec de résolution conserve la cadence des tentatives. Une confirmation absente ou reçue après expiration ne peut pas réactiver l’horodatage précédent.
- Le compteur de sondage avance par pas de 1/64 s. Le test balaie les 64 positions dans la seconde et les exposants 4 à 17 du bloc client, y compris au retour à zéro du compteur. La configuration de la carte conserve ses propres bornes. Le [banc MII](../rtl/tests/support/ntp_rfc_wire.rs) retarde la réponse ARP ou ND de 90 ms simulées et mesure l’intervalle entre deux SFD, en IPv4 et en IPv6, avec et sans AES-CMAC.
- Le délai de réponse est un choix local. Le sondage expire lorsque le compteur des secondes a avancé de deux unités, soit entre une et deux secondes après T1. Le client contrôle T4 même si le traitement réseau prend la main avant le contrôle périodique. Une trame déjà prise en charge à temps reste recevable pendant le décodage. Une réponse arrivée à l’échéance ne peut ni produire une mesure, ni appliquer `DENY` ou `RATE`.
- Les tests de [KoD](https://datatracker.ietf.org/doc/html/rfc8633#section-5.4) vérifient l’origine et le recul de la fréquence des sondages. Le passage de 16 à 32 s après un `RATE` valide est la politique de ce client. Un cas place la limite d’expiration exactement au changement d’ère et compare deux arrivées séparées de 2⁻³² s.

Le [banc de reprise après RATE](../rtl/tests/support/client_recovery_cases.rs) utilise un autre profil, avec un intervalle nominal de 64 s qui passe à 128 s. Il mesure séparément le déclenchement du sondage et l’intervalle entre les SFD observés sur les broches MII simulées. Avec une accélération de 100 000, un cycle de 10 ns représente 1 ms sur l’horloge simulée. La durée de préparation de la trame suivante s’ajoute à l’intervalle mesuré sur les broches. Ces valeurs ne mesurent pas la latence de la carte physique.

## Dispersion racine annoncée aux clients

L’incertitude ajoutée par le FPGA tenait compte de la dispersion du filtre et de la gigue, mais omettait la valeur absolue du décalage combiné et le minimum local. Sur un chemin idéal avec une précision de −24, le serveur ajoutait une seule unité de 16.16, soit environ 15 µs.

Le calcul suit la [figure 25 de la RFC 5905](https://datatracker.ietf.org/doc/html/rfc5905#section-11.2.3). Le FPGA additionne la dispersion du filtre, la gigue combinée bornée par la précision locale et la valeur absolue du décalage combiné. Il applique à cette somme le minimum de 5 ms de la [figure 6](https://datatracker.ietf.org/doc/html/rfc5905#section-7.2). L’annexe A emploie aussi une valeur de 10 ms. La sélection conserve son seuil de 10 ms sur le délai avant division par deux.

Le FPGA ajoute ensuite le vieillissement à 15 ppm depuis T4, arrondit une seule fois vers le haut en 16.16 et additionne la dispersion de l’amont avec saturation. À l’instant de la mesure, le minimum transmis vaut 328 unités, soit environ 5,005 ms. Cette indication d’incertitude ne retarde ni la réponse réseau ni la correction d’horloge.

Les tests vérifient les deux signes du décalage, le minimum signé sur 64 bits, les 256 exposants de précision et les changements de pair à chaque cycle. La chaîne à quatre sources vérifie aussi que l’incrément local est ajouté une seule fois. Le banc MII relit les champs de délai et de dispersion dans les réponses IPv4 et IPv6 entre deux sondages amont.

## Désaccord entre les quatre sources

Le [banc de sélection](../rtl/tests/support/ntp_rfc_selection.rs) compare le circuit à un calcul Rust sur 128 bits pour 1 439 configurations de deux à quatre sources. Le circuit classe les extrémités et les centres des intervalles. Le test énumère directement les sous-ensembles de sources, calcule leurs intersections et vérifie la majorité, puis la source choisie, sa distance, le décalage pondéré et la gigue. Les entrées ont toutes le même âge nul et les sources ont des strates distinctes pour isoler ces calculs.

La grille comprend 625 configurations de quatre sources sur cinq positions, complétées par 512 cas reproductibles avec des distances différentes. Le banc teste aussi les limites signées, les écarts d’une unité de 2⁻³² s et les carrés de différences dépassant 64 bits. Le départage par numéro d’emplacement et la troncature vers zéro sont des choix du projet.

Deux tests supplémentaires couvrent la préférence pour la source courante décrite dans la [RFC 5905, annexe A.5.5.1](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.5.1). Une meilleure strate peut provoquer une bascule. En cas de perte du consensus, le circuit doit oublier sa préférence et évaluer à nouveau les deux sources à la reprise.

Le [banc de synchronisation](../rtl/tests/client_sync.rs) retire successivement chacun des quatre amonts du profil français. Les trois autres sources concordantes permettent de conserver la strate 2. Il simule aussi les trois répartitions possibles en deux groupes de deux, séparés de 62,5 ms. Après remplissage des huit étages du filtre, aucune majorité ne se dégage et la strate annoncée vaut 16. Ce scénario reproduit un désaccord entre échelles de temps décrit par la [RFC 8633 §3.2](https://datatracker.ietf.org/doc/html/rfc8633#section-3.2). Il ne simule pas toute la courbe d’étalement d’une seconde intercalaire.

## Passage d’ère de 2036

La [RFC 5905 §6](https://datatracker.ietf.org/doc/html/rfc5905#section-6) réserve la valeur zéro sur 64 bits à une heure inconnue ou non synchronisée. Pour une mesure locale qui tombe exactement sur cette limite, le FPGA encode 1, soit un écart de 2⁻³² s (environ 0,23 ns). Cette valeur de remplacement est un choix du projet.

- Le client applique cette règle après le XOR avec l’aléa. Il vérifie l’origine sur la valeur effectivement envoyée et conserve le vrai T1 pour les calculs. Un KoD d’origine nulle reste sans effet, même lorsque le XOR aurait donné zéro.
- Les deux serveurs appliquent la règle à la réception locale T2 et à la prédiction T3. Ils recopient sans changement l’origine du client, y compris si elle est nulle. Le banc d’échange fait relire les réponses par le client en IPv4 et IPv6 et borne l’erreur de délai et de décalage à une unité.
- Avec xleave, T2 et T3 restent distincts même au dernier instant de l’ère. Si la confirmation matérielle d’une émission précédente vaut zéro, le serveur revient à une réponse classique. Il pourra réutiliser le prochain horodatage confirmé. Le banc vérifie aussi la reprise après éviction de l’entrée de cache et après répétition à l’identique d’une requête signée.

## Horodatages des réponses amont

Deux cas produisaient une mesure erronée sur le client 32 bits. Dans le premier, le serveur indiquait une heure inconnue. Dans le second, il renvoyait bien l’identifiant du nouveau sondage mais réutilisait son heure d’émission précédente. Le contrôle de l’origine seul laissait passer cette réponse.

Les clients 8 et 32 bits appliquent maintenant les règles suivantes aux réponses destinées à régler l’horloge.

- Les deux heures du serveur, réception T2 et émission T3, doivent être connues. Seule la valeur entièrement nulle sur 64 bits est réservée. Les tests incluent les deux instants non nuls de part et d’autre du changement d’ère de 2036.
- Le client compare T3 aux 64 bits du dernier T3 accepté pour cet amont. Les quatre amonts peuvent publier la même heure. La désactivation de l’amont ou le redémarrage de l’acquisition après un saut efface son historique. La comparaison porte sur l’égalité, sans imposer que l’heure du serveur avance.
- Une réponse invalide laisse la requête ouverte. Huit répétitions suivies d’une expiration ne comptent que pour un seul sondage manqué. Un KoD conserve son traitement propre, même avec T2 et T3 nuls.

Le [banc MII](../rtl/tests/support/ntp_rfc_wire.rs) recalcule une signature AES-CMAC valide pour chaque cas en IPv4 et en IPv6. Il vérifie que la requête reste ouverte, que la sélection conserve sa mesure et qu’une réponse correcte clôt le sondage.

## Boucles de synchronisation

Avec le profil des quatre amonts français, deux serveurs qui déclaraient le FPGA comme référence et deux autres serveurs suffisaient à déclencher le verrouillage en simulation. Le [banc de synchronisation](../rtl/tests/client_sync.rs) vérifie désormais que le FPGA reste en alarme dans ce scénario. Un second scénario vérifie la bascule vers un amont sain, puis la perte de tous les amonts et la reprise.

La [RFC 5905 §7.3](https://datatracker.ietf.org/doc/html/rfc5905#section-7.3) définit le champ Reference ID. Les comparaisons d’adresses s’appliquent aux strates 2 à 15. À la strate 1, ce champ désigne une horloge. Les identifiants IPv6 sont les quatre premiers octets du condensat MD5 des 16 octets de l’adresse en ordre réseau. La génération du circuit les précalcule, y compris pour l’adresse de lien local. Une adresse globale désactivée ne participe pas aux comparaisons.

Le circuit répartit le contrôle de l’[annexe A.5.5.3](https://datatracker.ietf.org/doc/html/rfc5905#appendix-A.5.5.3) entre deux étapes.

1. Le [filtre](../rtl/src/clock_filter.rs) invalide immédiatement la fenêtre des huit mesures de l’amont si son identifiant de référence désigne le FPGA ou l’amont lui-même. Cette remise à zéro est un choix local. Elle évite qu’une mesure circulaire à très faible délai ressorte après la reprise.
2. La [sélection](../rtl/src/selection.rs) exclut du calcul une source secondaire qui déclare suivre l’amont actuellement retenu. Elle réévalue cette dépendance à chaque événement, y compris après un changement de source. Dans le test à poids égaux, l’écart parasite de 1 000 000 unités de 2⁻³² s, soit environ 233 µs, passe à zéro. Si les identifiants diffèrent d’un bit, les deux sources contribuent à nouveau.

Ce contrôle repère les dépendances visibles dans le champ de 32 bits. Il ne garantit pas l’indépendance physique des sources et ne reconstitue pas les chaînes de dépendances indirectes.

## Perte des quatre amonts et reprise

Le [test de perte des amonts](../rtl/tests/client_sync.rs) compare le champ `Reference Timestamp` à l’heure de la dernière correction, conformément à la [RFC 5905 §7.3](https://datatracker.ietf.org/doc/html/rfc5905#section-7.3). Une mesure déjà utilisée ne doit pas compter comme une nouvelle correction, voir la [section 11.2.3](https://datatracker.ietf.org/doc/html/rfc5905#section-11.2.3).

Avec un sondage toutes les 16 s, la dernière correction intervient à 96,25 s après le changement d’ère. La carte masque les fractions de la date publiée. Le test exige donc 96 s pendant toute la panne.

| Sondages sans réponse | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Date avant correction du code (s) | 112 | 128 | 144 | 160 | 176 | 176 | 176 | 176 |
| Date vérifiée après correction (s) | 96 | 96 | 96 | 96 | 96 | 96 | 96 | 96 |
| Strate publiée | 2 | 2 | 2 | 2 | 16 | 16 | 16 | 16 |

Le [servo](../rtl/src/servo.rs) fournit l’instant de sa dernière correction à [SyncState](../rtl/src/sync_state.rs). Une nouvelle sélection peut augmenter la dispersion sans rajeunir la référence. Dans ce scénario, au cinquième échec, la dispersion du dernier pair dépasse le seuil de sélection. Le serveur annonce la perte de synchronisation. Deux [tests sur les trames MII](../rtl/tests/support/split_client_cases.rs) vérifient en IPv4 et IPv6 le maintien de la date, l’alarme puis le retour en strate 2 avec une date plus récente.

Le [test d’expiration](../rtl/tests/sync_state.rs) maintient artificiellement le servo verrouillé pour isoler la limite locale de 1 024 s. Il représente 64 sondages, franchit une limite d’ère NTP et vérifie l’expiration au premier pas de 2⁻³² s au-delà de cette limite. En exploitation, la perte de la source ou du verrouillage peut intervenir bien avant.

## Ordre des mesures et précision

Le servo exige un T4 strictement plus récent, y compris après un changement de serveur. Une différence modulaire de zéro ou d’au moins une demi-ère est écartée. Un saut commandé de l’horloge ouvre une nouvelle génération de mesures. Les réponses de la génération précédente restent exclues.

Les clients 8 et 32 bits bornent le délai aller-retour à la précision locale. Le [banc du client](../rtl/tests/support/ntp_rfc_client.rs) teste les délais négatifs, nuls et voisins de la limite pour quatre exposants locaux, en IPv4 et IPv6. À une précision de −24, le minimum vaut 256 unités de 2⁻³² s, soit environ 59,6 ns.

## Discipline de l’horloge et reprise

Le [banc du servo](../rtl/tests/support/ntp_rfc_discipline.rs) vérifie les transitions du profil à horloges séparées. Les seuils de la [RFC 5905 §11.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-11.3) et de son [annexe A.5.5.6](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.5.6) servent de référence. Les gains, la gestion de la panique et la restriction du saut au démarrage sont des choix du projet.

- Un calcul Rust sur 128 bits dérive la correction attendue à partir de la fréquence de 100 MHz. Le banc parcourt les 49 couples d’intervalles de sondage de 16 à 1 024 s, six durées entre mesures et les deux signes du décalage. Il mesure séparément la correction temporaire et le réglage de fréquence qui reste après son expiration.
- Le banc recherche le premier décalage qui sature la commande à ±500 ppm pendant l’acquisition, pour les intervalles de 16 à 128 s. Il teste les valeurs voisines, le changement de signe et le retour à zéro. Après 100 intervalles sans mesure fraîche, la correction temporaire a expiré et le réglage de fréquence reste en vigueur. La reprise ne doit intégrer qu’un intervalle au maximum.
- Une première correction de grande amplitude peut provoquer un saut d’acquisition. En service, le [saut confirmé](reports/r02-20270101/discipline/integration/confirmation/README.md) exige deux groupes de mesures récents et disjoints. Une nouvelle génération et une majorité revalidée sont obligatoires pour republier. Les [réponses en cours](reports/r02-20270101/discipline/integration/rewind/README.md) vérifient la cohérence de T2 et T3, y compris les annulations tardives. Au-delà de 1 000 s, PANIC prévaut. Sans confirmation, les mesures rejetées ne doivent pas repousser le délai de 900 s du repli progressif.
- Le [banc de convergence](reports/r02-20270101/discipline/slew/README.md) mesure séparément le retour en strate 2 et l’écart à une référence idéale. Pour ±1 s, les mesures restent sous 1 ms à partir de 3 632 ou 3 904 s selon la cadence.
- Après PANIC, deux corrections consécutives de la même génération doivent respecter les deux limites inclusives de 128 ms et du maximum entre 1 ms et trois fois la gigue. Le [rejeu Rust/Verilog](reports/r02-20270101/discipline/cosim.txt) couvre le silence, les doublons, les sélections vides, les seuils à une unité près et un rattrapage déjà actif. Les [simulations MII](reports/r02-20270101/discipline/publication/README.md) vérifient les deux signes et les deux familles en clair et signé.
- La [référence à quatre sources](reports/r02-20270101/discipline/fast/README.md) distingue la perte d’une source d’une panne totale. Avec le [client simulé](reports/r02-20270101/discipline/integration/cadence/README.md), un saut d’acquisition préalable modifie la cadence de revalidation après le saut de service. Le [banc MII](reports/r02-20270101/discipline/integration/replay/README.md) distingue une correction juste avant 512 s, un renouvellement sur le front d’échéance et un vrai dépassement.

## Cas limites et choix du FPGA

- **Perte de réponses.** Le filtre reçoit 8 192 événements entrelacés. Chacun des quatre amonts parcourt les 256 valeurs du registre de joignabilité sur huit sondages. Un autre scénario recalcule la dispersion et la gigue pour les 128 fenêtres où le dernier sondage a reçu une réponse.
- **Choix de la source.** Le banc calcule la distance de synchronisation sur 128 bits pour vérifier les arrondis et les saturations du circuit. La carte exige une distance strictement inférieure à 1,5 s. Le test de bascule franchit cette limite par le seul vieillissement de la mesure, à cheval sur deux ères.
- **Discipline de l’horloge.** Sur cette carte, le seuil de rejet d’un pic après verrouillage vaut le maximum entre 1 ms et trois fois la gigue. Le servo borne l’exposant de sondage entre 4 et 10. Les tests parcourent ses 256 valeurs d’entrée et distinguent la fin de la correction de phase après un intervalle et la perte du verrouillage après huit intervalles.
- **KoD RATE.** Avec un intervalle initial de 16 s, le client espace les requêtes de 32, 64, 128, 256, 512 puis 1 024 s. Les doublons ne comptent qu’une fois et une réponse valide conserve l’intervalle atteint. Un KoD reçu sans confirmation de l’émission locale reste sans effet si cette confirmation arrive après la fenêtre d’attente.
- **Authentification.** En IPv4 et IPv6, le banc MII modifie séparément chacun des 68 octets d’une réponse signée et recalcule les sommes de contrôle réseau. La réponse intacte doit encore être acceptée. Côté serveur, une requête avec une signature erronée ou un mauvais identifiant de clé doit laisser l’horodatage xleave disponible pour une seule utilisation valide.

## Périmètre

| Référence et filtre | Contrôle | Banc |
|---|---|---|
| [RFC 5905 §6](https://datatracker.ietf.org/doc/html/rfc5905#section-6) · `rfc5905_s6_` | Heures inconnues, T1 aléatoire et horodatages avant, pendant et après la limite d’ère, y compris avec sortie bloquée | [Client](../rtl/tests/support/ntp_rfc_client.rs), [serveur 8 bits](../rtl/tests/ntp_server.rs) et [échanges 32 bits](../rtl/tests/support/ntp_rfc_exchange.rs) |
| [RFC 5905 §7.2](https://datatracker.ietf.org/doc/html/rfc5905#section-7.2) · `rfc5905_s7_2_` | Minimum de dispersion appliqué à chaque saut des strates 1 à 15 et interaction avec les 256 valeurs de précision | [État de synchronisation](../rtl/tests/sync_state.rs) |
| [RFC 5905 §7.3](https://datatracker.ietf.org/doc/html/rfc5905#section-7.3) · `rfc5905_s7_3_` | LI, version et mode face au limiteur, ordre des octets des champs 16.16, précision, RefID IPv6, date de correction et reprise | [Serveur](../rtl/tests/ntp_server_native32.rs), [client](../rtl/tests/support/ntp_rfc_fields.rs), [synchronisation](../rtl/tests/client_sync.rs), [servo](../rtl/tests/servo.rs), [expiration](../rtl/tests/sync_state.rs) et [MII](../rtl/tests/support/split_client_cases.rs) |
| [RFC 5905 §7.4](https://datatracker.ietf.org/doc/html/rfc5905#section-7.4) · `rfc5905_s7_4_` | Codes expérimentaux et voisins de RATE, DENY et RSTR. Reprise distincte après un KoD RATE ou une réponse de strate 16. Avec quatre serveurs distincts, seul le serveur qui a émis un DENY ou RSTR valide est retiré. Le complément R02 couvre plusieurs associations vers le même serveur. | [Client](../rtl/tests/support/ntp_rfc_client.rs), [échanges](../rtl/tests/support/ntp_rfc_exchange.rs) et [complément R02](../rtl/tests/support/ntp_kod.rs) |
| [RFC 5905 §8](https://datatracker.ietf.org/doc/html/rfc5905#section-8) · `rfc5905_s8_` | T3 répété avec une origine correcte, indépendance des quatre amonts, précision locale, asymétrie, T1 confirmé, calcul d’offset sur plus de 64 bits, passage d’ère et contrôle de T4 à l’expiration. Le banc client combine des offsets de part et d’autre de la limite des intermédiaires 64 bits, jusqu’à une seconde de la demi-ère, avec plusieurs asymétries et temps de traitement. Le banc compare aussi l’arrondi du modèle FPGA sur 630 échanges avec des écarts pairs et impairs autour de zéro au passage d’ère. | [Client](../rtl/tests/support/ntp_rfc_client.rs), [horodatage](../rtl/tests/support/ntp_rfc_fields.rs) et [réception](../rtl/tests/support/ntp_rfc_poll.rs) |
| [RFC 5905 §9.1](https://datatracker.ietf.org/doc/html/rfc5905#section-9.1) · `rfc5905_s9_1_` | Validation des adresses, ports et origines sur quatre sondages ouverts. Si deux slots partagent la même adresse et les mêmes ports, le client sélectionne le premier slot avant de lire l’origine. La réponse destinée au second est écartée, puis son sondage expire. | [Client](../rtl/tests/support/ntp_rfc_fields.rs), [sondages concurrents](../rtl/tests/support/ntp_rfc_client.rs) et [MII et CMAC](../rtl/tests/support/ntp_rfc_wire.rs) |
| [RFC 5905 §9.2](https://datatracker.ietf.org/doc/html/rfc5905#section-9.2) · `rfc5905_s9_2_` | Aller-retour entre client et serveur, rejeu, heures invalides dans des réponses signées et rejet des 47 préfixes incomplets de l’en-tête NTP | [Client](../rtl/tests/support/ntp_rfc_fields.rs), [échanges](../rtl/tests/support/ntp_rfc_exchange.rs) et [MII](../rtl/tests/support/ntp_rfc_wire.rs) |
| [RFC 5905 annexe A.5.1.1](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.1.1) · `rfc5905_a5_1_1_` | Le client rejette une heure de référence ultérieure à T3 et garde le sondage ouvert. Il accepte une heure inconnue, antérieure ou égale à T3. Le banc vérifie aussi la comparaison au passage d’ère. | [Champs client](../rtl/tests/support/ntp_rfc_fields.rs) |
| [RFC 5905 §10](https://datatracker.ietf.org/doc/html/rfc5905#section-10) · `rfc5905_s10_` | Poids des huit rangs de délai, vieillissement, échantillons manquants et gigue par rapport au meilleur échantillon | [Filtre](../rtl/tests/clock_filter.rs) |
| [RFC 5905 annexe A.5.2](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.2) · `rfc5905_a5_2_` | Éviction, rejet des estimations plus anciennes et réacquisition après huit pertes | [Filtre](../rtl/tests/support/ntp_rfc_filter_matrix.rs) |
| [RFC 5905 §11.2](https://datatracker.ietf.org/doc/html/rfc5905#section-11.2) · `rfc5905_s11_2_` | Majorités opposées, seuil de rejet d’une source aberrante et combinaison avec des poids de 4, 2 et 1 | [Sélection](../rtl/tests/selection.rs) et [calcul indépendant](../rtl/tests/support/ntp_rfc_selection.rs) |
| [RFC 5905 annexe A.5.5.1](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.5.1) · `rfc5905_a5_5_1_` | Maintien du pair courant, changements de strate, perte et retour du consensus | [Sélection](../rtl/tests/support/ntp_rfc_selection.rs) |
| [RFC 5905 §11.2.1](https://datatracker.ietf.org/doc/html/rfc5905#section-11.2.1), [annexes A.5.5.2](https://datatracker.ietf.org/doc/html/rfc5905#appendix-A.5.5.2) et [A.5.5.3](https://datatracker.ietf.org/doc/html/rfc5905#appendix-A.5.5.3) · `rfc5905_s11_2_1_` | Distance, vieillissement, alarmes, majorité, boucles et dépendance envers la source retenue | [Sélection](../rtl/tests/selection.rs), [filtre](../rtl/tests/clock_filter.rs) et [synchronisation](../rtl/tests/client_sync.rs) |
| [RFC 5905 §11.2.3](https://datatracker.ietf.org/doc/html/rfc5905#section-11.2.3) · `rfc5905_s11_2_3_` | T4 strictement croissant, saut arrière, historique T3, décalage combiné, saturation et cohérence des champs lors d’un changement de pair | [Servo](../rtl/tests/servo.rs), [client](../rtl/tests/support/ntp_rfc_client.rs), [état](../rtl/tests/sync_state.rs) et [quatre sources](../rtl/tests/client_sync.rs) |
| [RFC 5905 §11.3](https://datatracker.ietf.org/doc/html/rfc5905#section-11.3) · `rfc5905_s11_3_` | Seuils, pics de gigue, changement de cadence, perte du verrouillage et reprise | [Servo](../rtl/tests/servo.rs) et [discipline](../rtl/tests/support/ntp_rfc_discipline.rs) |
| [RFC 5905 annexe A.5.5.6](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.5.6) · `rfc5905_a5_5_6_` | Saut initial, panique, attente de 900 s, saturation et inversion de la correction | [Discipline](../rtl/tests/support/ntp_rfc_discipline.rs) |
| [RFC 5905 §12](https://datatracker.ietf.org/doc/html/rfc5905#section-12) · `rfc5905_s12_` | Croissance de la dispersion à 15 ppm sur 1 024 s, arrondi au seuil du format 16.16 et contrôle des champs transmis dans les deux familles IP | [État de synchronisation](../rtl/tests/sync_state.rs) et [MII](../rtl/tests/support/ntp_rfc_wire.rs) |
| [RFC 5905 §13.1](https://datatracker.ietf.org/doc/html/rfc5905#section-13.1) · `rfc5905_s13_1_` | Dernière émission par amont, confirmations décalées, absentes ou permutées, saut d’horloge et changement d’ère. Après réouverture d’une association, l’ancienne confirmation TX, la réponse horaire et le KoD retardés restent sans effet. | [Sondages](../rtl/tests/support/ntp_rfc_poll.rs) |
| [RFC 5905 §13.2](https://datatracker.ietf.org/doc/html/rfc5905#section-13.2) · `rfc5905_s13_2_` | Historique des huit derniers sondages hors rafale, expiration unique, égalité de délais, cadence en rafale puis en régime normal | [Filtre](../rtl/tests/clock_filter.rs), [client](../rtl/tests/support/ntp_rfc_client.rs), [sondages](../rtl/tests/support/ntp_rfc_poll.rs) et [MII](../rtl/tests/support/ntp_rfc_wire.rs) |
| [RFC 5905 annexe A.5.3](https://datatracker.ietf.org/doc/html/rfc5905#appendix-A.5.3) · `rfc5905_a5_3_` | Construction de la réponse immédiate, ports UDP, version, mode, Poll et origine en alternant requêtes signées et classiques | [MII et CMAC](../rtl/tests/support/ntp_rfc_wire.rs) |
| [RFC 7822 §3](https://datatracker.ietf.org/doc/html/rfc7822#section-3) · `rfc7822_s3_` | Extensions jusqu’à la MTU, erreur UDP sur le dernier mot, intégrité de l’origine et du KoD, rejet des extensions signées invalides par le serveur mixte sans consommation de quota | [Client et serveur](../rtl/tests/support/ntp_rfc_client.rs) et [MII](../rtl/tests/support/ntp_rfc_auth.rs) |
| [RFC 8200 §8.1](https://www.rfc-editor.org/rfc/rfc8200.html#section-8.1) · `rfc8200_s8_1_` | Réponse amont avec checksum absent ou nul calculé. En IPv6, l’inversion individuelle des 16 bits du checksum empêche un KoD d’interrompre le sondage même si le CMAC reste valide. Le serveur mixte rejette les requêtes signées à checksum absent sans consommer le quota et accepte le zéro calculé encodé en `0xffff`. | [Client MII](../rtl/tests/support/ntp_rfc_wire.rs), [serveur MII](../rtl/tests/support/ntp_rfc_auth.rs) |
| [RFC 9109 §4](https://datatracker.ietf.org/doc/html/rfc9109#section-4) · `rfc9109_s4_` | Retour sur le port dynamique du client et conservation du quota par source, y compris sur MII avec IPv4, IPv6 et CMAC | [Serveur](../rtl/tests/ntp_server_native32.rs) et [MII](../rtl/tests/support/ntp_rfc_ports_and_modes.rs) |
| [RFC 8633 §3.2](https://datatracker.ietf.org/doc/html/rfc8633#section-3.2) · `rfc8633_s3_2_` | Perte de chaque amont et désaccord entre deux paires de sources | [Quatre sources](../rtl/tests/client_sync.rs) |
| [RFC 8633 §3.4](https://datatracker.ietf.org/doc/html/rfc8633#section-3.4) · `rfc8633_s3_4_` | Mode 6 désactivé sur le FPGA. Les messages courts, complets et signés ne reçoivent aucune réponse et préservent tout le quota des requêtes horaires | [MII et CMAC](../rtl/tests/support/ntp_rfc_wire.rs) |
| [RFC 8633 §3.7.1](https://www.rfc-editor.org/rfc/rfc8633.html#section-3.7.1) · `rfc8633_s3_7_1_` | Divergence progressive de deux groupes de sources suivant des échelles de temps différentes | [Chaîne de synchronisation](../rtl/tests/client_sync.rs) |
| [RFC 8633 §§5.5 et 5.6](https://www.rfc-editor.org/rfc/rfc8633.html#section-5.5) · `rfc8633_s5_5_` et `rfc8633_s5_6_` | Isolation des modes diffusion et symétrique | [MII](../rtl/tests/support/ntp_rfc_ports_and_modes.rs) |
| [RFC 8633 §5.4](https://datatracker.ietf.org/doc/html/rfc8633#section-5.4) · `rfc8633_s5_4_` | Inversion de chaque bit de l’origine, 256 valeurs de Poll, progression de RATE jusqu’au plafond local, refus des KoD expirés. Avec quatre adresses distinctes, l’amont qui émet RATE est resondé après 32 s et les trois autres poursuivent leur rafale à 2 s. | [Client](../rtl/tests/support/ntp_rfc_client.rs) et [sondages](../rtl/tests/support/ntp_rfc_poll.rs) |
| [RFC 4493 §§2.3 et 4](https://www.rfc-editor.org/rfc/rfc4493.html#section-2.3) · `rfc4493_s2_3_` et `rfc4493_s4_` | Sous-clés, accord entre calcul et chargement des clés, vecteurs officiels complets, vides et partiels | [MII et CMAC](../rtl/tests/support/ntp_rfc_wire.rs) et [authentification](../rtl/tests/support/ntp_rfc_auth.rs) |
| [RFC 1321 annexe A.5](https://www.rfc-editor.org/rfc/rfc1321.html#appendix-A.5) · `rfc1321_a5_` | Les cinq vecteurs officiels compatibles avec le MD5 à bloc unique qui produit le RefID IPv6 | [Chaîne de synchronisation](../rtl/tests/client_sync.rs) |
| [RFC 1321 §3](https://www.rfc-editor.org/rfc/rfc1321.html#section-3) · `rfc1321_s3_` | Vecteurs indépendants pour les 56 longueurs acceptées par le calcul à bloc unique, de 0 à 55 octets. Vérification du RefID après inversion individuelle des 128 bits d’une adresse IPv6 selon la RFC 5905 §7.3. | [Vecteurs RefID et MD5](../rtl/tests/support/ntp_refid_vectors.rs) |
| [RFC 1071 §2](https://www.rfc-editor.org/rfc/rfc1071.html#section-2) · `rfc1071_s2_` | Recomposition aux coupures paires et impaires, ordre des octets et remplissage du dernier mot | [Somme de contrôle](../rtl/tests/csum.rs) |
| [RFC 8573 §3](https://datatracker.ietf.org/doc/html/rfc8573#section-3) · `rfc8573_s3_` | Signatures calculées avec OpenSSL, identifiants aux extrémités et clés distinctes, intégrité UDP, altération et rejeu des réponses amont | [MII et CMAC](../rtl/tests/support/ntp_rfc_wire.rs) et [authentification](../rtl/tests/support/ntp_rfc_auth.rs) |
| [RFC 8573 §2](https://www.rfc-editor.org/rfc/rfc8573.html#section-2) | Le serveur mixte rejette un authentificateur MD5 historique calculé avec les mêmes octets de clé et le même en-tête NTP que le vecteur AES-CMAC accepté. Le test utilise deux identifiants provisionnés, en IPv4 et en IPv6. | [Vecteurs indépendants sur MII](../rtl/tests/support/ntp_rfc_wire.rs) |
| [RFC 9769 §2](https://datatracker.ietf.org/doc/html/rfc9769#section-2) · `rfc9769_s2_` | Perte de réponse, usage unique du T2, refus des signatures incorrectes, changement de port, T2 et T3 distincts et paire historique préservée après RATE | [Serveur](../rtl/tests/ntp_server_native32.rs), [historique](../rtl/tests/support/ntp_rfc_xleave.rs), [MII et CMAC](../rtl/tests/support/ntp_rfc_wire.rs) |
| [RFC 9769 §2](https://www.rfc-editor.org/rfc/rfc9769.html#section-2) · `rfc9769_s2_upstream_` | Le client passe du classique à l’entrelacé et utilise les T1, T2 et T4 de l’échange précédent. Le banc couvre l’origine erronée, le T3 répété avec un nouveau T2, deux pertes suivies d’un repli et les signatures qui couvrent les horodatages et les extensions en IPv4 et IPv6 | [Client](../rtl/tests/support/ntp_rfc_client.rs) et [MII et CMAC](../rtl/tests/support/ntp_rfc_auth.rs) |
| [RFC 5905 §7.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-7.3) et [RFC 8633 §3.7](https://www.rfc-editor.org/rfc/rfc8633.html#section-3.7) | Fenêtre UTC de LI 1 et LI 2, test après le rollover NTP de 2036, février 2100, correction ±1 seconde unique et publication NTP côté serveur scindé. | [État de synchronisation](../rtl/tests/sync_state.rs) et [serveur natif](../rtl/tests/ntp_server_native32.rs) |
| [RFC 8633 annexe A.4](https://www.rfc-editor.org/rfc/rfc8633.html#appendix-A.4) · `rfc8633_a4_` | Un vote LI 1 ou 2 exige au moins deux survivants et la majorité des amonts configurés. Une égalité, une perte de portée ou l’exclusion d’un falseticker peut annuler le vote. | [Sélection](../rtl/tests/selection.rs) |
| [RFC 9769 §5](https://datatracker.ietf.org/doc/html/rfc9769#section-5) · `rfc9769_s5_` | Un client qui recopie le T3 précédent reste en mode classique. Le client FPGA ignore une réponse entrelacée inattendue et peut encore accepter la réponse classique | [MII et CMAC](../rtl/tests/support/ntp_rfc_wire.rs) |
| [RFC 9769 §6](https://datatracker.ietf.org/doc/html/rfc9769#section-6) · `rfc9769_s6_` | Trois clients partagent deux emplacements. Pour les six ordres d’insertion, en IPv4 et en IPv6, le client évincé reçoit une réponse classique avec son ancien horodatage de référence, puis reprend en mode entrelacé avec le nouveau. Les tests couvrent aussi l’isolation des paires sur 16 collisions par famille et le rejeu d’une trame signée. | [Serveur](../rtl/tests/ntp_server_native32.rs), [cache xleave](../rtl/tests/support/ntp_rfc_xleave.rs), [MII et CMAC](../rtl/tests/support/ntp_rfc_wire.rs) |

## Réinitialisation à chaud et historique xleave

Le serveur natif efface les cookies et les confirmations TX des 2 048
ensembles xleave en 2 048 cycles, soit 40,96 µs à 50 MHz. Pendant cette
fenêtre, les réponses NTP restent en mode classique et ne remplissent
pas le cache. Un nouvel échange classique peut remplir le cache dès
la fin de l’effacement.

Le [test Rust](../rtl/tests/support/ntp_rfc_xleave.rs)
réutilise le cookie antérieur au reset en IPv4 et en IPv6, avec une
confirmation TX arrivée avant ou juste après le reset. Il vérifie une
requête pendant l’effacement, une requête après l’effacement et la
reprise entrelacée avec un SFD frais. Le stimulus de confirmation tardive
teste le serveur au niveau de son interface TX en simulation.
[RFC 9769 §2](https://www.rfc-editor.org/rfc/rfc9769.html#section-2)

```sh
cargo test --release -p ntp_fpga --test ntp_server_native32 -- rfc9769_s2_reset_requires
```

## Fragments IPv6 et récupération du chemin UDP

Le chemin natif 32 bits reconnaît un en-tête Fragment immédiatement suivi
d’UDP si l’offset et le bit M valent zéro. Il retire les huit octets de
l’en-tête du calcul de longueur UDP et traite ce datagramme de façon
indépendante. Les chaînes d’autres extensions et les fragments atomiques
non UDP restent hors du profil implémenté. Le [réassemblage IPv4 et IPv6
est reporté en R04 (P2)](feature-roadmap.md#r04--réassemblage-ipv4-et-ipv6-p2).
La [prise en charge étendue des options IPv4](feature-roadmap.md#r05--options-ipv4-p2)
et le [parcours des extensions IPv6](feature-roadmap.md#r06--extensions-ipv6-p2)
passent aussi en P2. IPsec (AH et ESP) est hors périmètre v1. La validation
des en-têtes admis est distincte des [extensions NTP de X1 et X2](reports/r02-20270101/extensions/README.md).
Les [essais de rejet et de reprise N01](reports/network-20261230/ip/README.md)
documentent le comportement exigé en v1. Ils ne démontrent pas le
réassemblage requis pour la conformité intégrale d’un hôte IP.

Le [banc Rust gigabit](../rtl/tests/support/native_gigabit_cases.rs) insère
un datagramme atomique entre deux fragments incomplets de mêmes adresses
et identifiant. Le serveur répond au datagramme atomique et à la requête
ordinaire qui suit. Un second test vérifie les en-têtes et charges
tronqués, une longueur IPv6 limitée à l’en-tête Fragment et un type suivant
sans protocole. Chaque datagramme valide qui suit reçoit une réponse.
[RFC 6946 §4](https://www.rfc-editor.org/rfc/rfc6946.html#section-4),
[RFC 8200 §4.5](https://www.rfc-editor.org/rfc/rfc8200.html#section-4.5)

```sh
cargo test --release -p ntp_fpga --test top_split32 -- rfc6946_s4_ rfc8200_s4_5_
```

## Classe de trafic, Flow Label et Hop Limit IPv6

Le [banc Rust gigabit](../rtl/tests/support/native_gigabit_cases.rs) balaie les
256 classes de trafic et fait varier le Flow Label entre zéro, tous les bits
à un et chaque bit isolé. Le checksum UDP reste celui du datagramme initial,
car ni la classe ni le Flow Label ne figurent dans le pseudo-en-tête. Le banc
vérifie la réponse NTP à chaque requête. [RFC 6437 §2](https://www.rfc-editor.org/rfc/rfc6437.html#section-2), [RFC 8200 §§3 et 8.1](https://www.rfc-editor.org/rfc/rfc8200.html#section-3)

Le test actif de réception locale compare les limites de sauts 1, 0 et
255. Avec Hop Limit zéro, le FPGA répond aux requêtes adressées à ses
adresses IPv6 globale et locale au lien. Une requête adressée à une autre
IP reste sans réponse. L’en-tête transmet le Hop Limit à ICMPv6, qui
continue d’exiger 255 pour les messages NDP.
[RFC 8200 §3](https://www.rfc-editor.org/rfc/rfc8200.html#section-3)

```sh
cargo test --release -p ntp_fpga --test top_split32 -- rfc8200_s3_local_ipv6
```

## Délimitation des en-têtes IPv4 et IPv6

Le [banc Rust gigabit](../rtl/tests/support/native_gigabit_cases.rs) alterne
des paquets IPv6 dont le champ Next Header vaut 59 et des requêtes UDP/NTP
ordinaires. Les octets après les en-têtes IPv6 sont des datagrammes UDP
valides dans les deux séries. Seule la série annoncée comme UDP reçoit des
réponses, et chaque trame suivante est traitée. [RFC 8200 §4.7](https://www.rfc-editor.org/rfc/rfc8200.html#section-4.7)

Le chemin natif traite les en-têtes IPv4 de 20 à 60 octets et vérifie leur
checksum complet. Il reconnaît les options NOP et EOL, saute les options
inconnues bien formées et rejette le routage à la source. Le récepteur
historique 8 bits conserve son en-tête fixe.

Le banc alterne des requêtes NTP ordinaires et des requêtes avec options
pour chaque valeur d’IHL de 6 à 15. Il exerce aussi une option qui chevauche
deux mots, des longueurs invalides, un octet non nul après EOL et un
checksum incorrect. Les requêtes valides après chaque variante doivent
recevoir leur réponse.
[RFC 1122 §3.2.1.8](https://www.rfc-editor.org/rfc/rfc1122.html#section-3.2.1.8)

```sh
cargo test --release -p ntp_fpga --test top_split32 -- rfc1122_s3_2_1_8
```

## Découverte de voisins IPv6 avant le sondage amont

Le [banc Rust MII](../rtl/tests/support/ntp_rfc_wire.rs) attend la
sollicitation du FPGA et envoie des annonces de voisin invalides. Ces
annonces ne libèrent aucun sondage NTP. Une annonce valide reçue en réponse à la sollicitation suivante
déclenche la requête NTP vers la bonne MAC. Les variantes couvrent le Hop
Limit, le checksum, le code, la longueur de l’option et la cible multicast.
[RFC 4861 §7.1.2](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.1.2)

Deux tests actifs vérifient que le client attend une nouvelle annonce
lorsqu’une annonce reçue pendant la résolution omet l’option Target
Link-Layer Address ou porte le drapeau Solicited vers une destination IPv6
multicast. Après l’annonce valide, la requête NTP part vers l’adresse MAC
apprise de l’option.
[RFC 4861 §7.2.5](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.2.5),
[RFC 4861 §7.1.2](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.1.2)

```sh
cargo test --release -p ntp_fpga --test top_split32 -- rfc4861_
```

Pour une **entrée déjà complète**, la [matrice de mise à jour](reports/r02-nd6-20270101/cache/README.md) distingue une confirmation sans option, un changement de MAC et la perte du rôle de routeur. Le [banc de sélection de la source](../rtl/tests/support/ntp_rfc_wire.rs#L1505) annonce R=1 sur le seul chemin passant par une passerelle. Les deux autres voisins sont des destinations directes. Les [essais MII du cache](reports/r02-nd6-20270101/cache/mii/README.md) vérifient séparément le comportement après R=0.

## Résolution ARP et sondage du serveur IPv4

Le [banc MII](../rtl/tests/support/ntp_rfc_wire.rs) vérifie que le client
NTP attend une réponse ARP valide avant de lancer son sondage amont.
Il varie un champ par essai, parmi les types et longueurs des adresses,
l’opération et l’adresse IP cible. La réponse valide à la nouvelle
sollicitation libère le sondage vers la bonne MAC. [RFC 826](https://www.rfc-editor.org/rfc/rfc826.html)

Le même banc envoie une sonde ARP avec adresse source IPv4 nulle vers une
adresse étrangère, puis vers celle du serveur. Le FPGA répond uniquement à
la seconde. Le test compare les adresses Ethernet et ARP, la destination
IPv4 nulle, le bourrage et le FCS. Cela couvre la réponse du titulaire de
l’adresse à une sonde entrante. [RFC 5227 §2.1.1](https://www.rfc-editor.org/rfc/rfc5227.html#section-2.1.1)

## Strate maximale utilisable et reprise publiée

Le [banc MII](../rtl/tests/support/ntp_rfc_wire.rs) fait passer la source
amont de la strate 14 à 15, puis revient à 14. Il vérifie la séquence
publiée 15 avec LI 0, 16 avec LI 3, puis 15 avec LI 0 dans les réponses IPv4
et IPv6. La date de référence reste celle du dernier ajustement pendant la
période non synchronisée et avance après la reprise. [RFC 5905 §7.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-7.3)

Quand la source sélectionnée est `fe80::99`, le même banc compare le
RefID des réponses NTPv4 IPv4 et IPv6 à `974b053a`, les quatre premiers
octets du MD5 calculé indépendamment sur les 16 octets réseau de l’adresse
amont. Il vérifie la valeur en strate 2, pendant l’alarme de
désynchronisation et après le retour en strate 2. [RFC 5905 §7.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-7.3)

Le cas AES-CMAC reproduit la séquence de strate 15, puis 16, puis 15.
Le banc vérifie l’ID de clé et recalcule le tag sur les 48 octets de
chaque réponse, dans les deux familles IP. Il vérifie ainsi que les
valeurs de LI, de strate et de date de référence émises pendant l’alarme
et après la reprise font partie de l’en-tête authentifié. [RFC 8573 §3](https://www.rfc-editor.org/rfc/rfc8573.html#section-3)

## Champs Poll et Precision des requêtes amont

Le [banc Rust du client natif](../rtl/tests/support/ntp_rfc_fields.rs)
vérifie les 256 valeurs binaires de Precision dans les requêtes IPv4 et
IPv6. Il vérifie l’encodage signé du paramètre local dans l’octet émis.
Le balayage inclut les valeurs extrêmes du champ. [RFC 5905 §7.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-7.3)

Un autre test vérifie l’exposant Poll annoncé après la réception de RATE.
L’intervalle passe de 64 à 128 secondes et la requête suivante annonce
Poll 7 malgré l’exposant 10 proposé par le serveur. Le cas est actif
en IPv4 et IPv6 sur le client 8 bits et le client natif 32 bits, avec ou
sans confirmation TX pour ce dernier.
[RFC 5905 §7.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-7.3)

```sh
cargo test --release -p ntp_fpga --test ntp_client -- rfc5905_s7_3_rate_backoff_is_reflected
```

## Mode entrelacé authentifié au passage d’ère

Le [banc MII](../rtl/tests/support/ntp_rfc_wire.rs) commence un échange
AES-CMAC avant le changement d’ère et enchaîne deux requêtes xleave après
le passage. Pour chaque famille IP, il vérifie le tag de chacune des
réponses ainsi que la provenance de T3. Le premier T3 entrelacé correspond
au SFD de la réponse précédente dans l’ancienne ère. Le suivant correspond
au SFD de la réponse précédente dans la nouvelle ère, avec une tolérance
de 45 ns dans le modèle MII. [RFC 9769 §2](https://www.rfc-editor.org/rfc/rfc9769.html#section-2)

## Paires xleave de deux clients partageant une clé

Le [banc MII](../rtl/tests/support/ntp_rfc_wire.rs) entrelace les requêtes de
deux clients qui ont des adresses distinctes et partagent le même ID et la
même clé AES-CMAC. Le second client présente le cookie du premier et reçoit
une réponse classique. Les deux clients retrouvent ensuite chacun leur
propre horodatage TX à partir de leur cookie, malgré le changement de port
entre sondages. Le banc joue les paires IPv4/IPv4, IPv6/IPv6, IPv4/IPv6 et
IPv6/IPv4. Il vérifie les EtherTypes, les adresses MAC de retour, les ports, les
tags et la correspondance avec le SFD précédent en IPv4 et IPv6.
[RFC 9769 §2](https://www.rfc-editor.org/rfc/rfc9769.html#section-2)

## Exclusion par la distance racine et reprise

Le [banc Rust client](../rtl/tests/client_sync.rs) garde les quatre amonts
joignables et cohérents pendant que leur dispersion racine annoncée passe
de 1,4 s à 1,6 s, puis à la valeur maximale du champ non signé 16.16. Après
renouvellement des mesures, le FPGA perd sa synchronisation et publie la
strate 16. La dernière référence reste stable en l’absence de source
admissible. Une dispersion de 1,4 s permet ensuite de retrouver la strate 2
et une date de référence plus récente. [RFC 5905 annexe A.5.5.3](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.5.3)

Le [banc de sélection](../rtl/tests/selection.rs) fait franchir
séparément la limite FPGA de 1,5 s par le délai aller-retour, la
dispersion locale, la gigue, l’âge, le délai racine signé et la dispersion
racine. Pour chaque terme, il vérifie une distance admissible sous la
limite, puis le rejet à la limite exacte et un quantum 32.32 au-dessus.
Après ces rejets, une mesure à un quantum sous la limite redevient
sélectionnable sous contre-pression. [RFC 5905 §11.2.1](https://www.rfc-editor.org/rfc/rfc5905.html#section-11.2.1)

## Maintien de la fréquence apprise au passage d’ère

Le [banc Rust du servo](../rtl/tests/support/ntp_rfc_discipline.rs) impose
une correction positive ou négative avant le passage d’ère et vérifie
chaque exposant de sondage de 4 à 10. À un intervalle, la correction de
phase expire et seule la fréquence apprise reste appliquée. À huit
intervalles, le signal de synchronisation tombe sans saut ni changement de
fréquence. Un ancien T4 répété avec un décalage modifié ne repousse aucune
échéance. Une nouvelle mesure relance la synchronisation. Les seuils de
maintien sont des choix du servo FPGA. [RFC 5905 §11.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-11.3)

## Confirmation TX ambiguë entre deux sondages

Le [banc Rust du client](../rtl/tests/support/ntp_rfc_client.rs) force le
même nonce dans deux sondages simultanés, un en IPv4 et un en IPv6. Une
confirmation TX portant ce nonce ambigu ne fournit T1 à aucun des deux
sondages. Le banc vérifie que les deux expirent sans échantillon, puis
confirme les deux nouveaux sondages dans l’ordre inverse. Les réponses
produisent des mesures distinctes à partir de leur T1 confirmé. La matrice
inclut un cas traversant le changement d’ère. Le traitement d’une
confirmation TX ambiguë relève du FPGA. [RFC 5905 §8](https://www.rfc-editor.org/rfc/rfc5905.html#section-8)

Le même banc place la confirmation au compteur d’attente 29, 30 ou 31
pour une réponse horaire et pour un KoD RATE en IPv4 et en IPv6. Une
confirmation à 29 laisse le temps de valider la réponse active. Aux deux
valeurs suivantes, cette réponse ne produit aucune mesure ni application
de RATE. La confirmation reste utilisable si la réponse est présentée
à nouveau pendant le même sondage. Ce délai et son pipeline sont
propres au client natif.

## Complément UDP et checksum nul calculé

Le [banc MII](../rtl/tests/support/ntp_rfc_wire.rs) prépare une réponse NTP
IPv6 dont le checksum UDP calculé vaut zéro et est transmis sous la forme
`0xffff`. Le T3 est ensuite corrigé sans réécrire le checksum UDP. Le
client rejette la correction sans complément et la réponse compensée dont
le champ UDP est remplacé par `0x0000`. La réponse compensée portant
`0xffff` clôt le sondage et livre un échantillon. Le banc joue ici le
rôle de l’émetteur qui met à jour le complément. [RFC 7821, annexe A](https://www.rfc-editor.org/rfc/rfc7821.html#appendix-A), [RFC 8200 §8.1](https://www.rfc-editor.org/rfc/rfc8200.html#section-8.1)

## Portée de la source IPv6 du sondage amont

Le [banc Rust MII](../rtl/tests/support/ntp_rfc_wire.rs) compare trois
destinations NTP. Pour une destination locale au lien, le FPGA utilise sa
source locale au lien. Pour une destination globale, il utilise sa source
globale aussi bien sur le même préfixe que via une passerelle. Dans le
dernier cas, la sollicitation NDP vise la passerelle locale au lien et le
sondage part vers sa MAC sans remplacer la destination IPv6 du serveur.
Le banc vérifie le checksum UDP et que la réponse doit provenir du serveur,
même si la MAC Ethernet est celle de la passerelle. Ce cas couvre la règle
de portée appliquée au profil statique. [RFC 6724 §5](https://www.rfc-editor.org/rfc/rfc6724.html#section-5)

## Réponses Echo ICMPv6 pendant le trafic NTP

Le [banc Rust gigabit](../rtl/tests/support/native_gigabit_cases.rs)
alterne des requêtes Echo ICMPv6 avec code invalide, des requêtes NTP
IPv4 ou IPv6 et des Echo valides vers les adresses locale au lien
et globale du FPGA. Il vérifie chaque réponse NTP et compare les Echo
Reply octet par octet. La source IPv6 du retour est la destination
IPv6 de la requête. Le checksum ICMPv6, l’identifiant, la séquence et
les données, y compris les tailles impaires et la taille nulle,
sont vérifiés. [RFC 4443 §§4.1–4.2](https://www.rfc-editor.org/rfc/rfc4443.html#section-4.2)

## Détection de doublon sur une adresse IPv6 assignée

Le [banc Rust gigabit](../rtl/tests/support/native_gigabit_cases.rs) envoie
des sondes DAD visant trois adresses qui partagent le même groupe de nœud
sollicité et la même MAC multicast. Le FPGA répond uniquement pour ses
adresses assignées. Si l’adresse globale est désactivée, seule l’adresse
locale au lien répond. Le banc vérifie l’adresse cible de l’annonce, la
destination tous-nœuds et le drapeau Solicited à zéro, ainsi que toutes les
réponses NTP intercalées sur l’adresse locale au lien. Ce cas couvre la
réponse du titulaire à une sonde DAD entrante. [RFC 4862 §5.4.3](https://www.rfc-editor.org/rfc/rfc4862.html#section-5.4.3), [RFC 4861 §7.2.4](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.2.4)

Le [DAD local du profil France](reports/r02-nd6-20270101/dad/README.md) vérifie aussi le rôle du demandeur selon la [RFC 4862 §5.4](https://www.rfc-editor.org/rfc/rfc4862.html#section-5.4). Le serveur attend le départ de sa propre sonde et l’expiration du délai avant de défendre l’adresse. Les [cas MII](reports/r02-nd6-20270101/dad/mii/README.md) distinguent les cibles de même groupe, une NS concurrente et une NA sans option d’adresse de liaison. Ils supposent que le réseau livre le multicast sans retour local des émissions. Aucun rapport MLD n’est émis.

## Adresse locale au lien dérivée de la MAC Ethernet

Le [banc Rust gigabit](../rtl/tests/support/native_gigabit_cases.rs)
vérifie les adresses issues de deux MAC qui diffèrent par le bit
universel/local. Les valeurs de référence sont indépendantes de la
fonction de dérivation du FPGA. Dans chaque cas, les requêtes NTP
adressées à la bonne IPv6 reçoivent une réponse depuis cette adresse
et les requêtes dont seul le bit universel/local de l’identifiant
IPv6 diffère sont rejetées. [RFC 2464 §§4–5](https://www.rfc-editor.org/rfc/rfc2464.html#section-5)

## Checksum IPv4 nul après décrémentation du TTL

Le [banc Rust gigabit](../rtl/tests/support/native_gigabit_cases.rs)
prépare trois en-têtes IPv4 dont le checksum devient `0x0000` après
décrémentation du TTL. Le banc joue ici le rôle du routeur et compare
le calcul incrémental au recalcul sur l’en-tête complet. Le récepteur
FPGA répond aux requêtes NTP dont l’en-tête donne une somme valide avec
`0x0000` ou `0xffff`. Il écarte les requêtes portant encore le checksum
antérieur au changement du TTL. Le checksum UDP reste identique.
[RFC 1624 §§3–5](https://www.rfc-editor.org/rfc/rfc1624.html#section-5)

## Identification d’IPv4 dans la trame Ethernet

Le banc Gigabit envoie des paires de requêtes NTP IPv4. Dans chaque paire, le
premier paquet conserve ses sommes IP et UDP valides et reçoit un FCS recalculé
après changement du champ Type. Les valeurs testées comprennent la longueur
réelle du paquet IP, les EtherTypes ARP et IPv6 et un EtherType expérimental.
Seule la requête suivante, dont le type est 0x0800, doit recevoir une réponse.
[RFC 894, Frame Format](https://www.rfc-editor.org/rfc/rfc894.html)

## Réutilisation de l’identifiant IPv4

Le banc Gigabit vérifie que plusieurs datagrammes atomiques NTP du même flux
avec un identifiant IPv4 identique reçoivent chacun une réponse. Il répète le
scénario pour les identifiants 0, 0x1234 et 0xffff, avec un premier fragment
incomplet du même flux et de même identifiant intercalé dans chaque groupe.
[RFC 6864 §4.1](https://www.rfc-editor.org/rfc/rfc6864.html#section-4.1)

## Marquage DSCP et ECN en IPv4

Le banc Gigabit exige une réponse NTP pour chacun des 64 DSCP avec ECN à zéro.
Un second cas part des marquages ECT(1) et ECT(0), puis compare le passage à CE
avec et sans recalcul du checksum IPv4. Les datagrammes UDP restent intacts.
Les réponses attendues correspondent aux paquets d’origine et aux paquets
marqués CE dont le checksum a été recalculé.
[RFC 2474 §3](https://www.rfc-editor.org/rfc/rfc2474.html#section-3),
[RFC 3168 §17](https://www.rfc-editor.org/rfc/rfc3168.html#section-17)

## Version, longueur d’en-tête et protocole IPv4

Le banc Gigabit essaie les 256 valeurs du champ Protocol avec les mêmes
formats d’en-tête et de charge UDP/NTP. Seule la valeur 17 doit produire
une réponse NTP. Un second test vérifie les cinq IHL inférieurs à 5 et
cinq numéros de version autres que 4. Une requête IPv4 valide suit chaque
variante et doit encore recevoir sa réponse.
[RFC 791 §3.1](https://www.rfc-editor.org/rfc/rfc791.html#section-3.1)

## Encapsulation Ethernet et longueur de charge IPv6

Le banc Gigabit exige l’EtherType 0x86dd pour les requêtes NTP IPv6.
Il vérifie aussi qu’une trame dont la charge UDP a la bonne taille ne reçoit
pas de réponse si la longueur IPv6 annoncée est trop courte ou dépasse la
trame reçue. Chaque variante est suivie d’une requête valide, qui doit
recevoir sa réponse.
[RFC 2464 §3](https://www.rfc-editor.org/rfc/rfc2464.html#section-3),
[RFC 8200 §3](https://www.rfc-editor.org/rfc/rfc8200.html#section-3)

## Port UDP fermé en IPv6

Le banc Gigabit envoie des datagrammes UDP valides sur le port 124 avec 0,
1, 2, 3, 48 et 1 400 octets de données, y compris des fragments atomiques. Le test attend pour chaque datagramme
un message ICMPv6 de type 1, code 4. Il vérifie la source et la destination
IPv6, le checksum ICMPv6 et la citation de l’en-tête IP original, y compris
la classe de trafic, le Flow Label et le Hop Limit. La citation doit être
complète si elle tient dans la réponse et limitée à 1 232 octets sinon,
pour respecter la MTU minimale de 1 280 octets. La requête NTP sur le
port 123 qui suit doit encore recevoir sa réponse.
[RFC 4443 §§2.2–2.4 et 3.1](https://www.rfc-editor.org/rfc/rfc4443.html#section-2.2)

Les deux cœurs natifs émettent cette erreur après validation complète
du datagramme UDP et de son checksum. Une mémoire conserve les octets à
citer, indépendamment du chemin NTP. Le débit global des erreurs est limité
à une réponse toutes les 100 ms. Le banc rejette les checksums altérés ou
nuls, les longueurs incohérentes, les sources non spécifiées, les destinations
multicast, les fragments non atomiques et les FCS invalides. Il vérifie
qu’une nouvelle requête NTP continue de recevoir sa réponse malgré le
limiteur ICMPv6. Le profil scindé réserve les ports dynamiques 49152–65535
aux réponses amont provenant du port 123, conformément à son admission UDP
existante. [RFC 4443 §2.4](https://www.rfc-editor.org/rfc/rfc4443.html#section-2.4)

Un test de concurrence bloque temporairement l’émission pendant une rafale
qui combine erreur de port, écho ICMPv6, découverte de voisins et NTP dans
les deux familles. Il vérifie les adresses et chaque octet des réponses de
contrôle, ainsi que l’absence de perte ou de doublon NTP.

```sh
cargo test --release -p ntp_fpga --test top_native32 --test top_split32 -- rfc4443_s3_1 rfc4443_s2_4 gigabit_icmp6_error_echo_and_nd
```

## Distinction entre T2 et T3 côté client

Le banc client IPv4 et IPv6 vérifie qu’une réponse portant le T3 précédent
reste un doublon lorsque T2 a changé. Le même sondage accepte ensuite
une réponse dont T2 répète la valeur initiale, mais dont T3 a avancé.
[RFC 5905 §8](https://www.rfc-editor.org/rfc/rfc5905.html#section-8)

## Reprise après huit sondages sans réponse valide

En IPv4 et IPv6, le banc client accepte une mesure, puis simule huit
sondages pour lesquels la seule réponse reçue porte l’origine du sondage
précédent. Chaque réponse tardive laisse le sondage ouvert. Chaque échéance
produit exactement un échec. La première réponse valide qui suit fournit
une nouvelle mesure. Le banc du filtre vérifie séparément le passage du
registre de joignabilité à zéro après huit échecs.
[RFC 5905 §10](https://www.rfc-editor.org/rfc/rfc5905.html#section-10),
[RFC 5905 §13.2](https://www.rfc-editor.org/rfc/rfc5905.html#section-13.2)

## Expiration d’une mesure à la limite de dispersion

Le banc du filtre vieillit la mesure de délai minimal jusqu’à la limite
de dispersion, avec et sans passage d’ère. Il exige que la mesure reste
sélectionnée un tick NTP avant le seuil et que la mesure de secours prenne
le relais au seuil et un tick après.
[RFC 5905 §10](https://www.rfc-editor.org/rfc/rfc5905.html#section-10)

## Bascule entre sources selon la distance racine

Le banc client-synchronisation garde les quatre amonts joignables et en
accord sur l’heure. Après une acquisition avec les quatre amonts, il fait
varier leur dispersion annoncée de sorte qu’un
seul amont à la fois respecte la limite de distance. Une fois le filtre
stabilisé à chaque phase, il vérifie la strate, le RefID, la dispersion publiée
et la progression de l’horodatage de référence. Le dernier changement ramène
la sélection au premier amont.
[RFC 5905, annexe A.5.5.3](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.5.3)

## Premier sondage xleave du client amont

Après un premier échange en mode classique sur chaque famille IP, le banc
client vérifie les champs du sondage suivant en mode xleave. Il attend
respectivement le T2 distant dans Origine, le T4 local dans Réception et
le T1 confirmé au SFD dans Émission. Le nonce envoyé lors du premier
sondage est distinct du T1 mesuré. Le test est actif pour le client
configuré en mode entrelacé.
[RFC 9769 §2, figure 1](https://www.rfc-editor.org/rfc/rfc9769.html#section-2)

```sh
cargo test --release -p ntp_fpga --test ntp_client -- rfc9769_s2_upstream_second_request
```

## Horodatage de référence au changement d’ère

Le client natif IPv4 et IPv6 compare la date de référence de la réponse
à T3 de part et d’autre du passage d’ère. Il écarte une date future sans
consommer le sondage, puis accepte une date passée, égale à T3 ou inconnue.
Le banc vérifie aussi le délai et l’offset de la mesure finalement retenue.
[RFC 5905 §§6 et 7.3, annexe A.5.1.1](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.1.1)

## Fenêtre d’annonce d’une seconde intercalaire

Le banc d’état fournit une annonce qualifiée en amont et vérifie le champ
LI autour de deux fins de mois UTC. Il attend LI 0 avant le dernier jour,
LI 1 ou LI 2 pendant ce jour et LI 0 après la transition. Le scénario
couvre juin 2015 et une suppression hypothétique en février 2028.
Il vérifie la fenêtre de publication. Les bancs à horloges séparées
valident aussi l’ajout ou le retrait effectif de la seconde. La mesure
physique du passage reste à effectuer.
[RFC 8633 §3.7](https://www.rfc-editor.org/rfc/rfc8633.html#section-3.7)

```sh
cargo test --release -p ntp_fpga --test sync_state -- rfc8633_s3_7_leap_warning
```

## Routage des réponses classiques dans un flux IPv4 et IPv6

Le banc MII alterne les familles IP, NTPv3 et NTPv4, ainsi que les requêtes
avec ou sans AES-CMAC. Il vérifie que chaque réponse reprend le port,
la version, le Poll et l’origine de sa propre requête. Il contrôle aussi
les adresses IP, l’adresse MAC de destination, l’EtherType et le tag CMAC
pour les réponses signées.
[RFC 5905, annexe A.5.3](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.3)

## Identifiants AES-CMAC hors de la plage provisionnée

Le banc MII vérifie les 22 bits de poids fort de l’identifiant sur le fil.
Chaque requête hors plage contient un tag valide pour une clé provisionnée
qui partagerait le même indice modulo 1 024. Le serveur doit écarter ces
identifiants, ainsi qu’un tag produit avec une autre clé, puis répondre
avec le bon identifiant et le bon tag à la requête valide qui suit.
Le scénario couvre IPv4 et IPv6.
[RFC 8573 §3](https://www.rfc-editor.org/rfc/rfc8573.html#section-3)

## Égalité des horodatages du client xleave

Le banc MII envoie une requête avec un cookie valide et des horodatages
Réception et Émission identiques. Il attend une réponse classique.
Une nouvelle requête qui distingue ces horodatages d’un tick utilise
le même cookie et doit récupérer le SFD du premier échange. Le scénario
est joué en IPv4 et en IPv6, avec et sans AES-CMAC.
[RFC 9769 §2](https://www.rfc-editor.org/rfc/rfc9769.html#section-2)

## Champ interne malformé dans une chaîne à la MTU

Le banc client natif construit une réponse avec le nombre maximal de
champs pour un paquet IP de 1 500 octets. Il remplace la longueur d’un
champ au début, au milieu ou juste avant le dernier champ par 0, 12
ou 65 532 octets. En IPv4 et en IPv6, chaque variante doit laisser le
sondage ouvert et la chaîne intacte qui suit doit fournir une mesure.
[RFC 7822 §3](https://www.rfc-editor.org/rfc/rfc7822.html#section-3)

Le serveur natif est testé avec quatre longueurs invalides dans des
requêtes de taille MTU, suivies de deux requêtes intactes de la même
source. Avec un quota d’une réponse par seconde, seule la première
requête valide doit recevoir l’heure et la seconde doit recevoir RATE.
Le banc vérifie les horodatages d’origine et la taille des réponses
en IPv4 et en IPv6.

## Redémarrage de la temporisation du servo après une correction

Le banc du servo présente un pic, puis une observation valide qui
redémarre la temporisation de 900 secondes. Le pic suivant reste sans
correction à l’ancienne échéance et un tick du compteur avant la nouvelle.
À la nouvelle échéance, le profil FPGA applique sa correction progressive
plafonnée. Le test couvre les deux signes et le passage d’ère.
[RFC 5905 §11.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-11.3)

## Nouvelle allocation de port après réactivation du client

Le banc client natif utilise le profil BoardFrance, en IPv4 et en IPv6.
Il désactive puis réactive la même association avec deux valeurs
d’entropie différentes. Il vérifie l’allocation d’un nouveau port
dynamique. Une réponse correspondant au sondage courant mais destinée à
l’ancien port laisse ce sondage ouvert. Le client accepte ensuite la même
réponse sur le port nouvellement alloué. Le même scénario est joué
après un KoD DENY ou RSTR. Une fois l’association réactivée, un KoD
avec l’origine courante mais destiné à l’ancien port ne l’arrête pas.
[RFC 9109 §4](https://www.rfc-editor.org/rfc/rfc9109.html#section-4),
[RFC 5905 §7.4](https://www.rfc-editor.org/rfc/rfc5905.html#section-7.4)

## Remplacement d’un amont avec réutilisation du port

Le banc client natif remplace l’amont d’un sondage actif et reproduit
la réallocation du même port local. Il vérifie que l’ancien amont
ne peut pas clore le nouveau sondage avec l’origine courante et que
le nouvel amont ne peut pas le clore avec l’origine précédente. Les
quatre transitions entre IPv4 et IPv6 sont couvertes.
[RFC 5905 §§8 et 9.1](https://www.rfc-editor.org/rfc/rfc5905.html#section-9.1)

## Taille minimale selon la position du champ sans MAC

Le client natif reçoit des chaînes de deux extensions. Dans chaque famille
IP, le banc teste les tailles de 12, 16, 20, 24, 28 et 32 octets en première
puis en dernière position. Le minimum attendu est de 16 octets avant une
autre extension et de 28 octets en fin de chaîne. Une réponse de base
valide est ensuite acceptée après chaque rejet.
[RFC 7822 §3](https://www.rfc-editor.org/rfc/rfc7822.html#section-3)

## Vérification d’un MAC qui couvre les extensions

Le test compare des réponses signées en IPv4 et en IPv6 avec un champ
de 16, 20, 24 ou 28 octets, puis avec deux champs à la MTU de 1 500 octets.
Il altère les valeurs des extensions, remplace le tag par un CMAC de
l’en-tête seul, change l’identifiant de clé ou tronque le tag. Chaque
variante laisse le sondage ouvert. Le paquet intact fournit une mesure.
Le client ignore la sémantique de ces types privés après avoir vérifié
la longueur et le tag de la réponse.
[RFC 8573 §3](https://www.rfc-editor.org/rfc/rfc8573.html#section-3),
[RFC 7822 §3](https://www.rfc-editor.org/rfc/rfc7822.html#section-3)

```sh
cargo test --release -p ntp_fpga --test top_split32 -- rfc8573_s3_upstream_authenticates_the_complete
```

## Isolation des clés entre associations amont

Le banc MII `rfc8573_s3_upstream_keys_and_authentication_are_isolated_by_association`
exerce les quatre slots, avec deux amonts signés partageant un identifiant mais
utilisant des clés distinctes, puis un amont classique et un amont signé dans
chaque famille IP. Il vérifie la taille des requêtes (48 ou 68 octets), le tag
émis, le rejet des tags issus de l’autre association, le mauvais identifiant,
le rejet d’une réponse sans MAC à un sondage signé et l’acceptation d’une
réponse valide, y compris avec une extension signée.

```sh
cargo test --release -p ntp_fpga --test top_split32 -- rfc8573_s3_upstream_keys_and_authentication_are_isolated_by_association
```
