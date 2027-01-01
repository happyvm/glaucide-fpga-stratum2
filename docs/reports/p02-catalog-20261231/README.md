# P02 · Catalogue critique v1 du 31 décembre 2026

**P02 clos sur le profil numérique. Les 26 obligations sont démontrées dans leur périmètre.**
Le [catalogue figé](catalog.csv) porte sur le profil numérique scindé retenu
avec `floor39`, à quatre amonts IPv4 distincts. Le serveur accepte les
clients IPv4 et IPv6 en clair et signés. Les trois dernières assertions du
serveur sont couvertes par les [preuves de SRV05 et SRV06](../p02-cache-20261231/README.md).
Aucune méthode alternative n’a été nécessaire.

| Domaine | Démontrées | Partielles | Portée principale |
|---|---:|---:|---|
| RX | 1 | 0 | Fronts indépendants et intégrité des mots de la FIFO |
| Serveur et limiteur | 7 | 0 | Décision, compteurs, lecture, validité et garde |
| Client | 4 | 0 | Admission, RATE, offset et délai |
| Filtre et sélection | 4 | 0 | Historique, dispersion, distance et admissibilité |
| Horloge, servo et statut | 5 | 0 | Passage d’ère, verrouillage, sauts, alarmes et reprise |
| TX | 5 | 0 | Crédits, longueur, ordre, confirmation et émission MII |

## Clôture de SRV05 et SRV06

