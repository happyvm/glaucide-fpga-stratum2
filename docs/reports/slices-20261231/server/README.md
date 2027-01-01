# Serveur NTP · Écritures de réception et stockage de la réponse

**Décision du 31 décembre 2026 — garder le serveur actuel.** Les deux essais réduisent le nombre de LUT et de FF. Le placement du circuit complet augmente l’occupation de **282** et **350 slices**. Le RTL de travail reste à 13 012 slices (82,09 %). Les correctifs ci-dessous permettent de reproduire chaque modification séparément. Aucune combinaison n’a été mesurée.

Le [nouveau routage sur `net_auto`](auto/README.md) confirme ce choix avec une référence à 12 884 slices. Les chiffres ci-dessous concernent le premier essai sur `area`.

## Comparaison après routage

| [Mesure Vivado](comparison.csv) | [Référence](../selection/metrics.csv) | [Écritures supprimées](writes/metrics.csv) | [En-tête partagé](shared/metrics.csv) |
|---|---:|---:|---:|
| Slices | 13 012 | 13 294 | 13 362 |
| Écart en slices | — | **+282** | **+350** |
| Occupation | 82,09 % | 83,87 % | 84,30 % |
| Slices libres | 2 838 | 2 556 | 2 488 |
| Marge avant 85 % | 460 | 178 | 110 |
| LUT | 33 369 | 32 526 | 32 462 |
| FF | 41 622 | 41 598 | 41 344 |
| BRAM36 / DSP | 54 / 5 | 54 / 5 | 54 / 5 |
| Setup | +1,621 ns | +1,030 ns | +1,124 ns |
| Hold | +7 ps | +12 ps | +23 ps |
| Groupes de commandes | 1 229 | 1 223 | 1 249 |

Trois synthèses distinctes avec Vivado 2026.1 sur `xc7a100tcsg324-1`. Les directives area utilisent `ExploreArea`, `AltSpreadLogic_high`, l’optimisation physique `Explore` et le routage standard. Contraintes identiques à 100/50/25 MHz avec 50 ps d’incertitude de hold. La référence garde 460 slices de marge avant 85 %. Atteindre 80 % demanderait de libérer encore 332 slices.

### Où les gains locaux sont absorbés

Le [décompte des sites physiques](packing.csv) sépare les slices occupées par le serveur seul, celles qu’il partage et toutes les autres. Le [script de calcul](packing.py) contrôle que leur total correspond au rapport Vivado.

| Mesure | Référence | Écritures supprimées | En-tête partagé |
|---|---:|---:|---:|
| LUT du serveur, rapport hiérarchique | 4 990 | 4 114 | 4 092 |
| FF du serveur, rapport hiérarchique | 2 813 | 2 767 | 2 476 |
| Slices du serveur seul | 1 512 | 1 190 | 1 038 |
| Slices partagées avec le serveur | 285 | 381 | 489 |
| Slices sans le serveur | 11 215 | 11 723 | 11 835 |

Le serveur touche 226 et 270 sites de moins. Les autres blocs occupent 508 et 620 sites supplémentaires sans le serveur. Les deux écarts nets sont donc de +282 et +350. À l’échelle du FPGA, le nombre de slices contenant des FF sans LUT augmente de 219 et 401. Ces résultats décrivent un placement par configuration. Ils ne permettent pas de prédire l’effet d’autres directives ou d’un changement ultérieur du RTL.

Les [mesures des registres](banks.csv) obtenues avec [Vivado](banks.tcl) confirment 97 FF nommés `cmac_b` après suppression des écritures, contre 128 dans la référence. Pour l’image partagée, les 320 FF de `ra/rb/rc` disparaissent et les trois blocs de 128 bits subsistent. Les sites de ces groupes peuvent se recouvrir. Le coût en bits d’état logique des profils sans signature est différent. Le partage y remplace 320 bits par 384 avant synthèse. Seul le profil mixte SFD a été routé.

## Deux modifications indépendantes

