# C02 — Perte des amonts et remplacement de la passerelle

30 décembre 2026 · [Client NTP et voisinage](../../COMPLETION.md) ·
[lot amont](../upstream-step-20261230/README.md) sur `73712ac` avec
modifications locales.

**Constat antérieur au correctif N02.** Le [rejeu sur le candidat avec péremption](../neighbor-20261230/README.md) vérifie la reprise sans reset dans les deux familles IP.

Sur le lot amont, le remplacement de la MAC de la passerelle bloque la reprise automatique dans les deux familles IP. Après une mesure valide via A, les huit
sondages suivants utilisent encore A malgré la présence de B à la même
adresse IP. Aucune nouvelle résolution n’est émise pour cette passerelle.
Lorsque A redevient joignable, une réponse au sondage suivant donne une
mesure valide. Après reset avec B seule, le client apprend B et accepte
de nouveau une mesure.

Les scénarios de C02 sont exercés en simulation. Le critère de récupération
automatique reste ouvert pour N02. Ce banc suit la remise d’un échantillon
au filtre. La reprise de la synchronisation avec une majorité d’amonts et
les délais sur carte demandent une validation distincte.

## Couverture fonctionnelle existante

| Scénario | Vérifications disponibles |
|---|---|
| Perte et retour | [Huit réponses absentes puis reprise](../../../rtl/tests/support/ntp_rfc_client.rs#L836) en IPv4 et IPv6, avec rejet d’une ancienne origine et un échec par sondage expiré. [Perte puis retour du serveur à la strate 2](../../../rtl/tests/support/split_client_cases.rs#L1264) avec contrôle des réponses sur les broches MII simulées. |
| Retard et répétition | [Dernière fraction avant échéance](../../../rtl/tests/ntp_client.rs#L1973), [doublon](../../../rtl/tests/ntp_client.rs#L1523), [T3 répété malgré une origine courante](../../../rtl/tests/support/ntp_rfc_client.rs#L124) et [ancien KoD au passage d’ère](../../../rtl/tests/ntp_client.rs#L1931). |
| Désordre et usurpation | [Quatre demandes simultanées](../../../rtl/tests/support/ntp_rfc_client.rs#L381), rejet des origines croisées puis remise dans l’ordre 3, 0, 2, 1. [Réponses de mauvaise origine, source, famille, port ou mode](../../../rtl/tests/security_client.rs#L415) et [rejeu d’une réponse précédente](../../../rtl/tests/security_client.rs#L492). Ces contrôles ne procurent pas une authentification cryptographique aux associations en clair. Voir aussi les [tests CMAC](../cmac-validation-20261230/README.md). |
| KoD | [RATE](../../../rtl/tests/support/ntp_rfc_client.rs#L449) augmente le délai de la seule association concernée. [DENY et RSTR](../../../rtl/tests/support/ntp_rfc_client.rs#L488) arrêtent cette seule association. [Réactivation](../../../rtl/tests/ntp_client.rs#L2160) et [duplication sous blocage](../../../rtl/tests/ntp_client.rs#L2019). |
| Passerelle indisponible | [Plafond des tentatives et démarrage](../../../rtl/tests/ntp_client.rs#L1149), [next hop IPv6 distinct de l’amont](../../../rtl/tests/ntp_client.rs#L1083), [absence des réponses ARP pendant sept secondes au démarrage](../../../rtl/tests/support/split_client_cases.rs#L1379). |
| Changement de MAC | Les tests [ARP](../../../rtl/tests/arp.rs#L290) et [NDP](../../../rtl/tests/nd_client.rs#L551) vérifient le refus de réapprendre une entrée à partir d’une deuxième réponse. Le banc ci-dessous mesure la conséquence pour les demandes NTP suivantes. |

Le journal local `out/upstream-step-20261230/targeted.log` recense
146 succès du banc Rust `ntp_client` sur ce lot. Les liens vers
`security_client`, `arp`, `nd_client` et `top_split32` indiquent les tests
complémentaires du dépôt. Le nouveau rejeu décrit ici exécute uniquement
Icarus sur le RTL généré.

## Résultat au MII

Les [42 observations](timing.csv) portent sur le profil
[ACOnet](../../../rtl/src/config.rs#L211) pour IPv4 et le profil
[Board](../../../rtl/src/config.rs#L187) pour IPv6. Ce dernier active aussi
un pair IPv4 local. Ses requêtes ARP sont contrôlées séparément et exclues
des comptes IPv6. Les deux passerelles simulées passent de
`02:00:00:00:00:0a` (A) à `02:00:00:00:00:0b` (B).

| Phase | Observation par famille |
|---|---|
| `unavailable` | Huit requêtes ARP ou sollicitations de voisin restent sans réponse. La limite de la tentative est atteinte. Aucune demande NTP ni mesure. |
| `learn_A` | La neuvième résolution reçoit la réponse de A. La recherche suivante aboutit, une demande NTP part vers la MAC A et l’adresse IP de l’amont. La réponse avec la bonne origine livre une mesure. |
| `replace_by_B` | La même adresse de passerelle est annoncée avec la MAC B, sans résolution en attente. L’ancien équipement cesse de répondre. Huit demandes NTP visent encore A. Aucune mesure, aucune nouvelle résolution pour la passerelle. |
| `restore_A` | Le dernier des huit échecs est compté avant le sondage suivant. A répond et le client remet un échantillon sans reset. |
| `reset_with_B` | Après reset commun aux cinq domaines, une nouvelle résolution sollicite la passerelle. B répond. La demande NTP vise B et la réponse livre une mesure. |

Le [banc SystemVerilog](recovery.sv) laisse les horloges et les échanges MII
fonctionner à leurs cadences nominales. Pour atteindre les échéances sans
simuler chaque seconde, il avance ponctuellement l’accumulateur commun de
l’horloge, sans impulser de saut de discipline ni changer de génération.
`ticks_added_64Hz` indique les avances cumulées en unités de 1/64 s, remises
à zéro au reset. Entre la première mesure et le huitième sondage resté
sans réponse, ces avances représentent trois intervalles de deux secondes
et cinq de 64 secondes, soit 326 secondes sur l’échelle de sondage.
Les compteurs de cycles physiques ne sont pas accélérés. Ces chiffres ne
constituent pas une mesure de temps de récupération réel.

Le [pilote Python](replay.py) utilise trois passages déterministes par
famille pour construire les réponses avec les valeurs réellement émises,
puis vérifier leur acceptation. Il contrôle préambule, FCS, destination
MAC, adresses IP, UDP, mode NTP et événements internes de l’association.
La réponse de B est identique avant et après reset. En IPv6 le bit
`Solicited` est à 1 dans les deux cas, mais seule la deuxième annonce
correspond à une résolution en attente.

## Cause et suite pour N02

Le [client](../../../rtl/src/ntp_client32.rs#L971) déclenche une résolution
sur échec de recherche. Tant que la MAC A est présente, cette recherche
réussit même lorsque les sondages NTP expirent. [ARP](../../../rtl/src/arp32.rs#L193)
et [NDP](../../../rtl/src/icmpv6_32.rs#L171) exigent une résolution en cours
pour accepter une réponse. Les entrées d’invalidation [ARP](../../../rtl/src/top_split32.rs#L446)
et [NDP](../../../rtl/src/top_split32.rs#L517) sont toutes deux reliées à
zéro dans ce profil.

Conserver cette exigence de sollicitation. Pour N02, tester une nouvelle
résolution bornée de l’adresse du prochain saut après expiration de
l’entrée ou échecs répétés, y compris si plusieurs pairs partagent la
passerelle. Le critère de correction est l’émission vers B et l’obtention
d’une nouvelle mesure avant tout retour de A et sans reset. Vérifier aussi
que les annonces non sollicitées restent ignorées et que le débit de
résolution reste borné.

## Rejeu hors réseau

Depuis la racine, avec Python 3, Icarus et le générateur du lot amont
déjà construit. Le pilote crée les fichiers RTL et les trames dans des
répertoires temporaires. Il n’ouvre aucune interface réseau.

```sh
set -eu
d=docs/reports/client-recovery-20261230
work=$(mktemp -d)
TMPDIR="$work" python3 -B "$d/replay.py" out/upstream-step-20261230/top_gen > "$work/timing.csv"
cmp "$d/timing.csv" "$work/timing.csv"
```

Le code de sortie zéro confirme la reproduction de l’écart décrit ici.
Lors de la correction N02, adapter le scénario pour répondre aux nouvelles
résolutions pendant `replace_by_B` puis exiger l’obtention d’une mesure via B.
