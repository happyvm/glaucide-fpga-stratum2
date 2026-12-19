# Canaux événementiels, métadonnées et FIFO périodiques

La dépendance TxHDL reste inchangée. Le générateur Rust du projet sélectionne huit canaux locaux à une place, autour des traversées acquittées d'échantillons, de pertes d'amont, de statut et de confirmations TX. La logique de file présente un `ready` enregistré, conserve le mot jusqu'à sa lecture et remet ses données à zéro lorsqu'elle est vide. Une nouvelle transaction attend que l'entrée soit libérée. Les canaux de paquet gardent leurs deux places et leurs capacités de débit. Le banc de discipline a révélé une différence temporelle en réduisant également la file entre le filtre et la sélection sous une rafale d'échantillons ; cette file reste à deux places dans la réalisation finale.

Les codecs du générateur couvrent désormais 33 canaux (contre 22). Les nouvelles règles reconstruisent les MAC d'admission Ethernet, les EtherTypes des branches dédiées, les adresses IPv4 locales et les constantes de protocole et de longueur des sorties UDP/NTP. L'intégralité des adresses distantes, des ports variables, des horodatages et des longueurs IP avant validation est conservée. Les adresses de groupes IPv6 admises restent distinctes. Les FIFO périodiques de temps et de commandes passent de 16 à 8 entrées, avec les mêmes pointeurs Gray synchronisés. Les FIFO de données et de timestamps RX du réseau demeurent dimensionnées à 16.

## Validation

- 995 tests Rust actifs réussis, zéro échec. Le test lent d'horloge ignoré par défaut a passé sa réexécution séparée, soit 996 tests réussis au total. Les 148 scénarios du système à horloges séparées passent tous. Les 17 tests du générateur ont été réexécutés après le choix définitif des huit canaux.
- 33 codecs de métadonnées prouvés réversibles sur les domaines des producteurs, y compris les sorties à vide. Le banc MII active `CHECK_METADATA`, couvre les 33 producteurs et compare 3 388 nibbles et leurs cycles sur les variantes. Six réponses NTP, cinq réponses ICMP, trois rejets, deux polls amont, deux réponses tardives et quatre amonts français à ports éphémères sont vérifiés.
- Les 35 largeurs de files à deux places passent la preuve d'équivalence et les quatre largeurs de files événementielles à une place passent la preuve d'induction de leur contrat. Le banc aléatoire du canal passe pour 1, 140 et 438 bits, avec reset et contre-pression. Le banc de composition sur les quatre ponts réellement générés passe 720 transferts consécutifs sous blocages. La preuve PDR du pont TX et sa couverture passent aussi.
- Le banc du moteur de discipline compare 196 117 cycles et 432 résultats identiques, dont 324 utilisables. Il couvre un saut d'horloge, plusieurs valeurs de poll et des resets pendant le traitement.
- Les 11 tests ciblés d'horloges réussissent. Quatre scénarios de snapshots/commandes à huit entrées sont rejoués sur sept bancs Verilog, avec âge fixe, passage de l'ère NTP et synchronisation des corrections.
- Le vérificateur de contrats rapporte zéro erreur et 18 avertissements existants.

## Placement-routage Vivado 2026.1

Même profil Arty XC7A100TC-SG324-1, 4 amonts français, 1 024 clés de test AES-CMAC et l'instrumentation `--load-test` que le [placement-routage de référence à `871f744`](../cdc-events-20261219/README.md). Le flux ajoute les 50 ps d'incertitude de hold aux trois horloges MMCM avant le placement. Pour éviter d'attendre la compilation des tests, l'instance temporaire de la file `st` de la sélection a été rétablie à deux places dans le Verilog de l'essai. Une régénération ultérieure depuis le générateur final a confirmé l'identité octet par octet des quatre fichiers RTL et de leur liste de sources. Le SHA-256 de `arty_top.v` est `2d51f61e03258950c3034992dedd6ad04132c49800cbcf290cd9ac4ca45ac7fb`.

| Domaine | WNS avant (ns) | WNS après (ns) | WHS avant (ps) | WHS après (ps) |
|---|---:|---:|---:|---:|
| Horodatage 100 MHz | +2,606 | +2,166 | +25 | +25 |
| Réseau 50 MHz | +2,431 | +3,269 | +21 | +22 |
| Discipline 25 MHz | +17,734 | +15,215 | +29 | +26 |
| Global | +2,431 | +2,166 | +8 | +22 |

Le hold global progresse de 14 ps sur le budget déjà appliqué et se situe dans le chemin de métadonnées `n6m_chan` vers `s6m_chan` à 50 MHz. Le setup global recule de 265 ps, avec une amélioration de 838 ps du setup réseau. TNS, THS et le nombre de points en échec sont nuls. Les 63 680 nets routables sont entièrement routés. Le rapport CDC indique zéro chemin dangereux ou inconnu parmi les traversées recensées. Le DRC de bitstream conserve les neuf avertissements historiques et zéro erreur.

| Ressource | Avant | Après | Delta | Occupation après |
|---|---:|---:|---:|---:|
| LUT | 32 120 | 31 741 | -379 | 50,06 % |
| LUT de RAM distribuée | 1 525 | 1 525 | 0 | — |
| Registres | 41 792 | 40 547 | -1 245 | 31,98 % |
| Slices | 13 745 | 13 547 | -198 | 85,47 % |
| BRAM | 54 | 54 | 0 | 40,00 % |
| DSP | 4 | 4 | 0 | 1,67 % |

Les primitives des canaux recensés dans le rapport hiérarchique totalisent 7 981 LUT et 19 614 registres, contre 8 391 et 20 803 précédemment. La réduction globale est de 1,18 % des LUT, 2,98 % des registres et 198 slices. Le bitstream est disponible sous `out/event-channel-opt-final/vivado/arty_ntp_load.bit` (SHA-256 `71fa50c0d77da65f87d8c69cd46bfda7742f1e1650bb4d37645bb251d5b99ebd`). Les rapports détaillés sont dans `out/event-channel-opt-final/vivado/reports/`. La campagne n'a pas reprogrammé l'Arty.
