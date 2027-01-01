# S01 · Progression des producteurs ICMPv6

**1er janvier 2027 · Les deux entrées du multiplexeur alternent quand elles sont toutes deux prêtes.** Sur les deux profils générés du lot [réouverture](../s01-turn-20270101/README.md), les 6 272 contrôles simulés par profil arrivent tous en tête de `ic6r` en **104,980 µs** au plus. Du départ défini par source jusqu’au dernier quartet du FCS, le maximum observé est de **484,664 µs**. Les deux maxima concernent des trames distinctes.

## Départ du calcul

Les trois classes partagent la voie ICMPv6 de l’arbitre IP. La [première unité](../../../rtl/src/icmpv6_32.rs) publie les échos et les annonces de voisinage dans `ie6r`. La [seconde unité](../../../rtl/src/icmp6_unreachable32.rs) arbitre entre cette file et l’erreur de port UDP indisponible qu’elle génère localement. Chaque choix publie un seul descripteur dans `ic6r` et garde la charge utile jusqu’au transfert du dernier mot.

| Source | Premier front retenu | Jusqu’à la tête de `ic6r`, maximum simulé | Jusqu’à la fin FCS, maximum simulé |
|---|---|---:|---:|
| Écho | Unité au repos, descripteur et premier mot admissible présents ensemble, avant vérification de la place aval | 104,980 µs | 484,184 µs |
| Annonce de voisinage | Décision `ns_reply` après validation de la sollicitation reçue | 103,540 µs | 484,664 µs |
| Erreur | Décision `verified` sur la fin du datagramme accepté | 30,500 µs | 484,064 µs |

Les [16 scénarios par top](cases.csv) combinent deux phases TX, deux ordres écho/annonce, des datagrammes UDP de 8 ou 1 460 octets et des séries avec ou sans 770 annonces préalables, au milieu de requêtes NTP signées. Le [moniteur](watch.svh) observe les trois départs, la publication dans `ie6r`, la tête de chaque file et les accords. Le [contrôle](measure.py) compare les événements entre profils et associe chaque réponse ICMPv6 à son commit, à ses octets MII et aux horodatages capturés et confirmés. Il vérifie le CRC, la somme ICMPv6, l’ordre des échos, les cibles des annonces et le préfixe cité dans chaque erreur.

Sur 6 208 annonces, 48 échos et 16 erreurs, **quatre accords** ont lieu avec les deux entrées simultanément présentes. Dans `p1-770-tiny6-1`, l’erreur validée à 6 847 195 ns obtient le multiplexeur à 6 859 755 ns. L’écho est déjà en tête depuis 6 859 455 ns. Il gagne l’accord suivant à 6 882 795 ns. Une annonce publiée à 6 859 975 ns passe après cet écho.

## Vérification des obligations

Le [pilote SBY](prove.py) vérifie le câblage et compare les quatre modèles extraits des deux Verilog privés. Les [résultats](results.txt) comptent 65 assertions par induction, 14 témoins et quatre contrôles négatifs. Les séquences guidées restent limitées aux témoins et aux contrôles négatifs. Les deux files de descripteurs du modèle assemblé conservent leurs poignées de main. Comme dans le [modèle des producteurs](../s01-source-20270101/prove.py), les contenus décodés et les 32 bits de données des files sont libres, les six bits de contrôle sont conservés.

- Les [entrées](input.svh) conservent les deux têtes RX tant qu’elles ne sont pas prises. La configuration câblée sélectionne quatre amonts IPv4. Le client ne sollicite donc jamais `ndres`, dont la sortie reste vide. Ce point est nécessaire car une résolution active a priorité sur la première prise RX.
- Le [producteur](source.svh) conserve une offre d’écho bloquée. Après `ns_reply`, les deux étapes de calcul débouchent au troisième front suivant sur une demande persistante. L’annonce émet huit mots dès que les places sont disponibles.
- Le [multiplexeur](mux.svh) maintient une erreur validée jusqu’à son accord. Lorsqu’une entrée présente perd un accord, le prochain accord la sert si elle est toujours présente. Une erreur de 56 à 1 240 octets demande au plus 310 transferts et bloque la génération d’une autre erreur jusqu’à sa fin, suivie de 5 000 000 fronts NET de temporisation.
- La [chaîne](chain.svh) conserve les descripteurs et les fins dans les deux paires de files. Si `ic6r` est vide et que l’arbitre IP est au repos avec de la place en sortie, le multiplexeur est libre. Si de plus la file `ie6r` est vide, une demande locale d’annonce ou d’écho présente peut publier son descripteur sur ce front, y compris si une erreur obtient simultanément le multiplexeur. Le contrôle de la fin en queue de `ie6p` exclut un blocage par un mot résiduel sans descripteur ni propriétaire.

