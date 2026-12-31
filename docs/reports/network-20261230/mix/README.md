# N01 · Charge mixte sur les broches MII simulées

Le 30 décembre 2026, le top compact v9 a répondu une fois à chacune des
**288 demandes de charge et 80 sondes de reprise**. Les dix simulations
se terminent sans trame en attente parmi les canaux observés. Les réponses
sortent dans l’ordre des demandes. Le délai maximal entre SFD RX et TX
atteint **123,059 µs**. Pour les 138 réponses horaires, l’écart maximal
entre T3 et l’horloge au lancement du SFD vaut **46,100 ns**.

| Demandes | Charge | Reprise | Réponse vérifiée |
|---|---:|---:|---|
| ARP en diffusion | 52 | 10 | Réponse unicast, adresses et bourrage |
| NS multicast IPv6 | 52 | 10 | NA unicast, cible, drapeaux S et O, option TLLA, limite de sauts 255 |
| Écho ICMPv4 | 36 | 10 | Identifiant, séquence, données, somme et bourrage |
| Écho ICMPv6 | 28 | 10 | Identifiant, séquence, données et somme avec pseudo-en-tête |
| NTP en clair, IPv4 et IPv6 | 56 | 20 | 64 réponses horaires, 12 KoD RATE |
| NTP signé, IPv4 et IPv6 | 64 | 20 | 74 réponses horaires, 10 KoD RATE, AES-CMAC sur les clés de test 1 et 1 024 |

Les dix ARP de démarrage vers la passerelle sont contrôlées séparément.
Avec elles, 378 trames sont engagées, émises, confirmées et acquittées.
Les [résultats par scénario](summary.csv) et les [dates de chaque
demande et réponse](frames.csv) excluent ces dix ARP.

## Charge mesurée

Chaque ligne correspond à une rafale, répétée aux phases TX de 8 et 21 ns.
La table donne le maximum des deux phases pour les délais. Les huit
sondes qui suivent chaque rafale sont comptées séparément.

| Cas | Trames | Durée RX (µs) | Débit de trames (Mbit/s) | Intervalles TX de 960 ns | Pic de trames engagées sans confirmation | NTP max (µs) |
|---|---:|---:|---:|---:|---:|---:|
| `spaced` | 8 | 212,080 | 27,952 | 0/7 | 1 | 18,459 |
| `short` | 32 | 288,560 | 82,257 | 31/31 | 3 | 18,459 |
| `mtu` | 18 | 624,320 | 95,387 | 16/17 | 7 | 123,059 |
| `queue` | 46 | 499,600 | 85,268 | 45/45 | 15 | 123,019 |
| `burst` | 40 | 533,600 | 88,006 | 38/39 | 6 | 47,939 |

La durée RX va du début du premier préambule à la fin du dernier FCS,
augmentée d’un intervalle minimal de 960 ns. Le débit de trames inclut
les en-têtes Ethernet, le bourrage et le FCS. En ajoutant huit octets de
préambule et SFD et douze octets d’intervalle par trame, le débit offert
atteint 100 Mbit/s dans les quatre rafales denses. `spaced` ajoute 20 µs
entre demandes et offre 33,987 Mbit/s.

- `short` inverse l’ordre du premier groupe et varie la longueur des
  petits échos, y compris zéro octet de données en IPv4.
- `mtu` alterne les deux familles et enchaîne deux échos longs. Les
  paquets IP de 1 499 et 1 500 octets donnent des trames de 1 517 et
  1 518 octets FCS compris. Les données ICMP atteignent 1 472 octets
  en IPv4 et 1 452 en IPv6.
- `queue` place un écho IPv4 à la MTU avant 45 demandes courtes.
  Les 45 intervalles TX restent au minimum. La dernière réponse se
  termine 123,019 µs après la fin de la dernière demande à la phase de
  21 ns.
- `burst` alterne des séries NTP signées, des paires ARP et NS et des
  échos de 32, 33, 511 et 513 octets de données.

Dans le CSV, `committed_peak` compte les engagements TX dont la
confirmation n’a pas encore atteint le domaine réseau. `rx_to_tx_peak`
compte les demandes complètement reçues dont la réponse n’est pas encore
entièrement émise. La confirmation interne peut précéder la fin du FCS
sur les broches.

