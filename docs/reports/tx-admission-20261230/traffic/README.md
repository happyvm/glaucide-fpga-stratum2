# Départs MII et arbitrage interne

**Les dates de départ des trames restent identiques sur les broches simulées.** La [comparaison](deltas.csv) utilise les enregistrements du [onzième lot](../../tx-latency-20261230/README.md). Seuls des accords internes et certains champs d’horodatage changent. La différence maximale d’un pas NTP, 0,233 ns, existait déjà depuis le [déplacement de la prise du SFD](../../tx-launch-20261230/README.md).

| Série | Vérifications sur le nouveau circuit | Plus grand écart absolu T3 − SFD |
|---|---|---:|
| Arbitrage des échos | 62 scénarios. Dans 32 cas, le contrôle suivant obtient l’accord IP 160 à 480 ns plus tard et l’accord Ethernet 160 ns plus tard. | 24,0 ns |
| [Trafic mixte](mix.csv) | 72 réponses NTP et 23 échos | 25,146 ns |
| Période TX de 39 996, 40 000 ou 40 004 ps | 96 trames, dont 48 réponses NTP | 54,017 ns |
| Concurrence avec le client | 26 collisions, quatre offres simultanées et deux décalages de phase | 25,844 ns |

Les [offres simultanées](offers.py) sont vérifiées dans une copie temporaire du banc. Au front de la demande serveur, le sondage reçoit son accord et son en-tête entre dans le chemin UDP. L’accord serveur doit suivre. L’ancien banc exigeait deux accords au même front. Le [comparateur](compare.py) refuse les écarts sur les autres champs, y compris les départs. La matrice des 62 scénarios régénère un profil avec une clé synthétique. Les autres séries utilisent le profil compact à 1 024 clés de test.

Les [commandes du lot](../README.md#rejeu) rejouent les quatre séries. Les [sondes signées](../polls/README.md) et les conflits avec [ARP](../arp/README.md) ou [NDP](../ndp/README.md) utilisent des entrées supplémentaires.
