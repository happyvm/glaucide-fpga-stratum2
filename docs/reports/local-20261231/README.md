# Lot 23 · Qualification du profil SFD le 31 décembre 2026

Révision de départ `9f79ff8`, circuit du [lot 21](../t3-path-20261231/README.md). Travail local sur le candidat SFD à quatre amonts et clés synthétiques. Aucun essai sur carte. Les sorties privées sont dans `out/local-20261231/`. La qualification temporelle porte sur le routage identifié ci-dessous. Le rejeu complet de la suite Rust sur Verilog reste ouvert.

## T01 · Timing après routage

Le [routage Vivado 2026.1](../cdc-20261230/route.tcl) du [profil scindé compact](profiles.csv) utilise 34 567 LUT, 41 770 FF, 14 010 slices sur 15 850 (88,39 %), 54 BRAM et 5 DSP. Par rapport au placement par défaut du lot 21, cela représente 111 slices de plus et 5 ps de moins en hold. Le changement d’ordre des instances suffit à modifier le placement. On ne peut pas attribuer cet écart à des fonctions ajoutées.

Le [script de validation](signoff.tcl) relit le nouveau checkpoint. Les [contrôles](signoff.py) passent sur 127 457 points de setup et de hold, à 100/50/25 MHz avec 50 ps d’incertitude de hold sur les trois horloges internes. Les 66 866 connexions sont routées. Aucun point interne non contraint. TNS et THS nuls.

| Modèle | WNS | WHS | Marge de largeur d’impulsion |
|---|---:|---:|---:|
| Lent | +0,951 ns | +168 ps | +3 ns |
| Rapide | +5,112 ns | +12 ps | +3 ns |
| Combiné | +0,951 ns | +12 ps | +3 ns |

Le [relevé détaillé](metrics.csv) distingue le calcul de T3 de la décision d’expiration. Le setup minimal va de `clock/acc[33]` à `tx_path/store/expire` à 100 MHz. Le hold minimal va de la mémoire de `time_network/cdc` à `c_chan/head[50]` à 50 MHz. Les 64 destinations de T3 ont au moins +1,495 ns de setup et +194 ps de hold. Sur les 195 destinations du canal de métadonnées, les minima sont +17,971 ns et +76 ps.

