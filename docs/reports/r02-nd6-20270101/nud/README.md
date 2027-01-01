# R02 · Détection de joignabilité des voisins IPv6

**1er janvier 2027 · NUD fonctionnellement qualifié hors carte pour le client à routes statiques.** Le client vérifie désormais un voisin provisoire après avoir envoyé un paquet par cette route. Il continue à utiliser sa MAC pendant le contrôle. Après trois sondes unicast sans confirmation et un dernier délai complet, le prochain sondage NTP doit résoudre à nouveau le prochain saut.

Dans le [scénario de reprise](mii/README.md), **9,058 s** séparent le démarrage de l’expiration de l’entrée. La nouvelle adresse Ethernet sert à **70,063 s**. La différence vient du calendrier NTP. Le client ne réémet pas immédiatement les requêtes déjà parties et l’expiration ne commande aucun envoi à elle seule. Ces chiffres ne constituent pas une borne sur le retour de la synchronisation.

## Déroulement

Le [client NTP](../../../../rtl/src/ntp_client32.rs) utilise une seule réponse de consultation à la fois. Le [cache](../../../../rtl/src/nbr_cache.rs) mémorise la case retenue. La validation de la demande UDP IPv6 désigne un envoi effectif pour cette fonction. Une consultation, une destination refusée parce que le voisin n’est plus routeur ou une demande annulée n’arme pas le délai. Un changement de MAC ou une nouvelle affectation rompt le lien avec l’ancienne consultation.

| État | Déclencheur | Effet |
|---|---|---|
| REACHABLE | Annonce sollicitée acceptée | Confirmer la MAC et arrêter le contrôle. Une entrée complète peut être confirmée sans option d’adresse. |
| STALE | Durée de joignabilité écoulée ou MAC provisoire | Conserver la MAC. Sans envoi, aucune sonde. L’expiration passive reste au 128ᵉ tick pour les entrées inactives. |
| DELAY | Première admission UDP sur cette entrée STALE | Attendre cinq secondes. De nouveaux envois ne renouvellent pas le délai. |
| PROBE | Fin de DELAY sans confirmation | Émettre jusqu’à trois sollicitations unicast même sans nouveau trafic. Compter uniquement un départ confirmé au SFD. |
| Entrée expirée | Dernier délai écoulé sans confirmation | Retirer la MAC des réponses du cache. Une simple actualisation tardive ne la rétablit pas. La prochaine demande passe par la résolution multicast. |

