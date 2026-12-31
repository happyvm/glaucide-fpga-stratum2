# Contraintes Arty A7-100T (`arty_a7_100.xdc`)

## Source et vérification

- Référence : `Arty-A7-100-Master.xdc` du dépôt `github.com/Digilent/digilent-xdc` (branche `master`), récupéré le 2026-11-17. Le fichier maître n'est pas versionné ici (licence Digilent).
- Datasheet PHY : TI DP83848x, `SNLS250E` (rév. E, avril 2015), tables T2.4.x et T2.5.x. Le numéro `SNLS266` cité dans la tâche ne correspond pas à ce document ; c'est `SNLS250E` qui couvre le DP83848J et qui a servi de référence.
- Vivado 2026.1 a lu les contraintes du profil SFD. Les [résultats du lot 23](../docs/reports/local-20261231/README.md) couvrent les onze ports de données MII, les horloges et les exceptions.

## Table des broches

Les lignes « maître » sont les lignes du `Arty-A7-100-Master.xdc` (toutes commentées dans le maître : ce sont des modèles à décommenter).

| Signal | Broche | Ligne maître | Remarque |
|---|---|---|---|
| `clk_100` | E3 | 7 | identique |
| `eth_rstn` | C16 | 186 | identique |
| `eth_ref_clk` | G18 | 185 | identique (sortie FPGA vers PHY) |
| `eth_mdc` | F16 | 183 | **corrigée** (était M16) |
| `eth_mdio` | K13 | 184 | identique |
| `eth_rx_clk` | F15 | 187 | identique |
| `eth_rx_dv` | G16 | 188 | identique |
| `eth_rx_er` | C17 | 193 | identique ; le maître l'appelle `eth_rxerr`, on garde `eth_rx_er` (nom utilisé par le RTL) |
| `eth_rxd[0]` | D18 | 189 | identique |
| `eth_rxd[1]` | E17 | 190 | identique |
| `eth_rxd[2]` | E18 | 191 | identique |
| `eth_rxd[3]` | G17 | 192 | identique |
| `eth_tx_clk` | H16 | 194 | identique |
| `eth_tx_en` | H15 | 195 | identique |
| `eth_txd[0]` | H14 | 196 | identique |
| `eth_txd[1]` | J14 | 197 | identique |
| `eth_txd[2]` | J13 | 198 | identique |
| `eth_txd[3]` | H17 | 199 | identique |
| `eth_col` | D17 | 181 | **ajoutée** (entrée optionnelle, non utilisée) |
| `eth_crs` | G14 | 182 | **ajoutée** (entrée optionnelle, non utilisée) |

Toutes les broches utilisent `IOSTANDARD LVCMOS33`, comme le maître. Le maître ne contient ni `CONFIG_VOLTAGE` ni `CFGBVS` : aucune propriété de ce type n'est ajoutée.

**Différences trouvées et corrigées :** `eth_mdc` (M16 vers F16) ; ajout de `eth_col` (D17) et `eth_crs` (G14). Le reste était déjà conforme.

## Hypothèses de timing (MII, 100 Mb/s, horloges 25 MHz)

- `eth_rx_clk` et `eth_tx_clk` : `create_clock` 40 ns, fournis par le PHY.
- **PHY vers FPGA** (`eth_rx_dv`, `eth_rx_er`, `eth_rxd[*]`), relatif à `eth_rx_clk` : délai RX_CLK vers données de 10 ns min et 30 ns max (T2.5.2). Ce sont les valeurs de la datasheet, et non les 0/10 ns prévus au départ.
- **FPGA vers PHY** (`eth_tx_en`, `eth_txd[*]`), relatif à `eth_tx_clk` : setup de 10 ns et hold de 0 ns (T2.4.2 / T2.4.3), donc `set_output_delay -max 10` et `-min 0`.
- `set_clock_groups -asynchronous` entre `clk_100`, `eth_rx_clk` et `eth_tx_clk`.
- `IOB TRUE` sur les ports RX et TX : n'a d'effet que si le haut niveau place des registres sur ces ports.

## Hypothèses à conserver pour la qualification

Le [document TI SNLS250E, pages 12 et 16](https://www.ti.com/lit/ds/symlink/dp83848j.pdf#page=16) donne un front montant TX à 100 Mb/s. La note 12 porte sur le mode 10 Mb/s. Les délais de piste et le décalage d’horloge sur le PCB restent à caractériser. Le lot 23 vérifie aussi la sensibilité à une pénalité externe de 1 ns dans chaque sens.

Le profil scindé lit le fichier de broches, les [contraintes complémentaires](../tools/vivado/top_timing.xdc) et les [contraintes UART](../tools/vivado/bringup_debug.xdc). Vivado dérive du MMCM les horloges SYS à 100 MHz, NET à 50 MHz et discipline à 25 MHz. Le signal de référence transmis au PHY par `u_ref_oddr` a sa propre horloge générée `eth_ref_clk_fwd`. Aucune donnée n’est échantillonnée sur cette sortie.

Les groupes asynchrones incluent les horloges générées. Les exceptions concernent la sortie série asynchrone, la gestion MDC/MDIO et le reset du PHY. Les entrées optionnelles `eth_col` et `eth_crs` ne transportent aucune donnée utile au serveur. Pour le contrôle électrique de l’image E.0, le [script de validation](../docs/reports/local-20261231/signoff.tcl) applique les propriétés de tension en mémoire après réouverture du checkpoint.
