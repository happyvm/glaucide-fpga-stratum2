# R02 · Commandes d’horloge et revalidation après un saut en service

**1er janvier 2027, profils France compact et SFD.** Le saut de service confirmé peut suivre le saut d’acquisition. Le servo utilise la différence en 32.32 pour le maintien du verrouillage et admet le renouvellement au front exact d’expiration. Le [contrôleur](chain.svh) exclut une deuxième commande pendant le trajet de la première, y compris face à une seconde intercalaire (LI). Le [servo](servo.svh) doit recevoir la nouvelle époque, puis accepter une mesure qualifiée avant de rouvrir le service. Ces résultats remplacent l’hypothèse de saut de discipline unique du [raisonnement E1](../../../entrelacement/epochs/README.md).

## Pourquoi le statut est retiré à temps

- Le premier témoin arme le servo en SPIK sans verrouillage. Tant que les 16 fronts SYNC précédents ne sont pas tous désynchronisés, l’âge en secondes entières de ce témoin est au plus le nombre de fronts bas consécutifs plus deux. La confirmation exige au moins 66 graduations. L’induction vérifie donc **16 fronts bas avant chaque décision de saut en service**. Trois fronts suffisent pour retirer le statut interne. Après douze échantillons bas à l’émetteur, le [transport](../../transport.svh) livre un statut bas au prochain front NET. Un front SYNC supplémentaire couvre ce décalage. Un en-tête déjà engagé peut encore partir.
- Le banc relie les modules Verilog générés du servo, de la file d’avis et du contrôleur LI. La sélection est libre et le vote LI reste libre dès que le verrouillage de trois fronts auparavant le permet. Le retour de commande dans SYNC est fixé au septième ou huitième front. Hors retour, la seconde reste identique ou avance d’une unité modulo 2³² et quatre intervalles consécutifs ne franchissent qu’une frontière au maximum. Ces hypothèses reprennent les [bornes de l’accumulateur et des traversées](../../../../s01-calendar-20270101/README.md) à 100/50/25 MHz, horloges continues et démarrage commun.
- Le saut confirmé bloque la publication et exclut une correction PI simultanée. Une mesure de l’époque d’émission ne libère pas l’attente du retour. La réouverture exige une correction de la génération courante avec T4 nouveau, une majorité de renouvellement, au plus 1 ms d’écart absolu et une seconde locale strictement postérieure à celle de la décision, même en cas de recul. La [qualification des deux témoins](../../step/command.svh) et le [calcul du quorum](../../step/quorum.svh) sont vérifiés séparément.

## Portée et résultats

Les [résultats du contrôleur](results.txt) comptent 162 assertions par induction, 16 objectifs de couverture et cinq contrôles négatifs rejetés. Cela inclut les contrôles de reprise du client, de provenance des mesures et de majorité après le saut. Les modules communs sont comparés entre profils. Les cinq contrôles retirent à tour de rôle l’inhibition du servo, la mémoire de la frontière LI, la vérification d’époque dans NET, l’espacement des franchissements de seconde et l’inhibition de revalidation. Les [contrôles S01](calendar.txt) sont comptés séparément.

Le [témoin guidé](guide.svh) accélère le temps à une seconde pour quatre fronts SYNC. Après un saut de −5 s, le servo accepte une correction pendant la période répétée sans rendre le verrouillage. Il se requalifie plus tard, puis une commande LI part au pas 397. Retirer le blocage de publication pendant cette attente déclenche une erreur au pas 331. Le guide ne contraint aucune induction et ne fournit aucun délai de reprise réel.

Les [48 assertions serveur](repeat.txt) rejouent la [barrière de références T2](../../../entrelacement/repeat/README.md) sous les abstractions P02, avec les dates sauvegardées dans une demi-ère commune. Un ancien T2 barré ne peut servir à consommer une paire. La répétition numérique d’horodatages reste possible. L’interdiction de réutiliser une paire et le contrôle de l’ordre des dates restent distincts de l’exactitude physique de T3. L’attribution des confirmations physiques conserve les [hypothèses E1 sur TX](../../../entrelacement/active/README.md). Ni la disponibilité des amonts ni une durée maximale de requalification ne sont garanties.

**Rattachement aux Verilog finaux.** Le pilote [epochs](prove.py) a été rejoué sur les tops après ajout de la confirmation par les réponses récentes. Le mot de sélection fait 544 bits. Les vérifications complémentaires S01 et E2 ont aussi été rejouées et les [19 empreintes](models.sha256) identifient les modèles utilisés. Les totaux restent identiques.

## Rejeu

Depuis la racine, avec les outils S01 et les deux Verilog privés référencés par `COMPACT` et `SFD`, utiliser un répertoire neuf.

```bash
set -eu
umask 077
D="$PWD/docs/reports/r02-20270101/discipline/integration/epochs"
W=$(mktemp -d "$PWD/out/d1-epochs.XXXXXXXX")
export TMPDIR="$W"
python3 -B "$D/prove.py" "$COMPACT" "$SFD" "$W/epochs" > "$W/results.txt"
python3 -B "$D/../../../entrelacement/repeat/prove.py" "$COMPACT" "$SFD" "$W/repeat" > "$W/repeat.txt"
python3 -B docs/reports/s01-calendar-20270101/prove.py "$COMPACT" "$SFD" "$W/calendar" > "$W/calendar.txt"
(cd "$W" && sha256sum -c "$D/models.sha256")
for name in results repeat calendar
do
    diff -u "$D/$name.txt" "$W/$name.txt"
done
```
