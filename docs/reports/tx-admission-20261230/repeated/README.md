# S01 · Arrêts TX répétés pendant une rafale mixte

Le [lot suivant](../../tx-deadline-20261230/README.md) mesure le retard par trame et précise les limites de cette approche sur le circuit v8. Les résultats ci-dessous concernent le lot v7.

Le 30 décembre 2026, le [banc MII](repeated.py) a vérifié la progression
sur le [RTL compact v7](v7.csv) (`28ed19e5`). **La file se vide après les
arrêts longs, mais des pauses brèves peuvent s’additionner avant le SFD
sans déclencher l’invalidation.** La plus grande erreur absolue de T3
observée sur une réponse complète et confirmée atteint 185,100 ns.

Les 18 simulations couvrent neuf cas aux phases TX de 8 et 21 ns. Elles
utilisent les vingt premières requêtes de la [rafale NDP](../ndp/README.md)
à l’intervalle minimum de 960 ns. Six sollicitations IPv6 et six requêtes
ARP alternent avec huit NTP, deux de chaque classe IPv4 et IPv6 en clair et
signé. Après 120 µs supplémentaires de silence RX, deux sondes vérifient la
reprise en IPv6 signé et en IPv4 clair. Le trafic reste entièrement simulé.

## Arrêts longs

Les indices commencent à 1 après l’ARP de démarrage. La pause allonge la
phase basse de TX de la durée indiquée et commence au front descendant
qui suit le quartet choisi. Les autres horloges et toutes les transactions
du cœur continuent. Le déclencheur suit le MAC interne même lorsque TX_EN
est déjà coupé.

| Cas | Pause par cible | Indices ciblés | Réponses NTP retirées sans confirmation à chaque phase |
|---|---|---|---|
| `control` | Aucune | — | Aucune |
| `before` | 10 µs avant le quartet D | 1, 4, 8, 11 | 1, 4, 8, 11, 15 |
| `after` | 10 µs après le quartet D | 1, 4, 8, 11 | 11, 15 |
| `neighbors` | 20 µs après le quartet D de deux NA et d’une ARP | 2, 5, 10 | 4, 8, 11, 15, 18 |

Les suspensions précédentes peuvent avoir déjà invalidé la cible. Dans
`after` à 8 ns, la réponse 11 entre au magasin à 161 455 ns et expire à
198 665 ns, avant le début de la quatrième pause à 200 688 ns. Le SFD
interne à 200 668 ns reste invisible aux broches. Les réponses 1, 4 et 8
sont déjà lancées au moment de leur pause et se terminent normalement.
La réponse 15 entre au magasin à 201 155 ns pendant la quatrième pause.

Sur les 24 annulations, 18 sont silencieuses et six laissent le préambule,
le SFD et un quartet d’adresse, soit 17 quartets visibles. Aucune
n’aboutit à une trame complète ni à une confirmation. Les 108 annonces
NA et 108 réponses ARP restent complètes. Dans `neighbors` la latence
maximale entre SFD atteint 78 459 ns. Les 36 sondes de reprise passent
toutes avec une erreur absolue de T3 au plus égale à 44,936 ns.

## Pauses brèves et erreur résiduelle

Les deux réponses signées ciblées portent les indices 1 (IPv6, clé de
test 1 024) et 8 (IPv4, clé 1). La position 1 suit le premier quartet du
préambule, la position 15 précède D. Le tableau donne T3 moins
l’accumulateur système au lancement de D, en ns.

| Cas | Positions | Pauses par préambule | IPv6 à 8 ns | IPv4 à 8 ns | IPv6 à 21 ns | IPv4 à 21 ns |
|---|---|---:|---:|---:|---:|---:|
| `control` | — | 0 | +5,122 | +4,889 | −4,889 | −5,122 |
| `short20` | 1, 5, 9, 13 | 4 × 20 ns | −74,739 | −74,971 | −84,750 | −84,983 |
| `short30` | 1, 5, 9, 13 | 4 × 30 ns | −114,786 | −115,018 | −124,797 | −125,030 |
| `short` | 1, 5, 9, 13 | 4 × 40 ns | −154,832 | −155,298 | −164,844 | −165,310 |
| `dense20` | 1, 3, …, 15 | 8 × 20 ns | −154,832 | −155,298 | −164,844 | −165,310 |
| `dense10` | 1 à 15 | 15 × 10 ns | −144,821 | −135,275 | −154,832 | −185,100 |

