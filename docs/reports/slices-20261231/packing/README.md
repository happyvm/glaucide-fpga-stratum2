# Densité et groupes de commandes des registres sur Arty A7-100T

**Meilleure surface mesurée avec `net_auto`.** Retirer le regroupement par région sur le seul reset réseau libère **113 slices** par rapport à `region`. La marge de setup recule de 19 ps et celle de hold de 2 ps. Le circuit conserve 2 966 slices libres, dont 588 avant le seuil de 85 %. Atteindre 80 % demanderait encore 204 slices.

La [comparaison avec les distributions SYS, démarrage et les compteurs UART en LUTRAM](../auto/README.md) confirme `net_auto` avec l’UART d’origine comme référence locale de surface.

## Résultats après routage

| [Profil](comparison.csv) | Slices | Écart à `region` | Occupation | LUT | FF | Groupes | Setup (ns) | Hold (ps) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [region](../density/region/metrics.csv) | 12 997 | 0 | 82,00 % | 33 375 | 41 622 | 1 234 | +1,578 | +16 |
| [region_merge](region_merge/metrics.csv) | 13 315 | +318 | 84,01 % | 33 363 | 41 610 | 1 158 | +1,297 | +12 |
| [region_nopsip](region_nopsip/metrics.csv) | 12 961 | −36 | 81,77 % | 34 210 | 41 528 | 756 | +1,586 | +2 |
| [region_both](region_both/metrics.csv) | 13 219 | +222 | 83,40 % | 34 230 | 41 511 | 702 | +1,996 | +10 |
| [net_auto](net_auto/metrics.csv) | **12 884** | **−113** | **81,29 %** | 33 381 | 41 549 | 808 | +1,559 | +14 |

Les cinq versions utilisent 54 BRAM36 et cinq DSP. Dans le CSV, `reference` désigne `region` et une valeur positive de `saved_slices` indique une économie.

## Ce qui explique le résultat

- **Fusion.** Vivado retire 17 cellules dans chacune des deux passes de fusion. À placement normal, la fusion réduit les groupes de 76 et ajoute 318 slices. Avec la synthèse physique désactivée pendant le placement, la fusion réduit les groupes de 54 et ajoute 258 slices. La combinaison des deux réglages donne le moins de groupes et la meilleure marge de setup.
- **Synthèse physique pendant le placement.** Sa désactivation seule retire 94 FF et ajoute 835 LUT. La phase de combinaison des LUT fait partie des optimisations désactivées. Le hold minimal de +2 ps se situe entre la mémoire de `time_network/cdc` sur SYS et le registre `c_chan/head[13]` sur NET au coin rapide. Cette solution offre 77 slices libres de moins que `net_auto`.
- **Répartition automatique du reset NET.** Le nombre de FF dans `u_reset` passe de 149 à 76, ce qui explique les 73 FF gagnés au total. Le [décompte des sites](controls.csv) donne 96 sites mixtes LUT et FF de moins, 99 sites avec FF seuls de moins, 78 sites avec LUT seules de plus et quatre autres sites de plus. Au total, les FF se répartissent sur 195 sites de moins et les sites sans FF augmentent de 82.

### Répartition des commandes

Les **426 groupes supprimés** entre `region` et `net_auto` correspondent exactement à la baisse sur NET (874 → 448). Les groupes qui emploient explicitement le reset réseau passent de 602 à 176. Les quatre autres horloges conservent leurs effectifs. Les groupes de moins de quatre charges passent de 219 à 58. Chaque site contenant des registres accueille en moyenne 3,751 FF contre 3,693. Le nombre de sites avec un seul FF recule de 2 094 à 1 793.

Vivado décompose les 1 234 groupes de départ en 447 groupes minimaux, 102 issus de la réplication en synthèse et 685 issus de la réplication physique. Dans `net_auto`, cette répartition devient 622, 102 et 84. On ne peut donc pas compter la baisse de 601 groupes attribués à la réplication physique comme une économie nette.

## Contrôles physiques

Les [contrôles finaux de net_auto](net_auto/signoff.txt) passent aux coins lent et rapide et avec les délais MII resserrés de 1 ns. Les 67 520 connexions sont routées. Les [3 289 traversées sûres](net_auto/cdc.txt) comprennent 1 586 chemins synchrones SYS vers NET, contre 1 657 sur `region`. Cette baisse de 71 chemins est le seul changement de l’inventaire CDC entre les deux profils.

| Reset réseau | Pilotes | Charges | Maximum par pilote | Setup (ns) | Hold (ps) |
|---|---:|---:|---:|---:|---:|
| [region](../density/region/resets.csv) | 72 | 10 701 | 757 | +5,394 | +71 |
| [region_merge](region_merge/resets.csv) | 69 | 10 701 | 559 | +6,593 | +49 |
| [region_nopsip](region_nopsip/resets.csv) | 1 | 10 701 | 10 701 | +3,382 | +352 |
| [region_both](region_both/resets.csv) | 1 | 10 701 | 10 701 | +4,518 | +459 |
| [net_auto](net_auto/resets.csv) | 1 | 10 701 | 10 701 | +5,244 | +305 |

