# N01 · Intégrité Ethernet, IP et transport

Le [banc d’intégrité](check.py) utilise les horloges SYS, NET, SYNC, RX et TX du top scindé. Il conserve le générateur du [banc de broches](../../../../rtl/hdl/tests/arty_channels_tb.sv), en élargissant le fichier de stimulus d’un bit pour piloter `RX_ER`. Les demandes sont séparées de 24 périodes RX, l’intervalle minimal à 100 Mbit/s. Une série s’achève par un délai de vidage de 232 µs.

**Les deux configurations donnent les mêmes comptages.** Le [profil compact](p8.csv) utilise la phase TX de 8 ns et le [profil complet](p21.csv) celle de 21 ns. Le tableau donne les résultats par profil. Les séries partent d’une synchronisation synthétique en strate 2. Les erreurs sont injectées uniquement dans les fichiers MII lus par Icarus.

| Séries par profil | Trames RX | Refus | Réponses | Objet du contrôle |
|---|---:|---:|---:|---|
| FCS | 320 | 256 | 64 | Chacun des 32 bits du FCS inversé séparément pour huit classes de trafic. |
| Somme IPv4 | 60 | 48 | 12 | Les 16 bits de la somme d’en-tête pour les demandes NTP claires et signées et pour les échos. |
| Somme UDP | 80 | 64 | 16 | Les 16 bits dans les deux familles, avec et sans CMAC. |
| Somme ICMP | 60 | 48 | 12 | Les 16 bits pour les deux types d’échos et les sollicitations de voisinage. |
| Zéro UDP | 32 | 4 | 28 | Zéro absent accepté en IPv4, refusé en IPv6. Zéro calculé transmis sous la forme `0xffff` accepté dans les deux familles. |
| Erreur PHY | 64 | 32 | 32 | `RX_ER` sur le premier ou le dernier quartet de l’en-tête Ethernet ou au premier ou dernier quartet du FCS. Le CRC reste exact. |
| **Total des 30 séries** | **616** | **452** | **164** | **616 crédits rendus et 104 abandons de trames en préparation.** |

Les huit classes sont les requêtes NTP en clair et avec signature IPv4/IPv6, les échos ICMPv4 et ICMPv6, ARP et NDP. Les trames d’écho couvrent les quatre longueurs de dernier mot et vont jusqu’à la MTU de 1 500 octets. Les erreurs de somme IP ou de transport ont toutes un FCS correct. Le générateur vérifie les sommes des stimuli par réduction modulo 65 535 sur les mots de 16 bits et calcule le FCS par zlib. Pour le zéro calculé, le port source est choisi de façon à obtenir la somme voulue. Toutes les signatures utilisées par ce banc sont calculées par OpenSSL avec les clés synthétiques publiques 1 et 1 024.

## Trames mêlées et tours de file

La [rafale continue](burst.py) réunit les huit classes, avec 32 entrées erronées et 32 bonnes, puis 112 échos alternés dont 16 erronés. Les [résultats compacts](long8.csv) et [complets](long21.csv) donnent chacun 176 crédits débités et restitués, 128 réponses, 48 rejets et 23 retours en arrière avant validation. Les 129 trames émises comprennent la résolution ARP initiale. Elles font deux tours des 64 cases de confirmation. Le banc rapproche chaque réponse de sa propre requête par un identifiant unique. Il tolère une permutation de l’ordre des réponses.

## Contrôles de bout en bout

1. Le [moniteur commun](monitor.sv) relève les opérations de crédit dans les domaines RX et SYS, les timestamps, les mots en sortie du retrait du FCS et les décisions du serveur. À chaque front RX, il rapproche le solde de l’entrée de son propre décompte. Aucun abandon du pont RX n’est attendu.
2. Le pilote recompose chaque trame sans FCS à partir des mots et du masque des octets valides. Une fin en erreur est attendue exactement pour un mauvais FCS ou une erreur du PHY. Les horodatages de réception restent espacés comme les trames, à une unité fractionnaire NTP près.
3. En sortie, le pilote vérifie préambule, intervalle minimal, longueur, FCS, adresses, sommes et contenu. Les demandes NTP ont une origine unique. Les réponses doivent reprendre cette origine et le T2 correspondant, être de strate 2 et porter la signature attendue le cas échéant. Les échos et les réponses ARP et NDP sont comparés octet par octet pour leur charge utile. La trame ARP de démarrage est contrôlée séparément.
4. Pour chaque série, les nombres d’octrois et de fins TX sont égaux à la somme des validations et des abandons. Le décompte ne permet pas à lui seul d’attribuer chaque fin à un octroi précis. Le moniteur refuse une annulation après validation ou une rupture d’émission. Le pilote exige le retour des 16 crédits disponibles et la vidange des files observées, sans reset de récupération.

Les [708 altérations de traces](controls.csv) par profil vérifient que le pilote détecte les erreurs de phase TX, de mot, de date, de crédit et d’admission, les réponses manquantes et l’altération de l’adresse MAC même après recalcul du FCS. Le pilote vérifie chaque trace intacte avant les altérations. Les essais ne couvrent pas toutes les combinaisons de phase, de charge et d’erreurs simultanées.

## Rejeu

Le [rejeu commun](../README.md#rejeu) exécute les deux configurations. Pour le profil compact seul, depuis la racine du dépôt avec Python, Icarus et OpenSSL.

```bash
set -euo pipefail
d=docs/reports/network-20261230/integrity
top=out/tx-accuracy-20261230/v9/rtl/arty_top.v
w=$(mktemp -d)
python3 -B "$d/check.py" "$top" "$w/p8" | diff -u "$d/p8.csv" -
python3 -B "$d/controls.py" "$w/p8" | diff -u "$d/controls.csv" -
python3 -B "$d/burst.py" "$top" "$w/long8" | diff -u "$d/long8.csv" -
```

Pour les journaux complets, préciser `--phase 21` aux trois pilotes. Les deux pilotes de simulation acceptent `--recheck`. Ils vérifient la phase à partir des instants des impulsions SFD observées dans le journal.
