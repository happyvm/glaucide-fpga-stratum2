# Du lancement du SFD à la confirmation

**Le magasin prend le SFD au front TX qui lance le quartet `0xD`.** Il n’a plus à attendre le front TX suivant pour signaler cette prise à l’horloge système. Les [huit traces](tail.csv) conservent les pas de résolution et de fin de trame de [X02](../../xleave-20261230/tail/results.csv).

Le [pilote](run.py) réutilise les bancs de [capture](../../xleave-20261230/capture/monitor.svh) et de [continuité](../../xleave-20261230/tail/monitor.v). Il génère les moniteurs adaptés dans le répertoire de travail. Les [résultats](results.txt) identifient les trois Verilog scindés examinés. Les cinq modules extraits du profil compact, le canal de sortie et le raccordement du MAC sont identiques dans les profils à métadonnées complètes et sans signature. Le pilote contrôle aussi les connexions TX entre `arty_top`, `core` et `tx_path`.

## Prise et fin de trame

L’induction Yosys conserve le [magasin](../../../../rtl/src/tx_words32.rs#L585), les deux canaux, le dépaqueteur et le [MAC](../../../../rtl/src/mii_tx.rs#L181). Hors reset, `take_sfd == tsfd` et la valeur de `take_sfd` au front précédent vaut `o_sfd`. Le compteur de préambule passe de 15 à 16, avec `TX_EN` actif et `TXD` passant de `0x5` à `0xD`. La [preuve du MAC](../mac/README.md) vérifie séparément le lancement et le reset.

Dans le CSV, `launch` et `take` valent 39, puis `sfd` vaut 40. Le pas 39 échantillonne les entrées du front de lancement. Le pas 40 lit les registres mis à jour par ce même front. Si `clk_tx` s’arrête juste après le lancement, la bascule `t_sfd` a donc déjà changé d’état.

| Hypothèse de disponibilité | Assertions | Induction |
|---|---:|---:|
| `gaps`, trous autorisés | 78 | k = 2 |
| `continuous`, `busy → have` | 82 | k = 2 |

Les [hypothèses X02](../../xleave-20261230/tail/scope.md) restent en vigueur. Les mots transférés décrivent des trames de 64 à 1 518 octets FCS inclus. Pour 94, 114 ou 134 octets, `ok` survient après la fin normale ou au plus huit périodes avant la chute de `TX_EN`, soit 320 ns à 25 MHz si les fronts se poursuivent. Dans le témoin de 94 octets, un dernier mot au pas 221 conduit à `end_ok` à 228 puis `ok` à 237. Au pas 222, la trame échoue sans confirmation. Les trois mutations X02 doivent toujours exposer une coupure après un faux succès.

## Capture et résolution entre horloges

Les 26 assertions passent par ABC PDR en mode multihorloge. Le moniteur suit les événements TX sur une référence indépendante. Après la prise du SFD, le premier front système qui observe la nouvelle valeur de la bascule compte pour un. Le troisième front déclenche la [capture](../../../../rtl/src/tx_words32.rs#L373). Le moniteur vérifie le même délai pour la résolution en succès ou en échec.

La correction nominale passe de 258 à 86 unités de 2⁻³² s, soit environ 20 ns à retrancher depuis que le front TX supplémentaire de 40 ns a disparu. Le contrôle utilise `time_rw[95:32] − 86` modulo 2⁶⁴. Si `sfd_e` et `ok_e` arrivent ensemble, la résolution utilise la capture de ce front. Sinon, elle conserve celle du SFD. Les 140 bits de la confirmation restent stables jusqu’au transfert. Un échec ne publie aucune confirmation.

Les quatre témoins Z3 couvrent la capture simultanée au succès avec un temps distinct de la capture précédente, un envoi côté client, un envoi côté serveur et un envoi après erreur et attente du consommateur. Les trois envois ont un cookie non nul. La recherche de témoins commence au pas 66 sur 86 pas possibles. Les pas de couverture ne mesurent aucune latence physique. Deux copies temporaires du circuit réintroduisent le biais de 258 ou avancent `sfd_e` d’un front système. Chacune doit faire échouer l’assertion visée et fournir une trace VCD.

La preuve de capture part de l’état initial sans reset ultérieur. Les deux horloges sont libres. Les entrées `have`, `hlast` et `cookie_head` remplacent les sorties des RAM. L’identité de la trame en mémoire, la métastabilité, la précision UTC et la reprise après un arrêt ne sont pas prouvées ici. Un arrêt sans reprise peut encore empêcher la résolution ou la fin de la trame. Les deux preuves établissent des propriétés locales de sécurité.

## Rejeu

Depuis ce dossier, définir `top`, `full` et `plain` comme pour le [banc MAC](../mac/README.md). Outils utilisés avec Python 3.14, SBY 0.72, Yosys 0.66, ABC et Z3 4.13.3.

```sh
set -eu
work=$(mktemp -d)
python3 -B run.py "$top" "$work" --same "$full" --same "$plain"
diff -u tail.csv "$work/tail.csv"
cat "$work/results.txt"
```
