# Compteurs UART, CRC Ethernet TX et sommes ICMPv6 · 31 décembre 2026

**Conserver la référence à 12 997 slices.** Chacun des trois blocs consomme moins de LUT. Les trois circuits complets occupent plus de slices après routage. Aucune variante n’est intégrée au RTL de production.

| [Routage](comparison.csv) | Slices | Écart | Occupation | LUT | FF | Setup | Hold |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Référence](../density/region/metrics.csv) | 12 997 | 0 | 82,00 % | 33 375 | 41 622 | +1,578 ns | +16 ps |
| [Compteurs UART](uart/metrics.csv) | 13 129 | +132 | 82,83 % | 33 274 | 39 984 | +1,427 ns | +13 ps |
| [CRC TX](fcs/metrics.csv) | 13 288 | +291 | 83,84 % | 33 295 | 41 625 | +1,442 ns | +7 ps |
| [ICMPv6](icmp6/metrics.csv) | 13 344 | +347 | 84,19 % | 33 325 | 41 627 | +0,997 ns | +18 ps |

Toutes les images utilisent 54 BRAM36 et cinq DSP. La référence garde 2 853 slices libres et 475 avant le seuil de 13 472. Atteindre 80 % demanderait de libérer encore 317 slices.

Chaque variante a été routée une fois sur `region`. Les variations hors du bloc modifié dépendent du placement. Un [second placement de l’UART en LUTRAM avec `force128`](force128/README.md) atteint 13 183 slices, soit 54 de plus que sur `region` et 186 de plus que l’UART d’origine. Sur [`net_auto`](../auto/README.md), les compteurs en LUTRAM occupent 13 095 slices contre 12 884 avec l’UART d’origine. Conserver les compteurs d’origine.

## Ce qui a été testé

Les trois essais indépendants se comparent au [même routage de référence](../density/README.md) et utilisent la sélection NTP à accumulateur partagé. Chaque candidat a sa propre synthèse puis un routage du top complet. Vivado 2026.1 cible le XC7A100T-CSG324-1 à 100/50/25 MHz avec 50 ps d’incertitude de hold, quatre amonts, clés de test, métadonnées et ports inchangés, instrumentation SFD active. Le profil `region` conserve le regroupement du reset réseau par région d’horloge, `ExploreArea`, `AltSpreadLogic_high` et `phys_opt_design -directive Explore`. Les écarts ne s’additionnent pas. Aucun essai sur carte, aucune modification de TxHDL, du réseau ou de l’exporteur.

### Compteurs UART

Le [candidat](uart/change.patch) conserve les incréments simultanés des 32 événements. Chaque voie dispose de six bits actifs et de six bits figés. Une addition partagée met à jour les totaux modulo 2³² en LUTRAM. La sérialisation lit une deuxième banque de totaux figés. Les 45 mots de statut sont toujours échantillonnés un cycle avant les compteurs.

Le balayage garde sa phase à la capture. Pour une voie visitée après *d* cycles, les intervalles entre échantillons successifs valent 32 − *d* puis 32 + *d*, avec 0 ≤ *d* ≤ 31. Six bits suffisent pour distinguer de zéro les 63 incréments possibles. Le premier mot est lu après quatre caractères de préfixe. La variante vise les profils du dépôt de 1 à 32 événements. Un paramétrage plus large exigerait de revérifier la durée du préfixe.

- Sur le profil SFD, [SymbiYosys et Z3](counters.vh) prouvent par induction à profondeur trois la correspondance avec un compteur 32 bits pour toute voie, la date de capture, la fin du balayage avant lecture, les chiffres sélectionnés et l’alignement des 45 mots de statut sur le cycle précédent. Le premier front impose un reset. Les événements et les resets suivants sont libres.
- Les [neuf comparaisons cycle par cycle](uart/cycles.txt) entre anciennes et nouvelles sorties série incluent 103 025 680 cycles à 50 MHz et 115 200 bauds, les échéances pendant émission et les interruptions par reset. Le [banc de débordement](rollover.sv) initialise les deux modèles près de 2³² et active tous les événements à chaque cycle. Les 32 phases de départ passent sur 246 592 cycles et 22 304 octets. Les deux bancs UART historiques et les 12 tests Python du décodeur passent. Ces simulations complètent la preuve des compteurs.
- La [répartition physique](packing.csv) explique le résultat. Les sites contenant de la logique UART passent de 738 à 437 (−301). Les sites sans UART passent de 12 259 à 12 692 (+433). Le bloc passe de 1 306 à 1 108 LUT, de 3 555 à 1 907 FF et de 263 à 17 CARRY4. Les deux banques occupent 54 LUT de mémoire distribuée.

Un contrôle complémentaire de [placement incrémental](uart/incremental.txt) a été tenté à partir de la synthèse UART et du checkpoint routé de référence. Vivado 2026.1 BASIC a refusé la commande `read_checkpoint -incremental` (12-29181). Aucun résultat de placement incrémental n’est disponible.

### CRC Ethernet TX et sommes ICMPv6

Le [CRC TX](fcs/change.patch) choisit ses entrées avant un seul calcul combinatoire. Le dernier mot partiel conserve son masquage et les mots de remplissage supplémentaires fournissent quatre octets nuls. Le [changement ICMPv6](icmp6/change.patch) partage uniquement le calcul de somme des phases successives CK2 et CK3 de la découverte de voisins. La réception conserve son calcul distinct.

