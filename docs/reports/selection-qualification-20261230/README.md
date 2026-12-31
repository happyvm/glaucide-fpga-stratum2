# F02 — Sélection et dépendances entre amonts

**Caractérisation du 30 décembre 2026 avant correction.** Le [lot F02](../refid-20261230/README.md) rejoue ces scénarios après correction et vérifie la réadmission sur mesures fraîches.

Sur le profil scindé `BoardFrance`,
une boucle de références entre deux serveurs secondaires et un troisième
serveur qui suit l'un d'eux suffisent à déclencher **une commande de saut
de +1 s ou −1 s** au démarrage. Le quatrième serveur fournit un décalage
nul. Le [banc de discipline](loop_tb.sv) injecte des mesures synthétiques
à l'entrée du filtre. Il observe la commande du servo, sans la réinjecter
dans l'horloge. Les serveurs réels et la carte n'ont pas participé à cet
essai.

## Reproduction du défaut

Les quatre créneaux sont ceux du [profil français](../../../rtl/src/config.rs#L238).
Les valeurs sont les identifiants de référence en hexadécimal, dans l'ordre
réseau. Chaque ligne représente un amont configuré. La colonne RefID donne
la valeur annoncée dans la mesure synthétique de strate 2.

| Créneau | Identifiant du serveur | RefID annoncé | Référence | Décalage |
|---:|---|---|---|---:|
| 0 | `52417c88` | `b0892425` | 1 | ±1 s |
| 1 | `b0892425` | `52417c88` | 0 | ±1 s |
| 2 | `6dbeb1cb` | `52417c88` | 0 | ±1 s |
| 3 | `5240abd8` | `c000027b` | externe | 0 |

Le banc envoie quatre tours dans l'ordre 3, 0, 1, 2, avec le même signe
pour les trois premiers créneaux. Chaque tour a son propre T4, deux secondes
après le précédent. Les quatre mesures d'un tour ont le même T4, la même
génération zéro et le même délai de 2⁻¹⁰ s. La dispersion vaut 575 unités
de 2⁻³² s. Les deux valeurs de racine et LI sont à zéro.

| Variante du créneau 2 | Décisions par signe | Sélections valides | Commandes de saut |
|---|---:|---:|---:|
| Mode 0, référence au créneau 0 | 16 | 1, créneau 0 à la 16ᵉ décision | 1 du signe injecté |
| Mode 1, référence à lui-même `6dbeb1cb` | 16 | 0 | 0 |
| Mode 2, référence locale `c0a800fa` | 16 | 0 | 0 |

Les [six résultats](loop.csv) sont identiques avec les deux instances de
`arty_top_core_sync_engine` extraites des profils français avec et sans
table de clés serveur. Le banc vérifie aussi les constantes du filtre et
de la sélection au démarrage. Le maintien d'un même T4 par tour sert à
isoler la règle de sélection. Cette chronologie ne qualifie ni les dates
de réception réseau, ni la correction physique.

### Pourquoi la boucle passe

1. Le [client](../../../rtl/src/ntp_client32.rs#L880) interprète le RefID
   pour les réponses de strate 0. Une réponse de strate 2 qui satisfait les
   autres contrôles transmet ce champ [sans modification](../../../rtl/src/ntp_client32.rs#L939).
   Ce point vient de la lecture du code. Le banc commence à `Sample`.
2. Le [filtre](../../../rtl/src/clock_filter.rs#L600) écarte les références
   locales (`c0a800fa`, `76474715`, `9e6f8000`) et l'identifiant propre du
   créneau. Aucun de ces tests ne détecte 0 → 1 → 0. Les modes 1 et 2
   contrôlent effectivement les deux mécanismes de rejet.
3. La [sélection](../../../rtl/src/selection.rs#L602) cherche une dépendance
   envers le **précédent** pair système, sous condition `prev_v`. Au démarrage,
   les trois voix corrélées comptent séparément. Après une décision vide,
   [`fin_fail` efface `prev_v`](../../../rtl/src/selection.rs#L1214). La même
   boucle peut donc redevenir admissible. Le [servo](../../../rtl/src/servo.rs#L598)
   autorise le saut sur la première sélection valide qui dépasse son seuil.

La simulation établit ce comportement pour des RefID déclarés qui forment
un cycle. Elle n'établit pas qu'une hiérarchie saine de serveurs annoncerait
ces strates. Il faut distinguer ce cycle observable d'une majorité biaisée
par une origine externe commune. Le RefID seul ne garantit pas l'indépendance
des chemins ou des horloges.

## Essais isolés sur la sélection

Le [générateur](correlated.py) fournit les entrées et les résultats attendus
au [banc Icarus du dépôt](../../../rtl/hdl/tests/selection_tb.sv), qui compare
les 509 bits de chaque sortie. L'oracle exploite deux groupes à intervalles
disjoints, chacun à décalage constant, sans appeler le modèle de sélection.
Toutes les mesures sont valides, de strate 2, de même T4 et de même distance.
La gigue de 1 unité maintient les ex æquo dans le groupe. Les entrées
`PeerStat` sont synthétiques. Le banc impose aussi périodiquement une attente
de 560 cycles en sortie.

**492 scénarios, 2 088 événements, tous conformes à la caractérisation
attendue du circuit archivé.** Le [CSV](correlated.csv) répartit les résultats
finaux par signe, nombre de créneaux biaisés et mode de RefID. Une conformité
au cas `mutual` reproduit le défaut.

| Cas | Scénarios | Événements | Résultat observé |
|---|---:|---:|---|
| 1 biaisé sur 3 ou 4 | 120 | 456 | Décalage nul |
| 2 biaisés sur 4 | 96 | 384 | Aucune sélection |
| 2 biaisés sur 3, 3 ou 4 biaisés sur 4 | 216 | 840 | La majorité impose ±1 s |
| Références mutuelles sur 3 ou 4 | 60 | 408 | Alternance entre majorité biaisée et décision vide |

Les identifiants du banc isolé sont `c0000263`, `b70a6091`, `c6336404`
et `cb007107` pour les créneaux 0 à 3. Avec trois créneaux, seuls 0 à 2
émettent et `n_en=3`. Les cas `distinct` utilisent `c6336410 + indice`.
Dans les cas `shared`, les créneaux biaisés partagent `c000027b` et les
autres conservent leur référence distincte. Les créneaux biaisés ont les
indices les plus bas. Les six ou vingt-quatre ordres d'arrivée et les deux
signes sont exercés pour chaque répartition retenue.

Pour `mutual`, le dernier arrivant indépendant annonce `c6336410 + indice`.
Dans le groupe arrivé avant lui, les deux indices les plus bas se référencent
mutuellement et un éventuel troisième membre suit le premier. Les permutations
font varier les rôles. Exemple à trois créneaux, les RefID émis par 0, 1 et 2
sont respectivement `b70a6091`, `c0000263` et `c6336412`. La séquence 0, 1,
2, 2, 2, 2 donne vide, 0, vide, 0, vide, 0. À quatre créneaux, la séquence
0, 1, 2, 3, 3, 3, 3 donne vide, vide, 0, vide, 0, vide, 0.

## Couverture déjà disponible

La [matrice](matrix.csv) identifie 40 tests Rust retenus par nom, source
et ligne du journal local, tous réussis lors du [lot amont](../upstream-step-20261230/README.md).
Le contrôle a relu `out/upstream-step-20261230/tests.log` et recoupé les
[traces de co-simulation](../upstream-step-20261230/cosim.csv) avec `co.log`.
Cinq des 40 tests totalisent 14 traces. Une case vide dans `cosim` indique
qu'aucune trace de ce test n'a été comptée dans ce lot.

| Axe | Tests Rust retenus | Contrôles représentatifs |
|---|---:|---|
| Falsetickers | 5 | ±1,739 s sur chaque créneau, 24 ordres, deux signes, retour de la source. Comparaison par sous-ensembles sur 147 configurations à trois, 625 à quatre et 512 asymétriques. |
| Corrélation | 4 | Deux échelles fixes, lissage progressif sur deux sources, majorité instable, secondaire qui dépend du pair système. |
| Boucles RefID | 9 | Identifiant propre ou local, distinction d'un code primaire, purge de l'historique, réévaluation après bascule. La boucle mutuelle au démarrage manquait. |
| Majorité perdue | 12 | Six répartitions 2 contre 2 avant et après verrouillage, historique obsolète, perte puis reprise, grâce de 100 ms non renouvelable. |
| Changement de meilleur pair | 6 | Strate, vieillissement, seul pair utilisable, métadonnées sous attente et publication IPv4/IPv6. |
| Égalités | 4 | Seuil de bascule à trois fois la distance puis une unité au-dessus, égalité des scores, seuil de gigue et égalité de délai au filtre. |

Le journal `vectors.log` confirme les 473 scénarios et 1 994 événements de
la [référence existante](../../../tools/golden/ntpclient/vectors/selection.txt).
Les [9 phases de changement de pair](../roadmap-20261230/selection.csv) et
[36 phases de grâce](../roadmap-20261230/grace.csv) concordent octet pour
octet avec les deux fichiers du lot amont. Ces traces vérifient la publication
du statut en aval. Elles ne couvrent pas les dépendances mutuelles.

## Rejeu

Depuis la racine, avec Python 3 et Icarus 13.0. Le premier rejeu utilise le
[module archivé](selection.v), identique à celui du lot amont. Vérifier les
[empreintes des fichiers archivés](SHA256SUMS) avant la comparaison. Le contrôle intégral des sources Rust du manifeste nécessite la copie de travail antérieure à F02.

```bash
set -euo pipefail
d=docs/reports/selection-qualification-20261230
export PATH="$PWD/out/tx-analysis/usr/bin:$PATH"
work=$(mktemp -d)
export TMPDIR="$work"
trap 'rm -f -- "$work/loop" && rmdir "$work"' EXIT
grep -F "  $d/" "$d/SHA256SUMS" | sha256sum -c -
timeout 45 python3 "$d/correlated.py" | diff -u "$d/correlated.csv" -
```

Le banc complet requiert le Verilog scindé `BoardFrance`. Utiliser le fichier
local du lot amont ou le générer avec le binaire du même lot.

```bash
w=out/upstream-step-20261230
top="$w/rtl/arty_top.v"
# Variante sans table serveur, également vérifiée
# "$w/top_gen" "$w/replay-f02" --with-client --native32 --split-clocks --fr-upstream
# top="$w/replay-f02/arty_top.v"
timeout 45 python3 "$d/correlated.py" --top "$top" | diff -u "$d/correlated.csv" -
(ulimit -v 81920
 timeout 10 iverilog -g2012 -s loop_tb -o "$TMPDIR/loop" "$top" "$d/loop_tb.sv"
 timeout 15 vvp "$TMPDIR/loop" | sed -n '1,7p' | diff -u "$d/loop.csv" -)
```

Le contrôle des journaux existants est indépendant de la simulation.
Le SHA-256 du journal Rust d'origine est
`6fb7d2b9e95576f1bf51d41863c27b98bfbe4ab3923d938341930f37edc4d494`.

```bash
python3 "$d/matrix.py" "$w/tests.log" --campaign "$w" | diff -u "$d/matrix.csv" -
```

Le [script de recoupement](matrix.py) accepte aussi un nouveau journal de
tests sans `--campaign`. Les numéros de ligne peuvent varier selon l'ordre
d'exécution. Pour la procédure de génération des journaux, voir le
[rejeu du lot amont](../upstream-step-20261230/README.md#rejeu-local).

**Critère de correction proposé.** Une dépendance circulaire visible avant
la première sélection doit être écartée avant de compter les voix. Une
décision vide ne doit pas rétablir les mêmes voix circulaires. Rejouer aussi
les deux signes, le retrait du cycle puis le retour de sources indépendantes.
Les cas `mutual` et le mode 0 ont vocation à changer de résultat après
correction. Les limites des RefID externes communs restent à documenter
séparément.
