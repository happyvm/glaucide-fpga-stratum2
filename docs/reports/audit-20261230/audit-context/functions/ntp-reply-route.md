## `NtpReplyRoute32::run` dans [rtl/src/ntp_reply_route32.rs, L56–L149](../../../../../rtl/src/ntp_reply_route32.rs#L56)

**Rôle**

Pour chaque réponse du serveur, envoyer un descripteur UDP puis tous les mots de charge utile vers une seule famille IP. Fournir au serveur la composante fixe de sa prédiction de T3. Le [câblage du profil scindé](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L533) sépare les canaux de réponse du signal de prédiction.

---

**Entrées et hypothèses**

- `meta: Rx<NtpReplyMeta>` et `reply: Rx<FrameWord32>` sont deux files internes distinctes [L300–L305](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L300). Les adresses distantes et le port de destination viennent de la requête. Le [serveur](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L676) forme les métadonnées et choisit le port source 123. Le routeur suppose la réponse admise par le serveur [L811–L816](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L811).
- L’ordre repose sur le producteur unique. Après `send_m`, le serveur commence à l’octet 0 et avance de 4 par mot accepté [L994–L1004](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L994). Il positionne `last` à `length - 4`, avec `keep = 15` et `err = 0` [L706–L718](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L706). La voie signée peut suspendre les mots après l’octet 44 pendant la signature, puis reprendre en `OUT` [L725](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L725), [L959–L975](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L959).
- Les registres internes [`st` et `fam`](../../../../../rtl/src/ntp_reply_route32.rs#L32) évoluent sur [ClkNet50, période de 20 ns](../../../../../rtl/src/net50.rs#L2). La disponibilité des sorties dépend des files vers les [arbitres UDP](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L614).

---

**Sorties et effets**

Les [ports L59–L65](../../../../../rtl/src/ntp_reply_route32.rs#L59) regroupent `req4/pay4`, `req6/pay6` et `tx_latency` sur 64 bits. Une transaction de métadonnées réserve la famille jusqu’au transfert du dernier mot. Le registre `fam` conserve ensuite sa valeur jusqu’à la prochaine prise [L144–L147](../../../../../rtl/src/ntp_reply_route32.rs#L144).

---

**Déroulement par bloc**

| Bloc | Condition et effet | Invariant et dépendance |
|---|---|---|
| [L67–L76](../../../../../rtl/src/ntp_reply_route32.rs#L67) | À chaque front, la sortie de latence suit la famille enregistrée au début du cycle. | Le changement de famille à la prise de métadonnées devient visible ensuite. La valeur reste présente en attente. |
| [L78–L103](../../../../../rtl/src/ntp_reply_route32.rs#L78) | `take = is_idle & have & room`. Seule la capacité de la file désignée par `m.family` compte. | Sans place, la tête reste en attente. Sinon, une seule requête part, avec les 32 bits bas de la destination IPv4 ou les deux adresses complètes IPv6. |
| [L105–L116](../../../../../rtl/src/ntp_reply_route32.rs#L105) | `go = is_pay & bv & proom`. La famille enregistrée choisit la file. Le mot est copié intégralement. | Un mot absent ou bloqué ne fait pas progresser le routeur, même si `last` est visible. La fin exige `go & b.last`. |
| [L118–L147](../../../../../rtl/src/ntp_reply_route32.rs#L118) | `take` entre en `PAY`, `end` revient en `IDLE`. | Les assertions portent sur l’exclusion des transferts et la place en sortie. Les quatre `cover!` visent l’entrée et la fin dans les deux familles. Leur présence seule ne prouve pas qu’ils ont été atteints. |

---

**Dépendances entre fonctions**

- **Canaux.** Dans TxHDL épinglé par [setup.sh, L5](../../../../../tools/setup.sh#L5), `lib/src/comp.rs` L709–L710 et L752–L764 distinguent la présence (`peek`) de la valeur par défaut (`head`). `recv_if(false)` laisse la file intacte. La prise conditionnelle utilise `recv` L725–L738. `send` exige `ready` L614–L619 et L648–L650. Le [canal Arty](../../../../../rtl/hdl/arty_channel.v#L14) exprime cette capacité par `~tail_v`. Une file pleine bloque l’envoi même au cycle où sa tête sort.
- **Prédiction.** [Les constantes et la conversion arrondie](../../../../../rtl/src/ntp_reply_route32.rs#L14) donnent à 50 MHz 1 815 ns en IPv4 et 1 915 ns en IPv6, soit respectivement 7 795 et 8 225 unités de 2⁻³² s. [LatAdj](../../../../../rtl/src/clocked_helpers.rs#L69) ajoute une période arrondie à 86 unités et [un supplément câblé à zéro](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L550). Le [serveur](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L868) ajoute encore [131 périodes pour la signature](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L31). Le [choix final de T3](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L693) tient aussi compte de T2, du KoD et du mode entrelacé.
- **Consommateurs.** Le [compactage de métadonnées](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/bin/top_gen/metadata.rs#L366) repose sur les longueurs 48 et 68, le port source 123 et les adresses locales prévues. Les arbitres [IPv4](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/udp_arb32.rs#L43) et [IPv6](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/udp_arb32.rs#L165) départagent serveur et client. Les émetteurs [UDP4](../../../../../rtl/src/udp4_tx32.rs#L162) et [UDP6](../../../../../rtl/src/udp6_tx32.rs#L167) attendent le dernier mot pour finir le checksum avant de demander la voie IP. L’acceptation de `meta` ne réserve donc pas encore cette voie.

---

**Questions ouvertes**

- Quelle borne garantit la progression de la file choisie sous contention durable ? Pour une borne en cycles, `nothing found` dans les contrats locaux [L118–L143](../../../../../rtl/src/ntp_reply_route32.rs#L118). La [chronologie mesurée](../../../tx-wait-20261222/README.md#attente-avant-le-commit) décrit des scénarios finis.
- Quels témoins couvrent une alternance IPv4/IPv6 avec blocage des métadonnées puis du dernier mot et vérification de la famille utilisée au calcul de T3 ? Pour ce scénario combiné, `nothing found` parmi les [quatre objectifs locaux](../../../../../rtl/src/ntp_reply_route32.rs#L140).
