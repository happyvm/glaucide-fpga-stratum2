# R02 · Entrées complètes du cache des voisins IPv6

**1er janvier 2027 · Critère fonctionnel clos hors carte pour le client à route statique.** Dans les [96 simulations MII](mii/README.md), un changement de MAC autorisé est visible à la prochaine sonde NTP. Le client ne réutilise plus une adresse de liaison obsolète jusqu’à expiration. Si la passerelle signale qu’elle ne route plus, le client cesse de l’utiliser pour les destinations hors lien. Elle peut rester une destination directe.

## Effet sur le sondage

Les dates sont mesurées depuis la sortie de reset dans le banc à un amont distant. L’annonce de changement arrive au contrôle ICMPv6 à 0,031270560 s. Le banc accélère les plages inactives et contrôle la MAC des trames au départ. Il ne simule pas de réponse horaire de l’amont.

| Première sonde NTP vers la nouvelle MAC | [Avant](../profile/README.md#changement-de-mac-au-prochain-saut) | [Après](mii/results.csv) |
|---|---:|---:|
| Entrée initialement confirmée | 134,062502300 s | 2,031252340 s |
| Entrée initialement provisoire | 6,062502340 s | 2,031252340 s |

Ces temps dépendent de la cadence NTP du scénario. Une lecture simultanée avec une écriture voit encore l’ancienne MAC. Une demande déjà remise à TX n’est pas rappelée. L’actualisation s’applique aux consultations suivantes.

## Règles du client

Une sollicitation de voisin (NS) peut fournir la MAC de la source avec une option SLLA. Une annonce (NA) peut préciser la MAC de la cible avec une option TLLA. Son drapeau O autorise le remplacement, S indique une réponse sollicitée et R signale un routeur. L’état STALE signifie que la MAC est encore utilisable mais que la joignabilité demande une nouvelle confirmation.

1. Le [producteur ICMPv6](../../../../rtl/src/icmpv6_32.rs) distingue une réponse à la résolution de la cible attendue d’une simple actualisation. Seule la première peut créer ou réactiver une entrée. Une NS de source non spécifiée n’apprend rien. Une NS avec option d’adresse source valide peut modifier une entrée existante de sa source. Un changement conduit à STALE sans changer le rôle du voisin. La création à partir d’une NS reste exclue, ce qui limite la couverture de la [RFC 4861 §7.2.3](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.2.3).
2. Le [cache](../../../../rtl/src/nbr_cache.rs) applique la [matrice de la RFC 4861 §7.2.5](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.2.5). Une MAC différente avec O=0 laisse la MAC et le rôle inchangés. Une entrée confirmée devient provisoire. Avec O=1, la MAC est remplacée. Une annonce acceptée avec S=1 confirme la joignabilité même sans option de liaison sur une entrée complète. Avec S=0, le changement de MAC impose STALE. Une répétition sans changement de MAC ne prolonge pas la durée de vie.
3. Le [client NTP](../../../../rtl/src/ntp_client32.rs) contrôle le rôle de routeur renvoyé pour chaque consultation. Il n’existe pas de liste dynamique de routeurs ni de cache de destinations distinct. Tous les amonts qui partagent la passerelle réévaluent leur prochain saut. Si le voisin est un hôte, une nouvelle résolution commune est possible sous la garde habituelle. Si la réponse indique encore un hôte, le client abandonne la tentative hors lien et reprend à l’échéance suivante. Aucun choix automatique d’une autre passerelle.

Le canal [`NdLearn`](../../../../rtl/src/icmpv6.rs) passe de 178 à 182 bits. Il distingue la création de l’actualisation, l’origine NS, le drapeau Override et la présence de la MAC. La réponse `NdEntry` passe de 49 à 50 bits. Le bit supplémentaire décrit le rôle du voisin. Les quatre bits `nd_checked` distinguent les intentions ayant déjà reçu une réponse de résolution. La réponse ARP reste inchangée.

## Vérifications et limites

- Les [1 135 tests Rust](tests.csv) passent, test long compris. Les 314 résultats du filtre RFC sont inclus. Les [six tests Rust du cache](../../../../rtl/tests/support/nd_refresh.rs) comprennent 96 combinaisons d’annonces, six cas de sollicitation, la purge, les quatre cases et l’expiration. Les [deux tests du client](../../../../rtl/tests/ntp_client.rs) exercent la reprise et la distinction entre amont direct et passerelle.
- [57 tests en co-simulation Rust/Verilog](cosim.csv) passent sur 957 bancs, dont 757 pour le voisinage, 176 pour le client, 12 pour le contrôle ND et le DAD et 12 sur le top scindé.
- [52 assertions du cache](formal/README.md) et [106 assertions du producteur](control/README.md) passent par induction. Le client et la garde sont vérifiés sur les deux profils. Les vérifications locales laissent l’acheminement complet aux essais MII.
- Les [72 simulations de démarrage DAD](../dad/mii/README.md) sont rejouées sur les deux nouveaux tops France. Seules les empreintes des sources changent dans le relevé. Les [50 assertions du DAD](../dad/formal/README.md) et ses deux contrôles négatifs sont également rejoués.

Les amonts IPv6 sont simulés avec le DAD désactivé. Les profils France à quatre amonts IPv4 conservent le DAD et n’utilisent pas ce cache pour leur synchronisation. Les annonces restent soumises aux règles du profil, notamment l’égalité source-cible et une destination unicast locale ou tous les nœuds avec S=0. L’identité de l’émetteur n’est pas authentifiée par ND. L’hypothèse d’un lien de confiance reste nécessaire.

Ce lot conservait une expiration au plus six ticks après la première lecture provisoire. Le [lot NUD](../nud/README.md) la remplace par des sondes unicast déclenchées par l’envoi effectif. Les scripts et les mesures de ce dossier décrivent le cache antérieur. Aucune intervention sur carte ni exécution Vivado.

## Régression de la sélection d’adresse source

Le premier passage global a signalé un unique échec dans `rfc6724_s5_ipv6_upstream_uses_link_or_global_source_independently_of_next_hop`. Le [banc Rust](../../../../rtl/tests/support/ntp_rfc_wire.rs) donnait le même rôle d’hôte à ses trois voisins, puis attendait que le troisième assure le routage. Le banc annonce désormais R=1 pour le seul prochain saut distinct de la destination. Il recalcule la somme ICMPv6 et conserve les contrôles d’adresse source, de MAC, de destination et de prise en compte de la réponse. Le test corrigé passe isolément et sur les trois bancs Rust/Verilog du top scindé. Les scénarios MII `host-again` et `mixed-role` contrôlent séparément le refus du routage après R=0 et la continuité d’un accès direct.

Le [banc amont signé](../../../../rtl/hdl/tests/ntp_client_cmac_tb.sv) tient compte des 50 bits de la nouvelle réponse. Le [contrôle avec les valeurs publiques](../../../server-cmac.md#signature-du-client-amont) passe sur les deux familles, avec suspension de la sortie et extension signée.

## Rejeu local

Depuis la racine du dépôt avec TxHDL inchangé, les dépendances Cargo locales, Python, Tcl, Icarus, Verilator, SBY, Yosys, Z3 et `fst2tb`. Définir `KEYS` avec le fichier privé des 1 024 identifiants de test. Les [empreintes](inputs.sha256) dépendent de ce jeu. Le [générateur commun](../dad/generate.sh) s’arrête aux sources Verilog. Le [script de validation](replay.sh) vérifie leurs empreintes puis compare les relevés locaux. Pour le DAD, les résultats MII sont comparés à la référence antérieure en excluant la seule colonne de l’empreinte Verilog.

```bash
set -euo pipefail
umask 077
A="$PWD/docs/reports/r02-nd6-20270101/cache"
R="$PWD/docs/reports/r02-20270101"
mkdir -p out
W=$(mktemp -d "$PWD/out/cache.XXXXXXXX")
export TMPDIR="$W" CARGO_TARGET_DIR="$W/target"
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
bash "$A/../dad/generate.sh" "$W" "$KEYS" "$A/inputs.sha256"
bash "$A/replay.sh" "$W"
bash "$R/test.sh" "$W"
python3 "$R/tests.py" "$W/all.log" "$W/rfc.log" | diff -u "$R/tests.csv" -
```
