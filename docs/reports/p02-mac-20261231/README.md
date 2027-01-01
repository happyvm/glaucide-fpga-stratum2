# P02 · De la sortie UDP au MAC

**31 décembre 2026.** Les trois arbitres conservent la source sélectionnée jusqu’au dernier mot accepté. Les émetteurs IP préservent les 14 ou 19 mots du datagramme UDP, y compris le marqueur d’abandon. Les contrôles locaux du magasin, de la capture et du MAC passent. Le [rejeu sur 40 phases TX](mii.csv) retrouve les 6 800 trames complètes et leurs 6 800 confirmations dans les fenêtres de mesure. Le [lot suivant](../p02-retire-20261231/README.md) établit le lien entre retrait et publication.

**La confirmation interne peut précéder la fin du FCS.** Une confirmation indique le succès du traitement du SFD dans le magasin. Sur ce banc, le transfert de la confirmation côté SYS précède de 40 à 429 ns l’échantillon du dernier quartet. Le cas de reset tardif coupe volontairement la trame à cet endroit. Les résultats après reprise sont comptés séparément de cette interruption.

## Garanties par interface

Branche `opt/limiter-timing`, base `5af99c3` avec les changements locaux de la [qualification de référence](../slices-20261231/tx-depth/density/qualification/README.md). Les [résultats](results.txt) identifient le Verilog compact puis le Verilog SFD fourni à la synthèse de `floor39`. Le [contrôle des modules](verify.py) compare 16 définitions utilisées par les preuves locales, après retrait des seuls ports et de l’instance d’observation SFD. Le banc MII utilise le profil instrumenté. Les contrôles portent sur le RTL généré avant placement.

| Frontière | Propriété utilisée et provenance | Vérification |
|---|---|---|
| `ut4r/ut4p`, `ut6r/ut6p` | Le [lot NTP vers UDP](../p02-length-20261231/README.md) fournit 56 ou 76 octets en mots pleins, `last` sur le mot terminal et `err` uniquement sur ce mot. | Les [codecs](../store-20261231/channels.py) sont vérifiés dans leur domaine de représentation. La [FIFO à deux places](fifo.svh) conserve les 38 bits de chaque mot accepté, même si une fin et un début se croisent. |
| Arbitres IP et Ethernet | Un observateur mémorise le port dont l’en-tête est accepté. La réservation masque le port de contrôle pour une nouvelle admission. | Le [moniteur commun](arb.svh) compare le descripteur entier, chaque mot et les acquittements au port retenu. Une attente ou un changement de réservation ne change pas la source. Une fin libère le port, y compris en erreur. La quatrième voie Ethernet est libre en preuve locale et inactive dans le top. |
| Émetteurs IP | Sur un descripteur UDP de la taille retenue, les trois hypothèses de forme ci-dessus s’appliquent aux mots consommés. Le trajet depuis UDP s’appuie sur la conservation FIFO et l’exclusivité de l’arbitre. | [Insertion IP](ip.svh) de 5 ou 10 mots, adresse MAC et EtherType, image de l’en-tête puis restitution intégrale de la charge. Le champ de somme IPv4 utilise le résultat du circuit en preuve et un calcul indépendant en simulation. Le [banc général](../retry-20261231/ip.py) traite aussi la troncature et le vidage. |
| Ethernet vers SYS | La charge IP fait 76 ou 96 octets en IPv4, 96 ou 116 en IPv6. Elle tient dans la limite Ethernet. | [Préfixe, limite et FCS](../store-20261231/ethernet.py), [comptage des fins](../p02-top-20261231/README.md) et [passage NET vers SYS](../store-20261231/cross.py). La valeur du CRC complet est comparée aux broches simulées. |
| Validation et retrait | Les mots du magasin ont des octets valides contigus. La fin est explicite. Une erreur terminale provoque un retour à la dernière frontière validée. | [Magasin](../store-20261231/store.py), [continuité](../store-20261231/continuity.py), [vidage](../store-20261231/drain.py) et [retour](../store-20261231/feedback.py). Les propriétés de progression demandent des fronts utiles et un consommateur disponible. |
| Confirmation | Une position arbitraire parmi 64 suit toutes ses réutilisations. Le modèle autorise le reset SYS et les attentes du consommateur. | La [preuve de file](ring.svh) vérifie pointeurs, occupation, écriture sur commit, lecture de la bonne tête et maintien des 140 bits jusqu’à la prise. La [capture et la fin MII](../tx-expiry-20261230/store/README.md) et le [retour vers NET](../xleave-20261230/return/prove.py) ont été rejoués séparément. |

Le [pilote formel](formal.py) vérifie 87 assertions par induction à profondeur 2 et atteint 21 objectifs de couverture. Les arbitres et la FIFO n’ont aucune hypothèse de trafic. Le [banc de file](ring.py) ajoute 11 assertions par induction à profondeur 3 et 4 témoins. Sauf reset, il impose que succès et échec soient exclusifs et qu’un retrait trouve une tête préchargée sans confirmation précédente en attente.

