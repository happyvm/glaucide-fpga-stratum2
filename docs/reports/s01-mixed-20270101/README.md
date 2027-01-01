# S01 · Trames de longueur variable et horloges continues

**1er janvier 2027 · Les 280 demandes NTP de chaque profil ont été prises dans leur première fenêtre.** L'attente maximale observée est de **7 537 fronts NET, soit 150,74 µs**. Le magasin atteint 1 024 mots sans suspension de TX. Pour 32 échos admis pendant l'attente de NTP, la réception est encore en cours. Dans ces 32 cas, le producteur dispose d'un mot à chaque occasion de transfert jusqu'à la fin.

Les [60 scénarios par profil](cases.csv) partent du reset normal, avec SYS/NET/RX/TX à 100/50/25/25 MHz. Les horloges restent actives et les échéances amont sont inchangées. Les [stimuli MII simulés](replay.py) utilisent les clients NTP en clair, quatre amonts IPv4 et des contrôles IPv4 et IPv6. Les deux Verilog locaux `floor39` donnent les mêmes événements.

| Mesure par profil | Résultat |
|---|---:|
| Trames terminées au FCS et au MAC | 13 700 |
| Échos vérifiés | 180 IPv4 et 180 IPv6 |
| Demandes NTP immédiates / retardées | 190 / 90 |
| Demandes ayant dû attendre une réouverture | 0 |
| Transitions vers un magasin plein | 67 119 |
| Plus longue occupation continue du MAC en intervalles entiers de 327,68 µs | 22 intervalles |

Les 40 premiers scénarios couvrent les déphasages TX entiers de 1 à 40 ns. Les 20 autres utilisent des réponses de voisinage IPv6 pour remplir progressivement les files avant d'alterner les deux familles IP. Dans le banc, une sollicitation unicast de 82 octets sans option produit une annonce de 90 octets. Les trames d'écho couvrent 26 longueurs de 64 à 1 518 octets, dont les quatre positions du dernier octet dans le mot. Le [contrôle](analyse.py) vérifie les tailles, les fins, les engagements, les adresses de retour et le vidage. Il ne vérifie ni la valeur de T3 ni le contenu cryptographique.

## Service du magasin pour 64 à 1 518 octets

Le [moniteur de cadence](mixed.svh) prolonge le [modèle de vidage](../store-20261231/drain.svh) avec les files et le MAC générés. La longueur et les octets valides du dernier mot sont libres dans le contrat Ethernet. Les pauses entre trames sont libres. Un mot accepté coûte deux fronts TX par octet valide. Une fin ajoute 24 fronts. Le démarrage coûte 18 fronts après une interruption et 16 lorsque le travail précédent couvre déjà la lecture. Le SFD interne a été observé à l'acceptation du mot terminal, même pour une fin d'un seul octet.

La [confirmation](../s01-service-20270101/README.md) autorise un nouveau départ après 20 fronts TX au plus. L'induction montre que le travail restant conserve au moins trois fronts de marge pendant ce délai. Dans un préfixe déjà commis et publié en entier, il suffit donc de facturer une seule confirmation antérieure et un seul démarrage à froid supplémentaire. Les écritures suivantes ne dépassent pas ce préfixe.

Pour le retour numéro `k`, avec `n = k − 1`, le [calcul rejouable](analyse.py) réserve en fronts TX

```text
88 + 20 + 3 + 8 × n + 40 × plafond(n / 16) + 1
```

Le terme 88 couvre le travail aval initial, 20 la confirmation antérieure, 3 la première lecture à vide et sa prise, et 1 la prise visée. Sur les `n` mots précédents, les débuts de trame sont espacés d'au moins 16 mots, de même pour les fins, y compris si la première trame est entamée. On ajoute 270 ns pour publier le préfixe et 30 ns pour rendre la place en SYS. Les lectures déjà en cours de retour sont incluses par prudence.

| Préfixe disponible | Plafond calculé | Maximum observé |
|---|---:|---:|
| 645 retours à partir d'une saturation quelconque | **276,460 µs** | 248,260 µs |
| 1 024 retours si les 1 024 mots sont commis ou en cours de retour | 434,540 µs | Non ciblé |

Le premier plafond remplace les [316,900 µs](../s01-space-20270101/README.md) pour le même contrat. Le suffixe ouvert peut retenir jusqu'à 379 mots. Les retours sont cumulés, et chaque place peut être reprise immédiatement. Ce calcul ne donne pas une borne du dernier quartet d'une réponse encore à produire.

## Réception en cours au moment de l'accord IP

Le [banc RX](pack.svh) suit le dernier octet entre le canal de l'entrée RX et l'écriture FIFO, avec le paquetiseur et les deux canaux générés. Si la FIFO dispose de place depuis le reset, la fin est écrite exactement trois fronts RX après son acceptation par le canal, soit **120 ns**. Le [moniteur du top](monitor.svh) vérifie que la FIFO ne devient jamais pleine et contrôle ce décalage sur toutes les trames.

Pour une trame valide déjà commencée à l'accord, le [récepteur MII](../../../rtl/src/mii_rx.rs) accepte au plus 1 518 octets à deux fronts RX par octet. En comptant même toute la trame restante puis quatre fronts pour la fin et le rangement, on obtient un plafond conservateur de **121,600 µs** jusqu'en mémoire. Les premiers octets ont nécessairement déjà été reçus pour présenter un accord d'écho. Ce calcul suppose une réception MII continue sans erreur, sans coupure ni attente du dernier octet à l'entrée RX.

