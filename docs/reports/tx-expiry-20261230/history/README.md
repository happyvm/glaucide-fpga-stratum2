# S02 — Historique entrelacé après annulation d’une réponse

**Aucune des 12 réponses annulées n’alimente une confirmation réutilisable dans ces essais.** Le serveur revient au mode classique quand la requête suivante présente le T2 annulé. Après réception du T2 de cette nouvelle réponse, il restitue exactement son SFD confirmé dans le T3 entrelacé suivant.

Le [banc](history.py) exécute les mêmes 24 séquences de quatre requêtes signées sur chacun des deux RTL compacts v5 et v6, 12 en IPv4 et 12 en IPv6. Les deux CSV concordent octet par octet. Sur les 96 réponses préparées par profil, 84 sortent intégralement sur les broches MII simulées. Parmi elles, 44 utilisent un T3 historique, dont quatre puisés dans la banque secondaire. Six des 12 réponses annulées avaient elles-mêmes utilisé un T3 historique.

## Enchaînements

Chaque ligne du tableau décrit quatre requêtes successives du même pair avec la même clé synthétique. Un chiffre dans la colonne de recherche désigne la réponse dont le T2 est présenté par le client. Zéro demande une réponse classique.

| Scénario | Recherche | Résultat observé |
|---|---|---|
| `chain` témoin | 0, 1, 2, 3 | Réponse classique puis trois reprises exactes du SFD précédent. |
| `chain` avec la première réponse annulée | 0, 1, 2, 3 | La 2 revient au mode classique. Les 3 et 4 réutilisent respectivement les confirmations des 2 et 3. |
| `chain` avec la deuxième annulée | 0, 1, 2, 3 | La 2 avait consommé la confirmation de la 1. La 3 revient au mode classique. La 4 réutilise la confirmation de la 3. |
| `retry` | 0, 1, 1, 3 | La 3 réessaie le T2 de la 1, déjà consommé. La 3 est classique, même si la 2 a été annulée. La 4 utilise la 3. |
| `promote` | 0, 0, 1, 3 | La 2 a déplacé l’entrée confirmée de la 1 dans la banque secondaire. La 3 retrouve cette entrée, même si la 2 a été annulée. La 4 utilise la 3. |

Le scénario `seed` mesure les quatre T2 avec les mêmes arrivées MII et des requêtes classiques. Chaque essai suivant exige l’identité de ses quatre T2 avec ces mesures. Cette préparation permet au banc de soumettre volontairement un T2 jamais reçu sur le fil. Le cas `retry` représente la retransmission d’un T2 effectivement reçu.

À la phase TX de 8 ns, la [suspension](../stall/README.md) dure 100 µs. Les deux positions testées avant le SFD nominal sont −860 ns et −20 ns. Dans le premier cas aucune sortie ne correspond à la trame annulée. Dans le second, 17 quartets sortent avant la coupure. La pause de contrôle à +20 ns conserve la trame et la confirmation. Le scénario `chain` couvre ces trois positions pour chacune des deux premières réponses. Les scénarios `retry` et `promote` comparent la position −860 ns à un témoin sans pause.

## Vérifications

Le pilote compare les octets au commit, les octets consommés par le MAC et les quartets sur les broches. Il contrôle les FCS, les sommes UDP, les signatures de réponse avec OpenSSL et l’identité des confirmations jusqu’au domaine réseau. Chaque réponse annulée consomme son créneau interne et son identifiant est retiré une seule fois par la voie d’échec. La capture interne existe, sans publication de son horodatage.

Le [modèle à deux banques](../../xleave-20261230/score.py) compare le contenu de l’historique à chaque décision. Le contexte principal peut déjà contenir le T2 annulé. La RAM de confirmation reste vide ou conserve la paire précédente. La discordance interdit de reprendre le T3 de la réponse annulée. Le pilote exige également que ce T2 ne soit jamais promu dans la banque secondaire.

Dans les [résultats](results.csv), `request`, `lookup` et les trois colonnes `*_before` sont des numéros de réponse dans la séquence, avec zéro pour une absence. `primary_before` et `secondary_before` donnent les deux contextes avant la décision. `confirmed_before` identifie la dernière paire confirmée. `hit` indique le choix du mode entrelacé au calcul de la réponse. `delivered` indique une trame intégrale sur les broches. `mac_t3` et `internal_sfd` incluent les créneaux annulés. `confirmed_sfd` reste vide en cas d’annulation. Les dates NTP sont en hexadécimal.

Les [contrôles négatifs](controls.py) modifient en mémoire les observations de huit séquences `chain` avec annulation. Ils injectent une fausse paire confirmée, une promotion indue, une utilisation entrelacée injustifiée ou une date sélectionnée périmée. Les 32 traces modifiées sont rejetées.

En v6, le [magasin TX](../../../../rtl/src/tx_words32.rs) utilise un compteur de phase sur deux bits et prolonge la fenêtre d’expiration de 400 cycles système, soit 4 µs. Les arrêts de ce banc suivent le commit ciblé. Après une pause de 100 µs, le commit suivant arrive au plus tôt 45,827 µs après la levée de la pause. La comparaison vérifie donc l’historique après reprise. Elle ne sollicite pas un nouveau commit pendant les 4 µs de garde.

Ces essais ne couvrent ni un arrêt permanent, ni un saut d’horloge, ni un autre pair, ni un PHY physique. Ils ne constituent pas une preuve pour tous les entrelacements possibles.

## Rejeu hors ligne

Depuis la racine du dépôt avec Python 3.10 ou plus récent, Icarus et OpenSSL. Les profils utilisent la clé publique synthétique d’identifiant 1.

| Profil compact | SHA-256 de `arty_top.v` |
|---|---|
| v5 | `6bdcf3b34ff0cd077c0133e31cd4b761715e5f6b9799ec56ec779c6295cb3794` |
| v6 | `f7d9e371d4eb8a60e62f09a645d8b2d071bb5df9f0b34d3e37ac5d2651bdafa4` |

```bash
set -euo pipefail
d=docs/reports/tx-expiry-20261230/history
v5=out/tx-expiry-20261230/rtl/arty_top.v
v6=out/tx-expiry-20261230/v6/rtl/arty_top.v
for top in "$v5" "$v6"; do
    work=$(mktemp -d)
    python3 -B "$d/history.py" "$top" "$work" | diff -u "$d/results.csv" -
    python3 -B "$d/history.py" "$top" "$work" --recheck | diff -u "$d/results.csv" -
    python3 -B "$d/controls.py" "$work"
done
```
