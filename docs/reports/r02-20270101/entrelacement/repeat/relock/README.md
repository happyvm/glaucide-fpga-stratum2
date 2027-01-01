# E2 · Reprise après une seconde intercalaire positive

**Sur les profils France v1 compact et SFD, le serveur reste désynchronisé pour toute nouvelle décision pendant la seconde répétée.** Le premier front NET qui voit l’époque issue de la commande de −1 s sert d’origine N. Il faut au moins **1,983383180 s** depuis N avant une nouvelle sélection exploitable. L’accumulateur parcourt la seconde répétée en **1,000500260 s au plus** à 100 MHz. Cette comparaison suppose une vraie acquisition avant la commande, les quatre amonts du profil activés en permanence, les traversées numériques de S01 et un reset commun au démarrage.

## Pourquoi les pairs déjà servis doivent attendre 128 graduations

1. **Avant la commande.** Le [contrôleur LI](../../epochs/README.md) exige que le servo se soit verrouillé. Le [sélecteur](majority.svh) doit avoir reçu des statistiques utilisables d’au moins trois indices distincts dans l’époque du verrouillage. Le moniteur mémorise ces indices depuis la dernière progression d’époque. Il contrôle les lignes présentes, la réévaluation de l’éligibilité et la première majorité avant activation de `ever`. Même si la sélection courante ne conserve ensuite qu’un seul pair, les trois indices ont déjà contribué.
2. **Provenance.** Pour qu’une statistique soit valide, le [filtre](source.svh) doit avoir accepté un échantillon de cette association dans cette époque. En particulier, les notifications de perte seules ne peuvent pas rendre le registre de joignabilité non nul. Le [client](wait.svh) exporte l’indice courant. Il conserve le bit `f_sent` de toute association ayant fourni un échantillon ou achevé un envoi, jusqu’au reset. L’hypothèse des quatre entrées d’activation à 1 est vérifiée sur les deux tops.
3. **Après la commande.** La [reprise locale](../../epochs/anchor.svh) précède tout nouvel envoi de l’époque et toute nouvelle admission de mesure. La génération change dans le filtre et la sélection. Les deux ensembles de trois indices parmi quatre ont au moins **deux** indices en commun. Le sélecteur ne peut donc pas rétablir le service avec les seules associations encore jamais sollicitées.
4. **Délai.** À chaque `w_rebase`, le client enregistre le compteur courant et conserve `f_sent`. Pour une telle ligne, le [décalage](../../../../../../rtl/src/ntp_client32.rs#L809) vaut au moins 128 graduations du compteur à 64 Hz si la rafale repart de zéro. Dans les autres cas, les sept bits bas du temps écoulé ne participent pas au déclenchement. L’induction vérifie l’absence de lancement, y compris une décision préparée ou une recherche de voisin, tant que moins de 128 graduations se sont écoulées. Une nouvelle écriture de la date pendant cette garde ne fait que la reporter en temps croissant.

On retire une graduation pour la fraction de seconde inconnue. Deux lectures séparées de 128 graduations exigent une avance strictement supérieure à 127 × 2⁵⁸ unités de l’accumulateur. Le [calcul](prove.py) prend l’[incrément maximal](../../../../s01-calendar-20270101/clock.svh) et retranche 130 ns de trajet du temps vers NET. Pour parcourir une seconde entière, il prend au contraire l’incrément minimal. Ces calculs laissent plus de 982 ms d’écart. Un nouveau saut du contrôleur avant la première correction est exclu par le [chaînage des commandes](../../epochs/README.md). La borne de [484,13281 ms](../../acquisition.md) conserve son intérêt au démarrage et sans hypothèse sur le nombre de pairs déjà servis.

## Effet sur les réponses

La [publication du statut](../../epochs/status.svh) exige une autorisation de l’époque courante. L’ancienne autorisation ne suffit pas. La [garde calendaire](../../../../s01-calendar-20270101/README.md) couvre aussi la transition jusqu’à N. Au front de décision d’une réponse ordinaire pendant la seconde répétée, le [serveur](../../../discipline/server.svh) prépare **LI 3, strate 16** et ne consomme aucune paire. Un KoD garde la strate 0. Une décision en alarme ne peut armer une sauvegarde plus tard, car la [permission de la requête](../../../../../../rtl/src/ntp_server32.rs#L906) est retirée.

La borne concerne la décision du serveur. Une trame déjà engagée, ou une demande dont le T2 est capturé pendant la seconde répétée mais dont la décision serait retardée au-delà de la reprise, requiert un raisonnement de service séparé. Elle ne garantit aucune unicité globale des dates transmises. Le [banc MII](../../leap.csv) précharge le verrouillage sans réaliser l’acquisition des quatre associations. Ses relevés montrent des répétitions avec alarme. La preuve du délai s’applique au contrôleur démarré normalement.

## Validation et rejeu

Les [résultats](results.txt) comptent 17 assertions par client et sept sur chacun des deux modules communs, filtre et sélection. Les 48 assertions passent par induction de profondeur 3. Le [témoin Icarus](witness.svh) accélère le temps local et impose une confirmation puis une nouvelle époque, uniquement en simulation. Sur chaque profil, la case 0 se réarme au cycle 38, attend encore à 127 graduations et lance à 128. Oublier `f_sent` à la reprise ou diviser le délai par deux déclenche l’assertion attendue dans les deux profils. Les premières tentatives d’induction ont nécessité de suivre le bit de transmission même pendant le reset de contrôle et de limiter le suivi de la désactivation aux lignes déjà servies. Ces essais ne montrent aucune panne depuis le démarrage.

Depuis la racine du dépôt, avec les outils de S01 et les deux Verilog privés du [routage France](../../../../r02-nd6-20270101/floor39/README.md).

```bash
set -eu
umask 077
D=docs/reports/r02-20270101/entrelacement/repeat/relock
W=$(mktemp -d "$PWD/out/e2-relock.XXXXXXXX")
TMPDIR="$W" python3 -B "$D/prove.py" "$COMPACT" "$SFD" "$W/check" > "$W/results.txt"
diff -u "$D/results.txt" "$W/results.txt"
```
