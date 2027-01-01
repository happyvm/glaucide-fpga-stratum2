# R02 · Garde IPv6 entre résolutions d’un même voisin

Le 1er janvier 2027, les deux profils passent les **44 assertions par induction** sur le Verilog généré avant synthèse. Le [journal](results.txt) distingue les deux exécutions. Le profil compact fournit aussi cinq témoins et quatre contre-épreuves.

| Modèle | Assertions par profil | Profondeur SBY |
| --- | ---: | ---: |
| [Client seul](client.svh), entrées libres | 13 | 3 |
| [Client, canal de 128 bits et ICMPv6](product.svh), dont [cinq invariants du producteur](producer.svh) | 31 | 2 |

## Ce qui protège le voisin

Le [pilote](prove.py) contrôle les raccordements dans le cœur et vérifie que les paramètres IPv6 sont constants dans la configuration générée. Il les remplace dans le modèle assemblé par des constantes symboliques. Le producteur reçoit un signal `nd_sfd` libre. Les deux preuves conservent les compteurs réels et n’emploient aucune directive `assume`.

1. À chaque commande IPv6, le moniteur enregistre l’adresse de 128 bits et calcule le masque des quatre cases IPv6 dont le prochain saut lui correspond. Il vérifie la case sélectionnée, le masque du client, l’adresse dans le canal et celle traitée par ICMPv6.
2. Au dernier transfert de la sollicitation, il mémorise séparément cette adresse et ce masque. Si une annonce libère la première commande avant confirmation, une autre cible peut entrer dans le canal. ICMPv6 attend la confirmation avant de retirer cette commande. La garde continue à désigner le premier voisin.
3. Quand NET détecte le retour SFD pendant `nd_flight`, chaque case du masque reste exclue de toute nouvelle commande et de toute commande en file pour **au moins 58 720 256 cycles NET**, soit **1,17440512 s à 50 MHz**. Le compteur témoin d’une case arbitraire conserve cette borne à travers les confirmations des autres cibles. Toutes les cases partageant une passerelle IPv6 sont ainsi couvertes.
4. Le masque `nd_held` est encore présent au premier cycle qui suit la confirmation. Il se libère au cycle suivant. La dernière recharge à huit laisse une durée exacte de `8 × 2²³ − res_div`, de 58 720 257 à 67 108 864 cycles selon la phase. En l’absence de recharge, cette durée diminue d’une unité par cycle jusqu’à zéro. Les cases sous garde sont retirées du tour de sélection. Une case seule admissible obtient son tour.

Cette conclusion vaut entre deux remises à zéro, à configuration stable. Elle borne l’autorisation d’une nouvelle commande. Elle ne fixe aucun délai maximal de service face à une sortie bloquée. Les retransmissions internes et la correspondance entre le délimiteur physique et le retour synchronisé relèvent des [preuves du producteur et du magasin](../../confirmed/formal/README.md). La présente induction locale ne modélise ni la métastabilité ni les délais physiques du FPGA.

## Témoins et contre-épreuves

Le [scénario guidé](guide.svh) utilise deux amonts passant par une même passerelle et un troisième directement joignable. Les [cinq témoins](cover.svh) atteignent l’apprentissage avant confirmation, l’émission de la commande distincte, sa présence en file au retour SFD, son retrait puis la prise du nouveau masque. Les étapes SBY sont 48, 60, 61, 62 et 77.

Chaque contre-épreuve modifie une copie temporaire. Le pilote exige un contre-exemple sur l’assertion visée. Les quatre lignes `FAIL expected` du journal correspondent à ces contrôles.

| Modification volontaire | Étape de détection |
| --- | ---: |
| Charger sept tics au lieu de huit | 25 |
| Omettre la recharge par `nd_held[0]`, avec une phase initiale du diviseur plaçant un tic en pleine attente | 45 |
| Oublier le masque dès que la commande active disparaît | 50 |
| Donner priorité au masque de la nouvelle commande pendant l’attente du premier SFD | 62 |

## Rejouer depuis la racine du dépôt

Le contrôle local utilise SBY 0.72, Yosys 0.66 et Z3 4.13.3. Utiliser le répertoire `ND` des deux profils générés selon la [procédure commune](../README.md#rejeu-local). Les modèles et traces restent sous `out/`.

```sh
base="$ND"
work=$(mktemp -d out/nd-guard.XXXXXXXX)
python3 docs/reports/r02-nd6-20270101/guard/formal/prove.py \
  "$base/rtl/arty_top.v" "$base/synth/rtl/arty_top.v" "$work"
```
