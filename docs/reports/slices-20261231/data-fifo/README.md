# Files de données et de suivi TX en BRAM

**Conserver la mémoire distribuée.** Les deux essais indépendants tiennent le timing et augmentent le nombre de slices occupées. Les plus grandes files de trames utilisent déjà des BRAM. Les variantes restent dans ce dossier pour le rejeu, sans modification du RTL de production.

## Résultats sur le circuit complet

| [Routage](comparison.csv) | Slices | Écart | Occupation | LUT | FF | BRAM36 équiv. | Setup | Hold |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `region` de référence | 12 997 | — | 82,00 % | 33 375 | 41 622 | 54 | +1,578 ns | +16 ps |
| Suivi des confirmations TX | 13 449 | +452 | 84,85 % | 33 160 | 41 460 | 57 | +0,703 ns | +8 ps |
| Données UDPv4 et UDPv6 | 13 499 | +502 | 85,17 % | 33 385 | 41 700 | 55 | +1,473 ns | +14 ps |

Chaque image utilise cinq DSP. La référence conserve **475 slices de marge** avant le seuil indicatif de 13 472. La première variante garde seulement 23 slices de marge et la seconde dépasse le seuil de 27. Il reste 317 slices à libérer pour atteindre 80 %.

Le [décompte des sites](packing.csv) sépare les slices contenant au moins une cellule du groupe étudié, y compris les sites partagés, de toutes les autres. Chaque site compte une seule fois dans la somme.

- **Suivi TX.** Le groupe `tx_path` passe de 746 à 602 LUT et de 1 109 à 946 FF. Il occupe 345 sites contre 353. Les autres sites passent de 12 644 à 13 104, d’où un bilan de −8 + 460 = **+452**. Deux RAMB36 et deux RAMB18 s’ajoutent. Sur les chemins traversant les sorties de la mémoire des échéances `targets`, la marge de setup passe de [4,883 ns](base-timing.csv) à [0,703 ns](completion/timing.csv), le minimum du circuit.
- **Données UDP.** Les deux émetteurs passent de 434 à 406 LUT, de 657 à 723 FF et de 272 à 308 sites. Les 66 FF supplémentaires correspondent à deux chemins de transfert direct de 32 bits avec leur indicateur. Les autres sites passent de 12 725 à 13 191, d’où **+36 + 466 = +502**. [Une RAMB18 par famille](payload/timing.csv) remplace les 44 LUT de stockage.

Les variations hors du groupe étudié décrivent le placement obtenu sur chaque image. Elles ne constituent pas un coût fixe par mémoire.

## Choix des files

Les deux grandes mémoires de trames utilisent déjà des BRAM. La [file RX](../../../../rtl/src/rx_word_fifo.rs) stocke 2 048 mots de 38 bits dans deux RAMB36 et une RAMB18. Le [magasin TX](../../../../rtl/src/tx_words32.rs) occupe une RAMB36 pour 1 024 mots de 35 bits. Les essais gardent leur capacité et leurs pointeurs de franchissement d’horloge. Ils portent sur les mémoires de profondeur 32 et 64 dont le stockage est encore distribué. Chaque essai part de la même référence et ne contient aucune modification de l’autre.

- **`completion`** place en BRAM trois tableaux de 64 entrées associés aux trames en attente de confirmation. `cookies` conserve 76 bits d’identification, `baseline` 18 bits de décalage et `targets` 65 bits pour la vérification temporelle. La tête est déjà enregistrée. Seuls trois attributs `ram_style` changent. Le bit de classification `replies`, lu de manière combinatoire, reste en mémoire distribuée.
- **`payload`** place en BRAM les deux tampons de 32 mots de 32 bits des émetteurs UDPv4 et UDPv6. La [transformation](prepare.py) calcule la prochaine valeur du compteur de sortie et retire les huit octets de l’en-tête pour adresser la mémoire un cycle à l’avance. Pendant une pause, l’adresse reste stable. Quand une écriture et une lecture visent le même mot, la lecture est désactivée et un registre présente la nouvelle valeur. Cette voie préserve aussi les données hors émission.

Les [deux synthèses](build.sh) utilisent Vivado 2026.1 sur `xc7a100tcsg324-1` et le [placement region](../density/README.md) avec `ExploreArea`, `AltSpreadLogic_high` et optimisation physique `Explore`. Le profil SFD garde les quatre amonts, les clés de banc, les compteurs et les ports complets. Les horloges restent à 100/50/25 MHz avec 50 ps d’incertitude de hold. Chaque variante a été routée une fois. Le gain est mesuré face à la même [sélection à accumulateur partagé](../selection/README.md) sur `region`. La comparaison ne permet pas de prédire le placement d’une combinaison des deux essais.

## Contrôles fonctionnels

**Émetteurs UDP.** Le [banc SymbiYosys](prove.py) compare toutes les sorties, même lorsque la donnée est invalide, les registres communs et les 32 mots de mémoire. Les entrées fonctionnelles du comparateur sont libres. Les deux broches de reset sont reliées ensemble, seule `rst_net` est utilisée. Les [deux inductions](proof.csv) réussissent. Les cinq assertions de protocole propres à chaque émetteur passent aussi sous les trois hypothèses d’origine sur la validité des octets, la fin de paquet et l’erreur. Le premier pas d’induction était inconclusif. Cinq assertions supplémentaires sur le checksum, la longueur et l’alignement rendent l’état inductif sans restreindre les entrées. Le banc atteint la fin normale et l’abandon dans les deux familles. Les quatre erreurs injectées sur la pause ou le transfert direct en cas de collision sont rejetées par les sorties seules.