Les premiers pilotes historiques X02 ne correspondent plus à ce RTL. Le banc de fin laissait `mute` sans pilote. Le banc de capture appliquait 258 unités de correction au lieu de 86 et son diagnostic de témoin demandait Yices, absent localement. Le [pilote adapté à l’expiration](../tx-expiry-20261230/store/replay.py) utilise la connexion de masquage et la correction courantes. Les deux inductions de fin passent et ABC PDR valide les 30 assertions de capture. Les cinq témoins de capture sont atteints.

## Rejeu MII

Le [banc](mac.sv) assemble les [instances générées](bench.py) depuis les sorties UDP, avec deux sources de contrôle IP et une entrée concurrente côté ARP. Chaque source propose huit trames. Les [vecteurs synthétiques](packets.py) représentent les formats et les longueurs au niveau transport. Les champs de signature sont des données de test. L’authentification est hors du banc. Les entrées sont locales au simulateur.

Le [comparateur](replay.py) suit les identifiants de destination dans l’ordre des accords, les fins Ethernet, les validations et les retours arrière. Il reconstruit les octets à partir des quartets MII et compare le préambule, le SFD, les en-têtes, la charge, le bourrage et le FCS recalculé. Il contrôle l’intervalle entre trames, le rôle, l’indice, le cookie et l’horodatage corrigé du SFD. Le consommateur SYS prend les confirmations un cycle sur 23. Sept traces altérées sont rejetées.

| Cas sur 40 phases de 0 à 39 ns | Admissions | Retours arrière | Expirations après commit | Trames complètes | Confirmations |
|---|---:|---:|---:|---:|---:|
| Comparaison T3 désactivée | 1 600 | 160 | 0 | 1 440 | 1 440 |
| Comparaison T3 active, cible centrée | 1 600 | 160 | 0 | 1 440 | 1 440 |
| T3 volontairement hors fenêtre | 1 600 | 160 | 400 | 1 040 | 1 040 |
| Reprise après reset suivant un commit | 1 600 | 160 | 0 | 1 440 | 1 440 |
| Reprise après reset pendant le FCS | 1 600 | 160 | 0 | 1 440 | 1 440 |
| **Total** | **8 000** | **800** | **400** | **6 800** | **6 800** |

Les 7 200 commits des fenêtres mesurées comprennent les 400 réponses périmées. Toutes les expirations observées laissent apparaître 18 quartets, soit le préambule, le SFD et un octet. Aucune ne produit de confirmation. Les cibles classiques sont centrées sur une exécution de calibration à phase nulle, exclue du tableau. Ce contrôle exerce la décision d’expiration sans mesurer la précision de T3.

Pour les deux reprises, les compteurs du tableau commencent après le dernier reset. Avant celui-ci, le premier essai impose un commit sans sortie MII. Le second attend le transfert d’une confirmation NTP alors que `TX_EN` est haut. Dans les 40 essais, le préfixe correspond à la trame attendue et le reset interrompt ses un ou deux derniers quartets. Aucune confirmation supplémentaire n’est observée après la reprise. La mesure SYS diffère du [point d’observation NET de X02](../xleave-20261230/README.md#continuité-de-la-fin-de-trame).

## Limites de la composition

- La capture prouve l’exclusion des résultats et l’absence de seconde confirmation en attente. Le banc de file ouvre les signaux de résultat et la valeur de capture. Les [preuves de publication et de retrait](../p02-retire-20261231/README.md) vérifient ensuite les deux hypothèses de ce banc et le retour aux entrées NTP après reset commun.
- L’ordre et les données ont des garanties locales. La comparaison intégrale des octets jusqu’au FCS, l’association de la capture au contenu effectivement émis et la reprise avec reset tardif sont contrôlées sur les scénarios décrits. Les [preuves du lot MII](../p02-wire-20261231/README.md) étendent ces contrôles au profil numérique, sous les conditions de progression et de reset indiquées.
- Les trois horloges simulées fonctionnent à 100/50/25 MHz avec un reset commun. Ni les effets analogiques des traversées, ni le PHY réel, ni les bornes de service sous concurrence perpétuelle ne sont qualifiés par ce rejeu.

## Reproduction locale

Depuis la racine du dépôt, utiliser les deux fichiers `arty_top.v` identifiés dans [results.txt](results.txt), avec Python, Yosys 0.66, SymbiYosys 0.72, ABC, Z3 4.13.3 et Icarus Verilog 13.0. Le [pilote](run.sh) regroupe les commandes exécutées localement. Conserver les sorties et les traces dans un répertoire privé neuf.

```bash
umask 077
work=$(mktemp -d)
bash docs/reports/p02-mac-20261231/run.sh "$compact" "$sfd" "$work/replay"
```
