# Optimisation T3, filtre NTP et descripteur IPv6

Référence `f68daa4`, qui a déjà passé la campagne sur la carte Arty. La dépendance TxHDL reste à la même révision. Les changements sont dans les sources du projet et dans ses bancs de validation.

## Modifications

- Serveur NTP : le signe de la différence modulaire 64 bits est calculé directement à partir de la retenue des 63 bits de poids faible et des deux bits de signe. La détection d'égalité et l'incrément de remplacement sont effectués en parallèle. Le comportement KoD, xleave, la normalisation à la frontière d'ère et les cycles d'émission sont préservés.
- Filtre : le décalage pondéré par le rang utilise trois étages de décalage binaires. La somme de dispersion est bornée strictement par `MAXDISP = 2^36`, ce qui permet de stocker 36 bits utiles et de conserver les 32 bits fractionnaires. La valeur de sortie demeure sur 64 bits. Une assertion vérifie l'absence de débordement à chaque accumulation. Le filtre conserve son séquencement et ses mémoires distribuées.
- IP : `IpDesc32` passe de 529 à 472 bits. Pour IPv6, le descripteur conserve la classe de trafic, le flow label, l'indicateur de fragment atomique, l'identification et les bits réservés. La longueur, le protocole et le hop limit servent à reconstruire l'en-tête original dans la réponse ICMPv6. La réduction du canal UDP IPv6 spécialisé est de 393 à 336 bits par place, et celle du canal ICMPv6 interne de 330 à 294 bits par place. La validation IPv6 et la profondeur des FIFO sont inchangées.

## Validation

- 995 tests Rust actifs réussis, zéro échec. Le test lent d'horloge ignoré par défaut a passé sa réexécution séparée, soit 996 tests réussis au total. Les 148 scénarios du système à horloges séparées passent tous, notamment les 1 024 clés CMAC, xleave sous charge et les rafales ICMP.

- Les preuves SAT de `tools/formal/t3_filter_math.sh` utilisent les modules réellement générés. Elles comparent T3 avec son ancienne expression modulaire et vérifient la somme de dispersion par rapport à la référence 64 bits sous la borne exacte de chaque rang. Les deux passent.
- Les 33 codecs de métadonnées sont prouvés réversibles sur leur domaine et lorsque la file est vide. Les preuves existantes de dispersion, de calcul du poll et du premier événement après reset passent également.
- 196 117 cycles du moteur de discipline sont comparés à la référence générée à `f68daa4`, avec 432 résultats identiques dont 324 utilisables. Le banc inclut des resets, des valeurs extrêmes de poll et un saut d'horloge.
- Les 28 cas Verilog de citations ICMPv6 passent, y compris les fragments atomiques avec bits réservés non nuls. Le test Rust d'intégration vérifie également la citation intégrale et son checksum dans ces conditions.
- Le banc MII compare les variantes de canaux et de métadonnées sur 3 388 nibbles et leurs cycles. Les six réponses NTP (IPv4/IPv6, classique et CMAC), cinq réponses ICMP, trois rejets, deux polls amont et deux réponses tardives passent. Les quatre polls français à ports éphémères passent sur 1 104 nibbles identiques.

## Placement-routage Vivado 2026.1

Même profil XC7A100TC-SG324-1 avec quatre amonts français, 1 024 clés AES-CMAC de test et l'instrumentation `--load-test`. Le flux `tools/vivado/bringup_debug.tcl` applique les 50 ps d'incertitude de hold avant le placement.

| Domaine | WNS référence (ns) | WNS candidat (ns) | WHS référence (ps) | WHS candidat (ps) |
|---|---:|---:|---:|---:|
| Horodatage 100 MHz | +2,166 | +1,865 | +25 | +26 |
| Réseau 50 MHz | +3,269 | +3,348 | +22 | +16 |
| Discipline 25 MHz | +15,215 | +18,124 | +26 | +28 |
| Global | +2,166 | +1,865 | +22 | +16 |

Le chemin T3 du registre `t3p` vers la file de réponse passe de 16,414 à 13,980 ns de propagation, de 33 à 17 niveaux logiques et de 22 à 8 CARRY4. Sa marge de setup passe de +3,269 à +5,721 ns. Le chemin critique réseau est désormais le module ICMPv6 (21 niveaux). Le setup global diminue de 301 ps, principalement dans le routage de la FIFO de commandes à 100 MHz. Le setup réseau et celui de la discipline progressent. TNS et THS sont nuls et aucun point ne viole les contraintes temporelles.

| Ressource | Référence | Candidat | Delta | Occupation candidat |
|---|---:|---:|---:|---:|
| LUT | 31 741 | 31 543 | -198 | 49,75 % |
| LUT RAM distribuée | 1 525 | 1 497 | -28 | — |
| Registres | 40 547 | 40 282 | -265 | 31,77 % |
| Slices | 13 547 | 13 255 | -292 | 83,63 % |
| BRAM | 54 | 54 | 0 | 40,00 % |
| DSP | 4 | 4 | 0 | 1,67 % |

Les LUT du serveur passent de 4 401 à 4 298. Le filtre passe de 1 973 à 1 895 LUT, dont 28 LUTRAM libérées, et de 896 à 868 registres. Le canal UDP IPv6 `u6m_chan` utilise 674 registres contre 768, avec 13 LUT supplémentaires. Le gain global est de 292 slices, soit 2,16 % des slices précédemment occupées.

Les 63 163 nets routables sont entièrement routés. Le rapport CDC indique zéro chemin dangereux ou inconnu. Le DRC de bitstream conserve les neuf avertissements historiques et zéro erreur. Le bitstream est généré dans `out/t3-filter-ipv6/vivado/arty_ntp_load.bit` (SHA-256 `eee67666790c3499911878885625bfbf9f22f428ff10754d8dd03f94f793786d`). Le rapport T3 ciblé est dans `out/t3-filter-ipv6/t3-path.rpt`. La carte reste sur l'image validée précédemment.
