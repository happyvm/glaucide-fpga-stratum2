# F02 — Vote des amonts et boucles de références

30 décembre 2026 · [Plan de qualification](../../COMPLETION.md) · `opt/limiter-timing` sur `73712ac`, modifications locales

**Le servo ne commande plus de saut dans les deux cas de boucle à ±1 seconde.** Les témoins où trois sources indépendantes déclarent le même décalage produisent encore une commande du signe attendu. La [caractérisation initiale](../selection-qualification-20261230/README.md) et ses fichiers de référence restent disponibles.

## Décision de sélection

Au démarrage, le client français attend une majorité de trois amonts sur quatre. Dans le cas reproduit, A et B se désignent mutuellement, C suit A et D annonce une référence externe. Les trois premiers déclarent un décalage commun. L’ancienne vérification recherchait seulement la dépendance au précédent pair système. Il n’y en a aucun au démarrage ou après une décision vide.

Le [calcul partagé](../../../rtl/src/ntp_types.rs) suit les dépendances des secondaires de strate 2 à 15 vers les identifiants configurés. Il écarte les cycles et toute chaîne qui les rejoint. En profil multisource, il écarte aussi une chaîne qui attend un parent configuré encore absent. Cela ferme la fenêtre entre les arrivées des membres d’une boucle. En contrepartie, un secondaire honnête qui nomme un autre amont configuré doit attendre que ce dernier produise une statistique valide. La distance racine et l’exclusion temporaire du suiveur du précédent pair système restent deux contrôles distincts.

- Un code de strate 1 arrête la recherche, même s’il a les mêmes octets qu’une adresse.
- [ClientSync](../../../rtl/src/client_sync.rs) remplace les identifiants des créneaux désactivés par une copie du premier actif. Aucune valeur de 32 bits n’est réservée pour cette opération. Le profil sans amont ne produit pas de mesure. Le profil mono-amont rejette déjà la référence à soi à l’entrée du filtre.
- Lors d’une collision d’identifiants, un seul parent correspondant présent suffit à établir la présence. Toute branche présente conduisant à un cycle ou à une dépendance irrésolue fait rejeter la chaîne.
- Une référence externe partagée n’établit pas l’indépendance des sources. Dans les 216 témoins où un groupe biaisé détient la majorité sans boucle visible, le groupe impose toujours ±1 seconde. Le choix de références indépendantes reste nécessaire.

## Pourquoi le filtre intervient

Un changement de RefID ne remplace pas forcément la mesure de délai minimal. Si la sélection seule libérait les voix à la disparition de la boucle, un décalage enregistré pendant la boucle pourrait revenir sous une référence saine.

Le [filtre](../../../rtl/src/clock_filter.rs) remet à zéro la fenêtre d’un créneau lorsque son ensemble de parents internes change. À la fin du vieillissement, il connaît la présence d’un résultat antérieur et le masque des échantillons utilisables. Il en déduit la validité qui sera transmise. Les huit rangs lui laissent le temps d’éliminer les chaînes en quatre itérations. Au transfert de la statistique, les bits de présence et d’initialisation de toutes les lignes bloquées tombent ensemble. Le contenu résiduel de la RAM n’est plus utilisable, même si le premier événement suivant est un sondage perdu.

La [sélection](../../../rtl/src/selection.rs) reçoit les mêmes statistiques dans le même ordre. Pendant les seize cycles de calcul des distances, elle écarte les voix bloquées dès la première écriture d’éligibilité au quatrième cycle. À la fin du calcul, elle efface les lignes concernées. Le retour du seul parent ne réactive aucun descendant. Le flot garde un `PeerStat` de 453 bits par événement et un `Selected` de 509 bits par décision. Les séquenceurs conservent leurs durées.

## Résultats sur le Verilog généré

