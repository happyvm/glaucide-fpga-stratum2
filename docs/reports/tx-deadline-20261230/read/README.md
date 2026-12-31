# Rafraîchissement de la tête au SFD interne

**À chaque front SYS qui observe `sfd_e`, le front SYS précédent a bien lu une file non vide sans retrait.** L’indice `cookie_rd` est resté le même. Ce résultat local pour le magasin v8 fournit la précondition de la [preuve de file](../queue/README.md). En composant les deux résultats, la décision de retard utilise le `lag_head` de la tête courante, même après une insertion à vide ou le remplacement simultané de l’unique entrée. Un retrait au front **courant** reste permis.

Le [pilote](run.py) compare le module du magasin dans les trois Verilog v8, compact, complet et sans signature, puis vérifie la même source avec deux moniteurs. Les [résultats](results.txt) incluent les empreintes des trois fichiers.

## Hypothèses et causalité

Le [moniteur à deux horloges](read.svh) impose deux conditions.

1. Départ dans l’état initial du RTL, resets SYS et TX inactifs pendant la preuve.
2. À chaque `start` du domaine TX, une entrée validée existe dans la file des étiquettes. Il s’agit du [départ du premier mot du magasin](../../../../rtl/src/tx_words32.rs#L675), avant le préambule. Aucune ancienneté minimale de l’entrée n’est exigée.

Les horloges ont des phases et cadences libres dans le modèle numérique. Le banc ouvre `have`, `hlast`, `full`, `cookie_full` et `expire`. Il conserve le contrôle réel de départ, le premier SFD pendant `unres`, les bascules de résolution et le retour d’acquittement. Les entrées SFD et sous-alimentation du MAC restent libres. La preuve ne suppose ni durée de préambule ni absence de transition de SFD en vol.

- Une entrée prise en charge par TX produit au plus un changement de `t_sfd` via [`take_sfd`](../../../../rtl/src/tx_words32.rs#L695). Les [trois registres SYS](../../../../rtl/src/tx_words32.rs#L573) reprennent ce changement. La détection utilise [`sf2 ^ sf3`](../../../../rtl/src/tx_words32.rs#L428). Le [rafraîchissement](../../../../rtl/src/tx_words32.rs#L598) a ainsi le temps de relire la référence après une écriture à vide.
- Après une résolution, le [départ suivant](../../../../rtl/src/tx_words32.rs#L679) attend la parité d’acquittement. Le domaine SYS [avance la tête](../../../../rtl/src/tx_words32.rs#L651) au retrait. Il acquitte l’échec à ce front, ou le succès lors de l’envoi de l’horodatage. [Deux registres TX](../../../../rtl/src/tx_words32.rs#L781) reprennent cet acquittement. Le moniteur vérifie aussi que la tête n’a pas déjà reçu de SFD et que les retraits sont exclusifs et portent sur une file non vide.

## Composition des deux preuves

Le [lemme SYS](present.svh) conserve les deux pointeurs réels de sept bits, la qualification du commit et la saturation des 64 cases. Il ouvre `ok_e`, `bad_e` et `full`. Il vérifie la transition depuis une occupation légale, avec retrait seulement si une entrée existe, ainsi que l’initialisation et le reset SYS. La condition porte sur l’implication vérifiée. Aucune hypothèse formelle ne restreint ce banc.

Le second moniteur remplace l’occupation exacte par un bit `present`. À chaque front SYS, il applique la relation suivante.

```text
present_suivant = commit || (present && (!retire || has_tail))
```

Le lemme établit cette relation pour `present = (depth != 0)` et `has_tail = (depth > 1)`. Le moniteur multihorloge autorise les deux valeurs de `has_tail` à chaque pas. Il démontre pour toutes ces séquences que `retire` implique `present`. Ainsi, à partir de la file vide, un premier retrait à vide contredirait cette assertion sur le préfixe correspondant. On peut appliquer le lemme à chaque transition et reprendre la condition `readable` du [moniteur de file](../queue/queue.svh#L97). Cette composition concerne le moment de la lecture. La correspondance des contenus avec les 18 bits de retard et les 76 bits d’étiquette est établie séparément dans la preuve de file.

| Vérification | Assertions | Témoins |
|---|---:|---:|
| Occupation, induction SMT de profondeur 3 | 3 | 3 |
| Rafraîchissement, ABC PDR sans borne | 6 | 4 |

Les témoins incluent un SFD après remplacement à profondeur un, une coïncidence avec `bad_e` et une avec `commit`. Leurs pas décrivent le modèle abstrait, sans mesure de latence physique. Trois contrôles négatifs sur copies isolées violent chacun `assert(readable)` avec trace VCD. Ils substituent une détection directe de la transition brute, suppriment la condition d’acquittement ou relâchent l’hypothèse d’entrée présente au départ.

## Limites

L’association entre premier mot libéré et entrée validée reste une obligation d’intégration. La preuve ne suit pas les 1 024 mots, leur ordre ni les franchissements physiques. Elle ne démontre ni l’absence d’un ancien événement au sortir d’un reset désynchronisé ni le comportement pendant un redémarrage. L’application après reset dépend de la [barrière commune](../../../../rtl/hdl/arty_reset.v#L82) et du retour de tous les états dans la même époque. Aucun délai maximal de progression n’est établi.

## Rejeu local

Depuis la racine du dépôt avec Yosys 0.66, ABC, SBY 0.72 et Z3 4.13.3. Les contrôles sont exécutés en série.

```bash
set -euo pipefail
d=docs/reports/tx-deadline-20261230/read
v=out/tx-deadline-20261230/v8
w=out/tx-deadline-20261230/read
mkdir -p "$w"
python3 -B "$d/run.py" "$v/rtl/arty_top.v" "$w/replay" \
  --same "$v/full/arty_top.v" --same "$v/plain/arty_top.v" > "$w/replay.txt"
diff -u "$d/results.txt" "$w/replay.txt"
```
