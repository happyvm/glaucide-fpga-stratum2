# N01 — Fragmentation et options IP sur le profil MII scindé v9

**Les 81 sondes et les 94 témoins donnent le résultat prévu par le cœur 32 bits.** Les 51 refus au filtre IP restent silencieux. Sur 30 sondes admises par ce filtre, 23 produisent une réponse et sept restent silencieuses après le démultiplexage. Les 94 témoins NTP aboutissent, dont 19 signés.

| Sondes uniquement | IPv4 | IPv6 |
|---|---:|---:|
| Entrées MII | 36 | 45 |
| Rejets au filtre IP | 20 | 31 |
| Silences après admission IP | 1 | 6 |
| Réponses NTP en clair | 13 | 3 |
| Réponses NTP signées | 1 | 1 |
| Réponses écho | 1 | 1 |
| Erreurs ICMP de port inaccessible | 0 | 3 |

Le contrat retenu est celui du [filtre natif](../../../../rtl/src/ip_rx32.rs), du [traitement des ports IPv6 fermés](../../../../rtl/src/icmp6_unreachable32.rs) et des [cas d’intégration natifs](../../../../rtl/tests/support/native_gigabit_cases.rs). La table historique T5.5 de [sécurité](../../../security.md) décrit un ancien chemin qui excluait toutes les options IPv4 et toutes les extensions IPv6. Sur ce profil, l’acceptation d’un fragment IPv6 atomique exige **UDP directement après l’en-tête Fragment**. La restriction concerne aussi les requêtes écho.

## IPv4

- Le filtre refuse MF ou un décalage non nul, seuls ou combinés. DF seul est admis. Le banc présente aussi une requête UDP complète divisée en deux fragments de même identité, dans les deux ordres. Aucune réponse ne résulte de leur juxtaposition.
- Les dix longueurs d’en-tête de 24 à 60 octets avec NOP et EOL donnent chacune une réponse NTP. Une option inconnue de longueur deux, une option traversant une frontière de mot et une valeur contenant les octets 131 et 137 sont acceptées. Le filtre vérifie la structure de ces options et la somme de l’en-tête.
- Les types 131 et 137 en position de type, les longueurs 0, 1, absente ou excessive, un octet non nul après EOL et une option altérant la somme de l’en-tête sont rejetés. Aucun message ICMP n’est produit.
- L’écho direct avec options valides répond sans options. Les variantes fragmentées ou contenant un routage par source sont silencieuses. Le datagramme UDP valide avec options sur le port 124 franchit le filtre IP sans générer d’erreur ICMPv4.

## IPv6

Le filtre accepte UDP et ICMPv6 directs. Il accepte également la chaîne `44 → 17` si l’en-tête Fragment est complet, le décalage et M valent zéro, et il subsiste une charge. Les tests couvrent les identifiants nul et maximal, les champs réservés non nuls, la signature et l’indépendance d’un datagramme atomique intercalé entre deux morceaux de même identification. Les paires complètes dans les deux ordres ne déclenchent aucun réassemblage.

Les en-têtes Hop-by-Hop, Destination Options, Routing, AH, ESP, No Next Header et les chaînes testées restent sans réponse. Cela inclut les chaînes `0 → 44 → 17`, `44 → 60 → 17` et `44 → 44 → 17`. Le banc observe aussi le refus d’un écho ICMPv6 avec Fragment atomique ou Hop-by-Hop. Il n’attend aucun message Parameter Problem pour ces exclusions du profil.

Le filtre rejette une identification incomplète ou un en-tête Fragment sans charge. Il transmet en revanche une charge UDP tronquée après l’en-tête Fragment complet et une requête UDP de somme incorrecte. Aucune de ces deux entrées ne donne lieu à une décision NTP ou à une émission.

### Port 124 fermé

Le banc vérifie l’ICMPv6 Destination Unreachable de type 1, code 4, les adresses inversées, les quatre octets réservés nuls, la somme et la citation exacte du paquet IP.

