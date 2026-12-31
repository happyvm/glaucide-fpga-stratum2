# S01 — Admission d’une réponse face à une sonde amont signée

**Les 100 sondes et les 140 réponses NTP partent aux mêmes instants sur les broches MII simulées dans les deux versions.** Le candidat v7 retarde 44 accords UDP de 24 cycles, soit 480 ns. Il attend la fin de la trame précédente avant d’accorder la sonde. Les 42 sondes IPv6 qui atteignaient 197 cycles entre accord et FCS passent à 183 cycles.

Ces mesures portent sur les copies instrumentées du profil compact scindé v6 et v7. Le [bilan](summary.csv) compte une seule sonde par essai. Les [traces v6](v6.csv) et [v7](v7.csv) donnent une ligne par réponse. Dans les 40 essais à deux requêtes, les deux lignes décrivent donc la même sonde.

| Mesure | v6 | v7 |
|---|---:|---:|
| Offre de sonde → accord UDP, cycles | 1 à 143 | 1 à 167 |
| Accord → prise par UDP, cycles | 1 à 15 | 1 |
| Accord → dernier mot FCS, IPv4 / IPv6, cycles | 178 / 183 à 197 | 178 / 183 |
| Sondes au-delà du budget de 192 cycles | 42 sur 100 | 0 sur 100 |
| Décision → prise des métadonnées serveur, cycles | 2 | 2 à 186 |
| Métadonnées → accord UDP serveur, cycles | 1 à 138 | 1 |
| Marge minimale entre FCS de la sonde et prédiction T3, 80 réponses précédées de la sonde | 4 cycles | 18 cycles |
| T3 − SFD confirmé | −46,333 à +24,913 ns | −26,310 à +24,913 ns |
| T3 − SFD aux broches | −45,490 à +26,879 ns | −25,467 à +26,879 ns |
| T1 en RAM − SFD aux broches | +0,744 à +1,974 ns | +0,744 à +1,974 ns |
| SFD RX → SFD TX des réponses | 10,086 à 135,377 µs | 10,086 à 135,377 µs |

Un cycle réseau vaut 20 ns. Dans ce rapport, le FCS désigne le dernier mot remis à la file TX, au signal `body_len`. La file peut encore contenir d’autres trames. Les 100 confirmations de sonde gardent la même date et le T1 en RAM reste identique bit à bit.

## Où passe l’attente

En v6, la réservation expire 18 à 29 cycles avant le FCS serveur. Dans les 42 cas IPv6 concernés, UDPv6 transmet encore la réponse au moment de l’accord de sonde. Il prend celle-ci 15 cycles plus tard. En v7, la réservation se termine au front qui suit le FCS de la réponse, dans les 140 cas. La sonde passe directement de l’accord à la prise UDP en un cycle. Dans ces 42 cas, le FCS de la sonde arrive en réalité 10 cycles **plus tard** en temps absolu, car son accord a reculé de 24 cycles et son traitement en a gagné 14. La file absorbe ce décalage.

Le cas `v6-8-follow-s6-n4-0-0` utilise un amont IPv6, sans écho, à intervalle minimal. Le préfixe `v6` du nom désigne la famille IP de la sonde. Le tableau prend l’offre de sonde comme origine commune aux versions.

| Événement, en cycles | v6 | v7 |
|---|---:|---:|
| Accord de sonde | 143 | 167 |
| FCS de la première réponse | 166 | 166 |
| Prise de sonde par UDP | 158 | 168 |
| Décision pour la seconde réponse | 314 | 314 |
| FCS de la sonde | 340 | 350 |
| Prise des métadonnées de la seconde réponse | 316 | 351 |
| Prédiction T3 | 344 | 368 |
| File à la prédiction, cycles restants `queued` | 1 054 | 1 030 |

La prédiction recule de 24 cycles et la file diminue de 24 cycles. T3 reste identique. Pour les secondes requêtes IPv4 claires avec 10 à 13 demi-octets supplémentaires, le recul vaut 23, 21, 19 ou 17 cycles. [TxSchedule](../../../../rtl/src/tx_schedule.rs) décrémente la file par pas de deux cycles réseau, à la cadence MII. L’écart net vaut −1 cycle à la phase TX de 8 ns et +1 à 19 ns. Ces 16 réponses sont les seules dont T3 change. Le [comparateur](summary.py) recalcule les 140 écarts à moins d’une unité de fraction NTP, à partir de la date de prédiction et du délai résiduel de la file.

En v7, `reserve` reste haut pendant 49 à 371 cycles. Ce délai comprend l’attente avant admission (`drain`, 0 à 184 cycles) puis le maintien après admission (`hold`, 49 à 197 cycles). Le plafond de 352 cycles s’applique à cette seconde partie. Par exemple, pour `edge` avec réponse IPv4 signée et sonde IPv6, l’attente dure 184 cycles puis le maintien 187. Le délai résiduel `ahead` à l’admission atteint 8 cycles en IPv6 et 13 en IPv4. La prédiction intervient `ahead + 9` cycles après l’admission, un cycle avant le gel de T3.