## Quota et reprise

Une pause de 200 µs s’ajoute à l’intervalle minimal après la rafale,
sans remise à zéro. À environ 192 µs de silence, le banc vérifie que les
trames et les acquittements ont fini de passer et que les 24 indicateurs
observés sont à zéro. Il envoie ensuite une sonde de chaque classe avec
20 µs supplémentaires entre sondes. Le délai maximal de reprise, mesuré
du SFD de chaque sonde au SFD de sa réponse, vaut 18,459 µs.

La pause reste dans la même seconde NTP. Le banc compte les demandes
par adresse IPv4 ou préfixe IPv6 /64, avec un seuil de huit. Au-delà, il
compare le tirage interne au seuil de 4 096 sur 65 536 pour vérifier la
[décision de limitation](../../../../rtl/src/ntp_server32.rs). La
distribution du générateur reste hors de cet essai.

- Les deux phases donnent huit RATE pendant la charge et quatorze en
  reprise. Sur chaque phase, `short` reçoit quatre RATE en reprise.
  `burst` reçoit quatre RATE en charge, puis trois RATE et une réponse
  horaire IPv6 signée admise au-dessus du seuil (`leak`).
- Les autres scénarios donnent quatre réponses horaires en reprise à
  chaque phase. Au total, 26 des 40 sondes NTP rendent l’heure.
- Les RATE portent LI 3, strate 0, référence `RATE`, date de référence
  nulle et trois dates égales à l’origine du client. Le banc contrôle
  aussi leur signature éventuelle et l’absence de sauvegarde dans
  l’historique des réponses horaires.

## Contrôles et limites

Le [pilote](traffic.py) réutilise le [générateur NDP](../../tx-admission-20261230/ndp/ndp.py),
le [contrôle du lancement](../../tx-launch-20261230/stall/launch.py) et
le [modèle d’historique](../../xleave-20261230/score.py). Il reconstitue
les deux flux MII à partir des quartets et vérifie préambule, SFD,
cadence, intervalles, tailles, FCS et octets attendus. La comparaison
des réponses inclut les en-têtes IP, les sommes ICMP et UDP, les ports,
l’origine NTP unique, T2, T3 et la signature éventuelle. Les dates
dynamiques viennent de la décision et de la sortie du serveur. Le banc
les confronte à l’horloge observée au SFD TX et à la durée depuis le
SFD RX. Il contrôle aussi les données engagées avant émission et le
retour de l’identité et de la date de chaque confirmation.

Ces dix scénarios valides imposent les résultats observés au rejeu.
Ils couvrent des rafales finies à horloges continues 100/50/25 MHz, avec
un trafic de réponse de même taille que les demandes et une horloge
initialisée en strate 2. Ils ne démontrent aucune garantie de livraison
en surcharge prolongée. Ils ne couvrent ni les entrées malformées,
ni les sauts d’horloge, ni un PHY ou une carte physiques. Les mesures
utilisent le mode NTP classique et des clés publiques synthétiques.

## Rejeu hors ligne

Depuis la racine, avec Python 3.10 ou plus récent, Icarus et OpenSSL 3
ou ultérieur dans le `PATH`. Le rejeu d’origine utilise Python 3.14.8,
Icarus 13.0 et OpenSSL 4.0.3. Le SHA-256 du RTL compact à 1 024 clés est
`ba3dc917547199dc9490a149d1ea79571d4eb6d3819cff82b6badd20ab07617e`.

```sh
d=docs/reports/network-20261230/mix
w=out/network-20261230/mix/replay
rtl=out/tx-accuracy-20261230/v9/rtl/arty_top.v
mkdir -p "$w"
python3 -B "$d/traffic.py" "$rtl" "$w" > "$w/summary.csv"
cmp "$d/summary.csv" "$w/summary.csv"
cmp "$d/frames.csv" "$w/frames.csv"
```

Le pilote exécute un seul simulateur à la fois. L’option `--logs`
relit les journaux déjà présents dans le répertoire du rejeu.
