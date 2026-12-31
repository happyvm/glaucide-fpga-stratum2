## `TxArb32::run` dans [rtl/src/tx_arb32.rs, L48–345](../../../../../rtl/src/tx_arb32.rs#L48)

**Rôle.** Réunir les sorties Ethernet en gardant ensemble l’en-tête et la charge d’une trame. La rotation porte sur les entrées Ethernet. Les choix entre ICMP et UDP ont déjà eu lieu dans les [arbitres IP, L628–638](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L628).

---

### Entrées et hypothèses

- Les [quatre paires de files, L48–60](../../../../../rtl/src/tx_arb32.rs#L48) transportent chacune un `Rx<EthHdr>` et un `Rx<FrameWord32>`. Ce sont des signaux internes dont les données peuvent dépendre du réseau. Le câblage scindé affecte [0 à ARP](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L445), [1 à IPv4 et 2 à IPv6](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L636). Les [deux producteurs de la voie 3](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L657) sont des [sources inactives](../../../../../rtl/src/clocked_helpers.rs#L9).
- Les [files locales, L328–337](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L328) et les registres de l’arbitre utilisent [ClkNet50, période 20 ns](../../../../../rtl/src/net50.rs#L2). Le [contrat des mots](../../../../../rtl/src/stream32.rs#L2) définit les octets valides avec `keep` et réserve `err` au dernier mot. L’arbitre [suppose explicitement cette règle pour `err`](../../../../../rtl/src/tx_arb32.rs#L83) et [recopie `keep`](../../../../../rtl/src/tx_arb32.rs#L191).

### Sorties et effets

Les deux sorties `Tx<EthHdr>` et `Tx<FrameWord32>` alimentent [EthTx32, L644–649](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L644). Les [registres locaux](../../../../../rtl/src/tx_arb32.rs#L12) mémorisent la phase `st`, le propriétaire `gr` et le dernier gagnant `rr`. Les autres registres suivent les propriétés de contrôle. Aucun horodatage ni numéro de port ne figure dans [l’interface](../../../../../rtl/src/tx_arb32.rs#L48).

---

### Lecture par blocs

| Bloc | Décision et dépendance |
|---|---|
| [L62–99](../../../../../rtl/src/tx_arb32.rs#L62) | À chaque front, lire l’état et la disponibilité des en-têtes et des mots indépendamment. Une tête de file vide ne participe à aucun transfert. |
| [L101–135](../../../../../rtl/src/tx_arb32.rs#L101) | Examiner les en-têtes présents à partir du successeur de `rr`, modulo quatre. Une charge indisponible ne retire pas la candidature de son en-tête. |
| [L137–171](../../../../../rtl/src/tx_arb32.rs#L137) | `take_h = is_idle & any & hroom`. Si la sortie d’en-tête est pleine ou si aucune demande n’est présente, aucune attribution. Sinon, dépiler seulement le gagnant et transmettre sa destination et son EtherType. |
| [L173–201](../../../../../rtl/src/tx_arb32.rs#L173) | `pay_go = is_pay & pv & proom`. Dépiler et transmettre uniquement un mot du propriétaire si ce mot est disponible et que la sortie a de la place. Seul `end = pay_go & o_last` ferme la trame, y compris si le dernier mot porte une erreur. |
| [L203–323](../../../../../rtl/src/tx_arb32.rs#L203) | Les assertions portent sur l’exclusion, l’ordre, la provenance des mots et le nombre d’attributions concurrentes pendant une attente continue. Les témoins de la source 3 aux L314 et L320–323 concernent le composant générique. |
| [L325–343](../../../../../rtl/src/tx_arb32.rs#L325) | `take_h` passe en `PAY` et fige `gr` et `rr`. Sans `end`, les pauses conservent le propriétaire. À la fin du transfert, le retour en `IDLE` permet une attribution dès le front suivant. Les compteurs d’attente avancent sur les attributions aux autres sources et reviennent à zéro au service ou au retrait de la demande. |

### Dépendances entre fonctions

- **Canaux TxHDL.** Pour la révision [épinglée par le projet](../../../../../tools/setup.sh#L5), voir `third_party/hdl-txhdl/lib/src/comp.rs`, L284–294, L614–637, L648–650, L709–711, L723–764 et L859–864. En simulation, `peek` et `head` lisent la même tête enregistrée. `recv_if(false)` laisse la file intacte. Une prise conditionnelle réussie engage le retrait en fin de pas, ce qui conserve la tête pour la lecture [après la prise, L144–161](../../../../../rtl/src/tx_arb32.rs#L144). `send` requiert une place et un seul envoi par file et par pas. Les registres sont lus avant mise à jour et `mux` rend l’alternative sélectionnée (`comp.rs`, L1275–1280 et L1302–1308).
- **Producteurs.** [ARP](../../../../../rtl/src/arp32.rs#L293) termine au septième mot. Les émetteurs [IPv4](../../../../../rtl/src/ipv4_tx32.rs#L119) et [IPv6](../../../../../rtl/src/ipv6_tx32.rs#L99) traitent la fin déclarée, la fin reçue et les écarts de longueur. La présentation de chaque mot dépend de la progression amont.
- **Consommateur.** [EthTx32](../../../../../rtl/src/eth_tx32.rs#L139) compose préfixe, limitation de taille et FCS. [Le préfixe](../../../../../rtl/src/eth_tx32.rs#L28) consomme l’en-tête et les mots dans des états distincts et attend la disponibilité de sa sortie pour transmettre. Le passage vers la mémoire TX intervient [plus loin dans la chaîne](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L414).

---

### Questions ouvertes et portée

- Quelle durée maximale sépare deux attributions ? **`nothing found`** pour une borne temporelle locale imposant la disponibilité du prochain mot ou de la sortie. Les [moniteurs, L276–310](../../../../../rtl/src/tx_arb32.rs#L276) expriment au plus trois autres attributions pour une demande continue dans l’arbitre générique. Dans le [rejeu IPv6](../../../tx-wait-20261222/README.md#attente-avant-le-commit), un seul écho IPv4 déjà engagé suffit à faire attendre l’en-tête IPv6 pendant 115,980 µs.
- Quels témoins ont été atteints pour chaque instance ? [L’adaptateur de test générique](../../../../../rtl/tests/support/native_tx_adapters.rs#L248) expose les quatre paires. [La quatrième entrée inactive](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L657) exclut ses attributions dans le profil scindé. L’exécution de la ligne d’un `cover!` et la réalisation de sa condition sont deux observations distinctes.
