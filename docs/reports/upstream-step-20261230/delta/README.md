# Pourquoi le pointeur TX recule plus tôt après le saut

Le 30 décembre 2026, quatre des 68 lignes du [banc classique](../../clock-step-20261230/classic.csv)
changent entre le [lot quatre sauts](../../four-step-20261230/README.md) et
[le lot amont](../README.md). Seul `rewind` change, dans les deux formats
de métadonnées. Le [rejeu instrumenté](timing.csv) cible les quatre cas en
clair avec métadonnées compactes sur les deux versions. Les votes LI 1 et
2 donnent les mêmes instants pour chaque famille.

**Le recalage des sondages change l’ordre entre ARP et la réponse NTP
annulée.** L’annulation arrive au même instant à la sortie du serveur.
La file TX reçoit plus tôt le dernier mot marqué en erreur et remet
son [pointeur d’écriture](../../../../rtl/src/tx_words32.rs#L464)
à la dernière position validée.

| Mesure en ns depuis le début de la simulation | IPv4 avant | IPv4 après | IPv6 avant | IPv6 après |
|---|---:|---:|---:|---:|
| Annulation au serveur | 60 715 | 60 715 | 62 335 | 62 335 |
| Première attribution à ARP après le saut | 60 895 | 61 375 | 62 495 | 63 095 |
| En-tête IP disponible | 60 915 | 60 915 | 62 535 | 62 535 |
| Attribution à IP | 61 115 | 60 915 | 62 715 | 62 535 |
| Attente de l’en-tête IP | 200 | 0 | 180 | 0 |
| Blocages en cours de transfert IP | 160 | 60 | 160 | 60 |
| Dernier mot erroné à l’arbitre | 61 655 | 61 355 | 63 355 | 63 075 |
| `rewind` dans la file TX | 61 795 | 61 495 | 63 495 | 63 215 |

Le [banc de saut](../../rust-review-20261222/leap.sv) démarre à la génération
1 et franchit la génération 2. Auparavant, le client se recalait au premier
saut uniquement. À la transition observée, le sondage du pair d’indice 2
déclenchait une résolution ARP. La [nouvelle décision](../../../../rtl/src/ntp_client32.rs#L709)
recale successivement les indices 1, 2, 3 et 0. La première résolution ARP
vient ensuite de l’indice 0. Elle concerne un amont IPv4 même quand la
requête reçue par le serveur est IPv6.

- **Avant le transfert IP**, l’[arbitre](../../../../rtl/src/tx_arb32.rs#L139)
  conserve le canal ARP `h0` jusqu’au dernier mot. L’en-tête IPv4 `h1` attend
  dix cycles réseau, l’IPv6 `h2` neuf. Après recalage, l’arbitre prend
  l’en-tête IP dès sa présentation. L’ARP passe après le dernier mot IP.
- **Pendant le transfert IP**, le nombre de mots acceptés reste de 19 ou
  24 selon la famille. Aucun cycle d’attente n’est dû au manque de données
  IP. Le signal `payload_ready` manque pendant huit cycles au lieu de trois
  lorsque l’ARP précède IP. Le [préfixe Ethernet](../../../../rtl/src/eth_tx32.rs#L29)
  prend l’en-tête IP un cycle plus tard relativement à l’attribution et
  son canal de sortie reste plein pendant quatre cycles. Le
  [bloc FCS](../../../../rtl/src/fcs32.rs#L135) reçoit 42 octets ARP,
  complète le mot à 44 octets, ajoute quatre mots de remplissage et émet
  le FCS à 60 octets. Ces cinq cycles de blocage supplémentaires à 50 MHz
  expliquent les 100 ns communes aux deux familles.
- **Après le dernier mot erroné**, le délai reste de 80 ns jusqu’à
  `fcs.abort` puis 60 ns jusqu’à `rewind`. Le total gagné est donc de
  **300 ns en IPv4** et **280 ns en IPv6**. Les huit simulations ne montrent
  aucune validation NTP ni sauvegarde de cache pour la demande annulée.
  Seule la demande suivante reçoit une réponse, en LI 3 et strate 16.
  Sa validation reste à 94 655 ns en IPv4 ou 97 975 ns en IPv6.

Ces mesures concernent le rejet interne d’une trame. Elles ne quantifient
pas le temps de réponse NTP sur le réseau.

## Rejeu

Le [moniteur passif](observe.sv) lit les contrôles du client, d’ARP, de
l’arbitre, de l’émetteur Ethernet et de la file TX. Le [pilote](replay.py)
réutilise le stimulus et le décodeur du [banc classique](../../clock-step-20261230/step_mii.py)
avec sa clé publique de test. Il exécute les huit simulations en série,
vérifie les transitions et compare les deux versions. Depuis la racine
avec Python 3, Icarus et les deux exécutables locaux de `top_gen` disponibles,
lancer les commandes suivantes.

```sh
set -eu
d=docs/reports/upstream-step-20261230/delta
work=out/upstream-step-20261230/delta
mkdir -p "$work"
TMPDIR="$PWD/$work" python3 -B "$d/replay.py" \
  out/four-step-20261230/top_gen \
  out/upstream-step-20261230/top_gen > "$work/replay.csv"
cmp "$d/timing.csv" "$work/replay.csv"
```
