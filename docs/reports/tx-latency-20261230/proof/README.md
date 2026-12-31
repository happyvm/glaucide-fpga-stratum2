# Réservation des réponses NTP et arbitrage IP et UDP

Sur le RTL split32 du 30 décembre 2026, **la réservation dure au plus 352 cycles réseau, soit 7,04 µs à 50 MHz**. Elle prend effet au cycle qui suit le transfert des métadonnées. Un blocage du récepteur ou une deuxième réponse pendant la fenêtre ne peuvent pas la prolonger. Un reset l’annule. Une trame déjà admise garde sa voie jusqu’au transfert de son dernier mot, même si la réservation commence entre deux mots.

## Fonctionnement vérifié

Les deux arbitres UDP signalent un sondage client lors de l’admission de son descripteur. Ils annoncent 192 cycles pour une longueur de 68 octets et 64 pour les autres longueurs. Sans octroi client, ils annoncent zéro. La durée restante au cycle suivant vaut le maximum entre les annonces courantes et le reliquat antérieur, diminué d’un cycle sans passer sous zéro.

Le routeur échantillonne ce maximum **avant décrément** lors du transfert des métadonnées d’une réponse. Un sondage accordé au même front est donc pris en compte. Le descripteur part tout de suite. Le premier mot de données attend le nombre de cycles échantillonné, indépendamment des sondages ultérieurs. Lorsqu’il n’y a pas déjà de réservation, le routeur ajoute à cette attente 24 cycles en clair ou 160 en mode signé.

| Situation à l’admission | Attente du corps | Réservation en clair | Réservation signée |
| --- | ---: | ---: | ---: |
| Aucun sondage en cours | 0 | 24 | 160 |
| Sondage en clair au même front | 64 | 88 | 224 |
| Sondage signé au même front | 192 | 216 | 352 |
| Sondage signé au front précédent, nouveau sondage en clair | 191 | 215 | 351 |

Les durées sont en cycles réseau. Ici « signé » désigne la longueur de 68 octets vue par le routeur ou l’arbitre. La vérification du tag relève du serveur ou du client.

## Périmètre de la preuve

[Le rejeu](run.py) extrait les cinq modules complets du Verilog généré. Il conserve les assertions et objectifs d’origine et insère les observateurs avant `endmodule`. Il vérifie aussi le raccordement des cinq ports `reserve` au même fil, les liaisons `poll4` et `poll6`, les horloges, les resets réseau et l’ordre des entrées dans `arty_top_core`. Chaque module est prouvé séparément, sans `assume`. Les entrées sont libres, y compris les blocages, les resets et les variations de `reserve` aux arbitres.

- [Routage](route.svh) — Deux compteurs témoins suivent séparément les sondages IPv4 et IPv6. Deux compteurs croissants vérifient l’âge de la réservation et l’attente du corps. Les entrées de sondage couvrent toutes les valeurs sur 8 bits. Même avec 255, une réservation signée tient dans les 9 bits de `hold` et expire après 415 cycles au plus. Une implication vérifie la limite de 352 cycles lorsque les annonces restent inférieures ou égales à 192 depuis le reset. La preuve vérifie aussi la famille, `authenticated`, les descripteurs, les mots et les transferts.
- [Arbitrage](arb.svh) — L’observateur mémorise le port du dernier en-tête accepté. Il vérifie le tourniquet entre sources éligibles, les données et le transfert exclusif de chaque mot, y compris `last` et `err`. Une réservation interdit les nouvelles admissions de la source 0 sur IP, et de la source 1 sur UDP. Les témoins montrent une fin de trame après blocage avec un concurrent et une admission au retrait du masque.
- [Signalement des sondages](poll.svh) — Chaque arbitre UDP prouve indépendamment que les seules annonces possibles valent 0, 64 ou 192, que l’annonce correspond à un octroi client réel et qu’elle reste nulle pendant la réservation.

Les contrôles locaux laissent ouverte la progression de bout en bout. Une demande ICMP peut encore obtenir IP au front même du transfert des métadonnées. Une réponse admise pendant la fenêtre n’obtient pas de renouvellement. Une sortie bloquée peut retarder le dernier mot au-delà de la durée réservée. Ethernet conserve son propre arbitrage. Le calcul du créneau MII, l’erreur de T3, la durée réelle du sondage jusqu’au dernier FCS et l’équité en temps réel nécessitent des vérifications séparées.

