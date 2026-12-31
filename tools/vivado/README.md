# Construction Vivado (Arty A7-100T)

Pour le profil natif 32 bits à horloges scindées, utiliser
[`bringup_debug.tcl`](bringup_debug.tcl). Ce flux applique 50 ps d’incertitude de hold à
100/50/25 MHz et écrit le bitstream seulement après validation du setup et du hold.
Les résultats et la procédure JTAG sont dans [le suivi de timing](../../docs/timing.md)
et [le guide de mise en service](../../docs/bringup-debug.md).

Si une licence locale contient plusieurs éditions de Vivado, vérifier
quelle édition est sélectionnée au lancement. Pour ce banc, le mode batch
a reconnu BASIC lorsque `XILINXD_LICENSE_FILE` pointait vers un fichier local
contenant uniquement les entrées BASIC signées déjà présentes dans la licence.
Le fichier d’origine est conservé. Les fichiers de licence restent locaux.

Le script historique `build.tcl` construit le profil de base en flot non-projet.
Il produit la synthèse, les points de contrôle de l’implémentation, le bitstream et les rapports.
Pour comparer les ressources de profils différents, utiliser le rapport post-routage du profil
correspondant dans [le suivi de timing](../../docs/timing.md).

## Occupation des canaux

Comparer les points de contrôle routés du même profil avec et sans
`--full-selection-queues` pour isoler le coût de la deuxième place sur
les trois liaisons `Selected` et les huit liaisons événementielles. Comparer ensuite `--full-selection-queues`
et `--full-metadata` pour isoler la réduction de largeur. L’option
`--stock-channels` rétablit aussi la file TxHDL d’origine.
Le script lit les cellules placées du circuit et
écrit `channels.csv` dans le dossier de rapports.

```sh
vivado -mode batch -source tools/vivado/report_channels.tcl \
  -tclargs out/opt-sel-reset/vivado/post_route.dcp out/opt-sel-reset/channel-reports
```

Le comptage couvre les primitives placées directement dans les instances
de `arty_top_txhdl_chan`, `arty_top_txhdl_chan_selected` et `arty_top_txhdl_chan_event` que Vivado conserve
après synthèse. Deux sorties
O5 et O6 d’une LUT physique comptent pour un seul emplacement. Chaque
slice qui héberge au moins une primitive de canal compte une fois, même
si elle contient plusieurs canaux. Une slice partagée contient aussi de
la logique hors des canaux. Pour mesurer la place libérée sur le FPGA,
comparer la ligne `Slice` des rapports globaux `utilization.rpt`.

## Checksum IPv4 et cookie TX

Sur un profil à horloges séparées avec horodatage TX, le script suivant
relit le point de contrôle routé sans modifier les contraintes.

```sh
vivado -mode batch -source tools/vivado/report_ipv4_tx.tcl \
  -tclargs out/opt-ip-cookie/vivado/post_route.dcp out/opt-ip-cookie/vivado/reports
```

Les rapports `ipv4.rpt`, `cookie.rpt` et `wptr.rpt` couvrent respectivement
les chemins de l’en-tête IPv4 vers les métadonnées, les entrées des
registres du cookie et les sorties du pointeur d’écriture TX. Chaque
rapport distingue les trois pires chemins de setup et les trois pires
chemins de hold. Le journal indique aussi si un chemin direct subsiste
entre le pointeur et le cookie.
Le script reconnaît les deux organisations du registre de 64 bits pour
comparer des versions dont le chemin critique global a changé.

## Distribution du reset

