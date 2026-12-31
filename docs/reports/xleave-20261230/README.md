# X01 et X02 — Origine du T3 entrelacé

30 décembre 2026 · [Plan de qualification](../../COMPLETION.md) · [Candidat avec renouvellement ARP et NDP](../neighbor-20261230/README.md)

**Les 172 T3 historiques observés sont identiques, bit pour bit, à la capture corrigée du SFD de la réponse antérieure attendue.** Les 83 simulations du tableau vérifient 1 006 trames émises. Aucune trame n’est tronquée. Le réseau reçoit toutefois la confirmation de la réponse entre 190 et 198 ns avant la fin de `TX_EN`. La preuve de continuité exclut une coupure après confirmation en service normal. En cas de reset commun, les essais de reprise montrent que le serveur écarte les anciennes paires.

## Résultats

Chaque ligne regroupe des essais indépendants avec un reset initial. Les réussites entrelacées désignent les réponses qui ont effectivement utilisé un timestamp historique. Les replis attendus sont vérifiés séparément dans chaque scénario.

| Métadonnées et phase TX | Essais | Trames TX | Réponses serveur | Sondages amont | Autres trames | T3 historiques | Dont seconde voie |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Compactes, 8 et 13 ns](compact.csv) | 50 | 580 | 200 | 32 | 348 | 72 | 12 |
| [Complètes, 5 ns](full.csv) | 25 | 290 | 100 | 16 | 174 | 36 | 6 |
| [Rafales mixtes, compactes, 8 et 13 ns](mixed.csv) | 8 | 136 | 128 | 0 | 8 | 64 | 0 |
| **Total** | **83** | **1 006** | **428** | **48** | **530** | **172** | **18** |

Le [pilote](replay.py) varie le port UDP à chaque demande. Il construit les requêtes à partir des T2 effectivement reçus sur le MII simulé et vérifie les adresses, les ports, les sommes de contrôle, le statut, l’origine NTP, la réponse attendue et les tags CMAC des réponses signées avec OpenSSL. Le [banc d’amorçage](../rust-review-20261222/leap.sv) place la discipline en état synchronisé avant les échanges, avec LI nul. Les clients utilisent IPv4 et IPv6, en clair et avec les clés synthétiques 1 ou 1 024. La carte et le réseau physique ne participent pas aux essais.

| Scénario | Contrôle exercé |
|---|---|
| `chain` | Une réponse classique, deux consommations successives de cookies différents, puis rejeu refusé du premier cookie. |
| `promote` | Deux réponses classiques de la même association. Le premier cookie doit encore sélectionner le premier SFD malgré la présence du second. Son rejeu produit un repli classique. |
| `load` | Deux échos ICMP longs précèdent chacune des deux demandes entrelacées. Les réponses aux échos sont comparées octet par octet. Au moins deux trames validées attendent simultanément leur confirmation. |
| `peer` et `key` | Une autre adresse IP ou une autre clé présente le cookie initial. Le repli classique préserve la paire pour le titulaire, qui peut encore la consommer une fois. Le cas `key` exige CMAC. |
| `evict` | Trois adresses partagent une clé. La quatrième requête reprend l’adresse et le cookie de la première. Les deux voies ayant été réécrites, le serveur répond en mode classique. |
| `upstream` | Le banc avance l’accumulateur de 0,25 puis 0,75 s entre deux échanges pour intercaler une résolution ARP et quatre sondages vers les amonts français. Les quatre confirmations client sont séparées des confirmations serveur. Le banc n’injecte aucune confirmation. |
| `wrap` | Entre deux échanges IPv6 signés, 129 échos IPv4 font reboucler les pointeurs des cookies. Les 134 trames du scénario sont contrôlées dans l’ordre. |

Dans les [rafales mixtes](mixed.py), les indices 0 à 3 désignent respectivement IPv4 clair, IPv6 signé avec la clé 1 024, IPv6 clair et IPv4 signé avec la clé 1. Chaque essai envoie quatre vagues de quatre demandes. Le temps intertrame est de 24 demi-octets. L’ordre est inversé une vague sur deux. Après la première vague classique, chaque client consomme sa paire, présente à nouveau le cookie consommé puis utilise la paire reçue lors du repli. Chaque ordre produit huit réponses entrelacées sur seize. Les [tests Rust associés](x01.md) couvrent en particulier les collisions, le changement d’ère et le reset.

