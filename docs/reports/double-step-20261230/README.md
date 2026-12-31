# Deux sauts entre la capture de T2 et la prise des métadonnées

30 décembre 2026 · [P0 D02/S02](../../feature-roadmap.md) · `opt/limiter-timing` · profil Arty à trois horloges.

**Sur 64 doubles sauts injectés, le serveur émettait 64 réponses périmées. Il les écarte désormais toutes et répond à chacune des 64 demandes suivantes.** Le statut de reprise est LI 3, stratum 16. Le banc vérifie que le serveur accepte de nouveau les demandes. Il ne simule pas la resynchronisation avec les amonts.

Ce rapport décrit la version intermédiaire à deux bits. Le [lot suivant](../four-step-20261230/README.md) traite quatre sauts et l’épuisement du compteur. Pour rejouer ce banc avec la version actuelle, ajouter `--epoch-width 16` aux commandes `double_mii.py` et utiliser le [moniteur de génération actuel](../four-step-20261230/epoch.sh).

## Pourquoi le bit initial ne suffisait pas

Le [premier correctif T2/T3](../clock-step-20261230/README.md) mémorisait les changements observés après la prise des métadonnées par le serveur (`take_m`). Avant cette prise, deux sauts pouvaient rétablir la parité initiale. Un échantillonnage à 50 MHz pouvait aussi omettre l’état intermédiaire de l’horloge à 100 MHz.

Exemple IPv4 en clair, deux corrections successives de +1 s. Les instants sont ceux du simulateur.

| Événement | Temps | [Un bit](one-bit.csv) | [Deux bits](two-bit.csv) |
|---|---:|---|---|
| Capture interne de T2 | 52 415 ns | 1 | 1 |
| Premier instantané corrigé à 100 MHz | 52 435 ns | 0 | 2 |
| Deuxième instantané corrigé à 100 MHz | 52 445 ns | 1 | 3 |
| Observation du domaine réseau | 52 555 ns | Aucun changement visible | Passage direct de 1 à 3 |
| Prise des métadonnées | 57 015 ns | 1 et 1 coïncident | 1 et 3 diffèrent |
| Décision | 60 455 ns | Émission, T3 − T2 ≈ 2,000010 s | Silence, aucune mise en cache |

