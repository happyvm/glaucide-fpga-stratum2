# F02 — Preuve du traitement des dépendances RefID

Le 30 décembre 2026, Yosys 0.66 a vérifié le calcul des dépendances sur les
modules de [sélection](../../../../rtl/src/selection.rs) et de
[filtrage](../../../../rtl/src/clock_filter.rs) issus du générateur.
Les deux profils français scindés, avec et sans table serveur, contiennent
les mêmes octets pour chacun de ces deux modules. Le [journal](results.txt)
donne les empreintes des modules extraits, les deux preuves par module, les
huit témoins locaux et les sept mutations détectées.

## Règle indépendante

Le [moniteur commun](graph.vh) construit une matrice booléenne de quatre
lignes. Un arc de i vers j indique que le secondaire i nomme le créneau j.
Les deux créneaux doivent être présents. Un primaire n'a pas d'arc sortant.
Une référence externe peut être commune à plusieurs sources sans définir
d'arc interne. En mode multisource, si un RefID correspond à un ou plusieurs
créneaux configurés et qu'aucun n'est présent, le créneau qui le déclare est
bloqué.

La fermeture transitive de Warshall détermine tous les chemins **non vides**.
La diagonale signale les membres de cycles, y compris les boucles sur
soi-même. La cible à exclure est l'union des cycles, des références à un
parent interne manquant et des créneaux qui peuvent atteindre l'un de ces
deux groupes. Avec plusieurs correspondances présentes pour le même RefID,
un seul chemin vers une cible exclue suffit.

Le [circuit](../../../../rtl/src/ntp_types.rs) réduit son masque à chaque
front. L'oracle compare le masque transitoire aux puissances 1, 2 et 3
de la matrice, en conservant les chemins déjà arrivés à un parent
manquant. Dès le quatrième front, il compare directement à la fermeture
transitive. Sur quatre sommets, quatre arcs successifs imposent une
répétition.

## Portée de la preuve

Le [pilote](prove.py) ajoute les moniteurs dans une copie temporaire des
modules. Les sorties ordinaires ne sont plus demandées au solveur. Les
moniteurs lisent les registres et les signaux du circuit généré. Aucun
signal n'est forcé à une valeur attendue. Les directives de preuve intégrées
au projet sous `FORMAL` ne sont pas activées ici.

Dans chaque module, une première requête SAT vérifie l'état initial déclaré.
Une seconde supprime les contraintes d'initialisation et cherche un
contre-exemple sur une transition quelconque. Elle vérifie entre autres
`legal(t) ⇒ legal(t+1)` et le retour à l'état initial surveillé après
reset. Ces deux requêtes établissent l'invariant par induction, quelle que
soit la durée d'exécution. Les témoins utilisent des contraintes distinctes
et n'interviennent jamais dans la preuve.

### Sélection

Le [moniteur de sélection](selection.vh) vérifie les points suivants.

- À l'admission, les champs de `PeerStat` déterminent la validité et
  les lignes d'adjacence. Un changement de génération efface les autres
  lignes. Un événement périmé ne les remplace pas.
- Hors reset, chaque admission ouvre 16 cycles consécutifs de calcul
  des distances. Les quatre écritures d'éligibilité interviennent aux
  cycles 4, 8, 12 et 16. Le premier vote utilise déjà le masque final.
- Les conditions de distance et de dépendance envers le précédent pair
  système conservent leur rôle. Un créneau qui les satisfait ne reçoit
  de voix que si la fermeture le permet. Les votes déjà calculés restent
  compatibles avec la fermeture.
- À la sortie, le circuit invalide et efface les lignes bloquées. Aucun
  cycle ni parent manquant bloquant ne subsiste en dehors du calcul des
  distances.

Le passage d'un état légal au suivant suppose que le prédicat `n_en > 1`
reste stable. Le [câblage](../../../../rtl/src/client_sync.rs) impose
une valeur fixe. La construction des arcs est vérifiée pour tous les
identifiants de 32 bits, collisions comprises. La distance et la relation
avec le pair système sont observées à l'entrée de la décision. Leur
calcul arithmétique et la suite de l'élection restent hors de ce contrôle.