Les [vingt essais de péremption](age.csv) s’ajoutent aux 83 simulations du tableau. Ils distinguent la limite exacte de 2 048 s sur les deux voies et la perte de fraîcheur du statut. Leur [méthode et leurs limites](x01.md) sont détaillées avec les tests Rust.

## Vérification de la provenance

1. L’[observateur passif](watch.sv) enregistre les fronts et les transactions dans les domaines 100, 50 et 25 MHz. Le [vérificateur](score.py) reconstruit les trames à partir des broches. Il identifie le SFD par la position du demi-octet D après les quinze demi-octets 5, puis contrôle le signal `tsfd`, le FCS, l’espacement et les octets du magasin TX.
2. Chaque trame validée doit produire exactement une capture et un retour. Le vérificateur recalcule le type client ou serveur, l’indice et le cookie depuis le paquet. Il compare le pointeur et le mot du magasin à l’écriture puis au retrait, y compris pour les trames sans cookie.
3. Le front de capture doit correspondre au troisième front système suivant la prise du SFD dans le domaine TX. L’horloge rapide et l’entrée du magasin doivent coïncider. Le banc retranche 258 unités de 2⁻³² s, soit la correction nominale de 60 ns arrondie du [magasin](../../../rtl/src/tx_words32.rs). Il contrôle les 140 bits dans le magasin, à la publication, au passage d’horloge, à l’acquittement et au démultiplexage réseau.
4. Le vérificateur reconstruit les deux voies du [serveur](../../../rtl/src/ntp_server32.rs) à partir des échanges déjà observés. Chaque consommation exige le bon pair, le bon cookie, une confirmation antérieure, une trame terminée et une paire non consommée. Il compare le T3 choisi avec celui du paquet émis. Le registre de confirmation du magasin ne sert jamais seul de référence.

Les [douze altérations de traces](sensitivity.txt) sont détectées par [le contrôle hors ligne](sensitivity.py). Un [autre pilote](mutate.py) recompile des copies temporaires du Verilog sur les mêmes requêtes signées. Les [cinq mutations](mutations.txt) modifient un bit de capture, le marqueur client, l’indice, le cookie ou le choix de la seconde voie. La réussite exige l’échec du contrôle prévu sur la trame ou la décision visée. Une erreur de compilation ou un délai dépassé ne valide pas le test.

## Chronologie et limites

| Phase initiale TX | SFD → capture système | Avance de `ok` sur la fin MII | Avance de la remise réseau sur la fin MII |
|---:|---:|---:|---:|
| 5 ns | 70 ns | 320 ns | 190 ns |
| 8 ns | 67 ns | 320 ns | 193 ns |
| 13 ns | 62 ns | 320 ns | 198 ns |

L’origine du temps est le front TX qui lance le dernier demi-octet du SFD. Les deux dernières colonnes portent sur les réponses serveur. Les décalages de capture de 62 à 70 ns sont mesurés avant correction. Les résultats décrivent la simulation numérique du MII. L’horodatage au PHY, la précision UTC et les marges physiques des passages d’horloge demandent une qualification distincte.

La [revue antérieure](../rust-review-20261222/README.md) signalait la confirmation anticipée sur des requêtes amont. Le présent rejeu la mesure sur les réponses serveur. La remise au réseau désigne ici le transfert interne dans le domaine à 50 MHz. Le signal de succès `ok` vient du magasin à 25 MHz. Aucun de ces signaux ne constitue un acquittement du destinataire Ethernet.

**X02 validé localement.** Le banc MII vérifie l’association entre la requête, la réponse et le T3 historique. Trois preuves distinctes portent sur le profil compact avec marquage actif. Elles couvrent la fin de transmission, le choix de la capture et son retour au serveur. L’identité de la trame dans les RAM et la composition des blocs de bout en bout sont vérifiées sur les échanges simulés. Une preuve universelle de cette composition reste du ressort de P02.

