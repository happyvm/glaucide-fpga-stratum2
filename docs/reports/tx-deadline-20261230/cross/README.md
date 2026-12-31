# S02 — Retour de l’annulation décidée au lancement

**Le magasin peut annuler une réponse pour retard au SFD sans expiration préalable.** Si E est le front TX prenant le SFD interne, une réponse toujours en cours au front E+3 reçoit alors `mute`. Le MAC présente à ce front le demi-octet haut du premier octet. La décision reste stable jusqu’à la résolution. Un rejet ne donne aucune confirmation de succès.

Le [pilote](replay.py) extrait le Verilog compact v8 et vérifie l’identité du chemin testé avec les profils complet et sans signature, y compris les quatre raccordements de `mute`. Il réutilise les bancs de [phase, capture et fin de trame](../../tx-expiry-20261230/store/README.md) et remplace le moniteur du retour entre les horloges. Les [résultats](results.txt) identifient les trois sources.

| Périmètre | Moteur | Assertions | Témoins |
|---|---|---:|---:|
| Phase TX observée par SYS | ABC PDR | 5 | 3 |
| Décision puis retour de `mute` | ABC PDR | 13 | 7 |
| Capture et publication | ABC PDR | 30 | 5 |
| Fin de trame avec interruptions d’alimentation | SAT Yosys, induction de profondeur 2 | 99 | |
| Fin de trame avec mots toujours disponibles après libération | SAT Yosys, induction de profondeur 2 | 103 | |

## Décision de rejet

Le [magasin](../../../../rtl/src/tx_words32.rs) tient compte de `pending` avant le lancement et de `late` au seul front SYS qui observe le SFD. Le [moniteur](cross.svh) conserve les rejets décidés avant ce front, puis fige une référence jusqu’au retrait de la tête. Une réponse ponctuelle et une trame hors réponse restent éligibles en l’absence de rejet antérieur. Le témoin `deadline_only` exige une réponse, un retard, `pending = 0` et l’absence de rejet antérieur. Le témoin de résolution au pas 148 exige en plus que `pending`, `quarantine` et `underrun` sont restés à zéro depuis l’état initial. Il atteint `bad` sans `ok`. Cette restriction sélectionne un témoin et laisse intacte la preuve générale. Les pas de couverture sont ceux du modèle multihorloge.

Dans cette trace, `expire` est enregistré au pas 25. Les bascules `cancel1` et `cancel2` le reprennent aux fronts TX des pas 28 et 36. Le MAC échantillonne donc l’annulation au pas 44, trois fronts TX après le lancement au pas 20.

La preuve de phase autorise les deux horloges libres. Celle du retour requiert au moins trois échantillonnages SYS du niveau issu d’un front TX avant le front TX suivant. Une pause TX est possible. Le modèle démarre dans l’état initial, resets inactifs. Les séquences d’horloges imposées par `DIRECTED` servent exclusivement aux témoins et aux contre-exemples. Les entrées `have`, `hlast`, `pending`, `reply` et `late` restent symboliques. Ce contrôle porte sur l’usage du résultat du comparateur. La production de ce résultat, le contenu de la file et le choix du seuil sont étudiés séparément.

## Effet aux broches

La capture ouvre `expire` à l’entrée du synchroniseur. Un échec entraîne un retrait sans publication, tandis qu’un succès publie l’étiquette et le SFD corrigé de 86 unités NTP. Le banc de fin de trame reprend les deux propriétés de maintien de `mute` prouvées entre horloges et les [hypothèses de longueur et d’alimentation](../../xleave-20261230/tail/scope.md).

Le rejeu compare octet par octet les [huit traces de fin de trame](../../tx-expiry-20261230/store/tail.csv) et les [six injections d’expiration](../../tx-expiry-20261230/store/expiry.csv) aux références. Pour 94 octets, les injections laissent apparaître au plus 18 demi-octets. L’échec intervient au pas 220 et la fin interne au pas 228. Le témoin de recouvrement garde le FCS précédent intact lors de l’annulation de la trame suivante. Ces modèles numériques ne préjugent ni de la réaction du PHY, ni de la marge physique des synchroniseurs.

Trois modifications fautives de copies isolées suppriment la prise en compte du retard, appliquent le retard en dehors du SFD ou ajoutent un front TX au retour. Chacune doit violer l’assertion visée et produire une trace VCD. Le rejeu conserve aussi les deux contrôles négatifs de capture et les trois contrôles de fin de trame.

## Rejeu local

Depuis la racine du dépôt avec Python, Yosys 0.66 et ABC, SBY 0.72 et Z3 4.13.3. Les travaux s’enchaînent en série.

```bash
set -euo pipefail
d=docs/reports/tx-deadline-20261230/cross
v=out/tx-deadline-20261230/v8
work=$(mktemp -d)
python3 -B "$d/replay.py" "$v/rtl/arty_top.v" "$work" \
    --same "$v/full/arty_top.v" --same "$v/plain/arty_top.v"
diff -u "$d/results.txt" "$work/results.txt"
```