Les quatre flux de synthèse de la carte chargent
[`reset_distribution.tcl`](reset_distribution.tcl) après la synthèse,
avant l’écriture de `post_synth.dcp`. Le placement regroupe les charges
des registres de reset système et réseau par région d’horloge et peut
répliquer les pilotes dans chaque région. En mode à horloges séparées,
il répartit aussi le registre commun `startup_hold` par région.
Les deux propriétés sont
décrites dans le guide AMD
[`MAX_FANOUT_MODE`](https://docs.amd.com/r/2023.2-English/ug912-vivado-properties/MAX_FANOUT_MODE)
et [`FORCE_MAX_FANOUT`](https://docs.amd.com/r/2022.2-English/ug912-vivado-properties/FORCE_MAX_FANOUT).
Le [contrôleur de reset](../../rtl/hdl/arty_reset.v) peut désormais libérer `rst_phy` avant les cinq resets du cœur. Le [générateur](../../rtl/src/bin/top_gen/board_reset.rs) relie ce port à la seule instance `arty_top_phy`. La remise en service du cœur attend une nouvelle confirmation RX et TX. Régénérer ensemble les trois fichiers Verilog de carte. Le [rapport CDC](../../docs/reports/cdc-20261230/README.md) détaille les essais avec une ou deux horloges arrêtées.

Pour le diagnostic SFD, `GLAUCIDE_SERIAL_SYNTH=1` limite la synthèse à un processus et le parallélisme global à deux threads. Cette option ne limite pas la mémoire à elle seule. Un ancien checkpoint de synthèse contient déjà
les répliques créées par l’ancien RTL. Pour comparer les deux stratégies,
régénérer le RTL et refaire la synthèse.

Depuis la racine du dépôt, ces commandes testent la séquence de démarrage
avec des fronts décalés puis alignés. Remplacer `out/vivado` par le
répertoire du routage à examiner.

```sh
iverilog -g2012 -s arty_reset_tb -o out/arty_reset.vvp \
  rtl/hdl/arty_reset.v rtl/hdl/tests/arty_reset_tb.v
vvp out/arty_reset.vvp
vvp out/arty_reset.vvp +aligned
vivado -mode batch -source tools/vivado/report_resets.tcl \
  -tclargs out/vivado/post_route.dcp out/vivado/reports
```

Le rapport `resets.csv` indique le nombre de pilotes, la somme et le
maximum des charges, puis les marges de setup et de hold en ns. Il compte
les broches d’entrée des primitives. Les objectifs de placement portent
sur des sites physiques, qui peuvent regrouper plusieurs broches.
Les rapports `reset_*.rpt` détaillent les chemins de chaque groupe.

## Utilisation

```sh
cargo run -p ntp_fpga --bin top_gen                          # écrit out/top/
vivado -mode batch -source tools/vivado/build.tcl            # résultats dans out/vivado/
vivado -mode batch -source tools/vivado/build.tcl -tclargs /chemin/vers/build
```

Composant : `xc7a100tcsg324-1`. Top : `arty_top_board` (`rtl/hdl/arty_top_board.v`, copié dans
`out/top/` par `top_gen`).

## Entrées

| Fichier | Rôle |
|---|---|
| `out/top/files.f` | liste des sources dans l'ordre : `arty_top.v` (généré), `arty_top_board.v` (enveloppe écrite à la main) |
| `constraints/arty_a7_100.xdc` | broches, horloges primaires, délais d'E/S MII |
| `tools/vivado/top_timing.xdc` | horloge transmise `eth_ref_clk`, groupes asynchrones incluant les horloges du MMCM, faux chemins MDIO/MDC/reset PHY |

`top_gen -- --with-client` produit la variante phase B (`ArtyBoardWithClient`) au même endroit.

## Sorties (`out/vivado/`)

- `arty_ntp.bit` ;
- `post_synth.dcp`, `post_route.dcp` ;
- `reports/` : `timing_summary.rpt`, `utilization.rpt`, `utilization_hier.rpt`, `clock_utilization.rpt`,
  `clock_interaction.rpt`, `cdc.rpt`, `methodology.rpt`, `drc.rpt`, `io.rpt`, plus les rapports
  post-synthèse.

Le script échoue (code non nul) si WNS ou WHS est négatif.

Précision : le bitstream est écrit **avant** le contrôle de WNS/WHS. Après un échec, `arty_ntp.bit` existe
mais correspond à un design qui ne respecte pas le timing : ne le chargez pas sur la carte.

La suite (programmation, lecture des rapports, vérifications sur la carte) est dans
[../../docs/bringup.md](../../docs/bringup.md).

## Points à vérifier au premier passage (T5.3)

- `IOB TRUE` sur les entrées MII : `mii_rx` n'a pas de bascule directement sur `eth_rxd`/`eth_rx_dv`/
  `eth_rx_er` (la logique de décodage précède le registre), Vivado signalera que la propriété ne peut pas
  être honorée. Les sorties `eth_txd`/`eth_tx_en` sont des registres de `mii_tx` sans autre charge :
  elles doivent être placées dans l'IOB.
- Horloges : 7 tampons globaux (BUFG retour MMCM, `clk_sys`, `clk_25`, copies libres `eth_rx_clk` /
  `eth_tx_clk`, deux `BUFGCE`). `eth_rx_clk` (F15) et `eth_tx_clk` (H16) arrivent sur des broches
  d'horloge ; chacune attaque un BUFG et un BUFGCE.
- `report_cdc` : les passages attendus sont ceux de `rx_path` / `tx_path` (Gray, poignée de main) et les
  synchroniseurs à deux bascules `ASYNC_REG` de l'enveloppe ; tout autre passage est une erreur.
- Chemins larges à surveiller (en-têtes des unités) : somme `pseudo_v6` de `icmpv6` (19 additions
  enchaînées), sommes de contrôle 128 bits, comparateurs 64 bits de `ntp_server`.

## Analyse complète (extraction maximale d'informations)

Scripts ajoutés pour un premier passage sous Vivado qui ne s'arrête pas sur un échec de timing et
produit des fichiers lisibles sans Vivado (CSV, JSON, Markdown). **Non exécutés** (Vivado indisponible
là où ils ont été écrits) : le déroulement de chaque script a été vérifié avec des commandes Vivado
simulées (aucune erreur de Tcl), pas avec le vrai outil ; chaque rapport est protégé par un `catch`
(un rapport inconnu de votre version est consigné dans `reports/_skipped.log` et le reste continue).

| Script | Rôle |
|---|---|
| `run_all.sh [quick\|full]` | tout, pour la carte serveur et la carte client, puis l'archive à renvoyer |
| `analyze.tcl` | flot complet (synthèse, implémentation, tous les rapports) ; options `key=value` : répertoires, directives de synthèse/placement/routage, `retiming`, `clk_sys_mhz=125` (marge à une fréquence plus haute), `simnetlist=1` (netlist + SDF post-routage), `bitstream=1` |
| `synth_only.tcl` | synthèse seule (quelques minutes) : surface, profondeur de logique, fanout |
| `ooc.sh` / `ooc.tcl` | synthèse (et routage avec `impl=1`) de **chaque unité isolément** avec sa propre horloge : surface et fréquence estimée par unité |
| `sweep.sh` / `sweep.tcl` | la même synthèse implémentée avec plusieurs directives, en parallèle : mesure la part de chance du placement |
| `report_dcp.tcl` | relance tous les rapports sur un point de contrôle existant |
| `summarize.py run\|ooc\|sweep <dir>` | tableaux Markdown (`SUMMARY.md`, `OOC.md`, `SWEEP.md`) |
| `pack.sh` | archive `out/vivado_results.tar.gz` (rapports, CSV, journaux, sans les `.dcp`/`.bit`) |

Premier passage conseillé :

```sh
source /opt/Xilinx/Vivado/<version>/settings64.sh
tools/vivado/run_all.sh quick        # 1 à 3 h selon la machine ; renvoyer out/vivado_results.tar.gz
```

ou, pour la seule carte serveur : `cargo run -p ntp_fpga --bin top_gen out/top_server`, puis
`vivado -mode batch -source tools/vivado/analyze.tcl -tclargs src=out/top_server out=out/vivado_server`
et `python3 tools/vivado/summarize.py run out/vivado_server`.

Ce que contient `out/vivado_<carte>/` :

- `summary.json` : WNS/TNS/WHS/THS, pire marge par horloge, décompte des primitives ;
- `reports/unit_timing.csv` : pire chemin se terminant dans chaque unité (marge, niveaux de LUT, délai de
  logique contre délai de routage) : montre **quelle unité limite l'horloge** ;
- `reports/paths_setup.csv`, `paths_hold.csv` : les 500 et 200 pires chemins ;
- `timing_summary.rpt`, `timing_setup_paths.rpt`, `timing_hold_paths.rpt`, `timing_to_clock_*.rpt`,
  `timing_inputs.rpt`, `timing_outputs.rpt`, `exceptions.rpt`, `check_timing.rpt`, `pulse_width.rpt`,
  `bus_skew.rpt`, `clock_interaction.rpt`, `clock_networks.rpt`, `clock_utilization.rpt` ;
- `utilization*.rpt/.csv` (par hiérarchie), `ram_utilization.rpt`, `carry_chains.rpt`, `control_sets.rpt` ;
- `fanout.rpt`, `route_status.rpt`, `design_complexity.rpt`, `design_timing.rpt`, `logic_levels.rpt`,
  `congestion.rpt`, `qor_summary.rpt`, `qor_suggestions.rpt` ;
- `cdc.rpt`, `cdc_summary.rpt`, `methodology.rpt`, `drc.rpt`, `io.rpt`, `power.rpt`, `power_hier.rpt`,
  `config_timing.rpt` ;
- les points de contrôle `post_synth/opt/place/physopt/route.dcp` (à ouvrir dans Vivado pour inspecter
  un chemin, non inclus dans l'archive).

À regarder en premier : `SUMMARY.md` (marge par horloge, unités classées par marge), `cdc_summary.rpt`
(tout passage hors `rx_path`/`tx_path`/synchroniseurs de l'enveloppe est une erreur), `methodology.rpt`,
puis la part routage/logique des pires chemins (si le routage domine, c'est le placement ou le fanout).

### Candidat NTP natif32

Generation du chemin Ethernet/IP/UDP/NTP client et serveur32bits :
`cargo run --release -p ntp_fpga --bin top_gen -- --with-client --native32 out/native32`.
Utiliser ce repertoire dans les scripts Vivado. Les branches ARP/ICMP et
le PHY MII gardent leurs internes octet. Ce candidat est valide par les
tests fonctionnels ; sa tenue physique reste a verifier apres routage.
Le PHY DP83848 reste limite au10/100. Le test logique gigabit passe a50MHz
pour les trois profils NTP ; il ne valide ni le timing physique ni l'heure
absolue a cette frequence.

### Candidat natif32 a trois domaines

`cargo run --release -p ntp_fpga --bin top_gen -- --with-client --native32 --split-clocks out/top`
produit le coeur et son enveloppe MMCM adaptee. L'horodatage et les interfaces
PHY restent a100MHz, le reseau tourne a50MHz, le filtre/la selection/le servo
et l'etat de synchronisation a25MHz. Les moteurs sont partages avec les
variantes precedentes, avec des registres et canaux types par domaine.
Les passages de temps, de mesures, d'etat et de commandes utilisent des FIFO
CDC ; les sauts d'heure sont des evenements, pas des niveaux prolonges.
Les trois sorties MMCM sont liees : ne pas ajouter de faux chemins entre
clk_sys, clk_net et clk_25. Les groupes asynchrones existants ne separent que
les horloges externes MII. Les CDC internes explicites sont attendues dans
le rapport CDC de cette variante.
