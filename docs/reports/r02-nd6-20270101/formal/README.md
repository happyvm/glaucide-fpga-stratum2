# R02 · Trois sollicitations par résolution IPv6

**1er janvier 2027.** À la sortie du [producteur ICMPv6](../../../../rtl/src/icmpv6_32.rs), une résolution non locale lancée par le client donne lieu à **trois NS au plus**. Si les trois messages sont transférés sans apprentissage et que le bloc revient au repos après la dernière échéance, il signale un échec. Une annonce validée pendant le traitement de la trame en cours garde la priorité.

**Rejeu sur le candidat final `b`.** Les quatre extractions de `arty_top_core_icmp6` des profils compact et diagnostic SFD des candidats `a` et `b` sont identiques octet pour octet. Leur empreinte SHA-256 vaut `212a314b919eff2fdae7a3774e18baaccd61be3473ac0a59acd3eef59786bba9`. Le rejeu complet sur `b` retrouve les mêmes verdicts et les mêmes étapes pour les témoins et contrôles négatifs.

## Propriétés démontrées

Le [pilote](prove.py) vérifie que les deux modèles extraits des Verilog compact et diagnostic SFD sont identiques, y compris les adresses locales câblées depuis la configuration du top. Le [moniteur](check.svh) établit **76 assertions par induction à profondeur 3** sur ces modèles, sans instruction `assume` et avec le compteur de production. Les [résultats](results.txt) identifient les sources et les modèles par SHA-256.

- **Demande.** Une seule résolution est active. Un registre témoin retient l’adresse acceptée et la compare aux cibles successives. La carte refuse sa propre adresse avant toute NS avec `nd_result=2`. En attente, une nouvelle commande ne masque pas une annonce en cours de réception.
- **Transfert.** Le moniteur repère le type 135 sur le premier mot ICMPv6 généré, suit les quatre mots de cible et recompte les messages au transfert du huitième mot. Tant que ce dernier mot est bloqué, le producteur conserve les données et le rang du mot. Aucun essai supplémentaire ni délai d’attente ne commence. Le signal de fin accompagne le transfert.
- **Délai.** Chaque NS terminée ajoute une tentative et arme l’attente à zéro. Le compteur atteint 67 108 863 puis sature. Le premier front permettant une relance ou un constat d’épuisement se situe 2²⁶ fronts après le transfert final, soit 1,34217728 s à 50 MHz continus. Les deux premières échéances relancent la même cible dès que le bloc est libre. La troisième produit `nd_result=2` au retour au repos.
- **Annonce.** À l’étape de validation CK1, une annonce recevable pour la cible attendue et acceptée par le canal d’apprentissage produit `nd_result=1`. La priorité s’applique même à l’échéance. Le moniteur reprend les conditions unicast et `ff02::1` ainsi que la distinction entre entrée provisoire et confirmée de la [preuve précédente](../../r02-20270101/voisinage/etat/README.md). L’armement du délai a changé depuis cette preuve. Succès et échec effacent l’attente, le compteur de durée et le nombre d’essais.

## Témoins et limites

Le [stimulus guidé](guide.svh) bloque le dernier mot trois fronts à chaque NS. Sur les **13 témoins** atteints, quatre utilisent le délai réel. Ils montrent le blocage, le départ, une réponse unicast et le refus d’une cible locale. Les neuf autres utilisent un comparateur ramené à 9 dans une copie privée pour atteindre les échéances en dix fronts. Ils couvrent les deux relances, la troisième NS, l’échec suivi d’une nouvelle demande, un apprentissage suspendu à CK1 puis repris et une annonce `S=0` vers `ff02::1` acceptée à la dernière échéance.

Les trois `FAIL expected` correspondent à des contrôles négatifs sur copies privées. Le moniteur détecte le décompte d’une NS au dernier mot bloqué, l’épuisement dès deux NS et la déclaration d’échec pendant la validation de la dernière annonce.

La preuve porte sur les interfaces du producteur, hors reset. Elle ne garantit aucune durée de résolution si une sortie reste bloquée, si la trame reçue ne se termine pas ou si NET s’arrête. Le point de départ du délai est le transfert vers l’étage suivant. L’espacement entre SFD, le traitement du résultat par le client et la validation complète des trames depuis le lien relèvent de vérifications distinctes.

## Rejeu

Depuis la racine, définir `ND` comme le répertoire privé des deux profils du candidat `b`. Le relevé utilise SBY 0.72, Yosys 0.66 et Z3 4.13.3 dans le PATH avec le module Python `smtio` accessible. Le [pilote SBY commun](../../p02-top-20261231/check.py) contrôle les statuts, le nombre de propriétés et l’emplacement de chaque échec attendu.

```sh
set -eu
umask 077
export PYTHONDONTWRITEBYTECODE=1
F=docs/reports/r02-nd6-20270101/formal
WORK=$(mktemp -d out/nd-proof.XXXXXXXX)
python3 "$F/prove.py" "$ND/rtl/arty_top.v" "$ND/synth/rtl/arty_top.v" "$WORK" > "$WORK/results.txt"
diff -u "$F/results.txt" "$WORK/results.txt"
```