Le [compteur](../../../rtl/src/split_clock.rs#L120) s’incrémente modulo quatre à chaque saut appliqué. Les deux bits de poids faible de l’instantané interne portent la génération. Les 64 bits NTP sur le fil restent intacts. Un changement naturel d’ère conserve la génération.

- Le [récepteur](../../../rtl/src/native_transport32.rs#L110) stocke la génération et T2 dans la même entrée de 66 bits. Ethernet, IP et UDP conservent les deux bits jusque dans les métadonnées compactées.
- Le [serveur](../../../rtl/src/ntp_server32.rs#L456) compare la génération reçue à celle de l’heure réseau. Il compare également les instantanés réseau successifs sur deux bits. Toute divergence observée reste mémorisée jusqu’à la décision sur T3. Les demandes périmées de cette série sont consommées sans produire de métadonnées de réponse, de confirmation TX ni de nouvelle entrée de cache.
- La [sélection mémorisée](../../../rtl/src/sync_state.rs#L385) reçoit la génération locale à son acceptation. Le [statut](../../../rtl/src/split_clock.rs#L255) conserve les deux bits pendant les trois étages de publication et le passage au domaine réseau. Cela empêche de republier une ancienne sélection après deux sauts sans nouvelle sélection admissible.

## Matrice MII

Le [banc](double_mii.py) reprend le [préchargement initial](../rust-review-20261222/leap.sv) sans annonce de seconde intercalaire. Le [stimulus](double_mii.sv) applique deux commandes aux entrées `step` et `step_en` de l’horloge. Les espacements courts sont intentionnels. Le [servo](../../../rtl/src/servo.rs) et le [contrôleur de saut](../../../rtl/src/client_sync.rs) ne sont pas à l’origine de ces commandes.

| Phase | Écart des commandes | Changements vus à 50 MHz avec un bit puis deux | Cas |
|---|---:|---|---:|
| `merged` | 10 ns | 0 puis 1 | 16 |
| `adjacent` | 10 ns, phase opposée | 2 puis 2 | 16 |
| `spaced` | 800 ns | 2 puis 2 | 16 |
| `at_take` | 4 460 ns en IPv4, 6 080 ns en IPv6 | 2 puis 2, le dernier au cycle de `take_m` | 16 |
| `control` | Sans saut | 0 puis 0 | 4 |

Chaque phase avec saut croise les quatre combinaisons de signes (±1 s), les deux familles IP et les deux modes d’authentification. Sur l’ancien générateur, 16 écarts dépassent deux secondes, 16 valent une unité de 2⁻³² s et 32 semblent normaux car les corrections s’annulent. Un contrôle de la durée seule manquerait ces 32 derniers cas. Les quatre témoins sans saut et les écarts des demandes suivantes sont identiques entre versions.

Les modes compact et complet donnent des CSV identiques pour chaque version. Le [décodeur](../clock-step-20261230/step_mii.py) vérifie FCS, adresses, UDP, origine, signature éventuelle et confirmations TX. Dans les CSV, `first` et `second` indiquent les premiers fronts rapides observant le temps corrigé, 10 ns après application par l’accumulateur. `net_changes` compte les changements visibles par le serveur. `saves` et `commits` couvrent les deux requêtes. Les temps sont en ns et les écarts NTP en unités de 2⁻³² s.

### Échange entrelacé avec une paire confirmée

Le mode `--xleave` ajoute 12 scénarios. Un premier échange amorce le cache. La deuxième demande présente le cookie confirmé de ce premier échange. La troisième vérifie que le serveur progresse. Les compteurs de ces CSV couvrent les trois demandes.

- Dans les huit cas avec corrections opposées (+1 puis −1 s ou l’inverse), [la version à un bit](one-bit-xleave.csv) consommait l’ancienne paire et renvoyait une réponse entrelacée. [La version à deux bits](two-bit-xleave.csv) écarte la deuxième demande sans consommer la paire invalidée. Elle ne sauvegarde que le contexte du premier échange et répond ensuite en alarme.
- Les quatre témoins sans saut consomment chacun une paire. Le T3 renvoyé est celui de la première émission confirmée et l’origine correspond à l’horodatage de réception fourni par le client.

## Vérifications complémentaires

La suite Rust compte 1 016 réussites ordinaires, dont 148 dans `top_split32`. Le test long de dérive à ±500 ppm passe séparément, soit **1 017 tests Rust réussis**. Les 212 tests Python passent. Clippy termine sans erreur avec 271 emplacements signalés, dont 74 pour `duplicate_mod`. Le décompte utilise les positions principales distinctes par fichier, ligne et colonne.

Les trois nouveaux tests Rust portent sur le [cache entrelacé et le retour du compteur](../../../rtl/tests/ntp_server_native32.rs#L1210), le [statut multihorloge](../../../rtl/tests/split_clock.rs#L376) et la [sélection mémorisée](../../../rtl/tests/sync_state.rs#L516). Dix tests rejoués avec `tools.cosim.replay` et Icarus donnent 49 traces conformes. Les 112 scénarios du lot précédent ont été rejoués dans les deux formats sans changement de CSV. Les tests CMAC client et serveur passent avec les profils publics.

### Preuves sur le Verilog généré

ABC PDR vérifie les 22 assertions locales. Z3 atteint les 15 témoins, dont le rejet d’une demande a priori admissible avec un écart de deux et la reprise sur une demande ultérieure.

| Contrôle indépendant | Assertions | Témoins | Portée |
|---|---:|---:|---|
| [Compteur](epoch_counter.sv) | 3 | 2 | Incrément, conservation des bits hauts et double saut avec ou sans cycle intermédiaire |
| [Capture et FIFO](epoch_rx.sv) | 4 | 2 | Suivi d’une case arbitraire parmi 16, avec attente libre en sortie |
| [Sélection et statut](epoch_status.sv) | 6 | 4 | Qualification de la sélection stockée, alignement des trois étages et masquage réseau |
| [Serveur](epoch_monitor.sv) | 9 | 7 | Refus à la décision, chronologie des transferts, annulation et cache |

La preuve RX suppose un SFD avant chaque validation et une place libre à la validation. Le [modèle serveur](epoch.sby) laisse libres certaines décisions liées aux données et la fin des calculs. Les preuves vérifient les interfaces locales. Le trajet complet est testé en simulation. Les [quatre mutations de contrôle](epoch_mutations.sh) rétablissent la parité seule sur trois comparateurs ou décalent d’un étage le statut. Chacune fait échouer l’assertion visée.

Les 32 codecs de métadonnées avec deux bits de génération libres et le préfixe IPv6 passent la vérification. Les preuves des 32 largeurs de canaux, de la chaîne de métadonnées, du franchissement des confirmations TX et de la publication LI ont aussi été rejouées.

## Routage local

Vivado 2026.1 sur Arty A7-100T, diagnostic SFD à 100/50/25 MHz, 50 ps d’incertitude de hold. Le profil utilise les quatre amonts français, les métadonnées compactes et 1 024 clés synthétiques. Les deux routages ci-dessous partagent ce profil.

| Génération | WNS | WHS | LUT | Registres | Slices | BRAM | DSP |
|---|---:|---:|---:|---:|---:|---:|---:|
| Un bit | +2,174 ns | +11 ps | 31 976 | 40 099 | 13 216 | 54 | 4 |
| Deux bits | +2,335 ns | +15 ps | 32 057 | 40 182 | 13 422 | 54 | 4 |

TNS et THS sont nuls. Les 63 729 réseaux sont routés sans erreur, sans extrémité interne non contrainte. Le rapport CDC classe 3 262 extrémités sûres, aucune dangereuse ou inconnue. Quatre avertissements concernent les groupes asynchrones MII. Les neuf avertissements DRC restent ceux de la configuration de carte et des registres des DSP. Les [62 chronologies TX](../audit-20261230/tx-grants.csv), les [9 phases de sélection](../roadmap-20261230/selection.csv) et les [36 phases de grâce](../roadmap-20261230/grace.csv) conservent leurs traces.

Empreintes SHA-256 locales, hors dépôt.

- `arty_top.v` — `50ada8a6424906082ffbceec279a5941e29dfca3611eea3c013f566874a08dd1`
- `arty_ntp_load.bit` — `8e440cffd41bf11a05caf00dd3bf562b85290fd196a47d613cb924aa67f40395`

## Limites de qualification

- Quatre sauts avant la comparaison peuvent rendre les tags identiques. Les 16 crédits de la FIFO bornent le nombre d’entrées. Ils ne bornent pas la durée d’attente si l’aval reste bloqué. Le [lot suivant](../four-step-20261230/README.md) lève cette limite en interdisant le retour à une génération valide.
- Le [client amont](../../../rtl/src/ntp_client32.rs#L522), le [filtre](../../../rtl/src/clock_filter.rs#L600) et les sélections en transit utilisent toujours la parité. Une ancienne sélection arrivant pour la première fois après deux sauts reste un cas distinct de la sélection déjà mémorisée.
- La protection commence à la capture interne de T2 et finit au transfert du premier mot de T3 inclus. Les écarts aux SFD physiques, les files saturées et la reprise réelle de la discipline restent à caractériser. Aucun trafic sur le réseau réel ni chargement de carte.

## Reproduction locale

Depuis la racine du dépôt, avec les dépendances disponibles hors ligne, Icarus, OpenSSL, Yosys, SymbiYosys, ABC et Z3. Le [lot précédent](../clock-step-20261230/README.md) fournit les commandes des 112 essais de régression et des preuves de transport. Pour le serveur à deux bits, utiliser le moniteur de ce dossier.

```sh
set -eu
d="$PWD/docs/reports/double-step-20261230"
work=$(mktemp -d)
export PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1
cargo test --release --offline --locked -p ntp_fpga
cargo test --release --offline --locked -p ntp_fpga --test clock_disc -- --ignored
cargo clippy --release --offline --locked -p ntp_fpga --all-targets --no-deps
for suite in golden golden/ntpclient formal ntpperf mixed; do
    python3 -m unittest discover "tools/$suite"
done
cargo build --release --offline --locked -p ntp_fpga --bin top_gen
gen="$PWD/target/release/top_gen"
python3 "$d/double_mii.py" "$gen" > "$work/compact.csv"
python3 "$d/double_mii.py" "$gen" --full > "$work/full.csv"
cmp "$work/compact.csv" "$d/two-bit.csv"
cmp "$work/full.csv" "$d/two-bit.csv"
python3 "$d/double_mii.py" "$gen" --xleave > "$work/xleave.csv"
python3 "$d/double_mii.py" "$gen" --xleave --full > "$work/xleave-full.csv"
cmp "$work/xleave.csv" "$d/two-bit-xleave.csv"
cmp "$work/xleave-full.csv" "$d/two-bit-xleave.csv"
python3 -c 'for i in range(1,1025): print(f"{i} AES128 HEX:{i:032x}")' > "$work/synthetic.keys"
"$gen" "$work/rtl" --with-client --native32 --split-clocks --fr-upstream \
    "--cmac-server-keys=$work/synthetic.keys"
rtl="$work/rtl/arty_top.v"
python3 tools/formal/arty_metadata.py "$rtl"
bash "$d/epoch.sh" "$rtl" > "$work/proof.log" 2>&1
proof=$(sed -n 's/^Proof directory //p' "$work/proof.log")
bash "$d/epoch_mutations.sh" "$proof"
```

Pour reproduire [one-bit.csv](one-bit.csv), exécuter `double_mii.py` avec `--reference` et le générateur du lot T2/T3 à un bit. Il s’agit d’un état local postérieur à `73712ac`. Empreinte SHA-256 du binaire utilisé pour cette comparaison, `12f21d9a9089a626147cd15b1d4b400eaeb0f065aba39efa8f9feaca78a433ef`.

La co-simulation ciblée utilise le moteur de rejeu en flux. Les dix cas doivent produire 49 traces conformes.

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
prefixes = ("xleave_clock_", "status_snapshots_never_mix_epochs", "clock_step_masks_status", "double_step_")
cases = [c for c in replay.inventory(w / "tests.jsonl") if c[1].startswith(prefixes)]
assert len(cases) == 10
total = 0
for case in cases:
    row = replay.run_case(case, w / "replay", "fst2tb", 120, False)
    print(row, flush=True)
    assert row[2] == "PASS"
    total += row[3]
assert total == 49
PY
```

Le routage avec Vivado 2026.1 s’exécute localement.

```sh
tcl="$PWD/tools/vivado/bringup_debug.tcl"
(cd "$work" && vivado -mode batch -source "$tcl" -tclargs "$work/rtl" "$work/route" --sfd-latency)
```
