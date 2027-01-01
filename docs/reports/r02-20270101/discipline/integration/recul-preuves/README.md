# D1 · Recul de plusieurs secondes et réponses en cours

**Le changement d’époque ne peut pas faire émettre une réponse complète avec le T2 d’avant et un T3 recalculé après le recul.** Le point de coupure du serveur est le transfert des octets 40 à 43, qui contiennent la seconde de T3. Côté émission, une seconde décision intervient quand SYS observe le SFD. Elle peut couper une réponse classique déjà engagée et laisser un préfixe Ethernet visible au MII.

Le contrôle du 1er janvier 2027 porte sur les deux profils France v1 et sur les commandes réelles de [D1](../epochs/README.md). Les [essais du top](../rewind/README.md) placent les reculs à différents stades de la réponse. Les preuves ci-dessous complètent ces essais pour des durées de blocage et des suites de dates arbitraires aux entrées du serveur.

## Où intervient le recul

N désigne le premier front NET qui observe la nouvelle génération de l’horloge. Les horloges NET et SYS voient la date à des instants distincts.

| État de la réponse | Conséquence |
|---|---|
| Réception ancienne ou décision encore à prendre à N | Le serveur détecte l’ancienne génération, même si les métadonnées n’arrivent qu’après N. Il ne publie aucune métadonnée de réponse. |
| Décision prise, métadonnées de sortie retenues à N | Le serveur annule, même si le consommateur se libère sur ce front. |
| Métadonnées transmises, mot de poids fort de T3 en attente ou transféré à N | Le serveur termine le flux avec le bit d’abandon sur le dernier mot. Le magasin annule les écritures provisoires. Aucun commit ni retour de date. |
| Mot de poids fort de T3 transféré avant N | Le mot de poids faible appartient à la même valeur figée, même après un blocage. Le statut et T2 restent ceux de la décision. Le contrôle au départ peut encore refuser la trame. |
| SFD déjà enregistré par SYS | Le choix de rejet est figé. Un succès peut revenir à NET après N avec l’ancienne capture. Il ne peut pas alimenter une nouvelle association de même T2. |

Le [suivi de la réponse](flight.svh) lie la décision, les mots effectivement transférés et le dernier mot. Il reprend le [compteur de mots E1](../../../entrelacement/active/freeze.svh) et le [contrôle de l’image d’en-tête P02](../../../../p02-cache-20261231/words.svh). Pour une réponse entrelacée, T3 est la date de départ confirmée de la réponse désignée. Sa valeur reste celle lue à la décision.

Le [suivi depuis les métadonnées d’entrée](guard.svh) vérifie que la perte du verrou interdit de consommer ou de sauver un contexte pour cette requête, même en cas de rétablissement du verrou. Une décision ordinaire en alarme conserve LI 3 et la strate 16 jusqu’à la sortie. Une décision RATE conserve LI 3 et la strate 0. Le statut s’échantillonne à la décision. Une requête de la nouvelle époque retardée avant cette décision peut donc voir le service déjà revalidé.

## Du commit au retour de date

Le [magasin](../../../../tx-accuracy-20261230/queue/README.md) conserve ensemble le mode, la cible et l’identité de chaque trame. Le [contrôle de lecture](../../../../tx-deadline-20261230/read/README.md) établit que la tête a été chargée avant la capture. Ce contrôle suppose le départ dans l’état initial sans reset ultérieur et une entrée validée lors de chaque prise en charge par TX. Pour une réponse classique marquée, la tolérance est de ±429 unités NTP autour de T3, soit environ 100 ns, après compensation de 86 unités sur la capture SYS. La comparaison reste valable au passage d’ère. Si la capture a reculé de plusieurs secondes par rapport à T3, le magasin refuse cette réponse. La comparaison porte sur les valeurs numériques. Le seul changement de génération ne suffit pas à déduire ce résultat.

Pour une réponse entrelacée, comparer au T3 historique n’aurait pas de sens. Le contrôle porte sur le retard cumulé de cadence, avec rejet à partir de neuf cycles. Dans les deux modes, la quarantaine d’une trame avant son départ reste possible. L’association du marqueur au mode en amont du magasin relève des [essais de mode](../../../../tx-accuracy-20261230/mode/README.md).

La [preuve multihorloge](../../../../tx-accuracy-20261230/cross/README.md) établit que le rejet décidé à la capture est visible au MAC au troisième front TX après le lancement interne. Un préfixe de **18 quartets** peut donc sortir, comprenant le préambule, le SFD et un octet de destination. Le retrait négatif libère la place et ne publie aucune date. Une confirmation positive, elle, concerne la date capturée au SFD. Elle peut précéder les derniers quartets MII selon [P02](../../../../p02-wire-20261231/README.md).

## Pourquoi une ancienne confirmation ne se substitue pas à la nouvelle

