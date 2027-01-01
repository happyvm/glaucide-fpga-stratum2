# R02 · Actualisation et décision de routage

Le [pilote](prove.py) vérifie séparément le producteur ICMPv6 et le client. Il reprend aussi la garde des sollicitations en reliant les deux modules par leur canal de commande. Les [résultats](results.txt) proviennent des deux Verilog générés. Les inductions ne contiennent pas de directive `assume`.

| Modèle | Assertions | Profondeur | Périmètre |
|---|---:|---:|---|
| ICMPv6 commun | 106 | 3 | Résolution, transferts d’actualisation, temporisation au SFD |
| Client par profil | 28 | 3 | Décision de routage, intentions et fin de sondage |
| Garde du client par profil | 13 | 3 | Prochain saut partagé et disponibilité des commandes |
| Client relié à ICMPv6 par profil | 32 | 2 | Espacement des commandes et des départs confirmés par voisin |

## Création et actualisation

Pour le profil client à amonts IPv6, le pilote fixe `DAD_TRANSMITS=0`. Les adresses locales proviennent de la configuration générée. Le [moniteur ICMPv6](producer.svh) prolonge le [contrôle de départ](../../confirmed/formal/check.svh). Il suit la transaction de résolution uniquement si le canal transporte une commande autorisant la création. Une simple actualisation préserve la résolution en cours. Une annonce sans option peut donc mettre à jour le rôle d’une entrée existante même pendant une nouvelle recherche de la même cible, sans terminer cette recherche.

Le contrôle démarre au verdict ICMP. Il vérifie la source de l’adresse, la MAC, les indicateurs transmis, la distinction NS ou NA et le maintien sous blocage. La [preuve du cache](../formal/README.md) commence au port de réception de ces commandes. Les [simulations MII](../mii/README.md) vérifient les échanges entre les deux blocs et les trames.

## Rôle du voisin et cadence

Le [moniteur du client](client.svh) recalcule si la route de la destination choisie nécessite un routeur. Il vérifie le bit R dans la réponse du cache, la MAC et la disponibilité d’une destination directe. Pour une destination distante, une MAC d’hôte reste insuffisante. Une fois la réponse de résolution reçue et le délai d’écriture écoulé, une consultation qui indique encore un hôte retire cette tentative. L’état de vérification est propre à chaque intention. L’annulation, le changement d’époque et une nouvelle commande sont pris en compte. Le contrôle ne pose pas de borne sur l’arrivée d’une réponse ou le prochain sondage.

La [garde par voisin](../../guard/formal/README.md) est rejouée avec le client, le canal et le producteur actuels. La configuration de routage reste fixe, les réponses du cache et le retour SFD sont des entrées du modèle. Cinq témoins du compact sont atteints et les quatre altérations prévues sont détectées. Les lignes `FAIL expected` concernent ces copies de contrôle.

Le [rejeu](../README.md#rejeu-local) utilise SBY, Yosys et Z3.
