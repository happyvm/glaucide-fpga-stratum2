# S02 — Annulation locale sur le MAC MII TX

Le [banc formel](run.py) compare le MAC MII TX scindé à une instance du même module dont `mute` est fixé à zéro. Un second passage remplace la référence par le [MAC v4](../../tx-launch-20261230/mac/README.md). Les deux modèles reçoivent les mêmes données, les mêmes indications de validité et les mêmes resets. La preuve ABC PDR laisse ces entrées et `mute` libres à chaque front TX. Le pilote extrait uniquement `arty_top_mii_tx` et expose des signaux internes en lecture seule.

## Fenêtre de coupure

Le [moniteur](compare.sv) compte les quartets sur les broches de la référence. Il ne consulte ni l’état interne du candidat ni son compteur de longueur pour déterminer le début et la fin de la fenêtre. Un décalage d’un front tient compte des mises à jour non bloquantes des sorties. L’âge est le nombre de quartets déjà lancés lorsque le MAC échantillonne `mute`.

| Âge | Effet du premier `mute` actif |
|---|---|
| 0 | Le premier quartet du préambule reste masqué. |
| 1 à 14 | Le préambule s’interrompt avant la fin du SFD. |
| 15 | Le quartet D reste masqué. La marque interne du SFD progresse. |
| 16 à 20 | La sortie s’interrompt après le SFD, au plus tard après les deux premiers octets du corps. |
| À partir de 21 | La trame en cours garde ses quartets intacts. Un niveau toujours actif au prochain démarrage masque la trame suivante. |

**La coupure ne peut pas retirer des quartets déjà émis.** Le cas 20 laisse sortir le préambule, le SFD et deux octets. Dès le front de coupure, `TX_EN` et `TXD` valent zéro jusqu’au terme du créneau, même si `mute` ne dure qu’un cycle. Au démarrage suivant, la valeur courante de `mute` décide seule du masquage.

## Vérifications

Le comparateur exige l’égalité cycle par cycle des états, compteurs, octet courant, indicateurs, décisions de début et de fin, `frames_ready`, `underrun`, `sfd` et `o_sfd`. Le candidat conserve les acquittements et la durée du créneau, y compris les intervalles intertrames. Seules les sorties physiques peuvent différer pendant le suffixe masqué. Un reset TX synchrone efface les sorties, la marque et le verrou de masquage. L’équivalence interdit un délai de reprise supplémentaire après une annulation. Les [témoins dirigés](witness.sv) atteignent notamment la reprise normale et celle après reset. Ils utilisent des trames courtes pour atteindre les fins, l’abandon et le redémarrage en moins de 108 cycles.

| Référence | Assertions ABC PDR | Couverture Z3 |
|---|---:|---:|
| Même MAC v5, `mute = 0` | 32/32 | 20/20 |
| MAC v4 scindé | 32/32 | 20/20 |

Chacun des deux passages vérifie les 17 assertions du candidat et les 15 du moniteur, puis atteint les 6 objectifs du candidat et les 14 du moniteur. Les neuf mutations produisent chacune un contre-exemple et une trace VCD entre les pas 25 et 66.

Les six profils v5 et v6, compact, complet et sans clés, contiennent exactement les mêmes octets pour `arty_top_mii_tx`. La preuve du MAC reste donc applicable à la v6. Son nouveau détecteur d’arrêt et la temporisation de reprise se trouvent hors de ce module. Le SHA-256 du module extrait, saut de ligne final inclus, est `6acc885618af6fbc54bc0a51d8f81ba444ad17ca76fdf1ce36935606a0a3449b`. La référence v4 a pour empreinte `8c0b7dfc5af109c4e41808e4449afaefaa382c0b33752451d819b6b6d51834a4`.

La [recette SBY](mute.sby) conserve les assertions du RTL du candidat. La référence est lue sans les macros formelles. Le pilote vérifie le nombre de propriétés dans RTLIL puis dans l’en-tête AIGER et la présence de chaque trace de couverture. Les [contrôles négatifs](mutate.py) s’appliquent séparément à la copie du candidat. Ils retirent la coupure au démarrage, raccourcissent la fenêtre, l’étendent à la fin de trame, autorisent une reprise au milieu, bloquent la trame suivante, exposent des bits sur `TXD`, suppriment la marque interne, bloquent la consommation des octets ou ignorent un reset.

Le [générateur de trames](pins.py) et le [moniteur Icarus](pins.sv) contrôlent [286 scénarios](pins.csv) sur 299 232 fronts TX. Chaque scénario présente trois trames Ethernet synthétiques avec FCS. Le MAC réserve un intervalle de 24 cycles entre les créneaux. La première mesure 64, 134 ou 1 518 octets, puis viennent 94 et 64 octets. Pour la première longueur, le banc balaie les 168 positions possibles d’une impulsion entre le début du préambule et la fin de l’intervalle. Pour les deux autres, il cible les limites. Pour chaque longueur, 32 autres essais maintiennent `mute` à partir des quatre derniers octets ou de l’intervalle jusqu’au début de la deuxième trame. Le banc exige une première fin intacte, une deuxième trame silencieuse et une troisième trame intacte.

La portée s’arrête au MAC. Le banc ne démontre ni l’arrivée de `mute` à temps depuis le magasin, ni la validité de l’horodatage NTP, ni le rejet par un PHY réel d’un préfixe tronqué. La marque `sfd` interne peut exister pendant un créneau muet. Elle ne suffit donc plus à compter les SFD physiques.

## Rejeu hors ligne

Depuis ce dossier, définir `top`, `full` et `plain` avec les trois profils scindés du candidat et `before` avec le compact v4. SBY 0.72, Yosys 0.66, ABC, Z3 4.13.3, Python et Icarus suffisent. Le premier passage peut être lancé avec le seul compact en omettant les deux options `--same`. Pour vérifier aussi les trois profils v6, répéter `--same` pour chaque fichier.

```sh
set -eu
work=$(mktemp -d)
python3 -B run.py "$top" "$work/current" --same "$full" --same "$plain"
python3 -B run.py "$top" "$work/history" --baseline "$before"
python3 -B mutate.py "$work/current"
python3 -B pins.py "$work/current" > "$work/pins.csv"
diff -u pins.csv "$work/pins.csv"
```
