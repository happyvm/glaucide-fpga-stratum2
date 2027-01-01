# E1 · Quatre interruptions TX avant le SFD et sauts rapprochés

**Résultat du 1er janvier 2027.** Dans les 48 simulations avec sauts et sans intervention sur la reprise, le serveur reste en alarme. Il ne sauvegarde aucun T2 et ne consomme aucun ancien T3. Le contrôle de sensibilité montre pourquoi la [condition de réacquisition](../acquisition.md) compte. Si le banc rétablit artificiellement la synchronisation sans attendre un nouveau T1, une confirmation tardive peut compléter une autre entrée de même T2.

Les [résultats](results.csv) regroupent **104 simulations Verilator**, avec 52 scénarios identiques sur les profils France compact et SFD du [lot ND6](../../../r02-nd6-20270101/floor39/README.md). Le [vérificateur](verify.py) compare toutes les observations des deux tops avant de produire une ligne par paire. Les huit témoins sans pause ni saut confirment chacun cinq départs. Les 96 autres simulations se répartissent à parts égales entre la reprise laissée au RTL et le contrôle de sensibilité.

## Stimulus et observations

Le [banc](bursts.svh) reprend l'initialisation synchronisée du [calendrier](../../../s01-calendar-20270101/top.sv) avec LI=0 et l'observateur des [broches MII simulées](../delayed/pins.svh). Chaque série traite cinq demandes à 100 µs d'intervalle, en IPv4 ou IPv6, en clair ou signées. La première est en version 3 et produit une réponse **sans sauvegarde**. Les suivantes sont en version 4. La troisième présente le T2 initial. Les deux dernières présentent le T2 de la troisième. Le témoin, sans demande d'entrelacement, fournit la valeur attendue de ce dernier après le recul.

Après le premier commit, quatre phases basses successives de TX sont prolongées. Un front montant sépare chaque paire de pauses. Le banc impose aussi quatre commandes à l'entrée de l'horloge SYS, +1 s, −1 s, +1 s, −1 s, espacées de 10 ou 40 ns. Il impose un recul supplémentaire de 100 µs pour reproduire exactement le premier T2 dans la même case. En régime long, ce recul s'ajoute à la quatrième commande. Dans les deux autres régimes, il suit la capture du premier SFD.

Les quatre commandes sont appliquées, même à un cycle d'intervalle. NET observe alors les époques 1, 3 et 5, puis 6 si le recul est séparé. À 40 ns, NET voit aussi 2 et 4. Les commandes forcées ne préjugent pas de ce que le servo peut produire.

| Régime | Prolongement par phase avant SFD | Pause après capture | Départs confirmés sur cinq | Si le banc force la reprise |
|---|---:|---:|---|---|
| `short` | 10 ns | aucune | 1, 2, 3, 4, 5 | Le retour 1 précède la fin de la réponse 2. La collision empêche sa sauvegarde. |
| `long` | 40 µs | aucune | 3, 4, 5 | La réponse 2 est sauvegardée avant le premier créneau SFD interne. Les deux premiers créneaux restent silencieux. |
| `held` | 10 ns | 140 µs | 1, 3, 4, 5 | Le retour 1 arrive après la sauvegarde 2. La réponse 3 réutilise le T3 de la première. |

**Contrôle hors contrat.** Dans les 48 essais `forced_lock=1`, le banc réécrit `stored_epoch`, `state.v` et `need_correction` après 32 cycles SYNC, sans échange amont. Les 16 cas `held` de ce groupe mettent en évidence l'association entre époques. Par exemple, en IPv4 clair, le premier SFD est à 72,020 µs, la deuxième sauvegarde à 170,275 µs et le premier retour à 219,285 µs. Avec la même chronologie en alarme, aucune sauvegarde ne permet cette association. Dans les 48 essais à reprise forcée, la quatrième réponse réutilise bien le T3 de la troisième et la cinquième repasse en mode classique.

Les colonnes `tx_ok`, `saved` et `consumed` contiennent chacune cinq bits en ordre chronologique. `slot1_ns` inclut les créneaux silencieux. Le vérificateur contrôle les décisions, l'ordre des commits, captures et retraits, les écritures de T3, le silence des sorties en cas d'annulation, les champs NTP, la signature éventuelle, le FCS et la vidange finale. Ces simulations à phases fixées ne démontrent ni la réacquisition autonome ni une borne générale sur le nombre de pauses. Le [budget en fronts actifs](../active/README.md) et la [preuve de reprise](../epochs/README.md) précisent les hypothèses relatives aux sondes amont.

## Rejeu local

Depuis la racine, avec les [outils R02](../../README.md#vérifications-et-rejeu) et deux chemins absolus vers les tops privés. Les fichiers d'entrée et les journaux restent dans le répertoire temporaire.

```bash
set -euo pipefail
umask 077
D="$PWD/docs/reports/r02-20270101/entrelacement/bursts"
W=$(mktemp -d "$PWD/out/e1-bursts.XXXXXXXX")
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden:${PYTHONPATH:-}"
export PYTHONDONTWRITEBYTECODE=1
bash "$D/build.sh" "$COMPACT" "$W/compact"
bash "$D/build.sh" "$SFD" "$W/sfd"
python3 "$D/verify.py" "$W" | diff -u "$D/results.csv" -
```
