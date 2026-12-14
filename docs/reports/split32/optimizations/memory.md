# Réduction des mémoires sur le cœur 100/50/25 MHz

Les mesures ciblent l'Arty A7-100T et son `xc7a100tcsg324-1`.
Le profil `--with-client --native32 --split-clocks` reprend les
contraintes de fréquence de la version compacte du commit `fdc8d58`.

## FIFO RX en mémoire bloc

La FIFO d'entrée native conserve 512 mots de 38 bits en mémoire.
Une prélecture synchrone capture le prochain mot avant de libérer son
emplacement. Elle conserve le mot et le pointeur lorsque la sortie
est bloquée. Les pointeurs Gray traversent toujours deux registres
dans chaque direction. Le chemin des événements SFD reste séparé.
Cette FIFO remplace la mémoire distribuée du chemin RX natif.

| Ressource de synthèse | Référence compacte | FIFO RX en BRAM |
|---|---:|---:|
| LUT, mémoire distribuée incluse | 46 246 | 45 739 |
| Bascules | 38 266 | 38 267 |
| RAM64M | 104 | 0 |
| RAM32M | 348 | 348 |
| BRAM36 | 5 | 6 |
| DSP | 12 | 12 |

Le [placement-routage](rx-bram.json) avec la graine 3 donne 114,56 MHz
pour l'horodatage, 52,99 MHz pour le réseau et 33,88 MHz pour la
discipline. Les deux domaines MII et les six vérifications de setup
entre les horloges internes respectent leurs budgets. Le résultat
concerne le cœur avec nextpnr-xilinx. La validation Vivado du hold,
du MMCM et des entrées/sorties de la carte reste à faire.

La régression passe 629 tests avec un test ignoré. Le test dédié utilise
deux horloges indépendantes et vérifie l'ordre et l'intégrité de
4 095 mots après des blocages de sortie, un remplissage et plusieurs
tours de pointeur. Les trois profils IPv4, IPv6 et mixte traitent
chacun 8 192 requêtes en simulation à 1 Gbit/s. En MII, les plages
T1 et T3 restent respectivement −24,9 à +10,0 ns et −24,9 à +10,2 ns.

## Comparaison des routages

| Variante | Placement / routage | Temps (MHz) | Réseau (MHz) | Discipline (MHz) | Cibles tenues |
|---|---:|---:|---:|---:|---|
| Référence compacte | 2 / 2 | 103,25 | 53,09 | 33,73 | Oui |
| [FIFO RX en BRAM](rx-bram.json) | 2 / 2 | 99,36 | 46,86 | 32,39 | Non |
| [FIFO RX en BRAM](rx-bram.json) | 3 / 3 | 114,56 | 52,99 | 33,88 | Oui |
| [Ports de lecture du filtre partagés](filter-ports.json) | 2 / 2 | 98,70 | 47,52 | 34,87 | Non |
| [FIFO RX et ports partagés](combined.json) | 2 / 2 | 98,30 | 49,57 | 32,66 | Non |
| [FIFO RX et ports partagés](combined.json) | 2 / 4 | 104,94 | 47,91 | 32,17 | Non |
| [FIFO RX et ports partagés](combined.json) | 2 / 5 | 98,08 | 47,31 | 31,58 | Non |
| [FIFO RX et ports partagés](combined.json) | 3 / 3 | 98,16 | 44,93 | 35,04 | Non |

Le filtre partage la lecture des horodatages des échantillons entre
le vieillissement et le choix du meilleur échantillon. Le nombre de
RAM32M de cette table passe de 22 à 11. Le partage de la lecture du
registre de disponibilité conserve ses deux RAM32M. La latence en
cycles du filtre reste identique. Le filtre seul passe la régression
et les trois profils de charge, avec 46 177 LUT et 38 266 bascules.
La combinaison synthétise à 45 679 LUT et 38 267 bascules.
Elle passe les tests fonctionnels. Les fréquences issues des quatre
routages justifient de conserver la FIFO en BRAM seule sur la branche.
