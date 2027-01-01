# Analyse temporelle et placements-routages FPGA

## Validation du bitstream SFD du lot 23

Le [rapport post-routage](reports/local-20261231/README.md) établit +0,951 ns en setup vers l’expiration TX et +12 ps en hold à l’entrée du canal de temps NET. Les 64 destinations de T3 passent avec au moins +1,495 ns de setup et +194 ps de hold. Les deux coins, les onze ports MII et les exceptions sont vérifiés. Le timing doit être recalculé à chaque nouvelle image.

## Contrôle des rapports du lot 22

Le [contrôle automatisé](reports/qualification-20261231/README.md) relit les trois routages du lot 21 et vérifie notamment huit horloges, neuf chemins internes avec incertitude de hold et les exceptions. Les sept altérations de contrôle sont détectées sur chaque routage. La justification des alertes de méthodologie et la validation des contraintes du PHY restent ouvertes.

## Routages locaux du 31 décembre 2026

Le [lot 21](reports/t3-path-20261231/README.md) passe à 100/50/25 MHz avec 50 ps d’incertitude additionnelle de hold. Sur le bitstream SFD, le chemin FCS → T3 passe de 33 à 24 niveaux logiques et sa marge de +0,107 à +1,546 ns. Le chemin de setup le plus contraint arrive désormais sur l’expiration TX à 100 MHz. **WNS +1,117 ns, WHS +17 ps**, 13 899 slices (87,69 %), 54 BRAM et cinq DSP. Le hold du canal de métadonnées `rm_chan` passe de +4 à +67 ps.

