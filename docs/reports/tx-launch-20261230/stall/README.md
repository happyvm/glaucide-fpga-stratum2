# Prise du SFD au lancement et suspension MII TX

Le [banc](launch.py) vérifie que le magasin TX date le départ sur le front
qui lance le dernier quartet du SFD. Le cas décisif suspend l’horloge TX
20 ns après ce front. L’ancienne logique attendait le front suivant de TX
et la [confirmation pouvait dériver de toute la durée de la pause](../../tx-latency-20261230/stall/README.md).
Cette erreur se propageait au T3 entrelacé suivant.

## Résultats

Le RTL généré `955c1c1f` reproduit les 48 lignes du prototype Verilog
`b6fe0291`. Les 24 simulations émettent 48 réponses NTP dont 30 signées,
et six échos. Toutes sont complètes. Les six réponses entrelacées reprennent
exactement l’échantillon système du SFD précédent, y compris après les
arrêts de 100 µs. L’ancien écart de +99 999,830 ns est éliminé sur ce banc.

| Mesure en ns | Phase TX de 8 ns | Phase TX de 21 ns |
|---|---:|---:|
| Prise du SFD moins son lancement | 0 | 0 |
| Capture système moins lancement | 27 | 24 |
| Confirmation moins échantillon au SFD | 0 | 0 |
| T3 classique moins échantillon, arrêt de 100 µs après le SFD | +5,122 | −4,889 |
| Même écart, arrêt après commit sur lien libre | −99 994,708 | −100 004,720 |
| Même écart, arrêt après commit pendant l’écho | −99 976,081 | −99 986,093 |
| Même écart sur la sonde de reprise en clair | +4,889 | −5,122 |

Les 24 comparaisons à la phase historique de 8 ns conservent les dates de
commit et de départ, les latences et le T3 classique relatif au SFD. Les
six contrôles de corruption sont rejetés par les assertions attendues.

## Protocole

Le banc réutilise les stimuli et les arrêts du [diagnostic de référence](../../tx-latency-20261230/stall/stall.py)
ainsi que le [moniteur entrelacé](../../xleave-20261230/watch.sv). Les copies
de simulation observent le registre `o_sfd`. Il indique le quartet 0xD à
la sortie du MAC. Le déclencheur d’arrêt reste donc lié au signal sur les
broches. Le banc décode le préambule et vérifie indépendamment la position
du quartet dans chaque trame émise, puis contrôle les trois événements
suivants pour toutes les trames, y compris l’ARP initial et les échos.

1. `take_sfd` coïncide exactement avec le front qui lance le quartet 0xD.
2. La capture a lieu au troisième front système strictement postérieur.
   La correction de 86 unités NTP représente les 20 ns fixes du transfert.
3. Le temps confirmé correspond à l’accumulateur système échantillonné au
   lancement à une unité NTP près. Le magasin restitue ce temps et le bon
   cookie jusqu’au domaine réseau.

Le profil France compact utilise les clés synthétiques de test et un
préchargement de la strate 2, LI=0, hors fin de mois. Les trois durées
d’arrêt, 0, 10 et 100 µs, sont appliquées aux quatre scénarios à chaque
phase TX. Toutes les autres horloges restent actives.

| Scénario | Arrêt | Sonde suivante après 300 µs d’inactivité RX |
|---|---|---|
| `idle` | Après commit, lien libre | IPv4 en clair |
| `queued` | Après commit, écho ICMPv4 en cours | IPv4 en clair |
| `capture` | Juste après le SFD | IPv4 en clair |
| `history` | Juste après le SFD | IPv6 signée, entrelacée |

La réponse ciblée est toujours signée en IPv6. Le banc vérifie les octets
du commit jusqu’aux broches, les intervalles intertrames, les FCS, l’écho
complet, les checksums UDP, les CMAC et les identités NTP. Seul le contrôle
des symboles et espacements retire les cycles d’horloge absents. Toutes les
mesures incluent la suspension.

## Lecture des résultats

Dans le [CSV](launch.csv), `latency_ns` mesure SFD RX → SFD TX.
`t3_pin_ns` soustrait au T3 émis l’accumulateur échantillonné au SFD de
référence. `t3_confirm_ns` et `confirm_pin_ns` isolent l’écart à la
confirmation et celui de la confirmation aux broches. Une avance de T3
est négative. Pour les lignes `xleave`, ces trois écarts et
`reference_sfd_ns` renvoient à la première réponse. Les autres colonnes
décrivent la réponse courante. L’accumulateur est quantifié à 100 MHz.
Les décimales reflètent la conversion de l’unité NTP.

## Limites

Une suspension **après commit et avant le SFD** retarde le départ alors
que T3, le checksum UDP et le CMAC sont déjà inscrits dans la trame. La
confirmation exacte ne modifie aucun de ces octets. Ce cas demande un
traitement distinct pour le service classique.

La simulation examine deux phases déterministes. Elle ne modélise ni la
métastabilité ni le maintien du lien physique au milieu d’une trame.
Elle ne qualifie pas la précision UTC et ne traite pas de saut d’horloge,
de reset ou de perte d’alimentation.

## Rejeu

Depuis ce répertoire, avec Python, Icarus et OpenSSL dans le PATH et
`RTL` défini sur le Verilog généré du profil France compact, exécuter

```sh
python3 -B launch.py "$RTL" /tmp/ntp-launch > /tmp/ntp-launch.csv
python3 -B controls.py /tmp/ntp-launch /tmp/ntp-launch.csv
diff -u launch.csv /tmp/ntp-launch.csv
```

Le [contrôle](controls.py) compare les 24 lignes à phase 8 ns avec les
résultats historiques. Il impose les mêmes dates de commit et de départ,
les mêmes latences et le même T3 classique relatif au SFD. Il injecte
aussi trois erreurs dans une copie en mémoire de la trace `history` à
100 µs pour chaque phase. Le contrôle exige un rejet par l’assertion
correspondante pour une prise tardive, l’ancien biais de 258 unités
et une référence aux broches décalée de trois unités.
