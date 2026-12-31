# S02 et D02 · Prise du SFD au lancement

**Sur le profil scindé, le magasin TX date désormais le départ au front qui place le dernier quartet du SFD sur MII.** Une suspension de TX immédiatement après ce front ne fausse plus le T1 client ni le T3 entrelacé suivant dans les essais. L’écart mesuré avant correction pouvait atteindre la durée de l’arrêt. Cette correction ne peut pas réécrire un T3 classique déjà signé si l’émission s’arrête avant le départ.

Ce douzième lot compare deux candidats locaux. La [v3](../tx-latency-20261230/README.md) introduit la réservation et le calcul du délai en file. La v4 avance la prise du SFD de 40 ns et adapte sa compensation. Les essais utilisent le Verilog généré à partir du projet et des clés de test synthétiques. Aucun essai physique n’est inclus.

## Origine et correction

Le [MAC](../../../rtl/src/mii_tx.rs) présente quinze quartets `0x5` avant le quartet `0xD` qui termine le SFD. Le registre `o_sfd` accompagne ce dernier sur les broches. Le [magasin](../../../rtl/src/tx_words32.rs) lisait cette marque au front TX suivant. Un arrêt de 100 µs entre les deux fronts décalait la prise d’autant, même si les horloges système et réseau continuaient de tourner.

Le MAC du [profil scindé](../../../rtl/src/top_split32.rs) fournit maintenant au magasin la condition `pre_sfd` qui charge les registres de sortie. Le magasin la prélève dans le même domaine TX, au front de lancement. La bascule enregistrée `t_sfd` traverse toujours vers le domaine système. Aucun chemin combinatoire vers une autre horloge n’est ajouté. Le troisième front système qui suit le lancement déclenche la lecture de l’accumulateur. La compensation fixe de deux cycles de 10 ns vaut 86 unités de fraction NTP. La phase de l’horloge et la quantification restent à mesurer séparément.

Le [contrat de type](../../../rtl/src/top.rs) impose le choix de la marque au niveau de l’assemblage. Sur le serveur seul et le profil natif non scindé, la marque reste enregistrée et la compensation reste de 60 ns, soit 258 unités. Le [comparateur des cinq profils](profiles.py) reconstruit uniquement les affectations attendues, puis exige l’égalité octet par octet du Verilog entier. Les [empreintes](profiles.csv) incluent les trois profils scindés. La configuration des horloges, les canaux, les étiquettes et l’acquittement de la confirmation restent inchangés.

## Mesures et contrôles

| Essai | Résultat simulé |
|---|---|
| [Arrêt après SFD](stall/README.md) | 24 scénarios, 48 réponses NTP dont 30 signées et 6 échos. Les six réponses entrelacées reprennent exactement la valeur de l’accumulateur au départ précédent aux phases 8 et 21 ns. |
| [Sonde amont IPv4](t1/README.md) | Sur les 40 phases entières de TX, T1 est identique bit pour bit avec et sans arrêt de 100 µs. Écart au temps simulé de −4,240 à +4,807 ns. |
| [Matrice et rafales](traffic.csv) | Les 62 lignes de latence et d’arbitrage restent identiques. Dans les 95 trames mixtes, les 96 trames à trois périodes TX et les 32 scénarios de concurrence amont, les instants de départ restent inchangés. Les écarts de T1 ou T3 mesurés bougent au plus de 0,233 ns. |
| [Historique entrelacé](history.csv) | Sur 1 006 trames, 428 réponses serveur dont 172 utilisations de l’historique. Chaque T3 historique reproduit la confirmation attendue. La capture avance de 40 ns. Les 20 cas de vieillissement et les 24 resets gardent les résultats attendus. |
| [Garde de fin de mois](guard.sh) | Les deux profils conservent les 92 scénarios TX et 57 scénarios d’entrée chacun. Le calendrier, la commande, la reprise et les réponses RATE concordent avec les résultats du [dixième lot](../tx-guard-20261230/README.md). |
| [Co-simulation](cosim.csv) | Sept traces Rust/Verilog pour quatre tests du MAC et du magasin, avec les deux conventions de SFD, le passage par zéro et les identités client et serveur. |

Le [décompte par nom](../inventory-20261230/README.md) confirme 1 058 réussites ordinaires, dont 148 tests multihorloges, et le test long du compteur, soit 1 059 tests Rust. Les 226 tests Python réussissent. Le contrôle des contrats conserve 18 avertissements et ne relève aucune erreur. Clippy ne relève aucune erreur. Ses 269 avertissements, dont 74 de type `duplicate_mod`, se répartissent comme au lot précédent.

Les [quatre essais Rust multihorloges](latency.csv) mesurent un écart absolu maximal de 20,023 ns à vide et 88,9 ns dans les rafales. Les 16 T3 entrelacés restent entre +4,889 et +5,122 ns du départ précédent. Les 16 mesures du T1 client donnent +4,89 à +5,12 ns. Ce banc mesure le temps au pas du simulateur Rust. La comparaison du banc Icarus utilise les symboles aux broches et la confirmation du magasin.

