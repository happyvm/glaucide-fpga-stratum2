# O02 · Files IPv6 en mémoire distribuée ou en BRAM

**Conserver les files à deux entrées en registres.** Le 31 décembre 2026, sur Arty A7-100T, le remplacement simultané de `u6m`, `open6m`, `n6m` et `s6m` ajoute **548 slices en LUTRAM** et **437 en BRAM**. Le [placement de référence](../density/README.md) reste à 12 997 slices (82,00 %). Les variantes restent cantonnées au banc de mesure. Le lot 26 demeure la référence de qualification.

## Circuit complet après routage

| Mesure | [Registres](../density/region/metrics.csv) | [LUTRAM](distributed/metrics.csv) | [BRAM](block/metrics.csv) |
|---|---:|---:|---:|
| Slices | **12 997** | 13 545 | 13 434 |
| Écart en slices | 0 | +548 | +437 |
| Occupation | 82,00 % | 85,46 % | 84,76 % |
| Marge avant le plafond indicatif de 13 472 | 475 | −73 | 38 |
| LUT | 33 375 | 33 450 | 32 436 |
| FF | 41 622 | 39 218 | 38 984 |
| Équivalents BRAM36 | 54 | 54 | 88,5 |
| DSP | 5 | 5 | 5 |
| Groupes de commandes | 1 234 | 1 157 | 1 191 |
| Setup | +1,578 ns | +1,123 ns | +2,116 ns |
| Hold | +16 ps | +9 ps | +14 ps |

Les [trois mesures](comparison.csv) utilisent Vivado 2026.1 sur `xc7a100tcsg324-1` avec le diagnostic SFD, quatre amonts, 1 024 clés de banc, les compteurs et les ports UDP complets. Le [profil region](../density/reset.tcl) conserve le regroupement du reset réseau par région d’horloge sans cible numérique de fanout. Les [directives de routage](../route.tcl) restent `ExploreArea`, `AltSpreadLogic_high`, `phys_opt_design -directive Explore` et routage standard sur deux threads. Horloges à 100/50/25 MHz, incertitude de hold de 50 ps. Un routage par implémentation.

## Où passent les slices

| [Catégories de sites](packing.csv) | Registres | LUTRAM | BRAM |
|---|---:|---:|---:|
| Sites exclusifs des quatre files | 410 | 185 | 37 |
| Sites partagés avec le reste du circuit | 331 | 215 | 179 |
| Sites sans ces quatre files | 12 256 | 13 145 | 13 218 |
| **Total** | **12 997** | **13 545** | **13 434** |

Le [décompte physique](packing.py) attribue chaque site une seule fois. Avec la LUTRAM, les sites qui contiennent une partie des files diminuent de 341, ceux qui n’en contiennent aucune augmentent de 889. Avec la BRAM, les variations sont de −525 et +962. Cette décomposition décrit les placements observés. Elle ne permet pas d’attribuer tous les déplacements à un seul changement logique.

- **LUTRAM.** Vivado attribue aux quatre files 1 214 LUT dont 810 de mémoire, contre 1 107 LUT logiques sur la référence. Les FF locaux passent de 2 426 à 12. Sur le circuit complet, les sites contenant des LUT sans FF augmentent de 496.
- **BRAM.** Les quatre files occupent 486 LUT et 12 FF, avec 34 RAMB36E1 et une RAMB18E1 supplémentaires. Cette organisation mobilise de nombreux blocs en parallèle pour fournir les 1 209 bits, malgré la faible profondeur. Sur le circuit complet, les sites mixtes LUT et FF diminuent de 281, ceux avec seulement des LUT augmentent de 337, ceux avec seulement des FF de 313 et les autres de 68.

Les marges des chemins passant par les sorties des primitives des files restent positives sur [la référence](base-timing.csv), [la LUTRAM](distributed/timing.csv) et [la BRAM](block/timing.csv). Le [relevé détaillé](inspect.tcl) inclut les petites hiérarchies que le rapport standard omet en dessous de 40 primitives.

## Ce qui change

