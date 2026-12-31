# S02 · Comparaison du T3 classique au lancement MII

Sur les [36 simulations](accuracy.csv) du 30 décembre 2026, v9 retire
les huit réponses classiques encore décalées de plus de 100 ns en v8.
Il rétablit aussi les cinq réponses que le seuil de cadence supprimait
malgré une erreur inférieure à 100 ns. **Aucune autre décision de
transmission ne change.**

| Réponses NTP sur les mêmes 360 demandes | v8 | v9 |
|---|---:|---:|
| Complètes et confirmées | 308 | 305 |
| Annulées, sans confirmation | 52 | 55 |
| Transmises au-delà de 100 ns d’erreur absolue | 8 | 0 |
| Annulées à 100 ns ou moins | 5 | 0 |

## Les treize changements

Les [dates et erreurs individuelles](changes.csv) sont exprimées en ns.
Chaque écart compare le T3 présent dans la réponse construite à
l’accumulateur système au SFD interne. Pour les réponses annulées,
ce calcul indique l’écart qu’aurait porté la trame complète.

- Sur les [26 scénarios principaux](../../tx-deadline-20261230/repeated/README.md),
  v9 garde les 216 réponses complètes et les 44 annulations de v8.
- Dans `edge80` à la phase de 21 ns, v9 annule les réponses en clair
  IPv6 nº 4 et IPv4 nº 11, à −105,007 et −125,030 ns. Le retard cumulé
  de huit cycles était encore accepté par v8.
- Dans `edge90`, v9 laisse partir quatre réponses à 8 ns et une à 21 ns
  malgré les neuf cycles de retard. Leur erreur absolue va de 65,193
  à 94,762 ns. Les trois autres réponses ciblées restent annulées.
- Les [six pauses sur une trame précédente](../../tx-deadline-20261230/interval/window.py)
  tombent après la sortie de T3 et avant le premier mot accepté au
  magasin. V8 mesurait alors zéro ou quatre cycles de retard. V9 retire
  les six réponses concernées, décalées de 115,251 à 165,310 ns.

Les 72 sondes de reprise passent. Les 216 réponses ARP, 216 annonces
de voisinage IPv6 et 36 ARP de démarrage sont complètes et confirmées.
Les annulations peuvent laisser un début de trame visible aux broches.
Les huit nouvelles laissent le préambule, le SFD et un octet de
destination, soit 18 quartets avec TX_EN actif.

## Vérifications

Le [banc](accuracy.py) reprend les horloges, les stimuli et les contrôles
d’intégrité du [rejeu v8](../../tx-deadline-20261230/repeated/deadline.py).
Il exerce le top compact à 1 024 clés de test, deux phases TX de 8 et
21 ns, des requêtes IPv4 et IPv6 en clair et avec CMAC, et des pauses TX
pendant que les autres domaines continuent.

1. Le dernier mot de chaque réponse NTP a `keep=1100`. Le bit 0 des
   données, hors des octets valides, vaut 1. Ce bit peut persister sur une
   annonce de voisinage. La reconnaissance du paquet laisse alors le bit
   d’armement à 0. Tous les octets consommés par le MAC sont comparés à v8.
2. Pour chaque réponse classique, le banc extrait le T3 de 64 bits des
   octets engagés. Il vérifie `target_head[64] = 1` et
   `target_head[63:0] = T3 − 343` modulo 2⁶⁴. Cette borne combine une
   tolérance de 429 unités NTP et les 86 unités de correction de capture.
   Le délai non signé depuis cette borne est accepté jusqu’à 858 inclus.
   Le banc vérifie indépendamment la distance entre T3 et la date corrigée
   au SFD. La quarantaine des arrêts longs reste prioritaire.
3. Les dates d’octroi, de fin du FCS, de commit et de lancement interne
   restent identiques. Les confirmations et annulations inchangées sont
   comparées par numéro de trame, y compris les échanges entre domaines.
   L’oracle contrôle les quartets visibles et l’absence de confirmation
   pour toute réponse annulée.

L’erreur maximale absolue sur les réponses NTP complètes atteint
94,995 ns. Les essais portent sur le mode classique, deux phases fixes
et des ralentissements synthétiques. Ils ne couvrent pas les horodatages
entrelacés, le passage d’ère, les KoD ni les délais du PHY réel.

## Rejeu avec le seul RTL v9

Depuis la racine avec Python, Icarus et OpenSSL dans le `PATH`, sur le
top compact à 1 024 clés de test v9 (`ba3dc917`). Le pilote utilise les
[témoins v7](v7.csv) des dix essais complémentaires et les [36 empreintes
v8](v8.csv). Il lit aussi les témoins historiques des 26 scénarios
principaux déjà présents dans le dépôt.

```sh
d=docs/reports/tx-accuracy-20261230/repeated
w=out/tx-accuracy-20261230/mix/replay
v9=out/tx-accuracy-20261230/v9/rtl/arty_top.v
mkdir -p "$w"
python3 -B "$d/accuracy.py" "$v9" "$w" > "$w/accuracy.csv"
cmp "$d/accuracy.csv" "$w/accuracy.csv"
cmp "$d/changes.csv" "$w/changes.csv"
```

Chaque empreinte SHA-256 couvre la trace des transactions invariantes,
les mots admis, les octets du MAC, les dates de T3 et les résolutions
communes. Le bit de données hors `keep` est contrôlé séparément avant
normalisation. Les 13 changements attendus sont exclus uniquement de la
comparaison des résultats de transmission et contrôlés individuellement.

## Régénérer les témoins

Les options suivantes sont facultatives. La première voie utilise les
tops v7 (`28ed19e5`) et v8 (`58644945`) pour régénérer les deux CSV et
les comparer aux fichiers versionnés.

```sh
v7=out/tx-admission-20261230/v7/rtl/arty_top.v
v8=out/tx-deadline-20261230/v8/rtl/arty_top.v
python3 -B "$d/accuracy.py" "$v9" "$w" --reference "$v7" "$v8" > "$w/accuracy.csv"
cmp "$d/v7.csv" "$w/v7.csv"
cmp "$d/v8.csv" "$w/v8.csv"
```

Pour réutiliser les journaux antérieurs, remplacer `--reference "$v7" "$v8"`
par `--logs out/tx-deadline-20261230`. Ce mode utilise les journaux v7
de `v8/compare/base-{8,21}` et les journaux v8 de `mix/candidate` et
`v8/interval`. Il vérifie de nouveau ces témoins avant la comparaison.