La référence est le [sélecteur à accumulateur partagé](../selection/README.md) à 13 012 slices. Les deux essais partent de la même version de [ntp_server32.rs](../../../../rtl/src/ntp_server32.rs). Ils conservent les ports complets, les compteurs, le diagnostic SFD, les quatre amonts et le service mixte à 1 024 clés synthétiques. Le lot 26 demeure la référence de qualification. Aucune intervention sur carte.

- [Écritures de réception](writes/change.patch) (`writes`). Le premier bloc de la requête est toujours capturé dans `cmac_a`. La vérification lit les blocs suivants dans `auth_blocks`. Les décalages de réception dans `cmac_b` et `cmac_c` sont supprimés. Les deux registres restent nécessaires à la réponse signée. Le serveur les recharge avant de les lire.
- [Image de réponse partagée](shared/change.patch) (`shared`). Cet essai garde les écritures de réception. Il supprime le registre à décalage `ra/rb/rc` de 320 bits. À la décision, les trois blocs de 128 bits reçoivent l’en-tête de toute réponse acceptée. Une lecture indexée par la position en octets alimente la sortie. À l’acceptation du mot 40, les 64 bits de T3 rejoignent T2 dans le troisième bloc. Le mot 44 et le calcul de signature utilisent alors le même T3, même en cas de pause.

## Vérification fonctionnelle

La [preuve par induction](equivalence.py) porte sur les serveurs extraits du Verilog généré. Le [contrôle du top](extract.py) vérifie que le reste du top est identique, à un commentaire de nommage près. Les cinq profils serveur seul, client natif, clair, mixte et métadonnées complètes se ramènent à trois modules distincts. Le serveur du top SFD réellement synthétisé ajoute quatre bits de diagnostic et est prouvé séparément.

- Les deux versions partent de registres initialisés à zéro. Les entrées, les pauses et le reset sont libres. Les mémoires appariées doivent avoir des paramètres et des contenus initiaux identiques. Pour des lectures communes arbitraires, la preuve compare toutes les adresses de lecture et les commandes, adresses et données d’écriture. Sur SFD, dix mémoires sont appariées.
- Pour `writes`, la preuve compare les **402 bits de sortie SFD à chaque cycle**, y compris les mots invalides. Les blocs B et C doivent coïncider quand la réponse signée les utilise.
- Pour `shared`, la preuve suit les mots encore à transmettre, la capture de T3 et le premier bloc reçu avant vérification. Elle compare les 38 bits de `reply_data` pendant toute la phase OUT, même en attente, ainsi que tout transfert valide. Les 364 autres bits sont comparés en permanence. **Le bus de données brut peut différer hors émission lorsque valid vaut zéro.** Une [induction distincte](channel.py) sur les deux implémentations générées de la file `rp_chan` démontre que cette différence est invisible en aval, y compris les données lues à vide.
- La preuve SBY du serveur seul en clair passe avec Z3 par induction de profondeur trois et mémoire de quotas initialement arbitraire. Le [moniteur de l’essai partagé](shared/monitor.patch) suit l’image indexée et vérifie les 64 bits de T3 capturés. Les assertions fonctionnelles du serveur sont conservées. Le [banc depuis l’état zéro](../../offline-20261231/plain.sv) atteint une réponse normale, RATE et le silence.

Le [banc Icarus](compare.sv) confronte chaque candidat au serveur SFD de référence. **83 407 cycles par essai**, 192 réponses IPv4 et IPv6 en versions 3 et 4, 2 784 mots, 5 376 cycles d’attente en sortie dont 384 au mot 40. Le [modèle Python](replay.py) contrôle des champs de l’en-tête et recalcule les 96 signatures de chaque essai avec la bibliothèque `cryptography`. Les rapports de validation des [écritures supprimées](writes/validation.txt) et de [l’image partagée](shared/validation.txt) conservent les compteurs. Les quatre [contrôles négatifs](negative.py) sont rejetés comme prévu. Ils couvrent un bloc périmé, une émission sans disponibilité, la mauvaise moitié d’un mot de 64 bits et la perte de T3.

