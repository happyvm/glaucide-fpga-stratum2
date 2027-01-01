# Serveur NTP sur `net_auto`

**31 décembre 2026 · Conserver le serveur d’origine.** Les deux changements réduisent le nombre de LUT et de FF, mais augmentent la surface du circuit complet. L’objectif de 80 % sur Arty A7-100T est de 12 680 slices. La référence en occupe 12 884, soit **204 à gagner**. Aucun changement de RTL intégré ni intervention sur la carte.

| [Résultats routés](comparison.csv) | Slices | Écart | Occupation | LUT | FF | [Groupes](controls.csv) | Setup (ns) | Hold (ps) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [Référence](../../packing/net_auto/metrics.csv) | 12 884 | 0 | 81,29 % | 33 381 | 41 549 | 808 | +1,559 | +14 |
| [Écritures RX supprimées](writes/metrics.csv) | 13 207 | +323 | 83,32 % | 32 527 | 41 526 | 807 | +0,982 | +50 |
| [En-tête partagé](shared/metrics.csv) | 13 307 | +423 | 83,96 % | 32 471 | 41 272 | 876 | +1,258 | +15 |

Les trois circuits utilisent 54 BRAM36 et cinq DSP. Le [chemin limitant en setup](paths.csv) relie dans les trois cas l’accumulateur d’horloge à `tx_path/store/expire_reg`.

## Répartition des slices

| [Sites après routage](packing.csv) | Référence | Écritures RX supprimées | En-tête partagé |
|---|---:|---:|---:|
| Serveur seul | 1 470 | 1 164 | 1 014 |
| Serveur et autres blocs | 282 | 388 | 474 |
| Sans serveur | 11 132 | 11 655 | 11 819 |

Chaque colonne répartit toutes les slices occupées en trois classes disjointes. Le serveur touche 200 puis 264 sites de moins. Les sites sans serveur augmentent de 523 et 687. Les [registres après routage](banks.csv) confirment les effets locaux attendus. Avec `writes`, `cmac_b` passe de 128 à 97 FF. Avec `shared`, les 320 FF de `ra/rb/rc` disparaissent.

### Où les registres se dispersent

