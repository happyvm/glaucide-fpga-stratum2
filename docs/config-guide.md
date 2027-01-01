# Guide de configuration

Le serveur n'a ni CPU ni bus de registres : toute la configuration est **fixée à la synthèse** par un type
Rust qui implémente le trait `ConfigSet` (`rtl/src/config.rs`). Changer une adresse demande de
régénérer le Verilog et de refaire le bitstream. Il n'y a pas de DHCP, BOOTP ni DHCPv6, et pas de SLAAC
(décision du propriétaire, [architecture.md](architecture.md)).

Le [générateur](../rtl/src/bin/top_gen.rs#L170) sélectionne un profil à la génération.
Les clés amont du profil Chrony sont lues à la compilation de Rust. Le fichier des
clés serveur est lu lors de l’exécution de `top_gen`. Ces étapes sont distinctes.

## 1. Les constantes de `ConfigSet`

| Constante | Type | Sens | Contraintes |
|---|---|---|---|
| `LOCAL_MAC` | `u64` | adresse MAC de la carte, octet 0 (le premier sur le fil) dans l'octet de poids fort, p. ex. `0x02_4E_54_50_00_01` | 48 bits, **unicast** (bit 0 de l'octet 0 à zéro) : vérifié à la compilation. Choisissez une adresse administrée localement (bit 1 de l'octet 0 à un, p. ex. `02:...`) |
| `LOCAL_IP4` | `u32` | adresse IPv4, premier octet en poids fort (`0xC000_020A` = 192.0.2.10) | non vérifiée |
| `GATEWAY_IP4` | `u32` | passerelle IPv4 (résolue par ARP) | non vérifiée ; sert aux destinations hors du masque |
| `NETMASK4` | `u32` | masque IPv4 du routage et du [contrôle de la diffusion dirigée locale en source](reports/r02-20270101/ipv4/README.md) (`0xFFFF_FF00` = /24) | utiliser un masque contigu, continuité non vérifiée à la compilation |
| `GATEWAY_IP6` | `u128` | passerelle IPv6 : routeur, en pratique son adresse lien-local (`fe80::1`) ou globale | ni multicast (`ff00::/8`) ni `::` : vérifié à la compilation |
| `LOCAL_GUA` | `u128` | adresse IPv6 globale **statique** | ses **24 bits de poids faible = ceux de l'adresse lien-local** : vérifié à la compilation (voir 2) |
| `GUA_ENABLED` | `bool` | l'adresse globale est utilisée | si faux, la carte n'a que son adresse lien-local |
| `DAD_TRANSMITS` | `u8` | nombre de sollicitations par adresse pour la [détection d’adresse dupliquée](reports/r02-nd6-20270101/dad/README.md) sur le top scindé | `1` sur `BoardFrance`, `0` par défaut (désactivé). Une valeur non nulle exige que tous les amonts actifs soient IPv4. |
| `UPSTREAM` | `[(bool, u128, bool); 4]` | quatre emplacements d'amont : (est IPv6, adresse, activé). Une adresse IPv4 occupe les 32 bits de poids faible | pas de nom DNS ; un emplacement désactivé (`(false, 0, false)`) est ignoré |
| `POLL_LOG2` | `u8` | intervalle d'interrogation en puissance de deux secondes (6 = 64 s) | 4 à 10 : vérifié à la compilation |
| `PRECISION_LOG2` | `i8` | champ *precision* des réponses (-24 = environ 60 ns) | non vérifié |
| `RATE_LIMIT_PER_S` | `u16` | quota par compteur et par seconde NTP, avant admission probabiliste et KoD | 0 désactive la limite. Pour `Board`, choisir 0 ou au moins 4 |
| `KOD_ENABLE` | `bool` | envoyer un KoD `RATE` pour une requête valide au-delà du quota qui ne bénéficie pas de l’admission probabiliste | concerne le serveur uniquement. Le client traite les KoD reçus dans les deux réglages |
| `RATE_SECRET` | `u64` | paramètre de répartition du limiteur | valeur propre à chaque déploiement, vérifier avec `Checks`. Le [générateur local](../tools/gen_rate_secret.py) applique les critères de répartition |
| `ENTROPY_SEED` | `u64` | graine par carte du générateur du client | remplacer la valeur publique de développement avant tout déploiement privé |
| `RANDOMIZE_UPSTREAM_PORT` | `bool` | port dynamique par association | activé sur `BoardFrance` scindé |
| `UPSTREAM_XLEAVE` | `bool` | mode entrelacé du client | option du profil Chrony |
| `UPSTREAM_CMAC` | `[(u32, u128); 4]` | identifiant et clé par amont | par défaut, reprend `CMAC_KEY_ID` et `CMAC_KEY`. Zéro pour les deux désactive la signature |

### Ce que `config.rs` en déduit

- **Adresse lien-local IPv6** : non configurable, dérivée de `LOCAL_MAC` par l'EUI-64 modifié (`ff:fe`
  inséré au milieu, bit universel/local inversé) sous `fe80::/64`. Pour `02:4e:54:50:00:01` : `fe80::4e:54ff:fe50:1`.
