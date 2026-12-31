# S01 et T02 · Compter les fronts MII

Le [prédicteur](../../../../rtl/src/tx_schedule.rs) tient à 50 MHz une estimation du temps d'occupation de la sortie. À chaque fin de trame acceptée sans erreur, [FcsAppend32](../../../../rtl/src/fcs32.rs) publie le nombre d'octets du corps, bourrage compris. Il faut ajouter 4 octets de FCS, 8 de préambule avec SFD et 12 d'intervalle intertrame. À 100 Mbit/s, chaque octet consomme quatre cycles réseau nominaux. Une fin rejetée ou bloquée ne crédite aucune durée. La dernière trame admise au même front que le calcul de T3 entre dans la somme.

Le premier prototype retranchait une unité à chaque front réseau. Avec un écart de période de +100 ppm, 2,1 ms d'occupation continue suffisent pour accumuler environ 210 ns d'erreur. Le nouveau circuit inverse un bit à chaque front MII TX et l'échantillonne à 50 MHz au travers de deux registres marqués `ASYNC_REG`. Le XOR du deuxième étage avec sa copie retardée consomme deux unités par nouveau demi-octet. Une suspension du MII arrête le décompte une fois les derniers fronts propagés. Elle peut encore invalider une prédiction déjà utilisée.

Le [lot 21](../../t3-path-20261231/README.md) anticipe la multiplication sur le chemin FCS → T3. Il reprend le contrat ci-dessous et vérifie séparément la conversion avec le produit réel, y compris à la saturation.

## Preuve au niveau du circuit

Le [script](run.sh) extrait `arty_top_core_lat` du Verilog après adaptation des resets. Il vérifie la présence des deux attributs et remplace le front source par une activation binaire libre sur l'horloge réseau. La condition est qu'il y ait au plus un front TX observable par intervalle réseau. Les périodes nominales sont de 40 ns et 20 ns. Ce modèle admet aussi les suites irrégulières et l'arrêt du TX. Il utilise un reset commun et les valeurs initiales du module. Les transitions analogiques proches du front, la métastabilité, la distribution physique et les levées de reset dissociées restent à examiner sur le placement réel.

Le [contrat](contract.sv) admet à chaque cycle une longueur nulle ou un corps de 60 à 1 514 octets. L'induction de profondeur six passe pour les huit assertions, dont une du RTL. Elle relie chaque front activé au décompte trois cycles plus tard, prouve le compte saturé et vérifie le délai résiduel pour les quatre profils. Les six témoins sont atteints, y compris la saturation après onze pas de trames maximales artificiellement rapprochées. Ce dernier témoin sert à vérifier l'arithmétique. Le flux physique ne peut pas produire une telle succession d'octets en onze cycles.

Les [sept mutations](mutate.py) ont chacune un [contre-exemple](mutations.txt) en treize pas au plus. Elles portent sur la source immobile, l'étage de synchronisation manquant, le décompte indépendant du MII, l'oubli de l'intervalle, l'omission du dernier FCS, l'oubli du délai CMAC et le retour à zéro du compteur.

Pour [vérifier la conversion](convert.sv), le banc parcourt les 65 536 états du compteur dans chaque profil en injectant sa valeur avant la logique combinatoire du module d'origine. Le coût de construction est de 40 ou 45 cycles en clair, 170 ou 175 avec CMAC, en IPv4 ou IPv6 respectivement. Ces coûts sont les délais calibrés jusqu'au dernier mot FCS, à partir de la prédiction du serveur. L'approximation arrondie `10995 / 128` d'un cycle réseau de 20 ns en unités de fraction NTP est vérifiée contre `20 × 2³² / 10⁹`. L'[écart maximal](conversion.csv) de 60 unités sur toute la plage équivaut à 13,97 ns. C'est l'erreur numérique de conversion seule. Elle n'inclut ni la phase de capture ni les variations de l'horloge disciplinée.

## Coût structurel

Sur les sept modules isolés, le modèle du dépôt avec Pyosys 0.72 donne 2 151 LUT, 97 FF et aucun DSP [avant](estimate-before.csv), contre 2 336 LUT, 143 FF et un DSP [après](estimate.csv). Le delta estimé est de **185 LUT, 46 FF et un DSP**. Le calcul du délai passe par un multiplicateur constant et des additions. L'estimation vers un port de `lat` passe de 3,3 à 10,9 ns. Le chemin réel peut commencer dans la logique FCS et se poursuivre dans le serveur jusqu'au registre `t3p`. Les synthèses isolées ne propagent pas les constantes entre blocs et ne donnent aucune marge de placement. Vérifier ce chemin sur le top complet à 50 MHz et contrôler le nouveau synchroniseur dans Vivado.

Le [routage du lot 20](../../vivado-20261230/README.md#où-passe-la-marge) confirme ce chemin sur le profil SFD complet. Le départ FCS vers `t3p[61]` prend 19,796 ns à 50 MHz, avec +107 ps de marge. Le transfert de `lat/phase` vers `lat/sample` est classé CDC-3 à deux étages.

## Rejeu

Les variables `top` et `before` désignent les Verilog compacts du candidat et du lot précédent. Lancer les commandes depuis la racine, avec Icarus, SymbiYosys, Yosys et Z3.

```bash
set -euo pipefail
d=docs/reports/tx-latency-20261230/clock
work=$(mktemp -d)
bash "$d/run.sh" "$top" "$work"
diff -u "$d/conversion.csv" "$work/conversion.csv"
python3 "$d/mutate.py" "$work" | diff -u "$d/mutations.txt" -
```

Le calcul de coût est indépendant de la preuve. L'[estimation](estimate.py) utilise le [modèle structurel](../../../../tools/estimate_timing.py) du projet dans un environnement temporaire.

```bash
uv venv --python 3.13 "$work/venv"
uv pip install --python "$work/venv/bin/python" pyosys==0.72
export PATH="$work/venv/lib/python3.13/site-packages/pyosys:$PATH"
"$work/venv/bin/python" "$d/estimate.py" "$before" > "$work/estimate-before.csv"
"$work/venv/bin/python" "$d/estimate.py" "$top" > "$work/estimate.csv"
```
