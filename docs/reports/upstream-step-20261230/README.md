# Génération des mesures amont et gigue du filtre

30 décembre 2026 · [P0 C02, D02, F02 et P02](../../COMPLETION.md) · travail local sur `opt/limiter-timing` à partir de `73712ac`.

## Ce qui pouvait arriver

Le [lot précédent](../four-step-20261230/README.md) associait déjà une génération de 16 bits à T2 et au statut mémorisé. Le client et la discipline n'en conservaient qu'un bit. Une réponse ou une majorité ancienne reçue après deux ou quatre sauts pouvait ainsi présenter la même parité que l'heure courante. Une autre difficulté concernait les pairs silencieux dont les données restaient en mémoire.

Le [test de la dernière sonde](../../../rtl/tests/ntp_client.rs) a aussi isolé un défaut de comptage. Lorsque le saut survient pendant la résolution de l'adresse du quatrième sondage, le client avait déjà décompté cette émission. Sur le premier essai, le banc retrouvait trois sondes au lieu des quatre attendues. La reprise devait intervenir après deux secondes. L'intervalle normal testé était de 64 ou 1 024 secondes.

Le [cas de gigue](../rust-review-20261222/third-pass.md) met en évidence un défaut distinct. Une mesure de décalage nul reste première car son délai est le plus faible. Les trois mesures suivantes sont décalées de 1 s. La dispersion descend à environ 0,938 s mais la gigue restait à zéro. La gigue de la fenêtre vaut 1 s. Ensemble, elles dépassent le seuil de sélection de 1,5 s. L'ancien Verilog confronté aux nouveaux vecteurs diverge dès l'événement d'indice 4, où il publie zéro au lieu de `0x26d18` unités de 2⁻³² s.

## Décisions d'implémentation

| Étape | Règle appliquée sur le profil scindé |
|---|---|
| [Horloge](../../../rtl/src/split_clock.rs) | Les 15 bits de poids faible dénombrent les sauts appliqués. Le bit 15 reste à un après le 32 768ᵉ saut jusqu'au reset commun. Le changement naturel d'ère conserve la génération. Le format NTP sur le réseau reste inchangé. |
| [Client](../../../rtl/src/ntp_client32.rs) | Chaque association enregistre la génération au transfert des métadonnées UDP de la demande. L'acceptation exige un T1 confirmé, la génération mémorisée et celle de T4 conformes à l'heure locale. Nouveau contrôle à la remise de `Sample`. Une mesure déjà transférée conserve son numéro dans la file. |
| Sondages | Un changement observé impose une remise à jour des quatre associations. Le client retire les anciennes demandes et l'historique entrelacé. Seule l'acquisition rouvre la rafale initiale. La fin de l'émission ou l'abandon effectif de la résolution fait avancer son compteur. Un acquittement de résolution périmé est consommé sans provoquer de perte. Le recul RATE et les associations désactivées sont conservés. |
| [Filtre](../../../rtl/src/clock_filter.rs) et [sélection](../../../rtl/src/selection.rs) | Un numéro supérieur invalide les quatre historiques logiques dès la première admission. Les données en RAM ne redeviennent utilisables qu'après initialisation. Une entrée plus ancienne est consommée sans résultat. La sélection doit retrouver une majorité fraîche, même si un pair se tait. |
| [Servo](../../../rtl/src/servo.rs) et [statut](../../../rtl/src/sync_state.rs) | Contrôle indépendant des 16 bits à l'admission. Le servo compare T4 au dernier T4 de la même génération et attend une génération différente de celle de son ordre de saut. Il peut ainsi sauter plusieurs valeurs intermédiaires. Le statut ignore aussi les retraits périmés. |
| [Télémétrie](../../../rtl/hdl/arty_debug_peers.v) | Le suivi des pairs utilise les 16 bits. Le format UART existant conserve le bit de parité du diagnostic historique. Les largeurs internes de `Sample`, `PeerStat` et `Selected` passent à 380, 453 et 509 bits. |

## Quelle incertitude publier

Le filtre conserve l'estimation acceptée tant qu'aucun point plus récent ne la remplace. Lorsque le même point reste premier, il utilise le diviseur et la racine carrée existants pour publier la dispersion et la gigue de la fenêtre courante. Le décalage, le délai et T4 doivent tous correspondre. Deux valeurs différentes partageant T4 ne suffisent donc pas à rafraîchir cette sortie. Le rafraîchissement laisse intacte l'estimation en RAM et ne fait pas progresser T4. Le servo peut ainsi reconnaître un doublon.

