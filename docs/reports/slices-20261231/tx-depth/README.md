# Une seule entrée pour les descripteurs TX

**Décision du 31 décembre 2026 · Garder les files actuelles.** Sur le placement `net_auto`, la spécialisation de douze files supprime **1 287 FF et 896 LUT** au total. Le circuit complet occupe pourtant **284 slices supplémentaires**. L’essai reste dans le rapport. Le [comparatif de densité](density/README.md) atteint ensuite **11 618 slices (73,30 %)** avec les files actuelles, contre 11 801 à une entrée sur le même placement contraint.

| [Vivado après routage](comparison.csv) | Référence | Une entrée | Écart |
|---|---:|---:|---:|
| Slices | 12 884 | 13 168 | +284 |
| Occupation | 81,29 % | 83,08 % | +1,79 point |
| LUT | 33 381 | 32 485 | −896 |
| FF | 41 549 | 40 262 | −1 287 |
| BRAM36 / DSP | 54 / 5 | 54 / 5 | 0 / 0 |
| Groupes de commandes | 808 | 789 | −19 |
| Setup | +1,559 ns | +1,059 ns | −0,500 ns |
| Hold | +14 ps | +9 ps | −5 ps |

## Simplification

Les métadonnées et le corps d’une trame avancent dans deux files distinctes. Sur les liaisons retenues, l’émetteur doit transmettre au moins trois mots de données avant de pouvoir proposer un nouveau descripteur. La file de données ne contient que deux mots. Pour que le troisième y entre, le récepteur doit donc avoir commencé à lire le corps, ce qui suppose qu’il a déjà pris le descripteur. Une pause prolonge l’attente dans la première case.

La [copie expérimentale](prepare.py) réutilise le [registre à une entrée](../../../../rtl/hdl/arty_event_channel.v) déjà présent dans le Verilog généré. Les producteurs, les arbitres, les files de données, les horloges et les ports restent inchangés.

| Descripteurs | Données associées | Trajet |
|---|---|---|
| `rm` | `rp` | Serveur vers routage de réponse |
| `q4`, `q6` | `y4`, `y6` | Routage vers arbitres UDP |
| `cq4`, `cq6` | `cy4`, `cy6` | Client vers arbitres UDP |
| `uq4`, `uq6` | `uy4`, `uy6` | Arbitres UDP vers émetteurs UDP |
| `ut4r`, `ut6r` | `ut4p`, `ut6p` | UDP vers arbitres IP |
| `h0`, `h1`, `h2` | `p0`, `p1`, `p2` | ARP, IPv4 et IPv6 vers arbitre Ethernet |

La contrainte sur les trois premiers mots est essentielle. Dans le [contrôle négatif](short.py), autoriser une réponse d’un mot suffit à produire une nouvelle écriture de `rm` alors que sa tête est occupée, dès l’étape 3. En réception, [`open6m`](../open6m/README.md) accepte déjà des datagrammes courts nécessitant les deux cases. La simplification ne s’étend pas à ces files.

## Ce qui est démontré

Le signal interne `tx_ready` change quand la première case est occupée. L’ancienne file affiche encore une place libre. La nouvelle affiche complet. La propriété utile est que le producteur ne consulte jamais ce signal pour prendre une décision durant cet intervalle.

1. Le [banc SBY](prove.py) extrait les modules générés pour le diagnostic SFD. Le groupe `sources` démontre que le serveur et le client ne reviennent pas en phase de demande pendant le transfert en cours, qu’un descripteur précède le corps et qu’aucun des deux premiers mots ne marque sa fin. Les familles des quatre amonts sont constantes et libres dans la preuve. Les autres entrées externes et les lectures mémoire sont arbitraires. Le reset et les pauses sont libres.
2. Le groupe `ntp` utilise ces seules garanties pour les trois émetteurs abstraits et conserve les vrais modules de routage, d’arbitrage et de collecte UDP. Les groupes `udp` et `eth` vérifient les liaisons suivantes à leurs propres frontières. Les files de données conservent leurs 38 bits. Le contenu des descripteurs vu par les consommateurs est libre. Les douze files de contrôle d’origine restent prêtes et ne reçoivent jamais de deuxième écriture tant que la première entrée est valide. Les calculs de données en mémoire sont exclus de ces preuves de commande.
3. Le [contrôle des utilisations de ready](slots.py) vérifie les équations du Verilog qui masquent ce signal hors de la phase de demande. Le compteur de sondes `cq4` ne compte que les transferts valides. Sous la propriété précédente, ABC PDR prouve aux huit largeurs que l’ancienne et la nouvelle file présentent les mêmes données et la même validité à chaque cycle, y compris à vide. Le script contrôle aussi que les douze substitutions sont les seules différences du top SFD.

