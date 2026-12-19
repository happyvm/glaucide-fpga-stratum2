# Placement-routage et validation sur carte — 19 décembre 2026

Vivado 2026.1, XC7A100TC-SG324-1, révision `b9d9c52`, profil Arty avec quatre amonts français, 1 024 clés de test AES-CMAC et instrumentation UART `--load-test`. La référence est le [profil natif 32 bits routé et testé](../native-control32-20261219/README.md) à la révision `755b714`, identique au Verilog produit par `d9a9db8`. Le flux `tools/vivado/bringup_debug.tcl` est commun aux deux essais. Il ajoute 50 ps d'incertitude de hold aux trois horloges MMCM avant le placement.

## Timing routé

| Domaine | Fréquence | WNS avant (ns) | WNS après (ns) | WHS avant (ps) | WHS après (ps) |
|---|---:|---:|---:|---:|---:|
| Horodatage | 100 MHz | +2,541 | +1,542 | +24 | +23 |
| Réseau | 50 MHz | +2,862 | +2,212 | +26 | +12 |
| Discipline | 25 MHz | +15,795 | +16,796 | +18 | +22 |
| Global, traversées incluses | — | +2,541 | +1,542 | +13 | +10 |

TNS, THS et nombre de points en échec sont tous nuls. Les contraintes temporelles spécifiées sont satisfaites. Les 66 066 nets routables sont routés intégralement, sans erreur. Le rapport CDC indique zéro chemin dangereux, inconnu ou sans `ASYNC_REG` parmi les traversées recensées. Le DRC de bitstream conserve les neuf avertissements de la référence et zéro erreur. La marge de hold globale est faible et justifie un nouveau contrôle après toute modification.

## Ressources

| Ressource | Avant | Après | Delta | Occupation après |
|---|---:|---:|---:|---:|
| LUT | 33 024 | 33 023 | -1 | 52,09 % |
| Registres | 42 075 | 42 074 | -1 | 33,18 % |
| Slices | 13 763 | 13 797 | +34 | 87,05 % |
| BRAM | 54 | 54 | 0 | 40,00 % |
| DSP | 4 | 4 | 0 | 1,67 % |

La suppression des anciens moteurs logiciellement accessibles a essentiellement réduit le code source. Le profil de production utilisait déjà les moteurs réseau natifs ; la variation des ressources physiques est marginale.

## Validation sur l'Arty

Le bitstream `out/word-migration-pnr/vivado/arty_ntp_load.bit` (SHA-256 `59f387d2907f8795e663a09902392e69ee31d23ddbc4e80805aedbd8796c1d50`) a été chargé par JTAG le 19 décembre 2026 à 16:54:23, heure locale. Vivado a confirmé `End of startup status: HIGH` et la programmation du XC7A100T. Le serveur a retrouvé la strate 2 et LI=0 en IPv4 et IPv6 dès 16:54:46, et les vérifications répétées jusqu'à 16:55:07 confirment les réponses de 48 octets, mode 4, VN4 et Origin correct. Après synchronisation, quatre pings IPv4 et quatre pings IPv6 ont tous reçu une réponse.

Rapports détaillés locaux dans `out/word-migration-pnr/vivado/reports/`. Le chargement JTAG est volatil.
