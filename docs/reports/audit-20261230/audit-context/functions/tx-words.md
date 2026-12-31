## `TxWords32G::run` dans [rtl/src/tx_words32.rs, L250–660](../../../../../rtl/src/tx_words32.rs#L250)

**Rôle.** Conserver les mots jusqu’à validation de la trame entière, alimenter le MII en ordre FIFO et associer à la trame terminée l’heure de son début. Le dernier mot reçu, le premier mot libéré, le SFD observé et la confirmation livrée sont quatre événements distincts [L309–312](../../../../../rtl/src/tx_words32.rs#L309), [L551–571](../../../../../rtl/src/tx_words32.rs#L551), [L371–383](../../../../../rtl/src/tx_words32.rs#L371).

---

### Entrées et hypothèses

- `frames: Rx<FrameWord32, S>` transporte la trame produite par [EthTx32](../../../../../rtl/src/eth_tx32.rs#L139) après [passage réseau → domaine rapide](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L414). Les données proviennent de plusieurs protocoles. Le magasin se fie au format interne. [L300–308](../../../../../rtl/src/tx_words32.rs#L300) suppose et contrôle un masque `keep` dans {8, 12, 14, 15}, un mot partiel seulement en fin et `err` seulement avec `last`. Le [producteur du FCS](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/fcs32.rs#L186) construit ces signaux.
- `time: In<U<96>, S>` vient de l’[horloge rapide](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L229). `sfd` et `underrun` sont des signaux matériels internes `In<Bit, C>` du [MII](../../../../../rtl/src/mii_tx.rs#L348). Le profil scindé utilise le domaine système à 100 MHz et le domaine TX du PHY à 25 MHz [contrat des horloges](../../../../architecture.md#horloges-et-contrats).
- [L52–58](../../../../../rtl/src/tx_words32.rs#L52) attend une profondeur de puissance de deux et un bit de tour. [TxNative32](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/native_transport32.rs#L230) fixe 1 024 mots, 10 bits d’adresse, 11 bits de pointeur. Le [profil scindé](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L100) active `TAGGED`. La limite de [1 514 octets avant FCS](../../../../../rtl/src/eth_tx32.rs#L86) maintient une trame normale dans les 1 518 octets du [MII](../../../../../rtl/src/mii_tx.rs#L78), soit au plus 380 mots.

---

### Sorties et effets

Les deux boucles [L255–259](../../../../../rtl/src/tx_words32.rs#L255) et [L531–535](../../../../../rtl/src/tx_words32.rs#L531) tournent en parallèle. Le domaine S écrit la mémoire et fournit `stamps: Tx<TxCompletion, S>`. Le domaine C lit cette mémoire et transmet `tx_frames: Tx<FrameWord32, C>` avec `err = 0` [L548–557](../../../../../rtl/src/tx_words32.rs#L548). Une confirmation transporte le type client, le numéro de case, l’identifiant de transaction et l’horodatage [L375–383](../../../../../rtl/src/tx_words32.rs#L375).

---

### Déroulement par bloc

| Étape | Condition, effet et dépendance |
|---|---|
| Admission, [L264–313](../../../../../rtl/src/tx_words32.rs#L264) et [L459–471](../../../../../rtl/src/tx_words32.rs#L459) | Le lecteur renvoie un pointeur Gray. S le resynchronise, le décode et enregistre `rb`. Mémoire pleine, l’écriture ordinaire attend. La FIFO de 64 identifiants pleine bloque le dernier mot normal en mode étiqueté. Un dernier mot en erreur reste consommable dans les deux cas. Il ramène `wptr` à `cptr` sans publier la trame. |
| Identification, [L315–354](../../../../../rtl/src/tx_words32.rs#L315) et [L483–524](../../../../../rtl/src/tx_words32.rs#L483) | Le décodage suppose les en-têtes IP locaux de taille fixe. Pour UDP/123, il réunit trois fragments de mot couvrant le nonce en mode 3 ou T2 en mode 4 de strate non nulle. La position avance sur écriture, un mot bloqué peut réécrire le même fragment. La case provient de [plain_slot](../../../../../rtl/src/tx_words32.rs#L30) ou, pour une réponse signée de longueur UDP 76, de l’identifiant de clé. Chaque commit étiqueté pousse une entrée, nulle pour les trames non reconnues. Un abandon réinitialise le décodage sans pousser d’entrée. |
| Publication, [L356–358](../../../../../rtl/src/tx_words32.rs#L356), [L462–468](../../../../../rtl/src/tx_words32.rs#L462) et [L630–641](../../../../../rtl/src/tx_words32.rs#L630) | Le dernier mot écrit fait avancer `cptr`. Quand le précédent échange est acquitté et que `cx != cptr`, S copie la frontière dans `cx` et inverse `hreq`. C détecte la transition de `hq2` vers `hq3`, charge `cpt` et renvoie l’acquittement. Une même publication peut englober plusieurs commits. |
| Lecture, [L544–563](../../../../../rtl/src/tx_words32.rs#L544) et [L641–650](../../../../../rtl/src/tx_words32.rs#L641) | Le mot préchargé est émis si `rptr != cpt`, la lecture est valide, l’aval est prêt et une trame continue ou peut démarrer. En attente, la lecture rafraîchit la même adresse. L’envoi seul avance le pointeur. Le premier mot pose `unres`. Le dernier libère `busy`, mais le démarrage suivant dépend aussi de la résolution puis du retour de l’acquittement. |
| Décision côté TX, [L565–571](../../../../../rtl/src/tx_words32.rs#L565) et [L651–654](../../../../../rtl/src/tx_words32.rs#L651) | Le premier SFD pendant `unres` inverse `t_sfd`. Après observation du SFD et libération du dernier mot, `win` croît jusqu’à [15](../../../../../rtl/src/tx_words32.rs#L50). Le succès est évalué quand le registre vaut déjà 15. Une sous-alimentation pendant `unres` a priorité et produit `t_bad`. |
| Retour côté S, [L360–383](../../../../../rtl/src/tx_words32.rs#L360) et [L472–527](../../../../../rtl/src/tx_words32.rs#L472) | S détecte les transitions synchronisées. Au SFD, il capture les 64 bits hauts de l’heure moins le [biais nominal de 60 ns](../../../../../rtl/src/tx_words32.rs#L43). Un succès simultané emploie la capture courante. Succès et échec retirent chacun une entrée en mode étiqueté. L’échec acquitte sans horodatage. Le succès mémorise le couple jusqu’à `stamps.ready()`, puis acquitte à l’envoi. |

Les [contrôles côté S](../../../../../rtl/src/tx_words32.rs#L390) et [côté C](../../../../../rtl/src/tx_words32.rs#L578) expriment les invariants d’occupation, de publication et de résolution. Les égalités de compteurs [L450–452](../../../../../rtl/src/tx_words32.rs#L450) et [L611–615](../../../../../rtl/src/tx_words32.rs#L611) suivent la conservation des événements. Leur présence dans le source ne donne aucune borne de délai.

---

### Dépendances entre fonctions

- [TxNative32::run](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/native_transport32.rs#L248) relie le magasin à [Unpack32](../../../../../rtl/src/stream32.rs#L143). [word_bytes et word_keep](../../../../../rtl/src/stream32.rs#L21) convertissent les masques valides en nombres d’octets puis inversement. Le dernier mot libéré peut encore contenir jusqu’à quatre octets à sérialiser. [MiiTx](../../../../../rtl/src/mii_tx.rs#L169) émet le SFD pendant le préambule puis finit normalement ou [interrompt et draine](../../../../../rtl/src/mii_tx.rs#L230).
- Le [câblage des confirmations](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L661) sépare l’acquittement du magasin de celui du [pont EventCross](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/split_clock.rs#L76). Le pont garde la tête jusqu’à l’acquittement réseau. [TxStampInput](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L43) sépare ensuite les types. Le [client](../../../../../rtl/src/ntp_client32.rs#L590) exige une correspondance unique avec une requête en attente. Le [serveur](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/ntp_server32.rs#L664) ne retient la confirmation pour le mode entrelacé qu’avec l’option active, hors initialisation, avec indicateur serveur et identifiant non nul.
- Les [tests du port natif](../../../../../rtl/tests/tx_words32.rs#L14) distinguent le débit sans adaptateur, [l’ordre des confirmations](../../../../../rtl/tests/tx_words32.rs#L46), [les fragments bloqués](../../../../../rtl/tests/tx_words32.rs#L170) et [la FIFO pleine](../../../../../rtl/tests/tx_words32.rs#L224). Le [rejeu TX](../../../tx-wait-20261222/README.md#attente-après-le-commit) distingue sur ses scénarios le transfert de pointeur et l’occupation du lien.

---

### Questions ouvertes

- Quelle borne générale relie commit, disponibilité de `tx_frames`, acquittement de `stamps` et SFD suivant ? **nothing found** dans les [conditions de départ](../../../../../rtl/src/tx_words32.rs#L551) et [d’acquittement](../../../../../rtl/src/tx_words32.rs#L374) pour imposer un délai maximal de disponibilité de l’aval.
- Quelle garantie couvre toutes les phases entre horloges pour la réception de `underrun` avant la résolution, dans le domaine des trames admises par la pile ? **nothing found** pour une démonstration exhaustive dans cette lecture statique. Le [rejeu de troncature](../../../rust-review-20261222/second-pass.md#5-confirmation-tx-et-troncature) injecte directement des longueurs hors du contrat de la pile.
