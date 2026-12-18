# Consommation de ressources (estimation)

Pour le profil français à quatre amonts et 1 024 clés sur l’Arty A7-100T,
voir les [mesures après routage avec Vivado](timing.md#sélection-et-redémarrage-du-filtre-18-décembre-2026).
Les estimations Yosys ci-dessous concernent des versions antérieures.

Cible : XC7A100T = **63 400 LUT**, 126 800 bascules, 135 BRAM36, 240 DSP.
Mesure : Yosys natif `synth_xilinx -family xc7` (sans Vivado), **estimation à ±15 %**, sans analyse de timing. Mesure historique au commit `0cc611f` (limiteur de débit, KoD, client complet, filtre, sélection, servo inclus).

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

## Variante de transport 32 bits et servo (14 décembre 2026)

Génération : `cargo run --release -p ntp_fpga --bin top_gen -- --with-client
--transport32 out/top32`. Le build sans `--transport32` garde le transport
octet de référence. **Les moteurs IPv4/IPv6/UDP/NTP restent en octets dans
les deux variantes** : le transport élargi ne constitue pas un chemin réseau
32 bits de bout en bout et ne valide pas le débit gigabit.

Synthèse du top élargi, mêmes outil/options que la mesure précédente :

| Ressource | Pipeline précédent | Transport 32 + servo |
|---|---:|---:|
| LUT logiques | 34 947 | 35 055 |
| LUT mémoire | 2 012 | 1 148 |
| **LUT total** | **36 959** | **36 203** |
| Bascules | 30 425 | 30 924 |
| BRAM36 | 4 | 5 |
| DSP48 | 12 | 12 |

Gain net : 756 LUT (2,05 %), contre 499 bascules et une BRAM36 de plus.
Le tampon TX contient 1024 mots de 35 bits : données32, nombre d'octets
moins un sur deux bits, et last. Il tient dans une BRAM36, dont la lecture
synchrone anticipe le mot suivant lors d'un transfert. Le témoin des bits
last utilisé par les assertions est absent de la netlist synthétisée.
Le CDC RX contient 512 mots avec données32/keep4/last/err. Le nombre de
mots réduit peut stocker moins de trames très courtes, mais conserve au
moins la capacité nécessaire à une trame maximale et les crédits de timestamps.

Artefacts : `../../asic/native32/resources.json`, `transport32.v`,
`source_identity.json` et `RAPPORT.txt`. La fréquence se lit sur le routage
final de cette variante, pas sur ces comptes de synthèse.

## Mesure après analyse ASIC : table du limiteur en BRAM

Référence avant modification : `ebbc926b659d01adf3aa9cd3adb2d2339eafb583`,
branche `opt/limiter-timing`. Top complet `ArtyBoardWithClient`, Yosys
`0.71+243` (`f67048a5f`), initialisations FPGA conservées.

L'étude ASIC a mis en évidence le poids des mémoires : 203 016 bits au total,
dont 131 072 pour `NtpServer::rl`. Sur FPGA, la lecture de cette table passe
déjà par `rlq`. L'attribut `ram_style = "block"` permet donc de réutiliser
cette lecture enregistrée dans quatre BRAM36, sans changer l'algorithme,
le nombre de compartiments ni les cycles de traitement des paquets.

| Top avec client | Avant | Après | Écart |
|---|---:|---:|---:|
| LUT logiques | 35 053 | 34 859 | −194 |
| LUT mémoire | 4 060 | 2 012 | −2 048 |
| **LUT total** | **39 113** | **36 871** | **−2 242 (−5,73 %)** |
| Bascules | 30 345 | 30 313 | −32 |
| RAMB36E1 | 0 | 4 | +4 |
| DSP48E1 | 12 | 12 | 0 |

Le fanout de chacun des huit bits bas de `server.bix` passe de 512 à 4
entrées de cellules. Les BRAM sont en mode `READ_FIRST`, conforme à la
lecture enregistrée de l'ancienne valeur lors d'une écriture simultanée.
L'initialisation à zéro par le bitstream est conservée.

Reproduction de la mesure actuelle (Yosys natif avec ABC) :

```sh
cargo run --release -p ntp_fpga --bin top_gen -- --with-client
# Le plafond permet de conserver les boucles d'initialisation des mémoires.
yosys -p 'read_verilog -unroll-limit 8192 out/top/arty_top.v; synth_xilinx -family xc7 -top arty_top -flatten; stat'
cargo test --release -p ntp_fpga
```

Il s'agit de ressources synthétisées, sans placement-routage FPGA. Le gain
de LUT et de fanout ne constitue pas une preuve de timing à 100 MHz : voir
`timing.md`. Les tableaux ci-dessous restent les mesures historiques du
commit indiqué et ne décrivent pas cette nouvelle version.

## Selection : signe enregistre avant l'accumulation

Le chemin critique ASIC d'origine part de `selection.ia` et arrive a
`selection.nn`. Le signe de la difference d'offsets est maintenant capture
dans `cmb_neg` en `CMBI`, avant la division existante. Les offsets, `sp`
et `ia` restent stables jusqu'a son usage en `CMBM`. Aucun etat ni cycle
n'est ajoute. Une assertion verifie le signe capture lors de l'accumulation.

| Top complet | LUT logiques | LUT memoire | LUT total | Bascules | BRAM36 | DSP |
|---|---:|---:|---:|---:|---:|---:|
| Origine `ebbc926` | 35 053 | 4 060 | 39 113 | 30 345 | 0 | 12 |
| BRAM seule | 34 859 | 2 012 | 36 871 | 30 313 | 4 | 12 |
| **BRAM + signe enregistre** | **34 843** | **2 012** | **36 855** | **30 314** | **4** | **12** |

Gain total : **2 258 LUT (5,77 %) et 31 bascules**, pour quatre BRAM36.
Le nouveau registre coute une bascule et la synthese economise 16 LUT
par rapport a la BRAM seule. Des multiplexeurs equilibres ont ete essayes
puis ecartes : +86 LUT sans amelioration du chemin cible vers `nn`.
La methode de mesure est identique a la section precedente.
Validation de cette reference : **442 tests reussis, aucun echec, un ignore**,
avec `cargo test --release -p ntp_fpga`, dont les cycles exacts de selection.

## Etages de commande IPv4, IPv6, ARP et ordonnanceur client

La version avec verdicts IPv4/IPv6 enregistres, commit ARP differe et decision
SCAN enregistree utilise **36 959 LUT** (34 947 logiques, 2 012 memoire),
**30 425 bascules**, **4 BRAM36** et **12 DSP** dans le top avec client.
Le surcout par rapport a la reference BRAM + signe est de **104 LUT et
111 bascules**, sans duplication de LUT-RAM. Le gain de LUT par rapport
a `ebbc926` reste de **2 154 LUT (5,51 %)**.

Les **447 tests passent**, sans echec, avec un test ignore. Les cinq
nouveaux tests verifient le debit utile et les timestamps IPv4/IPv6, des stalls
metadata/payload independants, la classification multicast IPv6 et le flush
autour du commit ARP.
Ces etages ajoutent des cycles internes : details et resultats physiques
dans `timing.md`. Les ressources seules ne demontrent pas les 100 MHz.

## Cartes complètes (niveau supérieur aplati, E/S et canaux compris)

| Carte | LUT logiques | LUT-RAM | **LUT total** | Bascules | BRAM | DSP | CARRY4 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `ArtyBoard` (serveur seul, 45 modules) | 16 258 | 3 420 | **19 678 (31,0 %)** | 15 441 (12,2 %) | 0 | 0 | 499 |
| `ArtyBoardWithClient` (stratum 2, 53 modules) | 35 130 | 4 060 | **39 190 (61,8 %)** | 30 313 (23,9 %) | 0 | 12 (5 %) | 1 765 |

Reproduction : `cargo run -p ntp_fpga --bin top_gen [-- --with-client] <dossier>`, puis synthèse de `arty_top.v` (sommet `arty_top`).

## Par module (synthèse isolée, sans optimisation inter-modules)

| Module | LUT | LUT-RAM | Bascules | DSP |
|---|---:|---:|---:|---:|
| selection | 5 094 | 0 | 3 213 | 4 |
| icmpv6 | 2 811 | 0 | 812 | 0 |
| ntp_client | 2 433 | 104 | 955 | 4 |
| clock_filter | 1 928 | 556 | 977 | 0 |
| ntp_server | 1 767 | 2 048 | 1 198 | 0 |
| servo | 1 279 | 0 | 440 | 0 |
| nbr_cache | 1 129 | 0 | 710 | 0 |
| arp | 1 035 | 0 | 771 | 0 |
| sync_state | 675 | 0 | 970 | 4 |
| udp6_tx | 663 | 24 | 495 | 0 |
| ipv6_rx | 618 | 0 | 475 | 0 |
| udp6_rx | 508 | 0 | 474 | 0 |
| tx_path | 503 | 768 | 274 | 0 |
| rx_path | 394 | 556 | 286 | 0 |
| ipv6_tx | 374 | 0 | 361 | 0 |
| udp4_tx | 354 | 24 | 251 | 0 |
| ipv4_tx | 323 | 0 | 200 | 0 |
| disciplined_clock | 279 | 0 | 97 | 0 |
| udp4_rx | 273 | 0 | 283 | 0 |
| eth_tx | 195 | 0 | 160 | 0 |
| ipv4_rx | 182 | 0 | 269 | 0 |
| tx_arb | 156 | 0 | 3 | 0 |
| icmp_echo | 155 | 0 | 189 | 0 |
| csum | 151 | 0 | 56 | 0 |
| phy_init | 145 | 0 | 124 | 0 |
| eth_rx | 115 | 0 | 175 | 0 |
| frame_crc | 95 | 0 | 32 | 0 |
| fcs_check | 84 | 0 | 153 | 0 |
| mii_tx | 49 | 0 | 36 | 0 |
| mii_rx | 25 | 0 | 31 | 0 |
| autres (compteurs, démux, horloge libre) | 28 | 0 | 114 | 0 |
| **Somme** | **23 820** | **4 080** | **14 584** | **12** |

La somme des modules isolés ne vaut pas le niveau supérieur : elle compte une seule fois chaque module, alors que la carte instancie par exemple deux voies UDP/IP et des canaux registrés. Les chiffres de référence sont ceux des cartes complètes ci-dessus.

## Évolution depuis la première mesure (T2.3)
- Serveur seul : 9 760 LUT (15,4 %) en T2.3, sans niveau supérieur → **19 678 LUT (31,0 %)** avec niveau supérieur, IPv6, limiteur de débit et KoD.
- `ntp_server` : le limiteur de débit (table de 4 096 × 32 bits, `rl`) coûte **2 048 LUT-RAM** à lui seul, soit plus de la moitié de la LUT-RAM du serveur.
- Avec client : `selection` (5 094 LUT, 3 213 bascules) est le plus gros module ; les 12 DSP viennent de `selection` (4), `ntp_client` (4) et `sync_state` (4).
- Aucun BRAM n'est utilisé : toutes les mémoires sont en RAM distribuée.

## Où gagner si besoin
- Les mémoires de `rl` (4 096 mots), `tx_path` (4 096 octets), `rx_path` (2 048 mots) et `clock_filter` sont en **RAM distribuée** (≈ 3 400 LUT-RAM sur la carte serveur). Un passage en BRAM36 libérerait ces LUT ; il demande une lecture registrée et une refonte des preuves associées.
- `selection` : ses 5 094 LUT et ses 3 213 bascules dominent la carte client ; un calcul séquentiel plutôt que parallèle réduirait la surface au prix de cycles (le chemin n'est pas critique).
- `icmpv6` (2 811 LUT) : comparaisons d'adresses 128 bits et graine de checksum à une seule étape (risque de timing, voir `docs/timing.md`).

## Limites
- Un placement/routage indicatif (nextpnr-xilinx) donne des chiffres d'utilisation et de Fmax différents : voir `docs/timing.md`, section « Placement/routage indicatif ».
- Ni MMCM, ni tampons d'horloge BUFG/BUFGCE, ni contraintes : le comptage final dépend de Vivado (`tools/vivado/README.md`).
- Les marges de timing à 100 MHz ne sont pas mesurées ici.
