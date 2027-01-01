# S01 · Conserver une ouverture pour ARP et ICMP

**1er janvier 2027 · La correction est intégrée aux trois arbitres.** Dans le [cas IPv6 signé à 384 demandes supplémentaires](load/controls.csv), l’attente avant accord tombe de 4 748,36 à **5,16 µs pour ARP** et de 4 746,92 à **3,72 µs pour ICMPv6**. L’attente ne croît plus avec cette série. À synthèse et placement configurés comme pour `floor39`, le coût mesuré est de **85 slices supplémentaires**. S01 reste ouvert pour les bornes en temps et le service jusqu’au fil.

## Règle de transfert

Les deux [arbitres IP](../../../rtl/src/ip_arb32.rs) et l’[arbitre Ethernet](../../../rtl/src/tx_arb32.rs) mémorisent chacun un bit `deferred`. Une offre présente à un front démasqué reste éligible si le port est occupé, si la sortie bloque ou si la rotation choisit un concurrent. Au front suivant, même si le vidage reprend, l’arbitre continue de considérer cette offre. Le transfert du descripteur, son retrait ou le reset efface le bit. Un second descripteur attend la prochaine ouverture. L’ordre de rotation et la propriété de la charge utile restent inchangés.

Le masque global reste borné à 16 383 fronts NET de vidage et 352 de préparation. **Un accord différé peut maintenant survenir pendant le vidage.** Le routeur le compte comme un nouvel engagement et exclut une prise NTP simultanée. Une admission du serveur démarre donc toujours sans travail antérieur. Aucune admission concurrente ne se glisse dans la préparation. Les sondes UDP gardent leur règle d’origine.

## Ce qui est démontré

Les [résultats](results.txt) combinent les vérifications suivantes sur les Verilog des profils compact et SFD. Seuls trois modules sur 102 changent dans chaque profil par rapport aux [entrées précédentes](../s01-access-20270101/results.txt).

- Le [moniteur des ports](turn.svh) recalcule l’autorisation à partir de la présentation et de l’accord. Tant que l’offre est maintenue après ouverture, IP la sert au plus à la deuxième occasion et Ethernet à la quatrième, y compris si le masque revient. Une occasion exige un arbitre au repos et une sortie prête. Les douze témoins couvrent notamment le port occupé à l’ouverture et le second descripteur bloqué. Les neuf altérations qui oublient, réutilisent ou accordent systématiquement l’autorisation sont rejetées.
- La [preuve des engagements](joins.py) reprend les 94 assertions P02. À dette nulle, aucun descripteur plus ancien et aucune trame antérieure ne possèdent les ports. Les inductions sur les deux familles et sur Ethernet établissent la disponibilité des sorties sous les contrats de longueur et de fin de trame, hors purge. Les trois contrôles autorisés peuvent donc passer sur ce front. L’analyse suppose les files du top, un reset commun au démarrage, des trames valides et des offres maintenues. La composition des preuves locales est vérifiée par lecture des liaisons.
- Le [routeur](round.svh) passe 45 assertions par induction. Un descripteur maintenu sur un des trois ports peut être dépassé par **une prise serveur au plus**. Il peut arriver pendant un vidage et voir une prise. À la réouverture consécutive à cette prise il acquiert son autorisation. Au plus tard quand la dette revient à zéro, l’accord du contrôle empêche une deuxième prise. Le témoin long montre le transfert au cycle 357 après une préparation entière. Son [guidage](late.svh) est réservé à la couverture. Les 18 autres témoins utilisent les entrées libres sous contrat.
- L’ancienne assertion « demande éligible et dette nulle pendant le vidage impliquent une prise » échoue dès qu’un contrôle différé est admis sur ce front. Le nouveau contrat exige la prise **ou** un accord concurrent dans ce cas. L’ancienne hypothèse interdisant tous les accords sous masque a été retirée. Le suivi vérifie l’exclusion pendant la préparation et l’emploi unique de chaque ouverture. Les vérifications SAT du service de la sonde IPv4 à 121 prédicats passent sur chaque profil.

### Effet sur la borne du serveur

Pour le [profil à quatre amonts IPv4](../s01-source-20270101/README.md), chaque fenêtre entièrement refusée contient encore au plus un accord de chaque contrôle et une sonde. Au maximum, 6 548 fronts TX de travail s’ajoutent. Le nouvel accord peut se produire après le front zéro, mais le descripteur correspondant devait déjà être présenté au front zéro. Pour un écho, sa réception a donc déjà commencé. La marge de 35,48 µs pour la disponibilité des derniers mots RX se calcule depuis cette présentation.

