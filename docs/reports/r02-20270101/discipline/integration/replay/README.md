# D1 · Du saut demandé par le servo aux réponses MII

**Le serveur conserve la strate 2 quand la correction arrive juste avant le seuil de 512 s ou sur le front d’expiration.** Une correction arrivant environ 3,19 µs trop tard déclenche toujours l’alarme. Les réponses MII le confirment sur les deux profils France.

| Version | Intervalle entre corrections | Paires compact et SFD | Retrait à SYNC | Réponses centrales en alarme par top |
| --- | --- | ---: | ---: | ---: |
| [Dates tronquées avant soustraction](results.csv) | 512 s − 120 ns | 23 | 0 à 15 160 ns | 19 |
| [Âge 32.32](precise.csv), intermédiaire et finale | Identique | 23 par version | 0 ns | 0 |
| [Âge 32.32 seul](exact.csv), intermédiaire | Exactement 512 s | 24 | 40 ns | 4 |
| [Renouvellement sur le même front](renew.csv), finale | Exactement 512 s | 24 | 0 ns | 0 |
| [Contrôle positif](late.csv), intermédiaire et finale | 512 s + environ 3 190 ns | 16 par version | 3 200 ns | 16 |

Les deux profils concordent sur **63 paires pour la version finale**, soit 126 simulations et 756 réponses NTP vérifiées. Les trois versions totalisent 149 paires, 298 simulations et 1 788 réponses. Les fichiers `precise.csv` et `late.csv` sont identiques sur les versions intermédiaire et finale.

Le saut de ±1 s, la nouvelle génération, les corrections, l’expiration et le rétablissement du statut viennent du Verilog intégré. Le banc n’impose aucune valeur à `x8`. Les dates de décision et de délimiteur de début de trame de la requête centrale restent identiques entre versions à stimulus égal.

## Déroulement

Le rejeu `witness` du 1er janvier avance la commande d’un tour, de la mesure 41 à la mesure 37. Le retour en strate 2 passe de la mesure 56 à la mesure 52. Le profil de délais et les arrivées autour de l’expiration restent calés sur les mêmes mesures. Les 63 lignes des trois CSV de contrôle sont identiques à celles du précédent RTL. Les instants ci-dessous correspondent au nouveau contrôleur.

Les quatre sources donnent chacune une mesure toutes les 64 s, une source à la fois, à 16 s d’intervalle. Les dates partent de la première mesure décalée. Les 32 mesures précédentes permettent l’acquisition. Le [scénario à délais déphasés](../../../../../../rtl/tests/d1_step.rs) donne le même résultat pour les deux signes. La phase de référence correspond à une avance initiale d’un incrément SYS de 10 ns.

| Instant simulé | Événement |
| ---: | --- |
| 16 s + environ 100 ms | La perte de majorité entraîne le retrait de la strate 2 après la grâce de sélection. |
| 592 s + 34 680 ns | Le servo demande le saut de ±1 s. La commande atteint SYS en 87 ou 90 ns et la nouvelle génération parvient à SYNC en 280 ou 320 ns depuis la demande. |
| 832 s + 26 760 ns | La strate 2 revient après 4, 3, 4 et 4 réponses respectivement des amonts 0 à 3 depuis le saut. |
| 1 440 s + 33 800 ns | Le servo accepte la dernière correction avant l’expiration observée. |
| 1 952 s + 30 680 ns | Avec la troncature initiale, le statut SYNC retombe en strate 16 pour la phase de référence. Avec la correction, il reste en strate 2. |
| 1 952 s + 33 680 ns | La sélection suivante est traitée. La version initiale retrouve la strate 2 à +33 880 ns. |

La commande de fréquence reste nulle. Le [vérificateur](verify.py) recalcule les 156 T4 à partir des incréments entiers et du saut, puis vérifie la commande, son application, le retour d’époque et les sorties. La première requête MII reçoit la strate 2 avant le décalage. La deuxième, après le saut mais avant revalidation, reçoit LI 3 et strate 16. La troisième constate la reprise. Les trois dernières encadrent la brève expiration à 1 952 s.

Pour les 16 paires de référence, la perte initiale dure **3 200 ns à SYNC et 3 120 ns à NET**. Le banc place la cinquième décision environ 1 µs après le retrait à NET, en ajustant l’injection à la longueur du format. Les huit paires signées conservent LI 3 et strate 16 même si le délimiteur de début de trame sort après le retour de la synchronisation à NET. Les réponses en clair sortent pendant le retrait. Aucune réponse en alarme ne sauvegarde de contexte d’entrelacement.

## Cause du retrait initial

Les deux corrections successives sont espacées de **512 s moins 120 ns** sur le calendrier des mesures. L’accumulateur donne un écart inférieur à 512 s de 516 ou 517 unités de 2⁻³² s selon l’arrondi. Le premier calcul conservait seulement 16 bits fractionnaires de chacune des deux dates avant de calculer l’âge. Le comparateur retirait le verrouillage lorsque la différence des deux dates tronquées atteignait huit périodes. La troncature de la date précédente peut donc avancer l’échéance de presque 15,259 µs.

À la phase de référence, la correction précédente à +33,800 µs est ramenée au deuxième cran de 2⁻¹⁶ s, vers +30,518 µs. Le premier front qui franchit cette limite tombe à +30,520 µs. Le registre `x8` passe à 1 à +30,560 µs. La nouvelle correction à +33,680 µs entraîne son retour à 0 à +33,760 µs. La publication SYNC reproduit les deux transitions 120 ns plus tard. Le vérificateur déduit la durée attendue des dates de correction et de l’incrément de l’accumulateur, indépendamment du relevé de `x8`.

