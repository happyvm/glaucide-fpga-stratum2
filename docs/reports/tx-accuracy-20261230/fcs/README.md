# S02 · Le marqueur reste hors des octets transmis

Le [banc d’équivalence](miter.svh) compare deux exemplaires du même module FCS généré. Ils reçoivent les mêmes mots, les mêmes demandes de lecture et les mêmes resets. L’un a ses deux entrées de marquage à zéro, l’autre les reçoit librement.

Le [pilote](check.py) extrait le module de chacun des trois profils et exige leur identité. Il expose les 87 bits des six registres sans modifier leurs transitions. Les huit assertions passent par induction de longueur un dans Yosys SAT. Elles couvrent l’état complet, les signaux de transfert, la longueur, la fin de trame et le contenu du mot de sortie. L’induction retire les hypothèses du stimulus dirigé. La preuve concerne l’influence des deux entrées sur les données et le contrôle. Le calcul du CRC lui-même fait l’objet d’une [autre preuve](../../crc-word32-20261230/README.md).

L’unique différence de sortie possible est le bit 6 du mot de 38 bits, soit le bit 0 des données. Elle exige les deux autorisations, une sortie valide, `last=1`, `err=0` et `keep=1100`. Seuls les deux octets de poids fort sont alors transmis. Le marqueur ne fait donc partie ni du corps ni des quatre octets de FCS. Pour une trame de contrôle de même alignement, sa valeur est sans signification. Le [magasin](../queue/README.md) exige également une réponse serveur reconnue.

Les cinq témoins atteignent le marquage, les deux inhibitions séparées, une fin en erreur et une fin sur mot plein. Le stimulus dirigé utilise des mots à zéro et un dernier mot au pas 15. Il sert également aux trois altérations. Les [contrôles négatifs](results.txt) détectent la suppression de chacune des autorisations et le déplacement du marqueur dans les bits valides.

## Rejeu

Avec les [variables du lot](../README.md#rejeu), Python, Yosys et Z3.

```bash
python3 -B "$d/fcs/check.py" "$top" "$full" "$plain" "$work/fcs" | diff -u "$d/fcs/results.txt" -
```