Les **206 tests Rust ciblés par variante** passent, dont 53 tests du serveur natif, quatre du routage et 149 du top multihorloge. Ces derniers incluent les 1 024 emplacements de clés en IPv4 et IPv6, la latence des réponses signées et la capture de T3 sous charge simulée. La campagne concerne le serveur et son intégration. Les 1 088 tests de la référence correspondent à la campagne précédente.

## Contrôles physiques

Les [3 359 traversées](writes/cdc.txt) du premier essai et les [3 358](shared/cdc.txt) du second sont classées sûres. Seul l’inventaire des chemins synchrones SYS vers NET change par rapport à la référence. Les [quatre paires Gray du premier essai](writes/gray.tsv) et [du second](shared/gray.tsv) ont chacune leurs deux étages dans la même slice. C’est aussi le cas des trois paires de requête et acquittement relevées sur [writes](writes/sync.tsv) et [shared](shared/sync.tsv).

Le [contrôle de chaque image](../check.py) vérifie les empreintes du DCP et du bitstream, les huit horloges, les neuf chemins de hold, les exceptions et les inventaires attendus. Les deux placements conservent 12 avertissements DRC et 68 de méthodologie. Les trois PDRC-190 concernent les resets. L’alerte ULMTCS-1 demeure avec 1 223 et 1 249 groupes de commandes. Les contrôles finaux [writes](writes/signoff.txt) et [shared](shared/signoff.txt) couvrent les coins lent et rapide et les délais externes MII resserrés de 1 ns.

## Rejeu local

Le [script de préparation](prepare.sh) restaure le serveur de `5af99c3`, la sélection à accumulateur partagé et les moniteurs à partir des [empreintes de référence](base.sha256). Il applique chaque patch séparément dans une copie isolée. Depuis la racine du dépôt, avec les outils Rust, Vivado 2026.1, Yosys, Icarus, SBY, Z3 et Python avec `cryptography`, utiliser le fichier de banc local du lot 26. Les RTL générés, clés de test, checkpoints et bitstreams restent sous `out/`.

```bash
set -eu
server="$PWD/docs/reports/slices-20261231/server"
keys="$PWD/out/store-9cac43f/build/profiles/synthetic.keys"
work=$(mktemp -d "$PWD/out/server-pair.XXXXXXXX")/runs
bash "$server/prepare.sh" "$work"
mkdir "$work/impl"
for name in gold writes shared; do
    run="$work/$name"
    bash "$server/build.sh" "$run" "$keys"
    ln -s "$run/area" "$work/impl/$name"
    if [[ $name != gold ]]; then
        (cd "$run/project" && CARGO_TARGET_DIR="$run/build" cargo test --release --locked \
            -p ntp_fpga --test ntp_server_native32 --test ntp_routing32 --test top_split32)
        (cd "$run" && vivado -mode batch -nojournal -nolog -source "$server/../selection/pair/sync.tcl" \
            -tclargs area/route/post_route.dcp area/sync.tsv)
        bash "$server/verify.sh" "$work/gold" "$run" "$name" "$keys" "$run/recheck"
    fi
done
python3 "$server/../compare.py" "$work/impl/gold" "$work/impl/writes" "$work/impl/shared"
python3 "$server/packing.py" "$work/impl/gold" "$work/impl/writes" "$work/impl/shared"
(cd "$work" && vivado -mode batch -nojournal -nolog -source "$server/banks.tcl" \
    -tclargs impl/gold/route/post_route.dcp impl/writes/route/post_route.dcp \
    impl/shared/route/post_route.dcp banks.csv)
```

Le [script de construction](build.sh) régénère les trois images pour un nouveau rejeu. Lors de la mesure initiale, les profils et le checkpoint routé de la référence à 13 012 slices existaient déjà et leurs empreintes ont été vérifiées. Le [script de vérification](verify.sh) rejoue les contrôles formels et les simulations sans relancer Vivado.

La vérification des fichiers originaux se fait avec `python3 check.py server/writes DOSSIER_AREA` ou `python3 check.py server/shared DOSSIER_AREA` depuis le répertoire parent. Un nouveau routage possède ses propres empreintes.