- **Groupe solicited-node** : `ff02::1:ff` suivi des 24 bits de poids faible de l'adresse lien-local
  (`ff02::1:ff50:1` pour la carte par défaut). La carte répond aux NS pour son adresse lien-local et, si
  `GUA_ENABLED`, pour son adresse globale.
- **Reference ID annoncé quand la carte est synchronisée** : l'adresse IPv4 de l'amont élu, ou les quatre
  premiers octets du MD5 de son adresse IPv6, calculés à la synthèse (`top::peer_ref`).

### Contrainte sur les 24 bits de l'adresse globale

`ipv6_rx` n'a qu'un seul `sn_low` pour les deux groupes solicited-node. Les deux adresses doivent donc
avoir les mêmes 24 bits de poids faible, soit **les trois derniers octets de la MAC** (ceux de l'EUI-64).
Seuls ces 24 bits sont contraints : le reste de l'adresse globale est libre, et n'a pas besoin d'être
l'EUI-64 complet. Exemple : MAC `02:4e:54:50:00:01` impose une adresse globale se terminant par `50:1`
(`...:50:1` = `0x500001`), comme `2001:db8:0:1::50:1` du jeu `Board`. Avec une MAC se terminant par `:00:02`, c'est
`...:50:2`.

### Règles de routage des amonts (`ntp_client32.rs`)

- **IPv4** : l'amont est joint directement si `(adresse & NETMASK4) == (LOCAL_IP4 & NETMASK4)`, sinon via
  `GATEWAY_IP4`. La carte résout ce saut par ARP (en l'attendant jusqu'à 8 essais environ).
- **IPv6** : l'amont est joint directement s'il est dans `fe80::/10`, ou si `GUA_ENABLED` et que ses 64 bits de
  poids fort sont ceux de `LOCAL_GUA` (le préfixe est supposé /64) ; sinon via `GATEWAY_IP6`.
  L'adresse source est la lien-local pour un amont `fe80::/10`, sinon l'adresse globale si activée.
  Pour un amont hors lien, la passerelle doit annoncer son [rôle de routeur](reports/r02-nd6-20270101/cache/README.md)
  avec le drapeau `R=1`. Une MAC d’hôte reste utilisable pour joindre cet hôte directement.
  Si la passerelle perd son rôle, le client vérifie à nouveau le prochain saut.
  Une réponse qui confirme `R=0` interrompt cette tentative hors lien. Le prochain sondage suit le calendrier NTP habituel.
  Pour les amonts IPv6, sélectionner `DAD_TRANSMITS=0`. Sur ce profil, la [vérification de joignabilité](reports/r02-nd6-20270101/nud/README.md)
  est automatique. Après trois sollicitations unicast sans réponse et le dernier délai complet, le prochain
  sondage NTP relance la résolution. Sa date dépend de l’intervalle de sondage configuré.
  **Piège avec `Board`** : l'amont `2001:db8::1` n'a pas le même /64 que `2001:db8:0:1::50:1` ; la requête part
  donc vers `fe80::1` (la passerelle), pas directement.
- **Réponses** : un amont n'est reconnu que si l'adresse source de la réponse est exactement son adresse
  configurée et le port source 123.

### Conditions du profil France

La [relecture de R02](reports/r02-20270101/finale/README.md) précise les hypothèses à vérifier avant déploiement. Réserver l’adresse IPv4 et une MAC unique sur le lien. Le circuit ne détecte pas lui-même un doublon IPv4. Vérifier que la route statique suffit sans redirection et que la MAC du dernier saut permet d’envoyer la réponse.

Avec `--fr-upstream`, `top_gen` inscrit dans le servo la seconde UTC de génération du Verilog. Pour une construction reproductible, définir `SOURCE_DATE_EPOCH` en secondes Unix décimales et vérifier le message `France cold-start floor`. Conserver cette valeur avec l’image. Les versions claire et mixte appliquent le [même contrôle initial](reports/r02-20270101/cold/README.md). Une date de génération trop avancée maintient le serveur en strate 16 tant que les premières corrections restent en dessous.

Le [retour d’erreur ICMPv4](reports/r02-20270101/icmp4/README.md) du top scindé est automatique. Une erreur peut être admise toutes les 100 ms pour l’ensemble des sources. Le silence reste possible lorsqu’une erreur attend la transmission.

Le [DAD IPv6](reports/r02-nd6-20270101/dad/README.md) suppose la livraison des groupes multicast nécessaires sans rapport MLD et sans retour local des propres sondes de la carte. Le profil France l’active avec des amonts IPv4. Les essais de [joignabilité des amonts IPv6](reports/r02-nd6-20270101/nud/README.md) utilisent un profil distinct, DAD désactivé.

### Choix des amonts

Prévoir un seul emplacement actif par couple famille IP et adresse. Vérifier les doublons dans
`UPSTREAM` avant la génération. Le [générateur Chrony](../rtl/src/bin/top_gen.rs) vérifie la cohérence
de l’identifiant et de la clé pour chaque emplacement actif et exige au moins un amont signé.
Il laisse passer deux entrées de même adresse, y compris si une seule est signée. Un refus
`DENY` ou `RSTR` validé sur l’une retire alors les deux. Un `RATE` accepté ralentit les deux.
Les autres codes de strate zéro, dont `INIT` et `STEP`, laissent le sondage en cours ouvert.
Voir les [risques associés](security.md#refus-des-amonts-r02).

Avec `RANDOMIZE_UPSTREAM_PORT = true`, chaque association reçoit un port distinct de la plage
49 152 à 65 535, conservé entre sondages. Les deux bits de poids faible identifient l’emplacement,
soit 4 096 valeurs par association. Avec la valeur par défaut `false`, utilisée par
`BoardChrony`, les associations utilisent toutes UDP/123. Si plusieurs ciblent la même adresse,
le [premier emplacement en attente](../rtl/src/ntp_client32.rs#L828) par ordre d’indice a priorité.
En cas d’erreur d’origine ou de CMAC, les autres sondes ouvertes ne sont pas examinées.

Après `RATE`, plusieurs associations vers le même serveur se partagent une seule cadence.
Par exemple, avec `POLL_LOG2 = 4`, le premier recul donne une admission toutes les 32 s
au plus pour le groupe. Deux associations servies à tour de rôle attendent donc au moins
deux intervalles pour retrouver leur tour. Le délai de confirmation du SFD peut encore
espacer ces admissions. Le [banc du lot 20](reports/kod-policy-20261230/README.md)
observe la décision du client. Une trame déjà remise à UDP peut encore être émise.

**Garder la configuration du groupe stable pendant la limitation.** Le client mémorise
les membres à la réception du KoD. Il sait retirer un membre désactivé. L’ajout, la
réactivation ou le changement d’adresse d’un emplacement pendant le recul ne garantit
pas son rattachement au groupe existant. Les clés et les ports locaux ne séparent pas
les cadences. Pour remplacer un groupe entier, repartir d’une configuration cohérente
après reset commun.

Sur la carte à configuration statique, l’interdiction persiste après un saut d’horloge et
jusqu’au reset commun. Sur un banc qui pilote les entrées d’activation, laisser le client
terminer les retraits du groupe, faire constater la désactivation de l’emplacement par son
balayage et vider les files de mesures et de pertes avant de le réactiver. La génération de
[PollMiss](architecture.md#mesures-amont) identifie les sauts d’horloge. Elle ne change pas
lorsqu’un emplacement est réutilisé. Un ancien retrait encore en file pourrait donc effacer
les nouvelles mesures du même emplacement.

## 2. Valeurs par défaut

Les deux jeux de base de [config.rs](../rtl/src/config.rs) sont comparés ci-dessous. Les variantes de banc figurent en section 3.

| Constante | `Board` (cartes `ArtyBoard` et `ArtyBoardWithClient`) | `Test` (tests, modèle Python) |
|---|---|---|
| `LOCAL_MAC` | `02:4e:54:50:00:01` | `02:00:00:00:00:01` |
| `LOCAL_IP4` | `192.0.2.10` | `192.0.2.1` |
| `GATEWAY_IP4`, `NETMASK4` | `192.0.2.254`, `255.255.255.0` | idem |
| `GATEWAY_IP6` | `fe80::1` | `fe80::1` |
| `LOCAL_GUA`, `GUA_ENABLED` | `2001:db8:0:1::50:1`, oui | `2001:db8::1`, oui |
| `UPSTREAM` | `192.0.2.1` (IPv4), `2001:db8::1` (IPv6), deux emplacements inactifs | `192.0.2.99`, `2001:db8::99` |
| `POLL_LOG2` | 6 | 6 |
| `PRECISION_LOG2` | -24 | -24 |
| `RATE_LIMIT_PER_S` | 8 | 8 |
| `KOD_ENABLE` | `true` | `false` |

Les amonts de `Board` sont des **adresses de documentation fictives** : ils doivent être remplacés avant tout
usage réel. Ne modifiez pas `Test` : les tests et les vecteurs de référence en dépendent.

## 3. Choisir le jeu utilisé par la carte

Pour le chemin scindé, exécuter depuis la racine du dépôt après installation des dépendances.

```sh
cargo run --offline --locked --release -p ntp_fpga --bin top_gen -- \
  out/fr --with-client --native32 --split-clocks --fr-upstream
```

| Option de profil scindé | Jeu | Amonts |
|---|---|---|
| Aucune | `Board` | Adresses de documentation |
| `--fr-upstream` | `BoardFranceOf<GenerationDate>` | Quatre amonts IPv4, NTP classique |
| `--aconet-upstream` | `BoardAconet` | Un amont IPv4 |
| `--cmac-upstream` | `BoardChrony` | [Configuration de banc](bringup-debug.md#chrony-local-comme-amont-aes-cmac), au moins un amont actif signé |

Ces options sont mutuellement exclusives. Le [serveur mixte](server-cmac.md) demande
en plus `--cmac-server-keys=FICHIER` avec le signe égal. Pour les canaux, choisir
au plus une option parmi `--stock-channels`, `--full-metadata` et
`--full-selection-queues`. Par défaut, les canaux sont compacts en mode scindé.

Le [parseur](../rtl/src/bin/top_gen/options.rs) rejette les options inconnues ou
répétées, les conflits, les options propres au mode scindé en dehors de ce mode
et tout second répertoire de sortie. Une syntaxe incorrecte, un fichier absent
ou une table invalide provoquent un échec avant création des sorties. Un ancien
dossier peut donc contenir une image antérieure. Toujours contrôler le code
de sortie avant d’utiliser les fichiers.

Pour ajouter un jeu privé, déclarer un type comme en section 5 dans `rtl/src/config.rs`,
puis sélectionner ce type dans la branche scindée de
[`top_gen`](../rtl/src/bin/top_gen.rs#L188) en remplaçant le paramètre de type de
`split_board::<Board>` pour le profil sans option. Recompiler et générer sans les
trois options de profil. Vérifier les adresses et les ports sur le Verilog produit.
Modifier seulement les alias mono-horloge de `top.rs` ne change pas le profil scindé.
Conserver `phy_init::Board` pour les temporisations du PHY.

N'éditez pas `Board` en place : `rtl/tests/config.rs` (`board_wires_carry_the_board_constants`, etc.) compare
ses constantes à des valeurs attendues et échouerait. Un jeu séparé laisse la suite de tests intacte. Les
tests des cartes (`top.rs`, `top_split32.rs`) utilisent leurs propres jeux (`Test`, `CliCfg`) et ne sont pas
touchés par ce changement.

## 4. Contrôles à la compilation

Ils s'exécutent quand le jeu est utilisé (`Checks::<C>::OK`, forcé par `Config::default()`) et, pour
`Board`, `Test` (et votre jeu si vous ajoutez la ligne `const _`), à la compilation du crate :

| Condition | Message de l'erreur |
|---|---|
| `GATEWAY_IP6` multicast ou `::` | `GATEWAY_IP6 must not be multicast (ff00::/8) nor unspecified (::)` |
| `LOCAL_MAC` non unicast, ou qui dépasse 48 bits | `LOCAL_MAC must be a 48-bit unicast address` |
| 24 bits de poids faible de `LOCAL_GUA` différents de ceux de l'adresse lien-local | `LOCAL_GUA and the link-local address must share their low 24 bits (one sn_low)` |
| `DAD_TRANSMITS` non nul avec un amont IPv6 actif | `local DAD currently requires IPv4-only upstream associations` |
| `RATE_SECRET` mal réparti sur les suites contrôlées | `RATE_SECRET spreads consecutive addresses badly (rate-limiter hash): pick another value with tools/gen_rate_secret.py` |
| `POLL_LOG2` hors de 4..=10 | `POLL_LOG2 must be in 4..=10` |

Le compilateur les affiche sous la forme `error[E0080]: evaluation panicked: <message>` (le troisième a
été essayé, avec une adresse globale se terminant par `50:3` pour une MAC se terminant par `50:00:01`).

Le contrôle de `LOCAL_MAC` est aussi une garantie formelle (`check!` « local_mac is a unicast address »)
dont dépend la preuve de `eth_rx` ([formal.md](formal.md)).

**Ce qui n'est pas contrôlé** : cohérence de `LOCAL_IP4` avec `GATEWAY_IP4` et `NETMASK4`, continuité du
masque, adresses multicast ou nulles en IPv4, adresse d'amont égale à la nôtre (une carte ne peut pas être
son propre amont), doublons dans `UPSTREAM`, valeur de `PRECISION_LOG2`, adresse d'amont IPv6 multicast.

## 5. Écrire son propre jeu

Le jeu suivant utilise les valeurs par défaut du trait pour les options du client. Ses constantes sont publiques et réservées aux essais.

```rust
/// Mon réseau.
#[derive(Default)]
pub struct MonReseau;
impl ConfigSet for MonReseau {
    const LOCAL_MAC: u64 = 0x02_4E_54_50_00_02;
    const LOCAL_IP4: u32 = 0xC000_0214; // 192.0.2.20
    const GATEWAY_IP4: u32 = 0xC000_0201; // 192.0.2.1
    const NETMASK4: u32 = 0xFFFF_FF00; // /24
    const GATEWAY_IP6: u128 = 0xFE80_0000_0000_0000_0000_0000_0000_0001; // fe80::1
    const LOCAL_GUA: u128 = 0x2001_0DB8_0000_0000_0000_0000_0050_0002; // 2001:db8::50:2
    const GUA_ENABLED: bool = true;
    const UPSTREAM: [(bool, u128, bool); 4] = [
        (false, 0xC000_027B, true), // 192.0.2.123
        (true, 0x2001_0DB8_0000_0000_0000_0000_0000_0123, true), // 2001:db8::123
        (false, 0, false),
        (false, 0, false),
    ];
    const POLL_LOG2: u8 = 6;
    const PRECISION_LOG2: i8 = -24;
    const RATE_LIMIT_PER_S: u16 = 8;
    const KOD_ENABLE: bool = true;
    const RATE_SECRET: u64 = Board::RATE_SECRET; // exemple public à remplacer
    const ENTROPY_SEED: u64 = 0x7C1A_92E4_5B0D_38F6; // exemple public à remplacer
}
const _: () = Checks::<MonReseau>::OK;
```

Conversions : une adresse IPv4 `a.b.c.d` s'écrit `0xAABB_CCDD` (`192.0.2.20` = `0xC000_0214`) ; une adresse
IPv6 s'écrit en huit groupes de 16 bits (`2001:db8::50:2` = `0x2001_0DB8_0000_0000_0000_0000_0050_0002`).
`Checks` est public dans `config.rs`, donc la ligne `const _` marche depuis ce fichier.

## 6. Exemple complet : réseau de laboratoire 192.0.2.0/24 et 2001:db8::/64, deux amonts

Le jeu `MonReseau` ci-dessus utilise les adresses suivantes.

| Élément | Valeur |
|---|---|
| Carte | MAC `02:4e:54:50:00:02`, IPv4 `192.0.2.20/24`, IPv6 globale `2001:db8::50:2/64`, lien-local `fe80::4e:54ff:fe50:2` |
| Routeur | `192.0.2.1`, lien-local `fe80::1` |
| Amont 0 | `192.0.2.123` (IPv4, même /24 : joint directement) |
| Amont 1 | `2001:db8::123` (IPv6, même /64 que la carte : joint directement) |

Les deux amonts doivent être des serveurs de **stratum 1** (le client rejette les stratums 0 et 16, et
l'état de synchronisation n'accepte que 1 à 14 ; un amont de stratum 2 est accepté mais la carte annoncerait
alors 3). Pour la mise en service, voir [bringup.md](bringup.md).

## 7. Ce qui ne se configure pas

| Sujet | Situation |
|---|---|
| DHCP, BOOTP, DHCPv6, SLAAC | absents par décision (trames DHCP abandonnées) ; tout est statique |
| Décalage de stratum | fixe : annoncé = stratum de l'amont + 1 (`STRATUM_OFFSET` a été supprimé) ; pas de stratum forcé |
| Nom DNS d'amont | non (adresses seulement) |
| Nombre d'amonts | 4 emplacements, fixe |
| Adresse MDIO du PHY | fixée à 1 (strap de l'Arty) dans le top |
| Temporisations du PHY | `phy_init::Board` (reset 10 ms, attente 200 ms, sondage 100 ms), pas dans `ConfigSet` |
| Longueur du préfixe IPv6 | /64 supposé pour décider « sur le lien » |
| NTS, mode symétrique, broadcast, modes 6/7 | hors profil |
| Adaptation du poll | `POLL_LOG2` fixe la période nominale. Le [recul partagé](architecture.md#cadence-après-rate) atteint Poll 10. À 1 024 s, il ne reste [aucune marge de fraîcheur](reports/rust-review-20261222/third-pass.md). Avec plusieurs membres, chacun peut attendre plusieurs intervalles. |

## 8. Pièges

1. **Amonts fictifs.** `Board` pointe sur `192.0.2.1` et `2001:db8::1`, qui n'existent pas sur votre réseau :
   la carte ne se synchronisera jamais. Remplacez-les.
2. **Vous ne pouvez pas être votre propre amont** : `Test` utilise `.99` pour cette raison. Rien ne le vérifie.
3. **Adresse globale et MAC liées** : changer la MAC change l'adresse lien-local et impose de changer les 24
   bits de poids faible de `LOCAL_GUA` (erreur de compilation sinon).
4. **Deux cartes sur le même réseau** : deux MAC distinctes, deux adresses distinctes. Aucune détection
   d'adresse en double (pas de sonde ARP).
5. **Limite de débit**. Le profil français réserve huit admissions par compteur et par seconde NTP.
   L’adresse IPv4 ou le préfixe IPv6 /64 sélectionne l’un des 4 096 compteurs partagés.
   Plusieurs sources peuvent donc partager le quota. Au-delà, la probabilité nominale
   d’une réponse horaire est de 1/16. Les autres requêtes valides reçoivent un KoD `RATE`
   si `KOD_ENABLE` vaut vrai, sinon elles sont abandonnées. Le quota ne borne donc
   pas le nombre total de réponses. Voir [la revue de sécurité](security.md).
6. **Résolution ARP/NS en panne**. La temporisation de 2²⁶ cycles représente
   environ 1,342 s à 50 MHz et 0,671 s à 100 MHz. Une résolution en cours peut
   retarder les autres adresses. [Mesure et périmètre](reports/rust-review-20261222/README.md)
7. **Mauvaise précision annoncée** : `PRECISION_LOG2 = -24` suppose l'erreur d'horodatage à 40 ns de
   granularité du MII (à mesurer sur la carte, [bringup.md](bringup.md)) ; ne l'abaissez pas sans mesure.
8. **Resynthèse nécessaire** : toute modification de configuration oblige à régénérer le Verilog et à
   refaire le bitstream. Il n'y a pas de registre à écrire.
9. **Horloge à zéro au démarrage** : la carte ne conserve pas l'heure (pas de mémoire non volatile). Après chaque
   reset l'horloge repart de 0 et le client doit la recaler depuis les amonts.
