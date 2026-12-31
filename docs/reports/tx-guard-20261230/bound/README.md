# Délai du dernier mot NTP au SFD TX

**Budget conditionnel de 12,609 280 ms pour la cible Arty à 100 Mbit/s.** Il reste environ 3,008 ms sur une garde de 1/64 s pour détecter la frontière, transmettre le préavis et inhiber la dernière réponse. Cette marge suppose une marche continue et un compteur NTP accéléré au maximum de 501 ppm, arrondi inclus. Ce calcul de dimensionnement nécessite encore la validation des contrats de progression décrits ci-dessous. Le seul ordre des arbitrages ne fournit aucune borne temporelle absolue.

La mesure commence au front réseau où le serveur transfère `send_o && o_last && !abort` sur `rp`, et finit au front MII qui émet le demi-octet D du SFD de cette réponse. Le choix de T3 peut précéder ce premier front de plusieurs microsecondes. Une garde prise au mot 40 ou lors des métadonnées demanderait un calcul différent.

Référence locale du 30 décembre 2026, profil réseau 32 bits, horloges séparées, canaux Arty compacts, RTL de `out/discipline-20261230/v2/rtl/arty_top.v` de SHA256 `595cf27205f43fdcc2c7e1d249afbdeaff0481d6c8d7e0e4eff1b6e20d050fa4`. Les fichiers Rust de référence sont dans `rtl/src`. Aucun essai physique n'entre dans ce calcul.

## Combien de concurrents peuvent encore passer devant la réponse ?

1. Les canaux `rp`, `y4/y6` et `uy4/uy6` de `top_split32.rs` contiennent chacun deux mots. Le routeur et l'arbitre UDP relaient les mots sans mémoire de données supplémentaire. Avec 12 mots en clair ou 17 signés, le dernier transfert prouve donc que `Udp4Tx32` ou `Udp6Tx32` est déjà en collecte de ce paquet. Une demande amont, même accompagnée d'une résolution ARP ou NDP, ne peut plus le précéder à cet étage. L'émetteur UDP traite un paquet à la fois. Toute requête IP UDP antérieure a nécessairement quitté `utXr`, car son corps dépasse les deux places de `utXp`.
2. Dès ce transfert, au plus six mots restent à livrer au collecteur qui consomme dès que le mot est visible. Les trois étapes SUM, FOLD, FIX et la publication du descripteur prennent ensuite quelques cycles. Le calcul accorde 64 cycles réseau à cette séquence, soit 1,28 µs, même si les canaux doivent sortir de l'état plein.
3. Quand le descripteur devient visible sur `utXr`, un paquet peut occuper l'émetteur IP et deux autres le canal `aXr`. Un paquet déjà accordé par `IpArb` possède nécessairement l'un de ces descripteurs, sauf si l'émetteur IP l'a déjà terminé. L'arbitre sert ensuite au plus une demande ICMP supplémentaire avant une demande UDP persistante. Cela donne **cinq passages IP** en incluant la réponse NTP, avec comptages en double possibles. Une fin invalide peut demander de vider le reste de la charge en DRAIN.
4. À chaque passage, une fois `h1` ou `h2` présenté, `TxArb32` termine le gagnant éventuel, puis peut accorder au plus une fois chacune des deux autres entrées actives, ARP et l'autre famille IP. La quatrième entrée est inactive. Le descripteur d'une ancienne trame terminée par l'émetteur IP ne peut attendre intégralement dans `hX` car son en-tête d'au moins cinq mots aurait dû tenir dans les deux mots de `pX`. Même argument entre `TxArb` et `EthPrepend` pour `eh/ep`, y compris les sept mots d'ARP. On réserve encore une trame entamée dans `EthPrepend`.
5. Entre deux présentations de `hX`, d'autres concurrents peuvent librement recharger la file. Le calcul repart d'une file pleine à chacun des cinq passages. Les périodes sans présentation imputables à la source ou à DRAIN doivent respecter les contrats de progression. Après le commit de la réponse, toute trame plus récente reste derrière elle.

Les points 1 à 4 résultent de la capacité des files de `rtl/hdl/arty_channel.v`, des états `COLLECT/OUT` de `udp4_tx32.rs` et `udp6_tx32.rs`, et des attributions par paquet de `ip_arb32.rs`, `ipv4_tx32.rs`, `ipv6_tx32.rs` et `tx_arb32.rs`. La rotation garantit un nombre de concurrents lorsqu'une demande reste présentée. Une attribution peut conserver la sortie pendant des cycles sans donnée.

