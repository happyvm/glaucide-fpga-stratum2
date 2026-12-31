# Contexte de l’audit du chemin TX scindé

Révision `73712ac`, lecture statique de huit fonctions Rust. Le périmètre commence à la sortie du serveur NTP puis suit la réponse jusqu’au SFD TX et à sa confirmation. Les [mesures de couverture](../coverage.md) et la [chronologie des transactions](../../tx-wait-20261222/README.md#chronologie-des-transactions) donnent deux lectures complémentaires. Les horodatages du moniteur indiquent des transferts observés. Les fiches décrivent les conditions qui permettent ces transferts.

La carte de référence utilise trois domaines internes et des horloges MII distinctes [décrites dans l’architecture](../../../architecture.md#horloges-et-contrats). Le [profil France](../../../../rtl/src/config.rs#L239), le [banc multihorloge](../../../../rtl/tests/top_split32.rs#L6) et le [générateur du rejeu TX](../../tx-wait-20261222/measure.py#L143) ont des configurations distinctes. Les conclusions d’intégration portent sur leur câblage commun lorsqu’il est identifié. Le rejeu TX utilise les adresses de test et n’active pas `--fr-upstream`.

## Entrées et dépendances

| Origine | Chemin jusqu’aux ressources communes | Portée de la demande |
|---|---|---|
| Réponse NTP du serveur | [Routeur](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L543) puis [arbitres UDP](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L613) | La famille choisie reste associée à la réponse pendant son transfert. |
| Sondage du client embarqué | [Sorties du client](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L604) et seconde entrée de chaque arbitre UDP | Même construction UDP que pour la famille correspondante du serveur. |
| ICMPv4 ou ICMPv6 | [Entrée 0 de chaque arbitre IP](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L629) | Concurrence avec UDP de la même famille. Les deux familles se rencontrent ensuite à Ethernet. |
| ARP et sorties IP | [Entrées de TxArb32](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L644) | Voie 0 pour ARP, 1 pour IPv4, 2 pour IPv6. [La voie 3 est inactive](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L656). |
| PHY et confirmation | [MII et retour du SFD](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top.rs#L838), [magasin et retour de confirmation](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L650) | Le SFD observé est distinct du dépôt en mémoire et du transfert de la confirmation vers le réseau. |

## Registre des huit fonctions

| Contrat local et fiche | Ce qui est acquis à ce point | Ce qui dépend encore de l’aval |
|---|---|---|
| [NtpReplyRoute32](functions/ntp-reply-route.md) | La prise de métadonnées fixe IPv4 ou IPv6 et la branche de prédiction de latence. | La voie IP et la sortie Ethernet restent à attribuer. |
| [Udp4Tx32](functions/udp4-tx.md) | Le dernier mot complète la collecte UDPv4. Les états de calcul précèdent l’offre du descripteur IP. | La file du descripteur puis l’arbitre doivent être disponibles. |
| [Udp6Tx32](functions/udp6-tx.md) | Le checksum UDPv6 est calculé avec le pseudo-en-tête de cette famille. | Les files IP et Ethernet peuvent bloquer indépendamment. |
| [IpArb432](functions/ip4-arb.md) | En attente simultanée, le dernier servi cède la prochaine attribution. | Une attribution précédente subsiste jusqu’au transfert du dernier mot. |
| [IpArb632](functions/ip6-arb.md) | Même alternance locale entre contrôle IPv6 et UDPv6. | L’en-tête IPv6 peut ensuite attendre derrière une autre famille à Ethernet. |
| [TxArb32](functions/tx-arb.md) | Une seule source gagne. L’arbitre conserve la trame jusqu’au dernier transfert. | Une limite en nombre de tours ne détermine pas leur durée. |
| [TxWords32G](functions/tx-words.md) | Le dernier mot valide engage la trame en mémoire. La publication du pointeur peut regrouper plusieurs engagements. | Sortie des mots, SFD, éventuel underrun, résolution et acceptation de la confirmation. |
| [MiiTxG](functions/mii-tx.md) | Une impulsion marque le SFD côté PHY. | La fin de trame et le retour de la confirmation restent distincts de cette impulsion. |

## Invariants entre fonctions

1. **Identité de trame.** Après attribution, le producteur présente les mots de la même trame jusqu’à `last` accepté. Les [arbitres IP](functions/ip4-arb.md) et [Ethernet](functions/tx-arb.md) utilisent ce contrat. Les [contrôles de décodage](../../tx-wait-20261222/measure.py#L78) vérifient l’ordre, l’origine NTP, la famille, le tag éventuel et l’association de la confirmation pour les scénarios mesurés.
2. **Visibilité de la demande.** Le [moniteur](../../tx-wait-20261222/watch.sv#L12) distingue métadonnées NTP, dernier mot serveur, dépôt UDP, prise IP, offre d’en-tête et prise Ethernet. Les quatre cycles minimaux des [émetteurs UDP](functions/udp4-tx.md) partent du dernier mot accepté **localement**. Les 140 ns de [la trace](../../tx-wait-20261222/README.md#chronologie-des-transactions) partent en amont et comprennent d’autres transferts.
3. **Ordre et progression.** L’alternance ne porte que sur les demandes déjà présentes au même arbitre. Le [cas IPv4 long](functions/ip4-arb.md) et le [cas IPv6 long](functions/ip6-arb.md) présentent des attentes à deux étages différents. La durée d’une attribution dépend de la fourniture des mots et de l’acceptation aval.
4. **Engagement et émission.** Le [magasin](functions/tx-words.md) et [MII](functions/mii-tx.md) distinguent commit, publication, libération, préambule, SFD et résolution. La [sonde](../../tx-wait-20261222/watch.sv#L24) observe le transfert de la confirmation vers le canal. La traversée de retour vers le consommateur réseau est [une étape supplémentaire](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L659).
5. **Périmètre des témoins.** L’[arbitre générique](../../../../rtl/src/tx_arb32.rs#L314) prévoit une voie 3. Dans l’assemblage scindé, celle-ci est reliée à une source inactive. De même, le [témoin MII de fin en erreur](../../../../rtl/src/mii_tx.rs#L342) a un sens en unité isolée, tandis que le [magasin](../../../../rtl/src/tx_words32.rs#L289) annule les trames finissant en erreur avant publication. Le nom de fichier seul ne distingue pas ces instances.

## Observations sur le profil de simulation

Les [62 rejeux avec observation des attributions](../coverage.md#couverture-fonctionnelle-des-attributions-tx) donnent un témoin du choix simultané à l’arbitre IPv4 et aucun à l’arbitre IPv6 ou Ethernet. Les [compteurs](../tx-grants.csv) relèvent 62 attributions ARP, 81 IPv4, 81 IPv6 et zéro pour la voie 3. Ces observations complètent les fiches statiques. Elles ne s’appliquent qu’à la configuration du rejeu.

## Hypothèses et questions ouvertes

| Condition attendue | Justification trouvée ou question restante |
|---|---|
| Disponibilité bornée de l’aval et arrivée du dernier mot | `nothing found` pour une borne générale en cycles dans les [arbitres](functions/tx-arb.md). Les captures terminées établissent les délais de leurs seuls scénarios. |
| Alternance des familles avec blocages successifs de métadonnées et de dernier mot | `nothing found` pour un témoin unique vérifiant aussi le choix de la prédiction de T3 dans [le routeur](functions/ntp-reply-route.md). |
| Attribution des témoins `cover!` à une instance et une horloge | Les [comptages LLVM](../coverage.md) portent sur le code Rust. Quels témoins ont un résultat propre à l’instance 50 MHz du profil France ? |
| Résolution de la confirmation pour toutes les phases du PHY | `nothing found` pour une démonstration exhaustive de la fenêtre dans [le magasin](functions/tx-words.md). Les essais de troncature hors contrat restent distincts des trames admises par la pile. |

Les arbitres UDP, la formation des en-têtes IP, la génération du FCS, les macros TxHDL et le chemin RX apparaissent comme dépendances. Ils ne font pas chacun l’objet d’une fiche autonome dans ce dossier.
