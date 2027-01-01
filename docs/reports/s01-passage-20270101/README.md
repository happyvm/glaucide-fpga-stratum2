# S01 · De la présentation d’un contrôle au dernier quartet du FCS

**1er janvier 2027 · Les trois ports de contrôle ont une borne en temps sous les hypothèses du profil nominal.** Sur 139 scénarios par profil, l’attente maximale avant accord atteint **30,860 µs**. Le maximum jusqu’au dernier quartet du FCS atteint **517,146 µs**, sur une autre trame. Les délais démarrent au premier front NET où le descripteur est visible en tête de file. Le temps de production en amont du multiplexeur ICMPv6 reste à traiter.

## Mesures sur les deux tops

Le [moniteur passif](watch.svh) suit les choix des arbitres IP et Ethernet sur le Verilog compact et SFD du [lot précédent](../s01-turn-20270101/README.md). Les [139 essais](cases.csv) comprennent 75 séries de charge simulée et 64 séries avec le serveur synchronisé. Les deux profils donnent les mêmes événements sur **109 618 trames chacun**. Les 95 088 contrôles comprennent 139 ARP de démarrage, 94 710 annonces de voisinage et [239 réponses ARP ou échos ciblés](paths.csv).

| [Maxima indépendants](maxima.csv) en µs | Nombre | Présentation → accord | Première ouverture → accord | Accord → fin FCS | Présentation → fin FCS |
|---|---:|---:|---:|---:|---:|
| ARP hors démarrage | 81 | 26,200 | 8,160 | 408,886 | 423,726 |
| Écho IPv4 | 77 | 30,820 | 0,040 | 513,406 | 517,146 |
| Écho IPv6 | 81 | 30,860 | 1,520 | 496,246 | 509,066 |
| Annonce IPv6 | 94 710 | 12,840 | 0,760 | 413,486 | 424,966 |

- Dans `signed6-many-p1`, trame 826, l’écho IPv6 attend 29,340 µs la première ouverture puis 1,520 µs son accord. La réservation explique 95 % des 30,860 µs.
- Dans `signed4-large-p1`, trame 820, l’écho IPv4 de 1 518 octets attend 3,740 µs l’accord IP, puis 1,160 µs l’accord Ethernet. Il faut encore 142,680 µs pour remettre le dernier mot FCS dans NET, 7,880 µs pour le commit, 240,246 µs jusqu’au SFD et 121,440 µs jusqu’au dernier quartet. Le délai après commit représente **70 %** des 517,146 µs.

L’[analyse](measure.py) reprend les vérifications des réponses NTP, des confirmations, des longueurs et des CRC. Elle fait avancer deux files de descripteurs de l’accord IP à la sélection Ethernet, en conservant les positions UDP. Elle associe ensuite dans l’ordre chaque sélection à une fin NET, un commit et une trame MII complète. Elle vérifie la famille et le protocole décodés, les comptes de mots et les plafonds de dépassement. Le dernier quartet de la trame se situe à `SFD + 80 × longueur` ns, FCS inclus. Le SFD désigne son quartet haut sur les broches simulées.

## Contrat et bornes calculées

On reprend le [contrat des producteurs](../s01-source-20270101/README.md) et celui du [magasin](../store-20261231/README.md). Horloges SYS/NET/RX/TX continues à 100/50/25/25 MHz, MII à 100 Mbit/s, retour des confirmations disponible, quatre amonts IPv4, trames de 64 à 1 518 octets et longueurs IP exactes sans options ni extensions. Réception continue dans chaque trame, sans perte ni débordement. Pas de reset en service, de purge, de saut, de retrait, de masquage de trame ou d’interruption de l’émission. L’offre reste valide jusqu’à son accord. Les files peuvent être pleines au départ.

