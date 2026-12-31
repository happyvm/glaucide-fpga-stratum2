# S01 et S02 — Mode classique et entrelacé jusqu’au SFD

**Le mode suit la bonne réponse dans les 80 cas du RTL compact v9.** Dans les huit essais où la file `ef` retient la fin de la réponse 2, le registre du serveur indique déjà le mode opposé à la sortie de la file. Le magasin conserve le bit transporté avec le FCS. Il autorise les 20 réponses entrelacées et coupe les huit classiques devenues tardives.

| Réponses préparées | Nombre | Résultat aux broches MII simulées |
|---|---:|---|
| Classiques à l’heure | 52 | Trames complètes. SFD confirmé moins T3 de −5,123 à −4,889 ns. |
| Classiques en retard | 8 | Coupure après 18 quartets, soit le préambule, le SFD et un octet de destination. Aucune confirmation publiée. |
| Entrelacées, banque principale | 12 | Trames complètes. T3 égal au SFD confirmé de la réponse désignée. |
| Entrelacées, banque secondaire | 8 | Même égalité exacte après promotion en banque secondaire. |

Les retards des huit classiques annulées vont de 7,435 à 49,955 µs. Les 20 T3 historiques précèdent le SFD courant de 49,120 à 113,600 µs. Pour les 28 réponses hors fenêtre, `outside=1`, `late=0` et `pending=0` au front `sfd_e`. Le choix de mode détermine donc à lui seul lesquelles sont coupées. Le bit de mode dans les octets invalides du FCS ne modifie aucun octet émis.

## Scénarios

Le [pilote](mode.py) envoie au MII simulé quatre requêtes par séquence, avec 1 000 cycles RX de repos entre requêtes. Il répète cinq séquences en IPv4 et en IPv6, en clair et avec la clé synthétique publique 1. La phase TX vaut 8 ns. Les horloges SYS, NET et MII restent à 100, 50 et 25 MHz.

| Plan | T2 demandé par les requêtes 1 à 4 | Témoin | Avec blocage |
|---|---|---|---|
| `seed` | 0, 0, 0, 0 | Quatre classiques. Les T2 relevés servent aux autres essais avec les mêmes arrivées. | Aucun blocage. |
| `main` | 0, 1, 0, 3 | Classique, entrelacée, classique, entrelacée. | La 2 entrelacée sort. La 3 classique attend son tour derrière elle et expire. La 4 présente le T2 de la 3 sans confirmation et revient au mode classique. |
| `old` | 0, 0, 1, 0 | Classique, classique, entrelacée, classique. | La 2 classique a promu l’entrée de la 1 puis expire. La 3 reprend la confirmation de la 1 depuis l’autre banque. La 4 classique sort normalement. |

Zéro indique une requête classique. Les nombres positifs désignent une réponse de la séquence. La requête 4 du cas `main` bloqué présente volontairement un T2 connu du banc que le client n’aurait pas pu lire sur le fil.

Le [moniteur SystemVerilog](mode.sv) force uniquement `word_tx_cross.full` pendant le blocage, du premier front descendant NET après le FCS de la réponse 2 jusqu’à six cycles NET après l’observation du nouveau mode. Il vérifie à chaque front montant que la tête de `ef` reste identique et qu’aucune écriture ne passe. La pause artificielle dure de 47,460 à 49,960 µs. Cette injection vérifie la résistance à la contre-pression. Elle ne démontre pas qu’un tel blocage survient naturellement sur carte.

Exemple IPv6 clair, en nanosecondes de simulation. Le FCS de la 2 entre dans `ef` à 124 715. La 3 écrit son mode à 174 555. Le dernier mot de la 2 quitte `ef` à 174 695, puis le magasin le valide à 174 735. À 175 615, le domaine SYS capture le SFD de la 2.

| Plan | Bit au FCS de la 2 | Registre serveur à la sortie de la 2 | Bit au commit de la 2 | Bit à la capture de la 2 | Conséquence pour la 2 |
|---|---:|---:|---:|---:|---|
| `main` | 0 | 1 | 0 | 0 | Émission complète |
| `old` | 1 | 0 | 1 | 1 | Annulation |

## Contrôles et limites

- Le [modèle à deux banques](../../xleave-20261230/score.py) compare chaque décision aux requêtes MII et aux confirmations effectivement publiées. Le pilote vérifie l’origine et le T3 de chaque réponse. Il exige le mode prévu à `send_o && at40`, puis contrôle `classic_t3` à chaque front descendant NET jusqu’à l’écriture suivante.
- Au FCS, le dernier mot a `keep=1100`. Son bit 6 correspond à `data[0]`. Le pilote compare les 38 bits à l’entrée et à la sortie de `ef`, puis au commit. Il vérifie le T3 reconstruit, la borne basse `T3 − 343` modulo 2⁶⁴ et le bit 64 de `target_head` au front `sfd_e`. Il recalcule la fenêtre de ±429 unités NTP sur la date SYS compensée de 86 unités.
- Les traces du [banc d’expiration](../../tx-expiry-20261230/stall/positions.py) permettent de reconstituer les trames consommées par le MAC, y compris celles tronquées sur les broches. Le pilote vérifie l’intégralité des quartets MII visibles, les FCS, les sommes UDP et les signatures CMAC. Il rapproche les confirmations de chaque commit et exige le retrait par la voie d’échec pour chaque annulation.
- Les [contrôles négatifs](controls.py) inversent séparément le registre, le marqueur au FCS, le marqueur à la sortie de `ef`, le mode décodé au commit, celui de la tête du magasin ou la décision de rejet. Les 48 traces altérées sont refusées.

Dans les [résultats](results.csv), `usage` vaut 0 pour le mode classique, 2 pour la banque principale et 3 pour la secondaire. `live_cross` donne le registre du serveur à l’instant où le dernier mot quitte `ef`. Les colonnes `classic_*` décrivent le mode attaché à la trame. Les temps suffixés `_ns` sont absolus depuis le démarrage du simulateur. `t3` et `internal_sfd` sont des horodatages NTP hexadécimaux. La capture interne existe aussi pour les réponses annulées.

Ces essais ciblent le profil MII temps réel, un pair par séquence et un jour ordinaire après initialisation synthétique de la synchronisation. Ils ne couvrent ni KoD, ni saut d’horloge, ni horloge accélérée, ni autre phase TX. Ils ne remplacent pas une preuve générale de la conservation du mode ou une qualification physique.

## Rejeu hors ligne

Depuis la racine du dépôt, avec Python 3.10 ou plus récent, Icarus et OpenSSL. Le SHA-256 du fichier `arty_top.v` utilisé vaut `ba3dc917547199dc9490a149d1ea79571d4eb6d3819cff82b6badd20ab07617e`.

```bash
set -euo pipefail
d=docs/reports/tx-accuracy-20261230/mode
top=out/tx-accuracy-20261230/v9/candidate/arty_top.v
work=$(mktemp -d)
python3 -B "$d/mode.py" "$top" "$work" | diff -u "$d/results.csv" -
python3 -B "$d/mode.py" "$top" "$work" --recheck | diff -u "$d/results.csv" -
python3 -B "$d/controls.py" "$work"
```
