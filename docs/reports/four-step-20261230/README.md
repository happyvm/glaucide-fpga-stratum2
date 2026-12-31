# Quatre sauts avant la prise des métadonnées NTP

30 décembre 2026 · [P0 D02/S02](../../feature-roadmap.md) · copie de travail locale sur `opt/limiter-timing` à partir de `73712ac`.

**Après quatre sauts, le serveur à deux bits répondait aux 96 demandes périmées. Le serveur corrigé les écarte toutes.** Les 96 demandes suivantes reçoivent une réponse en alarme, LI 3 et stratum 16. Les huit témoins sans saut restent identiques. Les résultats portent sur le profil Arty scindé en simulation MII.

## Origine et correction

Le [lot précédent](../double-step-20261230/README.md) distinguait deux sauts. Après quatre sauts, le compteur revenait à la valeur associée à T2. Même lorsque le serveur avait vu les quatre changements, il ne pouvait pas rattacher la demande encore en file à une génération antérieure. La mémoire des changements propres à une requête commence à la prise de ses métadonnées (`take_m`).

Exemple IPv4 en clair, quatre corrections de +1 s consécutives, temps du simulateur.

| Événement | Instant | [Deux bits](two-bit.csv) | [Génération protégée](guarded.csv) |
|---|---:|---|---|
| Capture interne de T2 | 52 415 ns | 1 | 1 |
| Premier à quatrième instantané corrigé à 100 MHz | 52 435 à 52 465 ns | 2, 3, 0, 1 | 2, 3, 4, 5 |
| Dernier changement vu à 50 MHz | 52 575 ns | 1 | 5 |
| Prise des métadonnées | 57 015 ns | 1 comparé à 1 | 1 comparé à 5 |
| Résultat | | T3 − T2 ≈ 4,000010 s | Silence |

