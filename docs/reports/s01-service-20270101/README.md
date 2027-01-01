# S01 · Délais TX sous concurrence

**1er janvier 2027, S01 ouvert.** La disponibilité du canal de confirmation est établie aux fréquences nominales. Pour le serveur, on sait désormais combien de fins de trame suffisent pour garantir une prise malgré des réouvertures répétées. La garantie de ce débit minimal par les producteurs et le chemin complet reste ouverte.

La [campagne locale](results.txt) porte sur les deux Verilog de la [qualification de floor39](../slices-20261231/tx-depth/density/qualification/README.md), base Git `5af99c3` avec modifications locales. Les empreintes identifient les entrées exactes. Le profil scindé utilise SYS à 100 MHz, NET à 50 MHz et MII TX à 25 MHz. Les preuves numériques supposent un reset commun au départ et aucun reset en cours de service. Les 16 modules comparés sont identiques hors observation SFD. Aucun essai physique.

## Quand une réponse peut-elle être prise ?

Le premier front considéré est celui où le routeur est libre, la métadonnée valide, la destination prête et le masque levé. Si la demande est refusée, on compte les engagements **après** ce front, admissions simultanées et fin concurrente comprises. Il y en a [au plus 27](../p02-top-20261231/README.md). La demande doit rester éligible. Une perte de disponibilité interrompt la garantie.

La [preuve par induction](window.py) s’applique à des fenêtres de 16 384 fronts NET. Le premier front est ouvert. Sur les 16 383 suivants, le routeur bloque les nouveaux concurrents tant qu’il attend. Pour que le dernier front puisse voir une file vide, compter les fins `finished` des fronts 1 à 16 382. Ce sont les **derniers mots à la sortie du calcul FCS côté NET**, abandons compris. Le dernier quartet physique est plus tardif.

| Admissions concurrentes possibles par ouverture | Condition suffisante par fenêtre encore en attente | Fenêtres au plus | Délai du premier front ouvert à la prise |
|---|---|---:|---:|
| 4, quatre amonts IPv4 et aucune sonde IPv6 | Vider les engagements ou en terminer 5 | 23 | 376 831 cycles, soit 7,53662 ms |
| 5, les deux voies de sondes autorisées | Vider les engagements ou en terminer 6 | 22 | 360 447 cycles, soit 7,20894 ms |

Le [profil client](../p02-length-20261231/sources.svh) exclut les sondes IPv6. Les quatre sources concurrentes sont donc une sonde IPv4, les deux voies de contrôle IP et ARP. La deuxième ligne exige davantage de service. Sa durée plus courte vient de cette exigence.

Avec au plus M nouvelles prises, terminer M + 1 trames ramène le stock maximal de 27 à 26 à l’ouverture suivante, puis à 25, etc. La dernière fenêtre commence avec au plus M + 1 trames. Le délai vaut (27 − M) × 16 384 − 1. Le [moniteur](window.svh) vérifie cette décroissance sans imposer de rythme aux fins. Il signale explicitement la sortie du contrat si une fenêtre manque de fins. Les deux inductions couvrent chacune 47 assertions, dont les 38 du routeur, et 17 témoins. Deux altérations du suivi sont rejetées.

Le [rejeu du routeur isolé](deadline.svh) atteint les deux échéances exactes. Avec seulement M fins pour M nouveaux accords à chaque ouverture et une trame résiduelle, trois fenêtres ramènent au même état d’attente. Ce scénario abstrait ne démontre aucune famine réalisable dans le top. Le nouveau critère tolère des fins groupées. L’[ancienne règle](../qualification-20261231/README.md) appliquée à 27 engagements demanderait une fin tous les 606 cycles NET, soit 12,12 µs, même pendant une longue trame.

