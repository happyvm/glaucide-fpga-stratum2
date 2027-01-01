# Réduction des slices sur Arty A7-100T

**Objectif de 80 % atteint en local.** La [comparaison des deux versions TX](tx-depth/density/README.md) donne **11 618 slices sur 15 850 (73,30 %)** avec `floor39` et les files actuelles. Le gain de 1 266 sites par rapport à `net_auto` vient du regroupement physique. Le placement occupe 91,83 % des 12 652 sites autorisés, avec +1,261 ns en setup et +15 ps en hold. La réservation plus souple `floor25` atteint déjà 78,23 %. Le lot 26 reste la référence de qualification.

**Meilleur placement sans réservation.** Sur la synthèse avec accumulateur partagé, les [sept premiers réglages](density/README.md) ont ramené la surface de 13 012 à 12 997 slices avec `region`. La [comparaison de quatre nouveaux placements](packing/README.md) donne **12 884 slices (81,29 %)** avec `net_auto`, soit 113 de moins que `region` et 940 de moins que le lot 26. Les [contrôles locaux](packing/net_auto/signoff.txt) passent avec +1,559 ns en setup et +14 ps en hold. Le nombre de groupes de commandes tombe à 808 et l’alerte ULMTCS-1 disparaît. Le lot 26 reste la référence de qualification.

Les [quatre essais face à `net_auto`](auto/README.md) confirment ce choix. Libérer la distribution du reset SYS, du maintien au démarrage ou des deux ajoute respectivement 39, 35 et 17 slices. Le nouvel essai des compteurs UART en LUTRAM ajoute 211 slices.

Le [regroupement des banques de tête de cinq files](channel-place/README.md) réduit les sites utilisés par leurs registres de 612 à 368 ou 241. Les autres sites augmentent de 628 et 874, pour un surcoût net de 384 et 503 slices. Le regroupement par quatre échoue en setup et celui par huit laisse une connexion partiellement routée. Les deux sont écartés.

La [spécialisation de douze files de descripteurs TX](tx-depth/README.md) supprime 1 287 FF et 896 LUT. Les registres restants occupent 276 sites supplémentaires. Avec 13 168 slices au total (+284), ce candidat est écarté pour la surface.

Les [compteurs UART, le CRC TX et les sommes ICMPv6](uart-crc-nd/README.md) ont été testés séparément sur `region`. La consommation augmente respectivement de 132, 291 et 347 slices. L’UART occupe 301 sites de moins localement, mais les parties du circuit sans UART en occupent 433 de plus. Le [nouvel essai UART sur `force128`](uart-crc-nd/force128/README.md) ajoute encore 54 slices par rapport au même candidat sur `region`. Les trois versions d’origine sont conservées.

Les [deux essais en mémoire sur les files IPv6](memory/README.md) gardent les deux entrées par file. À directives `region` identiques, la LUTRAM ajoute 548 slices et la BRAM 437. Les deux passent l’équivalence cycle par cycle. Sur `net_auto`, [deux banques de registres alternées](banks/README.md) ajoutent 44 slices au circuit complet. Les files actuelles à tête fixe restent le meilleur choix pour la surface.

Les [files de données et de suivi TX](data-fifo/README.md) restent en mémoire distribuée. Sur `region`, le passage en BRAM des confirmations TX économise 215 LUT et 162 FF sur l’ensemble du circuit, mais ajoute 452 slices. Celui des tampons UDPv4 et UDPv6 ajoute 502 slices et dépasse le seuil de 85 % de 27 slices. Les deux routages tiennent le timing.

L’[accumulation directe des carrés dans le filtre](filter/README.md) retire 80 FF et 20 CARRY4 au filtre. Le routage `region` du circuit complet atteint 13 177 slices (+180). Le filtre actuel est conservé. La [gigue sur 35 bits dans le sélecteur](jitter/README.md) retire 116 FF au sélecteur. Le circuit complet occupe 13 433 slices (+436). On conserve les quatre mesures sur 64 bits.

**Résultat avec évolution du RTL.** La [sélection NTP à accumulateur partagé](selection/README.md) ramène le profil SFD avec les directives area à **13 012 slices (82,09 %)**. Le gain total face au lot 26 atteint 812 slices, dont 304 liées à cette nouvelle implémentation. La réserve physique atteint 2 838 slices. La comparaison des cinq placements ci-dessous conserve la synthèse initiale pour isoler l’effet des directives.