Une occasion de transfert exige un arbitre au repos avec de la place en sortie. La plus longue suite de fronts **sans occasion**, y compris en l’absence de demande, mesure 140,220 µs en IPv4, 140,340 µs en IPv6 et 140,300 µs sur Ethernet. Les [plafonds calculés](bounds.csv) sont respectivement de **6,86436 ms** pour chaque port IP et **2,45732 ms** pour Ethernet. Ajouter une période NET de 20 ns pour la distance de front à front entre deux occasions.

| Intervalle majoré en ms | ARP | ICMPv4 ou ICMPv6 |
|---|---:|---:|
| Première ouverture → accord | 3,28364 | 8,51700 |
| Présentation → accord | 3,61834 | 8,85170 |
| Présentation → fin NET | 4,99554 | 11,33066 |
| Présentation → commit | 5,17934 | 11,51446 |
| Présentation → dernier quartet FCS | **5,67289** | **12,00801** |
| Accord → dernier quartet FCS, calcul séparé | 4,51189 | 8,91893 |

L’accord est la prise de `h0` pour ARP, de `ie4r` ou `ic6r` pour les contrôles IP. Ces majorations composent des inductions locales et un décompte analytique conservateur. L’association entre les modules et les délais RX repose sur les contrats cités. Il n’y a pas d’induction temporelle globale du top. Le calcul peut facturer plusieurs fois les mêmes trames et attribuer à chaque nouveau descripteur IP une attente RX maximale.

## Nombre de sélections Ethernet

Le [pilote SBY](prove.py) contrôle les connexions des deux tops et compare les modèles extraits. Les [quatre inductions](results.txt) couvrent 87 assertions, invariants hérités compris. Les neuf témoins sont atteints et les quatre contrôles négatifs sont rejetés. Le guidage IPv6 sert aux témoins et au contrôle négatif uniquement.

1. La [rotation](rotation.svh) admet au plus deux dépassements pendant une offre éligible continue sur chacune des trois voies. Le câblage vérifié relie la quatrième à un producteur inactif. La [réouverture maintenue](../s01-turn-20270101/turn.svh) conserve l’éligibilité d’ARP et des contrôles IP. La première ouverture coûte au plus 16 735 fronts NET, soit 334,700 µs. L’accord IP intervient au plus à la deuxième occasion.
2. Pour chaque [famille IP](lane.svh), la somme des occupations de `aXr` et de la file Ethernet `h` vaut au plus quatre. Elle augmente à l’accord IP et diminue à la sélection Ethernet. Sans occasion IP, ou si cette somme est positive, la voie est déjà sélectionnée, présente un en-tête ou en publie un au front courant. Dans le premier cas aucune autre sélection n’est possible. Dans le deuxième, trois sélections suffisent, cible comprise. Dans le dernier, on paie une sélection concurrente de plus pour le front de publication.
3. En l’absence d’occasion IP, les quatre positions initiales permettent donc au plus 16 sélections Ethernet. Avant l’accord IP visé, compter quatre positions initiales plus un concurrent et les deux fronts d’accord IP, soit au plus 22 sélections. Jusqu’à la sélection de la cible elle-même, compter six positions et deux fronts, soit 26. Après l’accord IP, un nouveau calcul peut repartir avec seulement quatre positions jusqu’à la cible. Les descripteurs ultérieurs ne la dépassent pas dans sa famille.
4. Le [compteur Ethernet](../tx-admission-20261230/tails/tails.svh) borne à quatre les en-têtes en attente du dernier mot d’entrée FCS. Le [séquenceur terminal](terminal.svh) ajoute une seule position jusqu’à `finished`. Une fois la cible sélectionnée, au plus cinq nouvelles sélections peuvent donc entrer avant sa fin NET, front simultané inclus. Le plafond depuis l’ouverture jusqu’à cette fin vaut 8 sélections pour ARP et 31 pour ICMP.

## Passage du nombre de sélections au temps

Le [calcul rejouable](budget.py) considère un intervalle sans l’événement recherché. Pour H nouvelles sélections Ethernet, au plus F = H + 5 trames alimentent le FCS en comptant les positions initiales. Les deux files `h` autorisent au plus B = H + 4 publications. Les deux files `aXr` permettent A = B + 4 accords IP et les deux files de requêtes UDP permettent U = A + 4 publications UDP. Chaque fois, on facture les deux places de chaque famille.