| Banc | Résultat |
|---|---|
| [Groupes corrélés](selection/selection.py) | 492 scénarios et 2 088 événements. Les 60 cas de boucle donnent une décision vide à chaque événement. Les 432 autres scénarios gardent leurs résultats. |
| [Dépendances et reprise](selection/scenarios.csv) | 2 304 scénarios et 36 864 événements. Les boucles d’un à quatre membres couvrent les 24 permutations de rôles et les 24 ordres d’arrivée. La réadmission, la rechute, cinq modes de perte du parent et la conservation du pair en cas d’égalité sont vérifiés. |
| [Discipline](selection/discipline_tb.sv) | Deux profils français avec et sans table serveur, mêmes [20 résultats](selection/discipline.csv). Douze séquences de 69 événements couvrent la reprise à froid et après perte d’une majorité acquise, dans les deux sens. Les trois sources initialement biaisées et leurs descendants retrouvent leur droit de vote sur des mesures fraîches. |
| [Vecteurs de référence](../upstream-step-20261230/vectors.sh) | 1 100 événements du filtre, attente maximale de 609 cycles après disponibilité, borne de 640. Les 473 scénarios et 1 994 événements de sélection passent sans modification des vecteurs. |
| [Canaux de la discipline](../../../tools/mixed/check_selected.sh) | 432 décisions en 196 368 cycles avec les canaux de référence et les canaux optimisés, dont 324 utilisables. Espacement minimal de 168 cycles et une commande de saut. |

Le banc isolé compare les 509 bits de chaque sortie. Le CSV résume le résultat final de chaque scénario. Les colonnes `zero` et `biased` comptent les sélections finales de décalage nul et non nul. Les attentes intermédiaires sont contrôlées directement par le banc.

Dans le [banc de discipline](selection/discipline_tb.sv), les modes 0 à 2 reprennent les six cas d’origine, boucle, référence à soi et référence locale pour chaque signe. Le mode 3 contrôle une majorité sans boucle. Dans les modes 4 à 6, les anciens minima ont un délai de 2⁻¹⁰ s et les mesures de reprise un délai deux fois plus long. Le mode 4 rend les références externes. Dans les modes 5 et 6, seul le pivot rompt la boucle. Un descendant suit respectivement le pivot ou le second membre du cycle.

La passe 0 commence sans majorité. La première décision valide intervient au 19ᵉ événement après rupture dans chacun des six cas. La passe 1 intervient après acquisition d’une chaîne saine puis fermeture du cycle sur les quatre créneaux. La première décision valide arrive au quatrième événement après rupture. Après la première acquisition de la génération, la règle existante autorise en effet le seul survivant sain à fournir une sélection. Les anciennes voix des trois autres créneaux restent exclues.

Le scénario `+retain` maintient artificiellement les quatre bits d’initialisation du filtre pendant la seconde boucle. Le banc détecte le retour d’une ancienne mesure au créneau 1 lors du 39ᵉ événement. Avec le RTL du lot précédent, le témoin de démarrage échoue dès la 16ᵉ décision et la sélection isolée dès l’événement 1 681.

## Preuves

La [fermeture transitive indépendante](proof/README.md) vérifie le calcul des chemins, la purge et les transitions sur les deux modules émis. Huit témoins locaux satisfont les invariants. Les sept contrôles négatifs sont détectés. Les témoins locaux peuvent partir d’un prédécesseur libre. Les scénarios de discipline couvrent le démarrage effectif.

Les 65 assertions du filtre et les dix [invariants auxiliaires](../../../tools/formal/clock_filter_invariants.vh) passent par induction de profondeur trois. La présence prédite correspond à la validité publiée, y compris si le consommateur attend. La vérification [du premier événement](../../../tools/formal/filter_restart.sh) tient compte de la purge lors de l’envoi et passe également sur l’ancien câblage. Les [cinq contrôles de génération](../upstream-step-20261230/check.py) passent, leurs cinq mutations sont détectées.

Les 36 assertions de la sélection et les sept [invariants auxiliaires](../../../tools/formal/selection_invariants.vh) passent par induction de profondeur cinq en 252 secondes avec Z3. Le premier essai limité à 170 secondes n’avait pas conclu. Les 128 bits d’identifiants et le nombre d’amonts actifs restent symboliques et constants pendant l’essai, comme dans la configuration câblée. La preuve ne couvre donc pas un changement de configuration en service.

