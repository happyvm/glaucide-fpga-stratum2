# R02 · Joignabilité des voisins IPv6 au MII

**Les 72 simulations passent.** Les 18 scénarios sont joués sur les tops compact et SFD avec deux marges d’accélération chacun. Le banc injecte 164 annonces et contrôle 620 départs sur le MII, dont 380 requêtes NTP, 96 sollicitations multicast et 144 sollicitations unicast. Les dates observées sont identiques pour les quatre exécutions de chaque scénario.

Le [banc Icarus](nud.sv) fait circuler des trames complètes dans les deux sens sur les broches MII simulées des tops scindés. Une annonce de voisin (*NA*) reçue en réponse à une sollicitation de voisin (*NS*) multicast fournit l’adresse Ethernet du prochain saut. Dans la plupart des scénarios, le bit S est à zéro. L’entrée est utilisable tout de suite et sa joignabilité reste à confirmer. Le banc n’injecte aucune réponse des serveurs horaires.

## Mesures

Le scénario `rediscover` démarre avec un serveur NTP distant accessible par `fe80::1`. Le client confie la première requête NTP à UDP à 0,03125036 s. Le cache passe en DELAY deux fronts NET plus tard. Les autres requêtes utilisent toujours l’adresse Ethernet A pendant la vérification.

| Événement | Temps depuis la sortie de reset |
|---|---:|
| Première NS unicast, début de la vérification active | 5,03125202 s |
| Deuxième NS unicast | 6,37343106 s |
| Troisième NS unicast | 7,71561010 s |
| Expiration de l’entrée après le dernier délai complet | 9,05778750 s |
| Nouvelle demande multicast au sondage NTP suivant | 70,03125194 s |
| Première requête NTP vers la nouvelle adresse Ethernet B | 70,06250230 s |

Les départs de NS unicast sont espacés de 1,34217904 s à vide. Le délai jusqu’à la reprise comprend l’attente du prochain sondage après les quatre requêtes initiales du client. L’expiration de l’entrée ne déclenche pas d’elle-même une nouvelle résolution multicast.

| Scénarios | Comportement contrôlé |
|---|---|
| `confirm`, `no-option`, `change` | Une NA sollicitée confirme l’entrée après la première ou la deuxième NS. Une entrée complète accepte une confirmation sans option TLLA. Avec une nouvelle MAC et O=1, la requête NTP suivante adopte B. |
| `delay`, `pause-early` | Une confirmation pendant DELAY évite toute NS. Si TX est déjà engagé, la NS sort après reprise mais son retour SFD ne réarme aucun délai. |
| `pause-first`, `pause-second`, `pause-third` | L’horloge TX s’arrête pendant 0,7 s sur la première NS ou 1,5 s sur la deuxième ou la troisième. Le budget des essais n’avance pas pendant la pause. La répétition d’une NA avec S=0 et la même MAC après le deuxième départ ne confirme rien. |
| `demote`, `no-route` | Une NA avec R=0 retire le rôle de routeur. Le client s’abstient d’envoyer une requête hors lien sur cette entrée. Si une NS unicast vient de partir, la résolution multicast attend la fin de la garde. Une lecture du cache suivie d’un refus de route ne lance pas DELAY. |
| `shared-router`, `four-neighbors` | Quatre amonts derrière le même prochain saut donnent lieu à une seule vérification. Pour quatre voisins directs distincts, les quatre demandes sont servies dans l’ordre et la garde commune espace leurs départs de 1,342179 s. |
| `age` | L’entrée initialement confirmée passe en STALE au 42ᵉ tick d’âge. Aucune NS ne part jusqu’au prochain usage vers 70 s, puis les cinq secondes de DELAY précèdent la première NS. |

## Frontière du dernier délai