Ces transitions appliquent la [RFC 4861 §7.3.3](https://www.rfc-editor.org/rfc/rfc4861.html#section-7.3.3) aux prochains sauts statiques. Le [traitement des annonces](../cache/README.md) conserve ses règles sur le changement de MAC et de rôle. Une annonce spontanée avec la même MAC ne confirme jamais le voisin et ne réarme pas les délais. Une trame déjà remise au générateur peut encore partir après une confirmation ou un remplacement. Son retour tardif ne compte pour aucune nouvelle entrée.

La [RFC 4861 §6.3.2](https://www.rfc-editor.org/rfc/rfc4861.html#section-6.3.2) et les [constantes du §10](https://www.rfc-editor.org/rfc/rfc4861.html#section-10) donnent le cadre des temporisations. À chaque confirmation, le cache échantillonne un registre à décalage à rétroaction linéaire de cinq bits. Les 16 à 45 impulsions d’âge représentent une durée comprise entre 15 et 45 secondes selon la phase du diviseur. La séquence est déterministe au reset. La valeur est propre à chaque confirmation. Le profil ne traite pas la configuration dynamique de ces durées par les annonces de routeur.

## Départs et concurrence

Le [producteur ICMPv6](../../../../rtl/src/icmpv6_32.rs) reprend le format de la sollicitation ordinaire avec l’option SLLA. La destination IPv6 est le prochain saut et la destination Ethernet sa MAC en cache. Les sondes unicast utilisent le même repère de départ que les [résolutions multicast](../confirmed/README.md). Le retour de quatre bits vers le cache comprend l’envoi UDP, l’acceptation d’une sonde, la confirmation de son départ et la frontière entre deux messages ICMPv6.

- À 50 MHz, DELAY dure 250 000 000 fronts et chaque intervalle de réponse dure 67 108 864 fronts, soit 1,34217728 s. La garde impose au moins cet intervalle avant et après toute sonde unicast, y compris si son entrée change pendant le blocage TX. Les résolutions multicast indépendantes conservent leur [garde par voisin](../guard/README.md).
- Les quatre cases ont chacune leur compteur d’essais et leur temporisateur. Elles partagent un seul émetteur. Une case restant éligible ne peut être précédée que de trois autres acceptations unicast. Une résolution multicast engagée va à son terme. Si les deux types de commande persistent, le dernier servi laisse le tour à l’autre.
- Cette garde commune est conservatrice. Quatre voisins différents à vérifier en même temps reçoivent leurs premières sondes successivement. Un voisin peut donc attendre plus d’un intervalle entre deux tentatives. Une pause TX de durée libre ne permet aucune borne en secondes sur l’expiration.
- Le retrait attend la fin du message dont ICMPv6 avait déjà pris le premier mot à l’échéance. Le [banc de frontière](mii/README.md) distingue une annonce commencée un front avant et un front après cette échéance. Une file non vide ne prolonge plus le contrôle indéfiniment. L’acceptation interne du premier mot fixe cette limite. La trame peut déjà être en cours sur le lien.

## Vérifications et portée

- [Sept nouveaux tests Rust](../../../../rtl/tests/support/nud.rs) couvrent les quatre cases, l’usage réel, les échéances, la purge, le remplacement et le retour enregistré. Les 1 142 tests Rust de cette étape passent, dont 314 sous le filtre RFC et le test long de l’horloge. La [co-simulation ciblée](cosim.csv) passe 64 tests sur 974 bancs. Le voisinage compte 774 bancs, le client 176, le contrôle ICMPv6 et le DAD 12 et le top scindé 12.
- [Cache et retour](formal/README.md) avec 119 assertions du cache, quatre sur le retour et une par variante de client pour l’admission UDP. Les 37 témoins et dix contrôles négatifs sont obtenus. Les intervalles raccourcis ne concernent que les témoins et contrôles indiqués.
- [Producteur et client](control/README.md) avec 42 assertions sur les deux types de sollicitation en concurrence, 107 en régression multicast et 35 par profil pour la liaison du client au producteur. Les modèles se recouvrent. Les décomptes ne sont pas additionnés.
- [72 simulations NUD](mii/results.csv) sur deux profils et deux marges d’accélération pour chacun des 18 scénarios. Le [banc MII](mii/README.md) contrôle 620 trames sortantes dont 144 sondes unicast et 96 sollicitations multicast.
- [Régression DAD](../dad/mii/README.md) avec les quatre amonts IPv4 de France. Les 72 scénarios conservent les mêmes résultats sur les nouveaux Verilog. Le [contrôle formel](control/dad.txt) vérifie aussi l’absence de NUD sur ce profil. Les [deux contrôles négatifs](../dad/formal/README.md) détectent chacun l’altération prévue.

Les simulations avec amonts IPv6 désactivent le DAD. Le serveur répond directement à l’adresse Ethernet du dernier saut de la requête. Le profil France conserve ses quatre amonts IPv4. Les essais n’établissent ni le fonctionnement conjoint de DAD et des amonts IPv6 ni la conformité d’un hôte IPv6 généraliste. Aucun accès à la carte ni au réseau de test. La surface et le timing du nouveau RTL restent à mesurer.

## Rejeu local

Depuis la racine du dépôt, avec les dépendances Rust locales, Python, Tcl, Icarus, Verilator, SBY, Yosys, Z3 et `fst2tb`. Le [générateur commun](../dad/generate.sh) s’arrête au Verilog. Le fichier privé désigné par `KEYS` contient les 1 024 identifiants de test. Les [empreintes](inputs.sha256) dépendent de ce jeu. Le [pilote de rejeu](replay.sh) compare les preuves, les trames et la co-simulation aux relevés attendus. Le [bilan R02](../../r02-20270101/README.md) fournit le lancement de la suite Rust et de sa sélection RFC.

```bash
set -euo pipefail
umask 077
A="$PWD/docs/reports/r02-nd6-20270101/nud"
mkdir -p out
W=$(mktemp -d "$PWD/out/nud.XXXXXXXX")
export TMPDIR="$W" CARGO_TARGET_DIR="$W/target" PYTHONDONTWRITEBYTECODE=1
bash "$A/../dad/generate.sh" "$W" "$KEYS" "$A/inputs.sha256"
bash "$A/replay.sh" "$W"
```
