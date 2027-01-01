# Espacement des sollicitations quand TX continue de fonctionner

Calcul pour le producteur antérieur. Voir les [résultats après correction](../confirmed/README.md).

**Deux sollicitations successives de la même résolution sont espacées au SFD d’au moins 1,340943 s sous les hypothèses ci-dessous.** Ce minimum calculé concerne les relances automatiques 1 → 2 et 2 → 3. Il couvre un magasin initialement plein si le MAC continue de le vider. Une suspension de l’horloge TX invalide le calcul. Les [mesures de suspension](results.csv) traitent ce cas séparément.

## Hypothèses et méthode

On reprend le contrat de [service du magasin](../../s01-space-20270101/README.md) aux fréquences continues SYS/NET/TX de 100/50/25 MHz, avec synchronisation numérique nominale, reset initial achevé et sans nouveau reset. Les files sont dans un état atteignable et conservent l’ordre des trames et des mots. Les trames sont complètes et valides, de 64 à 1 518 octets FCS inclus. Le MAC est alimenté sans sous-alimentation, sans retrait ni masquage et les confirmations sont consommées.

L’[ancienne analyse du multiplexeur](../../s01-mux-20270101/README.md) supposait quatre amonts IPv4 et une voie de sollicitation IPv6 vide. Ici, on part **après le transfert du huitième mot** de la sollicitation de voisin (NS) par le producteur ICMPv6. Ce départ évite de supposer un temps d’obtention de l’arbitrage. On utilise uniquement les budgets aval de S01 et un nouveau décompte des opérations restantes.

## Pourquoi tous les arbitrages sont déjà acquis

Le [producteur](../../../../rtl/src/icmpv6_32.rs#L273) livre huit mots de quatre octets. Les [canaux](../../../../rtl/hdl/arty_channel.v) du chemin de données ont chacun deux places. On suit le câblage du [top](../../../../rtl/src/top_split32.rs#L554) et des [arbitres](../../../../rtl/src/top_split32.rs#L699) jusqu’à la [sortie Ethernet](../../../../rtl/src/eth_tx32.rs#L139).

1. Les files `ie6p`, `ic6p` et `a6p` contiennent au plus six mots en tout. L’[émetteur IPv6](../../../../rtl/src/ipv6_tx32.rs#L86) a donc déjà consommé au moins deux mots de la NS. Il les transmet après les dix mots d’en-tête IPv6. Le [multiplexeur ICMPv6](../../../../rtl/src/icmp6_unreachable32.rs#L201) et l’[arbitre IP](../../../../rtl/src/ip_arb32.rs#L167) ont chacun servi cette trame et la conservent jusqu’au transfert de leur dernier mot.
2. Sur les douze mots IPv6 ou plus déjà transmis, `p2` et `ep` en retiennent au plus quatre. L’[arbitre Ethernet](../../../../rtl/src/tx_arb32.rs#L183) a déjà sélectionné la trame. Le [préfixe Ethernet](../../../../rtl/src/eth_tx32.rs#L30) en a déjà pris au moins huit mots, avec trois mots d’en-tête émis avant la première prise.
3. Le préfixe a donc livré au moins onze mots. Les files internes `p` et `b` en retiennent au plus quatre, car le [limiteur](../../../../rtl/src/eth_tx32.rs#L89) transmet chaque mot de cette trame de 86 octets avant FCS. Le [calculateur de FCS](../../../../rtl/src/fcs32.rs#L135) a déjà pris au moins sept mots de la NS. Les trames antérieures ne peuvent plus en retarder la fin que par l’indisponibilité de sa sortie `ef`.

## Décompte jusqu’au dernier mot FCS dans NET

Chaque mot présent dans les sept files doit encore traverser un à sept étages. On donne à ces files, dans l’ordre ci-dessus, les poids 7, 6, 5, 4, 3, 2 et 1. Avec deux places par file, la somme pondérée des occupations atteint au plus 56. Il reste à ajouter trois opérations pour le reliquat de deux octets du préfixe Ethernet (production, transfert par le limiteur, prise par le FCS), puis deux sorties du [FCS sur une fin partielle](../../../../rtl/src/fcs32.rs#L224). Le rang initial vaut au plus **61**.

Tous les mots de la NS sont déjà produits. Quand `ef` a une place disponible, l’étage le plus avancé ayant du travail progresse, même si les files précédentes sont pleines. Un transfert diminue le rang d’une unité. Les transferts simultanés peuvent le diminuer davantage. Une sortie `ef` bloquée ne l’augmente pas. Les mots de la trame suivante restent derrière la fin de la NS, et ne sont donc pas comptés.

Le [calcul Python](continu.py) vérifie la décroissance stricte avec place et la non-croissance sans place sur **2 197 états abstraits**. Ils comprennent les 3⁷ occupations avec reliquat à produire, neuf occupations des deux dernières files après ce reliquat et le cas de la toute dernière sortie FCS. Le passage du RTL à ce modèle repose sur le raisonnement par étage ci-dessus. Il ne s’agit pas d’une induction multihorloge du top.

## Budget conditionnel

| Intervalle | Plafond |
|---|---:|
| Retour de disponibilité de `ef` pleine selon le [budget de place](../../s01-space-20270101/README.md#L41) | 9,110 µs |
| Jusqu’à la fin NET, en facturant ce blocage et un front NET à chaque opération | 61 × 9,130 µs = 556,930 µs |
| Fin NET au commit, [20 mots en transit](../../s01-passage-20270101/README.md#L56) | 183,800 µs |
| Commit à la fin de la trame, [magasin et MAC](../../store-20261231/budget.py) | 493,550 µs |
| **Du dernier mot ICMPv6 accepté à la fin de trame** | **1 234,280 µs** |

Le SFD précède la fin de sa trame. La [minuterie de réémission](../formal/README.md) impose au moins 2²⁶ fronts NET depuis le dernier mot ICMPv6 accepté avant de relancer. Le SFD suivant ne peut précéder cette relance. La différence des deux dates est donc au moins **1 342 177 280 − 1 234 280 = 1 340 943 000 ns**. Ce calcul ne donne aucune durée maximale de résolution, ne couvre pas deux commandes de résolution indépendantes et ne s’applique pas à un arrêt suivi d’une reprise de TX.

## Rejeu

Depuis la racine, `ND` désigne le répertoire privé des profils de [ce lot](../README.md). Le script vérifie les empreintes des deux tops, les connexions des données et des signaux de transfert, les canaux 38 bits à deux places et les tailles de la traversée et du magasin. Il contrôle aussi le raccordement au MAC sur 10 bits et le retour des confirmations sur 140 bits. Il compare les empreintes groupées de neuf modules aval aux deux références de [S01](../../s01-space-20270101/results.txt). Les empreintes incluent la variante de diagnostic du magasin. La comparaison ne qualifie pas les arbitres de la version antérieure. Le calcul vérifie séparément le budget et le modèle de files.

```bash
H=docs/reports/r02-nd6-20270101/spacing
python3 -B "$H/continu.py" "$ND"/{rtl,synth/rtl}/arty_top.v
```

L’option `--space "$ANCIEN"/{rtl,synth/rtl}/arty_top.v` recalcule les empreintes groupées sur les deux anciens tops s’ils sont disponibles. Les deux modes ont donné les mêmes résultats.

```text
compact 0b0f7f22b7128430953d7b04d659deecfe93c90696cef14cbe90403a963d05d4
sfd 884f2ade06036f567bf90e1a293957becad45a7dfd50560d1ce9a5409b3c3d72
states 2197 max_rank 61 ef_ns 9110
tail_ns 1234280 retry_gap_ns 1340943000
```