**Suivi TX.** La [comparaison des transitions Yosys](transition.py) conserve les deux horloges. Pour chaque [profil](transition.csv), après élaboration et regroupement des mémoires, les seules différences du RTLIL sont les trois attributs de stockage. Le [contrôle des sources](map.py) vérifie également l’identité du RTL en dehors des modifications ciblées et celle du wrapper SFD. Cette identité avant sélection des primitives est complétée par la simulation des mémoires choisies par Vivado.

**Simulation des unités.** Le [banc comparatif](sim.py) vérifie séparément le RTL puis la [netlist fonctionnelle après synthèse isolée](map.tcl) avec les modèles UNISIM. Le module d’origine sert de référence dans les deux cas. Le rejeu contrôle aussi les primitives et leurs modes de lecture et d’écriture pour [UDPv4](arty_top_core_udp4_tx.csv), [UDPv6](arty_top_core_udp6_tx.csv) et [le magasin TX](arty_top_core_tx_path_store.csv).

- [UDP](udp.csv) · 13 744 cycles par famille et par modèle, avec 159 collisions d’adresse, 3 680 cycles d’attente en sortie et 12 présentations de mots sur tampon plein. Le [banc](udp.sv) fait commuter les broches de données pendant le reset global avant le premier front. Dans le premier essai sous Icarus, l’initialisation statique seule laissait une valeur indéterminée dans le checksum IPv6 du modèle de primitives. Après correction du stimulus, les mêmes vecteurs passent sans masquer les valeurs indéterminées.
- [Magasin TX](tx.csv) · 135 604 fronts en écriture et 32 827 en émission par modèle sur les phases 0, 8, 21 et 39 ns. Le [moniteur](tx.svh) compare aussi les têtes de décalage et de cible. Chaque phase produit 173 confirmations dont 79 avec l’indicateur de requête, 13 annulations d’écriture et un commit à adresses de lecture et d’écriture égales. Les deux files atteignent leur capacité et les pointeurs rebouclent.

**Intégration.** La [campagne du lot 26](../../store-20261231/run.sh) passe pour chaque variante. Elle couvre entre autres le stockage et la publication des trames, la progression sous les hypothèses du banc, les 33 canaux de métadonnées et les bancs [magasin plein](../../store-20261231/full.csv) et [sortie MII](../../store-20261231/wire.csv) aux 40 phases. Les [16 scénarios avec pauses et fins anticipées](../memory/mii.csv) retrouvent le même journal complet sur 937 248 cycles NET par variante. Les [dix scénarios mixtes](mixed.sh) reproduisent les [compteurs](../channels.csv) et les 373 182 lignes de la référence à l’octet près.

Ces contrôles ciblés ne démontrent pas l’équivalence formelle du FPGA routé complet. Les essais modifient des copies locales du Verilog généré. La campagne Rust complète et les preuves sans rapport avec le trajet TX n’ont pas été relancées. Aucun changement de TxHDL, aucune programmation de la carte, aucun trafic réseau.

## Contrôles après routage

Les contrôles locaux passent pour [le suivi TX](completion/signoff.txt) et [les données UDP](payload/signoff.txt), y compris les coins lent et rapide, les contraintes MII renforcées et les franchissements d’horloge. Les deux images conservent 12 avertissements DRC et l’alerte ULMTCS-1 avec respectivement 1 206 et 1 238 groupes de commandes.

Le [vérificateur](../check.py) contrôle les empreintes des images et le détail des alertes. Les 71 et 74 avertissements de méthodologie comprennent respectivement 60 et 59 SYNTH-6. Les noms supplémentaires par rapport aux [57 mémoires de référence](base-ram.txt) correspondent aux trois tableaux TX ou aux deux tampons UDP. Un remplacement de nom à effectif inchangé est rejeté. Les trois PDRC-190 des resets demeurent. Pour UDP, les [quatre paires Gray](payload/gray.tsv) placées sur des sites distincts ajoutent quatre alertes avec au moins +159 ps en hold. Les trois autres paires examinées sont regroupées par paire sur un même site pour [TX](completion/sync.tsv) et [UDP](payload/sync.tsv).

## Rejeu local

Le [script de rejeu](run.sh) regroupe les étapes exécutées séparément pendant la mesure. Il requiert le répertoire [de la sélection partagée](../selection/README.md) avec les sources `plain`, `after` et la synthèse SFD, le répertoire du placement de référence, un dossier de sortie neuf, Vivado 2026.1 avec `XILINX_VIVADO`, Python 3.10 ou plus récent, Icarus Verilog, Yosys, SymbiYosys et Z3. Conserver les sorties en privé car les sources générées embarquent les clés de banc.

```bash
d=docs/reports/slices-20261231/data-fifo
bash "$d/run.sh" "$PWD/out/select-area.VT0xpFB5" \
    "$PWD/out/density.iXw9okNX/region" "$PWD/out/replay-data-fifo"
```

Pour contrôler les images mesurées sans relancer Vivado, depuis la racine du dépôt, utiliser les répertoires privés de cette campagne. Une nouvelle synthèse peut modifier les empreintes et demande une nouvelle revue.

```bash
d=docs/reports/slices-20261231/data-fifo
for v in completion payload; do
    python3 "$d/../check.py" "data-fifo/$v" "out/data-fifo.suUW3UhW/$v/region"
done
```
