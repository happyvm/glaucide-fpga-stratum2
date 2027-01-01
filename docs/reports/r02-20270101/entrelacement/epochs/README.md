# E1 · Deux commandes d’horloge rapprochées

**1er janvier 2027, profils France compact et SFD, quatre amonts.** Entre deux sauts produits par le contrôleur, le servo doit avoir traité une mesure de la nouvelle époque. Cette mesure exige une nouvelle sonde amont et une ancre T1. Un ancien statut synchronisé en route vers NET ne permet pas de contourner cette condition. Si TX reste arrêté et que les sondes ne partent plus, la réacquisition peut attendre indéfiniment.

Le raisonnement part du démarrage commun, sans préchargement. SYS, NET et SYNC restent actifs à 100, 50 et 25 MHz. La preuve du contrôleur ne fait aucune hypothèse de progression sur TX. L’attribution physique des confirmations utilise séparément le [contrat des sondes](../pending/README.md) et l’[ordre des retours pendant les interruptions](../active/README.md).

## Pourquoi une deuxième commande attend

1. **Mise à l’heure.** Le [servo](servo.svh) peut demander STEP uniquement en NSET, avant tout traitement accepté `proc`. Il ne revient plus dans cet état. La sortie de synchronisation exige une correction de l’époque actuellement observée. La sélection doit être valide, admissible, non périmée et porter les 16 bits de cette époque. Ces assertions acceptent des changements d’époque à chaque front SYNC.
2. **Commande intercalaire.** Le [contrôleur LI](leap.svh) doit avoir été armé au front précédent pour le même signe et la même frontière. La seconde doit changer pour atteindre la cible. Après consommation, la frontière reste interdite jusqu’à la consommation d’une autre, y compris si l’horloge recule et si le vote change de signe. La décision dépose un avis dans la file. Le servo le reçoit au front SYNC suivant et se désynchronise. Le [statut](state.svh) exige le verrouillage du servo trois fronts auparavant. Une autorisation antérieure peut donc encore circuler pendant trois fronts.
3. **Pendant ces trois fronts.** Avec quatre incréments SYS par intervalle SYNC, quatre intervalles consécutifs sans saut avancent de `16 × 0x2af89d2459 / 2⁶⁴` seconde au plus. Cela interdit deux changements naturels de seconde dans cette fenêtre, même au passage d’ère. La commande en cours revient plus tard. Le [produit](chain.svh) vérifie par induction qu’aucune autre commande n’est déjà en vol. Il vérifie aussi qu’il ne peut pas en partir une deuxième avant ce retour. Cette exclusion est une assertion du banc.
4. **Au retour du saut.** Le changement d’époque invalide la correction précédente. Même en autorisant une sélection fraîche exactement au front d’arrivée, il faut encore un front pour observer le verrouillage puis trois fronts pour publier l’autorisation. Le produit vérifie ce délai et l’obligation d’une correction. Il admet ensuite un vote et une frontière quelconques, ce qui inclut la frontière suivante sans imposer un nombre de jours entre deux votes.

Le produit conserve les modules générés du servo, de la file d’avis et du contrôleur LI. Il remplace la sélection par une entrée libre et la publication par la condition nécessaire vérifiée en 2. Ses deux hypothèses temporelles sont le retour d’une commande à la position calculée ci-dessous et la limite de franchissement naturel du point 3. En retirant cette dernière, le banc trouve au pas 8 une seconde commande pendant le trajet de la première. Ce témoin exige des changements de seconde incompatibles avec l’accumulateur réel.

### Position du retour dans SYNC

Soit `j` le front SYNC de la commande et `k` le dernier front SYS à cet instant, inclus. La [preuve S01](../../../s01-calendar-20270101/README.md) place l’application au neuvième front SYS strictement suivant. L’accumulateur et son étiquette sont donc lisibles à partir de `k+10`. Les [traversées](../../../s01-calendar-20270101/timing.svh) suivent les mots complets.

| Phase SYNC | SYS lu à `j+6` | SYS lu à `j+7` | SYS lu à `j+8` | Première époque nouvelle | Prochaine commande au plus tôt dans le produit |
| --- | --- | --- | --- | --- | --- |
| Entre deux fronts SYS | `k+7` | `k+11` | `k+15` | `j+7` | `j+11`, 440 ns |
| Fronts coïncidents | `k+3` | `k+7` | `k+11` | `j+8` | `j+12`, 480 ns |

Ces positions suivent les rangs 18 et 21 de l’historique SYS, en comptant le premier front strictement précédent comme rang 1. Le chemin démarre à zéro. La traversée est établie dès le septième intervalle SYNC et le client doit démarrer avant la première mesure. Les durées de 440 et 480 ns sont des minima logiques avec entrées libres. Le profil à quatre amonts impose aussi l’attente ci-dessous.

## D’une nouvelle époque à T1 puis à NET

Le [registre d’époque](epoch.svh) compte les commandes, même consécutives. Le bit d’épuisement reste haut après 32 768 sauts et interdit toute nouvelle validation. Avant épuisement, une même étiquette ne revient pas entre deux resets. L’[émetteur de statut](status.svh) associe au verrouillage l’époque lue trois fronts SYNC plus tôt. Pour une étiquette arbitraire, le banc suit l’origine d’un statut positif jusque dans NET. Il vérifie que le statut positif a été produit en SYNC avec l’étiquette actuellement lue dans NET. En combinant ce résultat avec les points 1 et 2, le servo a dû se verrouiller dans cette époque. Les activations des deux horloges sont libres pour cette vérification. Le témoin NET passe de 1 à 2 avec un statut positif d’époque 0 encore en mémoire, qui reste masqué.

