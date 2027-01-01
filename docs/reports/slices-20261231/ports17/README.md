# O02 · Ports UDP sur 17 bits

**Décision du 31 décembre 2026.** Variante retirée du générateur et des bancs. Les deux ports de 16 bits sont conservés dans les cinq files. Les mesures suivantes sont archivées. Le compactage économise des FF et des LUT à l’échelle du circuit mais augmente les slices sur les deux placements testés. Sur seq, il dépasse de 71 slices le seuil indicatif de 13 472. La meilleure référence reste area à 13 316 slices (84,01 %).

| Directives | Ports | Slices | Écart | LUT | FF | WNS | WHS |
|---|---|---:|---:|---:|---:|---:|---:|
| area | 32 bits | 13 316 (84,01 %) | — | 33 504 | 41 759 | +1,195 ns | +13 ps |
| [area](area/metrics.csv) | 17 bits | 13 404 (84,57 %) | +88 | 33 435 | 41 602 | +0,955 ns | +9 ps |
| seq | 32 bits | 13 365 (84,32 %) | — | 34 169 | 41 744 | +1,688 ns | +8 ps |
| [seq](seq/metrics.csv) | 17 bits | 13 543 (85,44 %) | +178 | 34 060 | 41 645 | +1,380 ns | +8 ps |

Les quatre résultats utilisent 54 BRAM36 et 5 DSP. Les deux candidats routent respectivement 67 902 et 67 149 connexions sans erreur. Vivado classe les 3 360 traversées d’horloge de chaque candidat comme sûres. L’écart compare deux implémentations utilisant les mêmes directives. Il n’établit pas un coût fixe de la logique de codage pour tous les placements.

Les contrôles sur les huit horloges, les exceptions et les neuf chemins de hold passent. Sur [area](area/cdc.txt), l’inventaire des traversées est identique à la référence. Sur [seq](seq/cdc.txt), seule la liaison synchrone SYS vers NET gagne un chemin, de 1 655 à 1 656. Les contrôles retrouvent 12 avertissements DRC et 72 avertissements méthodologiques par placement. Parmi ces derniers, ULMTCS-1 signale 1 236 groupes de commande pour area et 1 285 pour seq, au-dessus de la recommandation de 7,5 %. Les huit mesures min/max du compteur Gray vérifiées pour [area](area/gray.tsv) et [seq](seq/gray.tsv) conservent une marge positive.

Les contrôles finaux [area](area/signoff.txt) et [seq](seq/signoff.txt) passent aux deux coins de timing et sous les contraintes de stress des entrées et sorties. Les contrôles portent sur des images locales. Aucun bitstream n’a été chargé sur la carte.

## Périmètre du comparatif

