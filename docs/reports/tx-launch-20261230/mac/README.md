# Lancement du SFD sur le MAC MII TX

Le [profil scindé](../README.md) satisfait **31 assertions** par ABC PDR, dont 16 du Verilog généré et 15 du [moniteur](launch.svh). Les 13 objectifs de couverture sont atteints, dont 6 du MAC et 7 du moniteur. Les huit contrôles négatifs produisent chacun un contre-exemple et une trace VCD. Le [rejeu](run.py) extrait uniquement `arty_top_mii_tx`, avec le reset synchrone `rst_tx`. La preuve de sécurité ne contraint ni ce reset ni les entrées de trame.

## Ce que signifie le même front

Le moniteur recompte les quartets sur `tx_en` et `txd` sans utiliser le compteur ni l’état interne du MAC comme référence. Une trame commence par quinze quartets `0x5`, dont le dernier est la partie basse du SFD. Le seizième quartet est `0xD`.

- Juste avant un front TX E, le port anticipé `sfd` vaut `pre_sfd`. Il est actif exactement pendant la présentation du quinzième quartet.
- Le front E lance le seizième quartet si et seulement si `pre_sfd && !rst_tx` y est échantillonné. Après les mises à jour des registres, `tx_en` et `o_sfd` sont actifs et `txd` vaut `0xD`. La propriété synchrone lit ces résultats à l’échantillon E+1. Le [banc Icarus](edges.sv) les lit aussi 1 ns après E, avant le prochain front utile.
- Un `0xD` dans le corps ne déclenche jamais une seconde indication. Chaque impulsion ne couvre qu’un seul front utile, même si le niveau électrique reste haut plus longtemps pendant une suspension d’horloge.
- Un reset échantillonné en E annule le lancement, y compris si `pre_sfd` est déjà haut. Un reset au front suivant efface les sorties après le lancement. Les témoins couvrent ces deux cas, la reprise, deux lancements, un `0xD` de corps immédiatement après le SFD et l’underrun.

Le contrat historique vérifié par `--registered` conserve le port `sfd` égal à `o_sfd`. Ce mode contrôle séparément le lancement interne par `pre_sfd`. Conserver cette distinction pour les profils dont le port ne doit pas changer.

## Résultats locaux

| MAC extrait | Assertions PDR | Couverture Z3 | SHA-256 du module avec LF final |
| --- | ---: | ---: | --- |
| V4 compact, complet et sans clés, port anticipé | 31/31 | 13/13 | `8c0b7dfc5af109c4e41808e4449afaefaa382c0b33752451d819b6b6d51834a4` |
| V3 compact, complet et sans clés, port enregistré | 31/31 | 13/13 | `64abd248e62ca7d412f24a8f80886375355cad4223e2b55ac4d008c93dcd9b20` |

La [recette SBY](launch.sby) utilise ABC PDR pour la preuve non bornée. Le script contrôle le nombre de propriétés dans le RTLIL puis dans le vecteur de propriétés AIGER. La recherche de témoins rapide utilise des [stimuli dirigés](witness.sv) sur 92 pas. Le profil compact v4 atteint aussi les mêmes 13 objectifs avec les entrées libres au pas 84, depuis les registres initialisés. Le script vérifie les résultats XML et la présence des traces.

[Les mutants](mutate.py) retardent le port, ajoutent une détection dans le corps, élargissent l’impulsion, anticipent le lancement, suppriment la marque, le quartet D ou `tx_en`, ou ignorent le reset au lancement. Les contre-exemples apparaissent entre les pas 38 et 41 sur les 46 explorés au maximum par ABC BMC3, avec restitution VCD par Z3.

Le [banc complémentaire](edges.sh) vérifie [cinq séquences](edges.csv) sur le port anticipé. Il envoie des octets `0xDD` afin de garder la même valeur de quartet juste après le marqueur. Les scénarios 0 à 4 couvrent la marche normale, un arrêt TX de 100 µs juste avant ou juste après le lancement, puis un reset au front E ou au front suivant. Le compteur de lancements donne 2, 2, 2, 1 et 2.

Ces résultats ne couvrent pas le magasin, sa capture à 100 MHz, les traversées d’horloge, la disponibilité du signal sur la carte, le comportement du PHY ou les horodatages NTP.

## Rejeu

Définir `top`, `full` et `plain` avec les chemins des trois profils v4, puis `before` avec le compact v3 pour le contrôle historique. Depuis ce dossier, avec SBY 0.72, Yosys 0.66, ABC, Z3 4.13.3 et Icarus. Tous les répertoires de résultats sont régénérables.

```sh
set -eu
work=$(mktemp -d)
python3 -B run.py "$top" "$work/launch" --same "$full" --same "$plain"
python3 -B mutate.py "$work/launch"
python3 -B run.py "$top" "$work/free" --free-cover
python3 -B run.py "$before" "$work/registered" --registered
bash edges.sh "$top" "$work/edges" | diff -u edges.csv -
```
