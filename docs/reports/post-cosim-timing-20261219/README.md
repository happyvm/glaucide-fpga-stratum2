# Placement-routage après les corrections de co-simulation

Vivado 2026.1 a placé et routé la révision `29099c5` sur l'Artix-7 XC7A100T-1
de l'Arty, avec le profil de charge utilisé lors de la campagne précédente
(quatre amonts français, 1 024 clés de test AES-CMAC, diagnostic de charge).
Le [rapport de co-simulation](../cosim-local-20261219/README.md) couvre les
corrections de cette révision. L'incertitude de hold de 50 ps est appliquée
aux trois horloges MMCM.

| Domaine | Fréquence | WNS (ns) | WHS (ns) |
|---|---:|---:|---:|
| Horodatage | 100 MHz | +2,332 | +0,022 |
| Réseau | 50 MHz | +2,958 | +0,022 |
| Servo/filtre | 25 MHz | +18,429 | +0,021 |
| Global, traversées incluses | — | +2,332 | +0,008 |

TNS et THS sont nuls. Les 66 612 nets à router sont tous routés et le rapport
CDC ne contient aucun endpoint classé Unsafe ou Unknown. Les contrôles DRC
du bitstream comptent zéro erreur et neuf avertissements (configuration de
tension et pipeline DSP).

| Ressources | Avant | Après | Delta | Occupation |
|---|---:|---:|---:|---:|
| LUT | 32 741 | 32 973 | +232 | 52,01 % |
| Registres | 42 473 | 42 688 | +215 | 33,67 % |
| Slices | 13 914 | 13 930 | +16 | 87,89 % |
| Tuiles BRAM | 54 | 54 | 0 | 40,00 % |
| DSP | 4 | 4 | 0 | 1,67 % |

La référence avant corrections est la [campagne de maintien de synchronisation](../selection-grace-20261219/README.md).
Le bitstream est généré localement sous `out/post-cosim-29099c5/vivado/arty_ntp_load.bit`.
SHA-256 `55852ab4e15e1c4634bfbb3dbde7d0dd508cca888059bdbdbee788243c878647`.
La programmation de la carte et les essais physiques de ce bitstream restent à effectuer.
