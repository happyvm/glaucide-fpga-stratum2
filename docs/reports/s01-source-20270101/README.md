# S01 · De l’arbitre Ethernet aux mots RX

**1er janvier 2027 · Une même réponse continuellement éligible ne peut pas manquer 146 fenêtres complètes sous le contrat ci-dessous.** À partir de la première ouverture éligible, la prise intervient en moins de **47,84128 ms**. Le calcul couvre une occupation intermittente du MAC et autorise des nombres de fins différents à chaque fenêtre.

La borne est volontairement large. Sur les deux tops simulés, le maximum de l’éligibilité à la prise reste **150,74 µs**. Les deux valeurs s’arrêtent au routeur, avant l’émission de la réponse. Le plafond de [7,53662 ms](../s01-service-20270101/README.md) reste applicable si chaque fenêtre retire cinq engagements ou vide la file à temps.

## Contrat et portée

- Verilog local `floor39` compact et SFD, branche `opt/limiter-timing`, base `5af99c3` avec modifications locales. Les [empreintes et résultats](results.txt) identifient les deux entrées.
- SYS, NET, RX et TX continus à 100, 50, 25 et 25 MHz. Synchronisation numérique nominale, pas de reset dans l’intervalle, de coupure, d’underrun, de retrait, de saut ni de masquage. Réception MII continue à l’intérieur des trames, sans perte, débordement de FIFO ou blocage du rangement RX.
- Quatre amonts IPv4 en clair. Trames valides de 64 à 1 518 octets FCS inclus, longueurs exactes, en-têtes IP de 20 ou 40 octets, sans fragmentation, extension ni purge. Les réponses et contrôles déjà admis respectent ce contrat. Les réponses NTP peuvent comporter 12 ou 17 mots. Le banc du top utilise les clients en clair.
- Même demande éligible du premier front ouvert à sa prise. Les nouveaux accords concurrents sont ceux du [bilan du routeur](../s01-mixed-20270101/rounds.svh). Chaque fenêtre manquée peut ajouter une ARP, une sonde IPv4 et un contrôle de chaque famille au front ouvert.

Le résultat compose des inductions locales, les contrats de conservation des files, les propriétés antérieures et un calcul de temps. La composition des liaisons et des plafonds par type de trame reste vérifiée par lecture et calcul, sans induction globale sur le top complet.

## Ce que les deux tops montrent

Les [105 scénarios](causes.csv) par profil reproduisent à l’identique les événements entre profils et les mesures de la [campagne précédente](../s01-idle-20270101/cases.csv). Les 370 prises incluent 90 attentes sous charge et 26 attentes courtes dues au client. Pendant les attentes, le FCS a de la place mais aucune entrée sur **179 fronts NET**. Aucun de ces fronts ne nécessite de remonter à une absence de mot d’écho. Tous surviennent dans les scénarios avec sonde amont.

Hors attente NTP, le même [moniteur](monitor.svh) observe aussi des absences de données sur le chemin des échos. Sur les 60 scénarios de longueurs variables, l’[analyse](analyze_sources.py) recoupe les intervalles vides avec le dernier mot de chaque trame entré dans la RAM RX, puis avec la prise du dernier mot par le producteur.

| [Échos par profil](tails.csv) | IPv4 | IPv6 |
|---|---:|---:|
| Échos suivis | 180 | 180 |
| Au moins un mot attendu en cours de réponse | 140 | 140 |
| Fronts NET sans donnée après écriture du dernier mot, cumul | 1 335 | 1 261 |
| Maximum par écho après cette écriture | 11 | 11 |
| Dernière absence après écriture, maximum | 213 ns | 213 ns |
| Dernière absence après accord IP, maximum | 117,840 µs | 116,220 µs |
| Absences à partir de 157,300 µs après accord | 0 | 0 |

Les colonnes `raw_absent` et `echo4/echo6` ne mesurent pas la même chose. La première compte les absences à l’arbitre, même si la trame précédente progresse en aval. Les autres classent les fronts sans entrée au FCS, selon la première explication applicable, quand le routeur est au repos avec des engagements. Plusieurs activités peuvent se chevaucher. Aucune demande des simulations ne manque une fenêtre entière.

## Attribution des cycles sans émission

