# Expiration des réponses dans le magasin TX

**Une réponse classée périmée avant la prise du SFD ne produit pas de confirmation.** Le MAC termine son créneau interne en laissant les broches au repos dès l’annulation. Le dernier cas admissible laisse apparaître le préambule, le SFD et un octet du corps. Le calendrier conserve la durée de la trame, FCS et intervalle intertrame compris.

Les [résultats locaux](results.txt) concernent le Verilog compact `f7d9e371`. Le [pilote](replay.py) compare les cinq modules, le canal de sortie et l’instance du MAC avec les profils à métadonnées complètes et sans signature. Il contrôle les quatre connexions de `mute` entre `store`, `tx_path`, `core` et `mii_tx`. Il adapte les [moniteurs du lot précédent](../../tx-launch-20261230/store/README.md) dans le répertoire de travail.

## Détection et délai de reprise

Le [moniteur de phase](heartbeat.svh) compare le compteur de Johnson à un compteur binaire indépendant. Les cinq assertions passent par ABC PDR avec des horloges libres. Le circuit détecte un, deux ou trois fronts TX entre échantillons, après le passage des étages de synchronisation. Un multiple de quatre fronts ramène la même phase. Ce résultat porte sur le modèle numérique.

Le [moniteur système](watchdog.svh) ouvre le signal `tick`. Cinq assertions par induction vérifient la détection de huit absences consécutives et le maintien de la quarantaine pendant **400 fronts système après le dernier défaut**, soit 4 µs à 100 MHz. Chaque nouveau défaut recharge la durée complète. Dans le témoin dirigé, le dernier défaut arrive au pas 7. Le compteur vaut encore 1 au pas 407 et la quarantaine tombe au pas 408. La durée est exacte dans le circuit. La preuve ne borne pas le temps entre le calcul de T3 et le commit de toutes les réponses susceptibles de traverser une pause.

## File et frontière d’expiration

Le [moniteur de file](queue.svh) conserve les deux mémoires de 64 entrées du [magasin](../../../../rtl/src/tx_words32.rs). L’induction SMT vérifie 16 assertions. Un indice physique symbolique suit le contenu des 76 bits de l’étiquette et le bit de réponse à chaque réutilisation de cette case. Une lecture de tête est vérifiée après un front de rafraîchissement sans retrait sur file non vide. Le bit de réponse est contrôlé séparément, y compris si les 76 bits sont nuls.

Une référence indépendante mémorise la frontière entre le préfixe périmé et les éléments plus récents, modulo 128. À chaque front sous `quarantine`, elle inclut l’écriture éventuelle de ce front. Un retrait simultané avance la tête. Une nouvelle écriture après la quarantaine n’allonge pas le préfixe. Si la tête a déjà lancé son SFD, une suspension ultérieure ne déclenche pas d’annulation de cette tête. Le signal `expire` mémorise un rejet déjà décidé jusqu’au retrait par `ok_e` ou `bad_e`.

Sept témoins courts complètent l’induction. Deux témoins dirigés suivent une file pleine de 64 éléments périmés, son premier retrait puis la réutilisation de la case 0 avec 63 éléments périmés restants. Ces deux derniers témoins suivent les pointeurs et le compteur. Les assertions portant sur les mémoires sont vérifiées dans l’induction sans borne.

Le banc ouvre `full` du magasin de données, `cookie_data`, `ntp`, `quarantine` et les trois événements système. Il suppose des retraits exclusifs sur file non vide et au plus une prise SFD par tête non vide. L’analyse du paquet, le lien entre le pointeur de trames et celui des cookies et le délai réel entre deux retraits ne font pas partie de cette preuve.

## Retour de l’annulation et résolution

La [preuve des deux horloges](cross.svh) vérifie huit assertions par ABC PDR. Une bascule indépendante change à chaque front TX. Avant le front TX suivant, trois fronts système au moins doivent avoir échantillonné sa nouvelle valeur. Cette hypothèse autorise une pause TX arbitraire, avec une horloge système qui continue d’avancer. Le seul contrat de file utilisé est `expire → pending && reply`, vérifié séparément. La présence d’un mot, sa fin, le préfixe non vide et le bit de réponse restent symboliques.

