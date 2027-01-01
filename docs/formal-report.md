# Suivi des preuves formelles

## R02 · Joignabilité des amonts IPv6

Le [contrôle du cache](reports/r02-nd6-20270101/nud/formal/README.md) vérifie les quatre temporisateurs, l’ordre des sondes, l’attribution de l’usage UDP et la gestion du retour SFD. Les 119 assertions du cache et les quatre du canal de retour passent par induction. Le [générateur ICMPv6](reports/r02-nd6-20270101/nud/control/README.md) distingue l’émission unicast et la résolution multicast. Les 42 assertions de concurrence et les 35 du produit client et générateur par profil passent aussi. Les [essais MII](reports/r02-nd6-20270101/nud/mii/README.md) relient ces contrôles locaux aux départs de trames. La [régression DAD](reports/r02-nd6-20270101/nud/control/dad.txt) ajoute au jeu initial l’exclusion des sondes NUD avec DAD activé.

## R02 · Entrées complètes du cache IPv6

Le [cache à quatre entrées](reports/r02-nd6-20270101/cache/formal/README.md) passe 52 assertions par induction, 20 témoins et six contrôles négatifs. Le [producteur et le client](reports/r02-nd6-20270101/cache/control/README.md) séparent l’insertion de l’actualisation. Une mise à jour seule ne termine aucune résolution. Le client exige un routeur pour une destination hors lien et retire une tentative si la nouvelle résolution confirme un simple hôte. Les preuves de garde par prochain saut sont rejouées sur les deux profils. Les interfaces courantes transportent 182 bits vers le cache et 50 bits en retour.

## R02 · Vérification d’unicité au démarrage IPv6

Le [DAD du profil France](reports/r02-nd6-20270101/dad/formal/README.md) passe 42 assertions sur ICMPv6 et 8 sur la réception IPv6 par induction. Le contrôleur attend la confirmation et les 2²⁶ cycles NET. Une adresse en conflit reste indisponible jusqu’au reset. Le modèle fixe une sonde par adresse et l’absence de commande de résolution du client. Le [magasin SYS](reports/r02-nd6-20270101/dad/store/README.md) distingue les sollicitations de 24 et 32 octets. Les [files compactées](reports/r02-nd6-20270101/dad/metadata/README.md) conservent la source nulle. Ces contrôles locaux complètent les [essais sur MII](reports/r02-nd6-20270101/dad/mii/README.md).

## R02 · Extensions NTP du profil mixte

Le [moniteur X1](reports/r02-20270101/extensions/format/README.md) démontre douze assertions par induction sur chacun des serveurs des profils compact et SFD. L’entrée en attente en clair après le dernier transfert est équivalente à douze mots complets sans erreur. Aucune hypothèse de longueur sur les métadonnées entrantes. Toute réponse claire annonce 48 octets. Une requête de cette taille reste soumise aux contrôles de contenu et d’admission. Huit exemples Icarus remplacent la recherche automatique de témoins longs interrompue après 180 s. Les [essais sur messages signés](reports/r02-20270101/extensions/signe/README.md) et les [contrôles MII](reports/r02-20270101/extensions/mii/README.md) complètent les trois vérifications SAT du découpage sans étendre l’induction à toute la chaîne.

## R02 · Discipline et reprise après PANIC

