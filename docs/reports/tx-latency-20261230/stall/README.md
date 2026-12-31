# Suspension de l’horloge MII TX et horodatages NTP

Deux fenêtres de panne produisent des symptômes différents sur le RTL
Arty France compact `fd07ffaf`. Une trame déjà validée conserve son T3 quand
son départ est retardé. Si la suspension intervient juste après le SFD, le
T3 classique reste proche du départ, mais la confirmation est décalée.

## Résultats simulés

Les valeurs ci-dessous sont en ns. Une valeur négative signifie que T3 précède
le SFD de référence. Les colonnes correspondent à la durée de l’arrêt TX.

| Séquence et grandeur | Témoin | 10 µs | 100 µs |
|---|---:|---:|---:|
| Après commit, lien libre, T3 − SFD | +5,122 | −9 994,721 | −99 994,708 |
| Après commit, ICMP en vol, T3 − SFD | +23,982 | −9 976,095 | −99 976,081 |
| Après SFD, T3 − SFD | +5,122 | +5,122 | +5,122 |
| Après SFD, confirmation − SFD | −0,233 | +9 999,843 | +99 999,830 |
| T3 entrelacé suivant − SFD précédent | −0,233 | +9 999,843 | +99 999,830 |
| Reprise en clair, T3 − SFD | +4,889 | +4,889 | +4,889 |

Les 12 simulations produisent 24 réponses NTP, dont 15 signées, ainsi que
trois échos. Toutes sont complètes. Dans les deux essais entrelacés avec
pause, la réponse IPv6 signée suivante reprend exactement la confirmation
tardive. Une comparaison limitée à la confirmation affiche donc 0 ns
d’erreur tout en masquant le décalage sur le SFD précédent.

Le [relevé complet](stall.csv) donne les événements individuels. Sur lien
libre, le commit arrive à 80 675 ns, 13 ns avant l’arrêt. À 100 µs de pause,
la latence RX → TX monte de 18,446 à 118,446 µs. Avec un écho IPv4 de
1 452 octets de données déjà en émission, elle passe de 121,406 à 221,406 µs.
Le départ du même paquet et sa confirmation peuvent donc être cohérents
alors que le T3 classique est déjà faux.

Le registre `o_sfd` du MII signale le dernier quartet pendant un cycle
TX. Le magasin lit cette sortie au front TX suivant et bascule `t_sfd`
sur `take_sfd`. Le domaine système détecte cette transition, puis retranche
258 unités NTP, soit environ 60 ns. Si TX s’arrête pendant ce cycle,
la correction fixe laisse subsister toute la durée de l’arrêt.

## Méthode

Le [banc](stall.py) utilise le profil France à 1 024 clés synthétiques,
le générateur de requêtes de `../mix/mix.py` et le moniteur xleave. Chaque
essai démarre après reset et préchargement simulé de la strate 2, LI=0, hors
fin de mois. Le seul changement d’horloge consiste à prolonger le niveau
bas du MII TX 25 MHz. Les horloges RX, SYS, NET et SYNC restent actives.
Les essais conservent la phase TX de 8 ns et un nombre entier de périodes
de suspension. Aucun signal du chemin TX n’est forcé.

- `idle` et `queued` suspendent TX au premier front descendant après le
  commit de la réponse IPv6 signée. Le banc vérifie que le départ du magasin
  est postérieur à la reprise et que l’écho couvre l’arrêt dans `queued`.
- `capture` suspend TX 20 ns après le dernier quartet du SFD de cette réponse.
  La prise `take_sfd` a lieu au front TX suivant. Un arrêt de 100 µs
  porte ce délai de 40 à 100 040 ns.
- Une sonde IPv4 en clair suit après 300 µs d’inactivité RX. Le banc vérifie
  que la première réponse est terminée avant cette sonde.
- `history` reprend le point d’arrêt de `capture` avec une deuxième requête
  IPv6 signée en mode entrelacé. Celle-ci contient le T2 déterministe du
  témoin initial. Le banc vérifie ce T2 sur la première trame du scénario,
  la réception de sa confirmation avant la deuxième requête, la sélection
  de l’entrée principale et l’égalité exacte du T3 émis avec la confirmation.
  Pour les lignes `xleave`, `reference_sfd_ns` et les trois écarts de temps
  concernent le départ précédent. Les autres colonnes décrivent la réponse
  en cours.

Le temps au SFD provient d’un échantillon de l’accumulateur système 100 MHz
pris directement au front TX qui lance le dernier quartet du SFD. Le
moniteur vérifie indépendamment sa position sur les broches. Cet échantillon
reste quantifié au pas de l’horloge système. Les décimales reflètent la
conversion de l’unité NTP. La colonne `t3_pin_ns` compare le T3 émis à cet
échantillon, `t3_confirm_ns` au temps confirmé et `confirm_pin_ns` compare
la confirmation au même échantillon. Le décalage entre les deux références
sans pause atteint au plus une unité NTP sur les essais.

Seuls le décodage des symboles et les contrôles d’espacement MII utilisent
les cycles TX actifs. Les latences et les horodatages utilisent le temps
physique de simulation, pause comprise. Le banc contrôle les octets du
commit jusqu’aux broches, les préambules, l’intervalle intertrame, le FCS,
l’écho complet, le checksum UDP, le CMAC, les identités de requête et la
livraison du cookie et du temps confirmé au domaine réseau.

Cette simulation ne garantit ni le maintien du lien physique ni la réception
par un PHY réel lors d’un arrêt au milieu d’une trame. Elle ne modélise pas
la métastabilité, une coupure d’alimentation, un reset ou une variation UTC.

## Rejeu

Les assertions de ce diagnostic décrivent la séquence de capture du RTL
étudié. Si la capture ou l’invalidation des historiques change, adapter
l’attente interne en conservant la mesure indépendante aux broches.

Avec Python, Icarus et OpenSSL dans le PATH, depuis ce répertoire, définir
`RTL` sur le Verilog généré du profil et exécuter

```sh
python3 -B stall.py "$RTL" /tmp/ntp-stall > /tmp/ntp-stall.csv
diff -u stall.csv /tmp/ntp-stall.csv
```