## Occupation maximale facturée à chaque passage IP

| Origine | Mots de 32 bits | Forfaits fixes par trame |
|---|---:|---:|
| Magasin `TxWords32G<10,1024,11,...,true>` et cookies | 1 024 | 64 |
| Deux mots de canal, un mot dépaqueté, deux octets de canal, un octet MAC et acquittement précédent | 4 | 1 |
| `ef`, traversée `Cross` de profondeur 16, `fast_words` | 20 | 20 |
| Deux mots de `pt`, deux de `bt`, finition `FcsAppend32` | 80 | 5 |
| Préfixe Ethernet en cours, gagnant actif, autre famille, paquet IP du passage | 1 520 | 4 |
| ARP de 28 octets, en-tête, bourrage et FCS | 16 | 1 |
| **Total** | **2 664** | **95** |

Les 64 cookies comptent aussi les trames de contrôle. Une trame complète a au moins 16 mots après bourrage. La trame ouverte occupe déjà une partie des 1 024 mots, et sa suite est facturée en amont. Pour la sortie de FCS, le calcul compte chaque mot résiduel comme une fin distincte. Avant FCS il accorde à chacune des cinq positions jusqu'à 16 mots pour inclure un éventuel bourrage et le FCS. La limite de 1 514 octets de `FrameBound32` donne au plus 380 mots par trame valide avec FCS. Une annulation sur le dernier mot rembobine le magasin et ne crée aucun cookie. Elle reste budgétée comme si la trame avait été transmise.

## Contrats de progression

- Les horloges Fast, réseau, MII RX et MII TX avancent à 100, 50, 25 et 25 MHz. Les phases peuvent différer. Le profil de discipline tourne à 25 MHz. Il n'y a ni reset, ni arrêt, ni renégociation du PHY, ni perte de synchronisation CDC au-delà du budget. Les trames respectent leur contrat de flux et le MAC ne rencontre pas d'underrun. Un arrêt TX avec les mots déjà commis suffit à rendre le délai non borné.
- Le MII consomme un demi-octet par cycle actif. Le forfait de 128 cycles TX par trame couvre les 16 cycles du préambule et du SFD, les 24 d'IFG, les 16 de résolution après la dernière donnée et 72 autres pour la publication du pointeur, les registres de lecture, la restitution du cookie et les acquittements. Le chemin `hq1..3/ha1..2` peut terminer une offre antérieure avant de publier le pointeur courant. Les événements de résolution passent dans `ok1..3` ou `bd1..3` puis l'acquittement revient par `ak1..2`. `TxStampInput` consomme à chaque cycle réseau, et `EventCross` ne garde qu'un événement en vol. Le calcul suppose que ces liaisons et le signal `ready` de `st` respectent ce forfait. En cas de consommateur arbitrairement bloqué, `free` peut rester faux indéfiniment.
- Une fois un contrôle engagé dans le chemin arbitré, le cumul des cycles réseau où les données ou le terminateur manquent en amont, hors blocage aval, est supposé inférieur ou égal à 8 192 cycles par paquet, soit 163,84 µs. Quatre forfaits sont comptés par passage pour le gagnant initial, les deux concurrents et le paquet IP lui-même, fin DRAIN comprise. Une trame RX de 1 518 octets demande 121,44 µs sur un lien continu à 100 Mbit/s. Les échos ICMP peuvent réserver le chemin dès le premier mot et attendre le reste de cette trame. La marge de 42,40 µs doit couvrir le reliquat de réception et ses blocages internes éventuels. ARP, les messages NDP construits localement et les paquets UDP complets n'attendent normalement plus de données du fil après leur admission. Aucune hypothèse de délai de réponse des serveurs NTP amont n'intervient.
- Le reste du travail réseau, hors périodes déjà attribuées au MII et aux sources, dispose de 128 cycles réseau par passage et 16 cycles réseau par mot en amont du magasin. Cela couvre les transferts de l'arbitre IP au magasin, les retours de disponibilité des canaux pleins, la traversée de la FIFO et les transitions de fin de paquet. Le calcul inclut même les quatre mots déjà préchargés en sortie. Il additionne les durées malgré le recouvrement réel entre réception, construction et émission.