| Depuis l'accord du contrôle, sur les trames encore en réception | IPv4 | IPv6 |
|---|---:|---:|
| Trames | 165 | 125 |
| Dernier octet reçu, maximum | 117,507 µs | 115,887 µs |
| Dernier mot rangé en FIFO, maximum | 117,627 µs | 116,007 µs |
| Dernier mot transmis par le producteur, maximum | 145,980 µs | 144,660 µs |
| Accords pendant l'attente d'une réponse NTP | 19 | 13 |

Les preuves locales [IPv4](../s01-tail-20270101/echo.svh) et [IPv6](ipv6.svh) vérifient que chaque mot du corps est transmis dès que la donnée et le canal aval sont disponibles, fin comprise. Pour `B` mots ICMP, le délai entre la prise du premier et du dernier vaut exactement `B − 1 + M + H` fronts NET. Le [tableau des échos](echo.csv) compte séparément les cycles sans donnée (`missing_net`, M) et ceux avec donnée mais sans place (`held_net`, H). Les temps relatifs à l'accord peuvent être négatifs quand une étape est déjà passée.

Dans les 32 cas où l'accord coïncide avec l'attente NTP et précède la fin RX, M vaut zéro et H atteint 6 918 cycles. Dans `queue700_5`, le dernier mot se trouve en mémoire 60,107 µs après l'accord. L'écho finit de sortir du producteur à 145,720 µs et NTP passe à 150,740 µs. L'aval ralentit suffisamment la consommation pour que la réception reste en avance. La borne de rangement en mémoire n'impose pas de délai universel de sortie du producteur.

## Fenêtres consécutives

Une fenêtre de réservation compte 16 384 fronts NET et 8 192 fronts TX. Deux mesures doivent être distinguées.

- **Top complet.** Le banc découpe le temps depuis le premier départ MAC en intervalles adjacents de cette durée. Il observe jusqu'à 22 intervalles entièrement occupés, préambules et intervalles intertrames compris. Aucune des 280 demandes n'attend deux ouvertures. Cette occupation ne démontre donc pas une succession de refus.
- **Routeur généré isolé.** Le [banc de fenêtres](windows.py) maintient une demande éligible, quatre accords au front ouvert et une horloge continue. Il programme une fin après le temps de sérialisation de chaque trame en file. Le top réel renvoie cette fin en amont du MAC. Ces dates synthétiques servent à vérifier le compteur, la réservation et la prise sur plusieurs fenêtres. Les [quatre essais](windows.csv) traversent respectivement 3, 7, 13 et 22 fenêtres manquées avant prise.

### Bilan de travail sur plusieurs fenêtres

Le [moniteur du routeur](rounds.svh) vérifie par induction que, sous refus continu, les accords ne passent qu'au front ouvert. Pour le profil sans sonde IPv6, les nouvelles trames peuvent consommer au plus **6 548 fronts TX** par fenêtre. Une trame de L octets occupe `2 × L + 40` fronts TX. ARP coûte 168 fronts, une sonde IPv4 en clair 228 et chacun des deux contrôles au plus 3 076. L'induction de cadence vérifie le comptage jusqu'à la fin MAC. Les tailles facturées aux producteurs sont des plafonds du profil.

Le [calcul](windows.py) majore volontairement le stock initial à 94 962 fronts TX. Il inclut 88 fronts en aval, 30 de marge initiale, 1 044 mots à huit fronts, 86 débuts et fins facturés à 40 fronts et jusqu'à 27 engagements antérieurs de taille maximale. Les 86 forfaits couvrent 64 trames suivies, jusqu'à 20 fins en transit et deux trames partielles. Certaines trames sont ainsi comptées deux fois.

Soit I le nombre moyen de fronts TX inoccupés par fenêtre, en dehors des préambules, trames et intervalles intertrames. Si la même demande éligible manque N fenêtres complètes, le travail effectué ne peut excéder le travail disponible. Il faut donc que

```text
N × (8 192 − I) ≤ 94 962 + N × 6 548
```

| Inactivité moyenne maximale par fenêtre | Première durée de refus exclue |
|---:|---:|
| 0 front TX | 58 fenêtres |
| 512 fronts TX | 84 fenêtres |
| 1 024 fronts TX | 154 fenêtres |

Le calcul autorise une répartition inégale du service entre fenêtres. Une attente infinie exigerait au moins 1 644 fronts TX inoccupés par fenêtre en moyenne à long terme, soit 65,76 µs ou 20,07 %. À ce seuil, le bilan seul ne conclut plus. Cette condition complète la [borne sous cinq fins par fenêtre](../s01-service-20270101/README.md) pour les cas où le nombre de fins varie. Elle suppose une éligibilité persistante, des confirmations disponibles, des trames valides et des horloges nominales sans reset.

**S01 reste ouvert.** L’[étude de l’inactivité du MAC](../s01-idle-20270101/README.md) relie les intervalles inoccupés aux entrées de l’arbitre Ethernet. Il reste à borner le délai de disponibilité des en-têtes et des données chez les producteurs.

## Rejeu

Les [résultats locaux](results.txt) couvrent cinq inductions avec 105 assertions au total, invariants antérieurs compris, 26 témoins et trois contrôles négatifs. Les trois variantes temporaires avancent une fin RX, dépassent le forfait d'une ouverture ou sous-estiment le coût des octets. Elles échouent comme prévu.

Depuis ce répertoire avec les deux Verilog locaux `floor39`, Python, une chaîne C++ et les outils indiqués dans les résultats, choisir un chemin privé neuf et lancer le [pilote](run.sh).

```sh
bash run.sh "$COMPACT" "$SFD" "$WORK"
```

Le pilote compare les profils et les trois tableaux archivés. Tous les signaux MII sont simulés localement. Aucun accès à la carte, au réseau ou à l'UART. Aucun lancement Vivado ni changement du RTL de production ou de TxHDL.