Le [modèle entier et le modèle rationnel](../../../tools/golden/ntpclient/filter.py) appliquent la même règle. Le second sature chaque différence à `MAXDISP` avant de l'élever au carré. Sur les 1 100 entrées inchangées du [jeu de référence](../../../tools/golden/ntpclient/vectors/filter.txt), seule la gigue change dans 809 résultats, pour 715 mesures et 94 pertes.

## Limites de la validation

- Au cinquième lot, le canal `miss` indiquait seulement le pair. Le [neuvième lot](../discipline-20261230/loss/scope.md) ajoute la génération de la décision pour écarter une perte ancienne dépassée par une mesure récente.
- La confirmation TX identifie l'émission par le nonce et le SFD. Elle ne transporte pas la génération physique du SFD. La comparaison commence à la réservation des métadonnées de la demande.
- Le contrôle initial portait sur l’admission au servo. Le [lot suivant sur la discipline](../discipline-20261230/README.md) couvre également le calcul, l’acquisition et la notification de seconde intercalaire.
- À l'épuisement, les sondages peuvent continuer. La discipline et le serveur ne doivent plus accepter d'heure exploitable avant le reset commun. La reprise physique avec les quatre amonts et les arrêts d'horloges MII reste à vérifier.

## Résultats sur le candidat local

Profil français scindé avec 1 024 clés synthétiques, sans instrumentation, SHA-256 de `arty_top.v` égal à `bee60985657d4f45a4616a0bae2fdf1bd9a6d203f88f3e75fc1f1d1d0c672c36`. L'[inventaire P01](../proof-inventory-20261230/README.md) distingue les dix modules modifiés ici et la modification ultérieure de `arty_top` pour le reset.

| Banc | Résultat et portée |
|---|---|
| [Rust complet](../inventory-20261230/README.md) | 1 037 tests ordinaires, dont 148 de `top_split32`, et `trim_500_ppm_over_one_second` exécuté séparément. 1 038 tests distincts réussis, 15 ajouts et aucun retrait depuis le quatrième lot. |
| Rust ciblé | 318 réussites dans six suites. Les sondes IPv4 et IPv6 interrompues à la dernière résolution repartent après 2 s. Les contrôles du poll régulier et de RATE passent aussi. |
| [Co-simulation](cosim.csv) | 17 tests, 100 traces en accord entre Rust et le Verilog. Ces tests figurent déjà dans le décompte Rust. |
| [Vecteurs](vectors.sh) | 1 100 événements du filtre, attente maximale après disponibilité de 609 cycles pour une borne de 640. Les 473 scénarios de sélection, soit 1 994 événements, passent également. Les deux bancs utilisent la génération `0x4005`. |
| [Chaîne de discipline](../../../tools/mixed/check_selected.sh) | 432 résultats identiques sur 196 368 cycles avec les canaux de référence et les canaux optimisés, dont 324 utilisables, un saut et un espacement minimum de 168 cycles. |
| [MII](mii.sh) | 368 scénarios avec métadonnées compactes, puis les mêmes 368 avec métadonnées complètes. Les 80 scénarios de double saut et les 176 de quatre sauts, limites et resets sont identiques aux références. Sur les 112 essais T2/T3, quatre instants internes de retour du pointeur changent. Les autres champs et les réponses concordent. |
| [Arbitrage TX](../audit-20261230/tx-grants.csv) et publication | Les 62 chronologies d'arbitrage, les neuf transitions LI et les 36 phases de délai de grâce sont identiques aux références. |
| Python | 217 tests réussis, répartis en 65 modèles généraux, 116 cas NTP client, 20 contrôles formels de l'outillage, 12 tests de performance et quatre contrôles des simulations mixtes. |

Clippy termine sans erreur. Les 271 emplacements de diagnostic, dont 74 `duplicate_mod`, conservent les mêmes effectifs par catégorie que le lot précédent. Le renforcement du contrôle du nombre de résultats du filtre a été suivi d'un nouveau passage des 33 tests du filtre, de Clippy et des 100 traces de co-simulation.

Les [huit rejeux instrumentés](delta/README.md) montrent pourquoi la file TX annule plus tôt. Le recalage des sondages décale l'ARP après la réponse NTP en cours d'annulation. Le délai avant l'arbitre diminue de 200 ns en IPv4 et de 180 ns en IPv6. Le flux évite aussi cinq cycles de blocage Ethernet à 50 MHz, soit 100 ns de moins. T3 et la décision d'annuler restent identiques. Le [comparateur](compare.py) exige exactement ces quatre changements dans chaque format. Les mesures de la file ne quantifient pas un gain de précision horaire sous charge.

