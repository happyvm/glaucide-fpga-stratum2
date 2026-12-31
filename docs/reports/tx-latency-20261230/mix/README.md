# Rafales mixtes et écart entre T3 et le SFD

Le [banc](mix.py) rejoue sept rafales indépendantes sur le RTL Arty France
split32 et ses 1 024 clés synthétiques de test. Chaque essai démarre après un
reset et un préchargement synthétique de la strate 2, LI=0, hors fin de mois.
Les durées mesurées ici concernent le MII simulé à 100 Mbit/s.
Aucun trafic n'est envoyé sur le réseau.

Depuis la racine, avec Icarus, Python et OpenSSL dans le PATH, pour un
chemin de script et un RTL fournis dans MIX et RTL, lancer

```sh
python3 -B "$MIX" "$RTL" /tmp/mix-rtl > /tmp/mix.csv
```

L'option `--cases cross train ntp` réduit le périmètre. `--phase` fixe le
décalage TX en ns, de 0 à 39 avec 8 par défaut. `--max-error-ns 100` exige
une erreur absolue au plus égale à 100 ns pour chaque réponse NTP.

Chaque ligne correspond à une requête dans l'ordre RX. Les codes `e`, `n`
et `s` désignent respectivement un écho ICMP, NTP clair et NTP CMAC. Le
suffixe indique la famille IP. Les requêtes se suivent à 960 ns d'intervalle
intertrame, sauf dans `idle` qui ajoute 40 µs. Les échos ont 1 452 octets
de données, ou 32 dans `short`. La colonne `reply` donne l'ordre TX.
Une ligne sans numéro de réponse indique une perte et entraîne un code
de sortie en échec. La simulation laisse 472 µs pour vider le chemin TX.

`latency_ns` mesure la durée entre les deux SFD aux broches. Elle est
décomposée autour du commit. `t3_error_ns` soustrait à T3 transmis
l'horodatage corrigé du SFD TX confirmé. Une valeur négative indique un T3
en avance. Le contrôle réutilise les vérifications de l'historique et du
transport du banc xleave, puis vérifie les échos complets, FCS, checksum UDP,
CMAC, champ Origin et rapprochement de T2 avec les broches MII.

## Résultats

Les deux versions rendent les 28 réponses en clair, 44 signées et 23 échos.
Comparer les lignes par scénario et indice de requête dans les relevés
[avant](base.csv) et [après](after.csv). L’ordre de sortie peut changer.

| Mesure | Avant | Après |
|---|---:|---:|
| Écarts absolus T3 au-delà de 100 ns | 50 sur 72 | 0 sur 72 |
| Maximum en clair | 123 635,167 ns | 16,298 ns |
| Maximum avec CMAC | 236 835,098 ns | 25,379 ns |
| Latence maximale des échos | 133,726 µs | 123,046 µs |

Les [contrôles séparés](control.csv) de la séquence `cross` figurent dans
le [bilan de l’arbitrage](../README.md). La réservation protège le passage de
la réponse. Le prédicteur corrige son horodatage pour le temps restant avant
que la sortie ne soit libre.

## Dérive relative des horloges

Le [second banc](drift.py) alterne 16 échos et 16 requêtes NTP par période
de TX. Le RX reste à 40 ns par quartet. Un premier prédicteur décomptait le
temps uniquement à 50 MHz. Avec TX plus lent, il finissait par annoncer une
sortie libre trop tôt. Le [relevé initial](network-clock.csv) contient neuf
écarts au-delà de 100 ns sur 48 réponses NTP. Le [relevé par fronts TX](drift.csv)
n’en contient plus.

| Période TX | Durée maximale sans interruption du train TX | Écart T3 au SFD confirmé |
|---|---:|---:|
| 40,004 ns | 2 104,050384 µs | −36,089 à +24,214 ns |
| 40 ns | 2 103,840 µs | −16,065 à +24,214 ns |
| 39,996 ns | 387,321264 µs | −36,089 à +54,017 ns |

La référence à 40,004 ns atteignait −206,055 ns. Quand TX est plus rapide
que RX, des intervalles libres interrompent le train de trames. Les trois
essais fixent la phase initiale TX à 8 ns. Les [commandes de rejeu](../README.md)
utilisent le profil compact. Une [suspension du MII](../stall/README.md)
après calcul de T3 constitue un scénario distinct.
