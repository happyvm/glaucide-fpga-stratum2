# S01 — Conservation des fins entre l’arbitre Ethernet et le FCS

**Un en-tête accepté par `tx_arb` donne une seule fin à l’entrée du FCS.** La conservation reste vraie pendant les blocages. La livraison suppose que la source choisie fournit une charge finie terminée par `last`, que l’aval finit par accepter les mots présentés et qu’aucun reset n’interrompt la trame. Entre deux resets, **quatre en-têtes au plus** peuvent attendre leur fin dans cette portion. Un témoin atteint quatre à l’étape 9.

Le [pilote](run.py) réunit les instances du Verilog généré v7 pour `tx_arb`, `eh_chan`, `ep_chan`, `prefix`, `p_chan`, `bound` et `b_chan`. Il vérifie le câblage avec le [contrôle des producteurs](../credits/run.py), ajoute des sorties de lecture des registres et laisse `fcs.inp_ready` libre. Le modèle extrait est identique sur les profils compact, complet et clair. Il s’arrête à l’acceptation d’un mot `last` par `fcs.inp`. Le [contrôle du FCS](../credits/fcs.svh) suit ensuite cet événement jusqu’à `finished`.

## Ce qui est prouvé

Le [moniteur](tails.svh) compte uniquement les transferts où `valid` et `ready` sont hauts au même front de `clk_net`. Les entrées de l’arbitre, `reserve` et les pauses aval sont libres. Le banc désactive les propriétés `FORMAL` intégrées au Verilog, dont les hypothèses de forme sur les charges entrantes. Aucune hypothèse de trafic n’est ajoutée. Le reset synchrone annule les comptes en cours.

Soit `H` le nombre d’en-têtes acceptés, `F` le nombre de fins acceptées à l’entrée FCS et `D` l’indicateur de purge `bound.drain`. Les deux invariants suivants décrivent les transferts entre étages.

```text
arbitre ouvert + fins dans ep = en-têtes dans eh + préfixe attendant la fin de charge
H − F + D = en-têtes dans eh + préfixe actif + fins dans p + fins dans b
```

Le compteur `H − F` est positif ou nul. Toute fin exige une dette antérieure, même lorsqu’un nouvel en-tête arrive sur le même front. Le moniteur suit les trois mots complets d’en-tête du préfixe pour borner les fins présentes dans les deux dernières files. Les [preuves des canaux](queue.svh) comparent séparément les 38 ou 64 bits des mots à une file de référence à deux places, y compris lors d’un départ et d’une arrivée simultanés.

- Le préfixe envoie la fin avec le dernier mot de charge si celui-ci contient au plus deux octets. Sinon, il reporte la fin et le bit d’erreur sur un mot supplémentaire.
- Le limiteur force `last` et `err` au premier dépassement de 1 514 octets. Si ce mot ne terminait pas déjà la charge, `D` compense la fin avancée. La purge consomme tout le reste, y compris le `last` original, sans seconde émission.
- Les mots présentés au FCS vérifient ses trois préconditions. Le masque `keep` est contigu et non vide, tout mot partiel porte `last` et toute erreur porte `last`.

## Progression conditionnelle

Le rang est une somme pondérée des mots en attente. Un en-tête dans `eh` vaut 13 unités. Le préfixe en vaut au plus 12, puis en perd trois à chaque mot d’en-tête émis. Il en conserve trois pour une éventuelle fin différée. Un mot dans `ep`, `p` ou `b` vaut respectivement 3, 2 ou 1. Le rang total est borné par 50.

Chaque transfert interne ou vers le FCS fait décroître le rang d’au moins une unité, hors apports de l’arbitre. Si le rang est positif, seul un mot bloqué à la sortie ou l’attente de la source sélectionnée peut empêcher toute progression. Après la prise du dernier mot de charge par l’arbitre, sans nouvel en-tête, **au plus 50 fronts avec `fcs.inp_ready` haut suffisent pour vider le chemin**. Les pauses peuvent allonger le temps écoulé. Cette borne exclut les producteurs amont, le traitement interne du FCS et la sortie MII.

## Vérification et rejeu

| Modèle | Assertions prouvées par induction | Témoins atteints |
|---|---:|---:|
| Chemin assemblé | 52 | 8 |
| Canal 38 bits | 6 | 2 |
| Canal 64 bits | 6 | 2 |

Le [banc Icarus](length.sv) complète les témoins courts de SymbiYosys. Il livre huit fins pour huit en-têtes avec 931 cycles de blocage. Deux trames de 1 514 octets atteignent la limite, dont une avec erreur. Trois dépassements produisent le mot d’abandon portant la longueur sentinelle de 1 515 octets à l’entrée FCS. Deux de ces cas purgent six mots au total. Deux abandons courts exercent les fins directe et différée, puis une trame saine vérifie la reprise. Deux copies fautives perdant une fin différée ou créant une fin dans le préfixe échouent en vérification bornée. Une troisième émettant pendant la purge échoue sous Icarus.

Depuis la racine du dépôt, avec Python 3.10+, SBY 0.72, Yosys 0.66, Z3 4.13.3 et Icarus Verilog disponibles localement, exécuter les tâches en série et comparer aux [résultats conservés](results.txt).

```bash
set -euo pipefail
d=docs/reports/tx-admission-20261230/tails
v=out/tx-admission-20261230/v7
work=$(mktemp -d)
python3 -B "$d/run.py" "$v/rtl/arty_top.v" "$work" \
    --same "$v/full/arty_top.v" --same "$v/plain/arty_top.v" | diff -u "$d/results.txt" -
```
