# S02 · Conservation du mode jusqu’à la fin du FCS

Entre deux resets NET, une réponse en attente de son dernier mot de FCS garde le mode choisi au transfert de l’octet 40. Une autre trame peut se terminer pendant cet intervalle. Sa fin ne rend pas le crédit de la réponse en cours.

Le [pilote](check.py) extrait le canal de réponse à deux places et le routeur des trois [profils MII](../profiles.csv). Il vérifie l’identité de ces modules et contrôle des expressions du serveur ainsi que les connexions du canal, du marqueur, du suivi des engagements et de la fin du FCS. Le [banc](lifetime.svh) modélise le reste du circuit.

- La source avance d’un mot de 32 bits par transfert accepté. Elle peut se bloquer entre deux mots. Chaque réponse compte 12 ou 17 mots et peut porter une erreur sur le dernier. Le mode, libre pour chaque réponse, est enregistré au onzième mot.
- Les métadonnées et les disponibilités sont libres. Les cinq classes concurrentes peuvent obtenir des accords même pendant une réservation. Les deux valeurs de délai des sondes sont non nulles exactement lors d’un accord.
- Chaque fin consomme un engagement de la bonne classe. Une fin serveur exige que le routeur ait déjà livré le dernier mot de la réponse. Il y a au plus une fin par cycle. Le total, nouveaux accords compris avant tout retrait, est supposé inférieur ou égal à 64. Les [contrats de comptage](../../tx-admission-20261230/balance/README.md) donnent une borne de 27 sous leurs propres hypothèses.

Les six assertions contrôlent l’admission unique, la capture du mode, sa stabilité, la livraison du dernier mot, la valeur à la fin du FCS et la limite de deux mots de la réponse suivante. Le routeur attend que tous les engagements soient soldés. Le canal peut donc se remplir de deux mots mais la réponse suivante ne peut pas atteindre son onzième mot.

ABC PDR vérifie les assertions sans limite de profondeur. Les six témoins couvrent les deux valeurs du mode, un abandon, une réponse longue avec en-tête IPv6 et deux fins avec le canal rempli par la réponse suivante. Les [trois altérations](results.txt) autorisent une admission anticipée, raccourcissent la réponse à neuf mots ou réécrivent le mode dès le premier mot. Chacune produit un contre-exemple en moins de 30 pas avec Z3.

La preuve ne garantit aucun délai de service. L’attribution des fins, les longueurs et la séquence de mots restent des contrats du modèle. La vérification des raccordements par lecture du Verilog ne démontre pas à elle seule que ces contrats tiennent dans toute la chaîne. Les [80 réponses simulées](../mode/README.md) suivent le marqueur au-delà du FCS.

## Rejeu

Avec les [variables du lot](../README.md#rejeu), Python, SBY, ABC, Yosys et Z3.

```bash
python3 -B "$d/hold/check.py" "$top" "$full" "$plain" "$work/hold" | diff -u "$d/hold/results.txt" -
```