Les [quatre files de réception IPv6](../channels.md) représentent 1 209 bits par entrée sur le profil compact. La deuxième entrée de chacune est atteignable pendant une pause. Les deux essais gardent la profondeur, les champs des descripteurs et les horloges. Ils partent de la même [sélection à accumulateur partagé](../selection/README.md) et utilisent des synthèses distinctes. Le [script de préparation](prepare.py) remplace uniquement les types des quatre instances dans une copie du Verilog généré et ajoute un module. Il refuse toute largeur ou désignation inattendue. Aucune modification de TxHDL.

| File | Largeur (bits) | Rôle |
|---|---:|---|
| `u6m` | 352 | Descripteur IP avant le traitement des ports inaccessibles |
| `open6m` | 273 | Métadonnées avant validation UDP |
| `n6m` | 300 | Datagramme UDP validé avant démultiplexage |
| `s6m` | 284 | Requête remise au serveur NTP |

La référence conserve la tête et la seconde case dans deux banques de registres. Les variantes utilisent deux lignes de données et deux lignes initialisées à zéro pour les lectures à vide. Le pointeur de tête bascule seulement à la consommation, sauf remise à zéro. Une file pleine bloque l’entrée, y compris au cycle où la tête est consommée. Une file occupée par un seul élément peut lire et écrire au même cycle.

- En [mémoire distribuée](distributed.v), la lecture est combinatoire et l’écriture synchrone. Une écriture pendant le reset ne rend aucune donnée valide. Vivado annonce 203 primitives RAM32M en synthèse du top. Le nombre de LUT après optimisation se lit dans le rapport routé.
- En [mémoire bloc](block.v), la sortie synchrone du port de tête présente immédiatement la nouvelle valeur après une écriture (`WRITE_FIRST`). Quand la tête attend, son port reste désactivé et le second port peut écrire la deuxième ligne. Les deux ports ne réalisent jamais d’accès concurrents. Le premier essai avec remise à zéro directe du registre de sortie a été refusé par Vivado. La description mesurée lit une ligne à zéro au reset et à vide. Cela évite d’ajouter un cycle de lecture.

## Équivalence et régression

1. **Référence.** L’[induction du canal ordinaire](../../../../tools/formal/arty_channel.sh) passe face au modèle TxHDL aux 32 largeurs du profil mixte. Les [contrôles de structure](prove.py) vérifient que le profil clair, le mixte et le diagnostic SFD ne changent nulle part ailleurs dans le top. Le fichier du wrapper SFD est identique.
2. **Huit [preuves par induction](proof.csv).** SymbiYosys 0.72, Yosys 0.66 et Z3 comparent les deux implémentations au canal ordinaire extrait du Verilog SFD. Les entrées, la disponibilité, les données et le reset sont libres. Les assertions portent sur `tx_ready`, `rx_valid`, tous les bits de sortie même à vide, la seconde valeur à file pleine et les lignes réservées à zéro. La profondeur de travail est de cinq étapes. La base et le pas d’induction passent. Les 32 objectifs de couverture sont atteints, dont le reset à file pleine et le remplacement simultané de la tête. Les [quatre défauts injectés](negative.csv) sont tous détectés par la seule comparaison de la donnée de sortie.
3. **[Métadonnées complètes](metadata.csv).** Sur chaque variante et chaque profil, les [bancs](metadata.sh) vérifient les 32 codecs et la classe du préfixe IPv6, la séquence de données des [33 files](../../store-20261231/channels.py) dans leurs domaines de valeurs, 15 contrôles des producteurs et quatre de la réception. Treize témoins négatifs sont rejetés par configuration. Dans le tableau, `plain` désigne le profil clair, `input` le mixte et `rtl` le diagnostic SFD.
4. **[Banc MII](mii.py).** Pour chaque variante, 16 [scénarios](mii.csv) couvrent les deux profils, des phases TX de 8 et 21 ns, les pauses et les fins anticipées. Quatre copies passives du canal de référence comparent les sorties à chaque front NET. Les traces complètes concordent avec celles du circuit initial, soit 937 248 cycles NET et 135 848 quartets TX par variante. Les secondes cases reçoivent respectivement 4, 8, 2 et 26 écritures. La file `open6m` reste pleine jusqu’à 12 609 cycles.
5. **[Simulation après synthèse isolée](compare.sh).** Pour chacune des huit combinaisons largeur/mémoire, Icarus 13 simule la netlist fonctionnelle de Vivado avec les modèles UNISIM. Le [banc](compare.sv) compare les sorties avant et après le front, après la remise à zéro globale de la bibliothèque. Les 24 combinaisons de trois occupations et huit états de reset, offre et disponibilité sont observées. Les 8 192 cycles par combinaison largeur/mémoire passent, soit 65 536 au total.

