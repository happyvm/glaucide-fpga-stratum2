# Essai de checksum parallèle : non retenu

Le code actif conserve le RTL de référence `cef19dca`. L'essai `09551c98`
est archivé ici ; son [patch](experiment.patch) peut être réappliqué pour
une autre exploration. La somme d'en-tête est séparée en deux accumulateurs,
réunis pendant le cycle d'envoi déjà présent. Le mapping expérimental inclut
aussi les calculs d'en-tête dans les cônes CARRY4.

## Mesures après routage

| Placement complet | Horodatage MHz | Réseau MHz | Filtre/servo MHz |
|---|---:|---:|---:|
| Référence conservée | 100.90 | 47.50 | 32.54 |
| Essai sans couplages LUT/FF | 90.09 | 49.70 | 30.77 |
| Essai avec couplages critiques | 78.86 | 45.78 | 31.19 |

Cibles :100/50/25MHz. Chaque ligne vient d'un seul placement routé, sans
conflit résiduel. Les fréquences de lignes différentes ne se combinent pas.
Les deux essais régressent sur l'horodatage ; aucun ne valide l'ensemble des
cibles. Le code actif reste donc à100.90/47.50/32.54MHz : réseau50 non atteint.

Synthèse de l'essai :49877LUT,42127FF,5BRAM36,12DSP, contre50054LUT et42095FF
pour la référence. La légère baisse de LUT ne suffit pas à améliorer le
résultat temporel global.

## Tests et provenance

La variante expérimentale passe627 tests (un ignoré), les24576 réponses sous
trafic simulé1Gb/s et les tests Verilog compteur/CDC. Les fenêtres restent
T1 -24.9..+10.0ns et T3 -24.9..+10.2ns, sans compensation supplémentaire.
Après retrait de la modification, les suites checksum, extracteur et cœur
complet repassent32 tests sans échec. La régénération du RTL retrouve
exactement le SHA256 de référence `cef19dca`. Cette version repasse aussi
les24576 réponses du test de charge1Gb/s. Les nouvelles assertions et le test de tous les65537
multiples non nuls de65535 restent dans le dépôt.

- [Mesures de référence](reference_metrics.json), RTL `cef19dcaf4549aac896ba6c1ab54d00d0ed295aa71f97f4df2b3a7a8991f794c`.
- [Essai sans couplages](trial_unpaired_metrics.json) et [avec couplages](trial_paired_metrics.json), RTL `09551c989bfebb6bd30a3fcd0bad48ab2350d41d38a624f1106e343fd0b6b206`.
- [Attribution des FF de la référence](retained_ff_attribution.json) :25944FF de stockage de canaux nommés, dont17896 dans les données de canaux d'au moins200bits, sur42095FF au total. Ce sont des comptes de registres, pas un gain estimé.
- [Analyse des projets et pistes suivantes](../../research-network.md).

La piste prioritaire est de stocker certains contextes de paquet en RAM et
de transmettre des indices compacts, en préservant leur durée de vie et le
timestamp associé. Elle n'est pas encore implémentée.

nextpnr-xilinx expérimental, cœur seul xc7a100tcsg324-1, seed2 ; pas de signoff
Vivado hold/IO/MMCM. Les tests gigabit sont logiques ; le DP83848 reste10/100.
Aucun RTL tiers incorporé ; adaptation indépendante en TxHDL.

Les journaux versionnés ont leurs blancs de fin de ligne normalisés. Les
sorties brutes sont conservées dans les archives locales de cet essai.