Le [décompte des canaux](channels.csv) classe les mêmes sites selon leur utilisation par les unités dont le nom exporté dans `sites.tsv` finit par `_chan`. Il couvre 15 652 FF. Les files internes regroupées sous le nom de leur parent ajoutent 2 985 FF dans le [relevé détaillé](../../channel-place/README.md#choix-des-banques). Ce découpage recoupe le précédent. Les écarts des deux tableaux ne s’additionnent pas.

| [Mesure des canaux](channels.py) | Référence | Écritures RX supprimées | En-tête partagé |
|---|---:|---:|---:|
| Sites réservés aux canaux | 2 398 | 2 735 | 2 838 |
| Sites partagés avec un autre bloc | 2 098 | 2 131 | 1 828 |
| Sites sans canal | 8 388 | 8 341 | 8 641 |
| FF des canaux | 15 652 | 15 652 | 15 652 |
| Sites avec au moins un FF de canal | 3 796 | 4 148 | 3 979 |
| Dont sites avec un ou deux FF de canal | 1 217 | 1 655 | 1 460 |

Les sites réservés aux canaux augmentent de 337 et 440. Toutes les autres slices occupées, y compris les sites mixtes, diminuent de 14 et 17. Le nombre de FF des canaux reste fixe. Un site avec un seul FF de canal peut aussi contenir des FF d’autres blocs. Ces mesures décrivent les placements obtenus et ne chiffrent pas un gain récupérable en modifiant les files.

Sur l’ensemble du circuit, la [densité moyenne](fill.csv) passe de 3,751 FF par site contenant des registres à 3,565 et 3,583. Avec `shared`, la [distribution du reset SYS](resets.csv) passe de 17 à 61 pilotes pour les mêmes 1 271 charges. Le domaine SYS explique 67 des 68 groupes de commandes supplémentaires. Avec `writes`, la densité baisse aussi alors que le nombre total de groupes diminue de un.

## Vérification fonctionnelle

Les deux rejeux de [`writes`](writes/validation.txt) et [`shared`](shared/validation.txt) passent. Les preuves portent sur le Verilog généré avant synthèse. Elles couvrent cinq profils et le diagnostic SFD, avec les [hypothèses du premier essai](../README.md#vérification-fonctionnelle).

- Pour `writes`, les 402 bits de sortie SFD sont équivalents à chaque cycle. Pour `shared`, les 38 bits de données peuvent différer hors émission quand la sortie est invalide. Ils sont comparés pendant l’émission, pauses comprises. L’induction sur la file de sortie vérifie que cette différence reste invisible en aval. Les 364 autres bits sont comparés à chaque cycle.
- Par variante, 83 407 cycles simulés, 192 réponses, 5 376 cycles d’attente et 96 signatures recalculées indépendamment. Les deux contrôles négatifs par variante détectent les erreurs introduites. La preuve SBY du serveur en clair passe par induction de profondeur trois.
- Les binaires Rust du banc initial ont rejoué 53 tests du serveur natif et quatre du routage par variante. Les 149 tests du top multihorloge restent ceux du premier essai.

## Contrôles physiques

Les contrôles locaux de [`writes`](writes/signoff.txt) et de [`shared`](shared/signoff.txt) passent aux coins lent et rapide. Le vérificateur contrôle huit horloges, neuf chemins de hold, les exceptions et les inventaires de 12 avertissements DRC et 67 avertissements de méthodologie par variante. Ces derniers comprennent trois PDRC-190, 57 SYNTH-6, quatre SYNTH-10 et trois TIMING-28. Les inventaires CDC de [`writes`](writes/cdc.txt) et de [`shared`](shared/cdc.txt) sont identiques à [celui de la référence](../../packing/net_auto/cdc.txt), avec 3 289 traversées classées sûres.

## Protocole

Les deux variantes du [premier essai sur `area`](../README.md) repartent séparément de leur checkpoint **après synthèse**. La référence est le [placement `net_auto`](../../packing/README.md) du sélecteur à accumulateur partagé avec le serveur d’origine. Les trois circuits conservent le diagnostic SFD et le même profil mixte. Un placement complet par configuration, sans réutilisation du routage précédent.

- `writes` retire les [écritures RX inutilisées](../writes/change.patch) dans les blocs B et C. Les deux registres servent toujours en émission.
- `shared` conserve ces écritures et [remplace le registre de sortie](../shared/change.patch) de 320 bits par une lecture indexée de l’en-tête déjà stocké.

Les [commandes de comparaison](../../packing/compare.sh) contrôlent les empreintes des trois synthèses et les directives Vivado. Les trois routages utilisent `ExploreArea`, `AltSpreadLogic_high` et `phys_opt_design -directive Explore`, avec deux threads, 100/50/25 MHz et 50 ps d’incertitude hold. Vivado répartit librement le reset NET. SYS garde sa cible de 64 charges. SYS et le maintien au démarrage restent regroupés par région.

## Rejeu local

Depuis la racine du dépôt, définir `NET_AUTO` (dossier de référence nommé `net_auto`), `BASE` (profils et synthèse de référence), `SERVER` (parent des deux essais `area`) et `KEYS` (jeu synthétique du banc). Les scripts de placement exigent les checkpoints d’origine identifiés par leurs empreintes. Le [protocole de construction](../README.md) décrit la régénération des profils.

```bash
set -eu
sl="$PWD/docs/reports/slices-20261231"
srv="$sl/server"
run=$(mktemp -d "$PWD/out/server-auto.XXXXXXXX")
for name in writes shared; do
    (cd "$SERVER/$name" && sha256sum -c "$srv/$name/input.sha256")
    bash "$srv/verify.sh" "$BASE" "$SERVER/$name" "$name" "$KEYS" "$run/verify-$name"
    bash "$sl/packing/run.sh" "$SERVER/$name/synth/post_synth.dcp" "$run" "$name"
done
bash "$sl/packing/compare.sh" "$NET_AUTO" "$run" "$run/tables" server
(cd "$run" && vivado -mode batch -nojournal -nolog -source "$srv/banks.tcl" \
    -tclargs "$NET_AUTO/route/post_route.dcp" writes/route/post_route.dcp \
    shared/route/post_route.dcp banks.csv)
```

Pour vérifier les images mesurées ici, exécuter `python3 "$sl/check.py" "server/auto/$name" "$run/$name"` sur chaque dossier d’origine. Ce contrôle inclut l’identité du checkpoint routé et du bitstream. Les images restent locales.
