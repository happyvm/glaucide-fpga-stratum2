# Essais d'optimisation du profil 100/50/25 MHz

La référence est le [cœur routé archivé](../physical_metrics.json), à
100,90 MHz pour le temps, 47,50 MHz pour le réseau et 32,54 MHz pour
la discipline. Le profil de génération est `top_gen --with-client
--native32 --split-clocks`. Les résultats utilisent Yosys 0.71+243 et
nextpnr-xilinx 96bb068 sur xc7a100tcsg324-1, avec les mêmes contraintes de
fréquence et le même flot que la référence. Les deux graines de placement
utilisent la même netlist synthétisée. Les valeurs sont des estimations
du cœur isolé après routage. La validation Vivado sur carte reste à faire.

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
