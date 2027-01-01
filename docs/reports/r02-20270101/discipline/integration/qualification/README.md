# D1 · Confirmation et reprise avec des délais variables

**1er janvier 2027 · Simulation locale.** Sur 40 trajectoires du [client France](../../../../../../rtl/src/ntp_client32.rs) et de [ClientSync](../../../../../../rtl/src/client_sync.rs), les 34 écarts communs admissibles de ±1 s provoquent chacun un seul saut en service, entre **576,006 et 576,259 s**. Les six témoins ne provoquent aucun saut en service. Les 8 536 mesures et 176 expirations proviennent du client. Aucune sonde ne reste sans résultat.

**La reprise peut rester lente après le saut.** Avec des sondes à 64 s, une dérive de +5 ppm et une asymétrie tournante, la première strate 2 revient après **1 h 44 min 32 s**. Dans ce scénario, la dérive commence brutalement en même temps que l’écart de phase. Ce résultat décrit une trajectoire déterministe. Il ne borne ni la reprise ni l’erreur physique de la carte.

## Délais observés

Les temps sont exprimés en secondes locales depuis l’échéance du premier tour décalé, arrondies à la milliseconde. Les deux signes de l’écart donnent les mêmes temps à cette précision. Les colonnes de retour indiquent la durée totale jusqu’à la première strate 2. Un saut de +10 s à l’acquisition a déjà consommé la reprise rapide dans la première colonne de retour. Sans ce saut préalable, le changement de génération en service rouvre quatre tours à 2 s d’intervalle.

| Profil | Commande de saut | Retour avec acquisition +10 s | Retour sans saut préalable |
|---|---:|---:|---:|
| [Délais fixes](guards.csv) | 576,256 | 832,257 | Non testé ici |
| [Minima déphasés pendant 20 tours](cadence.csv) | 576,259 | 832,257 | 584,757 |
| [Minima déphasés en permanence](cadence.csv) | 576,259 | 832,258 | 584,759 |
| [Quatrième amont silencieux](losses.csv) | 576,006 | 832,009 | 584,509 |
| [Pertes intermittentes](losses.csv) | 576,259 | 832,259 | 585,008 |
| [Dérive −5 ppm](drift.csv) | 576,006 | 1 408,003 | 584,507 |
| [Dérive +5 ppm](drift.csv) | 576,006 | 1 408,007 | 584,511 |
| Dérive −5 ppm et asymétrie | 576,006 | [4 736,003](asymmetric.csv) | [584,507](asymmetric_fast.csv) |
| Dérive +5 ppm et asymétrie | 576,006 | [6 272,007](asymmetric.csv) | [584,511](asymmetric_fast.csv) |

Le cas `Twenty` reprend le [profil de régression](../cadence/variable/README.md). Avec la version antérieure, la première correction de fréquence arrivait à 1 152,255 s et la strate 2 à 3 456,005 s (+1 s) ou 3 392,005 s (−1 s), sans saut. Sur la version qualifiée, le retrait survient à 0,607 s, le premier groupe à 448,756 s et le saut à 576,259 s. La revalidation prend encore 255,999 s ou 8,498 s selon la cadence disponible.

**Alarme après reprise.** Les [deux cas intermittents](losses.csv) avec saut préalable repassent temporairement en strate 16 pendant **24,04 µs** chacun. Un relevé complémentaire des fronts du registre `servo.update_time` montre deux corrections à 1 536,255144080 s et 2 048,255168080 s. L’écart atteint 512 s et 24 µs. Le statut se retire 160 ns après le seuil de 512 s et revient 200 ns après la seconde correction. Aucun autre retrait après reprise n’apparaît dans les fenêtres observées. Sans dérive, le suivi couvre 1 603 s après le saut en service. Avec dérive, il continue 515 s après la reprise. Ces durées sont celles du statut à SYNC.

## Pourquoi la revalidation peut durer

Le [servo](../../../../../../rtl/src/servo.rs) garde la strate 16 jusqu’à une nouvelle correction acceptée, avec majorité renouvelée et décalage estimé au plus égal à 1 ms en valeur absolue. La date de meilleure mesure déjà utilisée ne peut pas faire avancer la boucle PI. Le banc contrôle séparément cette estimation au déverrouillage et l’erreur de l’horloge par rapport à la référence simulée.

Dans le cas à +5 ppm et asymétrie, il reste −883 µs d’erreur à l’application du saut. Avec la cadence régulière, environ 256 s s’écoulent avant la première correction, soit encore 1,28 ms de dérive. Les mises à jour sont espacées, parfois de 768 s. La quatorzième permet la reprise avec une estimation de −341 µs et −909 µs d’erreur simulée. Avec les sondes rapides disponibles, la première mise à jour suffit après 8,505 s avec une estimation de −867 µs et −925 µs d’erreur. Les relevés distinguent la première reprise de la précision ultérieure.

## Deux groupes et six témoins

