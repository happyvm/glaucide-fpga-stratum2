# P02 · Du corps Ethernet au dernier quartet MII

**31 décembre 2026, profil numérique de `floor39`.** Pour une trame confirmée, les octets transmis sous `tx_en` reprennent le corps accepté par le bloc FCS, le bourrage éventuel et les quatre octets du CRC Ethernet. Chaque octet sort quartet bas puis quartet haut. Le magasin prélève le cookie dans les mots de cette même trame. Cette garantie s’applique jusqu’au dernier quartet tant qu’aucun reset n’interrompt l’émission et que les fronts TX nécessaires ont lieu.

**La confirmation peut toujours précéder la fin MII.** Dans les [trois traces de référence](tail.csv), le succès interne arrive huit fronts TX avant la fin de trames de 94, 114 ou 134 octets. Les huit fronts représentent 320 ns à 25 MHz. La date de prise par SYS dépend encore de la traversée des horloges et du consommateur. Un reset tardif peut couper une trame déjà confirmée. Un témoin exerce précisément cette interruption entre les deux quartets du dernier octet.

## Résultats

Les [résultats locaux](results.txt) identifient les deux Verilog générés, les moteurs et les contrôles. Les comptes incluent les invariants de renforcement et les vérifications réutilisées. Certaines garanties sont contrôlées dans plusieurs bancs.

| Banc | Assertions | Témoins | Résultat |
|---|---:|---:|---|
| [Insertion du FCS](packing.svh) | 40 | 10 | Induction à profondeur 3, dont les quatre positions de fin et le bourrage à 60 octets. |
| [Lecture du cookie](cookie.svh) | 17 | 6 | Induction à profondeur 2 sur les mots acceptés, indépendamment des blocages de la mémoire et de la file. |
| [Maintien de l’annulation](mute.svh) | 7 | 2 | Induction à profondeur 2 avec fronts SYS et TX indépendants. |
| [Files, dépaquetage](bytes.svh) et [sorties MII](pins.svh) | 56 | 3 | Induction à profondeur 5 sur les deux files, le dépaqueteur et le MAC reliés. |
| [Succès et fin de trame](tail.py) | 102 | [Traces](tail.csv) | Induction SAT à profondeur 2 avec le maintien de l’annulation, sans hypothèse de rapport entre horloges. |

Les quatre premiers bancs totalisent 120 assertions et 21 témoins. Le dernier reprend les invariants du moniteur de fin et vérifie le lien entre le SFD, le succès et les sorties. Les profondeurs indiquent les paramètres d’induction. Les résultats s’étendent à des exécutions de durée quelconque sous les hypothèses ci-dessous.

Les 11 contrôles négatifs ciblés sont tous détectés. Deux altérations changent une entrée des calculs CRC. Les neuf autres modifient l’ordre des octets, le bourrage, la fin du FCS, le cookie, l’indice, le maintien de l’annulation, le décalage d’un mot, le quartet haut ou le délimiteur. Les [traces](tail.csv) indiquées comme contre-exemples proviennent des mutations du banc historique, appliquées uniquement à ses copies de test.

## Chaîne de vérification

### Du CRC aux mots de sortie

Le [calcul symbolique](affine.py) extrait directement `next_w` et `pad_next` du bloc instancié. Yosys réduit les expressions à des portes. Pour chaque masque valide, le vérificateur compare bit par bit les coefficients de chaque entrée et le terme constant avec la [récurrence série](../crc-word32-20261230/prove.py) du CRC Ethernet réfléchi, polynôme `0xedb88320`. Les deux états de CRC et les 32 bits de données sont indépendants. La seconde fonction doit traiter quatre octets nuls.

L’induction sur le séquenceur laisse libres les deux résultats ainsi vérifiés. Elle contrôle leurs opérandes, le départ à `0xffffffff`, les octets complétés par zéro, l’avancement uniquement au transfert, puis la complémentation et l’ordre des octets. Une référence de 64 bits juxtapose les octets utiles du dernier mot et le FCS. Deux sorties successives doivent reproduire cet assemblage avec le bon masque. Pour deux octets valides, le marqueur de comparaison T3 occupe un bit hors du masque. Le dépaqueteur écarte les voies invalides. Un abandon terminal provoque un retour arrière dans le magasin.

### Des mots au cookie

Le [contrôle de câblage](ports.py) suit les ports de données, de validité et d’acquittement du bloc FCS aux sorties du top. Le [pilote](check.py) compare les 16 modules du profil compact et du profil SFD utilisé en synthèse. Le rejeu des [preuves du magasin](../store-20261231/README.md) couvre le préfixe, la limite à 1 514 octets de corps, la traversée NET vers SYS, la mémoire et la disponibilité continue de la trame publiée. La FIFO générique de 38 bits est vérifiée aussi dans le banc de sortie.

