# S01 · Accès des concurrents entre deux réservations NTP

**Suite du diagnostic.** La [correction des trois arbitres](../s01-turn-20270101/README.md) reprend les 59 scénarios de ce rapport et mesure son coût sur le profil SFD. Les résultats ci-dessous décrivent la référence avant correction.

**1er janvier 2027 · Une réouverture peut tomber systématiquement pendant que l’arbitre visé termine la réponse précédente.** La sonde IPv4 en tête de file bénéficie d’une garantie locale. Pour ARP et ICMPv6, le contrôle d’arbitrage admet une boucle sans accord. ICMPv4 manque aussi une ouverture dans le top. S01 reste ouvert.

## Attente avant accord

Le délai part du premier front NET où le descripteur est présenté à l’arbitre. Il s’arrête au transfert sur ce port. La production en amont et le service après accord sont exclus. Les chiffres ci-dessous sont les maxima observés dans les [59 scénarios](cases.csv) par profil.

| Descripteur | Arbitre | Attente | Prises serveur pendant cette attente | Conclusion |
|---|---|---:|---:|---|
| Sonde IPv4 | UDP4 | 8,12 µs | 1 | Au plus une prise serveur sous les hypothèses ci-dessous |
| ARP | Ethernet | 4 748,36 µs | 385 | Une ouverture manquée par période de 616 fronts |
| Écho ICMPv4 | IP4 | 16,02 µs | 1 | Première ouverture manquée, deuxième accordée |
| Écho ICMPv6 | IP6 | 4 746,92 µs | 385 | Une ouverture manquée par période de 616 fronts |

Les deux échos sont suivis à la sortie du producteur, après le multiplexage des contrôles pour IPv6. Les 770 annonces de voisinage qui précèdent les essais chargés passent aussi par ce port. Leur service ne garantit pas une borne pour chaque producteur derrière ce multiplexage.

### Pourquoi la rotation ne suffit pas

Les [arbitres](../retry-20261231/arbiter.svh) tournent lorsqu’un en-tête peut passer. Le [routeur](../tx-admission-20261230/proof/route.svh) limite le masquage continu à 16 735 fronts NET. Il ne vérifie pas qu’un concurrent a effectivement pu participer avant de réarmer le masque. Exemple sous réponses IPv6 signées de 134 octets avec magasin TX plein, horloges continues et un seul des deux contrôles en attente.

| Front NET relatif | Observation sur le top |
|---:|---|
| 0 | Le routeur prend une réponse pendant le vidage, sans engagement restant. |
| 1 à 352 | La préparation masque les concurrents. |
| 353 | Seul front ouvert. La réponse suivante attend, un engagement reste et l’arbitre du contrôle est encore occupé. |
| 354 | Le compteur de vidage vaut 16 383. Le nouveau masque empêche l’accord lorsque l’arbitre se libère. |
| 615 | La fin au FCS retire l’engagement. |
| 616 | Nouvelle prise sous masque. Les mêmes conditions se reproduisent. |

La période de 616 fronts NET vaut 12,32 µs. Elle correspond à 134 octets plus 8 de préambule et SFD et 12 d’intervalle à 100 Mbit/s. Une réponse de 114 octets donne aussi une boucle pour ARP, de 536 fronts, en IPv6 clair ou IPv4 signé. En IPv4 clair, les essais passent dès la première réouverture.

| Requêtes IPv6 signées après l’insertion | Attente ARP | Attente ICMPv6 | Périodes identiques consécutives pour chaque contrôle |
|---:|---:|---:|---:|
| 16 | 214,60 µs | 213,16 µs | 16 |
| 96 | 1 200,20 µs | 1 198,76 µs | 96 |
| 384 | 4 748,36 µs | 4 746,92 µs | 384 |

Les 288 requêtes ajoutées entre les deux dernières lignes coûtent exactement 288 × 12,32 µs. Sans préremplissage, sur les mêmes séries de 96, ARP et ICMPv6 passent au front de présentation. Dans le transitoire IPv4 signé, insérer l’écho après 27 demandes au lieu de 50 fait manquer une ouverture. Il obtient l’accord 801 fronts après son arrivée. Aucune boucle fermée n’a été observée pour cet écho.

Le [miroir](projection.py) instancie les six modules générés du routeur et des arbitres UDP, IP et Ethernet. Il conserve les signaux de commande, les bits de fin, la famille et les longueurs utiles. Il met à zéro les autres données et compare les 29 registres et toutes les sorties de commande au top à chaque front. L’[analyse](analyze.py) compare les vecteurs complets de commande, y compris les entrées, à chaque front entre prises et exige le retour au même état. Elle vérifie aussi le front ouvert, l’occupation de l’arbitre, le réarmement et la fin. La répétition de ces entrées reproduit indéfiniment le refus dans ces six automates déterministes.

**Limite de la démonstration.** La fermeture porte sur ces automates. Les pointeurs du magasin, les producteurs, les minuteurs et l’état du PHY sont extérieurs au miroir. La répétition infinie de toutes les entrées dans le top complet reste à établir ou à exclure. Les séries simulées finissent toutes par se vider. Les comptes de fronts démasqués manqués dans le CSV incluent la fin de série où plusieurs fronts ouverts peuvent se suivre avant que l’arbitre se libère.

## Garantie pour la sonde IPv4