## Routage du profil SFD avant le nouveau reset

Vivado 2026.1 a routé les 64 763 connexions sans erreur. Le profil de diagnostic à clés synthétiques utilise 32 639 LUT, 40 963 bascules, 13 701 slices (86,44 %), 54 BRAM et quatre DSP. À 100/50/25 MHz, avec 50 ps d’incertitude additionnelle de hold, WNS +2,785 ns, WHS +15 ps, TNS et THS nuls. Aucun point interne sans contrainte. Les 3 343 extrémités analysées par `report_cdc` sont classées sûres et neuf avertissements DRC restent présents. La synthèse a utilisé un processus et le plafond global était de deux threads. Le bitstream local `arty_ntp_load.bit` a pour SHA-256 `8e3227f6efab16041c9c816bbbd8e3c7828128f12a6313a9eacf013f2c39c2bd`.

Le [rejeu avec arrêt des horloges MII](../cdc-20261230/README.md) révèle un défaut logique de reset sur cette version. Les résultats temporels ci-dessus sont propres à ce lot. Aucune programmation de la carte.

## Preuves locales

Les [cinq contrôles sur le Verilog émis](check.py) sont vérifiés par SAT avec état initial arbitraire. Sur deux instants, ils contrôlent les écritures de génération du client, l'admission du filtre et de la sélection, la conservation de la mesure lors du rafraîchissement et la remise à zéro des validités. Sur un instant, ils vérifient l'acceptation par le servo et le statut. Les cinq mutations réduisant chacune une comparaison de génération à la parité sont détectées.

Le [banc du lot précédent](../four-step-20261230/epoch.sh) détecte la largeur du message de sélection. Sur le nouveau profil, ses neuf tâches passent, y compris les 27 assertions et les 23 témoins sur le compteur, la file RX, le statut et le serveur. Les sept contrôles négatifs sont détectés. Ce banc conserve les abstractions documentées pour le serveur.

Les contrôles d'équivalence passent sur les 32 codecs de métadonnées, les 32 largeurs de canaux standard et les quatre largeurs de canaux événementiels. La file de sélection de 509 bits est vérifiée par induction, avec un espacement minimal de 168 cycles pour une occupation du servo d'au plus 61 cycles. Le statut est toujours prêt à consommer. Les contrôles des mémoires du filtre, des six champs de sélection, de la dispersion, du calcul T3, du cookie TX et de la traversée des événements passent aussi. Ces résultats portent chacun sur le bloc et les hypothèses du [banc correspondant](../proof-inventory-20261230/campaigns.md).

### Renforcement de l'induction

Sur le filtre, l'induction initiale explorait une ligne de RAM arbitraire après épuisement. Les [six assertions auxiliaires](../../../tools/formal/clock_filter_invariants.vh) vérifient que le pair en cours est initialisé, que les quatre registres de joignabilité initialisés restent vides après épuisement et que l'ordre des T4 se conserve durant le calcul. Sur le servo, [une assertion](../../../tools/formal/servo_invariants.vh) rattache le maintien de synchronisation lors d'un petit pic à l'état correspondant, y compris si la sortie de synchronisation est masquée. Les 69 assertions du filtre et les 38 du servo passent par induction de profondeur trois. La même profondeur convient aux seuils du servo et au statut générique. Ces preuves portent sur les variantes de `formal_gen`. Les sondes du profil scindé complètent cette vérification pour les générations.

Le [bloc de sélection](../../../rtl/src/selection.rs) compare un identifiant de référence à une valeur câblée. En laissant les 128 bits d'identification varier à chaque cycle, le témoin d'induction changeait l'identifiant du pair entre les phases 2 et 3 de la distance. Le [câblage réel](../../../rtl/src/client_sync.rs) fixe `PEER_IDS` à la génération. L'option `FORMAL_STATIC_PEER_IDS=1` garde leur valeur symbolique et la fixe pendant toute la preuve. L'option reste désactivée par défaut. Les [six assertions auxiliaires](../../../tools/formal/selection_invariants.vh) contrôlent le signe pendant la division et la multiplication, les lignes déjà actualisées durant le parcours des distances, les mémoires de sélection et les votes après épuisement. Elles sont démontrées en même temps que les 36 assertions du bloc. **Les 42 assertions passent par induction de profondeur cinq avec identifiants fixes.** Sans cette hypothèse, l’induction reste ouverte. Le résultat ne préjuge pas de la pertinence des votes. La [boucle de références entre amonts](../selection-qualification-20261230/README.md) peut commander un saut indu dès l’acquisition.

