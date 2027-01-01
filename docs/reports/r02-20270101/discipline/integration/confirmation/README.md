# R02 D1 · Confirmation du saut et réponses pendant un recul

**1er janvier 2027 · D1 clos hors carte pour le profil France v1.** Pour ±1 s, avec les minima de délai déphasés dès l’apparition de l’écart, la stratégie précédente revenait en strate 2 après 56 à 58 minutes. Sur le même calendrier, le saut intervient à **576,259 s**. La strate 2 revient à **832,257 s** après une acquisition avec saut et à **584,757 s** si les sondes rapides restent disponibles.

La confirmation et la remise en service ont des critères différents. Une dérive de +5 ppm introduite avec le décalage, des trajets asymétriques et une acquisition qui a déjà consommé la reprise rapide portent le retour à **6 272,007 s**. La quatorzième correction permet alors de respecter le seuil de 1 ms. Les bancs ne donnent aucune borne universelle du délai de reprise.

## Pourquoi deux groupes sont nécessaires

Le [cas de référence](../cadence/variable/README.md) fait tourner les minima des quatre filtres, chacun conservant la mesure du meilleur trajet parmi huit. D’abord, les T4 des minima ne sont pas assez récents ensemble. Ensuite, même en contrôlant la fraîcheur sur les derniers paquets, la date du meilleur trajet peut rester inchangée pendant plusieurs sondages. La boucle de fréquence a raison d’écarter ce doublon. Le saut exige une vérification indépendante des nouvelles réponses.

1. Le [filtre](../../../../../../rtl/src/clock_filter.rs) utilise le classement existant. Quand il classe la dernière réponse utilisable, il compare son décalage à celui du minimum dans la même fenêtre. Le seuil inclusif est de 34 359 738 unités en 32.32, soit environ 8 ms. Une perte, une réponse inutilisable, une différence excessive ou un minimum qui ne correspond pas au résultat publié exclut la confirmation par ce pair. Le T4 filtré reste inchangé.
2. La [sélection](../../../../../../rtl/src/selection.rs) exige au moins trois survivants sur quatre. Chaque survivant doit confirmer son minimum par une dernière réponse âgée de 0 à 64 secondes entières de calcul. Son T4 filtré a moins de 512 s. Les écarts filtrés sont à 8 ms au plus de celui du pair système, la gigue à 16 ms au plus et LI vaut zéro. Le veto du quatrième s’applique tant qu’il survit au regroupement. Quatre emplacements supposent quatre adresses configurées distinctes.
3. Le [servo](../../../../../../rtl/src/servo.rs) conserve le seuil strict de 128 ms et donne priorité à PANIC au-delà de 1 000 s. Après retrait du verrouillage pour grand écart, il peut compter une confirmation avec un T4 filtré inchangé ou antérieur si au moins un survivant a confirmé dans la seconde courante ou précédente. La sélection doit arriver dans la seconde de calcul ou la suivante. L’exception se limite à la préparation et à la commande du saut.
4. Les deux sélections de la même génération sont espacées de 66 à 192 secondes entières et leurs estimations concordent à 8 ms près. Même au passage d’ère, les secondes des réponses du second groupe suivent celles du premier de 2 à 256 unités. Le même paquet ne peut donc pas servir deux fois. Ce critère établit la séparation des observations, sans garantir l’indépendance physique des horloges amont.
5. Le saut a lieu en strate 16. La revalidation exige la nouvelle génération, une majorité renouvelée, une correction réellement acceptée avec T4 filtré croissant, LI nul et un écart estimé d’au plus 1 ms. Après un recul, la seconde locale doit aussi avoir dépassé celle de la commande. Les restrictions après PANIC, les intervalles de sondage et les limites de fréquence sont conservés.

Le [format interne](../../../../../../rtl/src/ntp_types.rs) passe de 453 à 486 bits pour `PeerStat` et de 543 à 544 bits pour `Selected`. Les champs ajoutés sont en tête. Les trois canaux de sélection transportent le bit supplémentaire. Les moniteurs UART utilisent les 453 et 509 bits historiques.

## Vérification de bout en bout

