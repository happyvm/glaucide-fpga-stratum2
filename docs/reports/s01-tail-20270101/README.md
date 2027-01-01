# S01 · Fin des trames RX et progression au masque 29

**1er janvier 2027 · Les 15 ouvertures restantes permettent la prise de la réponse NTP avant la fin de la fenêtre.** Après la réouverture au cycle NET 42 100, le maximum observé est de **15 902 cycles NET, soit 318,04 µs**. Il reste 481 cycles (9,62 µs) avant la dernière occasion de prise au cycle 58 483. Cette attente suit une suspension initiale de TX. Elle exclut le temps déjà passé à attendre depuis le premier refus au cycle 25 716.

Les 15 lignes `mix1` à `mix15` du [bilan précédent](../s01-space-20270101/open.csv) correspondent au même trafic avec 15 déphasages. Le [rejeu](replay.py) couvre les 40 déphasages entiers de 1 à 40 ns des deux profils. Pour les 25 autres, TX redémarre entre 1 et 25 ns après la réouverture. Même en comptant cette attente, le maximum atteint 15 903 cycles NET, avec 480 cycles de marge. Les [événements contrôlés](cases.csv) coïncident entre les deux profils.

## Combien de mots restent à transférer ?

Au front ouvert, une trame est engagée et quatre accords arrivent simultanément. Le masque 29 additionne ARP (16), les deux contrôles IP (4 et 8) et la sonde IPv4 (1). Le [moniteur du top](tail.svh) suit les entrées de l'arbitre Ethernet, les sources et les transferts de la sortie FCS. Les délais du tableau sont relatifs au front 42 100 pour les 15 cas ciblés.

| Trame en ordre de sortie | Longueur avec FCS | Mots restant à la sortie FCS | Fin en cycles NET |
|---|---:|---:|---:|
| ARP déjà engagé | 64 octets | 12 sur 16 | 220–221 |
| Nouvel ARP | 64 octets | 16 | 556–557 |
| Écho IPv4 | 1 518 octets | 380 | 8 556–8 557 |
| Erreur ICMPv6 locale | 1 298 octets | 325 | 15 356–15 357 |
| Sonde IPv4 | 94 octets | 24 | 15 900–15 901 |

Les 1 044 mots déjà transférés représentent 65 trames de 16 mots et quatre mots de la suivante. L'écho transporte 1 480 octets ICMP. L'erreur IPv6 cite au plus 1 192 octets UDP, auxquels s'ajoutent 48 octets pour l'erreur et l'en-tête cité, 40 pour IPv6 et 18 pour Ethernet avec FCS. La [sonde](../p02-length-20261231/README.md) transporte 48 octets NTP. Les tailles incluent les mots partiels.

Il reste **757 mots** à la sortie FCS. Le magasin a déjà reçu 1 024 mots, sans aucune lecture. Les 20 autres occupent les trois files de capacité 2, 16 et 2. Tant que le refus persiste, la [réservation](../s01-top-20270101/backlog.svh) bloque les accords suivants. Il peut donc y avoir **777 écritures** au plus avant la prochaine ouverture dans cette hypothèse.

## Quand les derniers mots RX sont-ils disponibles ?

L'origine des temps est la réouverture à 842 495 ns. Le banc suit les trames 69 (UDP IPv6) et 70 (écho IPv4) depuis la sortie de réception MII. Il vérifie les marqueurs de fin, l'absence d'erreur et l'ordre des événements.

| Événement pour l'écho IPv4 | Temps relatif dans les 15 cas |
|---|---:|
| Dernier octet à la sortie du récepteur MII | −75,433 µs |
| Dernier mot rangé en mémoire RX | −75,313 µs |
| Dernier mot transféré depuis la FIFO RX vers la sortie SYS | +151,890 à +151,910 µs |
| Fin après vérification FCS RX | +160,460 à +160,480 µs |
| Dernier mot produit par le récepteur IPv4 | +164,540 à +164,560 µs |
| Dernier mot accepté en sortie du producteur d'écho | +165,160 à +165,180 µs |
| Dernier mot accepté par l'arbitre IPv4 | +165,780 à +165,800 µs |

À la réouverture, deux des 370 mots ICMP ont déjà franchi le producteur d'écho. L'entrée `i4p_rx_valid` reste haute à **chaque front NET** jusqu'au dernier transfert. Les 368 mots restants passent dès que la file aval accepte un mot. Elle bloque pendant 7 891 à 7 892 cycles NET. Le délai jusqu'au dernier mot s'explique donc par l'attente de place en aval. L'[induction sur le producteur](echo.svh) garantit cette règle de transfert et la conservation de la fin. La disponibilité continue en entrée est vérifiée sur les traces.

