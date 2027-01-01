# Densité des registres des files sur `net_auto`

**31 décembre 2026 · Garder le placement libre des files sur `net_auto`.** Les deux essais réduisent la surface locale des cinq banques de tête. Le reste du circuit occupe davantage de slices et aucune variante ne passe les contrôles physiques. La référence reste à **12 884 slices sur 15 850 (81,29 %)**, à 204 slices de l’objectif de 80 %. Aucun changement du RTL ni de la carte.

| [Placement](comparison.csv) | Slices | Écart | LUT | FF | Setup | Hold | Décision |
|---|---:|---:|---:|---:|---:|---:|---|
| `net_auto` | 12 884 | 0 | 33 381 | 41 549 | +1,559 ns | +14 ps | Référence |
| `chan4` | 13 268 | +384 | 33 335 | 41 565 | −3,112 ns | +14 ps | Échec de setup |
| `chan8` | 13 387 | +503 | 33 348 | 41 555 | Inexploitable | Inexploitable | Routage incomplet |

Les trois placements utilisent 54 BRAM36 et cinq DSP. Les deux variantes sont mesurées sur le checkpoint de placement et routage conservé avant les contrôles finaux. Aucun bitstream candidat n’a été produit.

## Pourquoi le compactage local augmente la surface

| [Sites occupés](banks.csv) | `net_auto` | `chan4` | `chan8` |
|---|---:|---:|---:|
| Uniquement les 1 861 FF ciblés | 78 | 208 | 233 |
| FF ciblés avec d’autres cellules | 534 | 160 | 8 |
| Sans les FF ciblés | 12 272 | 12 900 | 13 146 |
| **Total des deux premières lignes** | **612** | **368** | **241** |
| Ensemble des sites avec au moins un FF de file, toutes files confondues | 4 593 | 4 759 | 4 663 |

Les 465 groupes de quatre et les 231 groupes de huit ont tous été vérifiés après placement et routage. Les cinq banques touchent respectivement 244 et 371 sites de moins. Les sites sans ces registres augmentent de 628 et 874. La perte de partage est particulièrement visible par huit, où 233 des 241 sites occupés par les banques ne contiennent aucune autre cellule.

À l’échelle du FPGA, la [densité moyenne](fill.csv) passe de 3,751 FF par site contenant des registres à 3,639 et 3,632. Les [groupes de commandes](controls.csv) passent de 808 à 850 et 832. Les 42 et 24 groupes supplémentaires apparaissent tous sur SYS. Ces écarts décrivent un placement par configuration.

## Limites physiques

- **Par quatre**, les [huit échecs de setup](chan4/failure.tsv) partent de `client/plo_reg[2]` et se terminent aux bits 210 à 217 de `smp_chan/head_reg` sur NET à 50 MHz. Le cumul des marges négatives est de −16,663 ns. Le pire chemin, vers le bit 216, traverse 24 niveaux logiques dont 21 CARRY4. Son délai de données atteint 22,621 ns, dont 9,648 ns de logique et 12,973 ns de routage. Le script s’arrête au contrôle du setup.
- **Par huit**, 68 426 des 68 427 connexions sont complètement routées. Les [erreurs RTSTAT-2 et RTSTAT-5](chan8/route-errors.txt) concernent la liaison allant d’une sortie CARRY4 du client au bit 213 de la même banque. Les valeurs affichées de +0,591 ns et +9 ps ne qualifient pas un routage incomplet. Vivado a bloqué la génération du bitstream. Une [tentative isolée de reroutage](repair.tcl) sur une copie en mémoire échoue avec Route 35-19. Le [script de rejeu](../replay.sh) vérifie désormais le nombre de connexions en erreur avant de lancer les contrôles finaux.

## Choix des banques

La [mesure précédente](../server/auto/channels.csv) comptait les 15 652 FF des canaux identifiés par la colonne `owner` de [l’export des sites](../sites.tcl). Certaines files internes y portent le nom de leur bloc parent. Un [second relevé](registers.tcl) cherche directement les registres sous chaque instance `*_chan` de `u_top/core`. Il retrouve les 15 652 emplacements physiques précédents et ajoute 2 985 FF, dont ceux de `sync/a_chan`.