La troisième NS unicast présente son SFD au front NET 385 780 505. Le producteur en reçoit la confirmation au front 385 780 509. Le tableau prend pour origine le front 452 889 373, soit cette confirmation augmentée de 67 108 864 fronts NET. Le cache reçoit les événements du producteur un front plus tard. Le changement de ses registres se lit au front suivant. Le banc observe séparément l’acceptation du premier mot par ICMPv6 (`accept_net`) et la fin du contrôle de la NA (`rx_net`). Ces repères concernent le producteur ICMPv6. Une trame peut déjà être en cours sur RX avant d’y parvenir. Avec la phase des horloges retenue, le RX à 25 MHz permet ici deux positions adjacentes à −1 et +1 front NET.

| Scénario | Premier mot | Contrôle NA | Effet observé sur le cache |
|---|---:|---:|---|
| `late`, S=1 | −95 | +9 | Confirmation à +11 |
| `late-unsolicited`, S=0 | −95 | +9 | Expiration à +12 |
| `just-in`, S=1 | −1 | +103 | Confirmation à +105 |
| `just-out`, S=1 | +1 | +105 | Expiration à +2, aucune recréation |

## Interprétation

Le [pilote Python](run.py) décode chaque émission et vérifie préambule, FCS, adresses, longueurs et sommes ICMPv6 ou UDPv6. Une sollicitation unicast doit cibler le voisin en IPv6 et en Ethernet. Les sollicitations comportent l’option SLLA de l’interface et un Hop Limit de 255. Le pilote corrèle ensuite les départs avec les événements internes du cache, du client et du producteur ICMPv6. Les [vecteurs](../../cache/mii/vectors.py) sont communs avec la campagne du cache.

Le [relevé](results.csv) exprime les dates en cycles NET de 20 ns à partir de la sortie de reset. Les dates SFD correspondent au front de l’horloge TX qui présente le demi-octet D sur le MII. Le premier front où DELAY est visible sur chaque entrée figure dans `delay_net`. L’invalidation apparaît dans `expire_net`. La colonne `ack_net` donne les retours synchronisés des SFD pour l’ensemble des sollicitations multicast et unicast. Les lettres A, B, C et D représentent des adresses Ethernet de test se terminant par `42`, `43`, `44` et `45`. Les adresses de voisins sont `fe80::1`, `fe80::3`, `fe80::4` et `fe80::5`.

Les amonts IPv4 des tops France sont remplacés dans le banc par des amonts IPv6. Le DAD est désactivé pour ce profil. Les horloges RX et TX tournent à 25 MHz. Pour les pauses, seule l’horloge TX est maintenue à zéro entre la livraison du dernier mot par ICMPv6 et le premier départ de la trame.

Les plages inactives sont accélérées comme dans le [banc du cache](../../cache/mii/README.md). Le banc s’arrête avant chaque tick du client et de l’âge, chaque échéance des temporisateurs de sonde et des gardes, et chaque reprise programmée de TX. Il avance le registre pseudo-aléatoire du seuil de joignabilité en tenant compte de sa période de 31 fronts. Les compteurs de tentatives, les bits de validité et les états de protocole évoluent uniquement dans le RTL. La progression TX reste figée pendant une pause. Les deux marges de 40 et 64 fronts NET servent à vérifier que les dates et les résultats concordent malgré des découpages différents. La campagne se limite à la simulation locale, sans carte ni trafic réel.

## Rejeu

Depuis la racine du dépôt, disposer de Python 3.10 ou plus récent et d’Icarus Verilog avec `vvp`. Indiquer dans `PROFILS` le répertoire privé des deux tops avant synthèse, dans `rtl/arty_top.v` et `synth/rtl/arty_top.v`. Le pilote vérifie aussi les empreintes des deux sources et les trames d’entrée lors de la relecture.

```bash
set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
D=docs/reports/r02-nd6-20270101/nud/mii
WORK=$(mktemp -d "$PWD/out/nud-mii.XXXXXXXX")
python3 "$D/run.py" "$PROFILS" "$WORK" | diff -u "$D/results.csv" -
python3 "$D/run.py" --recheck "$PROFILS" "$WORK" | diff -u "$D/results.csv" -
```