## Résultats

[SBY](check.sby) v0.72, Yosys 0.66 et Z3 4.13.3 ont vérifié le cas initial et l’induction avec une profondeur de 4. Les témoins locaux ont une profondeur de 8. [Le banc complémentaire](expiry.sv) pilote les entrées du routeur et vérifie à chaque cycle les admissions, l’acceptation des mots et l’état du masque. Il déroule les transitions depuis l’initialisation et recherche les quatre témoins au pas 419. Cette seconde tâche de couverture retire les seuls objectifs locaux déjà rejoués.

| Témoin long | Durée observée | Condition vérifiée jusqu’au retrait du masque |
| --- | ---: | --- |
| Réponse signée sans sondage | 160 | Nouvelle admission signée au dernier cycle actif sans réarmement |
| Réponse et sondage signés simultanés | 352 | Le récepteur reste bloqué pendant toute la fenêtre |
| Réponse en clair avec deux annonces successives | 215 | Le reliquat de 191 cycles prime sur la nouvelle annonce de 64 |
| Entrée artificielle à 255 répétée | 415 | Aucun débordement ou report du premier mot après les 255 cycles |

| Module | Assertions RTL + observateur | Objectifs atteints RTL + locaux + longs | Mutants détectés |
| --- | ---: | ---: | ---: |
| `arty_top_core_route` | 7 + 21 | 4 + 7 + 4 | 9/9 |
| `arty_top_core_arb4` | 11 + 12 | 4 + 4 | 4/4 |
| `arty_top_core_arb6` | 11 + 12 | 4 + 4 | 4/4 |
| `arty_top_core_uarb4` | 11 + 15 | 4 + 7 | 6/6 |
| `arty_top_core_uarb6` | 11 + 15 | 4 + 7 | 6/6 |
| **Total** | **126** | **53** | **29/29** |

[Les contrôles négatifs](mutate.py) demandent une assertion effectivement violée et une trace VCD en six pas au plus. Sur des copies du routage, ils perturbent le début, la durée ou le renouvellement de la fenêtre, la prise en compte des sondages et le délai des données. Dans chaque arbitre, ils retirent le masque, interrompent un paquet, bloquent les données sous réservation ou modifient un bit du mot transmis. Les deux arbitres UDP subissent aussi une fausse annonce et une erreur de durée.

## Rejeu local

À la racine du dépôt, après génération du candidat split32, avec `sby`, `yosys`, `yosys-smtbmc` et `z3` dans le chemin de recherche. Les deux options `--same` vérifient que les cinq modules sont identiques dans les profils à métadonnées complètes et sans clés serveur. Elles peuvent être omises pour examiner un seul profil. Les sorties de SBY sont régénérées sous le répertoire de travail indiqué. Le rejeu contrôle les résultats XML et la présence des traces de couverture.

```sh
r=out/tx-latency-20261230/v3
w=out/tx-latency-20261230/proof/v3-all
p=docs/reports/tx-latency-20261230/proof
python3 "$p/run.py" "$r/rtl/arty_top.v" "$w" \
  --same "$r/full/arty_top.v" --same "$r/plain/arty_top.v"
python3 "$p/mutate.py" "$w"
```

Le rejeu imprime les SHA-256 des modules, de `module` à `endmodule` inclus avec le saut de ligne final LF.

| Module | SHA-256 |
| --- | --- |
| `route` | `28060e9d340c9ac50b2c61c43044f161550546a621bd15a25012d99ad7953309` |
| `arb4` | `ebfa3e096e81059ad774faec93b22a83584b4f133025d09b3d389940f67c541c` |
| `arb6` | `d6974a5a5c2c5dd98c4b82590a24bfb7169dd97fe5b6a4c954e42d26a43b5804` |
| `uarb4` | `cf7a252803cbfd3b04f7e24a2cdf9b230bc0fb70e3b70852da0718db823e80b0` |
| `uarb6` | `8b8d7517a7fdb1b5356fc78fd2ba7ac54b69b6a6db1fe062ff7a23ad578d6839` |
