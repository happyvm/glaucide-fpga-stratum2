# R02 · Preuve du cache NUD et du retour des événements

**1er janvier 2027 · Les quatre banques respectent les délais, le choix de la cible et la limite de trois départs.** Le [relevé](results.txt) distingue 119 assertions du cache, quatre sur le retour enregistré et une sur l’émission UDP du client vérifiée sur chacune des deux variantes de son module. Les preuves par induction à profondeur 3 utilisent les compteurs réels à 50 MHz, sans hypothèse sur les entrées des modules.

## Chemin vérifié

Le [pilote](prove.py) contrôle les raccordements dans les trois cœurs France générés, compact mixte, diagnostic SFD et témoin sans clés. Le cache et la voie de retour sont identiques dans les trois. Le client compact et celui sans clés sont identiques. La version instrumentée du client est vérifiée séparément.

- Sur le [client](../../../../../rtl/src/ntp_client32.rs), le bit d’utilisation vaut exactement la conjonction de validité et d’acceptation de la requête UDP IPv6.
- Le [banc de retour](feedback.svh) réunit les instances générées de l’émetteur, du canal et du récepteur. Chaque échantillon de quatre bits arrive au front suivant, sans blocage. Au démarrage et après réinitialisation, la réception est vide et ses sorties valent zéro.
- Pour le [cache](../../../../../rtl/src/nbr_cache.rs), le [moniteur commun](cache.svh) et le [modèle par banque](bank.svh) recalculent les décisions à partir des entrées et registres visibles. Ils conservent les contrôles d’unicité, de remplacement de MAC, du rôle de routeur, de lecture avant écriture et de priorité de la purge.

| Étape | Propriété vérifiée au cache |
|---|---|
| REACHABLE | Le seuil retenu à la confirmation est de 16 à 45 impulsions du diviseur de 50 000 000 fronts. L’entrée passe à STALE au seuil. Sans utilisation active, son âge sature à 128, ce qui interdit tout résultat positif et toute réactivation par simple actualisation. |
| DELAY | Seule l’utilisation de la dernière entrée lue, encore valide et STALE, arme le délai de 250 000 000 fronts. Les lectures seules et les nouvelles utilisations en cours de vérification ne réarment rien. L’âge reste nul durant la vérification. |
| PROBE | L’offre contient exactement l’IP et la MAC de la banque échue choisie. L’acceptation mémorise la banque proposée au cycle précédent. Seul le retour SFD attribué à cette banque incrémente son compteur et arme 67 108 864 fronts, soit 1,34217728 s. |
| Confirmation ou remplacement | Une annonce sollicitée acceptée, un changement effectif de MAC ou une purge annule la vérification. Un départ déjà engagé ne consomme alors aucune tentative de la nouvelle entrée. |
| Abandon | Après la troisième attente complète, la banque expire à la frontière RX signalée, sauf commande simultanée pour cette adresse. Une nouvelle résolution peut réinstaller la cible. Aucune quatrième sonde n’est offerte pour cette tentative. |

Le modèle fait tourner le masque des banques éligibles, isole le premier bit et remet le résultat dans l’ordre physique. À chaque acceptation d’une autre banque, le rang d’une banque restée éligible diminue strictement. Le rang initial est au plus trois. **Trois autres acceptations peuvent donc la précéder au maximum.** Cette borne suppose des acceptations successives. Elle ne limite pas la durée d’un blocage de l’émetteur.

## Témoins et limites

Les [16 témoins directs](cover.svh) gardent les compteurs réels. Trois bancs de couverture distincts raccourcissent uniquement les délais indiqués.

| Banc | Témoins | Modification et résultat |
|---|---:|---|
| [Départs et confirmations](flow.svh) | 11 | DELAY et attente après SFD ramenés à quatre et trois fronts. Réponses avant, pendant ou après un départ, changement de MAC, répétition non sollicitée et confirmation à la dernière échéance. |
| [Rotation](rotation.svh) | 4 | Mêmes délais raccourcis. Quatre banques simultanément éligibles, douze départs dans l’ordre circulaire avec IP et MAC distinctes puis expiration des quatre banques. |
| [Vieillissement](aging.svh) | 6 | Une impulsion du diviseur à chaque front. Passage à STALE au seuil de 30, dernière lecture à 127, échec à 128, simple actualisation ignorée et nouvelle résolution acceptée. |

Les dix contrôles négatifs travaillent sur des copies en mémoire et exigent l’échec de la propriété prévue. Ils distinguent les deux événements de l’émetteur, l’utilisation d’une simple lecture, les chargements des deux délais, le curseur, la cible, le comptage avant départ, l’annulation, le budget de tentatives et la frontière RX.

La preuve locale distingue le retour d’acceptation, le retour SFD et l’autorisation d’expirer. L’origine physique de ces événements, la validation des paquets et le déroulement du client entre lecture et émission restent hors de ce banc. Les 37 témoins décrivent des traces atteignables dans leurs modèles respectifs.

## Rejeu

Depuis la racine du dépôt avec SBY 0.72, Yosys 0.66 et Z3 4.13.3. La variable `ND` désigne le répertoire privé des trois générations.

```bash
set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1
F=docs/reports/r02-nd6-20270101/nud/formal
W=$(mktemp -d "$PWD/out/nud-proof.XXXXXXXX")
python3 "$F/prove.py" "$ND/rtl/arty_top.v" "$ND/synth/rtl/arty_top.v" "$ND/plain/arty_top.v" "$W" > "$W/results.txt"
diff -u "$F/results.txt" "$W/results.txt"
```
