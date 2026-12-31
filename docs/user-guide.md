# Guide d'utilisation

Ce guide va du clonage du dépôt aux fichiers Verilog prêts pour Vivado, puis décrit les tests, les
preuves et l'emplacement de chaque module. La mise en service sur la carte est dans
[bringup.md](bringup.md), la configuration réseau dans [config-guide.md](config-guide.md).

Les régressions Rust et les modèles Python s’exécutent en local. Pour le profil scindé déployé sur
Arty A7-100T, le flux `tools/vivado/bringup_debug.tcl` valide les horloges à 100/50/25 MHz avec
50 ps d’incertitude de hold avant d’écrire le bitstream. Voir [le timing](timing.md) et
[le guide de débogage sur carte](bringup-debug.md). Les preuves formelles sont répertoriées
dans [leur rapport](formal-report.md).

## 1. Prérequis

| Outil | Pour quoi | Remarque |
|---|---|---|
| `git`, accès sortant vers `github.com` | cloner TxHDL (`tools/setup.sh`) | obligatoire |
| Chaîne Rust (`cargo`) | simulation, génération du Verilog | obligatoire ; la CI utilise la version `stable`, les commandes de ce guide ont été exécutées avec `cargo 1.97.0` |
| Python 3 | modèles de référence, vérificateur de contrats | obligatoire pour les tests Python ; bibliothèque standard seulement (`scapy` est facultatif, un test de recoupement est ignoré s'il est absent) ; essayé avec Python 3.13, la CI utilise 3.12 |
| `pip install yowasp-yosys z3-solver` | preuves formelles (`tools/formal/prove.sh`) | facultatif ; `sby`, `yosys` et `z3` natifs sur le `PATH` sont préférés s'ils existent |
| Yosys natif avec ABC (`pip install pyosys` dans un venv) | estimation de ressources (`tools/estimate_resources.py`) | facultatif ; la version WebAssembly utilisée pour les preuves ne sait pas exécuter ABC |
| Vivado | synthèse, placement-routage, bitstream | facultatif pour le développement, obligatoire pour la carte ; version 2026.1 utilisée pour les routages de référence (le composant est `xc7a100tcsg324-1`) |

Bazel n'est pas nécessaire : Cargo remplace la chaîne Bazel de TxHDL pour simuler et générer le Verilog.

## 2. Du clone à `out/top/`

```sh
git clone --branch opt/limiter-timing https://github.com/happyvm/glaucide-fpga-stratum2.git
cd glaucide-fpga-stratum2
tools/setup.sh                                          # clone TxHDL dans third_party/hdl-txhdl, au commit épinglé
cargo run -p ntp_fpga --bin top_gen                     # carte serveur seul   -> out/top/
cargo run -p ntp_fpga --bin top_gen -- --with-client    # carte stratum 2      -> out/top/ (mêmes noms de fichiers)
```

`top_gen` écrit dans `out/top/` (dossier ignoré par git) :

| Fichier | Contenu |
|---|---|
| `arty_top.v` | arbre de modules généré (un module par unité, plus `arty_top_txhdl_chan`, le canal registré) |
| `arty_top_board.v` | enveloppe de la carte, adaptée aux horloges choisies |
| `arty_reset.v` | génération des resets de la carte |
| `files.f` | les trois fichiers ci-dessus, dans l'ordre de compilation |

La seconde commande réécrit les mêmes fichiers. Pour comparer plusieurs profils, passer un répertoire distinct à chaque invocation, comme dans le [démarrage rapide](../README.md#démarrage-rapide).

Avec `--with-client --native32 --split-clocks`, le générateur du projet
utilise les [files Arty à deux places](../rtl/hdl/arty_channel.v),
[réduit les métadonnées Ethernet, IP et NTP](../rtl/src/bin/top_gen/metadata.rs)
de 33 files et réserve [une place](../rtl/hdl/arty_selected_channel.v)
par liaison `Selected` à 25 MHz et sur [huit liaisons événementielles](../rtl/hdl/arty_event_channel.v).
La simulation Rust conserve les files TxHDL et les mots complets. Choisir une seule option par génération.
Le [générateur corrigé](reports/roadmap-20261230/README.md) refuse les options de canaux répétées ou incompatibles avant toute écriture. Si la commande échoue, les fichiers de la génération précédente peuvent toujours exister.

| Option | Files `Selected` et événements | Métadonnées réseau | Autres files |
|---|---|---|---|
| Par défaut | Une place | Réduites | Arty |
| `--full-selection-queues` | Deux places | Réduites | Arty |
| `--full-metadata` | Deux places | Complètes | Arty |
| `--stock-channels` | Deux places | Complètes | TxHDL |

Depuis la racine du dépôt, exécuter les commandes suivantes pour comparer
les quatre réalisations.

```sh
cargo build --release -p ntp_fpga --bin top_gen
target/release/top_gen out/split --with-client --native32 --split-clocks
target/release/top_gen out/dual --with-client --native32 --split-clocks --full-selection-queues
target/release/top_gen out/full --with-client --native32 --split-clocks --full-metadata
target/release/top_gen out/stock --with-client --native32 --split-clocks --stock-channels
bash tools/formal/arty_channel.sh out/split/arty_top.v
bash tools/formal/arty_event_channel.sh out/split/arty_top.v
python3 tools/formal/arty_metadata.py out/split/arty_top.v
bash tools/formal/selected_stages.sh out/split/arty_top.v
bash tools/formal/filter_restart.sh out/split/arty_top.v
bash tools/mixed/check_selected.sh out/split/arty_top.v
python3 -m tools.mixed.check_arty_channels target/release/top_gen
```

Les preuves utilisent Yosys. Le test MII utilise Icarus Verilog, OpenSSL et
des clés de test publiques. Il active `-DCHECK_METADATA` pour contrôler
chaque écriture des files réduites et `-DCHECK_SELECTION` pour détecter
un blocage entre la sélection et ses deux lecteurs. En cas de changement des tailles
de paquets NTP émis, des adresses admises ou des ports, mettre à jour
les règles et [leur preuve](formal-report.md#métadonnées-ipv6-et-ntp).
Les profils sans `--split-clocks` conservent les canaux d’origine.
Après une mise à jour de TxHDL, toute différence avec le module de
référence arrête la génération optimisée. Utiliser `--stock-channels`
pour inspecter la nouvelle définition et [revérifier l’équivalence](formal-report.md#canaux-arty-à-deux-entrées)
avant d’actualiser la référence.

La suite (Vivado) : `vivado -mode batch -source tools/vivado/build.tcl`, détaillée dans
[bringup.md](bringup.md) et [../tools/vivado/README.md](../tools/vivado/README.md).

`tools/gen_verilog.sh` est un autre chemin : il génère un fichier Verilog **par module** dans `out/*.v`
(la liste est codée dans le script, elle ne contient pas le top). Il sert à l'estimation de ressources et à
l'inspection, pas à la construction de la carte.

## 3. Quelle carte construire

| Options de `top_gen` | Type | Usage |
|---|---|---|
| Aucune | `ArtyBoard` | Serveur seul en alarme, strate 16 et LI 3. Vérifier la liaison, ARP et ICMP. |
| `--with-client` | `ArtyBoardNative32` | Variante mono-horloge système, avec client. [Limites au redémarrage](reports/rust-review-20261222/third-pass.md). |
| `--with-client --native32 --split-clocks` | `ArtyBoardSplit32Of<C>` | Profil 100/50/25 MHz avec client. Ajouter `--fr-upstream` pour la configuration française. |

Le serveur synchronisé annonce la strate de l’amont sélectionné plus un. Le profil scindé gère aussi l’annonce des secondes intercalaires. Le [candidat local](reports/tx-guard-20261230/README.md) suspend les réponses NTP pendant les 15,625 dernières millisecondes qui précèdent 23 h 59 min 59 s UTC puis minuit en fin de mois. Ces deux pauses s’appliquent même en l’absence d’annonce. Prévoir un bref délai supplémentaire pour la réouverture et le retour éventuel de la synchronisation. [Choisir les adresses et les amonts](config-guide.md) et [provisionner séparément les clés serveur](server-cmac.md). Aucune de ces commandes ne programme la carte.

## 4. Tests

Les bancs d’intégration se trouvent dans `rtl/tests/`. Les tests du générateur résident aussi dans `rtl/src/bin/`. Avec les dépendances disponibles localement et Icarus Verilog dans le PATH, exécuter depuis la racine du dépôt.

```sh
cargo test --release --locked --offline -p ntp_fpga
cargo test --release --locked --offline -p ntp_fpga --test clock_disc -- --ignored
python3 -B -m unittest discover tools/golden
python3 -B -m unittest discover tools/golden/ntpclient
python3 -B -m unittest discover tools/ntpperf
python3 -B -m unittest discover tools/formal
python3 -B tools/formal/contracts.py
```

Le [banc réseau N01](reports/network-20261230/README.md#rejeu) rejoue les contrôles MII hors ligne et vérifie les crédits en fin de simulation. Il nécessite le RTL scindé compact et complet produit avec les clés synthétiques du banc.

Le test long simule une seconde de réglage à ±500 ppm. Les [tests NTP par RFC](ntp-rfc-tests.md) détaillent le filtrage par scénario. Les [cas de revue](reports/rust-review-20261222/README.md) sont fournis séparément et se rejouent sur une copie de travail.

### Preuves formelles

Les [commandes du dernier audit](reports/audit-20261230/README.md) reproduisent les contrôles du pont de confirmation, des files et de l’anneau SFD. Voir la [méthode](formal.md) et le [périmètre des preuves](formal-report.md) avant de généraliser un résultat à la carte.

### Estimation de ressources

```sh
tools/gen_verilog.sh                                          # out/<module>.v
python3 -m venv out/venv-yosys && out/venv-yosys/bin/pip install pyosys
out/venv-yosys/bin/python tools/estimate_resources.py              # LUT / LUT-RAM / bascules par module
```

Les [estimations historiques](resources.md) utilisent `synth_xilinx -family xc7` par module. Pour comparer des images complètes, consulter les [routages Vivado par profil](timing.md).

## 5. Où est chaque module

La [carte des modules](status.md#ce-qui-existe) détaille les noms utilisés sous `rtl/src/`. Pour retrouver la connexion d’un signal, partir du profil choisi.

| Sujet | Source | Banc |
|---|---|---|
| Serveur seul | [top.rs](../rtl/src/top.rs) | [top](../rtl/tests/top.rs) |
| Client mono-horloge | [top_native32.rs](../rtl/src/top_native32.rs) | [top_native32](../rtl/tests/top_native32.rs) |
| Profil scindé | [top_split32.rs](../rtl/src/top_split32.rs) | [top_split32](../rtl/tests/top_split32.rs) |
| Serveur NTP | [ntp_server32.rs](../rtl/src/ntp_server32.rs) | [ntp_server_native32](../rtl/tests/ntp_server_native32.rs) |
| Client et discipline | [ntp_client32.rs](../rtl/src/ntp_client32.rs), [client_sync.rs](../rtl/src/client_sync.rs) | [ntp_client](../rtl/tests/ntp_client.rs), [client_sync](../rtl/tests/client_sync.rs) |
| Transfert des horodatages | [split_clock.rs](../rtl/src/split_clock.rs) | [split_clock](../rtl/tests/split_clock.rs) |
| Verilog de carte | [top_gen.rs](../rtl/src/bin/top_gen.rs), [enveloppe scindée](../rtl/hdl/arty_top_board_split32.v) | [comparaison sur MII](../tools/mixed/check_arty_channels.py) |

## 6. Intégration continue

La validation est locale. Voir les [précautions avant publication](../README.md#ci).
