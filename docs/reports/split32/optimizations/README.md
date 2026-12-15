# Essais d'optimisation du profil 100/50/25 MHz

La [réduction des mémoires](memory.md) prolonge la version compacte
avec une FIFO RX en mémoire bloc.

La référence est le [cœur routé archivé](../physical_metrics.json), à
100,90 MHz pour le temps, 47,50 MHz pour le réseau et 32,54 MHz pour
la discipline. Le profil de génération est `top_gen --with-client
--native32 --split-clocks`. Les résultats utilisent Yosys 0.71+243 et
nextpnr-xilinx 96bb068 sur xc7a100tcsg324-1, avec les mêmes contraintes de
fréquence et le même flot que la référence. Les deux graines de placement
utilisent la même netlist synthétisée. Les valeurs sont des estimations
du cœur isolé après routage. La validation Vivado sur carte reste à faire.

## Version compacte retenue

Le profil 100/50/25 MHz conserve la préparation du saut. Il supprime une
file de descripteurs sur chacune des voies IP → UDP. Une seule conversion
alimente le récepteur UDP. En réception UDP, la destination est
reconstruite depuis l'adresse locale choisie à l'admission. La validation
IPv4 et IPv6 compare toujours l'adresse reçue. Le chemin ICMP conserve
l'adresse reçue, y compris pour le multicast. Les wrappers qui utilisent
les types IP historiques conservent leurs interfaces.

| Domaine | Cible | Fmax du cœur routé | Marge estimée |
|---|---:|---:|---:|
| Horodatage | 100 MHz | 103,25 MHz | +0,315 ns |
| Réseau | 50 MHz | 53,09 MHz | +1,164 ns |
| Discipline | 25 MHz | 33,73 MHz | +10,353 ns |
| MII RX | 25 MHz | 141,80 MHz | +32,948 ns |
| MII TX | 25 MHz | 119,62 MHz | +31,640 ns |

Ces cinq valeurs proviennent du même [placement-routage](r12timing.json),
avec la graine 2 pour le placement et le routage. Les six estimations
entre horloges internes respectent leurs budgets. Le Verilog routé porte
l'empreinte SHA-256
`14c902e2f9dbdc8067d78c0053eeebbe8421ca1ebbaab6822c36567ed9fdf9cb`.

| Ressource de synthèse | Référence | Version compacte | Économie |
|---|---:|---:|---:|
| LUT, mémoire distribuée incluse | 50 054 | 46 246 | 3 808 |
| Bascules | 42 095 | 38 266 | 3 829 |
| BRAM36 | 5 | 5 | 0 |
| DSP | 12 | 12 | 0 |

La régression Rust passe 628 tests, avec un test ignoré. Les profils de
charge IPv4, IPv6 et mixte traitent chacun 8 192 requêtes en simulation à
1 Gbit/s. La preuve du candidat de métadonnées confirme l'égalité des
descripteurs UDP émis par les classifieurs IPv4 et IPv6. Les fenêtres
d'horodatage MII restent celles couvertes par la régression.

Les essais intermédiaires sont dans le [comparatif](comparatif.md). La
fusion des files seule et la reconstruction des destinations sans la
préparation du saut ont réduit les ressources, avec des routages sous
50 MHz. Le résultat retenu combine ces changements avec les
optimisations du compteur qui avaient permis de tenir les fréquences.

Le placement-routage de la version compacte a été relancé en mémoire
après le passage du volume Linux en lecture seule. La netlist synthétisée
et l'entrée du placement ont été vérifiées par empreinte. Les résultats
portent sur le cœur avec nextpnr-xilinx. La validation Vivado du hold,
du MMCM et des entrées/sorties de la carte reste à faire.

## Réalisation avant la réduction des métadonnées

Le profil conserve ses trois horloges. L'incrément préparé est stocké
sur 38 bits puis étendu par des zéros. Le récepteur de commandes enregistre
le saut ou zéro à chaque cycle. La variante split utilise directement
cette valeur, ce qui retire la distribution de l'impulsion de la logique
d'addition. L'impulsion reste disponible pour signaler le saut. Le
compteur garde son accumulateur de 96 bits et son avance à chaque cycle.