La [réservation continue](../tx-admission-20261230/proof/README.md) dure au plus 334,70 µs. Une seule réouverture peut coïncider avec un aval occupé. Pour une sonde ou un contrôle, la [deuxième occasion éligible](../retry-20261231/README.md) suffit à l’arbitre UDP ou IP. À l’[arbitre Ethernet](../offline-20261231/README.md), deux concurrents au plus passent devant une demande continûment éligible. Les durées entre ces occasions restent à borner pour les sources masquées.

## Retour de confirmation et service après commit

Le [moniteur du magasin](spacing.svh) ajoute huit assertions à la [preuve de résolution](../store-20261231/feedback.svh). Après acceptation d’une confirmation en SYS, la prochaine mise en attente exige au moins **20 fronts TX strictement suivants**. Deux fronts acquittent, un lance, un observe au plus tôt le SFD, puis seize résolvent. Les horloges peuvent s’arrêter indépendamment dans ce lemme. Le banc libère le choix du premier mot, de la fin et de l’annulation, et reprend l’absence d’underrun du [banc de vidage](../store-20261231/drain.svh). L’induction à profondeur 2 passe, six témoins sont atteints et exiger un front supplémentaire à l’armement échoue.

La [preuve du canal réel](../p02-retire-20261231/delivery.sv), rejouée avec ses 15 assertions, donne le retour de disponibilité après un front SYS, trois NET puis trois SYS, soit 100 ns au plus. À phase libre, le vingtième front TX strictement suivant survient après plus de 19 périodes, soit plus de 760 ns. Le canal est donc disponible à chaque nouvelle demande. Cette composition décharge l’hypothèse de disponibilité du [lot 26](../store-20261231/budget.py) pour les horloges nominales, hors perturbation CDC. La consommation côté NTP intervient dans les 90 ns suivant la remise SYS. La confirmation interne peut précéder la fin du FCS.

Le magasin plein coûte au plus **493,550 µs** du commit au dernier quartet du FCS si la trame sort complète, ou au vidage interne si elle est masquée. Pour une trame complète de L octets FCS inclus, la borne au dernier quartet du SFD vaut 493 550 − 80 × L ns. Elle donne 486,030 µs pour IPv4 clair, 484,430 µs pour IPv4 signé ou IPv6 clair, 482,830 µs pour IPv6 signé. La borne suppose des trames correctement formées et des horloges continues. Une pause TX arbitraire interdit un plafond en temps réel.

## Budgets conditionnels de bout en bout

Le [calcul](bounds.py) reprend le [dimensionnement à files pleines](../tx-guard-20261230/bound/README.md). Par prudence il impute le passage entier au délai avant commit, puis ajoute à nouveau le magasin plein après commit. Cette double facturation donne une marge conservatrice. Les maxima concernent les trames valides. Une annulation peut finir par un retour arrière ou un retrait.

| Départ du calcul | Jusqu’au commit | Jusqu’au SFD | Jusqu’au FCS |
|---|---:|---:|---:|
| ARP, accord Ethernet | 2,52160 ms | 3,01003 ms | 3,01515 ms |
| Contrôle IPv4 ou IPv6, accord IP | 7,56480 ms | 8,05323 ms | 8,05835 ms |
| Sonde IPv4 claire, accord UDP avec un prédécesseur possible | 25,21856 ms | 25,70459 ms | 25,71211 ms |
| Même sonde, dès le transfert du mot 40 | 12,60814 ms | 13,09417 ms | 13,10169 ms |
| Réponse IPv4 claire, prise du routeur | 12,61220 ms | 13,09823 ms | 13,10575 ms |
| Réponse IPv6 signée, prise du routeur | 12,61470 ms | 13,09753 ms | 13,10825 ms |

Les [autres combinaisons](bounds.csv) utilisent les mêmes contrats. L’attente avant prise est distincte. La borne serveur avec quatre sources concurrentes et réponse signée atteint donc 7,53662 + 13,10825 = **20,64487 ms** du premier front éligible ouvert au FCS, si les deux contrats tiennent.