Les [deux partages de registres suivants](selection/pair/README.md) ont été routés séparément sur area. Ils augmentent l’occupation de 201 et 228 slices. La marge de 460 slices avant 85 % reste celle de l’accumulateur partagé seul.

Les [deux essais indépendants sur le serveur NTP](server/README.md) économisent 843 et 907 LUT sur `area`. Leur routage augmente l’occupation de 282 et 350 slices. Les [mêmes synthèses routées sur `net_auto`](server/auto/README.md) ajoutent 323 et 423 slices par rapport aux 12 884 de la référence. Le serveur initial est conservé.

**Premier résultat.** Sur le même profil SFD, `ExploreArea` avec `AltSpreadLogic_high` libère 508 slices et 854 LUT. Ce résultat porte la réserve physique de 2 026 à 2 534 slices. La marge de hold reste positive avec 50 ps d’incertitude, mais baisse de 16 à 13 ps. Les directives de référence restent disponibles.

## Comparaison après routage

| Variante | Slices | Occupation | Slices libérées | LUT | FF | Setup | Hold | Groupes de commandes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [Lot 26](../retry-20261231/metrics.csv) | 13 824 | 87,22 % | 0 | 34 358 | 41 765 | +1,154 ns | +16 ps | 1 130 |
| [high](high/metrics.csv) | 13 619 | 85,92 % | 205 | 34 377 | 41 797 | +1,417 ns | +9 ps | 1 263 |
| [area](area/metrics.csv) | **13 316** | **84,01 %** | **508** | 33 504 | 41 759 | +1,195 ns | +13 ps | 1 243 |
| [seq](seq/metrics.csv) | 13 365 | 84,32 % | 459 | 34 169 | 41 744 | +1,688 ns | +8 ps | 1 225 |
| [compact](compact/metrics.csv) | 14 000 | 88,33 % | −176 | 33 512 | 41 755 | +1,158 ns | +7 ps | 1 144 |
| [medium](medium/metrics.csv) | 13 505 | 85,21 % | 319 | 33 484 | 41 759 | +1,149 ns | +7 ps | 1 144 |

Toutes les variantes conservent 54 BRAM36 et 5 DSP. **La variante area reste la plus économe en slices.** Cette variante améliore la réserve physique de 25,1 % par rapport au lot 26. Elle utilise 49 slices de moins que seq et conserve 5 ps de marge de hold en plus. La variante compact évite l’alerte ULMTCS-1 mais consomme 684 slices de plus que area pour seulement huit LUT d’écart. La projection de surface à partir du nombre de LUT seul serait ici trompeuse.

Le lot 26 reste la référence de qualification. Les [mesures de area](area/signoff.txt) portent sur une nouvelle image locale issue de la même synthèse. Le changement de placement modifie le bitstream. Cette étude ne fournit ni preuve formelle d’équivalence entre netlists routées, ni validation sur carte. Le choix de area sert à poursuivre le travail de surface avec la réserve ULMTCS-1 documentée.

## Medium face à area

**Conserver area pour réduire les slices.** Avec `ExploreArea`, passer de `AltSpreadLogic_high` à `AltSpreadLogic_medium` économise 20 LUT et ajoute 189 slices. La réserve physique tombe de 2 534 à 2 345 slices. Medium dépasse de 33 slices le seuil indicatif de 85 % alors qu’area laisse 156 slices de marge. Le budget O03 reste inchangé.

Les [contrôles locaux de medium](medium/signoff.txt) passent aux coins lent et rapide et avec les délais MII resserrés de 1 ns. Les marges de setup et de hold diminuent respectivement de 46 ps et 6 ps. Vivado classe les [3 359 traversées](medium/cdc.txt) comme sûres. Les deux placements ont 12 avertissements DRC.

Le [rapport sur les commandes](controls.csv) donne 1 144 groupes sur medium contre 1 243 sur area. La réplication physique en ajoute 593 au lieu de 693, le minimum augmente de 431 à 432 et la réplication en synthèse reste à 119. Avec 7,22 % de groupes rapportés aux 15 850 slices, medium évite l’alerte ULMTCS-1. Les 71 autres avertissements de méthodologie restent présents.

