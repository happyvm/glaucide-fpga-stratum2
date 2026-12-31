# S02 · Association de T3 à la confirmation TX

Sur le magasin MII v9, **la cible de 65 bits, le cookie de 76 bits et la référence de cadence de 18 bits restent associés à la même trame**. En mode classique, la comparaison accepte les écarts de −429 à +429 unités NTP incluses entre T3 et le SFD interne compensé. Elle refuse les deux valeurs adjacentes, y compris au changement d’ère. Les profils compact `ba3dc917`, complet `967d5ee7` et sans signature `bbfa95e7` ont un module de magasin identique, vérifié par le [pilote](run.py).

## De la trame à la file

Le [moniteur de capture](capture.svh) recompte les mots acceptés depuis l’adresse Ethernet de destination. Aux positions fixes du format local sans option, il vérifie le type Ethernet IPv4 ou IPv6, le protocole UDP, le port source 123, le mode 4 et un stratum non nul. Il recompose indépendamment T2 et T3, y compris les deux demi-mots qu’ils partagent dans un même mot Ethernet. Le marqueur classique vient du bit 0 des données du dernier mot avec `keep=1100`. L’association de ce marqueur en amont du magasin fait l’objet des [essais de mode](../mode/README.md).

| Famille | Mots de T2 | Mots de T3 | Dernier mot avec FCS, clair | Dernier mot avec FCS, signé |
|---|---|---|---:|---:|
| IPv4 | 18 à 20 | 20 à 22 | 23 | 28 |
| IPv6 | 23 à 25 | 25 à 27 | 28 | 33 |

La numérotation commence à zéro. Le compteur indépendant sature à 34, celui du RTL à 29. Les deux ont déjà dépassé le dernier mot de T3 à ce stade. Une fin en erreur déclenche `rewind` sans validation. Le moniteur ne suppose aucune valeur particulière des mots en entrée pour les assertions.

**Limite de format.** Le dernier mot doit suivre les trois fragments de T3. Le magasin ne rejette pas lui-même toute troncature sans `err`. Un témoin artificiel fait suivre une trame IPv4 abandonnée d’une réponse marquée trop courte, acceptée sans erreur. Le T3 reconstitué garde les 16 bits bas `0xbeef` de la trame précédente. Les formats du tableau respectent la condition de longueur. Cette trace locale ne démontre aucun moyen de produire une telle troncature depuis une requête réseau.

Le [moniteur de file](queue.svh) suit une case symbolique parmi 64, les deux pointeurs modulo 128, l’occupation et la frontière du préfixe périmé. Il conserve les trois mémoires réelles et la classe de réponse. Il vérifie l’adresse et les données de chaque écriture, le refus à pleine capacité, la lecture simultanée de l’ancienne valeur et les retraits concurrents. Le reset efface les pointeurs et les registres de tête. Les mémoires conservent leurs valeurs.

La tête est exploitable **après un front SYS sans reset ni retrait sur une file déjà non vide**. Un SFD artificiel dès le cycle suivant une insertion à vide peut encore voir l’ancienne cible. Le [rejeu des franchissements](../cross/run.sh) traite la disponibilité de la tête, le retour vers TX et la résolution. La preuve locale de file laisse libres les notifications SYS, la saturation du magasin de données, la classification, le cookie, la borne basse et les deux comparaisons. Hors reset, elle suppose des fins exclusives, une file non vide lors du retrait et une tête présente sans lancement préalable lors du SFD.

## Décision et retrait

Le [contrôle arithmétique](accuracy.svh) laisse libres les 64 bits de T3 et du temps SYS. Les opérations sur les dates NTP se font modulo 2⁶⁴. Les 64 bits bas de la cible contiennent `T3 − 343`. Le bit 64 sélectionne le mode classique. Le RTL accepte un écart non signé de 0 à 858 depuis cette borne basse. Le moniteur compare directement `(temps SYS − 86) − T3` aux deux limites signées. Les témoins franchissent zéro dans les deux sens et couvrent aussi l’écart d’une demi-ère. L’unité vaut 2⁻³² seconde. Les seuils de 429 et 430 correspondent à environ 99,88 et 100,12 ns. La preuve porte sur la date interne calculée, sans mesurer le biais physique.

Pour une réponse sans marqueur classique, la voie de secours emploie la dérive signée sur 18 bits depuis le premier mot. Elle accepte 8 et rejette 9 cycles de retard. La quarantaine peut faire expirer une réponse dans les deux modes avant lancement. Une fois le SFD enregistré, le rejet reste figé jusqu’au retrait. Le [moniteur du détecteur](watchdog.svh) vérifie la détection après huit échantillons sans transition et les 400 fronts de récupération.

Le [moniteur de retrait](retirement.svh) part des notifications synchronisées, sous exclusivité des fins et attente de l’acquittement précédent. `bad_e` retire et acquitte sans produire de confirmation. `ok_e` mémorise le cookie et la capture du SFD, même si ce SFD coïncide avec la fin. La confirmation attend la disponibilité de la sortie et ne peut être livrée deux fois.

## Résultats et rejeu

| Contrôle SYS | Assertions par induction | Témoins libres | Témoins dirigés |
|---|---:|---:|---:|
| Capture T2 et T3 | 19 | 0 | 7 |
| File et expiration | 27 | 17 | 3 |
| Arithmétique et choix du mode | 14 | 11 | 0 |
| Acquittement et confirmation | 8 | 5 | 0 |
| Détection d’interruption | 5 | 3 | 2 |
| **Total** | **73** | **36** | **12** |

Le [banc Icarus](rotate.sv) fait trois tours de file avec 192 validations, 96 confirmations, 96 rejets, neuf abandons et un blocage à pleine capacité. Les en-têtes sont synthétiques. Le banc force les notifications SYS, la cadence et la disponibilité de la mémoire de données pour pouvoir remplir les 64 cases. Il vérifie le choix du rejet avant d’injecter la notification de fin correspondante. Il ne valide ni le FCS ni l’authentification.

Les [résultats](results.txt) incluent les 48 témoins et 24 mutations détectées avec contre-exemple. Ces mutations ciblent notamment l’ordre des cases, le marqueur de mode, la conversion de T3, le seuil, le choix du secours et la publication d’une confirmation sur échec. Le pilote réutilise [l’extracteur du magasin](../../tx-expiry-20261230/store/proof.py). Yosys et Z3 vérifient l’initialisation et l’induction à profondeur 4, sauf pour la comparaison à profondeur 2 et le détecteur à profondeur 10. Les contraintes de séquence des témoins dirigés restent en dehors des assertions par induction.

Depuis la racine du dépôt, avec Yosys 0.66, Z3 4.13.3 et Icarus 13.0 dans le `PATH`, exécuter en série les commandes suivantes.

```sh
d=docs/reports/tx-accuracy-20261230/queue
v=out/tx-accuracy-20261230/v9
w=out/tx-accuracy-20261230/queue
mkdir -p "$w"
python3 -B "$d/run.py" "$v/rtl/arty_top.v" "$w/replay" \
  --same "$v/full/arty_top.v" --same "$v/plain/arty_top.v" \
  --mutations > "$w/results.txt" && diff -u "$d/results.txt" "$w/results.txt"
```
