# D1 · Réponses NTP en cours pendant un recul d’horloge

**Aucune réponse NTP complète ne mélange les deux époques.** Sur les deux tops France, le banc vérifie 62 scénarios appariés, soit 124 simulations utiles, 744 requêtes et 636 réponses complètes. Les 32 simulations de préparation qui déterminent les dates à redemander sont exclues de ce bilan. Les [résultats](results.csv) regroupent les deux profils après comparaison de toutes les traces, y compris les trames MII.

**Limite physique à conserver dans le bilan.** Dans 24 cas par top, un préfixe Ethernet est déjà visible quand l’annulation parvient au TX. Il contient les sept octets de préambule, le SFD et un octet de destination. La sortie se tait 120 ns après le SFD. Le retrait est négatif, aucun horodatage TX n’est enregistré pour ce préfixe et le paquet suivant passe. Le critère D1 porte sur les dates NTP délivrées et leur réemploi. Il ne garantit pas une sortie Ethernet toujours silencieuse lors d’un abandon.

## Six requêtes par scénario

Le banc utilise les broches MII simulées des deux Verilog générés, en IPv4 et IPv6, en clair et avec signature. Il injecte sur le canal des mesures amont quatre sources tournantes, une mesure toutes les 16 s. Le filtre, la sélection, la discipline, l’accumulateur et les passages d’horloge restent actifs. Le [calendrier](../replay/inputs.svh) avance l’accumulateur par incréments nominaux de 10 ns pendant les intervalles sautés. Toute correction de fréquence non nulle arrête le banc. Le vérificateur recalcule chaque T4 à partir de la date initiale.

1. Un premier client reçoit une réponse de strate 2 avant l’écart. Sa date de réception T2 sert ensuite à interroger le cache.
2. Un deuxième client interroge le serveur au voisinage du recul. Le décalage d’entrée balaie la réception, la décision, la sortie du mot contenant T3, la fin de réponse, le commit, le SFD et la confirmation. Sa case de cache est distincte.
3. Ce deuxième client revient 100 µs après la mesure décisive. Le T2 reflète déjà le recul. Les réponses complètes aux requêtes 2 et 3 indiquent LI 3 et strate 16.
4. Après le retour en strate 2, le premier client redemande son ancien T2. Le cache reconnaît la ligne et la confirmation. Son âge seul est inférieur à 2 048 s. La barrière d’époque interdit sa consommation et le serveur répond en mode classique.
5. Le même client redemande le nouveau T2 de la quatrième requête. Le T3 transmis est la capture SFD confirmée de cette quatrième réponse.
6. L’échange entrelacé suivant réutilise de même la capture de la cinquième réponse.

Pour chaque trame complète, le vérificateur contrôle le préambule, le FCS, les ports, la longueur et la somme UDP, la version, le mode, LI, la strate, l’origine, T2, T3 et le cas échéant la signature. Il associe chaque commit à la capture, au retrait et à la confirmation par la case et le T2. Le nombre de confirmations doit coïncider exactement avec celui des réponses complètes. Les deux derniers T3 sont comparés aux captures antérieures, indépendamment de l’ordre numérique de T2 et T3.

Après comparaison des deux profils, vingt contrôles négatifs modifient des copies des traces. Les quatre formats détectent chacun un retrait accepté à tort, deux demi-octets de trop, un T3 emprunté à la nouvelle époque, une ancienne association consommée ou une confirmation vidée.

## Résultats par top

| Sort de la deuxième requête | Cas |
|---|---:|
| Ancienne époque déjà détectée à la prise des métadonnées | 4 |
| Décision refusée après un changement d’époque | 6 |
| Annulation avant émission des métadonnées | 2 |
| Réponse ouverte puis abandonnée au dernier mot, sans commit | 6 |
| T3 figé, capture SYS de la nouvelle époque, préfixe interrompu | 24 |
| Sortie entièrement muette après une pause TX | 4 |
| Réponse complète en alarme | 16 |

Les deux scénarios de pause suppriment aussi huit troisièmes réponses par top. Les 372 requêtes se répartissent donc entre 318 réponses complètes, 18 abandons avant commit, 24 préfixes interrompus et 12 suppressions muettes.

Pour le recul de 5 s, le front SYS qui applique la commande définit l’origine temporelle. La nouvelle valeur de l’accumulateur est observable au front suivant, à +10 ns, et le serveur observe le changement d’époque à +130 ns. Un gel de T3 exactement sur ce dernier front entraîne l’abandon. Un gel 20 ns plus tôt laisse passer le dernier mot, puis le contrôle de lancement constate l’écart.

| Cas | SFD aux broches | Capture SYS | Conséquence |
|---|---:|---:|---|
| `previous_sfd` | −65 ns | −40 ns | Trame complète et confirmation de l’ancienne époque |
| `same_edge` | −25 ns | 0 ns | Capture encore antérieure au recul, trame complète |
| `cross_capture` | −5 ns | +20 ns | Préfixe interrompu malgré un SFD antérieur au recul |
| `next_sfd` | +15 ns | +40 ns | Préfixe interrompu |

Les cas `delayed_alarm` et `delayed_synced` suspendent l’horloge TX après la capture du SFD de la deuxième ou de la première réponse. Les retours positifs de ces départs arrivent entre 112,46 et 115,66 µs après le recul. La confirmation garde la date du départ initial. Elle ne rend pas réutilisable l’ancien T2 lors du retour en strate 2.

Les demandes reçues au voisinage du recul sont traitées en alarme. Leurs réponses emploient donc le format classique. En mode entrelacé, T3 est une date historique et le contrôle de lancement repose sur la cadence TX. Le banc exerce ce mode après revalidation. La coupure d’une réponse entrelacée au moment même du recul reste du ressort des [preuves locales](../recul-preuves/README.md).

## Portée et rejeu

Après 32 mesures d’acquisition, l’écart apparaît à `j=0`. Sur ce calendrier, la strate 16 est observée à `j=4`. Le servo commande le saut à `j=35`, 560 s après le début de l’écart, plus 34,68 µs de traitement. La strate 2 revient à `j=50` après les reculs de 5 et 64 s, et à `j=85` pour 720 s, soit respectivement 240 et 800 s après la mesure décisive à la granularité du banc. Ces temps ne bornent pas la reprise réelle. Les délais des mesures restent fixes avant le recul. La [campagne de cadence](../cadence/README.md) étudie les variations amont.

Les pauses TX sont des contraintes de simulation. En particulier, `delayed_synced` maintient une première émission engagée pendant que les mesures amont sont injectées indépendamment de TX. Ce cas teste le retour tardif d’une confirmation de strate 2 malgré le changement d’époque. Il ne modélise pas la continuité d’un service physique lorsque TX est arrêté. Les essais ne couvrent pas toutes les phases d’horloge. Aucune opération sur la carte ou le réseau.

Le CSV donne les dates NTP 32.32 en hexadécimal. `launch_ns` est le délai programmé depuis la mesure décisive avant le prochain front RX. Les colonnes de `meta_ns` à `retire_ns` sont relatives au front SYS du saut. `slot_ns` désigne une occasion de lancement interne quand la sortie est muette. `t3_internal` peut désigner une valeur abandonnée. `delayed_retire_ns` suit le retrait de la réponse retenue.

Depuis la racine, avec Verilator, Python, OpenSSL et les deux tops France à clés de test synthétiques intégrant la confirmation par mesures récentes, exécuter la commande suivante. Les traces restent dans un dossier privé sous `out`.

```bash
bash docs/reports/r02-20270101/discipline/integration/rewind/run.sh "$COMPACT" "$SFD"
```
