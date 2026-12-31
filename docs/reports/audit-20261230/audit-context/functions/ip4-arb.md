## `IpArb432::run` dans [rtl/src/ip_arb32.rs, L31–121](../../../../../rtl/src/ip_arb32.rs#L31)

**Rôle.** Attribuer le chemin IPv4 à une seule source par paquet. Le [câblage scindé, L619–637](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L619) place ICMP en entrée 0 et UDP en entrée 1. L’arbitre traite les descripteurs disponibles, sans visibilité sur les réponses NTP encore en construction.

---

### Entrées et hypothèses

- Les [paires `r0/p0` et `r1/p1`, L31–34](../../../../../rtl/src/ip_arb32.rs#L31) sont des files internes de `IpTxReq` et `FrameWord32`. Les données dépendent des trames reçues et des sondages émis. Le premier producteur est [l’écho IPv4](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L471). La voie UDP réunit les [réponses du serveur](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L544) et les [sondages du client](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L605) via [UdpArb432](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L614).
- L’instance [`net50`](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L20) fonctionne à [50 MHz](../../../../../rtl/src/net50.rs#L2). Chaque producteur associe à son descripteur une suite ordonnée de [mots de quatre octets](../../../../../rtl/src/stream32.rs#L2) terminée par `last`. Le sélecteur conserve cette association au moyen de [`gr`](../../../../../rtl/src/ip_arb32.rs#L18).

### Sorties et effets

Le couple [`req/payload`](../../../../../rtl/src/ip_arb32.rs#L34) alimente [`Ipv4Tx32`](https://github.com/happyvm/glaucide-fpga-stratum2/blob/73712ac4dc1038a2d74992bff7aec6bbcdb9bad9/rtl/src/top_split32.rs#L636). Les registres locaux [`st`, `gr` et `rr`](../../../../../rtl/src/ip_arb32.rs#L15) mémorisent la phase, le propriétaire et la dernière attribution. La fin de paquet libère la voie tout en conservant la mémoire du tour précédent [L116–119](../../../../../rtl/src/ip_arb32.rs#L116).

---

### Déroulement par bloc

| Lignes | Décision et invariant transmis au bloc suivant |
|---|---|
| [L37–50](../../../../../rtl/src/ip_arb32.rs#L37) | Une attribution exige `IDLE`, un descripteur présent et `req.ready()`. Le seul candidat présent gagne. À deux demandes, `s1 = !rr` donne la voie à l’autre source. Sans place, aucune demande n’est retirée et le choix reste ouvert. |
| [L51–61](../../../../../rtl/src/ip_arb32.rs#L51) | Le même sélecteur pilote la prise et les quatre champs du descripteur. L’envoi dépend de `take`, indépendamment de la présence du premier mot. |
| [L63–81](../../../../../rtl/src/ip_arb32.rs#L63) | En `PAY`, `gr` choisit la disponibilité et les quatre champs du mot. Seule la file retenue avance si la sortie accepte le mot. Une pause conserve la voie. `end = go & o_last` exige le transfert effectif du dernier mot, y compris si `err` vaut 1. |
| [L83–114](../../../../../rtl/src/ip_arb32.rs#L83) | Les assertions portent notamment sur l’exclusion entre prise et charge utile, l’alternance et la présence du mot. Les témoins visent concurrence, gain de la source 1, fin et blocage aval. |
| [L116–119](../../../../../rtl/src/ip_arb32.rs#L116) | `take` fige `gr = rr = s1` et passe en `PAY`. `end` rétablit `IDLE`. Une nouvelle attribution est possible au plus tôt au front suivant. |

### Dépendances entre fonctions

- **Canaux TxHDL.** À la [révision épinglée](../../../../../tools/setup.sh#L5), `third_party/hdl-txhdl/lib/src/comp.rs`, L614–650 et L705–764, `peek` consulte la tête, `head` renvoie la valeur par défaut si elle manque et `recv_if(false)` laisse la file intacte. Une prise réussie retire la tête en fin de pas. La lecture après `recv_if` reste donc celle du descripteur choisi. Les portes `take` et `go` conditionnent chaque `send` à la disponibilité de la sortie.
- **Écho.** [IcmpEcho32, L28–60](../../../../../rtl/src/icmp_echo32.rs#L28) peut émettre le descripteur et le premier mot ensemble dès le début d’un écho valide. Les autres messages sont consommés sans réponse. Une erreur ou une somme incorrecte au dernier mot marque la fin en erreur.
- **UDP.** [Udp4Tx32, L161–181](../../../../../rtl/src/udp4_tx32.rs#L161) attend le dernier mot, termine le calcul de somme et rejoint `REQ` avant d’envoyer le descripteur. L’[émission des mots, L108–130](../../../../../rtl/src/udp4_tx32.rs#L108) termine sur la longueur mémorisée et reporte l’abandon au dernier mot. Dans le [rejeu long IPv4](../../../tx-wait-20261222/README.md#attente-avant-le-commit), ICMP a déjà obtenu la voie 300 ns avant le dépôt du descripteur UDP. Les 116,000 µs d’attente observées précèdent donc le prochain choix possible.
- **Aval.** [Ipv4Tx32, L86–95](../../../../../rtl/src/ipv4_tx32.rs#L86) prend la requête quand il peut envoyer son en-tête Ethernet. Il [contrôle la longueur](../../../../../rtl/src/ipv4_tx32.rs#L117) et, en cas de rejet ou de surplus, [draine les mots jusqu’à `last`](../../../../../rtl/src/ipv4_tx32.rs#L175). La libération de l’arbitre correspond au transfert dans sa file de sortie. L’émission physique dépend ensuite de [l’arbitre Ethernet](tx-arb.md).

---

### Questions ouvertes

- **Durée maximale entre attributions.** `nothing found` pour une borne locale sur le délai jusqu’au prochain mot ou au retour de `ready`. La [rotation, L42–47](../../../../../rtl/src/ip_arb32.rs#L42) laisse passer au plus une attribution concurrente devant une demande continuellement présente, sous réserve que les attributions reprennent.
- **Couverture par instance.** Le [test unitaire de quatre paquets](../../../../../rtl/tests/top.rs#L1194) emploie `DefaultClock` et [vérifie l’ordre 1, 0, 1, 0](../../../../../rtl/tests/top.rs#L1277) avec une pause périodique du lecteur. Quels témoins de concurrence et de blocage ont été observés simultanément sur l’instance scindée à 50 MHz ?