- Un passage compte 2 664 mots et 95 forfaits avec 128 fronts TX supplémentaires par trame. Le travail NET compte 128 cycles fixes, 16 par mot sur 1 640 mots et quatre attentes de source de 8 192 cycles. Total de 2,52160 ms. Les limites de source, de purge et de travail interne demandent encore une preuve dans le top.
- ARP a déjà obtenu Ethernet. Pour un contrôle entré dans `aXr`, on compte l’émetteur actif et les deux places du canal, cible incluse. Dès la publication UDP, les [trois prises IP concurrentes](../retry-20261231/passages.svh), la trame active et la cible donnent cinq passages. Le masque ne retire aucun accord déjà donné et laisse passer la voie UDP vers IP.
- Lors de l’accord UDP d’une sonde, le prédécesseur peut encore occuper le collecteur ou l’émetteur UDP. Deux mots tiennent dans `uyX` et le prédécesseur comporte au moins douze mots. Il a donc déjà commencé sa collecte. On réserve deux fois cinq passages, plus 64 cycles NET par collecte pour les fins résiduelles et le flux clair local. Ce forfait suppose les sources et files locales disponibles dès la libération de l’émetteur. Au mot 40, la [preuve de collecte](../retry-20261231/README.md) ramène le préfixe à sept cycles et élimine le prédécesseur. Le budget depuis l’accord seul ne démontre donc pas la tenue d’une échéance de 20,97152 ms.
- Pour une réponse, la [prise du routeur](../tx-admission-20261230/balance/README.md) suppose la voie UDP libérée, sans purge résiduelle, et le débit du serveur incluant les 120 cycles de signature. On réserve 192 cycles de délai puis 18 ou 143 cycles jusqu’à la publication. Le blocage du magasin est facturé ensuite dans les cinq passages.

## Deux fenêtres de seconde intercalaire

La dernière décision protégée est le transfert du dernier mot valide du serveur sur `rp`. La [garde](../../../rtl/src/sync_state.rs) inhibe les nouvelles réponses et force un abandon si ce mot est encore en attente. Depuis ce transfert on compte 64 cycles NET résiduels, cinq passages et 493,550 µs, soit **13,10283 ms jusqu’au FCS**. Les deux fenêtres ont le même calcul.

| Frontière UTC | Minimum physique à +501 ppm | Préavis alloué | Marge conditionnelle |
|---|---:|---:|---:|
| LI 2, entrée dans 23 h 59 min 59 s | 15,617175 ms | 3,840 µs | 2,510505 ms |
| LI 1, entrée à minuit | 15,617175 ms | 3,840 µs | 2,510505 ms |

Le préavis de 96 cycles de discipline reste une hypothèse. Il faut vérifier la propagation réelle et séparément le maintien de 31 cycles après frontière. Un arrêt MII ou un saut imprévu peut consommer la marge avant le FCS.

## Rejeu sous concurrence et reprise

Le [banc](trial.py) reprend les connexions générées [depuis les sorties UDP, les deux voies de contrôle et ARP](../p02-mac-20261231/bench.py) jusqu’au MII. Cinq sources présentent chacune huit demandes, dont quatre trames Ethernet de 1 518 octets au total. Le masque synthétique dure 16 735 fronts NET d’affilée. La source de confirmation voit le canal disponible. Une pause TX de 120 µs, soit 3 000 périodes, commence avant le premier départ. SYS et NET continuent et le magasin doit être plein à la reprise. La seconde série ajoute un saut de +1 s sur le temps SYS entre le commit de la réponse 17 et la publication de la 34.

Les cibles classiques sont centrées sur une calibration séparée à phase zéro. Les réponses postérieures au saut utilisent la nouvelle époque. Ce montage vérifie le transport et les retraits. Il ne valide ni le choix de T3 dans le serveur ni le calendrier. Les sources de contrôle injectent des messages synthétiques à l’interface IP. Le routeur et les producteurs amont sont hors de ce banc.