La [campagne D02](../discipline-20261230/txsfd/scope.md) ajoute des sauts pendant la capture du SFD. Dans 16 essais, la bonne confirmation contient un horodatage décalé de ±1 s. La première tentative de réutilisation revient au mode classique dans les 16 cas. Ce point relève de la datation et de la protection du départ en S01, S02 et D02. La preuve d’association X02 ne suffit pas à borner l’erreur à travers un saut.

## Continuité de la fin de trame

La [preuve par induction](tail/scope.md) suit le dépaqueteur, les deux files et l’émetteur MII. Hors reset, avec des fronts TX continus et des mots de format valide décrivant des trames de 64 à 1 518 octets FCS inclus, une sous-alimentation peut entraîner un échec avant `ok`. Après `ok`, la trame est déjà terminée ou l’émetteur poursuit jusqu’au dernier demi-octet haut. Pour les réponses de 94, 114 et 134 octets, il reste au plus huit périodes TX, soit 320 ns à 25 MHz.

Les 72 assertions passent à profondeur deux avec une disponibilité des mots arbitraire. Quatre assertions supplémentaires passent si le magasin alimente en continu la trame commencée. Les [cinq témoins et trois mutations](tail/results.csv) distinguent notamment deux arrivées du dernier mot à un cycle d’écart. La première termine normalement, la seconde échoue sans confirmation.

## Reset pendant la confirmation anticipée

Les [24 essais de reset](reset.csv) sont séparés du tableau de provenance. Le [pilote](reset.py) attend l’écriture effective de la seconde confirmation dans le serveur. Il applique alors le reset commun à tous les domaines, en décalant le front de 40 ns entre essais. Chaque série comporte une référence intacte à 210 ns. Les données MII émises avant l’interruption doivent correspondre exactement au début de la trame témoin, FCS compris dans la référence.

| Délai entre écriture et reset | `TX_EN` au déclenchement | Demi-octets manquants | Profils |
|---:|---:|---:|---:|
| 3 ns | 1 | 4 | 4 |
| 43 ns | 1 | 3 | 4 |
| 83 ns | 1 | 2 | 4 |
| 123 ns | 1 | 1 | 4 |
| 163 ns | 1 | 0 | 4 |
| 210 ns | 0 | 0 | 4 |

La phase TX est fixée à 8 ns. Dans les 16 cas de troncature, le serveur a déjà reçu la paire au moment où le reset interrompt le FCS. À 163 ns, le dernier demi-octet est déjà lancé. À 210 ns, la rafale est terminée. Les vérifications portent sur les broches MII simulées du cœur. Le [contrôleur de reset de la carte](../cdc-20261230/README.md) et les horloges arrêtées font l’objet de contrôles distincts.

Le banc réamorce la discipline cinq secondes plus tard pour conserver des cookies récents. Les 48 demandes fondées sur les deux anciens T2 retombent en mode classique, y compris celles qui présentent le T2 de la trame interrompue. Le banc utilise la valeur confirmée en interne pour construire cette sonde même si une station réelle aurait rejeté la trame sur son FCS. Les 24 réemplois d’une nouvelle paire après promotion réussissent. Aucune valeur n’est injectée dans l’historique.

## Capture et abandon

Le [pilote](capture/prove.py) extrait le magasin TX avec marquage actif. Les horloges restent libres dans le modèle numérique, depuis les valeurs initiales et hors reset. La disponibilité des mots, le marqueur de fin et la tête de la file des cookies sont symboliques. Le pilote désactive les assertions internes qui supposent des RAM connectées. Le [moniteur indépendant](capture/monitor.svh) suit les changements des signaux de capture, de succès et d’échec.

Les 19 assertions passent avec ABC PDR. Une émission en échec ne publie aucune paire. Chaque succès requiert une nouvelle capture. Si la capture et le succès arrivent ensemble dans le domaine système, la confirmation prend la valeur du même front. Le moniteur compare les 140 bits au cookie en tête lors du succès et à l’horodatage corrigé de 258 unités. Il vérifie que cette valeur reste stable jusqu’au transfert. Un témoin au pas 58 atteint un envoi avec un cookie non nul après un échec et une attente du consommateur.