| Paquet invoquant l’erreur | Citation reçue | Taille IPv6 de la réponse |
|---|---:|---:|
| UDP direct sans charge applicative | 48 octets | 96 octets |
| UDP atomique, 3 octets applicatifs | 59 octets | 107 octets |
| UDP atomique, paquet IPv6 de 1 500 octets | 1 232 octets | 1 280 octets |

Les citations atomiques conservent la classe de trafic, le label de flux, la limite de sauts, l’identification, l’octet réservé `0xa5` et les deux bits réservés à un. Les erreurs avec somme UDP nulle ou incorrecte ne sont pas validées. Un premier fragment avec M et un paquet Hop-by-Hop n’atteignent pas le traitement du port fermé.

Une seconde demande valide est silencieuse dans les deux ordres, direct puis atomique et atomique puis direct. Le moniteur observe le compteur de limitation actif dans les deux cas. Il reste respectivement 4 997 483 et 4 997 518 cycles NET. Le banc ne mesure pas la réouverture au bout des 100 ms prévues.

## Méthode et limites

Le [pilote](check.py) rejoue 19 séries indépendantes sur le RTL généré. Chaque sonde ou groupe de fragments est encadré par deux requêtes NTP légitimes dans la même famille. Deux sondes voisines partagent le témoin intermédiaire. Chaque série démarre avec un témoin en clair et finit par un témoin signé avec la clé synthétique publique 1. Le banc initialise la synchronisation avec le scénario de jour ordinaire du dépôt. Le reste du chemin réseau, les horloges et les limiteurs fonctionnent sans intervention.

Le [moniteur passif](watch.sv) relève les transferts de métadonnées à la décision IP, y compris les 42 bits du descripteur de fragment, puis les captures et validations de ports fermés. Le [moniteur MII existant](../../xleave-20261230/watch.sv) fournit les quartets RX et TX, les décisions NTP, les mots au commit et les confirmations. Le pilote rapproche chaque entrée des octets injectés, vérifie les sorties attendues avant la requête suivante, les FCS, les sommes, les signatures, les origines NTP et les confirmations. Aucun départ supplémentaire n’est autorisé, hormis la requête ARP identifiée au démarrage de chaque série.

Dans les [résultats](results.csv), `expected_ip` et `observed_ip` distinguent le refus, UDP direct, UDP atomique et ICMP. `expected_tx` et `observed_tx` donnent la réponse MII. `error_path` distingue une erreur ICMPv6 émise, une validation négative et la limitation. Les délais `rx_tx_sfd_ns` sont mesurés entre les deux SFD simulés. Les [contrôles négatifs](controls.py) inversent les 81 décisions d’admission, retirent un quartet du témoin final des 19 séries et altèrent les trois citations après recalcul des sommes ICMPv6 et Ethernet. Les 103 altérations sont détectées.

Cette campagne concerne le profil compact, les destinations locales IPv4 et IPv6 link-local, une phase TX de 8 ns et un trafic espacé. Elle ne qualifie ni la charge continue, ni la récupération du limiteur, ni les autres volets de N01. Les essais AH et ESP vérifient le refus au premier champ Next Header. Aucune association de sécurité n’est établie.

## Rejeu hors ligne

Depuis la racine du dépôt avec Python 3.10 ou plus récent, Icarus et OpenSSL. Le SHA-256 du RTL v9 utilisé vaut `ba3dc917547199dc9490a149d1ea79571d4eb6d3819cff82b6badd20ab07617e`. Le pilote utilise exclusivement des fichiers locaux et des processus Icarus séquentiels.

```bash
set -euo pipefail
d=docs/reports/network-20261230/ip
top=out/tx-accuracy-20261230/v9/rtl/arty_top.v
work=$(mktemp -d)
python3 -B "$d/check.py" "$top" "$work" | diff -u "$d/results.csv" -
python3 -B "$d/check.py" "$top" "$work" --recheck | diff -u "$d/results.csv" -
python3 -B "$d/controls.py" "$work"
```