Le FCS passe de 516 à 442 LUT et reste à 87 FF. L’ensemble Ethernet TX touche un site de plus. Le reste du circuit occupe 290 sites supplémentaires. ICMPv6 passe de 1 108 à 1 062 LUT et de 156 à 136 CARRY4. Ce bloc touche 13 sites de moins et le reste du circuit en utilise 360 de plus.

Le [comparateur Yosys](equiv.py) vérifie l’identité du reste du top et des initialisations, puis compare chaque transition et chaque sortie pour tous les états, y compris les encodages inutilisés et les cycles sans transfert. Les six profils sont serveur seul, natif, clair, mixte, métadonnées complètes et SFD. Les preuves concernent le Verilog généré avant placement. Les [simulations Icarus](cycles.py) exercent les deux exemplaires du module SFD à entrées communes, avec pauses et resets. Un contrôle négatif par module doit diverger.

| Contrôle | CRC TX | ICMPv6 |
|---|---:|---:|
| Cas SAT sur les six profils | [48](fcs/equivalence.txt) | [96](icmp6/equivalence.txt) |
| Bits d’état et de sortie comparés par profil | 87 et 57 | 737 et 556 |
| [Assertions du projet démontrées par ABC PDR](proofs.txt) | 4 dans `eth_tx` | 6 dans `icmpv6` |
| Cycles simulés et contrôle négatif | [50 000, écart au cycle 4](fcs/cycles.txt) | [50 000, écart au cycle 4](icmp6/cycles.txt) |
| Tests Rust, test long inclus | [1 088](fcs/rust.csv) | [1 088](icmp6/rust.csv) |
| Bancs stricts Rust/Verilog ciblés | [72](fcs/cosim.csv) | [1 170](icmp6/cosim.csv) |
| Vecteurs comparés | 948 076 | 3 634 360 |
| Tests de compilation seuls | 1 | 2 |

La co-simulation couvre `fcs32` et `eth_tx_native32` pour le CRC, `icmpv6` et `nd_client` pour les sommes. L’UART est en Verilog. Son essai réutilise le top Rust de référence dont les deux fichiers générés pour le diagnostic sont identiques.

## Contrôles physiques

Les trois routages respectent le timing aux coins lent et rapide. Ils passent également le contrôle avec les contraintes MII resserrées de 1 ns. Les 57 mémoires signalées sont les mêmes que sur la référence. Les variations du nombre de traversées concernent uniquement les chemins synchrones SYS vers NET. Les quatre paires Gray restent sur des sites adjacents avec au moins 160 ps de marge en hold dans les essais [UART](uart/gray.tsv), [CRC](fcs/gray.tsv) et [ICMPv6](icmp6/gray.tsv).

| Variante | Traversées sûres | Groupes de commande | ULMTCS-1 | Alertes DRC | Alertes de méthodologie |
|---|---:|---:|---|---:|---:|
| [UART](uart/signoff.txt) | [3 367](uart/cdc.txt) | 1 231 | Oui | 12 | 72 |
| [CRC TX](fcs/signoff.txt) | [3 357](fcs/cdc.txt) | 1 205 | Oui | 12 | 72 |
| [ICMPv6](icmp6/signoff.txt) | [3 359](icmp6/cdc.txt) | 1 190 | Non | 12 | 71 |

L’alerte ULMTCS-1 disparaît dans l’essai ICMPv6. Ce placement occupe pourtant le plus de slices des trois. Le nombre de groupes de commande ne suffit donc pas à prévoir la surface.

## Rejeu local

Le [script de rejeu](run.sh) recrée une seule variante dans un dossier neuf à partir de `5af99c3`, de la sélection partagée et des bancs du dépôt. Il vérifie les empreintes des trois sources et du sélecteur. Les [tests Cargo](tests.py), les preuves et les simulations doivent réussir avant le routage. La campagne initiale a exécuté des étapes indépendantes en parallèle sur des copies isolées. Le rejeu ci-dessous les séquence. Prévoir Rust, Python 3, patch, Icarus, Verilator, Yosys, SymbiYosys, Z3, ABC et Vivado 2026.1 sur le PATH. Les fichiers de clés, les tops générés, les checkpoints et les images restent locaux.

```bash
study="$PWD/docs/reports/slices-20261231"
ref="$PWD/out/select-area.VT0xpFB5"
base="$PWD/out/density.iXw9okNX/region"
keys="$PWD/out/store-9cac43f/build/profiles/synthetic.keys"
for trial in uart fcs icmp6; do
    bash "$study/uart-crc-nd/run.sh" "$trial" "$ref" "$base" "$keys" \
        "$PWD/out/replay-$trial" || exit 1
done
```

Pour relire les images d’origine, les [contrôles](../check.py) comparent les empreintes, les contraintes, les inventaires de traversées et les alertes avec les rapports revus. Une nouvelle image nécessite sa propre revue.

```bash
study="$PWD/docs/reports/slices-20261231"
work="$PWD/out/three.CQkbk3TH"
for trial in uart fcs icmp6; do
    (cd "$work/$trial" && sha256sum -c "$study/uart-crc-nd/$trial/input.sha256") || exit 1
    python3 "$study/check.py" "uart-crc-nd/$trial" "$work/$trial/region" || exit 1
done
python3 "$study/uart-crc-nd/packing.py" "$PWD/out/density.iXw9okNX/region" \
    "$work/uart/region" "$work/fcs/region" "$work/icmp6/region"
```
