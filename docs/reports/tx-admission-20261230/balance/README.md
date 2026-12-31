# Conservation des engagements TX

**La composition des contrats locaux donne une capacité maximale de 27 engagements, sous les hypothèses des modules.** Le registre du routeur est sur sept bits. La borne précédente de 30 attribuait sept places à la partie comprise entre l’accord Ethernet et l’entrée du FCS. La [preuve jointe](../tails/README.md) limite cette partie à quatre. La valeur de 27 est une enveloppe. Elle ne suppose pas que toutes les places soient simultanément utilisables.

## Raccordement des preuves

Chaque étage compte des trames entières en cours, indépendamment du nombre de mots. Les [arbitres](../credits/README.md) transfèrent un en-tête au moment de l’accord. Les [canaux et émetteurs UDP et IP](../flow/README.md) donnent les contributions par famille. Les accords UDP serveur et les accords IP pour UDP déplacent un engagement déjà compté. Ils ne créent pas un deuxième engagement.

| Position | Contribution au compteur | Maximum |
|---|---|---:|
| IPv4 | Occupation des canaux q4, uq4, ut4r, a4r et h1, plus la requête UDP jusqu’à son transfert vers IP | 11 |
| IPv6 | Même calcul sur q6, uq6, ut6r, a6r et h2 | 11 |
| En-tête Ethernet à l’entrée FCS | En-têtes dans eh, préfixe actif, fins dans p et b, moins la fin déjà produite par une troncature en cours de purge | 4 |
| FCS | Fin valide prise, dernier mot de sortie encore en attente | 1 |

La [vérification Z3](compose.py) traduit les récurrences locales sur un front NET en arithmétique entière. Pour chaque canal, l’occupation suivante est l’occupation présente plus les entrées moins les sorties. La somme annule chaque transfert intérieur. Elle laisse les nouvelles admissions de la réponse, des sondes, des contrôles et d’ARP, moins le dernier mot FCS accepté. Un abandon en entrée FCS peut sortir au même front. Une fin à cette entrée exige déjà un en-tête compté par le chemin Ethernet.

Les [résultats](results.txt) excluent un total supérieur à 27, une restitution à vide et une différence de bilan. L’abstraction autorise cinq accords avec une sortie simultanée. Elle détecte les variantes oubliant ARP ou la restitution. Les récurrences sont transcrites manuellement depuis les lemmes des modules. Les preuves locales, la vérification des connexions et le contrôle intégré sont donc complémentaires. Il reste à garantir les contrats des producteurs de données, la progression et les effets physiques des resets.

## Observation du circuit complet

Le [moniteur](watch.svh) recalcule à chaque front NET l’occupation des registres, des files et des automates du Verilog généré. Il ne se fonde pas sur les impulsions d’octroi du routeur. Les [66 simulations](events.csv) comprennent les 57 entrées en garde de fin de mois, la saturation à 425 µs avec son témoin et les sept rafales mixtes. Les 748 652 fronts observés donnent 201 fins normales, 15 abandons et un compteur final nul dans chaque cas. Une fin FCS normale peut précéder une annulation dans le magasin après arrêt de TX.

La première série ne dépasse pas un engagement à la fois. Les [rafales longues](deep.csv) à cinq puis six échos atteignent deux engagements avec des suspensions de 675 et 805 µs. Les quatre réponses après reprise sortent correctement dans chaque séquence. La première demande avait déjà été validée à l’arrêt et reste sans réponse. Les fronts avec cinq admissions simultanées relèvent des essais du [routeur isolé](../proof/README.md).

Les [dates d’engagement Ethernet](deadline.csv) isolent un autre cas. Après 425 µs d’arrêt, la demande 5 est prise à 533 895 ns et l’arbitre Ethernet réserve la trame à 536 815 ns. La fenêtre expire à 540 935 ns, avant le FCS à 544 755 ns. L’en-tête est donc déjà accordé depuis 206 cycles NET et le transfert ne peut plus être préempté. Pour les deux pauses de 425 et 550 µs, les huit réponses concernées ont 206 cycles de marge en mode signé et 331 en clair. Vérifier ce délai sous d’autres blocages reste nécessaire.

## Marge avant accord Ethernet

**Sur un chemin libéré, l’accord Ethernet intervient au plus 338 cycles après la prise des métadonnées.** Il reste au moins 14 cycles NET, soit 280 ns, avant l’expiration de la réservation. Cette borne de lecture du code suppose que la voie 3 est inactive, les canaux et les arbitres disponibles, aucune purge résiduelle, aucun reset et une réponse produite au rythme du serveur. Un compteur nul seul ne démontre pas ces préconditions. Une [purge après troncature](../../../../rtl/src/ipv4_tx32.rs) peut se poursuivre après restitution d’un crédit.

