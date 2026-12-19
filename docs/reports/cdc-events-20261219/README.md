# Optimisation des canaux événementiels inter-horloges

## Architecture

Les quatre traversées `samples`, `misses`, `status_cross` et `stamp_tx_cross` du profil 100/50/25 MHz utilisent le nouveau `EventCross` écrit dans `rtl/src/split_clock.rs`. Le producteur maintient le mot en tête de son canal jusqu'à l'acquittement synchronisé du destinataire. Ce mécanisme élimine la copie des données dans une mémoire FIFO de 16 mots. Les deux sens du contrôle ont chacun deux bascules `ASYNC_REG` ; le bus de données demeure contraint en timing entre les horloges MMCM liées. Les deux domaines disposent d'un reset commun dont la désactivation peut être décalée. Les flux de mots Ethernet, les timestamps RX, les snapshots de l'horloge et les commandes de discipline conservent leurs FIFO de 16 entrées. Le canal événementiel applique la contre-pression et autorise un seul événement en attente d'acquittement.

La fréquence de publication des états est désormais limitée par la traversée acquittée. `StatusSend` présente l'état courant lorsque son canal accepte une nouvelle transaction. Les confirmations TX arrivent au rythme des trames et `TxStampInput` consomme chaque événement disponible. La dépendance TxHDL et la substitution existante des canaux du générateur restent inchangées.

## Validation

- Suite Rust release : 995 tests réussis, zéro échec. Le test lent d'horloge ignoré par défaut a aussi été exécuté séparément et a réussi, pour 996 tests au total.
- 148 tests du système à horloges séparées réussis, comprenant les rafales Gigabit, CMAC, xleave, les pertes et retours d'amonts et les tests d'horodatage.
- Onze tests unitaires des domaines d'horloge réussis, incluant la conservation de 180 mots de 128 bits sur chacun de trois couples d'horloges avec contre-pression, et la cohérence des états publiés.
- Rejeu du Verilog généré : six bancs réussis (passage événementiel et snapshots d'état).
- `tools/formal/event_cross.sh` : PDR non borné PASS et couverture de trois transactions complètes atteinte au pas 59. Le banc vérifie l'instance TX générée de 140 bits à 100/50 MHz, avec des données et contre-pressions arbitraires, un producteur qui conserve la tête jusqu'à l'acquittement et un reset commun libéré dans les deux ordres possibles. Les propriétés portent sur l'absence de livraison en double ou d'acquittement prématuré, et l'intégrité de la donnée livrée.
- Vérificateur de contrats : zéro erreur, 18 avertissements.

## Placement-routage Vivado 2026.1

Comparaison avec le [profil précédent](../word-formal-migration/vivado.md) issu de `b9d9c52`. Même Arty XC7A100TC-SG324-1, quatre amonts français, 1 024 clés de test AES-CMAC, instrumentation UART `--load-test`. Incertitude de hold additionnelle de 50 ps appliquée avant le placement aux trois horloges MMCM. Le script `tools/vivado/bringup_debug.tcl` a généré le bitstream avec succès.

| Domaine | WNS avant (ns) | WNS après (ns) | WHS avant (ps) | WHS après (ps) |
|---|---:|---:|---:|---:|
| Horodatage 100 MHz | +1,542 | +2,606 | +23 | +25 |
| Réseau 50 MHz | +2,212 | +2,431 | +12 | +21 |
| Discipline 25 MHz | +16,796 | +17,734 | +22 | +29 |
| Global | +1,542 | +2,431 | +10 | +8 |

Le chemin critique 100 MHz est désormais interne à `time_network/a_chan`. Le chemin critique global de hold est la mémoire de `time_sync` vers son canal de sortie. TNS, THS et les nombres de points en échec sont tous nuls. Les 65 426 nets routables sont entièrement routés, sans erreur. Aucune traversée recensée par le rapport CDC n'est dangereuse ou inconnue, et les neuf avertissements DRC historiques sont identiques. La marge de hold globale demeure étroite de 8 ps après application du budget.

| Ressource | Avant | Après | Delta | Occupation après |
|---|---:|---:|---:|---:|
| LUT | 33 023 | 32 120 | -903 | 50,66 % |
| LUT de RAM distribuée | 2 001 | 1 525 | -476 | — |
| Registres | 42 074 | 41 792 | -282 | 32,96 % |
| Slices | 13 797 | 13 745 | -52 | 86,72 % |
| BRAM | 54 | 54 | 0 | 40,00 % |
| DSP | 4 | 4 | 0 | 1,67 % |

Le gain de LUT est de 2,73 % sur le design complet et de 23,79 % sur les LUT de RAM distribuée. La logique des anciennes instances FIFO `samples`, `status_cross` et `stamp_tx_cross` n'apparaît plus comme bloc mémoire significatif dans le rapport hiérarchique.

Le bitstream produit est `out/cdc-optimized-pnr/vivado/arty_ntp_load.bit`, SHA-256 `408562d6cbf9f9296392359ce469fe1134fd52236d472ef6eebce53a095415ba`. Les rapports complets sont dans `out/cdc-optimized-pnr/vivado/reports/`. Aucun chargement de ce bitstream n'a été effectué sur la carte pendant cette campagne.
