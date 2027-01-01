# E1 · Confirmation T3 reçue après un saut

**1er janvier 2027, profils France compact et SFD.** Une réponse déjà lancée au SFD peut rendre son T3 après un changement d’époque. Le serveur ne doit pas l’utiliser comme date d’une réponse plus récente. Le [calcul d’ordre](order.md) précise quand cette propriété se transpose au top. La [roadmap](../../../../feature-roadmap.md#reste-à-clore-en-r02) distingue les cas encore ouverts.

## Preuve sur les deux voies du cache

Le [pilote](prove.py) lie la [barrière temporelle](../fence.svh) et le [suivi des deux voies](../consume.svh) au **même T2 symbolique**. L’unicité d’insertion devient une assertion. Les [53 assertions par profil](induction.csv) passent par induction à profondeur 5 sur les deux Verilog de la [qualification ND6](../../../r02-nd6-20270101/floor39/README.md). Ce total inclut les propriétés reprises des deux moniteurs. Les abstractions P02 du serveur sont conservées. La seule hypothèse explicite place les dates sauvegardées dans une demi-ère commune de 2³¹ secondes.

Le [suivi du retour](late.svh) porte sur une case, une famille, une adresse et un T2 arbitraires. Il suit aussi la lecture synchrone et la promotion éventuelle vers la seconde voie.

- Un T2 déjà sauvegardé avant le saut reste derrière la barrière, même si sa confirmation arrive plus tard.
- Si aucune entrée n’existait pour cette identité, une confirmation reçue au saut ou avant la première insertion ultérieure ne peut pas être consommée. Sur le front de l’insertion lui-même, le test de collision interdit la sauvegarde. L’écriture physique du retour en RAM reste possible.
- Le retour ne contient ni adresse, ni famille, ni époque. Si un **ancien** T3 arrive pour la première fois **après** la sauvegarde d’un nouveau contexte de même case et même T2, la preuve locale ne permet pas de le distinguer. Il faut alors établir l’ordre dans le système.

Le [client](../pending/README.md) conserve l’identifiant d’une sonde en attente. La [preuve d’espacement](spacing.md) montre que tous les T1 antérieurs sont déjà livrés à NET lors du SFD de la réponse. Pour une réponse encore en file au saut initial, la [composition sous les hypothèses S01](order.md#quand-r-reste-en-file-à-n) couvre une seule pause de TX qui contient le changement d’époque. Elle conserve au moins **24 837 transitions** avant le seuil de retrait. La [borne en fronts actifs](../active/README.md) étend ce résultat aux interruptions successives, avec une marge de 90 991 transitions. La [réacquisition](../epochs/README.md) traite les commandes rapprochées du top.

## Observation sur le top

Le [banc](delayed.svh) reprend l’initialisation synchronisée et le vote LI du [calendrier S01](../../../s01-calendar-20270101/README.md). Après initialisation, les compteurs évoluent sans saut de cycle. Le top émet lui-même la commande de −1 s. Le banc arrête seulement l’horloge TX après capture du premier SFD. Il attend la deuxième décision du serveur, puis relance TX. La troisième requête présente le T2 initial dans le champ Origine.

Le premier moniteur, repris d’un banc sans annulation, s’arrêtait au deuxième SFD dans les huit cas avec pause. Le [MAC](../../../../../rtl/src/mii_tx.rs#L12) utilise aussi ce créneau interne quand il supprime une réponse périmée. Le [moniteur corrigé](pins.svh) vérifie séparément le décalage d’un cycle entre les deux repères internes, le silence des broches pendant le masquage et le préambule des émissions visibles. Il refuse les trames tronquées dans ces scénarios. Le [dépouillement](measure.py) rapproche chaque décision, les octets MII, le FCS, les signatures, la confirmation et la consommation dans le cache.

Les [16 simulations](results.csv) couvrent les deux profils, IPv4 et IPv6, en clair et signé. Les journaux d’événements des deux profils sont identiques, ce qui donne huit lignes dans le CSV.

| Cas | Sans pause, 8 témoins | Avec pause et recul de 1 s, 8 essais |
|---|---|---|
| Première réponse | T2 sauvegardé, T3 confirmé avant la deuxième requête | T2 sauvegardé, confirmation T3 retenue au-delà du saut |
| Deuxième requête | Consommation unique de la paire initiale | Même T2 dans la même case, serveur en alarme, aucune sauvegarde |
| Deuxième créneau TX | Émission complète et confirmation | Repère interne présent, broches silencieuses, retrait sans confirmation |
| Troisième requête | Paire déjà consommée, réponse classique | Correspondance dans la première voie, date périmée, réponse classique |

La décision sur la deuxième requête survient exactement une seconde après la première. Le retour initial arrive **7,340 à 10,540 µs après cette deuxième décision**. Quand la troisième demande présente le T2 initial, `main_hit=1`, `fresh=0` et `cache_ok=0`. Aucune des huit réponses finales n’utilise le T3 initial. Le champ Origine vaut 10 002, la date d’émission de la demande courante. La réponse finale porte LI=3 et la strate 16. Ce scénario vérifie une ancienne paire sauvegardée et une répétition en alarme. Il ne crée pas une nouvelle sauvegarde synchronisée avant l’arrivée du retour.

## Rejeu hors carte

Depuis la racine du dépôt avec les [outils R02](../../README.md#vérifications-et-rejeu), les deux Verilog privés désignés par `COMPACT` et `SFD` et un espace de travail neuf. Le [générateur de trames](cases_mii.py) écrit des fichiers de quartets pour Verilator. Le [lanceur](simulate.sh) ne communique avec aucun équipement.

```bash
set -euo pipefail
umask 077
D="$PWD/docs/reports/r02-20270101/entrelacement/delayed"
W=$(mktemp -d "$PWD/out/e1-delayed.XXXXXXXX")
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden:${PYTHONPATH:-}"
export PYTHONDONTWRITEBYTECODE=1
python3 "$D/prove.py" "$COMPACT" "$W/compact"
python3 "$D/prove.py" "$SFD" "$W/sfd"
python3 "$D/budget.py"
bash "$D/simulate.sh" "$COMPACT" "$SFD" "$W/mii"
python3 "$D/measure.py" "$W/mii" | diff -u "$D/results.csv" -
```

Les rejeux du [client](../pending/README.md) et de [l’espacement des retours](spacing.md) sont indépendants. Les preuves et la simulation portent sur les signaux numériques. La précision physique au PHY reste dans S02.