La preuve porte sur les files RTL et leurs interfaces. Les simulations des primitives portent sur des synthèses isolées. Ces résultats ne constituent pas une preuve formelle du circuit routé complet. Les sources Rust sont inchangées pour les essais. La campagne Rust complète et les preuves sans lien avec les files n’ont pas été relancées. Aucun accès à la carte ni trafic réseau.

Les [dix relectures MII mixtes](mixed.sh) aux phases TX de 8 et 21 ns complètent les essais avec pauses. Les scénarios `spaced`, `short`, `mtu`, `queue` et `burst` reproduisent les [compteurs](../channels.csv) et les 373 182 lignes de journaux de la référence à l’octet près pour chaque variante.

## Contrôles physiques

Les [contrôles LUTRAM](distributed/signoff.txt) et [BRAM](block/signoff.txt) couvrent les coins lent et rapide et un resserrement de 1 ns des délais MII. L’inventaire CDC recense [3 367](distributed/cdc.txt) et [3 366](block/cdc.txt) traversées classées sûres. Les deux placements conservent les douze avertissements DRC attendus et les trois alertes PDRC-190 des resets. Vivado ne signale ULMTCS-1 sur aucun des deux routages.

Les rapports de méthodologie comptent respectivement 67 et 95 avertissements. La BRAM ajoute 28 avertissements SYNTH-6 sur les instances sans registre supplémentaire en sortie. Ils concernent dix blocs de `u6m`, un de `open6m`, neuf de `n6m` et huit de `s6m`. Le [contrôle](../../qualification-20261231/timing.py) vérifie les noms des 28 instances sur ce seul placement. Un [test de régression](test_memory_review.py) vérifie le rejet d’un remplacement d’instance à effectif constant et le rejet de cet inventaire en mode ordinaire.

## Rejeu local

Le [script de rejeu](run.sh) refait les deux synthèses, les routages, les bancs et les tableaux dans un répertoire neuf. Renseigner `base` avec le dossier de l’accumulateur partagé (sous-dossiers `after`, `plain`, `synth`) et `reference` avec le placement `region` de cette même synthèse. L’entrée est identifiée par les [empreintes de la sélection](../selection/input.sha256) et celles de [region](../density/region/images.sha256). Le script vérifie les empreintes des fichiers locaux historiques. Si une nouvelle synthèse produit une autre empreinte, examiner ses propres rapports.

Prévoir Vivado 2026.1 avec `XILINX_VIVADO` pointant sur le répertoire contenant `data/verilog/src/unisims`, Python avec les dépendances des bancs locaux, Icarus, SymbiYosys, Yosys et Z3. Depuis la racine du dépôt, adapter les chemins des deux références locales.

```bash
study="$PWD/docs/reports/slices-20261231"
base="$PWD/out/select-area.VT0xpFB5"
reference="$PWD/out/density.iXw9okNX/region"
bash "$study/memory/run.sh" "$base" "$reference" "$PWD/out/replay-memory"
```

La campagne initiale a exécuté les étapes indépendantes en parallèle. Le rejeu les enchaîne. Les [empreintes LUTRAM](distributed/input.sha256) et [BRAM](block/input.sha256) identifient les sources générées et les checkpoints de synthèse mesurés. Les sources générées avec clés de banc, les rapports bruts, les traces, les checkpoints et les bitstreams restent privés. Les [contrôles des images](../check.py) comparent les fichiers de cette campagne à leurs empreintes avec les commandes suivantes, où `work` désigne son répertoire local.

```bash
python3 "$study/check.py" memory/distributed "$work/distributed/region"
python3 "$study/check.py" memory/block "$work/block/region"
```
