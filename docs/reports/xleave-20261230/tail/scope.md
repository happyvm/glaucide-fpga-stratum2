## X02 — Continuité après confirmation

Sans reset et tant que les fronts TX se poursuivent, **aucune rupture ne peut suivre `store.ok` sur une trame de longueur admise**. Les réponses mesurent 94, 114 ou 134 octets avec FCS, hors préambule et SFD. Le calcul ajoute 14 octets Ethernet, 20 ou 40 IP, 8 UDP et 4 FCS aux [48 ou 68 octets NTP](../../../../rtl/src/ntp_server32.rs#L838). À `ok`, la fin normale est déjà passée ou il reste au maximum neuf demi-octets en incluant celui que le front courant échantillonne. Le front qui fait tomber `TX_EN` survient alors au plus huit périodes plus tard, soit 320 ns à 25 MHz.

Le [pilote](prove.py) extrait du profil compact les modules du [chemin TX](../../../../rtl/src/native_transport32.rs#L248). Il conserve le contrôle de lecture et la [résolution du magasin](../../../../rtl/src/tx_words32.rs#L547), les deux canaux générés de deux cases, le dépaqueteur et le [MII](../../../../rtl/src/mii_tx.rs#L167). Yosys rend arbitraires `readq`, `have` et `ak2` après aplatissement. Les avertissements sur les valeurs initiales de `readq` et `ak2` sont dus à cette ouverture. À chaque transfert, les mots intermédiaires comptent quatre octets et le dernier clôt une trame de 64 à 1 518 octets. Les données restent libres.

Le [moniteur](monitor.v) part des valeurs initiales du RTL. Il compte les octets et localise le marqueur final dans chaque étage. À partir du SFD, il vérifie les transitions bas puis haut, une éventuelle sous-alimentation et la chute de `TX_EN`. Dès un succès en cours de transmission, le nombre de demi-octets restant à émettre doit décroître d’une unité par front, sans coupure, jusqu’au dernier demi-octet haut. Une coupure sur une moitié d’octet est également contrôlée, même sans signal `underrun`.

| Induction SAT Yosys 0.66 | Assertions | Résultat sans borne |
|---|---:|---|
| `gaps`, disponibilité libre entre les mots | 72 | k = 2. Une sous-alimentation antérieure entraîne `underrun` et `bad`. Une trame confirmée reste continue jusqu’au dernier demi-octet. |
| `continuous`, [`busy → have`](../../../../rtl/src/tx_words32.rs#L580) | 76 | k = 2. Aucune sous-alimentation pendant toute la trame. |

Les [cinq témoins et trois contrôles négatifs](results.csv) indiquent les pas SAT depuis l’initialisation. Sur 94 octets, en retardant artificiellement le dernier mot au pas 221, on observe `end_ok` à 228 puis `ok` à 237. En le décalant au pas 222, la transmission échoue à 224 et `bad` se déclenche à 225. Trois mutations sur copies temporaires éprouvent le moniteur. La suppression de l’attente donne un faux succès à 223, la coupure imposée à 224 entraîne `underrun` et la fin forcée au demi-octet bas à 227 échappe à `underrun`. Chacune doit fournir un contre-exemple SAT sur `interrupted` au pas prévu.

L’argument concerne le domaine TX en service continu. La validité du contenu de la RAM en amont, la provenance exacte du SFD, la transmission physique, la distribution du reset et l’invalidation de l’historique après reset demandent des contrôles distincts. Le [transfert du pointeur](../../cdc-20261230/commit/README.md) ne garantit pas à lui seul `busy → have`. Le résultat principal n’en dépend pas.
