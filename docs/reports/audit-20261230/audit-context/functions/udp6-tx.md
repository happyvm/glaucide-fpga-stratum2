## `Udp6Tx32::run` dans [rtl/src/udp6_tx32.rs, L64–189](../../../../../rtl/src/udp6_tx32.rs#L64)

**Rôle.** Former un datagramme UDPv6 complet avant de le présenter à l’arbitre IP. Le calcul final du checksum dépend du dernier mot collecté, puis occupe trois états enregistrés [L101–119](../../../../../rtl/src/udp6_tx32.rs#L101), [L167–181](../../../../../rtl/src/udp6_tx32.rs#L167).

---

### Entrées et hypothèses

- Les [files internes `uq6/uy6`](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L617) transmettent un `Udp6TxReq` suivi de mots `FrameWord32`. Les adresses et ports peuvent provenir d’un échange réseau. Le [routeur de réponses](../../../../../rtl/src/ntp_reply_route32.rs#L90) fournit aussi l’adresse IPv6 source, nécessaire au pseudo-en-tête. Le [profil France](../../../../../rtl/src/config.rs#L248) utilise quatre amonts IPv4. Les [sondages UDPv6](../../../../../rtl/src/ntp_client32.rs#L969) concernent les configurations avec amont IPv6.
- L’[arbitre UDPv6](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/udp_arb32.rs#L165) sélectionne les métadonnées puis [garde le même producteur](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/udp_arb32.rs#L240) jusqu’au dernier mot accepté. Les [hypothèses locales, L136–138](../../../../../rtl/src/udp6_tx32.rs#L136), imposent un masque contigu non vide, des mots complets sauf éventuellement le dernier et une erreur seulement sur le dernier. Le [serveur](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L706) et le [client](../../../../../rtl/src/ntp_client32.rs#L1039) émettent des mots complets avec `err = 0`.
- Les [registres et 32 mots de mémoire](../../../../../rtl/src/udp6_tx32.rs#L31) appartiennent à cette instance sur [ClkNet50, période de 20 ns](../../../../../rtl/src/net50.rs#L2). Le [même fichier source](../../../../../rtl/src/net50.rs#L91) peut donc contribuer à plusieurs profils de couverture.

---

### Sorties et effets

Le [descripteur `Ip6TxReq`](../../../../../rtl/src/udp6_tx32.rs#L109) reprend les adresses et indique le protocole 17, une limite de sauts de 64 et la longueur stockée augmentée de huit octets [L13–17](../../../../../rtl/src/udp6_tx32.rs#L13). La charge commence par deux mots d’en-tête UDP. [`ut6r/ut6p`](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L628) alimentent l’entrée 1 de [l’arbitre IPv6](ip6-arb.md). La disponibilité de la file de descripteurs et l’attribution de la voie IP sont deux événements distincts [moniteur, L14–15](../../../tx-wait-20261222/watch.sv#L14).

---

### Déroulement par bloc

| Bloc | Décision et état établi |
|---|---|
| [L70–86](../../../../../rtl/src/udp6_tx32.rs#L70), [L147–159](../../../../../rtl/src/udp6_tx32.rs#L147) | En `IDLE`, seule une requête présente est retirée. Le moteur mémorise adresses, ports et longueur, initialise les deux sommes, efface le compteur et l’abandon, puis passe en `COLLECT`. |
| [L88–99](../../../../../rtl/src/udp6_tx32.rs#L88), [L160–170](../../../../../rtl/src/udp6_tx32.rs#L160) | Sans mot, la collecte attend. Jusqu’à 128 octets, elle mémorise les données masquées et cumule leurs deux demi-mots. Atteindre exactement 128 octets au dernier mot est permis. Un mot supplémentaire est consommé sans écriture et marque l’abandon. Au dernier mot, une erreur ou une longueur discordante marque aussi l’abandon. |
| [L101–108](../../../../../rtl/src/udp6_tx32.rs#L101), [L171–173](../../../../../rtl/src/udp6_tx32.rs#L171) | `SUM` utilise le compteur actualisé. Le terme initial 16 et le terme `2 × n` comptent deux fois la longueur UDP `8 + n`. `FOLD` replie les deux moitiés, puis `FIX` ajoute la retenue, complémente et normalise le zéro. |
| [L109–119](../../../../../rtl/src/udp6_tx32.rs#L109), [L174–181](../../../../../rtl/src/udp6_tx32.rs#L174) | `REQ` attend `ip_req.ready()`. Le premier dépôt possible tombe quatre fronts après la prise locale du dernier mot, soit 80 ns à 50 MHz. Le dépôt prépare l’en-tête et initialise le décalage de sortie. |
| [L121–145](../../../../../rtl/src/udp6_tx32.rs#L121), [L182–186](../../../../../rtl/src/udp6_tx32.rs#L182) | En `OUT`, le compteur avance de quatre octets par envoi accepté. Le dernier mot de charge porte le masque final et l’éventuel `err`. Son transfert libère le moteur, même en cas d’abandon. Les deux témoins distinguent fin normale et fin en erreur. |

---

### Dépendances entre fonctions

- [`words8_into`](../../../../../rtl/src/udp6_rx.rs#L15) ajoute les huit demi-mots de chaque adresse via [`sum8`](../../../../../rtl/src/csum.rs#L52) et [`csum_add`](../../../../../rtl/src/csum.rs#L10). [`udp_csum_final`](../../../../../rtl/src/csum.rs#L90) remplace zéro par `0xffff` et conserve les autres valeurs.
- [`word_bytes`, `word_keep`, `word_keep_valid`](../../../../../rtl/src/stream32.rs#L21) relient la longueur aux masques 8, 12, 14 et 15. [`mask_word`](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/fcs32.rs#L24) conserve toujours le premier octet et met à zéro les octets absents selon les trois bits bas. Cette opération dépend du contrat de masque.
- Dans la [version épinglée de TxHDL](../../../../../tools/setup.sh#L5), `third_party/hdl-txhdl/lib/src/comp.rs`, L614–650 et L709–764, le retrait conditionnel et la disponibilité des sorties régissent les transferts. La lecture de mémoire contrôle l’indice (L1518–1526). [L’indice tient sur cinq bits](../../../../../rtl/src/udp6_tx32.rs#L124) et la sélection de l’en-tête écarte la donnée mémoire pendant les deux premiers envois.
- Les [25 cas IPv6, L27–51](../../../tx-wait-20261222/results.csv#L27), donnent `udp − ready = 140 ns` et `ip − udp = 20 ns`. Le [point `ready`](../../../tx-wait-20261222/watch.sv#L13) observe la sortie du serveur en amont du routeur et de l’arbitre UDP. Les 140 ns incluent ces transferts. Le cas long [L37](../../../tx-wait-20261222/results.csv#L37) comporte ensuite 115 980 ns entre offre et prise de l’en-tête Ethernet.

---

### Questions ouvertes

- Une borne générale sur l’arrivée du dernier mot, le retour de `ip_req.ready()` ou celui de `ip_payload.ready()` est-elle établie ? **`nothing found`** dans les [conditions locales de progression](../../../../../rtl/src/udp6_tx32.rs#L89).
- Les témoins de fin avec et sans abandon sont-ils distingués entre le banc UDP générique et l’instance à 50 MHz du profil France [L144–145](../../../../../rtl/src/udp6_tx32.rs#L144) ?
