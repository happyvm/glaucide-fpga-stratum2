# S02 · Retard cumulé entre premier mot et lancement TX

**Quinzième lot local du 30 décembre 2026.** Le [magasin TX](../../../rtl/src/tx_words32.rs) du profil scindé mémorise une référence de cadence par trame. Les 20 réponses décalées de plus de 100 ns après des pauses brèves dans le [banc initial](../tx-admission-20261230/gaps/README.md) sont désormais annulées sans confirmation. Le [lot suivant](../tx-accuracy-20261230/README.md) traite les deux limites découvertes pendant la qualification.

## Résultats sur v8

- Sur [26 scénarios](repeated/README.md), 216 réponses NTP restent complètes et 44 sont annulées, dont 24 sous la garde d’arrêt long déjà présente. Les 52 sondes de reprise passent. Deux séries de 30 ns de retard appliquées à deux trames distinctes ne provoquent plus de suppression.
- La [limite de neuf cycles](cadence/README.md) porte sur les variations de cadence. Une erreur initiale de T3 peut encore s’ajouter aux 80 ns admises. Les quatre essais aux limites conservent deux réponses au-delà de 100 ns et suppriment cinq réponses dans la cible.
- Les [six injections avant le premier mot](interval/README.md) laissent aussi passer six réponses décalées. La plus forte erreur observée atteint 165,310 ns.

Les [preuves de la file](queue/README.md) suivent la référence de cadence capturée au premier mot jusqu’au retrait du cookie. Le [rafraîchissement de tête](read/README.md) suppose qu’un départ TX a toujours une entrée validée. Les [preuves multihorloges](cross/README.md) vérifient le retour de la décision au MAC. Une annulation décidée à la prise du SFD peut laisser 18 quartets visibles. Le test Rust du [seuil](../../../rtl/tests/tx_words32.rs) et les contrôles du MAC passent en [co-simulation sur 21 traces](cosim.csv).

## Rejeu

Les [empreintes](profiles.csv) désignent les variantes de ce lot. Les fichiers v8 sont des résultats locaux intermédiaires. Le profil compact avec 1 024 clés synthétiques a pour préfixe SHA-256 `58644945`. Depuis la racine, avec Python, Icarus, OpenSSL, Yosys, SBY et Z3, utiliser les sous-répertoires pour les scénarios individuels et leurs contrôles négatifs.

```bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
d=docs/reports/tx-deadline-20261230
v=out/tx-deadline-20261230/v8
top="$v/rtl/arty_top.v"
work=$(mktemp -d)
python3 -B "$d/repeated/deadline.py" "$top" "$work/repeated" | diff -u "$d/repeated/v8.csv" -
python3 -B "$d/cadence/check.py" "$top" "$work/cadence" | diff -u "$d/cadence/results.txt" -
python3 -B "$d/queue/run.py" "$top" "$work/queue" --same "$v/full/arty_top.v" --same "$v/plain/arty_top.v" --mutations | diff -u "$d/queue/results.txt" -
python3 -B "$d/read/run.py" "$top" "$work/read" --same "$v/full/arty_top.v" --same "$v/plain/arty_top.v" | diff -u "$d/read/results.txt" -
python3 -B "$d/cross/replay.py" "$top" "$work/cross" --same "$v/full/arty_top.v" --same "$v/plain/arty_top.v"
diff -u "$d/cross/results.txt" "$work/cross/results.txt"
```
