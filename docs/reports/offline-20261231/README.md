# Lot 24 · Qualification hors carte du 31 décembre 2026

Révision de départ `f76f668` sur `opt/limiter-timing`. Le profil de référence reste le serveur SFD compact, à quatre amonts, avec les clés synthétiques du générateur de banc. Les bancs MII sur le Verilog de ce rapport tournent dans Icarus. La variante de temporisation ne figure ni dans les sources Rust de production ni dans l’image Vivado.

## S01 et R02 · Deux sondes à la reprise de TX

**Deux requêtes du même client vers le même amont IPv4 peuvent partir à 18,24 µs d’intervalle.** Le [banc](pause.py) lit les demi-octets MII, vérifie le préambule, le FCS, le port de destination, le mode NTP, l’adresse de destination et les deux nonces distincts. Il observe aussi la file des confirmations et les décisions du client. Ce scénario concerne le démarrage du client en clair. Aucun RATE n’est envoyé dans ce banc.

Le [stimulus](pause.svh) laisse le profil acquérir le voisin, suspend TX avant la première demande, puis avance les secondes de l’accumulateur sans publier un changement d’époque. Les autres horloges continuent. L’avance représente l’écoulement du délai pour le planificateur. Elle ne simule pas chaque cycle intermédiaire d’une panne de plusieurs secondes. La [table complète](pause.csv) donne les vingt essais. La colonne `grace` vaut 0 pour la référence, 1 pour la garde seule et 2 pour la garde avec mise à jour des dates.

| Avance de temps | Sondes vers l’amont 0, référence | Chaque variante | Observation |
|---|---:|---:|---|
| 0 s | 1 | 1 | Les autres associations attendent encore. |
| 1 s | 1 | 1 | Les quatre associations reçoivent leur confirmation. |
| 2, 3, 16 et 17 s | 2 | 1 | La référence émet cinq sondes pour quatre associations. La première confirmation ne correspond plus au nonce attendu. |
| 2 s et première confirmation perdue | — | 2 | Seule la deuxième variante attend 128 ticks du planificateur après le retrait. |

