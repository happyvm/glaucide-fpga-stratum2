# R02 · Confirmation des sollicitations IPv6 au SFD

**1er janvier 2027 · Les deux formats de sollicitation sont confirmés au départ de la bonne trame.** Le [magasin TX](../../../../../rtl/src/tx_words32.rs) distingue la sonde DAD sans option (24 octets ICMPv6) de la résolution avec option d’adresse de liaison (32 octets). Une annonce de voisin ne déclenche aucune confirmation.

## Marquage et file en SYS

Le [pilote](prove.py) reprend le [moniteur de file](../../confirmed/formal/store.svh) et les [contrôles de raccordement](../../confirmed/formal/store.py). Après retrait de l’observateur de diagnostic dans la copie privée, les deux magasins générés sont identiques. Les [24 assertions](results.txt) passent par induction à profondeur 3 sans directive d’hypothèse. Le moniteur compare la longueur IPv6 au décalage des octets acceptés. Une trame Ethernet sans VLAN contient ici 14 octets d’en-tête, 40 octets IPv6, la charge et 4 octets de FCS. Le dernier mot a deux octets valides.

| Longueur IPv6 annoncée | Taille Ethernet avec FCS | Indice du dernier mot depuis zéro | Confirmation |
|---:|---:|---:|---|
| 24 | 82 | 20 | Oui |
| 32 | 90 | 22 | Oui |
| 24 | 90 | 22 | Non |
| 32 | 82 | 20 | Non |

Le [stimulus guidé](mark.svh) place une annonce avant chaque sollicitation et bloque son dernier mot pendant deux cycles. Les 16 témoins sont atteints et les sept contrôles négatifs sont détectés sur les copies modifiées. La preuve suit une case quelconque des 64 descripteurs du commit au retrait, sous le contrat d’absence de retrait à vide. Elle autorise des pauses arbitraires et traite le niveau TX échantillonné comme entrée libre. Elle ne vérifie ni la cible ni le FCS.

## Vérification sur les broches MII simulées

Le [banc Icarus](pins.sv) relie le chemin TX généré, son canal de sortie et le MAC MII aux fréquences SYS/TX de 100/25 MHz. Le [pilote](pins.py) compare le préambule, les octets et le FCS, puis fait correspondre les changements de niveau aux délimiteurs observés. Chacun des [quatre passages](pins.txt) traverse 1 608 mots et 72 descripteurs, au-delà d’un tour de chaque file. Les 24 sondes DAD des deux adresses et les 24 sollicitations de résolution produisent exactement 48 basculements. Les 24 annonces ne produisent aucun basculement. Les deux sens sont exercés pour chaque format.

Le signal SYS `nd_sfd` change au troisième front SYS après le lancement du quartet `D` du SFD, soit 23 ou 27 ns pour les phases TX de 2 ou 8 ns. Ces mesures numériques s’arrêtent avant la synchronisation vers NET. Elles ne couvrent pas les retards physiques du PHY.

## Rejeu

Avec SBY, Yosys, Z3 et Icarus dans le chemin de recherche, donner les deux Verilog privés du candidat. Le [script](replay.sh) conserve les sorties sous `out/`.

```bash
bash docs/reports/r02-nd6-20270101/dad/store/replay.sh \
    "$ND/rtl/arty_top.v" "$ND/synth/rtl/arty_top.v"
```