| [Inventaire étendu des trois routages précédents](server-banks.csv) | FF des files | Slices avec ces FF | Dont un ou deux FF des files |
|---|---:|---:|---:|
| `net_auto` | 18 637 | 4 593 | 1 531 |
| `writes` | 18 637 | 4 951 | 1 959 |
| `shared` | 18 637 | 4 777 | 1 758 |

L’essai cible cinq banques de tête larges et dispersées. Sur la référence, elles occupent ensemble 612 sites, dont 78 exclusivement et 534 avec d’autres cellules. Les 265 sites portant seulement un ou deux de leurs FF peuvent aussi servir à d’autres registres et à des LUT.

| Banque `head_reg` | FF | Sites de référence | FF de la banque par site | Groupes de 4 | Groupes de 8 |
|---|---:|---:|---:|---:|---:|
| `smp_chan` | 364 | 130 | 2,80 | 91 | 45 |
| `sync/a_chan` | 364 | 140 | 2,60 | 91 | 45 |
| `u6m_chan` | 352 | 112 | 3,14 | 88 | 44 |
| `sync/engine/st_chan` | 425 | 125 | 3,40 | 106 | 53 |
| `sync/engine/ss_chan` | 356 | 105 | 3,39 | 89 | 44 |

## Méthode

Les trois configurations partent du [même checkpoint de synthèse](../selection/input.sha256) avec accumulateur partagé. Le RTL, la profondeur des files et les contraintes temporelles restent identiques. Les deux essais reprennent [`net_auto`](../packing/README.md) et les directives `ExploreArea`, `AltSpreadLogic_high` et `phys_opt_design -directive Explore`. Les horloges fonctionnent à 100/50/25 MHz avec 50 ps d’incertitude de hold.

Après `opt_design`, le [script Tcl](group.tcl) vérifie que chaque banque a une horloge, une validation et une remise à zéro communes. Il exclut tout registre marqué `ASYNC_REG` ou déjà fixé. Il regroupe les bits par ordre croissant d’indice dans une même slice par macro, sans imposer de site absolu. Les groupes incomplets restent libres, soit un FF pour `chan4` et 13 pour `chan8`.

Le [contrôle de placement](measure.py) relit les coordonnées physiques depuis les checkpoints routés, les rapproche des inventaires de sites et vérifie chaque groupe. Dans les tableaux, `selected` compte une seule fois les sites des cinq banques et `all_channel_ff` ceux de toutes les files. Les trois colonnes `exclusive`, `shared` et `outside` forment une partition des slices occupées pour chaque ligne. Les sites mixtes contiennent au moins une cellule supplémentaire, y compris les LUT du même bloc.

## Rejeu local

Depuis la racine du dépôt, définir `DCP` et `NET_AUTO` avec les chemins absolus du checkpoint de synthèse et du dossier de référence nommé `net_auto`. Chaque placement doit être rejeté avec le motif attendu avant de passer au diagnostic.

```bash
set -eu
sl="$PWD/docs/reports/slices-20261231"
p="$sl/channel-place"
work=$(mktemp -d "$PWD/out/channel-place.XXXXXXXX")
for name in chan4 chan8; do
    if bash "$sl/packing/run.sh" "$DCP" "$work" "$name"; then
        echo "Résultat différent à examiner pour $name" >&2
        exit 1
    fi
done
bash "$p/diagnose.sh" "$NET_AUTO" "$work"
python3 "$p/review.py" "$NET_AUTO" "$work/chan4" "$work/chan8"
python3 "$p/measure.py" "$work" "$NET_AUTO" "$work/chan4" "$work/chan8"
```

Pour les dossiers d’origine, `bash "$sl/packing/compare.sh" "$NET_AUTO" "$work" "$work/tables" channels` vérifie également les empreintes des trois checkpoints, les directives et les réglages des resets. Il distingue les deux rejets du contrôle final de la référence. Un nouveau checkpoint exige une revue de sa propre empreinte.

Pour l’inventaire historique, extraire aussi `writes/registers.tsv` et `shared/registers.tsv` avec le même script Tcl sur les deux [routages du serveur](../server/auto/README.md), puis appeler `measure.py` avec le répertoire des extractions suivi des trois dossiers de routage.
