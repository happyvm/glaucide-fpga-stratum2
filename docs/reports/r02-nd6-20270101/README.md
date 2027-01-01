# R02 · Après trois sollicitations IPv6 sans réponse

**Historique.** La [version avec confirmation au SFD](confirmed/README.md) remplace le déclenchement au dernier mot ICMPv6 étudié ici. La [garde par voisin](guard/README.md) étend cette correction aux commandes indépendantes. Le [routage `floor39`](floor39/README.md) mesure le coût de l’ensemble des changements ND6 face à `83143b8`. Les mesures et commandes ci-dessous décrivent le candidat antérieur. Le [DAD du serveur](dad/README.md) ajoute ensuite la vérification d’unicité des adresses locales sur le profil France. Le [cache du client](cache/README.md) traite les changements de MAC et de rôle des voisins déjà connus. Le [lot NUD](nud/README.md) vérifie ensuite leur joignabilité par sondes unicast.

**1er janvier 2027. Abandon et reprise vérifiés avec TX disponible, hors carte.** Sur les deux profils simulés, le FPGA envoie trois sollicitations de voisin (NS) à la passerelle indisponible. Après la dernière attente, le client signale l’échec une seule fois à chacune des quatre associations en attente. Quand la passerelle revient, elle répond à la première NS de la résolution suivante et les quatre requêtes NTP partent vers la MAC apprise.