Le [banc](qualification.rs) relève les survivants au moment où le servo arme puis confirme le saut. Pour chacun, il retrouve le dernier T4 dans les mesures réellement transmises, efface le témoin en cas de perte et vérifie l’âge maximal de 64 secondes entières. Les deux sélections sont espacées de 127 ou 128 secondes entières. Dans les 34 cas, le plus ancien T4 du second groupe suit le plus récent du premier d’au moins **63,749 s**. Les témoignages sont distincts même lorsque le filtre conserve un minimum de délai antérieur.

La sortie de discipline indique déjà la strate 16 à la commande. Après le changement de génération, le banc exige au moins quatre mesures nouvelles sur chacun de trois amonts avant la première strate 2. Les erreurs simulées au retour vont de −925 à +913 µs sur ces 34 trajectoires.

Les [témoins](guards.csv) durent 56 tours après apparition de l’écart, dans les deux sens et avec saut préalable.

- `OneShifted` décale seulement le premier amont. La strate 2 persiste et aucun saut ne s’arme.
- `TwoShifted` décale les deux premiers. La strate 16 apparaît à 128,355 s, sans reprise ni armement dans la fenêtre.
- `FourthLi` reprend les délais fixes avec LI=1 sur le quatrième amont. Sur une sélection valide à quatre survivants et LI majoritaire nul, ce pair oppose son veto. Un armement à 896,758 s concerne les seuls emplacements 0, 1 et 2 après exclusion du quatrième. Il ne se confirme pas. La correction progressive permet une reprise à 2 752,005 s ou 2 688,005 s. Ce témoin concerne le veto d’un **survivant**. Il n’exige pas l’unanimité des quatre sources configurées quand la sélection en exclut une.

## Modèle et rejeu

Le banc reprend le [calendrier](../cadence/README.md) et le même [adaptateur du client](../../../../../../rtl/tests/ntp_client.rs). Le [script](run.sh) extrait cet adaptateur des tests du dépôt dans une copie privée sous `out/`, compile hors ligne puis compare les six CSV.

```bash
bash docs/reports/r02-20270101/discipline/integration/qualification/run.sh
```

- Les quatre amonts IPv4 distincts sont de strate 1. La résolution réussit immédiatement. T1 arrive 8 µs après la collecte de la requête, avec 12 µs au minimum entre deux départs. Le traitement distant dure 100 µs. Les trajets fixes durent 5, 6, 7 et 8 ms aller-retour.
- Dès le premier tour décalé, les trajets variables tournent de 5 à 8,5 ms par pas de 0,5 ms, avec minima décalés de deux tours par amont. Le motif repart au début après le saut. `Twenty` revient aux délais fixes après vingt tours ou dès le saut si celui-ci intervient avant. `Continuous`, les scénarios de pertes et ceux de dérive gardent les délais variables. `Asymmetric` ajoute un biais de mesure tournant de +50, −100, +100 et −50 µs, décalé d’un cran par pair.
- `Silent` supprime les réponses du dernier amont. `Intermittent` supprime la réponse du premier au quatrième tour et du deuxième au septième, tous les huit tours. Le client constate lui-même les expirations et transmet les `PollMiss`.
- L’oscillateur est initialement idéal. L’erreur de fréquence éventuelle commence **avec** l’écart de phase et persiste après le saut. Le modèle de [correction de fréquence](../cadence/variable/early.rs) intègre chaque commande de fréquence. Pour une durée locale `dt`, l’avance cumulée augmente de `dt × (1 − INCR / ((INCR + trim) × (1 + ppm/10⁶)))`. Chaque réponse emploie la phase au milieu de l’échange. Les trajets et la durée de traitement sont exprimés en temps local. Le banc réinjecte la commande de saut complète en 32.32 huit cycles SYNC après son émission.
- Les fenêtres actives emploient 20 ns côté client et 40 ns côté discipline. Le banc avance entre fenêtres, autour des échéances des sondes, des pertes et des mises à jour du servo. Les files du top, les traversées d’horloge et le départ réel au MAC sont hors de ce modèle. Les profils ne couvrent pas toutes les distributions de délais, pertes ou dérives.

Dans les CSV, `acquisition` indique le saut préalable et `sign` le signe de l’écart imposé. Les dates `*_ns` sont relatives au premier tour décalé, sauf les durées `after_feedback_ns` et `late_intervals_ns`. `groups` énumère les indices des survivants à chaque armement et confirmation. `fresh` compte les mesures par amont à la reprise. `min_gap_q32` et `step_q32` sont en unités de 2⁻³² s. `updates_ns` donne les dates des corrections après le saut et jusqu’à la reprise. Les erreurs en µs sont tronquées vers zéro. `release_offset_us` vient de la sélection utilisée pour rouvrir le service. `recovery_error_us` vient de l’horloge simulée au premier retour de la strate 2. Une cellule vide indique un événement absent ou sans objet.
