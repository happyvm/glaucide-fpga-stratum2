# R02 · Espacement des sollicitations IPv6 au SFD

**Mesures avant correction.** Le [rejeu sur le producteur corrigé](../confirmed/README.md) conserve ces scénarios et les vérifie avec un temporisateur armé au retour du SFD.

**1er janvier 2027. Écart reproduit sur les profils compact et diagnostic SFD.** Quand l’horloge TX s’arrête après le démarrage, plusieurs sollicitations du même voisin peuvent attendre dans le magasin. À la reprise, deux départs peuvent se suivre à **8,8 µs** d’intervalle. Le client peut aussi déclarer le voisin inaccessible avant le premier départ. Ces observations concernent les sorties MII simulées du top complet. Aucune intervention sur carte, modification du RTL ou exécution de Vivado.

## Mesure et verdict

La [RFC 4861 §7.2.2](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.2.2) impose de limiter les sollicitations de résolution d’un même voisin à une par intervalle `RetransTimer`. La comparaison utilise la [valeur par défaut de 1 000 ms](https://www.rfc-editor.org/rfc/rfc4861.html#section-10) du profil statique, sans annonce de routeur. Le repère choisi est le front TX qui lance le quartet haut de l’octet `D5` du SFD, avec `tx_en` actif. Les bancs décodent la trame complète, sa cible, son option Ethernet, sa somme ICMPv6 et son FCS.

Le [banc Verilator sans accélération](exact/README.md) exécute tous les fronts SYS, NET, SYNC et RX. Il omet seulement les fronts TX correspondant à la pause étudiée. Pour chaque pause, le premier front TX supprimé aurait eu lieu à 325 ns, après huit fronts TX actifs depuis la sortie de reset. Les quatre amonts IPv6 partagent la passerelle `fe80::1`. Elle ne répond pas. Les [huit passages](exact/results.csv) donnent les mêmes résultats sur les deux profils.

| Durée de pause | Intervalle SFD 1 → 2 | Comparaison à 1 s |
|---:|---:|---|
| Aucune | 1,342177800 s | Respecté |
| 342,178440 ms | 1,000000000 s | À la limite |
| 342,178480 ms | 0,999999960 s | Trop court de 40 ns |
| 1,342187200 s | **8,800 µs** | Trop court |

La transition entre les deux lignes centrales tient à un front de 40 ns. Le seuil de pause dépend du moment où TX s’arrête, de sa phase et de la file déjà présente. Il ne constitue pas un budget de suspension garanti.

## Pourquoi l’intervalle se réduit

1. Le [producteur ICMPv6](../../../../rtl/src/icmpv6_32.rs#L324) démarre son délai au dernier mot de la sollicitation accepté par le bloc suivant. La [relance](../../../../rtl/src/icmpv6_32.rs#L131) devient possible 2²⁶ fronts NET plus tard, soit 1,342177280 s. La [preuve locale](../formal/README.md) reste valide.
2. Le [magasin TX](../../../../rtl/src/tx_words32.rs#L392) peut engager des trames complètes dans SYS pendant que le lecteur TX est arrêté. Les sollicitations restent en file. Le dispositif de [péremption des réponses NTP](../../../../rtl/src/tx_words32.rs#L445) ne les retire pas.
3. Dans les quatre cas sans accélération, les deux commits ont lieu à 1 280 ns et 1 342 179 080 ns. Dans le dernier, la reprise à 1 342 187 525 ns intervient après ces deux commits. Les SFD apparaissent à 1 342 188 725 ns et 1 342 197 525 ns. À 100 Mbit/s, 98 octets avec préambule et FCS, suivis des 12 octets d’intervalle, occupent exactement 8 800 ns.
4. Si `E` est le transfert final ICMPv6 et `D` le délai de ce transfert au SFD, l’écart de départ vaut `(E₂ − E₁) + D₂ − D₁`. Quand la première trame attend beaucoup plus que la seconde, la garde du producteur ne suffit plus. Un délai partant du commit aurait le même défaut.

## Trois départs et expiration

Le [second banc](probe.sv) raccorde [la logique de reset de la carte](../../../../rtl/hdl/arty_reset.v) au top généré. L’horloge TX vient d’une [entrée PHY distincte](../../../../rtl/hdl/arty_top_board_split32.v#L122). Après l’acquittement initial et tant que `locked` reste actif, la suspension de TX seule ne redéclenche pas la barrière de démarrage. Le banc coupe TX au premier front descendant après le transfert final de la NS choisie, avant son commit. Les colonnes ci-dessous donnent le nombre de trames complètes en file juste avant la reprise et le nombre de départs effectifs avant le verdict du producteur.

| Pause à partir du transfert indiqué | En file | SFD 1 → 2 | SFD 2 → 3 | Départs avant échec |
|---|---:|---:|---:|---:|
| Aucune | 0 | 1,342177800 s | 1,342177800 s | 3 |
| NS 1, 250 ms | 1 | 1,092178040 s | 1,342177800 s | 3 |
| NS 1, 1 s | 1 | 342,178040 ms | 1,342177800 s | 3 |
| NS 1, 1,5 s | 2 | 8,800 µs | 1,184347040 s | 3 |
| NS 1, 3 s | 3 | 8,800 µs | 8,800 µs | 3 |
| NS 1, 4,2 s | 3 | 8,800 µs | 8,800 µs | **0** |
| NS 2, 1,5 s | 2 | 2,842177560 s | 8,800 µs | 3 |
| NS 3, 1,5 s | 1 | 1,342177800 s | 2,842177560 s | **2** |

Tableau à quatre amonts et déphasage du banc de 7 ns. Après 4,2 s de pause, les trois sollicitations occupent 69 mots sur 1 024. L’[expiration](../../../../rtl/src/icmpv6_32.rs#L198) survient à 4 026 535 775 ns, la [notification locale](../../../../rtl/src/ntp_client32.rs#L1543) au front NET suivant et le premier SFD à 4 200 003 787 ns. L’échec précède le premier départ d’environ **173,468 ms**. La dernière ligne montre que l’échec anticipé est possible même si les deux intervalles entre SFD dépassent une seconde.

Les [56 simulations Icarus](results.csv) couvrent quatre phases et une ou quatre associations. **Par profil, 13 scénarios sur 28 présentent au moins un intervalle inférieur à une seconde et deux expirent avant le troisième SFD.** Un scénario cumule les deux défauts. La colonne `spacing_1s` concerne uniquement les intervalles. Les cas sont choisis pour tester les limites. Ces proportions ne mesurent pas la fréquence du problème en exploitation.

Pour couvrir les trois attentes, le banc accélère les plages stables en avançant l’accumulateur SYS, le diviseur client et la minuterie ICMPv6 par paires de cycles NET. Il préserve la phase TX et s’arrête avant les échéances et la reprise. Il ne saute aucun transfert de trame, ne force ni les pointeurs du magasin ni les signaux du MAC et contrôle le vidage des trois trames. Le [banc sans accélération](exact/README.md) recoupe les deux premiers départs avec un autre calendrier de pause. Les expirations au bout de trois essais relèvent du banc accéléré.

## Périmètre et critères de correction

- **Horloges continues.** Sous les [hypothèses de service du magasin](continu.md), le calcul par étage donne au moins **1,340943 s** entre deux relances de la même résolution, y compris si le magasin plein continue à se vider. C’est une borne conditionnelle obtenue par composition. La simulation de pause ne démontre aucun défaut de cadence sous la seule charge de trafic.
- **Suspension après démarrage.** Le témoin utilise une entrée d’horloge du top. Aucun trafic concurrent, arrêt de NET, changement de verrouillage ou reset en cours. Les traces ne renseignent pas sur la survenue d’une telle pause sur le PHY de la carte. Les amonts IPv6 remplacent ceux de BoardFrance dans les bancs uniquement.
- **Critère R02 proposé.** Pour un même voisin, exiger au moins une seconde entre départs SFD, y compris à la reprise. N’imputer un essai à la résolution qu’après le départ correspondant et laisser le délai de réponse au troisième. Vérifier la libération en cas d’annulation ou de reset, l’absence de notification en double et la reprise avec une annonce valide. Une piste consiste à associer la NS engagée à son retour de départ avant d’armer la prochaine relance. La fermeture de R02 exige encore la correction ou une décision explicite sur le périmètre de suspension.

## Rejeu hors carte

Depuis la racine, `ND` désigne le répertoire privé des [deux Verilog générés](../README.md#rejeu-local). Les empreintes sont dans les CSV. Icarus Verilog 13.0, Verilator 5.048 et Python 3.10 ou plus récent. La reproduction des traces et le contrôle de conformité ont des statuts distincts.

```bash
set -euo pipefail
umask 077
unset PYTHONOPTIMIZE
P=docs/reports/r02-nd6-20270101/spacing
W=$(mktemp -d out/nd-spacing.XXXXXXXX)
python3 -B "$P/measure.py" --workers 4 "$ND"/{rtl,synth/rtl}/arty_top.v > "$W/results.csv"
diff -u "$P/results.csv" "$W/results.csv"
python3 -B "$P/continu.py" "$ND"/{rtl,synth/rtl}/arty_top.v
mkdir "$W/exact"
bash "$P/exact/run.sh" "$ND" "$W/exact" | diff -u "$P/exact/results.csv" -
python3 -B "$P/assess.py" "$W/results.csv"
```

Le [contrôle](assess.py) renvoie 1 sur les traces actuelles car la cadence ou l’ordre des départs échoue. Il renvoie 0 si les deux critères mesurés passent et 2 sur des données invalides. Le contrôle de l’ordre impose trois SFD avant le verdict. Il ne démontre pas à lui seul la durée d’attente après le troisième départ. Le [pilote de mesure](measure.py) et le [témoin exact](exact/check.py) vérifient aussi des instants propres au RTL observé. Il faudra adapter ces attentes pour qualifier un correctif.
