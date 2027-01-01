# R02 · Cadence des résolutions vers une passerelle commune

Ce relevé porte sur `83143b8`. Voir le [temporisateur corrigé au SFD](../../r02-nd6-20270101/confirmed/README.md) et la [garde par voisin entre résolutions](../../r02-nd6-20270101/guard/README.md). La [suite ND6](../../r02-nd6-20270101/README.md) remplace le comportement IPv6 en cas d’absence prolongée, y compris le rôle des huit consultations de cache.

**1er janvier 2027. Une seule demande de résolution par fenêtre de démarrage au lieu de 32, sans ralentir les consultations du cache.** Le [client NTP](../../../../rtl/src/ntp_client32.rs#L1115) limite les admissions par famille et prochain saut à moins d’une par seconde sur le profil statique. Le banc des deux premières fenêtres confirme une trame MII par fenêtre. Les horloges des bancs sont accélérées. La durée en secondes se déduit des compteurs NET.

| Texte local et condition | Verdict sur le profil étudié |
|---|---|
| RFC 1122 §2.3.2.1, lignes 1291–1305, résolution ARP | **Mécanisme de modération établi à la source.** Le MUST impose une prévention des demandes à haute cadence. La recommandation d’une demande par seconde et par destination est respectée aux admissions. |
| RFC 4861 §7.2.2 et §10, lignes 3448–3453 et 4377, NS | **Limité.** L’espacement des admissions dépasse le RetransTimer par défaut d’une seconde. La preuve universelle de l’espacement entre SFD sous blocage reste distincte. Les quatre amonts du profil BoardFrance sont exclusivement IPv4. |
| RFC 4861 §7.2.2 et §10, lignes 3454–3457 et 4360, échec de résolution | **Écart pour les amonts IPv6.** Aucune procédure d’arrêt après trois NS avec indication locale de destination inaccessible, code 3, pour chaque paquet en attente. L’abandon d’un sondage NTP est indépendant. Aucune erreur à émettre sur le lien n’en découle. |

Les numéros de ligne suivent les [textes archivés](../../rfc-20261230/sources.sha256). Les décisions concernent les résolutions des amonts. Le [traitement des annonces IPv6](etat/) est étudié séparément.

## Chemin réel et correction

Les [quatre adresses IPv4 distinctes](../../../../rtl/src/config.rs#L241) sont hors du sous-réseau local. Elles font donc toutes appel à la même passerelle. Au démarrage, les quatre premiers sondages sont [décalés de 0, 16, 32 et 48 ticks](../../../../rtl/src/ntp_client32.rs#L781). Le tick NTP vaut 1/64 s. Après une consultation infructueuse le client attend deux ticks avant la suivante. Avant correction, quand le canal était prêt, chacune des huit consultations infructueuses d’un sondage entraînait une demande de résolution.

- En ARP, [la même cible](../../../../rtl/src/arp32.rs#L259) peut réarmer la requête dès que celle d’avant n’est plus en attente d’envoi ni en cours d’émission. La [mise à jour](../../../../rtl/src/arp32.rs#L589) redémarre le délai en cas de retransmission. Il n’existe pas de délai minimal d’une seconde entre deux demandes pour la même cible dans ce bloc.
- En IPv6, le [cache](../../../../rtl/src/nbr_cache.rs) répond aux consultations. Le [producteur ICMPv6](../../../../rtl/src/icmpv6_32.rs#L121) accepte une nouvelle résolution au repos sans tester le drapeau d’attente d’une annonce. La [génération d’une NS](../../../../rtl/src/icmpv6_32.rs#L287) réécrit cible et temporisateur.

Le client calcule désormais le [prochain saut de chaque emplacement](../../../../rtl/src/ntp_client32.rs#L137). Quand le canal accepte une résolution, il charge ensemble les compteurs des emplacements ayant la même famille et la même cible. La règle couvre un doublon direct, une passerelle commune et une association qui vise elle-même la passerelle. Seules les demandes de résolution sont bloquées. Un cache rempli peut donc être exploité dès la consultation suivante. Un canal indisponible ne déclenche pas la garde.

Le [diviseur libre](../../../../rtl/src/ntp_client32.rs#L1120) de 23 bits décrémente les quatre compteurs de quatre bits à chaque retour à zéro. Un chargement simultané est prioritaire. Le premier décrément peut survenir dès le front suivant. Pour une charge de N, au moins N − 1 périodes complètes de 2²³ cycles séparent donc l’acceptation d’une demande de la réouverture. Seul un reset matériel peut réinitialiser ce temps indépendamment des pas NET. Les sauts d’horloge NTP, l’avancement des fenêtres et les réactions KoD ne le réinitialisent pas.

| Domaine | Charge | Délai minimal conservateur | Délai maximal avant réouverture |
|---|---:|---:|---:|
| NET 50 MHz, top scindé | 8 | 1,17440512 s | 1,34217728 s |
| 100 MHz, modèle natif | 15 | 1,17440512 s | 1,25829120 s |

## Abandon du sondage et expiration du voisin

- **Sondage NTP.** Sans attente en sortie les huit consultations infructueuses d’un emplacement ont lieu aux ticks relatifs 0, 2, 4, 6, 8, 10, 12 et 14. La dernière arrive 218,75 ms logiques après la première. Le compteur d’essais porte toujours sur les consultations. Le passage en S_MISS exige qu’une sonde ait déjà été émise pour cet emplacement. Le banc à froid ne voit aucun PollMiss. Le [cas après première émission](../../../../rtl/tests/ntp_client.rs#L1233) distingue les deux situations.
- **Nouvelle tentative.** Sans première émission NTP, le [mode de démarrage](../../../../rtl/src/ntp_client32.rs#L740) autorise sept fenêtres aux secondes 0, 2, 4, 6, 8, 10 et 12 pour le premier emplacement. La fenêtre normale suivante commence à 76 s, soit 64 s après la précédente pour Poll 6. Chacune comporte 32 consultations cumulées des quatre amonts. Avec la même passerelle silencieuse, seule la première déclenche la résolution.
- **Expiration de la résolution.** Les deux producteurs utilisent [2²⁶ cycles](../../../../rtl/src/arp.rs#L22) à [50 MHz](../../../../rtl/src/net50.rs#L2), soit **1,34217728 s** depuis la dernière activation ou reconduction du temporisateur interne, en l’absence de réponse. Cette durée se calcule depuis l’état du producteur, indépendamment du SFD et de l’abandon du sondage.

## Essais avant et après

Le [banc Icarus](resolve.py) réutilise la configuration, le client, le cache ARP, le cache IPv6, le producteur ICMPv6 et les sept canaux correspondants du Verilog généré. Les entrées réseau et confirmations sont inactives, les sorties disponibles. Le cas IPv4 reprend la configuration générée. Le cas IPv6 remplace les quatre adresses et indicateurs de famille aux entrées du client par des adresses de documentation hors lien.

Chaque ligne donne le résultat d’un profil. Le compact et le profil de diagnostic SFD produisent chacun les mêmes comptes.

| Amonts | Version | Consultations en échec | Résolutions prises | Messages complets vers la même cible | Abandons de sondage |
|---|---|---:|---:|---:|---:|
| BoardFrance | Avant | 256 | 256 | 256 ARP | 32 |
| BoardFrance | Après | 256 | 8 | 8 ARP | 32 |
| IPv6 simulés | Avant | 256 | 256 | 256 NS | 32 |
| IPv6 simulés | Après | 256 | 8 | 8 NS | 32 |

Le banc vérifie les huit fenêtres, les ticks attendus, l’emplacement, le prochain saut, le type, la longueur et la fin correcte des messages. Un tick dure **64 cycles simulés** et les périodes sans demande sont sautées, sauf le tick précédant chaque reprise. Après correction, le banc avance le diviseur de la garde jusqu’à ses deux derniers fronts huit fois entre fenêtres pour contrôler les huit transitions des quatre compteurs, sans écrire ces derniers. Les deux derniers cycles du temporisateur du voisin sont vérifiés séparément en positionnant son compteur à 2²⁶ − 2. Avant correction cette vérification intervient après les fenêtres sept et huit, après correction elle intervient entre toutes les fenêtres.

Le [second banc](mii.sv) exécute le top complet corrigé avec les horloges usuelles. Les deux premiers cas gardent les entrées RX inactives. Il impose au client 48 cycles NET par tick logique, saute les temps morts et avance les compteurs avant la fenêtre suivante. Il vérifie le SFD, le type, la longueur et la cible sur les quartets MII. **Sur chaque profil et pour chaque famille, 64 consultations en échec et deux trames complètes, une à chaque fenêtre.** Il ne faut pas convertir les écarts entre horodatages du simulateur en temps physiques.

### Retour du voisin sur MII

Le cas supplémentaire `+na` teste les deux profils corrigés jusqu’à la sonde amont. Après la première NS vers la passerelle `fe80::1`, le banc injecte localement sur les quartets RX deux annonces complètes destinées à `ff02::1` et à la MAC multicast correspondante. Chaque somme ICMPv6 et chaque FCS sont propres à sa trame. Les deux annonces atteignent le contrôle final du bloc ICMPv6.

1. L’annonce multicast avec S à un laisse la résolution en cours et ne crée aucune entrée provisoire.
2. L’annonce avec S à zéro, même cible et option TLLA `02:00:00:00:00:42`, termine la résolution et installe une entrée STALE.
3. Le client accepte exactement une demande d’émission UDP au tick 2, pendant que le compteur de résolution vaut toujours huit. Le banc décode la trame MII complète et vérifie le FCS, le port de destination 123, le mode NTP 3, la destination IPv6 de l’amont distant et la MAC de la passerelle apprise.

**Résultat identique sur les deux profils.** Le premier succès de consultation reste utilisable dès la reprise rapide. La garde ne suspend aucune sonde dont le voisin est connu.

Les [tests Rust du client](../../../../rtl/tests/ntp_client.rs#L1142) couvrent également des cibles directes distinctes, des alias, la réponse à la première résolution et la reprise immédiate sur succès de consultation. Le lot corrigé passe les 167 tests du binaire client. Avancer uniquement l’heure NTP du banc conserve le délai NET, y compris au-delà de plusieurs fenêtres NTP simulées.

### Démarrage avec indisponibilité du lien

Le [banc Rust du profil France](../../../../rtl/tests/support/split_client_cases.rs#L1409) retarde les réponses de la passerelle pendant sept secondes et exige la strate 2 avant trente secondes. Dans le premier rejeu, seule l’heure NTP avançait 4 000 fois plus vite. Les 750 000 fronts SYS de la fenêtre complète ne représentaient que 7,5 ms du délai réel. Le client ne pouvait donc pas relancer ARP et aucun amont ne recevait de sonde.

Le profil de test `WarpFrance` accélère désormais le diviseur de résolution et l’heure NTP d’un facteur commun de 4 096. Il faut toujours huit débordements pour lever la garde. Le banc exige une première émission avant une seconde, au moins une seconde entre deux ARP observés, le délai de sept secondes et la même échéance d’acquisition. Le test Rust et sa co-simulation passent. Les quatre autres tests de rejet ARP ou NA conservent le diviseur réel et contrôlent le silence à court terme puis la reprise avec une réponse valide. Les relances sur absence prolongée de réponse sont contrôlées séparément.

Pour tous les profils de carte, `RESOLUTION_SIM_SHIFT` vaut zéro. Une nouvelle génération après cette correction du banc reproduit octet pour octet le répertoire compact, la version sans clés et les sources SFD utilisées pour le routage. La preuve du diviseur réel et le test accéléré ont des rôles distincts.

## Limites du verdict

- L’intervalle entre deux admissions dépasse une seconde de 174,4 ms au minimum. Les [bornes de service S01](../../s01-ntp-20270101/README.md#avant-ladmission) partent d’une présentation aux arbitres. Un blocage du producteur ou de son canal avant cette présentation peut décaler une émission. Le banc MII vérifie les comptes au repos. Il n’établit pas une borne universelle entre SFD sous concurrence, après reset ou après arrêt d’horloge.
- Avec **quatre prochains sauts ARP distincts et silencieux**, les gardes restent indépendantes, mais le [bloc ARP](../../../../rtl/src/arp32.rs#L259) ne traite qu’une résolution à la fois. Une cible active pendant 1,342 s et les deux entrées du canal peuvent occuper les trois places avant le quatrième sondage à 750 ms. Le client compte aussi les consultations en échec lorsque le canal est plein. Le progrès de la quatrième résolution dans cette configuration ne découle donc pas de la garde. BoardFrance utilise un seul prochain saut. Aucune garantie d’équité globale entre quatre voisins muets n’est revendiquée.
- La correspondance entre emplacements et prochains sauts suppose la configuration statique du profil pendant chaque période de garde. Les quatre résolutions IPv6 simulées n’établissent pas une qualification générale des amonts IPv6.

## Rejeu local

Depuis la racine, avec Icarus dans le PATH, définir `AVANT` et `APRES` comme les répertoires parents des profils. La première commande requiert les anciens Verilog. Aucun fichier généré contenant la configuration privée n’est intégré au rapport.

```bash
set -eu
umask 077
D=docs/reports/r02-20270101/voisinage
TMP=$(mktemp -d out/resolve.XXXXXXXX)
trap 'rm -rf "$TMP"' EXIT
for profil in rtl synth/rtl; do
    python3 "$D/resolve.py" "$AVANT/$profil/arty_top.v" --before
    python3 "$D/resolve.py" "$APRES/$profil/arty_top.v"
    iverilog -g2012 -s resolve_mii -o "$TMP/mii" "$D/mii.sv" \
      "$APRES/$profil/arty_top.v" rtl/hdl/arty_debug_{load,sfd,peers,samples,uart}.v
    vvp "$TMP/mii"
    vvp "$TMP/mii" +v6
    vvp "$TMP/mii" +na
done
```

| Version | Profil | SHA-256 du Verilog |
|---|---|---|
| Avant | Compact | `078df324a2f543d331ee0112c055356440bf9efa25522aadcb0a1a3b1c1112e9` |
| Avant | SFD | `3e437b13eb1aa3c592c5d09ffd870cfcd0ee29bf77b65ccd747bc990c9941af4` |
| Après | Compact | `cb92f805aa6bf7275c86706ea09f21483bd2172a7882461b271d66a35eda9884` |
| Après | SFD | `8b0799c8565bb0ba9759f9775bf124e1bc81fbe66fd41480309bcff978c84b54` |
