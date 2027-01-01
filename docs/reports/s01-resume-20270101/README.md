# S01 · Reprise des réponses sur les deux tops

**1er janvier 2027 · Les 664 scénarios donnent les mêmes événements sur les profils compact et SFD.** Par profil, sur 1 832 admissions du routeur, on compte **1 152 réponses complètes, 16 retours arrière et 664 retraits après commit**. Chaque réponse complète donne exactement une confirmation. Aucune confirmation ne sort pour les réponses retirées. La requête fraîche qui suit chaque perturbation reçoit une réponse complète signée.

La suppression peut se produire après le début du préambule. On observe **96 préfixes de 12 quartets et 64 de 18 quartets** sur les broches MII simulées. Les 504 autres retraits après commit sont silencieux. Le contrôle porte sur le chemin numérique. La réaction d’un PHY à une horloge arrêtée ou à une trame coupée reste hors de ce banc.

## Scénarios

Le [banc du top](top.sv) utilise le [démarrage synchronisé](../s01-turn-20270101/locked.svh) et le [générateur MII](../s01-access-20270101/cases.py). Les deux Verilog sont ceux de la [réouverture maintenue](../s01-turn-20270101/README.md). Les [empreintes et résultats](results.txt) identifient les entrées. Le banc n’exerce aucune interface matérielle.

| [Séries](cases.csv) par profil | Cas | Admissions | Réponses complètes | Retours arrière | Retraits après commit |
|---|---:|---:|---:|---:|---:|
| Deux réponses et une sonde intercalée | 40 | 80 | 80 | 0 | 0 |
| Témoins sans perturbation | 8 | 16 | 16 | 0 | 0 |
| Saut seul | 112 | 224 | 144 | 16 | 64 |
| Pause de 120 µs, avec ou sans saut | 480 | 1 440 | 864 | 0 | 576 |
| Pause de 900 µs et magasin plein, avec ou sans saut | 24 | 72 | 48 | 0 | 24 |

- Les [40 paires](../tx-latency-20261230/authfollow/README.md) conservent les deux phases TX de 8 et 19 ns, le premier client IPv6 signé, les quatre modes suivants et les écarts additionnels de 8 à 13 quartets pour IPv4 clair. L’écart minimal entre SFD RX est vérifié à 12 320 ns. Chaque combinaison passe avec et sans écho IPv6 de 1 518 octets FCS inclus. Le banc avance une échéance du client. L’ordre observé est première réponse, sonde, deuxième réponse. La sonde réelle du profil actuel est IPv4 en clair. L’ancienne variante instrumentée avec un amont IPv6 signé reste documentée dans son rapport.
- Les [injections](run.py) commandent une seule variation de ±1 s par l’entrée de l’horloge, pour un front SYS. Les quatre modes IPv4/IPv6 en clair ou signés passent avec chaque signe et chaque phase. Le saut à 20 ns après admission entraîne un mot final en erreur et un retour arrière du magasin. À 100 ns après admission, après commit, juste avant le SFD ou entre SFD et capture SYS, la réponse a déjà gelé T3 avant de voir la nouvelle époque. Les 64 retraits correspondants laissent 18 quartets, soit le préambule, le SFD et un octet de destination. Au front de capture ou 10 ns plus tard, la capture reste dans l’époque du lancement et les 32 premières réponses concernées sont complètes.
- Les pauses de 120 µs croisent les 16 couples de modes, les deux phases, trois commandes (sans saut, +1 s, −1 s) et cinq positions. On arrête TX au front descendant après le dixième quartet de préambule, le quartet D du SFD, le premier quartet des données, le 80ᵉ ou l’avant-dernier quartet de la trame. Les autres horloges restent actives. En cas de saut, il survient vers le milieu de la pause. La première réponse se termine si son SFD est passé. Sinon, le préambule atteint 12 quartets avant coupure. La deuxième réponse, déjà engagée ou admise pendant la pause, est retirée sans émission. La requête suivante est envoyée après reprise.
- La série de 900 µs arrête TX après le premier quartet de données. Elle intercale quatre échos maximaux avant la nouvelle requête. Le signal de magasin plein est observé dans les 24 essais. Les sauts éventuels surviennent environ 650 µs après le début de la pause. Les 448 sauts de la campagne déclenchent également une sonde IPv4. La requête fraîche qui suit un saut reçoit LI 3 et strate 16, celle qui suit une pause sans saut reçoit LI 0 et strate 2.

## Ce qui est comparé

