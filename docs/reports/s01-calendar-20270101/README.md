# S01 · Préavis et maintien des gardes LI1 et LI2

**1er janvier 2027 · Les 96 cycles SYNC prévus pour le préavis suffisent sur les deux profils numériques.** Du seuil théorique de fermeture au premier front NET inhibé, le [calcul](summary.py) donne au plus 760 ns, arrondis à **800 ns** ou 20 cycles SYNC. Le budget prudent conserve les 96 cycles. Une réponse dont le dernier mot `rp` est déjà accepté sans erreur doit donc atteindre la fin du FCS en **strictement moins de 15 613 335 ns**. Ce rapport vérifie la garde au point de décision. Le [bilan de service](../s01-ntp-20270101/README.md#confirmation-gardes-et-interruptions) borne le vidage aval à 9 606 230 ns. Les [16 scénarios supplémentaires](mixed/README.md) le vérifient en présence d’accords différés ARP et ICMP.

## Frontières et hypothèses

La garde repose sur la date même si un vote arrive tard. Pour les deux signes, le dernier jour du mois, [SyncState](../../../rtl/src/sync_state.rs) charge puis entretient un compteur à 31 sur les derniers 1/64 s de chacune des deux secondes suivantes.

| Frontière possible | Seconde de préavis | Décision du contrôleur si le vote reste valable |
|---|---|---|
| LI2, suppression | 23 h 59 min 58 s | +1 s à la première observation de 23 h 59 min 59 s |
| LI1, insertion | 23 h 59 min 59 s | −1 s à la première observation de minuit |

Le calcul suppose SYS à 100 MHz, NET à 50 MHz et SYNC à 25 MHz, horloges liées et continues, démarrage terminé, époque exploitable et calendrier établi avant chaque seuil. L’accumulateur évolue à son incrément borné, sans correction de phase imprévue. La commande de seconde intercalaire reste seule sur l’intervalle de transfert. La latence suppose les fronts du modèle numérique sans cycle supplémentaire de résolution analogique. Une interruption d’horloge, un reset, un saut du servo ou un passage direct dans la fenêtre par initialisation tardive sortent de ce contrat.

Le [balayage grégorien](../tx-guard-20261230/calendar/replay.py) a reproduit le [CSV de référence](../tx-guard-20261230/calendar/after.csv) sur les deux Verilog actuels. Par profil, 9 800 essais portent sur 1 633 fins de mois de janvier 2000 à janvier 2136 et des dates ordinaires. Les 6 532 activations et autant de désactivations prévues sont observées, y compris sans vote. La limite de la [dernière journée partielle de février 2136](../tx-guard-20261230/calendar/scope.md) est en dehors de ce balayage. Après 18 instantanés de la même seconde, la réduction calendaire est terminée et sa sortie reste figée tant que la seconde se maintient.

## Du temps SYS au dernier mot du serveur

Les [preuves locales](prove.py) et leurs [résultats contrôlés](results.txt) couvrent 40 assertions, 21 témoins et trois contrôles négatifs. Le pilote vérifie le câblage et compare les modules extraits des deux tops. Les serveurs sont vérifiés séparément. Les registres changent sur les fronts d’origine, représentés par des validations sur une horloge commune dans les produits à deux domaines. Un front lent peut coïncider avec un front rapide ou tomber entre deux fronts rapides. Le choix reste fixe. Les files démarrent vides.

1. L’[accumulateur](clock.svh) applique un incrément compris entre `0x2aed9e6469` et `0x2af89d2459` en unités de 2⁻⁶⁴ s. À fréquence nominale, même en arrondissant la vitesse à +501 ppm, 1/64 s de temps NTP laisse au moins **15 617 175 ns**. On réserve 10 ns pour atteindre le premier front SYS dans la fenêtre.
2. Sur les [traversées de temps](timing.svh), ABC PDR suit un bit arbitraire injecté à chaque front SYS. Les données se propagent en blocs de 96 bits sans sélection par la valeur. Le pilote vérifie les affectations communes. Après démarrage, chaque instantané SYNC lu au front lent reprend l’entrée de 21 fronts SYS plus tôt si les fronts coïncident, ou la 18ᵉ valeur SYS précédente s’ils sont décalés. La première observation pertinente coûte au plus **210 + 40 ns** en comptant l’alignement. Pour NET, les rangs sont 11 et 10, soit **110 + 20 ns** au plus.
3. Le [compteur](state.svh) entretient le bit 5 de la strate interne. Le [contrôleur LI](../tx-guard-20261230/proof/deadline.sv) laisse ce bit intact quel que soit le signe annoncé. La [traversée de statut](status.svh) est prouvée par induction avec des époques et des champs libres. Dès que douze fronts SYNC consécutifs ont échantillonné le même bit, le prochain front NET lit cette valeur, même en cas de changement d’époque. On compte **12 × 40 + 20 ns** après le chargement du compteur, en incluant le front suivant qui échantillonne le premier bit haut.
4. Le [serveur](server.svh) interdit alors la décision de réponse et le transfert de métadonnées. Tout mot terminal transféré sur `rp` porte nécessairement le bit d’abandon. Les arbitres peuvent encore retenir ou servir un contrôle. Ils ne modifient pas le signal d’inhibition.

Le total vaut **10 + 250 + 500 = 760 ns**. Le [budget antérieur](../s01-service-20270101/bounds.py) retenait 3 840 ns. La marge de 3 080 ns sur le préavis reste disponible sans diminuer la réserve du budget. Les contrôles négatifs rejettent un compteur réduit à 30, la perte de la garde pendant le changement d’époque et l’exclusion de l’incrément maximal.

## Du changement de seconde à la réouverture

La dernière observation avant la frontière laisse le compteur à 31. Le bit reste haut aux 31 premiers fronts SYNC, en comptant comme front zéro la première observation de la nouvelle seconde. La sortie ne peut présenter un premier zéro à l’émetteur de statut qu’au front 31. Le statut NET, déjà haut depuis le préavis, reste donc inhibé pendant au moins **1 240 ns** après le front zéro. Il peut se libérer plus tard selon la phase de la poignée de main.

Le contrôleur applique la décision qualifiée au premier instantané cible. La [preuve du chemin de commande](command.svh) suit chaque impulsion SYNC, y compris des impulsions consécutives. La source ne sature pas, l’impulsion atteint l’accumulateur au neuvième front SYS strictement suivant, soit au plus 90 ns, et le pas est nul en dehors des impulsions. Le registre d’époque publie le changement avec le nouvel accumulateur. La traversée NET ajoute au plus 130 ns. La garde couvre donc la nouvelle époque avec **au moins 1 020 ns** de marge. Cette garantie concerne la fermeture autour de la commande et ne préjuge pas du retour à la synchronisation du servo.

## Rejeu continu dans les deux tops

Le [banc Verilator](top.sv) précharge un état synchronisé avant le seuil de juin 2015. Le signe négatif sert de scénario synthétique à la même date. Il laisse ensuite l’accumulateur, le calendrier, le contrôleur, les traversées et le serveur fonctionner pendant toute la fenêtre. Il injecte aux entrées MII simulées une demande IPv4 en clair puis IPv6 signée pendant la fermeture et la même paire après la réouverture. Le banc compte les métadonnées de demande prises, les métadonnées de réponse et les mots terminaux valides. Il s’arrête au dernier mot `rp` pour ce contrôle de reprise.

Les [36 cas par profil](measure.csv) combinent les deux signes, six déphasages et trois avances initiales. Les événements comparés coïncident entre profils compact et SFD. Par profil, les 72 demandes prises en garde restent silencieuses. Les 72 demandes suivantes donnent 72 fins valides. À chaque commande, le compteur respecte exactement ses 31 fronts.

| Mesure en ns, mêmes extrêmes LI1 et LI2 | Minimum | Maximum |
|---|---:|---:|
| Franchissement SYS → détection SYNC | 183 | 250 |
| Franchissement SYS → garde NET | 450 | 563 |
| Garde NET → frontière SYS | 15 624 447 | 15 624 560 |
| Frontière SYS → commande SYNC | 203 | 250 |
| Commande → pas SYS | 86 | 90 |
| Pas SYS → époque NET | 113 | 130 |
| Époque NET → réouverture | 1 160 | 1 300 |

## Reproduction

Le [pilote](run.sh) utilise les deux Verilog privés du [lot précédent](../s01-turn-20270101/README.md), un nouveau dossier privé, Python avec les modules de test du projet, OpenSSL, Icarus, Verilator, Yosys, SBY, ABC et Z3. Les preuves PDR des traversées remplacent les essais d’induction temporelle non concluants sur les FIFO. Les assertions combinatoires des deux serveurs sont établies par induction à profondeur un. Le test initial à profondeur trois du profil SFD avait dépassé le temps imparti sur le cas de base. Le script contrôle les journaux de réussite et compare les mesures sans publier les modèles extraits.

```sh
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden:${PYTHONPATH:-}"
bash docs/reports/s01-calendar-20270101/run.sh "$COMPACT" "$SFD" "$WORK"
```

Aucun accès à la carte, aucun changement de RTL et aucun nouveau placement.