Les sept contrôles complémentaires changent uniquement l’avance initiale de l’accumulateur pour le cas IPv4 clair, saut positif et fronts alignés.

| Avance initiale | Retrait SYNC | Retrait NET | Cinquième réponse |
| ---: | ---: | ---: | --- |
| 1 000 ns | 4 200 ns | 4 080 ns | LI 3, strate 16 |
| 5 000 ns | 8 200 ns | 8 160 ns | LI 3, strate 16 |
| 11 970 ns | 15 160 ns | 15 120 ns | LI 3, strate 16 |
| 11 980 ou 12 090 ns | 0 | 0 | LI 0, strate 2 |
| 12 100 ns | 40 ns | 0 | LI 0, strate 2 |
| 14 000 ns | 1 920 ns | 1 920 ns | LI 0, strate 2, décision antérieure au retrait |

## Correction et contrôle positif

Le [servo](../../../../../../rtl/src/servo.rs) soustrait maintenant les deux dates 32.32 avant de tronquer l’âge à 16 bits fractionnaires pour la comparaison. Le seuil en secondes entières est ainsi respecté à la précision des dates 32.32. La correction concerne la fin du maintien de synchronisation à huit périodes. La durée d’application d’une correction de phase sur une période reste inchangée.

Pour contrôler qu’une vraie expiration fonctionne toujours, le banc retarde uniquement la mesure de 1 952 s de 331 incréments SYS. L’intervalle entre corrections dépasse désormais 512 s de 13 700 unités de 2⁻³² s, soit 3 189,78 ns. La publication SYNC retombe alors en alarme pendant 3 200 ns et NET pendant 3 120 ns. Les deux signes, les deux alignements et les quatre formats de requête donnent LI 3, strate 16.

## Renouvellement sur le front d’expiration

Le [banc de cadence](../cadence/README.md) observe, avec le calendrier du client, une correction coïncidant avec l’expiration de la précédente. Le présent contrôle isole cet instant en conservant la rotation synthétique des quatre amonts à 16 s. Il ne reproduit ni les dates de l’ordonnanceur ni les autres interruptions dues à des mesures arrivées après l’échéance.

Pour atteindre exactement 512 s, le banc retarde la mesure de 120 ns et compense dans le temps mort le résidu de l’incrément entier SYS sur 512 s, soit 4 890 427 392 unités de 2⁻⁶⁴ s (environ 0,265 ns). Le vérificateur exige que les deux corrections diffèrent d’exactement 2 199 023 255 552 unités de 2⁻³² s. Il balaie six positions consécutives du traitement par rapport à la traversée du statut en faisant varier le nombre de fronts SYNC simulés à l’approche de la mesure. L’avance accélérée est réduite d’autant, ce qui conserve les mêmes dates d’échantillonnage. Les 24 cas combinent ces six positions, les deux signes et les deux alignements d’horloge sur des requêtes IPv4 en clair.

Avec la [soustraction 32.32 seule](exact.csv), l’ancienne correction expire au front même où le servo accepte sa remplaçante. La sortie SYNC est basse de +33 840 à +33 880 ns. Dans quatre des 24 cas par top, tous à la position 3, la traversée propage cette impulsion de 40 ns et la maintient 240 ns sur NET. Sur les fronts alignés, la décision à +34 180 ns tombe entre le retrait à +33 980 ns et le retour à +34 220 ns. La réponse MII émise à +36 145 ns conserve LI 3 et strate 16. Ces alignements sont imposés pour observer le mécanisme. Leur proportion ne mesure pas une fréquence d’incident.

Sur le [RTL final](renew.csv), lorsque le servo est encore verrouillé et qu’une nouvelle correction est effectivement acceptée sur le front d’expiration, elle prolonge immédiatement le verrouillage. Aucun des 24 cas ne présente de retrait à SYNC ou NET. Les 24 réponses centrales par top donnent LI 0 et strate 2.

## Périmètre et rejeu

Le [stimulus](inputs.svh) remplace les producteurs amont à l’entrée des canaux enregistrés `Sample` et `PollMiss` du domaine SYNC. Les quatre sources répondent ici, sans événement de perte. Le banc avance l’accumulateur de 96 bits pendant les intervalles inactifs en ajoutant les incréments omis. Il laisse le filtre, la sélection, la discipline, les liaisons interdomaines et la chaîne MII fonctionner autour de chaque événement. La liaison avec les amonts et leur cadence réelle sortent de cet essai. Les réponses sont contrôlées depuis les broches simulées, avec préambule, FCS, ports, dates, LI, strate et signature éventuelle. Aucun accès à la carte ni au réseau.

Depuis la racine du dépôt, utiliser Python, Verilator et les chemins privés `COMPACT` et `SFD` des deux tops France intégrés avec le calcul corrigé. Le [script](run.sh) crée un répertoire privé et compare les trois CSV de la version finale. Les colonnes `pn` et `ps` désignent les décalages de démarrage en ns de NET et SYNC. Les dates de retrait, décision et SFD du CSV sont relatives à la mesure de 1 952 s. Une date vide indique l’absence de retrait.

```bash
set -euo pipefail
umask 077
D=docs/reports/r02-20270101/discipline/integration/replay
bash "$D/run.sh" "$COMPACT" "$SFD"
```

Pour reproduire le témoin initial à partir des deux tops antérieurs à la correction, lancer `bash "$D/run.sh" "$INITIAL_COMPACT" "$INITIAL_SFD" initial`.

Pour reproduire la version intermédiaire avec soustraction 32.32 seule, lancer `bash "$D/run.sh" "$AGE_COMPACT" "$AGE_SFD" precise`.
