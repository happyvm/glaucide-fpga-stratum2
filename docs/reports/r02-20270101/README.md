# R02 · Qualification du service NTP unicast du 1er janvier 2027

**Le [démarrage à froid France](cold/README.md) et les [retours ICMPv4](icmp4/README.md) sont qualifiés hors carte. R02 reste ouvert.** La [relecture normative finale](finale/README.md) tient compte de ces résultats et de la [livraison IPv4 locale](ipv4/README.md). Restent les décisions sur la discipline, les ports, le réseau administré et les conditions d’exploitation.

Les [417 fiches sur 33 RFC](registre.md) ont un verdict après la [première relecture](relecture.md) et les avis [IPv4](finale/ipv4.md), [IPv6](finale/ipv6.md) et [NTP](finale/ntp.md). Le registre compte 209 fiches établies, 70 limitées, 38 écarts, 33 P2 et 67 hors rôle. Les 2 131 occurrences de mots normatifs ne donnent pas un taux de conformité. La [roadmap](../../feature-roadmap.md#suites-de-la-relecture-normative) détaille les preuves et les décisions restantes.

## Profil et décisions

Les premiers essais partent de `5af99c3` avec les travaux S01 locaux. La [revue finale](finale/README.md#traçabilité) porte sur `opt/limiter-timing` à partir de `83143b8` avec les modifications locales jusqu’à NUD, suivies des corrections IPv4. Deux profils scindés à 100 Mbit/s, compact et diagnostic SFD. Le serveur traite IPv4 et IPv6, en clair et avec AES-CMAC. Le routage utilise quatre amonts IPv4 distincts en clair de BoardFrance, une passerelle commune et 1 024 identifiants de test côté serveur. Les amonts IPv6, signés et les alias sont des configurations de simulation séparées. Cette revue a été menée hors carte. Le [banc du 1er janvier](arty/board/README.md) a ensuite remplacé l’image historique `73712ac` par le diagnostic SFD de `04b5920` en JTAG volatil.

- **Décisions actées.** Seuil initial de 128 ms, reprise automatique après PANIC sur deux bonnes corrections consécutives, conservation des dates mesurées avec repli classique pendant la seconde répétée et apprentissage IPv6 provisoire en cours de résolution. Réassemblage et notifications d’expiration en R04, options IPv4 avancées en R05, parcours des extensions IPv6 en R06, tous en P2. AH et ESP sont hors périmètre. Le serveur NTP mixte de la v1 limite les requêtes claires à 48 octets de charge NTP (X1).
- **Limites à traiter.** Les [conditions du profil](finale/README.md#portée-à-arrêter-avant-clôture) distinguent les choix fonctionnels, les restrictions de déploiement et les obligations à démontrer. D1 conserve un écart d’équivalence à la RFC 5905 et une durée de revalidation variable.
- **Mesures physiques.** Les délais ci-dessous concernent des horloges numériques et des trames simulées. La précision T3 au PHY et les coupures de trames sur le lien réel restent en S02.

## Résultats par fonction

| Sujet | Ce qui est établi | Limite et action |
|---|---|---|
| [K1 à K4 · KoD](kod/README.md) | 18 scénarios MII sur chacun des deux profils. Les 20 intervalles après RATE respectent la nouvelle échéance, y compris six retours masqués. Le contrôle de l’exposant corrige 8 départs anticipés sur 32 dans le client isolé. | Le blocage imposé au client seul dépasse la borne nominale de 733,6 µs du top. Après DENY ou RSTR, aucun nouveau départ à adresses distinctes. Avec un alias, un envoi déjà accepté peut partir 308,764 µs après le retrait. |
| [E1 et E2 · Entrelacement](entrelacement/README.md) | [E1 établi sur les deux profils France](entrelacement/active/README.md). Une confirmation tardive ne peut pas valider une nouvelle réponse de même T2. Avec interruptions successives, marge de 90 991 transitions TX. Le [servo](entrelacement/epochs/README.md) doit obtenir une nouvelle correction après chaque saut. | [104 simulations](entrelacement/bursts/README.md) dont 48 avec réarmement artificiel hors contrat. [E2](entrelacement/repeat/README.md) qualifié sur les deux profils. Les décisions pendant la seconde répétée restent en alarme après une vraie majorité. E2 clos pour la v1 avec maintien des dates mesurées et acceptation de l’écart à la régénération. |
| [D1 à D3 · Discipline](discipline/README.md) | Après saut, les quatre associations ne réutilisent pas les mesures de l’ancienne génération. Les interdictions et le recul de cadence persistent. 68 assertions, 14 témoins et 9 contrôles négatifs, plus 48 assertions du servo sur ND6 et 51 sur [D1](discipline/integration/discipline.txt). D3 clos pour la v1. | [Convergence D1](discipline/slew/README.md) mesurée sur 12 trajectoires. L’alarme reste volatile. Les [réponses figées](discipline/publication/README.md) avant sa propagation peuvent finir. |
| [X1 · Extensions en clair](extensions/format/README.md) | Douze assertions par induction sur chaque serveur mixte. Les [120 simulations MII](extensions/mii/README.md) comparent les trois tops en IPv4 et IPv6. | Clos pour la v1. La limite de 48 octets exclut aussi des requêtes claires étendues valides. |
| [X2 · Extensions signées](extensions/signe/README.md) | Les deux rôles distinguent le type 0x2005 de son apparition dans le contenu opaque. Les chaînes signées jusqu’à la MTU sont vérifiées. | Clos hors carte pour le profil v1. La distribution des clés relève de l’exploitation. |
| [ND6 · Résolution](voisinage/README.md) | De 256 à 8 commandes pour 256 consultations infructueuses sur huit fenêtres avec passerelle commune. Une MAC provisoire apprise par annonce valide permet l’envoi NTP au tick 2. [95 assertions, 14 témoins et 4 contrôles négatifs](voisinage/etat/README.md). | La [suite ND6](../r02-nd6-20270101/confirmed/README.md) confirme le départ de chaque NS, borne les relances et prévient chaque association après le dernier délai. La [garde par voisin](../r02-nd6-20270101/guard/README.md) couvre aussi les résolutions indépendantes. La règle de la seconde est établie sur les profils simulés. Le [diagnostic initial](../r02-nd6-20270101/profile/README.md) précède la mise à jour des entrées complètes. |
| [ND6 · DAD du serveur](../r02-nd6-20270101/dad/README.md) | 72 simulations MII, 184 requêtes NTP IPv4 servies, 21 tests sur 175 bancs Rust/Verilog. La confirmation du SFD précède les 2²⁶ fronts d’attente par adresse. | Clos hors carte pour le profil France scindé. La livraison multicast sans retour local est nécessaire. Le routage D1 est antérieur à ce RTL. |
| [ND6 · Cache du client](../r02-nd6-20270101/cache/README.md) | 96 simulations MII et 957 bancs Rust/Verilog. La MAC change dès le prochain sondage après remplacement autorisé. En cas de perte du rôle de routeur, une nouvelle résolution commune peut desservir les quatre amonts. | Clos hors carte pour les routes statiques avec amonts IPv6 simulés et DAD désactivé. Pas de création par NS, ni de choix dynamique d’une passerelle. La vérification de joignabilité suit ci-dessous. |
| [ND6 · Joignabilité du client](../r02-nd6-20270101/nud/README.md) | 72 simulations MII. La première admission UDP sur une entrée STALE déclenche une attente de cinq secondes, puis au plus trois sondes unicast. Après trois échecs, la résolution multicast reprend au prochain sondage NTP. | Clos hors carte pour les routes statiques. La garde commune peut espacer davantage les sondes simultanées. Aucun délai garanti si TX reste arrêté. |
| [IC4, IC6 et IC6-TX](icmp/README.md) | Sur chaque profil, six erreurs attribuables remises à NTP sans réaction sur le fil et sept requêtes NTP servies. 69 assertions, 4 témoins et 3 contrôles négatifs. Réarmement après 5 000 000 fronts NET. | Notification interne volatile, aucun pilotage du servo. La limitation de 100 ms sur les admissions ICMPv6 est fixe. Le réglage en service reste absent. |
| [Première correction France](cold/README.md) | Date de génération imposée au démarrage, même en correction progressive. Sept assertions et sept témoins sur le servo généré. | Le plancher initial ne borne pas les reculs ultérieurs de D1. Vérifier la date de construction et les amonts. |
| [Émission ICMPv4](icmp4/README.md) | 40 erreurs sur 200 entrées MII, 86 silences attendus et 74 témoins NTP et Echo inchangés. | Un seul emplacement et 100 ms entre admissions. Portée limitée pour les erreurs de paramètre. |

### Quand republier une heure fiable

Sur le profil France, la [date proposée](cold/README.md) doit atteindre la date de l’image. Une erreur supérieure à 128 ms en valeur absolue permet alors le saut initial. Pour une correction progressive, la date locale doit aussi atteindre ce plancher. Après acquisition, le candidat corrige progressivement les écarts ordinaires. Pour ±1 s sans confirmation de saut, le [banc du servo](discipline/slew/README.md) retrouve la strate 2 après 44 min 16 s à 44 min 48 s. C’est le cas d’un décalage persistant avec des mesures disponibles. La [perte des amonts](discipline/fast/README.md) relève d’un autre mécanisme.

**D1 clos hors carte pour la v1.** Le [saut confirmé](discipline/integration/confirmation/README.md) repose sur deux groupes disjoints de mesures de trois ou quatre amonts. Dans les [40 trajectoires](discipline/integration/qualification/README.md), les 34 écarts concordants de ±1 s produisent un seul saut en strate 16 à 576,006–576,259 s. Avec les minima déphasés dès le début, la strate 2 revient à 584,757 ou 832,257 s selon l’acquisition. La dérive et l’asymétrie allongent la revalidation jusqu’à 6 272,007 s dans les simulations. Les [reculs de plusieurs secondes](discipline/integration/rewind/README.md) donnent 636 réponses complètes cohérentes. Les 48 annulations tardives laissent passer un préfixe de neuf octets et ne produisent aucune confirmation positive. L’écart `ntp-9` à la RFC 5905 §2 reste publié.

Après initialisation, une correction de valeur absolue strictement supérieure à 1 000 s déclenche PANIC. Le délai jusqu’à l’inhibition interne côté réseau est borné à 660 ns à partir de cette admission, sous horloges continues. Dans les [simulations MII](discipline/publication/README.md), il varie de 284 à 500 ns. Ce délai s’arrête avant l’émission sur le fil.

**D3 clos pour la v1.** La reprise est automatique après deux bonnes corrections consécutives dans la même génération, chacune dans les deux limites de 128 ms et du maximum entre 1 ms et trois fois la gigue. Elles peuvent venir de la même source. Le silence seul conserve la première. Une sélection vide admissible annule la progression. Le second succès retire l’inhibition du servo. Les critères habituels de synchronisation restent applicables. L’écart à l’[arrêt avec journalisation recommandé](https://www.rfc-editor.org/rfc/rfc5905.html#section-11.2.3) est accepté pour le profil. L’[équivalence générale](https://www.rfc-editor.org/rfc/rfc5905.html#section-2) reste exclue.

### Extensions NTP

Le [rapport X1 et X2](extensions/README.md) distingue la règle du serveur mixte de la configuration de ses amonts. En IPv4 et en IPv6, le serveur mixte écarte une requête claire de 76 octets avec un complément de somme valide. Le témoin sans clés l’accepte et renvoie le T1 corrigé. Les [27 tests en co-simulation](extensions/cosim.csv) passent sur 1 025 bancs. La [preuve du chemin clair](extensions/format/README.md) porte sur les transferts reçus. Les [tests du client et du serveur signés](extensions/signe/README.md) portent sur des messages entiers. X1 et X2 sont clos pour la v1. Les limites d’interopérabilité du clair restent consignées dans le [registre](registre.md#rfc-7821).

Le [découpage](../store-20261231/README.md#r02--extensions-ntp) et les [contrôles SAT](extensions.txt) séparent trois chemins. En mode mixte, seules les requêtes claires de 48 octets sont servies. Au-delà, le récepteur attend un message signé avec un suffixe complet de 20 octets. En mode clair sans clés, un champ mesure au moins 16 octets, le dernier au moins 28. Les longueurs sont multiples de quatre. Le complément `0x2005` est réservé au profil non signé. Aucun type reconnu n’impose un couple d’algorithmes incompatibles.

Les [essais sur messages complets](../../../rtl/tests/support/ntp_rfc_auth.rs) du client et du serveur complètent la vérification des longueurs. La couverture inclut l’en-tête et les extensions jusqu’à la frontière du suffixe. L’identifiant de clé reste hors calcul. La [RFC 7822 §3](https://www.rfc-editor.org/rfc/rfc7822.html#section-3) distingue les champs inconnus des exigences incompatibles. La [RFC 8573 §3](https://www.rfc-editor.org/rfc/rfc8573.html#section-3) précise la couverture des messages signés. La restriction des messages clairs en mode mixte a un coût concret pour les clients qui envoient des extensions sans signature.

### Voisinage et reprise

Le [rejeu sur le cache du client IPv6](../r02-nd6-20270101/cache/README.md) distingue la création d’une entrée d’une actualisation. Une annonce recevable peut remplacer une MAC existante avec O=1. Une sollicitation avec option source peut la modifier sans changer le rôle du voisin. Le prochain sondage hors lien exige un routeur. Le [DAD du serveur](../r02-nd6-20270101/dad/README.md) est qualifié séparément avec quatre amonts IPv4.

La [décision sur les annonces](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.2.5) s’applique à une cible en résolution, avec source égale à la cible et option d’adresse de liaison valide. S=0 sur unicast local ou `ff02::1` fournit une entrée provisoire. S=1 exige une destination unicast. La limite initiale de six secondes après lecture a été remplacée par [DELAY et PROBE](../r02-nd6-20270101/nud/README.md) à compter de l’envoi. Deux erreurs dans les [encodages de métadonnées](voisinage/etat/README.md) confondaient le groupe de tous les nœuds avec une autre destination. Le sélecteur conserve désormais les deux groupes. Le rejeu des [33 canaux](voisinage/channels.txt) détecte les sept altérations prévues.

La [RFC 4861 §7.2.2](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.2.2) distingue l’attente d’un paquet, les sollicitations émises et le signalement de l’échec. Le client consulte le cache huit fois en 218,75 ms. Il construit la sonde UDP seulement après une réponse positive. La trace à froid ne contient donc aucun datagramme déjà remis à UDP. Une intention d’envoi existe toutefois dans le client. Les huit consultations ne démontrent ni trois émissions NS ni la notification de l’abandon.

**Mise à jour après `83143b8`.** Le [lot ND6](../r02-nd6-20270101/README.md) conserve les demandes par association et les regroupe par prochain saut. Il attend la fin du troisième délai interne, signale l’échec localement puis permet une nouvelle résolution. Une [expiration possible avant le premier départ](../r02-nd6-20270101/spacing/README.md) a conduit à déclencher le délai au retour du SFD, puis à [maintenir la garde par voisin](../r02-nd6-20270101/guard/README.md) jusqu’à cette confirmation. Les résultats Vivado et les commandes de rejeu ci-dessous concernent la version antérieure. Les lots suivants qualifient le [DAD du serveur](../r02-nd6-20270101/dad/README.md) avec amonts IPv4 et, séparément, le [cache](../r02-nd6-20270101/cache/README.md) et les [sondes autonomes](../r02-nd6-20270101/nud/README.md) avec amonts IPv6.

## Routage du candidat SFD

Le [routage après les corrections IPv4 et le démarrage à froid](arty/README.md) occupe 12 134 slices sur 15 850 avec les deux jeux de clés privés. La [charge en simulation](arty/simulation/README.md) porte sur les Verilog du jeu de régression. Le jeu du banc est réservé à la qualification physique.

Les chiffres ci-dessous correspondent à `83143b8`. Voir la [comparaison avec le RTL ND6](../r02-nd6-20270101/floor39/README.md) et le [routage D1 avec confirmation sous délais variables](discipline/integration/confirmation/floor39/README.md) pour les versions suivantes. Les contrôles du routage D1 utilisent `python3 timing.py "$W" --d1`.

Vivado 2026.1 local, Artix-7 XC7A100T, mêmes horloges 100/50/25 MHz, incertitude de hold de 50 ps et placement `floor39`. [Mesures](floor39/metrics.csv), [occupation par groupe](floor39/sites.csv), [contrôles](floor39/timing.txt) et [empreintes des images privées](floor39/images.sha256). Les fichiers de configuration et les images restent hors du dépôt.

| Image locale | LUT | FF | Slices sur 15 850 | BRAM | DSP | WNS | WHS |
|---|---:|---:|---:|---:|---:|---:|---:|
| [S01](../s01-turn-20270101/README.md) | 33 303 | 41 561 | 11 703 (73,84 %) | 54 | 5 | +0,969 ns | +16 ps |
| R02 avec apprentissage provisoire | 33 362 | 42 858 | 11 949 (75,39 %) | 54 | 5 | +0,961 ns | +17 ps |
| Variation | +59 | +1 297 | +246 | 0 | 0 | −8 ps | +1 ps |

Il reste **731 slices avant 80 %** et 703 dans la zone de placement de 12 652 slices. La [levée de la réservation](floor39/release.csv) sur le checkpoint routé conserve l’occupation et les marges. La différence de slices inclut la variation de placement. Un candidat intermédiaire avant la décision IPv6 occupait 12 089 slices. Il ne sert pas de référence finale.

Les 67 696 connexions routables sont routées. TNS et THS sont nuls. Les 3 289 traversées recensées sont classées sûres par Vivado. Le [contrôle aux différents coins de fonctionnement](floor39/signoff.txt) donne 1,401 ns de skew maximal surveillé et 4,154 ns de délai maximal. Les [quatre paires Gray](floor39/gray.tsv) partagent chacune une slice. Quatre alertes PDRC-190 concernent les trois chaînes de reset et [l’acquittement du statut](floor39/sync.tsv). Ce dernier conserve +159 ps en hold. Le [reset NET](floor39/resets.csv) dessert 11 813 charges avec +3,368 ns en setup et +188 ps en hold. Les autres alertes de méthodologie sont 57 SYNTH-6, 4 SYNTH-10 et 3 TIMING-28. Le placement utilise 841 groupes de commandes.

**Avertissement RTSTAT-10.** Les [14 groupes de registres](floor39/notice.csv) préservés pour le diagnostic ICMP représentent 706 FF. Vivado signale 642 sorties sans lecteur routable. Le vérificateur standard refuse ce nouvel avertissement. Le mode explicite `r02` vérifie [la liste exacte des sorties](diagnostics.py) et le compte sur les deux rapports. Trois contrôles négatifs changent le nombre, le chemin ou la largeur. L’acceptation spécifique ne masque pas un changement d’inventaire et ne prouve aucune visibilité sur la carte. Les registres n’alimentent ni le servo ni l’UART. Une exploitation sur carte exigerait un lecteur ou un branchement de diagnostic distinct.

## Vérifications et rejeu

Le [rejeu du démarrage et des erreurs ICMPv4](icmp4/README.md#rejeu-hors-carte) correspond au candidat actuel. Les [essais de livraison IPv4](ipv4/README.md#rejeu-hors-carte) et de [joignabilité](../r02-nd6-20270101/nud/README.md#rejeu-local) se rapportent aux étapes précédentes. Le [rejeu X1 et X2 initial](extensions/README.md#rejeu-local) utilise les trois Verilog de D1. Le [rejeu après DAD](../r02-nd6-20270101/dad/extensions/README.md) retrouve le même CSV X1 sur les trois nouveaux Verilog. Le bilan Rust inclut les quatre tests DAD, les six tests d’actualisation, les deux tests de rôle du voisin, les [sept tests de joignabilité](../../../rtl/tests/support/nud.rs) et les deux nouveaux tests de livraison IPv4. Ces tests sont hors du filtre RFC. Chaque autre campagne reste rattachée à la révision indiquée dans son rapport.

**[1 152 tests Rust réussis](tests.csv)**, sans échec, filtrage ni test ignoré sur la suite complète, y compris `trim_500_ppm_over_one_second`. Le [rapprochement](tests.py) compare les noms qualifiés et les bilans par binaire. Les 314 résultats du filtre RFC sont inclus dans ce total.

La [matrice R01](../rfc-20261230/matrix.md) relie 281 scénarios à 33 RFC par 293 correspondances. Les 306 exécutions nommées et les huit sélectionnées par le nom de module passent sur 12 bancs. La [co-simulation du démarrage et des erreurs](icmp4/cosim.csv) passe 15 tests sur 33 bancs. La [co-simulation IPv4](ipv4/cosim.csv) passe 11 tests sur 215 bancs. Le [rejeu Rust/Verilog de R02](cosim.csv) a validé 20 tests sur 200 bancs avec comparaison stricte. La [sélection](cosim.sh) inclut désormais trois cas de temporisation ND6. Les [64 tests ciblés NUD](../r02-nd6-20270101/nud/cosim.csv) sur 974 bancs recouvrent une partie de cette sélection.

Le [nouveau raccordement ICMPv4](icmp4/README.md#arbitrage-et-régressions-tx) conserve les 172 prédicats de publication UDP par profil. Les [vérifications des files et de fin de trame](icmp4/service.txt) passent sur les deux familles. Le [rejeu N01](icmp4/README.md#régression-réseau-n01) confirme 173 lignes historiques et les deux nouveaux diagnostics attendus. Les [72 cas DAD](icmp4/dad.csv) donnent les mêmes résultats qu’avant. Les anciennes bornes globales S01 restent attachées aux hypothèses et au câblage de leur qualification.

Le [démarrage avec sept secondes d’indisponibilité](voisinage/README.md#démarrage-avec-indisponibilité-du-lien) explique le premier échec de la suite globale. Quatre essais RFC attendaient aussi une relance trop tôt sur le temps accéléré. Le rejeu final conserve les contraintes de départ et les contrôles de reprise. Les 34 tests Python des modules `test_nd_client` et `test_responder` passent. La co-simulation et les preuves portent sur les fonctions travaillées dans ce lot. Les résultats d’une campagne exhaustive antérieure ne sont pas ajoutés aux nouveaux décomptes.

Depuis la racine du dépôt, disposer des dépendances Rust locales, de TxHDL inchangé, des outils [de co-simulation](../../../tools/cosim/replay.py), de Vivado 2026.1, Icarus, Verilator, Yosys, SBY, Z3 et du module Python `smtio` de Yosys. `KEYS` pointe sur la table privée de test. `SOURCES` et `HTML` pointent sur les [éditions utilisées pour R01](../rfc-20261230/README.md#reproduire). Les répertoires générés contiennent des données de configuration privées.

```bash
set -euo pipefail
umask 077
R=docs/reports
D=$R/r02-20270101
mkdir -p out
W=$(realpath "$(mktemp -d out/r02.XXXXXXXX)")
export CARGO_NET_OFFLINE=true CARGO_TARGET_DIR="$W/build" TMPDIR="$W"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden:${PYTHONPATH:-}"
unset PYTHONOPTIMIZE
bash "$D/test.sh" "$W"
python3 "$D/tests.py" "$W/all.log" "$W/rfc.log" | diff -u "$D/tests.csv" -
python3 "$R/rfc-20261230/matrix.py" --log "$W/rfc.log" --sources "$SOURCES" --html "$HTML"
python3 "$R/rfc-20261230/test_matrix.py"
python3 "$D/registre.py" "$SOURCES"
python3 -m unittest tools.golden.tests.test_nd_client tools.golden.tests.test_responder
bash "$D/cosim.sh" "$W" | diff -u "$D/cosim.csv" -
```

**Procédure historique de routage.** Pour le RTL actuel utiliser le [rejeu hors carte](icmp4/README.md#rejeu-hors-carte). Les commandes suivantes documentent l’étape antérieure à la génération des erreurs ICMPv4 et à la date d’acquisition France. Le [lanceur d’implémentation](implement.sh) génère les deux profils et le modèle en clair puis route le SFD. Le [relevé complémentaire](observe.sh) lit le checkpoint. Le contrôle [timing.py](timing.py) exige les inventaires et mesures de ce placement. Si une nouvelle synthèse diffère, relire les écarts avant toute acceptation. Les empreintes des fichiers binaires identifient les artefacts locaux du routage final.

```bash
bash "$D/implement.sh" "$W" "$KEYS"
bash "$D/observe.sh" "$W"
python3 "$D/timing.py" "$W"
export COMPACT="$W/rtl/arty_top.v" SFD="$W/synth/rtl/arty_top.v"
python3 tools/formal/arty_metadata.py "$COMPACT"
python3 tools/formal/arty_metadata.py "$SFD"
python3 "$R/store-20261231/channels.py" "$COMPACT" "$W/channels" | diff -u "$D/voisinage/channels.txt" -
python3 "$R/store-20261231/extensions.py" "$COMPACT" "$W/plain/arty_top.v" "$W/ext" | diff -u "$D/extensions.txt" -
python3 "$R/network-20261230/ip/check.py" "$COMPACT" "$W/ip" | diff -u "$R/network-20261230/ip/results.csv" -
python3 "$R/network-20261230/ip/controls.py" "$W/ip"
for name in path queues tail; do
    python3 "$R/s01-ntp-20270101/$name.py" "$COMPACT" "$SFD" "$W/$name"
done | diff -u "$D/service.txt" -
bash "$D/kod/verify.sh" "$COMPACT" "$SFD" "$W/kod"
bash "$D/discipline/verify.sh" "$COMPACT" "$SFD" "$W/discipline"
python3 "$D/icmp/prove.py" "$COMPACT" "$SFD" "$W/icmp"
```

Les bancs [d’entrelacement](entrelacement/README.md#rejeu-local), [d’acquisition](entrelacement/acquisition.md#rejeu-des-vérifications-locales), [de notifications sur MII](icmp/mii/README.md), [de résolution](voisinage/README.md#rejeu-local) et [du cache](voisinage/etat/README.md) précisent les variables supplémentaires et les comparaisons. Pour la résolution, `APRES=$W` désigne le lot courant. Seul le calcul des valeurs avant correction nécessite les deux Verilog antérieurs.