## Couverture et contrôles

- [60 scénarios à une requête](../../tx-latency-20261230/authpoll/README.md) à phase TX de 8 ns, répartis entre 30 sondes IPv4 et 30 sondes IPv6. En v6, les huit cas `edge` accordent la sonde au front de prise des métadonnées serveur.
- [40 scénarios à deux requêtes](../../tx-latency-20261230/authfollow/README.md) avec sonde IPv6, première requête IPv6 signée et seconde IPv4 ou IPv6, claire ou signée. Les phases TX sont 8 et 19 ns. Le banc vérifie l’écart RX minimal de 12 320 ns et les variantes IPv4 claires avec 8 à 13 demi-octets supplémentaires de 40 ns.
- Chaque configuration est rejouée avec et sans un écho ICMPv6 de 1 452 octets de données. Chaque version livre les 50 échos et 100 requêtes de résolution ARP ou NDP attendus. Une avance ponctuelle de l’accumulateur avant la rafale raccourcit le délai de relance. Les arbitres évoluent librement pendant la mesure.

Le [pilote](run.py) réutilise le [profil synthétique public](../../tx-latency-20261230/authpoll/authpoll.py) à deux clés. Il vérifie les empreintes des modules clients et l’identité des ports, transfère cinq affectations de configuration dans la copie et adapte le premier voisin à `fe80::99` dans le cas IPv6. Seule la première association émet. Le [contrôle](check.py) suit la [prise avancée du SFD](../../tx-launch-20261230/prepare.py) avec marque enregistrée `o_sfd` aux broches et compensation de 86 unités. Il associe les paquets par mode, ports et nonce, puis vérifie la trame complète, les FCS, les checksums, les signatures via OpenSSL, les confirmations, T1 en RAM, T2 et T3. Les limites absolues sont de 15 ns exclus sur la capture SFD, 40 ns exclus sur T2 et 100 ns sur T3 face au SFD confirmé et à l’horloge simulée.

Les [observations communes](observe.svh) distinguent la marge sur le budget de 192 cycles (`budget_margin`) de la marge à la prédiction (`fcs_margin`), renseignée seulement quand la sonde part avant la réponse. Le [moniteur v7](admission.svh) recompte les engagements à partir des départs et fins de trames. Il vérifie `pending` à chaque cycle, l’absence d’admission concurrente et le retour à zéro. Le comparateur vérifie aussi la latence et l’écart T3 aux broches de la dernière réponse de chacun des 100 cas v6 face aux résultats historiques.

Ce banc exerce une seule sonde à la fois sur deux phases, sans blocage arbitraire, annulation ni arrêt d’horloge. Les marges observées ne garantissent pas une borne générale. Aucun bitstream, matériel ou trafic réseau physique n’intervient.

## Rejeu hors ligne

Depuis la racine du dépôt, utiliser Python 3.10 ou plus récent avec assertions actives, Icarus Verilog et OpenSSL. Les deux Verilog compacts et le [donneur public A03](../../cmac-validation-20261230/README.md#rejeu) doivent être disponibles localement. Les chemins ci-dessous sont ceux des générations utilisées.

```bash
set -euo pipefail
d=docs/reports/tx-admission-20261230/polls
v6=out/tx-expiry-20261230/v6/rtl/arty_top.v
v7=out/tx-admission-20261230/v7/rtl/arty_top.v
donor=out/discipline-20261230/v2/a03/upstream/arty_top.v
work=$(mktemp -d)
python3 -B "$d/run.py" "$v6" "$donor" "$work/v6" --jobs 2
python3 -B "$d/run.py" "$v7" "$donor" "$work/v7" --jobs 2
python3 -B "$d/check.py" "$work/v6" --legacy > "$work/v6.csv"
python3 -B "$d/check.py" "$work/v7" > "$work/v7.csv"
python3 -B "$d/summary.py" "$work/v6.csv" "$work/v7.csv" > "$work/summary.csv"
for name in v6 v7 summary; do
    diff -u "$d/$name.csv" "$work/$name.csv"
done
```

| Source | SHA-256 |
|---|---|
| v6 compact | `f7d9e371d4eb8a60e62f09a645d8b2d071bb5df9f0b34d3e37ac5d2651bdafa4` |
| v7 compact, répertoires `candidate` et `rtl` identiques | `28ed19e563237e020ef5ef85456a6fe826cbd783e7b841466eaf0896125b6f46` |
| A03 complet | `faccff53a2d2f4089560c43170660a40f6742d5658beedd4b56b9b1d401901ba` |