| Banc | Résultat et portée |
|---|---|
| [Ordonnanceur, quatre amonts et fréquence appliquée](../qualification/README.md) | 40 trajectoires, 8 536 mesures, 176 expirations. Un saut dans chacun des 34 cas concordants, aucun dans les six contrôles. Les deux groupes de T4 effectivement observés sont séparés d’au moins 63,749 s. |
| [Recul de 5, 64 et 720 s](../rewind/README.md) | 62 scénarios sur chacun des deux tops. Sur 744 requêtes, 636 réponses complètes cohérentes, 36 abandons avant engagement, 24 suppressions muettes et 48 préfixes interrompus. IPv4 et IPv6, clair et signé. |
| [Correspondance des confirmations](../recul-preuves/README.md) | Une ancienne référence ne sert pas au nouvel échange. Les réponses entrelacées reprennent avec des dates confirmées après revalidation. Les preuves précisent les hypothèses de demi-ère et de progression. |
| [Maintien à huit périodes](../replay/README.md) | 126 simulations et 756 réponses vérifiées. Aucune expiration prématurée. Sur le banc à pertes intermittentes, deux dépassements réels de 24 µs produisent chacun 24,04 µs de retrait à SYNC. |
| [Rust](../rust.csv) et [test long](../extra.txt) | 1 120 succès par défaut, dont 149 sur le top multihorloge. L’essai à ±500 ppm passe séparément. 126 tests Python du client et 12 contrôles du décodage UART réussis. |
| [Co-simulation de la discipline](../../step/cosim.txt) et [des derniers échantillons](cosim.txt) | 432 scénarios Rust/Verilog ciblés sur 22 tests. |
| [Implantation SFD](floor39/README.md) | 12 150 slices, 76,66 %. Respect des fréquences à 100/50/25 MHz avec 50 ps d’incertitude de hold. |

**Limite physique.** Une annulation décidée à la capture SYS peut parvenir au MAC trois fronts TX après le début du SFD. Dans les 48 cas observés, le préambule, le SFD et un octet de destination sont visibles, sans trame NTP complète, sans confirmation positive et sans T3 réutilisable. Une réponse déjà figée peut terminer avec son statut d’origine. La v1 accepte la répétition de valeurs de dates entre générations selon la [décision E2](../../../entrelacement/repeat/README.md).

## Preuves et rejeu

Les [22 assertions](results.txt) vérifient le lien entre la dernière insertion et le minimum publié, le stockage par emplacement et la séparation des fenêtres modulo l’ère. Les deux tops ont les mêmes modules de filtre, de sélection et de servo. Le témoin guidé conserve le T4 du minimum entre deux groupes, couvre les deux signes et la reprise. La restauration du blocage sur T4 constant fait échouer la propriété de commande. Le guide contraint uniquement ce témoin et son contrôle négatif.

Les [25 assertions du chemin intégré](../results.txt) portent sur l’âge, le veto, le comptage et la commande. Le rejeu Icarus contrôle par top 1 100 événements de filtre et 1 994 événements de sélection. Les [preuves de composition](../epochs/README.md) couvrent le retrait du statut avant la commande et la revalidation dans la nouvelle génération. Les périmètres se recoupent.

Depuis la racine, avec les outils locaux et les deux Verilog privés identifiés par leurs [empreintes](floor39/inputs.sha256), utiliser la [procédure d’intégration](../README.md#rejeu-local) et les scripts des bancs ci-dessus. Pour isoler le contrôle des réponses récentes, utiliser un répertoire neuf.

```bash
set -euo pipefail
umask 077
D="$PWD/docs/reports/r02-20270101/discipline"
A="$D/integration/confirmation"
W=$(mktemp -d "$PWD/out/d1-check.XXXXXXXX")
python3 "$A/prove.py" "$COMPACT" "$SFD" "$W/proof" | diff -u "$A/results.txt" -
bash "$D/replay.sh" "$W/evidence" evidence | diff -u "$A/cosim.txt" -
```

Les mesures sont simulées, avec les plages inactives accélérées selon chaque banc. Aucune programmation de la carte. La clôture fonctionnelle ne change pas le verdict d’écart de la [fiche ntp-9](../../../registre.md#rfc-5905) sur l’identité des sorties avec les algorithmes de référence.
