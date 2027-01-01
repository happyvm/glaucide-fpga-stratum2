# S01 · Attente du routeur avec les producteurs du top

**1er janvier 2027 · Le report répété est réalisable sur le top complet quand TX s'arrête régulièrement.** Sur 129 réouvertures consécutives, le FCS rend un crédit et ARP en reprend un au même front. La réponse attend 42,27746 ms avant sa prise. Avec les mêmes entrées et les horloges continues, la prise est immédiate. Toutes les demandes éligibles de la campagne finissent par passer. Une attente infinie du top à 100 Mbit/s reste à exclure.

Le délai commence au premier front NET où `route.want` est vrai, avec le routeur libre, les métadonnées présentes et la destination prête. Il finit sur `route.take`. Une demande admise a déjà franchi ce point. Les délais de transmission suivants sont traités dans le [budget jusqu'au FCS](../s01-service-20270101/README.md).

## Ce que reproduit le top

Le [banc Verilator](top.sv) instancie `arty_top` entier avec les cinq horloges. Les [stimuli locaux](traffic.py) arrivent aux broches MII simulées. Les clients NTP sont en clair, IPv4 et IPv6, avec le statut de démarrage réel. Le scénario long ne modifie aucun registre du circuit. La réservation, les files et les décisions de tous les producteurs évoluent dans le RTL. La série principale conserve la passerelle inconnue. Une variante fournit une réponse ARP pour permettre l'envoi d'une sonde amont.

Chaque profil a passé les [153 scénarios](cases.csv). Les événements observés sont identiques sur le Verilog SFD de la [qualification de floor39](../slices-20261231/tx-depth/density/qualification/README.md) et sur le compact. La base Git est `5af99c3` avec les changements locaux. Les [empreintes et versions](results.txt) identifient les deux entrées. Les comptes ci-dessous sont **par profil**.

| Conditions | Essais | Demandes éligibles | Prises | Attente maximale |
|---|---:|---:|---:|---:|
| Horloges continues 100/50/25 MHz | 101 | 258 | 258 | 48 NET, soit 960 ns |
| TX suspendu une fois ou à plusieurs reprises | 52 | 104 | 104 | 2 113 873 NET, soit 42,27746 ms |

Le [contrôle](check.py) vérifie la continuité de l'éligibilité, le solde de chaque crédit, les 8 965 fins NET, les 8 965 commits, le vidage et l'absence d'underrun. Le nombre de prises doit correspondre au nombre de requêtes injectées. Il ne valide pas les octets NTP ni l'exactitude de T3. Dans 138 scénarios, le banc avance une seule échéance de la deuxième source amont, selon le [précédent banc](../tx-admission-20261230/arp/arp_bench.py). La colonne `timer_net` vaut −1 pour les 15 essais sans cette intervention, dont les séries longues et le maximum nominal. Les 40 déphasages entiers de 1 à 40 ns sont couverts sur le trafic mixte.

### Un crédit reste en vol

Une première suspension remplit les 1 024 mots du magasin et les 64 entrées de suivi. Une demande ARP est ensuite présentée par période de 16 384 fronts NET. Le TX fonctionne 168 fronts de 40 ns, soit le temps d'une trame minimale avec préambule et intervalle, puis s'interrompt 320,96 µs. L'ensemble dure 327,68 µs. Ce régime de suspension est volontairement distinct du lien nominal. Chaque série s'achève en rétablissant l'horloge continue.

| Série avec les mêmes entrées RX | Réouvertures avant prise | Attente de la première réponse |
|---|---:|---:|
| `cold_line`, TX continu | 0 | 0 |
| `cold_stop`, suspension initiale seule | 1 | 334,42 µs |
| [`cold_repeat`](cold_repeat.txt), puis 128 suspensions | 129 | 42,27746 ms |
| `cold_last`, reprise initiale 20 ns plus tôt | 129 | 42,27744 ms |

Dans la [trace longue](cold_repeat.txt), le premier refus intervient au cycle 25 716. Aux cycles 42 100, 58 484 et ainsi de suite jusqu'à 2 139 252, la ligne `FLOW` donne un crédit avant le front, une attribution ARP, une fin et aucune prise NTP. Les 16 mots ARP produits entre deux réouvertures remplacent les 16 mots consommés. Le stock reste plein. La première demande est prise au cycle 2 139 589 et la seconde sans attente. Sur les 42,27746 ms, les interruptions recoupent 41,406133 ms de l'attente. Il reste 871,327 µs hors suspension, dont 11,167 µs entre la dernière reprise et la prise. Ces chiffres sont des observations.

Dans `cold_last`, la fin arrive au dernier front masqué. Le compteur est nul au front ouvert mais ARP obtient déjà un nouvel accord. Une avance de 20 ns supplémentaires dans la série courte `early` fait tomber la fin à l'avant-dernier front masqué et le routeur prend la réponse au dernier. La distinction entre ces deux fronts explique pourquoi le [contrat des fenêtres](../s01-service-20270101/window.svh) compte les fins sur les 16 382 premiers fronts masqués.

### Les autres producteurs changent l'ordre des accords

- **Passerelle connue.** Dans [`repeat`](repeat.txt), au front 1 565 812, la sonde IPv4 et ARP prennent deux crédits pour un rendu. L'en-tête ARP est encore valide mais l'arbitre Ethernet ne l'accepte pas aux deux ouvertures suivantes. La sonde de 24 mots se termine au cycle 1 614 836. La réponse passe au suivant, après 31,78242 ms, pendant que les pauses continuent. L'arrivée de la sonde interrompt ici la répétition.
- **Quatre concurrents.** Dans les 40 essais `mix`, au cycle 42 100, le top accorde simultanément ARP, les deux contrôles IP et la sonde IPv4. Un crédit antérieur porte le total à cinq. Le dernier est rendu en 15 900 à 15 902 cycles NET après cette ouverture. Dans [`edge_last`](edge_last.txt), décaler la reprise amène la cinquième fin au dernier front masqué. Trois nouveaux accords repoussent la prise de 1 120 cycles supplémentaires après réouverture. Le magasin affiche alors 1 024 mots avec seulement 22 entrées de suivi.
- **TX continu.** Le [maximum nominal](natural1.txt) intervient une période NET après l'accord d'une sonde déclenchée par le client lui-même. Il attend 47 cycles jusqu'à la fin NET, puis un cycle d'observation. Aucun essai continu ne nécessite une réouverture. Le maximum de 960 ns porte sur ces essais, sans garantie universelle.

## Portée des preuves

1. **Répétition au routeur.** Le [moniteur](recurrence.svh) ajouté au [routeur généré](prove.py) reconnaît un refus initial avec un crédit. Si l'éligibilité persiste, si les cycles masqués ne rendent aucun crédit et si chaque réouverture coïncide avec une fin et un unique accord ARP, le compteur reste à un et la demande attend toujours. L'induction couvre toute durée sous ce motif. Elle vérifie aussi la prise au front suivant une fin suffisamment précoce. Les 46 assertions et 16 témoins passent. L'[émetteur ARP](arp.svh) fournit sept mots de charge avec le marqueur de fin au septième transfert, même après attente. Six assertions, un témoin et deux contrôles négatifs sur les deux bancs. Le banc n'impose aucune suite infinie de demandes ou de pauses au top complet.
2. **Renouvellement maximal du stock.** Le [moniteur sur deux fenêtres](backlog.svh) reprend les [connexions P02](../p02-top-20261231/route.py) entre routeur, arbitres, files, émetteurs IP et FCS. Les charges aux coupures restent libres. Les 103 assertions passent par induction sur chaque profil, sans hypothèse SBY, et deux témoins sont atteints. Après un premier refus ouvert, le top compte au plus 27 engagements. Avant la troisième ouverture, une seule nouvelle ouverture peut en ajouter quatre sur le [profil IPv4 des amonts](../p02-length-20261231/sources.svh). Tant que la demande reste éligible et refusée, il y a donc **au plus 31 fins NET** sur les 32 767 fronts suivants, ou 32 si les sondes IPv6 sont permises.
3. **Pourquoi la répétition observée ne se transpose pas telle quelle à 25 MHz continus.** Deux fenêtres durent 655,36 µs. Sous les [hypothèses de service du magasin](../s01-service-20270101/README.md), les trames déjà commises sont vidées en 493,550 µs au plus, retour compris. Au plus 20 mots attendent entre la sortie FCS et le magasin dans `ef`, `word_tx_cross` et `fast_words` de capacités 2, 16 et 2. Même en imputant une fin par mot et en ignorant les abandons, il reste au plus **20 + 31 = 51 entrées** juste avant la troisième ouverture. Le maintien des 64 entrées observé sur `cold_repeat` est donc exclu avec ces horloges. Cette dernière déduction compose les preuves locales. Elle ne limite pas à 51 le nombre de mots en mémoire.

**S01 reste ouvert.** Le prochain contrôle doit suivre les mots encore à produire et les places rendues par le magasin lorsque les trames longues occupent les 1 024 mots avec peu de descripteurs. Une progression suffisante sous charge continue reste à démontrer. Pour l'instant, aucun besoin de modifier l'arbitrage n'est établi par les essais à fréquence nominale.

## Rejeu et lecture des traces

Dans ce répertoire, avec les deux Verilog locaux, Verilator, une chaîne C++, Python, SBY, Yosys et Z3, choisir un répertoire privé neuf.

```sh
bash run.sh "$COMPACT" "$SFD" "$WORK"
```

Le [pilote](run.sh) compare les événements de la campagne sur les deux profils et les résultats archivés. `FLOW` enregistre cycle NET, engagements avant le front, masque des accords, fin FCS, prise NTP et réservation. Le masque additionne sonde IPv4 (1), sonde IPv6 (2), contrôle IPv4 (4), contrôle IPv6 (8) et ARP (16). `STATE` donne cycle, mots cumulés, mots de la trame ouverte, occupation du magasin et nombre d'entrées de suivi. `RESUME` et `CONTINUOUS` sont en ns. Aucun envoi réseau, accès à la carte, lancement Vivado ou changement du RTL de production.