**Point à surveiller.** Avec `net_auto`, un seul registre pilote les 10 701 charges du reset NET. Les marges propres à ce signal restent positives. Les 71 pilotes NET supprimés et les deux pilotes de maintien au démarrage en moins expliquent les 73 FF gagnés. Conserver `region` comme témoin et remesurer le fanout, le setup et le hold après chaque changement de logique. Les pilotes physiques du tableau incluent les sorties vers toutes les broches de charge. Seuls les signaux visibles dans la colonne Set/Reset de Vivado sont comptés dans les groupes de commandes.

Les quatre images passent les contrôles des huit horloges, des neuf chemins de hold, des exceptions, des coins lent et rapide et des délais MII resserrés de 1 ns. Les huit contrôles négatifs du vérificateur détectent les écarts injectés. Les 12 avertissements DRC restent présents. Les 67 ou 71 avertissements de méthodologie comprennent les mêmes 57 mémoires et trois PDRC-190 sur les resets. Les quatre PDRC-190 supplémentaires de `region_nopsip` et `net_auto` concernent les paires Gray sur sites adjacents. Sur `net_auto`, la marge de hold minimale des [quatre paires Gray](net_auto/gray.tsv) atteint +160 ps. Les [trois autres paires](net_auto/sync.tsv) sont chacune sur un même site. ULMTCS-1 disparaît dans les quatre essais.

## Expérience

Les cinq mesures utilisent le [checkpoint de synthèse](../selection/input.sha256) avec sélection partagée, quatre amonts, ports UDP complets et instrumentation SFD. Le [placement de référence](../density/README.md) a été relu et contrôlé. Les quatre nouveaux essais repartent chacun de la synthèse. Aucun placement incrémental. Vivado 2026.1 cible le `xc7a100tcsg324-1` avec deux threads par exécution, `ExploreArea`, `AltSpreadLogic_high`, `phys_opt_design -directive Explore` et le routage standard. Horloges à 100/50/25 MHz, incertitude de hold de 50 ps. Une mesure par configuration.

| Profil | Fusion après `ExploreArea` | Synthèse physique dans le placement | Reset NET demandé |
|---|---|---|---|
| `region` | Non | Activée | Par région |
| `region_merge` | Oui | Activée | Par région |
| `region_nopsip` | Non | Désactivée | Par région |
| `region_both` | Oui | Désactivée | Par région |
| `net_auto` | Non | Activée | Libre |

La [fusion](../route.tcl) ajoute `opt_design -control_set_merge`. L’option `place_design -no_psip` désactive la synthèse physique intégrée au placement. L’étape d’optimisation physique qui suit reste demandée dans les cinq cas. La combinaison des deux permet de mesurer si leurs gains se cumulent. Le [réglage libre](../density/reset.tcl) retire le regroupement `CLOCK_REGION` du reset NET, déjà sans limite numérique dans `region`. La configuration demandée sur SYS reste identique. Les relevés des pilotes montrent la distribution obtenue après routage.

Un groupe de commandes est défini par l’horloge, l’activation et le signal de mise à zéro ou à un. Le [décompte des groupes](controls.csv) vient de `report_control_sets`. Le nombre de groupes avec moins de quatre charges utilise le décompte BEL de Vivado. Pour mesurer la densité réelle des registres, le [calcul](fill.py) utilise les emplacements FF occupés et recoupe leur total avec `report_utilization`. Les [histogrammes](fill.csv) distinguent les sites contenant de un à huit FF. Un site avec LUT et FF ne compte qu’une fois dans le total.

## Rejeu local

Pendant la campagne, une modification du script en cours d’exécution a interrompu les trois premières commandes après le routage. Les contrôles ont repris directement sur les trois checkpoints terminés avec les mêmes commandes d’analyse, sans refaire les placements. Le quatrième essai a utilisé le script complet.

Depuis la racine du dépôt, utiliser le checkpoint et le dossier de référence de la campagne initiale. Le [script](run.sh) lance un profil dans un dossier neuf. Le [comparateur](compare.sh) contrôle la synthèse, les commandes Vivado et les rapports avant de construire les tableaux.

```bash
set -eu
root=$PWD
study="$root/docs/reports/slices-20261231"
input="$root/out/select-area.VT0xpFB5/synth/post_synth.dcp"
base="$root/out/density.iXw9okNX/region"
work=$(mktemp -d "$root/out/packing.XXXXXXXX")
for name in region_merge region_nopsip region_both net_auto; do
    bash "$study/packing/run.sh" "$input" "$work" "$name"
done
bash "$study/packing/compare.sh" "$base" "$work" "$work/tables"
python3 "$study/density/test_density.py"
```

Le [contrôle des images archivées](../check.py) vérifie les empreintes des fichiers locaux de cette campagne. Un rejeu peut produire de nouvelles empreintes qui exigent une revue séparée.

```bash
for name in region_merge region_nopsip region_both net_auto; do
    python3 docs/reports/slices-20261231/check.py "packing/$name" "out/packing.kgoCMiLs/$name"
done
```

Les sources Rust, le RTL, TxHDL et le profil de production restent inchangés. Les tests fonctionnels et preuves RTL antérieurs n’ont pas été relancés. Les vérifications physiques ne démontrent pas l’équivalence formelle des netlists routées. Les images et checkpoints restent privés. Aucune programmation de la carte ni mesure sur le réseau.