Les [onze broches MII](io.tsv) sont vérifiées dans les deux sens temporels. La [fiche TI SNLS250E, pages 12 et 16](https://www.ti.com/lit/ds/symlink/dp83848j.pdf#page=16) confirme le front montant TX à 100 Mbit/s, setup 10 ns et hold 0 ns. La note 12 concerne le mode 10 Mbit/s. En RX, le délai de sortie du PHY est de 10 à 30 ns.

| Groupe | Setup minimal | Hold minimal |
|---|---:|---:|
| RX | +6,299 ns | +10,425 ns |
| TX | +20,645 ns | +2,857 ns |

Une analyse supplémentaire après écriture de l’image, avec 1 ns de pénalité dans chaque sens sur les délais externes, donne notamment +5,299 ns en setup RX et +1,857 ns en hold TX. Cette pénalité est une hypothèse de sensibilité. Le délai des pistes et la variation du PHY restent à mesurer.

Le [schéma Digilent Arty A7 E.0, feuilles 6 et 7](https://digilent.com/reference/_media/reference/programmable-logic/arty-a7/arty_a7_sch.pdf#page=6) relie CFGBVS et VCCO_0 au 3,3 V. Le script applique `CFGBVS VCCO` et `CONFIG_VOLTAGE 3.3` uniquement en mémoire sur ce checkpoint. Le contrôle de génération ne signale plus CFGBVS-1. Les onze avertissements restants visent les registres des [cinq DSP](dsp.tsv). Les marges des chemins passant par leurs sorties sont au minimum de +1,495 ns en setup et +257 ps en hold. Ajouter des étages changerait la latence du chemin de prédiction et de la sélection. Aucun ajout sur cette image.

Les exceptions portent sur l’UART asynchrone, la gestion PHY et les groupes MII indépendants. MDIO entre par deux étages, MDC à 1 MHz laisse 50 cycles SYS par demi-période et la commande de reset est un niveau lent. Le rapport des [chemins exclus](cross.tsv) donne les délais des données, sans garantie de setup ou de hold asynchrone. L’horloge de référence du PHY est déclarée en sortie de l’ODDR. Les six paires ignorées correspondent à des chemins inexistants. Le [contrôle des contraintes](../qualification-20261231/timing.py) vérifie les huit horloges, les exceptions et neuf chemins de hold. Il détecte les sept altérations de contrôle. Les [dix autres contrôles négatifs](test_signoff.py) vérifient les rapports de validation. Le contrôle initial acceptait une contradiction entre le sommaire et le détail des points sans contrainte. Il exige désormais deux décomptes nuls. Les trois TIMING-28 viennent de références aux horloges dérivées, dont le contrôle relit les périodes et incertitudes. Les 57 SYNTH-6 et quatre SYNTH-10 signalent des mémoires et multiplicateurs à surveiller. Leurs chemins synchrones sont inclus dans la vérification aux deux coins.

**T01 est validé pour ce bitstream local.** Tout changement de sources générées, d’image ou de contraintes impose de refaire cette vérification avant livraison. La marge de 12 ps ne se transpose pas à un autre placement. Les [résultats](signoff.txt) ne comprennent aucune mesure sur piste ni vérification analogique du PHY. M02 reste nécessaire.

| Fichier local | SHA-256 |
|---|---|
| `order/route/post_route.dcp` | `76f2ddf9335495cc330b87f39c24bbd0355e9a5f4e8eadfd4a30bfbab436c6ed` |
| `order/final/arty_sfd.bit` | `ea3d81d9b43c8cce5c02f12cebd5a3ef8b37619d811a099a4ec54b5ece23510d` |

## T02 et P02 · Traversées d’horloge

- **CDC-26.** Les [deux FIFO de quatre entrées](events.py) passent par ABC PDR hors reset. Le [moniteur](events.svh) vérifie que lecture et écriture acceptées ne visent jamais la même case, suit l’ordre des bits, la capacité et les pointeurs Gray. Une écriture sur la case de lecture à vide reste possible, avec sortie invalide. Quatre témoins et trois altérations détectées par FIFO. Cette preuve numérique ne mesure pas la métastabilité.
- **TX vers NET.** Le [suivi des fronts](ticks.py) utilise les deux horloges du module généré. Les cinq assertions passent par ABC PDR, avec trois témoins et trois altérations détectées. Le [moniteur](ticks.svh) admet les deux ordres de libération des resets et les pauses. Il suppose au plus un front TX actif par intervalle NET en service. Un [deuxième moniteur](tick_reset.svh) autorise les réassertions indépendantes et les pauses sans hypothèse sur le rapport des horloges. Il prouve que le signal observé correspond aux changements de parité échantillonnés et que le reset NET efface le retard accumulé. Les trois témoins sont atteints et les trois mutations de reset sont détectées. Deux transitions entre échantillons peuvent se compenser. Cette preuve ne garantit donc pas un comptage exact à cadence arbitraire.
- **CDC-15.** La [preuve du pointeur](restart.py) compose le magasin TX et le contrôleur de reset avec la garde réelle de 160 cycles. Les horloges SYS, RX et TX sont libres. Les deux autres sorties du contrôleur ne participent pas à cette preuve. Le pointeur de commit proposé et le signal de lecture sont abstraits. Le [moniteur](restart.svh) vérifie le retour à zéro à la reprise et la correspondance des transferts pendant le service. ABC PDR passe sans imposer le calendrier des témoins. Le scénario borné capture `0x123` en TX au pas 366, interrompt le transfert de `0x321` avec TX arrêté, attend encore au pas 710 et vérifie le transfert de `0x456` au pas 778. Le témoin initial partait de zéro, ce qui masquait la suppression de l’attente de l’acquittement. Les trois variantes fautives échouent désormais aux pas 385 (absence d’effacement), 709 (reprise prématurée) et 354 (mauvais pointeur).
- **PDRC-190.** Les trois avertissements concernent le passage de `pending[1]` à `local_reset[0]` dans le [contrôleur](../../../rtl/hdl/arty_reset.v). Les bascules à prépositionnement asynchrone et les bascules à entrée D synchrone ont des commandes distinctes. Les deux étages de chaque paire partagent une slice. Les paires sont voisines. Le reste du circuit lit uniquement le deuxième étage de sortie. Au relâchement synchrone, les marges de hold sont de +115, +172 et +171 ps pour le verrouillage, RX et TX. On conserve les deux étages de sortie pour filtrer l’assertion asynchrone. Cette justification est propre au placement.
- **Bus et synchroniseurs.** Le rapport synthétique classe 3 368 points sûrs, zéro dangereux ou inconnu. Le rapport détaillé dénombre 15 CDC-3, huit CDC-6, quatre CDC-9, onze CDC-15 et un CDC-26. Les huit bus CDC-6 sont les six pointeurs RX, le pointeur de lecture TX (bit de poids fort classé séparément, identique en binaire et en Gray) et la phase Johnson. Sur onze groupes, le skew maximal mesuré est de 1,223 ns. Les 82 chemins asynchrones internes recensés par sens d’analyse ont au plus 2,037 ns de délai de données, sous la période minimale de 10 ns. Le contrôle est effectué après routage. Les groupes asynchrones ne garantissent pas ce résultat au prochain placement.
- **Capture du commit.** Les onze bits de `cx` sont lancés avec `hreq`, puis maintenus jusqu’au retour de l’acquittement. Les données arrivent en 1,404 ns au plus. Deux étages de synchronisation de la demande précèdent la capture de `cpt` à 25 MHz. Le skew du groupe incluant la demande est de 1,183 ns.

### Deux fronts de capture distincts

Le [banc du magasin TX](capture.sv) fait varier séparément la phase et le SFD d’un front SYS à l’entrée des synchroniseurs. Il impose une seule tête éligible sans retrait ni quarantaine. Les [92 résultats](capture.csv) concordent sur les profils compact et complet. Le comparateur de cadence lit le retard avant la mise à jour des registres. Au front qui détecte la phase, l’accumulateur retranche trois cycles. Sans transition il ajoute un cycle. Cela explique les seuils observés.

| Retard phase | Retard SFD | Premier retard cumulé annulé en mode cadence | Décalage de l’heure échantillonnée |
|---:|---:|---:|---:|
| 0 | 0 | 9 cycles | 0 |
| 1 | 0 | 9 cycles | 0 |
| 0 | 1 | 12 cycles | 43 unités NTP |
| 1 | 1 | 8 cycles | 43 unités NTP |

Pour une réponse classique, la comparaison porte directement sur le temps capturé. Un front SYS supplémentaire déplace la fenêtre d’environ 10 ns. La phase seule ne change pas la décision classique dans ces essais.

Le [rejeu du profil MII complet](edges.py) reprend les deux phases et les interruptions `edge80` et `edge90` du [banc de précision](../tx-accuracy-20261230/repeated/README.md). Il décale la première capture dans trois copies temporaires du Verilog, avec une quatrième copie inchangée comme référence. Le calcul de T3, le créneau du SFD et l’accumulateur lu à ce front restent identiques. Les [160 observations NTP](edges.csv) couvrent 40 réponses classiques dans chacune des quatre configurations. Le contrôle vérifie les symboles MII, les retraits, les confirmations et la récupération.

- Sans décalage du SFD, 35 réponses complètes et 5 annulations. Erreur absolue maximale sur les réponses transmises de 408 unités NTP (94,995 ns).
- Avec le SFD décalé d’un front, 33 réponses complètes et 7 annulations. Le maximum transmis tombe à 366 unités (85,216 ns). Deux réponses supplémentaires laissent un préfixe de 18 demi-octets malgré un écart inférieur à 100 ns au lancement. Il s’agit du créneau 4 à la phase 8 ns sous `edge80` et du créneau 1 à la phase 21 ns sous `edge90`. Les décalages de T3 sont respectivement de −408 et −407 unités.
- Les quatre groupes ne transmettent aucune réponse complète au-delà de 100 ns dans cet échantillon. Le décalage de phase seul ne modifie aucun des 40 résultats.

Le [banc entrelacé](interleave.py) effectue trois échanges IPv6 sur le profil scindé compact avec son magasin TX et son MAC. Il attend la fin de l’initialisation, réutilise le T2 du premier échange, puis vérifie que le T3 de la réponse entrelacée correspond au SFD précédemment confirmé. Il ajoute de 8 à 12 intervalles de 10 ns avant le deuxième SFD. Les deux phases donnent les mêmes seuils que le banc isolé.

| Échantillon décalé d’un front | Réponses entrelacées complètes sur 10 | Réponses annulées sur 10 |
|---|---:|---:|
| Aucun | 2 | 8 |
| Phase seule | 2 | 8 |
| SFD seul | 8 | 2 |
| Phase et SFD | 0 | 10 |

Dans les [40 essais](interleave.csv), une réponse complète contient 244 demi-octets. L’annulation en laisse 18, sans confirmation. Le troisième échange en mode classique réussit à chaque fois. Un retard du lancement courant de 110 ns en mode entrelacé ne représente pas une erreur de 110 ns sur le T3 du paquet précédent.

**T02 et S02 restent ouverts.** Ces essais imposent une capture relative. Ils ne mesurent ni sa probabilité sur carte ni le temps moyen entre défaillances. La décision fondée sur la cadence varie selon l’alignement des captures. Avant toute correction du circuit, vérifier une référence de cadence commune au SFD et au pointeur de tête, y compris lors de la reprise TX et d’une quarantaine. Il reste à qualifier les deux signes d’erreur T3 à la limite des 100 ns avec une référence indépendante. La logique d’expiration reste inchangée.

## U01 · Diagnostic de la simulation

Compilation locale réussie, inventaire de 1 086 cas. La campagne interrompue a écrit 181 lignes, dont 166 succès stricts, un succès avec qualification de ready, 12 tests hôte et deux divergences. Les 905 autres cas n’avaient aucun verdict à l’arrêt. Les journaux sont conservés dans `out/local-20261231/replay/full.fnmougo4/`.

| Banc top_split32 | Premier écart de tx_frames_data | Attendu | Observé |
|---|---:|---|---|
| gigabit_interleaves_arp_ndp_and_echo_with_ntp | 3 470 | 100 | 230 |
| gigabit_matches_ntp_replies_to_each_link_local_global_and_routed_request | 2 474 | 338 | 68 |

Les deux cas gigabit utilisent une interface simulée hors cible v1. Le premier écart apparaît dans les octets de contrôle UDP. Le décodage isole T3 et les contrôles qui en dépendent. Dans l’ancien ordre de simulation, le calcul de latence lisait la longueur FCS précédente et le serveur lisait la latence précédente. Dans le Verilog, les deux liaisons sont combinatoires. Les canaux de trames sont enregistrés.

Le cas MII accéléré `server_answers_while_client_polls` révèle un second décalage. Lors de la collision avec le sondage IPv4, le routeur Rust lit son accord un cycle NET trop tard. Le Verilog retient 15 cycles d’attente. T3 diffère de 858 993 unités NTP, soit un cycle NET avec une horloge accélérée 10 000 fois. Retarder uniquement `poll4` d’un cycle dans une copie temporaire du Verilog suffit à reproduire les 42 408 pas de Rust. Ce délai expérimental n’est pas appliqué au projet.

Le [modèle Rust](../../../rtl/src/top_split32.rs) publie désormais la réservation issue des registres, évalue les arbitres, puis le routeur, la latence et le serveur. Il compare à chaque front la réservation publiée à la sortie du routeur. Le [banc](../../../rtl/tests/support/split_client_cases.rs) exige le crédit au front exact de fin FCS. L’[analyse structurelle](order.py) vérifie les empreintes des cinq profils. Les deux profils non scindés sont identiques au lot 21. Pour les trois autres, seuls l’ordre des instances et la numérotation des fils de constantes diffèrent. Aucune modification de TxHDL.

L’[inventaire par nom](../inventory-20261230/inventory.py) confirme 1 086 succès Rust sur cette révision. Les 1 085 tests ordinaires incluent les 149 tests du profil scindé. Le test long à ±500 ppm a été exécuté séparément sur 200 millions de cycles. Les six suites Python totalisent 233 succès, auxquels s’ajoutent les quatre tests de la matrice RFC. Son empreinte de sources est actualisée, avec les mêmes scénarios et correspondances. Clippy termine sans erreur sur la bibliothèque et le banc `top_split32`. Les listes de messages d’avertissement correspondent à celles de `9f79ff8` avec les mêmes options, 49 pour la bibliothèque et 34 pour le banc. Les 83 avertissements restent à traiter séparément.

Les [huit scénarios ciblés](replay.csv) passent sur 30 traces, sans exception sur `ready`. Les compteurs de la première campagne ne sont pas cumulés avec ce rejeu. U01 reste ouvert jusqu’au rejeu global et à la revue des exceptions.

## Reproduction locale

Exécuter à la racine du dépôt avec les outils locaux du projet. Les sorties de Vivado et les traces restent sous `out/`. Le mode `timing` compare le placement de référence et demande une nouvelle revue en cas de variation.

```bash
set -euo pipefail
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden" CARGO_NET_OFFLINE=true
export CARGO_PROFILE_RELEASE_OPT_LEVEL=1 CARGO_PROFILE_RELEASE_CODEGEN_UNITS=256
root="$PWD"
r="$root/docs/reports"
z="$r/local-20261231"
mkdir -p out
w=$(mktemp -d "$root/out/local.XXXXXXXX")
cargo build --release --offline --locked -p ntp_fpga --bin top_gen
python3 "$r/tx-expiry-20261230/profiles.py" "${CARGO_TARGET_DIR:-target}/release/top_gen" "$w/profiles" >"$w/profiles.csv"
diff -u "$z/profiles.csv" "$w/profiles.csv"
if [[ -n ${REFERENCE_PROFILES:-} ]]; then
    python3 "$z/order.py" "$REFERENCE_PROFILES" "$w/profiles"
fi
top="$w/profiles/rtl/arty_top.v"
bash "$r/qualification-20261231/run.sh" checks
cargo clippy --release --offline --locked -p ntp_fpga --lib --test top_split32 --no-deps
cargo test --release --offline --locked -p ntp_fpga --no-fail-fast >"$w/all.log" 2>&1
cargo test --release --offline --locked -p ntp_fpga --test clock_disc -- --ignored >"$w/long.log" 2>&1
python3 "$r/inventory-20261230/inventory.py" --candidate "$w/all.log" "$w/long.log"
bash "$z/replay.sh" "$w/strict" | diff -u "$z/replay.csv" -
python3 "$z/events.py" "$top" "$w/events"
python3 "$z/ticks.py" "$top" "$w/ticks"
python3 "$z/restart.py" "$top" "$w/restart"
for profile in rtl full; do
    iverilog -g2012 -s capture -o "$w/capture" "$w/profiles/$profile/arty_top.v" "$z/capture.sv"
    vvp "$w/capture" | diff -u "$z/capture.csv" -
done
python3 "$z/edges.py" "$top" "$w/edges" | diff -u "$z/edges.csv" -
python3 "$z/interleave.py" "$top" "$w/interleave" | diff -u "$z/interleave.csv" -
(
    cd "$w"
    vivado -mode batch -nojournal -nolog -source "$r/cdc-20261230/route.tcl" -tclargs "$w/profiles/rtl" "$w/route" --sfd-latency
    vivado -mode batch -nojournal -nolog -source "$r/vivado-20261230/paths.tcl" -tclargs "$w/route/post_route.dcp" "$w/paths"
    vivado -mode batch -nojournal -nolog -source "$z/signoff.tcl" -tclargs "$w/route/post_route.dcp" "$w/final"
)
bash "$r/qualification-20261231/run.sh" timing "$w"
```
