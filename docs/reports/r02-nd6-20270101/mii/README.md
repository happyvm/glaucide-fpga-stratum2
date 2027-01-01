# ND6 · Trois sollicitations sans réponse puis reprise sur MII

**La quatrième sollicitation de voisin ouvre une nouvelle résolution.** Pour quatre amonts visant la même passerelle, les trois premières NS restent sans réponse. Au terme du dernier délai, une seule impulsion locale porte le masque `0xf`. Les quatre demandes en attente sont retirées chacune une fois. Le client ouvre ensuite une nouvelle résolution. Une annonce du voisin après cette quatrième NS permet le départ de quatre requêtes NTP vers les quatre amonts.

Le [banc MII](nd6.sv) et le [décodeur de trames](frames.py) s’exécutent localement sur le top Verilog complet, en profils compact et diagnostic SFD. Les entrées de configuration des amonts sont remplacées dans le banc par une ou quatre adresses du préfixe de documentation `2001:db8:99::/64`, toutes via `fe80::1`. Les adresses de BoardFrance restent inchangées en production. Aucune carte ni interface réseau n’intervient.

## Résultats

Chaque ligne est vérifiée sur les deux profils, soit dix simulations sur le [candidat](after.csv). L’indice de la réponse est le rang de la NS après laquelle le voisin répond. Le cas à la limite du délai utilise une annonce déjà en cours de validation à cet instant.

| Amonts | Réponse du voisin | Commandes de résolution | Relances internes | Notifications locales par association | Sondes NTP émises |
|---:|---|---:|---:|---|---:|
| 4 | Après NS 1, S=1 | 1 | 0 | Aucune | 4 |
| 1 | Après NS 4, S=1 | 2 | 2 | Une | 1 |
| 4 | Après NS 4, S=1 | 2 | 2 | Une par amont | 4 |
| 1 | Après NS 4, S=0 vers tous les nœuds | 2 | 2 | Une | 1 |
| 4 | À la limite de la dernière attente, S=1 | 1 | 2 | Aucune | 4 |

Le [témoin antérieur](before.csv) effectue quatre ouvertures indépendantes pour obtenir quatre NS, sans indication d’échec ND dédiée. Les deux premières relances appartiennent maintenant à une seule résolution. La réponse immédiate à la première NS conserve les mêmes dates de départ des quatre sondes sur les deux versions.

## Chronologie avec quatre amonts et réponse après NS 4

Les deux profils donnent les mêmes dates simulées. Les compteurs ci-dessous incluent les cycles sautés, rapportés au domaine NET de 50 MHz.

| Événement | Cycle NET |
|---|---:|
| Première commande prise par le bloc ICMPv6 | 25 |
| Fin de transfert interne de la première NS | 51 |
| SFD des trois premières NS | 108, 67 108 998 et 134 217 888 |
| Fin de transfert interne de la troisième NS | 134 217 831 |
| Échec après 67 108 864 cycles supplémentaires | 201 326 695 |
| Notification locale des quatre emplacements | 201 326 696 |
| Prise de la nouvelle commande, après retrait des quatre demandes | 300 781 263 |
| SFD de la quatrième NS | 300 781 346 |
| Apprentissage de la MAC de la passerelle | 300 782 158 |
| SFD des sondes NTP vers les emplacements 2, 3, 0 et 1 | 302 343 862, 302 344 398, 302 344 934 et 302 345 470 |

Les deux intervalles de retransmission entre SFD valent chacun **1,3421778 s** dans cette trace. Le délai interne de **1,34217728 s** part du dernier mot accepté par la sortie du [producteur ICMPv6](../../../../rtl/src/icmpv6_32.rs). L’ordonnanceur NTP impose ensuite 128 ticks de 1/64 s pour rouvrir le sondage. Ce comptage quantifié donne **1,989093 s** entre la notification et le SFD suivant dans ce cas. Il ne garantit pas deux secondes physiques entières.