Le [relevé des sites](sites.tcl) permet de compter les slices distinctes selon les positions occupées. Sur medium, moins de slices accueillent à la fois des LUT et des registres. Les quatre catégories ci-dessous couvrent tous les sites occupés, y compris ceux qui contiennent d’autres primitives.

| Positions occupées | area | medium | Écart |
|---|---:|---:|---:|
| LUT et FF | 8 725 | 8 572 | −153 |
| FF sans LUT | 2 914 | 3 074 | +160 |
| LUT sans FF | 1 608 | 1 771 | +163 |
| Ni LUT ni FF | 69 | 88 | +19 |
| **Total** | **13 316** | **13 505** | **+189** |

## Périmètre des comparaisons

Le 31 décembre 2026, sur `opt/limiter-timing` à `5af99c3`, la référence SFD du [lot 26](../store-20261231/README.md) laisse 2 026 slices libres sur 15 850. L’objectif prioritaire est de libérer des slices sur le circuit complet, en conservant les quatre amonts, le profil mixte, les clés de banc, la télémétrie et les interfaces existantes. L’occupation est celle du placement routé. Elle ne se déduit pas de la seule somme des LUT.

Les cinq variantes repartent du [même checkpoint après synthèse](input.sha256) avec Vivado 2026.1 sur `xc7a100tcsg324-1`. Elles gardent les horloges SYS/NET/TX à 100/50/25 MHz, l’incertitude de hold de 50 ps, `phys_opt_design -directive Explore` et le routage standard. Le placement et le routage utilisent deux fils Vivado. Aucun changement de RTL, de TxHDL, de configuration réseau ni de carte. Le chargement sur carte est indépendant de cette campagne.

| Variante | Optimisation logique | Placement | Question |
|---|---|---|---|
| Référence du lot 26 | Défaut | Défaut | Quelle est la marge disponible sur le candidat déjà qualifié ? |
| high | Défaut | AltSpreadLogic_high | Que gagne le changement de placement après réouverture du checkpoint ? |
| area | ExploreArea | AltSpreadLogic_high | La réduction du nombre de LUT libère-t-elle aussi des slices ? |
| medium | ExploreArea | AltSpreadLogic_medium | Comment évoluent la surface et les groupes de commandes par rapport à area ? |
| seq | ExploreSequentialArea | AltSpreadLogic_high | Quel est l’effet de la réduction des registres et de leur logique associée ? |
| compact | ExploreArea | Défaut | Le placement standard réduit-il le nombre de combinaisons de commandes ? |

Le lot 26 venait de la synthèse en mémoire. Les comparaisons entre high, area et seq isolent la directive d’optimisation, celles entre area, medium et compact la directive de placement. Vivado indique la même somme de contrôle `1479cbddb` en fin d’optimisation logique pour area et medium. Un nouveau placement peut modifier le résultat même avec un nombre de cellules voisin. Le gain est mesuré sur ce profil et cette version de Vivado.

## Contrôles communs

Les chiffres proviennent du [comparatif des rapports routés](comparison.csv). Le [lecteur du lot 21](../t3-path-20261231/measure.py) exige la fin du routage sans erreur, des marges non négatives, zéro extrémité interne sans contrainte et treize couples d’horloges avec toutes leurs traversées classées sûres. Il examine les 64 destinations de T3, les 195 bits de métadonnées et les onze bus Gray. Le [contrôle des coins](../local-20261231/signoff.py) couvre les modèles lent et rapide, les onze ports MII, les cinq DSP et un resserrement de 1 ns sur les délais externes.

Les [contrôles de timing](../qualification-20261231/timing.py) conservent leurs références historiques par défaut. Pour ces nouvelles images, le [vérificateur](check.py) compare le DCP et l’image locale aux empreintes publiées, les sites et les délais des quatre paires Gray aux mesures du placement concerné, et les traversées à l’inventaire par couple d’horloges. Les alertes additionnelles restent visibles. Le nombre de chemins synchrones SYS vers NET varie après optimisation. Sur les treize couples, seul le nombre de traversées synchrones de SYS vers NET change, de 1 665 à 1 657 sur high et compact, 1 656 sur area et 1 655 sur seq et medium. Les points asynchrones et leur inventaire sont contrôlés séparément.