Le [contrôle](check.py) joint les événements en ordre de transfert, avec une identité de requête distincte par port UDP et nonce d’origine. Il vérifie la correspondance entre l’admission du routeur, la fin sur `rp`, la fin NET et le dernier mot remis au magasin. Les 16 fins en erreur entraînent chacune un retour arrière sans position de suivi. Sur ces entrées partielles le dernier octet est effacé, le contrôle du CRC et de la somme UDP s’applique aux trames commises.

Pour chaque commit, le contrôle recalcule le CRC Ethernet, décode IP, vérifie les sommes UDP ou ICMP, les demandes ARP, la signature des réponses CMAC avec le vérificateur de référence et le contenu du ticket de suivi. Il compare chaque octet du MAC aux mots du magasin et chaque quartet visible aux broches, préambule et FCS compris. Les horodatages des quartets et les 24 fronts minimaux d’intervalle sont vérifiés en temps actif.

La capture au troisième front SYS strictement après le SFD interne est recalculée depuis la date initiale, l’incrément nominal et l’éventuel saut. Le contrôle confronte la cible au T3 du paquet et vérifie l’écart de 429 unités NTP, la quarantaine et le résultat attendu selon le scénario. La plus grande erreur absolue entre T3 et capture sur une réponse livrée est de **46,333 ns**. Les 3 084 commits, tous protocoles inclus, donnent 2 420 confirmations identiques à la sortie du magasin et à la consommation NET. Cinq mutations locales des traces sont détectées, dont l’ajout d’une confirmation et la transformation d’un retrait en succès.

## Temps de service et reprise

Le [détail par requête](replies.csv) démarre à la prise par le routeur. Il s’arrête au retour arrière ou au dernier quartet du FCS. Pour une trame masquée, cette fin désigne le dernier créneau interne de la trame, y compris les quartets silencieux. La colonne `pause_overlap_ns` retire exactement l’intersection de l’intervalle et de la suspension. Les fronts TX sont comptés dans l’intervalle ouvert au départ et fermé à l’arrivée.

| Maximum observé par profil | Valeur |
|---|---:|
| Admission → fin, temps écoulé | 915,344 µs |
| Admission → commit ou retour arrière, temps actif | 3,740 µs |
| Commit → fin d’une réponse serveur, temps actif | 200,724 µs |
| Admission → fin d’une réponse serveur, temps actif | 204,464 µs ou 5 112 fronts TX |
| Commit → fin, tous protocoles, temps actif | 332,884 µs |
| Reprise → fin des réponses serveur déjà admises | 582 fronts TX |
| Reprise → fin de tout le préfixe déjà commis | 6 727 fronts TX |
| Reprise → dernière fin de la série, arrivées ultérieures incluses | 13 415 fronts TX |

Les maxima peuvent concerner des trames distinctes. À la reprise, le [budget du magasin](../store-20261231/README.md#s01--borne-conditionnelle-après-commit) s’applique au préfixe déjà commis, même si sa première trame est entamée. Il couvre le travail aval résiduel, les 1 024 mots, 64 fins, une confirmation antérieure et un délai de publication complet. Avec les horloges nominales redevenues continues, sans sous-alimentation et avec consommation des confirmations, ce budget vaut **493,550 µs**, soit au plus **12 339 fronts TX** après arrondi supérieur. Le contrôle vérifie ce plafond sur `prefix_tx` et compare chaque intervalle actif depuis le commit au budget en nanosecondes.

Les 13 415 fronts de `drain_tx` incluent aussi les trames que le magasin plein n’avait pas encore acceptées, la sonde éventuelle et la dernière requête envoyée après reprise. Cette valeur est propre au plan de trafic fini. Le budget depuis le commit de chaque trame s’applique séparément. Le banc ne borne pas la durée d’une pause libre, le temps avant l’admission d’une requête, ni la fin d’un trafic continuellement renouvelé.

## Rejeu

Utiliser Verilator, Python sans optimisation et OpenSSL depuis la racine du dépôt. Fournir les chemins privés des deux Verilog et un répertoire neuf. Les traces restent dans ce répertoire.

```sh
set -euo pipefail
umask 077
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden:${PYTHONPATH:-}"
D=docs/reports/s01-resume-20270101
mkdir "$WORK"
bash "$D/build.sh" "$COMPACT" "$WORK/compact"
bash "$D/build.sh" "$SFD" "$WORK/sfd"
python3 "$D/run.py" "$WORK/compact"
python3 "$D/run.py" "$WORK/sfd"
python3 "$D/check.py" "$WORK" "$WORK"
cmp "$D/cases.csv" "$WORK/cases.csv"
cmp "$D/replies.csv" "$WORK/replies.csv"
```
