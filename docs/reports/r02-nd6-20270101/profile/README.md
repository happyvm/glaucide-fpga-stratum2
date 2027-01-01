# R02 · Voisins IPv6 connus et démarrage du serveur

**Mise à jour.** Le [serveur avec DAD](../dad/README.md) remplace le démarrage immédiat décrit ici. Le [nouveau cache](../cache/README.md) applique les annonces aux entrées complètes et le client vérifie le rôle de routeur. Les [sondes NUD](../nud/README.md) remplacent l’expiration passive. Les constats ci-dessous décrivent le RTL antérieur.

**Diagnostic initial du 1er janvier 2027. Trois écarts classés, aucun changement de RTL.** Le serveur utilise ses adresses IPv6 dès le démarrage sans vérifier leur unicité. Le client conserve une MAC connue jusqu’à expiration malgré l’annonce d’un changement. Son cache expire sans vérifier activement la joignabilité du voisin. Les quatre amonts du profil routé sont en IPv4. Seul le premier de ces constats concerne directement le démarrage IPv6 de ce profil.

## Ce qui reste à décider en R02

| Sujet | Périmètre et effet constaté | Critère de sortie proposé |
|---|---|---|
| Détection d’adresse dupliquée (DAD) | Le serveur utilise déjà les adresses de lien et globale. Il répond aux sondes d’un tiers. Il ne vérifie pas lui-même leur unicité avant affectation. | Traiter le démarrage IPv6 sur le profil courant. Si une exploitation sans DAD est retenue, rendre explicite la désactivation par interface et documenter les conditions d’unicité. |
| Mise à jour du cache | Avec un amont IPv6, un changement de MAC ou de rôle du routeur hors résolution ne met pas à jour l’entrée. Plusieurs amonts peuvent dépendre de la même passerelle. | Avant de qualifier les amonts IPv6, valider la matrice ci-dessous, y compris les sondes suivantes vers la nouvelle MAC, ou faire accepter explicitement les restrictions du profil statique. |
| Détection d’inaccessibilité (NUD) | Le client attend l’expiration puis son prochain sondage pour résoudre de nouveau. Aucune sollicitation unicast de joignabilité. | Pour annoncer la prise en charge de NUD, démontrer les transitions et la reprise ci-dessous. Toute restriction à l’expiration locale doit rester visible dans la revendication de conformité. |

