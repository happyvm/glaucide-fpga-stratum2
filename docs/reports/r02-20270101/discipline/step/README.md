# R02 D1 · Saut confirmé en service

**1er janvier 2027 · D1 qualifié hors carte pour le profil v1.** Ce banc impose une cadence de mesures à la chaîne de discipline. Le [banc du client](../integration/qualification/README.md) mesure les intervalles réels de son ordonnanceur avec gigue, pertes et dérive.

## Résultat sur quatre amonts France

Le [banc Rust](../../../../../rtl/tests/d1_step.rs) utilise la chaîne réelle `ClientSync<BoardFrance, true>` depuis les mesures `Sample` et pertes `PollMiss`. Une rotation de 16 s entre amonts donne 64 s par amont. Les huit premiers tours établissent la synchronisation. Les temps partent de la première mesure décalée. Les deux signes donnent les mêmes délais à la précision du tableau.

| Écart introduit | Première strate 16 | Saut | Retour en strate 2 | Mesures par amont depuis le saut au retour |
| --- | ---: | ---: | ---: | --- |
| ±1 s sur un seul des quatre | Aucun retrait | Aucun | Synchronisation maintenue | Sans objet |
| ±1 s sur les quatre | 16,100 s | 592 s | **832 s** | 4 / 3 / 4 / 4 |
| ±1 s sur trois, quatrième absent | 32,000 s | 576 s | **832 s** | 4 / 4 / 4 / 0 |
| Quatre décalés, délais variables après saut | 16,100 s | 592 s | **832 s** | 4 / 3 / 4 / 4 |
| Quatre décalés, retour progressif d’un à trois amonts | 16,100 s | 592 s | **1 440 s** | 13 / 8 / 4 / 0 |

Les [dix trajectoires](step.csv) vérifient la commande exacte en 32.32 et le retour de la nouvelle génération huit fronts SYNC plus tard. Le statut indique la strate 16 aux deux instants. Le banc exige le retour d’au moins quatre mesures sur trois amonts distincts avant toute republication et contrôle la reprise effective. Avec un retour progressif, cinq tours à un seul répondant puis cinq à deux laissent l’heure indisponible. Le serveur attend le troisième amont utilisable. Avec un seul amont décalé, les 21 observations sur 1 280 s ne produisent ni saut ni commande de fréquence.

Dans le cas nominal, les **13 min 52 s** incluent la détection, la confirmation et la reconstitution des filtres. La fréquence nominale et les références sont idéales. Chaque saut corrige exactement ±1 s, avec une commande de fréquence nulle pendant tout l’essai. L’erreur simulée est donc nulle. La dispersion annoncée au retour dans les cas à délais fixes vaut 61 485 unités de 2⁻¹⁶ s, soit **938,187 ms**. Elle reflète notamment les entrées encore vides du filtre. Elle ne mesure pas l’erreur réelle d’une carte.

La [référence sans saut](../fast/README.md) n’entame le rattrapage qu’à 912 ou 960 s avec les mêmes arrivées. Le [banc de convergence du servo](../slew/README.md) observe la strate 2 après 2 656 à 2 688 s avec des sélections idéales. Les deux bancs injectent les mesures à des points différents. Leurs durées ne permettent pas de calculer un facteur d’accélération de bout en bout.

## Règles à qualifier

Les seuils ci-dessous sont des **paramètres d’essai** choisis pour le profil à quatre adresses distinctes. Ils n’ont pas été ratifiés comme exigences d’exploitation.

