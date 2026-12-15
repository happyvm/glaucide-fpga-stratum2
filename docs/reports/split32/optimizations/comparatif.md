| Variante | Graines placement / routage | Temps (MHz) | Réseau (MHz) | Discipline (MHz) | LUT | Bascules | Cibles tenues |
|---|---:|---:|---:|---:|---:|---:|---|
| Référence | 2 / 2 | 100,90 | 47,50 | 32,54 | 50 054 | 42 095 | Non |
| [Somme IPv4 RX sur 20 bits](f1.json) | 2 / 2 | 84,84 | 47,19 | 32,75 | 49 897 | 42 059 | Non |
| [Somme IPv4 RX sur 20 bits](f1.json) | 3 / 3 | 102,45 | 49,22 | 32,93 | 49 897 | 42 059 | Non |
| [Incrément du compteur sur 38 bits seul](f2.json) | 2 / 2 | 85,62 | 50,12 | 29,70 | 49 933 | 42 093 | Non |
| [Somme IPv4 RX et incrément réduits](f12.json) | 2 / 2 | 106,86 | 43,45 | 31,86 | 49 846 | 42 057 | Non |
| [Somme IPv4 RX, incrément et saut préparé](f123.json) | 2 / 2 | 99,75 | 50,27 | 32,87 | 49 873 | 42 056 | Non |
| [Somme IPv4 RX, incrément et saut préparé](f123.json) | 2 / 3 | 102,75 | 50,92 | 30,85 | 49 873 | 42 056 | Oui |
| [Somme IPv4 RX, incrément et saut préparé](f123.json) | 2 / 5 | 109,59 | 50,49 | 32,34 | 49 873 | 42 056 | Oui |
| [Somme IPv4 RX et lecture des tables du client NTP](f14.json) | 2 / 2 | 86,10 | 48,68 | 34,42 | 49 876 | 42 224 | Non |
| [Somme IPv4 RX et fusion des files IP → UDP](r1.json) | 2 / 2 | 92,82 | 38,07 | 30,01 | 48 532 | 40 903 | Non |
| [Fusion IP → UDP et destination locale reconstruite](r12.json) | 2 / 2 | 121,98 | 44,06 | 31,45 | 46 366 | 38 269 | Non |
| [Fusion IP → UDP et destination locale reconstruite](r12.json) | 3 / 3 | 112,25 | 46,03 | 34,34 | 46 366 | 38 269 | Non |
| [Métadonnées réduites et additionneur T3 scindé](r126.json) | 3 / 3 | 70,99 | 47,62 | 32,43 | 46 417 | 38 269 | Non |
| [Métadonnées réduites, incrément et saut préparé](r12timing.json) | 2 / 2 | 103,25 | 53,09 | 33,73 | 46 246 | 38 266 | Oui |
| [Métadonnées réduites et checksum IPv4 TX étalé](r1210.json) | 2 / 2 | 107,04 | 48,95 | 33,79 | 46 366 | 38 355 | Non |
| Métadonnées réduites et checksum IPv4 TX étalé | 2 / 5 | 106,53 | 47,40 | 33,02 | 46 366 | 38 355 | Non |
| [Somme IPv4 RX, incrément, saut et checksum IPv4 TX](f12310.json) | 2 / 2 | 89,69 | 43,66 | 30,83 | 49 612 | 42 142 | Non |

Les deux dernières lignes reprennent les fréquences lues après routage.
Leurs fichiers détaillés étaient encore en mémoire lors de l'arrêt de
WSL. Le fichier `f12310.json` conserve les résultats des tests et de la
synthèse. La version compacte retenue dispose de son rapport complet
pour le placement 2 et le routage 2. Le résultat d'un second routage de
cette version, avec la graine 5, n'a pas pu être récupéré.