### Filtre

Le [moniteur du filtre](filter.vh) vérifie les écritures des lignes et du
masque de présence, dont l'invalidation à la nouvelle génération.
Chaque rang nécessite au moins un front. Après trois rangs par exemple,
le calcul du masque a déjà effectué au moins trois itérations et peut
avoir atteint la fermeture. Les huit rangs sont terminés avant la sortie.
À ce stade, le masque correspond à la fermeture, y compris pendant une
attente du consommateur.

L'envoi retire les créneaux bloqués de `present` et de `initialized`. Le
premier événement d'un créneau désactivé redémarre avec `p_hv` nul et un
registre de portée vide ou limité à la nouvelle mesure. Le même contrôle
s'applique lors d'un changement d'ensemble des parents internes et en cas
de boucle directe. Les anciens mots de RAM peuvent rester présents
physiquement.

Le filtre traite tout parent interne manquant comme bloquant. En profil
mono-amont, les emplacements inactifs reprennent l'identité de l'unique
source, dont la référence à soi est déjà rejetée. La preuve vérifie le
chargement du masque à partir de la portée, des métadonnées et des
indicateurs de mesure à la fin du vieillissement. La concordance de cette
prédiction avec la validité finalement publiée relève du
[contrôle séparé du filtre](../../../../tools/formal/clock_filter_invariants.vh).
Ces preuves locales n'établissent ni la composition de la chaîne jusqu'au
servo ni l'indépendance de sources qui annoncent une même référence externe.

## Témoins et contrôles négatifs

Les témoins satisfont une transition depuis un prédécesseur libre respectant
l'invariant. Ils confirment que les branches étudiées ne sont pas vides.
L'accessibilité de ces prédécesseurs depuis le démarrage n'est pas exigée.

| Module | Témoin | Effet observé |
|---|---|---|
| Sélection | `chain` | 0 → 1 → 2 → 3, puis fin de chaîne. Le créneau 0 est éligible. |
| Sélection | `cycle` | 0 → 1 → 2 ↔ 3. Les quatre créneaux sont bloqués. |
| Sélection | `missing` | 0 → 1 → 2 → 3 absent. Les trois créneaux présents sont bloqués. |
| Sélection | `alias` | 0 désigne 1 et 3. Seul 1 est présent, sans dépendance. Le vote de 0 passe. |
| Sélection | `purge` | 0 ↔ 1 et 2 → 0. Seul le créneau 3 reste valide et éligible. |
| Filtre | `stall` | La même boucle reste visible pendant une attente en sortie. |
| Filtre | `purge` | L'envoi ne garde que le créneau 3 initialisé et présent. |
| Filtre | `change` | Passage d'un parent interne à un parent externe. L'ancien point est invalidé et la portée vaut un. |

Dans les copies mutées de la sélection, le banc détecte un bit absent du
masque initial, l'oubli du parent manquant, l'emploi du masque un cycle
trop tôt pour la première voix et la conservation d'une ligne bloquée.
Côté filtre, il détecte la mise à zéro prématurée du masque, la conservation
des indicateurs d'initialisation et l'absence de redémarrage lors du
changement de parent. Chaque mutation exige un contre-exemple SAT. Une
erreur d'élaboration ou un dépassement de temps fait échouer le rejeu.

## Rejeu

Depuis la racine, avec Python 3.9 ou ultérieur et Yosys 0.66. Les deux
répertoires doivent contenir les sorties du générateur du même lot.

```sh
set -eu
d=docs/reports/refid-20261230/proof
w=out/refid-20261230
export OMP_NUM_THREADS=1 MALLOC_ARENA_MAX=2
python3 "$d/prove.py" "$w/rtl/arty_top.v" --compare "$w/plain/arty_top.v" \
    --mutations > "$w/proof-results.txt"
diff -u "$d/results.txt" "$w/proof-results.txt"
```

Le contrôle `--compare` est facultatif pour un seul profil. Après une
modification du générateur, vérifier d'abord les nouveaux résultats et les
sites de mutation. Une empreinte différente demande de réexaminer la version
couverte.