## Traversée de la confirmation

Le [pilote de preuve](return/prove.py) extrait du Verilog les deux files de 140 bits, le pont `stamp_tx_cross`, le démultiplexeur et leurs quatre instances câblées. Le [moniteur](return/monitor.v) commence au transfert de la confirmation à la première file. Il suit une donnée arbitraire jusqu’à la destination, y compris le rôle, l’indice et les 128 bits du couple. Le compteur de livraisons ne peut devancer celui des acquittements que d’une unité. Le moniteur contrôle aussi la stabilité de la tête tant que le pont ne l’a pas acquittée.

La preuve PDR conserve les horloges liées à 100 et 50 MHz et les deux ordres de libération du reset initial. Elle ne modélise ni un reset en service ni la métastabilité. Les 15 assertions du moniteur et celle du pont passent. Le témoin atteint trois transferts terminés au pas 67, avec au moins une requête amont et une confirmation serveur dont le cookie est non nul. Les [quatre mutations détectées](return/results.txt) portent sur la tête de file, la traversée, l’indice et le rôle client ou serveur. Le [banc antérieur du pont](../../../tools/formal/event_cross.sh) a également été rejoué sur le candidat avec consommateur arbitraire.

## Reproduction locale

Depuis la racine dans l’[environnement du lot amont](../upstream-step-20261230/README.md#rejeu-local). Les profils français scindés à quatre amonts et 1 024 clés synthétiques ont les empreintes SHA-256 `6d75d65a5f82af6f67620aa3ab9058102b74bcc6bd9eab8f3fae0e0fb66ff373` en compact et `10201778136f90856538db2d4d146bc4569c478dc302c0d7ab723d83d27507ff` en complet. Les traces restent dans le répertoire de travail.

```bash
set -euo pipefail
d="$PWD/docs/reports/xleave-20261230"
work=$(mktemp -d)
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" PYTHONDONTWRITEBYTECODE=1
export CARGO_BUILD_JOBS=2 RUST_TEST_THREADS=3
cargo build --offline --locked --release -p ntp_fpga --bin top_gen
gen="$PWD/target/release/top_gen"
python3 -c 'for i in range(1,1025): print(f"{i} AES128 HEX:{i:032x}")' > "$work/synthetic.keys"
options=(--with-client --native32 --split-clocks --fr-upstream "--cmac-server-keys=$work/synthetic.keys")
"$gen" "$work/rtl" "${options[@]}"
"$gen" "$work/full" "${options[@]}" --full-metadata
top="$work/rtl/arty_top.v"
python3 "$d/replay.py" "$top" "$work/compact" | diff -u "$d/compact.csv" -
python3 "$d/replay.py" "$work/full/arty_top.v" "$work/wide" --phase 5 | diff -u "$d/full.csv" -
python3 "$d/mixed.py" "$top" "$work/mixed" | diff -u "$d/mixed.csv" -
python3 "$d/age.py" "$top" "$work/age" | diff -u "$d/age.csv" -
python3 "$d/reset.py" "$top" "$work/reset" | diff -u "$d/reset.csv" -
python3 "$d/tail/prove.py" "$top" "$work/tail"
python3 "$d/capture/prove.py" "$top" "$work/capture"
bash tools/formal/event_cross.sh "$top" "$work/event"
python3 "$d/return/prove.py" "$top" --mutations | diff -u "$d/return/results.txt" -
trace="$work/compact/promote-4-1-8.log"
python3 "$d/sensitivity.py" "$trace" | diff -u "$d/sensitivity.txt" -
python3 "$d/mutate.py" "$top" "$trace" | diff -u "$d/mutations.txt" -
cargo test --release --offline --locked -p ntp_fpga --test ntp_server_native32 --test top_split32 > "$work/tests.log" 2>&1
python3 "$d/../neighbor-20261230/tests.py" "$work/tests.log" "$d/x01.csv" 26
```
