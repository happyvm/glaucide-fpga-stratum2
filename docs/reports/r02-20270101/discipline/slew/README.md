# R02 D1 · Rattrapage après verrouillage

**1er janvier 2027 · Pour un écart initial de ±1 s, le statut synchronisé revient après 44 min 16 s ou 44 min 48 s. L’erreur atteint encore 104 à 120 ms à cet instant.** Il faut attendre 60 min 32 s ou 65 min 04 s pour que toutes les mesures suivantes restent sous 1 ms jusqu’à la fin du banc. Ces durées dépendent de la cadence des mesures. Elles concernent une référence idéale dans les conditions ci-dessous.

## D’une seconde à une milliseconde

L’origine des temps est la première mesure décalée, après huit mesures nulles. Le signe indique la référence moins l’horloge locale. Les heures de retour correspondent aux décisions de [SyncState](../../../../../rtl/src/sync_state.rs), avec LI = 0 et strate 2. La dispersion est la `root_disp` à cet instant. Le dépassement est l’écart de signe opposé le plus grand parmi les mesures.

| Intervalle entre mesures | Écart initial | Retour en strate 2 | Erreur au retour | Dispersion | Dépassement | Sous 1 ms jusqu’à 8 192 s |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 16 s | +1 s | 2 656 s | +120,000 ms | 120,102 ms | −12,429 ms | 3 632 s |
| 16 s | −1 s | 2 656 s | −120,000 ms | 120,102 ms | +12,421 ms | 3 632 s |
| 64 s | +1 s | 2 688 s | +104,448 ms | 104,553 ms | −14,549 ms | 3 904 s |
| 64 s | −1 s | 2 688 s | −104,000 ms | 104,111 ms | +14,362 ms | 3 904 s |

Le [servo](../../../../../rtl/src/servo.rs) passe de SYNC à SPIK dès la première mesure. Le statut indique LI = 3 et strate 16. À **896 s**, la dernière correction remonte à 912 ou 960 s selon la cadence. C’est la première mesure depuis l’expiration du délai de 900 s. Le servo entame le rattrapage sans saut et sans intégrer le grand écart. La commande atteint ±92 233 720 unités de 2⁻⁶⁴ s par front SYS, soit environ ±500 ppm. La durée d’application d’une correction dépend de l’horloge locale. À cadence de 64 s, une horloge accélérée épuise sa correction avant la prochaine mesure, ce qui explique une partie de l’asymétrie.

Dès la première mesure ramenée dans la plage de ±128 ms, le servo quitte SPIK et réactive le statut synchronisé. La dispersion couvre l’écart à chaque mesure synchronisée du banc. Le seuil de rejet des pics vaut ici 1 ms. Il peut ensuite provoquer des passages de SYNC vers SPIK qui conservent le verrouillage. Le dépassement survient à 3 136 ou 3 328 s. Aucune nouvelle perte de synchronisation n’est observée aux mesures et les quatre écarts finaux sont inférieurs à 8 ns en valeur absolue. La reprise après PANIC relève de [D3](../README.md).

## Seuil de 128 ms

Les huit autres scénarios couvrent les deux signes à la limite exacte du servo et une unité de 2⁻³² s au-delà. À 549 755 814 unités, SPIK conserve le statut synchronisé et la correction commence à la mesure suivante. À 549 755 815 unités, le statut passe en alarme dès la première mesure. Côté positif, la première correction intervient à 896 s. Côté négatif, elle intervient dès 224 ou 320 s. L’incrément nominal entier de l’horloge est arrondi vers le bas. La référence gagne donc une unité sur l’horloge et l’écart négatif rentre dans la plage admise. Ces deux instants sont sensibles à la phase d’arrondi initiale.

## Méthode et limites

Le [banc Rust](slew.rs) alimente les deux ports `Selected` de `ServoOf<true, true>` et `SyncStateOf<true>` comme dans [ClientSync](../../../../../rtl/src/client_sync.rs). La génération reste à zéro. Le profil BoardFrance conserve un poll de 64 s et la précision −24. Le banc fournit une mesure valide de strate 1 toutes les 16 ou 64 s de référence, avec T4 local courant, gigue déclarée de 100 µs, délais et dispersion amont nuls. Après le décalage initial, la référence avance à vitesse constante et l’erreur est recalculée à chaque mesure à partir de l’horloge corrigée. Les sorties sont lues après 96 fronts SYNC, soit 3,84 µs.

Le modèle reproduit l’accumulation 32.64 de [l’horloge](../../../../../rtl/src/clock.rs) par addition de `INCR + trim` à 100 MHz. Pour les fronts SYS et SYNC alignés, il retient [neuf fronts SYS pour la commande et 21 pour la lecture](../../../s01-calendar-20270101/README.md), puis deux fronts pour le traitement interne de la commande de fréquence. Cela donne huit cycles SYNC de délai de boucle. Le premier test compare 1 024 observations de ce modèle à `MaskedPipelinedClock` sur 4 096 fronts SYS avec des commandes variables, nulles et aux deux limites.

Entre mesures, le calcul accéléré multiplie l’incrément constant par le nombre de fronts. Il s’arrête à l’expiration locale du poll et reprend cycle par cycle pour appliquer le retour à la fréquence apprise. Le servo et le statut sont également simulés cycle par cycle autour des mesures. Le banc contrôle l’absence de saut, les limites de commande, le statut et les seuils à ces points. Il ne cherche pas à détecter des transitoires de statut entre deux mesures. La sélection des amonts, leur filtrage, les pertes, le bruit réel, les traversées d’horloge physiques et les réponses sur le fil sortent du banc. Les 12 trajectoires aboutissent sans blocage. Elles ne donnent aucune borne universelle de convergence.

## Relecture locale

Depuis la racine du dépôt, lancer `docs/reports/r02-20270101/discipline/slew/run.sh`. La relecture du 1er janvier a reproduit les deux CSV et réussi les deux tests. Le [script](run.sh) copie les sources dans un répertoire privé sous `out/`, exécute les deux tests Rust hors ligne avec le verrou Cargo et compare les deux CSV octet par octet.

- [Synthèse](slew.csv) des 12 trajectoires. Les champs `*_q32` sont en unités de 2⁻³² s et les dispersions en unités de 2⁻¹⁶ s.
- [Mesures](events.csv) à l’origine, de la mesure précédant la première correction à celle suivant le retour durable sous 1 ms, puis à 8 192 s. Les états 2 et 4 désignent SPIK et SYNC.