Cette vérification porte sur le client NTP unicast du profil scindé à 100 Mbit/s. Le [registre](../r02-20270101/registre.md#rfc-4861) intègre les [mesures complémentaires après suspension de TX](spacing/README.md). Deux départs peuvent se suivre à 8,8 µs d’intervalle. Le producteur peut aussi épuiser ses trois essais avant le premier départ effectif. [R02 reste ouvert](../../feature-roadmap.md#reste-à-clore-en-r02).

## Ce qui change

Dans [`83143b8`](../r02-20270101/voisinage/README.md), huit consultations infructueuses du cache en 218,75 ms suffisaient pour abandonner une sonde NTP. Le voisin pouvait n’avoir reçu qu’une seule sollicitation. La [RFC 4861 §7.2.2](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.2.2) et ses [constantes du §10](https://www.rfc-editor.org/rfc/rfc4861.html#section-10) lient l’échec aux sollicitations et prévoient une indication locale pour chaque paquet en attente.

1. Le [client NTP](../../../rtl/src/ntp_client32.rs) conserve une intention par association, avant construction UDP. Les associations de même prochain saut partagent une résolution. Les cibles distinctes se succèdent par rotation. Après la série initiale de huit recherches infructueuses, une association en attente peut suspendre ses lectures. Les sondes dont le voisin vient d’être appris peuvent repartir pendant la résolution d’un autre voisin.
2. Le [producteur ICMPv6](../../../rtl/src/icmpv6_32.rs) commence un délai au transfert du huitième et dernier mot de chaque NS. Un mot bloqué ne fait pas progresser le décompte. À 50 MHz, le [délai](../../../rtl/src/arp.rs) est de 2²⁶ fronts, soit 1,34217728 s. Le profil natif à 100 MHz utilise 2²⁷ fronts. Les deux premières échéances relancent la même cible sans autre commande du client. L’IPv4 conserve son comportement.
3. Une annonce recevable en cours de validation à la dernière échéance peut encore aboutir. Le cache reçoit la MAC et le client reçoit `nd_result=01`. L’annonce sollicitée unicast confirme le voisin. Une annonce valide avec `S=0` fournit une entrée provisoire. Une annonce tardive après abandon est ignorée hors nouvelle résolution.
4. Si la troisième attente expire sans apprentissage, le producteur signale `nd_result=10` au retour au repos. Chaque bit de `nd_unreachable` signifie « adresse inaccessible » (ICMPv6 type 1, code 3) pour un demandeur encore concerné. Le verdict reste mémorisé jusqu’au traitement ou à l’annulation de la demande. Ce signal interne ne génère ni trame d’erreur sur le LAN ni nouvelle sortie UART. La demande d’une adresse locale est rejetée séparément, sans NS.
5. Le retrait réarme le calendrier de l’association. À froid, aucun `PollMiss` avant une première émission NTP. Après une émission, une résolution épuisée produit une seule perte, y compris si sa sortie reste momentanément bloquée. Les règles de cadence, dont RATE, s’appliquent à la reprise. Un changement d’époque annule les consommateurs de l’ancienne résolution. Son retour tardif ne peut imputer la perte à une nouvelle génération.

## Résultats et limites

| Niveau | Résultat et périmètre |
|---|---|
| [Sortie ICMPv6](formal/README.md) | 76 assertions par induction avec le compteur réel, 13 témoins dont neuf avec délai réduit, trois contrôles négatifs détectés. |
| [Client NTP](client/README.md) | 20 assertions par profil et neuf témoins sur le compact. Groupe actif, impulsion unique, conservation du résultat et annulations. |
| [Top et MII](mii/README.md) | Dix scénarios sur le nouveau RTL, six sur le précédent. Contrôle du FCS, des sommes ICMPv6 et UDPv6, des adresses et des départs NTP. |
| [Tests Rust](tests.csv) | 1 105 succès sur 59 suites, aucun test ignoré. Les 309 résultats du filtre RFC sont inclus et les cinq tests de la matrice passent. |
| [Co-simulation Rust/Verilog](cosim.csv) | 313 bancs sur 24 tests ciblés. Comparaison stricte des traces, sans tolérance sur les cycles au repos. |
| Régressions complémentaires | 34 tests Python des modèles, métadonnées des deux profils, [33 canaux du compact](../r02-20270101/voisinage/channels.txt), [preuves S01](../r02-20270101/service.txt) et [69 assertions ICMP](../r02-20270101/icmp/results.txt) inchangées. [Contrôles KoD](kod.txt) identiques entre profils. |

Les [cas du client](../../../rtl/tests/ntp_client.rs) couvrent les cibles distinctes, les alias retirés par DENY ou RSTR, le STEP et la désactivation, y compris au front de retour. Le [banc du producteur](../../../rtl/tests/control32.rs) varie la disponibilité de la sortie et vérifie la durée finale. Le [test de cadence](../../../rtl/tests/support/ntp_kod_policy.rs) distingue l’avancement du temps NTP du résultat de la résolution.

**Chronologie simulée à quatre amonts.** L’échec intervient environ 4,027 s après le premier transfert complet. La quatrième NS appartient à une deuxième commande. Son SFD arrive 1,989093 s après la notification dans cette trace. Le client compte 128 ticks de 1/64 s à froid, avec quantification du premier tick. Les quatre sondes NTP apparaissent ensuite sur MII. L’[autre cas limite](mii/after.csv) laisse finir une annonce déjà en cours à l’échéance. Le client apprend la MAC sans signaler de perte ni envoyer de quatrième NS.

Les simulations MII accélèrent les intervalles inactifs et remplacent les amonts IPv4 de BoardFrance par une ou quatre adresses IPv6 de documentation. Le profil de production reste inchangé sur ce point. Les preuves locales ne bornent pas la durée en cas d’horloge arrêtée, de sortie indéfiniment bloquée ou de trame inachevée. Un transfert vers l’étage suivant peut précéder le SFD de durée variable. Les [mesures de suspension](spacing/README.md) distinguent la saturation avec service continu et l’arrêt isolé de l’horloge TX. La mise à jour d’une entrée existante, NUD et DAD restent des sujets distincts. Aucune intervention sur carte, aucun trafic réel et aucun routage Vivado. Les 11 949 slices et le timing de [la référence routée](../r02-20270101/README.md#routage-du-candidat-sfd) concernent `83143b8`.

Les premiers essais ont signalé cinq attentes héritées du comportement antérieur. Les bancs de génération des NS répondent maintenant à chaque cible avant de passer à la suivante. L’essai d’annonce tardive attend les trois NS et la fin du dernier délai. Le scénario RATE fournit le résultat du producteur une fois la fenêtre rouverte. Dans le nouveau cas DENY et RSTR, l’armement des deux demandes et leurs 16 consultations infructueuses sont contrôlés avant l’injection du retrait.

## Rejeu local

Depuis la racine du dépôt avec les [outils du lot précédent](../r02-20270101/README.md#vérifications-et-rejeu), Tcl, Python 3.10 ou plus récent et les dépendances Rust locales. `KEYS` désigne le fichier privé des 1 024 identifiants de test. L’identité des empreintes exige les mêmes données. `SOURCES` et `HTML` désignent les copies locales des 33 RFC de la [matrice R01](../rfc-20261230/README.md). Le [script de génération](profiles.sh) s’arrête avant la lecture par Vivado, sans synthèse.

```bash
set -euo pipefail
umask 077
R=docs/reports
D=$R/r02-20270101
H=$R/r02-nd6-20270101
mkdir -p out
export ND=$(realpath "$(mktemp -d out/nd6.XXXXXXXX)")
export CARGO_TARGET_DIR="$ND/build" CARGO_NET_OFFLINE=true TMPDIR="$ND"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden:${PYTHONPATH:-}"
unset PYTHONOPTIMIZE
bash "$H/profiles.sh" "$ND" "$KEYS"
C=$ND/rtl/arty_top.v
F=$ND/synth/rtl/arty_top.v
bash "$D/test.sh" "$ND"
python3 "$H/tests.py" "$ND/all.log" "$ND/rfc.log" | diff -u "$H/tests.csv" -
bash "$H/cosim.sh" "$ND" | diff -u "$H/cosim.csv" -
python3 "$R/rfc-20261230/matrix.py" --log "$ND/rfc.log" --sources "$SOURCES" --html "$HTML"
python3 "$R/rfc-20261230/test_matrix.py"
python3 "$D/registre.py" "$SOURCES"
python3 -m unittest tools.golden.tests.test_nd_client tools.golden.tests.test_responder
python3 "$H/mii/run.py" --workers 2 "$C" "$F" | diff -u "$H/mii/after.csv" -
for part in formal client; do
    mkdir "$ND/$part"
    python3 "$H/$part/prove.py" "$C" "$F" "$ND/$part" | diff -u "$H/$part/results.txt" -
done
for top in "$C" "$F"; do
    python3 tools/formal/arty_metadata.py "$top"
    python3 "$D/kod/proof.py" "$top" "$(mktemp -d "$ND/kod.XXXXXXXX")" | diff -u "$H/kod.txt" -
done
python3 "$R/store-20261231/channels.py" "$C" "$ND/channels" | diff -u "$D/voisinage/channels.txt" -
for part in path queues tail; do
    python3 "$R/s01-ntp-20270101/$part.py" "$C" "$F" "$ND/$part"
done | diff -u "$D/service.txt" -
python3 "$D/icmp/prove.py" "$C" "$F" "$ND/icmp" | diff -u "$D/icmp/results.txt" -
```