La [notification](../../../../rtl/src/ntp_client32.rs) représente localement le type 1, code 3 par les bits de `nd_unreachable`, un par demandeur. Le banc mémorise les notifications et les retraits observés. Au front de notification, il exige que `nd_verdict` présente immédiatement toutes les demandes en échec. Dès le front suivant, `nd_failed` doit conserver exactement les bits encore en attente. Le contrôle se poursuit à chaque front simulé jusqu’au retrait de chaque demande et à la réouverture. Ces scénarios n’introduisent ni saut d’horloge ni annulation administrative.

Il n’y a aucun paquet ICMP d’erreur à transmettre sur le lien pour cette notification locale. Avant le succès de résolution, les intentions de sondage restent dans le client, sans datagramme UDP construit ni T1 définitif.

Pour le cas à la limite, le banc engage l’envoi RX 448 cycles NET avant l’échéance. Le compteur atteint sa valeur terminale pendant le contrôle de l’annonce. L’apprentissage est validé au cycle 201 326 698, trois cycles après l’instant où l’échec aurait été déclaré au repos. Il n’y a ni notification, ni quatrième NS. Les quatre sondes partent.

## Contrôles et portée

- Le [banc](nd6.sv) distingue chaque commande, les relances autonomes et le dernier mot accepté de chaque NS. Il vérifie le compteur de tentatives, les demandes en attente, l’échéance complète, l’absence de notification en double et l’ouverture de la deuxième résolution après retrait des demandes de la première.
- Les annonces IPv6 injectées sur les quartets MII RX ont leur propre somme ICMPv6, leur option d’adresse de liaison cible et leur FCS. Le [contrôle des sorties](frames.py) recalcule chaque FCS, les sommes ICMPv6 et UDPv6, puis vérifie la cible et le groupe des NS, la MAC apprise `02:00:00:00:00:42`, le port 123, le mode 3 et chaque adresse IPv6 distante. Les suivis de départ portent sur les SFD observés sur TX.
- Les périodes inactives sont accélérées uniquement dans le banc. À un front descendant NET, après stabilisation, il avance le diviseur du client, le temporisateur du voisin quand il est actif et l’accumulateur SYS de deux incréments par cycle NET sauté. Il s’arrête au moins deux fronts avant le prochain tick NTP, le retour du diviseur ou l’expiration de la résolution. Un transfert MII ou une sortie en attente interdit le saut. Ni compteur de tentatives ni état de résolution ne sont forcés.
- Les SFD sont datés dans ce calendrier reconstitué. Les phases matérielles réelles, le trafic concurrent, les suspensions d’horloge et tous les alignements possibles ne sont pas couverts par ces traces. Un [banc distinct](../spacing/README.md) reproduit l’écart d’espacement lors de la reprise TX. Les essais concernent une passerelle commune, sans rotation entre plusieurs voisins.

## Rejeu

Depuis la racine du dépôt, avec Icarus Verilog et Python 3.10 ou ultérieur. Les deux variables désignent les répertoires contenant les profils générés avant et après correction. Le répertoire privé temporaire est créé sous `out/` puis supprimé.

```bash
set -eu
umask 077
D=docs/reports/r02-nd6-20270101/mii
TMP=$(mktemp -d out/nd6-check.XXXXXXXX)
trap 'rm -rf "$TMP"' EXIT
python3 -B "$D/run.py" --workers 2 "$APRES"/{rtl,synth/rtl}/arty_top.v > "$TMP/after.csv"
cmp "$TMP/after.csv" "$D/after.csv"
python3 -B "$D/run.py" --before --workers 2 "$AVANT"/{rtl,synth/rtl}/arty_top.v > "$TMP/before.csv"
cmp "$TMP/before.csv" "$D/before.csv"
```

Le [lanceur](run.py) produit une ligne par scénario. La première colonne identifie le Verilog par SHA-256. Les colonnes de dates sont exprimées en cycles NET. `slot_at_poll_sfd` associe le numéro d’emplacement et la date du SFD. `missed_lookups` compte les retours du client classés en échec, y compris au retrait après expiration. `skipped_cycles` précise la part de temps simulée par avance directe.
