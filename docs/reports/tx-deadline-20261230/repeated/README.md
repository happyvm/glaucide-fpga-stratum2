# S02 · Retard TX cumulé par trame

Le 30 décembre 2026, le RTL compact v8 (`58644945`) corrige les 20
réponses qui dépassaient 100 ns sur les 26 scénarios principaux du RTL
v7 (`28ed19e5`). **Le seuil de neuf cycles ne garantit pas une précision
absolue de 100 ns.** Quatre [essais complémentaires](limits.csv)
reproduisent deux réponses transmises avec des erreurs de −105,007 et
−125,030 ns, ainsi que cinq suppressions de réponses à moins de 100 ns.

## Les 26 scénarios principaux

Le [banc](deadline.py) rejoue les [18 rafales mixtes](../../tx-admission-20261230/repeated/README.md)
et [huit contrôles supplémentaires](v7-extra.csv) aux phases TX de
8 et 21 ns. Chaque rafale comporte 20 demandes à l’intervalle minimum
de 960 ns, puis deux sondes après 120 µs de silence RX supplémentaire.
Les [résultats NTP](v8.csv) utilisent l’horloge système au lancement du
quartet D comme référence.

| Vérification | Résultat sur v8 |
|---|---:|
| Réponses NTP complètes et confirmées | 216 sur 260 |
| Annulations longues conservées | 24 sur 24 |
| Nouvelles annulations à la prise du SFD | 20 |
| Erreur absolue maximale sur les réponses conservées | 84,983 ns |
| Erreur absolue minimale au SFD interne sur les réponses annulées | 114,786 ns |
| Sondes de reprise complètes | 52 sur 52, au plus 44,936 ns |
| Réponses ARP et annonces de voisinage IPv6 complètes | 156 de chaque |

- `short30`, `short`, `dense20` et `dense10` retirent chacun les deux
  réponses signées visées aux deux phases. `short20` conserve les quatre
  réponses retardées de 80 ns.
- `arp15` et `arp8` retardent l’ARP 3 pendant que la réponse IPv6 4
  attend déjà en file. Son commit est à 101 895 ns et les premières pauses
  arrivent à 102 088 ou 102 101 ns. Les 15 pauses de 10 ns ou 8 pauses de
  20 ns donnent 15 ou 16 cycles de retard. Seule la réponse 4 est annulée
  dans chacun des quatre essais. Les écarts qu’elle aurait portés vont de
  −165,077 à −185,100 ns.
- `last_only` ajoute trois pauses de 10 ns à la réponse 4. `separate`
  ajoute les mêmes pauses aux réponses 1 et 4. Le banc mesure trois
  cycles sur la réponse 4 dans les deux cas. Aucun rejet ne subsiste sur
  ces [témoins de report du retard](../../tx-admission-20261230/gaps/carry.csv).

Les 20 nouvelles annulations laissent **18 quartets visibles** avec
TX_EN actif, soit le préambule, le SFD et le premier octet de destination.
Les 24 annulations longues en laissent zéro ou 17. Aucun cookie annulé ne
produit de confirmation. Le contrôle aux broches distingue donc une trame
complète d’un début de trame dont le SFD reste visible.

## Deux limites au voisinage du seuil

Le [complément](limits.py) cible ensemble les réponses 1, 4, 8 et 11,
une de chaque classe. Le banc principal ne ciblait que les préambules
signés dans ses cas de pauses brèves. Les mesures du tableau sont les
écarts en ns entre T3 et le SFD interne. Pour les réponses supprimées,
le banc vérifie aussi cet écart sur la réponse complète du témoin v7.

| Phase initiale | Pause sur chaque préambule | Décision v8 | 1 · IPv6 signé | 4 · IPv6 clair | 8 · IPv4 signé | 11 · IPv4 clair |
|---|---|---|---:|---:|---:|---:|
| 8 ns | 4 × 20 ns | Transmis | −74,739 | −94,995 | −75,204 | −75,437 |
| 21 ns | 4 × 20 ns | Transmis | −84,750 | **−105,007** | −85,216 | **−125,030** |
| 8 ns | 3 × 30 ns | Annulé | −84,750 | −74,971 | −65,193 | −75,204 |
| 21 ns | 3 × 30 ns | Annulé | −94,762 | −125,030 | −115,251 | −125,263 |

Le [magasin](../../../../rtl/src/tx_words32.rs#L446-L456) mesure la
variation de cadence à partir du premier mot accepté. L’erreur de
prédiction déjà présente à cet instant s’ajoute au retard. Par exemple,
à 21 ns, la réponse 11 du témoin sans pause vaut déjà −45,169 ns.
Avec 80 ns supplémentaires, elle atteint −125,030 ns et reste transmise.
Inversement, à 8 ns les quatre réponses de `edge90` sont annulées alors
que leur écart aurait été compris entre −84,750 et −65,193 ns. Les 90 ns
ajoutées à chaque cible modifient aussi la phase des suivantes.

Le contrôle principal exige zéro réponse transmise au-delà de 100 ns et
zéro suppression à 100 ns ou moins. Le complément plafonne séparément
les deux anomalies connues à deux dépassements et cinq suppressions
sous le seuil. Ces plafonds servent à détecter une régression. L’essai
laisse ouverte la maîtrise de l’erreur absolue de T3.

## Méthode et rejeu

Le [pilote commun](replay_cases.py) conserve les stimuli, le MAC et les
moniteurs historiques. Un observateur passif relève les fronts TX. Le
banc reconstruit les intervalles en cycles SYS à leur troisième front de
synchronisation. Il retire quatre cycles nominaux et borne la contribution
d’un intervalle à quatre cycles supplémentaires, conformément à la
saturation après sept absences. Il compare ensuite la somme depuis le
premier mot de la trame à la valeur de `drift` au SFD. Les suspensions
longues ont leur propre mécanisme de quarantaine (`pending`).

Les contrôles incluent contenu des trames, FCS, sommes UDP, CMAC avec
identifiants de test 1 et 1 024, ordre des octrois et des commits, quartets
visibles et retour des confirmations. `internal_error_ns` reste renseigné
pour une réponse annulée. `t3_pin_ns` et `confirmed_ns` exigent une réponse
complète. Les deux phases fixes et les arrêts synthétiques ne couvrent pas
les effets analogiques d’un PHY réel.

Depuis la racine, avec Python, Icarus et OpenSSL dans le `PATH`, sur les
tops compacts à 1 024 clés de test. La première commande Python suffit si
seul le RTL v8 est disponible. Les deux autres vérifient les témoins v7
et les essais de part et d’autre du seuil.

```sh
d=docs/reports/tx-deadline-20261230/repeated
w=out/tx-deadline-20261230/mix/replay
v7=out/tx-admission-20261230/v7/rtl/arty_top.v
v8=out/tx-deadline-20261230/v8/rtl/arty_top.v
mkdir -p "$w"
python3 -B "$d/deadline.py" "$v8" "$w/main" > "$w/v8.csv"
cmp "$d/v8.csv" "$w/v8.csv"
python3 -B "$d/replay_cases.py" "$v7" "$w/base" --cases arp15 arp8 last_only separate > "$w/v7-extra.csv"
cmp "$d/v7-extra.csv" "$w/v7-extra.csv"
python3 -B "$d/limits.py" "$v7" "$v8" "$w/limits" > "$w/limits.csv"
cmp "$d/limits.csv" "$w/limits.csv"
```
