# En-tête IPv6 compact et fusion des files de métadonnées

Référence `8d1b357`, Arty XC7A100TC-SG324-1. Les changements sont effectués dans le générateur Rust du projet et dans un module RTL local. La dépendance TxHDL reste à la même révision. Le modèle Rust des unités réseau est inchangé.

## Implémentation

- Dans la configuration de carte, le canal d'en-tête IPv6 passe de 418 à 292 bits par place. Les 128 bits de destination sont remplacés par deux bits indiquant l'adresse link-local, l'adresse globale, le groupe solicited-node ou une destination étrangère. Les trois adresses reconnues sont reconstruites exactement. Une adresse étrangère se transforme en un représentant qui ne correspond à aucune des trois adresses. Les autres bits de l'en-tête, les indicateurs de troncature et la décision d'admission ultérieure sont préservés.
- Les chemins ICMPv4 (`i4m`), ICMPv6 (`i6m`) et UDP/IPv4 (`u4m`) comportaient deux files de métadonnées de deux places séparées par une conversion sans état. Le générateur les remplace par trois files locales de quatre places, respectivement de 168, 266 et 168 bits. Deux compteurs d'occupation logique préservent les deux frontières de handshake. Les données résident dans une RAM distribuée commune et le mot visible est enregistré. La capacité, le comportement sous contre-pression et les cycles des transactions restent identiques. Les files de données des paquets et les traversées d'horloges gardent leur organisation.

## Validation

- 978 tests actifs du modèle Rust inchangé ont été rejoués à partir des exécutables de référence. Les 148 scénarios à horloges séparées passent tous, dont le test des 1 024 clés et xleave sous charge. Avec les 17 tests du générateur recompilé et le test lent d'horloge réexécuté séparément, le total est de 996 tests réussis, zéro échec.

- Les 17 tests du générateur recompilé passent.
- Preuve PDR sans borne des trois propriétés de la file fusionnée (ready, valid et données) par rapport à deux files enregistrées successives, avec entrées, stalls et resets arbitraires. La preuve porte sur deux bits indépendants, les datapaths n'ayant aucune interaction entre bits. Le module réellement émis est utilisé.
- 32 codecs de métadonnées passent la preuve d'équivalence de leurs entrées valides et de leurs sorties vides. Une preuve exhaustive supplémentaire sur l'en-tête IPv6 montre que les trois comparaisons d'adresse du classificateur restent identiques pour les 128 bits arbitraires et que les autres bits restent exacts. La preuve de la file standard a également été relancée pour les 31 largeurs émises.
- Le banc MII compare les variantes de génération au canal TxHDL de référence, en cycles et données. 3 388 nibbles identiques pour six réponses NTP IPv4/IPv6 classiques ou signées, cinq réponses ICMP, six rejets, deux polls amont, deux réponses tardives. Les rejets incluent des destinations proches des adresses link-local, globale et solicited-node, et l'adresse nulle. Quatre polls amont français à ports éphémères produisent 1 104 nibbles identiques. Les 28 cas Verilog de citation ICMPv6 passent aussi.

## Placement-routage Vivado 2026.1

Même profil à 100/50/25 MHz que la référence, avec quatre amonts français, 1 024 clés AES-CMAC de test, instrumentation `--load-test` et les 50 ps d'incertitude de hold appliqués avant le placement.

| Domaine | WNS référence (ns) | WNS candidat (ns) | WHS référence (ps) | WHS candidat (ps) |
|---|---:|---:|---:|---:|
| Horodatage 100 MHz | +1,865 | +2,289 | +26 | +15 |
| Réseau 50 MHz | +3,348 | +3,263 | +16 | +22 |
| Discipline 25 MHz | +18,124 | +15,205 | +28 | +27 |
| Global | +1,865 | +2,289 | +16 | +9 |

Toutes les contraintes temporelles sont respectées, TNS et THS sont nuls. Le setup global progresse de 424 ps, les marges réseau et discipline diminuent respectivement de 85 ps et 2,919 ns.

| Ressource | Référence | Candidat | Delta | Occupation candidat |
|---|---:|---:|---:|---:|
| LUT | 31 543 | 31 552 | +9 | 49,77 % |
| LUT RAM distribuée | 1 497 | 1 805 | +308 | — |
| Registres | 40 282 | 38 695 | -1 587 | 30,52 % |
| Slices | 13 255 | 13 143 | -112 | 82,92 % |
| BRAM | 54 | 54 | 0 | 40,00 % |
| DSP | 4 | 4 | 0 | 1,67 % |

La RAM distribuée remplace une partie des registres, et 299 LUT de logique sont libérées. Le total des LUT progresse de 9, les slices diminuent de 112 et les registres de 3,94 %.

| Canaux comparés | LUT avant | LUT après | Registres avant | Registres après |
|---|---:|---:|---:|---:|
| En-tête IPv6 | 582 | 635 | 646 | 394 |
| Deux files ICMPv4 fusionnées | 102 | 77 | 388 | 104 |
| Deux files ICMPv6 fusionnées | 433 | 375 | 812 | 210 |
| Deux files UDP/IPv4 fusionnées | 164 | 117 | 646 | 168 |

Les 61 741 nets routables sont entièrement routés. Le rapport CDC indique zéro chemin dangereux ou inconnu. Le DRC de bitstream conserve les neuf avertissements historiques et zéro erreur. Le bitstream est disponible dans `out/ipv6-prefix-chain/vivado/arty_ntp_load.bit` (SHA-256 `9ec605f4e8454f769ea502220deb37e2578fc9b6196e148d505b83a98d167838`). La carte conserve son image précédente.