- Huit échantillons consécutifs sans changement de phase déclenchent `gap`. Un SFD observé coïncide avec un changement de phase.
- Au front système `sfd_e`, la référence retient `pending && reply`. Si le SFD interne est pris au front TX E et que la trame reste en cours, `mute` correspond à cette décision au plus tard à E+3. Le MAC présente alors le demi-octet haut du premier octet.
- Une annulation reste active jusqu’à la résolution. Après E+3 la décision est stable. Une réponse annulée se résout par `bad`. Les trois témoins couvrent une annulation tardive, un départ conservé et une suspension après lancement.

La preuve de capture garde l’organisation du [lot précédent](../../tx-launch-20261230/store/README.md), avec `expire` libre en entrée du synchroniseur. Les 30 assertions passent par ABC PDR. Le magasin retire un échec sans publier d’horodatage. En cas de succès, il transmet les 140 bits attendus avec la correction de 86 unités NTP. Les cinq témoins incluent l’annulation sans sous-alimentation et le succès reçu en même temps que le SFD. Les scénarios d’horloge dirigés ne servent qu’à chercher les témoins et aux contrôles négatifs.

## Jusqu’aux broches

Le [complément au moniteur de fin de trame](tail.svh) sépare l’activité interne du MAC de `TX_EN`. Il reprend comme hypothèses les deux propriétés de maintien de `mute` établies entre les horloges. La résolution nominale inclut les créneaux silencieux. Le moniteur compare cette résolution au couple réel `ok` et `bad` et vérifie l’état des broches jusqu’au dernier demi-octet, même si la trame suivante est déjà libérée.

| Induction SAT Yosys, trames de 64 à 1 518 octets | Assertions | Profondeur |
|---|---:|---:|
| Interruptions d’alimentation en mots autorisées | 99 | 2 |
| Disponibilité continue après libération, `busy → have` | 103 | 2 |

Les [cinq témoins historiques et trois mutations](tail.csv) gardent leurs pas de référence sans annulation. Les [six injections d’expiration](expiry.csv) portent sur une trame de 94 octets. Avec E au pas 39, l’entrée `expire` du synchroniseur est forcée dès le pas 1, puis dans cinq essais distincts de E−3 à E+1. De zéro à 18 demi-octets apparaissent sur les broches. Le dernier mot entre toujours au pas 204, `bad` survient à 220 et la fin interne à 228, sans `ok` ni `underrun`. Le [dernier témoin](expiry.inc) libère une seconde trame au pas 221, après le succès de la première à 220. La première reste visible jusqu’au dernier demi-octet à 228. La seconde reste silencieuse, y compris à son SFD interne à 268.

Deux mutations raccourcissent la quarantaine à 399 cycles ou la suppriment après le défaut. Les quatre mutations de la file omettent l’écriture ou le retrait simultané au défaut, ignorent le lancement antérieur ou décalent l’adresse du bit de réponse. Deux autres réintroduisent le biais historique ou avancent la capture d’un front système. Chacune doit violer l’assertion visée et produire une trace VCD. Les trois mutations de fin de trame exigent chacune le contre-exemple SAT attendu.

Ces preuves locales partent de l’état initial sans reset. Elles ne garantissent pas la progression après arrêt définitif, la réaction du PHY à une trame écourtée, la précision UTC, les marges physiques des synchroniseurs ni le traitement des réponses dont T3 est déjà calculé mais dont le dernier mot n’est pas encore validé.

## Rejeu

Depuis ce dossier, définir `top`, `full` et `plain` avec les chemins des trois Verilog scindés. Le rejeu utilise Python 3.14, Yosys 0.66 avec ABC, SBY 0.72 et Z3 4.13.3. Les travaux sont séquentiels.

```sh
set -eu
work=$(mktemp -d)
python3 -B replay.py "$top" "$work" --same "$full" --same "$plain"
diff -u tail.csv "$work/tail.csv"
diff -u expiry.csv "$work/expiry.csv"
cat "$work/results.txt"
```
