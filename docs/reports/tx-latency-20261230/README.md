# S01 et S02 · T3 et latence sous contention TX

**Sur les 62 scénarios rejoués, le temps maximal entre les deux SFD passe de 255,486 à 123,046 µs.** Le nombre de réponses au-delà de 200 µs passe de 23 à zéro. L’écart absolu entre T3 et l’horodatage confirmé du départ dépassait 100 ns dans 52 cas. Il reste désormais sous 25 ns dans ces 62 cas.

Ce onzième lot porte sur le profil Arty scindé à 100 Mbit/s. Tous les résultats sont locaux, en simulation ou en preuve sur Verilog généré. Les [mesures physiques de décembre](../sfd-latency-20261219/README.md) concernent toujours l’image `73712ac`. Les maxima sur ces scénarios déterministes ne prédisent pas un percentile en exploitation.

## Où disparaît l’attente

La [matrice initiale](../audit-20261230/tx-grants.csv) et son [rejeu](grants.csv) utilisent les mêmes requêtes et les mêmes phases. Dans les 23 cas longs, un écho arrivé après la requête NTP pouvait partir avant la réponse, dans 11 cas au niveau IP et dans 12 à l’arbitrage Ethernet. La signature laisse du temps à l’écho pour dépasser la réponse. Une trame déjà commencée sur le fil reste prioritaire jusqu’à sa fin.

Dans le cas d’une réponse IPv6 signée entre un écho IPv6 et un écho IPv4, le serveur obtient le chemin UDP à 16,713 µs, puis Ethernet à 16,753 µs. L’écho IPv4 obtient IP à 17,053 µs. Le magasin valide la réponse à 17,573 µs. Elle attend encore 105,473 µs avant son SFD. Le pire délai **après validation** sur toute la matrice atteint 113,813 µs. Le prédicteur doit donc tenir compte du trafic déjà en file même si la réponse a obtenu chaque arbitre sans attendre.

Le [témoin initial](mix/base.csv) et les [contrôles séparés](mix/control.csv) reprennent la requête 6 de la rafale `cross`. Les variantes intermédiaires sont des copies temporaires du circuit où le [pilote](mix/control.py) neutralise un seul mécanisme.

| Mécanismes actifs | SFD RX → SFD TX | T3 − SFD TX confirmé |
|---|---:|---:|
| Lot précédent | 255,166 µs | −236 714,957 ns |
| Prédicteur seul | 255,166 µs | −123 016,071 ns |
| Réservation seule | 123,046 µs | −104 594,743 ns |
| Ensemble | 123,046 µs | +24,214 ns |

Le délai de service et la précision de l’horodatage sont deux mesures distinctes. Un client qui calcule le délai aller-retour retranche T3 − T2. Une erreur de T3 contamine donc sa mesure même si les deux SFD restent espacés de la même durée.

## Chemin de réponse

1. Le [routeur](../../../rtl/src/ntp_reply_route32.rs) tient compte des sondages déjà accordés par les [arbitres UDP](../../../rtl/src/udp_arb32.rs), y compris au front d’admission des métadonnées. Il retarde le premier mot du corps du temps restant sur 64 cycles réseau pour une sonde en clair ou 192 cycles pour une sonde signée. Le serveur calcule ainsi T3 après la fin prévue de cette sonde dans le MAC.
2. Le routeur réserve en plus 24 cycles pour une réponse en clair ou 160 pour une réponse signée. Les nouveaux départs des sondes UDP et des [contrôles IP](../../../rtl/src/ip_arb32.rs) attendent. Les trames déjà accordées continuent. Le compteur expire même si le serveur ne livre plus de mots. La [preuve du routeur et des quatre arbitres](proof/README.md) borne le masque à 352 cycles réseau, soit 7,04 µs. Le front d’admission lui-même reste accessible à un contrôle IP.
3. À chaque fin de trame valide, [FcsAppend32](../../../rtl/src/fcs32.rs) fournit la longueur du corps bourré. Le [prédicteur](../../../rtl/src/tx_schedule.rs) ajoute quatre cycles par octet du corps et des 24 octets de préambule, FCS et intervalle. Il décompte deux cycles par front MII TX observé. Il inclut une fin de trame simultanée à la prédiction.
4. Le temps de préparation déjà couvert par le calcul à vide vaut 40 ou 45 cycles réseau en clair et 170 ou 175 avec CMAC, en IPv4 ou IPv6 respectivement. Seul l’excédent d’occupation allonge T3. Le serveur utilise cette valeur avant signature et calcul du checksum. En mode entrelacé, le départ précédent reste issu de sa confirmation.

## Contrôles et limites