Les [quatre inductions](../p02-cache-20261231/README.md#preuves)
vérifient la lecture des deux voies du cache, la promotion, les
comparaisons enregistrées, le décalage des douze mots et le choix des
deux dates non nulles et distinctes. La non-nullité du temps TX de la
seconde voie, nécessaire pour SRV06, est démontrée par SRV05.
Les [60 simulations](cache.csv) activent les quatre combinaisons de
famille IP et de signature. Six erreurs injectées sont détectées par les
assertions attendues.

L’essai PDR sur le serveur complet a été interrompu pendant la conversion
des tableaux en portes, à environ 21 Go de mémoire. L’induction directe
à profondeur trois n’a pas établi l’invariant de l’en-tête à partir d’un
état arbitraire et le calcul de base a dépassé le délai. Un essai global
avec lectures abstraites a également expiré. Aucun de ces essais ne
démontre un défaut atteignable depuis le reset. Les preuves séparées
ont depuis établi les 21 assertions du serveur dans le profil retenu.

## Lecture du catalogue et des preuves

Chaque ligne associe un identifiant à une garantie vérifiable, son domaine,
ses preuves, ses activations et sa limite. Le statut `PROUVE` vaut pour le
contrat écrit. Une preuve locale peut utiliser des entrées libres ou une
hypothèse fournie à l’interface. Une activation indique comment le cas
conditionnel a été atteint dans ce périmètre. Elle peut aussi provenir
d’une simulation. Le total de 26 ne mesure ni la couverture du code ni
une proportion d’assertions du circuit entier.

- [Déclarations](declarations.csv) et [modules](modules.csv) prolongent
  [P01](../proof-inventory-20261230/README.md). Les 854 déclarations de
  58 unités comprennent 635 assertions, 48 hypothèses et 171 objectifs
  de couverture. Les 41 rapprochements d’hypothèses par libellé et les
  7 hypothèses d’environnement demandent une lecture par interface.
  Les deux images comportent chacune 102 modules. Dans les 61 modules
  portant des propriétés, on relève 628 assertions étiquetées, 60 hypothèses,
  180 objectifs et 35 contrôles conditionnels de métadonnées. Une unité
  Rust peut être instanciée plusieurs fois.
- La colonne `group` oriente la lecture. P03 traite les autres traversées
  d’horloges, R02 les protocoles auxiliaires et OTHER le PHY et le banc
  élémentaire. Le périmètre critique de P02 couvre l’intégrité des interfaces
  retenues et les calculs temporels. Le délai de service relève de S01,
  les exigences RFC de R02 et les garanties physiques du suivi Vivado.
- `selectors` décrit les cibles possibles et `matching_labels` indique les
  libellés effectivement trouvés dans leurs sources SBY. Une correspondance
  textuelle ne garantit ni la même spécialisation ni le déclenchement.
  Treize assertions et un objectif n’ont aucun sélecteur direct. Le CRC
  par mot utilise un [banc symbolique séparé](../crc-word32-20261230/README.md).
  La colonne `direct_scope` distingue les assertions vérifiées directement
  sur le client et le serveur et indique la preuve utilisée.
- Les [50 verdicts archivés](../slices-20261231/tx-depth/density/qualification/units.csv)
  ont été relus dans les résultats privés de la qualification. On retrouve
  23 inductions et 23 PDR réussis, un contrôle symbolique et SAT du CRC,
  un succès borné à 13 pas sur `tx_path` et deux échecs à entrées libres.
  Sept sélecteurs disposent aussi d’un rejeu de couverture. Le bilan
  unitaire reste à **48/50**. Les deux contre-exemples ont été
  [exclus dans la configuration retenue](../p02-top-20261231/README.md).
- Les noms des bancs locaux renvoient aux [résultats du rejeu](results.csv).
  Les références `top`, `length`, `mac`, `store`, `retire` et `wire`
  reprennent les résultats existants du [routage](../p02-top-20261231/results.txt),
  des [longueurs](../p02-length-20261231/results.txt), du [MAC](../p02-mac-20261231/results.txt),
  du [magasin](../store-20261231/README.md), des [confirmations](../p02-retire-20261231/results.txt)
  et du [MII](../p02-wire-20261231/results.txt). Les preuves TX se composent
  sous leurs contrats. La continuité jusqu’au dernier quartet suppose la
  poursuite des fronts TX sans reset tardif.

## Rejeux ciblés

### Réception, serveur et limiteur

La [FIFO RX](../cdc-20261230/rx/README.md) passe les deux inductions,
les quatre témoins et les trois contrôles négatifs sur le SFD actuel.
Le [limiteur](../qualification-20261231/limit.py) passe le contrôle SAT des
équations de décision et de débit. La [case arbitraire](../qualification-20261231/bucket.py)
passe huit assertions et quatre témoins, dont la saturation et le passage
de seconde `ffffffff → 0`. La projection libère les autres lectures et
les entrées de contrôle. Le quota porte sur une case partagée. Il n’interdit
ni RATE ni l’admission probabiliste au-delà de huit débits.

Le serveur unitaire en clair ne suffit pas pour le profil mixte. Sur les
21 assertions intégrées au serveur généré, 16 passent par PDR avec
[abstraction des lectures](control.py). La valeur du compteur est libre
sauf si la même adresse a été lue au front précédent sans reset ni écriture.
Les données du cache et l’état du calcul de signature sont libres.
[Une induction distincte](header.py) démontre deux assertions supplémentaires
avec sept invariants auxiliaires, dont la relation entre les deux longueurs
et l’alignement de la version mémorisée. Les deux issues de la comparaison
de signature restent possibles. Les [preuves du cache et des mots](../p02-cache-20261231/README.md)
établissent les trois assertions restantes. Ces essais vérifient le contrôle
et les données temporelles sans évaluer le calcul de signature.

Le [banc Icarus](server_tb.sv) emploie les vraies mémoires du module,
une entrée de hachage synthétique et des requêtes locales en clair.
Il observe les deux admissions normales, RATE, le silence, une annulation
avant métadonnées et un abandon en cours de réponse en 26 décisions.
Il sert de témoin d’activation. Les trames signées figurent aussi dans le
[rejeu des longueurs](../p02-length-20261231/README.md).

### Client, filtre et sélection

Les 17 assertions du client passent par PDR avec les adresses et la période
du module de configuration. Les cinq objectifs applicables sont atteints
aux pas 53 à 55. Les deux objectifs de refus ou de RATE collectifs exigent
plusieurs associations à la même adresse. Ils sont retirés du seul banc
de couverture. Un changement de configuration impose de les réexaminer.

Le [banc de mesure](measure.py) conserve les deux étages du client et
laisse libres les quatre dates, la phase et l’attente TX. Les sept
[assertions](arithmetic.svh) passent par induction. Six témoins couvrent
le franchissement d’ère, une somme négative impaire, le délai négatif,
les deux planchers extrêmes de précision et le bit de signe seul.
L’oracle compare le décalage et le délai aux champs de sortie. L’ordre
physique de deux dates n’est univoque qu’à moins d’une demi-ère.

Le filtre et la sélection ont le même corps que les unités qualifiées
après adaptation des ports d’horloge et de reset. L’hypothèse de stabilité
des identités et du nombre de pairs est satisfaite par le câblage constant.
La garantie sur le pair système suppose que l’intersection a laissé
un survivant. Les sorties invalide et valide sont atteintes aux pas
168 et 774 sur des statistiques dirigées. Le [banc du filtre](stimulus.py)
réunit les dix conditions de couverture dans un registre de suivi.
Une vérification bornée à 545 fronts confirme leur activation avant
le contrôle au cycle 542. Le [retrait supprimé](negative.py) provoque
l’échec attendu à la trame 543 d’ABC. L’induction des invariants du filtre
reste indépendante de ce scénario.

### Horloge et discipline

Les 15 assertions de l’accumulateur passent par induction avec deux
témoins, dont un retour naturel à zéro après un saut. Le [servo marqué](../discipline-20261230/proof/tagged.sh)
passe 37 assertions internes et 11 vérifications supplémentaires. Le statut
passe ses 30 assertions directement sur le profil scindé. Les dix objectifs
des deux modules sont atteints. Les [sept témoins complémentaires](threshold.py)
incluent les valeurs au seuil de 128 ms et juste au-dessus, les deux signes
du saut, la frontière de 1 000 secondes et le retour de PANIC en SYNC sans
saut. Le contrôle SAT du [pipeline d’alarme](../retry-20261231/panic.svh)
vérifie la propagation sur cinq instants depuis un état libre. Il ne borne
pas la durée de reconvergence. La notification intercalaire passe par PDR
avec un témoin de réception pendant une attente.

## Reproduction hors carte

Base `5af99c3` avec les changements locaux de la [qualification](../slices-20261231/tx-depth/density/qualification/README.md).
Le rejeu utilise SBY 0.72, Yosys 0.66, Z3 4.13.3 et Icarus 13.
Conserver les profils générés et les sorties dans des dossiers privés.
La qualification contient le profil compact sous `profiles/rtl/arty_top.v`.
Depuis la racine du dépôt avec les exécutables dans le PATH, fournir
`QUALIFICATION`, `SFD` et un chemin `REPLAY` encore inexistant.

```bash
report=docs/reports/p02-catalog-20261231
bash "$report/replay.sh" "$QUALIFICATION/profiles/rtl/arty_top.v" "$SFD" "$REPLAY"
python3 "$report/audit.py" "$QUALIFICATION" "$SFD" "$REPLAY"
```

Le contrôle sans solveur relit les verdicts, recompte les assertions et
les témoins, compare les [sources et profils](inputs.csv), les
[unités](units_sha256.csv) et les [modèles de preuve](models_sha256.csv).
Les chemins de preuve sont relatifs. La correspondance entre obligation
et preuve reste une revue humaine. Le mode explicite `--freeze` régénère
les tables après revue d’un nouveau profil. Il faut alors également revoir
la liste et les statuts du catalogue. Le rejeu complet de la campagne
unitaire et les essais physiques ne font pas partie de cette vérification.