Le [banc de trafic](traffic.py) vérifie toutes les colonnes des mesures précédentes et conserve le seuil de 100 ns pour les scénarios sans suspension ni saut. Le [rejeu des historiques](history.py) exige la même répartition des succès, rejets et promotions. Les cas de vieillissement hors passage d’ère déplacent ensemble le T2 et le cookie d’un jour, pour rester hors de la garde de juin du banc d’origine.

## Portée de la preuve

- Le [MAC seul](mac/README.md) passe 31 assertions par PDR, 13 témoins et huit mutations détectées. Un reset synchrone au front de lancement annule la sortie.
- La [prise et la résolution du magasin](store/README.md) passent 26 assertions multihorloges par PDR. L’induction sur le chemin jusqu’au MII vérifie 78 assertions avec interruptions d’alimentation du flux et 82 en alimentation continue. Cinq mutations sont détectées.
- La prise au lancement protège la date contre une pause après le SFD. La fin de trame et la confirmation de succès attendent encore la reprise de TX. La simulation numérique ne prédit pas la réaction du PHY à l’interruption d’une trame.

## Deux risques à la fin de ce lot

Le [lot suivant](../tx-expiry-20261230/README.md) traite les arrêts avant le SFD et précise la limite en cas de saturation du magasin.

**Avant le SFD.** Si TX s’arrête après validation mais avant le départ, le T3 classique de la réponse signée peut précéder le SFD de 100,005 µs pour un arrêt de 100 µs. Il faut définir à quel moment une trame déjà validée peut être abandonnée sans erreur de correspondance avec son identifiant ou la trame suivante.

**Lors d’un saut d’heure.** Les [24 commandes de ±1 s](jump/README.md) distinguent le saut après validation et avant le départ, celui qui se produit entre départ et lecture de l’heure et celui qui arrive au front de capture ou après. Huit altèrent T3 et huit autres la confirmation. Aucune des 24 réponses suivantes ne réutilise la valeur de l’ancienne génération en alarme. Les [six reprises en strate 2](jump/README.md#après-resynchronisation) excluent aussi cette valeur. Le mode entrelacé reprend lorsque les nouveaux T2 dépassent le dernier T2 mémorisé. Le positionnement de T2, la réaction aux sauts non annoncés et les marges physiques des traversées restent ouverts.

## Rejeu

Depuis la racine du dépôt, disposer des dépendances Rust en cache, de Python, Icarus, OpenSSL et des outils du [rejeu de traces](../../../tools/cosim/README.md). Pour les contrôles formels, suivre les notices du [MAC](mac/README.md) et du [magasin](store/README.md). Les [adaptations des moniteurs](prepare.py) ont lieu dans une copie temporaire. Elles préservent les rapports antérieurs. On vérifie le dernier quartet aux broches en utilisant `o_sfd` et la séquence de symboles pour que le nouveau signal d’anticipation ne serve pas lui-même de référence.

```bash
set -euo pipefail
export CARGO_BUILD_JOBS=2 RUST_TEST_THREADS=3 PYTHONDONTWRITEBYTECODE=1
d=docs/reports/tx-launch-20261230
work=$(mktemp -d)
cargo build --release --offline --locked -p ntp_fpga --bin top_gen
python3 -c 'for i in range(1,1025): print(f"{i} AES128 HEX:{i:032x}")' > "$work/synthetic.keys"
options=(--with-client --native32 --split-clocks --fr-upstream)
target/release/top_gen "$work/rtl" "${options[@]}" "--cmac-server-keys=$work/synthetic.keys"
target/release/top_gen "$work/full" "${options[@]}" "--cmac-server-keys=$work/synthetic.keys" --full-metadata
target/release/top_gen "$work/plain" "${options[@]}"
top="$work/rtl/arty_top.v"
full="$work/full/arty_top.v"
plain="$work/plain/arty_top.v"
python3 tools/formal/arty_metadata.py "$top"
bash "$d/cosim.sh" "$work/co" | diff -u "$d/cosim.csv" -
bash "$d/../tx-guard-20261230/latency.sh" 2>&1 | python3 "$d/../tx-latency-20261230/latency.py" | diff -u "$d/latency.csv" -
bash "$d/replay.sh" "$top" "$work/traffic"
bash "$d/history.sh" "$top" "$full" "$work/history"
bash "$d/guard.sh" "$top" "$full" "$work/guard"
```

Pour la comparaison historique, `previous_gen` désigne le générateur du lot v3 conservé localement. Le contrôle utilise les mêmes options et les mêmes clés dans les deux générateurs.

```bash
python3 "$d/profiles.py" "$previous_gen" target/release/top_gen "$work/profiles" | diff -u "$d/profiles.csv" -
```