- **Fronts TX occupés.** Le [stock aval initial](../s01-mixed-20270101/README.md#bilan-de-travail-sur-plusieurs-fenêtres) coûte au plus 11 910 fronts, puis chaque trame coûte au plus 3 076 fronts, préambule et IFG compris.
- **Fronts TX inoccupés.** On ajoute d’emblée les 4 096 premiers fronts TX au plafond. Ensuite, le front TX k désigne le front NET `2k − 320`, sans retour à zéro. Le décalage vaut entre 6,400 et 6,440 µs pour toute phase. Par le [lemme de disponibilité](../s01-idle-20270101/README.md#du-blocage-au-travail-disponible), la sortie FCS était prête à ce front NET. Les positions sont distinctes et espacées de deux fronts.
- **Travail visible à ces positions.** Les [causes de vide](../s01-source-20270101/README.md#attribution-des-cycles-sans-émission) permettent de payer 380 mots, une transition terminale et une prise de préfixe par trame. Chaque sélection peut expliquer le front courant et les deux suivants. Sans dette Ethernet ni fin en cours, il faut une sélection, une publication B ou un accord A en attendant la cible. Pour une absence de charge utile sur la voie sélectionnée, ajouter séparément B + A + U aux reculs fixes des trois lancements.
- **Données RX tardives.** L’écho est déjà en réception à son accord IP. Une absence liée à la RAM RX peut remonter à 121 600 + 220 ns après cet accord, avec au plus sept fronts NET de recul depuis la position FCS. Les positions retenues commencent à l’indice 7 872, trop tard pour les accords antérieurs à l’intervalle. Pour chaque nouvel accord, les indices de même parité donnent au plus 3 050 positions. Ajouter 370 mots potentiels de bourrage absorbé par IP par accord et pour chacun des deux contrôles initialement actifs. Cette marge couvre aussi les contrôles qui n’attendent aucun écho.

Un front TX de plus que la somme des deux budgets rend l’absence de progression impossible. Après `finished`, la file `ef`, la traversée et `fast_words` contiennent ensemble au plus 2 + 16 + 2 mots, fin comprise. Pour chaque mot, on réserve [8,990 µs au magasin](../s01-space-20270101/README.md) et 200 ns pour la progression à vide entre files. Ces 200 ns couvrent deux fronts NET d’observation et de transfert, trois fronts SYS de visibilité et lecture, un transfert SYS aval et les 120 ns du retour de disponibilité si les files sont pleines, soit 40 + 30 + 10 + 120 ns. On obtient **183,800 µs** jusqu’au commit, puis [493,550 µs](../store-20261231/budget.py) jusqu’au dernier quartet.

## Rejeu et suite

Depuis la racine, fournir les deux Verilog privés du lot de réouverture et un nouveau dossier de travail. Aucun accès à la carte, aucun changement de RTL ni nouveau placement.

```sh
umask 077
export PYTHONDONTWRITEBYTECODE=1
D=docs/reports/s01-passage-20270101
mkdir "$WORK"
python3 "$D/prove.py" "$COMPACT" "$SFD" "$WORK/formal"
python3 "$D/budget.py" | diff - "$D/bounds.csv"
bash "$D/run.sh" "$COMPACT" "$SFD" "$WORK/sim"
python3 "$D/measure.py" "$WORK/sim" "$WORK"
for table in cases paths maxima; do cmp "$WORK/$table.csv" "$D/$table.csv"; done
```

S01 reste ouvert. Vérifier la progression de chaque source avant `ic6r`, suivre la sonde amont et les réponses serveur jusqu’au FCS, puis réévaluer les deux gardes de seconde intercalaire avec les accords différés. Les pauses et sauts exigent un bilan séparé des retraits et des reprises.
