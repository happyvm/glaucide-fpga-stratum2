# R02 · Extensions NTP du profil mixte

**1er janvier 2027 · X1 et X2 clos hors carte pour la v1.** Le serveur mixte sert les requêtes claires de 48 octets et les requêtes signées avec ou sans extensions. Un client qui ajoute une extension à sa requête claire reste sans réponse, même si le champ est valide. Le cas le plus simple est un complément de somme de 28 octets, pour un total de 76. Aucun changement de comportement n’a été apporté au RTL.

Les [120 scénarios rejoués après DAD](../../r02-nd6-20270101/dad/extensions/README.md) donnent le même relevé sur les trois nouveaux tops. L’ancien banc MII décrit ici précède le contrôle d’unicité et suppose l’activation immédiate des adresses.

## X1 · Compatibilité des requêtes en clair

| Charge NTP reçue par le serveur | Mixte compact et SFD | Sans clés |
|---|---|---|
| 48 octets en clair | Réponse de 48 octets | Réponse de 48 octets |
| 76 octets en clair, champ opaque ou complément de somme valide | Silence | Réponse de 48 octets |
| 84 octets en clair, champ de 36 octets | Silence | Réponse de 48 octets |
| 84 octets signés, champ de 16 octets + suffixe de 20 octets | Réponse de 68 octets | Silence sur ce vecteur |
| 92 octets en clair, champs de 16 et 28 octets | Silence | Réponse de 48 octets |
| 92 octets signés, champ de 24 octets + suffixe de 20 octets | Réponse de 68 octets | Silence sur ce vecteur |

Ces observations valent pour les en-têtes et les admissions du [banc MII](mii/README.md). Les tailles excluent UDP. À longueur totale identique, la position de fin des champs change. Le [serveur](../../../../rtl/src/ntp_server32.rs#L537) mixte réserve les vingt derniers octets d’une requête longue candidate à la signature. Un échec ne relance pas le traitement en clair. Le [client amont](../../../../rtl/src/ntp_client32.rs#L975) suit indépendamment la configuration de son association. Un amont configuré en clair peut renvoyer des extensions valides.

La [RFC 7822 §3](https://www.rfc-editor.org/rfc/rfc7822.html#section-3) recommande d’ignorer un type inconnu et permet le rejet du paquet par politique. Le filtre mixte est plus restrictif, car il exclut également le complément de somme en clair. La [RFC 7821 §3.2.4](https://www.rfc-editor.org/rfc/rfc7821.html#section-3.2.4) recommande de l’ignorer après contrôle UDP. Le profil sans clés valide les longueurs génériques, avec au moins 16 octets par champ, alignement sur quatre et au moins 28 pour le dernier. Il ne valide pas toute la sémantique du type expérimental.

**Décision X1 du 1er janvier 2027.** La v1 conserve la limite de 48 octets de charge NTP pour les requêtes claires du serveur mixte, en IPv4 comme en IPv6. La [preuve du chemin clair](format/README.md) et les [essais MII](mii/README.md) confirment le comportement retenu. La clôture de X1 accepte cette limite d’interopérabilité. Les fiches [ntp-27 et ntp-28](../registre.md#rfc-7821) et [ntp-30](../registre.md#rfc-7822) conservent le verdict « limité ».

## X2 · Messages signés

Le [serveur](../../../../rtl/src/ntp_server32.rs#L989) et le [client](../../../../rtl/src/ntp_client32.rs#L1618) contrôlent le type uniquement en début de champ. Les [deux nouvelles régressions](signe/README.md) placent `0x2005` successivement aux trois positions d’une chaîne signée, y compris dans une réponse amont DENY. Le message est écarté et le sondage reste utilisable. Le témoin portant les mêmes octets dans le corps d’un champ opaque passe. Ce comportement applique la séparation de la [RFC 7821 §3.4](https://www.rfc-editor.org/rfc/rfc7821.html#section-3.4).

La vérification porte sur l’en-tête et tous les champs jusqu’au suffixe, selon la [RFC 8573 §3](https://www.rfc-editor.org/rfc/rfc8573.html#section-3). L’identifiant de quatre octets et l’étiquette de seize octets sont hors du message couvert. La réponse signée fait toujours 68 octets. Aucun champ d’extension n’est émis. Aucun couple de types reconnus n’impose des algorithmes incompatibles. Réexaminer ce point si un tel type est ajouté. Les essais utilisent des correspondants synthétiques. La distribution des clés reste une condition d’exploitation.

## Résultats et limites

- La [preuve du chemin clair](format/README.md) établit douze assertions par induction sur chacun des deux serveurs mixtes. Huit exemples Icarus contrôlent les transferts de 48 et 76 octets. Les [trois contrôles SAT](../extensions.txt) couvrent le découpage des champs. Ces preuves locales ne certifient pas à elles seules des messages entiers.
- Les [20 tests Rust ciblés](signe/rust.txt) et la [co-simulation Rust/Verilog](cosim.csv) se recoupent. Cette dernière porte sur 27 tests et 1 025 bancs, dont les deux nouveaux tests et les cas à la MTU. Le [rejeu RFC](../../rfc-20261230/README.md) les replace dans l’inventaire du projet.
- Les [120 simulations MII](mii/results.csv) totalisent 320 requêtes, 248 réponses conformes au modèle, 72 silences prévus et 200 témoins de reprise réussis inclus dans les réponses. Les deux familles IP sont testées à froid. Les tests d’amonts signés utilisent les configurations Rust dédiées. Le profil France conserve ses quatre amonts IPv4 en clair.

## Rejeu local

Utiliser les Verilog privés du [candidat D1](../discipline/integration/confirmation/floor39/README.md#rejeu) et le même jeu de clés synthétiques pour les deux versions mixtes. `W` désigne le répertoire de cette génération. Le troisième fichier est le témoin sans clés. Aucune commande ci-dessous ne lance Vivado, ne programme la carte ou n’émet sur le réseau. Prévoir les dépendances Rust locales, Python, Verilator, Icarus, Yosys, SBY, Z3 et [fst2tb](../../../../tools/cosim/replay.py).

```bash
set -euo pipefail
umask 077
X="$PWD/docs/reports/r02-20270101/extensions"
COMPACT="$W/rtl/arty_top.v"
SFD="$W/synth/rtl/arty_top.v"
PLAIN="$W/plain/arty_top.v"
(cd "$W" && sha256sum -c "$X/inputs.sha256")
WORK=$(mktemp -d "$PWD/out/r02-x12.XXXXXXXX")
export TMPDIR="$WORK" PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden:${PYTHONPATH:-}"
unset PYTHONOPTIMIZE
bash "$X/format/replay.sh" "$COMPACT" "$SFD" "$PLAIN"
bash "$X/mii/replay.sh" "$COMPACT" "$SFD" "$PLAIN"
bash "$X/cosim.sh" "$WORK" | diff -u "$X/cosim.csv" -
```