Les [variantes de placement](reports/t3-path-20261231/README.md#sensibilité-au-placement-et-traversées) montrent que l’entrée la plus lente de T3 peut aussi partir du canal `ef_chan`. Avec `AltSpreadLogic_high`, Vivado utilise 13 250 slices (83,60 %), gagne 124 ps en setup et perd 6 ps en hold par rapport au placement par défaut. Le prochain contrôle doit suivre les 64 entrées de T3 et les chemins courts des canaux réseau.

## Routage local du 30 décembre 2026

Le [lot 20, relu le 31 décembre](reports/vivado-20261230/README.md) passe à 100/50/25 MHz avec 50 ps d’incertitude additionnelle de hold. Les 67 094 connexions sont routées. Les marges minimales tombent à **+107 ps en setup et +4 ps en hold** à 50 MHz. Le setup est limité par la chaîne FCS → conversion de l’attente → T3. Le hold est limité par le canal de métadonnées `rm_chan`. Ce candidat utilise 34 379 LUT, 41 794 FF, 14 002 slices (88,34 %), 54 BRAM et cinq DSP. Par rapport au diagnostic SFD de départ, il occupe 618 slices supplémentaires. Le contenu de la ROM des clés diffère. Voir la [comparaison avec le lot du reset](reports/vivado-20261230/README.md#comparaison-des-placements-routages) à clés synthétiques identiques et les [contrôles de traversées](reports/vivado-20261230/README.md#traversées-dhorloge-et-limites).

Le [reset avec acquittements RX et TX](reports/cdc-20261230/README.md#traversées-physiques) passe à 100/50/25 MHz sur le profil SFD avec 1 024 clés synthétiques et 50 ps d’incertitude de hold. Vivado 2026.1 donne WNS +2,311 ns, WHS +19 ps, TNS et THS nuls. Le circuit utilise 32 642 LUT, 41 003 registres, 13 804 slices (87,09 %), 54 BRAM et 4 DSP. Les deux alertes CDC-7 de la première variante ont disparu. Les contraintes de skew sur les trois bus Gray ont servi uniquement au diagnostic après routage.

Le [lot amont avant modification du reset](reports/upstream-step-20261230/README.md#routage-du-profil-sfd-avant-le-nouveau-reset) donnait WNS +2,785 ns et WHS +15 ps dans les mêmes conditions. Le reset ajoute trois LUT, 40 registres et 103 slices à ce placement.

La [génération sur 16 bits](reports/four-step-20261230/README.md) passe à 100/50/25 MHz avec 50 ps d’incertitude de hold. Vivado 2026.1 donne WNS +2,735 ns, WHS +8 ps et TNS/THS nuls. À profil SFD identique, la protection ajoute 762 LUT, 576 registres et 279 slices par rapport à la version à deux bits. Total de 32 819 LUT, 40 758 registres, 13 701 slices (86,44 %), 54 BRAM et 4 DSP. La marge de hold diminue de 7 ps.

Le [compteur à deux bits](reports/double-step-20261230/README.md) passe à 100/50/25 MHz avec 50 ps d’incertitude de hold. Vivado 2026.1 donne WNS +2,335 ns, WHS +15 ps et TNS/THS nuls. À profil SFD identique, cette image occupe 32 057 LUT, 40 182 registres, 13 422 slices (84,68 %), 54 BRAM et 4 DSP. Ce routage occupe 206 slices de plus que le lot précédent. Les 62 chronologies TX et les 45 phases LI simulées restent identiques.

Après le [correctif T2/T3](reports/clock-step-20261230/README.md), Vivado 2026.1 donne WNS +2,174 ns et WHS +11 ps, TNS et THS nuls. Le profil SFD utilise 31 976 LUT, 40 099 registres, 13 216 slices (83,38 %), 54 BRAM et 4 DSP. Il conserve les trois horloges, les 50 ps d’incertitude de hold et les 1 024 clés synthétiques du premier lot. Les 62 chronologies TX simulées sont identiques à la référence.

Le [candidat SFD avec correction LI](reports/roadmap-20261230/README.md) sur Arty A7-100T à 100/50/25 MHz donne WNS +1,903 ns, WHS +7 ps avec 50 ps d’incertitude de hold, TNS et THS nuls. Vivado 2026.1 compte 31 795 LUT, 40 087 registres, 13 373 slices (84,37 %), 54 BRAM et 4 DSP. Ce routage utilise 1 024 clés synthétiques. Aucune mesure sur carte pour ce candidat.

## Références de comparaison du 19 décembre 2026

Les deux derniers routages de référence utilisent Vivado 2026.1 sur Arty A7-100T à 100/50/25 MHz avec 50 ps d’incertitude de hold. TNS et THS sont nuls pour les deux.

| Profil | WNS | WHS | Slices occupées |
|---|---:|---:|---:|
| [Réseau a230cc8, diagnostic de charge](reports/ipv6-prefix-chain-20261219/README.md) | +2,289 ns | +9 ps | 13 143 |
| [Diagnostic SFD 73712ac](reports/sfd-latency-20261219/README.md) | +1,940 ns | +11 ps | 13 384 |

L’instrumentation SFD ajoute 238 LUT, 1 415 registres et 241 slices. Comparer les candidats à instrumentation identique. Le [rejeu du 30 décembre](reports/audit-20261230/README.md) vérifie la logique en simulation et par preuve. Les marges ci-dessus proviennent des routages archivés.

## Grâce de sélection, 19 décembre 2026

Le profil Arty A7-100T à 100/50/25 MHz avec quatre amonts français,
1 024 clés de banc CMAC et diagnostics UART a été placé-routé sous
Vivado 2026.1. Le WNS est de +2,646 ns et le WHS de +5 ps après
application des 50 ps d'incertitude supplémentaires en hold.
Le [rapport de qualification](reports/selection-grace-20261219/README.md)
contient les marges par domaine, les ressources et le rejeu physique.


## Holdover du servo sur petit spike, 19 décembre 2026

Le profil Arty A7-100T à 100/50/25 MHz avec quatre amonts français,
1 024 clés de banc CMAC et instrumentation UART a été régénéré puis
placé-routé sous Vivado 2026.1. Avec 50 ps d'incertitude de hold,
le WNS est de +1,482 ns et le WHS de +10 ps. Le bitstream est validé
sur la carte. Le [rapport de correction du servo](reports/servo-spike-holdover-20261219/README.md)
contient les marges par domaine, les ressources et les résultats physiques.

## Sélection et redémarrage du filtre, 18 décembre 2026

Trois versions du même profil ont été routées avec Vivado 2026.1 sur
l’Arty A7-100T. Les quatre amonts français, les 1 024 clés de banc CMAC,
les 59 mots UART, le placement standard et les 50 ps d’incertitude
supplémentaire en hold sont identiques.

- `416155c` sert de référence, avec les métadonnées réseau réduites.
- `1ff51bb` retire une place sur chacune des trois liaisons `Selected`
  de 494 bits à 25 MHz. Les lecteurs gardent des registres distincts.
  Les files du réseau et les traversées d’horloges restent inchangées.
- `ce6cbcf` inclut aussi le correctif de redémarrage du filtre.
  Le seul module modifié dans le Verilog entre les deux essais est
  `arty_top_core_sync_engine_filter`.

### Pourquoi une place suffit

La sélection produit au plus un résultat tous les 168 cycles et le
servo revient au repos en 61 cycles au plus. Le lecteur de l’état de
synchronisation accepte toujours un résultat valide. Le [registre à une
place](../rtl/hdl/arty_selected_channel.v) permet une lecture et une
écriture simultanées et conserve le mot si le lecteur attend.
Ces [bornes de traitement](formal-report.md#sélection-servo-et-redémarrage-du-filtre)
sont à revérifier lors d’une modification des séquenceurs. La simulation
Rust conserve les deux places de TxHDL.

### Défaut de redémarrage reproduit

Un reset à chaud peut laisser en mémoire les réponses précédentes.
Avec le même bit de génération de l’horloge, le premier sondage sans
réponse pouvait donc publier un amont valide avec `reach = 254`. Dans
le banc du servo, les anciennes dates empêchaient alors la correction
d’une seconde. Ce défaut se reproduisait aussi avec les files à deux
places. Le [filtre](../rtl/src/clock_filter.rs) invalide désormais
l’historique des quatre amonts par un masque de quatre bits. Le premier
événement de chaque amont repart à vide, même en cas de perte.

### Ressources et marges mesurées

| Circuit complet | Référence | Sélection seule | Avec correctif | Écart final |
|---|---:|---:|---:|---:|
| LUT | 32 820 | 32 541 | 32 651 | −169 |
| Bascules | 42 931 | 42 391 | 42 397 | −534 |
| Slices occupées | 13 876 | 13 834 | 13 939 | +63 |
| Slices libres | 1 974 | 2 016 | 1 911 | −63 |
| BRAM / DSP | 54 / 4 | 54 / 4 | 54 / 4 | 0 / 0 |

La réduction de profondeur seule libère 279 LUT, 540 bascules et
42 slices. Le correctif ajoute 110 LUT et six bascules au total. Le
filtre passe de 1 868 à 1 975 LUT selon le rapport hiérarchique.
La version finale utilise moins de logique que la référence mais occupe
**63 slices de plus**. Le regroupement des cellules change à chaque
placement. L’occupation finale atteint **87,94 %** des 15 850 slices.

Sur les trois liaisons, le rapport hiérarchique attribue 908 bascules
à la version finale, contre 1 446 auparavant. Le gain de 538 bascules
est inférieur aux 1 482 bits de stockage retirés du RTL, car Vivado
éliminait déjà une partie des données inutilisées par chaque lecteur.

| Ressources physiques des 126 canaux | Référence | Sélection seule | Avec correctif |
|---|---:|---:|---:|
| LUT | 8 645 | 8 556 | 8 556 |
| Bascules | 21 685 | 21 147 | 21 147 |
| Slices contenant des canaux | 6 351 | 6 304 | 6 310 |
| Dont réservées aux canaux | 4 185 | 4 206 | 4 218 |
| Dont partagées | 2 166 | 2 098 | 2 092 |

| Domaine | Setup de référence | Setup final | Hold de référence | Hold final |
|---|---:|---:|---:|---:|
| Horodatage, 100 MHz | +2,727 ns | +2,635 ns | +25 ps | +27 ps |
| Réseau, 50 MHz | +1,546 ns | +2,727 ns | +24 ps | +15 ps |
| Synchronisation, 25 MHz | +17,539 ns | +17,304 ns | +14 ps | +16 ps |
| Ensemble, traversées incluses | +1,546 ns | +2,635 ns | +14 ps | +8 ps |

L’essai intermédiaire donne +1,282 ns en setup et +10 ps en hold.
Sur la version finale, le chemin critique en setup va de
`tx_path/store/ok2_reg` à la commande de capture de `stamp_reg[0]`.
Le minimum de hold se situe entre la mémoire des échantillons à 50 MHz
et le registre de `sync/a_chan` à 25 MHz. **Les 8 ps restants sont
mesurés après application des 50 ps supplémentaires.** Cette marge est
faible et devra être contrôlée à chaque nouveau routage.

Sur les chemins déjà optimisés, la marge de setup atteint +4,731 ns
pour le checksum IPv4, +4,937 ns pour le cookie TX et +2,771 ns pour
le pointeur d’écriture TX. Le [rapport ciblé](../tools/vivado/report_ipv4_tx.tcl)
confirme l’absence de chemin direct entre ce pointeur et le cookie.

Les 66 289 nets routables sont routés sans erreur. Aucun point interne
n’est sans contrainte. Les 2 662 points du rapport CDC sont classés sûrs.
Les neuf avertissements DRC connus subsistent, un pour la tension de
configuration et huit pour les registres des DSP.

### Vérifications fonctionnelles et reproduction

Les 1 120 tests Rust de `ntp_fpga` passent avec `--include-ignored`.
Les 183 tests Python et les 355 tests actifs de TxHDL passent aussi. Les
deux exemples de documentation de TxHDL marqués `ignore` échouent
si on les force, car ils emploient `config!` et `regmap!` sans les
importer. L’échec est reproduit sur une copie antérieure de la
dépendance, qui reste inchangée.

En simulation Rust, les trois rafales à 1 Gbit/s donnent 12 288 réponses
sur 12 288. Les 38 mesures de débit et d’horodatage sont identiques à
celles de `416155c`. Le T3 entrelacé reste entre +4,89 et +5,12 ns du
SFD sous rafale ICMP, avec et sans CMAC en IPv4 et IPv6. Deux passages
de 1 024 clients classiques et 1 024 signés donnent 4 096 réponses.

Le [banc de discipline](../tools/mixed/check_selected.sh) compare les
deux profondeurs cycle par cycle avec le filtre corrigé. Les profils
public et français traitent chacun 432 événements, avec des pertes, des
resets en cours de transfert et une correction d’une seconde. Sur le
profil français, 324 résultats sont utilisables et le servo commande
un saut. L’écart minimal entre résultats est de 168 cycles. Le banc MII
retrouve les mêmes 3 244 demi-octets aux mêmes cycles pour les quatre
options, puis les mêmes 1 104 demi-octets pour les sondages français
comparés au profil TxHDL.

Pour reproduire l’essai final, reprendre les
[commandes de construction](#contrôles-et-reproduction) en remplaçant
`out/opt-ip-cookie` par `out/opt-sel-reset`. Lancer ensuite le
[comptage des canaux](../tools/vivado/README.md#occupation-des-canaux).
À `1ff51bb`, `--full-selection-queues` régénère à l’octet près le RTL
de `416155c`. À `ce6cbcf`, cette même option garde le filtre corrigé.
Les [commandes de test](user-guide.md) utilisent le Verilog généré
avant synthèse. Le bitstream est généré localement, sans programmation
de la carte.

## Métadonnées IPv6 et NTP, 18 décembre 2026

Comparaison de `6ffd3b0` et `364866c` sur Arty A7-100T, Vivado 2026.1.
Le profil utilise quatre amonts français, les 1 024 clés de banc du
serveur mixte et les 59 mots de diagnostic UART. Le placement standard,
`phys_opt_design -directive Explore` et l’incertitude supplémentaire
de **50 ps en hold** sont identiques dans les deux essais.

### Largeurs stockées

Le [générateur du projet](../rtl/src/bin/top_gen/metadata.rs) réduit
la somme des largeurs des 22 files concernées de **7 932 à 4 789 bits**
par emplacement, soit **−39,6 %**. Sur les 134 canaux enregistrés,
le total passe de 18 818 à 15 675 bits, soit −16,7 %. Les deux places
de chaque file, le débit d’un mot par cycle et les signaux de contrôle
restent identiques. TxHDL reste à `cacb2413`.

| Données transportées | Canaux | Bits avant | Bits après |
|---|---|---:|---:|
| ICMPv6 dans le récepteur IP | `ipv6_rx.i` | 529 | 330 |
| ICMPv6 vers le traitement des messages | `i6m` | 401 | 266 |
| UDP IPv6 avec citation ICMPv6 | `u6m` | 529 | 393 |
| UDP IPv6 avant lecture des ports | `open6m` | 417 | 257 |
| NTP reçu et client IPv4 | `n4m`, `c4m` | 417 | 187 |
| NTP reçu et client IPv6 | `n6m`, `c6m` | 417 | 284 |
| Serveur IPv4 / IPv6 | `s4m`, `s6m` | 417 | 171 / 268 |
| Réponses reçues des amonts | `cm` | 417 | 285 |
| Réponses du serveur | `rm` | 353 | 195 |
| Envoi NTP IPv4 | `q4`, `cq4`, `uq4` | 128 | 97 / 97 / 113 |
| Envoi NTP IPv6 | `q6`, `cq6`, `uq6` | 352 | 194 / 194 / 210 |
| Envoi IP IPv6 | `ie6r`, `ic6r`, `ut6r`, `a6r` | 336 | 194 / 194 / 194 / 195 |

Une fois la destination vérifiée, un bit distingue les deux adresses
locales IPv6. Le tableau décrit le compactage initial. Dans le
[profil R02](reports/r02-20270101/voisinage/etat/README.md), le canal
`h` passe de 292 à 293 bits pour distinguer les deux unicast locales,
le groupe sollicité, `ff02::1` et les autres destinations. Le descripteur
`i6m` actuel conserve 282 bits. Le bit de sélection distingue les deux
groupes en multicast et les deux adresses locales en unicast.
Les adresses distantes et les horodatages conservent tous leurs bits.
La voie UDP conserve les en-têtes IPv6 et de fragment à citer en cas
de port fermé. Les longueurs restent sur 16 bits jusqu’au contrôle UDP.
Après ce contrôle, le corps reçu mesure au plus 1 510 octets, donc
11 bits suffisent, extensions NTP comprises. À l’émission seulement,
un bit distingue les messages NTP de 48 et 68 octets. Les ports
éphémères restent sur 16 bits.

### Résultats après routage

Le circuit complet libère **905 LUT, 1 535 bascules et 222 slices**.
Vivado supprimait déjà une partie des bits constants en synthèse,
d’où un gain physique plus faible que la réduction de largeur du RTL.

| Ressource | Avant | Après | Écart |
|---|---:|---:|---:|
| LUT | 33 725 | 32 820 | −2,68 % |
| Bascules | 44 466 | 42 931 | −3,45 % |
| Slices occupées | 14 098 | 13 876 | −1,57 % |
| Slices libres | 1 752 | 1 974 | +222 |
| BRAM / DSP | 54 / 4 | 54 / 4 | 0 / 0 |

Le comptage des sites physiques couvre les 126 canaux que Vivado
conserve dans les deux versions. Le total inclut les slices partagées.

| Ressources des canaux | Avant | Après | Écart |
|---|---:|---:|---:|
| LUT physiques | 9 095 | 8 645 | −450 |
| Bascules | 23 079 | 21 685 | −1 394 |
| Slices contenant des canaux | 6 567 | 6 351 | −216 |
| Dont réservées aux canaux | 4 337 | 4 185 | −152 |
| Dont partagées | 2 230 | 2 166 | −64 |

Le détail hiérarchique montre les gains les plus nets sur `ipv6_rx.i`
et `i6m` (660 à 406 bascules chacun), ainsi que sur `ie6r` et `ic6r`
(646 à 390 chacun). Sur `u6m`, le nombre de bascules baisse seulement
de 772 à 768 et les LUT attribuées à l’instance montent de 252 à 439.
Ces chiffres hiérarchiques ne mesurent pas la place libérée sur la carte.

| Domaine | Setup avant | Setup après | Hold avant | Hold après |
|---|---:|---:|---:|---:|
| Horodatage, 100 MHz | +2,750 ns | +2,727 ns | +30 ps | +25 ps |
| Réseau, 50 MHz | +2,113 ns | +1,546 ns | +9 ps | +24 ps |
| Synchronisation, 25 MHz | +17,278 ns | +17,539 ns | +22 ps | +14 ps |
| Ensemble, traversées incluses | +2,113 ns | +1,546 ns | +9 ps | +14 ps |

La marge réseau en setup baisse de **567 ps**. Le chemin limitant
relie la BRAM du limiteur `server/rl_reg_1` à `server/cmac_a_reg[12]`.
Le minimum de hold se trouve dans le servo à 25 MHz, de `mag_lo` à
`ma`. Ces marges incluent déjà les 50 ps d’incertitude de hold.
Les chemins IPv4, cookie TX et pointeur d’écriture conservent
respectivement +5,648 ns, +5,115 ns et +2,932 ns de marge en setup.
Il n’existe toujours aucun chemin direct du pointeur vers le cookie.

Les 67 058 nets routables sont routés sans erreur. Aucun point interne
n’est sans contrainte. Les 2 663 points du rapport CDC sont classés sûrs.
Les neuf avertissements DRC connus subsistent, un pour la tension
de configuration et huit pour les registres des DSP.

### Vérification et reproduction

Les 1 116 tests Rust et les 183 tests Python passent sans échec ni test
ignoré. Les [preuves Yosys](formal-report.md#métadonnées-ipv6-et-ntp)
couvrent les 22 paires d’encodage et de décodage et les 38 largeurs de
canal. Sur le Verilog complet, le banc MII retrouve 3 244 demi-octets
identiques aux mêmes cycles sur le profil mixte, puis 1 104 sur les
quatre interrogations du profil français et la résolution de passerelle.
Il vérifie au moins une écriture dans chacune des 22 files.

Le modèle Rust conserve les interfaces larges. Les trois rafales à
1 Gbit/s donnent 12 288 réponses sur 12 288 et les 38 mesures de débit
et d’horodatage sont inchangées. Le banc xleave obtient 4 096 réponses
pour deux passages de 1 024 clients classiques et 1 024 clients signés.
Ces résultats portent sur la simulation. La carte conserve son image.

Pour reproduire l’essai, utiliser les [commandes de construction](#contrôles-et-reproduction)
en remplaçant `out/opt-ip-cookie` par `out/opt-meta`, puis lancer le
[comptage des canaux](../tools/vivado/README.md#occupation-des-canaux).
Au commit `416155c`, l’option `--full-metadata` reproduit à l’octet près
le Verilog de référence de `6ffd3b0`. Les preuves et le banc MII se
lancent depuis le [guide utilisateur](user-guide.md).

## Canaux Arty, 18 décembre 2026

Avec `54b3998`, le circuit complet libère **7 446 LUT et 938 slices**
par rapport à `56fa9ba`. La comparaison porte sur l’Arty A7-100T sous
Vivado 2026.1 avec les quatre amonts français, les 1 024 clés de banc
du serveur et les 59 mots UART. Les deux nouveaux essais reprennent
le placement standard, `phys_opt_design -directive Explore` et les
**50 ps d’incertitude supplémentaire en hold**. La génération avec
`--stock-channels` reproduit à l’octet près le Verilog de référence.

### Choix du canal

Le [générateur du projet](../rtl/src/bin/top_gen/channel.rs) reconnaît
la définition du canal enregistré émise par TxHDL et lui substitue une
[réalisation locale](../rtl/hdl/arty_channel.v) uniquement sur les
profils à horloges séparées. La dépendance reste à `cacb2413`.

Le canal garde deux places et peut transférer un mot par cycle. Lorsque
le mot de tête est bloqué, il reste stable. Une fois la file pleine,
`tx_ready` reste bas jusqu’au cycle suivant la lecture. Le registre de
tête utilise son entrée de remise à zéro synchrone pour présenter zéro
à vide. Cela supprime le masque de sortie sur chaque bit. La deuxième
place peut charger les données proposées tant qu’elle est libre.
Son bit de validité empêche d’exposer une donnée non acceptée.

| Réalisation | LUT du circuit | Bascules | Slices | Setup global | Hold global |
|---|---:|---:|---:|---:|---:|
| TxHDL d’origine | 41 171 | 44 596 | 15 036 | +2,070 ns | +5 ps |
| Deux banques alternées | 38 009 | 45 817 | 14 886 | +2,412 ns | +5 ps |
| **Tête avec remise à zéro synchrone** | **33 725** | **44 466** | **14 098** | **+2,113 ns** | **+9 ps** |

L’essai à deux banques alterne les écritures et sélectionne le mot
à lire en sortie. Il donne le meilleur setup global. Le canal retenu
libère 788 slices supplémentaires par rapport à cet essai, avec une
meilleure marge de hold. Il occupe **53,19 % des LUT et 88,95 % des
slices** du FPGA, contre 64,94 % et 94,86 % à l’origine. Le nombre de
slices libres passe de 814 à 1 752. Le circuit utilise toujours 54 BRAM
et 4 DSP.

### Emplacements physiques des canaux

Le [rapport de placement](../tools/vivado/README.md#occupation-des-canaux)
compte 126 instances avec primitives placées sur les 134 instances RTL
dans les trois versions. Un emplacement n’est compté qu’une fois, même
s’il sert à plusieurs canaux.

| Occupation des canaux | TxHDL | Deux banques | Tête avec remise à zéro |
|---|---:|---:|---:|
| LUT physiques | 17 630 | 15 178 | 9 095 |
| Bascules | 23 199 | 24 453 | 23 079 |
| Slices contenant des canaux | 8 315 | 8 798 | 6 567 |
| Dont réservées aux canaux | 5 638 | 5 355 | 4 337 |
| Dont partagées avec d’autres blocs | 2 677 | 3 443 | 2 230 |

Les canaux utilisent 48,4 % de LUT et 21,0 % de slices en moins.
Le gain sur le circuit complet tient compte des ressources partagées
et du nouveau placement des autres blocs.

### Timing après routage

| Domaine complet | Setup avant | Setup après | Hold avant | Hold après |
|---|---:|---:|---:|---:|
| Horodatage, 100 MHz | +2,070 ns | +2,750 ns | +21 ps | +30 ps |
| Réseau, 50 MHz | +3,221 ns | +2,113 ns | +25 ps | +9 ps |
| Synchronisation, 25 MHz | +17,795 ns | +17,278 ns | +26 ps | +22 ps |
| Ensemble, traversées incluses | +2,070 ns | +2,113 ns | +5 ps | +9 ps |

À 100 MHz, le chemin de setup le plus long relie le pointeur de lecture
TX à la remise à zéro de `fast_words_chan/head`. À 50 MHz, le chemin
du calcul de T3 vers `debug_uart/events_q` perd 1,108 ns de marge et
limite désormais le circuit. Le minimum de hold relie `tail` à `head`
dans `n6p_chan`. Les marges de setup des chemins IPv4, cookie TX et
pointeur d’écriture restent respectivement à +7,078 ns, +5,473 ns et
+3,005 ns. Le chemin direct de `wptr` vers le cookie reste absent.

Les 69 062 nets routables sont routés sans erreur. Aucun point interne
n’est sans contrainte. Le rapport CDC classe les 2 673 points comme
sûrs. Les neuf avertissements DRC connus sur la tension de configuration
et les registres des DSP subsistent. Les bitstreams restent locaux et
la carte conserve son image précédente.

### Vérification

Les 1 111 tests Rust passent sans échec ni test ignoré, ainsi que les
183 tests Python. Les cinq nouveaux tests Rust portent sur la
substitution dans le générateur et les contrôles de la définition
TxHDL d’origine.

Les [preuves et le banc MII](formal-report.md#canaux-arty-à-deux-entrées)
comparent les réalisations matérielles. Les 28 largeurs de canal
passent par induction. Sur les deux circuits simulés, les quatre réponses
NTP classiques et signées en IPv4 et IPv6 produisent 1 120 demi-octets
identiques aux mêmes cycles de transmission.

Les trois rafales à 1 Gbit/s dans le modèle Rust donnent 12 288 réponses
sur 12 288. Le test xleave avec 1 024 clients classiques et 1 024 clients
signés obtient 4 096 réponses en deux passages. Les 38 mesures de débit
et d’horodatage de la simulation Rust sont identiques à la référence.
Ces tests utilisent le modèle de canal TxHDL. La preuve d’équivalence
et la comparaison MII portent directement sur le Verilog de la carte.

Pour reproduire la construction, reprendre les commandes de la section
suivante en remplaçant `out/opt-ip-cookie` par `out/opt-chan-clear`
et en ajoutant `--full-metadata` à `top_gen` sur la version actuelle,
puis lancer le [comptage des canaux](../tools/vivado/README.md#occupation-des-canaux).
Utiliser un autre dossier et ajouter `--stock-channels` à `top_gen`
pour la référence.

## Checksum IPv4 et cookie TX, 18 décembre 2026

Comparaison de `d39bc6d` et `d2dbbb2` sur Arty A7-100T avec Vivado
2026.1. Le profil conserve les quatre amonts français, les 1 024 clés
de banc du serveur, les 59 mots UART et la distribution du reset par
région. Toutes les marges de hold incluent déjà les **50 ps
d’incertitude supplémentaire** sur les trois horloges du MMCM.

### Chemins visés

Le [rapport ciblé](../tools/vivado/README.md#checksum-ipv4-et-cookie-tx)
compare les mêmes familles de registres après routage. Chaque ligne
donne le pire chemin de sa famille.

| Chemin | Niveaux logiques avant → après | Délai des données avant → après | Setup avant | Setup après |
|---|---:|---:|---:|---:|
| En-tête IPv4 vers métadonnées, 50 MHz | 16 → 9 | 17,902 → 12,188 ns | +1,756 ns | +7,481 ns |
| Entrées du cookie TX, 100 MHz | 10 → 2 | 7,781 → 5,208 ns | +1,826 ns | +4,408 ns |
| Sorties du pointeur d’écriture TX, 100 MHz | 10 → 7 | 7,781 → 6,724 ns | +1,826 ns | +2,877 ns |

Sur ces mêmes familles, la marge minimale de hold passe de 1 014 à
927 ps pour IPv4, de 207 à 341 ps pour le cookie et de 199 à 150 ps
pour le pointeur d’écriture.

- En IPv4, le registre de fin des options sélectionne la somme complète
  en parallèle des contrôles de longueur et d’adresse. Les 30 mots de
  16 bits d’un en-tête maximal tiennent dans un accumulateur de 21 bits.
  Le verdict de réception teste les deux moitiés complémentaires ou le
  cas `0xffffffff` sans addition finale.
- En TX, chaque mot valide écrit directement son champ de 16, 32 ou
  16 bits. Un mot bloqué peut réécrire le même champ. Seul un mot accepté
  avance la position. La validation de la trame publie le cookie complet.
  Les deux files détectent la saturation par comparaison des adresses et
  des bits de tour. Le chemin direct de `wptr` vers les 64 bascules du
  cookie disparaît. Le pire chemin issu de `wptr` aboutit à `reply_slot`.

### Marges et occupation de la carte

| Domaine complet | Setup avant | Setup après | Hold avant | Hold après |
|---|---:|---:|---:|---:|
| Horodatage, 100 MHz | +1,826 ns | +2,070 ns | +32 ps | +21 ps |
| Réseau, 50 MHz | +1,756 ns | +3,221 ns | +11 ps | +25 ps |
| Synchronisation, 25 MHz | +16,350 ns | +17,795 ns | +37 ps | +26 ps |
| Ensemble, traversées incluses | +1,756 ns | +2,070 ns | +8 ps | +5 ps |

Le setup global est limité par la séquence de démarrage de `u_reset`
vers une copie de `startup_hold`. À 50 MHz, le chemin limitant va de
`server/t3p` au diagnostic `debug_uart/events_q`. Le minimum de hold
se situe entre `stamp_tx_cross` à 100 MHz et `net_st_chan` à 50 MHz.
La marge résiduelle de 5 ps justifie de refaire cette mesure à chaque
nouveau placement.

Un second placement avec `place_design -directive Explore` sur la même
synthèse donne les mêmes minima globaux et la même occupation. Il atteint
+3,180 ns à 50 MHz et +17,914 ns à 25 MHz. Le placement standard est
conservé pour sa marge réseau supérieure de 41 ps. Les deux essais
utilisent `phys_opt_design -directive Explore`.

| Ressource après routage | Avant | Après | Écart |
|---|---:|---:|---:|
| LUT de `ipv4_rx` | 819 | 678 | −141 |
| LUT de `tx_path/store` | 396 | 392 | −4 |
| LUT du circuit complet | 40 241 | 41 171 | +930 |
| Bascules | 44 567 | 44 596 | +29 |
| Slices occupées | 14 779 | 15 036 | +257 |
| BRAM / DSP | 54 / 4 | 54 / 4 | 0 / 0 |

Les deux blocs économisent 145 LUT. La hausse sur le reste du circuit
porte l’occupation à 64,94 % des LUT et 94,86 % des slices. Les rapports
hiérarchiques montrent notamment des variations dans les canaux TxHDL.
Le gain retenu porte sur la marge temporelle.

### Contrôles et reproduction

Les 73 627 nets routables sont routés sans erreur. Aucun point interne
n’est sans contrainte. Les 2 671 points du rapport CDC sont classés
sûrs. Les neuf avertissements DRC connus subsistent, un pour la tension
de configuration et huit pour les registres des DSP. Les deux
bitstreams sont produits localement. La carte reste sur l’image
précédente.

Les 1 106 tests Rust et les 183 tests Python passent. Les
[preuves Yosys](formal-report.md#checksum-ipv4-et-cookie-tx-18-décembre-2026)
portent sur le verdict de checksum et le cookie TX. Les trois rafales
simulées à 1 Gbit/s donnent 12 288 réponses sur 12 288. Les 38 mesures
de débit et d’horodatage sont identiques à la référence. Sous rafale
ICMP, le T3 entrelacé reste entre +4,89 et +5,12 ns du SFD confirmé en
IPv4 et IPv6, avec et sans CMAC. Le banc de capacité obtient 4 096
réponses en deux passages de 1 024 clients classiques et 1 024 signés.

Pour reproduire le placement standard avec le fichier local de clés de
banc, depuis la racine du dépôt, exécuter les commandes suivantes.

```sh
cargo run --release -p ntp_fpga --bin top_gen -- out/opt-ip-cookie/rtl \
  --with-client --native32 --split-clocks --fr-upstream \
  --cmac-server-keys=out/cmac_server/bench.keys
vivado -mode batch -source tools/vivado/bringup_debug.tcl \
  -tclargs out/opt-ip-cookie/rtl out/opt-ip-cookie/vivado --load-test
vivado -mode batch -source tools/vivado/report_ipv4_tx.tcl \
  -tclargs out/opt-ip-cookie/vivado/post_route.dcp out/opt-ip-cookie/vivado/reports
```

Le Verilog généré, les points de contrôle et `arty_ntp_load.bit`
contiennent les clés du banc et restent locaux.

## Distribution du reset, 18 décembre 2026

Comparaison de `8b3ed0c` et `622bd21` sur Arty A7-100T sous Vivado
2026.1. Le profil utilise les quatre amonts français, les 1 024 clés de
banc du serveur et les 59 mots de diagnostic UART (`--load-test`).
Les marges de hold incluent déjà les **50 ps d’incertitude ajoutés**
sur les trois horloges du MMCM.

### Chemins issus du reset

Les registres à 100 et 50 MHz sont maintenant répliqués au placement
par région d’horloge. Le registre commun `startup_hold` est également
réparti par région. Ses huit copies desservent au plus 22 broches
chacune, contre 97 pour le registre unique de la référence. Le compteur
de démarrage et le nombre de cycles avant la sortie du reset sont
inchangés.

| Origine | Pilotes avant → après | Setup avant | Setup après | Hold avant | Hold après |
|---|---:|---:|---:|---:|---:|
| Maintien du démarrage | 1 → 8 | +1,398 ns | +3,099 ns | +205 ps | +150 ps |
| Reset système, 100 MHz | 11 → 27 | +1,071 ns | +3,446 ns | +63 ps | +135 ps |
| Reset réseau, 50 MHz | 63 → 72 | +3,027 ns | +5,277 ns | +99 ps | +78 ps |
| Reset de synchronisation, 25 MHz | 19 → 19 | +23,857 ns | +17,697 ns | +205 ps | +277 ps |

Le [rapport ciblé](../tools/vivado/README.md#distribution-du-reset)
compte les charges par broche. Le maximum passe de 119 à 211 broches
pour un registre système et de 254 à 696 pour un registre réseau.
Le regroupement géographique améliore les délais malgré ces hausses.
Les cibles de 64 et 128 s’appliquent aux sites physiques.

### Choix du placement

Les quatre essais partagent la même synthèse, la même commande
`phys_opt_design -directive Explore` et les mêmes contraintes de timing.
Les marges couvrent tout le circuit, traversées incluses.

| Répartition testée | Setup global | Hold global | Slices |
|---|---:|---:|---:|
| Référence `8b3ed0c` | +1,071 ns | +5 ps | 14 694 |
| Régions à 100 et 50 MHz, cibles 64 et 128 | +1,150 ns | +10 ps | 14 788 |
| Même répartition, cibles 32 et 64 | +1,150 ns | +10 ps | 14 788 |
| **Régions à 100 et 50 MHz et pour le démarrage, cibles 64 et 128** | **+1,756 ns** | **+8 ps** | **14 779** |
| Régions uniquement pour le démarrage, cibles 64 et 128 sur les sorties | +1,082 ns | +8 ps | 14 846 |

Le dernier essai atteint +4,400 et +6,896 ns sur les deux sorties de
reset. La variante retenue maximise la marge de setup globale et
occupe 67 slices de moins que cet essai. Les propriétés du script
intégré ont été relues sous Vivado sur le checkpoint de synthèse.

### Marges de la variante retenue

| Domaine complet | Setup avant | Setup après | Hold avant | Hold après |
|---|---:|---:|---:|---:|
| Horodatage, 100 MHz | +1,071 ns | +1,826 ns | +26 ps | +32 ps |
| Réseau, 50 MHz | +3,027 ns | +1,756 ns | +25 ps | +11 ps |
| Synchronisation, 25 MHz | +19,490 ns | +16,350 ns | +33 ps | +37 ps |
| Ensemble, traversées incluses | +1,071 ns | +1,756 ns | +5 ps | +8 ps |

Le chemin limitant à 100 MHz relie le pointeur d’écriture TX au registre
du cookie. À 50 MHz, la marge du domaine baisse de 1,271 ns sur le
nouveau placement. Le chemin critique traverse la vérification de la
somme de contrôle IPv4 jusqu’à l’activation de `v4m_chan`. La marge de
hold minimale se situe entre la file d’état à 25 MHz et le réseau à
50 MHz. Ces résultats valent pour ce routage.

Le circuit utilise 40 241 LUT (−21), 44 567 bascules (+25) et
14 779 slices (+85, soit 93,24 % d’occupation). Les 54 BRAM et 4 DSP
restent inchangés. Vivado a routé les 73 440 connexions sans erreur,
sans violation de timing ni extrémité interne sans contrainte. Les
2 664 extrémités CDC sont classées sûres. Les neuf avertissements DRC
existants concernent les tensions de configuration et les registres DSP.

### Vérifications du démarrage et du protocole

Le banc Icarus contrôle le cycle de libération des trois domaines avec
des fronts alignés et décalés, une perte de verrouillage en service,
un démarrage interrompu et les horloges MII arrêtées. Yosys produit la
même logique de reset avant et après retrait des attributs de synthèse.
Les 1 103 tests Rust et 183 tests Python passent. Les contrôles CMAC
avec OpenSSL, ICMPv6 et la sélection passent également. Les huit essais
de charge reproduisent les 38 mesures de référence. Le banc xleave
rend 4 096 réponses pour 1 024 clients classiques et 1 024 signés,
avec un écart maximal de 5,12 ns sur les SFD réutilisés.

Les rapports du routage retenu sont dans `out/opt-reset-c/vivado/reports/`
et les mesures ciblées dans `out/opt-reset/rpt-opt-reset-c/`.
Le bitstream local `out/opt-reset-c/vivado/arty_ntp_load.bit` contient
les clés de banc. Cette révision n’a pas été programmée sur la carte.

## Cache xleave du serveur, 18 décembre 2026

Comparaison de `19c4b24` et `c8fda46` sur Arty A7-100T
(`xc7a100tcsg324-1`), sous Vivado 2026.1. Les deux routages utilisent
les quatre amonts français, les 1 024 clés de banc côté serveur, le
diagnostic UART `--load-test` et 50 ps d’incertitude supplémentaire en
hold sur les trois horloges du MMCM.

### Ressources du cache et du système

| Ressource après routage | Avant | Après | Écart |
|---|---:|---:|---:|
| LUT du serveur | 4 461 | 4 409 | −52 |
| Bascules du serveur | 2 816 | 2 809 | −7 |
| BRAM du serveur, équivalents de 36 Kib | 51 | 50 | −1 |
| LUT totales | 40 305 | 40 262 (63,50 %) | −43 |
| Bascules totales | 44 557 | 44 542 (35,13 %) | −15 |
| Slices occupées | 14 874 | 14 694 (92,71 %) | −180 |
| BRAM totales, équivalents de 36 Kib | 55 | 54 | −1 |
| DSP | 4 | 4 | 0 |

L’adresse de l’ensemble code déjà la partition et, pour une requête
signée, la clé. Avec un bit de validité explicite, les deux mémoires de
contexte passent chacune de 2 048 × 76 à 2 048 × 66 bits. Vivado utilise
quatre RAMB36 par mémoire et libère deux RAMB18 au total. Le
[cache à deux entrées par ensemble](server-cmac.md#mode-entrelacé-xleave)
garde sa capacité et compare les 128 bits d’adresse, la famille IP et le
cookie de 64 bits. Le nombre de slices dépend aussi du regroupement
physique des cellules dans le reste du circuit.

### Marges après routage du cache

| Domaine | Setup avant | Setup après | Hold avant | Hold après |
|---|---:|---:|---:|---:|
| Horodatage, 100 MHz | +1,065 ns | +1,071 ns | +53 ps | +26 ps |
| Réseau, 50 MHz | +1,833 ns | +3,027 ns | +17 ps | +25 ps |
| Synchronisation, 25 MHz | +16,467 ns | +19,490 ns | +29 ps | +33 ps |
| Ensemble, traversées incluses | +0,982 ns | +1,071 ns | +15 ps | +5 ps |

La comparaison des deux identités est enregistrée avant la décision.
La confirmation TX reste prise en compte jusqu’à la dernière lecture.
Le pire chemin issu des BRAM d’adresses passe de 21 à 12 niveaux
logiques, avec un délai de données de 11,429 ns contre 17,420 ns.

| Origine des chemins vers le réseau à 50 MHz | Setup avant | Setup après |
|---|---:|---:|
| BRAM des adresses IP | +1,833 ns | +8,496 ns |
| Toutes les BRAM xleave | +1,833 ns | +4,507 ns |
| Tous les éléments séquentiels du serveur nommés `xl_*` | +1,833 ns | +3,954 ns |

Ces trois mesures proviennent des deux checkpoints `post_route.dcp`.
Pour les reproduire, ouvrir chaque checkpoint et exécuter ce bloc Tcl.

```tcl
foreach pattern {
    {NAME =~ */server/xl*peer_reg* && REF_NAME =~ RAMB*}
    {NAME =~ */server/xl_* && REF_NAME =~ RAMB*}
    {NAME =~ */server/xl_* && IS_SEQUENTIAL}
} {
    report_timing -from [get_cells -hierarchical -filter $pattern] \
        -to [get_clocks clkout2_net] -max_paths 3 -delay_type max
}
```

Le chemin limitant à 50 MHz relie maintenant une réplique de
`reset_net_q` à l’entrée d’activation de `open6m_chan`. Le hold global
minimal se trouve sur la lecture de la file d’échantillons du réseau
vers la synchronisation (50 → 25 MHz). La marge résiduelle de **5 ps**
après les 50 ps imposées mérite une vérification à chaque nouveau routage.

Vivado a routé les 73 644 connexions sans erreur. Aucune extrémité
interne sans contrainte, aucune violation de timing. Les 2 655 extrémités
du rapport CDC sont classées sûres. Les neuf avertissements DRC restent
identiques à la référence (un CFGBVS-1 et huit sur les registres DSP).

### Vérifications du serveur

- 1 103 tests Rust réussis, y compris les tests habituellement ignorés,
  et 183 tests Python réussis. Les nouvelles régressions vérifient les
  confirmations tardives et la consommation unique des deux entrées
  quand la sortie est bloquée.
- Le banc Icarus et OpenSSL vérifie les changements de clé et de famille
  ainsi que le premier cycle après la purge de la dernière adresse.
  Les 28 cas ICMPv6, les 473 scénarios de sélection et la preuve par
  induction sur ses métadonnées passent également.
- Les huit essais de charge reproduisent les 38 mesures de référence.
  Les trois trains gigabit simulés rendent 12 288 réponses sur 12 288.
  Sous rafale ICMP, l’écart T3–SFD en xleave reste compris entre +4,89
  et +5,12 ns en IPv4 et IPv6, avec et sans CMAC.
- À 100 Mbit/s simulés, le test avec `NTP_XLEAVE_CLIENTS=1024` rend
  4 096 réponses, dont 2 048 entrelacées au second passage.

Les rapports locaux sont dans `out/opt-xleave/vivado/reports/`.
Le bitstream `out/opt-xleave/vivado/arty_ntp_load.bit` contient les clés
de banc et reste local. Cette version n’a pas été chargée sur la carte.

## UART, filtre et client NTP, 18 décembre 2026

Comparaison entre `cf6bf2e` et le RTL `4140993` sous Vivado 2026.1
sur Arty A7-100T. Les deux routages utilisent les quatre amonts français,
la même table de 1 024 clés de banc côté serveur, le diagnostic
`--load-test` et 50 ps d’incertitude supplémentaire de hold sur les
trois horloges issues du MMCM.

### Ressources après routage

| Ressource | Avant | Après | Écart |
|---|---:|---:|---:|
| LUT totales | 40 729 | 40 305 (63,57 %) | −424 |
| dont LUT en mémoire | 1 941 | 2 009 | +68 |
| Bascules | 45 724 | 44 557 (35,14 %) | −1 167 |
| Slices occupées | 14 933 | 14 874 (93,84 %) | −59 |
| BRAM équivalentes de 36 Kib | 55 | 55 | 0 |
| DSP | 4 | 4 | 0 |

| Bloc | LUT avant | LUT après | Bascules avant | Bascules après |
|---|---:|---:|---:|---:|
| UART de diagnostic | 1 058 | 1 025 | 3 765 | 2 979 |
| Filtre | 1 964 | 1 871 | 1 178 | 890 |
| Client amont | 2 630 | 2 556 | 1 497 | 1 423 |

Le rapport hiérarchique attribue aux trois blocs une réduction de
200 LUT et 1 148 bascules. Le total inclut aussi les variations de
placement, de réplication et de partage de logique dans le reste du
design. Il reste 976 slices entièrement libres.

### Marges après routage

| Domaine | Setup avant | Setup après | Hold avant | Hold après |
|---|---:|---:|---:|---:|
| Horodatage, 100 MHz | +1,274 ns | +1,065 ns | +22 ps | +53 ps |
| Réseau, 50 MHz | +1,961 ns | +1,833 ns | +6 ps | +17 ps |
| Synchronisation, 25 MHz | +16,001 ns | +16,467 ns | +35 ps | +29 ps |
| Ensemble, traversées incluses | +1,093 ns | +0,982 ns | +6 ps | +15 ps |

Le pire chemin de setup va du maintien du reset de démarrage à une
réplique du reset de synchronisation (100 → 25 MHz). La marge de hold
minimale est sur le passage des commandes du servo à l’horloge rapide
(25 → 100 MHz). Au sein du domaine réseau, le setup minimal est dans le
cache xleave du serveur et le hold minimal à l’entrée de la file des
échantillons.

Vivado a routé les 73 663 connexions, sans erreur de routage, violation
de timing ni extrémité interne sans contrainte. Les 2 657 extrémités
analysées par le rapport CDC sont classées sûres. Les neuf avertissements
DRC de la référence restent présents, un pour les propriétés de tension
de configuration et huit pour les registres de pipeline DSP.

Les rapports locaux sont dans `out/opt-diagnostics/vivado/reports/`.
Le bitstream `out/opt-diagnostics/vivado/arty_ntp_load.bit` contient
les clés de banc. Cette révision reste à qualifier physiquement sur l’Arty.

### Modifications

- **UART** — Les 27 mots d’état entrent directement dans le registre
  d’émission un cycle avant les 32 compteurs. Cela supprime une banque
  intermédiaire de 864 bits avant optimisation par Vivado. Le débit,
  le format et l’instant d’échantillonnage restent identiques.
- **Filtre** — Les 32 entrées de dispersion gardent les 36 bits utiles
  et un indicateur de dépassement. Le vieillissement ne peut pas rendre
  éligible une dispersion déjà supérieure ou égale à 16 secondes.
  Les huit lectures à adresse constante, nécessaires aux assertions,
  restent dans le code de vérification. La synthèse utilise sept
  RAM32M pour les huit dispersions vieillies et sept pour les 32 entrées.
- **Client** — Un décodeur commun calcule le masque de sondage de l’amont
  examiné. Le client compare l’origine par mots de 32 bits en séparant
  le nonce du jeton xleave. Il relit le nonce enregistré pour finir le
  paquet et calculer la signature. Les quatre nonces de 64 bits restent
  accessibles simultanément pour identifier les confirmations TX qui
  arrivent dans le désordre.

Les douze avertissements `Synth 8-7186` de la référence disparaissent.
La mémoire du filtre possède maintenant un seul port de lecture en
synthèse. La table de nonces demande explicitement des registres pour
ses lectures simultanées.

### Vérifications des trois blocs

Les 1 100 tests Rust passent avec
`cargo test --release -p ntp_fpga --no-fail-fast -- --include-ignored`,
dont le test long de dérive à ±500 ppm. Les 183 tests Python passent
aussi. Les nouvelles régressions vérifient chaque bit de dépassement
de dispersion sur les quatre amonts, toutes les échéances de sondage de
16 à 131 072 secondes au tick près et le rejet d’une origine composée
d’une moitié de nonce et d’une moitié de jeton entrelacé.

Le [banc UART](bringup-debug.md#lire-le-diagnostic) compare chaque bit à
l’historique des entrées sur les deux versions, y compris les échéances
pendant une émission, deux émissions consécutives et un reset en cours
de ligne. Le banc du filtre rejoue les 1 100 événements de référence.
Sur les deux versions, l’attente maximale mesurée une fois la sortie
disponible est de 598 cycles, sous la borne de 640 cycles.

```sh
python3 -m unittest discover tools/ntpperf
iverilog -g2012 -s clock_filter_tb -o out/filter.vvp \
  out/opt-diagnostics/rtl/arty_top.v rtl/hdl/tests/clock_filter_tb.sv
vvp out/filter.vvp
bash tools/formal/filter_client.sh out/opt-diagnostics/rtl/arty_top.v
```

Les [preuves ciblées](formal-report.md#dispersion-et-sondage-du-client-18-décembre-2026)
portent sur la dispersion et le masque de sondage. Le
[banc OpenSSL du client](server-cmac.md#signature-du-client-amont)
emploie un profil de simulation distinct, avec clés publiques et
xleave. Il vérifie en IPv4 et IPv6 le maintien du nonce pendant une
pause de 17 cycles, le rejet des origines incorrectes et l’acceptation
d’une extension signée avec mesure depuis le T1 confirmé.

Les huit tests de charge et d’horodatage du profil scindé reproduisent
les 38 mesures de la référence, avec 12 288 réponses pour 12 288
requêtes à 1 Gbit/s logique. La [limite de T3 sous trafic ICMP](#horodatage-sur-le-mii-simulé-à-100-mbits)
reste présente en mode classique. Le MII physique reste à 100 Mbit/s.

## Sélection NTP et chemin IPv6, 18 décembre 2026

La référence est le commit `6960346` avec quatre amonts français, les
1 024 clés de banc, la télémétrie UART de 59 mots et les erreurs ICMPv6.
Les deux mesures utilisent Vivado 2026.1 sur XC7A100T-1, le même fichier
de clés, le profil `--load-test` et 50 ps d’incertitude de hold sur les
trois horloges du MMCM. Le script produit aussi un rapport hiérarchique
`utilization_hier.rpt` pour identifier les ressources de chaque bloc.

### Changements matériels

- À 25 MHz, la sélection conserve six champs par amont dans des mémoires
  distribuées de quatre lignes. Le calcul de distance lit le candidat en
  cours. L’émission lit le gagnant sur le même port, y compris si le
  consommateur attend. Les bits de validité sont remis à zéro au reset.
  Les deux lectures simultanées des décalages et de la gigue restent en
  registres. Le calcul conserve sa borne de 545 cycles.
- À 50 MHz, le classificateur IPv6 conserve le descripteur en tête de file
  jusqu’au premier mot UDP et envoie directement les métadonnées au
  validateur UDP. Pour une erreur, il réutilise les adresses de réponse
  dans la citation du paquet. L’arbitrage avec les échos et la découverte
  des voisins conserve la priorité jusqu’au dernier mot accepté. Les
  requêtes NTP restent indépendantes de cette émission.

### Résultats après placement-routage

| Ressource | Référence `6960346` | RTL `25423e7` | Écart |
|---|---:|---:|---:|
| LUT totales | 41 359 | 40 729 (64,24 %) | −630 |
| dont LUT en mémoire | 1 749 | 1 941 | +192 |
| Bascules | 48 367 | 45 724 (36,06 %) | −2 643 |
| Slices occupées | 15 203 | 14 933 (94,21 %) | −270 |
| BRAM équivalentes de 36 Kib | 55 | 55 | 0 |
| DSP | 4 | 4 | 0 |

Le bloc de sélection passe de 4 005 à 3 420 LUT et de 3 328 à
2 180 bascules. Vivado y place les six mémoires dans 192 LUT. Les
chiffres globaux incluent aussi les changements de répartition de la
logique entre les modules après optimisation. Il reste 917 slices
entièrement libres, en plus de la capacité disponible dans les slices
partiellement occupées.

| Domaine | Setup avant | Setup après | Hold avant | Hold après |
|---|---:|---:|---:|---:|
| Horodatage, 100 MHz | +1,275 ns | +1,274 ns | +28 ps | +22 ps |
| Réseau, 50 MHz | +2,368 ns | +1,961 ns | +20 ps | +6 ps |
| Synchronisation, 25 MHz | +13,930 ns | +16,001 ns | +33 ps | +35 ps |
| Ensemble, traversées incluses | +1,198 ns | +1,093 ns | +18 ps | +6 ps |

Les marges de hold sont mesurées après application de l’incertitude de
50 ps. Le chemin de setup le plus serré relie le maintien du reset au
démarrage à une réplique du reset réseau. Celui de hold relie deux
bascules du registre à décalage `debug_uart/remaining`. Un changement
de l’instrumentation demande donc de revérifier ce chemin.

Les 75 285 nets à router sont entièrement routés. La somme des
violations de setup et de hold est nulle. Aucune extrémité interne
n’est sans contrainte. Les 2 668 extrémités analysées par le rapport
CDC sont classées sûres, y compris les quatre groupes MII signalés
pour absence d’horloge primaire commune. Les neuf avertissements DRC
sont identiques à la référence, avec un avertissement de configuration
de la tension et huit sur les registres de pipeline des DSP.

Vivado a généré `out/opt-network/vivado/arty_ntp_load.bit` et les
rapports dans `out/opt-network/vivado/reports/`. Cette image de banc
avec clés locales reste à qualifier sur carte.

### Vérifications reproductibles

La suite Rust réussit ses 1 097 tests, y compris celui de dérive à
±500 ppm, avec `cargo test --release -p ntp_fpga -- --include-ignored`.
Les 182 tests Python du client, du réseau et des outils de charge et
de diagnostic réussissent également.

Le banc Icarus rejoue les 1 994 événements de 473 scénarios sur le
Verilog généré du profil scindé. Il conserve les mémoires entre les
resets et bloque la sortie au-delà de 545 cycles une fois sur sept.
La référence et le candidat produisent tous les résultats attendus.
La [preuve par induction](formal-report.md#sélection-des-quatre-amonts-18-décembre-2026)
vérifie la conservation et la lecture des métadonnées des quatre amonts.
Le [banc OpenSSL](server-cmac.md#latence) vérifie séparément le démarrage
à froid et la réutilisation du SFD après la purge du cache xleave.
Le banc ICMPv6 compare chaque mot de 28 réponses avec le modèle Python.
Il couvre les deux côtés de la limite de citation de 1 280 octets, en
comptant les en-têtes, avec et sans fragment atomique. Il impose des
pauses en réception, une trame de contrôle concurrente et une sortie
disponible trois cycles sur sept.

```sh
iverilog -g2012 -s selection_tb -o out/selection.vvp \
  out/opt-network/rtl/arty_top.v rtl/hdl/tests/selection_tb.sv
vvp out/selection.vvp
python3 -m tools.mixed.check_icmp6_unreachable out/opt-network/rtl/arty_top.v
NATIVE32_STRESS_PACKETS=4096 cargo test --release -p ntp_fpga --test top_split32 -- \
  --nocapture gigabit_offered_load gigabit_icmp6_error_echo_and_nd \
  server_cmac_latency_at_mii server_t3_error_during_mixed_icmp \
  server_xleave_uses_confirmed client_t1_uses_confirmed_sfd_during_icmp_bursts
```

Le débit logique offert de 1 Gbit/s donne 4 096 réponses sur 4 096
requêtes classiques dans chacune des trois rafales IPv4, IPv6 et mixtes.
La durée entre le premier et le dernier SFD de sortie atteint la valeur
idéale en IPv4 et IPv6, et la dépasse de 280 ns sur toute la rafale mixte.
Ces simulations utilisent un modèle de source et de puits à 1 Gbit/s.
Le port MII de l’Arty reste à 100 Mbit/s.

### Horodatage sur le MII simulé à 100 Mbit/s

Les trois bancs de latence CMAC, de rafales ICMP et de xleave donnent
les mêmes mesures sur `6960346` et `25423e7`. Sans extension et sans
concurrence, la signature ajoute 6,60 à 6,64 µs entre les SFD de
réception et d’émission. L’écart absolu entre T3 et le SFD reste sous
20,03 ns pour les phases testées.

| Rafale ICMP | T3 classique moins SFD courant, 8 réponses par ligne | T3 xleave moins SFD précédent confirmé |
|---|---:|---:|
| IPv4 classique | −125,31 à −112,98 µs | +4,89 ns |
| IPv4 AES-CMAC | −118,51 à −106,34 µs | +4,89 ns |
| IPv6 classique | −123,27 à −111,27 µs | +4,89 à +5,12 ns |
| IPv6 AES-CMAC | −240,15 à −116,46 µs | +4,89 à +5,12 ns |

Une trame déjà en cours d’émission peut retarder le départ d’une
réponse dont le T3 classique est déjà écrit. Le mode entrelacé utilise
le départ confirmé de l’échange précédent. Côté client, l’écart du T1
confirmé est compris entre +4,89 et +5,12 ns dans les rafales testées.
Ces valeurs excluent le délai du PHY.

Le [rejeu du 30 décembre sur la version avec garde](reports/tx-guard-20261230/README.md#écart-résiduel-sous-contention-ordinaire) mesure jusqu’à 240,02 µs d’avance sur le T3 classique IPv6 signé. Les 16 réponses entrelacées reprennent le SFD antérieur à +4,889 à +5,122 ns près. Les scénarios ne franchissent aucune seconde intercalaire.

## ICMPv6 Port Unreachable, 18 décembre 2026

Le profil français à quatre amonts avec 1 024 clés de banc, extensions
AES-CMAC et diagnostic UART par association a été routé avec la réponse
ICMPv6 aux ports UDP fermés. Vivado 2026.1 applique 50 ps d’incertitude
de hold sur les trois horloges.

| Domaine | Marge setup | Marge hold |
|---|---:|---:|
| Horodatage, 100 MHz | +1,275 ns | +28 ps |
| Réseau, 50 MHz | +2,368 ns | +20 ps |
| Synchronisation, 25 MHz | +13,930 ns | +33 ps |
| Ensemble du design, traversées incluses | +1,198 ns | +18 ps |

| Ressource | Avant | Après | Écart |
|---|---:|---:|---:|
| LUT | 39 468 | 41 359 (65,24 %) | +1 891 |
| Bascules | 45 138 | 48 367 | +3 229 |
| BRAM équivalentes de 36 Kib | 54,5 | 55 | +0,5 |
| DSP | 4 | 4 | 0 |

Les 78 097 nets sont intégralement routés. La mémoire de citation de
512 mots de 32 bits occupe une RAMB18. Le rapport CDC ne relève aucun
endpoint analysé dangereux ou inconnu. Le chemin NTP n’attend pas
l’émetteur des erreurs ICMPv6, qui possède son propre arbitre.

La suite Rust compte 1 093 tests réussis, aucun échec et un test ignoré
par défaut. Le test long de dérive à ±500 ppm a été exécuté séparément
et réussit également. Les deux cœurs natifs vérifient les citations
complètes et tronquées, les fragments atomiques, les checksums et la
limitation des erreurs. Le test de sondage NTP sur un port erroné vérifie
que la réponse ICMPv6 conserve le sondage ouvert. Le bitstream est
généré. Le nouveau profil reste à vérifier physiquement sur l’Arty.
Rapports locaux dans `out/icmp6-unreachable/vivado/reports/`.



## Diagnostic par association, 18 décembre 2026

Le profil français à quatre amonts, 1 024 clés de banc et extensions
AES-CMAC (RTL du commit `343bee0`) a été routé avec la télémétrie
étendue à 59 mots UART. Vivado 2026.1 applique les mêmes 50 ps
d’incertitude de hold que pour l’image précédente.

| Domaine | Marge setup | Marge hold |
|---|---:|---:|
| Horodatage, 100 MHz | +1,765 ns | +23 ps |
| Réseau, 50 MHz | +2,153 ns | +27 ps |
| Synchronisation, 25 MHz | +16,540 ns | +23 ps |
| Ensemble du design, traversées incluses | +1,096 ns | +10 ps |

Le design utilise 39 468 LUT (62,25 %), 45 138 bascules, 54,5 tuiles
BRAM et 4 DSP. L’écart par rapport au profil précédent est de +441 LUT
et +1 102 bascules, dont le registre de sérialisation élargi.
Les 73 683 connexions sont intégralement routées. Aucun endpoint CDC
analysé n’est classé dangereux ou inconnu. Le bitstream a été généré.

Les sept tests du décodeur UART et du moniteur HDL sont réussis sous
Icarus, ainsi que les 110 tests Python du client NTP. Le collecteur
HTTP a été vérifié avec un flux simulé de 59 mots et avec le port série
physique de l’image de référence (44 mots). Les métriques spécifiques
aux associations restent à vérifier sur la carte après chargement du
nouveau profil. Rapports locaux dans `out/peer-diagnostics/vivado/reports/`.



## Image française et charge avec extensions signées, 18 décembre 2026

Le commit `343bee0` a été généré avec les quatre amonts français, les
1 024 clés de banc et les compteurs UART. Vivado 2026.1 a routé l’Arty A7-100T
avec les 50 ps d’incertitude de hold, puis le bitstream a été chargé par JTAG.

| Domaine | Marge setup | Marge hold |
|---|---:|---:|
| Horodatage, 100 MHz | +1,251 ns | +22 ps |
| Réseau, 50 MHz | +2,674 ns | +16 ps |
| Synchronisation, 25 MHz | +15,898 ns | +20 ps |
| Ensemble du design, traversées incluses | +1,251 ns | +9 ps |

Le design utilise 39 027 LUT (61,56 %), 44 036 bascules, 54,5 tuiles
BRAM et 4 DSP. Les 72 011 nets sont intégralement routés, sans erreur.
Le rapport CDC ne relève aucun endpoint analysé dangereux ou inconnu.

La carte a retrouvé la strate 2. Avant et après la charge, les échanges
classiques et xleave sont validés avec les clés 1 et 1 024, des extensions
de 16, 20, 24 et 28 octets, des chaînes de champs et des paquets IP de
1 500 octets. Les tags modifiés, mauvais identifiants, troncatures,
longueurs incohérentes et MAC limité à l’en-tête sont rejetés dans les
deux familles. Une requête intacte réussit ensuite.

La campagne charge utilise quatre groupes de taille identique (clair IPv4,
AES-CMAC IPv4 avec extensions, clair IPv6, AES-CMAC IPv6 avec extensions).
Le débit est calculé avec FCS, préambule et IFG, soit 145 octets en moyenne
par trame. Les paquets signés portent un champ de 16, 20, 24 ou 28 octets.

| Clients | Débit réel (Mbit/s) | Requêtes | Réponses | KoD RATE |
|---:|---:|---:|---:|---:|
| 1 024 | 4,64 | 4 096 | 4 096 | 0 |
| 16 384 | 34,76 | 65 536 | 65 536 | 2 806 |
| 16 384 | 69,42 | 65 536 | 65 536 | 7 833 |
| 16 384 | 96,91 | 131 072 | 131 072 | 47 875 |
| 16 384 | 96,82 | 131 072 | 131 072 | 56 493 |
| 16 384 | 96,81 | 983 040 | 983 040 | 532 002 |
| 16 384 | 99,14 | 983 040 | 983 040 | 552 931 |

Au total, 2 363 392 requêtes reçoivent une réponse, dont 1 181 696
réponses authentifiées dont le tag a été vérifié sur l’hôte. Le serveur
émet 1 163 452 réponses horaires et 1 199 940 KoD RATE. Aucun paquet
perdu, doublon, tag invalide, réponse désynchronisée ou abandon de
capture n’a été observé. Les compteurs UART ne signalent aucune erreur
FCS ni underrun MII. L’essai maximal de 99,14 Mbit/s dure 11,50 s.
Les extensions à la MTU sont vérifiées par sondages individuels.

Pendant les cinq premiers paliers, les 86 sondages signés xleave qui
aboutissent à une mesure présentent un écart T3 annoncé/T3 SFD corrigé
compris entre −5,13 et +15,37 ns. Les échantillons RATE ne produisent
pas de mesure. Cette observation repose sur le SFD confirmé par xleave.

Journaux locaux : `out/343bee0-arty/` (rapport Vivado, programmation,
`extensions.log`, `extensions-post-load.log`, `summary.csv`,
`stages.log`, `stages-long.log`, `uart.log` et `t3-sfd.csv`).


## Extensions authentifiées AES-CMAC côté serveur, 18 décembre 2026

Vivado 2026.1 a routé le même profil Arty A7-100T à quatre amonts que
la mesure précédente, avec deux amonts signés et deux classiques, xleave,
1 024 clés de banc côté serveur et les compteurs UART. Les marges intègrent
50 ps d’incertitude de hold.

| Domaine | Marge setup | Marge hold |
|---|---:|---:|
| Horodatage, 100 MHz | +0,912 ns | +23 ps |
| Réseau, 50 MHz | +1,858 ns | +14 ps |
| Synchronisation, 25 MHz | +16,743 ns | +32 ps |
| Ensemble du design, traversées incluses | +0,912 ns | +14 ps |

| Ressource | Avant | Après | Écart |
|---|---:|---:|---:|
| LUT | 42 676 | 42 343 (66,79 %) | −333 |
| Bascules | 46 281 | 46 502 | +221 |
| BRAM équivalentes de 36 Kib | 54,5 | 56,5 | +2 |
| DSP | 4 | 4 | 0 |

Les 77 975 nets sont intégralement routés. La nouvelle mémoire de blocs
CMAC représente deux BRAM36. Le rapport CDC classe les chemins analysés
comme sûrs. Les écarts de LUT incluent les effets de synthèse et de placement.
Les 1 089 tests Rust réussissent, trois restent ignorés, et les bancs MII
valident le CMAC des extensions jusqu’à la MTU, le rejet avant limitation,
la coexistence avec les requêtes courtes et le rejeu xleave. Le débit sous
charge sur carte reste à mesurer pour ce profil.

## AES-CMAC par association amont, 18 décembre 2026

Vivado 2026.1 a routé un profil Arty A7-100T à quatre amonts :
deux signés avec des clés distinctes et deux classiques (IPv4 et IPv6),
avec xleave, les secondes intercalaires, 1 024 clés de banc côté serveur
et les compteurs UART. Les marges incluent les 50 ps d’incertitude de hold.

| Domaine | Marge setup | Marge hold |
|---|---:|---:|
| Horodatage, 100 MHz | +0,778 ns | +40 ps |
| Réseau, 50 MHz | +1,791 ns | +18 ps |
| Synchronisation, 25 MHz | +16,963 ns | +31 ps |
| Ensemble du design, traversées incluses | +0,778 ns | +8 ps |

Le design utilise 42 676 LUT (67,31 %), 46 281 bascules (36,50 %),
54,5 tuiles BRAM (40,37 %) et 4 DSP. Les 78 579 nets sont intégralement
routés. Le bitstream de banc a été généré avec des adresses et des clés
de test. La suite Rust compte 1 089 tests réussis, aucun échec et trois
scénarios ignorés. La validation physique de ce profil reste à effectuer.

## Secondes intercalaires, 18 décembre 2026

Vivado 2026.1 a routé le profil Arty A7-100T aux quatre amonts
français avec les compteurs de charge et les 1 024 clés de banc.
Les marges incluent 50 ps d’incertitude de hold sur les trois
horloges MMCM.

| Domaine | Marge setup | Marge hold |
|---|---:|---:|
| Horodatage, 100 MHz | +1,266 ns | +17 ps |
| Réseau, 50 MHz | +2,164 ns | +24 ps |
| Synchronisation, 25 MHz | +13,893 ns | +26 ps |
| Ensemble du design, traversées incluses | +1,203 ns | +10 ps |

Le design utilise 39 298 LUT (61,98 %), 52,5 tuiles BRAM et 4 DSP.
Les 72 419 nets sont intégralement routés. La simulation du chemin
de correction 25/100 MHz observe un saut de −1 s après 349 ns pour
LI 1 et de +1 s après 329 ns pour LI 2. La mesure physique du délai
et la reprise après une coupure d’alimentation à la frontière restent
à qualifier.

## Extensions AES-CMAC côté client amont, 17 décembre 2026

Vivado 2026.1 a routé le profil Arty A7-100T avec authentification du
client amont en IPv4 et IPv6, UART de diagnostic et 1 024 clés de test
côté serveur. Le script applique 50 ps d’incertitude de hold sur chacune
des trois horloges MMCM avant le placement.

| Domaine | Marge setup | Marge hold |
|---|---:|---:|
| Horodatage, 100 MHz | +1,495 ns | +39 ps |
| Réseau, 50 MHz | +2,104 ns | +28 ps |
| Synchronisation, 25 MHz | +16,726 ns | +20 ps |
| Ensemble du design, traversées incluses | +1,090 ns | +10 ps |

Le design utilise 39 565 LUT (62,41 %), 54,5 tuiles BRAM (40,37 %) et
4 DSP. Le tampon des blocs reçus par le client occupe deux RAMB36.
Vivado a routé les 72 735 nets sans erreur.

## Date de référence et rafale ICMP, 16 décembre 2026

Vivado 2026.1 a routé deux générations TxHDL pour l'Arty A7-100T. La référence utilise le profil français avec 1 024 clés synthétiques et sans UART. L'image de carte reprend les 1 024 clés du banc et les compteurs UART `--load-test`. Les deux mesures intègrent 50 ps d'incertitude de hold sur les trois horloges MMCM.

| Chemins après routage | Référence setup / hold | Image de carte setup / hold |
|---|---:|---:|
| Horodatage, 100 MHz | +1,323 ns / +50 ps | +1,491 ns / +27 ps |
| Réseau, 50 MHz | +2,777 ns / +51 ps | +3,066 ns / +18 ps |
| Synchronisation, 25 MHz | +15,151 ns / +52 ps | +19,806 ns / +35 ps |
| Ensemble du design, traversées incluses | **+1,323 ns / +50 ps** | **+1,070 ns / +9 ps** |

L'image de carte utilise 37 767 LUT, 43 028 bascules, 52,5 blocs RAM de 36 Kib équivalents et 4 DSP. Les 70 965 connexions sont routées sans erreur. Aucun point interne ne reste sans contrainte. Les avertissements DRC concernent la configuration de tension et les étages de pipeline DSP. Les rapports CDC ne relèvent aucune traversée classée dangereuse ou inconnue. La différence de profil et de clés entre les images intervient aussi dans les résultats de routage.

La FIFO RX du cœur à horloges séparées passe de 512 à 2 048 mots. Sur la rafale comprise dans l'audit, les 12 pings valides et les 12 requêtes NTP reçoivent une réponse en simulation. Le pic atteint 1 762 mots, les 16 crédits RX sont récupérés et l'écart maximal entre l'espacement des T2 et celui des trames vaut 6,07 ns. Le chemin ICMP à un octet par cycle fixe toujours le débit soutenu.

### Coût du changement de profondeur RX

Sur le profil à quatre amonts, avec 1 024 clés de banc et les compteurs UART dans les deux images, la comparaison des points de contrôle routés `boot_fix` et `vivado_board_20261216` donne les valeurs suivantes.

| Ressource | Avant | Après | Écart global |
|---|---:|---:|---:|
| LUT | 37 793 | 37 767 | −26 |
| Bascules | 42 625 | 43 028 | +403 |
| BRAM équivalentes de 36 Kib | 51 | 52,5 | +1,5 |
| DSP | 4 | 4 | 0 |

L'extraction Vivado de la hiérarchie routée `u_top/core/rx_path/data` donne 37 → 28 LUT, 79 → 108 bascules et 1 → 2,5 BRAM équivalentes de 36 Kib. Le surcoût de 1,5 BRAM équivalente représente 1,11 point d'occupation du FPGA et correspond à tout l'écart de BRAM relevé au niveau de la carte. La rafale occupe 1 762 des 2 048 mots. Les écarts globaux de LUT et de bascules incluent les autres modifications RTL ainsi que les effets du placement.

L'image a été chargée en mémoire volatile par JTAG sur l'Arty. Le serveur a retrouvé la strate 2 avec LI 0 et le RefID `82.65.124.136`. Les douze échanges NTP de contrôle passent en IPv4 et IPv6, dont six en mode entrelacé. Ils couvrent le profil en clair et les clés de banc 1 et 1 024. La carte a répondu aux huit pings de contrôle et a émis cinq trames de télémétrie UART valides. La suite Rust compte 1 315 tests réussis, test long inclus. Les 165 tests référencés par RFC passent.

## Acquisition accélérée et démarrage de `xleave`, 15 décembre 2026

Mesure après routage sur Arty A7-100T avec Vivado 2026.1, le profil
français à quatre amonts, 1 024 clés de banc et les compteurs UART
`--load-test`. Les marges intègrent 50 ps d’incertitude de hold ajoutés
sur les trois horloges du MMCM.

| Chemins après routage | Setup minimal | Hold minimal |
|---|---:|---:|
| Horodatage, 100 MHz | +1,305 ns | +41 ps |
| Réseau, 50 MHz | +2,856 ns | +21 ps |
| Synchronisation, 25 MHz | +16,679 ns | +35 ps |
| Ensemble du design, traversées incluses | **+1,026 ns** | **+20 ps** |

Les 122 174 points contrôlés respectent les contraintes. Les 70 137
connexions sont routées sans erreur. Aucun point interne ne reste sans
contrainte. La marge de setup minimale se situe entre le registre de reset
à 100 MHz et sa réplique à 25 MHz. Les marges de hold les plus faibles
concernent les échantillons de 50 vers 25 MHz et les mots reçus de
100 vers 50 MHz. Ces marges restent propres à ce placement.

| Ressource | Avant (`9248664`) | Après | Écart |
|---|---:|---:|---:|
| LUT | 37 803 | 37 793 | −10 |
| Bascules | 42 623 | 42 625 | +2 |
| Blocs RAM de 36 Kib équivalents | 51 | 51 | 0 |
| DSP | 4 | 4 | 0 |
| Slices | 14 182 | 14 475 | +293 |

Vivado classe les 66 points de traversée MII comme sûrs. Les neuf
avertissements DRC persistent, huit sur les registres de pipeline DSP
et un sur les propriétés de tension de configuration.

## Quatre amonts français, 15 décembre 2026

Vivado 2026.1 a routé le [profil français du banc](bringup-debug.md#quatre-sources-françaises-de-stratum-1)
sur l'Arty A7-100T. Le serveur mixte utilise les mêmes 1 024 clés de test,
le même cache `xleave` et les mêmes compteurs UART que le profil ACOnet
de `078dfdf`. Les résultats incluent les 50 ps d'incertitude de hold du MMCM.

| Chemins après routage | Setup minimal | Hold minimal |
|---|---:|---:|
| Horodatage, 100 MHz | +0,943 ns | +9 ps |
| Réseau, 50 MHz | +1,921 ns | +27 ps |
| Synchronisation, 25 MHz | +15,256 ns | +21 ps |
| Ensemble du design, traversées incluses | **+0,943 ns** | **+9 ps** |

Les 122 165 points contrôlés respectent les contraintes. Les 70 278
connexions sont routées et aucun point interne ne reste sans contrainte.
Le reset à 100 MHz limite le setup. La marge de hold la plus faible
se situe entre `tail_reg[78]` et `head_reg[78]` de `time_network/a_chan`.
Il reste peu de marge pour un autre placement. Vérifier de nouveau le
timing après toute régénération, notamment avec un autre jeu de clés.

| Ressource | ACOnet | Quatre amonts | Écart |
|---|---:|---:|---:|
| LUT | 37 723 | 37 803 | +80 |
| Bascules | 42 548 | 42 623 | +75 |
| Blocs RAM de 36 Kib équivalents | 51 | 51 | 0 |
| DSP | 4 | 4 | 0 |
| Slices | 14 439 | 14 182 | −257 |

Vivado classe les 66 points de traversée MII comme sûrs. Les neuf
avertissements DRC restent les mêmes, huit pour les étages de pipeline
des DSP et un pour la tension de configuration.

## Cache entrelacé et télémétrie de charge, 15 décembre 2026

Vivado 2026.1 a routé le profil de charge sur l’Arty A7-100T
(`xc7a100tcsg324-1`). Il inclut l’amont ACOnet sans CMAC, le serveur
mixte avec 1 024 clés de test, la ROM de sous-clés, les deux partitions
du cache `xleave` et les [mesures UART](bringup-debug.md). Les marges
incluent les 50 ps d’incertitude de hold imposées au MMCM.

| Chemins après routage | Setup minimal | Hold minimal |
|---|---:|---:|
| Horodatage, 100 MHz | +1,734 ns | +56 ps |
| Réseau, 50 MHz | +3,598 ns | +52 ps |
| Synchronisation, 25 MHz | +15,678 ns | +50 ps |
| Ensemble du design, traversées incluses | **+1,287 ns** | **+50 ps** |

Le chemin de setup le plus contraint distribue le reset de 100 à 25 MHz.
Les 121 974 points contrôlés respectent les contraintes et les 70 150
connexions sont routées. Aucun point interne ne reste sans contrainte.
Les 63 points entre MII et horodatage et les trois points ajoutés par
les compteurs MII vers le réseau sont classés sûrs. Les neuf avertissements
DRC concernent toujours les DSP (8) et la tension de configuration (1).

| Ressource | Débogage `72de3a6` | Nouveau profil de charge | Occupation |
|---|---:|---:|---:|
| LUT | 36 728 | 37 723 | 59,50 % |
| Bascules | 40 318 | 42 548 | 33,56 % |
| Blocs RAM de 36 Kib équivalents | 17 | 51 | 37,78 % |
| DSP | 4 | 4 | 1,67 % |
| Slices | 13 720 | 14 439 | 91,10 % |

Les écarts incluent l’instrumentation de charge supplémentaire. La densité
des slices laisse moins de liberté au placement que le taux de LUT seul
pourrait le suggérer. Les prochaines optimisations de surface devront
comparer des profils à instrumentation identique.

Pour reproduire ce placement, utiliser un fichier de 1 024 clés de test
distinctes au [format Chrony](server-cmac.md). Les fichiers générés
contiennent les clés et leurs sous-clés.

```sh
cargo run --release -p ntp_fpga --bin top_gen -- out/mixed_rtl \
  --with-client --native32 --split-clocks --aconet-upstream \
  --cmac-server-keys=/chemin/prive/client.keys
vivado -mode batch -source tools/vivado/bringup_debug.tcl \
  -tclargs out/mixed_rtl out/mixed_load --load-test
```

## T1 confirmé et passage d’ère, 15 décembre 2026

Vivado 2026.1 a routé le profil de débogage Arty A7-100T
(`xc7a100tcsg324-1`) avec le [serveur mixte](server-cmac.md), 1 024 clés
de test, `xleave` et un amont ACOnet sans CMAC. Le script
[`bringup_debug.tcl`](../tools/vivado/bringup_debug.tcl) impose 50 ps
d’incertitude de hold sur les trois horloges internes. Les marges
ci-dessous incluent cette incertitude.

| Chemins après routage | Setup minimal | Hold minimal |
|---|---:|---:|
| Horodatage, 100 MHz | +1,613 ns | +11 ps |
| Réseau, 50 MHz | +4,198 ns | +8 ps |
| Synchronisation, 25 MHz | +18,473 ns | +34 ps |
| Ensemble du design, traversées incluses | **+1,434 ns** | **+8 ps** |

La marge de setup minimale se trouve sur la distribution du reset
de 100 à 50 MHz. La marge de hold minimale se trouve sur le canal
`rm_chan` à 50 MHz. Les 114 751 points contrôlés respectent les
contraintes de setup et de hold. Vivado ne signale aucun point interne
sans contrainte et les 67 123 connexions à router sont toutes routées.

Les quatre groupes de traversées MII asynchrones restent signalés par
Vivado. Le rapport CDC classe leurs 63 points comme sûrs et ne relève
aucune traversée dangereuse ou inconnue. Les neuf avertissements DRC
déjà présents sur `cbf2045` concernent les registres des DSP (8) et les
propriétés de tension de configuration (1).

| Ressource | `cbf2045` | Avec T1 confirmé et les trois corrections |
|---|---:|---:|
| LUT | 36 578 | 36 728 |
| Bascules | 40 040 | 40 318 |
| Blocs RAM de 36 Kib équivalents | 15,5 | 17 |
| DSP | 4 | 4 |

Le limiteur utilise les 32 bits des secondes. Le profil occupe 57,93 %
des LUT et 86,56 % des slices. Les essais du client amont avec CMAC ont
été réalisés en simulation IPv4 et IPv6. Ce placement ne mesure pas
cette variante.

## Études antérieures

L'[audit du cœur 32 bits à trois horloges](audit-fpga.md) classe les pistes
par priorité et détaille les preuves, les synthèses isolées et les chemins
critiques de 14 placements.

Le [profil 100/50/25 MHz optimisé](reports/split32/optimizations/README.md)
atteint les trois cibles sur le cœur et réduit les ressources de synthèse.
Les sections suivantes conservent les résultats historiques.

Cible : Arty A7-100T, `xc7a100tcsg324-1` (vitesse -1), `clk_sys` = 100 MHz (10 ns), horloges MII
`clk_rx` / `clk_tx` = 25 MHz (40 ns). Les études initiales ci-dessous
repèrent les chemins longs par la structure de la netlist et décrivent
ce qui a été raccourci avant la disponibilité de Vivado.

## Étude Forencich / Netnod / Taxi : essai non retenu

[Analyse et pistes suivantes](research-network.md), [mesures comparatives](reports/prefix-lanes/RAPPORT.md).
L'accumulation parallèle de checksum a atteint49.70MHz côté réseau mais
seulement90.09MHz pour l'horodatage sur le même placement. L'essai est retiré ;
son patch reste archivé. Le code actif conserve le RTL de référence `cef19dca`
et ses fréquences100.90/47.50/32.54MHz. Le réseau50MHz reste à atteindre.
Les nouveaux tests de checksum et de somme d'en-tête sont conservés.

## Horodatage100 / reseau50 / discipline25 (14 decembre 2026)

Le candidat `top_gen --with-client --native32 --split-clocks` selectionne
`ArtyBoardSplit32`. Le compteur discipline et la capture des SFD restent a
100MHz ; Ethernet/IP/UDP/NTP et les controles ARP/ICMP passent a50MHz ;
le filtre, la selection des pairs, le servo et l'etat NTP passent a25MHz.
Les trois horloges viennent du meme MMCM, a phase zero. Les mesures,
instantanes de temps, etats et commandes traversent des FIFO CDC explicites.
Un saut d'heure produit une seule impulsion dans le domaine rapide.

La regression de cette version passe626 tests, zero echec, un ignore.
Les trois profils de charge logique1Gb/s passent8192 requetes chacun,
soit24576 reponses. L'horloge de temps reste reellement a100MHz pendant
ces essais. Les fenetres historiques T1/T3 sont conservees, sans elargissement ;
les compensations de transport sont recalibrees pour les frontieres CDC.
Le Verilog et l'enveloppe MMCM passent l'elaboration ; un test Verilog
controle egalement l'application unique des sauts d'heure.

Les sources communes sont instanciees avec des registres/canaux types par
horloge (`net50`, `sync25`), sans duplication des algorithmes reseau/servo.
Les anciennes variantes restent disponibles. Les mesures physiques de ce
candidat sont resumees dans [le rapport archive](reports/split32/README.md) ; ne pas lui attribuer les
frequences des anciens candidats ci-dessous.

Le compteur de cette variante prepare le clamp et l'increment dans deux
registres100MHz. Les corrections de frequence prennent effet20ns plus tard ;
les ticks et les sauts gardent leur fonctionnement initial. Le client lit T1
dans un registre pendant la reception, avant les soustractions de CHK.
Le test du compteur couvre20000 cycles Rust et5000 cycles Verilog generes.

Les additions du compteur utilisent des blocs32bits avec retenues precalculees.
Le checksum
UDP4/6 est termine en trois etapes supplementaires ; ces cycles sont inclus
dans les compensations (IPv4 1.815us, IPv6 1.915us a50MHz). Le diviseur PHY
prepare son compte terminal un cycle avant, sans changer la periode MDC.


Placement-routage final du candidat :

- Reseau32bits : cible50MHz, Fmax47.50MHz, FAIL, marge-1.053ns
- Horodatage/compteur/PHY : cible100MHz, Fmax100.90MHz, PASS, marge+0.089ns
- MII RX : cible25MHz, Fmax134.44MHz, PASS, marge+32.562ns
- Filtre/selection/servo : cible25MHz, Fmax32.54MHz, PASS, marge+9.269ns
- MII TX : cible25MHz, Fmax133.51MHz, PASS, marge+32.510ns

Ressources : 50054LUT, 42095FF, 5BRAM36, 12DSP. Coeur seul ; modele nextpnr experimental, pas de signoff Vivado hold/IO/MMCM.

## Chemin NTP natif32 complet (14 décembre 2026)

`top_gen --with-client --native32` sélectionne `ArtyBoardNative32` :
Ethernet, IPv4/IPv6, UDP et NTP client/serveur traitent des mots32 en
réception **et** émission. Les canaux portent `data32/keep4/last/err` ;
les métadonnées et les checksums suivent des voies distinctes.
Les interfaces PHY MII et les branches de contrôle ARP/ICMP gardent leurs
moteurs octet. Aucun de ces adaptateurs ne sérialise le chemin NTP.
Les anciens modes restent disponibles ; le mode historique par défaut
n'est pas le candidat mesuré ici.

La régression passe **608 tests**, avec un test ignoré, zéro échec et zéro
erreur de contrat (21 avertissements). Les essais de charge du cœur complet
répondent à **512 requêtes IPv4, 256 IPv6 et 512 mixtes** offertes au débit
logique de 1 Gbit/s, sans perte ni doublon, avec contrôle CRC/IP/UDP.
Le PHY de substitution active cinq octets par huit ticks de5ns : ce test
ne prouve pas la tenue physique d'un MAC125MHz.
Le serveur traite une réponse en34cycles ; son hash conserve les mêmes
buckets grâce à deux voies radix4 de16étapes et une attente BRAM explicite.
La calibration MII25MHz conserve les fenêtres de tests : T1−20.0..+9.8ns,
T3−24.9..+10.0ns, hors PHY externe. Le CRC parallèle est vérifié par
évaluation symbolique GF(2) du RTL pour tous les mots et CRC initiaux32bits,
sur quatre longueurs ; ce n'est pas une preuve du système entier.

Synthèse : **44 422 LUT, 38 295 FF, 5 BRAM36 et 12 DSP**, soit +6206LUT
et +5012FF face au précédent hybride. Ce changement augmente le débit
architectural, avec un coût de surface. SYS 31.04 MHz (cible 50), RX 143.53 MHz (cible 25), TX 118.88 MHz (cible 25).
Le DP83848 de la carte reste10/100 ; le gigabit matériel nécessite un
MAC/PHY adapté et une nouvelle calibration des horodatages.
Voir `../../asic/full32/RAPPORT.txt` dans l'espace de travail pour les
journaux, identités RTL, limites et résultats physiques associés.

Essais du meme RTL a frequence reduite :50MHz passe les trois profils
NTP gigabit ;40MHz passe IPv6 mais echoue au debit IPv4/mixte ;33,3MHz
echoue sur les trois profils. Ces essais ne valident pas l'heure absolue
a frequence reduite. La separation reseau/temps/servo reste a implementer.

Mapping route : `-nocarry -nowidelut`, 48424 LUT, 38250 FF, 5 BRAM36, 12 DSP.
FF principales seulement ; contraintes de couplage LUT/FF relachees.
Pas de validation Vivado/hold/CDC/IO ni de MAC gigabit physique.

Le test prolonge a50MHz passe **8192requetes par profil**, soit
**24576reponses verifiees**. Le chemin critique du meilleur routage est
`core.sync.filter.cp[0] -> core.sync.filter.dv[74].CE` :32,2ns,
dont5,2ns de logique et27,0ns de routage. Il appartient au filtre NTP.
Le premier mapping route atteignait27,84MHz avec une limite dans
le calcul de dispersion de SyncState. Viser un domaine de calcul plus
lent est donc fonde ; cela ne valide pas encore un reseau50MHz separe.

## UDP RX natif32 et pipelines de validation (14 décembre 2026, mesure suivante)

`top_gen --with-client --transport32 --udp32` sélectionne les moteurs
UDP RX IPv4/IPv6 natifs32. Le checksum reçoit un mot par cycle sur une
branche parallèle ; trois étages élastiques finalisent la somme et seul
le dernier mot de données attend le verdict. Métadonnées et données ont
des canaux séparés. Les adaptateurs vers IP/NTP restent en octets, ainsi
que UDP TX : **la conversion réseau32 complète et le gigabit ne sont pas validés**.
Le build par défaut reste celui en octets.

Le checksum IPv4 utilise une somme repliée16 et un registre de mot avant
l'addition. Après le dernier octet d'en-tête, un cycle décide le checksum,
puis les métadonnées sont émises. Cela ajoute un cycle SYS avant le payload
par rapport à la variante transport32 précédente, sans réduire son débit
du corps à un octet/cycle. La sélection calcule la distance sur trois
étages dans ses quatre phases DIST existantes, sans cycle supplémentaire
par événement. Une saturation anticipée33 remplace les additions67 ;
l'équivalence exacte de la distance et de l'éligibilité est prouvée.

Idées adaptées de [Forencich](https://github.com/alexforencich/verilog-ethernet/blob/master/rtl/ip_eth_rx.v),
[Netnod](https://github.com/Netnod/nts/blob/master/src/rtl/nts_engine/nts_rx_buffer.v)
et [Taxi/Zircon](https://github.com/fpganinja/taxi/blob/master/src/zircon/rtl/zircon_ip_rx_ingress.sv).
Implémentation TxHDL indépendante ; aucun RTL tiers incorporé.

Placement-routage final, même nextpnr/chipdb/contraintes, graine2 :
**SYS 38.24 MHz (FAIL à100),
RX 74.49 MHz (PASS à25),
TX 89.34 MHz (PASS à25)**.
Routage terminé sans surutilisation. Contrôles conservés : transport32+servo
45,34 MHz ; IPv4 replié seul38,34 ; UDP32 intégré avant ces pipelines38,12
(contrôles en graine1). Aucune attribution causale d'un écart à un bloc isolé.
Ces estimations de setup ne remplacent pas une fermeture Vivado ou les
vérifications hold/CDC/E/S sur carte.

| Ressource | UDP32 intégré avant pipelines | UDP32 avec pipelines |
|---|---:|---:|
| LUT logiques | 37 046 | 37,068 |
| LUT mémoire | 1 148 | 1,148 |
| LUT totales | 38 194 | 38,216 |
| Bascules | 33 132 | 33,283 |
| BRAM36 | 5 | 5 |
| DSP48 | 12 | 12 |

Les deux pipelines coûtent22LUT et151bascules. La variante transport32+servo
précédente utilisait36 203LUT et30 924bascules : les moteurs UDP et les
adaptateurs ajoutent donc un coût net, sans économie de BRAM/DSP.

Validation : **502tests réussis,0échec,1ignoré**, contrats0erreur/17avertissements.
SAT checksum16 et distance33 PASS pour toutes les entrées ; BMC checksum/
compacteur12cycles, IPv4 32cycles, UDP32 24cycles, sélection20cycles PASS.
Sélection24cycles a expiré après180s ; aucune preuve non bornée du top.
Le bloc UDP seul traite256datagrammes48octets en22cycles/paquet sans
stalls. À50MHz,440ns seraient sous le budget fil IPv4 gigabit912ns ;
c'est un budget logique local, pas une validation physique50MHz ni gigabit.
Les tests intégrés de timestamps passent ; ils ne couvrent pas le PHY externe.

Artefacts de cette mesure : `../../asic/native32_udp_pipeline/RAPPORT.txt`,
`route_identity.json`, `critical_path_sys.txt`, `validation.json` et
`source_identity.json`. Les sections suivantes décrivent les étapes antérieures.

## Servo et transport 32 bits (14 décembre 2026)

`top_gen --with-client --transport32` sélectionne `ArtyBoardWithClient32`.
Le CDC RX et le tampon TX transportent des mots, avec conversions en octets
aux interfaces des moteurs de protocole et du MII. **Ce n'est pas encore
la conversion complète du chemin IPv4/IPv6/UDP/NTP en 32 bits.** Les débits
gigabit et les horloges GMII à 125 MHz ne sont pas validés. Le PHY actuel
reste limité au MII 10/100 ; le build de référence sans ce flag est conservé.

Mesure finale de cette variante : **SYS 45.34 MHz (FAIL à
100 MHz), RX 71.59 MHz (PASS à 25 MHz), TX 118.60 MHz
(PASS à 25 MHz)**. Routage complet sans surutilisation, même outil,
chipdb, contraintes et graine1 que la référence SYS40,24 MHz. Un seul placement ;
ce résultat ne constitue pas une fermeture Vivado. Validation : 481 tests
réussis, zéro échec, un ignoré ; T1 −20,0..+4,9 ns, T3 −20,3..+10,0 ns.
Voir `../../asic/native32/RAPPORT.txt` et `final_frequency_metrics.json`.
Le chemin critique est `core.ipv4_rx.payload_valid[0] -> core.ipv4_rx.pending_udp[0]` : 3.8 ns de logique et 18.2 ns de
routage. Le servo n'est plus le pire chemin global de cette réalisation.

Le servo échantillonne séparément la magnitude basse32, le complément haut32
et la retenue. Un état LOAD reconstitue la magnitude et initialise les
registres du multiplieur, en séparant leur commande de l'acceptation d'un
événement. Les seuils STEPT/PANICT utilisent l'intervalle non signé ouvert
`(K, -K)` au lieu de calculer la négation64 puis comparer. La porte de rejet
des petites pointes utilise une magnitude32, uniquement lorsque l'offset
ne dépasse pas STEPT. Les résultats numériques restent ceux du modèle de
référence ; le calcul dure `51 + poll` cycles (55 à 61), contre `50 + poll`.
Les événements ignorés et les pas de phase gardent leur calendrier.

Les timestamps RX restent capturés par le chemin SFD indépendant des données.
À SYS100/MII25, le transport TX ajoute 100 ns au chemin de données ; une
correction propre à cette variante alimente les prédictions T1/T3. Le biais
de capture SFD TX reste inchangé. Les essais balayent huit combinaisons de
phases et les deux familles IP ; cette calibration doit être refaite si les
horloges ou le MAC changent. Les mêmes scénarios de tests sont partagés avec
le transport de référence, y compris les annulations et débordements.

Les preuves des comparaisons de seuils portent sur toutes les entrées64.
La vérification séquentielle du servo est bornée à huit cycles ; elle n'est
pas une preuve complète du servo ni du top. Les artefacts de tests et de
placement/routage figurent dans `../../asic/native32/`.

## Suite de l'analyse ASIC : mémoire du limiteur

Le passage de `NtpServer::rl` en BRAM utilise le registre `rlq` existant et
ne modifie pas les cycles de traitement. La synthèse du top avec client
économise 2 242 LUT et réduit le fanout des huit bits bas de l'index de 512
à 4 (voir `resources.md` pour la méthode et les comptes complets).

Avec le modèle structurel ci-dessous, le pire chemin local de `core.server`
passe de 7,1 à 8,6 ns, notamment à cause du supplément de 1,5 ns attribué
à une sortie de BRAM. Le pire chemin du domaine système passe de 12,6 à
12,9 ns dans `core.client`. Ces chiffres utilisent le même
`synth_xilinx -family xc7 -top arty_top -flatten` avant/après, avec Yosys
0.71+243. Le modèle ignore la réduction réelle de fanout et le routage.
**Aucune fermeture temporelle FPGA à 100 MHz n'est démontrée ici.**
Un rapport Vivado après placement-routage reste nécessaire, notamment sur
la sortie BRAM et le chemin du client. L'analyse physique Nangate45 de
la version d'origine est une étude ASIC distincte : ses marges ne sont
pas transférables à l'Artix-7.

## Selection : coupure du chemin du signe

Le signe de `th_i - th_s` est capture dans le cycle de preparation `CMBI`
puis consomme apres `DIVW` dans `CMBM`. Les operandes et les index sont
constants pendant cet intervalle ; une assertion verifie cette correspondance
lors de l'usage. Les tests de selection couvrent les vecteurs de reference,
les valeurs extremes et le nombre exact de cycles par evenement.

Avec le meme modele structurel, le pire chemin vers `selection.nn` passe
de **6,6 a 4,0 ns**. Le chemin vers le registre `cmb_neg` vaut **3,8 ns**.
La dependance index -> soustraction du signe -> commande d'accumulateur
est ainsi repartie sur des cycles existants.

La synthese aplatie remappe aussi d'autres unites : l'indicateur global
systeme de cette version vaut **13,3 ns**, sur `core.client.st` vers la
memoire `m_fl`, contre 12,6 ns a l'origine. Cela interdit de deduire une
amelioration globale de Fmax du seul gain local de selection. Le chemin
serveur reste estime a 8,6 ns. Seul Vivado apres placement-routage permettra
de conclure sur les 100 MHz FPGA et de prioriser la prochaine correction.

## Objectif d'evolution vers le gigabit

La cible actuelle reste le PHY DP83848J en MII 100 Mbit/s, avec les
horloges reseau a 25 MHz et le coeur a 100 MHz. Pour conserver un chemin
interne de 8 bits par cycle en gigabit, l'objectif d'evolution est
**125 MHz avec un octet accepte par cycle**. Un chemin de 16 ou 32 bits
abaisse le minimum brut a 62,5 ou 31,25 MHz, mais demande de revoir les
parseurs, CRC, files et interfaces : elargir les seuls ports ne suffit pas.

Le RGMII gigabit utilise 4 bits DDR a 125 MHz. Le
[DP83848J actuel](https://www.ti.com/product/DP83848J) est limite a 10/100 :
le passage au gigabit requiert un PHY et une interface materielle adaptes.

Avant validation gigabit, il faudra verifier le debit avec de petits
paquets NTP consecutifs, les cycles entre requetes/reponses, les files et
le backpressure, puis les CDC et les horodatages SFD RX/TX a 125 MHz.
La base de temps du coeur est actuellement fixee par CLK_HZ = 100000000
dans rtl/src/clock.rs (INCR et MAXTRIM en dependent). Changer uniquement
l'horloge physique sans revoir cette configuration fausserait l'heure.
Cette section fixe un objectif d'architecture ; elle n'annonce pas une
compatibilite gigabit ni une fermeture temporelle a 125 MHz.

## Verification apres routage FPGA de la reference BRAM + signe

Un placement-routage du coeur stratum 2 avec client a ete termine sur
XC7A100T CSG324-1, avec nextpnr-xilinx 96bb068 et une graine de placement
egale a 1. Le routage finit sans conflit de ressources et son controle de
legalite est termine. Les douze DSP, quatre BRAM36 et trois BUFG sont
conserves ; les multiplieurs ne sont pas remplaces par des LUT.

| Horloge | Cible | Fmax rapportee apres routage | Verdict de ce flot |
|---|---:|---:|---|
| Systeme | 100 MHz | **36,59 MHz** | **Echec** |
| MII RX | 25 MHz | 136,20 MHz | Reussi |
| MII TX | 25 MHz | 88,45 MHz | Reussi |

Le pire chemin systeme part de ARP sha[40] et arrive sur le clock enable
de mac2[42], pour environ 27,3 ns : 1,2 ns de logique et 26,2 ns de
routage (valeurs arrondies). Plusieurs liaisons traversent une grande
partie du FPGA. Ce placement ne respecte donc ni 100 MHz ni l'objectif
futur de 125 MHz. Cela pointe un probleme de placement et de distribution
du controle d'apprentissage du cache ARP dans ce flot, pas un chiffre
de profondeur logique.

Le modele de delai nextpnr est experimental. Ce resultat concerne le
coeur arty_top avec ses pins et BUFG ; il ne valide pas l'enveloppe MMCM,
les BUFGCE, les delais complets d'E/S, le hold ou le fonctionnement sur
carte. **Ce n'est pas un verdict Vivado sur la frequence atteignable.**

Un contournement du [probleme DSP du routeur](https://github.com/gatecat/nextpnr-xilinx/issues/92)
retire uniquement deux connexions CARRYCASCIN non selectionnees et deux
MULTSIGNIN non utilises, dans une copie de la netlist d'implementation.
Les modes CARRYINSELREG=0, CARRYINSEL=000 et OPMODEREG=0, OPMODE=0000101
sont verifies avant suppression. Le RTL et les douze DSP sont conserves.
Les 62 avertissements de placement concernent des sorties de cascade DSP
sans utilisateur ; le seul avertissement de routage est l'echec a 100 MHz.

La version d'origine ne passe pas directement le packing de cet outil
(RAM256X1S non supportee). Les chiffres historiques obtenus avec les DSP
en LUT et une emulation de cette RAM ne constituent donc pas une mesure
avant/apres comparable a ce nouveau resultat.

### Essais supplementaires sur les chemins critiques

Trois variantes ont ete testees avec les memes outils, pins, graine 1 et
objectifs 100/25/25 MHz. Chacune passe les 442 tests RTL (1 ignore).

| Variante | SYS MHz | RX MHz | TX MHz | LUT totales |
|---|---:|---:|---:|---:|
| Reference BRAM + signe | 36,59 | 136,20 | 88,45 | 36 855 |
| ARP : controles SHA pre-calcules | 31,17 | 107,70 | 96,81 | 36 947 |
| ARP : prefixe d'en-tete pre-calcule | 35,12 | 119,46 | 59,56 | 36 879 |
| Prefixe ARP + contextes client SCAN/actif distincts | 36,73 | 85,59 | 81,78 | 37 048 |

Ces essais sont retires du code final : les deux premiers degradent la
frequence globale, le dernier ne gagne que 0,38 % sur une graine pour
193 LUT de plus. Ce faible ecart ne demontre pas une amelioration robuste.
Le code ARP/client est restaure a la reference mesuree.

Les chemins critiques se deplacent : ARP, puis etat du client vers
`cm_chan.head[24]` via les lectures de contexte et les echeances, puis
`v4p_chan.head[5]` vers CE `v4m_chan.head[123]` dans le dernier essai.
Ce dernier chemin vaut 27,2 ns, dont 25,2 ns de routage. La prochaine
correction a evaluer sous Vivado concerne la distribution du controle
et les chaines de validation/acceptation entre parseurs et FIFO : tampon
avec commande enregistree ou validation d'en-tete IPv4 enregistree,
avec verification du backpressure et conservation des timestamps.
Ces changements d'architecture ne sont pas implementes par ces essais.

### Decoupage du RTL en etages enregistres

La version suivante modifie quatre frontieres de commande :

- `Ipv4Rx` capture la destination du verdict dans `pending_icmp/udp` a la
  consommation du dernier octet d'en-tete. Les metadonnees sont emises au
  cycle suivant, avec l'adresse complete et le timestamp deja stockes.
  L'entree reste bloquee tant que les metadonnees ne sont pas envoyees.
  Cela retire la validation checksum/adresse du clock enable de la FIFO
  de metadonnees et de la commande d'acceptation de l'octet courant.
- `Ipv6Rx` fait de meme apres le quarantieme octet, en capturant aussi la
  classification solicited-node. L'adresse complete, le timestamp et cette
  classification restent stables jusqu'a l'emission des metadonnees.
- ARP capture un masque d'ecriture one-hot et les adresses de l'expediteur,
  puis ecrit le cache au cycle suivant. Les lectures et resolutions attendent
  pendant ce commit pour voir la nouvelle entree. `flush` annule une commande
  en attente et garde sa priorite sur les bits de validite du cache.
- Le client alterne preparation et decision en `SCAN`. Les cinq predicates
  d'action sont enregistres avant d'arbitrer l'acceptation des metadonnees.
  Le pointeur reste stable pendant la paire ; la priorite alterne seulement
  sur les cycles de decision. Une scrutation sans action prend huit cycles
  pour quatre slots, contre quatre auparavant. Le calcul de T1 reste au
  cycle de l'octet 40 de la requete ; le timestamp RX reste celui du paquet.

Sans stall, IPv4 et IPv6 ajoutent un cycle avant le premier octet utile et conservent
un octet par cycle pendant la charge utile. Les tests ajoutent des stalls
independants des deux sorties, des timestamps distincts et des paquets
invalides entre paquets valides. Le test ARP balaie les fronts de flush
autour de l'apprentissage afin de detecter une resurrection par le pipeline.
Les canaux TxHDL ont deja un `ready` enregistre (`~tail_v`) : ces etages
coupent les validations avant les commandes, plutot qu'une propagation
combinatoire de `ready` entre canaux. Les **447 tests RTL passent**.
La premiere version, sans coupure IPv6, a ete routee a 33,00 MHz systeme,
contre 36,59 MHz pour la reference. Son chemin critique est alors devenu
`ipv6_rx.edst[44]` vers CE `v6m_chan.head[104]`, 30,3 ns dont 28,9 ns de
routage. Elle ne constitue pas un gain global ; la mesure de la version
incluant IPv6 est conservee separement : **40,24 MHz systeme**, **82,08 MHz
RX** et **75,45 MHz TX** apres routage legal. Le systeme gagne **9,98 %**
sur la reference avec cette graine, mais manque toujours les 100 MHz. Le
modele reste experimental ; aucune robustesse sur plusieurs graines ni
validation Vivado/carte n'est annoncee.
Le nouveau chemin critique part de `servo.sel_valid` vers CE `servo.ma[61]`,
24,9 ns dont 4,1 ns de logique et 20,7 ns de routage. La prochaine coupure
doit donc traiter cette arithmetique/commande du servo. Les verdicts reseau
enregistres ne suffisent pas a fermer le top complet.
Les mesures de frequence de cette version doivent etre distinguees de la
reference BRAM + signe et des trois essais combinatoires ci-dessus.

### Architectures publiques a comparer pour la suite

- [NetTimeLogic NtpServer, sections 4.2.4 et 4.4.1](https://www.nettimelogic.com/resources/Ntp_Server_ReferenceManual.pdf) :
  adaptation PHY vers AXI32bits, coeur50MHz par defaut et horloges PHY
  distinctes. Exemple documente pour l'option d'elargissement du datapath.
- [Zircon RX ingress](https://github.com/fpganinja/taxi/blob/master/src/zircon/rtl/zircon_ip_rx_ingress.sv)
  et [parser](https://github.com/fpganinja/taxi/blob/master/src/zircon/rtl/zircon_ip_rx_parse.sv) :
  chemins parseur/checksum distincts, metadata en RAM emises par mots64bits.
  Piste pour reduire les bus de metadata IPv6 tres larges.
- [Forencich ip_eth_rx](https://github.com/alexforencich/verilog-ethernet/blob/master/rtl/ip_eth_rx.v) :
  en-tete stocke, valid enregistre, checksum16bits et sortie tamponnee.
- [Netnod RX buffer](https://github.com/Netnod/nts/blob/master/src/rtl/nts_engine/nts_rx_buffer.v)
  et [timestamp](https://github.com/Netnod/nts/blob/master/src/rtl/nts_engine/nts_timestamp.v) :
  BRAM64bits, checksum en plusieurs etages et construction NTP par blocs.

L'elargissement32bits, les descripteurs de metadata etroits et les changements
d'interface PHY restent a implementer et mesurer. Ces references n'etablissent
pas le debit gigabit ou la frequence atteignable par notre code actuel.

## 1. Méthode

Outil : `tools/estimate_timing.py` (Yosys natif via `pyosys`, comme `tools/estimate_resources.py`) :

```sh
tools/gen_verilog.sh
cargo run -p ntp_fpga --bin top_gen -- out/top_server
cargo run -p ntp_fpga --bin top_gen -- --with-client out/top_client
PATH=<venv>/lib/python3.13/site-packages/pyosys:$PATH <venv>/bin/python tools/estimate_timing.py -j 3 --json t.json
<venv>/bin/python tools/estimate_timing.py --compare avant.json apres.json   # tableau Markdown
```

Pour chaque `out/*.v` et pour les deux variantes du top (`out/top*/arty_top.v`, module `arty_top`,
sans l'enveloppe `arty_top_board`), l'outil lance `synth_xilinx -family xc7 -flatten`, lit la
netlist placée sur primitives (`write_json`) et calcule, **par domaine d'horloge**, le plus long
chemin registre → registre : nombre de niveaux de LUT, de `CARRY4`, de `MUXF7/F8`, registres de
départ et d'arrivée (`--path` donne la suite des cellules). Les chemins qui partent d'un port
d'entrée ou arrivent sur un port de sortie du module sont listés à part (dans le design complet ils
se prolongent dans l'unité voisine : c'est ce que montre l'analyse du top). Les chemins entre
domaines sont listés à part (« crossing »).

`ltp` de Yosys n'est pas utilisé : `ltp -noff` ne connaît que les bascules internes de Yosys
(`$dff`…) et, sur une netlist `synth_xilinx`, traverse les `FDRE` (essai sur un exemple de 3
registres : chemin rapporté de l'entrée `clk` à la sortie, à travers deux bascules).

### Modèle de délai (indicatif)

```
délai ≈ 1,0 ns (clock-to-q + setup) + 0,6 ns par niveau de LUT (logique + net moyen)
        + 0,1 ns par CARRY4 + 0,3 ns par MUXF7/MUXF8
        (+ 1,5 ns en sortie de BRAM ; DSP48E1 : A/B → M 2,0 ns, M/C/PCIN → P 1,3 ns,
         chaque étage coupé par son registre AREG/BREG, MREG, PREG)
```

Une lecture de LUT-RAM (adresse → donnée) compte pour un niveau de LUT ; la donnée stockée est
lancée par l'horloge d'écriture (une lecture dans un autre domaine est un croisement).

Seuils pour `clk_sys` (10 ns) : **critique** si l'estimation dépasse 8,5 ns ou si le chemin a plus
de 11 niveaux de LUT ; **à surveiller** entre 7 et 8,5 ns ; **OK** en dessous. Domaines MII :
budget 40 ns (critique au-delà de 34 ns).

### Limites (à lire avant les chiffres)

* Pas de placement, pas de routage, pas d'éventail (fanout) : le 0,6 ns par LUT est une moyenne.
  Un chemin de 8 LUT très chargé peut être plus lent qu'un chemin de 10 LUT local. Chemin
  « topologique », pas une analyse temporelle : ni setup/hold réels, ni incertitude d'horloge, ni
  skew (sauf la marge forfaitaire de 1 ns).
* **Additions en chaîne** : Yosys (`alumacc`) regroupe `a + b + c + …` en un arbre carry-save,
  Vivado garde une chaîne de retenue par `+`. L'outil lance l'étape `coarse` avec
  `alumacc -macc-only` pour reproduire le comportement de Vivado (`--yosys-macc` : l'arbre de
  Yosys, plus optimiste). Exemple : 19 additions de 16 bits en chaîne, 18 LUT + 23 CARRY4
  (14,1 ns) ; avec l'arbre de Yosys, 7 LUT + 6 CARRY4.
* **ABC9 privilégie la surface** : une égalité de 128 bits sort en chaîne de LUT5 (6 niveaux au
  lieu d'environ 4 avec Vivado) ; une soustraction de 64 bits suivie d'une comparaison peut sortir
  en LUT au lieu de la chaîne de retenue ; dans le top aplati (plus de 20 000 LUT), le même chemin
  interne d'une unité prend souvent 30 à 40 % de niveaux en plus que dans le module seul
  (`eth_tx` : `cnt → crc` 9 LUT seul, 13 LUT dans le top). **Les chiffres par module sont la
  référence** ; ceux du top servent à voir les chemins **entre** unités (canal registré → logique
  de l'unité → canal suivant), qui n'existent pas dans un module seul.
* Les DSP48E1 : Yosys décompose un produit large en tranches cascadées (PCIN) ; le modèle de délai
  du DSP est grossier (valeurs typiques de la vitesse -1).
* `rst` est un signal synchrone ordinaire (même domaine que chaque module) : il est compté.

## 2. Résultats par module (`clk_sys`, avant / après T5.3)

Pire chemin registre → registre de chaque module généré par `tools/gen_verilog.sh` ; en gras les
modules modifiés par T5.3. « Avant » : commit `3d4d1e7` (début de T5.3). Format : délai estimé
(niveaux de LUT / CARRY4).

| module | domaine | avant | après | verdict après | port → / → port, après |
|---|---|---|---|---|---|
| arp | clk | 5,8 (8/0) | 5,8 (8/0) | OK | 5,2 (7/0) |
| **clock_filter** | clk | 8,4 (6/38) | 7,4 (8/16) | à surveiller | 3,4 (4/0) |
| csum | clk | 5,0 (6/4) | 5,0 (6/4) | OK | 7,8 (10/8) |
| disciplined_clock | clk | 4,7 (2/25) | 4,7 (2/25) | OK | 6,2 (4/28) |
| eth_rx | clk | 4,6 (6/0) | 4,6 (6/0) | OK | 4,6 (6/0) |
| eth_tx | clk | 6,4 (9/0) | 6,4 (9/0) | OK | 5,2 (7/0) |
| fcs_check | clk | 4,0 (5/0) | 4,0 (5/0) | OK | 4,0 (5/0) |
| frame_counter | clk | 2,0 (1/4) | 2,0 (1/4) | OK | 1,6 (1/0) |
| frame_crc | clk | 4,0 (5/0) | 4,0 (5/0) | OK | 4,6 (6/0) |
| **icmp_echo** | clk | 7,0 (10/0) | 6,4 (9/0) | OK | 6,4 (9/0) |
| **icmpv6** | clk | 13,7 (17/22) | 7,1 (9/7) | à surveiller | 7,1 (9/7) |
| **ipv4_rx** | clk | 6,6 (7/14) | 6,4 (8/0) | OK | 6,4 (8/0) |
| ipv4_tx | clk | 7,1 (10/1) | 7,1 (10/1) | à surveiller | 7,7 (11/1) |
| ipv6_rx | clk | 5,8 (8/0) | 5,8 (8/0) | OK | 5,8 (8/0) |
| ipv6_tx | clk | 3,6 (4/2) | 3,6 (4/2) | OK | 3,6 (4/2) |
| mii_rx | clk_rx | 3,4 (4/0) | 3,4 (4/0) | OK | 3,4 (4/0) |
| mii_tx | clk_tx | 3,4 (4/0) | 3,4 (4/0) | OK | 2,8 (3/0) |
| nbr_cache | clk | 5,2 (7/0) | 5,2 (7/0) | OK | 5,2 (7/0) |
| **ntp_client** | clk | 8,8 (1/0) | 7,2 (10/2) | à surveiller | 8,4 (12/2) |
| ntp_clock | clk | 3,4 (0/24) | 3,4 (0/24) | OK | 1,0 (0/0) |
| ntp_demux | clk | 2,2 (2/0) | 2,2 (2/0) | OK | 2,2 (2/0) |
| ntp_server | clk | 5,0 (6/4) | 5,0 (6/4) | OK | 4,4 (5/4) |
| phy_init | clk | 4,0 (5/0) | 4,0 (5/0) | OK | 1,6 (1/0) |
| rx_path | clk_rx | 4,7 (6/1) | 4,7 (6/1) | OK | 4,0 (5/0) |
| rx_path | clk | 4,2 (5/2) | 4,2 (5/2) | OK | 4,0 (5/0) |
| **selection** | clk | 15,3 (23/5) | 7,5 (1/13) | à surveiller | 3,4 (4/0) |
| **servo** | clk | 10,0 (12/18) | 7,9 (10/9) | à surveiller | 7,9 (10/9) |
| **sync_state** | clk | 8,2 (0/0) | 7,6 (5/36) | à surveiller | 5,7 (4/23) |
| tx_arb | clk | 2,8 (3/0) | 2,8 (3/0) | OK | 2,8 (3/0) |
| **tx_path** | clk | 6,0 (8/2) | 5,2 (7/0) | OK | 4,6 (6/0) |
| **tx_path** | clk_tx | 5,2 (7/0) | 4,6 (6/0) | OK | 4,6 (6/0) |
| **udp4_rx** | clk | 8,8 (13/0) | 5,2 (7/0) | OK | 8,2 (11/6) |
| **udp4_tx** | clk | 7,2 (8/14) | 5,8 (8/0) | OK | 4,6 (6/0) |
| **udp6_rx** | clk | 9,2 (11/16) | 6,1 (7/9) | OK | 7,9 (10/9) |
| **udp6_tx** | clk | 8,0 (9/16) | 6,7 (7/15) | OK | 4,8 (5/8) |

Dernière colonne : pire chemin qui part d'un port d'entrée ou arrive sur un port de sortie du module
(il se prolonge dans l'unité voisine).

Chemins des modules modifiés, avant → après :

| module | avant : départ → arrivée | après : départ → arrivée |
|---|---|---|
| clock_filter | 8,4 (6/38) `sbit[0]` → `sres[76]` | 7,4 (8/16) `cp[0]` → `sres[0]` |
| icmp_echo | 7,0 (10/0) `pos[2]` → `st[1]` | 6,4 (9/0) `pos[3]` → `st[1]` |
| icmpv6 | 13,7 (17/22) `mdst[2]` → `acc[18]` | 7,1 (9/7) `odd` → `gd` |
| ipv4_rx | 6,6 (7/14) `acc[0]` → `f_icmp` | 6,4 (8/0) `pos[3]` → `dst[0]` |
| ntp_client | 8,8 (1/0) `rd1[63]` → `prod[51].PREG` | 7,2 (10/2) `st[3]` → `pos[0]` |
| selection | 15,3 (23/5) `st[2]` → `lv0` | 7,5 (1/13) `DSP.AREG` → `mp[65]` |
| servo | 10,0 (12/18) `mp[38]` → `tr[0]` | 7,9 (10/9) `tl[0]` → `sx` |
| sync_state | 8,2 (0/0) `DSP.AREG` → `p2_prod[51].PREG` | 7,6 (5/36) `p2_plo[0]` → `o_rds[0]` |
| tx_path | 6,0 (8/2) `rg2[12]` → `cptr[0]` | 5,2 (7/0) `rg2[11]` → `rb[0]` |
| udp4_rx | 8,8 (13/0) `pos[3]` → `st[1]` | 5,2 (7/0) `st[0]` → `st[1]` |
| udp4_tx | 7,2 (8/14) `ip_req_data[0]` → `hd[0]` | 5,8 (8/0) `len[11]` → `abort` |
| udp6_rx | 9,2 (11/16) `mdst[16]` → `acc[28]` | 6,1 (7/9) `odd` → `acc[28]` |
| udp6_tx | 8,0 (9/16) `acc[0]` → `hd[0]` | 6,7 (7/15) `acc[0]` → `hd[0]` |

## 3. Chemins entre unités (top aplati, `clk_sys`)

Pire chemin par instance d'unité (registre d'arrivée), top serveur `ArtyBoard` et top client
`ArtyBoardWithClient` ; les canaux registrés entre unités (`*_chan`) apparaissent sous leur nom.
Rappel : dans le top, ABC allonge les chemins de 30 à 40 % par rapport au module seul (§ 1).

**top_server/arty_top** (unités dont le pire chemin dépasse 8 ns après T5.3, ou dépassait 8,5 ns avant) :

| unité / canal | avant | après | verdict | pire chemin après |
|---|---|---|---|---|
| `core.i4p_chan` | 10,8 (14/14) | 10,2 (14/8) | **critique** | `core.v4p_chan.head[2]` → `core.i4p_chan.tail_v` |
| `core.u4p_chan` | 10,8 (14/14) | 10,2 (14/8) | **critique** | `core.v4p_chan.head[2]` → `core.u4p_chan.tail_v` |
| `core.ipv4_rx` | 10,8 (14/14) | 10,2 (14/8) | **critique** | `core.v4p_chan.head[2]` → `core.ipv4_rx.meta_valid` |
| `core.v4m_chan` | 10,8 (14/14) | 10,2 (14/8) | **critique** | `core.v4p_chan.head[2]` → `core.v4m_chan.head[0]` |
| `core.i4m_chan` | 10,8 (14/14) | 10,2 (14/8) | **critique** | `core.v4p_chan.head[2]` → `core.i4m_chan.tx_data[120]` |
| `core.n6p_chan` | 13,2 (17/20) | 10,1 (14/7) | **critique** | `core.udp6_rx.odd` → `core.n6p_chan.head[0]` |
| `core.v4p_chan` | 10,2 (13/14) | 9,6 (13/8) | **critique** | `core.v4p_chan.head[2]` → `core.v4p_chan.head[0]` |
| `core.n4p_chan` | 13,3 (16/27) | 9,6 (11/20) | **critique** | `core.u4m_chan.head[144]` → `core.n4p_chan.h1[0]` |
| `core.u4m_chan` | 9,6 (12/14) | 9,0 (12/8) | **critique** | `core.v4p_chan.head[2]` → `core.u4m_chan.tail_v` |
| `core.ie4p_chan` | 10,0 (13/12) | 8,9 (12/7) | **critique** | `core.i4p_chan.head[2]` → `core.ie4p_chan.head[0]` |
| `core.eth_tx` | 9,4 (14/0) | 8,8 (13/0) | **critique** | `core.eth_tx.cnt[8]` → `core.eth_tx.crc[15]` |
| `core.i6m_chan` | 8,8 (13/0) | 8,8 (13/0) | **critique** | `core.v6p_chan.head[3]` → `core.i6m_chan.tx_data[121]` |
| `core.p1_chan` | 8,3 (12/1) | 8,3 (12/1) | **critique** | `core.ipv4_tx.n[0]` → `core.p1_chan.head[0]` |
| `core.ie6p_chan` | 9,3 (12/11) | 8,3 (11/7) | à surveiller | `core.i6p_chan.head[2]` → `core.ie6p_chan.head[0]` |
| `core.i6p_chan` | 8,2 (12/0) | 8,2 (12/0) | **critique** | `core.v6p_chan.head[3]` → `core.i6p_chan.tail_v` |
| `core.u6p_chan` | 8,2 (12/0) | 8,2 (12/0) | **critique** | `core.v6p_chan.head[3]` → `core.u6p_chan.tail_v` |
| `core.ipv6_rx` | 8,2 (12/0) | 8,2 (12/0) | **critique** | `core.v6p_chan.head[3]` → `core.ipv6_rx.meta_valid` |
| `core.v6m_chan` | 8,2 (12/0) | 8,2 (12/0) | **critique** | `core.v6p_chan.head[3]` → `core.v6m_chan.head[0]` |
| `core.udp6_tx` | 8,3 (10/13) | 8,0 (9/16) | à surveiller | `core.udp6_tx.acc[0]` → `core.udp6_tx.hd[0]` |
| `core.icmp6` | 14,0 (18/22) | 7,7 (10/7) | à surveiller | `core.i6p_chan.head[2]` → `core.icmp6.gd` |
| `ram:core.tx_path.mem.0` | 11,4 (17/2) | 6,6 (9/2) | OK | `core.tx_path.wptr[0]` → `ram:core.tx_path.mem.0.0.WE` |
| `core.tx_path` | 10,2 (15/2) | 7,6 (11/0) | à surveiller | `core.tx_path.rg2[11]` → `core.tx_path.rb[0]` |
| `core.ef_chan` | 10,2 (15/2) | 7,0 (10/0) | à surveiller | `core.eth_tx.cnt[8]` → `core.ef_chan.head[3]` |
| `core.udp6_rx` | 8,6 (10/16) | 6,0 (7/8) | OK | `core.udp6_rx.odd` → `core.udp6_rx.acc[28]` |

**top_client/arty_top** (unités dont le pire chemin dépasse 8 ns après T5.3, ou dépassait 8,5 ns avant) :

| unité / canal | avant | après | verdict | pire chemin après |
|---|---|---|---|---|
| `core.sync.filter` | 14,4 (22/2) | 13,8 (21/2) | **critique** | `core.sync.filter.cp[0]` → `core.sync.filter.it[0]` |
| `ram:core.client.m_tm.0` | 11,7 (17/5) | 11,7 (17/5) | **critique** | `core.client.st[2]` → `ram:core.client.m_tm.0.0.WE` |
| `core.client` | 10,5 (15/5) | 11,1 (16/5) | **critique** | `core.client.st[2]` → `core.client.st[2]` |
| `ram:core.client.m_fl.0` | 11,1 (16/5) | 11,1 (16/5) | **critique** | `core.client.st[2]` → `ram:core.client.m_fl.0.0.DIA` |
| `core.cm_chan` | 10,5 (15/5) | 10,5 (15/5) | **critique** | `core.client.st[2]` → `core.cm_chan.head[0]` |
| `core.n6p_chan` | 13,1 (17/19) | 9,9 (13/11) | **critique** | `core.n6m_chan.tx_data[272]` → `core.n6p_chan.head[0]` |
| `core.ipv4_rx` | 11,3 (15/13) | 9,7 (13/9) | **critique** | `core.v4p_chan.head[2]` → `core.ipv4_rx.meta_valid` |
| `core.v4m_chan` | 11,3 (15/13) | 9,7 (13/9) | **critique** | `core.v4p_chan.head[2]` → `core.v4m_chan.head[0]` |
| `core.i4m_chan` | 11,3 (15/13) | 9,7 (13/9) | **critique** | `core.v4p_chan.head[2]` → `core.i4m_chan.tx_data[120]` |
| `core.i4p_chan` | 11,3 (15/13) | 9,7 (13/9) | **critique** | `core.v4p_chan.head[2]` → `core.i4p_chan.tail_v` |
| `core.u4p_chan` | 11,3 (15/13) | 9,7 (13/9) | **critique** | `core.v4p_chan.head[2]` → `core.u4p_chan.tail_v` |
| `core.n4p_chan` | 13,3 (16/27) | 9,5 (10/19) | **critique** | `core.u4m_chan.head[144]` → `core.n4p_chan.head[0]` |
| `core.v4p_chan` | 10,7 (14/13) | 9,1 (12/9) | **critique** | `core.v4p_chan.head[2]` → `core.v4p_chan.head[0]` |
| `core.ie4p_chan` | 10,0 (13/12) | 8,9 (12/7) | **critique** | `core.i4p_chan.head[2]` → `core.ie4p_chan.head[0]` |
| `core.i6m_chan` | 8,8 (13/0) | 8,8 (13/0) | **critique** | `core.v6p_chan.head[2]` → `core.i6m_chan.tx_data[121]` |
| `core.eth_tx` | 10,0 (15/0) | 8,8 (13/0) | **critique** | `core.eth_tx.cnt[8]` → `core.eth_tx.crc[19]` |
| `core.u4m_chan` | 10,1 (13/13) | 8,5 (11/9) | à surveiller | `core.v4p_chan.head[2]` → `core.u4m_chan.tail_v` |
| `core.p1_chan` | 8,3 (12/1) | 8,3 (12/1) | **critique** | `core.ipv4_tx.n[0]` → `core.p1_chan.head[0]` |
| `core.ie6p_chan` | 9,9 (13/11) | 8,3 (11/7) | à surveiller | `core.i6p_chan.head[2]` → `core.ie6p_chan.head[0]` |
| `core.ipv6_rx` | 8,2 (12/0) | 8,2 (12/0) | **critique** | `core.v6p_chan.head[2]` → `core.ipv6_rx.rem_rw[0]` |
| `core.i6p_chan` | 8,2 (12/0) | 8,2 (12/0) | **critique** | `core.v6p_chan.head[2]` → `core.i6p_chan.tail_v` |
| `core.u6p_chan` | 8,2 (12/0) | 8,2 (12/0) | **critique** | `core.v6p_chan.head[2]` → `core.u6p_chan.tail_v` |
| `core.v6m_chan` | 8,2 (12/0) | 8,2 (12/0) | **critique** | `core.v6p_chan.head[2]` → `core.v6m_chan.head[0]` |
| `core.udp6_tx` | 8,3 (10/13) | 8,0 (9/16) | à surveiller | `core.udp6_tx.acc[0]` → `core.udp6_tx.hd[0]` |
| `core` | 6,3 (3/35) | 8,0 (6/34) | à surveiller | `core.sync.state.p2_plo[0]` → `core.root_disp[0]` |
| `core.sync.selection` | 14,8 (21/12) | 7,5 (1/13) | à surveiller | `DSP.AREG` → `core.sync.selection.mp[65]` |
| `core.icmp6` | 14,0 (18/22) | 7,9 (11/3) | à surveiller | `core.i6p_chan.head[2]` → `core.icmp6.st[0]` |
| `ram:core.tx_path.mem.0` | 11,4 (17/2) | 6,6 (9/2) | OK | `core.tx_path.wptr[0]` → `ram:core.tx_path.mem.0.0.WE` |
| `core.sync.servo` | 10,5 (13/17) | 7,7 (9/13) | à surveiller | `core.sync.servo.ki3` → `core.sync.servo.fb[0]` |
| `core.ef_chan` | 10,2 (15/2) | 7,0 (10/0) | à surveiller | `core.eth_tx.cnt[8]` → `core.ef_chan.head[6]` |
| `core.tx_path` | 10,2 (15/2) | 7,6 (11/0) | à surveiller | `core.tx_path.rg2[12]` → `core.tx_path.rb[0]` |
| `core.sync.sel_chan` | 9,7 (12/15) | 3,5 (4/1) | OK | `core.sync.selection.el0` → `core.sync.sel_chan.tx_data[492]` |
| `core.udp6_rx` | 8,6 (10/16) | 5,8 (6/12) | OK | `core.n6m_chan.tx_data[272]` → `core.udp6_rx.acc[28]` |

## 4. Domaines MII (`clk_rx`, `clk_tx`, 25 MHz, 40 ns)

| logique | domaine | pire chemin estimé | verdict |
|---|---|---|---|
| `mii_rx` | `clk_rx` | 3,4 ns (4 LUT) | OK |
| `rx_path` moitié ClkRx (`ingress`, écriture de `data`, `ev`, `cred`) | `clk_rx` | 4,7 ns (6 LUT, 1 CARRY4) | OK |
| `mii_tx` | `clk_tx` | 3,4 ns (4 LUT) | OK |
| `tx_path` moitié ClkTx (lecture, `rgray`, `cpt`, `hq*`, événements SFD) | `clk_tx` | 5,2 ns (7 LUT) | OK |
| top serveur / client, tout `clk_rx` | `clk_rx` | 5,2 ns (7 LUT) | OK |
| top serveur / client, tout `clk_tx` | `clk_tx` | 6,4 / 5,8 ns (9 / 8 LUT) | OK |

Marge très large (budget 40 ns). Les entrées `eth_rxd`/`eth_rx_dv`/`eth_rx_er` vont directement
dans un registre de `mii_rx` et les sorties `eth_txd`/`eth_tx_en` sortent de registres de `mii_tx`
(IOB TRUE dans la XDC) : les chemins d'E/S sont contraints par les `set_input_delay` /
`set_output_delay` de `constraints/arty_a7_100.xdc` (10/30 ns en entrée, 10/0 ns en sortie).

## 5. Croisements d'horloge et contraintes

Croisements présents (relevés par l'outil dans le top et dans `rx_path` / `tx_path`) :

| croisement | mécanisme | registres |
|---|---|---|
| pointeur d'écriture `rx_path` (ClkRx → `clk_sys`) et pointeur de lecture (retour) | Gray, 2 bascules `ASYNC_REG` | `wgray_r1/r2`, `rgray_w1/w2` (`data`, `ev`, `cred`) |
| données de la mémoire de `rx_path` (écrite en ClkRx, lue en `clk_sys`) | protocole : lecture seulement derrière le pointeur Gray synchronisé | LUT-RAM `data.mem`, `ev.mem` |
| pointeur de lecture `tx_path` (ClkTx → `clk_sys`) | Gray, 2 bascules `ASYNC_REG` (`rg1`, `rg2`), puis binaire registré `rb` (T5.3) | `rgray → rg1 → rg2 → rb` |
| pointeur engagé `tx_path` (`clk_sys` → ClkTx) | poignée de main : `cx` stable pendant l'échange, requête `hreq` → `hq1/hq2` (2 bascules), `cpt` chargé depuis `cx`, accusé `hq3 → ha1/ha2` | `cx → cpt` (multi-bits, **faux chemin**) |
| données de la mémoire de `tx_path` (écrite en `clk_sys`, lue en ClkTx) | protocole : lecture seulement dans `[rptr, cpt)`, octets écrits avant l'engagement | LUT-RAM `mem` (chemin `mem → sent_last/busy/txf_chan`, 6-7 LUT) |
| événements d'horodatage TX (SFD, fin bonne / mauvaise, ClkTx → `clk_sys`) | bascule de basculement (toggle) + 2 bascules `ASYNC_REG` + détection de front | `sf1/sf2/sf3`, `ok1..3`, `bd1..3` |
| validation des horloges MII (`clk_sys` → `clk_rx`/`clk_tx`, enveloppe) | 2 bascules `ASYNC_REG` sur l'horloge libre (BUFG), puis BUFGCE | `rx_ce_s`, `tx_ce_s` |
| `locked` du MMCM → `clk_sys` | 2 bascules, remise à zéro asynchrone | enveloppe |
| `rst` vers les domaines MII | relâché pendant que les horloges MII sont arrêtées (séquenceur de l'enveloppe) | enveloppe |

Contraintes (lues dans `constraints/arty_a7_100.xdc` et `tools/vivado/top_timing.xdc`) :

* **Couvert** : `set_clock_groups -asynchronous` entre `clk_100` (et ses horloges générées :
  `clk_sys`, `clk_25`, `eth_ref_clk_fwd`), `eth_rx_clk` et `eth_tx_clk` (version de
  `top_timing.xdc`, qui inclut les horloges générées ; celle de la XDC carte ne nomme que
  `clk_100`). Tous les croisements ci-dessus sont donc exclus de l'analyse setup/hold, y compris
  `cx → cpt` (faux chemin voulu, documenté dans `tx_path.rs`) et les lectures de LUT-RAM d'un
  domaine à l'autre. Horloges primaires `clk_100` (10 ns), `eth_rx_clk`, `eth_tx_clk` (40 ns) ;
  `eth_ref_clk` en horloge générée sur l'ODDR. Gestion du PHY (`eth_mdc`, `eth_mdio`,
  `eth_rstn`) en faux chemin. `ASYNC_REG` posé par TxHDL (`#[async_reg]`, 26 registres dans le
  top serveur) et par l'enveloppe (4).
* **Ouvert** :
  1. `set_clock_groups` supprime toute contrainte, donc **aucune borne sur le décalage
     (skew) entre les bits des bus Gray** (`rgray`, `wgray`) **ni sur `cx → cpt`**. La pratique
     recommandée est de remplacer, pour ces bus, le groupe asynchrone par
     `set_max_delay -datapath_only` (une période de l'horloge de destination, voire moins) et
     `set_bus_skew` (une période de l'horloge la plus rapide). Même remarque pour les lectures de
     LUT-RAM entre domaines : le protocole suppose que la donnée est stable bien avant que le
     pointeur la rende lisible (au moins deux cycles de l'horloge de destination), ce qu'une
     contrainte `set_max_delay -datapath_only` sur ces chemins rendrait vérifiable.
  2. Front de capture TX du PHY (TODO de la XDC : figure 5-4 de SNLS250E), skew de carte et
     latence d'horloge côté PHY non modélisés.
  3. Le domaine `clk_25` (MMCM) ne sert que l'ODDR de `eth_ref_clk` : pas de chemin de données.
  4. Rien de tout cela n'a été passé dans Vivado : `report_cdc` et `report_methodology`
     (TIMING-*, CDC-*) restent à lancer.

## 6. Modifications (T5.3) et latences

Toutes les modifications gardent le comportement **bit à bit** (vecteurs de référence, modèles
Python, tests système inchangés et verts) ; certaines ajoutent des cycles à des séquenceurs qui
ont du temps libre (événements rares).

| unité | changement | latence |
|---|---|---|
| `csum.rs` | `pseudo_v4`, `pseudo_v6` et nouveau `sum8` en **arbres équilibrés** d'additions (profondeur 3 et 5 au lieu de chaînes de 6 et 19) ; nouveau `csum_ok(x)` = « `csum_fold(x) == 0xFFFF` » avec un seul repli (`x1` = 0xFFFF ou 0x1FFFE) | aucune |
| `udp6_rx` (`words8_into`), `udp6_tx`, `udp4_tx` | graines en arbres (via `sum8` / `pseudo_v4`) | aucune |
| `udp4_rx`, `udp6_rx` | verdict de somme du dernier octet calculé depuis `acc` seul (la graine n'est ajoutée que dans l'en-tête : même valeur là où il sert), `csum_ok` ; décodage de la position d'en-tête sur 3 bits (`pos` ≤ 7 dans l'état HDR) | aucune |
| `ipv4_rx`, `icmp_echo` | `csum_ok` | aucune |
| `icmpv6` | graines `pseudo_v6` en arbre ; comparaisons d'adresses 128 bits (cible locale, destination, sollicité, source nulle, multicast) **registrées** et lues un cycle plus tard (nouveaux états `CK0`, `RS0`) ; verdict du dernier octet du NS/NA registré (`gd`, appliqué en `CK0`) ; `mlen ≥ 8 / ≥ 24` registrés ; décodage des positions 0-3 sur 2 bits | **+1 cycle** avant la NA (« environ 7 cycles » après le dernier octet du NS) et avant la NS générée (environ 7 cycles après `resolve`) ; un NS refusé revient en GATHER un cycle plus tard |
| `selection` | comparateur de l'intersection en **pipeline à deux étages** (bords `e_*` registrés, comparaison `c_*` registrée ; compteurs mis à jour deux cycles après l'émission de la paire ; les paires de décision passent par le même pipeline, états `FINA`, `FINB`) ; distance racine : somme partielle registrée `rdx` (tout sauf `phi`, en arbre), `phi` ajouté en phase 3 | **+4 cycles** par événement : `event_cycles` et `MAX_EVENT_CYCLES` = **545** (au lieu de 541) |
| `clock_filter` | pointeur de tête du pair en cours dans un registre `hd` (copie de `p_head[cp]`, écrite à la prise) au lieu de la lecture de LUT-RAM ; racine carrée : `sres + sbit` remplacé par `sres | sbit` (`sres` est un multiple de `2·sbit` : aucune retenue) | aucune |
| `servo` | état `FIN` découpé : `FIN` écrit `freq`, **`FIN2`** écrit `tr = clamp(freq + s)` depuis le `freq` registré | **+1 cycle** : `process_cycles(p)` = 50 + p (54..60), nouveau `trim` en P + 50 + pn (test `cycles_per_event` mis à jour) |
| `sync_state` | `PHI × age` en deux produits partiels 32 × 16 (`p2_plo`, `p2_phi`, deux tranches DSP au lieu de quatre) ; étage 3 : `ceil48(T)` = `(dj + phi + ((plo + 2^48 − 1) >> 32)) >> 16` (exact) | aucune (toujours `E+3`) |
| `ntp_client` | `prod` = `iv × PHI_Q32` en deux produits partiels (`plo`, `phi`), `(prod + 2^32 − 1) >> 32 = phi + ((plo + 2^32 − 1) >> 32)` | aucune |
| `tx_path` | pointeur de lecture synchronisé converti en binaire **dans un registre** (`rb`) | le côté `clk_sys` voit la place libérée un cycle plus tard (`full` plus prudent) ; **latence TX inchangée** |

Pas de recalibrage : aucun changement ne touche la latence du chemin d'émission (`TX_LATENCY_V4/V6`,
règle T1 du client, formules de `udp4_tx`/`udp6_tx`) ni celle du chemin de réception
(`RX_STAMP_BIAS`, `TX_STAMP_BIAS`). Mesures après T5.3 (tests de mesure, MII à 25 MHz réels) :
`top.rs` `real_ratio_timestamp_error_over_eight_phases` : erreur T2 de 0 à +5,1 ns, erreur T3 de
+4,9 à +10,0 ns ; `top_client.rs` : T1 de −20,0 à +10,0 ns, T3 de −20,0 à +10,0 ns, toutes dans la
fenêtre −25..+10,5 ns des tests.

`disciplined_clock` : l'addition de 96 bits par cycle fait 2 LUT + 25 CARRY4, **4,7 ns** estimées
(le chemin `trim → acc` à travers le clamp : 6,2 ns). La chaîne de retenue de 96 bits tient
largement à 100 MHz (≈ 0,1 ns par CARRY4) : **pas de découpage**, `time` et ses propriétés
formelles sont inchangés.

Propriétés formelles : aucune `check!`/`assume!`/`cover!` modifiée. À re-prouver par
l'orchestrateur : `csum` (fonctions modifiées, pas l'unité), `ipv4_hdr_equiv` (inchangé, mais
`ipv4_hdr_cksum` n'a pas été touché), `tx_path` (`rs` est maintenant le registre `rb`, un cycle
plus ancien que la conversion de `rg2` : les `check!` qui lisent `rs` gardent leur sens, « le
pointeur de lecture synchronisé est en retard sur le vrai », mais l'induction peut demander un
lien entre `rb` et `rg2`).

## 7. Ce qui reste

Par ordre d'importance :

1. **Chemins entre unités dans le top** (12 à 14 niveaux de LUT estimés, 8 à 10 ns) : canal
   registré → décision de l'unité → canal suivant, surtout `ipv4_rx` (octet 19 : vérification de
   l'en-tête, somme, adresse, puis émission de la méta et poussée dans les canaux ICMP/UDP),
   `ipv6_rx`, le verdict du dernier octet de `udp4_rx` / `udp6_rx` (bit `err` du `last`, qui passe
   par la somme de l'octet courant), `icmp_echo`, `eth_tx` (`cnt → crc`). **Les mêmes unités
   seules restent sous 6,5 ns (8 à 9 LUT)** ; l'écart vient pour partie des canaux (2 à 3 niveaux
   de plus) et pour partie de la cartographie d'ABC dans le top aplati (§ 1). À confirmer dans
   Vivado. Si Vivado les confirme : (a) `ipv4_rx` : registrer la décision de l'octet 19 et émettre
   la méta un cycle plus tard (sans effet sur les horodatages, portés par la méta) ; (b) verdict
   UDP : tenir un accumulateur déjà replié (17 bits) à côté de `acc`, ou retarder la sortie d'un
   octet ; (c) solution générale : canaux TxHDL avec `ready` registré (tampon « skid ») sur les
   liaisons longues.
2. **Client, état SCAN** (top client) : lecture des LUT-RAM `m_fl` / `m_tm` du créneau → soustraction
   de 32 bits → comparaisons (échéances, intervalle de poll) → décision → écritures. 7,2 ns dans le
   module seul, 10,5 à 11,7 ns dans le top (les entrées de configuration s'y ajoutent). Découpage
   possible en deux cycles par créneau (lecture registrée, puis décision) sans effet sur T1 (pris
   à la construction de l'octet 40). Non fait ici : unité de 900 lignes, risque de régression
   pour un gain à confirmer.
3. **`clock_filter` dans le top client** (13,8 ns, 21 LUT, `cp → it`, état FIN : `t40 − tlast`
   lu en LUT-RAM puis test « plus récent ») : **artefact de l'outil**. Le chemin (`--path`) montre
   la soustraction de 64 bits cartographiée par ABC en une chaîne de 16 LUT5 au lieu de la chaîne
   de retenue (16 CARRY4) qu'il a dans le module seul (7,4 ns, 8 LUT + 16 CARRY4) ; Vivado utilise
   la chaîne de retenue. Attendu : environ 7 ns.
4. **À surveiller** (7 à 8,5 ns par module) : `servo` (`tl → sx`, comparaison de `el` = `now − tl`
   avec le seuil du poll, 7,9 ns), `sync_state` (étage 3, `p2_plo → o_rds`, 7,6 ns),
   `selection` (multiplieur 34 × 34 en DSP cascadés, 7,5 ns ; chemin du diviseur `st → dx`,
   7,3 ns), `clock_filter` (`cp → sres`, 7,4 ns), `ntp_client` (7,2 ns), `icmpv6` (verdict du
   dernier octet vers `gd`, 7,1 ns), `ipv4_tx` (`n → st`, 7,1 ns, non modifié).
5. **Croisements** : les points ouverts du § 5 (bornes de skew des bus Gray et de `cx → cpt`,
   lectures de LUT-RAM entre domaines, front de capture TX du PHY).
6. **Vivado** : lancer `tools/vivado/build.tcl`, puis comparer `report_timing_summary`
   (WNS / TNS, 10 pires chemins de `clk_sys`) à ce document ; `report_cdc` et
   `report_methodology` pour les croisements.

Ressources : les changements de T5.3 ne modifient pas la consommation de façon notable
(`tools/estimate_resources.py` sur les modules modifiés : `selection` −52 LUT / +219 bascules
pour le pipeline du comparateur et `rdx`, les autres à ±70 LUT et ±20 bascules) ;
`docs/resources.md` a depuis été remesuré (cartes complètes).

## 8. Vérifications faites après les modifications

`cargo test -p ntp_fpga` (tout, profil par défaut) vert ; `python3 -m unittest discover
tools/golden` et `tools/golden/ntpclient` verts ; `python3 tools/formal/contracts.py` : PASS
(seuls les numéros de ligne de `csum.rs` changent) ; `tools/gen_verilog.sh` sans erreur ;
`top_gen` (serveur et `--with-client`) : Yosys `read_verilog` + `hierarchy -check -top
arty_top_board` + `proc` + `check -assert` sans problème. Preuves formelles non relancées
(l'orchestrateur les refait, voir § 6).


## Placement/routage indicatif (nextpnr-xilinx)

Mesure sans Vivado, au commit `0cc611f` ; méthode et limites dans `tools/pnr/README.md`. Cœur `arty_top` seul (sans MMCM ni tampons d'horloge), toutes horloges visées à 100 MHz, XC7A100T.

| Carte | Graine | Fmax `clk` (système) | Fmax `clk_rx` | Fmax `clk_tx` |
|---|---:|---:|---:|---:|
| Serveur | 1 / 2 / 3 | 42,7 / 43,2 / 43,6 MHz | 181 / 148 / 142 MHz | 125 / 114 / 101 MHz |
| Stratum 2 (client) | 1 | 34,8 MHz | 79,7 MHz | 108,8 MHz |

- **Aucune carte n'atteint 100 MHz sur l'horloge système** avec cet outil. Les horloges MII sont visées à 100 MHz alors qu'elles tournent à 25 MHz : seul `clk` est à lire strictement ; `clk_rx` passe sur le serveur et manque sur la carte client à 100 MHz, ce qui reste très au-dessus de 25 MHz.
- Serveur, chemin critique de `clk` (23,4 ns, dont **21 ns de routage** pour 2,4 ns de logique, 11 étages de LUT) : registre d'indice de bucket du limiteur → lecture de la table `rl` (RAM distribuée) → chaîne de comparaisons → registre. Quelques liaisons de 4 à 6 ns traversent la puce : placement médiocre plus que logique profonde. Client : 24,5 ns de routage pour 4,2 ns de logique.
- Utilisation après remplacement des DSP par des LUT : serveur 25 879 LUT (20 %), 15 441 bascules (12 %), 526 CARRY4 ; client 58 522 LUT (46 %), 30 552 bascules (24 %), 1 862 CARRY4. Ces LUT sont plus nombreuses que l'estimation Yosys de `docs/resources.md` (éclatement de `RAM256X1S` en `RAM64M`, multiplieurs en LUT) ; les chiffres de ressources de référence restent ceux de `resources.md`.
- **Ce que cela indique** : le chemin du limiteur (`ntp_server`, accès à `rl` puis comparaison) est le premier à surveiller sous Vivado, avec les multiplieurs de la carte client ; un étage de registre après la lecture de `rl` est la première piste. Ce n'est pas une preuve d'échec : Vivado route généralement bien mieux, et les contraintes `tools/vivado/top_timing.xdc` ne sont pas appliquées ici.