Le [bilan précédent](../s01-source-20270101/README.md#bilan-sur-plusieurs-fenêtres) supposait une dette positive aux positions tardives d’une fenêtre refusée. À dette nulle, un refus sous masque exige désormais un accord différé. Réserver trois fronts inoccupés de plus par fenêtre couvre les trois ports. Le [calcul](budget.py) donne `(765 − 3) N ≤ 111 100`, donc au plus 145 fenêtres complètes refusées. La borne conditionnelle reste **moins de 47,84128 ms depuis la première ouverture éligible**. Elle suppose les horloges nominales continues et les conditions du bilan RX. Ce calcul ne donne pas une borne en microsecondes à partir de l’arrivée d’un contrôle si un producteur ou l’aval peut s’arrêter.

## Latence sur les broches MII simulées

Les [stimuli](replay_cases.py) sont identiques avant et après. Le [moniteur](monitor.svh) reconstruit les trames à 100 Mbit/s, observe le quartet D du SFD à son front de lancement et vérifie le préavis interne d’un quartet. Les [mesures](measure.py) rapprochent le port et l’origine de chaque réponse de sa requête, contrôlent les FCS, les datagrammes UDP, les signatures de test, la chronologie RX, le commit et les horodatages confirmés. La latence va du SFD RX au SFD TX. L’attente d’un contrôle va de la présentation du descripteur à l’accord sur le port, avant la sortie sur le fil.

### Stratum 2 simulé

Un [état initial de synchronisation](locked.svh) est chargé une fois. Les horloges et les transferts s’exécutent ensuite sans forçage. Après préremplissage par 770 annonces de voisinage, chaque essai place un ou trois contrôles entre deux groupes de quatre demandes. Les quatre profils client, clair ou signé en IPv4 ou IPv6, sont testés aux phases TX de 1, 8, 19 et 30 ns. Les [64 scénarios](locked/latency.csv) donnent 512 réponses de stratum 2 par version, sans RATE. Les événements du candidat compact et SFD sont identiques.

| Mesure sur les 512 réponses | Avant | Après |
|---|---:|---:|
| Latence médiane | 501,479 µs | 501,486 µs |
| Latence p95 | 508,217 µs | 508,366 µs |
| Latence maximale | 521,817 µs | 521,817 µs |
| RX vers commit, maximum | 135,653 µs | 141,733 µs |
| T3 moins SFD des broches | −43,591 à +28,030 ns | −43,591 à +27,987 ns |
| T3 moins horodatage confirmé | −49,360 à +21,188 ns | −49,360 à +21,188 ns |

Le p95 augmente de 149 ns. Sur une même requête, le [surcoût maximal](locked/changes.csv) atteint **13,60 µs** lorsque trois contrôles se présentent. L’écart d’erreur T3 entre les deux versions atteint au plus 0,362 ns aux broches et 0,466 ns sur la confirmation. Le critère de 100 ns est respecté sur ces essais. Aucune latence PHY externe n’est ajoutée.

### Séries longues et sondes

Les [75 scénarios](load/latency.csv) comprennent les 59 cas d’accès antérieurs, puis 16 séries avec neuf petits contrôles ou deux grands échos et ARP. La référence reproduit les 59 attentes précédentes. Les deux profils du candidat produisent les mêmes événements. Chaque version émet 14 004 réponses serveur et 59 666 trames MAC au total. Les tests sans préremplissage donnent les mêmes mesures NTP avant et après.

| Cas suivi | Attente avant | Attente après | Surcoût NTP maximal sur cette série |
|---|---:|---:|---:|
| IPv6 signé, ARP, 384 demandes suivantes | 4 748,36 µs | 5,16 µs | 6,72 µs |
| IPv6 signé, ICMPv6, 384 suivantes | 4 746,92 µs | 3,72 µs | 6,88 µs |
| IPv4 signé, ICMPv4 après 27 demandes | 16,02 µs | 3,78 µs | 6,72 µs |
| Sonde naturelle pendant l’attente ARP | 1,48 µs | 8,20 µs | 6,72 µs |
| Sonde naturelle pendant l’attente ICMPv6 | 1,48 µs | 8,36 µs | 6,88 µs |

Tous les [contrôles et sondes suivis](load/controls.csv) obtiennent leur accord après au plus une prise serveur. L’attente atteint 30,86 µs sur les séries de petits contrôles. Certaines demandes individuelles attendent davantage, par exemple le deuxième écho IPv6 de la série `signed6-many-p8` passe de 0,62 à 30,86 µs. Le [surcoût maximal pour une requête NTP](load/changes.csv) atteint 20,32 µs. Le maximum global reste de 624,537 µs.

**Effet sur RATE.** Le serveur de cette série démarre sans synchronisation. Les 14 004 réponses comprennent des réponses en alarme et des KoD RATE. Le générateur du [serveur](../../../rtl/src/ntp_server32.rs) avance à chaque front. Déplacer la décision d’admission peut donc changer le résultat probabiliste, sans changer les réglages. Sur les mêmes requêtes, 451 passent de RATE à une réponse en alarme et 367 font le trajet inverse. Les champs RATE sont vérifiés séparément et exclus de la précision temporelle. Les [1 002 paires comparables](load/results.txt) donnent un écart maximal d’erreur T3 aux broches de 0,166 ns.

## Placement et vérifications

Même cible Arty A7-100T, Vivado 2026.1, deux entrées par file TX, `ExploreArea`, `AltSpreadLogic_high`, `net_auto`, `floor39`, horloges 100/50/25 MHz et incertitude hold de 50 ps. Le nombre de slices provient du rapport après routage. La variation inclut les choix de placement et de réplication de Vivado.

| Indicateur | [Référence](../slices-20261231/tx-depth/density/floor39/reference/metrics.csv) | [Candidat](floor39/metrics.csv) |
|---|---:|---:|
| Slices sur 15 850 | 11 618 (73,30 %) | 11 703 (73,84 %) |
| LUT | 33 357 | 33 303 |
| FF | 41 547 | 41 561 |
| BRAM / DSP | 54 / 5 | 54 / 5 |
| Groupes de contrôle | 799 | 835 |
| WNS / WHS | +1,261 ns / +15 ps | +0,969 ns / +16 ps |
| Marge setup vers les 64 bits de T3 | +1,261 ns | +1,569 ns |

Il reste 977 slices avant 80 % et 949 dans la zone de placement. La [libération des exclusions en mémoire](floor39/release.csv) confirme les 11 703 sites occupés. Les [contrôles locaux](floor39/signoff.txt) passent, avec zéro erreur de routage. La [revue du timing](floor39/check.txt) retrouve 12 avertissements DRC et 71 de méthodologie dans les catégories suivies. Les 149 tests Rust du top scindé et les 18 tests de contrôle, routage et arbitrage passent. Les [21 tests rejoués en Rust et Verilog](cosim.csv) totalisent 70 bancs, dont les [deux régressions ajoutées](../../../rtl/tests/tx_arb.rs). Le test Rust à 128 réponses à débit de ligne mesure une erreur T3 maximale de 10,245 ns.

Les vérifications sont ciblées. Les rapports historiques qui interdisent tout accord pendant le vidage décrivent la référence antérieure. La qualification complète du projet, en particulier la mise à jour des contrats historiques avant son rejeu, reste distincte. Aucune programmation, aucun trafic réel et aucun changement de TxHDL.

## Rejeu

Depuis la racine du dépôt, choisir un dossier privé neuf. Utiliser les exécutables locaux de Vivado, Verilator, Yosys, SBY, Z3, OpenSSL, Icarus et fst2tb. Les deux anciens Verilog et la configuration de test restent hors du dépôt.

```sh
D=docs/reports/s01-turn-20270101
export PYTHONDONTWRITEBYTECODE=1
umask 077
mkdir "$WORK"
bash "$D/implement.sh" "$WORK" "$TEST_KEYS"
bash "$D/extra.sh" "$WORK"
python3 "$D/timing_check.py" "$WORK"
bash "$D/verify.sh" "$WORK" "$WORK/checked"
python3 "$D/budget.py" "$OLD_COMPACT" "$WORK/rtl/arty_top.v" "$OLD_SFD" "$WORK/synth/rtl/arty_top.v"
cargo test --release --offline --locked -p ntp_fpga --test top_split32 --test tx_arb --test control32 --test ntp_routing32
bash "$D/cosim.sh" "$WORK"
bash "$D/run_sim.sh" "$WORK" "$OLD_COMPACT"
bash "$D/run_sim.sh" "$WORK" "$OLD_COMPACT" locked
python3 "$D/measure.py" "$WORK" "$WORK/load-results"
python3 "$D/measure.py" "$WORK/locked" "$WORK/locked-results"
```
