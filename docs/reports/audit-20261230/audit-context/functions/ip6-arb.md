## `IpArb632::run` dans [rtl/src/ip_arb32.rs, L142–233](../../../../../rtl/src/ip_arb32.rs#L142)

**Rôle.** Réunir ICMPv6 et UDPv6 devant l’émetteur IPv6. Une attribution engage une seule source jusqu’au dernier mot accepté. Les registres [`st`, `gr` et `rr`, L124–133](../../../../../rtl/src/ip_arb32.rs#L124) représentent la phase, le propriétaire en cours et la dernière source servie.

---

### Entrées et hypothèses

Les [deux couples de files, L320–327](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L320) transportent chacun un descripteur `Ip6TxReq` et des mots `FrameWord32`. Les commandes sont internes au domaine [ClkNet50](../../../../../rtl/src/net50.rs#L5), avec des données en partie issues du réseau. Le [câblage de l’instance, L628–638](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L628) fixe les rôles.

- **0, `r0/p0`** — `ic6r/ic6p` transporte les échos, les messages de voisinage et les erreurs ICMPv6. [Le bloc `unreachable6`, L476–493](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L476) reçoit la sortie d’`icmp6` et [arbitre en amont, L200–219](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/icmp6_unreachable32.rs#L200), entre trafic de contrôle et erreur en attente. Il [termine chaque charge, L290–296](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/icmp6_unreachable32.rs#L290), selon la source retenue.
- **1, `r1/p1`** — `ut6r/ut6p` sort de `Udp6Tx32`. Les [réponses NTP](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L543) et [sondages du client](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L606) rejoignent [l’arbitre UDPv6](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L617). Sur [BoardFrance](../../../../../rtl/src/config.rs#L248), les quatre amonts sont IPv4. L’[émission client sur IPv6](../../../../../rtl/src/ntp_client32.rs#L969) exige un amont IPv6. Les réponses aux clients IPv6 restent possibles.

Chaque source conserve l’ordre entre descripteurs et charges. L’arbitre [sélectionne les mots par `gr`, L175–193](../../../../../rtl/src/ip_arb32.rs#L175), sans réexaminer l’adresse ni décompter la longueur.

---

### Sorties et effets

[`req` et `payload`](../../../../../rtl/src/ip_arb32.rs#L144) alimentent [`a6r/a6p` vers `Ipv6Tx32`, L633–638](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L633). L’attribution correspond à une place dans la file de descripteurs. L’émetteur attend séparément d’être libre et de pouvoir écrire l’en-tête Ethernet [L68–77](../../../../../rtl/src/ipv6_tx32.rs#L68).

---

### Déroulement par bloc

| Bloc | Décision et état établi |
|---|---|
| [L147–160](../../../../../rtl/src/ip_arb32.rs#L147) | Sur le front réseau, `take` exige `IDLE`, un descripteur présent et `req.ready()`. Une source seule gagne. Si les deux attendent, `s1 = !rr`. Sans place, aucune source n’est dépilée. |
| [L161–173](../../../../../rtl/src/ip_arb32.rs#L161) | Les six champs du descripteur sont sélectionnés avec le même `s1`. Seul `take` autorise leur envoi. La présence d’un mot de charge ne participe pas au choix. |
| [L175–193](../../../../../rtl/src/ip_arb32.rs#L175) | En `PAY`, la source mémorisée doit offrir un mot et la sortie avoir de la place. Alors `go` transfère ensemble `data`, `keep`, `last` et `err`. Un dernier mot bloqué conserve la réservation. Un dernier mot transféré la termine même avec `err`. |
| [L195–226](../../../../../rtl/src/ip_arb32.rs#L195) | Les assertions portent sur l’exclusion, le choix et la validité des transferts. Les témoins visent la concurrence, le service de la source 1, la fin et le blocage en cours de paquet. L’exécution de la macro seule ne renseigne pas sur son prédicat. |
| [L228–231](../../../../../rtl/src/ip_arb32.rs#L228) | `take` enregistre `gr = rr = s1` et passe en `PAY`. Seul `end = go & o_last` ramène en `IDLE`. Une nouvelle attribution devient possible au front suivant. |

---

### Dépendances entre fonctions

- **Simulation TxHDL.** Dans la [révision épinglée](../../../../../tools/setup.sh#L5), `third_party/hdl-txhdl/lib/src/comp.rs`, L705–764, `peek` et `head` lisent la tête du pas courant. `recv_if(false)` conserve la file. Un retrait accepté prend effet à la fin du pas, ce qui explique la lecture de `head` après `recv_if`. Une seconde prise au même pas échoue. `send` demande une place et un seul envoi par pas (L614–650).
- **Moment de la concurrence.** [UDPv6, L167–186](../../../../../rtl/src/udp6_tx32.rs#L167), attend le dernier mot collecté puis les phases `SUM`, `FOLD`, `FIX` avant de [présenter la demande IP](../../../../../rtl/src/udp6_tx32.rs#L109). Une réponse déjà dans le [routeur NTP](ntp-reply-route.md) peut donc ne pas encore concourir à ce niveau.
- **Sortie IPv6.** [`Ipv6Tx32`, L91–118](../../../../../rtl/src/ipv6_tx32.rs#L91), confronte longueur et fin annoncées, traite `err` et suppose le contrat de `keep`. Il peut [vider un paquet rejeté, L151–154](../../../../../rtl/src/ipv6_tx32.rs#L151). L’[arbitre Ethernet](tx-arb.md) voit ensuite la voie IPv6 agrégée sur son entrée 2.

---

### Questions ouvertes et portée

- Quelle borne en cycles impose le producteur sur le mot suivant, ou l’aval sur le retour de `ready` ? **`nothing found`** dans [la logique locale, L175–193](../../../../../rtl/src/ip_arb32.rs#L175). L’alternance concerne les attributions simultanément demandées.
- Les [quatre témoins, L220–226](../../../../../rtl/src/ip_arb32.rs#L220), sont-ils atteints séparément pour l’instance scindée France et pour les autres configurations ?
