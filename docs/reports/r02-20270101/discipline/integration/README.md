# R02 D1 · Saut confirmé et maintien de la synchronisation

**1er janvier 2027 · D1 clos hors carte pour le profil v1.** Les [deux groupes de mesures](confirmation/README.md) autorisent le saut pendant la désynchronisation. La [qualification des réponses en cours](rewind/README.md) et les [preuves des confirmations tardives](recul-preuves/README.md) couvrent aussi les reculs de plusieurs secondes. La durée de revalidation reste sensible à la dérive.

## Quand l’heure redevient disponible

Pour un écart commun de ±1 s, le [banc du client](qualification/README.md) utilise les dates de départ de l’ordonnanceur, les mesures remontées par le client et la fréquence commandée par le servo. Les durées partent de l’échéance du premier tour décalé dans le modèle local. Les sondes rapides sont encore disponibles si l’acquisition n’a exigé aucun saut.

| Profil des quatre amonts | Strate 16 | Saut appliqué | Retour en strate 2 |
|---|---:|---:|---:|
| Délais fixes après un saut d’acquisition | 0,356 s | 576,256 s | 832,257 s |
| Minima déphasés dès l’écart, après un saut d’acquisition | 0,607 s | 576,259 s | 832,257 s |
| Mêmes minima, sondes rapides encore disponibles | 0,607 s | 576,259 s | 584,757 s |
| Délais variables permanents et dérive +5 ppm après un saut d’acquisition | 0,607 s | 576,006 s | 1 408,007 s |
| Même dérive avec asymétrie tournante après un saut d’acquisition | 0,607 s | 576,006 s | 6 272,007 s |

Le [cas initial](cadence/variable/README.md) prenait 3 392 à 3 456 s sans saut. La confirmation progresse désormais même si le filtre retient un ancien minimum de délai. Une fois la phase rectifiée, une première correction trop tardive et les variations du délai peuvent prolonger la strate 16. Il n’existe pas de borne générale du retour en strate 2.

La [rotation uniforme de 16 s](../step/README.md) est un banc distinct. Une seule source décalée ne provoque aucun saut. Avec trois ou quatre sources concordantes, la strate 2 revient à 832 s dans les cas nominaux.

## Autorisation et revalidation

