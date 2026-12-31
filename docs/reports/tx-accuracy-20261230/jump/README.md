# D02 et S02 — Saut de l’heure système autour du SFD en v9

**Sur les 24 sauts testés, aucune confirmation décalée d’une seconde n’est publiée.** Le magasin annule les 16 réponses dont la date de capture a changé. Il conserve les huit réponses dont la capture précède la mise à jour de l’heure. Les 24 requêtes suivantes reçoivent une réponse classique signée, avec LI 3 et strate 16. Les deux témoins sans saut reprennent exactement le SFD confirmé en mode entrelacé.

## Frontière observée

Le [banc](probe.py) reprend les deux requêtes IPv6 signées, les phases TX et les commandes de ±1 seconde du [banc de lancement](../../tx-launch-20261230/jump/README.md). Chaque instant du tableau est essayé avec les deux signes. Il est exprimé en nanosecondes par rapport au SFD de la première réponse sur les broches MII simulées.

| Application du saut | Phase 8 ns | Phase 21 ns | Résultat pour la première réponse |
|---|---|---|---|
| Après commit et avant SFD | −863, −3 | −876, −6 | 8 annulations. Le T3 préparé et l’heure au SFD diffèrent d’environ une seconde. |
| Strictement entre SFD et capture SYS | +7, +17 | +4, +14 | 8 annulations. T3 correspond à l’heure au SFD à 5,13 ns près. La capture interne inclut le saut. |
| Au front de capture SYS | +27 | +24 | 4 émissions complètes. La capture utilise encore l’heure précédant le saut. |
| Un cycle SYS après capture | +37 | +34 | 4 émissions complètes. La confirmation reste exacte. |

Le comparateur décide au front `sfd_e`, 24 ou 27 ns après le lancement du quartet D selon la phase. Il utilise la valeur de l’accumulateur avant la mise à jour de ce front. Dans les 16 cas coupés, la cible de la réponse est classique et `outside=1`. Les indicateurs `late` et `pending` restent nuls. Le magasin lit le T3 gelé avant le saut et la capture SYS compensée de 86 unités diffère de ce T3 de plus de 429 unités NTP.

**Le coût des huit sauts intermédiaires est une perte de réponse malgré un T3 correct au départ.** La comparaison protège la confirmation. Elle ne permet pas de retrouver l’instant exact du saut entre les fronts de deux domaines. Dans les 16 annulations, le MAC a déjà émis 18 quartets, soit le préambule, le SFD et un octet de destination. La fin de la trame est muette, puis le magasin retire l’entrée par la voie d’échec. La capture reste visible en interne.

## Requête suivante

Par phase, le banc relève le premier T2 puis génère le témoin entrelacé. Il conserve ses deux requêtes à l’identique pour les 12 injections, y compris le T2 renvoyé dans la seconde requête. En cas d’annulation, le banc connaît ce T2 par le témoin, bien qu’un client n’ait pas pu le recevoir sur le fil.

- Après les 16 annulations, la RAM de confirmation ne contient aucune paire pour le premier T2. Après les huit émissions complètes, elle contient ce T2 et le SFD confirmé.
- À la deuxième décision, les 24 sauts ont activé `xl_barred`. La barrière porte le T2 initial. Les indicateurs `fresh` et `synced` sont nuls. Le T3 classique de la deuxième réponse reste à 5,13 ns près de son propre départ.
- Chaque saut provoque aussi une deuxième trame ARP identique à celle du démarrage. Le banc la vérifie séparément, y compris son identifiant nul, sa fin et sa confirmation.
- Sans saut, la deuxième requête retrouve une entrée fraîche et reçoit une réponse de strate 2 dont le T3 égale le SFD confirmé de la première. Le comparateur de la fenêtre classique est inhibé pour cette réponse historique.

Les vérifications portent sur les octets au commit, les octets consommés par le MAC, tous les quartets sur les broches, les FCS, les sommes UDP, les deux signatures et les 140 bits de chaque confirmation jusqu’au domaine réseau. Le [modèle de l’historique](../../xleave-20261230/score.py) contrôle les deux banques. Les [contrôles négatifs](controls.py) modifient une seule observation par trace, sur le rejet, la date de capture, la RAM de confirmation ou l’activation de la barrière. Le banc rejette les 96 traces altérées.

Dans le [CSV](results.csv), `t3_pin_ns` compare le T3 préparé à la date de l’accumulateur au SFD et `capture_pin_ns` compare la capture compensée à cette même date. Ces valeurs incluent les trames tronquées. `recorded` identifie une confirmation effectivement enregistrée. `next_t3_reference_ns` compare le T3 de la seconde réponse à son propre départ après saut ou au premier départ pour le témoin entrelacé.

## Portée et rejeu

Le profil compact v9 démarre avec une synchronisation synthétique. Le banc commande l’entrée de saut du compteur pendant un cycle SYS, après le commit. Les horloges et les traitements de génération, d’annulation et de reprise restent actifs. La reprise observée concerne la réponse à la requête suivante sous perte de synchronisation. Les essais ne couvrent ni la resynchronisation du filtre, ni les annonces LI programmées, ni d’autres phases ou amplitudes. Il s’agit d’une simulation locale.

Depuis la racine du dépôt, avec Python 3.10 ou plus récent, Icarus et OpenSSL. Le SHA-256 du RTL utilisé vaut `ba3dc917547199dc9490a149d1ea79571d4eb6d3819cff82b6badd20ab07617e`.

```bash
set -euo pipefail
d=docs/reports/tx-accuracy-20261230/jump
top=out/tx-accuracy-20261230/v9/rtl/arty_top.v
work=$(mktemp -d)
python3 -B "$d/probe.py" "$top" "$work" | diff -u "$d/results.csv" -
python3 -B "$d/probe.py" "$top" "$work" --recheck | diff -u "$d/results.csv" -
python3 -B "$d/controls.py" "$work"
```
