# S01 · ARP pendant la préparation de T3

Le 30 décembre 2026, le [banc MII](arp_bench.py) a reproduit un dépassement
sur le [RTL compact v6](v6.csv) (`f7d9e371`). **Une résolution ARP lancée
par le client amont peut passer devant la réponse NTP en préparation.**
Une requête ARP reçue sur le lien arrive trop tard pour reproduire ce
dépassement dans les séquences testées. Sur le [RTL v7](v7.csv)
(`28ed19e5`), le serveur laisse finir une ARP déjà accordée et la
réservation empêche une nouvelle ARP de le dépasser.

## Chronologie

À la phase TX de 8 ns, `poll_s4` donne les dates suivantes en ns depuis le
début de la simulation. La première requête NTP signée arrive à 63 102 ns.
La requête ARP entrante suivante arrive à 73 822 ns.

| Événement | v6 | v7 |
|---|---:|---:|
| Métadonnées NTP produites, puis prises par la route | 75 295 / 75 315 | 75 295 / 75 315 |
| Mot contenant le début de T3 côté serveur | 75 515 | 75 515 |
| En-tête ARP vers la passerelle mis en file | 75 555 | 75 555 |
| Octroi Ethernet à cette ARP | 75 575 | 78 915 |
| Octroi Ethernet à NTP | 78 235 | 78 235 |
| Fin du FCS NTP puis commit au magasin | 78 895 / 78 955 | 78 895 / 78 955 |
| SFD TX de la résolution ARP | 76 868 | 90 548 |
| SFD TX de la réponse NTP | 83 588 | 79 828 |
| Écart T3 − horloge au SFD TX | −3 754,860 | +5,122 |
| SFD TX de la réponse à la requête ARP entrante | 94 308 | 97 268 |

L’octroi et le commit NTP restent aux mêmes dates, mais sur v6 le MAC a
déjà commencé la résolution. Sa trame minimale et l’intervalle imposent
6 720 ns entre les deux SFD. Sur v7, la résolution reçoit l’octroi au
premier front NET après le dernier mot du FCS NTP. Le gain de précision
a un coût pour l’ARP. Dans cet exemple sa réponse à la requête entrante
part 2 960 ns plus tard.

## Couverture

- `first` et `inside` font suivre chaque requête NTP signée IPv4 puis
  IPv6 d’une requête ARP vers la carte. Au minimum d’intervalle, l’en-tête
  de réponse ARP devient disponible 1 180 ns ou 1 160 ns après l’octroi
  NTP. [ARP attend le dernier mot valide](../../../../rtl/src/arp32.rs#L170-L206).
  Ajouter 2 µs à l’intervalle place le SFD RX de la demande ARP entre
  la sortie de T3 et le dernier mot signé dans les deux familles.
- `train` mêle 16 requêtes NTP en clair et signées et 22 ARP, au minimum
  d’intervalle. Les 46 lignes de `first`, `inside` et `train` par phase
  sont identiques sur les deux RTL.
- `poll_*` et `late_*` avancent une seule fois l’échéance du deuxième
  amont. L’écriture de `m_tm[1][95:64]` à `now_t − 16` simule le quart de
  seconde écoulé depuis son armement. Elle intervient au premier front
  descendant NET après `rm_tx` ou 125 périodes NET plus tard. Le client
  demande lui-même la résolution de la passerelle. Aucun forçage de
  l’horloge, du routage, des files ou des accords. `burst` ajoute la même
  échéance au début de 16 requêtes signées consécutives, suivies d’une ARP.
- `fcs_equal` et `fcs_late` avancent cette échéance depuis le premier SFD RX
  pour obtenir une ARP déjà accordée. Son FCS finit au front nominal de
  prise des métadonnées (75 315 ns) ou 320 ns après. En v7 la route les
  prend à 75 335 ou 75 655 ns. Dans le second cas à 8 ns, le SFD TX NTP
  reste à 83 268 ns et l’erreur passe de −3 434,950 à +24,913 ns.

## Résultats

Chaque RTL a exécuté 12 scénarios à chacune des deux phases TX. Les
88 réponses NTP (68 signées), 70 réponses ARP et 18 résolutions amont
sont sorties une fois chacune. Le banc vérifie aussi les 24 ARP de
démarrage, omises des CSV.

| Phase TX | T3 − SFD sur v6, ns | T3 − SFD sur v7, ns |
|---|---:|---:|
| 8 ns | −6 395,159 à +25,379 | −15,134 à +25,146 |
| 21 ns | −6 404,938 à +35,157 | −45,169 à +14,901 |

Dans les 14 conflits où une résolution arrive pendant la réservation, v6
lui donne la priorité. En v7 le banc vérifie que les deux en-têtes sont
présents au moment de l’octroi NTP et que l’ARP suit 20 ns après le FCS.
L’attente de cette ARP entre mise en file et octroi atteint 3 480 ns.
Les réponses ARP aux demandes entrantes attendent toutes 20 ns à cet
arbitre. Leur latence entre SFD atteint 25 179 ns en incluant la file MII.
Aucune famine observée sur ces rafales finies. L’essai couvre deux phases
fixes, un seul réveil anticipé par simulation et des horloges continues.
Il ne donne aucune borne de progression sous flux infini ou arrêt du lien.

## Rejeu et contrôles

Depuis la racine, avec Python, OpenSSL et Icarus dans le `PATH` (versions
testées 3.14.8, 4.0.3 et 13.0), utiliser les tops compacts à 1 024 clés de
test. Les deux identifiants exercés sont 1 en IPv4 et 1 024 en IPv6. Le
[banc historique](../../xleave-20261230/replay.py) utilise uniquement les
valeurs synthétiques publiques associées à ces identifiants.

```sh
d=docs/reports/tx-admission-20261230/arp
w=out/tx-admission-20261230/arp/replay
mkdir -p "$w"
python3 -B "$d/arp_bench.py" out/tx-expiry-20261230/v6/rtl/arty_top.v "$w/base" --baseline > "$w/v6.csv"
python3 -B "$d/arp_bench.py" out/tx-admission-20261230/v7/rtl/arty_top.v "$w/guard" > "$w/v7.csv"
cmp "$d/v6.csv" "$w/v6.csv"
cmp "$d/v7.csv" "$w/v7.csv"
```

Le [contrôle de transport](../../tx-launch-20261230/stall/launch.py)
vérifie les préambules, les FCS, l’espacement, les octets engagés, les
cookies et les confirmations. Les moniteurs vérifient la prise de date au
lancement du quartet D. Le banc contrôle les adresses et contenus ARP,
les paquets IP et UDP, l’identité et les dates NTP, le stratum 2 et les
CMAC. Il utilise un état synchronisé synthétique, sans réseau ni carte.

Dans les CSV, `source_ns` donne le SFD RX ou le dépôt d’échéance pour
`gw`. `latency_ns` mesure le délai de cette source au SFD TX.
`header_ns` et `grant_ns` identifient les transferts en entrée et sortie
de la file d’en-têtes, `held` et `reserved` indiquent les valeurs de
`reserve` à ces deux fronts. `t3_pin_ns` compare T3 à l’accumulateur
système au SFD TX. `--baseline` conserve les contrôles d’intégrité et
relâche les assertions propres à v7, dont le seuil expérimental de 50 ns
sur l’erreur absolue. Ces assertions rejettent les 18 essais v6 à
échéance avancée.
