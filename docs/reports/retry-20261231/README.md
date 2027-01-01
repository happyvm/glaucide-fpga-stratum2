# Lot 25 · Reprise des sondes et progression TX

Départ sur `7a5377f`, branche `opt/limiter-timing`, le 31 décembre 2026. Profil Arty scindé, instrumentation SFD et données synthétiques de banc. Tous les essais sont locaux, en simulation, en preuve ou sur la conception routée. La dernière image documentée sur carte reste `73712ac`.

**Le client ne réémet plus deux sondes du même emplacement à la reprise des six pauses simulées.** Le [lot 24](../offline-20261231/README.md) avait reproduit un intervalle de 18,24 µs. La correction distingue l’écoulement de l’heure NTP et l’avancement de l’horloge d’émission. S01, P02 et R02 restent ouverts. Les contrôles numériques de T02 et U01 sont reconduits.

## S01 et R02 · Retrait d’une sonde sans confirmation

Quand TX s’arrête, l’heure NTP continue d’avancer. L’ancienne échéance provisoire pouvait expirer alors que la première sonde attendait encore son départ. Dès la reprise, deux sondes déjà préparées pouvaient alors partir à la suite.

- Le [calendrier TX](../../../rtl/src/tx_schedule.rs#L60) compte dans NET les transitions déjà synchronisées. Le compteur de 19 bits publie une impulsion tous les W = 524 288 fronts observés. Le [top scindé](../../../rtl/src/top_split32.rs) compare à chaque cycle la valeur présentée au simulateur Rust à celle de la logique générée. Le profil natif sans confirmation garde une entrée nulle.
- Le [client](../../../rtl/src/ntp_client32.rs#L1300) arme le suivi au transfert du mot contenant les octets 40 à 43. Deux masques suivent les quatre emplacements. Le premier tour peut être très court. Attendre le second garantit entre W + 1 et 2W fronts observés après l’armement avant d’autoriser le retrait pour délai ou changement d’époque. Cela représente environ 20,97 à 41,94 ms **d’horloge TX active** à 25 MHz. Le contrôle de l’échéance et le balayage des emplacements continuent de s’appliquer.
- Une confirmation valide conserve sa date SFD. Si elle manque, la nouvelle date de départ des intervalles individuel et collectif RATE est celle du retrait. Lors d’un saut, le client invalide la mesure ancienne et reporte le réarmement de l’emplacement concerné. Les autres associations poursuivent leur balayage. La désactivation explicite reste possible.
- Le [banc Rust](../../../rtl/tests/ntp_client.rs#L2837) croise IPv4 et IPv6, clair et signé, saut ou non, confirmation différée ou perdue. Il contrôle les 16 combinaisons à 17 s, après une impulsion, puis aux graduations 127 et 128 sur une base de 64 Hz. Le nouvel identifiant repart sans crédit acquis. Un second test vérifie la progression d’un autre pair après saut. Les [tests RATE](../../../rtl/tests/support/ntp_kod_policy.rs) vérifient le délai partagé après perte.
- Le [banc MII](pause.py) reprend le stimulus du lot 24 sur le Verilog généré et vérifie les trames jusqu’au FCS. Les [sept résultats](pause.csv) incluent des avances de 0, 1, 2, 3, 16 et 17 secondes de l’accumulateur pendant l’arrêt de TX. Chaque cas ordinaire laisse partir une seule sonde vers le pair étudié. Dans le septième, le banc masque la première confirmation et rapproche le compteur des deux débordements. La nouvelle admission a lieu 128 graduations après le retrait. Le banc accélère le temps et ne mesure aucune durée physique.
- La [preuve du retrait](service.py) avec [moniteur](service.svh) utilise le compteur complet, une association arbitraire, des fronts libres et 16 points de coupure du contrôle. L’induction à profondeur 4 vérifie la garde, la remise à zéro du crédit, la priorité de la confirmation et la réécriture des dates en mémoire et dans les quatre groupes. Quatre témoins utilisent un compteur réduit à trois bits, cinq altérations sont rejetées avec deux bits. Les hypothèses de scénario des deux derniers contrôles négatifs sont absentes de la preuve.

Une horloge active n’implique pas que la file soit servie. Une contre-pression aval arbitrairement longue, un arrêt définitif ou une perte du contrat d’échantillonnage restent hors de la garantie. La séparation des **admissions** ne donne pas une séparation absolue de deux SFD physiques.

## S01 et P02 · Du mot 40 à la sortie IP

| Bloc | Résultat et limites |
|---|---|
| [Quatre arbitres](arbiter.py) | ABC PDR sur les deux familles, aux niveaux UDP et IP. Une demande maintenue est servie au plus tard à la deuxième occasion éligible. Une occasion suppose l’arbitre libre, l’aval prêt et la demande non masquée. Les mots valides proviennent du propriétaire jusqu’au dernier. Les 16 témoins comprennent quatre accords concurrents pendant le masque, puis sa levée. Douze altérations sont détectées. |
| [Préfixe de la sonde](prefix.py) | L’induction à un pas sur le client généré montre que dix mots non terminaux de la même famille ont précédé le mot 40 depuis le dernier marqueur de fin. Les familles des pairs et le mode de signature sont constants pour la preuve. Trois altérations sont rejetées. |
| [Entrée en collecte](entry.py) | ABC PDR sur les trois canaux, l’arbitre et le collecteur depuis le reset. Les deux offres d’en-tête, le concurrent, le masque et les attentes IP sont libres. La fin de la trame IP précédente peut intervenir sur tout mot accepté. Le onzième transfert impose la voie client accordée et le collecteur déjà actif. Les quatre remplissages restants sont atteints dans chaque famille. Six altérations sont rejetées. |
| [Fin de sonde](tail.py) | Pour une famille et un mode constants, le rang au mot 40 inclus vaut 2 en clair ou 127 en signé. Il décroît à chaque mot accepté ou cycle interne de signature et se conserve en attente. Quatre altérations sont rejetées. |
| [Collecte](collect.py) | Le [modèle de la source](collect.svh) reprend ce rang. Deux canaux réels à deux places, l’arbitre UDP et le collecteur proviennent du Verilog généré. La demande IP est prête après au plus 8 cycles NET en clair ou 133 en signé, soit 140 ns ou 2,64 µs. Les deux familles échouent aux bornes 6 et 131. Le banc compare les données arbitraires de chaque mot suivi, les masques et les fins. Dix contrôles négatifs au total. |
| [Émission UDP](udp.py) | Induction à profondeur 4 sur les deux modules complets. Le [moniteur](udp.svh) suit un mot arbitraire parmi 32, vérifie sa conservation et sa relecture, les octets valides, le dernier mot et le report de l’abandon. Après collecte, le rang décroît de 38 au plus à zéro, avec une unité par transition interne ou transfert accepté. Un refus aval suspend le décompte. Les trois hypothèses de format de mot du module restent actives. Huit témoins et huit altérations rejetées. |

Une première analyse autorisait deux mots résiduels dans la seconde file. Elle donnait 8 et 133 cycles. Le [moniteur des files](entry.svh) exclut ce cas au onzième transfert. Les deux files contiennent chacune zéro ou un mot, sans marqueur de fin. Cette propriété retire un cycle à chaque borne. Pour le contrôle de latence, les mots antérieurs sont initialisés à zéro et la sortie de demande IP reste bloquée pour observer l’état prêt. Les données antérieures n’interviennent pas dans la commande de collecte, une fois leur bit de fin connu. La conservation des données du magasin est vérifiée séparément.

Les preuves sont composées par leurs conditions aux interfaces. Elles supposent les familles de pairs stables et un mode de signature constant pendant la sonde. Le mode signé est rendu arbitraire dans les bancs de commande du client. Cela étend l’analyse au cas signé même si les amonts de l’image de référence sont en clair. La preuve ne qualifie pas le traitement arithmétique de la signature.

Le [banc de passage au niveau IP](passages.py) suit un descripteur arbitraire depuis sa publication par UDP. Il compose les canaux réels `utXr`, `utXp` et `aXr` avec l’arbitre IP. Le [producteur abstrait](passages.svh) fournit au moins trois mots par datagramme, les deux mots d’en-tête UDP puis au moins un mot de données. Le premier canal de descripteurs est donc vide à la publication suivante. Les offres de contrôle et les attentes peuvent survenir à tout moment. Une marque de suivi interne vérifie la présence de la demande dans les canaux de descripteurs jusqu’à sa prise par IP. **Au plus trois autres descripteurs peuvent être pris avant elle** à partir de la publication, prise simultanée comprise. Les huit témoins comprennent une prise après trois concurrents pour chaque famille. Réduire la borne, autoriser des datagrammes de deux mots ou perdre la marque invalide la preuve pour chaque famille. Le contrôle porte sur l’ordre de service, sans comparer les bits de métadonnées compactés.

Une fois la demande prise, les [deux émetteurs IP](ip.py) fournissent cinq mots d’en-tête en IPv4 et dix en IPv6. Le [moniteur indépendant](ip.svh) décrémente le nombre de mots d’en-tête à chaque acceptation et suit la consommation des données jusqu’au dernier mot, y compris si l’émetteur doit vider un reste après troncature. Il vérifie les 32 bits des mots relayés. En vidage, la prise des données restantes est indépendante de la disponibilité de la sortie. ABC PDR passe sans hypothèse sur le format des mots pour ces propriétés. Huit témoins sont atteints et huit altérations rejetées.

Le [calcul de dimensionnement](budget.py) remplace le préfixe du [budget serveur](../tx-guard-20261230/bound/README.md) par cette collecte. En comptant une trame IP déjà engagée, les trois prises précédentes et la sonde, cinq passages suffisent en nombre. La source UDP reste éligible côté IP. Les forfaits de 8 192 cycles NET par attente de source, 16 cycles NET par mot et 128 fronts TX supplémentaires par trame incluent des hypothèses à démontrer. Au rythme nominal, cinq passages en signé coûtent [12,61064 ms](budget.csv) contre une garde arrondie par défaut à 20,97152 ms. Huit passages tiendraient encore, neuf dépasseraient la garde. Cette comparaison ne borne pas les suspensions, le retour de confirmation vers le client ou la concurrence durable sur tout le chemin.

## R02 · Alarme et reprise de la discipline

Le [§11.2.3 de la RFC 5905](https://www.rfc-editor.org/rfc/rfc5905.html#section-11.2.3) et le [§11.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-11.3) donnent 125 ms pour le saut. Le [pseudo-code de l’annexe](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.5.6) emploie 128 ms, valeur retenue par le [servo](../../../rtl/src/servo.rs). Le [choix de 128 ms au démarrage](../r02-20261231/README.md#seuil-de-saut-du-servo) a été ratifié pour la v1 le 31 décembre 2026.

Le [banc de propagation](panic.py) utilise le servo et le calcul du statut du fichier SFD fourni à Vivado. Pour une mesure acceptée après l’initialisation, de valeur absolue strictement supérieure à 1 000 s, le [contrôle sur cinq états](panic.svh) vérifie PANIC, la perte du verrouillage et l’absence de saut au front suivant. Trois fronts plus tard, le statut interne indique LI = 3, stratum 16 et synchronisation retirée. Le bit d’inhibition interne du bus est isolé. Le contrôle vérifie aussi la latence exacte de la décision de validité sur trois étages. Cinq modifications fautives sont détectées. Les instants de publication dans NET et dans une réponse déjà engagée restent distincts.

Le §11.2.3 recommande un arrêt avec diagnostic. L’équipement autonome continue pour garder le diagnostic disponible et permettre la réacquisition sans reprogrammation. Le risque résiduel est une reprise après une seule estimation redevenue acceptable. Les [cinq enregistrements synthétiques](panic.py) vérifient le décodage de l’état 5 et des indicateurs par la classe de télémétrie, en mémoire. Les compteurs de perte saturent à trois et ne donnent pas la cause. Une alarme brève peut donc disparaître entre deux relevés. Il reste à qualifier la conservation du diagnostic et le critère de reprise. Aucun port série ou réseau n’est utilisé.

Le [rejeu ciblé](../rfc-20261230/replay.txt) valide les 307 résultats attendus sur 12 bancs. La [matrice](../rfc-20261230/matrix.md) conserve 290 correspondances, 278 noms de scénarios et 33 RFC. Les deux nouveaux tests sont des régressions locales. Les cinq tests du lecteur contrôlent notamment les avis de durée de Cargo. Un avis ne remplace jamais le verdict du test.

## T02 · Horloges et placement

La [génération des cinq profils](profiles.csv) conserve les empreintes des magasins et des MAC. Les changements sur le profil scindé concernent le raccordement du top, le calendrier et le client. Le [fichier de synthèse](sources.sha256) inclut aussi l’instrumentation SFD. Le [routage Vivado](metrics.csv) a été refait à 100/50/25 MHz avec 50 ps d’incertitude de hold, sans chargement. Les [empreintes du DCP et du bitstream](images.sha256) identifient les deux artefacts locaux.

| Indicateur | Lot 24 | Lot 25 |
|---|---:|---:|
| LUT | 34 567 | 34 358 |
| FF | 41 770 | 41 765 |
| Slices sur 15 850 | 14 010 | 13 824 |
| Occupation | 88,39 % | 87,22 % |
| BRAM / DSP | 54 / 5 | 54 / 5 |
| WNS / WHS | +951 / +12 ps | +1 154 / +16 ps |

Les 186 slices libérées sont un résultat de ce placement. Le contrôle des [deux coins de délai et des E/S](signoff.txt) passe. Le routage donne 67 009 connexions, 127 536 extrémités analysées en setup et en hold, TNS et THS nuls et 3 369 traversées classées sûres par Vivado. Les onze contrôles de désalignement sont conservés. Le délai des données vers T3 présente au minimum +2,045 ns de marge en setup. Les exceptions et les 12 avertissements DRC restent suivis.

Les avertissements méthodologiques passent de 67 à 71. Les quatre nouveaux PDRC-190 concernent les bits 0 à 3 du pointeur de lecture de `command_cross`. Le [contrôle dans le DCP](gray.tcl) exige deux bascules ASYNC_REG sur la même horloge 25 MHz, un seul récepteur et zéro niveau logique. Les [huit chemins](gray.tsv) vont chacun vers la slice adjacente de même abscisse. Sur ces liaisons, le délai de données maximal atteint 1,019 ns. Les marges minimales sont +38,644 ns en setup et +159 ps en hold. La revue vaut pour ces sites, sous ces contraintes. Elle ne mesure pas le temps moyen entre défaillances.

Le [lecteur](../qualification-20261231/timing.py) vérifie les noms, positions, types de chemins, incertitudes et valeurs dans les rapports individuels. Les [cinq contrôles négatifs](check_gray.py) modifient un site, une destination, l’incertitude, une marge et un délai. Les sept contrôles de timing et les dix de qualification du lot 23 passent également.

## U01 · Reproduction locale

Les 1 087 tests Rust ordinaires passent, dont 149 dans le banc multihorloge scindé. Le test long de dérive à 500 ppm passe séparément. Les six suites Python totalisent 240 tests, auxquels s’ajoutent les cinq contrôles de la matrice RFC. Les comparaisons MII du [lot 22](../qualification-20261231/README.md) et du [lot 23](../local-20261231/README.md) restent identiques aux références, notamment les [368 trames mixtes](../network-20261230/mix/frames.csv), les [160 cas classiques](../local-20261231/edges.csv) et les [40 cas entrelacés](../local-20261231/interleave.csv).

Le [pilote](../../../tools/qualify-local.sh) enchaîne les étapes depuis la racine du dépôt. Les outils de [qualification hors carte](../offline-20261231/README.md#u01--reproduction-locale) et Vivado 2026.1 doivent être présents localement. Le placement-routage est relancé par défaut. Le pilote ne programme aucun équipement.

```bash
bash tools/qualify-local.sh
```

Pour cette qualification, les étapes ont été exécutées séparément afin de lancer en parallèle les tâches indépendantes. Le contrôle complémentaire des synchroniseurs a relu le DCP après le routage. Le script [route.sh](route.sh) effectue désormais cette lecture automatiquement. Le bloc de contrôle du lot 25 a également été relancé dans l’ordre du pilote, dans un répertoire vierge.

- `SFD_REFERENCE` permet de réutiliser le répertoire local de ce routage avec ses dossiers `profiles`, `route`, `paths`, `final` et `gray`. Le pilote compare les empreintes des deux artefacts ainsi que les sources et les rapports. Aucun bitstream ni journal de simulation brut n’est versionné dans ce lot.
- Les arguments optionnels du pilote sont les fichiers `results.csv` bruts des campagnes précédentes, dans l’ordre chronologique. Les journaux adjacents sont nécessaires. Le [rapprochement](../../../tools/cosim/qualify.py) confronte l’inventaire Rust, les binaires, les traces et les exceptions connues.
- Les preuves des lots précédents ont été rejouées sur le candidat, notamment la sélection, la discipline, les canaux, le serveur en clair, la résolution TX et les horloges. La preuve intégrale du chemin TX reste bornée à 13 pas. L’intégrité du magasin Ethernet, les transformations de métadonnées et le service sous concurrence durable restent à compléter.

### Rapprochement des résultats

Le [bilan par suite](suites.csv) couvre les 1 088 cas. Le rejeu a repris 656 cas du lot 24 dont les empreintes concordent et a réexécuté les 432 autres. Le contrôle final des journaux passe. Une seconde sélection des deux campagnes brutes retrouve les 1 088 cas sans travail à relancer.

| Verdict | Cas Rust | Portée |
|---|---:|---|
| PASS | 1 005 | 42 983 bancs comparés strictement |
| PASS_IDLE_READY | 6 | 517 bancs avec la seule exception [déjà recensée](../../../tools/cosim/idle.csv) sur la disponibilité à vide |
| COMPILE_ONLY | 21 | 29 [modules compilés](../../../tools/cosim/compile.csv) sans comparaison comportementale |
| HOST_ONLY | 55 | Tests [côté hôte](../../../tools/cosim/host_tests.csv) |
| IGNORED | 1 | Dérive à 500 ppm validée séparément en Rust |

Les deux nouveaux tests du client ajoutent 68 bancs stricts. La somme des comparaisons comportementales atteint 43 500. Aucune nouvelle exception n’a été introduite.