Le [registre](../../r02-20270101/registre.md#rfc-4861) garde les écarts. La présente qualification ne vaut ni acceptation de ces restrictions, ni report de fonctionnalités en P2.

## Changement de MAC au prochain saut

Le [banc MII](cache.sv) ne modifie que les entrées statiques des amonts dans le banc de simulation. Il active un amont IPv6 hors lien, joint par `fe80::1`. La première résolution apprend la MAC A (suffixe `42`). Après la première sonde NTP, le même voisin annonce la MAC B (suffixe `43`) à tous les nœuds, avec remplacement autorisé. Une requête NTP entrante transite ensuite par B. Aucune réponse NTP amont n’est simulée. La seconde résolution reçoit une annonce sollicitée de B.

Les dates sont en secondes simulées depuis la sortie de reset, par pas de 20 ns. Ce sont des départs au SFD sur MII, sauf pour la réception de l’annonce et l’expiration. Les [18 relectures](results.csv) ont les mêmes dates sur les profils compact et diagnostic SFD.

| Événement | Première annonce sollicitée | Première annonce provisoire |
|---|---:|---:|
| Première sonde client vers A | 0,031252380 | 0,031252380 |
| Annonce du changement A vers B au contrôle ICMPv6 | 0,031270560 | 0,031270560 |
| Réponse du serveur NTP à B | 0,031307140 | 0,031307140 |
| Sondes client vers A après le changement | 4 | 2 |
| Dernière sonde vers A | 70,031252300 | 4,031252340 |
| Expiration de l’entrée | 128 | 6 |
| Nouvelle sollicitation multicast | 134,031251900 | 6,031251940 |
| Première sonde client vers B | **134,062502300** | **6,062502340** |

Le sondage initial comporte quatre émissions espacées de deux secondes. L’exposant de sondage 6 donne ensuite 64 s entre échéances. Les 128 ticks d’âge bornent la durée d’utilisation de l’entrée. Ils ne bornent pas le délai avant le prochain départ. Ces mesures dépendent de la phase, du calendrier de sondage et de la réponse du voisin. Elles ne mesurent pas la durée d’une perte de synchronisation.

Le [serveur](../../../../rtl/src/ntp_server32.rs) reprend la MAC du dernier saut de chaque requête pour sa réponse. Le [client](../../../../rtl/src/ntp_client32.rs) interroge le cache. Celui-ci [sait remplacer une entrée](../../../../rtl/src/nbr_cache.rs) quand il reçoit un apprentissage. Le [producteur ICMPv6](../../../../rtl/src/icmpv6_32.rs) ne le lui transmet que pendant une résolution de la cible. Hors résolution, l’annonce arrive jusqu’au contrôle ICMPv6 sans écriture au cache. La réponse du serveur à B et les sondes suivantes du client à A sont vérifiées dans la même simulation.

## Matrice des entrées déjà connues

Dans une annonce de voisin (NA), `S` indique une réponse sollicitée, `O` autorise le remplacement et `R` indique le rôle de routeur. Les options TLLA et SLLA portent les adresses de liaison de la cible et de la source. Une entrée en cours de résolution suit des règles différentes d’une entrée déjà renseignée.

| Entrée et événement | Comportement attendu | Observation du banc |
|---|---|---|
| Résolution en cours, première NA avec TLLA | Apprendre la MAC. Avec `S=0` la considérer comme provisoire. | A est apprise, puis B après la nouvelle résolution. La première lecture provisoire porte l’âge à 122 dans le scénario. |
| MAC différente, `O=1, S=0` | Remplacer A par B et passer à STALE. | A reste en cache, sans nouvelle écriture. |
| MAC différente, `O=0`, entrée confirmée | Conserver A et passer à STALE. | A est conservée. Le drapeau provisoire reste à zéro. |
| MAC différente, `O=0`, entrée déjà STALE | Ignorer l’annonce. | A et le drapeau provisoire sont conservés avant la première lecture. |
| Routeur devenu hôte, `R=0`, MAC identique ou TLLA absente | Corriger IsRouter et réexaminer les destinations concernées. | Le bit reste à un dans les deux cas. Le prochain saut est statique. |
| Sollicitation (NS) unicast avec SLLA différente | Actualisation recommandée, passage à STALE requis et conservation du rôle connu. | Réponse à B, aucune écriture du cache et sonde suivante à A. |

Les [§7.2.3](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.2.3) et [§7.2.5 de la RFC 4861](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.2.5) distinguent ces cas. Une correction devra aussi vérifier une NA sollicitée avec ou sans TLLA sur une entrée complète, une consultation simultanée et la priorité d’une purge. Elle devra préserver le refus de créer une entrée sans demande et ne pas signaler de réussite à une autre résolution en cours.

## Joignabilité et cadence

Le [§7.3.3 de la RFC 4861](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.3.3) limite **toutes** les sollicitations du même voisin à une par `RetransTimer`. La valeur par défaut est [une seconde](https://www.rfc-editor.org/rfc/rfc4861.html#section-10). Cette précision complète le §7.2.2 sur les retransmissions. La [garde déjà vérifiée](../guard/README.md) satisfait ce point pour les sollicitations produites.

La détection de joignabilité constitue une obligation distincte. Le client ne suit pas le passage de REACHABLE à STALE après `ReachableTime`. Au premier accès provisoire, il réduit la durée de vie de l’entrée à six ticks au plus. Dans les deux scénarios de changement, le décodeur MII vérifie que la seconde NS est multicast. La logique d’émission construit le groupe sollicité à partir des 24 bits bas de la cible. Il n’existe pas de séquence autonome de sondes unicast.

Le [lot NUD](../nud/README.md) répond aux critères du diagnostic initial. Il fallait vérifier la transition STALE vers DELAY au premier envoi, puis PROBE après cinq secondes sans confirmation. Contrôler les relances unicast même sans nouveau trafic, le retour à REACHABLE sur confirmation et la réévaluation du prochain saut après épuisement des trois essais par défaut. La règle de cadence devra aussi couvrir le passage des sondes unicast aux résolutions multicast.

## Détection d’adresse dupliquée

Le [banc de démarrage](dad/README.md) conserve les quatre amonts IPv4 et toutes les adresses des deux profils. Il observe les deux réponses aux sondes DAD des tiers, puis les réponses NTP sur les adresses de lien et globale avant 233 µs. Aucun saut de temps. La fenêtre observée dure 261,957 µs. L’absence de vérification avant service repose aussi sur la [configuration statique](../../../../rtl/src/config.rs), le [filtre IPv6](../../../../rtl/src/ip_rx32.rs) et le [générateur de sollicitations](../../../../rtl/src/icmpv6_32.rs). L’adresse de lien reste active lorsque la globale est désactivée.

Les [§5.1](https://www.rfc-editor.org/rfc/rfc4862.html#section-5.1) et [§5.4 de la RFC 4862](https://www.rfc-editor.org/rfc/rfc4862.html#section-5.4) prévoient un réglage `DupAddrDetectTransmits` par interface multicast, à un essai par défaut. La valeur zéro permet une désactivation administrée. Le profil actuel ne fournit ni ce réglage ni une phase d’adresse provisoire. Une affectation statique seule ne dispense pas de la procédure.

Pour qualifier un démarrage avec DAD, vérifier séparément les deux adresses, y compris lorsque leurs groupes sollicités coïncident. Avant affectation, émettre avec source `::` et sans SLLA, retarder le service de l’adresse jusqu’au dernier départ et au délai complet, puis vérifier le cas d’une NS concurrente distincte d’un retour local et celui d’une NA valide. Un doublon détecté pendant cette phase doit empêcher l’affectation. Traiter séparément le signalement et la recommandation de suspendre IPv6 en cas de conflit sur l’adresse de lien dérivée de la MAC.

## Vérification et rejeu

Le [pilote](run.py) décode les trames MII, vérifie les adresses, les options, les FCS, les sommes ICMPv6 et UDPv6, les horodatages et les transitions du cache. Les sept scénarios sont rejoués sur les deux profils. Pour les deux changements prolongés, deux marges de 40 et 64 fronts NET donnent les mêmes événements. Les deux profils et les deux marges font l’objet de comparaisons des dates et des résultats, sans exiger des octets identiques pour les champs NTP et UDP dépendant du générateur pseudo-aléatoire. Pendant les plages inactives, le banc avance l’accumulateur SYS, les phases des diviseurs d’âge et de garde et la progression TX, sans franchir un tick client, un tick d’âge ou un débordement de garde. Les compteurs d’âge, les masques et les états de protocole évoluent dans le RTL.

Les [preuves locales](etat.txt) couvrent 100 assertions par induction à profondeur 3 sur les quatre modèles communs aux deux profils, 14 témoins et quatre modifications fautives détectées. Le [pilote historique](../../r02-20270101/voisinage/etat/prove.py) choisit le contrat selon la présence du retour SFD. L’ancien contrat avançait le délai dès l’attente de réponse et concluait au premier délai expiré. Sur la version actuelle, sa base passait mais l’induction restait indéterminée. Le [contrat actuel](../../r02-20270101/voisinage/etat/wait_sfd.svh) conserve les contrôles d’adresse et d’apprentissage, vérifie le gel avant départ, la priorité de l’annonce et la stabilité de la cible. Le guidage des témoins laisse la NS en attente de SFD. L’induction laisse cette entrée libre. Sur les deux Verilog de `83143b8`, le même pilote reproduit le [relevé historique](../../r02-20270101/voisinage/etat/results.txt) à l’identique. Les [preuves du temporisateur](../confirmed/formal/README.md) restent complémentaires.

Les 45 tests Rust des suites `control32`, `icmpv6` et `nd_client` passent. Les bancs caractérisent les écarts connus, y compris la conservation de A. Leur réussite ne vaut pas conformité. Aucun changement de production, trafic réel, accès à la carte ni routage Vivado.

Depuis la racine, préparer `ND` avec les [deux profils de la garde](../guard/README.md#rejeu-local). Utiliser Icarus, Python, SBY, Yosys et Z3 avec les dépendances Rust locales.

```bash
set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
P=docs/reports/r02-nd6-20270101/profile
E=docs/reports/r02-20270101/voisinage/etat
WORK=$(mktemp -d out/nd-profile.XXXXXXXX)
mkdir "$WORK/cache" "$WORK/dad" "$WORK/formal"
python3 "$P/run.py" "$ND" "$WORK/cache" | diff -u "$P/results.csv" -
python3 "$P/run.py" --recheck "$ND" "$WORK/cache" | diff -u "$P/results.csv" -
python3 "$P/dad/run.py" "$ND" "$WORK/dad" | diff -u "$P/dad/results.csv" -
python3 "$E/prove.py" "$ND/rtl/arty_top.v" "$ND/synth/rtl/arty_top.v" "$WORK/formal" | diff -u "$P/etat.txt" -
cargo test --release --offline --locked -p ntp_fpga --test nd_client --test icmpv6 --test control32 -- --include-ignored --test-threads=3
```