Un contrôle borné à trois pas passe sur `tx_path` après modification du pilote. Il vérifie l’insertion du banc de reset. Il reste en deçà des treize cycles de la campagne historique.

## Rejeu local

Depuis la racine du dépôt, disposer du workspace Rust épinglé, de Python, Icarus, Yosys, SBY, Z3 et des outils du [rejeu Rust/Verilog](../../../tools/cosim/README.md). Utiliser un répertoire temporaire distinct par exécution. Les clés ci-dessous sont de simples indices synthétiques.

```sh
set -eu
d="$PWD/docs/reports/upstream-step-20261230"
work=$(mktemp -d)
export CARGO_BUILD_JOBS=2 RUST_TEST_THREADS=4 PYTHONDONTWRITEBYTECODE=1
cargo build --offline --locked --release -p ntp_fpga --bin top_gen --bin formal_gen
gen="$PWD/target/release/top_gen"
python3 -c 'for i in range(1,1025): print(f"{i} AES128 HEX:{i:032x}")' > "$work/synthetic.keys"
"$gen" "$work/rtl" --with-client --native32 --split-clocks --fr-upstream \
    "--cmac-server-keys=$work/synthetic.keys"
rtl="$work/rtl/arty_top.v"
sha256sum "$rtl"
cargo test --release --offline --locked -p ntp_fpga --no-fail-fast >"$work/tests.log" 2>&1
cargo test --release --offline --locked -p ntp_fpga --test clock_disc -- --ignored >"$work/slow.log" 2>&1
cargo clippy --release --offline --locked -p ntp_fpga --all-targets --no-deps --keep-going --message-format=json > "$work/clippy.jsonl"
python3 "$d/../inventory-20261230/inventory.py" --candidate "$work/tests.log" "$work/slow.log"
for suite in golden golden/ntpclient formal ntpperf mixed; do
    python3 -m unittest discover "tools/$suite"
done
bash "$d/replay.sh" "$work/cosim"
bash "$d/vectors.sh" "$rtl"
bash tools/mixed/check_selected.sh "$rtl"
python3 -m tools.mixed.check_arty_channels "$gen"
python3 -m tools.mixed.check_server_cmac "$gen"
bash "$d/mii.sh" "$gen" "$work/mii"
python3 "$d/../audit-20261230/tx_matrix.py" --grants > "$work/grants.csv"
cmp "$work/grants.csv" "$d/../audit-20261230/tx-grants.csv"
```

Le [banc de variation d'ARP](delta/README.md) requiert aussi le générateur du lot précédent. Les commandes de [comparaison avec OpenSSL](../cmac-validation-20261230/README.md#rejeu) et [de saturation](../cmac-backpressure-20261230/README.md#rejeu-hors-ligne) créent un profil amont distinct à deux clés publiques.

```sh
export FORMAL_GENERATOR="$PWD/target/release/formal_gen" FORMAL_WORK_DIR="$work/prove"
python3 "$d/check.py" "$rtl" --mutations
python3 tools/formal/arty_metadata.py "$rtl"
for check in arty_channel arty_event_channel filter_restart selected_stages filter_client t3_filter_math tx_cookie; do
    bash "tools/formal/$check.sh" "$rtl"
done
bash tools/formal/selection_metadata.sh "$FORMAL_GENERATOR"
bash tools/formal/arty_metadata_chain.sh "$rtl" "$work/chain"
bash tools/formal/event_cross.sh "$rtl" "$work/event"
for unit in clock_filter servo servo_thresholds sync_state; do
    bash tools/formal/prove.sh "$unit" prove 3
done
FORMAL_STATIC_PEER_IDS=1 bash tools/formal/prove.sh selection prove 5
bash tools/formal/prove.sh tx_path bmc 3
mkdir "$work/tag"
sed -n '/^module arty_top_core_sync_engine_state(/,/^endmodule/p' "$rtl" > "$work/tag/state.v"
cp "$d/../roadmap-20261230/tagged.sby" "$work/tag/"
(cd "$work/tag" && sby -f tagged.sby)
bash "$d/../four-step-20261230/epoch.sh" "$rtl" > "$work/epoch.log" 2>&1
proof=$(sed -n 's/^Proof directory //p' "$work/epoch.log")
bash "$d/../four-step-20261230/epoch_mutations.sh" "$proof"
```
