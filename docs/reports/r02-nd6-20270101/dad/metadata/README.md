# R02 · Source IPv6 des sollicitations DAD

**1er janvier 2027 · Les profils France compact et diagnostic SFD passent les 33 preuves séquentielles et détectent les dix altérations prévues.** Le [relevé](channels.txt) est identique sur les deux profils. Les 32 vérifications combinatoires de métadonnées et celle du préfixe IPv6 passent aussi sur ces deux tops et sur le témoin sans clés. Les 34 modèles extraits, dont les 33 comparaisons de files, sont identiques entre les trois tops.

Le profil France doit pouvoir transmettre la source non spécifiée `::` à travers trois files. Le [compactage des métadonnées](../../../../../rtl/src/bin/top_gen/metadata.rs) employait un bit pour distinguer l’adresse de lien de la globale. Avec les deux adresses du profil France, il aurait remplacé `::` par l’adresse globale. La somme ICMPv6 préparée pour `::` ne correspondrait alors plus à la source du paquet.

Le générateur sélectionne deux bits de l’adresse quand le profil active le DAD. Le premier identifie une des adresses locales. Quand ce bit vaut zéro, un bit à un de l’autre adresse la distingue de `::`. Le profil France utilise les bits 25 et 0, numérotés depuis le poids faible. Les codes sont `11` pour l’adresse de lien, `01` pour la globale et `00` pour la source non spécifiée.

| File de sortie | Bits par entrée avant | Bits par entrée avec DAD |
|---|---:|---:|
| `ie6r` · messages ICMPv6 | 194 | 195 |
| `ic6r` · messages et erreurs ICMPv6 | 194 | 195 |
| `a6r` · sortie de l’arbitre IPv6 | 195 | 196 |
| `ut6r` · UDP seul | 179 | 179 |

Les trois files de deux places ajoutent six bits de stockage logique au total. Le coût après placement reste à mesurer.

## Portée

Le [contrôle combinatoire](../../../../../tools/formal/arty_metadata.py) vérifie que chaque descripteur admissible ressort à l’identique et que la sortie inactive vaut zéro. L’option `--require-dad` inclut `::` indépendamment des largeurs des files. Les trois sources sont possibles pour toutes les longueurs et les deux valeurs de Hop Limit admises, y compris avec les deux sélections de l’arbitre. Le chemin UDP seul reste limité aux deux sources locales.

Le [contrôle séquentiel](../../../store-20261231/channels.py) compare chaque file au modèle sans compactage. Il vérifie l’initialisation et la conservation de l’invariant sur une transition arbitraire, y compris sous blocage aval. Les trois nouveaux contrôles négatifs remplacent chacun la source `::` valide par `::1` dans une seule file tout en préservant les adresses locales et l’état inactif. Ces contrôles ne démontrent ni le déclenchement de la sonde ni le délai avant affectation.

Sur le [top compact D1](../../../r02-20270101/discipline/integration/confirmation/floor39/README.md), les contrôles historiques passent avec les deux adresses locales et les sept altérations de référence sont détectées. Le même top échoue comme prévu lorsque la preuve exige en plus `::`.

## Rejeu

Avec Python 3 et Yosys, depuis la racine du dépôt, fournir les deux Verilog générés du candidat France.

```bash
bash docs/reports/r02-nd6-20270101/dad/metadata/replay.sh "$COMPACT" "$SFD"
```
