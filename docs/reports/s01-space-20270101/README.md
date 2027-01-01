# S01 · Retour de place du magasin TX au FCS

**1er janvier 2027 · Dans le cas à 22 entrées, la file de sortie du FCS est pleine pendant 21,28 des 22,40 µs d'attente après réouverture, soit 95 %.** Les trois trames concurrentes avancent au rythme des lectures du MAC. Une fois la dernière fin acceptée, le routeur prend la réponse NTP au front NET suivant. La saturation initiale a été provoquée en suspendant TX. Cette durée ne caractérise pas le fonctionnement nominal.

## Les 1 120 cycles de la deuxième réouverture

Dans [`edge_last`](../s01-top-20270101/edge_last.txt), les cinq engagements précédents sont soldés au front 58 483. Au front 58 484, le routeur est éligible, le compteur est nul et trois producteurs obtiennent un accord, ARP et les deux contrôles IP. Le magasin contient 1 024 mots, dont quatre en attente de commit. Les 22 entrées de suivi laissent encore 42 places. Les [55 transferts](edge.csv) reconstituent le délai depuis ce front.

| Fin NET | Mots de la trame | Retour du dernier crédit nécessaire | Transfert au FCS |
|---:|---:|---:|---:|
| 58 819 | 16 | 6,60 µs | 6,70 µs |
| 59 155 | 16 | 13,32 µs | 13,42 µs |
| 59 603 | 23 | 22,28 µs | 22,38 µs |

À chaque place rendue dans SYS, le magasin accepte un mot 10 ns plus tard. Il redevient plein 55 fois. Le signal `ef_tx_ready` remonte systématiquement 100 ns après le retour de place pour ce déphasage. Sur les 1 120 fronts avant la prise au cycle 59 604, il est bas 1 064 fois. Il reste 55 transferts et un front disponible sans transfert avant le mot 54. Le compteur de suivi n'impose aucune attente supplémentaire sur cet intervalle. Le front de prise se situe 20 ns après la dernière fin.

Ces observations expliquent le délai de cette réouverture. Le délai mesuré part d'un refus de prise de la réponse, bien avant son propre commit. Il ne faut pas l'ajouter au délai de la même réponse entre T3 et le SFD sans vérifier les points de mesure.

## Ce qui est prouvé localement

Le [pilote SBY](prove.py) contrôle la correspondance des modules compact et SFD avant de vérifier le modèle commun. Les [résultats](results.txt) comptent 60 assertions sur le magasin et 17 sur la traversée, invariants réutilisés compris. Les deux inductions passent à profondeur 2. Les activations des deux horloges de chaque banc sont libres, y compris les fronts simultanés. Le reset est commun.

- Le [magasin](space.svh) reprend les [tickets P02](../p02-retire-20261231/retire.svh), la mémoire de 1 024 mots et les pointeurs modulo 2 048. Le contrat suppose un flux correctement formé de 16 à 380 mots FCS compris, un préfixe ouvert de 379 mots au plus et aucune sous-alimentation du MAC, comme dans le [banc de continuité](../p02-wire-20261231/README.md). Une annulation terminale peut revenir au dernier commit. La somme du préfixe ouvert, des mots commis non lus et des lectures en cours de retour donne l'occupation SYS. **À pleine capacité, au moins 645 places peuvent donc revenir sans aucune nouvelle fin de trame en entrée.**
- Si un mot commis appartient à la première des `r` trames restantes, la distance jusqu'au dernier commit vaut au moins `1 + 16 × (r − 1)` mots. Chaque trame suivante est entière. Avec 64 entrées de suivi et une fin valide non annulée à écrire, les 63 trames suivantes occupent au moins 1 008 mots, et le préfixe ouvert au moins 15. Il reste au plus un mot pour la première trame ou un retour en vol. Si la lecture de cette trame continue, le mot de tête est son dernier. Si le magasin a déjà une place, la lecture est terminée et seule la résolution reste à attendre.
- La [traversée de 16 mots](bridge.svh) prolonge la [preuve des pointeurs Gray](../store-20261231/cross.svh). Lorsque la file paraît pleine, son rang compte au plus deux fronts SYS de visibilité, un front SYS de lecture et deux fronts NET de retour. Le rang décroît à chaque front utile. Seule la lecture, au rang 3, peut attendre la file aval `fast_words`. Six témoins couvrent les cinq rangs et le retour à zéro.
- Deux contrôles négatifs échouent comme prévu. Décompter la lecture malgré le blocage aval viole le rang au pas 18. Autoriser une fin après un seul mot de préfixe viole la longueur minimale au pas 3. Ces modifications restent dans les bancs temporaires.