1. Après démarrage, une estimation de valeur absolue strictement supérieure à 128 ms retire le verrouillage. Au-delà de 1 000 s, PANIC garde la priorité. Une estimation isolée ne suffit jamais à sauter.
2. La sélection transmet la seconde de calcul et trois indicateurs dans les 544 bits de `Selected`. Au moins trois des quatre emplacements configurés doivent survivre. Pour chacun, la mesure de délai minimal a moins de 512 s. Le dernier échantillon utilisable doit confirmer cette mesure à 8 ms près et dater de 0 à 64 secondes entières. Un échec du dernier sondage annule son témoignage. Les estimations filtrées restent à 8 ms au plus de celle du pair système, les gigues à 16 ms au plus et les annonces LI à zéro.
3. Deux groupes de la même génération doivent concorder à 8 ms près et leurs secondes de calcul être espacées de 66 à 192 s incluses. Un T4 filtré inchangé ou antérieur ne peut contribuer à un nouveau groupe que pendant un grand écart déjà reconnu, avec au moins une réponse corroborante de la seconde courante ou précédente. La boucle PI et la revalidation exigent toujours un T4 filtré croissant dans la génération.
4. Le saut exige SPIK sans maintien du verrouillage, sans PANIC et sans calcul de correction simultané. L’époque 32 767 ne peut plus autoriser un tel saut. Le servo attend le changement d’époque, puis une mesure valide traitée, d’erreur au plus 1 ms, sans vote LI retenu, avec trois survivants au minimum. Les données proviennent de la nouvelle génération. Le T4 de chaque survivant doit avoir moins de huit périodes, soit 512 s. La seconde locale doit avoir dépassé celle de la commande. Après un recul de 1 000 s exactement, cette dernière garde peut maintenir l’alarme pendant environ 1 000 s.
5. Le [banc du servo](../../../../../rtl/tests/support/servo_step.rs) couvre les deux signes, le passage d’ère, les limites temporelles et la reprise avec une nouvelle PANIC. Une correction pendant l’attente du retour d’époque ne permet pas de publier. Si PANIC survient après le saut, sa deuxième bonne correction peut également revalider l’heure lorsqu’elle satisfait les conditions D1. La politique D3 reste applicable.

## Pourquoi séparer confirmation et reprise

Le filtre conserve le T4 de la mesure de délai minimal parmi huit échantillons. Les quatre amonts peuvent donc répondre régulièrement sans présenter ensemble trois T4 de moins de 64 s. Le [premier essai](strict.csv) réutilisait ce critère strict après le saut. Pendant vingt tours, le minimum de délai de chaque amont se décalait de deux périodes par rapport au suivant. Le retour aux délais fixes à 1 952 s n’a permis la republication qu’à 2 464 s.

Le candidat permet aux filtres renouvelés de retenir les meilleurs échantillons sur huit périodes. La strate 2 revient dès 832 s avec ces mêmes délais déphasés. Dans le [premier essai](before.csv), elle disparaissait de nouveau pendant 3,200 µs à 1 952,000030680 s. Le [banc historique](holdover/README.md) rejouait cette durée imposée. La [mesure dans les deux tops](../integration/replay/README.md) établit que 120 ns restaient avant l’échéance lors de la correction suivante. Après correction de l’âge, les dix trajectoires exigent l’absence de rechute.

## Vérification et limites

- Les [121 tests Rust](rust.txt) couvrent `client_sync` (26), `servo` (46), `sync_state` (48) et le banc à quatre amonts (1). La [co-simulation](cosim.txt) confronte le RTL et le Rust cycle par cycle dans 430 scénarios, y compris au dernier bit de la fraction NTP et lors d’un renouvellement exactement à l’échéance.
- Les [résultats formels](formal.txt) totalisent 90 assertions par induction, neuf objectifs de couverture et trois mutations rejetées. Les 51 assertions du servo incluent les invariants de fréquence et de commande adaptés au prototype. Les moniteurs précédents de sélection et de PANIC en ajoutent 5 et 11. Le [comptage des emplacements](quorum.svh) en vérifie 12 et la [commande de saut](command.svh) 11. Le [guide](guide.svh) accélère le temps pour atteindre les deux signes du saut et une reprise. Il ne contraint pas les inductions.
- Le sélecteur et le servo à 25 MHz sont [générés séparément](emit.rs). Le banc accélère les plages inactives entre les événements et reproduit le délai de retour de l’horloge. Les [preuves sur le top](../integration/epochs/README.md) complètent ces vérifications locales.

**Portée.** Ces durées caractérisent les arrivées imposées. Les [essais du client complet](../integration/qualification/README.md) distinguent le délai de confirmation de celui de la revalidation sous dérive. Les [réponses engagées pendant un recul](../integration/rewind/README.md) sont examinées séparément.

## Rejeu

Depuis la racine, avec les dépendances Cargo disponibles localement et les outils de la [qualification](../README.md#preuves-et-rejeu), lancer le [script](run.sh). Il crée un répertoire privé sous `out/`, copie les sources intégrées, rejoue les simulations et les [preuves](check.sh) puis compare les résultats. Le relevé historique `strict.csv` du premier essai est conservé séparément.

```bash
bash docs/reports/r02-20270101/discipline/step/run.sh
```