| [40 phases par série](phases.csv) | Admissions | Retours arrière | Commits | Masquées entièrement | Préfixes seuls | FCS complets | Confirmations |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pause | 1 600 | 160 | 1 440 | 40 | 0 | 1 400 | 1 400 |
| Pause et saut | 1 600 | 160 | 1 440 | 40 | 40 | 1 360 | 1 360 |

Le [contrôle](check.py) rapproche chaque demande des accords IP et Ethernet, du commit ou retour arrière et du résultat interne. Il compare les quartets, les FCS recalculés, les cookies et les dates confirmées. La réponse 32, engagée pendant la pause, reste invisible. Dans la seconde série, le retrait de la réponse 17 laisse le préambule, le SFD et un octet sur MII, soit **18 quartets**. Aucune des deux réponses retirées ne produit de confirmation. La réponse 34 qui suit sort complète. Le banc ne relève ni doublon, ni perte inexpliquée, ni underrun. Le contrôle rejette aussi treize traces dont on a supprimé un événement, une catégorie à la fois.

| [Maxima observés](classes.csv) en µs | Offre → admission, pause incluse | Admission → commit ou abandon | Admission → SFD | Admission → fin FCS |
|---|---:|---:|---:|---:|
| ARP | 362,180 | 13,925 | 366,974 | 372,094 |
| Contrôle IPv4 | 210,080 | 70,935 | 385,334 | 408,460 |
| Contrôle IPv6 | 90,300 | 193,975 | 410,060 | 531,500 |
| Sonde IPv4 | 0 | 29,065 | 367,714 | 375,234 |
| Réponse IPv4 | 0 | 203,255 | 533,100 | 542,220 |
| Réponse IPv6 | 0 | 213,505 | 388,014 | 397,134 |

Dans ce tableau, l’admission UDP est la publication sur `utXr`, après la collecte. Le zéro vient de la disponibilité de ce canal dans ces essais. Les contrôles entrent à l’accord IP et ARP à l’accord Ethernet. Les trois dernières colonnes retirent seulement la partie de la pause comprise dans chaque intervalle. Les maxima peuvent concerner des trames distinctes. Le SFD et le FCS correspondent au front montant du dernier quartet, observé 20 ns plus tard au front descendant.

Sur toutes les trames complètes, le maximum hors pause atteint **363,449 µs** du commit au SFD et **370,009 µs** du commit au dernier quartet du FCS. Le délai maximal de l’admission au FCS atteint **644,490 µs** pause incluse. Toute la série finit en au plus **19 040 fronts TX actifs** depuis la reprise, arrivées ultérieures incluses. Cette mesure sur 40 demandes est distincte du budget d’un préfixe déjà commis.

## Ce qui reste à établir

1. Vérifier sur le top que les fenêtres ont suffisamment de fins NET ou que les réouvertures réelles ajoutent moins de travail. Suivre ensemble `pending`, les cinq attributions et `finished`. Vérifier aussi les occasions réellement utilisables par les sondes, les contrôles et ARP.
2. Justifier les budgets de source et de transfert, en particulier un écho en attente de fin RX, le prédécesseur d’une sonde et une purge résiduelle. Contrôler le préavis des deux gardes jusqu’au serveur.
3. Relier les scénarios au routeur et aux vrais producteurs. Couvrir les pauses pendant une émission, les deux sens de saut et la reprise avec une borne en fronts actifs indépendante du jeu de données.

## Rejeu hors carte

Depuis ce dossier, avec les deux Verilog locaux, Python, SBY, Yosys, Z3 et Icarus dans l’environnement, utiliser un répertoire de travail neuf. Le [pilote](run.sh) compare les trois CSV après les preuves et les simulations. Les copies de circuits et traces restent dans le répertoire privé.

```sh
bash run.sh "$COMPACT" "$SFD" "$WORK"
```
