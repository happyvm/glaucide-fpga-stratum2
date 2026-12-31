# Alignement de la référence de retard et de l’étiquette TX

Sur les trois profils scindés v8, **les 18 bits de `lag_head` et les 76 bits de `cookie_head` proviennent de la même case, lue au même front SYS**. La référence correspond au premier mot accepté de la trame validée. Le [rejeu](run.py) compare le magasin généré des profils compact `58644945`, complet `8e70a230` et sans signature `29898eda` avant d’en vérifier une copie.

## Ce que prouve la file

Le [moniteur](queue.svh) suit une adresse physique arbitraire parmi 64. Il conserve indépendamment les pointeurs modulo 128, l’occupation et la frontière du préfixe périmé. Les mémoires réelles restent dans la preuve. À la validation, la case reçoit ensemble l’étiquette, la classe de réponse et la valeur d’`anchor` du premier mot accepté. Une trame d’un seul mot prend directement la valeur courante. Une fin en erreur annule la trame sans avancer le pointeur. Le [magasin](../../../../rtl/src/tx_words32.rs#L589-L611) réinitialise les pointeurs et les registres de lecture au reset SYS, tout en conservant le contenu physique des mémoires.

La lecture enregistrée rend la paire antérieure de la case, y compris si une écriture coïncide à cette adresse. **La tête logique est utilisable après un front SYS sur file non vide sans retrait.** L’intégration doit donc assurer à chaque `sfd_e` que le front précédent n’était pas un reset, que la file était non vide et qu’aucun retrait n’a eu lieu à ce front. En ouvrant l’entrée `sfd_e`, le témoin au pas 1 montre pourquoi cette condition compte. Un SFD artificiel dès le front suivant une insertion à vide peut encore voir l’ancienne paire. Ce scénario local ne démontre pas qu’un tel SFD arrive depuis le MAC.

La preuve laisse libres les notifications de SFD et de fin, la saturation du magasin de données, l’étiquette, les deux indicateurs de classification, `anchor`, `late` et `quarantine`. Hors reset, les fins valide et invalide sont exclusives. Un retrait suppose une file non vide. Un SFD suppose une tête présente sans SFD déjà enregistré. Le calcul du retard et le franchissement des domaines d’horloge sont vérifiés séparément.

Le rejet s’applique uniquement à une réponse avant son premier lancement. Il intervient si la tête est dans le préfixe périmé ou si `late` est actif au front de `sfd_e`. L’expiration reste mémorisée jusqu’au retrait. Une interruption après ce SFD ne change pas la décision pour cette tête.

## Résultats

| Vérification SYS | Assertions par induction | Témoins libres | Témoins dirigés |
|---|---:|---:|---:|
| File, tête et rejet | 24 | 13 | 3 |
| [Détection d’interruption](watchdog.svh) | 5 | 3 | 2 |
| **Total** | **29** | **16** | **5** |

- Les témoins de file passent par le remplissage au pas 64, la réutilisation de la case 0 au pas 66 puis son retour en tête au pas 129. Le dernier témoin vérifie la référence du moniteur. L’induction établit sa correspondance avec les deux mémoires. Le [banc Icarus](rotate.sv) lit directement les deux sorties sur 192 validations, avec 128 validations et retraits simultanés et un refus d’écriture à pleine capacité. Il force les notifications de retrait et les données de test sur une copie du seul magasin.
- Avec `tick` libre, le huitième échantillon SYS consécutif sans transition déclenche `gap`. La quarantaine couvre les 400 fronts suivants et se recharge à chaque nouvelle détection. Dans le témoin, elle reste active au pas 407 et tombe au pas 408.
- Les [résultats](results.txt) incluent 13 mutations détectées avec trace. Elles visent notamment les adresses de lecture et d’écriture, la capture du premier mot, le rejet avant ou après le SFD, le décompte des entrées périmées et la durée de quarantaine.

## Rejeu

Le pilote reprend [l’extracteur du magasin](../../tx-expiry-20261230/store/proof.py). Les propriétés vérifiées sont celles des deux moniteurs ajoutés au RTL. Yosys 0.66 et Z3 4.13.3 vérifient l’initialisation et l’induction à profondeur 4 pour la file et 10 pour la détection. Les séquences imposées servent uniquement aux témoins et au banc Icarus 13.0.

Depuis la racine du dépôt avec les outils dans le `PATH`, lancer les contrôles en série.

```sh
d=docs/reports/tx-deadline-20261230/queue
v=out/tx-deadline-20261230/v8
w=out/tx-deadline-20261230/queue
mkdir -p "$w"
python3 -B "$d/run.py" "$v/rtl/arty_top.v" "$w/check" \
  --same "$v/full/arty_top.v" --same "$v/plain/arty_top.v" \
  --mutations > "$w/results.txt" && diff -u "$d/results.txt" "$w/results.txt"
```
