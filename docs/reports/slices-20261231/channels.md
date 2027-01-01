# O02 · Où réduire le coût des canaux

**[Essai en registres alternés sur net_auto](banks/README.md).** Avec les deux entrées et les mêmes interfaces, le sélecteur de banque remplace la recopie de la seconde case. Les quatre files passent de 1 107 à 1 602 LUT et le circuit complet de 12 884 à 12 928 slices. Conserver la tête fixe.

**[Essais en mémoire sur region](memory/README.md).** À profondeur et comportement identiques, les quatre files IPv6 passent de 2 426 à 12 FF locaux. Le routage complet consomme 548 slices de plus en LUTRAM et 437 de plus en BRAM. Conserver les deux banques de registres. Les mesures sur area ci-dessous décrivent le point de départ historique.

**[Essai sur les ports](ports17/README.md).** Sur cinq files à deux entrées, les ports passent de 320 à 170 FF. Sur le placement area, le circuit complet utilise 88 slices supplémentaires. Les hypothèses ci-dessous décrivent le point de départ de l’essai.

## Ce que contient le placement area

Le [relevé physique](area/tails.csv) provient du checkpoint déjà routé du [candidat area](README.md). Les 2 604 slices exclusives de l’ensemble des canaux incluent des files sans rapport avec IPv6. Les quatre files de réception ci-dessous occupent à elles seules 422 [slices exclusives par unité](area/units.csv), 1 105 LUT et 2 426 FF. Les colonnes de surface se recouvrent.

| File | Bits du type → stockés par entrée | FF avec validité | LUT | Slices exclusives | Dont uniquement données de la 2e case |
|---|---:|---:|---:|---:|---:|
| u6m | 488 → 352 | 706 | 526 | 142 | 37 |
| open6m | 433 → 273 | 548 | 140 | 82 | 36 |
| n6m | 433 → 300 | 602 | 153 | 99 | 45 |
| s6m | 433 → 284 | 570 | 286 | 99 | 47 |
| **IPv6** | **1 787 → 1 209** | **2 426** | **1 105** | **422** | **165** |
| sync/engine/st | 453 → 425 | 852 | 365 | 137 | 56 |