Le [sélecteur](../../../../../rtl/src/selection.rs) transmet par les trois canaux de 544 bits la seconde de la sélection et trois indicateurs. Les 509 bits du diagnostic conservent leur position. Les [paramètres du candidat](../step/README.md#règles-à-qualifier) supposent quatre adresses distinctes, un sondage à 64 s et au moins trois survivants. Le comptage est par emplacement. Tous les survivants, quatrième compris, doivent satisfaire les critères de confirmation.

- Entre 128 ms exclus et 1 000 s inclus, le [servo](../../../../../rtl/src/servo.rs) peut sauter après deux groupes de la même génération, séparés de 66 à 192 secondes entières de sélection. Les [dates de réception corroborantes](confirmation/README.md) des deux groupes sont disjointes. Leurs estimations doivent concorder à 8 ms près. PANIC garde la priorité au-delà de 1 000 s.
- La commande exige la perte préalable du verrouillage. Les [preuves de composition](epochs/README.md) établissent le retrait à temps dans les hypothèses du profil scindé et l’exclusion avec les commandes LI. Une réponse déjà décidée peut conserver son statut antérieur.
- Après le changement de génération, la reprise exige une correction admise, une nouvelle majorité avec les T4 filtrés des survivants âgés de moins de 512 s, une erreur estimée au plus égale à 1 ms et un vote LI nul. Après un recul, la seconde locale doit aussi avoir dépassé celle de la commande. Les restrictions de PANIC continuent de s’appliquer.

## Perte de 3,2 µs

L’ancien calcul soustrayait deux dates tronquées à 16 bits de fraction. Le retrait pouvait ainsi précéder la limite de huit périodes de près de 15,26 µs. Dans le [rejeu du top complet](replay/README.md), la nouvelle correction précédait l’échéance d’environ 120 ns. L’alarme durait pourtant 3 200 ns à SYNC et 3 120 ns à NET. La décision du serveur pendant ce retrait produisait LI 3 et la strate 16, y compris si le SFD sortait après la reprise.

Le servo soustrait maintenant les dates 32.32 modulo 2⁶⁴ avant de réduire la fraction. Un deuxième cas apparaissait à 512 s exactement. Au même front, l’ancienne référence expirait et la nouvelle était acceptée. L’impulsion résiduelle de 40 ns à SYNC pouvait devenir 240 ns à NET. Lorsqu’il est encore verrouillé, le servo donne désormais priorité à la correction effectivement enregistrée sur ce front. L’acquisition, la sortie d’alarme, le trim et les seuils restent inchangés.

| Âge lors du remplacement | Paires compact et SFD | Résultat sur le RTL final |
|---|---:|---|
| Environ 512 s moins 120 ns | 23 | Verrouillage conservé |
| 512 s pile | 24 | Verrouillage conservé, y compris aux phases précédemment défavorables |
| 512 s plus 3,190 µs | 16 | Alarme conservée, réponse centrale LI 3 et strate 16 |

Le [banc MII](replay/README.md) contrôle 756 réponses dans 126 simulations. Le [banc à pertes intermittentes](qualification/losses.csv) relève deux interruptions de 24,04 µs pour un dépassement réel de 24 µs. Les [anciennes mesures](cadence/gaps.csv) restent disponibles pour comparaison. Les doublons et les absences de réponse ne prolongent pas le délai.

## Vérifications

- [1 120 tests Rust](rust.csv) réussis dans la suite par défaut, dont 149 sur le top multihorloge. Le seul test ignoré par défaut, [200 millions de cycles à ±500 ppm](extra.txt), passe séparément. Cela porte le total à **1 121 succès**. Les 126 tests Python du client et les 12 contrôles UART passent. Le modèle Python vérifie notamment l’âge au passage d’ère. Les majorités du saut D1 sont contrôlées directement en Rust, en Verilog et par induction.
- [121 tests ciblés](../step/rust.txt) et [20 tests en co-simulation](../step/cosim.txt), soit 430 scénarios Rust/Verilog. Les [contrôles des derniers échantillons](confirmation/README.md) complètent les cas de renouvellement, de PANIC et de passage d’ère.
- [Câblage et induction](results.txt) sur les modules identiques des deux tops. Le [moniteur d’âge](age.svh) vérifie deux propriétés, le [comptage](../step/quorum.svh) douze et la [commande](../step/command.svh) onze. Les trois contrôles négatifs décalent la confirmation, rétablissent la troncature prématurée ou retirent la priorité du renouvellement.
- [Discipline et PANIC](discipline.txt) couvre 68 assertions, 14 témoins et neuf contrôles négatifs, plus 51 assertions du servo et cinq mutations du chemin de statut. Le banc SAT suit la largeur réelle des deux messages de sélection. Ces contrôles recoupent la [composition des commandes et barrière T2](epochs/README.md) et les [unités isolées](../step/formal.txt). Leurs décomptes ne sont pas additionnés. Les restrictions de fraîcheur et de réutilisation des références E1 ne garantissent pas l’unicité numérique des dates lors d’un recul.

## Rejeu local

Depuis la racine, utiliser les deux Verilog identifiés par les [empreintes](confirmation/floor39/inputs.sha256), dans un espace privé. Les outils sont ceux de la [qualification](../README.md#preuves-et-rejeu). Le [rejeu MII](replay/README.md) et la [composition](epochs/README.md#rejeu) donnent leurs commandes détaillées.

```bash
set -euo pipefail
umask 077
D=docs/reports/r02-20270101/discipline
I=$D/integration
W=$(mktemp -d "$PWD/out/d1-check.XXXXXXXX")
export CARGO_TARGET_DIR="$W/target" CARGO_NET_OFFLINE=true
cargo test --release --offline --locked --no-fail-fast -p ntp_fpga
cargo test --release --offline --locked -p ntp_fpga --test clock_disc -- --ignored
python3 -m unittest discover tools/golden/ntpclient
bash "$D/step/run.sh"
bash "$I/qualification/run.sh"
python3 "$I/confirmation/prove.py" "$COMPACT" "$SFD" "$W/evidence"
bash "$D/replay.sh" "$W/more" evidence
bash "$I/check.sh" "$COMPACT" "$SFD" "$W/check" | tee "$W/check.log"
bash "$D/verify.sh" "$COMPACT" "$SFD" "$W/formal"
diff -u "$I/discipline.txt" "$W/formal/results.txt"
bash "$I/replay/run.sh" "$COMPACT" "$SFD"
```

**Suite.** La [roadmap](../../../../feature-roadmap.md#reste-à-clore-en-r02) distingue les écarts R02 restants et la durée de revalidation observée sous dérive et asymétrie.