Le [compteur à 100 MHz](../../../rtl/src/split_clock.rs#L115) change à chaque correction effectivement appliquée (`stepped`). Le changement naturel d’ère NTP ne consomme aucune génération. Les bits 0 à 14 comptent les sauts. Le bit 15 mémorise le premier débordement et reste à un, y compris au passage de `0xffff` à `0x8000`. Le bit 0 conserve la parité utilisée par le client et le servo.

- La [capture RX](../../../rtl/src/native_transport32.rs#L110) associe T2 et sa génération dans une [entrée de 80 bits](../../../rtl/src/stream.rs#L70). Les métadonnées Ethernet, IP et UDP transportent les 16 bits. Les 64 bits des horodatages NTP sur le fil restent intacts. Le [générateur pseudo-aléatoire](../../../rtl/src/entropy.rs#L151) utilise aussi les bits bas du temps interne, donc sa suite peut changer.
- Le [serveur](../../../rtl/src/ntp_server32.rs#L453) compare les générations à `take_m`, puis retient tout changement observé jusqu’au transfert du premier mot de T3 inclus. Une demande périmée est consommée sans nouvelle réponse ni utilisation du cache. Si les métadonnées de réponse sont déjà parties, le [mécanisme d’annulation](../clock-step-20261230/README.md) reste en place. Une réponse dont T3 est déjà figé peut terminer son émission.
- La [sélection mémorisée](../../../rtl/src/sync_state.rs#L385) et les [trois étages de publication](../../../rtl/src/split_clock.rs#L255) portent la génération complète. Le [récepteur du statut](../../../rtl/src/split_clock.rs#L361) force la désynchronisation et la strate 16 dès qu’il observe une discordance ou l’épuisement.

**Coût de disponibilité.** Au 32 768ᵉ saut cumulé depuis le reset commun, le serveur scindé cesse de produire de nouvelles réponses quand le domaine réseau observe l’épuisement. Les requêtes continuent d’être lues. Même deux générations égales sont alors invalides. La profondeur de 16 entrées de la FIFO ne borne pas la durée d’attente. Interdire la réutilisation d’une génération valide évite de supposer un délai maximal. Le retour au service exige un reset commun qui purge également les files. Une remise à zéro isolée du compteur romprait cette garantie.

## Essais sur le MII simulé

Le [banc Python](four_mii.py) et le [stimulus SystemVerilog](four_mii.sv) reprennent le [préchargement initial](../rust-review-20261222/leap.sv) sans annonce de seconde intercalaire. Le banc fixe la génération initiale et celle de la sélection, puis applique quatre commandes de ±1 s aux entrées de l’horloge. Ces commandes rapprochées constituent un essai du chemin serveur. Leur fréquence ne décrit pas le fonctionnement du servo. Le [décodeur](../clock-step-20261230/step_mii.py) vérifie trames, FCS, adresses, somme UDP, origine, signature éventuelle et confirmations TX.

| Série | Cas par format | Résultat |
|---|---:|---|
| [Classique avant](two-bit.csv) / [après](guarded.csv) | 68 | 64 réponses périmées supprimées, 4 témoins conservés |
| [Entrelacé avant](two-bit-xleave.csv) / [après](guarded-xleave.csv) | 36 | 32 réponses classiques indues supprimées après présentation d’un cookie confirmé, 4 témoins entrelacés conservés |
| Seuil [classique](limit.csv) et [entrelacé](limit-xleave.csv) | 40 | 16 témoins valides, 8 passages à la dernière génération valide, 8 passages au seuil, 8 cas déjà épuisés |
| Reset [classique](reset.csv) et [entrelacé](reset-xleave.csv) | 16 | Reset simultané pendant la réception ou après la décision de rejet |
| Resets locaux [classique](board-reset.csv) et [entrelacé](board-reset-xleave.csv) | 16 | Perte de verrouillage simulée et reprise via `arty_reset.v` |

Les **176 scénarios par format** couvrent IPv4 et IPv6, en clair et avec CMAC. Les deux formats de métadonnées produisent des CSV identiques. Les durées et instants sont en ns. Les écarts NTP sont exprimés en unités de 2⁻³² s. Les compteurs de sauvegarde et de validation incluent la requête suivante et, en mode entrelacé, l’échange d’amorçage.

### Quatre sauts

Les cas `merged` et `adjacent` appliquent quatre commandes espacées de 10 ns avec deux alignements des horloges. Le domaine réseau observe respectivement deux et trois changements. En `spaced`, les quatre sauts espacés de 800 ns sont visibles. En `at_take`, le dernier changement arrive exactement au cycle de prise des métadonnées.

En classique, la référence donne 16 écarts de plus de quatre secondes, 16 écarts ramenés à un seul tick NTP et 32 écarts apparemment normaux quand les corrections s’annulent. Les 32 demandes entrelacées périmées provoquaient un repli classique sans consommation du cookie. Exiger une simple durée T3 − T2 plausible aurait donc laissé passer 64 réponses périmées.

### Épuisement et reprise

Avec un départ à `0x7ffb` et quatre sauts, la demande suivante à `0x7fff` reçoit une réponse en alarme. Avec un départ à `0x7ffc`, elle reste sans réponse à `0x8000`. Les cas à `0xfffc` vérifient le silence à génération épuisée identique et après une nouvelle retenue. Le banc contrôle alors le statut interne aux décisions, puisqu’aucune réponse ne permet de lire la strate sur le fil.

Les 32 essais de reprise partent à `0x7ffc`. Dans les 16 premiers cas, le banc applique un reset simultané de 12,8 µs aux cinq domaines du cœur, dès observation du bit 15 ou après la décision du serveur. Il vérifie le retour à zéro des générations rapide et réseau, l’absence de réponse résiduelle et la réponse à la demande suivante à la génération zéro. Le serveur répond en LI 3, strate 16.

Les 16 autres cas utilisent les cinq sorties du [circuit de reset de la carte](../../../rtl/hdl/arty_reset.v). Le banc abaisse `locked` pendant 12,8 µs, en gardant les horloges actives. Dans ces phases simulées, la première sortie de reset se libère 1 653 ns après le retour de `locked`, la dernière après 1 786 ns. Le préchargement initial de la sélection attend la dernière sortie pour que le domaine lent le conserve. L’échange d’amorçage entrelacé est confirmé en strate 2 avant les corrections. Après le reset, la demande suivante reçoit LI 3 et strate 16 dans les 16 cas. Les champs `reset_on` et `reset_off` des deux CSV désignent la perte et le retour de `locked`. Les horloges MII arrêtées et la resynchronisation avec les amonts restent hors de cet essai.

## Preuves locales

Les [neuf tâches SymbiYosys](epoch.sh) passent sur des copies des modules du Verilog généré avant instrumentation SFD. Les cinq modules du compteur, de la réception et du statut restent identiques après instrumentation. Dans le serveur, le [script Vivado](../../../tools/vivado/bringup_debug.tcl#L150) ajoute seulement la sortie de diagnostic `debug_xleave` reliée à `xl_events`. Z3 prouve les huit assertions du compteur par induction. ABC PDR prouve les 19 autres assertions. Z3 atteint les 23 témoins.

| Bloc | Assertions | Témoins | Propriétés contrôlées |
|---|---:|---:|---|
| [Compteur](epoch_counter.sv) | 8 | 5 | Incrément, conservation des bits hauts, aucune réutilisation d’une génération valide après un saut, maintien de l’épuisement et reset |
| [FIFO RX](epoch_rx.sv) | 4 | 3 | Capture de la génération et suivi d’une case arbitraire parmi 16, avec attente libre en sortie |
| [Statut](epoch_status.sv) | 6 | 6 | Sélection déjà mémorisée, alignement des trois étages et masquage réseau |
| [Serveur](epoch_monitor.sv) | 9 | 9 | Rejet, transfert des mots de réponse, annulation et cache |

Les preuves conservent l’initialisation réelle. Seuls trois témoins près des retenues utilisent un compteur dont la valeur initiale est libre. La FIFO suppose un SFD préalable et une place libre à la validation. Le moniteur de statut laisse libres les entrées réseau. Le [modèle serveur](epoch.sby) laisse libres certaines décisions dépendant des données et la fin des calculs. La composition des domaines est testée en simulation. Les vérifications des 32 codecs de métadonnées et du préfixe IPv6, des 32 largeurs de canaux, de la chaîne de métadonnées et du pont de confirmation TX passent également. La publication LI passe par induction et le dernier des cinq témoins est atteint au pas 19.

Les [sept mutations](epoch_mutations.sh) déclenchent chacune l’échec de l’assertion visée. Quatre rétablissent la comparaison sur deux bits, une décale la publication du statut et deux suppriment la mémorisation ou la prise en compte de l’épuisement.

## Régressions

La suite Rust compte **1 023 réussites**. Les 1 022 tests ordinaires incluent les 148 cas de `top_split32`. Le test long de dérive à ±500 ppm passe séparément. Clippy termine sans erreur. Il signale 271 positions principales distinctes par fichier, ligne et colonne, dont 74 pour `duplicate_mod`. Les effectifs par catégorie restent ceux du lot précédent.

Les six tests Rust ajoutés couvrent [le cache et la reprise](../../../rtl/tests/ntp_server_native32.rs#L1237), [le compteur et le statut](../../../rtl/tests/split_clock.rs#L336) et [la sélection mémorisée](../../../rtl/tests/sync_state.rs#L533). Le compteur parcourt 160 000 cycles depuis zéro, dont 137 142 sauts. Le [test FCS](../../../rtl/tests/fcs32.rs#L88) varie aussi les 16 bits de génération sur 1 600 entrées. Le rejeu par Icarus de 16 tests Rust donne 65 traces conformes.

Les 212 tests Python passent. La comparaison entre métadonnées compactes et complètes conserve les données et le cycle des 3 388 demi-octets de la trace mixte et des 1 104 demi-octets des quatre sondages du profil français. Les bancs OpenSSL du serveur et du client CMAC passent en IPv4 et IPv6 avec les profils publics.

Les [112 essais du premier correctif](../clock-step-20261230/README.md) et les [80 essais de double saut](../double-step-20261230/README.md) redonnent les mêmes CSV dans les deux formats de métadonnées. Les [62 chronologies TX](../audit-20261230/tx-grants.csv), les [9 phases de sélection](../roadmap-20261230/selection.csv) et les [36 phases de grâce](../roadmap-20261230/grace.csv) conservent leurs traces.

## Routage local

Vivado 2026.1 sur Arty A7-100T à 100/50/25 MHz avec 50 ps d’incertitude de hold. Les deux versions utilisent le diagnostic SFD, les quatre amonts français, les métadonnées compactes et 1 024 clés synthétiques.

| Génération | WNS | WHS | LUT | Registres | Slices | BRAM | DSP |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Deux bits](../double-step-20261230/README.md#routage-local) | +2,335 ns | +15 ps | 32 057 | 40 182 | 13 422 | 54 | 4 |
| 15 bits et indication d’épuisement | +2,735 ns | +8 ps | 32 819 | 40 758 | 13 701 | 54 | 4 |

TNS et THS sont nuls. Les 64 723 réseaux routables sont routés sans erreur. Aucune extrémité interne n’est sans contrainte. Le rapport CDC classe 3 320 extrémités sûres, aucune dangereuse ou inconnue. Quatre avertissements signalent les groupes asynchrones MII. Les neuf avertissements DRC concernent la configuration de carte et les registres des DSP. Le coût supplémentaire atteint 279 slices, pour une occupation de 86,44 %. La marge de hold diminue de 7 ps.

Empreintes SHA-256 des fichiers locaux hors dépôt.

- `arty_top.v` avant instrumentation — `9a82355674eea0eb5a61dcfcf06a69d2b4c82b23cea50453ebcecc5e0ee28373`
- `arty_top.v` instrumenté utilisé par Vivado — `133938a33ecdb53af8f1b2f0c11a1af1a345637dbd24c9801db8d09f6f1dc5fe`
- `arty_ntp_load.bit` — `e3db4b67080f4dab8d87529f854fbc9a209574c6a800115f10259874d0f0a1bd`

## Limites de qualification

La protection repose sur les générations effectivement reçues. Le trajet entre le SFD RX physique et la capture interne de T2, le délai de propagation d’un saut aux différents domaines, les files saturées et l’intervalle entre T3 figé et le SFD TX restent à qualifier. Les échantillons du [client amont](../../../rtl/src/ntp_client32.rs#L522) et du [filtre](../../../rtl/src/clock_filter.rs#L600) conservaient alors une parité sur un bit. Le [lot suivant](../upstream-step-20261230/README.md) traite les sélections anciennes qui arrivent pour la première fois après un nombre pair de sauts.

Aucune charge sur le réseau réel et aucune programmation de carte. L’image documentée sur carte reste `73712ac`.

## Reproduction locale

Depuis la racine du dépôt, avec les dépendances disponibles localement, Python, OpenSSL, Icarus, Yosys, SymbiYosys, ABC et Z3. Les commandes suivantes utilisent les clés de test publiques du banc ou des valeurs synthétiques.

```sh
set -eu
d="$PWD/docs/reports/four-step-20261230"
work=$(mktemp -d)
export PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1 CARGO_BUILD_JOBS=1 RUST_TEST_THREADS=4
cargo test --release --offline --locked -p ntp_fpga
cargo test --release --offline --locked -p ntp_fpga --test clock_disc -- --ignored
cargo clippy --release --offline --locked -p ntp_fpga --all-targets --no-deps
for suite in golden golden/ntpclient formal ntpperf mixed; do
    python3 -m unittest discover "tools/$suite"
done
cargo build --release --offline --locked -p ntp_fpga --bin top_gen
gen="$PWD/target/release/top_gen"
for mode in compact full; do
    fmt=
    if [ "$mode" = full ]; then fmt=--full; fi
    for variant in classic xleave; do
        opt=
        suffix=
        if [ "$variant" = xleave ]; then opt=--xleave; suffix=-xleave; fi
        for series in guarded limit reset board-reset; do
            flag=
            if [ "$series" != guarded ]; then flag=--$series; fi
            python3 "$d/four_mii.py" "$gen" $fmt $opt $flag > "$work/run.csv"
            cmp "$d/$series$suffix.csv" "$work/run.csv"
        done
        old="$d/../double-step-20261230"
        python3 "$old/double_mii.py" "$gen" --epoch-width 16 $fmt $opt > "$work/double.csv"
        cmp "$old/two-bit$suffix.csv" "$work/double.csv"
    done
done
python3 -m tools.mixed.check_server_cmac "$gen"
python3 -m tools.mixed.check_arty_channels "$gen"
```

Pour reproduire les deux CSV de référence, employer `four_mii.py` avec `--reference` et l’ancien générateur à deux bits. Son binaire local, postérieur à `73712ac`, porte le SHA-256 `2296b6559480f1e925ab3435c067de1a00886ab3f4bfdda36fb0c51411e8c959`. Les rapports du [premier lot](../roadmap-20261230/README.md) et du [correctif T2/T3](../clock-step-20261230/README.md) donnent les commandes des phases LI et des 112 essais de régression.

### Co-simulation ciblée

```sh
cargo test --release --offline --locked -p ntp_fpga --no-run \
    --test split_clock --test sync_state --test ntp_server_native32 \
    --message-format=json > "$work/tests.jsonl"
python3 - "$work" <<'PY'
from pathlib import Path
import sys
from tools.cosim import replay
w = Path(sys.argv[1])
replay.CACHE_DIR = w / "cache"
prefixes = ("xleave_clock_", "status_snapshots_never_mix_epochs", "clock_step_masks_status", "double_step_", "four_steps_", "generation_exhaustion_")
cases = [c for c in replay.inventory(w / "tests.jsonl") if c[1].startswith(prefixes)]
assert len(cases) == 16
total = 0
for case in cases:
    row = replay.run_case(case, w / "replay", "fst2tb", 120, False)
    print(row, flush=True)
    assert row[2] == "PASS"
    total += row[3]
assert total == 65
PY
```

### Preuves et génération du bitstream

```sh
python3 -c 'for i in range(1,1025): print(f"{i} AES128 HEX:{i:032x}")' > "$work/synthetic.keys"
"$gen" "$work/rtl" --with-client --native32 --split-clocks --fr-upstream \
    "--cmac-server-keys=$work/synthetic.keys"
rtl="$work/rtl/arty_top.v"
python3 tools/formal/arty_metadata.py "$rtl"
bash "$d/epoch.sh" "$rtl" > "$work/proof.log" 2>&1
proof=$(sed -n 's/^Proof directory //p' "$work/proof.log")
bash "$d/epoch_mutations.sh" "$proof"
bash tools/formal/arty_channel.sh "$rtl"
bash tools/formal/arty_metadata_chain.sh "$rtl" "$work/chain"
bash tools/formal/event_cross.sh "$rtl" "$work/event"
mkdir "$work/tag"
sed -n '/^module arty_top_core_sync_engine_state(/,/^endmodule/p' "$rtl" > "$work/tag/state.v"
cp "$d/../roadmap-20261230/tagged.sby" "$work/tag/"
(cd "$work/tag" && sby -f tagged.sby)
```

Routage local avec Vivado 2026.1 sur une machine disposant de la mémoire nécessaire à la synthèse parallèle.

```sh
tcl="$PWD/tools/vivado/bringup_debug.tcl"
(cd "$work" && vivado -mode batch -source "$tcl" -tclargs "$work/rtl" "$work/route" --sfd-latency)
```