On reprend le [profil du serveur](../s01-source-20270101/README.md), quatre amonts IPv4 en clair, trames valides sans purge ni troncature, horloges continues et suivi des engagements actif. On suppose le descripteur de sonde maintenu sur `cq4_rx_valid` jusqu’à l’accord. Le raisonnement compose les invariants suivants.

1. Une prise serveur exige zéro engagement et aucun accord concurrent. Dans la [conservation P02](../p02-top-20261231/route.svh), les termes du compte sont positifs ou nuls. À zéro, les en-têtes sont absents et la [dette Ethernet](../s01-source-20270101/ethernet.svh) n’autorise aucune voie sélectionnée hors purge. L’[induction IPv4](empty.svh) donne alors les deux arbitres libres et UDP au repos. Le prédicat `ok_poll_dry` des [preuves UDP](poll.svh) utilise la conservation des mots pour exclure un reliquat dans les deux files de données.
2. Sur un tel chemin, si le masque est déjà levé, la sonde passe et exclut une prise simultanée. Si la prise survient sous masque ou si la sonde arrive ensuite, la préparation ne laisse entrer aucun autre concurrent. Une réponse IPv6 laisse la voie UDP4 libre. Pour IPv4, le moniteur suit le descripteur, son transfert vers UDP et la collecte jusqu’au dernier mot accepté par l’arbitre.
3. En cours de transfert, `age + cost ≤ 333`. Le coût additionne le délai du routeur, les mots restants, une pause éventuelle de 120 fronts pour la signature, les redémarrages et le transfert final. L’âge commence à 1 et croît à chaque front jusqu’à libération. Le coût reste au moins égal à 1. Au front +333 au plus tard, l’arbitre UDP4 est donc libre si la préparation continue. La réouverture normale est à +353. En cas de fin anticipée, la dette retombe à zéro et le premier point s’applique de nouveau.
4. La sonde encore présentée est donc servie à la première réouverture après la prise. **Deux prises serveur successives ne peuvent pas encadrer une sonde restée sans accord pendant les deux prises.** Depuis une prise déjà observée avec cette offre, le délai est au plus de 353 fronts, soit 7,06 µs. Une sonde arrivée pendant le vidage peut attendre avant cette prise, d’où les 8,12 µs mesurées.

Cette composition est faite par lecture des contrats et par inductions locales. Elle laisse à borner le délai avant la première prise ou la libération d’une voie précédemment occupée, puis la collecte de la sonde et son service jusqu’au fil. La disponibilité du voisin ARP avant présentation de la sonde est une condition distincte.

## Vérification et rejeu

Les [résultats](results.txt) incluent une preuve du routeur commun, les quatre arbitres UDP et IP par profil avec leurs témoins et contrôles négatifs, l’induction IPv4 et ses quatre témoins par profil, puis deux vérifications SAT de 121 prédicats chacune. La première tentative d’induction autorisait un délai résiduel au repos. L’invariant `!route_delay || route_st` est désormais démontré en même temps que la borne. La disponibilité des données UDP est vérifiée dans le modèle SAT qui conserve les longueurs et les files, car le modèle IPv4 seul abstrait les données.

Le [banc](cases.py) alimente uniquement les entrées MII simulées des tops compact et SFD de `floor39`. Phase TX de 8 ns, sans pause. Il utilise les trames de test du dépôt, un apprentissage de passerelle, zéro ou 770 sollicitations de voisin, puis 50 requêtes NTP avant insertion sauf pour le transitoire à 27. Les 12 essais de sonde avancent une échéance du client. Deux autres séries laissent expirer le vrai minuteur après 590 000 symboles de repos ajoutés. Dans ces deux cas, la sonde apparaît à 31 250 835 ns et passe à 31 252 315 ns, en 1,48 µs. ARP et ICMPv6 attendent respectivement 1 886,92 et 1 885,48 µs et les deux séries présentent encore 72 périodes identiques consécutives.

Les événements sont identiques sur les deux profils, avec **12 692 prises serveur et 45 922 trames MAC par profil**. Le [moniteur](monitor.svh) vérifie la persistance des offres, les accords, la voie vide, la saturation RX et les fins MAC avec le [banc commun](../s01-top-20270101/top.sv). La comparaison porte sur les événements enregistrés et les comptes de longueurs MAC. Elle ne valide ni le contenu cryptographique de chaque réponse ni la précision de T3. Le CSV donne les temps absolus en ns et les intervalles en fronts NET de 20 ns. `free_missed` compte les fronts ouverts avec arbitre libre et place aval où l’offre attend encore. `full_net` couvre toute la simulation.

Depuis ce répertoire, avec Python, OpenSSL, une chaîne C++ et les outils indiqués dans les résultats, choisir un chemin privé neuf pour les sorties.

```sh
bash run.sh "$COMPACT" "$SFD" "$WORK"
```

Le [pilote](run.sh) compare les événements puis le CSV de référence. Les Verilog de travail restent privés. Aucun accès à la carte, au réseau ou à l’UART, aucune modification du RTL de production ou de TxHDL, aucune exécution Vivado.

**Suite S01.** Évaluer une ouverture qui reste acquise à une offre en attente jusqu’à une véritable occasion de transfert. Vérifier de nouveau la borne du serveur, les gardes et T3 avant toute adoption. La durée du masque seule ne constitue pas un critère d’équité.
