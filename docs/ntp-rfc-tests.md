# Régressions NTP par RFC

Les tests Rust dont le nom commence par `rfc<numéro>_s<section>_` ou `rfc<numéro>_a<annexe>_` vérifient le modèle matériel en simulation. Les entrées réseau et les horloges sont synthétiques. Les scénarios couvrent le profil client et serveur du FPGA. Ils ne constituent pas une certification complète de conformité.

## Relancer les contrôles

La commande depuis la racine du dépôt sélectionne les 165 cas actifs NTP, CMAC, RefID et transport associé. Le test RFC 1071 de somme de contrôle UDP s’exécute dans le banc `csum` de la suite complète. L’option `--no-fail-fast` maintient l’exécution des autres bancs en cas d’échec.

```sh
cargo test --release -p ntp_fpga --test clock_filter --test client_sync --test ntp_client --test ntp_server --test ntp_server_native32 --test selection --test servo --test sync_state --test top_split32 --no-fail-fast -- rfc
```

Pour cibler une section, remplacer le dernier argument `rfc` par son préfixe, par exemple `rfc5905_s7_4_`. Pour retrouver un seul scénario, on peut aussi sélectionner le banc et le numéro de RFC.

```sh
cargo test --release -p ntp_fpga --test top_split32 -- rfc9769_
cargo test --release -p ntp_fpga --test ntp_server_native32 -- rfc9769_
cargo test --release -p ntp_fpga --test ntp_client --test ntp_server_native32 --test top_split32 -- rfc7822_ rfc9109_ rfc8573_ rfc5905_s9_2_crypto_nak
cargo test --release -p ntp_fpga --test clock_filter -- rfc5905_s13_2_
cargo test --release -p ntp_fpga --test selection -- rfc5905_s11_2_1_
cargo test --release -p ntp_fpga --test selection -- rfc_selection::
cargo test --release -p ntp_fpga --test servo -- rfc_discipline::
cargo test --release -p ntp_fpga --test ntp_client --test client_sync -- first_order_differences wire_metadata_is_independent ipv6_refid_uses_all single_block_md5
cargo test --release -p ntp_fpga --test csum -- rfc1071_section3_example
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
python3 -m unittest discover tools/golden/ntpclient
```

## Extensions, authentification et ports UDP

