# R02 · Garde par voisin après un apprentissage précoce, validation Verilator

**Les 28 relectures respectent la seconde entre les départs.** Pour la reprise TX à 79 s, l’écart entre les deux sollicitations indépendantes visant `fe80::1` passe de [19,520 µs](../../independent/exact/README.md) à **1,218751080 s**. La quatrième sollicitation quitte le MAC dans tous les cas.

## Instants côté MII

Les [résultats détaillés](results.csv) croisent sept reprises TX avec deux profils (compact et SFD) et deux marges de simulation (96 et 192 cycles NET). Le tableau donne les instants en nanosecondes depuis le premier front SYS et NET après la sortie de reset. Les profils et les marges donnent les mêmes instants. La reprise correspond au premier front TX rétabli.

| Reprise TX | SFD de la 3ᵉ NS | SFD de la 4ᵉ NS | Écart |
|---:|---:|---:|---:|
| 77 000 001 045 | 77 000 001 885 | 78 187 501 885 | 1 187 500 000 |
| 77 000 001 085 | 77 000 001 925 | 78 187 501 885 | 1 187 499 960 |
| 77 000 001 125 | 77 000 001 965 | 78 187 501 885 | 1 187 499 920 |
| 77 846 281 245 | 77 846 282 085 | 79 031 252 045 | 1 184 969 960 |
| 77 846 281 285 | 77 846 282 125 | 79 218 752 205 | 1 372 470 080 |
| 77 846 281 325 | 77 846 282 165 | 79 218 752 205 | 1 372 470 040 |
| 79 000 000 005 | 79 000 000 845 | 80 218 751 925 | 1 218 751 080 |

Les trois premières lignes reprennent l’ancienne frontière de 1 s à ±40 ns. Les trois suivantes encadrent le 464ᵉ débordement de `res_div`. À la ligne centrale de ce groupe, le retour du SFD atteint NET au cycle 3 892 314 110. Le dernier rechargement, au cycle suivant, coïncide avec le débordement. Le compteur vaut encore huit au cycle 3 892 314 112. Sa première décrémentation a lieu 2²³ cycles plus tard.

Le délai entre la confirmation et la remise à zéro du compteur varie ici de 1,174405200 à 1,342177320 s. Une fois la garde échue, il faut encore attendre que le client consulte le cache et transmette une nouvelle demande. Cette attente atteint 30,291 ms sur les phases testées. Ce sont des mesures de simulation sur ces sept reprises.

## Scénario

Le [banc précédent](../../independent/exact/README.md) fournit le cas de départ. Le [lanceur](build.sh) substitue quatre adresses IPv6 de documentation aux quatre amonts dans des copies privées des tops. Les quatre adresses ont pour prochain saut `fe80::1`. Poll vaut 6. Les [entrées RX](../../mii/frames.py) sont trois annonces de voisin (NA) valides, bit S à zéro. Aucune réponse NTP n’est injectée.

1. Les NA 1 et 2 suivent les deux premières sollicitations (NS). La pause de TX de 6,15 à 14 s décale les sondages des trois derniers amonts.
2. À 70 s, TX s’arrête de nouveau. La NS 3, demandée par le premier amont, attend dans le magasin. La NA 3 arrive sur MII RX avant son départ et fournit une MAC provisoire au client. Ce dernier prépare sa sonde. L’entrée du cache expire à 76 s.
3. À 78 s, la consultation pour un autre amont échoue. Selon le scénario, la NS 3 a déjà quitté le MAC ou reste en file jusqu’à 79 s. Les deux cas exigent que le client attende le terme de la garde pour déposer sa quatrième commande. L’échéance est commune aux quatre amonts.
4. Le banc exige la prise de cette quatrième commande par ICMPv6 puis la réception de sa trame complète sur les sorties MII. L’intervalle entre les départs est mesuré sur le quartet haut de `D5`. L’horloge TX est à 25 MHz. Les horloges SYS et NET restent à 100 et 50 MHz.

## Contrôles et portée

- Le [module de mesure](top.sv) vérifie que les quatre compteurs de garde sont égaux. Le [pilote](exact.cpp) reconstitue la valeur attendue à partir des admissions, transferts finaux ICMPv6, confirmations du SFD et fronts NET. Le masque et le compteur sont comparés à chaque front NET exécuté. Les sauts ne franchissent pas les débordements de diviseur.
- Le [contrôle](check.py) exige la confirmation de chaque SFD, le décompte des huit ticks jusqu’à zéro et le départ de la quatrième NS après réouverture. Le délai maximal de 125 ms entre la fin de la garde et la demande suivante est un contrôle de progression propre à ce scénario. Il ne constitue pas une garantie de service générale.
- Le [décodeur](../../mii/frames.py) vérifie les adresses, la cible, les sommes ICMPv6 et UDPv6 et les FCS des 21 trames. Les 17 sondes NTP sont associées à leurs propres horodatages. Aucune relance de NS, perte de confirmation, notification d’échec ou modification de l’époque n’est admise.
- Les périodes inactives sont accélérées par multiples de huit cycles NET. Les seuls états avancés par le banc sont `clock.acc`, `nbr.age_div`, `client.res_div` et, avec TX en marche, `lat.progress`. Les quatre valeurs sont comparées aux nombres théoriques de fronts. Les compteurs de garde du client restent pilotés par le RTL. La simulation préserve deux marges distinctes autour des événements, 96 et 192 cycles NET. Le générateur pseudo-aléatoire suit uniquement les fronts exécutés. Une fois les contrôles de trame effectués, la comparaison entre marges exclut les ports UDP source, les fractions aléatoires de Transmit et les sommes UDP et FCS associées.
- Les instants sont simulés. Le banc observe les sorties MII du top Verilog avant synthèse. Aucun accès à la carte ni trafic réel.

## Rejeu

Depuis la racine avec Verilator 5.048, G++, Bash, Python 3.10 ou plus récent et les deux profils générés du candidat dans `ND`.

```bash
set -euo pipefail
umask 077
unset PYTHONOPTIMIZE
D=docs/reports/r02-nd6-20270101/guard/exact
WORK=$(mktemp -d out/nd-guard.XXXXXXXX)
python3 -B "$D/run.py" --workers 4 "$ND" "$WORK" | diff -u "$D/results.csv" -
```
