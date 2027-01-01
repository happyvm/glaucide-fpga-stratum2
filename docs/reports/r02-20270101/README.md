# R02 · Qualification du service NTP unicast du 1er janvier 2027

**R02 reste ouvert.** Les contrôles de cadence après KoD et la remise des erreurs ICMP à l’application aboutissent sur le profil testé. Le serveur protège mieux les confirmations T3. Le client apprend une MAC provisoire pendant une résolution IPv6 et limite les demandes par prochain saut. La reprise automatique de l’heure après une très grosse erreur reste une proposition.

La [roadmap](../../feature-roadmap.md#reste-à-clore-en-r02) suit les décisions et les travaux restants. La [première revue](../r02-20261231/README.md) pose le périmètre. Les [417 fiches sur 33 RFC](registre.md) et la [relecture croisée](relecture.md) le confrontent au code, y compris sur les points sans scénario. Un verdict par fiche ne vaut pas clôture du P0. Les 49 écarts incluent les recommandations et les fonctions d’un hôte IP généraliste. Les 77 limites comprennent des hypothèses de preuve. Les 2 131 occurrences de mots normatifs ne sont ni 2 131 obligations distinctes ni un dénominateur de couverture.

## Profil et décisions

Travail local sur `opt/limiter-timing` à partir de `5af99c3`, incluant les travaux S01 non publiés. Deux profils scindés à 100 Mbit/s, compact et diagnostic SFD. Le serveur traite IPv4 et IPv6, en clair et avec AES-CMAC. Le routage utilise quatre amonts IPv4 distincts en clair de BoardFrance, une passerelle commune et 1 024 identifiants de test côté serveur. Les amonts IPv6, signés et les alias sont des configurations de simulation séparées. Aucun accès à la carte ni au réseau de test. L’image documentée sur carte reste `73712ac`.

- **Décisions actées.** Seuil initial de 128 ms et apprentissage IPv6 provisoire en cours de résolution. Réassemblage et notifications d’expiration en R04, options IPv4 avancées en R05, parcours des extensions IPv6 en R06, tous en P2. AH et ESP sont hors périmètre. Ces décisions ne concernent pas les extensions NTP.
- **Décisions encore nécessaires.** Faut-il laisser le serveur revenir seul en strate synchronisée après deux bonnes corrections, ou attendre une intervention après PANIC ? Le premier comportement est testé. Le rattrapage progressif après le démarrage et le refus des requêtes claires étendues en mode mixte restent des limites du candidat. Une spécification locale plus étroite peut les décrire sans revendiquer l’identité de toutes les sorties de la RFC 5905.
- **Mesures physiques.** Les délais ci-dessous concernent des horloges numériques et des trames simulées. La précision T3 au PHY et les coupures de trames sur le lien réel restent en S02.

## Résultats par fonction

| Sujet | Ce qui est établi | Limite et action |
|---|---|---|
| [K1 à K4 · KoD](kod/README.md) | 18 scénarios MII sur chacun des deux profils. Les 20 intervalles après RATE respectent la nouvelle échéance, y compris six retours masqués. Le contrôle de l’exposant corrige 8 départs anticipés sur 32 dans le client isolé. | Le blocage imposé au client seul dépasse la borne nominale de 733,6 µs du top. Après DENY ou RSTR, aucun nouveau départ à adresses distinctes. Avec un alias, un envoi déjà accepté peut partir 308,764 µs après le retrait. |
| [E1 et E2 · Entrelacement](entrelacement/README.md) | Un ancien T3 déjà présent ou simultané ne confirme plus la nouvelle réponse de même T2. 89 assertions par profil et 20 pour le [STEP initial](entrelacement/acquisition.md). Les marges de retour sous S01 valent 426,34299 ms au démarrage et 6,006115 ms à la seconde positive. | Une seconde répétée reproduit les quatre couples T2 et T3 sur MII. Le second passage est en alarme, sans consommation ni sauvegarde. Examiner les retours après suspension de TX ou changements d’époque rapprochés. |
| [D1 à D3 · Discipline](discipline/README.md) | Après saut, les quatre associations ne réutilisent pas les mesures de l’ancienne génération. Les interdictions et le recul de cadence persistent. 68 assertions, 14 témoins et 9 contrôles négatifs, plus les 48 assertions du servo. | Les sorties peuvent différer de l’algorithme de référence. L’alarme reste volatile. Les réponses figées avant sa propagation peuvent finir. |
| [X1 et X2 · Extensions](#extensions-ntp) | Trois modèles de traitement des champs passent le contrôle SAT. Treize modifications fautives sont détectées. Les essais de messages complets passent dans les deux familles. | Le profil mixte refuse aussi des datagrammes clairs étendus valides. Choisir la politique d’interopérabilité. |
| [ND6 · Résolution](voisinage/README.md) | De 256 à 8 commandes pour 256 consultations infructueuses sur huit fenêtres avec passerelle commune. Une MAC provisoire apprise par annonce valide permet l’envoi NTP au tick 2. [95 assertions, 14 témoins et 4 contrôles négatifs](voisinage/etat/README.md). | L’espacement à l’admission ne prouve pas l’intervalle entre départs physiques après blocage. L’épuisement de la résolution et le traitement local des demandes en attente restent à traiter pour les amonts IPv6. |
| [IC4, IC6 et IC6-TX](icmp/README.md) | Sur chaque profil, six erreurs attribuables remises à NTP sans réaction sur le fil et sept requêtes NTP servies. 69 assertions, 4 témoins et 3 contrôles négatifs. Réarmement après 5 000 000 fronts NET. | Notification interne volatile, aucun pilotage du servo. La limitation de 100 ms sur les admissions ICMPv6 est fixe. Le réglage en service reste absent. |

### Quand republier une heure fiable

Au démarrage, une erreur supérieure à 128 ms en valeur absolue permet le saut initial. Après acquisition, le candidat corrige progressivement les écarts ordinaires. Au-delà de 1 000 secondes, il déclare son heure non fiable. Le délai jusqu’à l’inhibition interne côté réseau est borné à 660 ns à partir de l’admission de PANIC, sous horloges continues. Ce délai s’arrête avant l’émission sur le fil.

Le candidat attend ensuite **deux corrections fraîches consécutives**, de même génération, chacune dans les deux limites de 128 ms et du maximum entre 1 ms et trois fois la gigue. Elles peuvent venir de la même source. Le second succès retire l’inhibition du servo. Les critères habituels de synchronisation restent applicables. L’[arrêt avec journalisation recommandé](https://www.rfc-editor.org/rfc/rfc5905.html#section-11.2.3) et l’[équivalence générale](https://www.rfc-editor.org/rfc/rfc5905.html#section-2) restent des écarts. La décision sur 128 ms n’entérine pas cette reprise autonome.

### Extensions NTP

Le [découpage](../store-20261231/README.md#r02--extensions-ntp) et les [contrôles SAT](extensions.txt) séparent trois chemins. En mode mixte, seules les requêtes claires de 48 octets sont servies. Au-delà, le récepteur attend un message signé avec un suffixe complet de 20 octets. En mode clair sans clés, un champ mesure au moins 16 octets, le dernier au moins 28. Les longueurs sont multiples de quatre. Le complément `0x2005` est réservé au profil non signé. Aucun type reconnu n’impose un couple d’algorithmes incompatibles.

Les [essais sur messages complets](../../../rtl/tests/support/ntp_rfc_auth.rs) du client et du serveur complètent la vérification des longueurs. La couverture inclut l’en-tête et les extensions jusqu’à la frontière du suffixe. L’identifiant de clé reste hors calcul. La [RFC 7822 §3](https://www.rfc-editor.org/rfc/rfc7822.html#section-3) distingue les champs inconnus des exigences incompatibles. La [RFC 8573 §3](https://www.rfc-editor.org/rfc/rfc8573.html#section-3) précise la couverture des messages signés. La restriction des messages clairs en mode mixte a un coût concret pour les clients qui envoient des extensions sans signature.

### Voisinage et reprise

La [décision sur les annonces](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.2.5) s’applique à une cible en résolution, avec source égale à la cible et option d’adresse de liaison valide. S=0 sur unicast local ou `ff02::1` fournit une entrée provisoire. S=1 exige une destination unicast. Le premier accès à une entrée provisoire laisse au plus six secondes à 50 MHz, sans renouvellement par lecture. Deux erreurs dans les [encodages de métadonnées](voisinage/etat/README.md) confondaient le groupe de tous les nœuds avec une autre destination. Le sélecteur conserve désormais les deux groupes. Le rejeu des [33 canaux](voisinage/channels.txt) détecte les sept altérations prévues.

La [RFC 4861 §7.2.2](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.2.2) distingue l’attente d’un paquet, les sollicitations émises et le signalement de l’échec. Le client consulte le cache huit fois en 218,75 ms. Il construit la sonde UDP seulement après une réponse positive. La trace à froid ne contient donc aucun datagramme déjà remis à UDP. Une intention d’envoi existe toutefois dans le client. Les huit consultations ne démontrent ni trois émissions NS ni la notification de l’abandon.

Pour les amonts IPv6, conserver une demande logique par association et génération, regrouper les demandes de même prochain saut sans relancer le délai et compter les NS effectivement parties. Laisser expirer l’attente après la troisième. Sur succès, construire la sonde avec une date fraîche. Sur échec, signaler une fois le type 1, code 3 à chaque demande locale encore valide, sans émission sur le LAN. Couvrir une annonce au front d’expiration, les annulations après STEP ou DENY, la disponibilité ultérieure du voisin et la concurrence entre prochains sauts. La mise à jour des voisins déjà connus, les sondes autonomes de joignabilité et la détection locale d’adresse en double ne sont pas implémentées intégralement.

## Routage du candidat SFD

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

**[1 097 tests Rust réussis](tests.csv)**, sans échec, filtrage ni test ignoré sur la suite complète, y compris `trim_500_ppm_over_one_second`. Le [rapprochement](tests.py) compare les noms qualifiés et les bilans par binaire. Les 309 résultats du filtre RFC sont inclus dans ce total.

La [matrice R01](../rfc-20261230/matrix.md) relie 279 scénarios à 33 RFC par 291 correspondances. Les 304 exécutions nommées et les cinq sélectionnées par le nom de module passent sur 12 bancs. Le [rejeu Rust/Verilog ciblé](cosim.csv) passe 17 tests et 197 bancs avec comparaison stricte, dont le démarrage retardé et quatre cas de reprise de résolution. La [liste des cas](cosim.sh) rend le périmètre explicite.

Les [preuves et témoins S01 rejoués](service.txt) portent sur la publication UDP, les files et la fin de trame. Les 172 prédicats passent sur chaque profil, avec les vérifications de progression IPv4 et IPv6 et les contrôles négatifs. Les autres résultats S01 ne sont réutilisés que sous leurs hypothèses publiées. Pour le filtre IP, le [CSV de référence N01](../network-20261230/ip/results.csv) est reproduit octet pour octet sur le compact R02. Les 81 sondes, 94 contrôles valides et 103 observations altérées rejetées incluent les deux ordres des fragments, la reprise et le fragment atomique UDPv6.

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

Le [lanceur d’implémentation](implement.sh) génère les deux profils et le modèle en clair puis route le SFD. Le [relevé complémentaire](observe.sh) lit le checkpoint. Le contrôle [timing.py](timing.py) exige les inventaires et mesures de ce placement. Si une nouvelle synthèse diffère, relire les écarts avant toute acceptation. Les empreintes des fichiers binaires identifient les artefacts locaux du routage final.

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
