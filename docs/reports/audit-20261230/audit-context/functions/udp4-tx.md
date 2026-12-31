## `Udp4Tx32::run` dans [rtl/src/udp4_tx32.rs, L58–184](../../../../../rtl/src/udp4_tx32.rs#L58)

**Rôle.** Réunir la charge UDP, calculer la somme de contrôle et remettre le datagramme à la voie IPv4. L’arbitre IP voit la demande seulement après la collecte et les trois étapes de finalisation [L161–175](../../../../../rtl/src/udp4_tx32.rs#L161).

---

### Entrées et hypothèses

- [`req`, `payload` et `local_ip`, L58–61](../../../../../rtl/src/udp4_tx32.rs#L58) sont des entrées internes. Le [descripteur `UdpTxReq`](../../../../../rtl/src/udp4_tx.rs#L10) annonce de 1 à 128 octets hors en-tête. Les ports et adresses proviennent du [routeur de réponses](../../../../../rtl/src/ntp_reply_route32.rs#L72) ou du [client](../../../../../rtl/src/ntp_client32.rs#L978), via [l’arbitre UDP](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L614).
- Les [trois hypothèses de flux](../../../../../rtl/src/udp4_tx32.rs#L133) portent sur le masque contigu non vide, le mot partiel réservé à la fin et `err` uniquement sur `last`. Le [serveur](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L706) et le [client](../../../../../rtl/src/ntp_client32.rs#L1039) envoient des mots entiers et marquent la fin selon la longueur. [UdpArb432](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/udp_arb32.rs#L65) conserve la source et relaie les indicateurs jusqu’au dernier transfert.
- À [50 MHz](../../../../../rtl/src/net50.rs#L2), l’adresse locale utilisée dès la requête doit correspondre à celle de [l’en-tête IPv4](../../../../../rtl/src/ipv4_tx32.rs#L96). Les [deux copies du même signal](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L212) proviennent de la [configuration statique](../../../../../rtl/src/config_clocked.rs#L139).

### Sorties et effets

L’unité dépose un `IpTxReq` de protocole 17 et longueur `n + 8`, puis deux mots d’en-tête et le contenu du tampon. Elle transmet un abandon en marquant le dernier mot [L108–131](../../../../../rtl/src/udp4_tx32.rs#L108). Les [32 mots de mémoire et registres](../../../../../rtl/src/udp4_tx32.rs#L27) sont locaux à l’instance.

---

### Déroulement par bloc

| Lignes | Décision et invariant transmis au bloc suivant |
|---|---|
| [L64–85](../../../../../rtl/src/udp4_tx32.rs#L64), [L144–154](../../../../../rtl/src/udp4_tx32.rs#L144) | En `IDLE`, une prise mémorise le descripteur, remet `n` et `abort` à zéro et initialise la somme avec les adresses, le protocole, les ports et 16. Cette constante représente deux fois les huit octets de l’en-tête UDP. |
| [L87–98](../../../../../rtl/src/udp4_tx32.rs#L87), [L155–165](../../../../../rtl/src/udp4_tx32.rs#L155) | En `COLLECT`, chaque mot accepté augmente `n` du nombre d’octets actifs et ajoute deux demi-mots masqués, tant que la mémoire a de la place. Au-delà, la collecte continue sans écriture. Sur `last`, l’abandon cumule dépassement, erreur et écart à la longueur déclarée. Même en cas d’abandon, la machine passe en `SUM`. |
| [L100–108](../../../../../rtl/src/udp4_tx32.rs#L100), [L166–168](../../../../../rtl/src/udp4_tx32.rs#L166) | `SUM` ajoute `2 × n`, puisque la longueur UDP figure dans le pseudo-en-tête et dans l’en-tête. `FOLD` additionne les moitiés sur 17 bits. `FIX` réinjecte la retenue, complémente et encode zéro par `0xffff`. Le checksum enregistré est alors disponible pour `REQ`. |
| [L108–116](../../../../../rtl/src/udp4_tx32.rs#L108), [L169–176](../../../../../rtl/src/udp4_tx32.rs#L169) | Si le dernier mot d’entrée est pris au front `t`, le premier envoi possible de la demande IP est au front `t + 4`, soit 80 ns à 50 MHz. Sans place dans `ip_req`, la machine reste en `REQ`. L’envoi initialise l’en-tête et le compteur de sortie. |
| [L118–142](../../../../../rtl/src/udp4_tx32.rs#L118), [L177–181](../../../../../rtl/src/udp4_tx32.rs#L177) | En `OUT`, seul un envoi accepté avance le compteur de quatre octets et décale l’en-tête de 32 bits. Le dernier mot reçoit le masque résiduel et `err = abort`. Sa prise rend l’unité disponible. Les deux témoins distinguent fin normale et abandon. |

### Dépendances entre fonctions

- [`word_bytes`, `word_keep`, `word_keep_valid`](../../../../../rtl/src/stream32.rs#L21) comptent les voies actives, reconstruisent les masques de fin et définissent le domaine valide. [`mask_word`](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/fcs32.rs#L24) conserve toujours l’octet haut, garanti présent par ce domaine, et annule les octets absents.
- [`pseudo_v4`](../../../../../rtl/src/csum.rs#L66) et [`csum_add`](../../../../../rtl/src/csum.rs#L10) accumulent sans repli sur 32 bits. [`udp_csum_final`](../../../../../rtl/src/csum.rs#L90) préserve toute valeur non nulle et remplace zéro par `0xffff`.
- Le [câblage L619–630](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L619) place les files `ut4r` et `ut4p` devant [IpArb432](ip4-arb.md). Le [moniteur L13–15](../../../tx-wait-20261222/watch.sv#L13) observe `ready` sur la sortie du **serveur**, `udp` au dépôt dans `ut4r` et `ip` à la prise par l’arbitre. Les 140 ns entre `ready` et `udp` du [rejeu signé IPv4](../../../tx-wait-20261222/README.md#chronologie-des-transactions) comprennent donc le trajet du dernier mot via le [routeur](ntp-reply-route.md) et l’arbitre UDP avant les 80 ns internes.

---

### Questions ouvertes

- `nothing found` pour une borne locale du temps jusqu’au prochain mot en `COLLECT` ou du retour de `ready` en [`REQ` et `OUT`](../../../../../rtl/src/udp4_tx32.rs#L108). Quelle durée maximale retiennent les producteurs et consommateurs du profil scindé ?
- Le [banc de latence](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/tests/support/udp4_cases.rs#L445) mesure les transferts via [les adaptateurs d’octets](../../../../../rtl/tests/support/native_tx_adapters.rs#L67). Quels témoins distinguent l’attente dans la file de descripteurs du blocage de la charge sur l’instance à 50 MHz ?