Le [banc client](../rtl/tests/support/ntp_rfc_client.rs) utilise les tailles de la [RFC 7822 §3](https://www.rfc-editor.org/rfc/rfc7822.html#section-3) pour remplir un paquet IP de 1 500 octets. La charge UDP vaut 1 472 octets en IPv4 et 1 452 en IPv6. Le test compare un champ unique et une chaîne de champs courts. Les clients 8 et 32 bits doivent attendre la fin du datagramme et rejeter une erreur UDP tardive. Le serveur renvoie 48 octets, même en cas de limitation. Le profil sans clé ignore les données suivant l’en-tête et ne valide pas la structure interne de chaque extension.

Le [banc MII](../rtl/tests/support/ntp_rfc_wire.rs) vérifie séparément le profil à clé partagée. Il n’accepte que 48 octets d’en-tête, 4 octets d’identifiant et 16 octets de signature. Une réponse de 48 à 67 octets, un crypto-NAK au sens de la [RFC 5905 §9.2](https://www.rfc-editor.org/rfc/rfc5905.html#section-9.2), une extension absente du calcul de signature ou des données après le MAC ne doivent produire aucune mesure ni appliquer un KoD. Une réponse valide doit encore pouvoir clore le même sondage.

La [RFC 9109 §4](https://www.rfc-editor.org/rfc/rfc9109.html#section-4) recommande la randomisation du port source côté client. Le [serveur 32 bits](../rtl/tests/ntp_server_native32.rs) est testé face à ces clients sur les 16 384 ports de 49 152 à 65 535 pour chaque famille IP. Changer de port conserve le quota de la source. Une réponse RATE doit revenir sur le port de la requête concernée. Le client amont du FPGA conserve son port fixe 123.

## Périmètre des RFC

| RFC | Fonctions exercées en Rust | Fonctions ou exigences hors du profil actuel |
|---|---|---|
| 5905 | Formats, modes client et serveur, KoD, échanges amont, filtre, sélection, discipline et sondage | Modes symétrique, diffusion et manycast, association dynamique, gestion effective des secondes intercalaires et algorithme complet de discipline de référence |
| 4493 / 8573 | Calcul AES-CMAC et authentification NTP par clé prépartagée | La production calcule le CMAC sur l’en-tête fixe de 48 octets. Les messages NTP authentifiés avec extensions exigeraient de traiter une taille variable. |
| 7822 | Réception et vidage des extensions inconnues sans clé jusqu’à la MTU | Le profil sans clé traite la suite de l’en-tête comme des octets opaques. Il ne valide pas chaque longueur de champ et le profil signé ne traite pas les extensions. |
| 8633 | Redondance et divergences d’amonts, limitation et KoD, isolement des modes de contrôle | Politique d’exploitation, surveillance, règles externes d’accès et cohérence de la politique de seconde intercalaire entre serveurs |
| 9109 | Réponses aux clients utilisant des ports source dynamiques | Le client amont utilise le port UDP 123. Les tests de compatibilité côté serveur n’exercent pas la randomisation côté client FPGA. |
| 9769 | Serveur en mode entrelacé, repli classique, pertes, cache, changement de port et horodatages MII | Le client amont utilise le mode classique. Les modes entrelacés symétrique et diffusion sont absents. |
| 8200 §8.1 | Checksum UDP obligatoire sur les réponses NTP IPv6 | Le banc couvre la réception UDP NTP sans encapsulation de tunnel. |
| 1321 / 1071 | Vecteurs du MD5 à bloc unique pour le RefID IPv6 et calcul de la somme de contrôle Internet | MD5 est utilisé pour l’identifiant IPv6. Le flux d’authentification NTP utilise AES-CMAC. |

Les vecteurs IPv6 calculent le RefID sur les 16 octets réseau et vérifient les adresses globales, locales au lien et à représentation IPv4. Les tests client balaient les trois chemins de réception avec des différences d’horodatage signées dont la somme dépasse 64 bits. Ils vérifient le maintien des champs réseau 16.16 et le décodage de la précision sur les versions 3 et 4. Voir la [RFC 5905 §§6–8](https://www.rfc-editor.org/rfc/rfc5905.html#section-6).

## Matrices de sondage, de filtrage et d’état publié

- **Sondages.** Le [banc de cadence](../rtl/tests/support/ntp_rfc_poll_matrix.rs) parcourt 256 suites de quatre sondages par famille IP et par chemin client. Chaque sondage peut recevoir une mesure, expirer, recevoir `INIT` ou recevoir `RATE`. Les 1 536 suites vérifient l’instant du sondage suivant, le compte des réponses et des pertes, le passage de la rafale initiale au régime normal et le plafond du recul. Le banc vérifie aussi la désactivation et la réactivation après `RATE`, `DENY` et `RSTR`, avec rejet du rejeu après réactivation.
- **Filtre.** Le [modèle à fenêtres glissantes](../rtl/tests/support/ntp_rfc_filter_matrix.rs) compare chaque sortie du FPGA à un modèle Rust qui trie les mesures par délai. Les 5 040 permutations précèdent chacune une nouvelle mesure de meilleur délai. Une séquence de 4 096 événements ajoute quatre sources, des pertes, des strates et indicateurs LI variés, des égalités, des décalages signés extrêmes et des dispersions hors limites. Des cas ciblés vérifient le vieillissement à 15 ppm et l’éviction autour du retour du compteur.
- **État annoncé.** Le [banc de publication](../rtl/tests/support/ntp_rfc_sync_matrix.rs) compare 4 096 ensembles de champs à un calcul sur 128 bits. Il balaye les 256 valeurs de strate amont avec et sans verrouillage, et vérifie que l’expiration repose sur la dernière correction publiée malgré un âge de mesure différent.

### Date de référence pendant la seconde zéro

L’arrondi de `Reference Timestamp` à la seconde entière produisait zéro lors d’une correction dans la première seconde d’une ère. Le FPGA encode désormais ce seul résultat à un tick NTP. Le test `rfc5905_s6_synchronised_reference_time_is_known_in_second_zero` vérifie le marqueur. La résolution d’une seconde reste en vigueur pour les autres corrections. [RFC 5905 §6](https://www.rfc-editor.org/rfc/rfc5905.html#section-6)

## Pertes et reprise du mode entrelacé

Le [banc Rust xleave](../rtl/tests/support/ntp_rfc_xleave.rs) vérifie que le serveur associe une seule fois son heure de réception T2 à l’heure d’émission réellement confirmée pour la même réponse, conformément à la [RFC 9769 §2](https://www.rfc-editor.org/rfc/rfc9769.html#section-2).

- Le client simulé conserve le T2 de la dernière réponse reçue. Sur cinq sondages, le banc explore 1 024 combinaisons de quatre événements possibles par sondage. L’échange aboutit, la requête se perd, la réponse se perd après émission ou la transmission reste sans confirmation. Le banc contrôle chaque réponse, puis exige le retour au mode entrelacé au plus tard au deuxième échange réussi, y compris au passage d’ère.
- Le banc inverse séparément les 64 bits du champ Origin. Il vérifie qu’une erreur ne consomme pas la paire valide. Il teste les deux ordres de lecture des deux entrées du cache, leur expiration à 2 048 s et 16 paires d’adresses IPv4 qui partagent le même emplacement. La capacité et la durée de conservation sont des choix du FPGA.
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
- Une première correction de grande amplitude peut provoquer un saut unique. Après acquisition, une erreur supérieure à 1 000 s entraîne l’état de panique. Les mesures rejetées ne doivent pas repousser le délai de 900 s. Un décalage persistant de 1 s est ensuite corrigé progressivement et la reprise avec une mesure valide réarme le délai.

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
| [RFC 5905 §7.4](https://datatracker.ietf.org/doc/html/rfc5905#section-7.4) · `rfc5905_s7_4_` | Codes expérimentaux et voisins de RATE, DENY et RSTR. Reprise distincte après un KoD RATE ou une réponse de strate 16 | [Client](../rtl/tests/support/ntp_rfc_client.rs) et [échanges](../rtl/tests/support/ntp_rfc_exchange.rs) |
| [RFC 5905 §8](https://datatracker.ietf.org/doc/html/rfc5905#section-8) · `rfc5905_s8_` | T3 répété avec une origine correcte, indépendance des quatre amonts, précision locale, asymétrie, T1 confirmé, calcul d’offset sur plus de 64 bits, passage d’ère et contrôle de T4 à l’expiration | [Client](../rtl/tests/support/ntp_rfc_client.rs), [horodatage](../rtl/tests/support/ntp_rfc_fields.rs) et [réception](../rtl/tests/support/ntp_rfc_poll.rs) |
| [RFC 5905 §9.1](https://datatracker.ietf.org/doc/html/rfc5905#section-9.1) · `rfc5905_s9_1_` | Adresses et ports du sondage, inversion individuelle des bits de l’adresse et du port source, mauvais port de destination et datagramme vide sur MII | [Client](../rtl/tests/support/ntp_rfc_fields.rs) et [MII et CMAC](../rtl/tests/support/ntp_rfc_wire.rs) |
| [RFC 5905 §9.2](https://datatracker.ietf.org/doc/html/rfc5905#section-9.2) · `rfc5905_s9_2_` | Aller-retour entre client et serveur, rejeu, heures invalides dans des réponses signées et rejet des 47 préfixes incomplets de l’en-tête NTP | [Client](../rtl/tests/support/ntp_rfc_fields.rs), [échanges](../rtl/tests/support/ntp_rfc_exchange.rs) et [MII](../rtl/tests/support/ntp_rfc_wire.rs) |
| [RFC 5905 §10](https://datatracker.ietf.org/doc/html/rfc5905#section-10) · `rfc5905_s10_` | Poids des huit rangs de délai, vieillissement, échantillons manquants et gigue par rapport au meilleur échantillon | [Filtre](../rtl/tests/clock_filter.rs) |
| [RFC 5905 annexe A.5.2](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.2) · `rfc5905_a5_2_` | Éviction, rejet des estimations plus anciennes et réacquisition après huit pertes | [Filtre](../rtl/tests/support/ntp_rfc_filter_matrix.rs) |
| [RFC 5905 §11.2](https://datatracker.ietf.org/doc/html/rfc5905#section-11.2) · `rfc5905_s11_2_` | Majorités opposées, seuil de rejet d’une source aberrante et combinaison avec des poids de 4, 2 et 1 | [Sélection](../rtl/tests/selection.rs) et [calcul indépendant](../rtl/tests/support/ntp_rfc_selection.rs) |
| [RFC 5905 annexe A.5.5.1](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.5.1) · `rfc5905_a5_5_1_` | Maintien du pair courant, changements de strate, perte et retour du consensus | [Sélection](../rtl/tests/support/ntp_rfc_selection.rs) |
| [RFC 5905 §11.2.1](https://datatracker.ietf.org/doc/html/rfc5905#section-11.2.1), [annexes A.5.5.2](https://datatracker.ietf.org/doc/html/rfc5905#appendix-A.5.5.2) et [A.5.5.3](https://datatracker.ietf.org/doc/html/rfc5905#appendix-A.5.5.3) · `rfc5905_s11_2_1_` | Distance, vieillissement, alarmes, majorité, boucles et dépendance envers la source retenue | [Sélection](../rtl/tests/selection.rs), [filtre](../rtl/tests/clock_filter.rs) et [synchronisation](../rtl/tests/client_sync.rs) |
| [RFC 5905 §11.2.3](https://datatracker.ietf.org/doc/html/rfc5905#section-11.2.3) · `rfc5905_s11_2_3_` | T4 strictement croissant, saut arrière, historique T3, décalage combiné, saturation et cohérence des champs lors d’un changement de pair | [Servo](../rtl/tests/servo.rs), [client](../rtl/tests/support/ntp_rfc_client.rs), [état](../rtl/tests/sync_state.rs) et [quatre sources](../rtl/tests/client_sync.rs) |
| [RFC 5905 §11.3](https://datatracker.ietf.org/doc/html/rfc5905#section-11.3) · `rfc5905_s11_3_` | Seuils, pics de gigue, changement de cadence, perte du verrouillage et reprise | [Servo](../rtl/tests/servo.rs) et [discipline](../rtl/tests/support/ntp_rfc_discipline.rs) |
| [RFC 5905 annexe A.5.5.6](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.5.6) · `rfc5905_a5_5_6_` | Saut initial, panique, attente de 900 s, saturation et inversion de la correction | [Discipline](../rtl/tests/support/ntp_rfc_discipline.rs) |
| [RFC 5905 §12](https://datatracker.ietf.org/doc/html/rfc5905#section-12) · `rfc5905_s12_` | Croissance de la dispersion à 15 ppm sur 1 024 s, arrondi au seuil du format 16.16 et contrôle des champs transmis dans les deux familles IP | [État de synchronisation](../rtl/tests/sync_state.rs) et [MII](../rtl/tests/support/ntp_rfc_wire.rs) |
| [RFC 5905 §13.1](https://datatracker.ietf.org/doc/html/rfc5905#section-13.1) · `rfc5905_s13_1_` | Dernière émission par amont, confirmations décalées, absentes ou permutées, saut d’horloge et changement d’ère | [Sondages](../rtl/tests/support/ntp_rfc_poll.rs) |
| [RFC 5905 §13.2](https://datatracker.ietf.org/doc/html/rfc5905#section-13.2) · `rfc5905_s13_2_` | Historique des huit derniers sondages hors rafale, expiration unique, égalité de délais, cadence en rafale puis en régime normal | [Filtre](../rtl/tests/clock_filter.rs), [client](../rtl/tests/support/ntp_rfc_client.rs), [sondages](../rtl/tests/support/ntp_rfc_poll.rs) et [MII](../rtl/tests/support/ntp_rfc_wire.rs) |
| [RFC 5905 annexe A.5.3](https://datatracker.ietf.org/doc/html/rfc5905#appendix-A.5.3) · `rfc5905_a5_3_` | Construction de la réponse immédiate, ports UDP, version, mode, Poll et origine en alternant requêtes signées et classiques | [MII et CMAC](../rtl/tests/support/ntp_rfc_wire.rs) |
| [RFC 7822 §3](https://datatracker.ietf.org/doc/html/rfc7822#section-3) · `rfc7822_s3_` | Extensions jusqu’à la MTU, erreur UDP sur le dernier mot, intégrité de l’origine et du KoD, rejet des extensions par le serveur mixte sans consommation de quota | [Client et serveur](../rtl/tests/support/ntp_rfc_client.rs) et [MII](../rtl/tests/support/ntp_rfc_auth.rs) |
| [RFC 8200 §8.1](https://www.rfc-editor.org/rfc/rfc8200.html#section-8.1) · `rfc8200_s8_1_` | Réponse amont avec checksum absent en IPv4 et IPv6, puis checksum nul calculé transmis sous la forme `0xffff` en IPv6 | [MII](../rtl/tests/support/ntp_rfc_wire.rs) |
| [RFC 9109 §4](https://datatracker.ietf.org/doc/html/rfc9109#section-4) · `rfc9109_s4_` | Retour sur le port dynamique du client et conservation du quota par source, y compris sur MII avec IPv4, IPv6 et CMAC | [Serveur](../rtl/tests/ntp_server_native32.rs) et [MII](../rtl/tests/support/ntp_rfc_ports_and_modes.rs) |
| [RFC 8633 §3.2](https://datatracker.ietf.org/doc/html/rfc8633#section-3.2) · `rfc8633_s3_2_` | Perte de chaque amont et désaccord entre deux paires de sources | [Quatre sources](../rtl/tests/client_sync.rs) |
| [RFC 8633 §3.4](https://datatracker.ietf.org/doc/html/rfc8633#section-3.4) · `rfc8633_s3_4_` | Mode 6 désactivé sur le FPGA. Les messages courts, complets et signés ne reçoivent aucune réponse et préservent tout le quota des requêtes horaires | [MII et CMAC](../rtl/tests/support/ntp_rfc_wire.rs) |
| [RFC 8633 §3.7.1](https://www.rfc-editor.org/rfc/rfc8633.html#section-3.7.1) · `rfc8633_s3_7_1_` | Divergence progressive de deux groupes de sources suivant des échelles de temps différentes | [Chaîne de synchronisation](../rtl/tests/client_sync.rs) |
| [RFC 8633 §§5.5 et 5.6](https://www.rfc-editor.org/rfc/rfc8633.html#section-5.5) · `rfc8633_s5_5_` et `rfc8633_s5_6_` | Isolation des modes diffusion et symétrique | [MII](../rtl/tests/support/ntp_rfc_ports_and_modes.rs) |
| [RFC 8633 §5.4](https://datatracker.ietf.org/doc/html/rfc8633#section-5.4) · `rfc8633_s5_4_` | Inversion de chaque bit de l’origine, 256 valeurs de Poll, progression de RATE jusqu’au plafond local, refus des KoD expirés | [Client](../rtl/tests/support/ntp_rfc_client.rs) et [sondages](../rtl/tests/support/ntp_rfc_poll.rs) |
| [RFC 4493 §§2.3 et 4](https://www.rfc-editor.org/rfc/rfc4493.html#section-2.3) · `rfc4493_s2_3_` et `rfc4493_s4_` | Sous-clés, accord entre calcul et chargement des clés, vecteurs officiels complets, vides et partiels | [MII et CMAC](../rtl/tests/support/ntp_rfc_wire.rs) et [authentification](../rtl/tests/support/ntp_rfc_auth.rs) |
| [RFC 1321 annexe A.5](https://www.rfc-editor.org/rfc/rfc1321.html#appendix-A.5) · `rfc1321_a5_` | Les cinq vecteurs officiels compatibles avec le MD5 à bloc unique qui produit le RefID IPv6 | [Chaîne de synchronisation](../rtl/tests/client_sync.rs) |
| [RFC 8573 §3](https://datatracker.ietf.org/doc/html/rfc8573#section-3) · `rfc8573_s3_` | Signatures calculées avec OpenSSL, identifiants aux extrémités et clés distinctes, intégrité UDP, altération et rejeu des réponses amont | [MII et CMAC](../rtl/tests/support/ntp_rfc_wire.rs) et [authentification](../rtl/tests/support/ntp_rfc_auth.rs) |
| [RFC 9769 §2](https://datatracker.ietf.org/doc/html/rfc9769#section-2) · `rfc9769_s2_` | Perte de réponse, usage unique du T2, refus des signatures incorrectes, changement de port, T2 et T3 distincts et paire historique préservée après RATE | [Serveur](../rtl/tests/ntp_server_native32.rs), [historique](../rtl/tests/support/ntp_rfc_xleave.rs), [MII et CMAC](../rtl/tests/support/ntp_rfc_wire.rs) |
| [RFC 9769 §5](https://datatracker.ietf.org/doc/html/rfc9769#section-5) · `rfc9769_s5_` | Un client qui recopie le T3 précédent reste en mode classique. Le client FPGA ignore une réponse entrelacée inattendue et peut encore accepter la réponse classique | [MII et CMAC](../rtl/tests/support/ntp_rfc_wire.rs) |
| [RFC 9769 §6](https://datatracker.ietf.org/doc/html/rfc9769#section-6) · `rfc9769_s6_` | Éviction par trois clients partageant deux emplacements et rejeu d’une trame signée à l’identique en IPv4 et IPv6. Reprise avec le nouvel horodatage | [Serveur](../rtl/tests/ntp_server_native32.rs), [MII et CMAC](../rtl/tests/support/ntp_rfc_wire.rs) |