### Alerte de placement ULMTCS-1

Une combinaison d’horloge, d’activation et de remise à zéro forme un groupe de commandes des registres. Vivado recommande une réduction au-delà de 7,5 % sur cette cible. Les trois variantes utilisant `AltSpreadLogic_high` dépassent cette recommandation. Le contrôle historique les rejette. Leur contrôle spécifique exige une seule alerte ULMTCS-1 et rapproche le nombre annoncé du rapport d’utilisation et de la valeur revue pour chaque variante. Une alerte différente ou un nombre inattendu échoue. Cette réserve de placement ne constitue pas un échec de timing.

Le [relevé Vivado](controls.tcl) et sa [synthèse par placement](controls.csv) attribuent 578 groupes à la réplication physique sur la référence et 693 sur area. Dans ce dernier cas, le minimum avant réplication passe de 433 à 431 et la synthèse ajoute toujours 119 groupes. La hausse nette de 113 vient donc du placement. Le nombre de positions libres de registres dans les slices qui en contiennent déjà passe de 3 683 à 4 289. Ces emplacements ne sont pas tous interchangeables.

## Mesure par bloc

Le [relevé des sites](sites.tcl) prend chaque primitive placée dans une slice et conserve le site, la position interne et le nom du bloc. Le [calcul](occupancy.py) rapproche trois totaux du rapport Vivado avant d’émettre les tableaux. Les deux sorties 5 et 6 d’une même LUT se partagent une position physique. Les huit registres possibles sont comptés individuellement.

Dans les tableaux [par groupe](base-sites.csv) et [par unité](base-units.csv), `touch` inclut les sites partagés et ne s’additionne pas. `exclusive` compte les sites propres à un groupe. Les colonnes `lut`, `ff`, `no_lut` et `no_ff` portent uniquement sur ces sites exclusifs. `shared_weighted_total` répartit chaque site à parts égales entre les groupes qui y figurent. C’est une convention d’attribution et la somme retrouve l’occupation totale à l’arrondi près. Supprimer un bloc ne garantirait pas de récupérer cette surface.

Les canaux dont le nom finit en `_chan` occupent 2 936 slices exclusives au départ, dont 1 134 sans LUT. Les blocs internes des unités qui ne sont pas distingués par le relevé restent rattachés à leur parent. Les unités regroupées sous `other` comprennent aussi le sommet. Un site sans LUT peut héberger des registres indispensables au débit et au timing.

Sur [area](area/sites.csv), les canaux occupent 2 604 sites exclusifs dont 933 sans LUT. Les quatre canaux IPv6 u6m, open6m, n6m et s6m totalisent 422 sites exclusifs et environ 617 sites après répartition des sites partagés dans le [détail par unité](area/units.csv). Le canal de statistiques sync/st_chan représente environ 227 sites avec la même convention.

L’[analyse O02](channels.md) détaille les 165 sites occupés uniquement par les données des deuxièmes cases IPv6 et montre pourquoi conserver les deux entrées de statistiques. Le [compactage des ports UDP](ports17/README.md) a bien économisé les 150 FF prévus dans les cinq files. Il augmente pourtant l’occupation de 88 slices sur area et de 178 sur seq. La variante a été retirée. Les budgets restent calculés avec les ports complets. Le [rejeu avec pauses et fins anticipées](open6m/README.md) montre que les quatre files IPv6 utilisent leur seconde entrée. Conserver les deux cases.

## Télémétrie UART

L’[essai de lecture indexée](uart/README.md) conserve les 77 mots et la cadence série. Les 415 LUT économisées dans ce bloc s’accompagnent de 27 slices exclusives supplémentaires pour l’UART et de 264 slices supplémentaires au total. Conserver le registre à décalage d’origine sur area.

## Budget indicatif O03

À 85 % de 15 850, le dernier entier admissible est **13 472 slices**. Le lot 26 dépassait cette cible de 352 slices. Avec l’accumulateur partagé, la marge atteint **588 slices** sur `net_auto`, 475 sur `region` et 460 sur area. Parmi les [huit premiers routages](density/comparison.csv), les [quatre essais face à `region`](packing/comparison.csv) et les [trois nouveaux réglages de reset](auto/comparison.csv) de cette synthèse, la marge minimale est de 157 slices avec `region_merge`. Une nouvelle intégration peut modifier le regroupement de toute la logique.