Pour toute époque non nulle exploitable et tout emplacement, [le moniteur client](anchor.svh) suit la reprise de cet emplacement, puis une commande UDP de cette époque. L’admission du retour exige l’ancre T1 et la fin de l’attente du départ TX observée par [le client](../../../../../rtl/src/ntp_client32.rs#L1637), avec correspondance entre époque de la requête et de la réponse. Il suit aussi l’admission jusqu’à l’échantillon exporté. Cette condition vaut même si le calcul entrelacé utilise un horodatage antérieur. [Le filtre et la sélection](../../discipline/README.md) écartent les données d’une autre époque. La preuve d’admission locale laisse libres les entrées de confirmation. Leur attribution à la bonne sonde relève de la composition E1.

**Borne supplémentaire pour les quatre amonts.** Soit N le premier front NET qui voit l’époque issue de STEP ou de LI. Le point 4 garantit une progression sans autre saut jusqu’au traitement de la première mesure valide. La [preuve complémentaire E2](../repeat/relock/README.md) porte le minimum à 1,98338 s après LI en présence d’une vraie majorité antérieure. La [borne commune](../acquisition.md) ci-dessous s’applique aussi au STEP initial.

- À chaque changement, les quatre cases sont à reprendre. Le [sélecteur](../../../../../rtl/src/selection.rs#L1158) efface `ever`. La [majorité](../../../../../rtl/src/selection.rs#L755) redemande trois pairs distincts et inclut donc la case 2 ou 3.
- Les six assertions de reprise par profil démarrent sur tout `w_rebase`, en régime établi aussi. Le [décalage](../../../../../rtl/src/ntp_client32.rs#L815) impose au moins 32 graduations de 1/64 s pour ces cases. Les compteurs de rafale, l’indicateur de premier envoi et le recul de cadence ne peuvent raccourcir ce délai. Une case retirée ne fournit aucun échantillon.
- En retranchant une graduation entière pour la fraction inconnue et 130 ns de trajet vers NET, on retrouve **484,13281 ms depuis N** avant la première sélection traitable. La [garde calendaire S01](../../../s01-calendar-20270101/README.md) dispose donc de sa fenêtre complète avant une nouvelle commande LI. Elle demeure active au moins 1 020 ns après l’arrivée de la nouvelle époque dans NET.

## Conséquence pour un retour T3 ancien

Le cas à exclure est une confirmation ancienne qui retrouve la même case et le même T2 après une nouvelle sauvegarde synchronisée. Cette sauvegarde nécessite un T1 de la nouvelle époque. Pour un retour T3 encore en attente, l’[ordre des confirmations](../delayed/order.md) et le [décompte des fronts actifs](../active/README.md) établissent séparément qu’un tel T1 ne peut permettre une nouvelle sauvegarde avant le retour de T3 ou son abandon définitif. La même condition précède une nouvelle commande LI. On peut donc traiter le premier retour ancien concerné sans postuler l’absence d’un second saut avant réacquisition.

Ce résultat porte sur les commandes internes et les chemins câblés. Une injection externe de pas, un statut forcé, un reset partiel ou une confirmation fournie hors du contrat du magasin demanderaient un autre raisonnement. La répétition effective d’une date entre deux réponses relève d’E2.

## Résultats et rejeu

Les [résultats E1](results.txt) comptent 87 assertions par induction, 13 témoins et quatre contrôles négatifs rejetés. Les modules communs sont comparés entre les deux Verilog privés avant la preuve. Le client est vérifié séparément dans chaque profil.

| Vérification | Assertions | Témoins | Contrôle négatif |
| --- | ---: | ---: | --- |
| Servo | 11 | 3 | Suppression de l’inhibition |
| Publication | 4 | 1 | |
| Application LI | 6 | 3 | Oubli de la frontière consommée |
| Époque SYS | 4 | 1 | |
| Statut SYNC vers NET | 7 | 2 | Suppression de la comparaison d’époque |
| Reprise et admission client | 2 × (6 + 10) | 0 | |
| Commandes successives | 23 | 3 | Changements de seconde libres |

Les [contrôles S01 rejoués](calendar.txt) sur ces mêmes tops sont comptés séparément. Ils couvrent les traversées de commande, du temps et du statut, la garde et l’accumulateur. Le tout est une composition de preuves locales et de bornes sur le câblage. Les témoins utilisent des entrées accélérées.

Depuis la racine, avec les outils S01 disponibles et `COMPACT` et `SFD` pointant vers les deux fichiers privés `arty_top.v`, exécuter le [pilote](prove.py) dans un nouveau dossier privé sous `out/`.

```bash
set -eu
umask 077
E=docs/reports/r02-20270101/entrelacement/epochs
W=$(mktemp -d "$PWD/out/e1-epochs.XXXXXXXX")
export TMPDIR="$W"
python3 -B "$E/prove.py" "$COMPACT" "$SFD" "$W/check" > "$W/results.txt"
diff -u "$E/results.txt" "$W/results.txt"
python3 -B docs/reports/s01-calendar-20270101/prove.py "$COMPACT" "$SFD" "$W/calendar" > "$W/calendar.txt"
diff -u "$E/calendar.txt" "$W/calendar.txt"
```
