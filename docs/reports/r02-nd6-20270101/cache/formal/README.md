# R02 · Mise à jour des quatre entrées du cache IPv6

**1er janvier 2027 · Les 52 assertions passent par induction à profondeur 3, sans hypothèse sur les entrées.** Le [relevé](results.txt) contient les empreintes du module et des modèles, 16 témoins directs, 4 témoins d’expiration avec temps accéléré et 6 contrôles négatifs. Le cache est identique sur les trois profils France, compact mixte, diagnostic SFD et témoin sans clés.

## Contrat vérifié

Le [pilote](prove.py) extrait le [cache](../../../../../rtl/src/nbr_cache.rs) du Verilog généré. Il contrôle les raccordements dans le cœur et les largeurs des interfaces, dont les 182 bits de la commande et les 50 bits du résultat de lecture. Les profils doivent fournir le même module. Le [moniteur commun](cache.svh) et le [modèle appliqué à chaque entrée](bank.svh) calculent l’état suivant à partir des entrées du module et de ses registres. Ils n’utilisent pas ses décisions internes de mise à jour.

| Événement | Effet attendu hors purge |
|---|---|
| Fin de résolution avec MAC, cible absente ou expirée | Réutilisation de la case expirée de cette cible ou allocation au pointeur circulaire pour une nouvelle cible. Âge nul. L’annonce fixe les bits STALE et routeur. |
| Actualisation seule, cible absente ou expirée | Aucune allocation, aucun rajeunissement, aucun déplacement du pointeur. |
| Annonce avec nouvelle MAC et O=0 | L’ancienne MAC et le rôle de routeur restent inchangés. Une entrée confirmée passe à STALE. Une entrée déjà STALE le reste. |
| Annonce avec nouvelle MAC et O=1 | Remplacement et âge nul. L’entrée est provisoire si S=0 et confirmée si S=1. |
| Annonce sans option ou avec la MAC déjà mémorisée | Le rôle de routeur suit R. Si S=1, retour à l’état confirmé et âge nul. Si S=0, état de joignabilité et vieillissement conservés. |
| Sollicitation avec nouvelle MAC source | Remplacement, passage à STALE et âge nul. Conservation du rôle de routeur. |

Les règles d’une entrée complète s’appliquent aussi à une fin de résolution si la case est encore utilisable. Les quatre adresses présentes restent distinctes, même après expiration des cases. Une lecture simultanée rend l’ancienne MAC et l’ancien rôle, ou deux valeurs nulles sur échec. La purge gagne sur toute écriture. Elle est libre dans la preuve locale et câblée à zéro dans les profils contrôlés.

Le compteur de chaque case sature à 128. L’entrée reste lisible sur le front qui fait passer son âge de 127 à 128. La première lecture acceptée en STALE porte l’âge au moins à 122 sans effacer le bit. Les autres lectures ne repoussent pas l’échéance. Une lecture bloquée par la sortie ne réduit pas le délai restant. Une écriture qui rajeunit l’entrée l’emporte sur le vieillissement et sur la lecture de l’ancienne MAC.

## Témoins et contrôles négatifs

La preuve garde le diviseur réel de 50 000 000 fronts et les quatre compteurs d’âge. Les [16 témoins directs](cover.svh) utilisent le même diviseur. Ils couvrent notamment les lectures sur le front d’une annonce, la purge simultanée, le retrait du rôle de routeur avec et sans option, la quatrième case et le remplacement quand les quatre cases sont occupées. Les témoins imposent la forme normale des commandes dans le prédicat de couverture seulement.

Dans une copie séparée, le diviseur produit une impulsion par front pour les [quatre témoins de frontière](expiry.svh). Ces témoins atteignent une dernière lecture à 127 puis les cas d’entrée expirée à 128, avec une annonce, une sollicitation ou une fin de résolution.

Les six lignes `FAIL expected` correspondent aux copies volontairement modifiées. Le pilote exige à chaque fois l’échec de la propriété prévue. Il détecte l’allocation sur simple mise à jour, l’allongement du délai de première utilisation, la perte du marquage STALE, le maintien du rôle de routeur, le refus de remplacement et la modification d’une entrée expirée. Seul ce dernier contrôle négatif utilise le diviseur accéléré.

## Portée

Les propriétés portent sur l’interface du cache à 50 MHz. Elles ne démontrent ni la validité d’un paquet reçu, ni la commande produite par ICMPv6, ni le choix du prochain saut par le client. Le bit STALE et l’âge borné représentent la politique actuelle. Ils ne constituent pas une vérification active de joignabilité.

## Rejeu local

Depuis la racine du dépôt avec SBY 0.72, Yosys 0.66 et Z3 4.13.3. Les sources générées restent dans le dossier privé indiqué par `ND`.

```bash
set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1
F=docs/reports/r02-nd6-20270101/cache/formal
W=$(mktemp -d "$PWD/out/cache-proof.XXXXXXXX")
python3 "$F/prove.py" "$ND/rtl/arty_top.v" "$ND/synth/rtl/arty_top.v" "$ND/plain/arty_top.v" "$W" > "$W/results.txt"
diff -u "$F/results.txt" "$W/results.txt"
```
