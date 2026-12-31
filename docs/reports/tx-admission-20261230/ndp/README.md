# S01 · Rafale NDP, ARP et NTP à intervalle minimal

Le [banc MII](ndp.py) du 30 décembre 2026 envoie 40 trames consécutives.
Les 39 intervalles RX valent exactement 960 ns. La première demande NTP
est une IPv6 signée pour maintenir aussi la sortie occupée. Chaque
demande reçoit une seule réponse dans l’ordre et la première confirmation
après démarrage reste celle de l’ARP initiale.

| Entrée | Nombre par rafale | Contrôle de la réponse |
|---|---:|---|
| Sollicitation de voisinage IPv6 (NS) | 12 | Annonce NA unicast vers le bon demandeur, limite de sauts 255, drapeaux S et O, cible, adresse de liaison et somme ICMPv6 |
| Requête ARP en diffusion | 12 | Adresse de la carte, adresses du demandeur et bourrage |
| NTP IPv4 et IPv6 en clair | 4 + 4 | IP, UDP, identité, origine, T2, T3 et stratum 2 |
| NTP IPv4 et IPv6 signé | 4 + 4 | Mêmes vérifications et AES-CMAC sur les clés de test 1 et 1 024 |

Les sollicitations NS visent le groupe multicast du nœud sollicité et
portent une option d’adresse de liaison source. Les douze adresses IPv6
source sont distinctes et locales au lien. Le banc reconstruit toute
l’annonce attendue, octet par octet. Il ne couvre ni les sollicitations
unicast ni la détection d’adresse dupliquée.

`train` laisse le client amont suivre son calendrier normal. `poll` fait
échoir le deuxième amont pendant la préparation de la première réponse
signée, par le [même dépôt de date](../arp/README.md) que le banc ARP.
Une résolution de passerelle `gw` s’ajoute alors aux 40 réponses. Dans
les deux cas, les horloges restent continues et la sortie n’est jamais
forcée.

## Résultats

Chaque RTL couvre deux phases TX et les deux scénarios. Les quatre
simulations par RTL produisent 48 NA, 48 réponses ARP et 64 réponses NTP,
plus deux résolutions de passerelle et quatre ARP initiales. Le banc
contrôle les 166 confirmations. Il omet les quatre ARP initiales des CSV.

**Tous les intervalles intra-rafale TX valent 960 ns** sur les deux RTL,
soit 39 intervalles dans `train` et 40 dans `poll`. La sortie reste
occupée pendant 356,800 ou 363,520 µs du premier préambule à la fin de la
dernière trame, intervalles inclus. Les [dates v6](v6.csv) et [dates
v7](v7.csv) de `train` coïncident à chaque phase.

| Phase TX | Scénario | T3 − SFD sur v6, ns | T3 − SFD sur v7, ns | Latence NS → NA sur v7, ns |
|---|---|---:|---:|---:|
| 8 ns | `train` | −15,134 à +25,146 | −15,134 à +25,146 | 18 446 |
| 8 ns | `poll` | −3 634,719 à +24,913 | −15,367 à +25,146 | 25 166 |
| 21 ns | `train` | −45,169 à −4,889 | −45,169 à −4,889 | 18 459 |
| 21 ns | `poll` | −3 644,731 à +34,925 | −45,169 à −4,889 | 25 179 |

En `poll`, v6 place la résolution en tête. V7 laisse partir le premier
NTP à sa date de `train` puis insère l’ARP. **Les 39 réponses suivantes
attendent toutes 6 720 ns de plus** que dans `train`. Ce retard correspond
à une trame minimale et son intervalle. Il reste constant tant que le lien
est plein. Chaque NA attend 20 ns à l’arbitre IP puis 20 ns à l’arbitre
Ethernet. À 8 ns, le premier NA de `poll` est engagé à 83 875 ns et son
SFD sort à 100 588 ns. L’essentiel de son attente se situe donc après le
commit. La rafale vérifie la progression sur un lien continu, sans établir
de borne sous charge indéfinie.

## Lecture des traces

`source_ns` donne le SFD RX ou le dépôt d’échéance pour `gw`.
`queue_ns` et `admit_ns` suivent les deux transferts de `ic6r` pour
l’annonce, de `rm` pour NTP. `header_ns` et `grant_ns` suivent l’en-tête
Ethernet. `fcs_ns` date le dernier mot interne du FCS. `commit_ns` et
`sfd_ns` donnent l’entrée au magasin et le lancement du quartet D.
`latency_ns` mesure le délai de la source à ce lancement. `t3_pin_ns`
compare le T3 classique à l’accumulateur système à ce même front.

Le [contrôle de transport](../../tx-launch-20261230/stall/launch.py)
suit toute la trame du magasin aux broches. Il vérifie préambule, FCS,
octets engagés, date corrigée et cookie jusqu’au retour NET. La
[confirmation de la date](../../../../rtl/src/tx_words32.rs#L662-L672)
`confirm_ns` précède ici de 193 à 366 ns la désactivation de TX_EN
(`end_ns`). L’intégrité du dernier quartet est vérifiée séparément.
Les contrôles stricts rejettent les deux scénarios `poll` v6. Un contrôle
négatif supplémentaire a rejeté une NA au drapeau O effacé avec somme
ICMPv6 et FCS recalculés.

## Rejeu

Ces essais utilisent les tops compacts à 1 024 clés de test v6
(`f7d9e371`) et v7 (`28ed19e5`) et le [banc ARP](../arp/arp_bench.py).
Depuis la racine, avec Python, Icarus et OpenSSL dans le `PATH`, les
commandes suivantes rejouent les deux phases. `--baseline` autorise
l’ancien ordre et les écarts historiques. Pour v7 le seuil expérimental
de l’erreur absolue sur T3 est 50 ns.

```sh
d=docs/reports/tx-admission-20261230/ndp
w=out/tx-admission-20261230/ndp/replay
mkdir -p "$w"
python3 -B "$d/ndp.py" out/tx-expiry-20261230/v6/rtl/arty_top.v "$w/base" --baseline > "$w/v6.csv"
python3 -B "$d/ndp.py" out/tx-admission-20261230/v7/rtl/arty_top.v "$w/guard" > "$w/v7.csv"
cmp "$d/v6.csv" "$w/v6.csv"
cmp "$d/v7.csv" "$w/v7.csv"
```
