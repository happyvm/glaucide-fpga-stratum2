# R02 · Discipline du secondaire, changement d’époque et PANIC

## Questions de départ

- D1. Les seuils et le rattrapage sont déjà couverts. Confronter les décisions du profil au texte de la RFC 5905 et consigner la portée de l’écart.
- D2. À la première mesure admise dans une époque, vérifier que les quatre associations ne réutilisent aucune donnée horaire antérieure. Séparer les restrictions administratives et les cadences conservées des données temporelles.
- D3. Le [lot 25](../../retry-20261231/README.md#r02--alarme-et-reprise-de-la-discipline) couvre le retrait du verrouillage et les trois étages de statut. Il manque la persistance du diagnostic, le critère de reprise et la distinction entre informations déjà publiées et admissions ultérieures. Un test Rust doit différencier une et deux corrections, une induction vérifier le maintien de l’inhibition et un témoin établir la reprise effective.

## Verdict du 1er janvier 2027

**D3 clos pour la v1.** Après PANIC, la reprise automatique sur deux bonnes corrections consécutives est retenue. Le seuil de 128 ms au démarrage reste acquis. Pour D1, le délai de rattrapage d’une seconde justifie de distinguer la reprise après perte des amonts du cas où les mesures reviennent toutes avec un grand décalage.

**D1 clos hors carte pour le profil v1.** Les [deux tops](integration/confirmation/README.md) autorisent un saut après deux groupes disjoints de réponses corroborantes. Les [40 trajectoires](integration/qualification/README.md) montrent une confirmation en moins de 577 s dans les cas concordants de ±1 s, avec une revalidation qui peut dépasser une heure sous dérive et asymétrie. Les [reculs en service](integration/rewind/README.md) conservent la cohérence des réponses complètes. Les mesures de rattrapage progressif ci-dessous restent une référence pour le repli sans confirmation.

| Point | Comportement du candidat unicast v1 | Limite |
| --- | --- | --- |
| D1 | Seuil de 128 ms. En l’absence de confirmation, le rattrapage progressif prend [plus de 44 min](slew/README.md) avant de republier la strate 2 pour ±1 s dans le modèle idéal. | **Écart avéré** à l’identité de sortie imposée par la [RFC 5905 §2](https://www.rfc-editor.org/rfc/rfc5905.html#section-2) pour la substitution d’algorithmes. Aucune revendication de conformité NTPv4 intégrale. |
| D2 | Les quatre associations perdent leur historique horaire utilisable au changement de génération. Le recul de cadence et la désactivation d’un amont survivent au saut. | Réinitialisation logique après observation locale du saut. La remise à zéro physique simultanée de toutes les mémoires et le redémarrage intégral d’un client de référence ne sont pas établis. |
| D3 | **Reprise automatique actée.** Après l’initialisation, retirer le statut synchronisé en cas de PANIC. Exiger deux corrections admissibles consécutives dans la même génération. [Vérification en sortie MII](publication/README.md). | La reprise autonome déroge à l’arrêt avec journalisation recommandé au [§11.2.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-11.2.3). L’alarme reste volatile. |

### D1 · Pourquoi les sorties diffèrent

Le [servo](../../../../rtl/src/servo.rs) utilise le seuil de [l’annexe A.5.5.6](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.5.6), soit 549 755 814 unités de 2⁻³² s, contre 125 ms dans le texte. La première mesure admise en NSET déclenche un saut si sa valeur absolue dépasse ce seuil, même au-delà de 1 000 s. Cela permet de partir d’une horloge arbitraire. Les commandes de seconde intercalaire sont indépendantes.

Un exemple tranche la question de l’équivalence. Après verrouillage, un décalage de 1 s fait entrer le servo en SPIK. S’il persiste au contrôle effectué 900 s après la dernière correction, la figure 28 du [§11.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-11.3) prévoit un saut en SPIK. Sans les deux majorités requises, le FPGA reste en SPIK, sans impulsion de saut, et ajuste progressivement la fréquence dans la limite de ±500 ppm, sans intégrer ce grand écart. Le [test du délai de surveillance au changement d’ère](../../../../rtl/tests/servo.rs) vérifie la transition. Le choix limite les discontinuités de l’horloge en service. À 500 ppm constants, sans dérive, absorber 1 s demanderait environ 2 000 s après le début du rattrapage. Ce calcul ne garantit aucun délai de convergence.

La RFC recommande la conformité intégrale aux serveurs secondaires et exige des sorties identiques si l’algorithme est remplacé. L’exemple réfute cette identité, indépendamment du choix entre 125 et 128 ms. La décision de produit concerne donc uniquement le profil décrit ici.

**Délai mesuré en boucle fermée.** Le [banc du profil France](slew/README.md) sépare trois instants pour une erreur initiale de ±1 s. Avec une estimation toutes les 16 ou 64 s, la correction commence à 896 s du premier écart. La dernière correction acceptée remonte alors à 912 ou 960 s. La strate 2 revient à 2 656 ou 2 688 s avec une erreur résiduelle de **104 à 120 ms**, couverte par la dispersion. Le seuil de 1 ms n’est durablement respecté aux points mesurés qu’à partir de 3 632 ou 3 904 s. Les 12 trajectoires utilisent une référence idéale à l’entrée du servo. Elles ne mesurent ni la fréquence d’une telle panne ni un délai garanti sur la carte.

**Saut en service.** Le [sélecteur](../../../../rtl/src/selection.rs) peut encore servir une seule source après l’acquisition. Deux T4 croissants ne suffisent donc pas. Le [message Selected](../../../../rtl/src/ntp_types.rs) comporte désormais deux indicateurs de majorité et la seconde du calcul. Les [conditions détaillées](step/README.md#règles-à-qualifier) exigent deux observations concordantes pendant le retrait du verrouillage et une revalidation dans la nouvelle génération avant republication.

Les [preuves sur les tops](integration/epochs/README.md) remplacent l’hypothèse de saut de discipline unique. Elles couvrent l’exclusion avec la commande intercalaire et le maintien de l’inhibition. La [borne E2](../entrelacement/repeat/README.md) porte sur une seconde intercalaire avec majorité préalable. Elle ne s’étend pas à un recul quelconque.

**Perte de sources.** Sur le [banc de référence](fast/README.md), trois amonts concordants maintiennent la strate 2. Un silence complet de 640 s donne une strate 16 après 304,100 s du premier sondage sans réponse, puis une strate 2 après 192,000 s de la première réponse au retour, sans correction de phase. Le maintien de l’heure est limité par la disponibilité d’une sélection utilisable et l’âge de la dernière correction. Après acquisition, le sélecteur peut accepter un seul amont encore éligible. Ces durées dépendent des mesures et de la cadence des quatre amonts.

### D2 · Ce qui demeure après STEP

Les preuves portent sur les interfaces locales générées dans les deux profils. Une époque est une génération de 16 bits, distincte de l’ère NTP. Le bit haut marque l’épuisement et bloque l’admission des mesures. Les domaines NET et SYNC peuvent observer le saut à des instants différents.

| Étape | Invalidation et conservation | Éléments vérifiés |
| --- | --- | --- |
| [Client](../../../../rtl/src/ntp_client32.rs), emplacements 0 à 3 | Dès le changement, les quatre bits de reprise sont dus, sauf l’éventuel emplacement traité au même front. Toute association active attend sa reprise avant une nouvelle demande UDP. Une réponse ou une mesure doit porter les générations requête et RX courantes. Les demandes déjà engagées gardent leur génération. | [client.svh](client.svh) vérifie le masque, les admissions et la suppression de l’attente, de la résolution en cours, des tentatives, de l’ancien T3 et des indicateurs de confirmation TX. Les anciens mots de T1 et d’origine peuvent rester en RAM, sans demande active correspondante. |
| Cadence et restrictions | Les dates de limitation repartent du temps courant. Le compteur de sondes rapides est réinitialisé à l’acquisition, sauf restriction. Ensuite la cadence établie est conservée. L’état de retrait et le recul KoD ne valident aucune mesure. | [admin.svh](admin.svh) vérifie les quatre groupes de registres de politique et le rechargement de la date de chaque emplacement traité. Les bits de reprise et les étiquettes temporelles restent distincts de cette politique. |
| [Filtre](../../../../rtl/src/clock_filter.rs) | Au premier échantillon de génération supérieure, les quatre présences disparaissent et seul l’emplacement reçu est initialisé. Les masques de travail et la portée de l’association repartent à neuf. Une perte signalée seule ne fait pas avancer l’époque. | [filter.svh](filter.svh) vérifie aussi la génération des statistiques. |
| [Sélection](../../../../rtl/src/selection.rs) | En avançant, le sélecteur retire les autres lignes, leurs références et la validité de l’ancien choix. Les données encore en transit gardent leur génération. | [selection.svh](selection.svh) vérifie les masques et l’étiquette de sortie. |
| Servo et [statut](../../../../rtl/src/sync_state.rs) | Une estimation périmée ne pilote pas le servo. Le changement inhibe la publication. La fréquence apprise appartient à l’oscillateur. Les dernières références conservées à titre diagnostique ne suffisent pas à publier une synchronisation. | [recovery.svh](recovery.svh) et [state.svh](state.svh) vérifient les admissions et la propagation de la perte de validité. |
| [Serveur](../../../../rtl/src/ntp_server32.rs) | Une requête d’une ancienne génération est marquée périmée à la prise des métadonnées. Une décision sans synchronisation ne produit ni réponse entrelacée ni sauvegarde de nouveau contexte. | [server.svh](server.svh) contrôle le marquage et la composition des en-têtes. |

Le [témoin client](client_guide.svh) traverse le démarrage du vrai séquenceur, change de génération avec quatre amonts IPv4 actifs et atteint les quatre reprises dans une même trace au pas 38. Il fixe notamment des réponses ARP sans entrée. Il illustre une exécution possible. Aucun délai maximal n’en découle si une transaction en cours ne se termine pas. L’induction laisse les entrées libres. Le périmètre couvre les profils générés du lot, sans extrapolation aux variantes d’amont entrelacé.

### D3 · Persistance, retour et trames en vol

Le [test de régression](../../../../rtl/tests/support/ntp_rfc_discipline.rs) a d’abord échoué sur la première bonne mesure après PANIC. Le RTL précédent exposait déjà SYNC et le verrouillage. Deux bits du servo avec étiquette, `panic_hold` et `panic_first`, dissocient maintenant le diagnostic de l’état interne de la boucle. Le servo continue de piloter la fréquence sur les corrections admissibles pendant cette période. La variante historique sans étiquette conserve son comportement.

- Après initialisation, une mesure admise de valeur absolue strictement supérieure à 1 000 s déclenche PANIC. Elle ne déplace pas l’horloge. L’état exposé vaut 5, le verrouillage tombe et aucun saut de discipline n’est permis durant l’alarme.
- Pour chaque correction comptée, le T4 doit avancer dans la génération courante et la valeur absolue du décalage doit rester sous les deux plafonds inclusifs de 128 ms et du maximum entre 1 ms et trois fois la gigue. Le seuil de 1 ms vaut 4 294 967 unités de 2⁻³² s. Deux corrections satisfaisant ces conditions lèvent l’inhibition du servo. Les autres contrôles de validité du statut restent applicables.
- Un doublon ou une estimation périmée ne fait pas progresser le compteur. Une sélection vide admissible, un grand décalage, un pic, une nouvelle PANIC, une invalidation d’époque ou un avis de seconde intercalaire imposent de recommencer. Le test balaie les deux signes et six interruptions. Le [témoin de reprise](recovery_guide.svh) enchaîne saut initial, PANIC et deux corrections, avec retour effectif au pas 59.
- Le [complément de 59 scénarios](cosim.txt) confirme les deux seuils inclusifs et l’effet d’un silence. Au port du servo, la première correction reste acquise après douze intervalles sans événement, même au passage d’ère. Un doublon, un ancien T4 ou une estimation d’une autre génération ne valent pas une nouvelle correction. Une perte réelle peut produire une sélection vide et remettre le compteur à zéro. L’alarme tombe dès l’admission de la seconde correction, avant la fin du calcul de fréquence.
- Une correction progressive déjà engagée peut reprendre pendant PANIC. Après une dernière bonne correction à 0 s, les deux observations de ±1 s à 901 et 902 s déclenchent la correction à 902 s. Un incident au-delà de 1 000 s à 903 s laisse cette correction armée. À 904 s, le servo accepte de nouveau ±1 s et atteint ±500 ppm, toujours en alarme. Six pics de 2 ms à gigue nulle ne rétablissent pas la synchronisation. Deux corrections nulles le font.
- Il n’y a ni quorum supplémentaire, ni exigence de deux sources différentes, ni délai garanti de reprise. Le diagnostic reste mémorisé jusqu’à la deuxième correction ou à la remise à zéro. Un relevé UART espacé peut encore manquer l’épisode. Le compteur de pertes sature à 3 et ne renseigne pas sur leur cause.

**Délai de retrait du statut.** À partir de l’admission de PANIC au servo, l’inhibition dure au moins 16 fronts SYNC. Le statut interne rend LI 3 et strate 16 en trois étages après le retrait du verrouillage, en séparant le bit 5 de garde. La [traversée de statut](transport.svh) reprend les modules et le [modèle d’horloges S01](../../s01-calendar-20270101/prove.py). Après douze échantillons SYNC bas consécutifs, le prochain front NET lit le statut bas, dans les deux alignements des horloges. Avec SYS, NET et SYNC continus à 100, 50 et 25 MHz, hors remise à zéro, une borne conservatrice jusqu’à la visibilité réseau interne vaut **4 × 40 + 12 × 40 + 20 = 660 ns**. Elle ne couvre ni l’attente avant admission, ni le délai jusqu’au SFD, ni les effets analogiques.

**Décision de réponse.** Une fois ce statut bas visible, au front de décision `done`, une réponse ordinaire prend LI 3 et strate 16. Une réponse KoD conserve LI 3 et strate 0. Une réponse engagée auparavant peut encore sortir avec son ancien instantané, y compris si elle attend dans une file ou si la décision tombe pendant la propagation de l’alarme. Le serveur ne réécrit pas un en-tête figé en attente de transfert. L’alarme ne purge pas les trames engagées.

**Rejeu MII.** Les [672 simulations des deux tops](publication/README.md) injectent les sélections et contrôlent les trames émises. Entre l’admission de PANIC et le retrait sur NET, elles mesurent **284 à 500 ns**. Dans les 80 lignes de balayage, 55 décisions antérieures au retrait sortent encore en strate 2 après celui-ci. Les 25 autres indiquent LI 3 et strate 16. Sans saut, une paire de dates conservée avant PANIC peut servir après reprise. Dans les six cas de réutilisation, le T3 correspond à la bonne réponse.

## Preuves et rejeu

- [114 tests Rust](rust.txt) passent sur l’arbre de travail, répartis entre `client_sync` (26), `servo` (40) et `sync_state` (48). Les [treize tests rejoués en co-simulation Rust/Verilog](cosim.txt) couvrent 211 scénarios, dont la perte et le retour des amonts. Le [banc de convergence](slew/README.md), le [banc des quatre amonts](fast/README.md) et les [simulations MII](publication/README.md) sont comptés séparément.
- Les [résultats formels](results.txt) comptent 68 assertions par induction sur 11 tâches, 14 objectifs de couverture atteints et 9 mutations rejetées. Les vérifications client, politique et serveur sont distinctes par profil. Pour les cinq autres modèles, [audit.py](audit.py) exige l’identité des modèles extraits entre compact et SFD et celle des fichiers effectivement soumis aux solveurs. Il vérifie également les connexions principales. Les tâches ont été exécutées séparément et leurs résultats rassemblés pour cette vérification.
- Les [empreintes](results.txt) identifient les deux Verilog du [lot ND6](../../r02-nd6-20270101/floor39/README.md), compact `7798a03c` et SFD `66eec582`. Les preuves locales ne valent pas qualification globale du top.
- [prove.py](prove.py) laisse libres les décisions d’admission, de correspondance et de fraîcheur du serveur, ainsi que le résultat de la vérification de signature et le décalage des mots en sortie. Cette abstraction vérifie la commande d’en-tête quelle que soit la décision. Elle ne démontre ni les calculs en amont ni le contenu de tous les mots transmis. Les premiers essais sans abstraction du serveur, de recherche libre des traces longues et d’une première mutation du filtre ont dépassé le budget de 180 s. Les guides sont réservés aux couvertures. Les inductions ne reposent sur aucune de leurs hypothèses.
- Les [48 assertions historiques du servo](../../discipline-20261230/proof/tagged.sh) passent aussi. Le [contrôle SAT de cinq cycles](../../retry-20261231/panic.py) passe avec ses cinq mutations rejetées et cinq décodages UART synthétiques, sur le SFD intégré. Le banc distingue désormais l’état interne de démarrage du diagnostic maintenu. Une initialisation SAT libre pouvait juxtaposer NSET et une alarme déjà active. L’induction de reprise en exclut la coïncidence sur les états atteignables. La [campagne sur D1](integration/discipline.txt) porte le contrôle du servo à 51 assertions et conserve les cinq contrôles négatifs SAT.

Depuis la racine, avec les dépendances locales de la qualification, `fst2tb`, Verilator, Yosys, SBY et Z3 disponibles, choisir deux Verilog déjà générés dans `COMPACT` et `SFD`. Le répertoire de travail neuf reste privé. Aucun accès à la carte n’est requis.

```bash
umask 077
export CARGO_NET_OFFLINE=true
d=docs/reports/r02-20270101/discipline
w=$(mktemp -d out/r02-discipline.XXXXXXXX)
export CARGO_TARGET_DIR="$PWD/$w/target"
cargo test --release --offline --locked -p ntp_fpga --test servo --test client_sync --test sync_state
bash "$d/replay.sh" "$w/cosim"
bash "$d/verify.sh" "$COMPACT" "$SFD" "$w/formal"
bash "$d/slew/run.sh"
bash "$d/fast/run.sh"
```
