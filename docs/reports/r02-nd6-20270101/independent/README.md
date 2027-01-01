# R02 · Deux résolutions IPv6 indépendantes du même voisin

> **Avant correction.** La [garde par voisin](../guard/README.md) retire les 10 intervalles courts des 24 scénarios ci-dessous. Le mode `--guarded` du banc vérifie le nouveau comportement. Les mesures et le verdict décrits ici correspondent au RTL précédent.

**Le 1er janvier 2027, deux commandes visant la même passerelle ont produit des départs espacés de 19,520 µs sur les deux profils simulés.** Le premier apprentissage a réussi alors que la sollicitation attendait toujours dans le magasin TX. La seconde commande est devenue nécessaire après expiration de cette entrée. Le cas se reproduit avec deux amonts, et aussi avec quatre.

## Portée du résultat

La [RFC 4861 §7.2.2](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.2.2) limite les retransmissions par voisin pendant l’attente d’une réponse. Le [§10](https://www.rfc-editor.org/rfc/rfc4861.html#section-10) donne une seconde comme valeur par défaut de `RetransTimer`. Dans une même résolution, le [temporisateur au retour du SFD](../confirmed/README.md) protège les relances et le délai final. Le minimum mesuré dans les 56 scénarios précédents reste de 1,342179 s.

Ici, l’annonce de voisin (NA) a terminé la première résolution avant le départ de sa sollicitation (NS). Le producteur reçoit ensuite une nouvelle commande. **La seconde d’espacement entre ces deux procédures n’est pas garantie.** La première lecture du §7.2.2 laissait ce cas indécis. Le [§7.3.3](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.3.3) impose la limite à toutes les sollicitations du même voisin. Le comportement mesuré ici constituait donc un écart. La [fiche ipv6-72](../../r02-20270101/registre.md#rfc-4861) décrit le résultat après correction.

## Comment reproduire l’intervalle court

Les amonts IPv6 de documentation partagent `fe80::1`. Une annonce valide avec le bit S à zéro crée une entrée provisoire. Seules les NA entrent sur MII. Aucune réponse NTP, modification de l’heure, remise à zéro après démarrage ou reconfiguration en cours de scénario. Le réglage Poll reste à 6, soit 64 s après les quatre sondes de démarrage.

| Temps simulé | Événement dans le scénario à quatre amonts |
|---|---|
| Démarrage puis environ 6,03 s | Une NA provisoire répond à chacune des deux premières NS. Les quatre amonts utilisent la même passerelle. |
| 6,15 à 14 s | La première association a déjà émis sa quatrième sonde. TX est suspendu avant les trois autres. Leurs confirmations de départ décalent leurs prochains sondages. |
| 70 s | Nouvelle suspension de TX. La première association a sa cinquième sonde à émettre vers 70,0625 s. Elle demande une résolution, appelée A ci-dessous. |
| Vers 70,063 s | Une NA provisoire arrive sur RX avant le départ de la NS de A. La résolution réussit. La sonde NTP peut entrer dans le magasin derrière la NS. |
| 76 s | Six ticks d’âge ont suivi la première consultation. Le cache ne fournit plus cette MAC. |
| Vers 78 s | Une autre association manque le cache et dépose une seconde commande B pour la même passerelle. |
| 79 s | TX redémarre. Le SFD de A libère la commande B après synchronisation. Sur MII, les trames sont la NS de A, la sonde NTP de A et la NS de B. |

À 100 Mbit/s, la NS occupe 98 octets et la sonde NTPv6 en clair 122 octets, préambule et FCS inclus. Deux intervalles de 12 octets donnent **(98 + 122 + 24) × 80 ns = 19 520 ns** entre les deux SFD. Cette valeur est le minimum observé dans cette campagne.

## Quand le second départ devient trop proche

Sur chacun des deux profils, **5 des 12 scénarios Icarus** donnent un intervalle inférieur à une seconde. Le tableau rassemble les mesures proches du seuil et les deux ordres d’arrivée de la seconde commande, avec quatre amonts. La première colonne donne l’indice NET de la réouverture de TX, à 20 ns par cycle.

| Reprise TX en cycles NET | Dépôt de B par rapport à la confirmation de A | Intervalle entre SFD |
|---:|---|---:|
| 3 510 000 000 | Après | 7,800001080 s |
| 3 850 000 052 | Après | 1,000000040 s |
| 3 850 000 054 | Après | 1,000000000 s |
| 3 850 000 056 | Après | 0,999999960 s |
| 3 890 000 000 | Après | 0,200001080 s |
| 3 950 000 000 | Avant | 19,520 µs |

À 79 s, Icarus observe le dépôt de B au cycle 3 900 000 013 puis le SFD de A au cycle 3 950 000 043. La confirmation arrive quatre fronts NET plus tard. Le producteur prend B au front suivant, soit au cycle 3 950 000 048. La sonde NTP de A part au cycle 3 950 000 483. Le SFD de B suit au cycle 3 950 001 019. Les 976 cycles entre SFD correspondent aux 244 octets calculés ci-dessus.

Les [16 relectures Verilator](exact/results.csv) reproduisent la frontière et l’écart de 19,520 µs sur deux profils avec deux marges de saut. Les instants absolus et l’association sélectionnée dépendent de la phase. Les cas sont choisis pour vérifier le seuil et ne constituent pas un échantillon de trafic.

## Où les gardes s’appliquent

- Le [client NTP](../../../../rtl/src/ntp_client32.rs#L1153) arme la garde commune à l’admission de la commande sur `ndres`. Entre A et B, presque huit secondes se sont écoulées. Cette garde est déjà levée.
- Le [cache](../../../../rtl/src/nbr_cache.rs#L249) ramène la durée restante d’une entrée provisoire jeune à six ticks au premier accès. L’horloge NET continue à 50 MHz pendant l’arrêt de TX. L’âge passe de 122 à 128, sans prolongation par les lectures.
- Le [producteur ICMPv6](../../../../rtl/src/icmpv6_32.rs#L140) garde `in_flight` jusqu’au retour du SFD. Le succès anticipé a déjà effacé `waiting`. Le [retour](../../../../rtl/src/icmpv6_32.rs#L333) libère donc le producteur sans armer de délai. Si B est en file, elle peut être retirée dès le front NET suivant. Le témoin à 77,8 s montre aussi un intervalle inférieur à une seconde lorsque B est déposée **après** ce retour.
- **Contrôle à froid.** Avec un ou quatre amonts et reprise à 6,2 s, toutes les associations ont une sonde en attente de confirmation. Leur [délai de perte](../../../../rtl/src/ntp_client32.rs#L832) exige des [fronts TX](../../../../rtl/src/tx_schedule.rs#L52). La reprise confirme les sondes puis leurs prochains sondages suivent le rythme de démarrage. L’écart mesuré est de **1,987500760 s**. La seule expiration de la MAC ne déclenche aucune NS.

## Bancs et limites

Le [banc Icarus](pair.sv) relève les quartets sur MII. Le [pilote](run.py) contrôle chaque trame complète, la cible, la MAC, les sommes ICMPv6 ou UDP et le FCS. Il rapproche chaque sonde du créneau client et de son horodatage confirmé. Il exige deux admissions distinctes, deux prises par ICMPv6, une NA avant le premier départ, une expiration de cache puis une nouvelle demande. Une relance interne, une perte de confirmation ou une notification d’échec invaliderait le témoin.

Le [CSV Icarus](results.csv) exprime les instants en cycles NET de 20 ns. Les deux dates SFD utilisent la même phase TX. `admit` désigne l’envoi par le client et `open` la prise par le producteur. `owner_a` et `owner_b` sont les indices d’association à partir de zéro. `b_queued_before_sfd` indique si la commande B était déjà déposée au départ de A. Le [recoupement Verilator](exact/README.md) emploie une autre phase et deux marges de simulation. Il retrouve le même intervalle minimal et encadre le seuil d’une seconde à un front TX près.

Les deux bancs accélèrent les périodes inactives. Icarus saute des multiples de huit cycles NET en conservant la phase du balayage client. Il avance l’accumulateur SYS et les diviseurs de garde et d’âge en s’arrêtant avant leurs échéances. La progression TX reste figée pendant une pause. Lorsque TX tourne, les sauts exigent qu’aucune sonde n’attende son horodatage. L’âge de l’entrée, les commandes, les décisions de sondage et les SFD proviennent du RTL. Les valeurs pseudo-aléatoires des sondes peuvent varier. Ce sont des témoins numériques, sans exécution intégrale de tous les fronts, sans estimation de fréquence en exploitation et sans conclusion sur le PHY réel. Les amonts IPv4 du profil France sont remplacés dans le banc uniquement. Aucun changement de production ni accès à la carte.

## Rejeu local

Depuis la racine, utiliser les deux profils du [lot précédent](../confirmed/README.md#rejeu-local) dans `ND`. Le CSV contient leurs empreintes. Le nombre de tâches Icarus est donné par profil et les deux profils sont lancés en parallèle.

```bash
set -euo pipefail
umask 077
unset PYTHONOPTIMIZE
D=docs/reports/r02-nd6-20270101/independent
WORK=$(mktemp -d out/nd-pair.XXXXXXXX)
python3 -B "$D/run.py" --workers 4 "$ND/rtl/arty_top.v" "$ND/synth/rtl/arty_top.v" >"$WORK/results.csv"
diff -u "$D/results.csv" "$WORK/results.csv"
python3 -B "$D/assess.py" "$WORK/results.csv"
```

Le [contrôle d’espacement](assess.py) renvoie 1 sur ce relevé car certains intervalles sont inférieurs à une seconde. Il renvoie 0 si tous les intervalles sont suffisants et 2 si le relevé est invalide. Le succès du rejeu vérifie la reproductibilité, y compris celle des intervalles courts.