La trame UDP IPv6 est vérifiée à 644 375 ns, soit 198,120 µs avant la réouverture. Le producteur local a déjà envoyé deux mots. Les 308 suivants proviennent de son état interne et de la mémoire de citation. Le dernier passe entre +301,160 et +301,180 µs. La [preuve ICMPv6](quote.svh) borne la charge à 1 240 octets et 310 mots. En cours d'émission locale, chaque occasion aval produit un mot, même sans nouvelle donnée RX. Cette propriété ne couvre pas un écho IPv6 relayé.

## Pourquoi 778 places reviennent à temps

Le [budget générique](../s01-space-20270101/README.md) ne garantissait que 645 retours à partir d'une saturation quelconque. Ici les 64 trames déjà commises sont des ARP de 64 octets. La lecture commence au premier mot, avec un MAC au repos, ses files vides et aucune confirmation antérieure. Le banc contrôle les 1 024 transferts, le format de chacun, la première lecture et les intervalles pendant lesquels la source peut attendre.

La [preuve de cadence](pace.svh) réutilise le [modèle de vidage](../store-20261231/drain.svh) avec les deux files générées, le dépaqueteur et le MAC. Pour des trames de 16 mots entiers, le SFD interne a déjà été observé lorsque le dernier mot est accepté. Le délai de [confirmation](../s01-service-20270101/README.md) d'au plus 20 fronts TX tient dans le travail restant. Pendant cette attente, le compteur de travail reste supérieur ou égal au délai résiduel augmenté de trois fronts. Le démarrage suivant coûte donc 16 fronts après le premier, sans nouvelle attente de lecture à vide. La preuve autorise jusqu'à 20 fronts de pause de la source après chaque fin et exige une offre continue le reste du temps.

Pour le retour numéro `k`, poser `n = k − 1`. Le [calcul](audit.py) majore le nombre de fronts TX par

```text
23 + 2 + 8 × n + 16 × plafond(n / 16) + 24 × plancher(n / 16) + 1
```

Le calcul réserve 23 fronts pour l'intervalle initial du MAC, deux pour la première lecture des files et un pour la prise visée. On ajoute 270 ns de publication et 30 ns de retour du pointeur. Cette composition suppose SYS/NET/TX continus à 100/50/25 MHz depuis la reprise, sans reset ni sous-alimentation, avec les confirmations disponibles selon la preuve précédente.

| Retour cumulé | Plafond calculé | Maximum simulé sur les 15 cas |
|---|---:|---:|
| 757ᵉ place | 319,100 µs | 317,930 µs |
| 778ᵉ place | 327,420 µs | 326,250 µs |

La fenêtre dure 327,680 µs. Même en imputant 777 écritures sous refus continu, il resterait au moins une place à la prochaine ouverture. Les traces montrent 782 retours dans la fenêtre. La prise intervient plus tôt et permet ensuite d'autres accords. On ne peut donc pas déduire le nombre de places effectivement libres à cet instant en soustrayant 777 de 782.

Les 757 transferts FCS suivent chacun le retour de même rang de 740 ns au plus. Seuls les rangs 16, 32 et 48 dépassent 120 ns. À chacun, la file de suivi pleine bloque encore une fin pendant 64 cycles SYS. Ces délais se chevauchent avec le travail du MAC. Le dernier transfert FCS intervient au plus tard au cycle 58 001, la prise au suivant. Les maxima de cette section concernant les producteurs et le routeur sont propres à la campagne. La borne calculée de 327,420 µs porte sur les retours du magasin.

## Portée et rejeu

Les [résultats locaux](results.txt) couvrent trois inductions, 59 assertions au total en incluant les invariants de vidage réutilisés, six témoins et trois contrôles négatifs. Les variantes temporaires qui réduisent le coût du premier démarrage, perdent la fin de l'écho ou augmentent la longueur de la citation échouent comme prévu.

Les 47 observations déjà traitées et ces 15 cas couvrent les 62 ouvertures recensées à magasin plein. **S01 reste ouvert.** Le [lot suivant](../s01-mixed-20270101/README.md) couvre les longueurs variables, les réceptions en cours à l'accord et les fenêtres consécutives sans suspension initiale. Le masque 29 seul ne détermine ni la trame antérieure ni les longueurs des deux contrôles.

Depuis ce répertoire, avec les deux Verilog locaux `floor39`, les outils indiqués dans les résultats, Python, un compilateur C++ et un chemin de travail privé neuf, lancer le [pilote](run.sh).

```sh
bash run.sh "$COMPACT" "$SFD" "$WORK"
```

Le pilote compare les modules utilisés par les preuves, les événements des deux tops puis le tableau archivé. Dans [cases.csv](cases.csv), `target=1` désigne les cas du bilan précédent. Les temps en ns et les positions en cycles NET sont relatifs à la réouverture, sauf les durées, marges et comptages. Le [trafic simulé](../s01-top-20270101/traffic.py) utilise des clients en clair et avance l'échéance d'une source amont au cycle 30 000. Aucun envoi réseau, accès à la carte, lancement Vivado ou changement du RTL de production.