- **ADM01 et ADM02.** Réserver en priorité cette enveloppe commune aux interfaces de configuration et de démarrage qui devront réellement être dans le FPGA. Mesurer leur coût séparément, puis ensemble.
- **ADM03.** Réutiliser la télémétrie existante. Aucune économie par suppression du diagnostic SFD n’est comptée.
- **ADM04.** Budgéter zéro slice additionnelle si l’export reste externe. L’architecture d’administration reste à décider. Le projet ne dispose pas encore du coût routé de l’ensemble ADM01 à ADM04.

## Plan de travail

1. **Placement et optimisation logique.** Comparer chaque résultat au lot 26, retenir le meilleur compromis en slices avec un routage complet et des marges positives. Conserver les directives dans un profil de rejeu local indépendant. Ne pas substituer automatiquement ce placement à la référence pour d’autres RTL.
2. **Métadonnées IPv6.** [Analyse effectuée](channels.md) sur u6m, open6m, n6m et s6m. Le prochain changement de profondeur éventuel doit préserver la disponibilité du producteur, le traitement des pauses et la correspondance des mots de données avec leurs métadonnées. Garder les adresses nécessaires à la réponse et à la citation ICMPv6, T2 et sa génération.
3. **Filtre et sélection.** [Conserver les deux entrées](channels.md) pour la transmission de PeerStat. Le banc isolé a utilisé la seconde entrée à deux reprises. Les bits de dispersion constants sont déjà éliminés après synthèse.
4. **Décision sur chaque évolution.** Comparer au même profil avec les mêmes directives. Une baisse des LUT seule ne suffit pas. Pour une évolution RTL, contrôler les sorties et les cycles par simulation ou preuve, rejouer la qualification locale sur les profils concernés et refaire le routage complet avant de retenir un gain. Renoncer à une variante si le comportement ou le timing régresse au-delà des contraintes du projet.

## Rejeu local

Le checkpoint de départ vient du répertoire `route` du lot 26. Les empreintes de [l’entrée](input.sha256) sont relatives à `out/store-9cac43f/build`. Conserver les DCP, rapports bruts, fichiers Verilog générés et bitstreams localement. Un checkpoint régénéré peut avoir un autre identifiant même à sources identiques.

Depuis la racine du dépôt, ces commandes comparent les deux placements à partir du même checkpoint. Les répertoires de destination doivent être neufs. Les noms de variantes de cette première étude sont `high`, `area`, `medium`, `seq` et `compact`. Les profils de distribution des resets ont leur [propre procédure de rejeu](density/README.md#rejeu-local).

```bash
study=docs/reports/slices-20261231
reference=$PWD/out/store-9cac43f/build
(cd "$reference" && sha256sum -c "$OLDPWD/$study/input.sha256")
mkdir -p out/replay-slices
bash "$study/replay.sh" "$reference/route/post_synth.dcp" out/replay-slices/area area
bash "$study/replay.sh" "$reference/route/post_synth.dcp" out/replay-slices/medium medium
python3 "$study/compare.py" "$reference" out/replay-slices/area out/replay-slices/medium
```

[Le script](replay.sh) utilise le [routage local](route.tcl), puis les [rapports sur le DCP routé](audit.sh). La première exécution de high a utilisé le [script du lot 21](../t3-path-20261231/placement.tcl) avec les mêmes directives. Les autres variantes utilisent le script de cette étude. Les rapports de diagnostic qui ajoutent des contraintes en mémoire sont produits après sauvegarde du DCP. L’image locale est produite avant le resserrement expérimental des délais MII.

Les commandes `python3 check.py area DOSSIER_AREA` et `python3 check.py medium DOSSIER_MEDIUM`, depuis ce répertoire, vérifient les **artefacts originaux** à partir des empreintes d’[area](area/images.sha256) et de [medium](medium/images.sha256). Elles refusent une autre image, y compris si seul son horodatage de génération diffère. Pour un nouveau routage, consulter ses propres métriques et examiner toute différence avant de l’adopter. `python3 test_review.py DOSSIER_AREA` contrôle également le partage des sites, les écarts de l’inventaire d’alertes et le rejet d’une référence Gray provenant d’un autre placement.
