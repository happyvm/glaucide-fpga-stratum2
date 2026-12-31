# Admission et durée de la réservation

**Lorsque des métadonnées sont disponibles et la sortie prête, le serveur reçoit l’accord si les engagements antérieurs sont tous rendus et qu’aucun concurrent n’est admis au même front.** Le [routeur](../../../../rtl/src/ntp_reply_route32.rs) applique la règle sur le profil scindé. Le premier cycle reste ouvert aux concurrents. Une réponse retardée empêche ensuite de nouveaux accords pendant le vidage. Les propriétaires actuels continuent à émettre.

## Deux phases distinctes

| Phase | Départ et fin normale | Durée maximale |
|---|---|---:|
| Vidage | Refus de la demande éligible, jusqu’à sa prise ou son retrait | 16 383 cycles NET, soit 327,66 µs |
| Préparation de la réponse | Prise, jusqu’au dernier mot accepté en sortie FCS, abandon compris | 352 cycles NET, soit 7,04 µs |
| Masque continu | Enchaînement sans intervalle des deux phases | 16 735 cycles NET, soit 334,70 µs |

À expiration, le routeur rouvre les admissions sans effacer les engagements. Une nouvelle phase de vidage exige un cycle ouvert. La durée continue peut donc excéder la [limite de l’ancienne réservation](../../tx-latency-20261230/proof/README.md), qui ne comportait pas de vidage préalable. Les deux compteurs ont des rôles différents. La durée de 352 cycles limite la préparation, même si le serveur ne livre plus de mots. La marge au moment où l’arbitre Ethernet engage la trame se [mesure séparément](../balance/deadline.csv).

## Vérification formelle

Le [pilote](run.py) compare le routeur des trois profils scindés et ses connexions. [L’observateur](route.svh) recalcule la dette d’après les accords et les en-têtes transférés, suit les deux budgets de sondage indépendamment, puis mesure l’âge de chaque phase en comptant dans le sens opposé au circuit. Le port de métadonnées, les données délivrées aux deux familles et les blocages de consommateur font partie des contrôles.

Les [38 assertions](results.txt) passent par induction à profondeur quatre et les 14 objectifs de couverture sont atteints à profondeur neuf. Le banc garde les assertions du générateur. Dix copies fautives sont rejetées en vérification bornée, avec un contre-exemple pour chacune. Elles permettent entre autres la prise simultanée, omettent une entrée ou la sortie au même front, raccourcissent les délais et maintiennent le masque après la fin.

Les quatre hypothèses locales sont le profil suivi actif, l’absence d’accord concurrent pendant le masque, un retrait seulement avec une dette positive et un total après transfert représentable sur sept bits. Le [câblage et les producteurs](../credits/README.md) contrôlent les deux premières. La [composition des occupations](../balance/README.md) traite les deux autres sous les contrats des étages. Le reset peut intervenir à chaque cycle. La preuve autorise des valeurs de sondage sur huit bits et des blocages sans limite.

## Concurrence et limite de progression

Le [banc isolé](rounds.sv) fait tourner les 31 sous-ensembles non vides des cinq offres concurrentes. Les événements de fin sont programmés par le banc. Il n’instancie ni les producteurs ni le PHY. Les [496 réponses et 1 280 admissions concurrentes](rounds.csv) ont toutes rendu leur crédit sur 923 980 cycles. Le maximum de masque dans cette série est de 4 103 cycles. Une autre séquence atteint exactement les 16 735 cycles. Un reset en cours de vidage permet ensuite de reprendre avec un compteur nul.

**Une borne sur le masque ne garantit pas une borne sur l’attente du serveur.** Un contrôle prend la première place. À chaque réouverture, exactement 16 384 cycles plus tard, il termine pendant qu’un autre contrôle est admis. La dette reste à un malgré la progression de l’aval. Ce motif répété 32 fois reporte la réponse sur 524 289 cycles. Une fin dans la fenêtre suivante suffit pour que la réponse soit admise au cycle d’après. Il s’agit d’un contre-exemple à une garantie inconditionnelle au niveau du routeur. Sa réalisation sur la chaîne physique n’est pas établie.

Une [copie temporaire sans limite de vidage](service.py) sert la réponse après la première de ces réouvertures théoriques. En contrepartie, l’absence de fin maintient tous les autres flux masqués pendant les [524 288 cycles observés](service.csv) et peut les bloquer sans limite. Le candidat garde les deux délais. La priorité restante est de justifier la [progression requise de l’aval](../balance/README.md) en charge durable et face aux arrêts MII.

## Rejeu

Ces commandes utilisent les [variables du lot](../README.md#rejeu), SBY, Yosys, Z3 et Icarus.

```bash
python3 "$d/proof/run.py" "$top" "$work/proof" --same "$full" --same "$plain" | diff -u "$d/proof/results.txt" -
python3 "$d/proof/service.py" "$top" | diff -u "$d/proof/service.csv" -
```

Le second programme compare d’abord le circuit inchangé à `rounds.csv` puis lance la copie temporaire. Aucune source du projet n’est modifiée par les deux commandes.
