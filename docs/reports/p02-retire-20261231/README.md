# P02 · De la publication TX à la confirmation NTP

**31 décembre 2026, profil de `floor39`.** Chaque retrait concerne la plus ancienne trame partie en TX. La tête de file a déjà été lue. Un échec la retire sans confirmation. Un succès produit une seule confirmation de 140 bits, conservée jusqu’à son acceptation ou au reset commun. Les deux hypothèses du [premier banc de file](../p02-mac-20261231/ring.svh) sont ainsi démontrées.

Le résultat porte sur le succès interne au magasin. Le [rejeu MII](../p02-mac-20261231/README.md#rejeu-mii) montre qu’un reset tardif peut encore couper le FCS après la confirmation.

## Résultats

Les [résultats du rejeu](results.txt) donnent les empreintes des deux Verilog générés, les versions et les contrôles. Les trois inductions de profondeur 2 portent sur des exécutions de durée quelconque. Les comptes incluent les invariants auxiliaires et les contrôles repris entre bancs.

| Banc | Assertions | Garantie |
|---|---:|---|
| [Mots et résultats TX](retire.svh) | 45 | Un départ requiert une trame publiée et son entrée de suivi. Le retrait retrouve cette entrée en tête, sans résultat concurrent ni confirmation antérieure en attente. |
| [Capture et file SYS](stamp.svh) | 36 | Un résultat TX retire exactement une entrée au troisième front SYS suivant. Le cookie de 76 bits et les 64 bits de temps restent associés jusqu’au transfert. |
| [Retour NET](delivery.sv) | 15 | Après acceptation par le canal SYS, la valeur arrive à l’entrée du client ou du serveur après un front SYS supplémentaire puis quatre fronts NET. Le serveur reçoit aussi les 11 bits d’indice. |

Ces délais comptent les fronts **strictement suivants**, sans reset. Deux fronts simultanés échantillonnent l’état précédent. Une attente avant acceptation par le canal SYS s’ajoute à ces délais.

## Comment les preuves se composent

1. **Du commit au départ.** Le [pilote du magasin](prove.py) reprend le [modèle à deux horloges](../store-20261231/store.py) et rétablit les décisions réelles de capacité et de départ. Le commit avance `cptr` et ajoute une entrée. Le pointeur `cx` propose un préfixe et `cpt` le rend lisible en TX. Une publication peut donc regrouper plusieurs commits. Le retour arrière supprime le suffixe ouvert sans avancer le numéro de trame.
2. **De la mémoire à la tête.** Un observateur attribue à chaque mot écrit le numéro du prochain commit, modulo 2 048. Pour une adresse arbitraire parmi 1 024, les mots vivants consécutifs changent de numéro exactement après une fin. La distance d’un mot validé au prochain numéro est comprise entre un et le nombre de mots restant jusqu’à `cptr`. Cette borne exclut un tour de compteur ambigu. Au départ, les sept bits bas du numéro coïncident avec le pointeur de retrait de la file de 64 entrées.
3. **Du départ au retrait.** Le départ réserve une entrée jusqu’au résultat SYS. Un seul changement peut circuler dans les synchroniseurs de succès, d’échec et d’acquittement. Le contrôle accepte même un signal de manque de données avant le dernier mot. Dans ce cas, la fin de la trame peut rester à vider après le retrait, sans autoriser un second départ. Le nombre de trames restant à lire vaut l’occupation de la file plus `busy` moins la réservation, soit au plus 65.
4. **Du retrait à la confirmation.** Le deuxième banc libère la disponibilité, la fin de mot et la saturation du magasin. Il utilise uniquement le lemme déjà démontré qu’un départ TX trouve une file non vide. Les signaux de résultat proviennent des synchroniseurs générés. Trois suites d’impulsions indépendantes vérifient les fronts du SFD, du succès et de l’échec. La lecture de tête exige un front SYS antérieur avec une file non vide et sans retrait. Un emplacement arbitraire suit toutes ses réutilisations. La référence temporelle vaut `time_rw[95:32] - 86` au front SYS de détection du SFD, y compris si le succès arrive au même front.
5. **Du transfert SYS aux entrées NTP.** Le [pilote NET](delivery.py) extrait les deux canaux de 140 bits, la traversée et le décodeur avec leurs connexions. Il vérifie aussi le câblage des ports du magasin, du client et du serveur. Un calendrier indépendant suit les fronts nécessaires. Le registre de sortie NET peut encore contenir la valeur précédente quand SYS accepte la suivante. Le banc vérifie les deux valeurs séparément.

L’induction sur la mémoire utilise `prior_heads` pour appliquer la propriété universelle aux deux positions de lecture des pas précédents. Ce registre vaut initialement un. Il dépend des positions concrètes et reste indépendant de l’adresse symbolique `index`. Si une de ces positions violait la propriété pour la première fois au pas N, le registre vaudrait encore un à ce pas. Choisir cette adresse comme `index` ferait alors échouer l’assertion au pas N. Aucune hypothèse de validité de tête ou de retrait ne filtre les entrées de ce banc.

## Témoins et contrôles négatifs

Les [six témoins du magasin](witness.svh) utilisent les pointeurs et mémoires réels du RTL, sans le lemme de départ du second banc. Ils exercent un départ sur plusieurs mots avec une autre entrée en attente, le croisement commit/SFD/succès, un retour arrière simultané à un échec, un blocage du consommateur, le succès qui suit un échec puis une reprise après reset. Les trois témoins NET couvrent la reprise après interruption dans chaque domaine et le chevauchement de deux valeurs distinctes.

Un dixième objectif de couverture, la réutilisation de la case zéro pendant l’attente, a atteint la limite de 180 s de Z3 au pas 68. Le [rejeu Icarus](recycle.sv) vérifie ce scénario en simulation. Il est compté séparément des neuf témoins formels. L’induction sur un emplacement arbitraire reste valable quelle que soit la durée de l’attente. La première confirmation attend pendant le remplissage de la file. Au transfert, les 64 entrées sont occupées et la case zéro contient déjà le cookie de l’écriture 65. Le banc retrouve le cookie de l’écriture 1 et le temps corrigé 924 pendant toute l’attente, puis constate que la confirmation disparaît après la prise. Les mots courts de ce banc exercent le magasin isolé.

Les neuf altérations du magasin visent la lecture avant publication, le marqueur de fin, le préchargement, le double retrait, le résultat avancé, le faux succès, la capture précédente, la perte pendant l’attente et la persistance après reset. Les trois autres altèrent le rôle, l’indice ou la vidange du canal NET. Chaque contrôle exige un contre-exemple d’assertion.

## Portée

Les fronts SYS, TX et NET sont indépendants dans chaque paire vérifiée. Ils peuvent coïncider ou s’arrêter. Un reset commun exige un front effectif de chaque domaine concerné et annule les opérations en vol. Après ce reset, aucune ancienne confirmation ne réapparaît. Une suspension indéfinie, l’absence de SFD ou un consommateur toujours bloqué excluent une garantie générale de livraison en temps fini. Les resets dissociés et la métastabilité sortent de ce modèle.

Le cookie à l’écriture et la décision d’annulation sont libres. La preuve conserve le cookie fourni et utilise le SFD observé par le magasin. Le [lot MII](../p02-wire-20261231/README.md) établit le lien avec les octets de la trame confirmée et explicite le cas du reset tardif. La décision interne du client ou du serveur d’utiliser la mesure dépasse la frontière vérifiée ici.

## Reproduction locale

Utiliser les deux `arty_top.v` de la [qualification](../p02-mac-20261231/README.md#reproduction-locale), compact puis instrumenté SFD. Le premier pilote compare les 16 modules du contrôle précédent et le second compare les circuits de retour extraits. Prévoir Python, SBY, Yosys, Z3 et Icarus Verilog avec `vvp` dans le chemin de recherche. Les journaux et traces restent dans le répertoire de travail privé. Les erreurs des contrôles négatifs sont introduites sur les copies temporaires.

```bash
umask 077
export PYTHONDONTWRITEBYTECODE=1
work=$(mktemp -d)
report=docs/reports/p02-retire-20261231
python3 "$report/prove.py" "$compact" "$sfd" "$work/proofs"
python3 "$report/delivery.py" "$compact" "$sfd" "$work/proofs"
```
