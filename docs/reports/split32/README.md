# Cœur NTP 32 bits et domaines 100/50/25 MHz

Les [essais d'optimisation du profil](optimizations/README.md) comparent
les variantes suivantes sur des placements-routages distincts.

Le [rapport](RAPPORT.txt) et les [mesures après routage](physical_metrics.json)
identifient une seule netlist et un seul placement. Un résultat `FAIL` signifie
que la fréquence demandée reste à atteindre ; les mesures de placements
successifs ne se combinent pas.

La variante se génère avec :

```sh
cargo run --release -p ntp_fpga --bin top_gen -- --with-client --native32 --split-clocks out/top
cargo test --release -p ntp_fpga
NATIVE32_STRESS_PACKETS=8192 cargo test --release -p ntp_fpga --test top_split32 gigabit_offered_load -- --nocapture
```

Les horloges sont réellement générées par le MMCM de l'enveloppe carte :
horodatage 100 MHz, réseau 50 MHz, filtre/sélection/servo 25 MHz.
Les [instructions Vivado](../../../tools/vivado/README.md) décrivent la
validation sur l'enveloppe réelle. Les mesures nextpnr archivées ici portent
sur le cœur isolé ; elles ne constituent pas une validation Vivado des
entrées/sorties, du hold ou du MMCM.

Les tests gigabit valident le débit interne avec un PHY simulé. Le DP83848
présent sur la carte reste limité à 10/100 Mbit/s.