Le [bilan précédent](../s01-idle-20270101/README.md#fenêtres-consécutives) affecte chaque front TX inoccupé à un front NET distinct où la sortie FCS a de la place, sauf les 4 096 premiers fronts TX. Les positions NET retenues commencent à l’indice 7 872 dans chaque fenêtre. On affine ce bilan en recherchant uniquement ce qui peut manquer à ces positions. Il n’est plus nécessaire de majorer toutes les absences brutes à l’arbitre.

1. Un mot FCS émis se compte une fois. Selon le [séquenceur FCS](../s01-idle-20270101/fcs.svh), un cycle disponible sans émission correspond à une prise terminale différée ou à une entrée vide en état initial.
2. Si l’entrée est vide et qu’un en-tête Ethernet attend encore sa fin, la [preuve Ethernet](ethernet.svh) remonte à la prise du préfixe deux fronts plus tôt, à un accord Ethernet un ou deux fronts plus tôt, ou à un manque de charge utile trois fronts plus tôt. Sans dette Ethernet, l’arbitre est libre. Il accorde un en-tête au front courant ou il faut chercher une obligation en amont, puisque le compteur est positif pendant un refus réservé et le FCS est au repos.
3. Les [deux chemins IP](family.svh) suivent les fins dans les deux places de chaque file. La somme « producteur actif + fins en file » égale « consommateur actif + descripteurs en file ». Si le port choisi ne présente aucun mot, un descripteur IP, un accord IP ou une publication UDP a eu lieu respectivement un, deux ou trois fronts plus tôt, ou le contrôle choisi manquait de données deux fronts plus tôt. Le [port ARP](arp.svh) sélectionné présente toujours un mot. La quatrième voie est inactive dans ce profil.
4. Si le contrôle manque de données, la même conservation désigne un écho actif sans entrée un front avant en IPv4, deux avant en IPv6 à cause du multiplexeur. Une erreur de port ou une annonce de voisinage produite localement ne crée pas cette attente. Depuis la position FCS, le recul total vaut **six ou sept fronts NET**, donc au plus jusqu’à l’indice **7 865** de la même fenêtre. L’écho concerné a été accordé au plus tard au front zéro.
5. Pour une obligation IP sans en-tête disponible, il y a transfert de descripteur, transfert de mot UDP, préparation de somme ou attente d’une donnée NTP. Les [deux prédicats supplémentaires](ntp.svh) du [banc des producteurs](../p02-length-20261231/README.md) montrent qu’avec le routeur au repos cette dernière attente implique une écriture du client IPv4 au même front. Aucune absence de ce type n’est possible en IPv6. Une signature en cours avant l’admission de la nouvelle réponse ne bloque donc pas une charge plus ancienne.

Le [générateur](prove.py) reprend les instances et les poignées de main du top. Les contenus décodés des descripteurs et les 32 bits de données des files sont libres dans les bancs de progression. Les six bits de contrôle sont conservés. Le récepteur externe suit le contrat [de l’arbitre](../p02-mac-20261231/arb.svh), avec blocage libre. L’émetteur IP suppose une longueur valide et une fin au mot attendu. Le banc SAT NTP reprend les abstractions de P02, y compris les mémoires de données. Le [scénario guidé IPv6](witness.svh) sert aux témoins et au contrôle négatif uniquement.

## Dernier mot RX et propagation des absences

Une entrée vide pendant un écho en cours s’explique par la propagation d’une absence en amont ou par un mot consommé par IP sans émission. Cette seconde possibilité compte séparément, notamment si IP retient la fin pour absorber le bourrage Ethernet.

- Le [moniteur de file](queue.svh) suit les fins en entrée et sortie. Si le consommateur attend la suite d’une trame et trouve la file vide, son producteur était dans la même trame, avec de la place et sans émission au front précédent. Les [moniteurs locaux](rx.svh) vérifient la propagation de cette situation à travers chaque module. Depuis l’[écho](echo.svh), on traverse six files NET, en remontant le flux à partir de `i4p/i6p`, le corps interne du préfixe IP, `v4p/v6p`, le corps du préfixe Ethernet, `fcf`, puis `rxf`. Le recul vaut **120 ns**.
- Au front NET t où la [FIFO SYS vers NET](bridge.svh) est vide, les deux écritures SYS dans l’intervalle semi-ouvert de t − 60 à t − 40 ns ont manqué d’entrée avec de la place. L’induction vérifie les deux ordres d’horloge et la conservation des pointeurs. La lecture cumulée à t atteint le pointeur d’écriture échantillonné à t − 40 ns. La dernière lecture possible à t − 20 ns utilisait encore l’échantillon de t − 60 ns. Les deux pointeurs échantillonnés sont donc égaux. Le [contrôle RX du FCS](fcs_extra.svh) a déjà consommé au moins deux mots non terminaux pour ouvrir sa sortie. À la seconde occasion manquée, le dernier mot écrit est encore dans cette trame. On retient **50 ns** de recul.
- Deux autres files SYS, `raw_words` et `rx_path.d`, entourent la sortie RX. Elles coûtent **20 ns**. Dans la [RAM RX](memory.svh), une sortie vide signifie que le pointeur de lecture a rejoint le pointeur d’écriture échantillonné trois fronts SYS plus tôt, soit **30 ns**. La preuve laisse libre la valeur Gray échantillonnée et suit les deux étages et la prélecture. L’interprétation du pointeur repose sur le fonctionnement FIFO sans perte ni débordement.

Ainsi, **au-delà de 220 ns** après l’écriture du dernier mot, une absence dans le corps de l’écho ne peut plus être due à une entrée RAM encore vide pour cette trame. Un blocage aval peut toujours retarder la sortie, avec la donnée présente. En ajoutant les [121,600 µs de réception](../s01-mixed-20270101/README.md), il reste **35,480 µs** de marge avant le premier instant pertinent à 157,300 µs. Les 213 ns observées ne constituent pas une limite sur le transfert du dernier mot.

## Bilan sur plusieurs fenêtres

On facture les fronts NET distincts associés à des fronts TX inoccupés. Pour chaque catégorie, un recul fixe préserve les positions distinctes. Si un événement peut être invoqué avec deux reculs différents, on le paie deux fois. Le [calcul](budget.py) utilise les plafonds suivants.

| Trame | Mots FCS et éventuel bourrage absorbé en RX | Transitions locales | Total par accord |
|---|---:|---:|---:|
| ARP | 16 | 5 | 21 |
| Sonde IPv4 en clair | 24 | 52 | 76 |
| Contrôle IPv4 | 384 | 9 | 393 |
| Contrôle IPv6 | 380 | 9 | 389 |
| Engagement antérieur quelconque | 384 | 62 | 446 |

- Le forfait commun de cinq fronts couvre une transition terminale FCS, une prise du préfixe et l’accord Ethernet au front courant ou à l’un des deux précédents.
- Un contrôle ajoute les deux transferts de descripteur IP et les deux occurrences possibles de ces mêmes transferts dans l’explication d’une attente de charge utile.
- Une sonde ajoute trois transitions possibles de démarrage de charge, cinq transferts de descripteur, trois étapes de somme, deux transferts par mot NTP et au plus douze écritures du client. Cela donne `5 + 3 + 5 + 3 + 24 + 12 = 52`. Pour une ancienne réponse, on garde les douze écritures et on compte jusqu’à 17 mots au lieu de 12.
- Pour un écho de P octets ICMP et un en-tête IP de B octets, la trame émise mesure `max(64, 18 + B + P)` octets. IP peut consommer sans émettre au plus `plafond((1 500 − B) / 4) − plafond(P / 4)` mots du corps. La somme des mots FCS et de ces cycles est majorée pour chaque P possible de 8 à `1 500 − B`. Les autres contrôles comptent au plus 380 mots sans attente d’écho. Les 384 unités de la première colonne incluent donc du travail RX.

Pour N fenêtres complètes refusées, I désigne le total des fronts TX inoccupés. On reprend les 94 962 fronts TX initiaux et le différentiel de 1 644 fronts par fenêtre du [bilan de travail](../s01-mixed-20270101/README.md#bilan-de-travail-sur-plusieurs-fenêtres). Les 27 engagements antérieurs proviennent de la [conservation dans le top](../p02-top-20261231/README.md). Leur facturation supplémentaire couvre les cycles de production, même si les trames étaient déjà partiellement préparées.

```text
1 644 N ≤ 94 962 + I
I ≤ 4 096 + 27 × 446 + (21 + 76 + 393 + 389) N
765 N ≤ 111 100
N ≤ 145
```

La 146ᵉ fenêtre contient donc une prise au plus tard, soit un délai inférieur à `146 × 16 384 × 20 ns` depuis la première ouverture. Cette borne ne suppose aucune cadence minimale de cinq fins par fenêtre. Elle ne s’étend ni à une pause arbitraire des horloges ni à un flux dont la fin manque.

**S01 reste ouvert.** Ce résultat traite la progression du serveur avant prise dans le profil défini. La [suite sur les réservations](../s01-access-20270101/README.md) borne le nombre de prises pendant l’attente d’une sonde et identifie des ouvertures manquées pour ARP et ICMP. Il reste à borner le service complet de ces sources, à raccorder les budgets jusqu’au dernier quartet et à vérifier les gardes et la reprise avec réponses signées.

## Rejeu et limites des preuves

Les [résultats locaux](results.txt) couvrent **18 inductions SBY, 165 assertions** avec les invariants repris, 26 témoins et six contrôles négatifs. Les deux vérifications SAT portent chacune sur 111 prédicats, dont 109 repris de P02. Le premier essai IPv6 avec les données complètes a dépassé le temps imparti. La preuve finale conserve les signaux de contrôle, laisse les valeurs utiles à la décision de progression explicites et rend libres les données transportées. Elle renforce aussi l’induction par l’invariant de l’émetteur d’erreur IPv6 pendant la collecte. Les témoignages guidés ne limitent pas l’induction. Les [preuves RX](receive.py) portent sur la disponibilité des mots et les indices de lecture, sans comparaison du contenu de la RAM.

Depuis ce répertoire, avec les deux Verilog locaux, une chaîne C++, Python et les versions consignées dans les résultats, choisir un chemin privé neuf.

```sh
bash run.sh "$COMPACT" "$SFD" "$WORK"
```

Le [pilote](run.sh) vérifie les preuves, le calcul, les deux tableaux et la régression des 105 lignes du lot précédent. Les chiffres hypothétiques affichés par l’ancien calcul concernent sa variable H. La nouvelle borne utilise directement les positions associées aux fronts inoccupés. Tous les essais sont numériques, sans accès à la carte, au réseau ou à l’UART, sans Vivado ni modification de TxHDL ou du RTL de production.
