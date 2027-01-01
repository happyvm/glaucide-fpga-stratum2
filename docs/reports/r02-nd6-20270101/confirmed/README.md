# R02 · Temporisateur des sollicitations IPv6 au départ effectif

**1er janvier 2027. Les deux défauts observés lors de la reprise TX sont corrigés sur les profils compact et diagnostic SFD simulés.** Le délai de réponse commence quand ICMPv6 reçoit la confirmation du départ de sa sollicitation de voisin (NS). Dans les [56 scénarios rejoués](results.csv), le plus petit intervalle entre deux départs d’une résolution est de **1,342179 s**. Aucun échec pour absence de réponse ne précède le troisième départ et son délai complet.

## Ce qui change

1. Dans le [producteur ICMPv6](../../../../rtl/src/icmpv6_32.rs), le dernier mot transféré pose `in_flight`. Le bloc attend une annonce du voisin, sans décompter le délai ni consommer de tentative.
2. Le [magasin TX](../../../../rtl/src/tx_words32.rs) identifie le format NS émis par ce top et inscrit un bit par trame dans une mémoire distribuée de 64 cases. Les pointeurs sont ceux de la file des horodatages. Une écriture abandonnée ne publie aucun marqueur. Au retour du délimiteur de début de trame (SFD), seule une NS en tête fait basculer `nd_sfd` sur SYS. La fin de trame et la publication de T1 ou T3 restent indépendantes.
3. Dans le [top scindé](../../../../rtl/src/top_split32.rs), NET reçoit le changement de niveau par deux registres de synchronisation. Les deux sens du changement valent confirmation. Si la résolution est active, `nd_launch` incrémente le nombre d’essais et arme le délai de **67 108 864 fronts NET à 50 MHz**, soit **1,342177280 s**. Sans réponse, les deux premières échéances autorisent une relance et la troisième signale l’échec au client.
4. Si une annonce valide termine la résolution avant la confirmation, le retour attendu libère seulement `in_flight`. Aucune nouvelle commande ne peut s’intercaler. Une annonce en cours de validation à l’échéance conserve la priorité. Un arrêt TX sans reprise maintient l’attente jusqu’au retour ou à une remise à zéro commune.

Le [top natif avec client](../../../../rtl/src/top_native32.rs) active également le marquage du magasin. Le serveur seul n’engage aucune résolution. Les mesures de ce rapport portent sur le profil scindé.

## Mesure sur les sorties MII du top complet

Le [banc Icarus](probe.sv) lit les quartets sur MII. L’instant de référence est le front TX qui lance le quartet haut de `D5`. Le [pilote](measure.py) décode chaque trame et vérifie la destination, la cible, la somme ICMPv6 et le FCS. Il rapproche ensuite ces dates des confirmations NET, des relances, de l’échec et de la notification. Il conserve les quatre phases et les cas à un et quatre amonts du [banc initial](../spacing/README.md). Les adresses de documentation et la passerelle commune remplacent les amonts de BoardFrance uniquement en simulation.

| Mesure par profil sur 28 scénarios | [Avant](../spacing/results.csv) | [Après](results.csv) |
|---|---:|---:|
| Minimum SFD → SFD | 8,800 µs | 1,342179 s |
| Intervalles inférieurs à une seconde sur 56 | 15 | 0 |
| Scénarios avec au moins un intervalle trop court | 13 | 0 |
| Échecs avant le troisième SFD | 2 | 0 |
| NS en file après 4,2 s d’arrêt avant le premier départ | 3 | 1 |

Sur les deux profils, après une pause de 4,2 s avant le premier départ, le premier SFD est à 4 200 003 787 ns, le troisième à 6 884 361 787 ns et sa confirmation à 6 884 361 875 ns. L’expiration survient à 8 226 539 155 ns et la notification au front NET suivant. Avant correction, l’échec précédait le premier SFD de 173,468 ms. Après une pause de 1,5 s avant le troisième départ, le délai de réponse reste lui aussi entier. Ces dates correspondent à la phase de 7 ns du banc.

Pendant les périodes stables, le banc avance par paires de cycles NET avant chaque échéance et reprise. Il laisse le compteur ICMPv6 à zéro pendant l’attente du SFD. Les [simulations Verilator sans saut de cycle](exact/README.md) contrôlent séparément les deux premiers départs. Pour les huit relectures sans accélération, les départs restent espacés de 1,342179 s. Pour leur phase TX, NET confirme le SFD 75 ns plus tard. Le [contrôle de conformité historique](../spacing/assess.py) est inchangé. Il refuse les anciens résultats et accepte le nouveau relevé.

## Portée de la vérification