Les [preuves décomposées](validation.txt) passent. Une tentative directe sans abstraction des mémoires a épuisé la mémoire disponible. Une seconde tentative réunissant toute la chaîne NTP avec les lectures mémoire libres a atteint la limite de 360 secondes. La preuve retenue se compose des propriétés locales ci-dessus. Il n’y a pas de preuve monolithique du top.

## Rejeux locaux

- Les [dix scénarios MII](mii.csv) comparent les traces à deux phases TX, 8 et 21 ns. Le [banc](mii.py) vérifie les sorties des douze files par rapport à des copies de référence pendant **499 416 cycles NET** par circuit. Ces scénarios ne sollicitent pas les files de sondes du client.
- Deux [cas complémentaires](polls.csv) exercent le client, avec un amont IPv4 puis IPv6. Le [pilote](polls.py) compare les traces jusqu’à la confirmation de chaque sonde. La famille IPv6 est configurée uniquement en simulation. Les quatre amonts de la synthèse française sont IPv4, et Vivado élimine déjà `cq6` dans les deux placements.
- Les simulations comparent le Verilog de base et sa variante. Les preuves et le routage portent sur leur version instrumentée SFD. Aucun test sur carte, aucune modification de TxHDL ni du générateur de production.

## Où passent les slices

| [Répartition des sites](packing.csv) | Référence | Une entrée | Écart |
|---|---:|---:|---:|
| Uniquement les files ciblées | 381 | 236 | −145 |
| Files ciblées et autres cellules | 279 | 311 | +32 |
| Sans les files ciblées | 12 224 | 12 621 | +397 |
| FF des files ciblées | 2 564 | 1 281 | −1 283 |

Le décompte physique donne **113 sites de moins** pour les files ciblées et 397 sites de plus ailleurs. Sur le circuit complet, le [nombre de sites avec FF](fill.csv) monte de 11 077 à 11 353 malgré la baisse du nombre de FF. Leur densité moyenne tombe de 3,751 à 3,546 FF par site. Les sites avec huit FF passent de 1 240 à 970. Le coût après placement reste décisif. Un seul placement a été mesuré par configuration.

Une seconde [répartition par type de cellule](controls.csv) localise l’essentiel de l’écart. Les sites avec FF sans LUT passent de **2 711 à 2 990 (+279)**. Les sites mixtes diminuent de trois, les sites avec LUT sans FF augmentent de quatre et les autres sites de quatre. Ce décompte retrouve les 284 slices supplémentaires. Il recoupe le premier tableau.

## Contrôles et reproduction

Les [contrôles physiques](signoff.txt) passent aux coins lent et rapide. Le vérificateur retrouve huit horloges, neuf chemins de hold, les exceptions attendues, 12 avertissements DRC et 67 avertissements de méthodologie. Les 66 288 connexions sont routées. L’[inventaire CDC](cdc.txt) reste identique à la référence avec 3 289 traversées classées sûres.

Le [chemin limitant](paths.csv) passe de l’expiration TX à l’autorisation d’écriture des cookies TX. Les marges sont mesurées à 100/50/25 MHz, avec 50 ps d’incertitude de hold, `ExploreArea`, `AltSpreadLogic_high` et `phys_opt_design -directive Explore`. Les [réglages des resets](resets.csv) sont ceux de `net_auto`.

Le premier relevé cherchait les chemins de la seconde à la première case de `rm`. Pour ce seul essai, le [mode de mesure spécifique](paths.tcl) exige l’absence de la seconde banque et relève les 195 broches D restantes depuis toutes les sources. Les pires marges sont de +17,108 ns en setup et +63 ps en hold. La ligne `metadata` des [mesures](metrics.csv) change donc de périmètre. Les contrôles de la référence conservent leurs points de départ.

Depuis la racine du dépôt, définir `BASE` comme le dossier du sélecteur partagé avec les profils d’origine et `NET_AUTO` comme son placement de référence. Le banc utilise les outils locaux du projet et les jeux synthétiques privés. Il ne communique pas avec la carte.

```bash
set -eu
sl="$PWD/docs/reports/slices-20261231"
work=$(mktemp -d "$PWD/out/tx-depth.XXXXXXXX")/trial
bash "$sl/tx-depth/run.sh" "$BASE" "$NET_AUTO" "$work"
```

Pour les fichiers d’origine, `python3 "$sl/check.py" tx-depth "$work/net_auto"` vérifie les empreintes des images et les contrôles physiques. Les [empreintes d’entrée](input.sha256) identifient le Verilog et la synthèse de cette campagne.
