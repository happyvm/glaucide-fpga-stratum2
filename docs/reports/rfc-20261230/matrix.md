# Matrice des régressions RFC

<!-- Générée par matrix.py à partir de rules/*.psv et replay.txt. -->

[Méthode et limites](README.md) · 293 correspondances pour 281 scénarios. Le signe ✓ indique une exécution réussie du test. La conformité reste à examiner par exigence.

[768](#rfc-768) · [791](#rfc-791) · [826](#rfc-826) · [894](#rfc-894) · [1071](#rfc-1071) · [1122](#rfc-1122) · [1305](#rfc-1305) · [1321](#rfc-1321) · [1624](#rfc-1624) · [2464](#rfc-2464) · [2474](#rfc-2474) · [3168](#rfc-3168) · [4291](#rfc-4291) · [4330](#rfc-4330) · [4443](#rfc-4443) · [4493](#rfc-4493) · [4861](#rfc-4861) · [4862](#rfc-4862) · [5227](#rfc-5227) · [5905](#rfc-5905) · [6056](#rfc-6056) · [6437](#rfc-6437) · [6724](#rfc-6724) · [6864](#rfc-6864) · [6946](#rfc-6946) · [7821](#rfc-7821) · [7822](#rfc-7822) · [8200](#rfc-8200) · [8573](#rfc-8573) · [8633](#rfc-8633) · [9109](#rfc-9109) · [9748](#rfc-9748) · [9769](#rfc-9769)

## RFC 768

### [RFC 768 · Fields](https://www.rfc-editor.org/rfc/rfc768.html#page-2)

- **DESCRIPTION** · En IPv4, zéro dénote une somme UDP absente et 0xFFFF représente une somme calculée nulle.
  - Serveur IPv4 avec authentification · [`udp_rx32::run L122`](../../../rtl/src/udp_rx32.rs#L122), [`udp_rx32::run L204`](../../../rtl/src/udp_rx32.rs#L204)
  - [`rfc768_s1_signed_ipv4_server_accepts_absent_and_encoded_zero_checksum`](../../../rtl/tests/support/ntp_rfc_auth.rs#L805) · [top_split32 ✓](replay.txt#L289)
  - Accepter les deux encodages légitimes et préserver la validation de la signature.
  - *Limite* · Le texte original ne numérote pas cette rubrique.

## RFC 791

### [RFC 791 · 3.1](https://www.rfc-editor.org/rfc/rfc791.html#section-3.1)

- **DESCRIPTION** · La version vaut 4 et la longueur d’en-tête est au moins cinq mots.
  - Réception IPv4 · [`ip_rx32::run L160`](../../../rtl/src/ip_rx32.rs#L160)
  - [`rfc791_s3_1_ipv4_ihl_below_five_or_wrong_version_cannot_dispatch_ntp`](../../../rtl/tests/support/native_gigabit_cases.rs#L1206) · [top_native32 ✓](replay.txt#L240), [top_split32 ✓](replay.txt#L299)
  - Rejeter les versions étrangères testées et les longueurs de zéro à quatre, conserver les témoins valides.

- **DESCRIPTION** · Le numéro de protocole désigne le destinataire de la charge IP.
  - Remise à UDP pour NTP · [`ip_rx32::run L241`](../../../rtl/src/ip_rx32.rs#L241)
  - [`rfc791_s3_1_only_ipv4_udp_protocol_dispatches_ntp`](../../../rtl/tests/support/native_gigabit_cases.rs#L1188) · [top_native32 ✓](replay.txt#L241), [top_split32 ✓](replay.txt#L300)
  - Parmi les 256 valeurs, seul UDP déclenche une réponse NTP. Le top scindé émet aussi une erreur ICMP de protocole inaccessible avec la première citation.
  - *Limite* · Le numéro 17 relève du registre des protocoles.

## RFC 826

### [RFC 826 · Packet Reception](https://www.rfc-editor.org/rfc/rfc826.html)

- **DESCRIPTION** · Vérifier le matériel, le protocole et le destinataire avant de traiter la réponse ARP.
  - Résolution de l’amont IPv4 · [`arp32::run L202`](../../../rtl/src/arp32.rs#L202), [`arp32::run L208`](../../../rtl/src/arp32.rs#L208)
  - [`rfc826_reception_invalid_arp_reply_fields_do_not_release_the_ntp_poll`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1417) · [top_split32 ✓](replay.txt#L309)
  - Altérer séparément six champs et vérifier que la sonde attend la résolution correcte.
  - *Limite* · Apprentissage sur réponse sollicitée seulement, politique plus restrictive que l’algorithme historique.

## RFC 894

### [RFC 894 · Frame Format](https://www.rfc-editor.org/rfc/rfc894.html)

- **DESCRIPTION** · IPv4 sur Ethernet utilise le type 0x0800.
  - Réception Ethernet · [`eth_rx32::run L67`](../../../rtl/src/eth_rx32.rs#L67)
  - [`rfc894_frame_format_ipv4_ntp_requires_the_ipv4_ethertype`](../../../rtl/tests/support/native_gigabit_cases.rs#L1293) · [top_native32 ✓](replay.txt#L247), [top_split32 ✓](replay.txt#L324)
  - Les autres types testés ne remettent pas la charge IPv4 à NTP.

## RFC 1071

### [RFC 1071 · 1](https://www.rfc-editor.org/rfc/rfc1071.html#section-1)

- **DESCRIPTION** · La vérification porte sur tous les mots de l’en-tête IPv4, somme incluse.
  - Réception IPv4 avec options · [`ip_rx32::run L221`](../../../rtl/src/ip_rx32.rs#L221)
  - [`rfc1071_ipv4_checksum_includes_every_option_word_under_stalls`](../../../rtl/tests/ipv4_native32.rs#L13) · [ipv4_native32 ✓](replay.txt#L41)
  - Alterner de zéro à dix mots d’options et bloquer la sortie pour UDP et ICMP.
  - *Limite* · Le domaine couvert par la somme dépend aussi de la définition de l’en-tête IPv4.

### [RFC 1071 · 2](https://www.rfc-editor.org/rfc/rfc1071.html#page-2)

- **DESCRIPTION** · Les sommes partielles se composent en respectant la parité des octets.
  - Calcul de la somme Internet · [`csum32::run L127`](../../../rtl/src/csum32.rs#L127), [`csum32::run L154`](../../../rtl/src/csum32.rs#L154)
  - [`rfc1071_s2_partial_sums_compose_at_every_split_position`](../../../rtl/tests/csum.rs#L133) · [csum ✓](replay.txt#L37)
  - Recomposer la somme à chaque coupure de cinq messages.
  - *Limite* · Les coupures sont exhaustives pour ces messages seulement.

- **DESCRIPTION** · Permuter les octets de chaque mot permute ceux du résultat si la parité est conservée.
  - Calcul de la somme Internet · [`csum32::run L122`](../../../rtl/src/csum32.rs#L122), [`csum32::run L127`](../../../rtl/src/csum32.rs#L127), [`csum32::run L154`](../../../rtl/src/csum32.rs#L154)
  - [`rfc1071_s2_byte_order_swaps_the_result_after_odd_tail_padding`](../../../rtl/tests/csum.rs#L169) · [csum ✓](replay.txt#L36)
  - Comparer les deux ordres après ajout du zéro final pour une longueur impaire.
  - *Limite* · Tailles échantillonnées.

### [RFC 1071 · 3](https://www.rfc-editor.org/rfc/rfc1071.html#section-3)

- **EXEMPLE** · Le complément de la somme de l’exemple sur quatre mots vaut 0x220D.
  - Calcul de la somme Internet · [`csum32::run L154`](../../../rtl/src/csum32.rs#L154)
  - [`rfc1071_section3_example`](../../../rtl/tests/csum.rs#L124) · [csum ✓](replay.txt#L38)
  - Vérifier la valeur et le témoin de somme invalide.
  - *Limite* · Vecteur numérique.

## RFC 1122

### [RFC 1122 · 3.2.1.8](https://www.rfc-editor.org/rfc/rfc1122.html#page-35)

- **MUST** · Interpréter les options comprises. NOP et fin de liste sont dispensées de transfert à la couche supérieure.
  - Réception IPv4 · [`ip_rx32::ipv4_option_byte L36`](../../../rtl/src/ip_rx32.rs#L36)
  - [`rfc1122_s3_2_1_8_ipv4_nop_options_preserve_ntp_udp_delivery`](../../../rtl/tests/support/native_gigabit_cases.rs#L1410) · [top_native32 ✓](replay.txt#L223), [top_split32 ✓](replay.txt#L250)
  - Les demandes NTP arrivent avec des en-têtes de cinq à quinze mots contenant des NOP et une fin de liste.
  - *Limite* · La livraison ne prouve pas la transmission des autres options.

- **MUST** · Transmettre les autres options reçues au transport et ignorer celles qui sont inconnues de chaque couche.
  - Réception IPv4 avec options · [`ip_rx32::ipv4_option_byte L36`](../../../rtl/src/ip_rx32.rs#L36), [`ip_rx32::run L211`](../../../rtl/src/ip_rx32.rs#L211)
  - [`rfc1122_s3_2_1_8_ipv4_option_chain_checks_length_padding_and_checksum`](../../../rtl/tests/support/native_gigabit_cases.rs#L1429) · [top_native32 ✓](replay.txt#L224), [top_split32 ✓](replay.txt#L251)
  - Distinguer options bien formées, longueur invalide, bourrage non nul, route source et somme fausse.
  - *Limite* · Le top scindé produit un type 12 avec pointeur 21 sur la première longueur incorrecte. Les options ne sont pas remises à UDP (R05).

## RFC 1305

### [RFC 1305 · 3.2.1](https://www.rfc-editor.org/rfc/rfc1305.html#section-3.2.1)

- **DESCRIPTION** · Le délai racine est signé. L’annexe A précise son format en virgule fixe 16.16.
  - Sélection des amonts, référence NTPv3 historique · [`root_distance::half_sat L26`](../../../rtl/src/root_distance.rs#L26)
  - [`rfc1305_s3_2_1_selection_accepts_small_negative_root_delay_samples`](../../../rtl/tests/client_sync.rs#L231) · [client_sync ✓](replay.txt#L4)
  - Le passage de +1 à −1 unité puis le retour préservent la synchronisation au niveau 2.
  - *Limite* · La petite valeur négative reste inférieure au délai de trajet.

- **DESCRIPTION** · Le délai racine peut être légèrement négatif.
  - Service après sélection, référence NTPv3 historique · [`root_distance::half_sat L26`](../../../rtl/src/root_distance.rs#L26), [`sync_state::run L496`](../../../rtl/src/sync_state.rs#L496), [`sync_state::run L605`](../../../rtl/src/sync_state.rs#L605)
  - [`rfc1305_s3_2_1_small_negative_root_delay_keeps_sync_on_wire`](../../../rtl/tests/support/ntp_rfc_wire.rs#L696) · [top_split32 ✓](replay.txt#L252)
  - Vérifier LI 0, strate 2 et somme signée du délai amont et du trajet local sur les réponses IPv4 et IPv6.
  - *Limite* · Le délai amont vaut +1 puis −1 puis +1 unité du format court.

## RFC 1321

### [RFC 1321 · 3.1](https://www.rfc-editor.org/rfc/rfc1321.html#section-3.1)

- **DESCRIPTION** · Le bourrage place un bit à un puis des zéros avant le champ de longueur.
  - RefID calculé sur un bloc · [`refid::md5 L35`](../../../rtl/src/refid.rs#L35)
  - [`rfc1321_s3_md5_padding_matches_independent_reference_for_every_single_block_length`](../../../rtl/tests/support/ntp_refid_vectors.rs#L150) · [client_sync ✓](replay.txt#L2)
  - Comparer les condensats sur les 56 longueurs de zéro à 55 octets à des références indépendantes.
  - *Limite* · Un motif par longueur. Le condensat observe indirectement le bourrage.

### [RFC 1321 · A.5](https://www.rfc-editor.org/rfc/rfc1321.html#appendix-A.5)

- **EXEMPLE** · Comparer le calcul MD5 aux exemples publiés.
  - Construction du RefID uniquement · [`refid::md5 L35`](../../../rtl/src/refid.rs#L35)
  - [`rfc1321_a5_single_block_md5_reference_vectors`](../../../rtl/tests/client_sync.rs#L40) · [client_sync ✓](replay.txt#L5)
  - Rejouer les cinq vecteurs qui tiennent dans un bloc après bourrage.
  - *Limite* · Aucune conclusion sur les messages multiblocs ou sur l’authentification.

## RFC 1624

### [RFC 1624 · 5](https://www.rfc-editor.org/rfc/rfc1624.html#section-5)

- **DESCRIPTION** · La vérification incluant la somme reste valide pour les deux représentations de zéro dans cet exemple.
  - Récepteur IPv4 après décrément du TTL · [`ip_rx32::run L221`](../../../rtl/src/ip_rx32.rs#L221)
  - [`rfc1624_s5_ipv4_zero_header_checksum_after_ttl_update_preserves_ntp_delivery`](../../../rtl/tests/support/native_gigabit_cases.rs#L1309) · [top_native32 ✓](replay.txt#L225), [top_split32 ✓](replay.txt#L253)
  - Accepter les deux représentations vérifiables de zéro et refuser l’ancienne somme pour trois TTL.
  - *Limite* · La mise à jour est calculée par le banc, pas par un routeur embarqué.

## RFC 2464

### [RFC 2464 · 3](https://www.rfc-editor.org/rfc/rfc2464.html#section-3)

- **DESCRIPTION** · IPv6 sur Ethernet utilise le type 0x86DD.
  - Réception Ethernet · [`eth_rx32::run L68`](../../../rtl/src/eth_rx32.rs#L68)
  - [`rfc2464_s3_ipv6_ntp_requires_the_ipv6_ethertype`](../../../rtl/tests/support/native_gigabit_cases.rs#L1347) · [top_native32 ✓](replay.txt#L226), [top_split32 ✓](replay.txt#L254)
  - Distinguer IPv6 de cinq types incorrects à contenu inchangé.

### [RFC 2464 · 5](https://www.rfc-editor.org/rfc/rfc2464.html#section-5)

- **DESCRIPTION** · L’adresse locale au lien combine le préfixe de lien et l’identifiant d’interface.
  - Configuration Ethernet avec EUI-64 modifié · [`config::eui64_iid L413`](../../../rtl/src/config.rs#L413), [`config::eui64_link_local L419`](../../../rtl/src/config.rs#L419)
  - [`rfc2464_s5_modified_eui64_is_the_link_local_ntp_destination`](../../../rtl/tests/support/native_gigabit_cases.rs#L838) · [top_native32 ✓](replay.txt#L227), [top_split32 ✓](replay.txt#L255)
  - Tester deux valeurs du bit local et la livraison à l’adresse calculée.
  - *Limite* · Construction historique choisie par ce profil. Les autres méthodes de création d’identifiant restent hors périmètre.

## RFC 2474

### [RFC 2474 · 3](https://www.rfc-editor.org/rfc/rfc2474.html#section-3)

- **DESCRIPTION** · Les six bits du DSCP identifient le traitement différencié.
  - Récepteur IPv4 terminal · [`ip_rx32::run L160`](../../../rtl/src/ip_rx32.rs#L160)
  - [`rfc2474_s3_ipv4_dscp_preserves_ntp_delivery`](../../../rtl/tests/support/native_gigabit_cases.rs#L1224) · [top_native32 ✓](replay.txt#L228), [top_split32 ✓](replay.txt#L256)
  - Les 64 DSCP laissent passer la demande NTP avec une somme correcte.
  - *Limite* · Aucune vérification de qualité de service ou de politique de transmission.

## RFC 3168

### [RFC 3168 · 17](https://www.rfc-editor.org/rfc/rfc3168.html#section-17)

- **DESCRIPTION** · Un changement de marquage ECN affecte la somme IPv4.
  - Réception après marquage de congestion · [`ip_rx32::run L221`](../../../rtl/src/ip_rx32.rs#L221)
  - [`rfc3168_s17_ipv4_congestion_mark_requires_an_updated_header_checksum`](../../../rtl/tests/support/native_gigabit_cases.rs#L1238) · [top_native32 ✓](replay.txt#L229), [top_split32 ✓](replay.txt#L257)
  - Comparer les deux ECT, la transition CE avec somme périmée puis corrigée.
  - *Limite* · Le banc joue le rôle du routeur.

## RFC 4291

### [RFC 4291 · 2.5](https://www.rfc-editor.org/rfc/rfc4291.html#section-2.5)

- **DESCRIPTION** · Les adresses non spécifiée, de bouclage et représentant IPv4 ont des rôles particuliers.
  - NTP vers les deux adresses unicast configurées · [`ip_rx32::run L168`](../../../rtl/src/ip_rx32.rs#L168), [`ip_rx32::run L241`](../../../rtl/src/ip_rx32.rs#L241)
  - [`rfc4291_s2_5_special_ipv6_addresses_are_not_local_ntp_destinations`](../../../rtl/tests/support/native_gigabit_cases.rs#L1662) · [top_native32 ✓](replay.txt#L230), [top_split32 ✓](replay.txt#L258)
  - Seules les adresses locales reçoivent une réponse parmi les destinations proposées.
  - *Limite* · La destination multicast supplémentaire relève du §2.7. Politique de service locale.

### [RFC 4291 · 2.7](https://www.rfc-editor.org/rfc/rfc4291.html#section-2.7)

- **DESCRIPTION** · Une adresse multicast est interdite comme source IPv6.
  - Admission IPv6 · [`ip_rx32::run L190`](../../../rtl/src/ip_rx32.rs#L190)
  - [`rfc4291_s2_7_no_ipv6_multicast_scope_or_flags_are_valid_as_a_udp_source`](../../../rtl/tests/support/native_gigabit_cases.rs#L1645) · [top_native32 ✓](replay.txt#L231), [top_split32 ✓](replay.txt#L259)
  - Les 256 combinaisons de drapeaux et de portée multicast échouent comme source UDP avec témoins unicast.
  - *Limite* · Interdiction rédigée en minuscules.

## RFC 4330

### [RFC 4330 · 5](https://www.rfc-editor.org/rfc/rfc4330.html#section-5)

- **DESCRIPTION** · Une requête SNTP unicast minimale utilise le mode client.
  - Interopérabilité du serveur avec un client SNTP · [`ntp_server32::run L501`](../../../rtl/src/ntp_server32.rs#L501)
  - [`rfc4330_s5_minimal_unicast_queries_work_with_versions_three_and_four`](../../../rtl/tests/ntp_server_native32.rs#L59) · [ntp_server_native32 ✓](replay.txt#L119)
  - Répondre en versions 3 et 4 avec deux ports et deux dates, écarter 1 et 2.
  - *Limite* · Ce paragraphe décrit le client. Le choix des versions acceptées est local.

## RFC 4443

### [RFC 4443 · 2.4](https://www.rfc-editor.org/rfc/rfc4443.html#section-2.4)

- **MUST** · Citer autant du paquet initial que possible sans dépasser le MTU minimal IPv6.
  - Erreur sur port UDPv6 fermé · [`icmp6_unreachable32::run L161`](../../../rtl/src/icmp6_unreachable32.rs#L161), [`icmp6_unreachable32::run L163`](../../../rtl/src/icmp6_unreachable32.rs#L163)
  - [`rfc4443_s3_1_closed_ipv6_udp_port_returns_port_unreachable`](../../../rtl/tests/support/native_gigabit_cases.rs#L953) · [top_native32 ✓](replay.txt#L233), [top_split32 ✓](replay.txt#L261)
  - Comparer les octets cités pour les petites charges et pour 1 400 octets avec ou sans en-tête de fragment atomique.
  - *Limite* · Les autres types d’erreur ne sont pas testés ici.

- **MUST** · Limiter le débit des erreurs ICMPv6 émises.
  - Port UDPv6 fermé · [`icmp6_unreachable32::run L168`](../../../rtl/src/icmp6_unreachable32.rs#L168), [`icmp6_unreachable32::run L196`](../../../rtl/src/icmp6_unreachable32.rs#L196), [`icmp6_unreachable32::run L297`](../../../rtl/src/icmp6_unreachable32.rs#L297)
  - [`rfc4443_s2_4_closed_udp_errors_require_valid_input_and_are_rate_limited`](../../../rtl/tests/support/native_gigabit_cases.rs#L1038) · [top_native32 ✓](replay.txt#L232), [top_split32 ✓](replay.txt#L260)
  - Observer une seule erreur citant le premier des deux datagrammes valides et deux réponses NTP après les entrées invalides.
  - *Limite* · R02 à examiner. La limite est fixe et le paragraphe recommande son paramétrage. Le réarmement du délai reste à vérifier.

### [RFC 4443 · 3.1](https://www.rfc-editor.org/rfc/rfc4443.html#section-3.1)

- **SHOULD** · Émettre une erreur de destination inaccessible de code 4 si le port est fermé et si les règles ICMPv6 le permettent.
  - Port UDPv6 fermé · [`icmp6_unreachable32::run L161`](../../../rtl/src/icmp6_unreachable32.rs#L161), [`icmp6_unreachable32::run L241`](../../../rtl/src/icmp6_unreachable32.rs#L241)
  - [`rfc4443_s3_1_closed_ipv6_udp_port_returns_port_unreachable`](../../../rtl/tests/support/native_gigabit_cases.rs#L953) · [top_native32 ✓](replay.txt#L233), [top_split32 ✓](replay.txt#L261)
  - Contrôler la réponse et la citation du paquet original jusqu’à la limite de taille.
  - *Limite* · Chemin UDP local uniquement.

### [RFC 4443 · 4.2](https://www.rfc-editor.org/rfc/rfc4443.html#section-4.2)

- **MUST** · Répondre à Echo unicast avec l’adresse sollicitée et restituer les données.
  - Réponse ICMPv6 locale · [`icmpv6_32::run L160`](../../../rtl/src/icmpv6_32.rs#L160), [`icmpv6_32::run L343`](../../../rtl/src/icmpv6_32.rs#L343), [`icmpv6_32::run L400`](../../../rtl/src/icmpv6_32.rs#L400)
  - [`rfc4443_s4_2_echo_reply_matches_the_address_and_data_while_serving_ntp`](../../../rtl/tests/support/native_gigabit_cases.rs#L1070) · [top_native32 ✓](replay.txt#L234), [top_split32 ✓](replay.txt#L262)
  - Contrôler adresses et charge utile de huit tailles en présence de requêtes NTP.
  - *Limite* · Pas de conclusion sur Echo multicast.

## RFC 4493

### [RFC 4493 · 2.3](https://www.rfc-editor.org/rfc/rfc4493.html#section-2.3)

- **DESCRIPTION** · La première sous-clé de CMAC dérive du chiffrement du bloc nul sous la clé AES.
  - Préparation des clés du serveur · [`ntp_cmac::subkey L62`](../../../rtl/src/ntp_cmac.rs#L62), [`ntp_cmac::server_subkeys L58`](../../../rtl/src/ntp_cmac.rs#L58), [`ntp_cmac::next_key L134`](../../../rtl/src/ntp_cmac.rs#L134)
  - [`rfc4493_s2_3_key_schedule_and_provisioned_subkeys_agree_for_sparse_keys`](../../../rtl/tests/support/ntp_rfc_auth.rs#L91) · [top_split32 ✓](replay.txt#L263)
  - Compare les dix tours de clé et la table de sous-clés pour trois clés témoins et les 128 clés à un bit actif.
  - *Limite* · La valeur nulle désactive un emplacement dans le profil du projet.

### [RFC 4493 · 2.4](https://www.rfc-editor.org/rfc/rfc4493.html#section-2.4)

- **DESCRIPTION** · Un dernier bloc incomplet ou vide demande un bourrage puis la seconde sous-clé. Un bloc complet utilise la première.
  - Primitives CMAC du banc · [`ntp_cmac::subkey L62`](../../../rtl/src/ntp_cmac.rs#L62), [`ntp_cmac::round_column L154`](../../../rtl/src/ntp_cmac.rs#L154)
  - [`rfc4493_s2_4_padding_matches_openssl_at_every_final_block_length`](../../../rtl/tests/support/ntp_rfc_auth.rs#L42) · [top_split32 ✓](replay.txt#L264)
  - Compare les 33 longueurs de 0 à 32 octets aux étiquettes de référence calculées avec OpenSSL.
  - *Limite* · Le banc réalise le bourrage lui-même. Le traitement matériel des extensions NTP reste à vérifier séparément.

### [RFC 4493 · 4](https://www.rfc-editor.org/rfc/rfc4493.html#section-4)

- **EXEMPLE** · Les deuxième et quatrième vecteurs donnent les résultats attendus sur un et quatre blocs complets.
  - Primitives AES-CMAC du banc · [`ntp_cmac::subkey L62`](../../../rtl/src/ntp_cmac.rs#L62), [`ntp_cmac::round_column L154`](../../../rtl/src/ntp_cmac.rs#L154)
  - [`rfc4493_s4_cmac_full_block_vectors`](../../../rtl/tests/support/ntp_rfc_wire.rs#L5) · [top_split32 ✓](replay.txt#L265)
  - Vérifie la première sous-clé et les étiquettes des messages de 16 et 64 octets.

- **EXEMPLE** · Les premier et troisième vecteurs couvrent le message vide et un dernier bloc incomplet.
  - Primitives AES-CMAC du banc · [`ntp_cmac::subkey L62`](../../../rtl/src/ntp_cmac.rs#L62), [`ntp_cmac::round_column L154`](../../../rtl/src/ntp_cmac.rs#L154)
  - [`rfc4493_s4_empty_and_incomplete_block_vectors_use_k2`](../../../rtl/tests/support/ntp_rfc_auth.rs#L24) · [top_split32 ✓](replay.txt#L266)
  - Retrouve les étiquettes des messages de 0 et 40 octets avec la seconde sous-clé.
  - *Limite* · La préparation du dernier bloc est effectuée dans le banc.

## RFC 4861

### [RFC 4861 · 7.1.2](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.1.2)

- **MUST** · Rejeter une annonce sollicitée à destination multicast.
  - Résolution de l’amont IPv6 · [`icmpv6_32::run L271`](../../../rtl/src/icmpv6_32.rs#L271), [`icmpv6_32::run L273`](../../../rtl/src/icmpv6_32.rs#L273), [`icmpv6_32::run L275`](../../../rtl/src/icmpv6_32.rs#L275)
  - [`rfc4861_s7_1_2_solicited_advertisement_cannot_have_a_multicast_destination`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1502) · [top_split32 ✓](replay.txt#L268)
  - Une annonce sollicitée envoyée au groupe ne suffit pas à lancer la sonde.

- **MUST** · Écarter les annonces de voisin invalides, notamment si la limite de sauts ou la somme est erronée.
  - Résolution de l’amont IPv6 · [`icmpv6_32::run L163`](../../../rtl/src/icmpv6_32.rs#L163), [`icmpv6_32::run L249`](../../../rtl/src/icmpv6_32.rs#L249), [`icmpv6_32::run L506`](../../../rtl/src/icmpv6_32.rs#L506)
  - [`rfc4861_s7_1_2_invalid_neighbor_advertisements_do_not_release_the_ntp_poll`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1468) · [top_split32 ✓](replay.txt#L267)
  - Une annonce altérée ne débloque pas la sonde, une annonce valide la débloque.
  - *Limite* · Les mutations couvrent une partie des conditions.

### [RFC 4861 · 7.2.5](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.2.5)

- **SHOULD** · Sur Ethernet, ignorer en résolution incomplète une annonce sans adresse de liaison cible.
  - Résolution de l’amont IPv6 · [`icmpv6_32::run L275`](../../../rtl/src/icmpv6_32.rs#L275), [`icmpv6_32::run L500`](../../../rtl/src/icmpv6_32.rs#L500)
  - [`rfc4861_s7_2_5_incomplete_neighbor_requires_target_link_layer_option`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1493) · [top_split32 ✓](replay.txt#L269)
  - La sonde attend une annonce avec l’option TLLA.
  - *Limite* · La source doit correspondre à la cible attendue. Avec TLLA, une annonce valide non sollicitée peut achever la résolution à titre provisoire.

## RFC 4862

### [RFC 4862 · 5.4.3](https://www.rfc-editor.org/rfc/rfc4862.html#section-5.4.3)

- **DESCRIPTION** · La détection de doublons examine la cible des sollicitations reçues pour une adresse provisoire.
  - Hors rôle direct, le FPGA détient déjà les adresses · [`icmpv6_32::run L259`](../../../rtl/src/icmpv6_32.rs#L259), [`icmpv6_32::run L264`](../../../rtl/src/icmpv6_32.rs#L264)
  - [`rfc4862_s5_4_3_duplicate_address_probe_matches_the_full_configured_address`](../../../rtl/tests/support/native_gigabit_cases.rs#L848) · [top_native32 ✓](replay.txt#L235), [top_split32 ✓](replay.txt#L270)
  - Répondre aux sondes pour les deux adresses locales et ignorer une autre cible du même groupe.
  - *Limite* · La réponse du détenteur relève de la RFC 4861 §7.2.4. Le test ne valide pas une procédure DAD locale.

## RFC 5227

### [RFC 5227 · 2.1.1](https://www.rfc-editor.org/rfc/rfc5227.html#section-2.1.1)

- **MUST** · Une sonde ARP teste une adresse candidate avec une adresse IP émettrice nulle.
  - Hôte détenant déjà l’adresse, la sonde vient du banc · [`arp32::run L203`](../../../rtl/src/arp32.rs#L203)
  - [`rfc5227_s2_1_1_arp_probe_finds_the_ntp_server_address_already_in_use`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1438) · [top_split32 ✓](replay.txt#L271)
  - Distinguer la cible locale d’une autre cible et vérifier la réponse à la sonde.
  - *Limite* · Ne démontre pas la détection de conflits au démarrage du FPGA.

## RFC 5905

### [RFC 5905 · 6](https://www.rfc-editor.org/rfc/rfc5905.html#section-6)

- **DESCRIPTION** · Deux horodatages non nuls peuvent représenter des instants proches situés dans deux ères adjacentes.
  - Client classique avec T1 confirmé · [`ntp_types::valid_server_times L51`](../../../rtl/src/ntp_types.rs#L51), [`ntp_client32::run L1088`](../../../rtl/src/ntp_client32.rs#L1088), [`ntp_client32::run L1098`](../../../rtl/src/ntp_client32.rs#L1098)
  - [`rfc5905_s6_nonzero_times_on_either_side_of_the_era_are_valid`](../../../rtl/tests/support/ntp_rfc_client.rs#L168) · [ntp_client ✓](replay.txt#L63)
  - Quatre couples T2 et T3, dont le passage de la valeur maximale à un, donnent un décalage nul et un délai de 32 unités dans les deux familles.

- **DESCRIPTION** · La valeur nulle d’un horodatage signale une heure inconnue ou non synchronisée à la frontière entre deux ères.
  - Échange client et serveur classique, IPv4 et IPv6 · [`ntp_types::wire_timestamp L34`](../../../rtl/src/ntp_types.rs#L34), [`ntp_server32::run L723`](../../../rtl/src/ntp_server32.rs#L723), [`ntp_server32::run L962`](../../../rtl/src/ntp_server32.rs#L962), [`ntp_client32::run L1049`](../../../rtl/src/ntp_client32.rs#L1049)
  - [`rfc5905_s6_client_accepts_server_captures_at_the_exact_era_boundary`](../../../rtl/tests/support/ntp_rfc_exchange.rs#L124) · [ntp_client ✓](replay.txt#L61)
  - Quand T2, T3 ou les deux tombent sur zéro, les champs correspondants valent une unité sur le fil. Le client obtient une mesure à une unité près.
  - *Limite* · Le remplacement de zéro par une unité est une convention locale.

- **DESCRIPTION** · La valeur temporelle entièrement nulle est réservée à une date inconnue ou non synchronisée.
  - Date de référence connue pendant la première seconde d’une ère · [`ntp_types::wire_timestamp L34`](../../../rtl/src/ntp_types.rs#L34), [`sync_state::run L620`](../../../rtl/src/sync_state.rs#L620), [`sync_state::run L841`](../../../rtl/src/sync_state.rs#L841)
  - [`rfc5905_s6_synchronised_reference_time_is_known_in_second_zero`](../../../rtl/tests/support/ntp_rfc_sync_matrix.rs#L167) · [sync_state ✓](replay.txt#L219)
  - Une correction à un quart de seconde conduit à un champ de référence égal à un tic et à un état synchronisé.
  - *Limite* · Le FPGA tronque la date à la seconde puis remplace zéro par un tic. Cette représentation perd la fraction réelle de l’instant de correction.

- **DESCRIPTION** · Un horodatage entièrement nul ne représente pas une mesure de temps exploitable.
  - Client classique avec et sans confirmation TX · [`ntp_types::valid_server_times L51`](../../../rtl/src/ntp_types.rs#L51), [`ntp_client32::run L1049`](../../../rtl/src/ntp_client32.rs#L1049), [`ntp_client32::run L1057`](../../../rtl/src/ntp_client32.rs#L1057)
  - [`rfc5905_s6_unknown_server_time_cannot_discipline_the_clock`](../../../rtl/tests/support/ntp_rfc_client.rs#L117) · [ntp_client ✓](replay.txt#L64)
  - Une réponse avec T2 nul, T3 nul ou les deux ne produit ni mesure ni échec. La réponse valide suivante est acceptée.
  - *Limite* · La conservation du sondage en attente relève du profil. Les KoD suivent une voie distincte.

- **LOCAL** · Le serveur remplace une date locale nulle par une unité et restitue sans modification l’origine reçue.
  - Serveur testé par son adaptateur, NTPv3 et NTPv4, IPv4 et IPv6 · [`ntp_types::wire_timestamp L34`](../../../rtl/src/ntp_types.rs#L34), [`ntp_server32::run L687`](../../../rtl/src/ntp_server32.rs#L687), [`ntp_server32::run L723`](../../../rtl/src/ntp_server32.rs#L723), [`ntp_server32::run L733`](../../../rtl/src/ntp_server32.rs#L733), [`ntp_server32::run L962`](../../../rtl/src/ntp_server32.rs#L962)
  - [`rfc5905_s6_server_avoids_unknown_local_time_under_backpressure`](../../../rtl/tests/ntp_server.rs#L780) · [ntp_server ✓](replay.txt#L116)
  - Avec deux sorties soumises à des blocages périodiques, les six couples réception et prédiction donnent les valeurs T2 et T3 prévues. L’origine nulle ou maximale est conservée.
  - *Limite* · La substitution et le traitement d’une prédiction antérieure sont locaux. Aucun SFD physique n’est mesuré.

- **LOCAL** · L’identifiant transmis reste non nul sans changer la date locale utilisée comme T1.
  - Client avec et sans confirmation TX · [`ntp_types::wire_timestamp L34`](../../../rtl/src/ntp_types.rs#L34), [`ntp_client32::run L1249`](../../../rtl/src/ntp_client32.rs#L1249), [`ntp_client32::run L1432`](../../../rtl/src/ntp_client32.rs#L1432), [`ntp_client32::run L1085`](../../../rtl/src/ntp_client32.rs#L1085)
  - [`rfc5905_s6_nonzero_request_timestamp_preserves_the_measured_t1`](../../../rtl/tests/support/ntp_rfc_client.rs#L56) · [ntp_client ✓](replay.txt#L62)
  - Cinq combinaisons de date et d’entropie par famille vérifient le champ transmis, un décalage nul et le délai attendu, même si T1 vaut zéro.
  - *Limite* · La section 6 réserve zéro à une heure inconnue. Elle ne prescrit pas la construction du nonce.

### [RFC 5905 · 7.2](https://www.rfc-editor.org/rfc/rfc5905.html#section-7.2)

- **DESCRIPTION** · MINDISP vaut 5 ms et sert de minimum à la contribution de chaque saut de synchronisation.
  - Croissance monotone de la dispersion des strates successives · [`sync_state::MIN_INCREMENT_Q32 L143`](../../../rtl/src/sync_state.rs#L143), [`sync_state::run L437`](../../../rtl/src/sync_state.rs#L437), [`sync_state::run L449`](../../../rtl/src/sync_state.rs#L449)
  - [`rfc5905_s7_2_minimum_dispersion_is_an_increment_at_each_hop`](../../../rtl/tests/sync_state.rs#L741) · [sync_state ✓](replay.txt#L208)
  - Un cumul sur quatorze niveaux vérifie une hausse de 328 unités du format court à chaque niveau et une strate augmentée de un.
  - *Limite* · Le §11.2.3 applique le minimum à l’incrément. L’arrondi par excès est local. Le paramètre de la figure 6 diffère des 10 ms du code illustratif de l’annexe A.

- **LOCAL** · Combiner le minimum de dispersion de 5 ms et le plancher de gigue dérivé de la précision locale.
  - Conversion de l’exposant signé et calcul de la dispersion · [`sync_state::MIN_INCREMENT_Q32 L143`](../../../rtl/src/sync_state.rs#L143), [`sync_state::prec_floor L170`](../../../rtl/src/sync_state.rs#L170), [`sync_state::run L421`](../../../rtl/src/sync_state.rs#L421), [`sync_state::run L423`](../../../rtl/src/sync_state.rs#L423), [`sync_state::run L437`](../../../rtl/src/sync_state.rs#L437)
  - [`rfc5905_s7_2_all_precision_exponents_respect_the_increment_floor`](../../../rtl/tests/sync_state.rs#L844) · [sync_state ✓](replay.txt#L207)
  - Les 256 codages de précision sont comparés au modèle pour trois dispersions, dont deux à un tic d’écart.
  - *Limite* · Le plancher dérivé de la précision est borné entre un tic Q32 et une seconde dans ce profil.

### [RFC 5905 · 7.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-7.3)

- **DESCRIPTION** · La date de référence correspond au dernier réglage ou à la dernière correction de l’horloge.
  - Date interne fournie par le servo · [`servo::run L651`](../../../rtl/src/servo.rs#L651), [`servo::run L728`](../../../rtl/src/servo.rs#L728), [`servo::run L1113`](../../../rtl/src/servo.rs#L1113), [`servo::run L1189`](../../../rtl/src/servo.rs#L1189)
  - [`rfc5905_s7_3_only_clock_corrections_advance_the_reference_time`](../../../rtl/tests/servo.rs#L472) · [servo ✓](replay.txt#L183)
  - Un doublon, une sélection invalide, une pointe et une panique conservent la date précédente. La correction suivante l’actualise.
  - *Limite* · Le banc lit la date interne avant la troncature du champ diffusé à la seconde.

- **DESCRIPTION** · Le RefID est un code d’horloge en strate 1 et identifie la source de synchronisation sur 32 bits pour un secondaire.
  - Détection des références circulaires dans le filtre · [`clock_filter::run L624`](../../../rtl/src/clock_filter.rs#L624), [`clock_filter::run L625`](../../../rtl/src/clock_filter.rs#L625), [`clock_filter::run L628`](../../../rtl/src/clock_filter.rs#L628), [`clock_filter::run L629`](../../../rtl/src/clock_filter.rs#L629)
  - [`rfc5905_s7_3_address_comparison_preserves_all_refid_bits_and_primary_codes`](../../../rtl/tests/clock_filter.rs#L739) · [clock_filter ✓](replay.txt#L29)
  - Pour quatre identifiants, un code primaire reste accepté. Changer successivement chaque bit d’un identifiant secondaire évite le rejet, rétablir les 32 bits le déclenche.
  - *Limite* · Le test porte sur l’égalité binaire. Les codes primaires synthétiques ne sont pas validés comme chaînes ASCII.

- **DESCRIPTION** · Le champ LI annonce les variations de durée de la dernière minute du jour courant selon le correctif EID 4504.
  - Serveur avec amont IPv4 et réponses IPv4 et IPv6 · [`sync_state::run L604`](../../../rtl/src/sync_state.rs#L604), [`ntp_server32::run L621`](../../../rtl/src/ntp_server32.rs#L621)
  - [`rfc5905_s7_3_current_server_suppresses_upstream_leap_warnings_on_wire`](../../../rtl/tests/support/ntp_rfc_wire.rs#L701) · [top_split32 ✓](replay.txt#L275)
  - Dans la configuration de ce banc, les valeurs amont 1, 2 puis 0 donnent trois états synchronisés de strate 2 avec LI nul sur les deux transports.
  - *Limite* · Le test ne valide pas l’annonce pendant une fenêtre UTC admissible.

- **DESCRIPTION** · Le champ LI distingue absence d’annonce, ajout ou retrait d’une seconde dans la dernière minute du jour courant et absence de synchronisation selon EID 4504.
  - État de synchronisation publié hors de la fenêtre d’annonce · [`sync_state::run L414`](../../../rtl/src/sync_state.rs#L414), [`sync_state::run L599`](../../../rtl/src/sync_state.rs#L599), [`sync_state::run L604`](../../../rtl/src/sync_state.rs#L604), [`sync_state::run L605`](../../../rtl/src/sync_state.rs#L605)
  - [`rfc5905_s7_3_current_sync_state_suppresses_leap_warnings`](../../../rtl/tests/sync_state.rs#L198) · [sync_state ✓](replay.txt#L209)
  - Hors fenêtre, les votes 1, 2 et 0 donnent LI nul en synchronisation. Les états initial et déverrouillé sont signalés non synchronisés.
  - *Limite* · La RFC 8633 §3.7 recommande l’annonce le dernier jour du mois. Ce test impose les valeurs déjà sélectionnées et ne vérifie pas le vote.

- **DESCRIPTION** · Le condensat dont provient le RefID IPv6 se calcule sur l’adresse entière.
  - Vérification de la prise en compte des 128 bits d’adresse · [`refid::refid_ipv6 L107`](../../../rtl/src/refid.rs#L107), [`refid::refid_ipv6 L108`](../../../rtl/src/refid.rs#L108), [`refid::refid_ipv6 L109`](../../../rtl/src/refid.rs#L109)
  - [`rfc5905_s7_3_refid_matches_independent_md5_for_each_address_bit`](../../../rtl/tests/support/ntp_refid_vectors.rs#L6) · [client_sync ✓](replay.txt#L3)
  - Le test inverse successivement chaque bit d’une adresse de base et compare les 128 identifiants à des valeurs indépendantes.

- **DESCRIPTION** · Le mode 3 désigne le client et le mode 4 le serveur. Le premier octet contient aussi LI et la version.
  - Serveur unicast à quota, IPv4 et IPv6 · [`ntp_server32::run L501`](../../../rtl/src/ntp_server32.rs#L501), [`ntp_server32::run L518`](../../../rtl/src/ntp_server32.rs#L518), [`ntp_server32::run L611`](../../../rtl/src/ntp_server32.rs#L611), [`ntp_server32::run L1055`](../../../rtl/src/ntp_server32.rs#L1055)
  - [`rfc5905_s7_3_only_client_modes_of_supported_versions_can_spend_quota`](../../../rtl/tests/ntp_server_native32.rs#L551) · [ntp_server_native32 ✓](replay.txt#L121)
  - Deux parcours inverses des 256 octets possibles isolent huit combinaisons admissibles. Seuls les clients v3 et v4 consomment les huit réponses normales puis peuvent recevoir RATE.
  - *Limite* · Le choix des versions acceptées et le quota de huit sont locaux. La section 9.2 décrit aussi les versions 1 et 2.

- **DESCRIPTION** · Les champs LI, strate, précision, délai et dispersion racine et RefID ont des positions et représentations définies dans l’en-tête.
  - Client classique recevant NTPv3 et NTPv4, IPv4 et IPv6 · [`ntp_client32::run L1012`](../../../rtl/src/ntp_client32.rs#L1012), [`ntp_client32::run L1113`](../../../rtl/src/ntp_client32.rs#L1113), [`ntp_client32::run L1128`](../../../rtl/src/ntp_client32.rs#L1128), [`ntp_client32::run L1131`](../../../rtl/src/ntp_client32.rs#L1131)
  - [`rfc5905_s7_3_wire_metadata_is_independent_of_version_and_precision_boundaries`](../../../rtl/tests/support/ntp_rfc_fields.rs#L157) · [ntp_client ✓](replay.txt#L67)
  - Dix motifs de limites font varier Poll, précision et octets de métadonnées. Le banc compare les mesures publiées et le décodage multioctet.
  - *Limite* · Le même chemin sans confirmation est appelé deux fois. Les motifs ne constituent pas un produit exhaustif des champs.

- **DESCRIPTION** · Les codes LI 1 et 2 annoncent respectivement une minute allongée et une minute raccourcie.
  - Serveur natif alimenté par un état de synchronisation déjà qualifié · [`ntp_server32::run L616`](../../../rtl/src/ntp_server32.rs#L616), [`ntp_server32::run L621`](../../../rtl/src/ntp_server32.rs#L621), [`ntp_server32::run L623`](../../../rtl/src/ntp_server32.rs#L623)
  - [`rfc5905_s7_3_native_server_publishes_qualified_leap_bits`](../../../rtl/tests/ntp_server_native32.rs#L18) · [ntp_server_native32 ✓](replay.txt#L120)
  - Les avertissements 1 et 2 injectés avec la strate 2 sont reproduits dans les réponses des deux familles.
  - *Limite* · Le banc injecte le statut. Le vote, le calendrier et l’application du saut restent hors de ce test.

- **DESCRIPTION** · Les strates secondaires utilisables vont de 2 à 15 et la strate 16 désigne une horloge non synchronisée.
  - Construction de l’état interne à partir de la strate amont et du verrouillage · [`sync_state::run L397`](../../../rtl/src/sync_state.rs#L397), [`sync_state::run L414`](../../../rtl/src/sync_state.rs#L414), [`sync_state::run L529`](../../../rtl/src/sync_state.rs#L529), [`sync_state::run L605`](../../../rtl/src/sync_state.rs#L605), [`sync_state::run L822`](../../../rtl/src/sync_state.rs#L822)
  - [`rfc5905_s7_3_every_source_stratum_with_and_without_servo_lock`](../../../rtl/tests/support/ntp_rfc_sync_matrix.rs#L99) · [sync_state ✓](replay.txt#L220)
  - Les 256 strates amont avec et sans verrouillage et dans deux générations vérifient les sorties. Une source saine est ensuite acceptée immédiatement.
  - *Limite* · Le profil exige un amont de strate 1 à 14. Le test ne vérifie pas la conversion de la strate interne en champ du paquet émis.

- **DESCRIPTION** · Les strates secondaires vont de 2 à 15. La strate 16 et LI 3 signalent la perte de synchronisation.
  - Serveur IPv4 et IPv6 discipliné par une source IPv4 · [`sync_state::run L457`](../../../rtl/src/sync_state.rs#L457), [`sync_state::run L529`](../../../rtl/src/sync_state.rs#L529), [`ntp_server32::run L621`](../../../rtl/src/ntp_server32.rs#L621), [`ntp_server32::run L624`](../../../rtl/src/ntp_server32.rs#L624)
  - [`rfc5905_s7_3_server_crosses_stratum_ceiling_and_recovers_on_wire`](../../../rtl/tests/support/ntp_rfc_wire.rs#L706) · [top_split32 ✓](replay.txt#L278)
  - Les strates amont 14, 15 puis 14 donnent respectivement les couples LI et strate (0, 15), (3, 16) puis (0, 15).
  - *Limite* · Le profil émet 16 en alarme. La section mentionne aussi l’usage consistant à transmettre zéro dans ce cas.

- **DESCRIPTION** · Poll encode l’exposant de l’intervalle entre messages successifs.
  - Client émetteur, après réception de RATE · [`ntp_client32::run L1082`](../../../rtl/src/ntp_client32.rs#L1082), [`ntp_client32::run L1274`](../../../rtl/src/ntp_client32.rs#L1274), [`ntp_client32::run L1750`](../../../rtl/src/ntp_client32.rs#L1750)
  - [`rfc5905_s7_3_rate_backoff_is_reflected_in_the_next_request_poll_field`](../../../rtl/tests/support/ntp_rfc_fields.rs#L273) · [ntp_client ✓](replay.txt#L66)
  - Après un premier Poll de 6, un RATE annonçant 10 conduit à une requête de Poll 7 après 128 secondes.
  - *Limite* · L’incrément unitaire et la non-reprise directe du champ reçu sont des décisions locales.

- **DESCRIPTION** · Pour un amont IPv6, le RefID secondaire provient des quatre premiers octets du condensat MD5 de son adresse.
  - Serveur avec amont IPv6, publication IPv4 et IPv6 · [`refid::refid_ipv6 L107`](../../../rtl/src/refid.rs#L107), [`sync_state::run L901`](../../../rtl/src/sync_state.rs#L901), [`ntp_server32::run L628`](../../../rtl/src/ntp_server32.rs#L628)
  - [`rfc5905_s7_3_ipv6_upstream_refid_is_published_on_both_transports`](../../../rtl/tests/support/ntp_rfc_wire.rs#L715) · [top_split32 ✓](replay.txt#L277)
  - Le même RefID attendu accompagne les deux transports pendant la séquence de strates amont 1, 15 et 1.
  - *Limite* · Une seule adresse IPv6 avec le RefID attendu 0x974b053a.

- **DESCRIPTION** · Pour une source IPv6, construire le RefID avec les quatre premiers octets du condensat MD5 de l’adresse.
  - Calcul statique sur les seize octets en ordre réseau · [`refid::refid_ipv6 L107`](../../../rtl/src/refid.rs#L107), [`refid::refid_ipv6 L108`](../../../rtl/src/refid.rs#L108), [`refid::refid_ipv6 L109`](../../../rtl/src/refid.rs#L109)
  - [`rfc5905_s7_3_ipv6_refid_uses_all_address_bytes_in_network_order`](../../../rtl/tests/client_sync.rs#L21) · [client_sync ✓](replay.txt#L15)
  - Sept adresses couvrant notamment adresse nulle, boucle locale, IPv4 représentée en IPv6, lien local et diffusion de groupe sont comparées à des références indépendantes.
  - *Limite* · Le corpus vérifie le calcul de l’identifiant sans examiner l’admissibilité de ces adresses comme serveurs.

- **DESCRIPTION** · Precision est un exposant signé sur huit bits donnant la précision de l’horloge en puissances de deux secondes.
  - Client émettant une requête IPv4 ou IPv6 · [`ntp_client32::run L1275`](../../../rtl/src/ntp_client32.rs#L1275)
  - [`rfc5905_s7_3_outgoing_poll_preserves_all_signed_precision_encodings`](../../../rtl/tests/support/ntp_rfc_fields.rs#L258) · [ntp_client ✓](replay.txt#L65)
  - Les 256 codages signés configurés sont restitués à l’octet 3 dans chaque famille.
  - *Limite* · Le banc vérifie l’encodage sans mesurer la précision physique.

- **DESCRIPTION** · Reference Timestamp représente la dernière mise à l’heure ou correction de l’horloge système.
  - Serveur IPv6 en perte puis reprise d’un amont IPv4 · [`sync_state::run L620`](../../../rtl/src/sync_state.rs#L620), [`sync_state::run L841`](../../../rtl/src/sync_state.rs#L841), [`sync_state::run L902`](../../../rtl/src/sync_state.rs#L902), [`ntp_server32::run L638`](../../../rtl/src/ntp_server32.rs#L638)
  - [`rfc5905_s7_3_ipv6_replies_keep_the_last_correction_until_upstream_recovery`](../../../rtl/tests/support/split_client_cases.rs#L1290) · [top_split32 ✓](replay.txt#L276)
  - Les réponses gardent la date précédente jusque dans la première réponse LI 3, strate 16. Une nouvelle correction apparaît après reprise en strate 2.
  - *Limite* · La fraction masquée est une décision locale. Le banc accélère le temps.

- **DESCRIPTION** · Sans nouvelle correction, conserver la date du dernier réglage de l’horloge.
  - Publication du client à quatre amonts du profil France · [`servo::run L1113`](../../../rtl/src/servo.rs#L1113), [`servo::run L1189`](../../../rtl/src/servo.rs#L1189), [`client_sync::run L278`](../../../rtl/src/client_sync.rs#L278), [`sync_state::run L620`](../../../rtl/src/sync_state.rs#L620), [`sync_state::run L841`](../../../rtl/src/sync_state.rs#L841)
  - [`rfc5905_s7_3_reference_time_must_not_advance_without_a_new_correction`](../../../rtl/tests/client_sync.rs#L617) · [client_sync ✓](replay.txt#L17)
  - Après acquisition, huit observations prises durant une interruption de réponses conservent la date de correction de la sixième période.
  - *Limite* · Le scénario compare les secondes entières de la sortie du client.

- **DESCRIPTION** · Un secondaire identifie son amont par son adresse IPv4 ou par les quatre premiers octets du condensat MD5 de son adresse IPv6.
  - Choix du RefID publié sur les deux familles de transport · [`top::peer_ref L255`](../../../rtl/src/top.rs#L255), [`client_sync::run L118`](../../../rtl/src/client_sync.rs#L118), [`client_sync::run L119`](../../../rtl/src/client_sync.rs#L119), [`client_sync::run L280`](../../../rtl/src/client_sync.rs#L280), [`sync_state::run L429`](../../../rtl/src/sync_state.rs#L429)
  - [`rfc5905_s7_3_both_transports_follow_the_selected_ipv4_or_ipv6_refid`](../../../rtl/tests/client_sync.rs#L633) · [client_sync ✓](replay.txt#L13)
  - Au fil de 24 tours, les deux sorties suivent les bascules IPv4, IPv6 puis IPv4 et la strate reste à 2 aux trois points de contrôle.
  - *Limite* · Le banc observe les sorties du client avant la construction du paquet serveur.

- **DESCRIPTION** · À la strate 1, le RefID représente une horloge de référence et ne désigne pas un amont réseau.
  - Interprétation du RefID avant combinaison · [`selection::run L640`](../../../rtl/src/selection.rs#L640), [`selection::run L642`](../../../rtl/src/selection.rs#L642)
  - [`rfc5905_s11_2_1_refid_of_a_primary_is_a_clock_code`](../../../rtl/tests/selection.rs#L1159) · [selection ✓](replay.txt#L157)
  - Un code primaire égal à un identifiant de pair reste admis et sa contribution est visible dans le décalage combiné.
  - *Limite* · Le test observe le rôle du code et ne vérifie pas son enregistrement.

- **LOCAL** · Calculer la date de correction après saut en incluant la retenue fractionnaire avant toute troncature à la seconde.
  - Chemin du saut initial du servo · [`servo::run L638`](../../../rtl/src/servo.rs#L638), [`servo::run L1104`](../../../rtl/src/servo.rs#L1104), [`servo::run L1107`](../../../rtl/src/servo.rs#L1107), [`servo::run L1189`](../../../rtl/src/servo.rs#L1189)
  - [`rfc5905_s7_3_step_includes_fractional_carry_before_rounding_the_second`](../../../rtl/tests/servo.rs#L494) · [servo ✓](replay.txt#L184)
  - Un décalage d’une seconde et d’un tic produit un seul saut et la somme exacte dans deux cas, dont le passage d’ère.
  - *Limite* · Le banc contrôle la somme sur 64 bits avant publication. La troncature du champ diffusé est une convention locale.

- **LOCAL** · Comparer les RefID des secondaires aux seules adresses locales actives pour écarter les boucles.
  - Profil IPv6 limité au lien local · [`client_sync::LL_ID L192`](../../../rtl/src/client_sync.rs#L192), [`client_sync::GUA_ID L193`](../../../rtl/src/client_sync.rs#L193), [`client_sync::LOCAL_IDS L198`](../../../rtl/src/client_sync.rs#L198), [`clock_filter::run L624`](../../../rtl/src/clock_filter.rs#L624)
  - [`rfc5905_s7_3_disabled_global_address_is_not_a_local_reference`](../../../rtl/tests/client_sync.rs#L363) · [client_sync ✓](replay.txt#L14)
  - Le RefID correspondant à une adresse globale désactivée permet le verrouillage. Celui de l’adresse de lien local l’empêche.
  - *Limite* · La définition du jeu d’adresses de la carte est locale.

- **LOCAL** · Convertir LI égal à 1 ou 2 en une commande unique d’insertion ou de suppression d’une seconde.
  - Adaptateur de commande de l’horloge à une frontière de fin de mois · [`client_sync::run L39`](../../../rtl/src/client_sync.rs#L39), [`client_sync::run L48`](../../../rtl/src/client_sync.rs#L48), [`client_sync::run L49`](../../../rtl/src/client_sync.rs#L49), [`client_sync::run L54`](../../../rtl/src/client_sync.rs#L54), [`client_sync::run L56`](../../../rtl/src/client_sync.rs#L56), [`client_sync::run L59`](../../../rtl/src/client_sync.rs#L59)
  - [`rfc5905_s7_3_leap_clock_command_is_one_second_and_fires_once`](../../../rtl/tests/sync_state.rs#L278) · [sync_state ✓](replay.txt#L210)
  - Le banc contrôle l’impulsion de −1 s à minuit ou de +1 s une seconde avant, puis l’absence de répétition lors d’un nouveau passage et le retrait du signalement.
  - *Limite* · Le champ LI indique le sens du changement. La commande matérielle est locale et l’essai fournit directement la frontière et les votes.

- **LOCAL** · Reconnaître les références circulaires sur les adresses effectivement activées pour le profil de carte.
  - Détection des boucles pour BoardFrance · [`client_sync::LL_ID L192`](../../../rtl/src/client_sync.rs#L192), [`client_sync::LOCAL_IDS L198`](../../../rtl/src/client_sync.rs#L198), [`client_sync::run L302`](../../../rtl/src/client_sync.rs#L302), [`clock_filter::run L624`](../../../rtl/src/clock_filter.rs#L624)
  - [`rfc5905_s7_3_loop_detection_uses_the_deployed_board_addresses`](../../../rtl/tests/client_sync.rs#L437) · [client_sync ✓](replay.txt#L16)
  - Une référence locale IPv4 ou l’un des deux RefID IPv6 empêche un faux quorum. Une adresse d’un autre profil reste admissible.
  - *Limite* · Les valeurs sont celles de la configuration simulée du dépôt. Le déploiement physique ne fait pas partie de cet essai.

- **LOCAL** · Une nouvelle sélection sans correction ne doit ni déplacer la date de référence ni retarder l’expiration de la synchronisation.
  - Maintien de l’état lors du passage d’ère · [`sync_state::run L408`](../../../rtl/src/sync_state.rs#L408), [`sync_state::run L410`](../../../rtl/src/sync_state.rs#L410), [`sync_state::run L414`](../../../rtl/src/sync_state.rs#L414), [`sync_state::run L620`](../../../rtl/src/sync_state.rs#L620), [`sync_state::run L839`](../../../rtl/src/sync_state.rs#L839)
  - [`rfc5905_s7_3_reselection_cannot_postpone_expiry_across_an_era`](../../../rtl/tests/sync_state.rs#L649) · [sync_state ✓](replay.txt#L211)
  - Des sélections toutes les 16 s actualisent la dispersion à T4 fixe. Le verrouillage cesse un tic après 1 024 s et revient après correction fraîche.
  - *Limite* · La date suit le dernier réglage. Le délai d’expiration et le maintien des anciens champs pendant la perte de synchronisation sont locaux.

### [RFC 5905 · 7.4](https://www.rfc-editor.org/rfc/rfc5905.html#section-7.4)

- **DESCRIPTION** · Hors des cas précédents du §7.4, le paquet KoD est écarté après inspection et n’a pas d’effet protocolaire.
  - Client MII après résolution ARP ou NDP, clair et signé · [`ntp_client32::run L1038`](../../../rtl/src/ntp_client32.rs#L1038), [`ntp_client32::run L1052`](../../../rtl/src/ntp_client32.rs#L1052)
  - [`rfc5905_s13_2_first_two_mii_sfds_stay_spaced_after_neighbor_resolution`](../../../rtl/tests/support/ntp_rfc_wire.rs#L258) · [top_split32 ✓](replay.txt#L274)
  - INIT laisse la sonde ouverte. La réponse valide suivante est acceptée sur la même sonde avant le deuxième départ.
  - *Limite* · Le banc MII se limite ici à INIT. Les essais complémentaires de R02 étendent les codes et vérifient aussi le silence.

- **LOCAL** · Le profil exige la confirmation du départ avant de valider un KoD lié à ce sondage.
  - Client avec confirmation TX, IPv4 et IPv6 · [`ntp_client32::run L1061`](../../../rtl/src/ntp_client32.rs#L1061), [`ntp_client32::run L1062`](../../../rtl/src/ntp_client32.rs#L1062), [`ntp_client32::run L1668`](../../../rtl/src/ntp_client32.rs#L1668)
  - [`rfc5905_s7_4_unconfirmed_transmission_cannot_commit_a_kiss`](../../../rtl/tests/support/ntp_rfc_client.rs#L1087) · [ntp_client ✓](replay.txt#L73)
  - RATE, DENY et RSTR reçus sans confirmation ne changent ni les mesures ni les échecs. Une confirmation ultérieure permet une nouvelle réponse valide et la rafale se poursuit.
  - *Limite* · Le contrôle matériel de la confirmation est une condition d’admission locale.

- **LOCAL** · Une désactivation administrative efface le recul RATE et les interdictions DENY ou RSTR de cet emplacement.
  - Client IPv4 et IPv6 avec et sans confirmation TX · [`ntp_client32::run L1386`](../../../rtl/src/ntp_client32.rs#L1386), [`ntp_client32::run L1423`](../../../rtl/src/ntp_client32.rs#L1423), [`ntp_client32::run L1737`](../../../rtl/src/ntp_client32.rs#L1737)
  - [`rfc5905_s7_4_disabled_association_forgets_rate_deny_and_restrict`](../../../rtl/tests/support/ntp_rfc_poll_matrix.rs#L134) · [ntp_client ✓](replay.txt#L69)
  - Pour trois codes et huit phases, la réactivation produit un nouvel identifiant, rejette l’ancien KoD et retrouve une cadence de deux secondes après une réponse valide.
  - *Limite* · La RFC ne définit pas la levée administrative d’une interdiction.

- **MUST NOT** · Le destinataire ne doit pas se fier aux dates de réception et d’émission d’un KoD.
  - Client recevant RATE entre deux mesures · [`ntp_client32::run L1057`](../../../rtl/src/ntp_client32.rs#L1057), [`ntp_client32::run L1031`](../../../rtl/src/ntp_client32.rs#L1031), [`ntp_client32::run L1735`](../../../rtl/src/ntp_client32.rs#L1735)
  - [`rfc5905_s7_4_kiss_ignores_and_preserves_the_last_server_time`](../../../rtl/tests/support/ntp_rfc_client.rs#L740) · [ntp_client ✓](replay.txt#L71)
  - Un RATE aux dates nulles ou répétées déclenche le recul à 32 secondes. La dernière date temporelle acceptée reste protégée contre un doublon puis une nouvelle mesure passe.
  - *Limite* · La conservation détaillée de l’historique est propre au profil.

- **MUST** · Après DENY ou RSTR, le client doit retirer toutes les associations au serveur concerné et cesser de lui adresser des requêtes.
  - Client à quatre amonts distincts · [`ntp_client32::run L1032`](../../../rtl/src/ntp_client32.rs#L1032), [`ntp_client32::run L1359`](../../../rtl/src/ntp_client32.rs#L1359), [`ntp_client32::run L1762`](../../../rtl/src/ntp_client32.rs#L1762)
  - [`rfc5905_s7_4_deny_and_rstr_stop_only_the_matching_concurrent_association`](../../../rtl/tests/support/ntp_rfc_client.rs#L492) · [ntp_client ✓](replay.txt#L68)
  - Chaque code cible successivement les quatre emplacements. Seul celui ciblé produit un échec et les trois autres fournissent des mesures et repartent.
  - *Limite* · Les associations à une même adresse et le retrait des mesures font l’objet de tests complémentaires dans R02.

- **MUST** · Chaque RATE accepté impose de ralentir de nouveau les sondages de cet amont selon EID 3007.
  - Client avec et sans confirmation TX démarrant à Poll 6 · [`ntp_client32::run L1031`](../../../rtl/src/ntp_client32.rs#L1031), [`ntp_client32::run L1082`](../../../rtl/src/ntp_client32.rs#L1082), [`ntp_client32::run L1367`](../../../rtl/src/ntp_client32.rs#L1367), [`ntp_client32::run L1750`](../../../rtl/src/ntp_client32.rs#L1750)
  - [`rfc5905_s13_2_every_four_poll_outcome_sequence_paces_native_peers`](../../../rtl/tests/support/ntp_rfc_poll_matrix.rs#L83) · [ntp_client ✓](replay.txt#L56)
  - Quatre RATE successifs portent la période à 1 024 secondes. Les autres séquences vérifient la cadence quand des succès ou échecs séparent les RATE.
  - *Limite* · Le quatrième RATE atteint le plafond local de Poll 10 sans tester le RATE suivant.

- **MUST** · Le client doit augmenter l’intervalle de sondage en réponse à RATE selon le correctif EID 3007.
  - Échange natif client et serveur, IPv4 et IPv6 · [`ntp_server32::run L624`](../../../rtl/src/ntp_server32.rs#L624), [`ntp_client32::run L1031`](../../../rtl/src/ntp_client32.rs#L1031), [`ntp_client32::run L1082`](../../../rtl/src/ntp_client32.rs#L1082), [`ntp_client32::run L1367`](../../../rtl/src/ntp_client32.rs#L1367)
  - [`rfc5905_s7_4_native_rate_and_unsynchronised_replies_have_distinct_recovery`](../../../rtl/tests/support/ntp_rfc_exchange.rs#L190) · [ntp_client ✓](replay.txt#L72)
  - Un RATE de strate zéro conduit à une reprise après 32 secondes. Une réponse de strate 16 en alarme permet une reprise après deux secondes. Chaque paire de copies produit un seul échec puis une réponse valide est acceptée.
  - *Limite* · Ces durées correspondent aux réglages de ce banc.

- **MUST** · Le client doit écarter les dates de réception et d’émission fournies dans un KoD.
  - Client recevant RATE pendant un suivi en mode classique · [`ntp_client32::run L1039`](../../../rtl/src/ntp_client32.rs#L1039), [`ntp_client32::run L1057`](../../../rtl/src/ntp_client32.rs#L1057), [`ntp_client32::run L1670`](../../../rtl/src/ntp_client32.rs#L1670), [`ntp_client32::run L1735`](../../../rtl/src/ntp_client32.rs#L1735)
  - [`rfc5905_s7_4_kiss_ignores_and_preserves_the_last_server_time`](../../../rtl/tests/support/ntp_rfc_client.rs#L740) · [ntp_client ✓](replay.txt#L71)
  - Le RATE aux dates nulles ou répétées ralentit les sondages sans créer d’échantillon ni remplacer la dernière date de mesure.

- **MUST** · Les codes expérimentaux inconnus commençant par X doivent être ignorés.
  - Client recevant des KoD en IPv4 et IPv6 · [`ntp_client32::run L1038`](../../../rtl/src/ntp_client32.rs#L1038), [`ntp_client32::run L1052`](../../../rtl/src/ntp_client32.rs#L1052), [`ntp_client32::run L1063`](../../../rtl/src/ntp_client32.rs#L1063)
  - [`rfc5905_s7_4_experimental_and_near_match_kisses_do_not_disable_the_peer`](../../../rtl/tests/support/ntp_rfc_client.rs#L1115) · [ntp_client ✓](replay.txt#L70)
  - Cinq codes en X et trois variantes proches de codes connus ne bloquent pas le pair. Un nouveau sondage part après deux secondes et obtient une mesure.
  - *Limite* · Le test ne distingue pas un échec immédiat. Les essais complémentaires de R02 vérifient la réponse sur la même sonde.

- **MUST** · Les notifications RATE valides imposent chacune un allongement immédiat de l’intervalle selon EID 3007.
  - Client sans confirmation TX démarrant à Poll 4 · [`ntp_client32::run L1031`](../../../rtl/src/ntp_client32.rs#L1031), [`ntp_client32::run L1082`](../../../rtl/src/ntp_client32.rs#L1082), [`ntp_client32::run L1367`](../../../rtl/src/ntp_client32.rs#L1367), [`ntp_client32::run L1750`](../../../rtl/src/ntp_client32.rs#L1750)
  - [`rfc5905_s13_2_every_four_poll_outcome_sequence_paces_legacy_peers`](../../../rtl/tests/support/ntp_rfc_poll_matrix.rs#L76) · [ntp_client ✓](replay.txt#L55)
  - Les séquences contenant plusieurs RATE vérifient le doublement successif de la période et la sortie de rafale dès le premier RATE.
  - *Limite* · Au plus quatre RATE. Le plafond de Poll 10 n’est pas atteint.

- **MUST** · À chaque RATE accepté, le client doit immédiatement allonger l’intervalle de sondage de ce serveur selon l’erratum vérifié EID 3007.
  - Client avec et sans confirmation TX · [`ntp_client32::run L1031`](../../../rtl/src/ntp_client32.rs#L1031), [`ntp_client32::run L1082`](../../../rtl/src/ntp_client32.rs#L1082), [`ntp_client32::run L1367`](../../../rtl/src/ntp_client32.rs#L1367), [`ntp_client32::run L1750`](../../../rtl/src/ntp_client32.rs#L1750)
  - [`rfc5905_s7_3_rate_backoff_is_reflected_in_the_next_request_poll_field`](../../../rtl/tests/support/ntp_rfc_fields.rs#L273) · [ntp_client ✓](replay.txt#L66)
  - Un RATE valide double le premier intervalle ordinaire et le nouveau Poll est visible dans la requête suivante.
  - *Limite* · Un seul RATE par essai. La poursuite de l’allongement au plafond local n’est pas testée ici.

### [RFC 5905 · 8](https://www.rfc-editor.org/rfc/rfc5905.html#section-8)

- **DESCRIPTION** · La comparaison de doublon porte sur l’égalité de l’horodatage d’émission complet mémorisé par le pair.
  - Client classique IPv4 et IPv6 · [`ntp_client32::run L1045`](../../../rtl/src/ntp_client32.rs#L1045), [`ntp_client32::run L1599`](../../../rtl/src/ntp_client32.rs#L1599), [`ntp_client32::run L1735`](../../../rtl/src/ntp_client32.rs#L1735)
  - [`rfc5905_s8_t3_equality_uses_all_bits_and_only_accepted_samples`](../../../rtl/tests/support/ntp_rfc_client.rs#L527) · [ntp_client ✓](replay.txt#L83)
  - L’inversion de chaque bit de T3 rend sa valeur distincte. Une réponse de mauvaise origine ne remplace pas l’historique et l’ancien T3 reste refusé.
  - *Limite* · La mise à jour seulement lors de la publication d’une mesure est une restriction locale par rapport à la description des mises à jour avant rejet.

- **DESCRIPTION** · La date Originate reçue doit correspondre à la requête en attente de l’association visée.
  - Client avec quatre sondages simultanés · [`ntp_client32::run L948`](../../../rtl/src/ntp_client32.rs#L948), [`ntp_client32::run L1043`](../../../rtl/src/ntp_client32.rs#L1043), [`ntp_client32::run L1052`](../../../rtl/src/ntp_client32.rs#L1052), [`ntp_client32::run L1599`](../../../rtl/src/ntp_client32.rs#L1599)
  - [`rfc5905_s9_1_concurrent_polls_require_each_associations_own_origin`](../../../rtl/tests/support/ntp_rfc_client.rs#L385) · [ntp_client ✓](replay.txt#L88)
  - Les permutations d’origine entre les quatre emplacements sont rejetées pour les réponses de temps et RATE. Les bonnes origines donnent ensuite quatre mesures dans un ordre différent.
  - *Limite* · L’application de ce contrôle aux KoD est précisée par la RFC 8633.

- **DESCRIPTION** · La détection du doublon compare la date d’émission reçue à celle mémorisée dans l’association selon EID 4121.
  - Client classique avec T1 confirmé, deux familles · [`ntp_client32::run L1045`](../../../rtl/src/ntp_client32.rs#L1045), [`ntp_client32::run L1049`](../../../rtl/src/ntp_client32.rs#L1049), [`ntp_client32::run L1735`](../../../rtl/src/ntp_client32.rs#L1735)
  - [`rfc5905_s8_duplicate_detection_compares_transmit_time_not_receive_time`](../../../rtl/tests/support/ntp_rfc_client.rs#L691) · [ntp_client ✓](replay.txt#L76)
  - Changer seulement T2 ne rend pas un ancien T3 acceptable. Inversement, changer T3 d’une unité permet de reprendre le même T2.
  - *Limite* · L’entrelacé applique une règle différente.

- **DESCRIPTION** · Le décalage résulte de la demi-somme des écarts signés entre les horodatages. Le délai exclut le temps passé chez le serveur.
  - Client IPv4 et IPv6 avec et sans confirmation TX · [`ntp_client32::run L1088`](../../../rtl/src/ntp_client32.rs#L1088), [`ntp_client32::run L1098`](../../../rtl/src/ntp_client32.rs#L1098), [`ntp_client32::run L1100`](../../../rtl/src/ntp_client32.rs#L1100)
  - [`rfc5905_s8_first_order_differences_are_widened_before_averaging`](../../../rtl/tests/support/ntp_rfc_fields.rs#L43) · [ntp_client ✓](replay.txt#L78)
  - Quatre grands décalages positifs et négatifs avec trajets asymétriques vérifient la moyenne, le délai et T4 même si la somme dépasse un entier signé de 64 bits.
  - *Limite* · Les calculs intermédiaires sur 66 bits et l’arrondi inférieur sont des choix locaux.

- **DESCRIPTION** · Le délai mesure les trajets aller et retour hors traitement du serveur. L’asymétrie contribue pour moitié au décalage calculé.
  - Client classique IPv4 et IPv6 avec T1 confirmé · [`ntp_client32::run L1085`](../../../rtl/src/ntp_client32.rs#L1085), [`ntp_client32::run L1088`](../../../rtl/src/ntp_client32.rs#L1088), [`ntp_client32::run L1098`](../../../rtl/src/ntp_client32.rs#L1098), [`ntp_client32::run L1125`](../../../rtl/src/ntp_client32.rs#L1125)
  - [`rfc5905_s8_wire_asymmetry_and_clock_offset_across_the_era`](../../../rtl/tests/support/ntp_rfc_client.rs#L1174) · [ntp_client ✓](replay.txt#L86)
  - Les décalages et durées aller, retour et traitement varient autour de deux dates de départ dont une près du changement d’ère. Les mesures de délai, décalage et T4 sont comparées aux valeurs construites.
  - *Limite* · Le banc injecte des horodatages sans mesurer les délais physiques du réseau.

- **DESCRIPTION** · Le texte conseille de borner le délai apparent par la précision locale quand le calcul peut donner une valeur trop faible.
  - Client IPv4 et IPv6, calcul du délai aller-retour · [`ntp_client32::run L1101`](../../../rtl/src/ntp_client32.rs#L1101), [`ntp_client32::run L1113`](../../../rtl/src/ntp_client32.rs#L1113), [`ntp_client32::run L1125`](../../../rtl/src/ntp_client32.rs#L1125)
  - [`rfc5905_s8_round_trip_delay_has_a_local_precision_floor`](../../../rtl/tests/support/ntp_rfc_client.rs#L1234) · [ntp_client ✓](replay.txt#L81)
  - Pour quatre précisions entre les exposants −32 et −8, les délais négatif, nul, juste inférieur, égal et juste supérieur au plancher donnent le maximum attendu.
  - *Limite* · Conseil formulé en minuscules dans la RFC.

- **DESCRIPTION** · Les variables qui servent à reconnaître une réponse répétée appartiennent à chaque association.
  - Client avec quatre pairs IPv4 et IPv6 simultanés · [`ntp_client32::run L1044`](../../../rtl/src/ntp_client32.rs#L1044), [`ntp_client32::run L1735`](../../../rtl/src/ntp_client32.rs#L1735)
  - [`rfc5905_s8_t3_history_is_local_to_each_association`](../../../rtl/tests/support/ntp_rfc_client.rs#L234) · [ntp_client ✓](replay.txt#L84)
  - Quatre serveurs envoyant le même T3 fournissent chacun une mesure au bon emplacement malgré l’ordre de réception modifié.
  - *Limite* · Les adresses des quatre serveurs diffèrent.

- **DESCRIPTION** · Une origine correcte ne suffit pas pour accepter une réponse qui répète la date d’émission précédente.
  - Client classique IPv4 et IPv6 avec et sans confirmation TX · [`ntp_client32::run L1043`](../../../rtl/src/ntp_client32.rs#L1043), [`ntp_client32::run L1045`](../../../rtl/src/ntp_client32.rs#L1045), [`ntp_client32::run L1049`](../../../rtl/src/ntp_client32.rs#L1049)
  - [`rfc5905_s8_frozen_t3_with_current_origin_is_rejected`](../../../rtl/tests/support/ntp_rfc_client.rs#L162) · [ntp_client ✓](replay.txt#L79)
  - La deuxième requête a une origine distincte. Le client écarte l’ancien T3 sans produire d’échec puis accepte une réponse fraîche de décalage nul.

- **LOCAL** · Le client borne l’attente de la confirmation matérielle de T1 avant de valider une mesure ou un KoD.
  - Client avec confirmation TX, IPv4 et IPv6 · [`ntp_client32::run L1061`](../../../rtl/src/ntp_client32.rs#L1061), [`ntp_client32::run L1062`](../../../rtl/src/ntp_client32.rs#L1062), [`ntp_client32::run L1658`](../../../rtl/src/ntp_client32.rs#L1658), [`ntp_client32::run L1659`](../../../rtl/src/ntp_client32.rs#L1659)
  - [`rfc5905_s8_tx_confirmation_wait_has_a_bounded_commit_edge`](../../../rtl/tests/support/ntp_rfc_client.rs#L317) · [ntp_client ✓](replay.txt#L85)
  - Une confirmation au compteur 29 permet de conclure. Aux valeurs 30 et 31, une nouvelle présentation de la réponse est nécessaire, pour une heure comme pour RATE.
  - *Limite* · La borne dépend de la chronologie interne du client.

- **LOCAL** · Le profil arrondit la demi-somme signée à l’entier inférieur quand le résultat tombe entre deux unités du format NTP.
  - Client 32 bits avec et sans confirmation TX, IPv4 et IPv6 · [`ntp_client32::run L1088`](../../../rtl/src/ntp_client32.rs#L1088), [`ntp_client32::run L1098`](../../../rtl/src/ntp_client32.rs#L1098), [`ntp_client32::run L1099`](../../../rtl/src/ntp_client32.rs#L1099)
  - [`rfc5905_s8_subtick_rounding_is_consistent_across_era_and_client_widths`](../../../rtl/tests/support/ntp_rfc_fields.rs#L89) · [ntp_client ✓](replay.txt#L82)
  - Au changement d’ère, les asymétries de −17 à 17 unités et trois biais confirment l’arrondi, le délai et T4.
  - *Limite* · La formule est décrite en section 8 sans fixer cet arrondi. La largeur reste de 32 bits dans les deux configurations.

- **LOCAL** · L’admission temporelle dépend de T4 à l’arrivée et non du dernier cycle de décodage.
  - Client IPv4, avec et sans confirmation TX · [`ntp_types::reply_expired L76`](../../../rtl/src/ntp_types.rs#L76), [`ntp_client32::run L1051`](../../../rtl/src/ntp_client32.rs#L1051), [`ntp_client32::run L1063`](../../../rtl/src/ntp_client32.rs#L1063)
  - [`rfc5905_s8_arrival_before_deadline_survives_parsing_across_era_timeout`](../../../rtl/tests/support/ntp_rfc_poll.rs#L321) · [ntp_client ✓](replay.txt#L75)
  - Une réponse arrivée une unité avant l’échéance fournit encore une mesure quand le décodage franchit la limite après changement d’ère.
  - *Limite* · La datation de T4 relève du protocole. La règle de délai est locale.

- **LOCAL** · Un remplacement de pair ne transmet pas au nouveau pair l’historique des doublons de l’ancien.
  - Client, réutilisation d’un emplacement IPv4 pour IPv6 · [`ntp_client32::run L1386`](../../../rtl/src/ntp_client32.rs#L1386), [`ntp_client32::run L1735`](../../../rtl/src/ntp_client32.rs#L1735)
  - [`rfc5905_s8_replacing_a_peer_clears_its_t3_history`](../../../rtl/tests/support/ntp_rfc_client.rs#L722) · [ntp_client ✓](replay.txt#L80)
  - Après désactivation puis remplacement, le client accepte un T3 déjà vu pour l’ancien pair lorsque la nouvelle origine correspond.
  - *Limite* · Le scénario comporte une désactivation explicite.

- **LOCAL** · Une confirmation TX ne fournit T1 que si son identifiant désigne une seule requête en attente.
  - Client avec deux requêtes simultanées et des identifiants identiques · [`ntp_client32::run L723`](../../../rtl/src/ntp_client32.rs#L723), [`ntp_client32::run L730`](../../../rtl/src/ntp_client32.rs#L730), [`ntp_client32::run L1430`](../../../rtl/src/ntp_client32.rs#L1430)
  - [`rfc5905_s8_ambiguous_tx_confirmation_cannot_supply_t1_to_either_poll`](../../../rtl/tests/support/ntp_rfc_client.rs#L264) · [ntp_client ✓](replay.txt#L74)
  - Aux deux dates initiales, les confirmations ambiguës ne produisent aucune mesure. Chaque sondage expire une fois puis les deux identifiants distincts permettent la reprise.
  - *Limite* · La RFC définit le rôle de T1 sans prescrire le mécanisme de confirmation.

- **LOCAL** · Une réponse arrivée à l’échéance est refusée même si le traitement RX devance le balayage des expirations.
  - Client IPv6 avec et sans confirmation TX · [`ntp_client32::run L768`](../../../rtl/src/ntp_client32.rs#L768), [`ntp_client32::run L850`](../../../rtl/src/ntp_client32.rs#L850), [`ntp_types::reply_expired L76`](../../../rtl/src/ntp_types.rs#L76), [`ntp_client32::run L1063`](../../../rtl/src/ntp_client32.rs#L1063)
  - [`rfc5905_s8_expired_reply_cannot_win_against_timeout_scan`](../../../rtl/tests/support/ntp_rfc_poll.rs#L176) · [ntp_client ✓](replay.txt#L77)
  - Douze déphasages à l’entrée de la seconde expirée ne produisent aucune mesure. Un échec est compté et le sondage reprend.
  - *Limite* · Le seuil de deux secondes entières et la priorité entre les traitements sont locaux.

### [RFC 5905 · 9.1](https://www.rfc-editor.org/rfc/rfc5905.html#section-9.1)

- **DESCRIPTION** · Une association conserve les adresses et ports des deux extrémités de l’échange.
  - Client reconfiguré en réutilisant le même port local · [`ntp_client32::run L936`](../../../rtl/src/ntp_client32.rs#L936), [`ntp_client32::run L948`](../../../rtl/src/ntp_client32.rs#L948), [`ntp_client32::run L1224`](../../../rtl/src/ntp_client32.rs#L1224), [`ntp_client32::run L1599`](../../../rtl/src/ntp_client32.rs#L1599)
  - [`rfc5905_s9_1_replacement_peer_is_isolated_when_the_local_port_repeats`](../../../rtl/tests/support/ntp_rfc_client.rs#L879) · [ntp_client ✓](replay.txt#L90)
  - Dans les quatre combinaisons de familles, une ancienne source ou l’ancienne origine échoue, puis la réponse au nouveau pair est acceptée.
  - *Limite* · La vérification de l’origine relève aussi de la section 8. Le banc désactive l’ancien emplacement avant réemploi.

- **LOCAL** · Si deux emplacements utilisent le même couple d’adresses et de ports, le client examine en priorité l’indice le plus faible.
  - Client IPv4 ou IPv6 avec port partagé · [`ntp_client32::run L936`](../../../rtl/src/ntp_client32.rs#L936), [`ntp_client32::run L949`](../../../rtl/src/ntp_client32.rs#L949), [`ntp_client32::run L1599`](../../../rtl/src/ntp_client32.rs#L1599)
  - [`rfc5905_s9_1_current_client_prefers_first_slot_at_a_shared_udp_endpoint`](../../../rtl/tests/support/ntp_rfc_client.rs#L414) · [ntp_client ✓](replay.txt#L89)
  - Aux indices 1 et 2, le DENY et la réponse destinés au second ne sont pas retenus. La première association fournit une mesure et la deuxième expire.
  - *Limite* · La priorité est locale et peut priver le second emplacement de réponse. Le cas ne couvre pas les ports locaux distincts.

### [RFC 5905 · 9.2](https://www.rfc-editor.org/rfc/rfc5905.html#section-9.2)

- **DESCRIPTION** · La recherche de l’association par adresse et port source reste nécessaire pour un paquet authentifié.
  - Client à amont signé IPv4 et IPv6 sur le chemin MII · [`ntp_client32::run L901`](../../../rtl/src/ntp_client32.rs#L901), [`ntp_client32::run L948`](../../../rtl/src/ntp_client32.rs#L948), [`ntp_client32::run L1007`](../../../rtl/src/ntp_client32.rs#L1007), [`ntp_client32::run L1666`](../../../rtl/src/ntp_client32.rs#L1666)
  - [`rfc5905_s9_1_signed_time_and_kod_must_match_the_configured_endpoint`](../../../rtl/tests/support/ntp_rfc_wire.rs#L200) · [top_split32 ✓](replay.txt#L281)
  - Des réponses temporelles et DENY correctement signées mais de famille, adresse source ou port incorrects laissent le sondage ouvert. La réponse temporelle du bon pair fournit une mesure.
  - *Limite* · Le profil du test utilise deux ports 123 et AES-CMAC. La politique de port local est distincte de la vérification du code d’authentification.

- **DESCRIPTION** · La réception vérifie le format de la réponse avant son traitement par l’association.
  - Client clair sur le chemin MII IPv4 et IPv6 · [`udp_rx32::run L113`](../../../rtl/src/udp_rx32.rs#L113), [`udp_rx32::run L117`](../../../rtl/src/udp_rx32.rs#L117), [`ntp_client32::run L901`](../../../rtl/src/ntp_client32.rs#L901), [`ntp_client32::run L975`](../../../rtl/src/ntp_client32.rs#L975)
  - [`rfc5905_s9_1_empty_payload_and_wrong_destination_port_cannot_close_a_poll`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1370) · [top_split32 ✓](replay.txt#L280)
  - Neuf longueurs de 0 à 47 octets et les seize inversions d’un bit du port de destination ne ferment pas le sondage. Une réponse valide est ensuite acceptée.
  - *Limite* · Les seize ports fermés donnent une seule erreur par famille. Le test vérifie aussi la citation ICMPv4 sur le top scindé.

- **DESCRIPTION** · Le contrôle de format vérifie que l’en-tête de base est complet et que les champs ont une longueur correcte.
  - Client IPv4 et IPv6, réponses de temps et DENY · [`ntp_client32::run L967`](../../../rtl/src/ntp_client32.rs#L967), [`ntp_client32::run L975`](../../../rtl/src/ntp_client32.rs#L975), [`ntp_client32::run L1007`](../../../rtl/src/ntp_client32.rs#L1007)
  - [`rfc5905_s9_2_every_nonempty_short_header_leaves_the_association_open`](../../../rtl/tests/support/ntp_rfc_fields.rs#L199) · [ntp_client ✓](replay.txt#L91)
  - Pour les préfixes de 1 à 47 octets, le banc ne relève ni mesure ni échec. La réponse complète fournit ensuite la mesure attendue.
  - *Limite* · Le préfixe vide relève de la couche UDP. Le chemin sans confirmation est invoqué deux fois.

- **DESCRIPTION** · Le récepteur recherche l’association qui correspond à l’adresse et au port source du paquet.
  - Client recevant RATE, avec et sans confirmation TX · [`ntp_client32::run L901`](../../../rtl/src/ntp_client32.rs#L901), [`ntp_client32::run L936`](../../../rtl/src/ntp_client32.rs#L936), [`ntp_client32::run L948`](../../../rtl/src/ntp_client32.rs#L948)
  - [`rfc5905_s9_1_all_address_and_source_port_bits_bind_the_kiss_to_its_peer`](../../../rtl/tests/support/ntp_rfc_fields.rs#L249) · [ntp_client ✓](replay.txt#L87)
  - Avec une origine correcte, l’inversion de chaque bit de l’adresse ou du port source et le changement de famille neutralisent RATE. Le message correct porte ensuite l’intervalle à 128 secondes.
  - *Limite* · La section 9.1 définit les variables d’adresse. Le choix du port distant 123 est local au profil client.

- **DESCRIPTION** · Le traitement des réponses combine le contrôle d’authentification et les contrôles de validité temporelle du protocole.
  - Client à amont signé IPv4 et IPv6 sur le chemin MII · [`ntp_client32::run L1666`](../../../rtl/src/ntp_client32.rs#L1666), [`ntp_types::valid_server_times L51`](../../../rtl/src/ntp_types.rs#L51), [`ntp_client32::run L1045`](../../../rtl/src/ntp_client32.rs#L1045), [`ntp_client32::run L1049`](../../../rtl/src/ntp_client32.rs#L1049)
  - [`rfc5905_s9_2_valid_cmac_cannot_make_unknown_or_repeated_time_usable`](../../../rtl/tests/support/ntp_rfc_wire.rs#L363) · [top_split32 ✓](replay.txt#L283)
  - Sur deux sondages, les réponses signées avec T2 nul, T3 nul ou dates répétées ne changent pas la dernière mesure. Une réponse fraîche est ensuite acceptée.
  - *Limite* · La signification de zéro est définie en section 6 et les doublons en section 8. AES-CMAC relève du profil actualisé.

- **DESCRIPTION** · Un paquet doit passer les contrôles de format et de syntaxe des extensions avant traitement.
  - Échange natif client et serveur IPv4 et IPv6, sans authentification · [`ntp_types::unsigned_extension_word L60`](../../../rtl/src/ntp_types.rs#L60), [`ntp_server32::run L518`](../../../rtl/src/ntp_server32.rs#L518), [`ntp_client32::run L1049`](../../../rtl/src/ntp_client32.rs#L1049), [`ntp_client32::run L1390`](../../../rtl/src/ntp_client32.rs#L1390)
  - [`rfc5905_s9_2_native_client_and_server_round_trip_with_and_without_extensions`](../../../rtl/tests/support/ntp_rfc_exchange.rs#L155) · [ntp_client ✓](replay.txt#L92)
  - Une requête sans extension puis trois chaînes correctement formées permettent de restituer T2 et T3, la strate et les mesures attendues. La copie de la réponse n’ajoute pas de mesure.
  - *Limite* · Les extensions sans MAC suivent la RFC 7822. La vérification du doublon relève de la section 8.

- **MAY** · Le client peut choisir de rejeter les données d’une réponse crypto-NAK.
  - Client exigeant une authentification, IPv4 et IPv6 · [`ntp_client32::run L979`](../../../rtl/src/ntp_client32.rs#L979), [`ntp_client32::run L1007`](../../../rtl/src/ntp_client32.rs#L1007), [`ntp_client32::run L1349`](../../../rtl/src/ntp_client32.rs#L1349), [`ntp_client32::run L1666`](../../../rtl/src/ntp_client32.rs#L1666)
  - [`rfc5905_s9_2_crypto_nak_and_incomplete_authentication_cannot_apply_deny`](../../../rtl/tests/support/ntp_rfc_wire.rs#L324) · [top_split32 ✓](replay.txt#L282)
  - Le DENY avec identifiant de clé nul et sans empreinte, les longueurs tronquées, les suffixes et les extensions non couvertes ne ferment pas le sondage. Une réponse temporelle correctement signée aboutit.
  - *Limite* · Le refus des autres formes incomplètes suit le profil AES-CMAC. Le test porte sur le récepteur.

### [RFC 5905 · A.5.1.1](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.1.1)

- **EXEMPLE** · La référence d’une réponse temporelle ne doit pas dépasser son horodatage d’émission dans l’exemple de réception.
  - Client avec amont signé IPv4 et IPv6 · [`ntp_client32::run L1666`](../../../rtl/src/ntp_client32.rs#L1666), [`ntp_client32::run L1048`](../../../rtl/src/ntp_client32.rs#L1048), [`ntp_types::valid_server_times L51`](../../../rtl/src/ntp_types.rs#L51)
  - [`rfc5905_s7_3_signed_future_reference_preserves_poll_until_valid_reply`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1649) · [top_split32 ✓](replay.txt#L279)
  - Une réponse correctement signée dont la référence dépasse T3 d’une unité laisse le sondage ouvert. La réponse de référence égale à T3 fournit ensuite une mesure.
  - *Limite* · La section 7.3 définit les champs. Le contrôle de leur ordre relève de l’exemple de l’annexe.

- **EXEMPLE** · L’exemple de validation compare la référence du serveur à T3 avant de calculer la mesure.
  - Client classique avec T1 confirmé, IPv4 et IPv6 · [`ntp_types::valid_server_times L51`](../../../rtl/src/ntp_types.rs#L51), [`ntp_client32::run L1049`](../../../rtl/src/ntp_client32.rs#L1049)
  - [`rfc5905_a5_1_1_client_rejects_reference_time_later_than_transmit`](../../../rtl/tests/support/ntp_rfc_fields.rs#L124) · [ntp_client ✓](replay.txt#L45)
  - Pour deux T3 encadrant le changement d’ère, les références nulle, antérieure et égale passent. Une référence avancée de deux unités est refusée avant correction.
  - *Limite* · Le profil interprète zéro comme référence inconnue et traite l’ordre sur une demi-ère.

- **EXEMPLE** · L’exemple écarte une référence postérieure à la date d’émission du serveur.
  - Client classique avec T1 confirmé, IPv4 et IPv6 · [`ntp_types::valid_server_times L51`](../../../rtl/src/ntp_types.rs#L51), [`ntp_client32::run L1048`](../../../rtl/src/ntp_client32.rs#L1048)
  - [`rfc5905_a5_1_1_client_orders_reference_time_across_the_era`](../../../rtl/tests/support/ntp_rfc_client.rs#L197) · [ntp_client ✓](replay.txt#L44)
  - Une référence future de part et d’autre du changement d’ère laisse la requête ouverte. Une référence antérieure, égale ou inconnue permet ensuite une mesure de décalage nul.
  - *Limite* · L’ordre modulaire et la tolérance de la référence nulle sont des choix du profil.

### [RFC 5905 · A.5.2](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.2)

- **EXEMPLE** · Le filtre écarte une date qui ne dépasse pas celle de la dernière mesure retenue en régime synchronisé.
  - Filtre de réception par amont · [`clock_filter::run L731`](../../../rtl/src/clock_filter.rs#L731), [`clock_filter::run L733`](../../../rtl/src/clock_filter.rs#L733)
  - [`rfc5905_a5_2_eviction_never_restores_a_shorter_but_older_sample`](../../../rtl/tests/support/ntp_rfc_filter_matrix.rs#L208) · [clock_filter ✓](replay.txt#L30)
  - Quatre amonts, retours de date, égalités de délai, évictions puis huit absences et reprise, de part et d’autre du changement d’ère.
  - *Limite* · Le filtre local compare les T4 même sans verrouillage et peut rafraîchir les incertitudes de la mesure conservée.

### [RFC 5905 · A.5.3](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.3)

- **EXEMPLE** · La réponse immédiate inverse les adresses, reprend la version et Poll, place la date du demandeur dans Originate et produit ses propres dates de réception et d’émission.
  - Serveur unicast, modes clair et signé · [`ntp_server32::run L630`](../../../rtl/src/ntp_server32.rs#L630), [`ntp_server32::run L686`](../../../rtl/src/ntp_server32.rs#L686), [`ntp_server32::run L713`](../../../rtl/src/ntp_server32.rs#L713), [`ntp_server32::run L735`](../../../rtl/src/ntp_server32.rs#L735)
  - [`rfc5905_a5_3_fast_xmit_echoes_only_the_current_request_fields`](../../../rtl/tests/support/ntp_rfc_wire.rs#L736) · [top_split32 ✓](replay.txt#L272)
  - Des requêtes NTPv3 et NTPv4 enchaînées sur les deux familles conservent leurs ports, version, Poll et origine, sans reprendre les anciennes dates. Les réponses signées portent le bon identifiant et le bon code d’authentification.
  - *Limite* · AES-CMAC relève du profil actualisé. Le test ne couvre pas tous les modes de l’exemple.

### [RFC 5905 · A.5.5.1](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.5.1)

- **EXEMPLE** · La préférence pour la source en place cesse lorsque la meilleure survivante a une strate différente.
  - Classement et stabilité de la référence · [`selection::run L821`](../../../rtl/src/selection.rs#L821), [`selection::run L848`](../../../rtl/src/selection.rs#L848)
  - [`rfc5905_a5_5_1_stratum_change_overrides_clock_hop_protection`](../../../rtl/tests/support/ntp_rfc_selection.rs#L196) · [selection ✓](replay.txt#L165)
  - Les strates 2 à 15 et les quatre positions montrent quand le changement de strate annule la préférence.
  - *Limite* · Le FPGA impose aussi une distance du titulaire au plus triple de celle du meilleur.

- **EXEMPLE** · La préférence pour le titulaire suppose qu’il figure encore parmi les survivants.
  - Sélection après perte du consensus · [`selection::run L848`](../../../rtl/src/selection.rs#L848), [`selection::run L1284`](../../../rtl/src/selection.rs#L1284)
  - [`rfc5905_a5_5_1_loss_of_consensus_clears_the_previous_system_peer`](../../../rtl/tests/support/ntp_rfc_selection.rs#L241) · [selection ✓](replay.txt#L164)
  - Après une sélection vide, la meilleure source à égalité de strate reprend la main pour les quatre positions du titulaire précédent.
  - *Limite* · La remise à zéro de la préférence est le choix local.

### [RFC 5905 · A.5.5.2](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.5.2)

- **EXEMPLE** · Combiner les contributions à la distance racine sans sous-estimer une grande incertitude.
  - Calcul entier de la distance et admissibilité · [`selection::run L617`](../../../rtl/src/selection.rs#L617), [`selection::run L620`](../../../rtl/src/selection.rs#L620), [`selection::run L621`](../../../rtl/src/selection.rs#L621), [`selection::run L628`](../../../rtl/src/selection.rs#L628), [`selection::run L642`](../../../rtl/src/selection.rs#L642)
  - [`rfc5905_s11_2_1_root_distance_rounding_and_saturation_never_revive_a_bad_source`](../../../rtl/tests/selection.rs#L702) · [selection ✓](replay.txt#L158)
  - Une référence sur 128 bits vérifie arrondis, saturation, délais racine signés et exclusion des distances excessives.
  - *Limite* · Le FPGA ajoute la précision locale et rejette dès 1,5 s. La valeur de 10 ms avant division provient de l’annexe.

- **EXEMPLE** · La distance racine réunit demi-délai total, dispersions, croissance avec l’âge et gigue.
  - Calcul des six contributions avant sélection · [`selection::run L617`](../../../rtl/src/selection.rs#L617), [`selection::run L618`](../../../rtl/src/selection.rs#L618), [`selection::run L619`](../../../rtl/src/selection.rs#L619), [`selection::run L628`](../../../rtl/src/selection.rs#L628), [`selection::run L642`](../../../rtl/src/selection.rs#L642)
  - [`rfc5905_s11_2_1_each_distance_term_can_cross_the_strict_cutoff`](../../../rtl/tests/selection.rs#L791) · [selection ✓](replay.txt#L156)
  - Chaque terme fait franchir séparément la limite, en incluant un délai racine signé négatif et une reprise juste en dessous.
  - *Limite* · Le minimum de 10 ms avant division suit l’exemple. Le FPGA ajoute sa précision et rejette dès 1,5 s.

### [RFC 5905 · A.5.5.3](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.5.3)

- **EXEMPLE** · Les candidats trop éloignés de la référence sortent du calcul de sélection.
  - Bascule après acquisition du quorum · [`selection::run L642`](../../../rtl/src/selection.rs#L642), [`selection::run L771`](../../../rtl/src/selection.rs#L771), [`selection::run L821`](../../../rtl/src/selection.rs#L821)
  - [`rfc5905_a5_5_3_root_distance_failover_follows_the_only_usable_source`](../../../rtl/tests/client_sync.rs#L559) · [client_sync ✓](replay.txt#L7)
  - La seule source de dispersion acceptable occupe successivement les quatre emplacements puis revient au premier. Le RefID la suit.
  - *Limite* · La majorité des sources configurées est exigée au démarrage seulement.

- **EXEMPLE** · Une distance excessive disqualifie une source même si elle reste joignable.
  - Client à quatre amonts du profil France · [`selection::run L628`](../../../rtl/src/selection.rs#L628), [`selection::run L642`](../../../rtl/src/selection.rs#L642), [`sync_state::run L397`](../../../rtl/src/sync_state.rs#L397)
  - [`rfc5905_a5_5_3_root_distance_excludes_high_dispersion_and_recovers`](../../../rtl/tests/client_sync.rs#L528) · [client_sync ✓](replay.txt#L6)
  - À réponses concordantes, les dispersions de 1,4 s, 1,6 s et maximale provoquent verrouillage, perte puis reprise au retour à 1,4 s.
  - *Limite* · Le FPGA exige une distance strictement inférieure à 1,5 s. L’exemple retient 1 s plus la dérive sur un sondage.

- **EXEMPLE** · Une dépendance vers le système local rend le serveur distant inutilisable.
  - Bascule du client entre deux secondaires · [`clock_filter::run L624`](../../../rtl/src/clock_filter.rs#L624), [`clock_filter::run L644`](../../../rtl/src/clock_filter.rs#L644), [`selection::run L642`](../../../rtl/src/selection.rs#L642)
  - [`rfc5905_s11_2_1_loop_on_the_system_peer_fails_over_and_recovers`](../../../rtl/tests/client_sync.rs#L418) · [client_sync ✓](replay.txt#L9)
  - L’apparition d’une boucle sur le titulaire entraîne une bascule. Quand les deux bouclent, la synchronisation tombe puis revient avec des mesures propres.
  - *Limite* · Le test contrôle aussi la reprise locale après purge des observations.

- **EXEMPLE** · Une source suivant la référence système courante doit être écartée pour éviter une dépendance.
  - Nouvel examen des RefID lors du changement de source · [`selection::run L640`](../../../rtl/src/selection.rs#L640), [`selection::run L642`](../../../rtl/src/selection.rs#L642)
  - [`rfc5905_s11_2_1_dependency_is_rechecked_when_the_system_peer_changes`](../../../rtl/tests/selection.rs#L1178) · [selection ✓](replay.txt#L155)
  - Après changement du titulaire, un ancien candidat devenu indépendant contribue sans nouvelle mesure. Un changement de génération est aussi exercé.
  - *Limite* · L’exclusion dépend du titulaire précédemment sélectionné.

- **EXEMPLE** · Écarter le secondaire qui se déclare synchronisé sur la source système actuelle.
  - Protection de la combinaison contre une contribution dépendante · [`selection::run L640`](../../../rtl/src/selection.rs#L640), [`selection::run L642`](../../../rtl/src/selection.rs#L642), [`selection::run L858`](../../../rtl/src/selection.rs#L858)
  - [`rfc5905_s11_2_1_secondary_of_the_current_peer_cannot_bias_the_combination`](../../../rtl/tests/selection.rs#L1124) · [selection ✓](replay.txt#L159)
  - Pour chaque titulaire, le secondaire dépendant ne modifie pas le décalage combiné, même après l’arrivée d’un candidat indépendant.
  - *Limite* · Le test ne déduit aucune indépendance des sources au-delà des RefID déclarés.

### [RFC 5905 · A.5.5.6](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.5.6)

- **EXEMPLE** · L’exemple contrôle le seuil de panique avant de traiter l’état initial de l’horloge.
  - Asservissement au démarrage sans fréquence acquise · [`servo::run L664`](../../../rtl/src/servo.rs#L664), [`servo::run L716`](../../../rtl/src/servo.rs#L716), [`servo::run L1107`](../../../rtl/src/servo.rs#L1107)
  - [`rfc5905_a5_5_6_first_large_correction_is_the_only_step_even_past_panic`](../../../rtl/tests/support/ntp_rfc_discipline.rs#L130) · [servo ✓](replay.txt#L185)
  - Les deux extrêmes signés et les décalages de ±1 001 s produisent un seul saut initial. Une nouvelle mesure extrême mène à PANIC.
  - *Limite* · Le FPGA autorise ce premier saut au-delà de 1 000 s, ce qui diffère du contrôle préalable de l’annexe.

- **LOCAL** · Limiter la contribution intégrale à la marge laissée par la correction de phase.
  - Acquisition de fréquence aux périodes de 16 à 128 s · [`servo::run L804`](../../../rtl/src/servo.rs#L804), [`servo::run L827`](../../../rtl/src/servo.rs#L827)
  - [`rfc5905_a5_5_6_trim_limit_keeps_only_the_available_integral_headroom`](../../../rtl/tests/support/ntp_rfc_discipline.rs#L90) · [servo ✓](replay.txt#L188)
  - Recherche de la première saturation dans les deux sens, puis contrôle de la commande et de la fréquence conservée de part et d’autre de cette borne.
  - *Limite* · La loi de saturation du FPGA est spécifique au profil.

- **LOCAL** · Lors d’une correction progressive saturée, une inversion doit rester possible sans accumulation intégrale excessive.
  - Asservissement après une excursion persistante · [`servo::run L726`](../../../rtl/src/servo.rs#L726), [`servo::run L738`](../../../rtl/src/servo.rs#L738), [`servo::run L804`](../../../rtl/src/servo.rs#L804)
  - [`rfc5905_a5_5_6_persistent_slew_reverses_without_integrator_windup`](../../../rtl/tests/support/ntp_rfc_discipline.rs#L486) · [servo ✓](replay.txt#L187)
  - Sur 32 corrections limitées après 900 s, le signe s’inverse immédiatement à mi-parcours. Après retour à zéro, une nouvelle excursion est filtrée.
  - *Limite* · Ce cas sans confirmation de saut D1 conserve la correction progressive après temporisation.

- **LOCAL** · Un événement de panique ne corrige pas l’horloge et ne prolonge pas le délai de surveillance.
  - Protection de la date de correction après verrouillage · [`servo::run L664`](../../../rtl/src/servo.rs#L664), [`servo::run L726`](../../../rtl/src/servo.rs#L726), [`servo::run L1088`](../../../rtl/src/servo.rs#L1088), [`servo::run L1113`](../../../rtl/src/servo.rs#L1113)
  - [`rfc5905_a5_5_6_panic_cannot_refresh_the_watch_timer_or_replay_a_correction`](../../../rtl/tests/support/ntp_rfc_discipline.rs#L227) · [servo ✓](replay.txt#L186)
  - Pour les deux signes, des paniques à 16, 899, 900 et 901 s ne déplacent pas la référence. Un doublon reste sans effet et la reprise est possible.
  - *Limite* · Le FPGA peut reprendre sans redémarrage. L’exemple A.5.5.4 prévoit un arrêt du programme.

### [RFC 5905 · 10](https://www.rfc-editor.org/rfc/rfc5905.html#section-10)

- **DESCRIPTION** · Chaque association entretient son propre historique de huit observations et ses statistiques.
  - Quatre filtres partageant le calcul matériel · [`clock_filter::run L647`](../../../rtl/src/clock_filter.rs#L647), [`clock_filter::run L685`](../../../rtl/src/clock_filter.rs#L685), [`clock_filter::run L708`](../../../rtl/src/clock_filter.rs#L708), [`clock_filter::run L733`](../../../rtl/src/clock_filter.rs#L733)
  - [`rfc5905_s10_seeded_multi_peer_stream_matches_independent_windows`](../../../rtl/tests/support/ntp_rfc_filter_matrix.rs#L144) · [clock_filter ✓](replay.txt#L32)
  - Un flux reproductible de 4 096 événements mêle absences, délais égaux, valeurs extrêmes et changements d’ère. Les résultats suivent quatre fenêtres indépendantes.
  - *Limite* · Le modèle reproduit les conventions locales de saturation et d’arrondi.

- **DESCRIPTION** · La dispersion dépend du rang par délai et la gigue mesure les écarts quadratiques au meilleur décalage.
  - Statistiques d’une fenêtre pleine · [`clock_filter::run L708`](../../../rtl/src/clock_filter.rs#L708), [`clock_filter::run L715`](../../../rtl/src/clock_filter.rs#L715), [`clock_filter::run L740`](../../../rtl/src/clock_filter.rs#L740)
  - [`rfc5905_s10_dispersion_weights_follow_delay_rank_and_jitter_uses_the_best_sample`](../../../rtl/tests/clock_filter.rs#L447) · [clock_filter ✓](replay.txt#L25)
  - Une contribution de dispersion parcourt les huit rangs. Les sept autres décalages s’écartent du meilleur de 5 000 unités de temps.
  - *Limite* · Le filtre matériel n’applique pas le plancher de gigue lié à la précision décrit dans cette section.

- **DESCRIPTION** · La dispersion d’une mesure augmente avec son âge et limite sa durée d’utilisation.
  - Vieillissement des mesures avant classement · [`clock_filter::MAXDISP L226`](../../../rtl/src/clock_filter.rs#L226), [`clock_filter::run L685`](../../../rtl/src/clock_filter.rs#L685), [`clock_filter::run L691`](../../../rtl/src/clock_filter.rs#L691)
  - [`rfc5905_s10_best_sample_expires_at_exact_dispersion_limit_across_the_era`](../../../rtl/tests/clock_filter.rs#L788) · [clock_filter ✓](replay.txt#L24)
  - Une mesure de dispersion initiale proche du maximum cède la place à une autre au seuil exact, à un tic près, y compris au changement d’ère.
  - *Limite* · L’exclusion individuelle à 16 s de dispersion est le critère local.

- **DESCRIPTION** · Le filtre classe huit observations par délai croissant afin de choisir la plus rapide.
  - Filtre d’un amont · [`clock_filter::run L694`](../../../rtl/src/clock_filter.rs#L694), [`clock_filter::run L702`](../../../rtl/src/clock_filter.rs#L702), [`clock_filter::run L733`](../../../rtl/src/clock_filter.rs#L733)
  - [`rfc5905_s10_all_5040_delay_orderings_before_a_new_best`](../../../rtl/tests/support/ntp_rfc_filter_matrix.rs#L124) · [clock_filter ✓](replay.txt#L31)
  - Les 5 040 permutations des sept délais précédant un nouveau minimum sont comparées à un modèle indépendant, avec blocages de sortie.
  - *Limite* · Le dernier délai est toujours le meilleur dans cette série.

- **DESCRIPTION** · Les observations exploitables sont classées par délai et les places sans mesure contribuent à la dispersion maximale pondérée.
  - Fenêtres incomplètes au passage d’ère · [`clock_filter::run L648`](../../../rtl/src/clock_filter.rs#L648), [`clock_filter::run L694`](../../../rtl/src/clock_filter.rs#L694), [`clock_filter::run L708`](../../../rtl/src/clock_filter.rs#L708), [`clock_filter::run L740`](../../../rtl/src/clock_filter.rs#L740)
  - [`rfc5905_s10_sparse_windows_age_and_rank_only_answered_polls_across_the_era`](../../../rtl/tests/clock_filter.rs#L524) · [clock_filter ✓](replay.txt#L26)
  - Les 128 historiques avec dernière réponse présente vérifient le rang, l’âge, la dispersion et la gigue des mesures disponibles.
  - *Limite* · Le FPGA insère une place vide à chaque sondage manqué. Le texte décrit une insertion après trois absences consécutives.

- **LOCAL** · Conserver la fraction de seconde pour décider si une mesure atteint la dispersion maximale.
  - Calcul matériel du vieillissement au taux PHI · [`clock_filter::run L686`](../../../rtl/src/clock_filter.rs#L686), [`clock_filter::run L688`](../../../rtl/src/clock_filter.rs#L688)
  - [`rfc5905_s10_subsecond_age_at_the_dispersion_boundary`](../../../rtl/tests/support/ntp_rfc_filter_matrix.rs#L180) · [clock_filter ✓](replay.txt#L33)
  - Le modèle vérifie sept âges et trois positions autour du seuil, avec ou sans changement d’ère.
  - *Limite* · Le produit entier par 64 425 unités par seconde et la troncature sont des choix de calcul.

### [RFC 5905 · 11.2.1](https://www.rfc-editor.org/rfc/rfc5905.html#section-11.2.1)

- **DESCRIPTION** · Avec deux candidats, les deux centres doivent appartenir à l’intervalle commun de largeur positive.
  - Conditions aux bornes et comparaison signée · [`selection::run L671`](../../../rtl/src/selection.rs#L671), [`selection::run L680`](../../../rtl/src/selection.rs#L680), [`selection::run L742`](../../../rtl/src/selection.rs#L742), [`selection::run L752`](../../../rtl/src/selection.rs#L752)
  - [`rfc5905_s11_2_1_two_peers_need_both_midpoints_inside_the_overlap`](../../../rtl/tests/support/ntp_rfc_selection.rs#L131) · [selection ✓](replay.txt#L170)
  - Trois positions de base, quatre écarts et deux ordres d’arrivée distinguent centres inclus, simple recouvrement et contact ponctuel.

- **DESCRIPTION** · Chercher un intervalle majoritaire de largeur positive en tenant compte des centres et des distances propres aux sources.
  - Sélection à quatre candidats de rayons différents · [`selection::run L671`](../../../rtl/src/selection.rs#L671), [`selection::run L740`](../../../rtl/src/selection.rs#L740), [`selection::run L744`](../../../rtl/src/selection.rs#L744), [`selection::run L752`](../../../rtl/src/selection.rs#L752)
  - [`rfc5905_s11_2_1_asymmetric_intervals_match_subset_enumeration`](../../../rtl/tests/support/ntp_rfc_selection.rs#L163) · [selection ✓](replay.txt#L166)
  - Les 512 configurations reproductibles avec bornes souvent communes sont comparées à une énumération des sous-ensembles.
  - *Limite* · L’oracle admet au plus le nombre toléré de centres extérieurs. L’étape 5 du texte formule une égalité.

- **DESCRIPTION** · La sélection recalcule la distance des sources et écarte celles devenues inutilisables.
  - Vieillissement de la référence en place · [`selection::run L600`](../../../rtl/src/selection.rs#L600), [`selection::run L628`](../../../rtl/src/selection.rs#L628), [`selection::run L642`](../../../rtl/src/selection.rs#L642)
  - [`rfc5905_s11_2_1_age_alone_can_disqualify_the_incumbent_across_an_era`](../../../rtl/tests/selection.rs#L639) · [selection ✓](replay.txt#L153)
  - Seul le secours se rafraîchit. Le titulaire franchit le seuil par vieillissement seul au passage d’ère et perd sa place.
  - *Limite* · Le seuil strict de 1,5 s et les arrondis sont locaux.

- **DESCRIPTION** · Les sources inutilisables sont retirées avant la recherche d’un accord majoritaire.
  - Démarrage à quatre sources et poursuite après acquisition · [`selection::run L564`](../../../rtl/src/selection.rs#L564), [`selection::run L566`](../../../rtl/src/selection.rs#L566), [`selection::run L569`](../../../rtl/src/selection.rs#L569), [`selection::run L760`](../../../rtl/src/selection.rs#L760), [`selection::run L771`](../../../rtl/src/selection.rs#L771)
  - [`rfc5905_s11_2_1_alarm_and_unreachable_sources_cannot_count_towards_startup`](../../../rtl/tests/selection.rs#L833) · [selection ✓](replay.txt#L154)
  - Les sources en alarme ou de joignabilité nulle ne forment pas le quorum initial. Deux sources utilisables suffisent ensuite dans le scénario.
  - *Limite* · Le démarrage local demande trois avis sur quatre. Le minimum est configurable dans la RFC et vaut un par défaut.

- **DESCRIPTION** · Ne retenir pour le regroupement que les centres compris dans l’intervalle de majorité.
  - Sélection de quatre pairs · [`selection::run L740`](../../../rtl/src/selection.rs#L740), [`selection::run L744`](../../../rtl/src/selection.rs#L744), [`selection::run L752`](../../../rtl/src/selection.rs#L752), [`selection::run L807`](../../../rtl/src/selection.rs#L807)
  - [`rfc5905_s11_2_1_four_peer_majorities_match_subset_enumeration`](../../../rtl/tests/support/ntp_rfc_selection.rs#L304) · [selection ✓](replay.txt#L168)
  - Les 625 répartitions sur cinq décalages sont comparées à l’énumération indépendante des groupes, jusqu’au résultat de combinaison.
  - *Limite* · Grille à rayon commun et strates distinctes. Le critère de centres extérieurs est au plus le nombre toléré.

- **DESCRIPTION** · Ordonnancer les bornes des intervalles de correction avant le décompte des majorités.
  - Comparateur des extrémités signées · [`selection::run L671`](../../../rtl/src/selection.rs#L671), [`selection::run L679`](../../../rtl/src/selection.rs#L679), [`selection::run L742`](../../../rtl/src/selection.rs#L742)
  - [`rfc5905_s11_2_1_far_apart_signed_extremes_never_look_adjacent`](../../../rtl/tests/support/ntp_rfc_selection.rs#L142) · [selection ✓](replay.txt#L167)
  - Les décalages aux deux extrêmes signés restent disjoints dans les partitions deux contre deux et les variantes majoritaires.
  - *Limite* · L’élargissement du calcul prévient un rapprochement artificiel par débordement.

- **DESCRIPTION** · Rechercher un groupe strictement majoritaire par intersection des intervalles de correction.
  - Sélection parmi trois sources · [`selection::run L671`](../../../rtl/src/selection.rs#L671), [`selection::run L740`](../../../rtl/src/selection.rs#L740), [`selection::run L744`](../../../rtl/src/selection.rs#L744), [`selection::run L752`](../../../rtl/src/selection.rs#L752)
  - [`rfc5905_s11_2_1_three_peer_intersections_match_subset_enumeration`](../../../rtl/tests/support/ntp_rfc_selection.rs#L290) · [selection ✓](replay.txt#L169)
  - Les 49 couples de décalages sur une grille autour des bornes sont testés dans trois rotations et comparés à un modèle par sous-ensembles.
  - *Limite* · Rayons identiques et nombre de centres hors intervalle borné par la tolérance.

- **DESCRIPTION** · Sans majorité de centres compatibles, suspendre la sélection de la source système.
  - Deux paires disjointes parmi quatre sources · [`selection::run L740`](../../../rtl/src/selection.rs#L740), [`selection::run L771`](../../../rtl/src/selection.rs#L771), [`selection::run L1284`](../../../rtl/src/selection.rs#L1284)
  - [`rfc5905_s11_2_1_two_disjoint_pairs_cannot_retain_an_old_majority`](../../../rtl/tests/selection.rs#L952) · [selection ✓](replay.txt#L160)
  - Les six distributions des paires bloquent le démarrage et font perdre la sélection acquise lorsque le consensus disparaît.
  - *Limite* · Une sélection vide ne mesure pas à elle seule le délai de perte de synchronisation publié.

- **LOCAL** · Purger les observations d’une source circulaire avant de réexaminer son RefID.
  - Filtre des secondaires référant la machine locale ou leur propre adresse · [`clock_filter::run L624`](../../../rtl/src/clock_filter.rs#L624), [`clock_filter::run L644`](../../../rtl/src/clock_filter.rs#L644)
  - [`rfc5905_s11_2_1_circular_sample_cannot_survive_a_refid_change`](../../../rtl/tests/clock_filter.rs#L648) · [clock_filter ✓](replay.txt#L27)
  - Sur les quatre emplacements, une mesure circulaire à très faible délai est invalidée. Une absence puis une bonne mesure ne la réintroduisent pas.
  - *Limite* · L’annexe A.5.5.3 illustre le rejet des boucles. La purge intégrale de la fenêtre est locale.

- **LOCAL** · Une référence locale déclarée par un serveur secondaire ne peut compléter le quorum initial.
  - Exclusion des boucles avant sélection de deux amonts · [`clock_filter::run L624`](../../../rtl/src/clock_filter.rs#L624), [`selection::run L760`](../../../rtl/src/selection.rs#L760), [`selection::run L771`](../../../rtl/src/selection.rs#L771)
  - [`rfc5905_s11_2_1_local_reference_cannot_supply_a_startup_majority`](../../../rtl/tests/client_sync.rs#L399) · [client_sync ✓](replay.txt#L8)
  - Les trois RefID locaux sur chacun des deux emplacements empêchent une acquisition sur le seul amont restant.
  - *Limite* · La règle de démarrage locale exige ici les deux sources configurées.

- **LOCAL** · Écarter un secondaire qui se désigne lui-même comme référence.
  - Admissibilité des observations avant sélection · [`clock_filter::run L624`](../../../rtl/src/clock_filter.rs#L624), [`clock_filter::run L629`](../../../rtl/src/clock_filter.rs#L629)
  - [`rfc5905_s11_2_1_self_referencing_secondary_never_becomes_system_peer`](../../../rtl/tests/client_sync.rs#L391) · [client_sync ✓](replay.txt#L10)
  - Deux secondaires annonçant chacun leur propre identifiant ne provoquent aucun verrouillage en huit tours.
  - *Limite* · Ce contrôle de l’auto-référence distante étend les vérifications de l’exemple A.5.5.3.

### [RFC 5905 · 11.2.2](https://www.rfc-editor.org/rfc/rfc5905.html#section-11.2.2)

- **DESCRIPTION** · Arrêter l’élimination si la gigue de sélection maximale est strictement sous la plus petite gigue des pairs ou si le minimum de survivants est atteint.
  - Regroupement de quatre survivants, minimum local de trois · [`selection::run L793`](../../../rtl/src/selection.rs#L793), [`selection::run L804`](../../../rtl/src/selection.rs#L804), [`selection::run L807`](../../../rtl/src/selection.rs#L807)
  - [`rfc5905_s11_2_2_cluster_stops_strictly_below_minimum_peer_jitter`](../../../rtl/tests/selection.rs#L993) · [selection ✓](replay.txt#L161)
  - Pour chaque position de la source extrême, un tic sous la limite la conserve, l’égalité et un tic au-dessus l’éliminent.

- **LOCAL** · En cas d’égalité pour la pire gigue de sélection, retirer le plus petit numéro d’emplacement.
  - Départage déterministe du regroupement · [`selection::run L796`](../../../rtl/src/selection.rs#L796), [`selection::run L807`](../../../rtl/src/selection.rs#L807)
  - [`rfc5905_s11_2_2_equal_cluster_scores_drop_the_lowest_slot_even_when_it_arrives_last`](../../../rtl/tests/support/ntp_rfc_selection.rs#L315) · [selection ✓](replay.txt#L171)
  - Six répartitions et trois ordres d’arrivée, dont le plus petit indice reçu en dernier, sont comparés au modèle.
  - *Limite* · La RFC désigne un maximum sans imposer ce départage.

### [RFC 5905 · 11.2.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-11.2.3)

- **DESCRIPTION** · Ajouter la valeur absolue du décalage combiné à l’incrément de dispersion racine.
  - Calcul de la dispersion après sélection · [`sync_state::run L402`](../../../rtl/src/sync_state.rs#L402), [`sync_state::run L403`](../../../rtl/src/sync_state.rs#L403), [`sync_state::run L423`](../../../rtl/src/sync_state.rs#L423), [`sync_state::run L449`](../../../rtl/src/sync_state.rs#L449)
  - [`rfc5905_s11_2_3_local_dispersion_includes_absolute_combined_offset`](../../../rtl/tests/sync_state.rs#L762) · [sync_state ✓](replay.txt#L203)
  - Le modèle retrouve la dispersion attendue pour des décalages des deux signes sans changement du délai racine ni de la date de référence.
  - *Limite* · Le calcul utilise les règles locales d’arrondi et de plancher.

- **DESCRIPTION** · Ajouter un à la strate de la source système, la strate 16 indiquant une horloge non synchronisée.
  - Limite de strate du client avant diffusion · [`sync_state::run L397`](../../../rtl/src/sync_state.rs#L397), [`sync_state::run L399`](../../../rtl/src/sync_state.rs#L399), [`sync_state::run L529`](../../../rtl/src/sync_state.rs#L529), [`sync_state::run L822`](../../../rtl/src/sync_state.rs#L822)
  - [`rfc5905_s11_2_3_stratum_ceiling_releases_sync_until_a_usable_update`](../../../rtl/tests/client_sync.rs#L591) · [client_sync ✓](replay.txt#L12)
  - Les amonts de strate 14 donnent la strate 15. Le passage à 15 retire le verrouillage publié, puis une strate admissible permet la reprise.
  - *Limite* · La limite de 14 pour un amont exploitable est locale. La strate observée est interne.

- **DESCRIPTION** · Combiner les décalages des survivants avec des poids normalisés inversement proportionnels aux distances de synchronisation.
  - Calcul du décalage à trois amonts · [`selection::run L859`](../../../rtl/src/selection.rs#L859), [`selection::run L885`](../../../rtl/src/selection.rs#L885), [`selection::run L960`](../../../rtl/src/selection.rs#L960)
  - [`rfc5905_s11_2_3_combination_uses_inverse_root_distance_with_both_offset_signs`](../../../rtl/tests/selection.rs#L1033) · [selection ✓](replay.txt#L162)
  - Les poids relatifs 4, 2 et 1 donnent le décalage attendu pour les deux signes et trois ordres d’arrivée.
  - *Limite* · Les distances sont choisies pour obtenir des poids exacts en virgule fixe.

- **DESCRIPTION** · La dispersion racine de la source système reçoit un seul incrément local tenant compte du décalage combiné en valeur absolue.
  - Client à quatre amonts du profil France · [`selection::run L960`](../../../rtl/src/selection.rs#L960), [`sync_state::run L403`](../../../rtl/src/sync_state.rs#L403), [`sync_state::run L437`](../../../rtl/src/sync_state.rs#L437), [`sync_state::run L449`](../../../rtl/src/sync_state.rs#L449)
  - [`rfc5905_s11_2_3_four_sources_publish_one_local_increment_after_combining`](../../../rtl/tests/client_sync.rs#L211) · [client_sync ✓](replay.txt#L11)
  - Quatre amonts concordants pendant douze tours vérifient un incrément unique pour zéro et les deux signes d’un même décalage.
  - *Limite* · La logique locale utilise la gigue combinée avec un plancher de précision et ajoute le vieillissement après application du minimum.

- **DESCRIPTION** · La mise à jour système cumule le délai racine et le trajet local. La dispersion inclut les erreurs du pair, la gigue, le vieillissement et la valeur absolue du décalage.
  - Serveur discipliné par une source IPv4, réponses IPv4 et IPv6 · [`sync_state::run L403`](../../../rtl/src/sync_state.rs#L403), [`sync_state::run L424`](../../../rtl/src/sync_state.rs#L424), [`sync_state::run L449`](../../../rtl/src/sync_state.rs#L449), [`ntp_server32::run L634`](../../../rtl/src/ntp_server32.rs#L634)
  - [`rfc5905_s12_root_metrics_reach_both_network_families_and_age_between_polls`](../../../rtl/tests/support/ntp_rfc_wire.rs#L555) · [top_split32 ✓](replay.txt#L273)
  - Après huit mesures, le délai publié correspond au cumul attendu et la dispersion croît avec le temps, à une unité de format court près.
  - *Limite* · La formule est en 11.2.3. La section 12 traite du processus périodique. Le correctif EID 5601 précise la date de calcul. Le test réutilise des états internes et une horloge accélérée.

- **DESCRIPTION** · Lors de la mise à jour, les métriques publiées doivent correspondre à la même source système et au même décalage combiné.
  - Pipeline de publication des variables système · [`sync_state::run L804`](../../../rtl/src/sync_state.rs#L804), [`sync_state::run L816`](../../../rtl/src/sync_state.rs#L816), [`sync_state::run L829`](../../../rtl/src/sync_state.rs#L829), [`sync_state::run L839`](../../../rtl/src/sync_state.rs#L839)
  - [`rfc5905_s11_2_3_back_to_back_updates_keep_each_peers_metrics_together`](../../../rtl/tests/sync_state.rs#L868) · [sync_state ✓](replay.txt#L201)
  - Les instantanés issus de 64 sélections consécutives, dont un décalage signé minimal, suivent la file attendue sans mélange de mesures.
  - *Limite* · L’atomicité par cycle est la réalisation matérielle de la mise à jour. Le modèle emploie les formules locales.

- **DESCRIPTION** · Écarter une mise à jour dont la date de réception ne dépasse pas strictement celle de la dernière mise à jour utilisée.
  - Ordre global des T4 dans une même génération d’horloge · [`servo::run L630`](../../../rtl/src/servo.rs#L630), [`servo::run L631`](../../../rtl/src/servo.rs#L631), [`servo::run L650`](../../../rtl/src/servo.rs#L650), [`servo::run L1088`](../../../rtl/src/servo.rs#L1088)
  - [`rfc5905_s11_2_3_only_strictly_newer_t4_can_drive_the_clock_across_peers`](../../../rtl/tests/servo.rs#L404) · [servo ✓](replay.txt#L178)
  - L’alternance entre amonts, avec ou sans changement d’ère, élimine les T4 égaux ou antérieurs qui auraient provoqué une panique. Un tic de plus est accepté.
  - *Limite* · La comparaison modulaire suppose des dates distantes de moins d’une demi-ère.

- **LOCAL** · Additionner les termes de dispersion avant arrondi vers le haut et saturer au maximum du champ publié.
  - Conversion de la dispersion système en format court · [`sync_state::run L403`](../../../rtl/src/sync_state.rs#L403), [`sync_state::run L423`](../../../rtl/src/sync_state.rs#L423), [`sync_state::run L437`](../../../rtl/src/sync_state.rs#L437), [`sync_state::run L444`](../../../rtl/src/sync_state.rs#L444), [`sync_state::run L449`](../../../rtl/src/sync_state.rs#L449)
  - [`rfc5905_s11_2_3_dispersion_sums_before_rounding_and_never_wraps`](../../../rtl/tests/sync_state.rs#L792) · [sync_state ✓](replay.txt#L202)
  - Quatre valeurs de dispersion amont, les deux signes et des sommes extrêmes sont comparés à un modèle large sans retour à zéro.
  - *Limite* · L’ordre des arrondis et la saturation relèvent du profil numérique.

- **LOCAL** · Calculer le décalage pondéré et la gigue sans changer le signe des écarts aux limites du domaine numérique.
  - Combinaison de quatre amonts de distances inégales avec gigue non nulle · [`selection::run L885`](../../../rtl/src/selection.rs#L885), [`selection::run L792`](../../../rtl/src/selection.rs#L792), [`selection::run L960`](../../../rtl/src/selection.rs#L960), [`selection::run L961`](../../../rtl/src/selection.rs#L961), [`selection::run L977`](../../../rtl/src/selection.rs#L977)
  - [`rfc5905_s11_2_3_unequal_distances_and_nonzero_jitter_at_signed_extremes`](../../../rtl/tests/support/ntp_rfc_selection.rs#L332) · [selection ✓](replay.txt#L173)
  - Les deux signes, trois bases, quatre amplitudes et quatre rotations sont comparés au modèle entier.
  - *Limite* · Le FPGA ajoute la variance pondérée autour du pair système au carré de sa gigue. La RFC décrit la combinaison des statistiques des pairs et de la gigue de sélection.

- **LOCAL** · Conserver la gigue même lorsque les contributions opposées s’annulent et tronquer vers zéro la correction relative à la source système.
  - Combinaison en virgule fixe à trois distances égales · [`selection::run L885`](../../../rtl/src/selection.rs#L885), [`selection::run L792`](../../../rtl/src/selection.rs#L792), [`selection::run L958`](../../../rtl/src/selection.rs#L958), [`selection::run L960`](../../../rtl/src/selection.rs#L960), [`selection::run L961`](../../../rtl/src/selection.rs#L961)
  - [`rfc5905_s11_2_3_cancelling_offsets_preserve_jitter_and_truncate_toward_zero`](../../../rtl/tests/support/ntp_rfc_selection.rs#L275) · [selection ✓](replay.txt#L172)
  - Le résidu signé parcourt −4 à +4 tics autour de trois bases dont les deux extrêmes. La division par trois conserve les bons seuils et la gigue.
  - *Limite* · La RFC ne prescrit ni cette troncature ni la variance locale autour de la source système.

- **LOCAL** · Conserver les bits hauts des carrés d’écarts et de leur somme avant normalisation.
  - Accumulateur de variance de la combinaison · [`selection::run L791`](../../../rtl/src/selection.rs#L791), [`selection::run L792`](../../../rtl/src/selection.rs#L792), [`selection::run L961`](../../../rtl/src/selection.rs#L961), [`selection::run L977`](../../../rtl/src/selection.rs#L977)
  - [`rfc5905_s11_2_3_variance_above_u64_keeps_all_high_bits`](../../../rtl/tests/support/ntp_rfc_selection.rs#L182) · [selection ✓](replay.txt#L174)
  - Les deux signes et des écarts autour de 2^32 tics font franchir aux carrés la limite de 64 bits sans perdre la gigue calculée.
  - *Limite* · Ce contrôle vise la largeur du calcul local de variance.

- **LOCAL** · Seule une estimation valide peut déplacer la dernière date T4 utilisée par l’asservissement.
  - Contrôle de fraîcheur après sélection invalide · [`servo::run L630`](../../../rtl/src/servo.rs#L630), [`servo::run L650`](../../../rtl/src/servo.rs#L650), [`servo::run L651`](../../../rtl/src/servo.rs#L651), [`servo::run L1088`](../../../rtl/src/servo.rs#L1088)
  - [`rfc5905_s11_2_3_invalid_estimate_cannot_advance_t4_or_block_recovery`](../../../rtl/tests/support/ntp_rfc_discipline.rs#L161) · [servo ✓](replay.txt#L189)
  - Des estimations invalides datées du présent ou du futur laissent passer la correction valide suivante, y compris au changement d’ère.
  - *Limite* · Le bit de validité et le traitement des entrées invalides relèvent de l’interface interne.

- **MUST** · Après une correction par saut, réinitialiser toutes les associations.
  - Invalider les observations de la génération antérieure dans l’asservissement · [`servo::run L627`](../../../rtl/src/servo.rs#L627), [`servo::run L630`](../../../rtl/src/servo.rs#L630), [`servo::run L635`](../../../rtl/src/servo.rs#L635), [`servo::run L1085`](../../../rtl/src/servo.rs#L1085), [`servo::run L1088`](../../../rtl/src/servo.rs#L1088)
  - [`rfc5905_s11_2_3_backward_step_restarts_t4_ordering_only_in_the_new_epoch`](../../../rtl/tests/servo.rs#L506) · [servo ✓](replay.txt#L177)
  - Un saut initial de −2 s autorise une date T4 antérieure dans la nouvelle génération uniquement, y compris si le saut franchit une limite d’ère.
  - *Limite* · Couverture partielle. L’essai du servo ne vérifie pas la réinitialisation de chaque association ni celle des autres étages.

- **MUST** · Une correction par saut qui invalide les données des pairs impose de réinitialiser toutes les associations.
  - Client, réacquisition après un saut · [`ntp_client32::run L715`](../../../rtl/src/ntp_client32.rs#L715), [`ntp_client32::run L1373`](../../../rtl/src/ntp_client32.rs#L1373), [`ntp_client32::run L1735`](../../../rtl/src/ntp_client32.rs#L1735)
  - [`rfc5905_s11_2_3_acquisition_restarts_duplicate_detection`](../../../rtl/tests/support/ntp_rfc_client.rs#L776) · [ntp_client ✓](replay.txt#L46)
  - Après recul de deux secondes et changement de génération, l’ancienne origine échoue mais une nouvelle requête accepte le même T3 et fournit une mesure dans la nouvelle génération.
  - *Limite* · Une seule association par essai. Les états de limitation et d’interdiction peuvent survivre à un saut, contrairement à un redémarrage intégral.

- **SHOULD** · Sur panique, arrêter le programme en inscrivant un diagnostic au journal système.
  - Réaction du serveur matériel après verrouillage · [`servo::run L751`](../../../rtl/src/servo.rs#L751), [`servo::run L858`](../../../rtl/src/servo.rs#L858), [`servo::run L1098`](../../../rtl/src/servo.rs#L1098)
  - [`rfc5905_s11_3_panic_threshold_after_lock_is_strict_for_both_signs`](../../../rtl/tests/servo.rs#L881) · [servo ✓](replay.txt#L180)
  - Le test observe l’état PANIC et le retrait de synchronisation au-delà du seuil.
  - *Limite* · Écart de profil. Le serveur matériel poursuit son fonctionnement et permet une reprise. Aucun arrêt avec journalisation système n’est démontré.

### [RFC 5905 · 11.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-11.3)

- **DESCRIPTION** · L’état de panique correspond à un écart absolu strictement supérieur à 1 000 s.
  - Détection après acquisition de la synchronisation · [`servo::above_panic L249`](../../../rtl/src/servo.rs#L249), [`servo::PANICT_Q L285`](../../../rtl/src/servo.rs#L285), [`servo::run L664`](../../../rtl/src/servo.rs#L664), [`servo::run L751`](../../../rtl/src/servo.rs#L751)
  - [`rfc5905_s11_3_panic_threshold_after_lock_is_strict_for_both_signs`](../../../rtl/tests/servo.rs#L881) · [servo ✓](replay.txt#L180)
  - À 1 000 s et à un tic de part et d’autre, les deux signes distinguent le seuil exact de la première valeur déclenchant PANIC.
  - *Limite* · Le premier réglage de l’horloge suit une politique différente.

- **LOCAL** · Adapter le terme intégral au temps réellement écoulé et à la période de sondage retenue lors de la correction.
  - Loi proportionnelle intégrale du servo · [`servo::run L676`](../../../rtl/src/servo.rs#L676), [`servo::run L685`](../../../rtl/src/servo.rs#L685), [`servo::run L791`](../../../rtl/src/servo.rs#L791), [`servo::run L1093`](../../../rtl/src/servo.rs#L1093), [`servo::run L1114`](../../../rtl/src/servo.rs#L1114)
  - [`rfc5905_s11_3_every_poll_transition_scales_the_elapsed_integral`](../../../rtl/tests/support/ntp_rfc_discipline.rs#L52) · [servo ✓](replay.txt#L190)
  - Les 49 transitions entre exposants 4 à 10 sont exercées pour les deux signes et plusieurs durées. Un changement de configuration ne raccourcit pas la correction en cours.
  - *Limite* · La RFC décrit une discipline combinant verrouillage de phase et de fréquence. La loi de gain du FPGA est propre au projet.

- **LOCAL** · Après une longue absence, conserver la fréquence seule et borner le gain intégral de reprise.
  - Reprise de la discipline après perte de mesures fraîches · [`servo::shr_poll L331`](../../../rtl/src/servo.rs#L331), [`servo::run L685`](../../../rtl/src/servo.rs#L685), [`servo::run L791`](../../../rtl/src/servo.rs#L791), [`servo::run L857`](../../../rtl/src/servo.rs#L857), [`servo::run L1088`](../../../rtl/src/servo.rs#L1088)
  - [`rfc5905_s11_3_holdover_preserves_only_frequency_and_resumes_with_capped_gain`](../../../rtl/tests/support/ntp_rfc_discipline.rs#L205) · [servo ✓](replay.txt#L193)
  - Après cent périodes, une ancienne observation ne réactive pas la correction. Une date fraîche et un décalage opposé compensent la fréquence précédente pour les deux signes et les sept périodes.
  - *Limite* · La borne intégrale de reprise relève de la loi locale.

- **LOCAL** · Borner l’exposant à 4…10 et séparer l’expiration de la correction de phase de celle du verrouillage.
  - Temporisations du servo sur la première mesure · [`servo::run L676`](../../../rtl/src/servo.rs#L676), [`servo::run L857`](../../../rtl/src/servo.rs#L857), [`servo::run L858`](../../../rtl/src/servo.rs#L858), [`servo::run L1093`](../../../rtl/src/servo.rs#L1093), [`servo::run L1097`](../../../rtl/src/servo.rs#L1097)
  - [`rfc5905_s11_3_slew_and_holdover_expire_at_separate_poll_boundaries`](../../../rtl/tests/servo.rs#L831) · [servo ✓](replay.txt#L181)
  - Les 256 exposants d’entrée vérifient la fin de correction après une période et la perte de synchronisation après huit, au passage d’ère.
  - *Limite* · Ces temporisations et la borne haute de 10 sont des choix de ce profil.

- **LOCAL** · En maintien autonome, retirer la correction de phase après une période et l’état synchronisé après huit, tout en conservant la fréquence acquise.
  - Continuité de la fréquence au changement d’ère · [`servo::run L857`](../../../rtl/src/servo.rs#L857), [`servo::run L858`](../../../rtl/src/servo.rs#L858), [`servo::run L1093`](../../../rtl/src/servo.rs#L1093), [`servo::run L1097`](../../../rtl/src/servo.rs#L1097)
  - [`rfc5905_s11_3_holdover_boundaries_preserve_learned_frequency_across_an_era`](../../../rtl/tests/support/ntp_rfc_discipline.rs#L512) · [servo ✓](replay.txt#L192)
  - Les sept périodes et les deux signes sont sondés à un tic près autour des deux échéances. Un doublon ne les reporte pas et une mise à jour fraîche permet la reprise.
  - *Limite* · Ces échéances de maintien sont propres au servo.

- **LOCAL** · Passer du gain d’acquisition au gain de suivi après quatre mises à jour propres de l’état FREQ.
  - Acquisition de fréquence du servo · [`servo::FREQ_N L298`](../../../rtl/src/servo.rs#L298), [`servo::run L737`](../../../rtl/src/servo.rs#L737), [`servo::run L744`](../../../rtl/src/servo.rs#L744), [`servo::run L762`](../../../rtl/src/servo.rs#L762), [`servo::run L791`](../../../rtl/src/servo.rs#L791)
  - [`rfc5905_s11_3_frequency_gain_changes_only_after_the_fourth_clean_update`](../../../rtl/tests/support/ntp_rfc_discipline.rs#L183) · [servo ✓](replay.txt#L191)
  - Pour les sept périodes et les deux signes, huit mises à jour contrôlent la fréquence cumulée et le premier changement de gain.
  - *Limite* · Le compteur de quatre mises à jour remplace l’apprentissage temporisé de la discipline de référence.

- **LOCAL** · Redémarrer la surveillance à la dernière correction acceptée après une pointe transitoire.
  - Reprise suivie d’une nouvelle excursion persistante · [`servo::run L686`](../../../rtl/src/servo.rs#L686), [`servo::run L726`](../../../rtl/src/servo.rs#L726), [`servo::run L727`](../../../rtl/src/servo.rs#L727), [`servo::run L1113`](../../../rtl/src/servo.rs#L1113)
  - [`rfc5905_s11_3_watch_restarts_at_an_accepted_correction_after_a_spike`](../../../rtl/tests/support/ntp_rfc_discipline.rs#L455) · [servo ✓](replay.txt#L194)
  - Pour les deux signes avec ou sans changement d’ère, une correction acceptée à 64 s décale la limite de 900 s. La progression saturée ne commence qu’à cette nouvelle limite.
  - *Limite* · La nouvelle excursion sans confirmation de saut D1 ne provoque pas de saut après le démarrage.

- **LOCAL** · Respecter une surveillance de 900 s à travers le changement d’ère avant de corriger progressivement une excursion durable.
  - Compteur de surveillance après démarrage · [`servo::STEPOUT_S L287`](../../../rtl/src/servo.rs#L287), [`servo::run L686`](../../../rtl/src/servo.rs#L686), [`servo::run L726`](../../../rtl/src/servo.rs#L726), [`servo::run L827`](../../../rtl/src/servo.rs#L827)
  - [`rfc5905_s11_3_watch_interval_survives_era_rollover`](../../../rtl/tests/servo.rs#L913) · [servo ✓](replay.txt#L182)
  - Les excursions de ±1 s sont contrôlées à 16 s, à un tic Q16 avant 900 s et à 900 s.
  - *Limite* · Ce scénario sans confirmation de saut D1 exerce la correction progressive plafonnée.

- **LOCAL** · Une fois verrouillé, filtrer les excursions qui dépassent strictement le plus grand de 1 ms et de trois fois la gigue.
  - Filtrage des pointes en dessous du seuil de saut · [`servo::run L666`](../../../rtl/src/servo.rs#L666), [`servo::run L671`](../../../rtl/src/servo.rs#L671), [`servo::run L724`](../../../rtl/src/servo.rs#L724), [`servo::run L761`](../../../rtl/src/servo.rs#L761), [`servo::run L1113`](../../../rtl/src/servo.rs#L1113)
  - [`rfc5905_s11_3_locked_spike_gate_preserves_the_reference_until_a_fresh_update`](../../../rtl/tests/servo.rs#L687) · [servo ✓](replay.txt#L179)
  - Les deux signes, les valeurs voisines du seuil et les fortes gigues contrôlent le rejet, le maintien de la référence et la reprise.
  - *Limite* · Le seuil de saut du FPGA suit les 128 ms de l’exemple A.5.5.6. Le texte de la section 11.3 indique 125 ms.

### [RFC 5905 · 12](https://www.rfc-editor.org/rfc/rfc5905.html#section-12)

- **DESCRIPTION** · La dispersion système augmente chaque seconde au taux de dérive PHI.
  - Vieillissement de la dispersion publiée entre deux corrections · [`sync_state::run L408`](../../../rtl/src/sync_state.rs#L408), [`sync_state::run L444`](../../../rtl/src/sync_state.rs#L444), [`sync_state::run L449`](../../../rtl/src/sync_state.rs#L449), [`sync_state::run L825`](../../../rtl/src/sync_state.rs#L825), [`sync_state::run L826`](../../../rtl/src/sync_state.rs#L826)
  - [`rfc5905_s12_dispersion_ages_once_per_second_across_the_era`](../../../rtl/tests/sync_state.rs#L984) · [sync_state ✓](replay.txt#L204)
  - Les âges entiers de 0 à 1 024 s autour d’une limite d’ère suivent la croissance à 15 ppm en virgule fixe. Le délai et la date de référence restent stables.
  - *Limite* · Le test observe des instantanés à la seconde. Le FPGA calcule à partir de l’âge absolu, sans interruption périodique.

- **LOCAL** · Ajouter la dérive sur la fraction de seconde avant l’arrondi final de la dispersion.
  - Conversion de la dispersion en format court · [`sync_state::run L444`](../../../rtl/src/sync_state.rs#L444), [`sync_state::run L446`](../../../rtl/src/sync_state.rs#L446), [`sync_state::run L449`](../../../rtl/src/sync_state.rs#L449), [`sync_state::run L825`](../../../rtl/src/sync_state.rs#L825)
  - [`rfc5905_s12_dispersion_rounds_up_only_after_adding_fractional_age`](../../../rtl/tests/sync_state.rs#L1008) · [sync_state ✓](replay.txt#L205)
  - Une marge initiale d’un tic Q32 situe la frontière. Les âges voisins distinguent le dernier résultat inchangé du premier incrément.
  - *Limite* · La RFC indique une croissance par seconde. La résolution et l’arrondi vers le haut sont locaux.

- **LOCAL** · Distinguer l’âge de la correction qui détermine la validité de l’horloge de l’âge de la mesure utilisé pour la dispersion.
  - Expiration de l’état publié après 1 024 s · [`sync_state::SYNC_TIMEOUT_S L133`](../../../rtl/src/sync_state.rs#L133), [`sync_state::run L408`](../../../rtl/src/sync_state.rs#L408), [`sync_state::run L410`](../../../rtl/src/sync_state.rs#L410), [`sync_state::run L414`](../../../rtl/src/sync_state.rs#L414)
  - [`rfc5905_s12_reference_age_boundary_is_independent_of_sample_age_and_peer`](../../../rtl/tests/support/ntp_rfc_sync_matrix.rs#L131) · [sync_state ✓](replay.txt#L217)
  - Quatre sources, deux générations, deux dates de correction et cinq âges de mesure vérifient la limite à un tic près des deux côtés.
  - *Limite* · Le délai fixe de 1 024 s est propre au projet et suppose l’indication de verrouillage maintenue par le banc.

- **LOCAL** · Faire vieillir une contribution locale initialement au minimum sans recompter l’âge à chaque lecture.
  - Dispersion en maintien à travers le passage d’ère · [`sync_state::run L408`](../../../rtl/src/sync_state.rs#L408), [`sync_state::run L437`](../../../rtl/src/sync_state.rs#L437), [`sync_state::run L449`](../../../rtl/src/sync_state.rs#L449), [`sync_state::run L825`](../../../rtl/src/sync_state.rs#L825), [`sync_state::run L826`](../../../rtl/src/sync_state.rs#L826)
  - [`rfc5905_s12_minimum_increment_ages_through_wrap_without_compounding`](../../../rtl/tests/sync_state.rs#L818) · [sync_state ✓](replay.txt#L206)
  - Sept âges entre 0 et 1 024 s, relus deux fois, suivent le modèle sans accumulation supplémentaire.
  - *Limite* · L’effet d’un délai initial de correction non nul au §11.2.3 reste hors de cet essai.

- **LOCAL** · Maintenir cohérents délai racine signé, dispersion vieillie et identification de la source au fil des mises à jour.
  - Publication des métriques en virgule fixe · [`ntp_types::elapsed L41`](../../../rtl/src/ntp_types.rs#L41), [`sync_state::run L408`](../../../rtl/src/sync_state.rs#L408), [`sync_state::run L424`](../../../rtl/src/sync_state.rs#L424), [`sync_state::run L429`](../../../rtl/src/sync_state.rs#L429), [`sync_state::run L449`](../../../rtl/src/sync_state.rs#L449), [`sync_state::run L620`](../../../rtl/src/sync_state.rs#L620)
  - [`rfc5905_s12_root_fields_match_wide_arithmetic_through_a_mixed_stream`](../../../rtl/tests/support/ntp_rfc_sync_matrix.rs#L28) · [sync_state ✓](replay.txt#L218)
  - Un flux reproductible de 4 096 événements compare chaque état à un modèle large, avec changements de génération, T4 en avance, saturation et passage d’ère.
  - *Limite* · Le modèle applique les conventions locales, dont un âge nul pour une mesure légèrement future et la troncature de la date à la seconde.

### [RFC 5905 · 13.1](https://www.rfc-editor.org/rfc/rfc5905.html#section-13.1)

- **DESCRIPTION** · Chaque association possède ses propres dates de dernier et de prochain sondage.
  - Deux associations clientes simultanées, IPv4 et IPv6 · [`ntp_client32::run L723`](../../../rtl/src/ntp_client32.rs#L723), [`ntp_client32::run L765`](../../../rtl/src/ntp_client32.rs#L765), [`ntp_client32::run L1431`](../../../rtl/src/ntp_client32.rs#L1431)
  - [`rfc5905_s13_1_reordered_confirmations_keep_independent_poll_times`](../../../rtl/tests/support/ntp_rfc_poll.rs#L126) · [ntp_client ✓](replay.txt#L52)
  - Deux confirmations en ordre inverse produisent deux mesures et des échéances distinctes. IPv6 repart un quart de seconde avant IPv4.
  - *Limite* · Les confirmations physiques sont simulées.

- **DESCRIPTION** · Le client conserve pour chaque association le dernier départ et le prochain sondage.
  - Ordonnanceur client avec confirmation TX, IPv4 · [`ntp_client32::run L765`](../../../rtl/src/ntp_client32.rs#L765), [`ntp_client32::run L813`](../../../rtl/src/ntp_client32.rs#L813), [`ntp_client32::run L1430`](../../../rtl/src/ntp_client32.rs#L1430)
  - [`rfc5905_s13_1_all_sfd_fractions_use_the_correct_scheduler_tick`](../../../rtl/tests/support/ntp_rfc_poll.rs#L327) · [ntp_client ✓](replay.txt#L47)
  - La dernière unité de chacune des 64 subdivisions de seconde place le départ dans la bonne subdivision. Le sondage suivant démarre au seuil attendu.
  - *Limite* · Le pas de 1/64 s est local. Le test ne parcourt pas toutes les fractions de T1.

- **LOCAL** · Après un saut, les échéances de la requête suivante sont recalées dans la nouvelle base de temps.
  - Client IPv4, première réacquisition · [`ntp_client32::run L883`](../../../rtl/src/ntp_client32.rs#L883), [`ntp_client32::run L1373`](../../../rtl/src/ntp_client32.rs#L1373), [`ntp_client32::run L1440`](../../../rtl/src/ntp_client32.rs#L1440)
  - [`rfc5905_s13_1_step_after_a_confirmed_sample_discards_the_old_time_base`](../../../rtl/tests/support/ntp_rfc_poll.rs#L380) · [ntp_client ✓](replay.txt#L54)
  - Après une mesure confirmée et un saut de plus ou moins 100 secondes, aucune relance immédiate ni erreur parasite ne précède la nouvelle échéance à deux secondes.
  - *Limite* · Ce scénario ne valide pas la remise à zéro de toutes les associations.

- **LOCAL** · La réactivation d’un emplacement retire l’ancien départ confirmé et impose une confirmation propre au nouveau sondage.
  - Client avec désactivation puis réactivation, IPv4 et IPv6 · [`ntp_client32::run L730`](../../../rtl/src/ntp_client32.rs#L730), [`ntp_client32::run L1423`](../../../rtl/src/ntp_client32.rs#L1423), [`ntp_client32::run L1656`](../../../rtl/src/ntp_client32.rs#L1656)
  - [`rfc5905_s13_1_reconfigured_slot_requires_a_new_tx_confirmation`](../../../rtl/tests/support/ntp_rfc_poll.rs#L219) · [ntp_client ✓](replay.txt#L51)
  - Les quatre transitions de famille et d’adresse testées rejettent la confirmation périmée puis acceptent la réponse liée à la nouvelle requête.
  - *Limite* · Les identifiants successifs sont distincts.

- **LOCAL** · L’échéance de réception utilise la seconde entière du départ confirmé, distincte du calcul du prochain sondage.
  - Client IPv6, franchissement de l’ère · [`ntp_client32::run L766`](../../../rtl/src/ntp_client32.rs#L766), [`ntp_client32::run L768`](../../../rtl/src/ntp_client32.rs#L768), [`ntp_types::reply_expired L76`](../../../rtl/src/ntp_types.rs#L76)
  - [`rfc5905_s13_1_deadline_uses_confirmed_second_across_wrap`](../../../rtl/tests/support/ntp_rfc_poll.rs#L107) · [ntp_client ✓](replay.txt#L49)
  - Le départ confirmé un quart de seconde après le changement d’ère produit un échec à la seconde 2 puis une nouvelle émission un quart de seconde plus tard.
  - *Limite* · Le délai local de deux secondes entières peut expirer avant deux secondes écoulées.

- **LOCAL** · Un sondage sans confirmation ne doit pas reprendre l’ancrage temporel de la requête précédente.
  - Client avec confirmation TX dans les deux familles · [`ntp_client32::run L730`](../../../rtl/src/ntp_client32.rs#L730), [`ntp_client32::run L1422`](../../../rtl/src/ntp_client32.rs#L1422), [`ntp_client32::run L1656`](../../../rtl/src/ntp_client32.rs#L1656)
  - [`rfc5905_s13_1_missing_confirmation_cannot_reuse_previous_sfd`](../../../rtl/tests/support/ntp_rfc_poll.rs#L188) · [ntp_client ✓](replay.txt#L50)
  - La deuxième requête expire une fois. Sa confirmation tardive ne produit pas de mesure et la troisième requête confirmée réussit.
  - *Limite* · L’association des confirmations à un identifiant est propre au circuit.

- **LOCAL** · Une confirmation reçue durant le contrôle du délai remplace l’échéance provisoire de cette requête.
  - Client IPv4, arbitrage entre confirmation TX et expiration · [`ntp_client32::run L767`](../../../rtl/src/ntp_client32.rs#L767), [`ntp_client32::run L771`](../../../rtl/src/ntp_client32.rs#L771), [`ntp_client32::run L850`](../../../rtl/src/ntp_client32.rs#L850)
  - [`rfc5905_s13_1_confirmation_during_timeout_scan_replaces_provisional_deadline`](../../../rtl/tests/support/ntp_rfc_poll.rs#L278) · [ntp_client ✓](replay.txt#L48)
  - Sur douze phases du balayage, la confirmation tardive prévient un échec indu, autorise la mesure puis fixe le prochain sondage.
  - *Limite* · La RFC décrit les dates de sondage sans définir cet arbitrage matériel.

### [RFC 5905 · 13.2](https://www.rfc-editor.org/rfc/rfc5905.html#section-13.2)

- **DESCRIPTION** · Après une rafale, le délai ordinaire repose sur le dernier départ et un exposant borné.
  - Ordonnanceur IPv4 et IPv6 avec et sans confirmation · [`ntp_client32::run L776`](../../../rtl/src/ntp_client32.rs#L776), [`ntp_client32::run L818`](../../../rtl/src/ntp_client32.rs#L818), [`ntp_client32::run L1383`](../../../rtl/src/ntp_client32.rs#L1383), [`ntp_client32::run L1435`](../../../rtl/src/ntp_client32.rs#L1435)
  - [`rfc5905_s13_2_stalled_fourth_transmission_keeps_full_regular_interval`](../../../rtl/tests/support/ntp_rfc_poll.rs#L73) · [ntp_client ✓](replay.txt#L59)
  - Le quatrième départ retardé d’un quart de seconde reste suivi d’un intervalle complet pour les exposants 4 à 17 et les entrées 0 et 255.
  - *Limite* · Le modèle décrit huit messages par rafale. Le test ne vérifie pas la prise du minimum avec le Poll du pair.

- **DESCRIPTION** · En rafale l’intervalle vaut deux secondes. L’intervalle ordinaire dépend d’un exposant de sondage borné.
  - Client sans confirmation TX, exposant initial 4, deux familles · [`ntp_client32::run L776`](../../../rtl/src/ntp_client32.rs#L776), [`ntp_client32::run L813`](../../../rtl/src/ntp_client32.rs#L813), [`ntp_client32::run L1352`](../../../rtl/src/ntp_client32.rs#L1352), [`ntp_client32::run L1367`](../../../rtl/src/ntp_client32.rs#L1367)
  - [`rfc5905_s13_2_every_four_poll_outcome_sequence_paces_legacy_peers`](../../../rtl/tests/support/ntp_rfc_poll_matrix.rs#L76) · [ntp_client ✓](replay.txt#L55)
  - Les 256 suites par famille combinent succès, silence, INIT et RATE. Le banc vérifie la cadence et l’échec unique à échéance pour INIT comme pour le silence.
  - *Limite* · Quatre requêtes initiales et sortie de rafale sur RATE sont des choix locaux.

- **DESCRIPTION** · Hors rafale, décaler à chaque sondage le registre de joignabilité propre à chaque association.
  - Historique des huit derniers résultats de sondage · [`clock_filter::run L629`](../../../rtl/src/clock_filter.rs#L629), [`clock_filter::run L647`](../../../rtl/src/clock_filter.rs#L647), [`clock_filter::run L648`](../../../rtl/src/clock_filter.rs#L648)
  - [`rfc5905_s13_2_every_reach_history_is_independent_for_four_peers`](../../../rtl/tests/clock_filter.rs#L489) · [clock_filter ✓](replay.txt#L28)
  - Les 256 historiques possibles sont parcourus pour chacun de quatre amonts avec masques décalés et blocages de sortie.
  - *Limite* · Le registre local est actualisé à réception du résultat ou de l’absence. Le test compare les historiques constitués sans vérifier le moment de l’émission du sondage.

- **DESCRIPTION** · La date du sondage suivant est obtenue à partir du dernier sondage et de l’intervalle retenu.
  - Client avec et sans confirmation TX, exposant initial 6, deux familles · [`ntp_client32::run L776`](../../../rtl/src/ntp_client32.rs#L776), [`ntp_client32::run L813`](../../../rtl/src/ntp_client32.rs#L813), [`ntp_client32::run L1352`](../../../rtl/src/ntp_client32.rs#L1352), [`ntp_client32::run L1367`](../../../rtl/src/ntp_client32.rs#L1367)
  - [`rfc5905_s13_2_every_four_poll_outcome_sequence_paces_native_peers`](../../../rtl/tests/support/ntp_rfc_poll_matrix.rs#L83) · [ntp_client ✓](replay.txt#L56)
  - Les 256 suites par famille et par mode de confirmation combinent succès, silence, INIT et RATE. Le banc contrôle les échéances et exclut tout échec immédiat sur INIT.
  - *Limite* · Les deux chemins partent du même exposant pour comparer la cadence.

- **DESCRIPTION** · La rafale initiale utilise un espacement de deux secondes.
  - Client MII après résolution ARP ou NDP, clair et signé · [`ntp_client32::run L765`](../../../rtl/src/ntp_client32.rs#L765), [`ntp_client32::run L776`](../../../rtl/src/ntp_client32.rs#L776), [`ntp_client32::run L1430`](../../../rtl/src/ntp_client32.rs#L1430)
  - [`rfc5905_s13_2_first_two_mii_sfds_stay_spaced_after_neighbor_resolution`](../../../rtl/tests/support/ntp_rfc_wire.rs#L258) · [top_split32 ✓](replay.txt#L274)
  - Après INIT puis une réponse valide à la même requête, l’intervalle entre les deux premiers SFD simulés est compris entre 1,984375 et 2,08 secondes sur les quatre profils testés.
  - *Limite* · Horloge accélérée et tolérance du banc. Le nombre total de requêtes de la rafale n’est pas contrôlé.

- **DESCRIPTION** · Le client entretient la joignabilité du serveur et reprend ses échanges quand des réponses valides reviennent.
  - Client IPv4 et IPv6 avec confirmation TX · [`ntp_client32::run L850`](../../../rtl/src/ntp_client32.rs#L850), [`ntp_client32::run L1052`](../../../rtl/src/ntp_client32.rs#L1052), [`ntp_client32::run L1065`](../../../rtl/src/ntp_client32.rs#L1065), [`ntp_client32::run L1119`](../../../rtl/src/ntp_client32.rs#L1119)
  - [`rfc5905_s13_2_upstream_recovers_after_eight_unanswered_polls`](../../../rtl/tests/support/ntp_rfc_client.rs#L840) · [ntp_client ✓](replay.txt#L60)
  - Après un succès, huit réponses à l’ancienne origine provoquent huit expirations. La dixième requête obtient une mesure de décalage nul.
  - *Limite* · Le test ne contrôle ni le registre de joignabilité complet ni l’allongement du sondage après inaccessibilité prolongée.

- **DESCRIPTION** · Le processus de sondage espace de deux secondes les émissions d’une rafale.
  - Client au démarrage, attente du voisin IPv4 ou IPv6 · [`ntp_client32::run L766`](../../../rtl/src/ntp_client32.rs#L766), [`ntp_client32::run L776`](../../../rtl/src/ntp_client32.rs#L776), [`ntp_client32::run L1435`](../../../rtl/src/ntp_client32.rs#L1435)
  - [`rfc5905_s13_1_resolution_never_shortens_iburst`](../../../rtl/tests/support/ntp_rfc_poll.rs#L38) · [ntp_client ✓](replay.txt#L53)
  - La résolution retardée au changement d’ère laisse deux secondes au pas de l’ordonnanceur entre les deux premiers départs, avec et sans confirmation.
  - *Limite* · Le profil utilise quatre requêtes initiales. Le paramètre BCOUNT de la RFC vaut huit.

- **LOCAL** · Un sondage sans mesure valide produit un seul événement d’échec à expiration, même en cas de doublons et de sortie bloquée.
  - Client IPv4 et IPv6, huit réponses aux dates figées · [`ntp_client32::run L850`](../../../rtl/src/ntp_client32.rs#L850), [`ntp_client32::run L1045`](../../../rtl/src/ntp_client32.rs#L1045), [`ntp_client32::run L1065`](../../../rtl/src/ntp_client32.rs#L1065)
  - [`rfc5905_s13_2_frozen_replies_produce_one_miss_only_at_expiry`](../../../rtl/tests/support/ntp_rfc_client.rs#L802) · [ntp_client ✓](replay.txt#L58)
  - Les répétitions ne produisent aucune nouvelle mesure ni erreur anticipée. Le canal bloqué puis libéré ne livre qu’un échec.
  - *Limite* · Le format interne de l’événement et le délai d’expiration sont locaux.

- **LOCAL** · Un échec de résolution du voisin consomme une seule tentative de sondage, puis la cadence reprend.
  - Client IPv4 et IPv6 après une première réponse · [`ntp_client32::run L824`](../../../rtl/src/ntp_client32.rs#L824), [`ntp_client32::run L1174`](../../../rtl/src/ntp_client32.rs#L1174), [`ntp_client32::run L1377`](../../../rtl/src/ntp_client32.rs#L1377), [`ntp_client32::run L1440`](../../../rtl/src/ntp_client32.rs#L1440), [`ntp_client32::run L1466`](../../../rtl/src/ntp_client32.rs#L1466)
  - [`rfc5905_s13_2_failed_resolution_counts_once_and_paces_next_attempt`](../../../rtl/tests/support/ntp_rfc_poll.rs#L254) · [ntp_client ✓](replay.txt#L57)
  - Après huit consultations, IPv4 constate une perte. IPv6 attend encore le résultat terminal injecté du producteur. Une seule perte puis aucune sonde avant la nouvelle échéance.
  - *Limite* · La RFC ne fixe ni le nombre de recherches ARP ou NDP ni leur temporisation.

## RFC 6056

### [RFC 6056 · 3.3](https://www.rfc-editor.org/rfc/rfc6056.html#section-3.3)

- **DESCRIPTION** · Les méthodes de sélection des ports éphémères cherchent à en réduire la prévisibilité.
  - Client NTP, allocation par association · [`ntp_client32::run L1221`](../../../rtl/src/ntp_client32.rs#L1221)
  - [`rfc6056_s3_3_upstream_udp_ports_depend_on_the_seed_for_each_association`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1581) · [top_split32 ✓](replay.txt#L284)
  - Faire varier trois graines de démarrage et vérifier que chaque allocation peut changer.
  - *Limite* · Ne mesure ni l’entropie ni la résistance à la prédiction.

## RFC 6437

### [RFC 6437 · 2](https://www.rfc-editor.org/rfc/rfc6437.html#section-2)

- **DESCRIPTION** · L’étiquette de flux IPv6 est un champ de vingt bits distinct de la classe de trafic.
  - Réception UDPv6 unicast · [`ip_rx32::run L187`](../../../rtl/src/ip_rx32.rs#L187)
  - [`rfc6437_s2_ipv6_flow_labels_and_traffic_classes_preserve_ntp_udp_delivery`](../../../rtl/tests/support/native_gigabit_cases.rs#L1464) · [top_native32 ✓](replay.txt#L236), [top_split32 ✓](replay.txt#L285)
  - Faire varier chaque bit de l’étiquette, ses bornes et les 256 classes de trafic.
  - *Limite* · Pas de contrôle de distribution ou de conservation par un routeur.

## RFC 6724

### [RFC 6724 · 5](https://www.rfc-editor.org/rfc/rfc6724.html#section-5)

- **DESCRIPTION** · La sélection de source tient compte de la portée de la destination.
  - Client avec une adresse de lien et une globale · [`ntp_client32::run L760`](../../../rtl/src/ntp_client32.rs#L760)
  - [`rfc6724_s5_ipv6_upstream_uses_link_or_global_source_independently_of_next_hop`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1560) · [top_split32 ✓](replay.txt#L286)
  - Vérifier le choix vers une cible locale au lien et deux cibles globales. Seule la passerelle utilisée hors lien annonce R=1.
  - *Limite* · Sous-ensemble des règles, sans classement complet des adresses candidates.

## RFC 6864

### [RFC 6864 · 4.1](https://www.rfc-editor.org/rfc/rfc6864.html#section-4.1)

- **MUST NOT** · Ne pas utiliser l’identifiant IPv4 hors fragmentation et réassemblage.
  - Datagrammes IPv4 atomiques · [`ip_rx32::run L160`](../../../rtl/src/ip_rx32.rs#L160)
  - [`rfc6864_s4_1_atomic_ipv4_identification_does_not_deduplicate_ntp_requests`](../../../rtl/tests/support/native_gigabit_cases.rs#L1264) · [top_native32 ✓](replay.txt#L237), [top_split32 ✓](replay.txt#L287)
  - Des demandes distinctes partageant un identifiant ne sont pas dédupliquées.
  - *Limite* · Ne vérifie pas tous les usages internes de l’identifiant.

## RFC 6946

### [RFC 6946 · 4](https://www.rfc-editor.org/rfc/rfc6946.html#section-4)

- **MUST** · Traiter un fragment IPv6 atomique indépendamment des autres fragments portant le même identifiant.
  - Admission UDPv6 atomique · [`ip_rx32::run L225`](../../../rtl/src/ip_rx32.rs#L225), [`ip_rx32::run L229`](../../../rtl/src/ip_rx32.rs#L229), [`ip_rx32::run L231`](../../../rtl/src/ip_rx32.rs#L231)
  - [`rfc6946_s4_ipv6_atomic_fragment_is_delivered_independently`](../../../rtl/tests/support/native_gigabit_cases.rs#L1545) · [top_native32 ✓](replay.txt#L238), [top_split32 ✓](replay.txt#L288)
  - Obtenir la réponse atomique et la demande ordinaire après un fragment incomplet.
  - *Limite* · Les fragments non atomiques ne sont pas réassemblés.

## RFC 7821

### [RFC 7821 · 3.2.4](https://www.rfc-editor.org/rfc/rfc7821.html#section-3.2.4)

- **SHOULD** · Après validation de la somme par UDP, le récepteur NTP devrait ignorer le champ de compensation.
  - Client amont IPv4 et IPv6 en clair · [`udp_rx32::run L175`](../../../rtl/src/udp_rx32.rs#L175), [`ntp_client32::run L975`](../../../rtl/src/ntp_client32.rs#L975), [`ntp_client32::run L1007`](../../../rtl/src/ntp_client32.rs#L1007)
  - [`rfc7821_s3_2_4_upstream_accepts_a_compensated_timestamp_update`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1785) · [top_split32 ✓](replay.txt#L292)
  - Le T3 corrigé sans compensation laisse le sondage ouvert. Le même paquet compensé fournit ensuite une mesure.
  - *Limite* · Aucune émission de ce champ par le client n’est vérifiée.

### [RFC 7821 · 3.4](https://www.rfc-editor.org/rfc/rfc7821.html#section-3.4)

- **MUST NOT** · Le complément de somme ne doit pas être utilisé avec l’authentification.
  - Client amont AES-CMAC IPv4 et IPv6 · [`ntp_client32::run L989`](../../../rtl/src/ntp_client32.rs#L989), [`ntp_client32::run L1640`](../../../rtl/src/ntp_client32.rs#L1640), [`ntp_client32::run L1001`](../../../rtl/src/ntp_client32.rs#L1001)
  - [`rfc7821_s3_4_checksum_complement_cannot_complete_an_authenticated_poll`](../../../rtl/tests/support/ntp_rfc_auth.rs#L552) · [top_split32 ✓](replay.txt#L293)
  - Une réponse horaire ou DENY avec ce champ avant ou après le MAC laisse le sondage ouvert. Une réponse signée ordinaire le termine.
  - *Limite* · Le rejet systématique en réception est la politique choisie pour la combinaison interdite.

- **MUST NOT** · Le complément de somme ne doit pas être utilisé avec l’authentification.
  - Client amont AES-CMAC IPv4 et IPv6 · [`ntp_client32::run L989`](../../../rtl/src/ntp_client32.rs#L989), [`ntp_client32::run L1640`](../../../rtl/src/ntp_client32.rs#L1640), [`ntp_client32::run L1001`](../../../rtl/src/ntp_client32.rs#L1001)
  - [`rfc7821_s3_4_upstream_checks_each_signed_field_type`](../../../rtl/tests/support/ntp_rfc_auth.rs#L639) · [top_split32 ✓](replay.txt#L295)
  - Le complément en première, deuxième ou troisième position dans une réponse horaire ou DENY signée laisse le sondage ouvert. Le témoin opaque fournit la mesure.
  - *Limite* · La combinaison interdite est rejetée en réception. Trois champs de 28 octets.

- **MUST NOT** · Le complément de somme ne doit pas être utilisé avec l’authentification.
  - Serveur mixte AES-CMAC IPv4 et IPv6 · [`ntp_server32::run L537`](../../../rtl/src/ntp_server32.rs#L537), [`ntp_server32::run L989`](../../../rtl/src/ntp_server32.rs#L989), [`ntp_server32::run L542`](../../../rtl/src/ntp_server32.rs#L542)
  - [`rfc7821_s3_4_mixed_server_checks_each_signed_field_type`](../../../rtl/tests/support/ntp_rfc_auth.rs#L578) · [top_split32 ✓](replay.txt#L294)
  - Aucune des trois positions du type 0x2005 dans la chaîne signée ne produit de réponse. Le témoin qui porte ces octets dans le corps opaque reçoit sa réponse signée.
  - *Limite* · La combinaison interdite est rejetée en réception. Trois champs de 28 octets.

### [RFC 7821 · A](https://www.rfc-editor.org/rfc/rfc7821.html#appendix-A)

- **EXEMPLE** · Après correction d’une date, le complément peut rétablir la validité de la somme UDP existante.
  - Serveur en clair IPv4 et IPv6 · [`udp_rx32::run L175`](../../../rtl/src/udp_rx32.rs#L175), [`ntp_server32::run L518`](../../../rtl/src/ntp_server32.rs#L518), [`ntp_server32::run L686`](../../../rtl/src/ntp_server32.rs#L686)
  - [`rfc7821_a_server_echoes_a_compensated_t1_and_ignores_invalid_checksums`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1841) · [top_split32 ✓](replay.txt#L291)
  - Seules les demandes compensées obtiennent une réponse de 48 octets avec le T1 corrigé comme origine, au bon port et sans épuisement prématuré du quota.
  - *Limite* · Le banc modifie le champ d’émission de la demande et réalise la compensation. Le quota est local.

- **EXEMPLE** · Compenser la modification d’une date dans le champ final permet de conserver la somme UDP initiale.
  - Client amont IPv6 en clair · [`udp_rx32::run L175`](../../../rtl/src/udp_rx32.rs#L175), [`ntp_client32::run L975`](../../../rtl/src/ntp_client32.rs#L975)
  - [`rfc7821_a_ipv6_timestamp_compensation_preserves_encoded_zero_udp_checksum`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1791) · [top_split32 ✓](replay.txt#L290)
  - Accepte la correction de T3 avec somme calculée nulle codée 0xffff. Rejette une correction sans compensation et une somme absente.
  - *Limite* · Le contrôle du zéro encodé relève aussi de la RFC 8200 §8.1. Le banc simule la compensation.

## RFC 7822

### [RFC 7822 · 3](https://www.rfc-editor.org/rfc/rfc7822.html#section-3)

- **DESCRIPTION** · En présence d’un MAC, le minimum général de 16 octets par champ s’applique aussi au dernier champ.
  - Serveur mixte IPv4 et IPv6 · [`ntp_types::unsigned_extension_word L65`](../../../rtl/src/ntp_types.rs#L65), [`ntp_server32::run L542`](../../../rtl/src/ntp_server32.rs#L542), [`ntp_server32::run L989`](../../../rtl/src/ntp_server32.rs#L989), [`ntp_server32::run L1030`](../../../rtl/src/ntp_server32.rs#L1030), [`ntp_server32::run L611`](../../../rtl/src/ntp_server32.rs#L611)
  - [`rfc7822_s3_mixed_server_validates_signed_extensions_before_rate_limiting`](../../../rtl/tests/support/ntp_rfc_auth.rs#L141) · [top_split32 ✓](replay.txt#L298)
  - Admet des champs signés de 16 à 28 octets et des chaînes. Les longueurs fausses ou les signatures invalides ne consomment pas le quota.
  - *Limite* · Ce profil réserve le clair à l’en-tête de 48 octets. Les suffixes non signés, même bien formés, sont refusés.

- **LOCAL** · La validation du suffixe s’ajoute à celle de la somme et de l’origine avant tout effet de RATE.
  - Client amont en clair avec ou sans confirmation TX · [`ntp_client32::run L975`](../../../rtl/src/ntp_client32.rs#L975), [`ntp_client32::run L1007`](../../../rtl/src/ntp_client32.rs#L1007), [`ntp_client32::run L1031`](../../../rtl/src/ntp_client32.rs#L1031)
  - [`rfc7822_s3_opaque_trailers_do_not_bypass_kiss_validation`](../../../rtl/tests/support/ntp_rfc_client.rs#L1355) · [ntp_client ✓](replay.txt#L96)
  - Une erreur finale ou une origine fausse ne change pas le sondage. Seul un RATE valide déclenche un échec et reporte le sondage à 32 s.
  - *Limite* · La RFC 7822 ne fixe pas le délai de reprise du KoD.

- **LOCAL** · Le quota ne comptabilise que les demandes dont les champs et la fin de datagramme sont valides.
  - Serveur natif en clair IPv4 et IPv6 · [`ntp_types::unsigned_extension_word L60`](../../../rtl/src/ntp_types.rs#L60), [`ntp_server32::run L518`](../../../rtl/src/ntp_server32.rs#L518), [`ntp_server32::run L611`](../../../rtl/src/ntp_server32.rs#L611)
  - [`rfc7822_s3_plain_server_charges_only_valid_tails_to_the_normal_quota`](../../../rtl/tests/ntp_server_native32.rs#L27) · [ntp_server_native32 ✓](replay.txt#L123)
  - Compare le nombre de réponses avec RATE actif puis désactivé pour des paires corrompues et intactes et une limite de deux.
  - *Limite* · Le plafond et la réponse RATE sont propres au profil.

- **LOCAL** · Le serveur accepte les extensions inconnues valides sans les recopier dans ses réponses.
  - Serveur natif en clair IPv4 et IPv6 · [`ntp_server32::run L442`](../../../rtl/src/ntp_server32.rs#L442), [`ntp_server32::run L518`](../../../rtl/src/ntp_server32.rs#L518), [`ntp_server32::run L686`](../../../rtl/src/ntp_server32.rs#L686)
  - [`rfc7822_s3_mtu_queries_do_not_expand_time_or_rate_responses`](../../../rtl/tests/support/ntp_rfc_client.rs#L1476) · [ntp_client ✓](replay.txt#L95)
  - Les demandes à la MTU avec un ou plusieurs champs produisent 48 octets, une origine exacte et l’heure ou RATE selon le quota.
  - *Limite* · La taille de réponse fixe et le quota relèvent du profil.

- **MUST** · Chaque champ précédant le dernier sans MAC mesure au moins 16 octets.
  - Client amont en clair à la MTU · [`ntp_types::unsigned_extension_word L65`](../../../rtl/src/ntp_types.rs#L65), [`ntp_client32::run L975`](../../../rtl/src/ntp_client32.rs#L975)
  - [`rfc7822_s3_invalid_inner_length_rejects_an_mtu_sized_reply`](../../../rtl/tests/support/ntp_rfc_client.rs#L1447) · [ntp_client ✓](replay.txt#L93)
  - Des longueurs internes de 0, 12 ou 65 532 octets à trois positions empêchent la mesure. La réponse intacte reste admissible.
  - *Limite* · 65 532 est représentable, mais le champ déborde ici du datagramme.

- **MUST** · Le seuil sans MAC est de 28 octets pour le dernier champ ou le champ unique et de 16 octets pour les précédents.
  - Client natif IPv4 et IPv6 avec ou sans confirmation TX · [`ntp_types::unsigned_extension_word L65`](../../../rtl/src/ntp_types.rs#L65), [`ntp_types::unsigned_extension_word L67`](../../../rtl/src/ntp_types.rs#L67), [`ntp_client32::run L975`](../../../rtl/src/ntp_client32.rs#L975), [`ntp_client32::run L1007`](../../../rtl/src/ntp_client32.rs#L1007)
  - [`rfc7822_s3_unsigned_native_client_validates_each_field_and_can_recover`](../../../rtl/tests/support/ntp_rfc_client.rs#L1312) · [ntp_client ✓](replay.txt#L101)
  - Vérifie pour chaque suffixe l’erreur terminale, le verdict attendu et la reprise avec une réponse de 48 octets si nécessaire.
  - *Limite* · La politique locale rejette la totalité du paquet mal formé.

- **MUST** · Sans MAC, chaque champ interne mesure au moins 16 octets et le dernier au moins 28 octets.
  - Serveur natif en clair à la MTU · [`ntp_types::unsigned_extension_word L65`](../../../rtl/src/ntp_types.rs#L65), [`ntp_types::unsigned_extension_word L67`](../../../rtl/src/ntp_types.rs#L67), [`ntp_server32::run L518`](../../../rtl/src/ntp_server32.rs#L518), [`ntp_server32::run L611`](../../../rtl/src/ntp_server32.rs#L611)
  - [`rfc7822_s3_mtu_requests_with_invalid_inner_fields_do_not_spend_quota`](../../../rtl/tests/ntp_server_native32.rs#L108) · [ntp_server_native32 ✓](replay.txt#L122)
  - Corrompt les longueurs du deuxième ou du dernier champ puis vérifie la disponibilité du quota pour la demande valide.
  - *Limite* · Les longueurs excédant les octets restants et la conservation du quota sont contrôlées localement.

- **MUST** · Sans MAC, le dernier champ mesure au moins 28 octets et les précédents au moins 16 chacun.
  - Serveur Gigabit en clair IPv4 et IPv6 · [`ntp_types::unsigned_extension_word L65`](../../../rtl/src/ntp_types.rs#L65), [`ntp_types::unsigned_extension_word L67`](../../../rtl/src/ntp_types.rs#L67), [`ntp_server32::run L518`](../../../rtl/src/ntp_server32.rs#L518)
  - [`rfc7822_s3_gigabit_server_recovers_after_each_malformed_unsigned_tail`](../../../rtl/tests/support/native_gigabit_cases.rs#L581) · [top_native32 ✓](replay.txt#L239), [top_split32 ✓](replay.txt#L296)
  - Compare les identifiants des réponses aux suffixes attendus et vérifie la demande ordinaire suivant chaque cas.
  - *Limite* · Le rejet de tout datagramme mal formé est la politique du serveur.

- **MUST** · Sans MAC, le dernier champ ou le champ unique mesure au moins 28 octets et les autres au moins 16.
  - Serveur natif en clair IPv4 et IPv6 · [`ntp_types::unsigned_extension_word L65`](../../../rtl/src/ntp_types.rs#L65), [`ntp_types::unsigned_extension_word L67`](../../../rtl/src/ntp_types.rs#L67), [`ntp_server32::run L518`](../../../rtl/src/ntp_server32.rs#L518)
  - [`rfc7822_s3_plain_server_rejects_malformed_and_ambiguous_tails`](../../../rtl/tests/ntp_server_native32.rs#L144) · [ntp_server_native32 ✓](replay.txt#L124)
  - Compare le nombre, le contenu et les métadonnées des réponses sur les suffixes valides, ambigus et mal formés, avec ou sans erreur terminale.
  - *Limite* · Profil sans authentification.

- **MUST** · Sans MAC, les champs intermédiaires mesurent au moins 16 octets et le champ final au moins 28 octets.
  - Client amont en clair IPv4 et IPv6 · [`ntp_types::unsigned_extension_word L65`](../../../rtl/src/ntp_types.rs#L65), [`ntp_types::unsigned_extension_word L67`](../../../rtl/src/ntp_types.rs#L67), [`ntp_client32::run L975`](../../../rtl/src/ntp_client32.rs#L975)
  - [`rfc7822_s3_unsigned_minimum_length_depends_on_field_position`](../../../rtl/tests/support/ntp_rfc_client.rs#L1413) · [ntp_client ✓](replay.txt#L100)
  - Teste des tailles de 12 à 32 octets par pas de quatre aux deux positions et la reprise après rejet.

- **MUST** · Un champ unique ou final sans MAC mesure au moins 28 octets. Les autres mesurent au moins 16 octets.
  - Client amont MII en clair IPv4 et IPv6 · [`ntp_types::unsigned_extension_word L65`](../../../rtl/src/ntp_types.rs#L65), [`ntp_types::unsigned_extension_word L67`](../../../rtl/src/ntp_types.rs#L67), [`ntp_client32::run L975`](../../../rtl/src/ntp_client32.rs#L975)
  - [`rfc7822_s3_mii_upstream_rejects_malformed_tails_without_consuming_the_poll`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1277) · [top_split32 ✓](replay.txt#L297)
  - Les suffixes invalides laissent le sondage actif jusqu’à la réponse valide suivante.
  - *Limite* · Conserver le sondage après rejet est un choix du client.

- **SHOULD** · La valeur d’un champ inconnu devrait être ignorée au cours du traitement de l’en-tête NTP.
  - Client amont en clair IPv4 et IPv6 · [`ntp_client32::run L969`](../../../rtl/src/ntp_client32.rs#L969), [`ntp_client32::run L1043`](../../../rtl/src/ntp_client32.rs#L1043), [`ntp_client32::run L1031`](../../../rtl/src/ntp_client32.rs#L1031)
  - [`rfc7822_s3_second_header_in_unknown_field_cannot_override_a_time_reply`](../../../rtl/tests/support/ntp_rfc_client.rs#L1361) · [ntp_client ✓](replay.txt#L97)
  - Une extension de 52 octets contenant un faux DENY laisse la mesure et le sondage suivant à deux secondes inchangés.
  - *Limite* · Le rythme de sondage est local.

- **SHOULD** · Le contenu d’une extension inconnue devrait rester sans effet sur l’interprétation du paquet.
  - Client amont en clair IPv4 et IPv6 · [`ntp_client32::run L969`](../../../rtl/src/ntp_client32.rs#L969), [`ntp_client32::run L1043`](../../../rtl/src/ntp_client32.rs#L1043), [`ntp_client32::run L1031`](../../../rtl/src/ntp_client32.rs#L1031)
  - [`rfc7822_s3_unknown_field_data_cannot_override_a_kiss_or_its_origin`](../../../rtl/tests/support/ntp_rfc_client.rs#L1500) · [ntp_client ✓](replay.txt#L99)
  - Le faux DENY dans le second champ ne remplace ni RATE ni son origine. Une origine externe incorrecte est rejetée.
  - *Limite* · Le délai de 32 secondes est propre au profil de sondage.

- **SHOULD** · Le destinataire devrait ignorer la valeur des extensions inconnues structurées correctement.
  - Client amont en clair avec ou sans confirmation TX · [`ntp_types::unsigned_extension_word L60`](../../../rtl/src/ntp_types.rs#L60), [`ntp_client32::run L975`](../../../rtl/src/ntp_client32.rs#L975), [`ntp_client32::run L1007`](../../../rtl/src/ntp_client32.rs#L1007)
  - [`rfc7822_s3_mtu_extension_chains_are_drained_before_accepting_a_sample`](../../../rtl/tests/support/ntp_rfc_client.rs#L1407) · [ntp_client ✓](replay.txt#L94)
  - À la MTU IPv4 et IPv6, un champ unique ou une chaîne permet une mesure. Une erreur au dernier mot l’empêche.
  - *Limite* · Une politique locale peut aussi écarter un paquet contenant un champ inconnu.

- **SHOULD** · Les champs inconnus devraient être ignorés lorsqu’ils sont bien délimités.
  - Client amont en clair IPv4 et IPv6 · [`ntp_types::unsigned_extension_word L60`](../../../rtl/src/ntp_types.rs#L60), [`ntp_client32::run L975`](../../../rtl/src/ntp_client32.rs#L975), [`ntp_client32::run L1007`](../../../rtl/src/ntp_client32.rs#L1007)
  - [`rfc7822_s3_unknown_extension_chains_are_skipped_through_the_last_word`](../../../rtl/tests/support/ntp_rfc_client.rs#L1523) · [ntp_client ✓](replay.txt#L98)
  - Quatre configurations d’un à trois champs produisent la mesure attendue uniquement après réception sans erreur du dernier mot.

## RFC 8200

### [RFC 8200 · 3](https://www.rfc-editor.org/rfc/rfc8200.html#section-3)

- **DESCRIPTION** · La longueur de charge IPv6 compte les octets après l’en-tête de base.
  - Datagramme UDPv6 direct · [`ip_rx32::run L145`](../../../rtl/src/ip_rx32.rs#L145), [`udp_rx32::run L119`](../../../rtl/src/udp_rx32.rs#L119)
  - [`rfc8200_s3_ipv6_payload_length_must_cover_the_complete_udp_datagram`](../../../rtl/tests/support/native_gigabit_cases.rs#L1363) · [top_native32 ✓](replay.txt#L242), [top_split32 ✓](replay.txt#L301)
  - Écarter sept longueurs incohérentes en alternance avec des demandes valides.
  - *Limite* · Le profil impose l’égalité avec la longueur UDP et ne traite pas les jumbogrammes.

- **DESCRIPTION** · Le destinataire final devrait traiter normalement un paquet de limite de sauts nulle.
  - Récepteur IPv6 local · [`ip_rx32::run L187`](../../../rtl/src/ip_rx32.rs#L187), [`ip_rx32::run L241`](../../../rtl/src/ip_rx32.rs#L241)
  - [`rfc8200_s3_local_ipv6_destination_processes_zero_hop_limit`](../../../rtl/tests/support/native_gigabit_cases.rs#L1486) · [top_native32 ✓](replay.txt#L243), [top_split32 ✓](replay.txt#L302)
  - Répondre à zéro pour les deux adresses du serveur et ignorer la destination étrangère.
  - *Limite* · Recommandation en minuscules. NDP applique ses propres règles.

### [RFC 8200 · 4.5](https://www.rfc-editor.org/rfc/rfc8200.html#section-4.5)

- **DESCRIPTION** · Un fragment atomique comporte un en-tête complet de huit octets et une charge à interpréter selon le champ suivant.
  - Réception UDP atomique · [`ip_rx32::run L225`](../../../rtl/src/ip_rx32.rs#L225), [`ip_rx32::run L231`](../../../rtl/src/ip_rx32.rs#L231)
  - [`rfc8200_s4_5_atomic_udp_requires_a_complete_fragment_header_and_udp_payload`](../../../rtl/tests/support/native_gigabit_cases.rs#L1550) · [top_native32 ✓](replay.txt#L244), [top_split32 ✓](replay.txt#L303)
  - Les troncatures, la fin déclarée après le fragment et le type 59 ne livrent aucune demande.
  - *Limite* · L’absence de protocole suivant relève aussi du §4.7.

- **DESCRIPTION** · Un fragment incomplet ne livre pas seul un datagramme réassemblé.
  - Réception IPv6 avec fragmentation · [`ip_rx32::run L229`](../../../rtl/src/ip_rx32.rs#L229)
  - [`rfc8200_s4_5_incomplete_ipv6_packet_leaves_next_udp_request_intact`](../../../rtl/tests/support/native_gigabit_cases.rs#L1536) · [top_native32 ✓](replay.txt#L245), [top_split32 ✓](replay.txt#L304)
  - La demande partielle ne répond pas et la suivante reste intacte.
  - *Limite* · R02 à examiner au §5. Aucun réassemblage des fragments non atomiques. Le test tolère la présence ou l’absence de la réponse atomique.

### [RFC 8200 · 4.7](https://www.rfc-editor.org/rfc/rfc8200.html#section-4.7)

- **DESCRIPTION** · La valeur 59 indique la fin de chaîne. Les octets restants doivent être ignorés.
  - Réception IPv6 · [`ip_rx32::run L241`](../../../rtl/src/ip_rx32.rs#L241)
  - [`rfc8200_s4_7_no_next_header_does_not_dispatch_bytes_as_ntp`](../../../rtl/tests/support/native_gigabit_cases.rs#L1378) · [top_native32 ✓](replay.txt#L246), [top_split32 ✓](replay.txt#L305)
  - Aucune remise à NTP même si les octets ressemblent à un datagramme UDP valide.

### [RFC 8200 · 8.1](https://www.rfc-editor.org/rfc/rfc8200.html#section-8.1)

- **DESCRIPTION** · Hors tunnels particuliers, exiger une somme UDPv6 et représenter un calcul nul par 0xFFFF.
  - Serveur IPv6 signé · [`udp_rx32::run L122`](../../../rtl/src/udp_rx32.rs#L122), [`udp_rx32::run L175`](../../../rtl/src/udp_rx32.rs#L175)
  - [`rfc8200_s8_1_signed_server_accepts_encoded_zero_and_drops_absent_checksum`](../../../rtl/tests/support/ntp_rfc_auth.rs#L850) · [top_split32 ✓](replay.txt#L306)
  - Accepter le zéro encodé et rejeter l’absence de somme malgré la signature.
  - *Limite* · Obligation en minuscules. Journalisation non vérifiée.

- **DESCRIPTION** · La dispense de somme IPv4 ne s’étend pas à UDPv6 ordinaire.
  - Client IPv6 avec témoin IPv4 · [`udp_rx32::run L122`](../../../rtl/src/udp_rx32.rs#L122), [`udp_rx32::run L175`](../../../rtl/src/udp_rx32.rs#L175), [`udp_rx32::run L204`](../../../rtl/src/udp_rx32.rs#L204)
  - [`rfc8200_s8_1_upstream_distinguishes_absent_and_encoded_zero_udp_checksum`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1691) · [top_split32 ✓](replay.txt#L307)
  - Distinguer 0 et 0xFFFF sur les deux familles pour les retours des amonts.
  - *Limite* · La règle IPv4 relève de la RFC 768.

- **DESCRIPTION** · Le calcul de la somme UDPv6 inclut le pseudo-en-tête IPv6.
  - Client IPv6 en clair et signé · [`udp_rx32::run L101`](../../../rtl/src/udp_rx32.rs#L101), [`udp_rx32::run L175`](../../../rtl/src/udp_rx32.rs#L175)
  - [`rfc8200_s8_1_upstream_drops_checksum_bit_errors_even_with_valid_cmac`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1735) · [top_split32 ✓](replay.txt#L308)
  - Les altérations de la somme sont rejetées même lorsque le CMAC est valide.
  - *Limite* · Ne couvre pas les règles particulières de routage IPv6.

## RFC 8573

### [RFC 8573 · 2](https://www.rfc-editor.org/rfc/rfc8573.html#section-2)

- **MUST** · L’ancien mécanisme d’authentification NTP fondé sur MD5 doit être déprécié.
  - Serveur mixte IPv4 et IPv6 · [`ntp_server32::run L542`](../../../rtl/src/ntp_server32.rs#L542), [`ntp_server32::run L1030`](../../../rtl/src/ntp_server32.rs#L1030)
  - [`rfc8573_s3_independent_tags_cover_the_header_but_exclude_the_key_id`](../../../rtl/tests/support/ntp_rfc_wire.rs#L34) · [top_split32 ✓](replay.txt#L311)
  - Un témoin MD5 de même longueur que le CMAC n’obtient aucune réponse pour les deux identifiants testés.
  - *Limite* · Cet essai porte sur une valeur témoin et sur la configuration du serveur sélectionnée.

### [RFC 8573 · 3](https://www.rfc-editor.org/rfc/rfc8573.html#section-3)

- **LOCAL** · La validité du MAC ne dispense pas de contrôler les limites des extensions avant de traiter une réponse.
  - Client amont authentifié IPv4 et IPv6 · [`ntp_client32::run L1001`](../../../rtl/src/ntp_client32.rs#L1001), [`ntp_client32::run L1640`](../../../rtl/src/ntp_client32.rs#L1640), [`ntp_client32::run L1349`](../../../rtl/src/ntp_client32.rs#L1349)
  - [`rfc8573_s3_upstream_keeps_poll_open_after_signed_malformed_extensions`](../../../rtl/tests/support/ntp_rfc_auth.rs#L318) · [top_split32 ✓](replay.txt#L318)
  - Un champ qui dépasse la zone couverte, même avec MAC recalculé, empêche une réponse horaire ou DENY de fermer le sondage. Une réponse valide reste utilisable.
  - *Limite* · Le format des champs relève de la RFC 7822 §3.

- **LOCAL** · L’admission exige à la fois un MAC valide et un datagramme accepté par la couche UDP.
  - Serveur signé IPv4 et IPv6 · [`udp_rx32::run L175`](../../../rtl/src/udp_rx32.rs#L175), [`ntp_server32::run L518`](../../../rtl/src/ntp_server32.rs#L518), [`ntp_server32::run L542`](../../../rtl/src/ntp_server32.rs#L542), [`ntp_server32::run L611`](../../../rtl/src/ntp_server32.rs#L611)
  - [`rfc8573_s3_signed_server_requests_also_require_a_valid_udp_checksum`](../../../rtl/tests/support/ntp_rfc_auth.rs#L767) · [top_split32 ✓](replay.txt#L314)
  - Les demandes signées dont la somme UDP est corrompue ne consomment pas le quota. Les réponses et le RATE suivants restent signés.
  - *Limite* · La RFC 8573 décrit l’authentification NTP. Le contrôle UDP relève des RFC 768 et 8200.

- **MUST** · AES-CMAC couvre tous les champs de l’en-tête et les extensions éventuelles. L’identifiant de clé reste hors des octets couverts.
  - Serveur mixte IPv4 et IPv6 · [`ntp_server32::run L527`](../../../rtl/src/ntp_server32.rs#L527), [`ntp_server32::run L1030`](../../../rtl/src/ntp_server32.rs#L1030), [`ntp_server32::run L1035`](../../../rtl/src/ntp_server32.rs#L1035)
  - [`rfc8573_s3_independent_tags_cover_the_header_but_exclude_the_key_id`](../../../rtl/tests/support/ntp_rfc_wire.rs#L34) · [top_split32 ✓](replay.txt#L311)
  - Avec la même clé aux indices 1 et 1 024, admet l’étiquette indépendante sur l’en-tête seul, écarte les calculs incluant l’identifiant et le témoin MD5, puis vérifie la réponse.
  - *Limite* · Le test isole les 48 octets de base. Des essais distincts portent sur les extensions.

- **MUST** · Chaque paire d’hôtes authentifiée utilise le même identifiant, le même algorithme et la même clé secrète AES-128.
  - Client amont à plusieurs associations · [`ntp_client32::run L689`](../../../rtl/src/ntp_client32.rs#L689), [`ntp_client32::run L1001`](../../../rtl/src/ntp_client32.rs#L1001), [`ntp_client32::run L1318`](../../../rtl/src/ntp_client32.rs#L1318), [`ntp_client32::run L1349`](../../../rtl/src/ntp_client32.rs#L1349)
  - [`rfc8573_s3_upstream_keys_and_authentication_are_isolated_by_association`](../../../rtl/tests/support/ntp_rfc_auth.rs#L460) · [top_split32 ✓](replay.txt#L319)
  - Compare les demandes émises par chaque association et refuse les réponses portant les paramètres d’une autre association, y compris en configuration mixte.
  - *Limite* · La séparation des associations et les quatre configurations testées sont propres au projet.

- **MUST** · En mode authentifié, les deux parties utilisent la clé AES-128 partagée correspondant à l’identifiant et à l’algorithme convenus.
  - Serveur à table de clés partiellement renseignée · [`ntp_server32::run L542`](../../../rtl/src/ntp_server32.rs#L542), [`ntp_server32::run L943`](../../../rtl/src/ntp_server32.rs#L943), [`ntp_server32::run L1030`](../../../rtl/src/ntp_server32.rs#L1030), [`ntp_server32::run L1035`](../../../rtl/src/ntp_server32.rs#L1035)
  - [`rfc8573_s3_sparse_key_ids_select_the_correct_key_in_both_directions`](../../../rtl/tests/support/ntp_rfc_auth.rs#L645) · [top_split32 ✓](replay.txt#L315)
  - Contrôle la clé choisie en vérification et en réponse pour des indices espacés et rejette des identifiants différents ayant les mêmes bits faibles.
  - *Limite* · Le codage des emplacements désactivés et les bornes de la table sont locaux.

- **MUST** · Le calcul AES-CMAC couvre aussi le dernier octet de la dernière extension.
  - Serveur mixte MII IPv4 et IPv6 · [`ntp_server32::run L527`](../../../rtl/src/ntp_server32.rs#L527), [`ntp_server32::run L809`](../../../rtl/src/ntp_server32.rs#L809), [`ntp_server32::run L1030`](../../../rtl/src/ntp_server32.rs#L1030)
  - [`rfc8573_s3_mtu_extended_request_and_short_requests_coexist_on_mii`](../../../rtl/tests/support/ntp_rfc_auth.rs#L228) · [top_split32 ✓](replay.txt#L312)
  - Alterne demandes signées à la MTU et demandes courtes en clair ou signées. Une erreur sur le dernier octet d’extension ne produit aucune réponse.
  - *Limite* · Les réponses locales contiennent 48 ou 68 octets.

- **MUST** · L’authentification de l’en-tête complet utilise la clé convenue et une étiquette d’au moins 128 bits.
  - Client amont authentifié IPv4 et IPv6 · [`ntp_client32::run L1001`](../../../rtl/src/ntp_client32.rs#L1001), [`ntp_client32::run L1007`](../../../rtl/src/ntp_client32.rs#L1007), [`ntp_client32::run L1349`](../../../rtl/src/ntp_client32.rs#L1349)
  - [`rfc8573_s3_upstream_checks_every_reply_byte_before_updating_the_filter`](../../../rtl/tests/support/ntp_rfc_wire.rs#L140) · [top_split32 ✓](replay.txt#L317)
  - Altère successivement chacun des 68 octets de la réponse, contrôle que seule la réponse intacte complète le sondage et vérifie que sa répétition ne change pas T4.
  - *Limite* · Sur les 68 octets, les 48 premiers sont couverts. Les quatre suivants sélectionnent la clé et les seize derniers forment l’étiquette.

- **MUST** · L’authentification inclut les indicateurs de saut et la strate de l’en-tête.
  - Serveur signé avec amont IPv4 · [`ntp_server32::run L620`](../../../rtl/src/ntp_server32.rs#L620), [`ntp_server32::run L630`](../../../rtl/src/ntp_server32.rs#L630), [`ntp_server32::run L1032`](../../../rtl/src/ntp_server32.rs#L1032), [`ntp_server32::run L1035`](../../../rtl/src/ntp_server32.rs#L1035)
  - [`rfc8573_s3_signed_replies_cover_the_published_sync_state_during_loss_and_recovery`](../../../rtl/tests/support/ntp_rfc_wire.rs#L724) · [top_split32 ✓](replay.txt#L313)
  - Contrôle sur le fil la signature et les états LI et strate lors du passage de la strate 15 à 16 puis du retour à 15.
  - *Limite* · Le choix des états de synchronisation relève de la politique NTP locale.

- **MUST** · L’étiquette AES-CMAC compte au moins 128 bits et couvre aussi les extensions présentes.
  - Client amont configuré pour AES-CMAC IPv4 et IPv6 · [`ntp_client32::run L979`](../../../rtl/src/ntp_client32.rs#L979), [`ntp_client32::run L1001`](../../../rtl/src/ntp_client32.rs#L1001), [`ntp_client32::run L1349`](../../../rtl/src/ntp_client32.rs#L1349)
  - [`rfc8573_s3_upstream_rejects_truncated_and_extended_tags_without_downgrade`](../../../rtl/tests/support/ntp_rfc_wire.rs#L318) · [top_split32 ✓](replay.txt#L320)
  - Écarte les réponses de 48 à 67 octets, le crypto-NAK, les octets après étiquette et les extensions non couvertes. Une réponse correcte termine ensuite le sondage.
  - *Limite* · Le profil impose exactement 16 octets d’étiquette et 4 octets d’identifiant.

- **MUST** · Si l’authentification est mise en œuvre, les deux parties utilisent AES-CMAC et une clé AES-128 convenue.
  - Serveur IPv4 et IPv6 avec table de clés · [`ntp_server32::run L542`](../../../rtl/src/ntp_server32.rs#L542), [`ntp_server32::run L943`](../../../rtl/src/ntp_server32.rs#L943), [`ntp_server32::run L1030`](../../../rtl/src/ntp_server32.rs#L1030), [`ntp_server32::run L1035`](../../../rtl/src/ntp_server32.rs#L1035)
  - [`rfc8573_s3_every_provisioned_slot_signs_ipv4_and_ipv6_replies`](../../../rtl/tests/support/ntp_rfc_auth.rs#L703) · [top_split32 ✓](replay.txt#L310)
  - Parcourt les 1 024 identifiants dans un ordre permuté et contrôle port, origine, identifiant et signature de chaque réponse.
  - *Limite* · Le nombre d’emplacements est local. Le partage des clés hors bande reste hors essai.

- **MUST** · Tous les champs d’extension présents entrent dans le calcul AES-CMAC avec l’en-tête.
  - Client amont authentifié IPv4 et IPv6 · [`ntp_client32::run L1001`](../../../rtl/src/ntp_client32.rs#L1001), [`ntp_client32::run L1314`](../../../rtl/src/ntp_client32.rs#L1314), [`ntp_client32::run L1349`](../../../rtl/src/ntp_client32.rs#L1349), [`ntp_client32::run L1640`](../../../rtl/src/ntp_client32.rs#L1640)
  - [`rfc8573_s3_upstream_authenticates_the_complete_extension_chain`](../../../rtl/tests/support/ntp_rfc_auth.rs#L366) · [top_split32 ✓](replay.txt#L316)
  - Vérifie des champs de 16, 20, 24 et 28 octets et des chaînes à la MTU. Une modification au début ou à la fin, une couverture partielle, un identifiant erroné ou une troncature laisse le sondage ouvert.

## RFC 8633

### [RFC 8633 · 3.2](https://www.rfc-editor.org/rfc/rfc8633.html#section-3.2)

- **DESCRIPTION** · Deux groupes d’horloges incompatibles peuvent rendre le choix indécidable.
  - Sélection de quatre amonts · [`selection::run L760`](../../../rtl/src/selection.rs#L760), [`sync_state::run L605`](../../../rtl/src/sync_state.rs#L605)
  - [`rfc8633_s3_2_two_time_scales_without_a_majority_raise_the_alarm`](../../../rtl/tests/client_sync.rs#L249) · [client_sync ✓](replay.txt#L19)
  - Vérifier l’alarme sur les trois partitions de deux contre deux.
  - *Limite* · La conduite en absence de majorité est une décision locale.

- **SHOULD** · L’opérateur soucieux de précision devrait utiliser au moins quatre sources indépendantes et diverses.
  - Configuration à quatre amonts · [`selection::run L760`](../../../rtl/src/selection.rs#L760)
  - [`rfc8633_s3_2_one_unavailable_source_still_leaves_three_agreeing_clocks`](../../../rtl/tests/client_sync.rs#L262) · [client_sync ✓](replay.txt#L18)
  - Perdre chaque source à tour de rôle et maintenir la synchronisation sur les trois restantes.
  - *Limite* · La diversité et l’indépendance réelles ne sont pas établies.

### [RFC 8633 · 3.4](https://www.rfc-editor.org/rfc/rfc8633.html#section-3.4)

- **RECOMMENDED** · Bloquer les requêtes de contrôle en provenance de l’extérieur sur un serveur exposé.
  - Service mixte sans protocole de contrôle · [`ntp_server32::run L501`](../../../rtl/src/ntp_server32.rs#L501)
  - [`rfc8633_s3_4_control_messages_do_not_spend_the_time_service_quota`](../../../rtl/tests/support/ntp_rfc_wire.rs#L454) · [top_split32 ✓](replay.txt#L321)
  - Les messages de contrôle ne déclenchent pas de service horaire et ne consomment pas le quota des demandes légitimes.
  - *Limite* · Le serveur les écarte aussi en LAN. La préservation du quota est locale.

### [RFC 8633 · 3.7](https://www.rfc-editor.org/rfc/rfc8633.html#section-3.7)

- **RECOMMENDED** · Attendre le dernier jour du mois UTC pour annoncer une seconde intercalaire.
  - Publication de LI par le serveur · [`sync_state::run L605`](../../../rtl/src/sync_state.rs#L605)
  - [`rfc8633_s3_7_leap_warning_is_advertised_only_during_the_utc_last_day`](../../../rtl/tests/sync_state.rs#L224) · [sync_state ✓](replay.txt#L212)
  - Vérifier la fenêtre sur plusieurs fins de mois, les deux signes et le changement d’ère.
  - *Limite* · La suppression est simulée.

### [RFC 8633 · 3.7.1](https://www.rfc-editor.org/rfc/rfc8633.html#section-3.7.1)

- **MUST NOT** · Ne pas configurer un client avec un mélange d’amonts lissant les secondes et d’amonts ordinaires.
  - Règle d’exploitation, mélange volontaire dans le banc · [`selection::run L760`](../../../rtl/src/selection.rs#L760), [`sync_state::run L605`](../../../rtl/src/sync_state.rs#L605)
  - [`rfc8633_s3_7_1_two_sources_with_gradual_smear_lose_consensus_then_recover`](../../../rtl/tests/client_sync.rs#L279) · [client_sync ✓](replay.txt#L20)
  - Observer la perte puis le retour du consensus lorsque deux des quatre sources divergent progressivement.
  - *Limite* · Ne démontre ni contrôle de configuration ni détection générale du lissage.

### [RFC 8633 · 5.4](https://www.rfc-editor.org/rfc/rfc8633.html#section-5.4)

- **LOCAL** · Décider si RATE est tardif avec l’heure de réception de la réponse.
  - Client IPv4 et IPv6 · [`ntp_client32::run L1051`](../../../rtl/src/ntp_client32.rs#L1051), [`ntp_client32::run L1063`](../../../rtl/src/ntp_client32.rs#L1063)
  - [`rfc8633_s5_4_rate_either_side_of_era_expiry_uses_arrival_time`](../../../rtl/tests/support/ntp_rfc_poll.rs#L350) · [ntp_client ✓](replay.txt#L108)
  - Distinguer les deux côtés de la limite d’expiration au changement d’ère.
  - *Limite* · La règle de fraîcheur précise est locale.

- **LOCAL** · La politique locale exige aussi que la demande soit encore active à la réception de DENY.
  - Client avant et après confirmation TX selon le profil · [`ntp_client32::run L1051`](../../../rtl/src/ntp_client32.rs#L1051), [`ntp_client32::run L1063`](../../../rtl/src/ntp_client32.rs#L1063)
  - [`rfc8633_s5_4_expired_deny_cannot_win_against_timeout_scan`](../../../rtl/tests/support/ntp_rfc_poll.rs#L182) · [ntp_client ✓](replay.txt#L105)
  - Faire précéder le balayage des expirations par un DENY déjà tardif.
  - *Limite* · La durée de validité relève du profil.

- **LOCAL** · Le report après RATE prend comme base l’émission effective confirmée.
  - Client avec confirmation TX · [`ntp_client32::run L766`](../../../rtl/src/ntp_client32.rs#L766), [`ntp_client32::run L813`](../../../rtl/src/ntp_client32.rs#L813), [`ntp_client32::run L818`](../../../rtl/src/ntp_client32.rs#L818), [`ntp_client32::run L1082`](../../../rtl/src/ntp_client32.rs#L1082)
  - [`rfc8633_s5_4_rate_after_delayed_tx_uses_actual_sfd`](../../../rtl/tests/support/ntp_rfc_poll.rs#L84) · [ntp_client ✓](replay.txt#L106)
  - Retarder le SFD de départ et vérifier la prochaine sonde y compris sur un changement d’ère.
  - *Limite* · L’origine du délai est un choix d’implémentation.

- **MUST NOT** · Si le client exploite le champ Poll du RATE, ne pas accepter arbitrairement sa valeur.
  - Client qui ignore cet exposant · [`ntp_client32::run L1082`](../../../rtl/src/ntp_client32.rs#L1082)
  - [`rfc8633_s5_4_rate_never_adopts_an_untrusted_poll_exponent`](../../../rtl/tests/support/ntp_rfc_client.rs#L1015) · [ntp_client ✓](replay.txt#L109)
  - Les 256 encodages distants donnent le même report local de 16 à 32 secondes.
  - *Limite* · Obligation conditionnelle évitée en n’utilisant pas la valeur distante.

- **MUST** · N’accepter un KoD que si l’origine est valide.
  - Client avec confirmation TX · [`ntp_client32::run L1043`](../../../rtl/src/ntp_client32.rs#L1043), [`ntp_client32::run L1056`](../../../rtl/src/ntp_client32.rs#L1056)
  - [`rfc8633_s5_4_empty_origin_cannot_disable_a_peer_at_the_era_boundary`](../../../rtl/tests/support/ntp_rfc_client.rs#L62) · [ntp_client ✓](replay.txt#L102)
  - Ignorer RATE, DENY et RSTR à origine vide près du passage d’ère puis accepter la réponse valide.

- **MUST** · Une origine non valide exclut le traitement du KoD.
  - Client IPv4 et IPv6 · [`ntp_client32::run L1595`](../../../rtl/src/ntp_client32.rs#L1595), [`ntp_client32::run L1599`](../../../rtl/src/ntp_client32.rs#L1599)
  - [`rfc8633_s5_4_every_origin_bit_protects_the_pending_poll_from_kod`](../../../rtl/tests/support/ntp_rfc_client.rs#L984) · [ntp_client ✓](replay.txt#L104)
  - Inverser chaque bit d’origine pour les trois codes et vérifier que la sonde reste exploitable.

- **RECOMMENDED** · Espacer les requêtes après RATE.
  - Client avec confirmation TX · [`ntp_client32::run L1082`](../../../rtl/src/ntp_client32.rs#L1082)
  - [`rfc8633_s5_4_every_four_poll_outcome_sequence_caps_confirmed_rate_backoff`](../../../rtl/tests/support/ntp_rfc_poll_matrix.rs#L91) · [ntp_client ✓](replay.txt#L103)
  - Jouer les 256 suites par famille depuis l’exposant 9. Après INIT ou silence, l’échec ne survient qu’à échéance.
  - *Limite* · Le texte suggère un plafond de 13 en minuscules. L’incrément et le plafond 10 sont locaux.

- **RECOMMENDED** · Réduire le rythme après RATE.
  - Client avec confirmation TX · [`ntp_client32::run L1065`](../../../rtl/src/ntp_client32.rs#L1065), [`ntp_client32::run L1082`](../../../rtl/src/ntp_client32.rs#L1082)
  - [`rfc8633_s5_4_rate_reaches_the_local_cap_once_per_poll_across_era_rollover`](../../../rtl/tests/support/ntp_rfc_client.rs#L1036) · [ntp_client ✓](replay.txt#L110)
  - Atteindre le plafond local à travers le passage d’ère avec un seul incrément par sonde.
  - *Limite* · Le plafond et la conservation du rythme après succès sont locaux.

- **RECOMMENDED** · Réduire le rythme vers le serveur ayant demandé le ralentissement.
  - Quatre sondes simultanées · [`ntp_client32::run L1066`](../../../rtl/src/ntp_client32.rs#L1066), [`ntp_client32::run L1082`](../../../rtl/src/ntp_client32.rs#L1082), [`ntp_client32::run L1750`](../../../rtl/src/ntp_client32.rs#L1750)
  - [`rfc8633_s5_4_rate_backoff_is_local_to_one_of_four_concurrent_polls`](../../../rtl/tests/support/ntp_rfc_client.rs#L453) · [ntp_client ✓](replay.txt#L107)
  - Appliquer RATE à chaque emplacement et vérifier les trois autres sondes.
  - *Limite* · Isolation locale, sans conclusion sur plusieurs associations à une même adresse.

### [RFC 8633 · 5.5](https://www.rfc-editor.org/rfc/rfc8633.html#section-5.5)

- **SHOULD** · Réserver le mode diffusion aux réseaux de confiance.
  - Hors profil, client unicast signé · [`ntp_client32::run L1054`](../../../rtl/src/ntp_client32.rs#L1054)
  - [`rfc8633_s5_5_broadcast_mode_cannot_act_as_a_unicast_reply`](../../../rtl/tests/support/ntp_rfc_ports_and_modes.rs#L112) · [top_split32 ✓](replay.txt#L322)
  - Le mode 5 ne remplace jamais la réponse attendue dans les cas testés.
  - *Limite* · Aucune mise en œuvre du mode diffusion.

### [RFC 8633 · 5.6](https://www.rfc-editor.org/rfc/rfc8633.html#section-5.6)

- **SHOULD** · N’accepter des associations symétriques passives qu’avec des pairs de confiance.
  - Hors profil, client unicast signé · [`ntp_client32::run L1054`](../../../rtl/src/ntp_client32.rs#L1054)
  - [`rfc8633_s5_6_symmetric_modes_cannot_mobilize_an_association`](../../../rtl/tests/support/ntp_rfc_ports_and_modes.rs#L118) · [top_split32 ✓](replay.txt#L323)
  - Les modes 1 et 2 ne déclenchent pas de trafic, laissent le sondage ouvert et préservent T4.
  - *Limite* · Aucune mise en œuvre du mode symétrique.

### [RFC 8633 · A.4](https://www.rfc-editor.org/rfc/rfc8633.html#appendix-A.4)

- **EXEMPLE** · L’annexe décrit le vote de plusieurs sources dans ntpd sans fichier de secondes intercalaires valide.
  - Sélection des annonces LI · [`selection::run L833`](../../../rtl/src/selection.rs#L833)
  - [`rfc8633_a4_leap_vote_requires_a_majority_of_configured_sources`](../../../rtl/tests/selection.rs#L900) · [selection ✓](replay.txt#L163)
  - Comparer les votes pour insertion ou suppression et le nombre d’amonts configurés.
  - *Limite* · Le seuil local est la majorité des emplacements activés avec un minimum de deux.

## RFC 9109

### [RFC 9109 · 4](https://www.rfc-editor.org/rfc/rfc9109.html#section-4)

- **LOCAL** · La réponse du serveur conserve comme destination tout port source de la plage dynamique.
  - Serveur natif IPv4 et IPv6 avec blocages de sortie · [`ntp_server32::run L717`](../../../rtl/src/ntp_server32.rs#L717)
  - [`rfc9109_s4_server_returns_to_every_dynamic_port_under_backpressure`](../../../rtl/tests/ntp_server_native32.rs#L516) · [ntp_server_native32 ✓](replay.txt#L128)
  - Parcourt les 16 384 ports de 49 152 à 65 535 dans un ordre permuté et contrôle les métadonnées et le contenu malgré les blocages.
  - *Limite* · Ce balayage ne vérifie pas le générateur de ports côté client.

- **LOCAL** · Le quota reste associé à la source lorsque le client change de port. Chaque réponse revient au port de la demande.
  - Serveur natif IPv4 et IPv6 · [`ntp_server32::run L476`](../../../rtl/src/ntp_server32.rs#L476), [`ntp_server32::run L611`](../../../rtl/src/ntp_server32.rs#L611), [`ntp_server32::run L717`](../../../rtl/src/ntp_server32.rs#L717)
  - [`rfc9109_s4_changing_ports_preserves_the_per_source_quota_and_rate_destination`](../../../rtl/tests/ntp_server_native32.rs#L534) · [ntp_server_native32 ✓](replay.txt#L125)
  - Cinq demandes sur des ports différents ou répétés produisent cinq réponses avec RATE et deux réponses si RATE est désactivé.
  - *Limite* · Le §4 vise le choix du port par le client et ne fixe pas le quota du serveur.

- **LOCAL** · Le serveur accepte les ports source inférieurs à la plage dynamique sauf les six exclusions configurées dans le code.
  - Serveur natif IPv4 et IPv6 · [`ntp_server32::run L551`](../../../rtl/src/ntp_server32.rs#L551), [`ntp_server32::run L717`](../../../rtl/src/ntp_server32.rs#L717)
  - [`rfc9109_s4_server_handles_all_ports_below_the_dynamic_range`](../../../rtl/tests/ntp_server_native32.rs#L477) · [ntp_server_native32 ✓](replay.txt#L127)
  - Parcourt les ports 0 à 49 151 par groupes de 512, vérifie les exclusions et la destination des réponses.
  - *Limite* · Cette plage et les exclusions sont des choix du serveur.

- **LOCAL** · Les ports source refusés ne consomment pas le quota des autres demandes du même pair.
  - Serveur natif IPv4 et IPv6 · [`ntp_server32::run L551`](../../../rtl/src/ntp_server32.rs#L551), [`ntp_server32::run L557`](../../../rtl/src/ntp_server32.rs#L557), [`ntp_server32::run L611`](../../../rtl/src/ntp_server32.rs#L611)
  - [`rfc9109_s4_denied_ports_preserve_quota_for_allowed_ports_of_the_same_peer`](../../../rtl/tests/ntp_server_native32.rs#L497) · [ntp_server_native32 ✓](replay.txt#L126)
  - Alterne chacun des six ports refusés avec 49 151, 49 152 et 65 535 et contrôle les réponses avec et sans RATE.
  - *Limite* · La liste 0, 7, 13, 17, 19 et 37 est locale.

- **LOCAL** · Les réponses horaires et RATE reviennent au port source exact de chaque demande.
  - Serveur mixte sur le fil IPv4 et IPv6 · [`ntp_server32::run L716`](../../../rtl/src/ntp_server32.rs#L716), [`ntp_server32::run L717`](../../../rtl/src/ntp_server32.rs#L717), [`ntp_server32::run L1031`](../../../rtl/src/ntp_server32.rs#L1031)
  - [`rfc9109_s4_mixed_wire_replies_preserve_entropy_ports_even_when_rate_limited`](../../../rtl/tests/support/ntp_rfc_ports_and_modes.rs#L6) · [top_split32 ✓](replay.txt#L326)
  - Vérifie les ports, les origines, la présence du MAC attendu et la transition vers RATE en mêlant le port 123 et plusieurs ports dynamiques.
  - *Limite* · Le §4 ne définit pas la politique de limitation du serveur.

- **SHOULD NOT** · Le port choisi aléatoirement pour une association ne devrait pas être partagé avec une autre.
  - Client amont IPv4 avec deux associations vers la même adresse · [`ntp_client32::run L936`](../../../rtl/src/ntp_client32.rs#L936), [`ntp_client32::run L939`](../../../rtl/src/ntp_client32.rs#L939), [`ntp_client32::run L1221`](../../../rtl/src/ntp_client32.rs#L1221)
  - [`rfc9109_s4_distinct_ports_demultiplex_two_polls_to_the_same_upstream`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1598) · [top_split32 ✓](replay.txt#L325)
  - Les deux sondages utilisent des ports distincts. Un DENY ou une réponse horaire livré au port de l’autre association laisse les états inchangés.
  - *Limite* · Le projet réserve les deux bits de poids faible à l’indice d’association.

- **SHOULD** · En mode client, le port source devrait être tiré aléatoirement puis utilisé pour les paquets de l’association.
  - Client amont IPv4 et IPv6 en clair ou signé · [`ntp_client32::run L901`](../../../rtl/src/ntp_client32.rs#L901), [`ntp_client32::run L936`](../../../rtl/src/ntp_client32.rs#L936), [`ntp_client32::run L1221`](../../../rtl/src/ntp_client32.rs#L1221), [`ntp_client32::run L1642`](../../../rtl/src/ntp_client32.rs#L1642)
  - [`rfc9109_s4_native_upstream_reuses_only_its_allocated_port`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1409) · [top_split32 ✓](replay.txt#L327)
  - Vérifie la plage dynamique, le rejet des réponses destinées à deux autres ports, l’acceptation au bon port et sa réutilisation au sondage suivant.
  - *Limite* · Tirage par association parmi 4 096 valeurs par emplacement. Cet essai ne mesure pas l’aléa.

- **SHOULD** · Le client devrait sélectionner un port aléatoire pour l’association.
  - Client amont IPv4 et IPv6 après réactivation · [`ntp_client32::run L936`](../../../rtl/src/ntp_client32.rs#L936), [`ntp_client32::run L1221`](../../../rtl/src/ntp_client32.rs#L1221), [`ntp_client32::run L1643`](../../../rtl/src/ntp_client32.rs#L1643)
  - [`rfc9109_s4_reenabled_association_accepts_only_its_new_local_port`](../../../rtl/tests/support/ntp_rfc_client.rs#L920) · [ntp_client ✓](replay.txt#L111)
  - Avec deux tirages imposés, la réactivation remplace le port initial. Les réponses et KoD destinés à l’ancien port ne modifient plus la nouvelle association.
  - *Limite* · Les valeurs sont imposées par le banc. La RFC ne garantit pas deux tirages successifs différents.

## RFC 9748

### [RFC 9748 · 4.1](https://www.rfc-editor.org/rfc/rfc9748.html#section-4.1)

- **DESCRIPTION** · Les identifiants de référence commençant par X sont réservés aux expériences et au développement.
  - Interprétation du RefID primaire · [`clock_filter::run L625`](../../../rtl/src/clock_filter.rs#L625), [`ntp_types::parents L91`](../../../rtl/src/ntp_types.rs#L91)
  - [`rfc9748_s4_1_private_primary_refid_and_secondary_address_can_share_bytes`](../../../rtl/tests/client_sync.rs#L344) · [client_sync ✓](replay.txt#L21)
  - Les octets X1Z9 peuvent identifier une référence primaire puis provoquer un rejet de boucle comme adresse secondaire.
  - *Limite* · Le registre ne spécifie pas l’algorithme de détection de boucles.

### [RFC 9748 · 4.2](https://www.rfc-editor.org/rfc/rfc9748.html#section-4.2)

- **DESCRIPTION** · Les codes KoD commençant par X sont réservés aux expériences et au développement.
  - Client unicast · [`ntp_client32::run L1038`](../../../rtl/src/ntp_client32.rs#L1038), [`ntp_client32::run L1052`](../../../rtl/src/ntp_client32.rs#L1052)
  - [`rfc9748_s4_2_private_kiss_codes_preserve_normal_retry_and_recovery`](../../../rtl/tests/support/ntp_rfc_client.rs#L1140) · [ntp_client ✓](replay.txt#L112)
  - Les codes expérimentaux testés permettent une nouvelle requête au rythme normal et une récupération.
  - *Limite* · Les essais complémentaires de R02 vérifient aussi la réception sur la sonde initiale.

### [RFC 9748 · 4.3](https://www.rfc-editor.org/rfc/rfc9748.html#section-4.3)

- **DESCRIPTION** · Les types d’extension de 0xF000 à 0xFFFF sont réservés aux expériences et au développement.
  - Serveur en clair seul · [`ntp_server32::run L511`](../../../rtl/src/ntp_server32.rs#L511)
  - [`rfc9748_s4_3_private_extension_types_are_opaque_to_plain_time_service`](../../../rtl/tests/ntp_server_native32.rs#L89) · [ntp_server_native32 ✓](replay.txt#L129)
  - Traiter les 4 096 types sur les deux familles avec un champ final de 28 octets.
  - *Limite* · Le registre ne prescrit pas la politique de refus du profil mixte.

## RFC 9769

### [RFC 9769 · 2](https://www.rfc-editor.org/rfc/rfc9769.html#section-2)

- **DESCRIPTION** · Après une perte, le serveur utilise la paire encore valable ou répond en mode de base pour préparer un nouvel échange.
  - Serveur avec client simulé · [`ntp_server32::run L663`](../../../rtl/src/ntp_server32.rs#L663), [`ntp_server32::run L683`](../../../rtl/src/ntp_server32.rs#L683), [`ntp_server32::run L755`](../../../rtl/src/ntp_server32.rs#L755), [`ntp_server32::run L876`](../../../rtl/src/ntp_server32.rs#L876)
  - [`rfc9769_s2_all_five_poll_loss_sequences_recover_after_two_deliveries`](../../../rtl/tests/support/ntp_rfc_xleave.rs#L7) · [ntp_server_native32 ✓](replay.txt#L130)
  - Vérifie 1 024 combinaisons de cinq sondages avec pertes ou confirmation absente, puis un retour au mode entrelacé après deux livraisons.
  - *Limite* · La borne de deux livraisons est observée dans ce scénario, sans garantie générale de disponibilité.

- **LOCAL** · Un RATE ne doit ni consommer ni remplacer la dernière paire horaire confirmée du client.
  - Serveur mixte limité IPv4 et IPv6 · [`ntp_server32::run L683`](../../../rtl/src/ntp_server32.rs#L683), [`ntp_server32::run L693`](../../../rtl/src/ntp_server32.rs#L693), [`ntp_server32::run L735`](../../../rtl/src/ntp_server32.rs#L735), [`ntp_server32::run L755`](../../../rtl/src/ntp_server32.rs#L755)
  - [`rfc9769_s2_rate_reply_leaves_the_confirmed_cookie_available`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1182) · [top_split32 ✓](replay.txt#L332)
  - Vérifie l’origine et le port de RATE puis, après retour du quota, le T3 entrelacé de la dernière réponse horaire à 45 ns près.
  - *Limite* · La conservation de l’historique est locale. La contrainte sur les dates du KoD est vérifiée séparément.

- **LOCAL** · Une confirmation après décision ne modifie pas une réponse déjà choisie. Elle peut encore alimenter la demande suivante.
  - Serveur IPv4 et IPv6 bloqué sur les métadonnées · [`ntp_server32::run L921`](../../../rtl/src/ntp_server32.rs#L921), [`ntp_server32::run L888`](../../../rtl/src/ntp_server32.rs#L888), [`ntp_server32::run L929`](../../../rtl/src/ntp_server32.rs#L929)
  - [`rfc9769_s2_tx_during_metadata_stall_is_usable_only_on_a_later_poll`](../../../rtl/tests/support/ntp_rfc_xleave.rs#L326) · [ntp_server_native32 ✓](replay.txt#L142)
  - La première réponse reste en mode de base. Après le blocage, la date confirmée tardivement est disponible pour une seule réponse entrelacée.
  - *Limite* · La RFC impose la correspondance des dates sans fixer la frontière temporelle interne.

- **LOCAL** · Une confirmation dont le SFD vaut zéro ne peut pas évincer une paire historique exploitable.
  - Serveur avec deux positions de cache au changement d’ère · [`ntp_server32::run L658`](../../../rtl/src/ntp_server32.rs#L658), [`ntp_server32::run L888`](../../../rtl/src/ntp_server32.rs#L888), [`ntp_server32::run L929`](../../../rtl/src/ntp_server32.rs#L929)
  - [`rfc9769_s2_zero_sfd_cannot_displace_valid_history_in_the_second_way`](../../../rtl/tests/ntp_server_native32.rs#L1454) · [ntp_server_native32 ✓](replay.txt#L144)
  - Insère une date nulle entre deux confirmations valides puis récupère le premier SFD historique.
  - *Limite* · La RFC 5905 §6 réserve zéro à une date inconnue. La règle de remplacement est locale.

- **LOCAL** · Une demande signée invalide doit laisser intacte la paire confirmée.
  - Serveur mixte avec historique signé IPv4 et IPv6 · [`ntp_server32::run L542`](../../../rtl/src/ntp_server32.rs#L542), [`ntp_server32::run L1030`](../../../rtl/src/ntp_server32.rs#L1030), [`ntp_server32::run L918`](../../../rtl/src/ntp_server32.rs#L918), [`ntp_server32::run L876`](../../../rtl/src/ntp_server32.rs#L876)
  - [`rfc9769_s2_bad_mac_cannot_consume_or_replace_a_confirmed_timestamp`](../../../rtl/tests/support/ntp_rfc_wire.rs#L378) · [top_split32 ✓](replay.txt#L328)
  - Une étiquette altérée ou un identifiant incorrect ne remplace ni ne consomme la paire confirmée. La demande valide récupère le SFD précédent à 45 ns près.
  - *Limite* · La faculté de réserver ce mode aux clients authentifiés n’est pas exercée ici.

- **MAY** · Le serveur peut séparer les paires par adresse IP.
  - Serveur signé avec deux clients utilisant la même clé · [`ntp_server32::run L650`](../../../rtl/src/ntp_server32.rs#L650), [`ntp_server32::run L652`](../../../rtl/src/ntp_server32.rs#L652), [`ntp_server32::run L918`](../../../rtl/src/ntp_server32.rs#L918)
  - [`rfc9769_s2_clients_sharing_a_cmac_key_keep_distinct_timestamp_pairs`](../../../rtl/tests/support/ntp_rfc_wire.rs#L983) · [top_split32 ✓](replay.txt#L329)
  - Les deux sources récupèrent chacune leur SFD à 45 ns près, qu’elles utilisent la même famille IP ou des familles différentes.
  - *Limite* · La taille de deux entrées par indice limite le nombre de paires conservées.

- **MUST NOT** · Chaque date de réception utilisée pour reconnaître une demande entrelacée ne doit servir qu’une fois.
  - Serveur avec deux paires pour la même source · [`ntp_server32::run L876`](../../../rtl/src/ntp_server32.rs#L876), [`ntp_server32::run L888`](../../../rtl/src/ntp_server32.rs#L888), [`ntp_server32::run L889`](../../../rtl/src/ntp_server32.rs#L889)
  - [`rfc9769_s2_two_saved_pairs_can_each_be_used_once_in_either_order`](../../../rtl/tests/support/ntp_rfc_xleave.rs#L174) · [ntp_server_native32 ✓](replay.txt#L141)
  - Consomme les deux paires dans les deux ordres, vérifie les SFD respectifs puis deux réponses de base lors des répétitions.
  - *Limite* · La RFC ne garantit pas la conservation de deux paires.

- **MUST NOT** · La date d’émission d’une réponse ne doit pas être identique à sa date de réception.
  - Serveur avec une paire confirmée · [`ntp_server32::run L665`](../../../rtl/src/ntp_server32.rs#L665), [`ntp_server32::run L683`](../../../rtl/src/ntp_server32.rs#L683), [`ntp_server32::run L733`](../../../rtl/src/ntp_server32.rs#L733)
  - [`rfc9769_s2_collision_with_previous_tx_is_rejected_only_at_equality`](../../../rtl/tests/support/ntp_rfc_xleave.rs#L87) · [ntp_server_native32 ✓](replay.txt#L132)
  - Le T3 précédent reste utilisable à une unité de part et d’autre du nouveau T2. Seule l’égalité provoque le repli dans ce triplet.

- **MUST NOT** · Le serveur ne doit pas entrelacer une réponse si l’origine reçue ne correspond pas à une date de réception conservée.
  - Serveur au passage d’ère · [`ntp_server32::run L649`](../../../rtl/src/ntp_server32.rs#L649), [`ntp_server32::run L663`](../../../rtl/src/ntp_server32.rs#L663), [`ntp_server32::run L683`](../../../rtl/src/ntp_server32.rs#L683)
  - [`rfc9769_s2_every_origin_bit_selects_the_exact_saved_pair`](../../../rtl/tests/support/ntp_rfc_xleave.rs#L156) · [ntp_server_native32 ✓](replay.txt#L135)
  - Inverse successivement chacun des 64 bits de l’origine. Chaque variation provoque une réponse de base puis l’origine exacte retrouve la paire.

- **MUST NOT** · Le serveur ne doit pas émettre les mêmes dates de réception et d’émission dans un paquet lorsqu’il prend en charge l’entrelacement.
  - Serveur en mode de base avec entrelacement disponible · [`ntp_types::wire_timestamp L34`](../../../rtl/src/ntp_types.rs#L34), [`ntp_server32::run L732`](../../../rtl/src/ntp_server32.rs#L732), [`ntp_server32::run L733`](../../../rtl/src/ntp_server32.rs#L733)
  - [`rfc9769_s2_equal_local_times_skip_the_unknown_timestamp_at_wrap`](../../../rtl/tests/ntp_server_native32.rs#L1422) · [ntp_server_native32 ✓](replay.txt#L134)
  - Avec une latence nulle, vérifie les valeurs maximale, nulle et ordinaire, puis retrouve le SFD de la réponse ainsi corrigée.
  - *Limite* · Le choix de passer de la dernière unité d’ère à 1 évite la date inconnue dans ce profil.

- **MUST NOT** · Le serveur prenant en charge le mode entrelacé ne doit pas transmettre deux dates de réception et d’émission identiques.
  - Serveur au changement d’ère · [`ntp_server32::run L665`](../../../rtl/src/ntp_server32.rs#L665), [`ntp_server32::run L683`](../../../rtl/src/ntp_server32.rs#L683), [`ntp_server32::run L876`](../../../rtl/src/ntp_server32.rs#L876)
  - [`rfc9769_s2_ambiguous_t3_fallback_does_not_consume_the_pair`](../../../rtl/tests/support/ntp_rfc_xleave.rs#L106) · [ntp_server_native32 ✓](replay.txt#L131)
  - Si le T3 historique égale le nouveau T2, une réponse de base conserve la paire. La date suivante permet une seule utilisation dans chacune des deux positions testées.
  - *Limite* · La conservation après repli relève du choix de cache.

- **MUST NOT** · Les dates de réception et d’émission d’un paquet envoyé par un hôte prenant en charge le mode entrelacé ne doivent pas être égales.
  - Serveur avec entrelacement, réponses RATE en clair et avec CMAC · [`ntp_server32::run L691`](../../../rtl/src/ntp_server32.rs#L691), [`ntp_server32::run L734`](../../../rtl/src/ntp_server32.rs#L734), [`ntp_server32::run L868`](../../../rtl/src/ntp_server32.rs#L868)
  - [`rfc9769_s2_rate_reply_leaves_the_confirmed_cookie_available`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1182) · [top_split32 ✓](replay.txt#L332)
  - Vérifier sur les deux familles les triplets Origine, T2 et T3 pour zéro, la dernière date représentable et un nonce ordinaire.
  - *Limite* · Les deux dates du KoD restent sans valeur horaire pour le destinataire selon la RFC 5905 §7.4.

- **MUST NOT** · Même si l’origine correspond, une demande dont les dates de réception et d’émission sont égales ne doit pas recevoir de réponse entrelacée.
  - Serveur IPv4 et IPv6 en clair et signé · [`ntp_server32::run L683`](../../../rtl/src/ntp_server32.rs#L683), [`ntp_server32::run L684`](../../../rtl/src/ntp_server32.rs#L684), [`ntp_server32::run L686`](../../../rtl/src/ntp_server32.rs#L686)
  - [`rfc9769_s2_matching_origin_requires_distinct_client_receive_and_transmit_times`](../../../rtl/tests/support/ntp_rfc_wire.rs#L922) · [top_split32 ✓](replay.txt#L331)
  - À origine constante, l’égalité impose une réponse de base. Un seul bit de différence permet ensuite de retrouver le premier SFD à 45 ns près.
  - *Limite* · Le projet exige aussi une date de réception client non nulle.

- **MUST NOT** · Sans date de réception mémorisée correspondant à l’origine, le serveur ne doit pas répondre en mode entrelacé.
  - Serveur IPv4 et IPv6 après réinitialisation · [`ntp_server32::run L658`](../../../rtl/src/ntp_server32.rs#L658), [`ntp_server32::run L682`](../../../rtl/src/ntp_server32.rs#L682), [`ntp_server32::run L923`](../../../rtl/src/ntp_server32.rs#L923), [`ntp_server32::run L933`](../../../rtl/src/ntp_server32.rs#L933)
  - [`rfc9769_s2_reset_requires_a_fresh_classic_exchange_with_or_without_late_tx`](../../../rtl/tests/support/ntp_rfc_xleave.rs#L269) · [ntp_server_native32 ✓](replay.txt#L138)
  - Avec ou sans confirmation tardive et attente de réinitialisation du cache, l’ancienne paire reste inutilisable. Une nouvelle réponse de base permet la reprise.
  - *Limite* · La séquence de réinitialisation relève du matériel.

- **MUST NOT** · Une date de réception déjà utilisée pour reconnaître une demande entrelacée ne doit plus servir à cette détection.
  - Serveur avec deux sources et sortie bloquée · [`ntp_server32::run L876`](../../../rtl/src/ntp_server32.rs#L876), [`ntp_server32::run L888`](../../../rtl/src/ntp_server32.rs#L888), [`ntp_server32::run L926`](../../../rtl/src/ntp_server32.rs#L926)
  - [`rfc9769_s2_stalled_hit_preserves_the_other_way_and_cannot_replay`](../../../rtl/tests/support/ntp_rfc_xleave.rs#L350) · [ntp_server_native32 ✓](replay.txt#L140)
  - Bloque la sortie après sélection de chaque paire, vérifie l’usage unique puis la disponibilité de la paire de l’autre source.
  - *Limite* · Le nombre de positions conservées et le cycle de consommation sont locaux.

- **MUST** · La date d’émission historique doit provenir de la réponse précisément désignée par l’origine.
  - Serveur avec réponse récente non confirmée · [`ntp_server32::run L658`](../../../rtl/src/ntp_server32.rs#L658), [`ntp_server32::run L664`](../../../rtl/src/ntp_server32.rs#L664), [`ntp_server32::run L888`](../../../rtl/src/ntp_server32.rs#L888)
  - [`rfc9769_s2_unconfirmed_response_cannot_borrow_the_previous_sfd`](../../../rtl/tests/support/ntp_rfc_xleave.rs#L47) · [ntp_server_native32 ✓](replay.txt#L143)
  - La demande correspondant à une émission non confirmée reçoit une réponse de base. L’ancienne paire confirmée fournit encore son propre SFD.

- **MUST** · La réponse entrelacée doit renvoyer la date d’émission de la réponse associée à la date de réception demandée.
  - Serveur signé IPv4 et IPv6 au changement d’ère · [`ntp_server32::run L664`](../../../rtl/src/ntp_server32.rs#L664), [`ntp_server32::run L672`](../../../rtl/src/ntp_server32.rs#L672), [`ntp_server32::run L735`](../../../rtl/src/ntp_server32.rs#L735), [`ntp_server32::run L1034`](../../../rtl/src/ntp_server32.rs#L1034)
  - [`rfc9769_s2_signed_interleaving_reuses_the_previous_sfd_across_an_era`](../../../rtl/tests/support/ntp_rfc_wire.rs#L861) · [top_split32 ✓](replay.txt#L333)
  - Vérifie sur les trames signées que le T3 historique correspond au SFD précédent à 45 ns près malgré le retour à zéro des secondes NTP.

- **MUST** · Le T3 entrelacé doit correspondre à la réponse désignée par l’origine.
  - Serveur IPv4 et IPv6 avec confirmation retardée · [`ntp_server32::run L658`](../../../rtl/src/ntp_server32.rs#L658), [`ntp_server32::run L908`](../../../rtl/src/ntp_server32.rs#L908), [`ntp_server32::run L921`](../../../rtl/src/ntp_server32.rs#L921)
  - [`rfc9769_s2_last_read_sees_tx_confirmation_after_the_cookie_comparison`](../../../rtl/tests/support/ntp_rfc_xleave.rs#L312) · [ntp_server_native32 ✓](replay.txt#L136)
  - Une confirmation arrivée après comparaison de l’origine mais avant décision fournit le SFD exact. La demande répétée revient en mode de base.
  - *Limite* · Le cycle de prise de décision est propre au matériel.

- **MUST** · Une réponse entrelacée doit donner la date effective d’émission de la réponse demandée.
  - Serveur avec confirmation nulle au changement d’ère · [`ntp_server32::run L658`](../../../rtl/src/ntp_server32.rs#L658), [`ntp_server32::run L683`](../../../rtl/src/ntp_server32.rs#L683), [`ntp_server32::run L735`](../../../rtl/src/ntp_server32.rs#L735)
  - [`rfc9769_s2_zero_sfd_falls_back_to_basic_then_recovers`](../../../rtl/tests/ntp_server_native32.rs#L1438) · [ntp_server_native32 ✓](replay.txt#L145)
  - Le SFD nul entraîne une réponse de base. La confirmation valide suivante permet de retrouver son propre T3.
  - *Limite* · Le projet traite le SFD nul comme indisponible et choisit le repli.

- **MUST** · Une réponse entrelacée utilise la date de départ de la réponse correspondant à la réception sauvegardée.
  - Serveur IPv4 et IPv6 avec répétition après alarme · [`ntp_server32::run L750`](../../../rtl/src/ntp_server32.rs#L750), [`ntp_server32::run L752`](../../../rtl/src/ntp_server32.rs#L752), [`ntp_server32::run L755`](../../../rtl/src/ntp_server32.rs#L755)
  - [`rfc9769_s2_repeated_alarm_time_cannot_confirm_a_later_unconfirmed_reply`](../../../rtl/tests/support/ntp_rfc_xleave.rs#L369) · [ntp_server_native32 ✓](replay.txt#L137)
  - Écarter la confirmation antérieure, répondre en classique puis rétablir l’entrelacement sur une paire confirmée.
  - *Limite* · Le banc présente directement les dates à la frontière du serveur.

- **MUST** · Une réponse entrelacée utilise la date d’émission correspondant exactement à la réception désignée par l’origine.
  - Serveur avec confirmations TX · [`ntp_server32::run L658`](../../../rtl/src/ntp_server32.rs#L658), [`ntp_server32::run L664`](../../../rtl/src/ntp_server32.rs#L664), [`ntp_server32::run L933`](../../../rtl/src/ntp_server32.rs#L933)
  - [`rfc9769_s2_completion_cookie_must_match_every_saved_receive_bit`](../../../rtl/tests/support/ntp_rfc_xleave.rs#L60) · [ntp_server_native32 ✓](replay.txt#L133)
  - Inverse chacun des 64 bits du T2 de confirmation. Le serveur se replie puis réutilise la date de la prochaine confirmation exacte.
  - *Limite* · Le rapprochement de la confirmation matérielle et de T2 est une technique locale.

- **RECOMMENDED** · Pour un client filtrant les délais, la mesure entrelacée devrait associer les T1, T2 et T4 précédents au T3 reçu dans la nouvelle réponse.
  - Client amont IPv4 et IPv6 avec confirmation TX · [`ntp_client32::run L1042`](../../../rtl/src/ntp_client32.rs#L1042), [`ntp_client32::run L1045`](../../../rtl/src/ntp_client32.rs#L1045), [`ntp_client32::run L1085`](../../../rtl/src/ntp_client32.rs#L1085), [`ntp_client32::run L1696`](../../../rtl/src/ntp_client32.rs#L1696)
  - [`rfc9769_s2_upstream_second_request_uses_previous_exchange_timestamps`](../../../rtl/tests/support/ntp_rfc_client.rs#L613) · [ntp_client ✓](replay.txt#L113)
  - Vérifie l’origine de la seconde demande, le jeton distinct de T4, le rejet d’une origine erronée et la mesure avec T3 répété et T2 renouvelé.
  - *Limite* · T3 est répété et T1 et T2 progressent ensemble. Le contrôle ne distingue pas chaque opérande historique.

- **SHOULD NOT** · Le serveur devrait éviter de séparer les dates conservées d’après le port du client.
  - Serveur IPv4 et IPv6 en clair et signé · [`ntp_server32::run L650`](../../../rtl/src/ntp_server32.rs#L650), [`ntp_server32::run L917`](../../../rtl/src/ntp_server32.rs#L917), [`ntp_server32::run L918`](../../../rtl/src/ntp_server32.rs#L918), [`ntp_server32::run L717`](../../../rtl/src/ntp_server32.rs#L717)
  - [`rfc9769_s2_lost_interleaved_reply_recovers_across_port_changes`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1050) · [top_split32 ✓](replay.txt#L330)
  - Sur six échanges avec changements de port et perte simulée d’une réponse entrelacée, vérifie la destination, le repli puis la reprise avec la paire correcte à 45 ns près.

- **SHOULD NOT** · Une réponse invalide ne devrait pas entraîner la mise à jour de l’état NTP nécessaire à l’échange suivant.
  - Client amont entrelacé signé IPv4 et IPv6 · [`ntp_client32::run L1349`](../../../rtl/src/ntp_client32.rs#L1349), [`ntp_client32::run L1696`](../../../rtl/src/ntp_client32.rs#L1696), [`ntp_client32::run L1729`](../../../rtl/src/ntp_client32.rs#L1729)
  - [`rfc9769_s2_upstream_interleaved_cmac_covers_the_timestamps_and_extensions`](../../../rtl/tests/support/ntp_rfc_auth.rs#L509) · [top_split32 ✓](replay.txt#L334)
  - Vérifie les champs et le MAC de trois demandes. Une extension altérée laisse le sondage ouvert. Seule la réponse valide fournit le prochain T2.
  - *Limite* · La couverture cryptographique est prescrite par la RFC 8573 §3. Le banc observe le sondage et les dates transmises.

- **SHOULD** · Le client devrait borner le nombre de demandes entrelacées envoyées sans nouvelle réponse.
  - Client amont après perte de réponses · [`ntp_client32::run L1258`](../../../rtl/src/ntp_client32.rs#L1258), [`ntp_client32::run L1726`](../../../rtl/src/ntp_client32.rs#L1726), [`ntp_client32::run L1728`](../../../rtl/src/ntp_client32.rs#L1728)
  - [`rfc9769_s2_upstream_second_request_uses_previous_exchange_timestamps`](../../../rtl/tests/support/ntp_rfc_client.rs#L613) · [ntp_client ✓](replay.txt#L113)
  - Après perte, le client reprend l’origine, renouvelle son jeton puis revient à une demande de base après deux échecs.
  - *Limite* · Le plafond de deux tentatives relève du projet.

- **SHOULD** · Le serveur devrait écarter les anciennes dates pour borner la mémoire consacrée à l’entrelacement.
  - Serveur avec deux paires au changement d’ère · [`ntp_server32::run L671`](../../../rtl/src/ntp_server32.rs#L671), [`ntp_server32::run L672`](../../../rtl/src/ntp_server32.rs#L672), [`ntp_server32::run L683`](../../../rtl/src/ntp_server32.rs#L683)
  - [`rfc9769_s2_second_way_expires_at_the_same_tick_as_the_first`](../../../rtl/tests/support/ntp_rfc_xleave.rs#L196) · [ntp_server_native32 ✓](replay.txt#L139)
  - La paire la plus ancienne reste utilisable une unité avant 2 048 secondes et expire à la borne. La plus récente reste accessible.
  - *Limite* · La RFC ne fixe ni ce délai ni le nombre de paires.

- **SHOULD** · Sans garantie de monotonie, le serveur devrait rechercher les conflits avec les dates de réception déjà mémorisées et renouveler les dates en conflit.
  - Serveur en présence de deux réceptions identiques · [`ntp_server32::run L668`](../../../rtl/src/ntp_server32.rs#L668), [`ntp_server32::run L693`](../../../rtl/src/ntp_server32.rs#L693), [`ntp_server32::run L755`](../../../rtl/src/ntp_server32.rs#L755), [`ntp_server32::run L931`](../../../rtl/src/ntp_server32.rs#L931)
  - [`rfc9769_s5_repeated_receive_time_cannot_rebind_the_original_sfd`](../../../rtl/tests/support/ntp_rfc_xleave.rs#L256) · [ntp_server_native32 ✓](replay.txt#L147)
  - Le banc vérifie que la paire ambiguë ne peut pas servir et que la prochaine réception distincte réamorce l’historique.
  - *Limite* · La logique bloque la réutilisation mais conserve la valeur répétée de T2 dans la réponse de base. Le test ne vérifie pas la régénération conseillée.

### [RFC 9769 · 5](https://www.rfc-editor.org/rfc/rfc9769.html#section-5)

- **DESCRIPTION** · Copier le T3 de la dernière réponse valide comme origine d’une demande de base évite une sélection accidentelle si les dates restent distinctes.
  - Serveur en clair et signé IPv4 et IPv6 · [`ntp_server32::run L663`](../../../rtl/src/ntp_server32.rs#L663), [`ntp_server32::run L683`](../../../rtl/src/ntp_server32.rs#L683), [`ntp_server32::run L686`](../../../rtl/src/ntp_server32.rs#L686)
  - [`rfc9769_s5_basic_client_copying_server_transmit_time_stays_in_basic_mode`](../../../rtl/tests/support/ntp_rfc_wire.rs#L500) · [top_split32 ✓](replay.txt#L335)
  - Enchaîne des demandes reprenant le T3 du serveur et contrôle que les réponses gardent l’origine du mode de base. Le sixième échange témoin utilise T2 et retrouve le SFD à 45 ns près.
  - *Limite* · Ne démontre pas l’unicité des dates pour toutes les évolutions d’horloge.

- **DESCRIPTION** · Un client de base devrait écarter une réponse entrelacée inattendue dont l’origine ne correspond pas à sa demande de base.
  - Client amont de base en clair et signé IPv4 et IPv6 · [`ntp_client32::run L1043`](../../../rtl/src/ntp_client32.rs#L1043), [`ntp_client32::run L1052`](../../../rtl/src/ntp_client32.rs#L1052), [`ntp_client32::run L1599`](../../../rtl/src/ntp_client32.rs#L1599)
  - [`rfc9769_s5_basic_upstream_client_ignores_interleaved_responses`](../../../rtl/tests/support/ntp_rfc_wire.rs#L1174) · [top_split32 ✓](replay.txt#L336)
  - Les réponses à origine inattendue laissent le sondage actif et préservent T4. La réponse de base correcte termine l’échange.
  - *Limite* · Le §5 analyse les erreurs de mise en œuvre.

- **DESCRIPTION** · Un client de base qui copie la date de réception du serveur peut déclencher une réponse entrelacée accidentelle. L’usage unique permet de reprendre en mode de base.
  - Serveur avec client de base simulé · [`ntp_server32::run L683`](../../../rtl/src/ntp_server32.rs#L683), [`ntp_server32::run L876`](../../../rtl/src/ntp_server32.rs#L876), [`ntp_server32::run L889`](../../../rtl/src/ntp_server32.rs#L889)
  - [`rfc9769_s5_accidental_interleaving_cannot_starve_a_basic_client`](../../../rtl/tests/support/ntp_rfc_xleave.rs#L130) · [ntp_server_native32 ✓](replay.txt#L146)
  - Sur 33 sondages autour du changement d’ère, le client simulé accepte 17 réponses de base et ne perd jamais deux réponses consécutives.
  - *Limite* · La disponibilité mesurée concerne cette séquence. La règle d’usage unique figure au §2.

- **DESCRIPTION** · Une réception serveur répétée peut associer à tort l’origine à la mauvaise émission historique.
  - Serveur avec deux réceptions à la même date · [`ntp_server32::run L668`](../../../rtl/src/ntp_server32.rs#L668), [`ntp_server32::run L673`](../../../rtl/src/ntp_server32.rs#L673), [`ntp_server32::run L755`](../../../rtl/src/ntp_server32.rs#L755), [`ntp_server32::run L931`](../../../rtl/src/ntp_server32.rs#L931)
  - [`rfc9769_s5_repeated_receive_time_cannot_rebind_the_original_sfd`](../../../rtl/tests/support/ntp_rfc_xleave.rs#L256) · [ntp_server_native32 ✓](replay.txt#L147)
  - Le doublon puis la réutilisation de cette date entraînent deux replis. Une réception plus récente permet de retrouver son SFD.
  - *Limite* · Le traitement se replie sur le mode de base.

### [RFC 9769 · 6](https://www.rfc-editor.org/rfc/rfc9769.html#section-6)

- **DESCRIPTION** · La perte d’un historique côté serveur peut perturber l’entrelacement d’un autre client.
  - Serveur en clair avec adresses IPv4 partageant un indice · [`tx_words32::peer_slot L36`](../../../rtl/src/tx_words32.rs#L36), [`ntp_server32::run L650`](../../../rtl/src/ntp_server32.rs#L650), [`ntp_server32::run L652`](../../../rtl/src/ntp_server32.rs#L652)
  - [`rfc9769_s6_colliding_addresses_cannot_exchange_saved_pairs`](../../../rtl/tests/support/ntp_rfc_xleave.rs#L217) · [ntp_server_native32 ✓](replay.txt#L148)
  - Exerce 16 couples d’adresses de même indice. Une source ne récupère pas le SFD de l’autre et chacune retrouve sa propre paire.
  - *Limite* · La séparation par IP est permise au §2. Cet essai ne mesure pas la disponibilité en surcharge.

- **DESCRIPTION** · Les historiques du serveur sont une ressource partagée dont la perte peut empêcher un échange entrelacé.
  - Serveur en clair avec adresses IPv6 partageant un indice · [`tx_words32::peer_slot L36`](../../../rtl/src/tx_words32.rs#L36), [`ntp_server32::run L650`](../../../rtl/src/ntp_server32.rs#L650), [`ntp_server32::run L652`](../../../rtl/src/ntp_server32.rs#L652)
  - [`rfc9769_s6_ipv6_collisions_keep_each_confirmed_pair_with_its_source`](../../../rtl/tests/support/ntp_rfc_xleave.rs#L236) · [ntp_server_native32 ✓](replay.txt#L150)
  - Sur 16 couples IPv6 partageant un indice, vérifie le repli pour une origine étrangère puis l’association de chaque SFD à sa source.
  - *Limite* · Le §2 autorise la séparation par IP. Ces cas ciblent les collisions de l’index du cache.

- **DESCRIPTION** · Une demande authentifiée répétée peut encore affecter l’historique du serveur.
  - Serveur signé IPv4 et IPv6 · [`ntp_server32::run L1030`](../../../rtl/src/ntp_server32.rs#L1030), [`ntp_server32::run L876`](../../../rtl/src/ntp_server32.rs#L876), [`ntp_server32::run L888`](../../../rtl/src/ntp_server32.rs#L888)
  - [`rfc9769_s6_identical_authenticated_replay_gets_basic_then_xleave_resumes`](../../../rtl/tests/support/ntp_rfc_wire.rs#L807) · [top_split32 ✓](replay.txt#L337)
  - La répétition identique d’une demande signée avec deux extensions reçoit une réponse de base puis un nouvel échange entrelacé retrouve le SFD à 45 ns près.
  - *Limite* · L’usage unique du T2 est prescrit au §2. Le MAC seul ne garantit pas la fraîcheur.

- **DESCRIPTION** · Une pression sur l’historique peut provoquer l’éviction des dates mémorisées et imposer un retour au mode de base.
  - Serveur IPv4 et IPv6 avec trois sources pour deux positions · [`tx_words32::peer_slot L36`](../../../rtl/src/tx_words32.rs#L36), [`ntp_server32::run L650`](../../../rtl/src/ntp_server32.rs#L650), [`ntp_server32::run L888`](../../../rtl/src/ntp_server32.rs#L888), [`ntp_server32::run L895`](../../../rtl/src/ntp_server32.rs#L895)
  - [`rfc9769_s6_evicted_client_recovers_without_using_another_peers_sfd`](../../../rtl/tests/ntp_server_native32.rs#L1471) · [ntp_server_native32 ✓](replay.txt#L149)
  - Parcourt les six ordres de trois sources de même indice, contrôle le repli du client évincé puis la récupération de son propre SFD.
  - *Limite* · Le test porte sur le serveur. L’obligation de tolérer le repli concerne le client.

- **MUST NOT** · Un client ne doit pas dépendre de la disponibilité du mode entrelacé chez le serveur.
  - Client amont IPv4 et IPv6 · [`ntp_client32::run L1043`](../../../rtl/src/ntp_client32.rs#L1043), [`ntp_client32::run L1085`](../../../rtl/src/ntp_client32.rs#L1085), [`ntp_client32::run L1087`](../../../rtl/src/ntp_client32.rs#L1087)
  - [`rfc9769_s2_upstream_second_request_uses_previous_exchange_timestamps`](../../../rtl/tests/support/ntp_rfc_client.rs#L613) · [ntp_client ✓](replay.txt#L113)
  - Accepte une réponse de base après une demande entrelacée et vérifie que la mesure reprend le T4 courant.