L’essai sur le profil scindé conservait les deux cases, les signaux de disponibilité, les deux ports complets aux interfaces et le comportement à vide. Le bit de poids fort de la destination sélectionnait le port à stocker. Le [modèle de l’essai](../channels.md#archive-du-modèle-à-17-bits-pour-les-ports) couvrait les 81 920 couples.

| Files | Largeur initiale par case | Largeur avec l’option |
|---|---:|---:|
| n4m et c4m | 203 | 188 |
| n6m et c6m | 300 | 285 |
| cm | 301 | 286 |

Les références sont les placements [area](../area/metrics.csv) et [seq](../seq/metrics.csv) sur Arty A7-100T. Les deux variantes du candidat partent de la même nouvelle synthèse SFD. Hors des cinq blocs de file et de leur codage, les Verilog des profils en clair, mixte et SFD sont identiques à leurs références. Le profil mixte généré avec l’option correspond octet pour octet à celui fourni à la synthèse. Les [empreintes](input.sha256) permettent d’identifier les entrées. La cible, les quatre amonts, les 1 024 clés synthétiques du banc, le diagnostic SFD et les contraintes restent inchangés.

Vivado 2026.1 applique `ExploreArea` pour area et `ExploreSequentialArea` pour seq, puis `AltSpreadLogic_high` et `phys_opt_design -directive Explore`, avec SYS/NET/TX à 100/50/25 MHz et 50 ps d’incertitude hold. Le rapport de synthèse passe de 41 673 à 41 511 primitives FDCE, FDPE, FDRE et FDSE cumulées. Le bilan physique se lit après routage, réplication incluse.

## Utilisation des slices

Sur area, les cinq files passent de 1 948 à 1 798 FF et de 702 à 720 LUT. Les [registres de ports](tails.csv) occupent bien 34 FF par file au lieu de 64. Les sites occupés uniquement par ces cinq files passent de 369 à 354, ceux qu’elles partagent avec d’autres blocs de 168 à 188.

À l’échelle du circuit, 93 sites supplémentaires contiennent des LUT sans FF et 78 des FF sans LUT. Les sites combinant les deux diminuent de 90. Sept sites supplémentaires accueillent d’autres primitives sans LUT ni FF. Le total augmente de **88 slices**. Le [calcul par site](packing.py) vérifie les totaux de slices, LUT et FF du rapport Vivado avant de répartir les sites. Cette répartition décrit le placement observé. Elle ne permet pas d’attribuer tous les déplacements de logique aux multiplexeurs des ports.

Sur seq, les cinq files passent de 1 948 à 1 798 FF et de 714 à 733 LUT. Les [quatre décomptes](packing.csv) montrent aussi 93 sites de moins combinant LUT et FF sur ce placement. L’économie de registres est locale et reproductible sur ces deux essais. La perte de densité de placement suffit à écarter cette variante pour O02.

## Vérifications avant retrait

Le [rejeu complet O02](qualification/README.md) distingue les comparaisons Rust/Verilog, les preuves sur les profils générés et les deux échecs des bancs unitaires à entrées libres.

- **1 088 tests Rust réussis, aucun échec.** Le total comprend 1 087 tests ordinaires, dont 149 dans `top_split32`, et le test long `trim_500_ppm_over_one_second` exécuté séparément. La simulation Rust utilise les types complets. Les preuves et les simulations MII ci-dessous exercent directement la variante générée.

- Le [banc Yosys](../../../../tools/formal/arty_metadata.py) vérifie les 32 codecs et la classe de destination IPv6 sur les profils en clair, mixte et SFD. Les deux premiers passent aussi les contrôles des [producteurs](../../store-20261231/producers.py), de [réception](../../store-20261231/receive.py) et des [33 files](../../store-20261231/channels.py). Chaque profil rejette les 16 variantes volontairement incorrectes, dont la sélection du port selon la source. Le profil historique conserve son domaine de ports indépendants.
- La [preuve du canal](../../../../tools/formal/arty_channel.sh) compare les 32 largeurs du profil mixte à la référence TxHDL par induction, y compris 188, 285 et 286 bits.
- Le [banc MII](../../../../tools/mixed/check_arty_channels.py) retrouve les mêmes valeurs aux mêmes cycles pour 3 388 quartets, puis 1 104 quartets sur le scénario des quatre amonts simulés.
- Les [cinq scénarios mixtes](../channels.py) aux phases TX de 8 et 21 ns reproduisent les [compteurs](../channels.csv) et les dix journaux de la référence à l’octet près, soit 373 182 lignes au total. Ces observations complètent les preuves locales. Aucune mesure sur carte.

## Contrôles après retrait

Le générateur refuse désormais l’ancienne option. Les 21 tests de `top_gen` passent. Les profils serveur, natif, clair, mixte et métadonnées complètes reproduisent le [manifeste](../../retry-20261231/profiles.csv) et tous les fichiers de la référence locale à l’octet près.

Sur les profils clair et mixte, Yosys vérifie les 32 codecs avec ports indépendants. Les preuves des 33 files et de la réception passent. Les quatre tests du comparateur MII passent et les deux scénarios reproduisent 3 388 et 1 104 quartets aux cycles attendus. Les rapports existants d’area et de seq ont été revérifiés sans relancer Vivado. La campagne exhaustive ci-dessus précède ce retrait.

Les tableaux, empreintes et le [calcul de répartition](packing.py) sont conservés pour relire les anciens résultats. Le générateur actuel produit les profils à ports complets décrits dans le [guide](../../../user-guide.md).
