# R02 · Une seconde entre toutes les sollicitations IPv6 du même voisin

**1er janvier 2027. Critère de cadence ND6 satisfait hors carte.** La v1 impose une seconde entre deux départs de sollicitations de voisin (NS) visant le même prochain saut IPv6. Cette règle couvre aussi deux résolutions indépendantes. Sur le scénario à quatre amonts avec reprise TX à 79 s, Verilator mesure **1,218751080 s** entre les deux délimiteurs de début de trame (SFD), contre [19,520 µs avant correction](../independent/exact/README.md). La seconde résolution aboutit bien à une émission. Le rejeu des deux anciens profils à 79 s avec le même banc Icarus retrouve les 19,520 µs.

La [RFC 4861 §7.2.2](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.2.2) traite des retransmissions en attente de réponse. Le [§7.3.3](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.3.3) impose aussi cette limite à toutes les sollicitations du même voisin, y compris après un succès. La v1 conserve la [valeur par défaut de RetransTimer](https://www.rfc-editor.org/rfc/rfc4861.html#section-10). La [fiche ipv6-72](../../r02-20270101/registre.md#rfc-4861) porte sur les quatre associations statiques du profil scindé, à fréquence nominale et sans reset entre les départs.

## Pourquoi l’apprentissage précoce posait problème

Le client armait ses compteurs à l’admission de la commande de résolution. Pendant un arrêt TX, une annonce valide pouvait fournir une adresse MAC provisoire, permettre le dépôt d’une sonde NTP et terminer la résolution. Les compteurs et l’entrée provisoire pouvaient ensuite expirer avant le départ de la NS. L’association suivante retrouvait la passerelle libre dès la confirmation du SFD précédent.

- [ICMPv6](../../../../rtl/src/icmpv6_32.rs) publie sur NET le niveau `nd_flight` du registre `in_flight`. Il reste actif du transfert du dernier mot de chaque NS au retour synchronisé de son SFD, même si une annonce a déjà mis fin à l’attente de réponse.
- Le [client](../../../../rtl/src/ntp_client32.rs) conserve dans `nd_held` les quatre bits du groupe de cette NS. Le groupe rassemble toutes les associations IPv6 dont le prochain saut complet est identique. Un amont directement sur le lien et un amont routé par celui-ci partagent donc leur garde. Une autre commande peut prendre `nd_active` sans modifier ce masque.
- Chaque bit maintenu recharge le compteur existant de son association, jusqu’au premier front NET suivant la confirmation inclus. Le rechargement prévaut sur un débordement simultané du diviseur. La rotation ignore les associations encore protégées. Une lecture réussie dans le cache permet toujours d’émettre une sonde NTP.
- Le [top scindé](../../../../rtl/src/top_split32.rs) et le [top natif](../../../../rtl/src/top_native32.rs) utilisent une liaison locale dans le domaine du client. Ce changement ajoute quatre bits d’état logique au client. Le [routage sous Vivado](../floor39/README.md) distingue les profils avec et sans amont IPv6.

## Borne entre les départs

| Paire de NS consécutives du même voisin | Délai imposé à 50 MHz après le retour du SFD précédent |
|---|---|
| Relance dans la même résolution | Le [temporisateur ICMPv6](../confirmed/README.md) attend 2²⁶ fronts avant de lancer une relance, soit 1,342177280 s. |
| Nouvelle résolution, après succès ou abandon | Le compteur rechargé à 8 attend huit débordements du diviseur de 23 bits. Même si le premier arrive dès le front suivant, il reste sept périodes entières, soit **1,174405120 s** au minimum. |

Le SFD précédent précède sa confirmation. La nouvelle commande doit être admise avant le départ suivant. Le temps de traversée et l’attente en file allongent donc ces deux bornes. Un apprentissage avant le retour, le passage par une autre cible, l’expiration du cache et un changement d’heure NTP ne raccourcissent pas le délai. Avec le paramétrage à 100 MHz, le compteur à 15 garantit quatorze périodes entières. Le calcul suppose le diviseur de production (`RESOLUTION_SIM_SHIFT = 0`). La qualification MII ci-dessous concerne NET à 50 MHz.

Sur chacun des deux profils générés, les [44 assertions par induction](formal/README.md) relient la cible au masque et établissent le décompte sur le client et sur l’assemblage client, file et ICMPv6. Sur le compact, cinq témoins sont atteints et quatre modifications fautives sont détectées. Les [preuves du producteur](producer.txt), du [magasin SYS](../confirmed/formal/store.txt) et des [résultats de résolution](client.txt) ont aussi été rejouées. Elles supposent pour la composition que les retours du MAC correspondent aux NS parties et restent ordonnés. La vérification ne borne pas le temps de reprise de TX, ne couvre aucune reconfiguration dynamique et ne garantit aucun espacement à travers un reset. Les simulations MII observent les départs du Verilog avant synthèse.

## Mesures et contrôles

| Banc | Résultat |
|---|---|
| [Icarus, résolutions indépendantes](results.csv) | Sur 24 scénarios avec un, deux ou quatre amonts, 10 écarts sous la seconde avant correction et aucun après. Minimum de 1,187499360 s. Les demandes devenues nécessaires avant ou après le premier départ sont toutes servies. |
| [Verilator, résolutions indépendantes](exact/README.md) | 28 relectures sur sept dates de reprise. Minimum de **1,184969960 s**. La frontière précédente à 999 999 960 ns donne 1 187 499 920 ns. La quatrième NS part dans les 28 cas. |
| [Icarus, réussite à la deuxième ou troisième tentative](retries.csv) | Sur les deux profils, TX s’arrête à 71 s ou à 72 s, puis reprend à 79 s. L’annonce arrive avant le SFD de la relance. La MAC expire à 77 s ou à 78 s. Les quatre intervalles jusqu’à la NS de la résolution suivante valent **1,218751200 s**. |
| [Icarus, deux voisins](other/README.md) | Sur quatre scénarios, la demande pour `fe80::42` entre en file pendant l’attente du SFD de `fe80::1`. Les deux NS partent à 19,520 µs d’intervalle et les compteurs évoluent séparément. |
| [Icarus, trois tentatives](three.csv) | Les 56 scénarios conservent leurs instants, avec un minimum de 1,342179 s entre départs et aucun abandon anticipé. Les 112 relectures avec reset en file ou temporisateur armé reproduisent aussi les résultats précédents. |
| [Verilator, relances sans accélération](intra.csv) | Les huit relectures du [banc sans saut de cycle](../confirmed/exact/README.md) donnent 1,342179 s entre les deux premiers départs. Les instants et les empreintes des trames restent identiques. |
| [Icarus, reprise des sondes](mii.csv) | Les 16 scénarios conservent les mêmes départs, notifications et apprentissages que le [banc précédent](../confirmed/mii/README.md). |
| [Suite Rust](tests.csv) | 1 109 tests passent sur 59 suites, sans échec ni test ignoré. Le filtre RFC recouvre 309 de ces résultats. Les cinq contrôles de la matrice passent. |
| [Co-simulation Rust/Verilog](cosim.csv) | 336 bancs passent sur 28 tests ciblés. Les deux nouveaux [tests client](../../../../rtl/tests/ntp_client.rs) utilisent un diviseur accéléré, trois phases d’horloge et des associations directes ou routées. |

Les bancs de longue durée sautent les plages inactives en conservant la phase des compteurs. Les [bancs Icarus](../independent/pair.sv) et [Verilator](exact/README.md) utilisent des fenêtres de simulation différentes. Sur la reprise à 79 s avec quatre amonts, Icarus mesure 1,218751040 s et Verilator 1,218751080 s, à un front TX près. Le minimum mesuré dépend de la phase et de la prochaine consultation du client. Il ne remplace pas la borne du compteur.

Une seconde génération des deux profils reproduit les fichiers Verilog à l’octet près. Les 34 contrôles des modèles Python, les métadonnées des deux profils, les preuves KoD et ICMP, les canaux et les contrôles S01 passent. Ces vérifications fonctionnelles et le [routage ultérieur](../floor39/README.md) se déroulent hors carte et sans trafic réel.

## Rejeu local

Depuis la racine avec les [outils du projet](../../r02-20270101/README.md#vérifications-et-rejeu). `KEYS` désigne le fichier privé de données synthétiques du profil. Les empreintes de génération dépendent de ce fichier. `SOURCES` et `HTML` désignent les copies locales des 33 RFC.

```bash
set -euo pipefail
umask 077
R=docs/reports
H=$R/r02-nd6-20270101
A=$H/independent
G=$H/confirmed
Z=$H/guard
D=$R/r02-20270101
mkdir -p out
export ND=$(realpath "$(mktemp -d out/nd-guard.XXXXXXXX)")
export CARGO_TARGET_DIR="$ND/build" CARGO_NET_OFFLINE=true TMPDIR="$ND"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden:${PYTHONPATH:-}"
unset PYTHONOPTIMIZE
bash "$H/profiles.sh" "$ND" "$KEYS"
C=$ND/rtl/arty_top.v
F=$ND/synth/rtl/arty_top.v
python3 "$A/run.py" --guarded --workers 6 "$C" "$F" >"$ND/independent.csv"
python3 "$A/assess.py" "$ND/independent.csv"
diff -u "$Z/results.csv" "$ND/independent.csv"
python3 "$A/run.py" --guarded --retries --workers 2 "$C" "$F" | diff -u "$Z/retries.csv" -
python3 "$Z/exact/run.py" --workers 4 "$ND" "$(mktemp -d "$ND/exact.XXXXXXXX")" | diff -u "$Z/exact/results.csv" -
python3 "$Z/other/run.py" "$ND" "$(mktemp -d "$ND/other.XXXXXXXX")" | diff -u "$Z/other/results.csv" -
python3 "$G/mii/run.py" --workers 4 "$C" "$F" | diff -u "$Z/mii.csv" -
names=(results reset-queued reset-armed)
for i in 0 1 2; do
    csv=${names[$i]}.csv
    python3 "$G/measure.py" "$C" "$F" --workers 4 --restart "$i" >"$ND/$csv"
    python3 "$H/spacing/assess.py" "$ND/$csv"
    diff -u <(cut -d, -f1,3- "$G/$csv") <(cut -d, -f1,3- "$ND/$csv")
done
diff -u "$Z/three.csv" "$ND/results.csv"
mkdir "$ND/intra" "$ND/client"
bash "$G/exact/run.sh" "$ND" "$ND/intra" | diff -u "$Z/intra.csv" -
python3 "$Z/formal/prove.py" "$C" "$F" "$ND/guard" | diff -u "$Z/formal/results.txt" -
python3 "$H/client/prove.py" "$C" "$F" "$ND/client" | diff -u "$Z/client.txt" -
python3 "$G/formal/store.py" "$C" "$F" "$ND/sys" | diff -u "$G/formal/store.txt" -
python3 "$G/formal/prove.py" "$C" "$F" "$ND/net" | diff -u "$Z/producer.txt" -
bash "$D/test.sh" "$ND"
python3 "$Z/tests.py" "$ND/all.log" "$ND/rfc.log" | diff -u "$Z/tests.csv" -
bash "$Z/cosim.sh" "$ND" | diff -u "$Z/cosim.csv" -
python3 "$R/rfc-20261230/matrix.py" --log "$ND/rfc.log" --sources "$SOURCES" --html "$HTML"
python3 "$R/rfc-20261230/test_matrix.py"
python3 "$D/registre.py" "$SOURCES"
```

Les [preuves de la garde](formal/README.md) détaillent le contrôle du raccordement, les témoins et les contre-épreuves. Les contrôles complémentaires sont décrits dans les [rapports sur les canaux et S01](../README.md#rejeu-local) et sur le [magasin TX](../confirmed/README.md#rejeu-local).