Les 1 043 tests Rust ordinaires et le test long réussissent, dont 148 tests multihorloges. Les [40 cas historiques](matrix.csv) de la matrice F02 passent. Les [cinq nouveaux tests Rust](cosim.csv) concordent avec le Verilog sur 18 traces en co-simulation. Les 226 tests Python passent, dont les neuf ajouts aux modèles du filtre et de la sélection.

## Portée

Les mesures sont synthétiques. Le banc de discipline commence à `Sample` et s’arrête à la commande du servo, sans réinjection dans l’horloge. Les délais de reprise mesurés en nombre de statistiques dépendent du scénario. L’authenticité des déclarations et l’indépendance des références externes ne se déduisent pas du graphe. Les essais physiques et la précision UTC restent à qualifier.

Sur 102 modules du profil scindé à 1 024 clés synthétiques, seuls `arty_top_core_sync_engine_filter` et `arty_top_core_sync_engine_selection` changent depuis le [lot reset](../cdc-20261230/README.md). Les empreintes SHA-256 sont calculées avant instrumentation SFD.

| Profil français | SHA-256 de `arty_top.v` |
|---|---|
| Table de 1 024 clés synthétiques | `52c88a53864c9e751835b2e9c0e4058608e4dd25b543927659c868ae5a7de790` |
| Sans table serveur | `a7d40d212ff936e0b17e8f4260d9842429d74b909f4a3458342e46e79cd87c93` |

## Rejeu local

Depuis la racine, dans l’[environnement du lot amont](../upstream-step-20261230/README.md#rejeu-local). Le contrôle `+retain` attend précisément l’erreur `stale PeerStat`. Tout autre verdict interrompt le rejeu.

```bash
set -euo pipefail
d="$PWD/docs/reports/refid-20261230"
work=$(mktemp -d)
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}" PYTHONDONTWRITEBYTECODE=1
export CARGO_BUILD_JOBS=2 RUST_TEST_THREADS=3
cargo build --offline --locked --release -p ntp_fpga --bin top_gen --bin formal_gen
gen="$PWD/target/release/top_gen"
python3 -c 'for i in range(1,1025): print(f"{i} AES128 HEX:{i:032x}")' > "$work/synthetic.keys"
"$gen" "$work/rtl" --with-client --native32 --split-clocks --fr-upstream "--cmac-server-keys=$work/synthetic.keys"
"$gen" "$work/plain" --with-client --native32 --split-clocks --fr-upstream
top="$work/rtl/arty_top.v"
cargo test --release --offline --locked -p ntp_fpga --no-fail-fast >"$work/tests.log" 2>&1
cargo test --release --offline --locked -p ntp_fpga --test clock_disc -- --ignored >"$work/slow.log" 2>&1
python3 "$d/../inventory-20261230/inventory.py" --candidate "$work/tests.log" "$work/slow.log"
python3 "$d/../selection-qualification-20261230/matrix.py" "$work/tests.log" > "$work/matrix.csv"
# L’ordre des sorties de libtest dépend de l’ordonnancement.
diff -u <(cut -d, -f1-6 "$d/matrix.csv") <(cut -d, -f1-6 "$work/matrix.csv")
for suite in golden golden/ntpclient formal ntpperf mixed; do
    python3 -m unittest discover "tools/$suite"
done
bash "$d/cosim.sh" "$work/cosim" | diff -u "$d/cosim.csv" -
bash "$d/selection/replay.sh" "$top"
bash "$d/../upstream-step-20261230/vectors.sh" "$top"
bash tools/mixed/check_selected.sh "$top"
python3 "$d/proof/prove.py" "$top" --compare "$work/plain/arty_top.v" --mutations > "$work/proof.log"
diff -u "$d/proof/results.txt" "$work/proof.log"
export FORMAL_GENERATOR="$PWD/target/release/formal_gen" FORMAL_WORK_DIR="$work/prove"
bash tools/formal/prove.sh clock_filter prove 3
FORMAL_STATIC_PEER_IDS=1 bash tools/formal/prove.sh selection prove 5
bash tools/formal/filter_restart.sh "$top"
python3 "$d/../upstream-step-20261230/check.py" "$top" --mutations
```
