# S01 · Service TX du profil scindé à 100 Mbit/s

**1er janvier 2027 · Les quatre classes disposent d’un délai fini de l’admission au dernier quartet du FCS sous le contrat numérique ci-dessous.** Pour une réponse NTP, le plafond est de **9,61283 ms** depuis la prise par le routeur. Le maximum mesuré sur 14 516 réponses par profil est de **411,986 µs**. La marge calculée avant chacune des deux frontières de seconde intercalaire atteint **6,007105 ms**.

## Domaine de validité

Branche `opt/limiter-timing`, base `5af99c3` avec modifications locales de la [réouverture ARP et ICMP](../s01-turn-20270101/README.md), placement de référence `floor39`. Les [empreintes des entrées](results.txt) identifient les Verilog compact et SFD. Les deux utilisent quatre amonts IPv4 en clair. Les clients du serveur sont IPv4 et IPv6, en clair et signés. Aucun changement de production ni accès à la carte pour ce lot.

- Horloges SYS, NET, SYNC, RX et TX continues à 100, 50, 25, 25 et 25 MHz. Synchronisation numérique nominale, reset initial commun, pas de réinitialisation en service. Les interruptions et sauts sont qualifiés séparément dans le [banc de reprise](../s01-resume-20270101/README.md).
- Contrats de [longueur et de conservation](../p02-length-20261231/README.md), files initialement dans un état atteignable, même pleines. Trames valides de 64 à 1 518 octets FCS inclus, en-têtes IP de 20 ou 40 octets, réception continue dans la trame, sans perte, purge, retrait, sous-alimentation ni blocage de l’écriture RX. Les offres persistent jusqu’au transfert. La résolution d’un voisin préalablement à la présentation d’une sonde dépend de l’extérieur.
- Les plafonds résultent d’inductions locales sur les modules générés et d’un calcul de composition des liaisons et des temps. Les observations MII contrôlent ce calcul sur un ensemble fini de scénarios. La couverture ne constitue pas une induction multihorloge globale ni un engagement de latence sur le réseau.

## Points de départ et plafonds

| [Intervalle calculé](bounds.csv), en ms | Fin NET | Commit SYS | Dernier quartet du FCS | Ancien budget FCS |
|---|---:|---:|---:|---:|
| ARP depuis l’accord Ethernet | 1,33466 | 1,51846 | **2,01201** | 3,01515 |
| ICMP depuis l’accord IP | 6,17434 | 6,35814 | **6,85169** | 8,05835 |
| UDP depuis la publication sur `utXr` | 8,92874 | 9,11254 | **9,60609** | 13,10155 |
| Sonde IPv4 depuis l’accord UDP | 17,85892 | 18,04272 | **18,53627** | 25,71211 |
| Sonde IPv4 depuis le mot 40 | 8,92888 | 9,11268 | **9,60623** | 13,10169 |
| Réponse depuis la prise serveur | 8,93548 | 9,11928 | **9,61283** | 13,10575 à 13,10825 |
| Réponse depuis le dernier mot valide de `rp` | 8,92888 | 9,11268 | **9,60623** | 13,10283 |

Le [calcul](budget.py) vérifie séparément les anciens plafonds jusqu’au commit, au SFD et au FCS pour les treize lignes applicables du [dimensionnement](../s01-service-20270101/bounds.csv). La ligne de sonde **amont signée** concernait une configuration différente. Les forfaits historiques de 8 192 cycles par source et 16 cycles par mot sont remplacés par des comptes de transferts et d’attentes. Ce résultat valide les budgets cumulés sans attribuer une valeur mesurée à chaque forfait historique.

## Avant l’admission