## Borne conditionnelle en temps

Le calcul reprend les [hypothèses de progression](../s01-passage-20270101/README.md#contrat-et-bornes-calculées), en particulier les horloges continues, les trames valides, la disponibilité RX, l’absence de retrait ou d’abandon et le profil à quatre amonts IPv4. Les files peuvent être pleines à l’origine. On s’arrête au premier front où le descripteur visé est en tête de `ic6r`. Tous les fronts précédents se répartissent en deux catégories.

1. Un descripteur antérieur occupe la tête. Le [plafond de présentation à accord IP](../s01-passage-20270101/bounds.csv) vaut 8,85170 ms. On facture **8,85172 ms** par tête en incluant le front de retrait. Il peut rester deux descripteurs au départ, auxquels s’ajoutent les nouveaux accords antérieurs à la cible.
2. La file est vide. En **6,86438 ms** au plus, front inclus, une occasion IP se produit ou un en-tête entre plus tôt. Une occasion avec file vide permet nécessairement un accord du multiplexeur si l’une des deux entrées attend. Chaque nouvel accord, cible comprise, peut donc clore une période vide. S’il faut encore publier la cible dans `ie6r` et que cette file est vide, la première occasion peut ne servir qu’à cette publication. On compte alors une période supplémentaire.

Pour une offre en tête de `ie6r` ou une erreur en attente, il peut y avoir un seul accord concurrent avant la cible. On compte trois anciennes têtes et deux périodes vides. Une erreur devient visible un front après sa validation. Au front suivant une publication dans `ie6r`, il reste au plus un autre descripteur devant la cible dans cette file. Avant publication, il peut en rester deux.

Pour ces deux derniers départs, on étudie les premiers **100 ms** d’attente. Il ne peut y avoir qu’un nouvel accord d’erreur dans cet intervalle. Une attente tronquée se facture comme une dernière tête ou une dernière période vide, déjà prévue pour le prochain accord. Avec deux prédécesseurs dans `ie6r`, une erreur et la publication initiale, cinq anciennes têtes et cinq périodes vides suffisent. Leur somme vaut **78,58050 ms**, donc l’attente ne peut atteindre 100 ms. Ce raisonnement utilise le compteur matériel sans présumer la fin du service avant sa prochaine expiration.

| [Plafonds calculés](bounds.csv) en ms | Tête de `ic6r` | Accord IP | Commit | Dernier quartet FCS |
|---|---:|---:|---:|---:|
| Erreur validée | 40,28394 | 49,13564 | 51,79840 | 52,29195 |
| Écho ou annonce en tête de `ie6r` | 40,28392 | 49,13562 | 51,79838 | 52,29193 |
| Publication dans `ie6r` | 56,00004 | 64,85174 | 67,51450 | 68,00805 |
| Écho disponible | 78,58050 | 87,43220 | 90,09496 | 90,58851 |
| Décision d’annonce | 78,58056 | 87,43226 | 90,09502 | 90,58857 |

Ces plafonds composent les preuves locales par [décompte](budget.py). Ils peuvent facturer plusieurs fois l’occupation aval. Le délai RX avant les points de départ, les datagrammes écartés avant validation, la résolution d’un amont IPv6 et les interruptions d’horloge sont hors du calcul. Les annonces mesurées répondent à des sollicitations reçues. La temporisation entre erreurs règle leur admission et ne retarde pas une erreur déjà validée.

## Rejeu

Depuis la racine, désigner les deux tops privés du lot de réouverture et un répertoire de travail neuf. Les signaux MII sont uniquement simulés. Aucune modification du RTL, aucune intervention sur carte.

```sh
umask 077
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden:${PYTHONPATH:-}"
D=docs/reports/s01-mux-20270101
mkdir "$WORK"
python3 "$D/prove.py" "$COMPACT" "$SFD" "$WORK/formal"
python3 "$D/budget.py" | diff - "$D/bounds.csv"
bash "$D/replay.sh" "$COMPACT" "$SFD" "$WORK/sim"
python3 "$D/measure.py" "$WORK/sim" "$WORK/cases.csv"
cmp "$WORK/cases.csv" "$D/cases.csv"
```
