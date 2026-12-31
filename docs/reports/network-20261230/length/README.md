# N01 · MTU et longueurs IP et UDP sur le top MII scindé

**Les 182 cas du profil compact v9 respectent le contrat de longueur.** Les 18 sondes de reprise obtiennent une réponse horaire de strate 2 après une série de trames rejetées. À la MTU de 1 500 octets, les deux familles répondent aux requêtes NTP signées et aux échos. Une trame Ethernet de 1 519 octets contenant une requête NTP intacte suivie de données excédentaires reste sans réponse.

| Famille | Cas | NTP clair | Dont reprise | NTP signé | Écho | Silence |
|---|---:|---:|---:|---:|---:|---:|
| IPv4 | 92 | 16 | 9 | 3 | 6 | 67 |
| IPv6 | 90 | 16 | 9 | 3 | 6 | 65 |
| **Total** | **182** | **32** | **18** | **6** | **12** | **132** |

Le [CSV](results.csv) contient une ligne par stimulus vérifié. Chaque simulation commence aussi par une résolution ARP de démarrage, contrôlée séparément et exclue du tableau.

## Contrat vérifié

- [MII](../../../../rtl/src/mii_rx.rs#L26-L46) limite la trame à 1 518 octets, FCS inclus, hors préambule et SFD. Un dépassement transmet le 1 518ᵉ octet avec `last.err`. Le contrôle du minimum Ethernet ne relève pas de cet étage. Dans les cas très courts, le banc vérifie que la pile ne répond pas à un en-tête incomplet.
- [IP natif](../../../../rtl/src/ip_rx32.rs#L119-L158) demande une longueur totale IPv4 supérieure à la taille de l’en-tête et une longueur utile IPv6 non nulle. Il [limite le flux](../../../../rtl/src/ip_rx32.rs#L258-L286) à la longueur déclarée et attend la fin physique pour propager une erreur tardive. Une troncature après admission de l’en-tête produit une fin en erreur. Les octets excédentaires après la limite IP sont ignorés jusqu’à la fin Ethernet, conformément à la [politique de bourrage](../../../security.md#b-paquets-malformés-surdimensionnés-blocages) et au [modèle IPv6](../../../../tools/golden/ipv6.py#L46-L56).
- [UDP](../../../../rtl/src/udp_rx32.rs#L111-L148) exige l’égalité exacte entre sa longueur et la charge IP. Le [modèle du dépôt](../../../../tools/golden/udp.py#L32-L52) applique également cette égalité. Le récepteur natif transmet à NTP uniquement si le corps est non vide, avec une longueur UDP déclarée entre 9 et 1 518 inclus. Cette dernière borne interne n’augmente pas la MTU. En présence d’une fin IP en erreur, un flux déjà engagé vers NTP doit lui aussi se terminer en erreur.
- Le [profil mixte](../../../ntp-rfc-tests.md#extensions-authentification-et-ports-udp) accepte les requêtes NTP de 48 octets en clair et de 68 octets avec signature, ainsi que les extensions signées valides. À la MTU, les charges UDP atteignent 1 472 octets en IPv4 et 1 452 en IPv6. Le serveur renvoie 68 octets signés dans les deux cas.

## Couverture et observations

Le [pilote](length.py) injecte des quartets MII dans le [banc du dépôt](../../../../rtl/hdl/tests/arty_channels_tb.sv). Le [moniteur passif](length.sv) relève les transferts au retrait du FCS, à la sortie IP vers UDP ou ICMP, après UDP vers NTP et lors de la décision du serveur. Pour chaque flux, le pilote compare tous les octets valides et les bits `keep`, `last` et `err` aux valeurs calculées à partir du stimulus. Il vérifie également les longueurs dans les métadonnées et active `CHECK_METADATA` sur les canaux compacts.

- Les petits échos IPv4 de 8 à 11 octets ont un bourrage Ethernet non nul jusqu’à 64 octets FCS inclus. Le banc compare les données d’écho renvoyées, la taille et le bourrage à zéro de la réponse. Les essais `ip_tail_*` ajoutent volontairement 1, 2, 3, 4 ou 17 octets après un datagramme IP complet, puis vont jusqu’à la limite Ethernet et un octet au-delà. Cette tolérance du récepteur dépasse le seul bourrage nécessaire au minimum Ethernet.
- Les séries `wire_ip_*`, `ip_body_*`, `udp_field_*` et `short_both_*` couvrent des en-têtes tronqués, les longueurs nulles, les deux côtés du seuil de huit octets UDP, les écarts de ±1, le bit de poids 2 048, les seuils 1 518 et 1 519 et des valeurs allant jusqu’à 65 535. Lorsqu’on change uniquement le champ UDP, la somme est recalculée sur le corps IP réellement fourni. Lorsqu’on change uniquement la longueur IPv4, le pilote recalcule la somme de l’en-tête.
- Les séries `payload_*` et `cut_*` distinguent corps courts cohérents et troncatures. Par exemple, `payload_47` remet 47 octets sans erreur à NTP, qui garde le silence. Dans `cut_1`, la requête en annonce 48 mais seuls 47 arrivent, avec erreur terminale IP et UDP. Au total, 50 fins IP portent une erreur, dont 28 la transmettent à un flux UDP déjà engagé.
- Les séries `cmac_mtu_*`, `udp_mtu_*` et `echo_mtu_*` encadrent la MTU. La première emploie une extension signée de type `0xf501` aux tailles IP 1 496, 1 500 et 1 504. La deuxième emploie aux tailles IP 1 497 à 1 501 une charge ayant un début NTP mais aucun authentificateur valide. Jusqu’à la MTU, le flux UDP entier parvient sans erreur au serveur qui reste silencieux. La troisième vérifie les échos à 1 499, 1 500 et 1 501 octets.
- Les sondes `probe_*` suivent la trame précédente après 24 cycles MII au repos, sans reset intermédiaire. Les adresses sources varient entre cas. Chaque réponse unicast doit retrouver sa position dans la séquence, ses adresses et son contenu. Le pilote décode les quartets TX, vérifie préambule, FCS, taille physique, bourrage, sommes, ports UDP, origine NTP et éventuelle signature. Les [18 contrôles négatifs](controls.py) altèrent une copie des traces en mémoire. Les 18 sont détectés.

## Interprétation et limites

Le profil scindé tourne en simulation à 100, 50 et 25 MHz. Le [préchargement synthétique](../../rust-review-20261222/leap.sv) place la discipline en état synchronisé sur un jour ordinaire. Le [générateur de signature](../../xleave-20261230/replay.py#L33-L41) utilise OpenSSL et la seule clé publique de banc 1, représentée sur 128 bits. Le banc ne modifie ni la logique ni le limiteur.

Le premier essai continu IPv6 a donné huit réponses horaires puis onze KoD `RATE`. Les sources lien-local partagent le même [préfixe de limitation /64](../../../../rtl/src/ntp_server32.rs#L469-L478). Pour isoler le contrôle des longueurs, le CSV retient trois simulations IPv6 distinctes, indices 1 à 11, 12 à 61 et 62 à 90, avec respectivement sept, six et six réponses NTP normales. IPv4 utilise une seule simulation. Chaque série de rejets et sa sonde restent dans la même simulation.

Les colonnes `ip_field` et `udp_field` indiquent les valeurs préparées avant troncature, même si les octets correspondants ne parviennent pas sur le fil. Le champ IP désigne la longueur totale en IPv4 et la longueur utile en IPv6. `wire_fcs` comprend le FCS. `ip_bytes` et `udp_bytes` comptent les octets utiles transmis à l’étage suivant. Un indicateur d’erreur vide signifie qu’aucun mot n’a été transmis sur ce flux. `reply=none` indique l’absence de réponse sur la durée du banc.

Ces essais portent sur le profil compact, des en-têtes IP fixes sans fragmentation, le port UDP 123 et une seule phase MII. Les FCS injectés sont corrects pour les octets réellement fournis avant la coupure éventuelle par le récepteur. Les essais de corruption des sommes, d’options IP, de charge mixte et de qualification physique relèvent de contrôles séparés.

## Rejeu hors ligne

Depuis la racine du dépôt avec Python 3.10 ou plus récent, Icarus et OpenSSL. Le SHA-256 du RTL testé est `ba3dc917547199dc9490a149d1ea79571d4eb6d3819cff82b6badd20ab07617e`. Les quatre simulations s’exécutent en série.

```sh
set -eu
d=docs/reports/network-20261230/length
v=out/tx-accuracy-20261230/v9/rtl/arty_top.v
w=out/network-20261230/length
mkdir -p "$w"
python3 -B "$d/length.py" "$v" "$w" > "$w/results.csv"
diff -u "$d/results.csv" "$w/results.csv"
python3 -B "$d/length.py" "$v" "$w" --recheck > "$w/recheck.csv"
diff -u "$d/results.csv" "$w/recheck.csv"
python3 -B "$d/controls.py" "$w"
```