Le moniteur SYS suit les octets des mots acceptés depuis le début de la trame Ethernet. Pour le profil IP du projet, la charge NTP commence aux offsets 42 en IPv4 et 62 en IPv6. Le moniteur compare le rôle, l’indice et les 64 bits du cookie aux champs lus dans le flux. Il utilise les octets 40 à 47 de la charge pour une requête et 32 à 39 pour une réponse de strate non nulle. Il recalcule l’indice à partir de la destination ou du champ d’identification des réponses signées. Les autres cas suivent le prédicat du profil, notamment l’absence de cookie NTP sur les réponses de strate nulle. L’observation de valeurs arbitraires ne valide pas la syntaxe des protocoles.

Les [preuves de publication et de retrait](../p02-retire-20261231/README.md) associent cette valeur au départ le plus ancien, au résultat et à la capture du SFD, puis suivent les 140 bits jusqu’aux entrées NTP. Les six témoins du présent banc utilisent des longueurs de 94, 114 ou 134 octets. Ces témoins locaux couvrent le décodage de champs, sans imposer un paquet complet émis par les producteurs.

### Des mots aux broches simulées

Le banc réutilise le [modèle de continuité](../store-20261231/drain.svh). Chaque trame admise comporte 64 à 1 518 octets avec FCS, des octets contigus, un masque plein avant le dernier mot et aucun abandon après publication. Les accords avec la file de mots peuvent être espacés par la contre-pression. Le magasin fournit le mot suivant dès qu’il peut être accepté à l’intérieur d’une trame.

Les deux canaux de 38 et 10 bits sont comparés à des [files de référence](../p02-mac-20261231/fifo.svh). Le dépaqueteur est comparé à un index dans le mot original, y compris si le dernier octet et le mot suivant se croisent. Un compteur indépendant prédit le préambule, les deux quartets du SFD, les données, le silence et le prochain accord. Les assertions portent sur `txd`, `tx_en`, `sfd` et les transferts. Le signal interne `sfd` est pris au quartet bas du délimiteur. Le quartet haut vaut ensuite `0xd` lorsque les sorties restent actives.

### Du succès à la fin effective

L’annulation peut être demandée à n’importe quel front SYS. Le premier moniteur prouve qu’une fois vue côté TX, elle reste active jusqu’à la résolution. Un succès exclut donc une annulation antérieure. Le [moniteur de fin adapté](tail.py) reprend le [banc d’expiration](../tx-expiry-20261230/store/replay.py) sur une copie de travail. Il retire l’hypothèse de décision stabilisée quatre fronts après le SFD et admet une annulation tardive. Pour tout succès, il vérifie que le créneau est resté visible, que le SFD correspond à la trame en vol et que les derniers quartets restent actifs, même si la trame suivante est déjà admise. Une fin précédant le succès est également couverte.

La limite historique d’un octet de corps visible lors d’une expiration dépend des hypothèses de cadence du [banc d’expiration](../tx-expiry-20261230/store/README.md). La présente preuve de correspondance des succès ne généralise pas cette limite aux horloges arbitraires.

## Reset et limites

Le contrôle de fin raisonne entre resets. Le reset commun vide les états valides des files, du dépaqueteur et du MAC. Le contrôle de sortie accepte un reset à tout cycle. Le [banc dirigé](witness.svh) atteint le dernier quartet haut au pas 168 sur un trajet continu. Sur l’autre trajet, le reset est pris au pas 167 au quartet bas et le SFD suivant est visible au pas 207. Le [rejeu antérieur sur 40 phases](../p02-mac-20261231/README.md#rejeu-mii) illustre la coupure après confirmation.

Les preuves par composition couvrent la valeur numérique aux ports du top. Elles ne garantissent ni réception par le PHY distant, ni progression pendant une suspension indéfinie, ni comportement analogique des traversées. Les resets dissociés et la précision absolue de l’horodatage restent hors de ce résultat.

## Reproduction locale

Utiliser Python, Yosys, SBY et Z3 avec les deux `arty_top.v` identifiés dans [results.txt](results.txt). Le [pilote local](run.sh) travaille sur ces fichiers existants. Les mutations concernent exclusivement des copies temporaires.

```bash
umask 077
work=$(mktemp -d)
bash docs/reports/p02-wire-20261231/run.sh "$compact" "$sfd" "$work/check"
```