## Délais sous horloges continues

Le [lot sur les longueurs variables](../s01-mixed-20270101/README.md) resserre le plafond de 645 retours à 276,460 µs en tenant compte du chevauchement des confirmations et du travail du MAC. Le tableau ci-dessous conserve le calcul initial.

Les durées suivantes résultent d'une composition manuelle des inductions, du [budget du magasin](../store-20261231/README.md) et de la [disponibilité des confirmations](../s01-service-20270101/README.md). Elles supposent SYS/NET/TX à 100/50/25 MHz, sans reset ni pause, sans erreur de format et avec le modèle numérique de synchronisation. Elles comptent des retours **cumulés**. Une nouvelle écriture peut reprendre la place immédiatement.

| Événement depuis le constat de saturation | Plafond calculé | Maximum simulé après reprise |
|---|---:|---:|
| Première place rendue dans SYS | 4,660 µs | 1,900 µs |
| 16 places rendues | 14,820 µs | 6,700 µs |
| 380 places rendues | 189,260 µs | 159,980 µs |
| 645 places rendues | 316,900 µs | 271,980 µs |
| Acceptation d'un mot bloqué à l'entrée du magasin | 8,990 µs | 1,910 µs |
| Retour de disponibilité de la file `ef` pleine | 9,110 µs | 1,900 µs |

Le [calcul](measure.py) accorde 270 ns à la publication du dernier commit, 88 fronts TX à l'aval déjà occupé, 20 à une confirmation antérieure et un à la lecture. Le retour de pointeur prend les trois fronts SYS strictement suivants, au plus 30 ns. Les lectures déjà en cours de retour ne demandent que cette dernière étape. Pour `k > 1`, on ajoute huit fronts TX par mot et 43 + 20 par trame. On retient `1 + plafond(k / 16)` trames pour couvrir aussi une première trame entamée.

Pour une fin bloquée par les 64 entrées, on réserve encore 88 + 20 fronts TX après la première lecture pour le SFD et la résolution, puis un front SYS pour accepter le mot. Le blocage côté NET ajoute au plus quatre fronts SYS et quatre NET. Cela couvre les trois fronts SYS du rang et la libération de `fast_words`, puis les deux fronts NET du rang, la sortie de `ef` et le constat de disponibilité. Cette dernière borne concerne une file pleine. Elle ne force aucun producteur à présenter un mot.

## Peut-on remplir à nouveau les 1 024 mots ?

Dans l'état observé au front 58 484, au moins 1 020 mots sont commis ou en cours de retour. Le nombre de trames commises non lues est borné par les 22 entrées, puisqu'une trame en cours garde son ticket sans sous-alimentation. En prenant même 23 forfaits de trame, **828 places reviennent en 327,580 µs au plus**, avant la prochaine ouverture à 327,680 µs. La mesure donne 298,280 µs. Les nouvelles écritures ne peuvent dépasser ce préfixe.