La demande est armée à 59 675 ns. À +2 s simulées, la [décision d’expiration](../../../rtl/src/ntp_client32.rs#L776) intervient à 83 815 ns et le même emplacement est réarmé à 84 495 ns. La [retraite de la confirmation](../../../rtl/src/ntp_client32.rs#L1300) n’enlève pas la trame du magasin Ethernet. Lors de la reprise à 123 205 ns, les deux trames partent avec 456 fronts TX d’écart. Le contrôle par nonce écarte bien la première confirmation. Il intervient trop tard pour espacer les émissions.

Le [§13.1 de la RFC 5905](https://www.rfc-editor.org/rfc/rfc5905.html#section-13.1) décrit huit paquets à deux secondes d’intervalle pour le mode en rafale. Le profil de démarrage local en prévoit [quatre](../../../rtl/src/ntp_client32.rs#L35). Ce test établit un écart avec l’intervalle visé. Il ne suffit pas à caractériser le traitement de RATE au [§7.4](https://www.rfc-editor.org/rfc/rfc5905.html#section-7.4).

### Variante expérimentale

La [garde](grace.svh) échantillonne les quatre confirmations en attente aux débordements d’un compteur de 19 bits incrémenté au rythme des fronts TX déjà observés par NET. Une entrée doit survivre à deux débordements pour que son absence de confirmation autorise une expiration. La réponse confirmée, le retrait ou le réarmement effacent sa progression. Les [preuves par induction](grace.py) établissent, à partir de la première période d’attente continue, une ouverture après 524 289 à 1 048 576 fronts, soit environ 20,97 à 41,94 ms de service à 25 MHz. Les trois témoins et trois altérations utilisent un compteur réduit à trois bits. Le test de perte supprime le premier résultat de confirmation puis avance le compteur à deux ticks de chaque débordement.

Avec la garde seule, le prochain départ peut intervenir dès le retrait. Le planificateur conserve une date antérieure à la pause. La seconde variante réinitialise donc les dates individuelle et collective au retrait d’une sonde sans confirmation. Le banc ne voit aucune nouvelle demande pour cet amont au tick 127 et la voit au tick 128. Les quatre associations atteignent ici leur délai, dont trois après confirmation. Sept des huit émissions sont confirmées. Les sauts imposés au banc interdisent de déduire une durée physique de ces deux essais.

La garde s’ajoute à l’échéance habituelle. Elle ne peut garantir l’espacement si les confirmations se perdent après une émission très tardive ou si la file n’avance pas malgré le retour de l’horloge. Les 19 bits sont un choix d’expérience au-dessus du [budget conditionnel de vidage](../tx-guard-20261230/bound/README.md). Avant intégration, vérifier les pertes tardives, la continuité de la garde de groupe après RATE, les changements d’époque et les profils signés. Il faut également établir le budget du chemin réel de la sonde. Une suppression permanente du délai en attente de confirmation empêcherait la reprise en cas de perte.

## S01 · Service du chemin de sortie

- Le [moniteur de rotation](rotation.svh) relie le quatrième en-tête à sa [source inactive et son canal réels](rotation.py). Les trois producteurs actifs sont ARP, IPv4 et IPv6. Une offre continuellement éligible voit au plus deux en-têtes concurrents et trois fins de charge utile avant son accord. La troisième fin possible appartient à une trame déjà engagée. Les trois cas atteignent cette borne. Un quatrième témoin maintient une offre ARP pendant au moins quatre décisions concurrentes sous réservation. L’éligibilité ARP exclut ces cycles.
- En comptant une occasion à chaque fin de charge utile ou à chaque disponibilité d’en-tête à vide, six occasions suffisent pour l’accord. Si la prochaine occasion arrive en au plus G cycles NET, la borne est de 6G cycles, puis au plus G pour la fin de la charge utile de la demande. Cette hypothèse porte à la fois sur les producteurs et sur l’aval. Elle ne garantit pas la disponibilité du FCS.
- Le [MAC](mii.svh) accepte un octet présenté en continu après au plus **41 fronts TX supplémentaires** hors reset. Le cas extrême suit la prise d’une trame d’un octet. Il compte 16 cycles de préambule et SFD, deux de données puis 23 décréments avant le prochain accord. À 25 MHz, 41 intervalles représentent 1,64 µs. La preuve vérifie une distance strictement décroissante pendant le blocage, y compris si la trame est masquée. Les pauses MII n’ajoutent aucun front actif.
- Le [dépaqueteur](unpack.svh) reproduit l’ordre et les drapeaux d’une file indépendante de quatre octets, y compris en remplacement simultané du dernier octet. Le contrat impose un masque contigu non vide et réserve le mot incomplet ou en erreur à la fin de trame.

[Les deux preuves de sérialisation](serializer.py) et celle de rotation passent par ABC PDR. Les seize témoins du dépaqueteur, du MAC et de l’arbitre, ainsi que les contrôles négatifs, sont détaillés par les bancs. Les limites de service avant le MAC et la disponibilité des sources pendant une réservation restent à composer avec le [routeur](../qualification-20261231/README.md#s01-et-s02--délai-de-service). Un arrêt TX arbitraire interdit une borne inconditionnelle en temps physique.

## T02 · Reprise et référence de cadence

La [composition](compose.py) reprend le [modèle de commit du lot 23](../local-20261231/restart.py) avec sa garde de démarrage de 160 cycles. Le pointeur proposé et la lecture restent libres. Le contrôleur de reset, le pointeur sur onze bits et les deux observateurs des fronts TX partagent les mêmes horloges. Le [moniteur](compose.svh) compare la phase Johnson de SYS et la parité de NET à un compteur indépendant modulo quatre. ABC PDR vérifie les valeurs échantillonnées sur des horloges libres, y compris un arrêt et une perte du verrouillage.

Les quatre témoins seuls imposent le calendrier 100/50/25 MHz avec RX et TX à 25 MHz. Un pas vaut 5 ns. Le transfert de `0x123` est terminé au pas 386. Le transfert de `0x321` est interrompu, la barrière reste fermée au pas 738. Au pas 848, `0x456` est transféré et chaque domaine a vu une transition après son reset. Les trois altérations du premier ou du second observateur et de la remise à zéro échouent.

La [preuve de cadence](cadence.py) libère ensuite la sortie du détecteur dans le magasin SYS. Elle vérifie par induction pour toute suite de ticks la [référence indépendante](cadence.svh). Après un front, la différence entre le retard et sa dernière ancre vaut `quiet - 3` modulo 2¹⁸. Les sept premiers échantillons silencieux ajoutent chacun un cycle. Le huitième fige le retard et recharge une quarantaine de 400 cycles SYS. Un nouveau silence long la recharge à nouveau. Le [suivi de la tête](head.svh) conserve la même référence lors du premier mot, du commit et de la lecture d’une case arbitraire parmi les 64. Les pointeurs, le tick, la position du mot, les commandes d’écriture et de commit et les dates de comparaison sont libres. Si une lecture et une écriture coïncident, la lecture voit l’ancienne valeur. Ce découpage vérifie le contenu et le délai de la lecture. La sélection de la bonne case par le producteur et le consommateur relève de P02.

En mode entrelacé, la comparaison signée bascule au-delà de huit cycles de différence avec cette tête. En mode classique, la date mesurée retire 86 unités au temps lu. La prédiction est reconstruite par addition de 343 unités à la borne basse stockée. L’écart absolu modulo 2⁶⁴ est accepté jusqu’à 429 unités incluses et refusé à 430, pour chacun des deux signes. Cela donne respectivement 99,884 et 100,117 ns sur ces valeurs échantillonnées. Les neuf témoins couvrent notamment ces quatre limites, la reprise et la quarantaine. Les sept altérations sont rejetées.

Ces preuves portent sur les transitions échantillonnées. Deux transitions TX entre deux lectures de parité peuvent s’annuler. Le [contrat d’un front au plus par période NET](../local-20261231/ticks.svh) reste nécessaire pour compter chaque front. Les [essais décalés du lot 23](../local-20261231/README.md#deux-fronts-de-capture-distincts) restent valables. La capture indépendante du SFD peut toujours déplacer le seuil d’expiration entre 8 et 12 cycles. La validation numérique de la référence et des resets ne supprime pas cette sensibilité.

## R02 · Dates et alarmes

Le [§2 de la RFC 9769](https://www.rfc-editor.org/rfc/rfc9769.html#section-2) exige des dates de réception et d’émission distinctes et recommande l’unicité des dates de réception sauvegardées. La [vérification SAT](stamps.py) part des sorties enregistrées du cache du serveur mixte. Elle vérifie les deux choix de ligne, l’âge strictement inférieur à 2 048 s, la barrière d’époque, la consommation d’une entrée et le choix de T3, y compris pour un KoD. Une date égale ou antérieure au dernier T2 retenu interdit le choix entrelacé et l’enregistrement d’un nouveau contexte. Les sept altérations sont détectées.

La vérification s’arrête aux décisions combinatoires. Elle ne reconstitue pas la RAM du cache ni la traversée jusqu’au SFD. Le [repli classique du lot 22](../qualification-20261231/README.md) peut donc toujours transmettre un T2 répété. Le profil conserve la valeur mesurée pour cette réponse et écarte la date de l’historique entrelacé. Vérifier les collisions entre échanges autour d’un saut réel reste nécessaire.

Le [contrôle du servo](alarm.py) part d’un état arbitraire et observe la transition suivante sur le module du profil SFD. Quatre altérations sont détectées.

- Au démarrage, une valeur absolue strictement supérieure à 549 755 814 unités de fraction NTP déclenche un saut, même au-delà de 1 000 s. Cette exception permet d’acquérir l’heure à froid. Le seuil local d’environ 128 ms correspond au [pseudo-code de la RFC 5905](https://www.rfc-editor.org/rfc/rfc5905.html#appendix-A.5.5.6). Le [§11.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-11.3) cite 125 ms.
- Après cette acquisition, une mesure de valeur absolue supérieure à 1 000 s entraîne l’état 5, sans traitement de la mesure ni saut, avec synchronisation désactivée. La prochaine mesure admise sous le seuil de saut ou à sa limite ramène le servo à l’état 4. Cette transition seule ne garantit pas la republication de l’heure.
- Le [§11.2.3](https://www.rfc-editor.org/rfc/rfc5905.html#section-11.2.3) recommande un diagnostic et un arrêt au seuil de panique. La logique autonome conserve un état d’alarme et permet une reprise sans redémarrage du FPGA. La visibilité durable du diagnostic et les conditions de reprise après une seule bonne mesure restent à valider avant de considérer cet écart comme accepté.

R02 reste ouvert pour la cadence au départ, les transitions d’époque, les écarts réseau et les extensions du [registre RFC](../rfc-20261230/README.md).

## P02 · Propriétés du Verilog généré

| Banc | Résultat et domaine |
|---|---|
| [Discipline et calcul](induction.sh) | Induction à profondeur 3 pour le filtre, le servo et ses seuils, l’état de synchronisation, l’horloge disciplinée, la distance racine et la somme 16 bits. Profondeur 5 pour la sélection avec identifiants et nombre de pairs fixes. ABC PDR pour `pack32`. |
| [Transport](transport.sh) | Induction à profondeur 4 pour `csum`, `ipv4_tx`, `ipv6_tx`, `udp4_rx` et `udp6_rx`. Les invariants supplémentaires sont des assertions. Les hypothèses des interfaces restent en vigueur. Quatorze témoins atteints en 24 pas au plus, une altération rejetée par unité. |
| [Serveur en clair](server.sh) | Induction à profondeur 3. La copie de preuve laisse libre la valeur initiale de chaque quota, ce qui inclut la remise à zéro du modèle généré. Les écritures et les lectures restent celles du module. Le [banc Icarus](plain.sv) part de la RAM à zéro et vérifie réponse normale, RATE et silence. L’entrelacement, la signature et la garde d’époque sont désactivés dans cette spécialisation. |
| [En-tête IPv4](header.py) | SAT établit d’abord l’égalité des sommes avant repli et leur borne sur 20 bits. Le second contrôle impose la même somme arbitraire de 20 bits aux deux entrées et vérifie le résidu `0xffff`. Une erreur de somme et une erreur de repli sont détectées. |
| [Canaux et mesures](paths.sh) | Les dix bancs de canaux, chaîne de métadonnées, sélection, étiquette TX, événements, filtre, reprise et calcul T3 passent. Contrôle séparé des 32 conversions de métadonnées et du préfixe, puis de cinq propriétés de changement d’époque et de cinq altérations. |

Les essais monolithiques de somme IPv4 et de recherche bornée à 32 pas du serveur n’ont pas abouti dans le temps imparti. Les décompositions ci-dessus précisent les résultats retenus. Les témoins de service et les injections de fautes complètent les assertions. Ils ne prouvent pas l’intégrité de tous les octets du système assemblé.

La [preuve des confirmations](resolution.py) extrait onze assertions du sélecteur `tx_path`. ABC PDR autorise des horloges libres et rend arbitraires les indications de disponibilité, de dernier mot et d’annulation. Le contrat de reset initial subsiste. Les assertions portent sur les bascules de notification, l’exclusion entre trames, la résolution et l’acquittement. Les quatre témoins seuls synchronisent les deux horloges de banc. Ils atteignent la sortie du reset au pas 4, une troncature au pas 11 et les deux émissions d’horodatage aux pas 65 et 113. Supprimer l’attente de l’acquittement ou l’acquittement d’un échec produit une violation. Cette extraction ne démontre ni les compteurs cumulés ni les propriétés de la mémoire.

Le contrôle global de `tx_path` passe en recherche bornée à 13 pas, avec [reset observé des deux côtés](../../../tools/formal/tx_path_reset.vh). ABC PDR a été interrompu après 330 s sans verdict global. P02 reste ouvert pour ce chemin, la composition des contrôles du limiteur avec les producteurs, les propriétés des spécialisations mixtes et la correspondance de bout en bout entre données et métadonnées.

## U01 · Reproduction locale

La campagne a démarré sans reprendre d’anciens verdicts. Les 1 085 cas Rust ordinaires et le test long de dérive à 500 ppm passent. Le contrôle automatique recense également 240 tests Python et quatre tests de la matrice RFC. Les étapes MII et les contrôles des profils des lots 22 et 23 passent.

| Verdict de rejeu | Cas Rust | Portée |
|---|---:|---|
| `PASS` | 1 003 | 42 915 bancs comparés strictement avec Icarus. |
| `PASS_IDLE_READY` | 6 | 517 bancs, dont 512 pour le même test CRC. Seul `bytes_ready` peut différer lorsque `bytes_valid` vaut zéro. Une validité inconnue reste contrôlée. Voir la [liste par plage](../../../tools/cosim/idle.csv). |
| `COMPILE_ONLY` | 21 | 29 [modules compilés](../../../tools/cosim/compile.csv) sans trace comportementale. |
| `HOST_ONLY` | 55 | [Tests Rust sans circuit](../../../tools/cosim/host_tests.csv), notamment la transformation du top et la vérification du reset PHY. |
| `IGNORED` | 1 | Test long exécuté séparément en Rust, exclu du rejeu Verilog. |

Le total de 1 086 cas inclut donc 1 009 cas comparés en simulation. La reprise sur le rapport brut reconnaît les 1 086 entrées. Le rejeu le plus long vérifie les 5 040 ordres de délai du filtre. Prévoir de la place dans le répertoire temporaire pour les vecteurs, dont un fichier d’environ 14 Go sur cette machine.

Depuis la racine, avec les dépendances Cargo en cache, Python 3, Icarus, SymbiYosys, Yosys avec ABC et son module Python `smtio`, Z3 et Vivado 2026.1 accessibles dans l’environnement, lancer le [pilote local](../../../tools/qualify-local.sh).

```bash
bash tools/qualify-local.sh
```

Le pilote crée un répertoire sous `out/offline.*` et garde le SHA, l’état de travail, les profils générés, les journaux, les rapports de routage et les résultats de comparaison. Il vérifie les cinq profils du lot 23 avant de poursuivre. Les commandes du lot ont été exercées par étapes pendant la mise au point. Le pilote complet reste à rejouer en une seule invocation depuis un checkout propre lors de la qualification de livraison.

- Le chemin normal exécute un nouveau placement-routage. Pour contrôler à nouveau les rapports du présent lot, définir `SFD_REFERENCE` sur le répertoire contenant `profiles`, `route`, `paths` et `final`. Le pilote exige les deux empreintes ci-dessous et compare également les sources et les rapports.
- La variable `COSIM_JOBS` règle le nombre de processus de rejeu, trois par défaut. Un ou plusieurs chemins vers des `results.csv` bruts avec leurs journaux adjacents peuvent être fournis en arguments du pilote, du plus ancien au plus récent. Une empreinte différente ne permet aucune reprise. Si un échec récent contredit une réussite, retirer le rapport périmé et relancer.
- Le [contrôle final](../../../tools/cosim/qualify.py) confronte l’inventaire source aux binaires Cargo, aux deux exécutions Rust et aux empreintes des outils et des tests. Il relit les journaux par banc, refuse les résultats manquants ou contradictoires et exige une revue des différences avec les listes approuvées. Le fichier local `qualified.csv` contient les empreintes des entrées. Le [résumé par suite](suites.csv) regroupe les résultats.

## Routage et périmètre

Le [nouveau routage](route.sh) du profil SFD de référence à 100/50/25 MHz avec 50 ps d’incertitude de hold reproduit les [mesures du lot 23](../local-20261231/metrics.csv). Vivado utilise 34 567 LUT, 41 770 FF, 14 010 des 15 850 slices (88,39 %), 54 BRAM et 5 DSP. WNS +0,951 ns, WHS +0,012 ns, TNS et THS nuls. Les contrôles des horloges, des exceptions, des avertissements et des deux coins de délai passent. La marge de hold reste faible. Toute évolution du RTL impose de refaire cette mesure.

```text
bd7400e5b326e595e9df223eb07a65000e890b4828161cefbce7a0e752cc2709  route/post_route.dcp
307ccb9053ea4b0939f815ba83f09b79ac69005ee1d4eca7792d5e5c916fefc4  final/arty_sfd.bit
```

Aucun chargement de carte, trafic réseau de test ou changement de configuration de la machine. Les résultats concernent le modèle numérique et les rapports après routage.