- Les [sept rafales mixtes](mix/README.md) livrent 72 réponses NTP et 23 échos intacts. Le plus grand écart absolu de T3 au SFD confirmé passe de 236 835,098 à 25,379 ns. Deux échos prennent 1,64 µs de plus. Avec une variation de période TX de ±100 ppm et RX nominal, le maximum atteint 54,017 ns.
- Dans les [32 essais de concurrence avec une sonde en clair](up/README.md), quatre sondes partent 12,32 à 14,68 µs plus tard. Il reste à démontrer la progression de tous les flux sur une durée arbitraire.
- Les [60 essais avec sondes signées](authpoll/README.md) utilisent des copies instrumentées des profils IPv4 et IPv6 avec clés publiques de test. L’écart absolu de T3 atteint 24,214 ns. Deux sondages IPv6 prennent **197 cycles** du premier accord UDP au dernier FCS. La réponse serveur précédente occupe encore le module UDP. Les [40 scénarios avec une deuxième réponse](authfollow/README.md) conservent au moins 80 ns de marge entre le dernier FCS de la sonde et la prédiction de T3. Un sondage isolé par essai ne suffit pas à démontrer une borne durable.
- Les [12 simulations avec suspension du MII](stall/README.md) séparent deux défauts. Un arrêt après validation mais avant le SFD rend T3 trop précoce. Un arrêt entre le SFD et sa prise au front TX suivant décale la confirmation. Le T3 entrelacé suivant réutilise cette erreur, jusqu’à +99 999,830 ns pour un arrêt de 100 µs. Une mesure indépendante aux broches est indispensable pour le voir.
- Les [preuves locales du prédicteur](clock/README.md) vérifient le décompte sous hypothèses de fréquence et de reset. L’estimation isolée sur sept modules donne un surcoût de 185 LUT, 46 FF et un DSP. Vérifier le chemin combinatoire vers `t3p` et la traversée de l’horloge TX sur le placement final. Aucun résultat de placement-routage de ce lot n’est disponible.
- Les délais de préparation sont calibrés. Des contrôles déjà accordés, ARP, la résolution de voisins, la saturation du compteur, un blocage prolongé avant le FCS ou une variation de l’horloge après calcul de T3 demandent encore des contrôles. Les résultats n’établissent pas de borne générale du délai entre validation et SFD.
- Le [calendrier D02](calendar/README.md) corrige également les 86 400 dernières secondes du dépliage en février 2136. Le calcul du prochain minuit reste dans le domaine de 32 bits.

## Rejeu

Depuis la racine du dépôt, avec les dépendances Cargo en cache, Python, Icarus et OpenSSL disponibles, générer les profils dans un répertoire temporaire. Les clés numérotées sont synthétiques. La matrice à 62 lignes génère elle-même son profil à une clé. Les rafales utilisent le profil français compact.

```bash
set -euo pipefail
export CARGO_BUILD_JOBS=2 RUST_TEST_THREADS=3 PYTHONDONTWRITEBYTECODE=1
d=docs/reports/tx-latency-20261230
work=$(mktemp -d)
cargo build --release --offline --locked -p ntp_fpga --bin top_gen
python3 -c 'for i in range(1,1025): print(f"{i} AES128 HEX:{i:032x}")' > "$work/synthetic.keys"
options=(--with-client --native32 --split-clocks --fr-upstream "--cmac-server-keys=$work/synthetic.keys")
target/release/top_gen "$work/rtl" "${options[@]}"
target/release/top_gen "$work/full" "${options[@]}" --full-metadata
top="$work/rtl/arty_top.v"
full="$work/full/arty_top.v"
sha256sum "$top" "$full"
python3 tools/formal/arty_metadata.py "$top"
python3 "$d/../audit-20261230/tx_matrix.py" --grants | diff -u "$d/grants.csv" -
python3 "$d/mix/mix.py" "$top" "$work/mix" --max-error-ns 100 | diff -u "$d/mix/after.csv" -
python3 "$d/mix/control.py" "$top" "$work/control" | diff -u "$d/mix/control.csv" -
python3 "$d/mix/drift.py" "$top" "$work/drift" --period 40004 40000 39996 | diff -u "$d/mix/drift.csv" -
bash "$d/../tx-guard-20261230/replay.sh" "$top" "$full" "$work/guard"
```

| Profil | SHA-256 de `arty_top.v` |
|---|---|
| Compact du lot précédent | `bab46b610e42a41d7951dfc5bcb1e05e70c2739e108048454b26e7d473766c34` |
| Compact v3 | `fd07ffaf28564923782b04da85f5f154b85b54f78a65e3ae0e007c819d9618ab` |
| Métadonnées complètes v3 | `1fb663aa3a551b5c7d662074d7ffd19a38c132d8fd0bce373c74bc1e313b44b7` |

## Régressions du candidat

Le [décompte par nom](../inventory-20261230/README.md) donne 1 056 tests Rust ordinaires et le test long, dont 148 multihorloges dans la suite ordinaire. Les 226 tests Python réussissent. Le contrôle des contrats ne signale aucune erreur et conserve 18 avertissements. Clippy signale 269 emplacements contre 271 auparavant, dont 74 pour des modules inclus plusieurs fois.

Le [rejeu de la garde de fin de mois](../tx-guard-20261230/replay.sh) conserve les 92 scénarios TX et 57 scénarios d’entrée dans chacun des deux profils. Le calendrier, les commandes, les essais de reprise et les réponses RATE concordent également. La [co-simulation ciblée](cosim.csv) rejoue 20 traces sur cinq tests. Elle couvre toutes les longueurs de corps de 1 à 1 514 octets au FCS avec annulation d’une trame sur onze, le maintien en attente et l’expiration du routeur, un minuit sans nouveau vote et la limite du calendrier.

Dans les [quatre essais multihorloges Rust](latency.csv), les 32 réponses classiques en rafale ont un T3 situé entre +18,9 et +88,9 ns par rapport aux broches simulées. L’[ancien maximum absolu](../tx-guard-20261230/latency.csv) atteignait 240,02 µs. Les 16 réponses entrelacées restent entre +4,889 et +5,122 ns du SFD précédent. Les 16 confirmations T1 client donnent +4,89 ns. Le banc Rust observe les sorties au pas de simulation et le banc Icarus utilise l’horodatage confirmé pour la matrice. Ces mesures ont des références distinctes.

```bash
bash "$d/cosim.sh" "$work/cosim" | diff -u "$d/cosim.csv" -
bash "$d/../tx-guard-20261230/latency.sh" 2>&1 | python3 "$d/latency.py" | diff -u "$d/latency.csv" -
```
