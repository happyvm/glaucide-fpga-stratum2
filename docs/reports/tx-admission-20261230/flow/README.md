# S01 · Conservation des descripteurs de transmission

Sur le chemin split32 v7, **chaque requête UDP acceptée reste comptée jusqu’à son unique transfert vers IP**. Chaque requête IP acceptée transfère immédiatement un en-tête Ethernet. Les blocages peuvent durer arbitrairement. Un reset NET vide les obligations et les files au même front.

## Raccord aux crédits d’admission

Les événements de ce tableau valent un uniquement au front où `valid && ready`. Hors reset, la variation est l’occupation après le front moins celle d’avant.

| Étage | Occupation avant le front | Variation prouvée |
|---|---|---|
| [File TxHDL](fifo.svh) | `head_v + tail_v`, de 0 à 2 | entrée acceptée moins sortie acceptée |
| [UDP4 ou UDP6](udp.svh) | `st != 0 && st != 3`, de 0 à 1 | demande UDP acceptée moins descripteur IP transféré |
| [IPv4 ou IPv6](ip.svh) | Aucun descripteur retenu entre les deux ports | demande IP acceptée moins en-tête Ethernet transféré, toujours zéro |

Par famille, les cinq files `q`, `uq`, `ut*r`, `a*r`, `h1/2` et le registre de demande UDP justifient le plafond de **11** employé par le [moniteur d’occupation](../balance/watch.svh). Après émission du descripteur, le traitement du corps ne crée aucun crédit supplémentaire. Les [arbitres et le câblage](../credits/README.md) et la [composition des variations](../balance/compose.py) sont vérifiés séparément.

## Propriétés des automates

- [UDP4](../../../../rtl/src/udp4_tx32.rs#L74-L172) et [UDP6](../../../../rtl/src/udp6_tx32.rs#L80-L177) conservent les adresses et le descripteur en attente pendant la collecte. Après le dernier mot accepté, trois cycles de calcul précèdent le premier front disponible pour l’octroi IP. Le corps émis comprend huit octets UDP et au plus 128 octets conservés, soit au plus 34 transferts. Une erreur finale, une longueur incohérente ou un dépassement du tampon se traduit par une seule fin en erreur. Une nouvelle demande attend cette fin.
- [IPv4](../../../../rtl/src/ipv4_tx32.rs#L88-L178) et [IPv6](../../../../rtl/src/ipv6_tx32.rs#L70-L154) envoient respectivement cinq et dix mots d’en-tête IP. Deux indicateurs indépendants suivent la fin de sortie et la fin d’entrée. Une longueur invalide termine sur le dernier mot d’en-tête. Une troncature ou un dépassement termine sur le mot de données concerné. Dans les deux cas, la purge éventuelle attend `last` en entrée et ne peut ni réémettre une fin ni accepter une nouvelle demande.
- Les [files à deux places](../../../../rtl/hdl/arty_channel.v#L10-L35) conservent aussi l’ordre des données, y compris avec lecture et écriture simultanées ou après blocage à pleine capacité. Le rejeu teste les quatorze largeurs distinctes des canaux suivis sur les trois profils, dont les mots de 38 bits.

Les seules hypothèses de l’induction sont celles des modules produits sur `FrameWord32`. Le masque est contigu et non vide. Les mots partiels et les erreurs exigent `last`. UDP applique ces hypothèses aux mots acceptés, IP aux mots présentés valides. Une terminaison effective nécessite que l’entrée fournisse son dernier mot et que les sorties finissent par accepter les transferts. Ces preuves locales ne bornent pas l’attente en temps réel et ne vérifient ni les sommes de contrôle complètes ni les adaptateurs de métadonnées.

## Résultats et rejeu

[Le script](run.py) compare les définitions des modules entiers sur les profils compact, complet et sans signature, puis ajoute les observateurs sur des copies dans le répertoire de travail. [SBY](check.sby) v0.72, Yosys 0.66 et Z3 4.13.3 ont vérifié le cas initial et l’induction à profondeur 4.

| Modules | Assertions prouvées | Témoins atteints |
|---|---:|---:|
| UDP4 et UDP6 | 2 × 26 | 2 × 10 |
| IPv4 et IPv6 | 2 × 26 | 2 × 8 |
| Files | 14 × 7 | 14 × 3 |
| **Total** | **202** | **78** |

Les témoins libres ont une profondeur de 13 pas pour UDP, 16 pour IP et 6 pour les files. Le [banc UDP complémentaire](train.sv) recherche au pas 75 les terminaisons de 48, 68, 128 et 132 octets après blocage du descripteur puis du dernier mot. Le dernier cas confirme une longueur annoncée de 136 octets UDP et une fin en erreur. Ce banc s’applique uniquement à la couverture.

Huit mutations sont rejetées avec une trace de contre-exemple. Elles ciblent la perte ou la duplication du descripteur, l’oubli de l’erreur UDP, la libération avant purge et l’écrasement ou le débordement d’une file. Pour les seuls contrôles négatifs UDP et IP, le banc présente en continu une requête de longueur nulle, un mot final en erreur et des sorties disponibles.

Depuis la racine du dépôt, avec les outils dans le `PATH`, comparer aux [résultats enregistrés](results.txt).

```sh
d=docs/reports/tx-admission-20261230/flow
v=out/tx-admission-20261230/v7
w=out/tx-admission-20261230/flow
mkdir -p "$w"
python3 "$d/run.py" "$v/rtl/arty_top.v" "$w/check" \
  --same "$v/full/arty_top.v" --same "$v/plain/arty_top.v" \
  --mutations > "$w/results.txt" && diff -u "$d/results.txt" "$w/results.txt"
```