- **Serveur.** Les capacités des deux files de sortie du routeur sont établies par P02. Une prise précédente se termine côté routeur pendant la réservation, comme démontré ci-dessous. Une métadonnée maintenue peut attendre une période NET pour devenir visible, au plus 16 735 fronts NET de masque, puis moins de [146 fenêtres de 16 384 fronts](../s01-turn-20270101/README.md#effet-sur-la-borne-du-serveur) avant prise. Une prise pendant le masque termine l’attente plus tôt. Le plafond depuis l’écriture de la métadonnée jusqu’au FCS vaut donc 0,00002 + 0,33470 + 47,84128 + 9,61283 = **57,78883 ms**. Cette origine précède la prise et suit le traitement RX.
- **Sonde.** Si un précédent envoi du client possède encore l’arbitre UDP4 alors que le descripteur suivant est en tête, le [rang](poll.svh) `collect4 + uq4_left` vaut au plus 4 + 2. À chaque front encore bloqué, le collecteur prend un mot ou le relais en transfère un. Chacune de ces opérations diminue le rang. Une ancienne réponse serveur libère le relais avant la réouverture. Si le routeur prend une réponse pendant le masque, la [première réouverture](../s01-access-20270101/README.md#garantie-pour-la-sonde-ipv4) sert la sonde. Une fois les six fronts épuisés, compter un masque entier de 16 735 fronts couvre aussi une ouverture manquée. Depuis `cq4_rx_valid`, au plus **334,820 µs** avant accord et **18,87109 ms** jusqu’au FCS.
- **Contrôles.** Les [bornes de présentation](../s01-passage-20270101/README.md) couvrent le retour du masque après une ouverture, y compris si l’arbitre était occupé. Elles donnent au plus 3,61834 ms avant accord ARP et 8,85170 ms avant accord IP. En amont de `ic6r`, les [producteurs ICMPv6](../s01-mux-20270101/README.md) disposent de leurs propres bornes depuis la disponibilité de l’écho, la décision d’annonce de voisinage ou la validation d’une erreur.

## De l’accord à la publication UDP

Le [modèle SAT](path.py) conserve les deux sources, le routeur, les arbitres UDP, les deux émetteurs et les canaux du [montage P02](../p02-length-20261231/model.py). Sur chaque profil, les 172 prédicats passent à l’initialisation et sur une transition depuis tout état satisfaisant l’invariant. Les mémoires et les décisions d’entrée du serveur gardent les abstractions de P02. Les trois contrôles négatifs réfutent des invariants erronés au pas inductif. Ils ne constituent pas des traces de panne depuis le reset.

**Réponse.** La [conservation des engagements](../s01-turn-20270101/joins.py) impose à la prise l’absence de trame antérieure encore en attente de fin NET. Le magasin peut rester plein. Le [moniteur](reply.svh) suit chaque lancement propre jusqu’à la publication. Il cesse d’observer en cas de réouverture ou de nouvelle admission. La [preuve du routeur](../s01-turn-20270101/round.svh) exclut ces interruptions pendant les 352 premiers fronts, sauf si la trame a déjà fini. Une fin antérieure à sa publication est impossible à dette initiale nulle.

Le rang de collecte compte le délai du routeur, les mots restants, la pause de signature et le redémarrage. Pendant le relais, âge et coût totalisent au plus 333. À l’étape 4, la charge est arrivée au dernier mot du collecteur, le routeur et le relais sont libres. Les étapes 5 à 7 calculent la somme. L’étape 8 publie sur `utXr` au plus au front **+337**. Le second compteur établit directement **sept fronts** entre le transfert terminal sur `rp` et la publication. Le côté IP garantit la disponibilité de `utXr` même lorsque la sortie de données est bloquée.

**Sonde.** À l’accord, `uq4` était vide. Un seul prédécesseur peut encore occuper l’émetteur. Il reste au plus deux mots de collecte déjà disponibles, puis les trois étapes de somme et la publication. On compte huit fronts. En sortie, son descripteur est en attente ou a déjà obtenu IP, comme l’établit [la voie UDP](queue.svh). Dans le premier cas on compte le service complet depuis `ut4r`. Dans le second, le temps restant depuis l’accord IP est plus court. Quand la fin NET est passée, l’émetteur a nécessairement libéré les données. Un nouveau datagramme ne peut dépasser la sonde dans `uq4`.

Après libération, un front suffit au collecteur pour prendre l’en-tête. Les douze mots traversent chacun au plus trois interfaces, écriture du client, transfert du relais et lecture du collecteur. Si la collecte attend encore un mot, une de ces opérations est possible et exécutée à chaque front. Les prédicats de [progression du client](poll.svh) et les [bilans des files](../p02-length-20261231/link.svh) excluent une bulle sans mouvement. Les 64 fronts alloués couvrent 1 + 36 + 4 et les limites d’intervalle. La sonde paie ensuite son propre service UDP. Depuis l’écriture du onzième mot, contenant les octets 40 à 43, le suivi direct donne **sept fronts**, prédécesseur déjà éliminé.

## De la publication à la fin NET

Les [inductions de file](queues.py) renforcent les limites du [calcul de passage](../s01-passage-20270101/README.md#passage-du-nombre-de-sélections-au-temps). Un producteur qui attend la prise de son descripteur peut placer au plus deux mots de sa trame. Si le consommateur termine encore la précédente, seuls les mots après son marqueur terminal comptent pour la nouvelle. Deux mots ne terminent ni le préfixe IP ni le datagramme UDP. Ainsi `h` et `utXr` ont toujours au moins une place libre. Il reste au plus **trois** descripteurs dans `aXr` et `h` réunis par famille.

- À l’entrée IP, la demande UDP persiste et peut perdre une occasion avant de gagner la suivante, y compris avec un contrôle différé. Pour chacun des trois descripteurs initiaux, du concurrent et de la cible, on paie une publication puis trois sélections Ethernet. Deux sélections simultanées aux deux accords IP sont comptées en plus. D’où H = 22 jusqu’à la sélection de la cible. Depuis un accord IP déjà donné, H = 12 pour les trois positions restantes, cible comprise. Depuis l’accord ARP, H = 0.
- Avant la fin NET, les cinq positions Ethernet autorisent jusqu’à cinq sélections supplémentaires derrière la cible. On compte donc `h = H + 5` lancements. Les mots FCS et le travail MAC ne peuvent dépasser la cible. Ils concernent au plus H + 5 trames, dont cinq antérieures. Les transitions de préfixe peuvent concerner `h + 5` trames. Les autres plafonds sont `h + 2` publications d’en-têtes IP vers Ethernet, `h + 6` accords IP et `h + 8` publications UDP, les deux familles confondues.
- Le [bilan des fronts inoccupés](../s01-idle-20270101/README.md#du-blocage-au-travail-disponible) distingue les attentes de données des transitions d’en-tête. On conserve les 4 096 premiers fronts TX, puis on associe chaque front k inoccupé au front NET distinct `2k − 320`. La réception d’un écho initial est alors terminée. Chaque accord IP peut coûter 3 050 positions tardives et 370 absorptions de bourrage. On ajoute aussi le bourrage des deux contrôles initialement actifs. Pour ARP déjà sélectionné, aucun de ces coûts RX ne s’applique. ARP fournit chaque mot et un trou dû à une sélection ultérieure imposerait deux dettes Ethernet tant que la cible attend. L’[induction de fin](tail.svh) l’exclut hors purge et transitions déjà comptées. Si le FCS a pris le mot terminal, il progresse dès que sa sortie est disponible.
- La borne temporelle ajoute le travail MAC initial de 11 910 fronts TX, les 3 076 fronts par trame, les positions inoccupées, un front TX supplémentaire et le front NET initial. Depuis la fin NET, les [20 mots en transit](../s01-passage-20270101/README.md#passage-du-nombre-de-sélections-au-temps) coûtent au plus **183,800 µs**. Le [magasin](../store-20261231/budget.py) ajoute **493,550 µs** après commit. Les deux postes permettent un aval initialement plein.

## Confirmation, gardes et interruptions

**Expiration du client.** On ajoute encore 20 fronts TX et 100 + 90 ns pour la [résolution et la livraison](../s01-service-20270101/README.md#retour-de-confirmation-et-service-après-commit). Le total depuis le mot 40 vaut **9,60722 ms**. Le [compteur réel](group.py) exige plus de 524 288 impulsions observées avant expiration. Même une impulsion par front NET laisserait 10,48576 ms, soit 878,540 µs de marge. Au rythme TX nominal, le seuil est 20,97152 ms. Le [contrôle de groupe](group.svh) vérifie qu’une attente dans le groupe ferme `rate_open` et qu’une confirmation reconnue actualise toutes les dates concernées. L’utilisation comme T1 suppose une correspondance unique avec le nonce d’une association encore en attente. L’espacement après perte de confirmation, la désactivation et les changements de politique KoD relèvent de R02.

**Seconde intercalaire.** Les [deux gardes](../s01-calendar-20270101/README.md) inhibent les nouvelles réponses et marquent la fin encore ouverte. La persistance de l’abandon pendant le blocage reste dans les 172 prédicats. Le calcul IP autorise la concurrence des contrôles différés. Avec 3 840 ns réservées au préavis, le dernier mot valide dispose de 15 613 335 ns. Après soustraction des 9 606 230 ns jusqu’au FCS, il reste **6 007 105 ns** avant chacune des deux frontières. Le maintien après changement d’époque NET dure au moins 1 020 ns.

**Reprise.** Un arrêt arbitraire de TX exclut un plafond de temps écoulé. La [campagne sur les deux tops](../s01-resume-20270101/README.md) compte les fronts actifs, les retours arrière, les retraits après commit, les confirmations et la première demande fraîche. La borne de 12 339 fronts à la reprise couvre le préfixe déjà commis. Les trames admises ultérieurement ont leurs propres échéances. La réaction du PHY aux préfixes écourtés reste ouverte dans S02.

## Mesures et contrôles croisés

Les [maxima par catégorie](maxima.csv) et les [cas les plus longs](longest.csv) proviennent de 139 scénarios par profil. Les 109 618 trames de chaque profil comprennent les [95 088 contrôles](../s01-passage-20270101/README.md), 14 516 réponses et [14 sondes](polls.csv). Les événements observés concordent entre les deux profils. Le magasin est plein à la prise de 12 180 réponses et lors de dix accords de sonde. Les maxima de colonnes distinctes peuvent provenir de trames différentes.

- Les réponses atteignent le commit en 21,820 µs au plus depuis leur prise. La plus lente atteint le dernier quartet du FCS en **411,986 µs**, en IPv6 signé. Les sondes attendent jusqu’à 8,360 µs avant accord UDP4 et jusqu’à 407,953 µs de l’accord au FCS.
- Le [banc de quatre sondes simultanées](burst/README.md) avance les quatre échéances en simulation. Parmi les 48 accords supplémentaires par profil, 22 rencontrent un prédécesseur dans l’émetteur, dont six avec le magasin plein. Les maxima sont **440,724 µs** de l’accord au FCS et **423,160 µs** du mot 40 à la confirmation. Les 48 confirmations correspondent à la bonne association.
- Dans les [16 scénarios de garde avec contrôles différés](../s01-calendar-20270101/mixed/README.md), les 88 réponses signées engagées et valides finissent au moins **15,228127 ms** avant la frontière. Les huit abandons ne produisent ni trame ni confirmation. Les 64 demandes inhibées et les 32 réponses à la réouverture sont comptées séparément.
- Dans les [664 essais de reprise](../s01-resume-20270101/README.md), le vidage des trames déjà commises prend au plus 6 727 fronts TX actifs. Les 160 préfixes écourtés restent un point de qualification physique pour S02.

## Vérification et rejeu

Les [résultats locaux](results.txt) couvrent les 172 prédicats SAT de chaque profil, les 36 et 40 assertions des files IPv4 et IPv6, la [sortie Ethernet](tail.py), le [compteur et le groupe des sondes](group.py), les témoins et les contrôles négatifs. Pour les files IPv6, deux recherches exploratoires de témoins ont atteint la limite de 180 s chacune. Avec le [guidage](guide.svh), les deux témoins sont atteints aux pas 10 et 23. Le datagramme abstrait d’un mot exerce les transferts locaux. Ce guidage intervient uniquement dans la recherche de témoins et le contrôle négatif IPv6. L’induction des files en est indépendante.

Depuis la racine, fournir les deux Verilog privés identifiés dans `results.txt` et un chemin de travail inexistant. Utiliser Python, Verilator et sa chaîne de compilation, OpenSSL, Yosys, SBY et Z3. Conserver les sources générées et les traces dans un répertoire privé.

```bash
D=docs/reports/s01-ntp-20270101
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden:${PYTHONPATH:-}"
bash "$D/verify.sh" "$COMPACT" "$SFD" "$WORK"
```

Le [script](verify.sh) lance les vérifications locales, recalcule les plafonds et exécute le [banc](run.sh). L’[analyse](measure.py) compare les événements puis le script vérifie les quatre CSV à l’octet près. Pour le dernier contrôle, le quatrième argument désignait les traces du banc déjà exécuté sur les mêmes entrées. Les campagnes complémentaires de sondes simultanées, ICMPv6, calendrier et reprise ont leurs propres commandes dans les rapports liés.
