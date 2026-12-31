# T01 et T02 · Routage du diagnostic SFD après le lot 20

Pour reproduire les empreintes du lot 20, utiliser la révision `ef82662`. Le [lot 21](../t3-path-20261231/README.md) modifie la conversion de l’attente dans les profils scindés.

**Le routage passe à 100/50/25 MHz avec 50 ps d’incertitude de hold.** Les marges minimales descendent à +107 ps en setup et +4 ps en hold. Le premier chemin à raccourcir est le calcul de T3 à partir de la trame en cours. Les 14 002 slices occupées représentent 88,34 % de la cible.

Le routage et la génération du bitstream se sont terminés le 30 décembre 2026 UTC. La relecture du checkpoint s’est achevée le 31 décembre. Toutes les mesures ont été réalisées localement.

## Comparaison des placements-routages

Le [diagnostic SFD du 19 décembre](../sfd-latency-20261219/README.md) est le point de départ de la branche. Vivado 2026.1 build 6511674 tournait sous Windows avec une autre table de clés. Le [premier lot Linux](../roadmap-20261230/README.md#routage-du-candidat-sfd) et le [routage du reset](../cdc-20261230/README.md#traversées-physiques) utilisent les mêmes 1 024 clés synthétiques que le lot 20. Le profil réseau `a230cc8` n’incluait pas cette instrumentation.

| Candidat SFD | LUT | FF | Slices | Occupation | WNS | WHS |
|---|---:|---:|---:|---:|---:|---:|
| Départ `73712ac` | 31 790 | 40 110 | 13 384 | 84,44 % | +1,940 ns | +11 ps |
| Publication de LI | 31 795 | 40 087 | 13 373 | 84,37 % | +1,903 ns | +7 ps |
| Reset RX et TX | 32 642 | 41 003 | 13 804 | 87,09 % | +2,311 ns | +19 ps |
| **Lot 20** | **34 379** | **41 794** | **14 002** | **88,34 %** | **+0,107 ns** | **+4 ps** |
| Écart au départ | +2 589 | +1 684 | +618 | +3,90 points | −1,833 ns | −7 ps |
| Écart au reset | +1 737 | +791 | +198 | +1,25 point | −2,204 ns | −15 ps |

Les quatre images utilisent 54 BRAM. Les trois précédentes utilisent quatre DSP. Le lot 20 en utilise **cinq**, dont un dans `lat`, le prédicteur de date d’émission. Les LUT se répartissent en 32 406 LUT de logique et 1 973 LUT de mémoire. Il reste 1 848 slices libres sur 15 850. L’occupation en slices est plus contraignante que les totaux de LUT (54,23 %) et de registres (32,96 %).

Le rapport hiérarchique donne les ordres de grandeur suivants sur quelques blocs disjoints. Les totaux incluent leurs descendants.

| Bloc | LUT au reset → lot 20 | FF au reset → lot 20 |
|---|---:|---:|
| Discipline `sync` | 8 174 → 8 731 | 8 458 → 8 630 |
| Chemin `tx_path` | 513 → 774 | 877 → 1 109 |
| Client | 2 563 → 2 765 | 1 443 → 1 667 |
| Serveur | 4 944 → 5 031 | 2 812 → 2 797 |
| Prédicteur `lat` | 52 → 88 | 0 → 20 |

Les différences entre routages cumulent l’évolution de la logique et les choix du placeur. Elles incluent la [discipline](../discipline-20261230/README.md), les modifications de [prédiction du départ](../tx-latency-20261230/README.md), la [gestion des trames en vol](../tx-admission-20261230/README.md) et les [corrections de cadence du client](../kod-policy-20261230/README.md). Elles ne permettent pas d’attribuer un coût physique à une seule correction.

## Où passe la marge

Vivado a routé **67 094 connexions sur 67 094** sans erreur. Les 127 492 points examinés en setup et en hold respectent les contraintes. Les sommes TNS et THS sont nulles. La marge de largeur d’impulsion minimale est de +3,000 ns. L’incertitude additionnelle de 50 ps pour le hold des horloges internes est déjà incluse. Le bilan signé après routage remplace l’estimation de +102 ps du routeur.

| Domaine, chemins internes | WNS | WHS |
|---|---:|---:|
| SYS 100 MHz | +1,374 ns | +27 ps |
| NET 50 MHz | +0,107 ns | +4 ps |
| Discipline 25 MHz | +17,785 ns | +26 ps |
| MII RX 25 MHz | +6,299 ns | +77 ps |
| MII TX 25 MHz | +20,645 ns | +122 ps |

**Setup.** Le chemin le plus long part de `eth_tx/fcs/st_reg[2]` et aboutit à `server/t3p_reg[61]` à 50 MHz. La [prévision du créneau](../../../rtl/src/tx_schedule.rs#L60) tient compte de la trame en cours. Elle retranche le coût de préparation, convertit l’attente résiduelle en fraction NTP et alimente l’[addition de T3](../../../rtl/src/ntp_server32.rs#L923). Le chemin prend 19,796 ns, dont 11,801 ns de logique et 7,995 ns de routage. Il traverse 33 niveaux, dont 24 CARRY4 et un DSP48E1. Le DSP de `lat/extra0` contribue à lui seul pour 4,065 ns dans ce rapport. Ce délai de propagation concerne un cycle de calcul. Il ne mesure pas la latence d’une réponse sur le réseau.

**Hold.** La marge minimale concerne un autre chemin NET, du registre `tail_reg[64]` au registre `head_reg[64]` de `rm_chan`. Le délai de données est de 330 ps, dont 186 ps de logique et 144 ps de routage. Le décalage d’horloge atteint 183 ps. Une marge résiduelle de 4 ps sur un seul placement impose de refaire le contrôle après toute modification.

**Priorité T01.** Raccourcir la dépendance FCS → attente → conversion → T3. Évaluer une préparation en amont du terme de conversion. Toute modification du nombre de cycles devra préserver la référence au SFD, le calcul du CMAC sur la bonne date et les règles de retrait. Rejouer les [essais de précision](../tx-accuracy-20261230/README.md) et les [charges mixtes](../network-20261230/mix/README.md) avant de comparer plusieurs placements sous les mêmes contraintes.

## Traversées d’horloge et limites

Vivado classe 3 361 extrémités sur 3 361 comme sûres, sans extrémité inconnue ni synchroniseur sans attribut. Le détail répertorie 15 CDC-3 et quatre CDC-9, ainsi que huit avertissements CDC-6 pour les bus multibits, onze CDC-15 pour la publication du pointeur de commit et un CDC-26 pour la mémoire de la file d’événements RX. Le chemin TX → NET de `lat/phase` à `lat/sample` et le chemin SYS → TX de `expire` à `cancel1` sont chacun classés CDC-3 à deux étages. Aucun CDC-7. Cette classification structurelle laisse à vérifier la cohérence des données et la progression des échanges.

Le retour de reset sur `seen/CLR` garde +37,876 ns en recovery et +628 ps en removal sur RX, +37,658 ns et +678 ps sur TX. Le [contrôle Gray initial](../cdc-20261230/gray.tcl) donne 0,992 ns pour la lecture RX, 1,070 ns pour l’écriture RX et 0,827 ns pour la lecture TX.

Les [mesures complémentaires](paths.tcl) partent du checkpoint routé. Pour les deux requêtes sur T3, Vivado donne un pire chemin par entrée D sur les 64 bits. À partir du compteur `lat/remaining` seul, le pire chemin part du bit 12 vers `t3p[61]`, avec 17,909 ns de données et +2,072 ns de marge. Avec toutes les sources, le chemin FCS vers cette même destination est le plus contraint. Il faut donc inclure la trame en cours quand on évalue le prédicteur. Le calcul à partir du seul compteur sous-estimerait ici la contrainte.

Les horloges MII sont déclarées asynchrones. Le rapport `-user_ignored` fournit des délais de données, sans marge temporelle de capture. Le [protocole de publication](../cdc-20261230/commit/README.md) maintient les onze bits de `cx` pendant l’échange. Les deux étages de la requête précèdent la capture par `cpt`. Les valeurs ci-dessous ne suffisent pas à démontrer l’absence de métastabilité ou la bonne association de chaque confirmation avec sa trame.

| Chemin | Délai de données minimal | Délai de données maximal |
|---|---:|---:|
| Offre de commit SYS → TX, onze entrées D de `cpt` | 0,629 ns | 1,296 ns |
| Requête SYS → TX, `hreq → hq1` | 0,967 ns | 1,181 ns |
| Annulation SYS → TX, `expire → cancel1` | 0,850 ns | 1,029 ns |
| Départ TX → SYS, `t_sfd → sf1` | 0,254 ns | 0,766 ns |
| Phase TX → NET, `lat/phase → sample` | 0,389 ns | 0,984 ns |

Le décalage entre bits est mesuré séparément avec `report_bus_skew`, aux deux coins. Le seuil de diagnostic de 10 ns correspond à une période SYS. Le maximum relevé sur les onze groupes est de **1,070 ns**.

| Groupe de registres | Largeur | Skew maximal |
|---|---:|---:|
| Commit seul, puis avec la requête | 11 puis 12 | 1,029 puis 1,029 ns |
| Crédits RX, pointeurs de lecture puis d’écriture | 3 chacun | 0,814 puis 0,579 ns |
| Événements RX, lecture puis écriture | 3 chacun | 0,552 puis 0,741 ns |
| Données RX, lecture puis écriture | 12 chacun | 0,992 puis 1,070 ns |
| Lecture TX | 11 | 0,827 ns |
| Phase TX vers SYS, seule puis avec le SFD | 2 puis 3 | 0,545 puis 0,657 ns |

## Points de qualification ouverts

- `check_timing` donne zéro point interne sans contrainte. Les exceptions concernent l’entrée `eth_mdio` et les sorties `debug_uart_tx`, `eth_mdc`, `eth_mdio`, `eth_rstn`. La sortie `eth_ref_clk` porte une horloge. Les six paires indiquées dans `ignored.rpt` correspondent à des chemins inexistants. Confirmer les hypothèses de délais du PHY et les coins de fonctionnement de la carte.
- Les contrôles de génération du bitstream rapportent **12 avertissements**, contre neuf lors du routage du reset. Il reste un CFGBVS-1 sur la configuration électrique, trois DPIP-1, trois DPOP-1 et cinq DPOP-2 sur les registres des DSP. Justifier la configuration électrique à partir du schéma de la carte avant de la fixer.
- Le rapport de méthodologie distinct compte **67 avertissements**. Les trois PDRC-190 concernent la liaison `pending[1] → local_reset[0]` du [reset local](../../../rtl/hdl/arty_reset.v#L11) dans les domaines de verrouillage, RX et TX. Chaque paire de registres est dans une même slice, les deux paires dans deux slices voisines. Vérifier la marge de cette liaison et les hypothèses de libération du reset. Les autres avertissements sont 57 SYNTH-6, quatre SYNTH-10 et trois TIMING-28.
- Une exécution réussie sous les contraintes actuelles laisse [T01 et T02](../../COMPLETION.md) ouverts pour la qualification de livraison. Les [mesures physiques de décembre](../sfd-latency-20261219/README.md) concernent la révision de départ. Le candidat actuel n’a pas été chargé sur la carte.

## Rejeu et traçabilité

Vivado 2026.1 Linux build 6511674, Arty A7-100T `xc7a100tcsg324-1`, PHY MII 100 Mbit/s. Le profil scindé compact sélectionne quatre amonts français, des ports UDP éphémères et les clés serveur publiques du [générateur de profils](../tx-expiry-20261230/profiles.py). La valeur de chaque clé de test est son identifiant sur 128 bits. Ne pas déployer cette configuration de test.

La [procédure SFD](../cdc-20261230/route.tcl) appelle [le flot de carte](../../../tools/vivado/bringup_debug.tcl) avec une synthèse séquentielle. Elle écrit le checkpoint routé et le bitstream avant d’ajouter les contraintes de skew à la session en mémoire. Le [second passage](paths.tcl) rouvre le checkpoint d’origine pour mesurer les chemins TX et les bus. Il ne réécrit ni le checkpoint ni le bitstream. Ces diagnostics n’ont pas participé au placement ni au routage.

Depuis la racine du dépôt avec TxHDL et Vivado disponibles localement, exécuter les commandes suivantes. Le répertoire de travail reste sous `out/`. Le bitstream est un artefact local. La date de génération fait partie du fichier.

```bash
set -eu
mkdir -p out
root="$PWD"
work=$(mktemp -d "$root/out/vivado-sfd.XXXXXX")
cargo build --offline --locked --release -p ntp_fpga --bin top_gen
python3 docs/reports/tx-expiry-20261230/profiles.py \
  "${CARGO_TARGET_DIR:-target}/release/top_gen" "$work/profiles" > "$work/profiles.csv"
diff -u docs/reports/kod-policy-20261230/profiles.csv "$work/profiles.csv"
cd "$work"
vivado -mode batch -source "$root/docs/reports/cdc-20261230/route.tcl" \
  -tclargs "$work/profiles/rtl" "$work/route" --sfd-latency
vivado -mode batch -source "$root/docs/reports/vivado-20261230/paths.tcl" \
  -tclargs "$work/route/post_route.dcp" "$work/paths"
sha256sum profiles/rtl/arty_top.v route/rtl/*.v route/arty_ntp_load.bit
```

Les chiffres d’occupation viennent de `route/reports/utilization.rpt`, les marges de `timing_hold50.rpt`, le routage de `route_status.rpt`. Les fichiers `cdc_summary.rpt`, `cdc_details.rpt`, `ack_*_*.rpt` et `bitstream_checks.rpt` complètent la lecture. Les mesures supplémentaires se trouvent dans `paths/`.

| Fichier de cette exécution | SHA-256 |
|---|---|
| `profiles/rtl/arty_top.v` | `eb067b161be510169b97df434298f31eb084154a162d252451d0edb4145eca43` |
| `route/rtl/arty_top.v` | `e32f301bfb6d59a9f47c24beffb4d439c66b0e2cb83451fd7ed926fac1594b0a` |
| `route/rtl/arty_top_board.v` | `7079242fe1f65cdd50bf12e7d88c5ba4d44fc17d0ba91472d34f86b3c9e00f48` |
| `route/arty_ntp_load.bit` | `14ae68ef87d88f6c29f74a182fd9821c769ad94c5cdd8b75a467e0f26c07222b` |