| Placement / routage | Temps | Réseau | Discipline | Cibles |
|---|---:|---:|---:|---|
| 2 / 2 | 99,75 MHz | 50,27 MHz | 32,87 MHz | Temps à −0,025 ns |
| 2 / 3 | 102,75 MHz | 50,92 MHz | 30,85 MHz | Tenues |
| 2 / 5 | 109,59 MHz | 50,49 MHz | 32,34 MHz | Tenues |

Le placement est identique dans les trois essais. La graine de routage 3
donne les marges estimées de +0,268 ns pour le temps, +0,361 ns pour le
réseau et +7,585 ns pour la discipline. La graine 5 augmente la marge du
temps mais laisse +0,194 ns au réseau. Les deux réalisations respectent
les cibles MII et les six estimations de setup entre horloges internes.
Voir [les résultats complets](f123.json) et [le comparatif](comparatif.md).

Le Verilog routé porte l'empreinte SHA-256
`c68da571e6f513430048c87263c8413edf544b7f13bfc7166714644e83f38be4`.
Le cœur utilise **49 873 LUT et 42 056 bascules**, 5 BRAM36 et 12 DSP.
La différence avec la référence est de 181 LUT et 39 bascules.

La régression Rust passe **628 tests**, un test est ignoré. Les trois
profils de simulation à 1 Gbit/s passent 8 192 requêtes chacun. Le
masquage et l'arithmétique du compteur ont été confrontés par induction
au Verilog de référence avec la contrainte d'un saut nul hors impulsion.
Les tests du Verilog couvrent 5 000 cycles et les commandes de saut.
Le test Rust ajouté vérifie aussi que le bus de saut reste à zéro entre
deux impulsions.

Le placement utilise la graine 2 et le même flot hors routage que le
candidat de référence. À partir du `placed.json`, du script de
pré-routage et de la base du composant produits par ce flot, la commande
de routage est la suivante. La graine 5 permet de reproduire le second
résultat.

```sh
nextpnr-xilinx --chipdb xc7a100t.bin --json placed.json --no-pack --no-place \
    --pre-route preroute.py --freq 100 --timing-allow-fail --seed 3 \
    --write routed.json --log route.log
```

La validation impose ensuite `all_requested_frequencies_met` et une
dernière itération sans conflit ni erreur d'architecture. Les graines
et les empreintes exactes figurent dans les résultats. Ces mesures
portent sur le cœur avec nextpnr-xilinx. Le rapport Vivado sur carte,
le hold, le MMCM et les entrées/sorties restent à vérifier.

## Somme du préfixe IPv4 sur 20 bits

[Résultats et chemins critiques](f1.json)

| Variante et graine | Temps | Réseau | Discipline | LUT | Bascules |
|---|---:|---:|---:|---:|---:|
| Référence, 2 | 100,90 MHz | 47,50 MHz | 32,54 MHz | 50 054 | 42 095 |
| Somme IPv4 sur 20 bits, 2 | 84,84 MHz | 47,19 MHz | 32,75 MHz | 49 897 | 42 059 |
| Somme IPv4 sur 20 bits, 3 | 102,45 MHz | 49,22 MHz | 32,93 MHz | 49 897 | 42 059 |

Les économies de synthèse sont de 157 LUT et 36 bascules. La graine 3
donne le meilleur résultat simultané de ces trois réalisations, avec un
déficit réseau de 0,317 ns. La graine 2 régresse sur le réseau et le
temps. Le changement suffit à éliminer l'ancien chemin critique vers
`ipv4_rx.h_chan.tx_data[33]`. Le réseau est désormais limité par la
construction de l'en-tête IPv4 TX. Les deux chemins rapides partent du
signal de validation du saut.

Yosys a prouvé l'équivalence cycle par cycle des extracteurs générés
sous le contrat de flux `keep = 1111` pour les mots valides non finaux.
La régression Rust passe 627 tests, avec un test ignoré. Les trois profils
de charge gigabit répondent à 8 192 requêtes chacun. Les tests Verilog
vérifient également 5 000 cycles du compteur et l'application unique des
sauts. La charge gigabit simulée conserve la configuration de référence,
sans pairs amont, limitation de débit ni KoD.