- La [preuve du cache](../../../entrelacement/delayed/README.md) suit une identité symbolique sur les deux voies. Un T2 sauvegardé avant N reste barré. Si la réponse n’avait rien sauvegardé, un retour reçu à N ou avant la première insertion ultérieure de même case et même T2 est couvert, y compris une collision sur le front d’insertion. Le cas strictement postérieur exige un argument d’ordre.
- Pour toute ancienne réponse encore susceptible de réussir à N, le onzième mot a déjà été transféré avant N. La [file de deux mots](../../../../p02-length-20261231/link.svh) implique que le routeur a déjà pris cette réponse. Sous les hypothèses de progression de [S01](../../../../s01-ntp-20270101/README.md), il reste donc au plus le budget entier depuis cette prise, soit **9,61283 ms** jusqu’au FCS, puis **0,00099 ms** pour la confirmation.
- La commande de saut en service exige une majorité et la revalidation exige une nouvelle majorité. Avec quatre associations, les deux ensembles ont au moins deux indices communs. La [borne de renouvellement E2](../../../entrelacement/repeat/relock/README.md), dont les [obligations de provenance ont été reprises pour D1](../epochs/README.md), impose **1,983383180 s** au minimum depuis N. Cela laisse **1,973769360 s** de marge avec TX continu. Le servo attend en plus une seconde locale strictement postérieure à la seconde de décision du saut et une correction recevable. Cette borne ne fixe aucun délai maximal de reprise.
- Avec des pauses TX successives, la [composition E1](../../../entrelacement/active/README.md) utilise l’ordre des succès et les transitions TX effectivement observées. Le routeur réserve la réponse pendant 352 fronts NET. L’accord Ethernet arrive en 340 fronts au plus. Une sonde de la nouvelle génération indispensable à la revalidation ne peut donc pas passer devant cette réponse. Si les deux transmissions réussissent, le canal commun livre la confirmation de la réponse avant celle de la sonde. Le budget est de **433 297 transitions** pour un seuil de 524 288. La marge de 90 991 transitions ne se convertit pas en délai maximal quand TX s’arrête.

La v1 peut réutiliser une valeur numérique de date entre époques. La [limite E2](../../../entrelacement/repeat/README.md) demeure. Le résultat concerne la provenance du T3 réemployé et la cohérence interne de la réponse. Il ne garantit pas l’unicité numérique des couples T2 et T3.

## Résultats et périmètre

| Banc | Assertions | Témoins | Contrôles négatifs détectés |
|---|---:|---:|---:|
| [Décision, en-tête et accès au cache](results.txt), par profil | 45 + 2 | 5 | 1 sur compact |
| [Confirmation tardive](results.txt), par profil | 53 | — | — |
| [Magasin commun](store.txt) | 73 | 48 | 24 |
| [Disponibilité de la tête](read.txt) | 9 | 7 | 3 |
| [Décision SYS et annulation TX](cross.txt) | 13 | 7 | — |

Ces nombres incluent les invariants de renforcement et les vérifications déjà présentes dans les bancs réutilisés. Les 47 assertions du serveur n’imposent aucune hypothèse de progression ni de date aux entrées. Le modèle P02 laisse libres le résultat de vérification de signature, la présence de clé et le compteur du limiteur. Le suivi des confirmations suppose des T2 sauvegardés dans une demi-ère commune. Les [cinq témoins](witness.svh) guident une requête IPv4 en clair. Ils exercent notamment un recul de cinq secondes au transfert de T3 haut et pendant l’attente de T3 bas. Leurs contraintes restent absentes des inductions. Le contrôle négatif supprime la propagation de l’abandon terminal sur une copie de travail.

La première induction ne conservait pas l’identité de T3 à tous les fronts après le mot haut. L’ajout de cet invariant au moniteur a rendu la propriété inductive. Une recherche de témoins sans guidage a dépassé 180 s. Les cinq témoins guidés passent sur les deux profils. L’induction des confirmations tardives a pris jusqu’à 175 s sur la machine de référence, proche de la limite de 180 s du pilote P02.

Le [pilote](prove.py) vérifie l’empreinte des **98 modules communs sur 104** de chaque profil par rapport aux [Verilog ND6](../../../../r02-nd6-20270101/floor39/inputs.sha256). Les six modules distincts sont le moteur SYNC, le filtre, la fourche, la sélection, le servo et l’état. Leurs obligations relèvent des contrôles de [discipline](../README.md) et d’[époque](../epochs/README.md). Le magasin est identique entre profils après retrait des deux sorties et de l’instance d’observation SFD. Ses preuves portent sur ce corps commun.

Les hypothèses de composition sont celles d’E1 et S01. Quatre amonts IPv4 distincts, réception sans perte, horloges SYS, NET, SYNC et RX continues à 100, 50, 25 et 25 MHz, fronts TX espacés d’au moins 40 ns, reset commun, absence de purge ou de sous-alimentation du MAC. Le format local des réponses IPv4 et IPv6, claires et signées, est celui de P02. Il s’agit d’une composition de preuves locales et de contrôles du top simulé. La métastabilité, la propagation dans le PHY et le timing après routage sortent de ce résultat.

## Rejeu

Depuis la racine du dépôt avec les deux Verilog privés indiqués par `COMPACT` et `SFD`, Python 3, SBY 0.72, Yosys 0.66, ABC, Z3 4.13.3 et Icarus 13.0 dans le `PATH`.

```bash
bash docs/reports/r02-20270101/discipline/integration/recul-preuves/replay.sh
```

Le [rejeu](replay.sh) conserve les modèles et les traces dans un répertoire privé neuf sous `out/` et compare les quatre synthèses de résultats.