Le [générateur](../../../rtl/src/bin/top_gen/metadata.rs#L307) évite déjà 578 bits par entrée sur les quatre files IPv6, soit 1 156 positions de registre pour deux entrées. Le [relevé Tcl](tails.tcl) compte dans la dernière colonne les sites où chaque primitive est un FF de données de la deuxième case de la même file. Les 165 sites contiennent 723 des 1 209 FF de deuxième case. Les autres FF partagent leurs sites avec d’autres primitives. Un nouveau placement redistribuerait l’ensemble.

### Champs à conserver

- **u6m** transmet le [descripteur IP](../../../rtl/src/ip_rx32.rs#L14). Le protocole et le multicast sont constants, un bit désigne l’adresse locale. La [citation ICMPv6](../../../rtl/src/icmp6_unreachable32.rs#L150) utilise encore la longueur, le nombre de sauts, les 28 bits de classe et de flux et les informations du fragment atomique.
- **open6m** transmet l’adresse source, le sélecteur de destination, la longueur, la MAC source, T2 et sa génération. Les ports arrivent avec le premier mot. [UDP](../../../rtl/src/udp_rx32.rs#L117) compare encore deux longueurs de 16 bits avant validation. Tronquer directement la longueur modifierait cette comparaison.
- **n6m** transporte les deux ports et une longueur utile de 1 à 1 510 octets sur 11 bits. Le [démultiplexeur](../../../rtl/src/ntp_demux32.rs#L46) attend le premier mot avant de choisir la destination. **s6m** fixe déjà le port destination à 123. Le [serveur](../../../rtl/src/ntp_server32.rs#L444) exploite encore l’adresse, le port source, la longueur, T2 et sa génération.
- **sync/engine/st** relie le filtre à la sélection. Le [filtre](../../../rtl/src/clock_filter.rs#L793) étend la dispersion de 36 à 64 bits. Les positions 305 à 278 sont absentes des deux cases après routage. Les 56 FF correspondants sont déjà éliminés. La [télémétrie](../../../rtl/hdl/arty_debug_peers.v) lit aussi les huit bits de l’historique de joignabilité, le stratum et les deux bits de saut. Le canal homonyme de 140 bits au sommet est distinct.

## Peut-on supprimer la deuxième case ?

Le [moniteur passif](channels.py) reprend les cinq scénarios du [banc MII mixte](../network-20261230/mix/traffic.py) aux phases TX de 8 et 21 ns. Il vérifie à chaque cycle que les écritures moins les lectures correspondent aux deux indicateurs de validité. Le contrôle des réponses et des dates KoD reste actif. Le RTL de simulation du lot 26 et le RTL SFD diffèrent au sommet. Les quatre déclarations de files avec leurs codecs et le module de file ordinaire sont identiques.

| File | Écritures / lectures | Cycles NET avec tête en attente | Écritures en 2e case | Écriture et lecture simultanées |
|---|---:|---:|---:|---:|
| u6m | 80 / 80 | 1 200 | 0 | 0 |
| open6m | 80 / 80 | 0 | 0 | 0 |
| n6m | 80 / 80 | 1 120 | 0 | 0 |
| s6m | 80 / 80 | 0 | 0 | 0 |

Les [dix simulations](channels.csv) suivent les mêmes paquets à quatre frontières. Elles donnent en moyenne 15 cycles d’attente en tête de u6m et 14 de n6m, soit 300 et 280 ns à 50 MHz. Ces cycles peuvent chevaucher l’arrivée des données. Ils ne mesurent pas la latence TX.

Dans la file actuelle, tant que la deuxième case est libre, le producteur peut écrire même si la tête attend. Une file simple qui interdit cette écriture change le signal de disponibilité. Pour réduire la profondeur, établir d’abord l’équivalence du producteur et du consommateur couplés aux files de données, y compris en cas de pause, de fin anticipée et de concurrence IPv4/IPv6. L’absence de remplissage sur ces dix scénarios ne suffit pas.

Le banc mixte n’a produit aucun événement de synchronisation. Un [second banc](sync_fifo.sv) présente quatre événements PollMiss consécutifs, un par association, au moteur SFD isolé, en respectant sa disponibilité. Le filtre écrit aux cycles 20, 41, 62 et 190. La sélection lit aux cycles 21, 189, 357 et 525 dans le même ordre. **La deuxième case sert aux cycles 62 et 190 et la file reste pleine pendant 294 cycles cumulés.** Conserver les deux entrées pour ce contrat. Ce banc ne démontre pas que l’ordonnanceur réel produit cette séquence.

## Vérification de la deuxième case

Le [banc complémentaire](open6m/README.md) étend les dix scénarios précédents. Il associe une pause de l’horloge TX à des fins anticipées. Le [producteur](../../../rtl/src/icmp6_unreachable32.rs#L122) peut transférer le premier mot et le descripteur suivant alors que la tête attend encore le [récepteur UDP](../../../rtl/src/udp_rx32.rs#L76). Une seule entrée sur `open6m` décale cette admission dans le top complet simulé.

Les compteurs passifs ont également observé des écritures en seconde case sur `u6m`, `n6m` et `s6m`. Conserver les deux entrées des quatre files. Les 165 sites mesurés restent dans le budget.

## Archive du modèle à 17 bits pour les ports

La [propriété du lot 26](../store-20261231/producers.py#L79) établit le domaine en sortie UDP lorsque le port d’écoute vaut 123. Le démultiplexeur et [l’arbitre client](../../../rtl/src/udp_arb32.rs#L299) recopient la paire. Le codage proposé représente les deux cas suivants.

| Cas | Bit de choix | Valeur sur 16 bits | Couple restitué |
|---|---:|---|---|
| Destination 123 | 0 | source quelconque | (valeur, 123) |
| Source 123 et destination ≥ 49 152 | 1 | destination | (123, valeur) |

Le modèle exhaustif de l’essai a restitué sans collision les 65 536 + 16 384 couples. 16 bits ne suffisent donc pas. Sur n4m, n6m, c4m, c6m et cm, le relevé vérifie que les bits 170 à 139 sont bien présents aux deux emplacements, soit 64 FF par file. À 17 bits, le gain brut potentiel est de 5 × 2 × 15 = **150 FF**. Le modèle vérifie le codage seul.

Les [résultats du candidat](ports17/README.md) couvrent le codage généré, l’équivalence des files, les comparaisons MII et le routage complet. Le seuil d’acceptation reste une économie nette de slices sur le profil SFD avec timing respecté.

## Rejeu local

Depuis la racine, avec Icarus Verilog 13 et Vivado 2026.1 disponibles dans le PATH. La commande Vivado relit le checkpoint existant. Les sorties de simulation restent dans un dossier de travail local.

```bash
set -eu
d="$PWD/docs/reports/slices-20261231"
w=$(mktemp -d "$PWD/out/o02.XXXXXX")
build="$PWD/out/store-9cac43f/build"
area="$PWD/out/slices-5af99c3.lisVYP/area/route/post_route.dcp"
python3 -B "$d/channels.py" "$build/profiles/rtl/arty_top.v" "$w/mix"
diff -u "$d/channels.csv" "$w/mix/channels.csv"
iverilog -g2012 -s sync_fifo_tb -o "$w/sim" "$build/route/rtl/arty_top.v" \
  rtl/hdl/arty_debug_samples.v rtl/hdl/arty_debug_peers.v "$d/sync_fifo.sv"
vvp "$w/sim"
(cd "$w" && vivado -mode batch -nojournal -nolog -source "$d/tails.tcl" -tclargs "$area" tails.csv)
diff -u "$d/area/tails.csv" "$w/tails.csv"
```
