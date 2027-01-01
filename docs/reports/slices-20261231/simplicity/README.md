# Où simplifier le traitement NTP ?

**Mise à jour après routage.** L’[essai sur le filtre généré depuis Rust](../filter/README.md) a confirmé l’équivalence et la disparition de l’additionneur. Le circuit complet occupe 180 slices supplémentaires. La référence [`region`](../density/README.md) reste à 12 997 slices. L’[essai de gigue sur 35 bits](../jitter/README.md) supprime les 116 FF prévus dans le sélecteur et ajoute 436 slices au circuit complet. Les quatre registres restent sur 64 bits. Les mesures Yosys ci-dessous décrivent l’étude initiale.

## 1. Filtre · un seul accumulateur pour la gigue

Dans [ClockFilter](../../../../rtl/src/clock_filter.rs#L1190), le vieillissement et le calcul des carrés utilisent le même multiplicateur série. Après le vieillissement, [chaque carré](../../../../rtl/src/clock_filter.rs#L1251) repart de zéro dans `macc`. Un second additionneur transfère ensuite le résultat dans `jsum`. Seule la somme finale alimente la division. Le nombre de termes et le dénominateur ne changent pas.

Le [banc](filter.py) construit une copie du seul filtre Verilog. Il remet `macc` à zéro à la fin du vieillissement. Les produits suivants s’ajoutent directement à cette somme. Il garde le cycle de `S_JACC`, même si ce cycle n’effectue plus d’addition. Supprimer cet état avancerait la sortie d’un cycle par carré.

La preuve Yosys SAT vérifie les initialisations à zéro et la conservation de la relation suivante à chaque front, pour toute entrée, reset et disponibilité en aval compris.

- Pendant le vieillissement, `jsum` est nul. Les deux valeurs de `macc` coïncident pendant le produit et sa lecture.
- Pendant le classement, le balayage, le choix et la décision finale, le nouvel accumulateur contient l’ancien `jsum`.
- Pendant le produit d’un carré et le cycle `S_JACC`, il contient l’ancien `jsum + macc` sur 80 bits.
- Après chargement du dividende, cette relation devient inutile. Tout le reste de l’état, mémoires comprises, reste identique à chaque front.

Les [trois profils](results.txt) passent sur les 456 bits de sortie, données invalides comprises. Après expansion des mémoires, le modèle passe de 10 452 à 10 372 bits d’état et de deux additions sur 80 bits à une seule. Le [comptage isolé](run.sh) de Yosys 0.66 pour XC7 donne 897 → 817 FDRE, 150 → 130 CARRY4 et 117 RAM32M dans les deux cas. Il s’arrête avant l’affectation aux LUT. Une tentative de synthèse complète du module isolé s’est bloquée dans ABC et a été interrompue. Ces résultats ne donnent ni l’occupation en slices ni le timing du candidat.

## 2. Sélection · 35 bits par mesure de gigue

Les [quatre registres](../../../../rtl/src/selection.rs#L298) contiennent 256 bits. Les consommateurs matériels se répartissent en trois groupes.

- La [distance racine](../../../../rtl/src/root_distance.rs#L44) sature sur 33 bits. Il suffit de connaître les bits faibles et de savoir si les bits à partir de 33 sont tous nuls.
- Le [minimum de gigue](../../../../rtl/src/selection.rs#L792) sature sur 34 bits.
- Le [carré de la gigue du pair système](../../../../rtl/src/selection.rs#L865) utilise exactement les 34 bits faibles.

Conserver les bits 0 à 33 et le OU des bits 34 à 63 donne 35 bits. Par exemple, zéro et 2^34 ont les mêmes 34 bits faibles. La distance et le minimum doivent encore les distinguer. Une saturation systématique à 34 bits modifierait aussi les bits faibles lus par le troisième calcul.

Le [banc](jitter.py) compare deux exemplaires du sélecteur actuel, l’un avec l’état original et l’autre avec ces quatre valeurs projetées. La projection est idempotente et conserve zéro. Les 511 bits de sortie et le reste de l’état suivant coïncident. Les quatre futures mesures coïncident après projection. Chaque profil passe pour des états et entrées arbitraires. Le contrôle négatif qui oublie le bit de dépassement échoue comme prévu. Le résultat établit que 140 bits suffisent pour ces quatre registres. Les **116 bits de différence** sont une possibilité avant intégration. Le test ne modifie ni `PeerStat`, ni les deux cases du canal, ni les calculs de référence utilisés dans les assertions Rust. Le [candidat mesuré](../jitter/change.patch) conserve un contrôle indépendant sur 64 bits.

## 3. Rust · supprimer les copies inutiles et limiter les divergences

Les émetteurs [UDPv4](../../../../rtl/src/udp4_tx32.rs#L155) et [UDPv6](../../../../rtl/src/udp6_tx32.rs#L160) écrivent chacun le premier octet dans `hi` sans le relire. Aucun FF correspondant dans le checkpoint. Avant retrait, mettre à jour le [banc historique](../data-fifo/prove.py) qui contrôle le nombre de registres de la source étudiée, ou le rejouer sur les sources archivées. Les calculs de taille, de fin du dernier mot et de masque sont communs. De petites fonctions pures permettraient de les maintenir ensemble tout en gardant deux moteurs indépendants et leurs pseudo-en-têtes propres. En revanche, [`xl_events`](../../../../rtl/tests/ntp_server_native32.rs#L909) est lu par un test externe au module serveur.

## Lecture du placement existant

Le [relevé](sites.csv) vient du [checkpoint routé](../density/region/images.sha256) ouvert en lecture seule. Les 120 FF hauts des quatre gigues touchent 27 slices, dont quatre ne contiennent que ces FF. Les 80 FF de `jsum` partagent leurs 20 sites avec d’autres cellules. Ce décompte ignore la logique susceptible de disparaître en même temps et le déplacement des autres blocs. Aucun gain en slices n’est déduit de ces chiffres.

## Rejeu

Les sorties de travail restent privées. Depuis la racine du dépôt, utiliser le répertoire de [sélection partagée](../selection/README.md) contenant les profils `plain`, `after` et `synth/rtl`. Le premier script lance les preuves et le comptage XC7. La seconde partie relit les sites du routage initial sous Vivado 2026.1.

```bash
study=$PWD/docs/reports/slices-20261231
d=$study/simplicity
ref=$PWD/out/select-area.VT0xpFB5
base=$PWD/out/density.iXw9okNX/region
work=$(mktemp -d "$PWD/out/simplicity.XXXXXXXX")
bash "$d/run.sh" "$ref" "$work/proofs" > "$work/results.txt"
diff -u "$d/results.txt" "$work/results.txt"
cd "$work"
vivado -mode batch -nojournal -nolog -source "$d/inspect.tcl" -tclargs "$base/route/post_route.dcp"
python3 "$d/sites.py" registers.tsv "$base/sites.tsv" | diff -u "$d/sites.csv" -
```