Dans ces cinq cas, le [détecteur du magasin](../../../../rtl/src/tx_words32.rs#L414-L431)
ne voit jamais huit échantillons SYS consécutifs sans transition. Chaque
front TX remet le compteur à zéro. Le délai des pauses s’accumule alors
que T3 est déjà signé. Deux répartitions différentes de 160 ns (`short`
et `dense20`) donnent les mêmes erreurs. `dense10` change aussi la phase
relative des horloges. À la phase initiale de 21 ns, la réponse 4, sans
pause dans son propre préambule, présente une erreur de −54,948 ns.

Sur les 156 réponses NTP complètes, 21 dépassent 50 ns d’erreur absolue
et 16 dépassent 100 ns. Les 20 réponses directement ciblées par les
pauses brèves sont toutes complètes, avec FCS, somme UDP et CMAC valides.
L’admission jusqu’au FCS ne suffit donc pas à borner l’erreur en présence
de ces ralentissements après commit. Un seuil sur la durée d’une pause
isolée laisse à étudier le retard cumulé entre la fixation de T3 et le SFD.

## Contrôles et limites

Le banc reprend le [décodage interne du MAC](../../tx-expiry-20261230/stall/positions.py)
et les contrôles de [contenu des trames](../ndp/ndp.py). Toutes les requêtes
atteignent le commit dans l’ordre. Le banc compare les mots engagés et
les octets reçus par le MAC, puis les quartets visibles aux broches. Il
retire les pauses du calcul de cadence uniquement. L’erreur de T3 et les
latences restent mesurées en temps absolu de simulation.

Le banc vérifie une résolution par cookie, la capture au troisième front
SYS avec correction de 86 unités NTP et toutes les confirmations jusqu’au
retour NET. Il vérifie que les réponses annulées restent sans confirmation.
Six altérations de traces à chaque phase ont été rejetées lors de la
qualification, sur la date de pause, un quartet visible, un octet du MAC,
un cookie annulé, une confirmation ou la date capturée.

Dans le CSV, `source_ns` et `internal_sfd_ns` donnent les dates des SFD
RX et TX interne. `visible_nibbles` compte les quartets avec TX_EN actif.
`quarantine` est échantillonné au commit. Une pause ultérieure peut encore
invalider la réponse. Les champs `confirm_ns`, `latency_ns` et `t3_pin_ns`
restent vides en cas d’annulation. Le seuil de 50 ns est vérifié sur le
témoin et les sondes de reprise. Les autres écarts sont consignés afin de
pouvoir comparer les variantes de détection.

Ces profils synthétiques dégradent délibérément l’horloge MII. Ils ne
mesurent ni la fréquence de tels incidents sur carte ni le comportement
d’un PHY réel pendant un arrêt. La progression observée sur ces rafales
finies ne garantit pas la reprise après une suspension arbitraire.

Les [essais complémentaires](../gaps/README.md) comparent quatre seuils, une fenêtre de huit intervalles et un compteur de retard. Ils étendent les interruptions aux quartets de la trame ARP qui précède un SFD NTP.

## Rejeu

Depuis la racine avec Python, Icarus et OpenSSL dans le `PATH`, sur le
top compact à 1 024 clés de test. Les deux phases sont séquentielles.

```sh
d=docs/reports/tx-admission-20261230/repeated
w=out/tx-admission-20261230/repeated/replay
mkdir -p "$w"
python3 -B "$d/repeated.py" out/tx-admission-20261230/v7/rtl/arty_top.v "$w/runs" > "$w/v7.csv"
cmp "$d/v7.csv" "$w/v7.csv"
```

Pour une comparaison ciblée, donner le chemin du RTL à comparer, un
répertoire de travail distinct et les options `--phases 8 21 --cases
short20 short30 short dense20 dense10`.