Si la demande restait éligible et refusée pendant toute cette fenêtre, la [réservation](../s01-top-20270101/backlog.svh) interdirait tout nouvel accord après le premier front. Avec zéro engagement antérieur, il reste au plus 20 mots entre FCS et magasin, 16 pour [ARP](../s01-top-20270101/arp.svh) et deux fois 380 pour les contrôles. Même en imputant 24 mots de plus pour une [sonde IPv4](../p02-length-20261231/README.md) de 94 octets avec en-têtes et FCS, le total atteint 820. Il resterait donc au moins **32 places** avec les trois accords observés, ou **8** avec les quatre. Cette déduction suppose que les producteurs respectent ces tailles et le décompte des engagements. Dans la trace réelle, la prise intervient bien avant cette échéance et autorise ensuite de nouveaux accords.

L'[analyse par ouverture](open.csv) applique le même calcul aux 62 observations après reprise, déphasages compris. Elle facture 380 mots par engagement antérieur encore ouvert, un seul mot si sa fin passe au front observé. Les autres écritures possibles sont bornées par les accords de ce front et les 20 places en transit. La colonne `guaranteed_free` est une borne inférieure à l'ouverture suivante **si le refus persiste**. Un zéro indique que le calcul ne conclut pas.

| Observations | Entrées de suivi | Situation au front ouvert | Écritures possibles au plus | Retours garantis | Places libres garanties |
|---:|---:|---|---:|---:|---:|
| 43 | 21 | Deux engagements, aucun nouvel accord | 780 | 828 | 48 |
| 1 | 22 | Trois accords, compteur nul | 796 | 828 | 32 |
| 1 | 22 | Trois accords et une fin simultanée | 797 | 828 | 31 |
| 2 | 64 | ARP et une fin simultanée | 37 | 645 | 608 |
| 15 | 64 | Un engagement et quatre nouveaux accords | 1 200 | 645 | 0 |

**S01 reste ouvert.** Dans 47 observations sur 62, le magasin ne pourrait plus être plein à l'ouverture suivante sous ces hypothèses. Cela inclut le cycle 60 988 avec deux engagements antérieurs. Les 15 observations restantes correspondent toutes au masque 29 (ARP, deux contrôles et sonde IPv4). Le [complément au masque 29](../s01-tail-20270101/README.md) traite ces 15 cas avec les longueurs réelles et le rythme des derniers mots RX. Il garantit 778 retours pour au plus 777 écritures sous les hypothèses de cette campagne. Même si le magasin a de la place, le routeur peut encore attendre une fin au dernier front masqué. La preuve de progression générale doit aussi couvrir les ouvertures où le magasin n'est pas plein.

## Rejeu

Le [moniteur](watch.svh) complète le [banc MII du top](../s01-top-20270101/top.sv). Le [rejeu](replay.py) conserve les 146 cas sans arrêts périodiques, dont 101 sans aucune suspension et 45 avec préremplissage. Dans 138 cas, une échéance amont est avancée en simulation. Les [tableaux par scénario](cases.csv) et [par ouverture à magasin plein](open.csv) indiquent les temps en ns. Les cases vides signalent l'absence de saturation. Les intervalles de blocage en cours à la reprise sont comptés à partir de celle-ci.

Par profil, le contrôle retrouve 214 145 mots, 42 961 passages à plein après reprise et 62 observations à plein sur un front ouvert éligible. Il vérifie chaque adresse et chaque instant de retour, y compris les fronts simultanés. Il relève 8 640 cycles SYS bloqués uniquement par le suivi. Aucune saturation dans les 101 essais sans pause. Les deux profils produisent les mêmes événements. Les mesures de ce lot portent sur les clients en clair.

Depuis ce répertoire avec les outils des [résultats](results.txt), une chaîne C++, Python et un répertoire privé neuf, exécuter le [pilote](run.sh).

```sh
bash run.sh "$COMPACT" "$SFD" "$WORK"
```

Le pilote compare les trois tableaux archivés. Aucun accès à la carte, au réseau ou à l'UART. Aucun changement de RTL, de TxHDL ni de placement.