Le [rejeu D1 à D3](reports/r02-20270101/discipline/results.txt) vérifie le câblage des profils compact et SFD du lot ND6. Les 11 tâches totalisent 68 assertions par induction, 14 objectifs de couverture et 9 mutations rejetées. Les 48 assertions historiques du servo passent aussi. Le [moniteur de reprise](reports/r02-20270101/discipline/recovery.svh) impose deux corrections admissibles de même génération avant le retrait de PANIC. La [borne de 660 ns](reports/r02-20270101/discipline/README.md#d3--persistance-retour-et-trames-en-vol) porte sur le retrait du statut jusqu’à NET avec horloges continues. Les [observations MII](reports/r02-20270101/discipline/publication/README.md) sont des simulations. Les preuves conservent l’hypothèse du saut de discipline initial unique.

La [qualification du saut confirmé D1](reports/r02-20270101/discipline/integration/confirmation/README.md) porte sur les tops compact et SFD. Les 25 assertions de sélection, de commande et d’expiration passent, avec cinq témoins et trois contrôles négatifs. Les [22 assertions complémentaires](reports/r02-20270101/discipline/integration/confirmation/results.txt) suivent le dernier échantillon, son emplacement et la séparation des deux groupes. Le retour à l’ancien blocage échoue sur le témoin à T4 filtré constant. Les [preuves de composition](reports/r02-20270101/discipline/integration/epochs/README.md) et les [preuves des reculs](reports/r02-20270101/discipline/integration/recul-preuves/README.md) couvrent le retrait du statut, la revalidation, les réponses engagées et les confirmations TX. Leurs décomptes se recoupent.

## R02 · Dates répétées et seconde intercalaire

La [preuve E2 du serveur](reports/r02-20270101/entrelacement/repeat/README.md) compte 24 assertions par profil, barrière comprise. Elle suit un T2 sauvegardé à travers les reculs d’heure. Pour les dates confirmées, le [calcul des écarts SYS](reports/r02-20270101/entrelacement/repeat/grid.txt) et la vérification des corrections RX et TX excluent les deux écarts qui permettraient une égalité dans la même époque. La [preuve du quorum après LI](reports/r02-20270101/entrelacement/repeat/relock/README.md) étend le minimum de réacquisition à 1,98338 s quand la synchronisation a été acquise normalement sur les quatre amonts. Ces preuves ne garantissent pas l’unicité de toutes les dates sur le fil.

## R02 · Attribution de T1 et retour tardif de T3

Sur les Verilog France du [routage ND6](reports/r02-nd6-20270101/floor39/README.md), les [53 assertions par profil du serveur](reports/r02-20270101/entrelacement/delayed/README.md) relient la barrière temporelle et les deux voies du cache. L’unicité d’insertion est prouvée sous l’hypothèse d’une demi-ère commune. Les [33 assertions par profil du client](reports/r02-20270101/entrelacement/pending/README.md) contrôlent le maintien de la sonde en attente et l’attribution de T1. Ces nombres incluent les propriétés réutilisées.

La [preuve du magasin et de la livraison](reports/r02-20270101/entrelacement/delayed/spacing.md) donne plus de 30 ns de marge pour le retour précédent à la prise du SFD. Avant le SFD, la [composition en fronts actifs](reports/r02-20270101/entrelacement/active/README.md) borne le compteur à 433 297 transitions avec pauses successives. Cinq assertions sur l’échantillonnage TX et NET, trois témoins et deux contrôles négatifs complètent les preuves S01. Le [contrôle du transfert de T3](reports/r02-20270101/entrelacement/active/freeze.svh) ajoute douze assertions par profil. La [chaîne de réacquisition](reports/r02-20270101/entrelacement/epochs/README.md) relie le statut synchronisé à une correction de la nouvelle époque avec 87 assertions, 13 témoins et quatre contrôles négatifs. E1 est établi sur les profils France sous ces contrats numériques. La démonstration assemble des inductions locales et des bornes de service.

## R02 · Voisinage IPv6 au 1er janvier 2027

Ce premier relevé précède le cache à 182 bits et le déclenchement de NUD sur envoi UDP. Les deux sections ci-dessus consacrées au cache et à NUD décrivent les vérifications suivantes.

Les [preuves après correction du départ](reports/r02-nd6-20270101/confirmed/formal/README.md) couvrent 90 assertions sur le producteur NET et 22 sur le magasin SYS. Les deux profils partagent les mêmes modèles extraits. Les contrôles incluent 28 témoins et dix mutations détectées. Le compteur réel ne progresse qu’après confirmation. Une annonce déjà acceptée neutralise la confirmation tardive. La [preuve initiale](reports/r02-nd6-20270101/formal/README.md) portait sur le dernier mot ICMPv6.

Le [client NTP](reports/r02-nd6-20270101/client/README.md) passe 20 assertions sur chacun des deux profils. Les neuf témoins du compact couvrent notamment le maintien des erreurs et le retrait des sondes. La preuve locale porte sur la conservation des résultats. Elle laisse le délai de service au système complet.

Sur `83143b8`, les [quatre inductions locales](reports/r02-20270101/voisinage/etat/README.md) à profondeur 3 couvrent 95 assertions sans hypothèse `assume` sur les modèles extraits, identiques entre les deux profils vérifiés. Les [résultats](reports/r02-20270101/voisinage/etat/results.txt) recensent 14 témoins, dont quatre guidés pour les annonces, et quatre contrôles négatifs détectés.

- Les deux codages de métadonnées distinguent `ff02::1` du groupe sollicité. Au verdict ICMPv6, une annonce valide avec option de liaison doit venir de la cible encore en résolution et la désigner. En unicast, `S=1` donne `REACHABLE`. En unicast ou vers `ff02::1`, `S=0` donne `STALE`.
- Le canal transporte les 178 bits jusqu’au cache. La première consultation réussie d’une entrée provisoire restitue la MAC et laisse au plus six ticks avant expiration, sans prolongation. Cette règle locale ne démontre ni confirmation de joignabilité ni NUD complet. Les preuves commencent aux interfaces des blocs et au verdict de validation de l’annonce.

Le [rejeu du diagnostic initial](reports/r02-nd6-20270101/profile/README.md#vérification-et-rejeu) établit [100 assertions](reports/r02-nd6-20270101/profile/etat.txt) sur ces quatre modèles, avec 14 témoins et quatre modifications fautives détectées. Le contrôle ICMPv6 suit désormais la confirmation SFD. Le pilote reproduit aussi les résultats de `83143b8` sur les modèles antérieurs. Ces preuves caractérisent notamment l’absence d’apprentissage hors résolution. Les règles de mise à jour des entrées complètes et la détection active de joignabilité restent à traiter.

La [garde IPv6 par prochain saut](reports/r02-nd6-20270101/guard/formal/README.md) prolonge la protection initiale à l’admission. À 50 MHz, après le dernier rechargement, les compteurs du client restent actifs pendant 58 720 257 à 67 108 864 fronts NET hors reset. Le masque conserve la cible de la sollicitation en attente de SFD, même si une annonce a déjà terminé sa résolution. Les [simulations MII](reports/r02-nd6-20270101/guard/README.md) vérifient les intervalles entre départs sur les deux profils. La progression dépend de la reprise TX. Les preuves locales supposent un retour fidèle des événements et ne donnent aucune borne physique de traversée d’horloge.

## S01 · Service TX jusqu’au FCS

**Clos le 1er janvier 2027 sur le [profil numérique à 100 Mbit/s](reports/s01-ntp-20270101/README.md).** La [vérification SAT](reports/s01-ntp-20270101/results.txt) établit 172 prédicats à l’initialisation et au pas inductif sur chaque profil. Les [files IPv4 et IPv6](reports/s01-ntp-20270101/queues.py) ajoutent respectivement 36 et 40 assertions locales. Le guidage des témoins IPv6 est absent de l’induction. Les [producteurs ICMPv6](reports/s01-mux-20270101/README.md) et les [gardes LI](reports/s01-calendar-20270101/README.md) disposent de preuves séparées.

La [composition des délais](reports/s01-ntp-20270101/budget.py) recoupe les treize budgets applicables, magasin plein compris. Elle suppose les horloges nominales continues, les contrats RX et l’absence de retrait. Elle combine les invariants des modules générés et un décompte analytique des transferts. Sa portée exclut une induction globale multihorloge. Les [reprises](reports/s01-resume-20270101/README.md) et les [accords différés aux frontières LI](reports/s01-calendar-20270101/mixed/README.md) sont contrôlés par simulation des deux tops.

## S01 · Maintien de l’offre de contrôle

Les [arbitres](reports/s01-turn-20270101/turn.svh) conservent une autorisation par offre présente à la réouverture. Le [routeur](reports/s01-turn-20270101/round.svh) accepte désormais les accords différés pendant le vidage. Ils sont exclus pendant la préparation. Les [résultats](reports/s01-turn-20270101/results.txt) incluent 45 assertions du routeur, 18 témoins courts et un témoin guidé au cycle 357. Les neuf altérations des trois arbitres sont rejetées. Les 94 assertions de conservation P02 passent sur le chemin commun aux profils compact et SFD.

Le [rapport](reports/s01-turn-20270101/README.md) détaille la composition des propriétés et les hypothèses à dette nulle. Au plus une prise serveur peut dépasser un descripteur de contrôle maintenu. La [borne en temps](reports/s01-passage-20270101/README.md) tient compte des producteurs et du service aval. Les contrats plus anciens qui excluaient tout accord pendant le vidage ne s’appliquent plus à ces trois ports.

## S01 · Occasions d’accord avant correction

Le [rapport](reports/s01-access-20270101/README.md) combine la conservation P02, la [voie IPv4 vide](reports/s01-access-20270101/empty.svh) et le [suivi de la collecte UDP](reports/s01-access-20270101/poll.svh). Chaque profil passe l’induction IPv4, quatre témoins et la base et l’induction SAT sur 121 prédicats dont 12 nouveaux. La preuve commune du routeur et celles des arbitres UDP et IP ont été rejouées. Une sonde IPv4 déjà présentée lors d’une prise serveur passe au plus tard au front +353 sous les hypothèses du profil.

Le [miroir des six automates](reports/s01-access-20270101/projection.py) retrouve des trajectoires périodiques sans accord pour ARP et ICMPv6. Les [59 paires de simulations](reports/s01-access-20270101/cases.csv) restent finies. Ce diagnostic a motivé le maintien de l’autorisation locale.

## S01 · Progression du serveur et disponibilité RX

Les [preuves de production](reports/s01-source-20270101/prove.py) et de [réception](reports/s01-source-20270101/receive.py) donnent 18 inductions, 165 assertions avec les invariants repris, 26 témoins et six contrôles négatifs. Deux vérifications SAT à 111 prédicats couvrent la disponibilité UDP du serveur et du client. Les contenus de données sont abstraits dans les preuves de progression. Le [rapport](reports/s01-source-20270101/README.md) précise les hypothèses, les coupures et les vérifications sur les deux tops.

Le [bilan conditionnel](reports/s01-source-20270101/README.md#bilan-sur-plusieurs-fenêtres) compte les positions nécessaires à l’explication d’une inactivité du MAC. Il prend en compte les 220 ns de propagation RX et les cycles d’absorption du bourrage. Pour N fenêtres complètes refusées à la même réponse éligible, il donne `765 N ≤ 111 100`. La limite de 145 fenêtres relève d’une composition des lemmes et de l’arithmétique des délais. Elle ne couvre pas l’accès des autres classes ni le délai jusqu’au SFD.

## S01 · Inactivité du MAC et disponibilité à l’arbitre Ethernet

Les [cinq inductions](reports/s01-idle-20270101/prove.py) totalisent 130 assertions en incluant les invariants précédents. Les [neuf témoins et trois contrôles négatifs](reports/s01-idle-20270101/results.txt) passent sur les modules communs aux deux profils. Le canal à deux places et la traversée NET vers SYS relient la saturation de la file FCS à un refus récent du magasin. Le [moniteur TX](reports/s01-idle-20270101/busy.svh) vérifie la continuité d’occupation à partir du troisième front suivant la première lecture d’un train et la conservation des octets. Les [transitions Ethernet](reports/s01-idle-20270101/gaps.svh) et le [FCS](reports/s01-idle-20270101/fcs.svh) isolent les cycles sans émission malgré la disponibilité aval.

Le [calcul de composition](reports/s01-idle-20270101/README.md#fenêtres-consécutives) affecte chaque front TX inoccupé à une position NET distincte, sauf les 4 096 premiers fronts de la première fenêtre. Sous les hypothèses du rapport, une attente infinie exige au moins 836 cycles NET de manque à l’arbitre par fenêtre en moyenne à long terme. Le [lot suivant](reports/s01-source-20270101/README.md) resserre ce bilan en distinguant les cycles réellement utiles à la démonstration.

## S01 · Longueurs variables et réservations successives

Les [cinq inductions](reports/s01-mixed-20270101/prove.py) totalisent 105 assertions en comptant les invariants repris des lots précédents, 26 témoins et trois contrôles négatifs. Le [paquetiseur RX](reports/s01-mixed-20270101/pack.svh) et ses deux canaux rendent la fin en trois fronts si la FIFO reste disponible. Les producteurs d’écho [IPv4](reports/s01-tail-20270101/echo.svh) et [IPv6](reports/s01-mixed-20270101/ipv6.svh) avancent dès que la donnée et la place sont disponibles. La [cadence MAC](reports/s01-mixed-20270101/mixed.svh) couvre 64 à 1 518 octets et les quatre fins de mot. La nouvelle borne composée de 276,460 µs pour 645 retours suppose un préfixe commis disponible.

Le [routeur](reports/s01-mixed-20270101/rounds.svh) borne le coût des accords à 6 548 fronts TX par fenêtre sous le profil à quatre amonts IPv4. Le [bilan conditionnel](reports/s01-mixed-20270101/README.md#bilan-de-travail-sur-plusieurs-fenêtres) relie le nombre de fenêtres manquées à l’inactivité moyenne du MAC. Le [banc isolé](reports/s01-mixed-20270101/windows.py) programme les dates de fin pour tester des refus consécutifs. Leur faisabilité dans le top complet reste ouverte.

## S01 · Fin RX et cadence des trames ARP

Les [trois inductions](reports/s01-tail-20270101/prove.py) passent avec 59 assertions, dont les invariants de vidage réutilisés, six témoins et trois contrôles négatifs. Le [producteur IPv4](reports/s01-tail-20270101/echo.svh) conserve la fin et transfère chaque mot de corps dès que les deux côtés sont disponibles. La [réponse ICMPv6 locale](reports/s01-tail-20270101/quote.svh) fournit au plus 310 mots sans attendre de nouvelle donnée RX. Pour une suite de trames de 64 octets, la [preuve de cadence](reports/s01-tail-20270101/pace.svh) montre que le travail du MAC couvre les 20 fronts de confirmation. Le [plafond de 327,420 µs](reports/s01-tail-20270101/README.md) pour 778 retours résulte d'une composition locale. La présence continue des mots d'écho et le délai de prise NTP sont vérifiés en simulation sur le trafic mixte.

## S01 · Disponibilité du magasin et de la sortie FCS

Le [magasin TX](reports/s01-space-20270101/space.svh) et la [traversée NET vers SYS](reports/s01-space-20270101/bridge.svh) passent par induction à profondeur 2, avec 60 et 17 assertions, six témoins et deux contrôles négatifs. Ces comptes incluent les invariants repris de P02 et du lot 26. À pleine capacité, au moins 645 mots sont commis ou en cours de retour sous le contrat de longueur. La [borne de 316,900 µs](reports/s01-space-20270101/README.md) combine manuellement les preuves de publication, de vidage et de confirmation aux fréquences nominales. Le [rejeu des deux tops](reports/s01-space-20270101/cases.csv) vérifie séparément les lectures et retours. Le délai des producteurs en amont du FCS reste à borner.

## S01 · Réouvertures avec les producteurs du top

Le [rapport du top complet](reports/s01-top-20270101/README.md) distingue les 129 réouvertures reproduites en simulation avec pauses TX de la [récurrence conditionnelle prouvée au routeur](reports/s01-top-20270101/recurrence.svh). La [preuve du chemin NET](reports/s01-top-20270101/backlog.svh) ajoute neuf assertions aux 94 de P02. Sous refus continu après le premier front ouvert, au plus 31 fins FCS sont possibles avant la troisième ouverture sur le profil des amonts IPv4. En combinant le vidage du préfixe commis et les 20 places entre FCS et magasin, il reste au plus 51 entrées de suivi à cet instant sous horloges nominales. Le magasin peut toujours être plein en mots. Les [résultats](reports/s01-top-20270101/results.txt) ne constituent pas une preuve générale de progression.

## S01 · Délai de prise et confirmations TX

Les [preuves du 1er janvier](reports/s01-service-20270101/README.md) couvrent les réouvertures successives du routeur, avec 47 assertions et 17 témoins pour chacune des deux limites de concurrence. Les deux échéances conditionnelles sont atteintes sur le routeur isolé. Huit assertions supplémentaires sur le magasin et la reprise des 15 assertions du canal de confirmation établissent sa disponibilité avant la demande suivante aux fréquences nominales. Le [rejeu à mémoire pleine](reports/s01-service-20270101/phases.csv) complète ces preuves locales. Le [bilan des producteurs](reports/s01-source-20270101/README.md) complète ce lot.

## Catalogue critique P02 du profil scindé

Le [catalogue critique v1](reports/p02-catalog-20261231/README.md) relie les 854 déclarations Rust et les 50 cibles unitaires à la revue du profil retenu avec `floor39`. **P02 est clos sur ce profil. Les 26 obligations sont démontrées dans leur périmètre.** Le [rejeu ciblé](reports/p02-catalog-20261231/results.csv) inclut les limites arithmétiques, le passage d’ère, les sources éligibles, les sauts, le verrouillage et les alarmes. Les 17 assertions du client configuré et les 21 du serveur mixte passent. Les [quatre inductions de SRV05 et SRV06](reports/p02-cache-20261231/README.md) vérifient les deux voies du cache, les douze mots de réponse et les dates émises. Les 60 simulations couvrent les quatre combinaisons IPv4 et IPv6, en clair et signé. Les six erreurs injectées sont détectées. Les résultats unitaires à entrées libres restent à 48/50.

## Du corps Ethernet au dernier quartet MII

Les [preuves de composition du chemin TX](reports/p02-wire-20261231/README.md) vérifient les deux calculs CRC du Verilog généré, l’insertion du FCS, la lecture du cookie et les sorties MII. Les quatre bancs SBY totalisent 120 assertions et 21 témoins. Les 102 assertions du moniteur de fin passent aussi avec des horloges indépendantes pour les trames confirmées. La continuité jusqu’au dernier quartet suppose la poursuite des fronts TX sans reset. La coupure sur reset tardif et la reprise sont couvertes séparément.

## De la publication TX aux entrées NTP

Les [trois inductions sur le retour TX](reports/p02-retire-20261231/README.md) déchargent les hypothèses du banc de file. Les 45 assertions du magasin relient chaque départ à la trame publiée. Les 36 assertions de capture et de retrait vérifient le résultat au troisième front SYS suivant et les 140 bits de la confirmation en cas de succès. Les 15 assertions du retour NET vérifient le destinataire, la valeur et la reprise après reset commun. Les horloges peuvent s’arrêter indépendamment en service. Le [lot MII](reports/p02-wire-20261231/README.md) complète ces vérifications pour le SFD et le cookie.

## De la sortie UDP au MAC

Les [preuves et simulations du chemin IP et Ethernet](reports/p02-mac-20261231/README.md) ajoutent 87 assertions sur la FIFO, les arbitres et les émetteurs IP, puis 11 sur les 64 emplacements de confirmation sous contrat. Le rejeu multihorloge compare les octets et le FCS aux broches simulées, ainsi que les 140 bits de chaque confirmation. Une confirmation peut précéder la fin MII. La [roadmap P02](feature-roadmap.md#p02--preuves-formelles) distingue les garanties prouvées et les liaisons encore conditionnelles.

## Des producteurs NTP à la sortie UDP

La [preuve intégrée des longueurs](reports/p02-length-20261231/README.md) décharge l’hypothèse des collecteurs UDP sur le profil de `floor39`. Les émetteurs reçoivent exactement 12 ou 17 mots pleins par charge achevée et fournissent 14 ou 19 mots avec l’en-tête UDP. Les deux preuves locales de relecture des mémoires complètent l’induction sur les 109 propriétés du trajet commun. Le [lot suivant](reports/p02-mac-20261231/README.md) reprend les deux sorties UDP.

## Rejeu associé au placement `floor39`

La [campagne hors carte](reports/slices-20261231/tx-depth/density/qualification/README.md) retrouve 48 succès sur 50 cibles de `formal_gen`. Les deux témoins PDR ont été rejoués dans Yosys. Le routeur isolé admet une fin de trame sans crédit au pas 1, et le client isolé émet une demande de résolution avant l’échéance collective au pas 65. Les 38 assertions du routeur sous contrat passent. La vérification du chemin TX reste bornée à 13 pas. La [vérification intégrée P02](reports/p02-top-20261231/README.md) exclut les deux témoins sur les quatre profils scindés examinés. Les 94 assertions du chemin de contrôle TX et les 26 du client passent par induction. Le [critère P02](feature-roadmap.md#p02--preuves-formelles) est satisfait sur le profil numérique du catalogue v1. Le placement physique est évalué séparément sur les rapports Vivado.

## Accumulation de la gigue du filtre

Le [banc O02 du filtre](reports/slices-20261231/filter/README.md#équivalence-et-tests) compare les deux versions générées depuis Rust sur cinq profils. Les 16 valeurs du registre d’état sont vérifiées séparément sur chacun. Les 456 bits de sortie coïncident et la relation entre les accumulateurs se conserve à chaque front. Les 66 assertions du filtre et dix invariants auxiliaires passent par induction de profondeur trois. Les trois erreurs injectées sont observables aux interfaces. La variante reste dans le rapport en raison du coût global en slices.

## Files de données et confirmations TX

Le [banc O02 sur les files profondes](reports/slices-20261231/data-fifo/README.md#contrôles-fonctionnels) prouve par induction l’équivalence des émetteurs UDPv4 et UDPv6 avec lecture anticipée en BRAM, y compris les données hors émission. Les assertions de protocole passent sous les hypothèses initiales. Les quatre objectifs de couverture sont atteints et les quatre erreurs injectées sont détectées. Pour le suivi TX à deux horloges, la comparaison RTLIL sur trois profils ne relève que les trois attributs de mémoire. Les comparaisons cycle par cycle sur primitives après synthèse isolée complètent ces vérifications. Aucune preuve d’équivalence de la netlist routée complète n’est revendiquée.

## Stockage des métadonnées IPv6

Le [banc O02](reports/slices-20261231/memory/README.md#équivalence-et-régression) démontre par induction l’équivalence des quatre files de 352, 273, 300 et 284 bits en LUTRAM puis en BRAM avec le canal en registres. Les signaux de disponibilité, de validité et de données concordent à chaque cycle, reset et lecture à vide compris. Les 32 objectifs de couverture sont atteints et les quatre erreurs injectées sont rejetées. Les preuves de bout en bout des 33 files avec leurs codecs passent dans leurs domaines sur les profils clair, mixte et SFD. Les deux implémentations expérimentales sont écartées pour leur coût en slices.

## Occupation de la file open6m

Le [banc de profondeur O02](reports/slices-20261231/open6m/README.md) confirme que la file peut recevoir un deuxième descripteur pendant que sa tête attend. La propriété candidate « une entrée suffit » est donc rejetée. Le RTL à deux entrées est conservé. Cette vérification est distincte des deux échecs P02 ci-dessous.

## Rejeu O02 du 31 décembre 2026

Deux assertions du routeur et une du client échouent sur les modules isolés à entrées libres. Le [relevé O02](reports/slices-20261231/ports17/qualification/README.md) décrit les traces initiales. Le [rapport P02](reports/p02-top-20261231/README.md) traite leur réalisabilité dans le top. Pour `ntp_reply_route` et `ntp_client`, ce résultat remplace les verdicts historiques ci-dessous sur l’ensemble des assertions actuelles. Les deux modules sont communs aux variantes de stockage des ports UDP.

## Résultats du lot 26

Le [lot 26](reports/store-20261231/README.md) ajoute des inductions sur la traversée NET vers SYS et le magasin TX de 1 024 mots, sur trois étages Ethernet et sur les 33 canaux de métadonnées. Les producteurs des 32 canaux ordinaires respectent leurs domaines sous les hypothèses du rapport. Les deux versions du préfixe IPv6 donnent les mêmes sorties valides et les mêmes transitions du récepteur. Les contrôles locaux incluent aussi la longueur des extensions NTP sur les profils clair et mixte. L’induction sur le MAC et ses files borne leur service résiduel à 88 fronts TX dans le profil Ethernet. Les 35 témoins sont atteints et les 61 variantes incorrectes sont détectées. La preuve globale de `tx_path` reste bornée à 13 pas.

## Résultats du lot 25

Le [lot 25](reports/retry-20261231/README.md) ajoute l’induction sur le compteur de service TX, la conservation des mots dans les deux mémoires UDP et la progression jusqu’à leur sortie. ABC PDR établit la rotation et la propriété des trames sur quatre arbitres. Les bornes de collecte de 7 et 132 cycles NET sont vérifiées par SAT à partir de la prise du mot 40, avec la voie client accordée et le collecteur actif. Le contrôle du servo relie la panique au retrait de synchronisation dans son propre domaine. La [preuve des files à l’entrée](reports/retry-20261231/entry.py) relie les états du collecteur aux dix premiers mots. Les bornes de bout en bout et la publication du statut dans NET restent à établir.

## Résultats du lot 24

Le [lot 24](reports/offline-20261231/README.md) ajoute des preuves par induction du transport, du serveur en clair et de la cadence, ainsi que des vérifications de la discipline, des calculs et des métadonnées. ABC PDR vérifie onze assertions isolées du retour TX, la rotation et la sérialisation. La recherche globale sur `tx_path` reste bornée à 13 pas.

## Traversées et reprise du lot 23

Le [rapport de qualification](reports/local-20261231/README.md) couvre les FIFO d’événements et de crédits RX, la propagation des transitions TX vers NET et le transfert du pointeur de commit avec arrêt TX et perte du verrouillage. Le nouveau témoin part d’un pointeur non nul. Il détecte la levée anticipée du reset même si TX reste arrêté. La cohérence entre phase et SFD lors d’une capture sur des fronts SYS distincts reste à établir.

## Admission et service du 31 décembre 2026

Le [lot 22](reports/qualification-20261231/README.md) vérifie par SAT la décision du limiteur et par induction le compteur d’une case symbolique. Les lectures des autres cases restent libres. Pour le routeur, 47 assertions passent sur cinq configurations. La borne N × G + 1 cycles commence au premier front éligible et suppose une fin de trame dans les G cycles pour chaque engagement restant, une demande persistante et aucun reset. Elle s’arrête à la prise de la demande. Les 17 témoins de la petite configuration incluent une fin tardive hors contrat.

La [preuve des commandes](reports/qualification-20261231/commands.py) exclut tout saut de valeur absolue inférieure ou égale à 549 755 814 unités NTP après un front du servo et de la logique des secondes intercalaires. Elle ne couvre pas le transfert vers le domaine rapide.

## Prédiction de T3 du 31 décembre 2026

Le [lot 21](reports/t3-path-20261231/README.md#équivalence-et-contrôles-négatifs) combine une réduction SAT des entrées du circuit et une comparaison exhaustive des 1 572 832 classes avec la formule du lot 20. Le [contrat des fronts MII](reports/tx-latency-20261230/clock/README.md) passe de nouveau par induction avec huit assertions et six témoins atteints. Les cinq altérations du calcul et les sept mutations du contrat sont détectées. Ces vérifications numériques laissent ouverte la validation des traversées physiques.

## KoD du 30 décembre 2026

Le [banc de cadence du lot 20](reports/kod-policy-20261230/proof.py) vérifie le client sur deux pas SAT depuis des registres libres. Les [quatre propriétés du profil France](reports/kod-policy-20261230/proof.txt) portent sur le rejet des codes sans action, la mise à jour groupée après RATE, l’admission des départs et la date de référence. La règle de tour suppose au plus un prédécesseur dans le groupe. L’équivalence complète avec le modèle de cadence suppose l’exposant à jour. La borne minimale à l’admission est aussi vérifiée pendant la propagation de cet exposant. Le [profil à port fixe](reports/kod-policy-20261230/fixed.txt) vérifie en plus la priorité au premier indice ayant une sonde ouverte. Sept mutations communes et une spécifique au port fixe sont rejetées. Ces résultats ne bornent pas la sortie au PHY en présence d’un arrêt TX. Voir les [limites du lot 20](reports/kod-policy-20261230/README.md#temporisation-partagée).

Le [banc Yosys de R02](reports/kod-20261230/proof.py) vérifie séparément le client et le serveur entrelacé du RTL scindé généré. Les [deux vérifications SAT](reports/kod-20261230/proof.txt) passent. Les quatre mutations produisent chacune un contre-exemple.

- **Client.** Sur deux cycles, le [pilote SAT](reports/upstream-step-20261230/check.py#L106) vérifie une transition depuis un état libre, sans initialiser les mémoires. En phase de contrôle, un KoD de code commençant par `X` ne provoque ni attente de confirmation TX, ni écriture des indicateurs de sondage, ni mesure, ni perte. À la prise des métadonnées, le masque mémorisé couvre les emplacements actifs de même famille et de même adresse, hors emplacements déjà interdits. Lors d’un retrait `DENY` ou `RSTR`, la vérification suppose que l’emplacement courant appartient au masque. Si la sortie des pertes est bloquée, le masque, l’emplacement, les interdictions et la génération restent stables. Chaque transfert accepté retire exactement cet emplacement, efface entre autres son port et son dernier T3, puis désigne un autre membre du masque ou termine le retrait. Les mutations rétablissent le traitement d’un code `X`, limitent le masque à un seul emplacement ou interrompent prématurément le retrait.
- **Serveur.** Les sorties des registres sont libres. Le solveur vérifie deux implications combinatoires. À la décision de répondre `RATE`, le serveur conserve l’origine, termine T2 par `10` et écarte la réponse entrelacée. À la sélection de T3 pour un KoD, il termine T3 par `11` et interdit la sauvegarde dans l’historique. Dans les deux cas, les 62 bits hauts proviennent du registre d’origine. La mutation qui sélectionne T2 à la place de T3 échoue.

Ces vérifications locales ne démontrent ni le déblocage de la sortie des pertes, ni la validation du CMAC, ni la stabilité de l’origine entre la décision et l’émission. Les [simulations KoD](ntp-rfc-tests.md#kod-et-retrait-des-associations-du-30-décembre-2026) complètent la couverture sur ces séquences, les octets transmis, le filtre et la sélection. Le [rapport R02](reports/kod-20261230/README.md) détaille les conditions du rejeu.

## Confirmation entrelacée du 30 décembre 2026

Sur le profil compact, la [fin de trame](reports/xleave-20261230/tail/scope.md) passe par induction de profondeur deux avec 72 assertions, ou 76 si les mots restent disponibles pendant la trame. La continuité après succès suppose une horloge TX active, des longueurs valides et l’absence de reset. Les preuves PDR de [capture et de retour](reports/xleave-20261230/README.md#capture-et-abandon) couvrent respectivement 19 assertions et 15 assertions externes plus celle du pont. Les témoins atteignent les pas 58 et 67. La composition avec les RAM et la reprise sur reset commun sont exercées en simulation.

## Vieillissement des voisins du 30 décembre 2026

Les [preuves N02](reports/neighbor-20261230/proof/README.md) portent sur le diviseur et les quatre entrées de chaque cache. Les 45 assertions ARP et les 17 assertions NDP passent par induction sur les unités à 100 MHz. Sur les modules émis à 50 MHz, les six vérifications SAT passent, les 17 témoins sont atteints et les six mutations détectées. La reprise NTP complète se vérifie séparément sur le [banc MII](reports/neighbor-20261230/README.md).

## Dépendances entre amonts du 30 décembre 2026

Le [lot F02](reports/refid-20261230/README.md#preuves) établit par induction 75 assertions du filtre et 43 de la sélection, invariants auxiliaires compris. Les identifiants et le nombre d’amonts actifs sont constants. Le [contrôle indépendant des chemins](reports/refid-20261230/proof/README.md) sur les modules générés atteint huit témoins et détecte sept mutations. Une majorité biaisée sans boucle observable reste possible.

## Horloges MII et confirmations TX du 30 décembre 2026

La [preuve du reset](reports/cdc-20261230/formal/README.md) établit 22 assertions par PDR avec cinq horloges stoppables. La [preuve du pointeur de commit](reports/cdc-20261230/commit/README.md) vérifie onze assertions à deux horloges pendant le service sans reset. La [preuve des pointeurs et des données RX](reports/cdc-20261230/rx/README.md) ajoute 28 assertions sur la FIFO de 2 048 mots. Au total dix témoins sont atteints et neuf mutations détectées. Six égalités supplémentaires comparent les deux variantes du contrôleur de reset. Les [128 scénarios sur MII simulé](reports/cdc-20261230/README.md) complètent ces preuves au niveau trame.

## Comparaison du T3 classique au départ

Le [magasin v9](reports/tx-accuracy-20261230/queue/README.md) passe 73 assertions et 48 témoins. Les comparaisons couvrent les bornes inclusives de ±429 unités NTP et le passage d’ère. Le [bloc FCS](reports/tx-accuracy-20261230/fcs/README.md) passe huit assertions par induction sur deux instances. Seul un bit exclu par le masque des octets valides peut changer. Le [rejeu du retour d’annulation](reports/tx-accuracy-20261230/cross/README.md) vérifie le rafraîchissement de tête et le transfert vers le MAC en laissant le choix final du comparateur libre.

La [preuve locale du mode](reports/tx-accuracy-20261230/hold/README.md) combine le routeur et le canal générés avec une source de 12 ou 17 mots. Elle vérifie la stabilité du mode depuis le transfert de l’octet 40 jusqu’au dernier mot de FCS sous hypothèses de comptage et d’attribution des fins. Elle ne borne pas la durée d’attente.

Le lien entre le mode du serveur et le marqueur du dernier mot est vérifié sur [80 réponses simulées](reports/tx-accuracy-20261230/mode/README.md). L’association suppose que les réponses locales ont les longueurs prévues et qu’un abandon porte `err`. Il reste à établir ces contrats sur la chaîne complète.

## Détection des pauses brèves au lancement

Le [calcul de cadence](reports/tx-deadline-20261230/cadence/README.md) passe six assertions par induction avec la référence de tête et les fronts TX libres. La [preuve du magasin](reports/tx-deadline-20261230/queue/README.md) vérifie séparément le premier mot, la référence déposée à chaque validation, l’alignement avec le cookie, la décision de rejet et la quarantaine. Le banc intégré vérifie qu’un front SYS de lecture sur tête valide sépare la dernière écriture ou le retrait précédent de la prise du SFD.

Le [retour d’annulation](reports/tx-deadline-20261230/cross/README.md) est vérifié avec un résultat de comparaison libre et au moins trois échantillonnages SYS entre fronts TX. L’annulation au lancement atteint le MAC trois fronts TX plus tard et retire le cookie sans confirmation. La preuve porte sur la décision de coupure et son transfert. Les [essais complémentaires](reports/tx-deadline-20261230/interval/README.md) montrent pourquoi la précision de T3 reste à qualifier.

## Admission avant le calcul de T3

Le [routeur](reports/tx-admission-20261230/proof/README.md) passe 38 assertions par induction et atteint 14 témoins. Les [arbitres et le FCS](reports/tx-admission-20261230/credits/README.md), les [canaux et émetteurs IP et UDP](reports/tx-admission-20261230/flow/README.md) et la [fin du chemin Ethernet](reports/tx-admission-20261230/tails/README.md) établissent séparément les transferts. Les nombres incluent les spécialisations testées. La [composition des contrats](reports/tx-admission-20261230/balance/README.md) donne 27 engagements au plus. Elle emploie des récurrences transcrites manuellement et des hypothèses locales sur les producteurs.

Le masque continu est borné à 16 735 fronts NET. Une suite de fins et de nouveaux accords simultanés espacés de 16 384 fronts suffit à reporter le serveur dans le modèle isolé. Il reste à établir le service minimal de la chaîne sous charge. Les propriétés de la réservation du [onzième lot](reports/tx-latency-20261230/proof/README.md) décrivent la version antérieure au vidage.

## Expiration sous arrêt TX

Le [magasin TX](reports/tx-expiry-20261230/store/README.md) passe 64 assertions locales et les deux inductions de 99 et 103 assertions avec le MAC. Les 11 mutations sont détectées. Le retour de l’annulation suppose au moins trois fronts système entre deux fronts TX. Le compteur de reprise dure 400 cycles système. Il reste à borner le temps de calcul et d’attente avant le dernier mot Ethernet.

Les [32 assertions sur le MAC](reports/tx-expiry-20261230/mac/README.md) et les 20 objectifs de couverture passent contre les deux références. Les neuf mutations sont détectées. Le signal interne SFD reste nécessaire à la résolution de la trame supprimée. Le contrôle aux broches suit séparément `tx_en` et `txd`. La simulation ne qualifie pas la réaction du PHY à une troncature.

## Lancement du SFD TX

La [preuve du MAC scindé](reports/tx-launch-20261230/mac/README.md) comporte 31 assertions par PDR et 13 témoins. Le moniteur recompte les quartets sur les broches. Le signal anticipé déclenche la prise au front TX qui lance le seizième quartet, y compris si le front suivant tarde. Un reset à ce front annule le lancement. Les huit contrôles négatifs sont détectés. Le [moniteur du magasin](reports/tx-launch-20261230/store/README.md) vérifie séparément 26 assertions multihorloges. La capture a lieu au troisième front système suivant le lancement. Le passage analogique entre horloges reste à qualifier sur le placement final.

## Arbitrage et prédiction du départ

Le [banc du routeur et des quatre arbitres](reports/tx-latency-20261230/proof/README.md) valide 126 assertions par induction, 53 témoins et 29 contrôles négatifs. Avant l’ajout de la phase de vidage, le masque expirait en 352 cycles réseau au plus pour les durées émises par le client. Le [banc des fronts MII](reports/tx-latency-20261230/clock/README.md) démontre huit assertions, atteint six témoins et détecte sept mutations. Les 262 144 conversions testées donnent un écart numérique maximal de 60 unités NTP. Les délais de préparation de chaque flux et la traversée physique d'horloge restent à qualifier.

## Génération des pertes et interruption du servo

Le [lot D02](reports/discipline-20261230/README.md) vérifie par induction à profondeur cinq les 37 assertions du servo scindé et onze propriétés du banc. Le préavis reçu pendant le calcul masque toute consigne provisoire. La preuve PDR relie la commande de saut au préavis du cycle suivant. Un témoin atteint cette situation au troisième pas avec une sélection en attente. Deux vérifications SAT sans hypothèse sur l’état initial portent sur la conservation de la génération d’une perte et son retrait sans vieillissement si elle est devenue périmée. Ces preuves locales laissent ouverts les intervalles entre les délimiteurs MII et la lecture de l’heure.

## Mesures amont et catalogue des preuves du 30 décembre 2026

L’[inventaire P01](reports/proof-inventory-20261230/README.md) réconcilie les déclarations, les instances et les campagnes antérieures. Les 854 déclarations Rust se répartissent en 635 assertions, 48 hypothèses et 171 témoins. Sur le profil scindé à 1 024 clés synthétiques, 29 modules générés sur 102 changent depuis le lot quatre sauts, dont `arty_top` pour la séparation du reset du PHY.

Le [lot amont](reports/upstream-step-20261230/README.md) vérifie séparément les décisions du client, du filtre, de la sélection, du servo et de la publication sur les modules générés. Les cinq mutations réduisant les comparaisons à un bit sont détectées. Les preuves de canaux couvrent notamment les 380 bits de `Sample`, les 453 bits de `PeerStat` et les 509 bits de `Selected`.

Les [preuves par induction](reports/upstream-step-20261230/README.md#renforcement-de-linduction) passent à profondeur trois pour le filtre, le servo, ses seuils et le statut, à profondeur cinq pour la sélection avec les identifiants des quatre amonts constants. Les assertions portent sur l’implémentation de la règle de vote. La [boucle de références au démarrage](reports/selection-qualification-20261230/README.md) illustre la limite de la règle antérieure au correctif F02.

Le [contrôle symbolique du CRC Ethernet](reports/crc-word32-20261230/README.md) vérifie les sorties série et parallèle pour les quatre masques valides du banc `crc_word32`. Le délai dépassé du solveur en décembre reste consigné dans le rapport de migration. La preuve porte sur un mot, avant le complément final.

## Quatre sauts et épuisement du compteur du 30 décembre 2026

Le [banc de génération sur 16 bits](reports/four-step-20261230/README.md#preuves-locales) vérifie 27 assertions. Z3 démontre par induction les huit propriétés du [compteur](reports/four-step-20261230/epoch_counter.sv), dont l’absence de réutilisation d’une génération valide après un saut, sans borne de rétention avant reset. ABC PDR démontre les 19 autres propriétés sur la FIFO RX, le statut et le serveur. Les 23 témoins sont atteints et les [sept mutations](reports/four-step-20261230/epoch_mutations.sh) sont détectées. Trois témoins aux limites libèrent la valeur initiale du compteur. Les preuves conservent son initialisation réelle.

Les 32 codecs de métadonnées sont vérifiés avec les 16 bits de génération libres. Les preuves sont locales. Le trajet complet, le reset simultané et les cinq sorties de `arty_reset.v` sont testés en simulation. La provenance des échantillons amont en transit et la reprise après arrêt des horloges MII restent à qualifier.

## Double saut avant les métadonnées du 30 décembre 2026

Le [banc à deux bits](reports/double-step-20261230/README.md) couvre le compteur, la capture et la FIFO RX, le statut et le serveur. Les 22 assertions locales passent par ABC PDR et les 15 témoins sont atteints par Z3. Le [moniteur serveur](reports/double-step-20261230/epoch_monitor.sv) interdit la réponse à une demande périmée dès la décision. Les [quatre mutations](reports/double-step-20261230/epoch_mutations.sh) déclenchent les échecs attendus. La vérification des 32 codecs utilise deux bits libres de génération.

La preuve de cette version commence à l’acceptation d’une sélection. La durée d’attente avant la prise des métadonnées restait une limite de ce compteur à deux bits.

## Premier correctif T2/T3 du 30 décembre 2026, génération sur un bit

Le [moniteur indépendant](reports/clock-step-20261230/epoch_monitor.sv) suit les transferts de métadonnées et de mots dans une copie du serveur scindé généré. ABC PDR démontre huit assertions, notamment l’annulation au dernier mot et l’exclusion du cache en alarme. Le [périmètre de la preuve](reports/clock-step-20261230/README.md) précise les décisions de données laissées libres. Les essais MII vérifient ensuite le retour arrière dans la file et le contenu des trames effectivement émises.

Le bit d’époque est inclus dans la preuve des 32 codecs de métadonnées. L’équivalence des 32 largeurs de canaux a été rejouée par induction, ainsi que la preuve des files fusionnées et du pont de confirmation TX. Son témoin de trois transactions est atteint au pas 59.

## Publication du vote LI du 30 décembre 2026

Le [lot local](reports/roadmap-20261230/README.md) vérifie `SyncState` et la variante avec époque extraite du profil scindé. Les 30 assertions passent par induction à profondeur 5 et les cinq témoins sont atteints pour chaque variante. Le témoin du retrait avant publication apparaît au pas 19. La propriété vérifie le vote associé à la sélection en utilisant la fenêtre calculée par le bloc. L’exactitude des dates est testée séparément. Les bilans antérieurs ci-dessous décrivent leurs versions respectives.

## Confirmations TX, files Arty et anneau SFD du 30 décembre 2026

Sur `73712ac`, le [rejeu local](reports/audit-20261230/README.md) confirme l’équivalence de 31 largeurs de canal par induction, celle de la file fusionnée sur deux bits indépendants par PDR et l’ordre des transactions de confirmation TX avec données arbitraires de 140 bits. Le témoin de trois transactions atteint le pas 59. Le consommateur peut bloquer indéfiniment, donc ces propriétés de sûreté n’imposent aucun délai maximal.

Le [nouveau banc](reports/audit-20261230/ring.v) vérifie le récepteur `arty_debug_sfd_ring` par induction sous hypothèse de maintien du mot pendant trois fronts destination. Il contrôle le reset, les deux compteurs modulo 2³² et les 16 emplacements, avec un témoin au pas 13. La preuve porte sur la logique échantillonnée. Elle suppose la cadence du producteur et ne couvre ni la métastabilité ni le débit de lecture de l’UART.

## Sélection, servo et redémarrage du filtre

Le [banc Yosys de la sélection](../tools/formal/selected_stages.sh)
extrait les modules du Verilog à horloges séparées. Il vérifie par
induction que le registre de 494 bits se comporte comme une file à une
place. Les écritures, lectures et resets sont libres, y compris pendant
un blocage prolongé ou un remplacement du mot pendant sa lecture.
Une variante qui écrase le registre pendant un blocage échoue.

La réduction de profondeur repose sur les propriétés suivantes des
producteurs et lecteurs actuels à 25 MHz.

- Un résultat accepté ou un reset ramène la sélection au repos au cycle
  suivant. Elle y reste sans nouvelle statistique. Une fois la statistique
  présentée, aucun résultat ne peut être émis des cycles 0 à 166 inclus.
  Deux émissions sont donc espacées d’au moins 168 cycles.
- Le servo accepte toute donnée présentée au repos. Il revient au repos
  au plus tard 61 cycles après la lecture, même si le poll est hors plage.
  L’autre lecteur, `SyncState`, accepte toute donnée valide.

Ces vérifications portent sur les séquenceurs réels avec des décisions
arithmétiques rendues libres. Les compteurs et transitions d’état sont
conservés. Un reset vide les files et redémarre les deux séquenceurs.
La [comparaison Icarus](../tools/mixed/check_selected.sh) vérifie cycle
par cycle le chemin complet, du filtre aux sorties de discipline, avec
une et deux places. Elle inclut une interruption par reset à chacun
des deux étages. Une file à une place peut bloquer son producteur plus
tôt qu’une file à deux places si un futur lecteur ralentit.

Le [banc du filtre](../tools/formal/filter_restart.sh) vérifie sur une
transition que le reset efface les quatre bits de validité et que le
premier événement d’un amont remplace son historique de joignabilité
et invalide son ancien résultat. La RAM initiale, les entrées et la
décision de détection de boucle sont libres. Si le premier événement
est une absence de réponse, les métadonnées et la génération publiée
repassent à zéro. Neutraliser la détection du premier événement produit
un contre-exemple. Le [test Rust](../rtl/tests/clock_filter.rs) compare
le redémarrage à chaud au démarrage à froid sur les quatre amonts.

## Métadonnées IPv6 et NTP

La [preuve complémentaire R02](reports/r02-20270101/voisinage/etat/README.md) couvre les trois bits de classification du préfixe et le sélecteur multiplexé du descripteur `i6m` pour les deux destinations multicast.

Le [banc Yosys](../tools/formal/arty_metadata.py) vérifie les 32 paires
d’encodage et de décodage extraites du Verilog généré. Il construit les
mots admis dans l’ordre des champs d’origine, indépendamment des règles
du générateur. Les adresses locales viennent du module de configuration.
Les adresses distantes, les ports variables, les horodatages et les
données à citer dans les erreurs ICMPv6 restent libres. La preuve accepte
toutes les longueurs sur 16 bits avant validation UDP et toutes les valeurs
sur 11 bits pour le corps reçu après validation.

Les canaux n4m, n6m, c4m, c6m et cm conservent les deux ports UDP
sur 16 bits chacun. Le banc les fait varier indépendamment.
Les [résultats sur 17 bits](reports/slices-20261231/ports17/README.md)
sont archivés depuis le retrait de cette variante.

Pour chaque canal, le mot décodé doit égaler le mot émis quand la sortie
est valide et zéro quand elle est vide. En remplaçant le bit 185 de
`n6m_tx_data` par le bit 184 sur une copie du profil français, Yosys
trouve un contre-exemple. Cette preuve suppose les contraintes des
producteurs. La simulation vérifie ces contraintes à chaque écriture
acceptée avec `CHECK_METADATA`. La preuve séquentielle du stockage et
des blocages est décrite ci-dessous.

## Canaux Arty à deux entrées

Le [banc Yosys](../tools/formal/arty_channel.sh) extrait le canal du
Verilog de la carte et relève les largeurs de toutes ses instances.
Pour chacune, il compare par induction le canal optimisé à la
[référence TxHDL](../rtl/hdl/tests/txhdl_channel_ref.v) que le générateur
vérifie avant substitution. Les entrées `rst`, `tx_valid`, `rx_ready`
et `tx_data` sont libres à chaque cycle. La preuve vérifie ensemble
les conditions suivantes.

- Les deux canaux présentent les mêmes signaux `tx_ready` et `rx_valid`.
- Les données de sortie sont identiques, y compris à vide et après reset.
- Lorsque la file est pleine, le premier mot est valide et le deuxième
  mot est identique dans les deux réalisations. Cet invariant permet
  de couvrir un blocage de durée arbitraire.

Sur le profil français avec serveur CMAC, les 37 largeurs de 1 à 529 bits
des files à deux places passent avec Yosys 0.71+243. La largeur de 494 bits
relève désormais de la preuve des files à une place ci-dessus.
Sur une copie modifiée pour oublier le second
mot lors d’une lecture à file pleine, Yosys trouve un contre-exemple dès
la largeur de 1 bit.

Le [banc MII](../tools/mixed/check_arty_channels.py) compare le cycle
et la valeur de chaque demi-octet transmis par les quatre réalisations.
Le scénario mixte exige une écriture dans chacune des 22 files. Il
vérifie six réponses NTP avec et sans AES-CMAC en IPv4 et IPv6, dont
deux sur l’adresse locale au lien. Il vérifie aussi la découverte des
voisins, deux échos et la citation d’un datagramme UDP avec fragment
atomique. Une adresse voisine et deux longueurs incohérentes ne doivent
déclencher aucune réponse.

Après cette séquence, le banc avance le temps vu par le client pour
déclencher ses interrogations sans simuler les pauses entre amonts.
Les horloges MII continuent de tourner. Le profil de test interroge un
amont IPv4 et un IPv6 depuis le port 123 et reçoit deux réponses périmées.
Le profil français utilise des ports éphémères. Les commandes sont dans
le [guide utilisateur](user-guide.md).

## Checksum IPv4 et cookie TX, 18 décembre 2026

Les deux preuves suivantes passent avec Yosys 0.71+243. Le second
test utilise le Verilog du profil natif 32 bits à horloges séparées.

```sh
cargo build --release -p ntp_fpga --bin formal_gen
target/release/formal_gen csum16_equiv > out/csum16_equiv.v
yosys -p 'read_verilog -formal out/csum16_equiv.v; prep -top csum16_equiv; async2sync; chformal -lower; sat -seq 2 -set rst 0 -prove-asserts -verify -show-inputs'
bash tools/formal/tx_cookie.sh out/opt-ip-cookie/rtl/arty_top.v
```

- **Checksum de réception.** Les deux entrées libres de 16 bits forment
  les 32 bits de l’accumulateur. Le verdict par comparaison est équivalent
  à deux replis des retenues suivis de la comparaison à `0xffff`, y
  compris pour `0x00000000` et `0xffffffff`. Cette propriété couvre
  l’arithmétique. Les tests de trames vérifient les mots qui entrent dans
  la somme et la sélection du résultat avec et sans options IPv4.
- **Cookie TX.** Le [banc d’induction](../tools/formal/tx_cookie.sh)
  compare les trois champs de 16, 32 et 16 bits à un registre à décalage
  qui ne change que sur les mots acceptés. À chaque position, la preuve
  porte sur les champs déjà reçus, puis sur les 64 bits publiés lors de
  la validation d’une trame NTP. Les quatre pointeurs sont libres afin
  de couvrir les blocages et le retour à zéro des deux files. Le banc
  vérifie aussi l’équivalence entre le test des bits de tour et la
  soustraction des pointeurs. La traversée d’horloge et l’ordre des
  confirmations sur le fil sont testés en simulation.

Deux modifications volontaires sur des copies du Verilog ont donné
un contre-exemple chacune. La première change la constante du cas
`0xffffffff`. La seconde capture le mauvais demi-mot au début du cookie.

## Dispersion et sondage du client, 18 décembre 2026

Le [banc Yosys](../tools/formal/filter_client.sh) isole deux calculs du
Verilog à horloges séparées. La commande suivante vérifie les deux
propriétés avec le solveur SAT de Yosys.

```sh
bash tools/formal/filter_client.sh out/opt-diagnostics/rtl/arty_top.v
```

- Le filtre code la dispersion d’entrée sur 37 bits. Le banc relie cette
  valeur à l’entrée du calcul de vieillissement, en contournant la mémoire.
  Pour toute dispersion sur 64 bits et tout accumulateur d’âge sur 80 bits,
  le résultat et l’éligibilité sont identiques à ceux d’une addition sur
  65 bits avec saturation à 16 secondes. Le retrait du bit de dépassement
  dans une copie de contrôle fait échouer la preuve.
- Pour chaque amont, le masque de sondage régulier correspond au plus grand
  des deux exposants du cycle précédent, celui du sondage borné à 4…17 et
  celui du recul après un KoD `RATE`. Les quatre valeurs de recul, le
  sondage et l’index de lecture sont libres. La preuve porte sur deux cycles
  hors reset. L’inversion de deux entrées est détectée.

Les deux vérifications réussissent sur le RTL `4140993`. La simulation
couvre en complément l’adressage des huit échantillons par amont, les
transitions du planificateur et les échanges réseau.

## Sélection des quatre amonts, 18 décembre 2026

La preuve ciblée [selection_metadata.sh](../tools/formal/selection_metadata.sh)
réussit par induction temporelle dans Yosys. Elle compare, pour chaque
amont mis à jour depuis le dernier reset, les 288 bits des six champs en
mémoire aux valeurs reçues sur le port d’entrée. Elle vérifie l’adresse
du candidat pendant le calcul, celle du gagnant à l’émission et les
données correspondantes, y compris si la sortie attend. La substitution
du délai racine au RefID à l’écriture dans une copie de contrôle produit
un contre-exemple dès le deuxième cycle.

```sh
cargo build --release -p ntp_fpga --bin formal_gen
bash tools/formal/selection_metadata.sh target/release/formal_gen
```

Cette preuve porte sur le stockage et la lecture. La recherche bornée
sur les 35 assertions du bloc complet à 20 cycles a dépassé 160 secondes
sans conclure. Les propriétés arithmétiques et la borne de 545 cycles
restent couvertes en simulation pour cette révision.

## Suivi par module

Les lignes `ipv6_rx`, `icmpv6` et `nbr_cache` décrivent les preuves historiques sur ces versions des blocs. Pour les destinations multicast, le cas `S=0` et le délai du cache du profil scindé, voir [R02](#r02--voisinage-ipv6-au-1er-janvier-2027). La ligne `servo` décrit le modèle historique limité au saut d’acquisition. Le [servo D1](reports/r02-20270101/discipline/integration/epochs/README.md) peut aussi sauter en service après confirmation.

Légende : **Auteur** = propriétés écrites par l'auteur du RTL (avant la décision « Partage des rôles », voir `docs/formal.md`) ; **Revu** = relues et complétées par l'orchestrateur à partir du catalogue/RFC ; ✅ prouvé (k-induction non bornée) ; 🔶 partiel (voir note).

| Module | Propriétés | Revue | Preuve | Notes |
|---|---|---|---|---|
| `crc32::crc32_step` | orchestrateur (F1.1) | indépendant | ✅ `crc_equiv` | équivalence avec la matrice GF(2) calculée en Python, 2^40 entrées ; mutation détectée |
| `crc32::FrameCrc` | auteur | à faire | ✅ | init après `last` |
| `fcs_check` | auteur + orchestrateur | **Revu** | ✅ | ajout d'un témoin de position symbolique `pick` : l'octet sorti à la position p est l'octet entré à la position p, pour tout p ; mutation « un bit changé sur le 8e octet » détectée (l'ancienne propriété ne contraignait que le premier octet) |
| `mii_rx` | auteur | à faire | ✅ | troncature à 1518 octets : simulation seule |
| `mii_tx` | auteur | à faire | ✅ | mutation détectée seulement en `bmc` ; troncature : simulation seule |
| `eth_rx` | auteur | à faire | ✅ | hypothèse `local_mac` unicast (garant T4.1) |
| `eth_tx` | auteur | à faire | ✅ | 3 couvertures profondes : simulation seule |
| `tx_arb` | auteur | à faire | ✅ | borne de non-famine prouvée |
| `tx_path` | auteur | à faire | 🔶 | une seule horloge dans le prouveur ; rapports d'horloges, bornes de timestamp : simulation seule |
| `rx_path` | auteur | à faire | 🔶 | idem ; `rx_egress` prouvé à profondeur 8 |
| `csum` | auteur | à faire | ✅ | référence de repli à deux étages, pas une congruence mod 0xFFFF |
| `phy_init` | auteur | à faire | ✅ | instance raccourcie, mêmes logique ; 4 couvertures : simulation seule |
| `clock::DisciplinedClock` | auteur | à faire | ✅ | accumulateur 96 bits complet |
| `arp` | auteur + orchestrateur | **Revu** | ✅ | refonte sécurité (F5/F6) : apprentissage uniquement depuis la réponse à notre propre résolution, prouvé (`learn` ⇒ résolution en cours, `op` = 2, `spa` = adresse résolue, trame sans erreur, MAC source ni de groupe ni nul). **Défaut trouvé par la preuve** : une réponse sollicitée avec MAC source nul était apprise ; corrigé (`sha != 0`) et couvert par le test `solicited_reply_with_null_or_group_mac_is_not_learned` (échoue sans la correction) |
| `selection` | orchestrateur | **Revu** | 🔶 | 8 itérations de renforcement d'induction (chaque contre-exemple = un état inatteignable à exclure). Prouvé : pair utilisable ⇒ strate 1..15 et leap ≠ 3 ; éligible ⇒ utilisable et distance racine < MAXDIST ; sélection valide ⇒ `ever` ; survivant éligible ; le clustering ne tourne qu'avec 4 survivants et en laisse au moins 3 ; recherche du pair système (meilleur trouvé = survivant, tout survivant examiné a positionné `bv`) ; pair système survivant, éligible, de distance racine < MAXDIST. Mutation « `keep` sans `sv_o` » détectée par « le pair système est un survivant ». **Hypothèse non prouvée** (moniteur `m_ne`) : l'intersection laisse au moins un survivant (raisonnement sur les rangs de Marzullo ; vérifié par simulation et par les vecteurs dorés seulement). Non prouvés : exactitude arithmétique (offset, jitter), majorité de démarrage F4 (comptage des truechimers), liveness (≤ 545 cycles) : simulation |
| `icmp_echo` | orchestrateur | **Revu** | ✅ | une seule réponse par requête acceptée, aucun octet hors réponse, type et code 0, exactement un `last`, message non-echo sans réponse ; mutation (code attendu 1) détectée, 5 couvertures atteintes. Non prouvé : la correction arithmétique du checksum incrémental (simulation + modèle doré) |
| `ipv4_rx` | orchestrateur | **Revu** | ✅ | le verdict est reformulé à partir des octets bruts (moniteurs `m_b0`, `m_b6`, `m_b7`, `m_mc`), indépendamment de `ok`/`accept` : version/IHL, pas de groupe (I0, E1), pas de fragment, TTL ≠ 0, longueur > 20, destination = `local_ip`, source unicast (0/8, 127/8, 224/4, 240/4, soi-même) ; protocole 1 → ICMP, 17 → UDP ; méta avant tout octet ; paquet terminé avec la trame ; un paquet sans erreur porte exactement longueur totale − 20 octets. 3 mutations (127/8, source ≠ `local_ip`, `tl > 19`) détectées. Hypothèses : trame ≤ 1518 octets, `local_ip` constante (configuration). Non prouvé : le checksum d'en-tête (`csum`) |
| `udp4_rx` | orchestrateur | **Revu** | ✅ | transmis seulement vers le port 123 avec longueur UDP = longueur IP > 8 (U2) ; un datagramme qui finit dans l'en-tête n'émet rien ; un datagramme abandonné n'émet rien ; un datagramme sans `err` porte exactement longueur UDP − 8 octets ; `err` seulement avec `last` ; méta avant le premier octet. 3 mutations (`> 7`, `end_len` décalé, `err` sans écart de longueur) détectées. Non prouvé : le checksum UDP (pseudo-en-tête) |
| `ntp_demux` | orchestrateur | **Revu** | ✅ | mode 4 → paire client, tout autre mode → paire serveur, décidé sur le premier octet ; méta avant tout octet ; un datagramme n'est décidé qu'entre deux datagrammes ; octets transmis seulement dans un datagramme. Mutation (masque de mode) détectée. Hypothèse (protocole des canaux) : une transaction offerte n'est ni retirée ni modifiée avant d'être prise. Non prouvé : transparence des octets (structurelle, vérifiée par les tests) |
| `ntp_server` | orchestrateur | **Revu** | ✅ | prouvé par k-induction à profondeur 3 (une profondeur de 20 ne terminait pas en 25 min : la mémoire de 4096 mots du limiteur et le produit série la rendent très lente). Réponse uniquement pour une requête valide (≥ 48 octets, sans `err`, port source non réservé, mode 3, VN 3 ou 4, reformulés depuis l'octet brut) ; image de la réponse (mode 4, VN de la requête, LI/strate 0/1..15/16 selon la synchro, KoD `RATE` : LI 3, strate 0, pas de référence, Receive = Transmit = Origin, Origin = Transmit de la requête, Poll recopié, Receive = estampille matérielle) ; séquencement (une requête à la fois, méta puis exactement 48 octets, `last` sur le 48e) ; les 48 octets émis sont exactement l'image (octets 0..39, registres à décalage vérifiés octet par octet) puis T3 (octets 40..47) ; T3 ≥ T2 (horloge ou estampille de réception), KoD : T3 = Origin. 8 mutations détectées (écrêtage de T3, strate du KoD, version, LI, VN 2 accepté, décalage, Receive, position de l'octet 40). Les `check!` sont aussi actifs en simulation (tests ntp_server, top, robustesse). **Non prouvé** : la sémantique du limiteur (au plus `limit` réponses par fenêtre et par seau : mémoire et hash, simulation + ntpperf) ; la distribution des fuites ; les couvertures profondes (une réponse complète demande ~100 cycles, au-delà de la profondeur de cover) |
| `ipv6_rx` | orchestrateur | **Revu** | ✅ | miroir d'`ipv4_rx`, verdict reformulé depuis les octets bruts (moniteurs `m_b0`, `m_s8`) et les fils de configuration : version 6, source Ethernet non de groupe, longueur de charge ≠ 0, hop limit ≠ 0, source non multicast, prochain en-tête 58 → ICMPv6 / 17 → UDP, destination = nos adresses unicast sur notre MAC unicast ou groupe sollicité avec le MAC `33:33:ff:…` correspondant (ICMPv6 seulement), UDP jamais vers le groupe sollicité, source UDP ni `::`, ni `::1`, ni IPv4-mappée, ni nos adresses (G9) ; méta avant tout octet ; un paquet sans erreur porte exactement la longueur de charge. 4 mutations (G9, UDP vers groupe sollicité, hop 0, source multicast) détectées ; 5 couvertures atteintes (profondeur 70). Hypothèse : les fils de configuration sont constants. Pas de rejet des en-têtes d'extension à prouver au-delà de G2 (tout prochain en-tête ≠ 58/17 est abandonné) |
| `udp6_rx` | orchestrateur | **Revu** | ✅ | mêmes propriétés qu'`udp4_rx` (port 123, longueur UDP = longueur IP > 8, un datagramme sans `err` porte exactement longueur − 8 octets, rien d'émis pour un datagramme abandonné ou coupé dans l'en-tête, méta avant tout octet) et en plus : un checksum UDP nul n'est jamais transmis en IPv6 (RFC 8200 §8.1). 4 mutations (`> 7`, checksum nul toléré, `err` sans écart de longueur, port) détectées, couvertures atteintes. Non prouvé : le checksum avec pseudo-en-tête 128 bits |
| `nbr_cache` | orchestrateur | **Revu** | ✅ | aucune adresse en double dans le cache (6 paires) ; une entrée dont l'adresse vient d'être apprise porte le MAC appris ; un succès rend ce MAC, un échec rend 0, un cache vide ne répond jamais « trouvé » ; après un `flush` toutes les entrées sont invalides et le pointeur à 0, même avec un `learn` dans le même cycle. 3 mutations (doublon, `flush` incomplet, MAC par défaut) détectées, 5 couvertures atteintes. Non prouvé : l'ordre d'éviction (tourniquet) : simulation |
| `icmpv6` | orchestrateur | **Revu** | 🔶 | prouvé (profondeur 8) : écho (type 129, code 0, une seule réponse par requête acceptée, pas d'écho vers un groupe multicast) ; séquencement (une requête suivie d'exactement une trame, 32 octets exactement pour un NA/NS généré, `last` sur le 32e, jamais d'`err` sur une trame générée) ; NA seulement pour un NS de hop limit 255, ≥ 24 octets, checksum bon, cible une de nos adresses non multicast (M1, M2) ; jamais de sollicitation vers nos propres adresses (N3) ; **apprentissage F5 : un voisin n'est appris que depuis un NA bien formé, hop limit 255, S = 1, source = cible, cible = adresse en cours de résolution**. 5 mutations (hop limit du NS, drapeau S, source = cible, sollicitation de soi-même, type d'écho) détectées. **Constat** : les comparaisons `rsv_r` et `src_tgt_r` sont enregistrées un cycle avant leur emploi : si le délai de la sollicitation expire exactement dans ce cycle, le NA est appris un cycle après l'expiration (le NA avait été reçu avant l'expiration ; sans conséquence, documenté dans la propriété). Non prouvé : l'exactitude des checksums (pseudo-en-tête, simulation + modèle doré), le comptage des options NDP, les adresses de destination du NA (DAD : ff02::1), les couvertures profondes (hors portée du solveur, exercées par les tests de simulation où les `check!` sont actifs) |
| `ip_arb4`, `ip_arb6`, `udp_arb4`, `udp_arb6`, `meta_arb` | orchestrateur | **Revu** | ✅ | cinq arbitres à deux entrées de même structure (tourniquet par paquet) : une source n'est accordée qu'entre deux paquets, un seul octet-flux par cycle et seulement de la source accordée, jamais d'octet hors paquet, le paquet finit sur le `last` de la source accordée, à égalité la source non servie en dernier gagne, une source seule gagne. 3 mutations (octroi en cours de paquet, tourniquet inversé, octet sans offre) détectées, couvertures atteintes. Non prouvé : la non-famine (bornée en simulation ; `tx_arb` la prouve pour 3 sources) |
| `udp4_tx`, `udp6_tx` | orchestrateur | **Revu** | ✅ | rien n'est émis avant la fin de la charge (la requête IP n'est envoyée qu'après le dernier octet) ; requête puis exactement une trame de 8 + n octets, `last` sur le (8 + n)-ième ; au plus 128 octets de charge tamponnés, au moins 1 ; un datagramme sans abandon a la longueur annoncée par la requête, sinon (longueur différente, dépassement de 128, `err` en amont) il se termine par `last & err`. 2 mutations par unité (`last` décalé, abandon sans écart de longueur), plus le seuil de 128 pour `udp4_tx`, détectées ; couvertures atteintes sauf le dépassement de 128 octets (hors portée du solveur). Non prouvé : le checksum UDP (pseudo-en-tête), le contenu du tampon, la copie de `tot` dans `len` de la requête IP (vérifiée par les tests) |
| `ipv4_tx` | orchestrateur | **Revu** | ✅ | prouvé à profondeur 3 en quelques secondes (les tentatives précédentes à grande profondeur ne terminaient pas). Flux : une requête n'est prise qu'entre deux paquets, `hdr` puis 20 octets d'en-tête puis la charge, un paquet sans `err` porte exactement la longueur annoncée, la longueur annoncée termine le paquet, une requête invalide (longueur 0 ou > 65515) se termine par `last & err` dès l'en-tête, `err` seulement avec `last`. En-tête : les 20 octets émis sont exactement l'image construite à la requête (registres à décalage vérifiés octet par octet) : version 4 / IHL 5, DSCP 0, longueur totale = 20 + longueur, identification 0, DF, TTL 64, protocole, source = `local_ip`, destination, checksum (dont la valeur est prouvée à part par `ipv4_hdr_equiv`). 5 mutations (DF, octet décalé, destination ↔ source, longueur, `err`) détectées, couvertures atteintes |
| `ipv6_tx` | orchestrateur | **Revu** | ✅ | même méthode qu'`ipv4_tx` (profondeur 3, 45 s) : flux (en-tête de 40 octets, longueur annoncée exacte, requête invalide — longueur 0 ou > 1460 — abandonnée dès l'en-tête avec `last & err`, `err` seulement avec `last`) et en-tête : les 40 octets émis sont exactement l'image construite à la requête (trois registres à décalage vérifiés octet par octet) : version 6, classe et étiquette de flux 0, longueur de charge, prochain en-tête, hop limit, adresse source, adresse destination. 5 mutations (version, chaînage des registres, source ↔ destination, seuil de 1460, `err`) détectées, couvertures atteintes |
| `ntp_reply_route` | orchestrateur | à revoir | 🔶 | contrôles de poignée de main seulement (routage entre deux réponses, octets seulement dans une réponse, attente de place du canal de la famille) ; le routage par famille est structurel et reste couvert par les tests `top` |
| `ntp_client` | orchestrateur | **Revu** | 🔶 | prouvé à profondeur 3 en 2 s. **Anti-usurpation (F3)** : une réponse n'est utilisée que si elle est de mode 4, VN 3 ou 4, qu'il existe une requête en cours (`out`) et que son Origin est le nonce envoyé (comparaison recalculée dans `CHK`, la comparaison enregistrée `oke` étant encore valable), de strate 1..15 et sans alarme LI 3 ; une seconde réponse à la même requête n'est pas authentique ; un `Sample` n'est construit qu'à partir d'une réponse authentique et utilisable ; **KoD (F9)** : le repli RATE n'est appliqué que pour une réponse authentique de strate 0 portant « RATE », une mort de slot que pour « DENY » ou « RSTR » ; jamais de KoD en attente hors des états réponse et MISS. 5 mutations (`oke` retiré, strate ≥ 16 acceptée, mode 3 accepté, authenticité sans requête en cours, RATE sans code) détectées. **Non prouvé** : l'ordonnanceur (échelonnement, iburst, échéance), l'arithmétique (offset, délai, dispersion), l'exactitude du nonce (entropie), le contenu de la requête émise (champs, 48 octets), les couvertures (hors portée du solveur ; exercées par les tests de simulation où les `check!` sont actifs : 28 + 15 + 8 tests) |

| `clock_filter` | orchestrateur | **Revu** | 🔶 | prouvé par k-induction à profondeur 3 (45 à 90 s ; profondeur 2 : jusqu'à 3 min). Événements : un seul à la fois, jamais échantillon et `miss` ensemble, un `PeerStat` par événement pour le pair de l'événement ; `reach` décale d'un bit (échantillon : 1, `miss` : 0) ; l'échantillon pris est l'étage d'âge 0 ; métadonnées et `tnow` = ceux de l'échantillon. Passe de vieillissement : un étage utilisable a son bit `reach` et une dispersion vieillie < MAXDISP. **Tri (RFC 5905 §10)** : la recherche de chaque rang retient le délai minimal des candidats, le plus récent à égalité ; le rang 0 (offset, délai, t4) est un étage utilisable de délai minimal ; le `PeerStat` qui suit une mise à jour acceptée porte ce délai minimal, relu directement dans la mémoire des étages. Au plus 8 rangs, `mcnt` = nombre d'étages classés ≤ 8 ; somme de dispersion ≤ MAXDISP (1 − 2^−r), donc dispersion publiée < MAXDISP ; jitter 0 avec un seul étage ; t4 accepté strictement plus récent que le précédent (A.5.2) ; sans mise à jour acceptée le résultat reste inchangé, tous champs ensemble ; `valid` ⇒ résultat, `reach` ≠ 0, strate 1..15, LI ≠ 3 ; échantillon d'un pair inutilisable ou `miss` qui vide `reach` ⇒ `valid` = 0. Cadre : un étage n'est écrit qu'à la prise d'un échantillon (emplacement avant la tête de son pair), tête/`reach` qu'à un événement du pair, `tnow`/métadonnées qu'à un échantillon du pair, résultat qu'à une mise à jour acceptée du pair. **Méthode** : les propriétés de tri et de cadre portent sur un âge / une adresse témoin (`m_w`, `m_wa` : compteurs des cycles d'inactivité, figés pendant un traitement ; l'unité inactive ne change rien d'autre et l'environnement peut attendre : tout état atteignable l'est avec chaque valeur du témoin) — les huit copies explicites ne terminaient pas (> 9 min) alors que chacune seule passe en 5 s. 19 mutations détectées (comparaison du tri inversée, égalité au plus ancien, `miss` qui décale 1, `reach` non décalé, LI ou strate 16 acceptés, `reach` ignoré, étage expiré utilisable, test « plus récent » retiré, offset d'un autre étage, écriture à l'ancienne tête, tête dans l'autre sens, étage sans `reach` vieilli, résultat sans étage, délai stocké ≠ rang 0, étage reclassé, `miss` qui écrit `tnow` ou un étage, résultat écrit pour un autre pair) ; la mutation « `miss` qui écrit `tnow` » n'était pas détectée avant l'ajout des propriétés de cadre. **Constat** : `rst` ne remet pas les mémoires à zéro (étages, `reach`, résultat) : « résultat nul tant que rien n'est accepté » n'est vrai que depuis la mise sous tension, pas après un `rst` en fonctionnement ; il n'est donc pas prouvable par induction (simulation seulement). **Non prouvé** : l'arithmétique (dispersion vieillie = disp + PHI·âge : multiplieur série ; valeur de la somme de dispersion ; jitter = isqrt(somme / (m − 1)) et jitter ≤ MAXDISP : diviseur et racine) — vecteurs dorés `filter.txt` ; la borne de 640 cycles. Couvertures : 3 atteintes (prise d'un échantillon, d'un `miss`, fin de la passe de vieillissement au pas 11) ; les 5 autres demandent 20 à 300 cycles et sont hors de portée du solveur (plus de 5 min pour atteindre le pas 19) : elles sont exercées par les tests de simulation, où les `check!` sont actifs |
| `sync_state` | orchestrateur | **Revu** | ✅ | profondeur 3, 5 s. Les sorties attendues sont recalculées en un pas à partir du dernier `Selected` utilisable tel qu'il a été dépilé (moniteurs `ms_*`) et des fils, puis retardées comme le pipeline (`x1`, `x2`, `x3`) : `synced` ⇔ trois cycles plus tôt le dernier `Selected` était utilisable (valide, strate 1..14), le servo convergé et la mise à jour vieille d'au plus 1024 s ; `synced` seulement après un `Selected` utilisable ; synchronisé : strate = strate de la source + 1, dans 2..15, LI 0 ; sinon strate 16 et LI 3 ; Reference ID = le nôtre pour le pair de la source ; Reference Timestamp = instant de la dernière mise à jour, secondes entières (F10, jamais de fraction) ; root delay = sat32(root delay source + ceil16(délai)) ; **root dispersion = sat32(root disp source + ceil48((disp + max(jitter, 2^précision))·2^32 + PHI·âge))**, exactement (arrondi réécrit autrement, plancher de précision par table) ; root delay et root dispersion jamais inférieurs à ceux de la source. 9 mutations détectées (strate 15 acceptée, `servo_synced` ignoré, strate sans + 1, arrondi de la dispersion, Reference ID permuté, constante PHI, délai de péremption, fraction du Reference Timestamp, plancher de jitter) ; 4 couvertures atteintes. Limite : le produit PHI·âge du moniteur prend le même opérande (registre d'âge, prouvé égal à l'âge attendu) et la même découpe 32 + 32 bits que le design, avec la constante 64425 écrite en clair — z3 ne prouve pas l'égalité de deux multiplieurs différents dans le temps imparti. Non prouvé : rien d'autre que cette découpe du produit |
| `servo` | orchestrateur | **Revu** | ✅ | profondeur 3, 5 s. Bornes : `trim`, l'intégrateur et le trim avec rattrapage dans [−MAXTRIM, +MAXTRIM] (± 500 ppm), amplitude de rattrapage ≤ MAXTRIM ; anti-windup : l'intégrateur ne bouge jamais contre l'offset et au plus jusqu'à MAXTRIM − rattrapage, et ne change qu'en fin de traitement. Saut : `step_en` exactement le cycle après un événement valide en NSET avec \|offset\| > STEPT (reformulé depuis l'offset brut), un seul cycle, mot de saut = offset au format de l'accumulateur, inchangé sans `step_en` ; **au plus un saut après reset**, plus jamais NSET ensuite. États : NSET/SPIK/FREQ/SYNC/PANIC seulement, changement uniquement sur événement valide, NSET → FREQ, > PANICT → PANIC (jamais suivi), > STEPT → SPIK (ignoré en FREQ/SYNC) ; `synced` seulement en FREQ ou SYNC. Sans événement valide (aucun, ou `valid` = 0) rien ne change (holdover) ; un calcul ne démarre que sur un événement valide ; chronologie du traitement (MUL1 : P+1..P+30, SHR, MUL2, FIN : P+48+poll, FIN2 : P+49+poll, ≤ 60 cycles). 13 mutations détectées (écrêtage retiré, limite anti-windup, saut hors NSET, saut sans seuil, événement invalide traité, seuil STEPT, PANIC suivi, sens de l'intégrateur, mot de saut décalé, MUL1 raccourci…) ; 5 couvertures atteintes dont un traitement complet (pas 54). **Non prouvé** : l'arithmétique du PI (produits `a·CQ`, `c·m`, valeur de `freq`/`tr`) — modèle doré `servo.py` ; l'expiration du rattrapage (`sx`, `x8`) ; la qualité de boucle (simulation) |
| `entropy` | orchestrateur | **Revu** | ✅ | profondeur 3, 3 s. Chaque cycle est un pas de xoshiro256++ tel que publié (référence réécrite dans l'ordre du code C de Blackman et Vigna) suivi du XOR de `ev` dans `s1` et de `time` dans `s2` ; amorçage `seed ^ K0`, `seed ^ K1`, `K2`, `K3` au premier cycle ; `rnd` = rotl(s0 + s3, 23) + s0 de l'état deux cycles plus tôt ; **sans brassage l'état n'est jamais nul** (bijection, amorçage non nul). 7 mutations détectées, 3 couvertures. **Constat** (couverture atteinte) : avec des entrées de brassage choisies par un adversaire (`ev`, `time` libres), l'état nul est atteignable et y reste tant que `ev` = `time[63:0]` = 0 ; hors modèle de menace (voir l'en-tête : `time` avance à chaque cycle), non corrigé. Non prouvé : toute propriété statistique |
| `refid` | — | — | — | fonctions `const fn` pures (MD5 d'un bloc), pas une unité TxHDL : rien à prouver avec SymbiYosys ; vecteurs RFC 1321 et modèle doré dans `rtl/tests/refid.rs` |