**Les plafonds de progression de 8 192 cycles par source, 16 par mot et 128 par trame restent à vérifier sur l'intégration complète.** Les tests de durée nominale et les assertions de conservation locales n'établissent pas ces trois bornes. Pour les qualifier, instrumenter séparément les cycles d'attente de source après chaque attribution, les cycles internes restants en l'absence de blocage aval, puis les cycles MAC sans progression hors données. Inclure un écho tronqué, les deux familles IP, ARP, NDP, une sonde amont et une file pleine de trames courtes. Faire varier la phase des horloges et la place résiduelle en fin de trame.

## Calcul et choix d'une garde

| Poste | Budget |
|---|---:|
| MII et acquittements par passage, (8 × 2 664 + 128 × 95) × 40 ns | 1 338,88 µs |
| Travail réseau par passage, (128 + 16 × 1 640) × 20 ns | 527,36 µs |
| Attentes de sources par passage, 4 × 8 192 × 20 ns | 655,36 µs |
| Un passage | 2 521,60 µs |
| Cinq passages et collecte UDP résiduelle | **12 609,28 µs** |
| À partir du seul commit, magasin et sortie pleins, déjà inclus | **661,76 µs** |

Une garde de 1/64 s représente au minimum 15 617 175 ns réelles si la vitesse de l'heure NTP ne dépasse pas +501 ppm sur l'intervalle. Le retard total de préavis à la décision et l'incertitude sur la frontière doivent donc rester strictement sous 3 007 895 ns. Une garde de 1/32 s laisse 15,348 ms de marge même en doublant le contrat d'attente des sources. À 10 Mbit/s, en multipliant par dix les temps MII et le budget de réception, le calcul atteint 102,350 ms. La qualification à 100 Mbit/s ne se transpose pas à cette cadence.

Pour la variante de garde en cours, une allocation de 96 cycles de discipline, soit 3,84 µs, laisserait 3 004 055 ns de marge. Cette allocation supplémentaire est à vérifier par observation des deux fronts réels du préavis.

- Sur les 64 premiers cycles à 25 MHz, `TimeSend` doit avoir quitté le démarrage et publier un échantillon par période. En charge maximale, les deux canaux de deux valeurs et la FIFO `ControlCross` de huit valeurs représentent douze positions de retard. Le consommateur `TimeReceive` vide sa sortie à chaque cycle. La réserve de 64 périodes laisse quatre périodes par valeur en comptant celle attendue, et douze périodes pour l'échantillonnage et les registres.
- Les 32 autres cycles couvrent la remontée du statut. Le calendrier doit être établi avant l'entrée en garde. Après fermeture, `StatusSend` peut devoir attendre l'acquittement d'un ancien statut. Son canal compact est de profondeur un, `EventCross` utilise deux registres dans chaque sens et `StatusReceive` lit systématiquement les événements. Un budget de deux échanges à douze périodes lentes chacun et huit périodes supplémentaires pour les registres tient dans ces 32 cycles.
- Le maintien après frontière dans la variante à compteur de cinq bits ne dure que 31 cycles lents, soit 1,24 µs. C'est une contrainte distincte. Il faut vérifier que le saut a été appliqué et son époque observée avant la réouverture côté serveur. Les 3,84 µs de budget de début de garde ne démontrent pas ce point.

Pour exploiter ce délai, le préavis doit couvrir les deux frontières LI possibles avant l'arrivée éventuelle d'un vote tardif. Le test doit rester actif au dernier transfert réussi, même si la source a été bloquée. Un saut de phase imprévu, un calendrier reconstruit trop tard ou une trame déjà figée après une suspension d'horloge demandent une protection indépendante. La confirmation prélevée après le SFD doit en outre écarter les captures traversant un saut, y compris côté client.

Rejeu local sans dépendance supplémentaire, depuis ce répertoire.

```sh
python3 bound.py
python3 bound.py --notice-ns 3840
python3 bound.py --source-cycles 16384 --guard-divisor 32
python3 bound.py --tx-ns 400 --source-cycles 81920 --guard-divisor 8
```

Le paramètre `--notice-ns` retire du budget le retard entre le début théorique de la garde et sa prise en compte effective. Les valeurs sont exprimées en nanosecondes entières et le temps disponible est arrondi vers le bas.
