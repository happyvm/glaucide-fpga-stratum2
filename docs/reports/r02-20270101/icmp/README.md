# IC4, IC6 et IC6-TX · Erreurs et service UDP

**1er janvier 2027.** Le [récepteur de l’application NTP](../../../../rtl/src/ntp_icmp.rs) reçoit désormais les erreurs ICMP identifiables. Chaque famille a son propre flux. La copie est passive et ne bloque jamais Echo, NDP ou le service UDP. La livraison s’arrête à des registres internes de diagnostic. Elle ne modifie ni une mesure ni une association, même quand les ports et adresses correspondent à une requête récente. Une citation peut arriver en retard.

## Du MII à l’application

Les [RFC 1122 §3.4](https://www.rfc-editor.org/rfc/rfc1122.html#section-3.4) et [§4.1.3.3](https://www.rfc-editor.org/rfc/rfc1122.html#section-4.1.3.3), ainsi que la [RFC 4443 §2.4](https://www.rfc-editor.org/rfc/rfc4443.html#section-2.4), distinguent l’erreur ICMP et la remise au protocole supérieur.

- Le chemin [IPv4](../../../../rtl/src/icmp_echo32.rs) et le chemin [IPv6](../../../../rtl/src/icmpv6_32.rs) transmettent chaque mot accepté avec ses 32 bits de données, son masque `keep` sur quatre bits, sa fin et sa validité. La destination est présentée au premier mot. Le verdict final comprend la somme et l’erreur de trame. Le flux complet est disponible à l’entrée du récepteur. Les registres n’en retiennent qu’un résumé.
- IPv4 accepte les types 3, 5, 11 et 12. Le type 4 est ignoré selon la [mise à jour de la RFC 6633](https://www.rfc-editor.org/rfc/rfc6633.html). L’en-tête cité doit correspondre au format émis (IHL 5 sans fragmentation, somme correcte). IPv6 reconnaît les types d’erreur de 0 à 127, y compris inconnus, sur destination unicast. Le profil émet UDP directement après l’en-tête IPv6.
- L’adresse source citée doit être celle de la destination externe. La citation doit aller au moins jusqu’aux deux ports. Le port local vaut 123, ou il appartient à la plage dynamique avec destination 123. Le récepteur vérifie la longueur UDP si les deux octets sont présents. Les trames étrangères au format émis, les ports illisibles et les erreurs finales n’engendrent pas de notification.
- Au dernier transfert validé, `notice` pulse un cycle, `error_count` avance modulo 65 536 et l’application mémorise type et code, information, adresses et ports. Ces registres sont volatils. Il n’existe ni archive du paquet ni sortie de ces champs sur le port série. Les [registres préservés](../floor39/notice.csv) servent au diagnostic interne. L’absence de lecteur de certaines sorties explique l’avertissement de routage détaillé dans le [bilan](../README.md).

Les [26 essais Rust](../../../../rtl/tests/control32.rs) alternent les interruptions de flux, les longueurs de citation et les verdicts de fin de trame. La [co-simulation](../cosim.csv) rejoue les deux producteurs. Le [banc MII](mii/README.md) observe dans le top la destination finale, les deux rôles et les deux familles. Par profil, six erreurs, six notifications exactes, aucune trame produite par ces erreurs et sept requêtes NTP servies.

## Limite des erreurs sortantes

Une erreur ICMPv6 pour port fermé recharge la temporisation au dernier mot accepté par le multiplexeur. Les 5 000 000 fronts NET suivants interdisent la prise. À 50 MHz, cela représente 100 ms. La première nouvelle prise possible se situe à `k + 5 000 001` si toutes les autres conditions sont réunies. Le [contrôle](rate.svh) prolonge le [moniteur S01](../../s01-mux-20270101/README.md). L’induction couvre toute la décrémentation. Ce délai concerne les admissions internes. Un blocage du MAC peut modifier les intervalles au SFD.

Le réglage fixe borne à dix nouvelles admissions par seconde nominale sur l’interface unique et laisse la priorité aux autres producteurs durant la temporisation. Conséquence, plusieurs datagrammes vers des ports fermés rapprochés peuvent rester sans diagnostic. Le profil ne propose aucun réglage en service. C’est un écart à la recommandation de configuration du §2.4. Les expirations de réassemblage restent en R04.

## Rejeu et portée

Les [69 assertions](results.txt) couvrent le transfert de chaque producteur (6 par famille), le maintien et la remise des diagnostics (14 par famille), puis le multiplexeur et le réarmement (29). Quatre témoins et trois altérations rejetées contrôlent les bancs. Le maintien des champs est prouvé relativement au décodage implémenté. Les valeurs sont vérifiées séparément sur les citations construites par les essais.

```bash
D=docs/reports/r02-20270101/icmp
python3 "$D/prove.py" "$COMPACT" "$SFD" "$WORK/icmp"
cargo test --release --offline --locked -p ntp_fpga --test control32
```
