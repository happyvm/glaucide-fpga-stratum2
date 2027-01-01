# R02 · Changement de voisin sur MII simulé

**1er janvier 2027 · Les 96 simulations passent.** Lorsque la passerelle annonce sa nouvelle adresse Ethernet B avec remplacement autorisé, la première sonde client suivante part vers B à **2,031252340 s** depuis la sortie de reset. Ce résultat est identique après un apprentissage initial confirmé ou provisoire. Aucune sonde client ne part vers l’ancienne adresse A après ce changement.

Les [résultats](results.csv) couvrent les [24 scénarios](vectors.py) sur les deux profils compact et diagnostic SFD, chacun avec deux marges de simulation. Les 248 trames entrantes produisent 412 trames vérifiées sur les broches MII simulées. Les 264 sondes NTP du client, 124 sollicitations de voisin (NS), 16 annonces de voisin (NA) et 8 réponses NTP du serveur sont toutes identifiées séparément.

## Comparaison avec le diagnostic initial

Pour les cas `confirmed-move` et `provisional-move`, le banc reprend la séquence du [diagnostic précédent](../../profile/README.md#changement-de-mac-au-prochain-saut). Le premier amont distant passe par la passerelle `fe80::1`. Une NA à destination de tous les nœuds, avec remplacement permis et rôle de routeur, annonce B après la première sonde vers A. La requête NTP entrante suivante traverse B. Les dates ci-dessous sont en secondes simulées depuis la sortie de reset. Les départs sont relevés au SFD.

| Événement | Entrée initiale confirmée | Entrée initiale provisoire |
|---|---:|---:|
| Première sonde vers A | 0,031252380 | 0,031252380 |
| Traitement de la NA de changement dans ICMPv6 | 0,031270560 | 0,031270560 |
| Réponse du serveur à B | 0,031307140 | 0,031307140 |
| Première sonde client vers B avant correction | 134,062502300 | 6,062502340 |
| Première sonde client vers B après correction | 2,031252340 | 2,031252340 |
| Sonde suivante vers B après correction | 4,031252340 | 4,031252340 |

La mise à jour s’effectue au front NET suivant le contrôle ICMPv6. La première sonde vers B attend l’échéance NTP habituelle. Ces dates ne mesurent ni un retour de synchronisation ni un temps de convergence maximal. Le banc n’injecte aucune réponse des amonts NTP.

## Cas couverts

| Cas | Observation vérifiée |
|---|---|
| NA avec B et remplacement interdit | A est conservée et devient ou reste provisoire (STALE). Ni une indication de sollicitation ni une perte de rôle dans cette annonce ne forcent le remplacement. |
| NA sollicitée avec B et remplacement autorisé | L’entrée prend B et sort de STALE. Une NA sollicitée sans changement de MAC, avec ou sans option d’adresse cible, confirme également une entrée provisoire. |
| NS avec option d’adresse source | Le cache adopte B pour une source connue qui a changé de MAC. Le rôle de routeur est conservé. Sans option, la réponse utilise la source Ethernet et l’entrée conserve A. |
| Perte du rôle de routeur avec MAC identique ou sans option | Le prochain sondage hors lien demande une nouvelle résolution à 2,031251980 s. Une fois le rôle confirmé, le client envoie vers B à 2,062502380 s. |
| `host-again` | La seconde NA indique encore un hôte. Le client abandonne la tentative hors lien. Le rôle de routeur est rétabli par une annonce ultérieure. Le client reprend à 4,062502380 s vers B. |
| `mixed-role` | Le même voisin est amont direct et passerelle. Après perte de son rôle de routeur, il reçoit toujours sa propre sonde à 0,250002300 s. La destination hors lien attend la nouvelle résolution. |
| `four-move` et `four-router-clear` | Les quatre amonts utilisent A avant la modification et B après. La perte du rôle impose une nouvelle NS commune, le changement de MAC seul n’en provoque aucune. |
| `no-creation` | Une NA et une NS d’une autre adresse ne créent aucune entrée. Une NA sans option d’adresse cible ne termine pas l’apprentissage initial de la passerelle. |
| `retry-without-option` | Une NA sans option d’adresse cible peut corriger le rôle d’une entrée complète pendant la nouvelle résolution. La résolution reste ouverte jusqu’à la NA complète. |
| `other-resolution` | L’annonce de B pendant la résolution de `fe80::3` ne termine pas celle-ci. Les sondes utilisent successivement A, C, B, C. La MAC C appartient au second voisin. |

## Méthode et limites

Le [banc Icarus](cache.sv) remplace dans la seule simulation la configuration des amonts IPv4 des tops France par les amonts IPv6 nécessaires à chaque scénario. Il désactive explicitement le DAD local du serveur pour cette configuration client. La [qualification du DAD](../../dad/README.md) porte sur les quatre amonts IPv4 habituels. Le banc n’utilise ni la carte ni le réseau réel.

Le [pilote](run.py) décode les trames de sortie avec un contrôle du préambule, des adresses Ethernet et IPv6, du FCS, des sommes ICMPv6 et UDPv6, des ports et des rôles NTP. Il compare ensuite les départs aux consultations du cache, aux confirmations SFD, aux acquisitions de MAC et aux résultats de résolution. Dans le CSV, les suffixes `_net` indiquent des fronts de 20 ns. A, B et C désignent les MAC de test de suffixes respectifs `42`, `43` et `44`. Les valeurs `mac_after`, `router_after` et `stale_after` sont lues après le traitement du changement et avant l’éventuelle nouvelle résolution.

Les plages inactives sont accélérées comme dans le diagnostic initial. Le banc avance les phases d’horloge, d’âge, de garde et de progression TX, sans franchir une échéance client, un tick d’âge ou un débordement de garde. Les entrées du cache et l’état des protocoles évoluent uniquement dans le RTL. Les marges de 40 et 64 fronts NET donnent les mêmes événements sur les deux tops. Le nombre de fronts sautés varie. Le banc ne mesure pas la détection autonome de joignabilité (NUD).

## Rejeu local

Depuis la racine du dépôt, disposer de Python 3.10 ou plus récent et d’Icarus Verilog avec `vvp`. La variable `PROFILS` désigne le répertoire privé contenant les deux Verilog générés du candidat sous `rtl/arty_top.v` et `synth/rtl/arty_top.v`. Les empreintes des sources utilisées figurent dans le CSV.

```bash
set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
D=docs/reports/r02-nd6-20270101/cache/mii
WORK=$(mktemp -d "$PWD/out/cache-mii.XXXXXXXX")
python3 "$D/run.py" "$PROFILS" "$WORK" | diff -u "$D/results.csv" -
python3 "$D/run.py" --recheck "$PROFILS" "$WORK" | diff -u "$D/results.csv" -
```
