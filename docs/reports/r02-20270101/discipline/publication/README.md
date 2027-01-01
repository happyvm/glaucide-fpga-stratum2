# D3 · Statut des réponses pendant PANIC et après reprise

**1er janvier 2027.** Dans les deux tops, une première bonne correction laisse les réponses en alarme. La seconde rétablit le service synchronisé. Une nouvelle erreur au-delà du seuil entre les deux oblige à recommencer. Le statut sur le fil est celui de la **décision du serveur**. Il peut déjà avoir changé quand le SFD sort.

## Du servo aux broches simulées

Le [banc](publication.svh) applique une remise à zéro commune aux tops France compact et SFD du [lot ND6](../../../r02-nd6-20270101/floor39/README.md). Il ne précharge aucun registre. Les deux seuls signaux forcés sont les données et le valide de sortie du sélecteur. Chaque sélection dure un front SYNC, avec un échantillon de strate 1, LI 0, l’époque courante et un T4 croissant pris sur l’horloge locale. Les cinq premiers écarts nuls permettent l’acquisition. Le défaut vaut ±(1 000 s + 2⁻³² s). Chaque bonne correction injectée a un écart nul. Le banc contrôle l’admission par le servo et vérifie l’absence de saut de l’horloge.

Les demandes entrent sur RX simulé à 100 µs d’intervalle. La première en version 3 donne le délai entre métadonnées et décision. Les cinq suivantes sont en version 4. Le banc positionne le défaut autour de la deuxième décision, puis injecte une bonne correction après la troisième décision. Après la quatrième, il envoie la seconde bonne correction ou intercale d’abord un défaut de signe opposé. En cas de rechute, il fournit encore une bonne correction après la cinquième décision.

Le [vérificateur](verify.py) compare les traces des deux tops, y compris les octets transmis. Il contrôle l’état du servo, les statuts SYNC et NET, la décision, la sauvegarde et la confirmation de la paire, puis les réponses sur les [broches MII simulées](../../entrelacement/delayed/pins.svh). Ces contrôles incluent le préambule, l’intervalle entre trames, le FCS, le port de destination, le mode et la version NTP, LI, la strate, les trois dates et la signature éventuelle. Il exige la vidange de la file TX.

### Délais observés

L’origine est le front où le servo consomme le défaut ou la seconde bonne correction. Les observateurs lisent les registres au front montant, avant les mises à jour de ce front.

| Première lecture du nouveau statut | Retrait | Reprise directe | Reprise après rechute |
|---|---:|---:|---:|
| Servo | 40 ns | 40 ns | 40 ns |
| Sortie SYNC | 160 ns | 160 ns | 160 ns |
| Entrée du serveur sur NET | 284 à 500 ns | 324 à 499 ns | 284 à 500 ns |

Ces plages couvrent les phases et les entrées essayées. La [borne de retrait de 660 ns](../README.md#d3--persistance-retour-et-trames-en-vol) s’arrête à NET. Les simulations n’établissent ni une borne de transmission sous charge ni les conditions de sélection de ces mesures par des amonts réels.

Sur les 80 lignes du [balayage](sweep.csv), le SFD de la deuxième réponse suit toujours le retrait NET de 1 363 à 4 961 ns. Les 20 décisions antérieures au défaut et les 35 prises pendant sa propagation donnent LI 0 et strate 2. Les 25 décisions après retrait donnent LI 3 et strate 16. Les réponses 3 et 4 sont en alarme. La cinquième reste en alarme uniquement en cas de rechute. La sixième est toujours synchronisée.

Exemple en IPv4 clair avec rechute, phases 5 et 15 ns et avance programmée de 250 ns. À +140 ns après le défaut, le serveur décide encore LI 0 et strate 2. Il sauvegarde T2 à +400 ns. NET retire le statut à +460 ns. Le SFD sort à +2 105 ns. À la reprise, la cinquième décision précède de 560 ns le retour du statut NET. La cinquième réponse sort en alarme 1 405 ns après ce retour. Le statut figé s’observe donc dans les deux sens.

### Historique après reprise

L’alarme inhibe les nouvelles sauvegardes une fois visible sur NET. **Elle ne purge pas systématiquement les dates déjà mémorisées.** Dans les [essais complémentaires](history.csv), la dernière demande présente le T2 de la deuxième réponse, mesuré au premier passage et revérifié. Quand les demandes 3 à 5 sont omises (`sparse=1`), la réponse réutilise le T3 confirmé de la deuxième si celle-ci a été sauvegardée. L’horloge n’a pas changé d’époque. Avec trois réponses intermédiaires dans la même case, la dernière demande repasse en mode classique.

Pour `lag_ns=20000`, le défaut arrive après la confirmation de la deuxième réponse. L’essai espacé réutilise alors le T3 dans les quatre modes. Pour `lag_ns=0`, la signature prolonge assez le traitement pour que le retrait NET précède la sauvegarde. Seuls les deux modes en clair permettent alors cette réutilisation. La reprise préserve donc un historique dans six des seize scénarios. Le [cas des sauts d’horloge](../../entrelacement/bursts/README.md) est distinct.

## Lecture des fichiers et rejeu

Les 672 simulations couvrent 320 scénarios de balayage et 16 d’historique sur chaque top. Chaque ligne du balayage regroupe les deux signes et les deux parcours de reprise pour un mode, un couple de phases et une avance. Les premiers fronts SYS, NET et SYNC ont lieu à 5, `pn+10` et `ps+20` ns. Leurs périodes valent 10, 20 et 40 ns. `lead_ns` anticipe la décision estimée avant alignement de la sélection sur SYNC. `lag_ns` la retarde.

Les colonnes `drop_ns`, `return_ns` et `return_recur_ns` donnent les trois délais NET du tableau. Pour la deuxième réponse, `dec_minus_fault_ns` mesure la décision par rapport au défaut. Les colonnes en `_minus_drop_ns` mesurent la décision, le dernier mot du serveur et le SFD par rapport au retrait NET. `valid2` et `saved2` indiquent le statut synchronisé et la sauvegarde de T2. `used2` indique la réutilisation du T3 correspondant dans la dernière réponse.

Depuis la racine avec Verilator 5.048, Python 3.14 et les deux chemins absolus privés `COMPACT` et `SFD`, lancer les commandes suivantes. Le banc réutilise les [générateurs de requêtes et contrôles E1](../../entrelacement/bursts/verify.py). Les entrées, les binaires et les traces restent dans le répertoire temporaire.

```bash
set -euo pipefail
umask 077
D="$PWD/docs/reports/r02-20270101/discipline/publication"
W=$(mktemp -d "$PWD/out/d3-pub.XXXXXXXX")
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden:${PYTHONPATH:-}"
export PYTHONDONTWRITEBYTECODE=1 TMPDIR="$W"
bash "$D/build.sh" "$COMPACT" "$W/compact"
bash "$D/build.sh" "$SFD" "$W/sfd"
python3 "$D/verify.py" "$W" "$W/results"
for name in sweep history
do
  diff -u "$D/$name.csv" "$W/results/$name.csv"
done
```