Soit D le délai avant le premier mot du [routeur](../../../../rtl/src/ntp_reply_route32.rs). Les [budgets de sonde](../../../../rtl/src/udp_arb32.rs) sont de 64 et 192 cycles. Le compteur commence à décroître sur le front d’accord de la sonde, qui exclut une prise simultanée. Le majorant de 192 cycles utilisé ci-dessous est donc volontairement conservateur.

| Événement depuis `route.take` | Clair, cycles NET | Signé, cycles NET |
|---|---:|---:|
| Requête prise par l’émetteur UDP | 2 | 2 |
| Dernier mot transmis par le routeur | D + 12 | D + 137 |
| Dernier mot collecté par UDP | D + 14 | D + 139 |
| Descripteur envoyé vers IP | D + 18 | D + 143 |
| Accord IP puis envoi de l’en-tête Ethernet | D + 19 puis D + 20 | D + 144 puis D + 145 |
| Accord Ethernet | D + 21 | D + 146 |

Le [serveur](../../../../rtl/src/ntp_server32.rs) fournit douze mots ou dix-sept avec 120 cycles de signature. Les [canaux](../../../../rtl/hdl/arty_channel.v) comportent deux places. Les émetteurs [UDP4](../../../../rtl/src/udp4_tx32.rs) et [UDP6](../../../../rtl/src/udp6_tx32.rs) passent ensuite par les trois états SUM, FOLD et FIX avant de publier le descripteur. L’[arbitre Ethernet](../../../../rtl/src/tx_arb32.rs) peut accepter l’en-tête tant que sa sortie d’en-tête est libre, même si les données attendent en aval.

Le [banc des délais](budget.py) impose dans une copie temporaire des délais D de 0, 64 et 192 cycles, sans injecter de sonde. Il espace les requêtes et répète les quatre profils en bloquant exactement 500 cycles la sortie FCS après la prise. La porte interrompt les deux sens de la poignée de main. Les [24 réponses](budget.csv) suivent la chronologie de l’en-tête. Le banc contrôle les trames, les signatures et les confirmations. Les valeurs de D et la fermeture de la porte testent les marges du chemin. Elles ne supposent pas que cet état soit atteignable sur la carte.

Même sans blocage ajouté, à D = 192 le FCS en mode signé arrive aux cycles 371 et 376, après la réouverture au cycle 352. Le propriétaire est déjà choisi. En fermant la sortie pendant 10 µs, le pire écart de T3 atteint −9 515,090 ns. Le calendrier n’avait aucune trame antérieure à décompter et aucun arrêt de TX n’a déclenché l’expiration. Le respect de la marge d’en-tête ne suffit donc pas à garantir la précision si l’aval peut se bloquer indépendamment du calendrier. Reste à borner ce blocage sur le vrai chemin en fonction du remplissage du magasin.

## Condition de progression

Une demande continuellement éligible passe au premier cycle de vidage où le compteur est nul. Chaque échec complet du vidage permet ensuite un seul front d’admission aux concurrents. Pour étudier plusieurs échecs successifs, affecter à chaque engagement le coût maximal de sa classe et le conserver jusqu’au FCS, même en cas d’abandon. Le travail restant est positif ou nul. Il est initialement borné par 27 × 6 152 unités de temps fil exprimées en cycles NET.

À chaque réouverture, les cinq sources ajoutent [au plus 13 792 unités](../credits/README.md) dans l’enveloppe générique et 13 096 pour le profil France. Si, sur chaque tentative infructueuse, les crédits retirés représentent strictement plus que ce plafond, le reste décroît strictement. Un nombre infini d’échecs est alors impossible. Le même raisonnement s’applique sur des groupes de tentatives en additionnant les coûts. Le [calcul](compose.py) vérifie la décroissance pour un groupe d’une tentative et présente un témoin à égalité.

**Le débit de service minimal reste à justifier.** Ces unités imputent la taille maximale à la restitution d’un crédit. Une marge en temps fil ne garantit pas que les mots parviennent effectivement au FCS. Les pauses MII, les files et les producteurs lents interviennent avant cette restitution. Le [cas de service lent](../proof/README.md) conserve une dette non nulle à chaque réouverture.

## Rejeu

Les commandes utilisent les [variables du lot](../README.md), Python, Z3 et Icarus.

```bash
python3 "$d/balance/compose.py" "$work/accounting.smt2" | diff -u "$d/balance/results.txt" -
bash "$d/balance/run.sh" "$top" "$work/balance"
python3 "$d/balance/check.py" "$work/balance" | diff -u "$d/balance/events.csv" -
python3 "$d/balance/deep.py" "$top" "$work/deep" | diff -u "$d/balance/deep.csv" -
python3 "$d/balance/deadline.py" "$top" "$work/deadline" | diff -u "$d/balance/deadline.csv" -
python3 "$d/balance/budget.py" "$top" "$work/margin" | diff -u "$d/balance/budget.csv" -
```