- Les [preuves SYS et NET](formal/README.md) établissent 112 assertions, 28 témoins et dix contrôles négatifs. Les [preuves du client](../client/README.md) retrouvent les 20 assertions par profil et neuf témoins sur le compact. La correspondance avec les broches MII repose sur les simulations et les contrôles de câblage. Les preuves locales ne forment pas une induction unique du top multihorloge.
- Deux campagnes supplémentaires répètent chacune les 56 scénarios après une perte de verrouillage avec [NS encore en file](reset-queued.csv) ou [délai déjà armé](reset-armed.csv). TX reste arrêté au-delà du délai initial du contrôleur de reset. Les registres de comptage et de retour sont effacés, le redémarrage attend TX et chaque nouvelle résolution reçoit trois confirmations, sans retour orphelin. Ces essais utilisent le reset commun du top.
- Les [16 scénarios de reprise](mii/README.md) couvrent entre autres une annonce provisoire avant le SFD, une annonce à l’échéance et la notification unique des quatre associations suivie d’une nouvelle résolution. Le quatrième départ appartient alors à une autre commande.
- Les [1 107 tests Rust](tests.csv) passent sur 59 suites, sans test ignoré, dont 149 sur le top scindé. Le filtre RFC recouvre 309 de ces résultats. Les cinq tests de la matrice R01 passent. Une seconde génération des deux profils a reproduit chaque fichier Verilog à l’octet près.
- Les [320 bancs Rust/Verilog](cosim.csv) passent sur 26 tests ciblés. Le [test du magasin](../../../../rtl/tests/tx_words32.rs) mêle NS, annonces, échos, datagrammes UDP et écritures abandonnées. Les 128 trames engagées réutilisent les 64 cases et seules les NS déclenchent un changement de niveau.
- Le [rejeu du magasin compact](store.txt) couvre la conservation des mots, les pointeurs entre domaines, la continuité de lecture, la vidange et le retour des confirmations. Les cinq groupes de preuves passent et les 22 altérations prévues sont détectées. La [preuve d’extraction des horodatages](../../../../tools/formal/tx_cookie.sh) passe aussi.
- Les contrôles de métadonnées des deux profils, les [33 canaux](../../r02-20270101/voisinage/channels.txt), les [preuves de service S01](../../r02-20270101/service.txt), les [69 assertions ICMP](../../r02-20270101/icmp/results.txt), les [contrôles KoD](../kod.txt) et les 34 tests Python des modèles retrouvent leurs résultats antérieurs.

Le résultat porte sur les tentatives d’une même résolution. La [campagne sur deux commandes indépendantes](../independent/README.md) a depuis mesuré 19,520 µs entre deux départs vers une même passerelle. La [garde par voisin](../guard/README.md) a ensuite corrigé ce cas en prolongeant le délai au retour du SFD. La progression exige le retour de TX et le traitement complet des trames. La mesure concerne le début d’émission, sans garantie de réception par le voisin. Aucun trafic réel, accès à la carte, routage Vivado ou nouvelle mesure de slices. Les chiffres de `83143b8` restent ceux du placement antérieur.

## Rejeu local

Depuis la racine du dépôt, reprendre les [prérequis du rapport initial](../README.md#rejeu-local). Les deux fichiers Verilog sont produits localement avec le même jeu privé de données de test. Le traitement Tcl s’arrête avant la synthèse. Le CSV contient l’empreinte de chaque profil. Pour une autre configuration, les empreintes peuvent différer.

```bash
set -euo pipefail
umask 077
R=docs/reports
H=$R/r02-nd6-20270101
G=$H/confirmed
D=$R/r02-20270101
mkdir -p out
export ND=$(realpath "$(mktemp -d out/nd-confirmed.XXXXXXXX)")
export CARGO_TARGET_DIR="$ND/build" CARGO_NET_OFFLINE=true TMPDIR="$ND"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden:${PYTHONPATH:-}"
unset PYTHONOPTIMIZE
bash "$H/profiles.sh" "$ND" "$KEYS"
C=$ND/rtl/arty_top.v
F=$ND/synth/rtl/arty_top.v
names=(results reset-queued reset-armed)
for i in 0 1 2; do
    csv=${names[$i]}.csv
    python3 "$G/measure.py" "$C" "$F" --workers 4 --restart "$i" >"$ND/$csv"
    python3 "$H/spacing/assess.py" "$ND/$csv"
    diff -u "$G/$csv" "$ND/$csv"
done
mkdir "$ND/exact" "$ND/client"
bash "$G/exact/run.sh" "$ND" "$ND/exact" | diff -u "$G/exact/results.csv" -
python3 "$G/mii/run.py" --workers 4 "$C" "$F" | diff -u "$G/mii/results.csv" -
python3 "$G/formal/store.py" "$C" "$F" "$ND/sys" | diff -u "$G/formal/store.txt" -
python3 "$G/formal/prove.py" "$C" "$F" "$ND/net" | diff -u "$G/formal/results.txt" -
python3 "$H/client/prove.py" "$C" "$F" "$ND/client" | diff -u "$H/client/results.txt" -
bash tools/formal/tx_cookie.sh "$C"
for proof in store cross continuity drain feedback; do
    echo "$proof"
    python3 "$R/store-20261231/$proof.py" "$C" "$ND/store/$proof"
done | diff -u "$G/store.txt" -
bash "$D/test.sh" "$ND"
python3 "$G/tests.py" "$ND/all.log" "$ND/rfc.log" | diff -u "$G/tests.csv" -
bash "$G/cosim.sh" "$ND" | diff -u "$G/cosim.csv" -
python3 "$R/rfc-20261230/matrix.py" --log "$ND/rfc.log" --sources "$SOURCES" --html "$HTML"
python3 "$R/rfc-20261230/test_matrix.py"
python3 "$D/registre.py" "$SOURCES"
```

Les commandes complémentaires pour les modèles Python, métadonnées, canaux, S01, ICMP et KoD sont dans le [rapport initial](../README.md#rejeu-local).
